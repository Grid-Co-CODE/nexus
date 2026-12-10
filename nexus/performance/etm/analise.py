"""Performance › ETMs › Análise (04/12/2026): a planilha de análise de ETM da Engenharia, em Python puro (sem Flask).

Por quê: um engenheiro da Engenharia adaptou para HTML a planilha padrão que trata os dados de uma estação meteorológica
(sugestão de 16/11/2026, "Planilha de Análise de ETMs"), e o Levi, em 04/12/2026: "Inclua essa sugestão [...] identifica
o objetivo [...], desenha, sobe". A pessoa cola (ou sobe) a série de uma ETM e a tela diz, sozinha, se a estação mede
direito (buracos, valores congelados, negativos, POA abaixo do GHI) e quanto ela somou por dia. Até aqui isso era feito
colando colunas numa planilha de 33 MB com fórmulas. NADA é gravado: nem banco, nem Fracttal, nem fonte paga; o dado é o
arquivo que a pessoa traz.

O que vem da planilha, fielmente (abas "Filtro Dados", "Análises" e "Valores Acumulados"):
- `GHI/POA/POARI MED`: o valor colado; **zero conta como vazio** (a planilha faz `IF(x=0,"",x)`).
- `Diferença` = POA − GHI e `Razão` = POA / GHI, vazias se faltar um dos dois.
- `Maior`: Razão > 1 → POA (o esperado); 0 < Razão < 1 → GHI; = 1 → IGUAL; ≤ 0 → NEGATIVO.
- `Validação/GAP`: a próxima leitura está a 1 passo? Não → GAP, com o tamanho = a distância real até a próxima.
- `Cong`: o valor é igual ao da leitura seguinte → congelado.
- O resumo conta só as linhas visíveis (o filtro da tabela do Excel; aqui, o da tela). As fórmulas são POR LINHA: o
  congelado e o GAP olham a leitura seguinte do arquivo, mesmo que o filtro a esconda (como na planilha).
- Valores acumulados por dia: `soma × passo_em_minutos / 60000` kWh/m² (a planilha faz `soma / 60000` com 1 min).

Decisões nossas, que a planilha não tem (cada uma com o caso):
- **O passo** é a moda das diferenças entre leituras seguidas (1 min nos loggers, 5 min em outras fontes); a planilha
  supõe 1 min, e com 1 min o resultado é o mesmo. A leitura está "a 1 passo" com folga de max(1 s, 2% do passo): o logger
  carimba milissegundos que variam (13:34:59,549 → 13:35:59,551), e o "exatamente" da planilha marcaria tudo como GAP.
- **A faixa física**: leitura fora de −50 a 1600 W/m² sai das contas e vai para uma conta própria, com o primeiro e o
  último horário. Caso real: em 31/10/2026 o datalogger de Guatambu gravou `-654059,3` com o sensor caído; sem isso a
  média vira lixo. Os negativos dentro da faixa (−50 a 0) contam normalmente: a análise quer vê-los.
- **O congelado** exige os dois valores: vazio igual a vazio não é congelado (a noite de zeros não vira "congelada").
- **O horário repetido** sai (fica a 1ª leitura, e a tela diz quantas); o arquivo fora de ordem é posto em ordem.
- **A data ambígua** (todos os dias ≤ 12) é lida como dia/mês, e a tela diz e deixa trocar.
- **Sem dado não se inventa**: a coluna que não existe fica "sem" e as contas dela não aparecem; o dia sem valor do
  sensor fica vazio, nunca zero; o valor que não é número (NAN) fica vazio; o arquivo ilegível diz a linha e o motivo.

Por que não lê do banco: o PG só tem 5 min (`raw_weather_station`), sem POARI, e a rota da plataforma `/api/pg/etm/chart`
zera os negativos e corta acima de 1600 (`_etm_clamp`), o que esconderia justamente o que esta análise procura.
"""
import bisect
import csv
import io
import math
import re
import unicodedata
import zlib
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

SENSORES = ("ghi", "poa", "poari")
SERIES = ("ghi", "poa", "poari", "diferenca", "razao")
NOME = {"ghi": "GHI", "poa": "POA", "poari": "POARI", "diferenca": "Diferença", "razao": "Razão"}
# a ordem de MOSTRAR (10/12/2026, Levi: "pôr sempre na frente do GHI [...] tanto nos gráficos quanto na tabela"): o POA
# vem antes do GHI em tudo o que a pessoa lê (a tela, o parecer, o CSV). SENSORES segue a ordem das contas e da curva
# ([segundo, GHI, POA, POARI]), que o static/etm-analise.js lê por posição
EXIBE = ("poa", "ghi", "poari")
EXIBE_SERIES = ("poa", "ghi", "poari", "diferenca", "razao")
CLASSES = ("POA", "GHI", "IGUAL", "NEGATIVO")
SEM = "sem"
FAIXA_MIN, FAIXA_MAX = -50.0, 1600.0

# o parecer (decisão nossa, dita no "!" da tela): POA abaixo do GHI em 25% das leituras é crítico, em 10% atenção (com a
# estação boa o POA passa do GHI quase o dia inteiro; o contrário é sensor trocado, sujo ou desalinhado); congelado em 5%
# das leituras de um sensor é crítico; o buraco de 1 h ou mais é crítico
POA_ABAIXO_CRITICO, POA_ABAIXO_ALERTA = 0.25, 0.10
CONGELADO_CRITICO = 0.05
BURACO_CRITICO_S = 3600

# o que vai para a página tem teto (o resto está no CSV): a resposta de um mês de 1 min não pode virar megabytes
CURVA_MAX = 2880
GAPS_MAX = 300
IGNORADAS_MAX = 20

# o arquivo comprimido (o navegador manda em gzip, revisão de 04/12/2026: o logger de 12 MB subia 12 MB a cada troca de
# coluna ou de filtro) abre até o mesmo teto do pedido sem compressão (os 25 MB do MAX_CONTENT_LENGTH): a compressão
# poupa a rede, não aumenta o que o servidor lê e guarda na memória. Passou, recusa sem abrir o resto (bomba de zip).
ABERTO_MAX = 25 * 1024 * 1024

_T0 = date(1970, 1, 1).toordinal()


class Ilegivel(ValueError):
    """O arquivo não deu para ler: diz a linha (quando há) e o motivo, nunca um zero."""

    def __init__(self, motivo: str, linha: int | None = None):
        self.linha = linha
        self.motivo = motivo
        super().__init__(f"Linha {linha}: {motivo}" if linha else motivo)


class Recusada(ValueError):
    """A escolha da tela não vale (a coluna que o arquivo não tem, o filtro ao contrário)."""


# ── texto e números ──────────────────────────────────────────────────────────────────────────────────────────────────
def _chave(s) -> str:
    return unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().upper().strip()


def _num(s):
    """O número de uma célula: decimal com vírgula ou ponto (com os dois, o último é o decimal); vazio, NAN, INF e texto
    viram None (vazio, nunca zero)."""
    if s is None:
        return None
    s = str(s).strip().replace(" ", "").replace(" ", "")
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        v = float(s)
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def duracao(seg) -> str:
    """45 s, 1 min 30 s, 2 h 15 min, 1 dia 1 h: as duas maiores unidades a partir da primeira que não é zero."""
    s = int(round(float(seg)))
    partes = [(s // 86400, "dia"), (s % 86400 // 3600, "h"), (s % 3600 // 60, "min"), (s % 60, "s")]
    for i, (v, u) in enumerate(partes):
        if v:
            txt = [f"{v} {u}{'s' if u == 'dia' and v > 1 else ''}"]
            if i + 1 < len(partes) and partes[i + 1][0]:
                txt.append(f"{partes[i + 1][0]} {partes[i + 1][1]}")
            return " ".join(txt)
    return "0 s"


def _iso(t: float) -> str:
    d = int(t // 86400)
    return (datetime.fromordinal(_T0 + d) + timedelta(seconds=t - d * 86400)).isoformat(timespec="seconds")


def _curto(t: float) -> str:
    """31/10 17:44, para o parecer."""
    i = _iso(t)
    return f"{i[8:10]}/{i[5:7]} {i[11:16]}"


def _dia_iso(d: int) -> str:
    return date.fromordinal(_T0 + d).isoformat()


def _pct(x: float) -> str:
    # uma casa sempre, como o quadro dos números e o CSV: o parecer com "28%" ao lado do quadro com "28,4%" parecia
    # outro número (bancada, 04/12/2026)
    return f"{round(x * 100, 1):.1f}".replace(".", ",") + "%"


# ── data e hora ──────────────────────────────────────────────────────────────────────────────────────────────────────
_DATA_ANO = re.compile(r"^(\d{4})[/\-.](\d{1,2})[/\-.](\d{1,2})$")
_DATA_DIA = re.compile(r"^(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})$")
_HORA = re.compile(r"^(\d{1,2}):(\d{2})(?::(\d{2})(?:[.,](\d{1,6}))?)?(?:\s*([AaPp])\.?\s*[Mm]\.?)?$")
_DATAHORA = re.compile(r"^(\d{1,4}[/\-.]\d{1,2}[/\-.]\d{1,4})(?:\s+|T)(\d{1,2}:.+)$")
# o ISO com fuso ("10:00:00Z", "10:01:00-03:00", "10:02:00+0000"): o fuso sai e a hora vale COMO ESCRITA, sem converter.
# A planilha da Engenharia usa o relógio do arquivo, e converter o Z para o horário de Brasília mudaria o dia das
# leituras do fim da noite e a janela de horas do filtro (revisão de 04/12/2026)
_FUSO = re.compile(r"(?<=\d)\s*(?:Z|[+-]\d{2}(?::?\d{2})?)$", re.IGNORECASE)


def _sem_fuso(s: str) -> str:
    return _FUSO.sub("", s)


def _e_data(v: str) -> bool:
    return bool(_DATA_ANO.match(v) or _DATA_DIA.match(v))


def _tipo(v: str):
    """'data', 'hora', 'datahora' ou None: o que o texto de uma célula parece."""
    if _e_data(v):
        return "data"
    if _HORA.match(_sem_fuso(v)):
        return "hora"
    m = _DATAHORA.match(v)
    if m and _e_data(m.group(1)) and _HORA.match(_sem_fuso(m.group(2).strip())):
        return "datahora"
    return None


def _data(s: str, ordem: str):
    """A data (como dia contado de 1970) de DD/MM/AAAA, MM/DD/AAAA (ordem 'md'), AAAA/MM/DD ou AAAA-MM-DD; None se não é
    uma data que existe."""
    m = _DATA_ANO.match(s)
    if m:
        a, me, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        m = _DATA_DIA.match(s)
        if not m:
            return None
        p, q, a = int(m.group(1)), int(m.group(2)), int(m.group(3))
        d, me = (q, p) if ordem == "md" else (p, q)
    try:
        return date(a, me, d).toordinal() - _T0
    except ValueError:
        return None


def _hora(s: str):
    """Os segundos do dia de 13:34:59, 13:34:59,549, 4:07:08 AM ou 13:34; None se não é uma hora que existe."""
    m = _HORA.match(_sem_fuso((s or "").strip()))
    if not m:
        return None
    h, mi, se = int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)
    frac = float("0." + m.group(4)) if m.group(4) else 0.0
    if m.group(5):
        if not 1 <= h <= 12:
            return None
        h = h % 12 + (12 if m.group(5).upper() == "P" else 0)
    if h > 23 or mi > 59 or se > 59:
        return None
    return h * 3600 + mi * 60 + se + frac


def _ordem(datas, pedida):
    """('dm' | 'md' | 'ymd', ambígua): o dia de 13 em diante decide; sem ele (todos os dias ≤ 12), vale o pedido pela tela
    e, sem pedido, dia/mês."""
    a = b = 0
    tem = False
    for s in datas:
        m = _DATA_DIA.match(s)
        if m:
            tem = True
            a, b = max(a, int(m.group(1))), max(b, int(m.group(2)))
    if not tem:
        return "ymd", False
    if a > 12:
        return "dm", False
    if b > 12:
        return "md", False
    return (pedida if pedida in ("dm", "md") else "dm"), True


# ── a leitura do arquivo ─────────────────────────────────────────────────────────────────────────────────────────────
_SEPS = (("\t", "tabulação"), (";", "ponto e vírgula"), (",", "vírgula"))
_DICA_DATA = ("DATE", "DATA", "DIA")
_DICA_HORA = ("TIME", "HORA", "HORARIO")
_DICA_DATAHORA = ("TIMESTAMP", "TEMPO", "DATA E HORA", "DATA/HORA", "DATAHORA", "DATA_HORA", "DATETIME")


@dataclass
class Leitura:
    """O arquivo lido: as colunas que dão número, os horários em ordem (segundos desde 1970, hora local do arquivo) e as
    células cruas de cada leitura (o número sai só das colunas escolhidas)."""
    codificacao: str | None
    separador: str
    formato: str
    colunas: list
    indice: dict
    ts: list
    linhas: list
    data_ordem: str
    data_ambigua: bool
    colunas_tempo: list
    decimal: str | None = None
    ignoradas: list = field(default_factory=list)
    ignoradas_total: int = 0
    fora_de_ordem: bool = False
    repetidas: int = 0
    origem: str | None = None                   # "planilha do Excel (aba X)", "pacote .tar.gz (arquivo.csv)"
    notas: list = field(default_factory=list)   # o que a leitura fez e a pessoa precisa saber (a coluna calculada)

    def bruto(self, coluna: str) -> list:
        i = self.indice[coluna]
        return [r[i] if i < len(r) else None for r in self.linhas]


def descomprimir(dados: bytes) -> bytes:
    """O arquivo aberto, se veio em gzip (os dois bytes 1f 8b do começo); senão, como veio. Abre no máximo ABERTO_MAX e
    recusa o que passa sem abrir o resto; o gzip cortado no meio diz que veio quebrado, nunca um arquivo pela metade."""
    if dados[:2] != b"\x1f\x8b":
        return dados
    d = zlib.decompressobj(wbits=31)
    try:
        aberto = d.decompress(dados, ABERTO_MAX + 1)
    except zlib.error:
        raise Ilegivel("O arquivo comprimido veio quebrado: escolha de novo.") from None
    if len(aberto) > ABERTO_MAX or d.unconsumed_tail:
        raise Ilegivel(f"O arquivo comprimido passa de {ABERTO_MAX // (1024 * 1024)} MB aberto: exporte um período "
                       "menor.")
    if not d.eof:
        raise Ilegivel("O arquivo comprimido veio quebrado: escolha de novo.")
    return aberto


# ── os formatos do Conversor (09/12/2026) ────────────────────────────────────────────────────────────────────────────
# Levi, 09/12/2026: "Na parte de análise pega todos os formatos de UFV? até os que estão na parte de coletas de
# performance? [...] inclua no portifólio". A Análise lia o texto (CSV do datalogger, o SCADA longo, o colado do Excel);
# o Conversor de Performance › Coletas lê também o EMI da Huawei (o .tar.gz do SmartLogger, cabeçalho com "#"), a
# planilha do Excel e o pacote .zip. Aqui eles viram o mesmo texto que a Análise já sabe ler.
_PLANILHA_LINHAS_MAX = 600_000


def desempacotar(dados: bytes):
    """(o conteúdo, de onde veio): a planilha do Excel (.xlsx/.xls) vira texto (tabulação, a data em AAAA-MM-DD HH:MM:SS,
    o decimal com ponto); o pacote (.zip, .tar, .tar.gz depois do `descomprimir`) vira o texto dos arquivos dele, juntos
    quando têm o mesmo cabeçalho (o datalogger em partes _1, _2). O resto volta como veio, com `None`."""
    if dados[:4] == b"PK\x03\x04":
        import zipfile
        try:
            z = zipfile.ZipFile(io.BytesIO(dados))
        except zipfile.BadZipFile:
            raise Ilegivel("O arquivo .zip veio quebrado: escolha de novo.") from None
        nomes = z.namelist()
        if "xl/workbook.xml" in nomes:
            return _planilha_xlsx(dados)
        membros = [(i.filename, i.file_size) for i in z.infolist() if not i.is_dir()]
        return _juntar(membros, lambda n: z.read(n), ".zip")
    if dados[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        return _planilha_xls(dados)
    if len(dados) > 262 and dados[257:262] == b"ustar":
        import tarfile
        try:
            t = tarfile.open(fileobj=io.BytesIO(dados))
            membros = [(m.name, m.size) for m in t.getmembers() if m.isfile()]
        except tarfile.TarError:
            raise Ilegivel("O pacote .tar veio quebrado: escolha de novo.") from None
        return _juntar(membros, lambda n: t.extractfile(n).read(), ".tar.gz")
    return dados, None


def _juntar(membros, ler_membro, tipo):
    """Os arquivos de texto do pacote, em ordem de nome, num texto só. Arquivo com outro cabeçalho não entra no meio de
    outro: a tela pede um por vez, dizendo os nomes."""
    textos = [(n, size) for n, size in sorted(membros) if n.rsplit("/", 1)[-1].lower().endswith((".csv", ".txt"))]
    if not textos:
        raise Ilegivel(f"O pacote {tipo} não tem arquivo .csv nem .txt dentro.")
    if sum(sz for _, sz in textos) > ABERTO_MAX:
        raise Ilegivel(f"O pacote passa de {ABERTO_MAX // (1024 * 1024)} MB aberto: exporte um período menor.")
    cab, partes, nomes = None, [], []
    for n, _ in textos:
        texto = decodificar(ler_membro(n))[0]
        linhas = [x for x in texto.splitlines() if x.strip()]
        if not linhas:
            continue
        primeira = linhas[0].strip()
        if cab is None:
            cab = primeira
            partes.append("\n".join(linhas))
        elif primeira == cab:
            partes.append("\n".join(linhas[1:]))
        else:
            raise Ilegivel(f"O pacote {tipo} traz arquivos com colunas diferentes ({nomes[0]} e "
                           f"{n.rsplit('/', 1)[-1]}): suba um de cada vez.")
        nomes.append(n.rsplit("/", 1)[-1])
    if not partes:
        raise Ilegivel(f"Os arquivos do pacote {tipo} estão vazios.")
    origem = f"pacote {tipo} ({nomes[0]})" if len(nomes) == 1 else f"pacote {tipo} ({len(nomes)} arquivos juntos)"
    return "\n".join(partes), origem


def _celula(v) -> str:
    """O texto de uma célula da planilha: a data e a hora sem ambiguidade (ano primeiro), o número com ponto."""
    if v is None:
        return ""
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(v, date):
        return v.isoformat()
    if hasattr(v, "hour") and hasattr(v, "minute"):                     # datetime.time
        return f"{v.hour:02d}:{v.minute:02d}:{getattr(v, 'second', 0):02d}"
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, float):
        return repr(int(v)) if v.is_integer() and abs(v) < 1e15 else repr(v)
    return " ".join(str(v).split())


def _texto_da_planilha(linhas, aba, tipo):
    """As linhas da aba em texto com tabulação. As linhas do alto com menos de duas células (o título do relatório, "Relatório
    da instalação_...") saem; o cabeçalho é a primeira com duas ou mais."""
    b = io.StringIO()
    w = csv.writer(b, delimiter="\t", lineterminator="\n")
    achou, n = False, 0
    for cel in linhas:
        cel = [_celula(v) for v in cel]
        while cel and not cel[-1]:
            cel.pop()
        if not achou:
            if sum(1 for c in cel if c) < 2:
                continue
            achou = True
        if not any(cel):
            continue
        n += 1
        if n > _PLANILHA_LINHAS_MAX:
            raise Ilegivel(f"A planilha passa de {_PLANILHA_LINHAS_MAX:,} linhas: exporte um período menor.".replace(",", "."))
        w.writerow(cel)
    if not n:
        raise Ilegivel(f"A planilha {tipo} está vazia.")
    return b.getvalue(), f"planilha do Excel {tipo} (aba “{aba}”)"


def _planilha_xlsx(dados):
    """A aba com mais linhas (o relatório que traz a capa numa aba e a série na outra fica com a série)."""
    import openpyxl
    try:
        wb = openpyxl.load_workbook(io.BytesIO(dados), read_only=True, data_only=True)
    except Exception as e:                                          # noqa: BLE001 — o .xlsx quebrado diz que veio quebrado
        raise Ilegivel(f"A planilha .xlsx não abriu ({type(e).__name__}): salve de novo no Excel e suba.") from None
    try:
        melhor = max(wb.worksheets, key=lambda ws: ws.max_row or 0)
        return _texto_da_planilha(melhor.iter_rows(values_only=True), melhor.title, ".xlsx")
    finally:
        wb.close()


def _planilha_xls(dados):
    import xlrd
    try:
        book = xlrd.open_workbook(file_contents=dados)
    except Exception as e:                                          # noqa: BLE001
        raise Ilegivel(f"A planilha .xls não abriu ({type(e).__name__}): salve de novo no Excel e suba.") from None
    sh = max(book.sheets(), key=lambda x: x.nrows)

    def linhas():
        for i in range(sh.nrows):
            out = []
            for c in sh.row(i):
                if c.ctype == xlrd.XL_CELL_DATE:
                    try:
                        out.append(xlrd.xldate_as_datetime(c.value, book.datemode))
                    except Exception:                                 # noqa: BLE001 — data fora do calendário: o número
                        out.append(c.value)
                elif c.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
                    out.append(None)
                else:
                    out.append(c.value)
            yield out
    return _texto_da_planilha(linhas(), sh.name, ".xls")


def _sem_titulo(texto):
    """O texto a partir do cabeçalho: as linhas do alto que não são tabela saem (o "#SmartLogger SN:..." e o "#Sensor
    SN:..." do EMI da Huawei), e o "#" do começo do cabeçalho ("#Time,DST,...") cai. O cabeçalho é a 1ª linha com duas ou
    mais colunas que a seguinte repete. Arquivo comum (o cabeçalho na 1ª linha) passa como veio."""
    linhas = texto.splitlines()
    cheias = [i for i, x in enumerate(linhas) if x.strip()][:15]

    def n_col(x):
        x = x.lstrip("#").strip()
        return max(len(next(csv.reader([x], delimiter=sep))) for sep, _ in _SEPS) if x else 0
    for k, i in enumerate(cheias):
        n = n_col(linhas[i])
        if n < 2:
            continue
        seg = cheias[k + 1] if k + 1 < len(cheias) else None
        if seg is not None and n_col(linhas[seg]) != n:
            continue
        if k == 0 and not linhas[i].lstrip().startswith("#"):
            return texto
        linhas[i] = linhas[i].lstrip().lstrip("#")
        return "\n".join(linhas[i:])
    return texto


def decodificar(entrada):
    """(texto, codificação): UTF-16 com BOM (o "Texto Unicode" do Excel), UTF-8 (com ou sem BOM) e, se não for, latin-1
    (o SCADA exporta em latin-1). O texto colado já chega como texto."""
    if isinstance(entrada, str):
        return entrada.lstrip("\ufeff"), None
    if entrada[:2] in (b"\xff\xfe", b"\xfe\xff"):
        try:
            return entrada.decode("utf-16"), "utf-16"          # o codec lê a ordem dos bytes no BOM e o tira
        except UnicodeDecodeError:
            pass
    try:
        return entrada.decode("utf-8-sig"), "utf-8"
    except UnicodeDecodeError:
        return entrada.decode("latin-1"), "latin-1"


def _separador(amostra):
    melhor = None
    for sep, nome in _SEPS:
        linhas = list(csv.reader(amostra, delimiter=sep))
        n = len(linhas[0])
        if n < 2:
            continue
        dados = linhas[1:] or linhas[:1]
        nota = (sum(1 for r in dados if len(r) == n) / len(dados), n)
        if melhor is None or nota > melhor[0]:
            melhor = (nota, sep, nome)
    return (melhor[1], melhor[2]) if melhor else (None, None)


def _mostra(celulas, sep) -> str:
    t = (sep if sep != "\t" else " ").join(celulas)
    return t if len(t) <= 120 else t[:117] + "..."


def _nomes_unicos(cab):
    vistos, out = Counter(), []
    for i, h in enumerate(cab):
        h = " ".join(str(h or "").split()) or f"Coluna {i + 1}"
        vistos[h] += 1
        out.append(h if vistos[h] == 1 else f"{h} ({vistos[h]})")
    return out


def _classificar(linhas, ncol):
    """{índice: tipo} das colunas cujas células (90% das não vazias, nas primeiras 200 leituras) são data, hora ou as
    duas juntas."""
    out = {}
    for i in range(ncol):
        vals = [r[i].strip() for r in linhas[:200] if i < len(r) and r[i].strip()]
        if not vals:
            continue
        c = Counter(_tipo(v) for v in vals)
        tipo, n = c.most_common(1)[0]
        if tipo and n >= 0.9 * len(vals):
            out[i] = tipo
    return out


def _escolhe(tipos, chaves, tipo, dicas):
    cands = [i for i, t in tipos.items() if t == tipo]
    if not cands:
        return None
    com_dica = [i for i in cands if any(d == chaves[i] or chaves[i].startswith(d) for d in dicas)]
    return (com_dica or cands)[0]


def ler(entrada, ordem: str | None = None) -> Leitura:
    """Lê o arquivo ou o texto colado: o separador (`;`, `,` ou tabulação), as aspas, o decimal, a data e a hora (numa
    coluna ou em duas) e o formato longo do SCADA (um sensor por linha), que vira largo pelo nome do ponto."""
    origem = None
    if isinstance(entrada, (bytes, bytearray)):
        entrada, origem = desempacotar(descomprimir(bytes(entrada)))
    texto, cod = decodificar(entrada)
    if not texto.strip():
        raise Ilegivel("O arquivo está vazio.")
    texto = _sem_titulo(texto)
    amostra = [x for x in texto.splitlines() if x.strip()][:40]
    sep, nome_sep = _separador(amostra)
    if sep is None:
        raise Ilegivel("Não achei as colunas: o texto precisa vir separado por ponto e vírgula, vírgula ou tabulação "
                       "(como sai do Excel).", 1)
    leitor = csv.reader(io.StringIO(texto, newline=""), delimiter=sep)
    cab, linha_cab, dados = None, None, []
    for celulas in leitor:
        if not any(c.strip() for c in celulas):
            continue
        if cab is None:
            cab, linha_cab = celulas, leitor.line_num
            # sem cabeçalho (a 1ª linha já é leitura): as colunas viram "Coluna 1", "Coluna 2"...
            if any(_tipo(c.strip()) for c in celulas[:3]):
                dados.append((leitor.line_num, celulas))
                cab = [f"Coluna {i + 1}" for i in range(len(celulas))]
            continue
        dados.append((leitor.line_num, celulas))
    if not dados:
        raise Ilegivel("Só tem o cabeçalho: nenhuma leitura.", linha_cab)
    nomes = _nomes_unicos(cab)
    chaves = [_chave(h) for h in nomes]
    i_ponto = next((i for i, k in enumerate(chaves) if "DATA POINT" in k or k in ("PONTO", "TAG", "NOME DO PONTO")), None)
    i_valor = next((i for i, k in enumerate(chaves) if k in ("VALOR", "VALUE")), None)
    i_tempo = next((i for i, k in enumerate(chaves) if k in _DICA_DATAHORA), None)
    if i_ponto is not None and i_valor is not None and i_tempo is not None:
        L = _ler_longo(dados, i_ponto, i_tempo, i_valor, nomes, ordem)
    else:
        L = _ler_largo(dados, nomes, chaves, sep, ordem)
    passo = _passo(L.ts)
    if passo and passo >= DIARIO_S:
        raise Ilegivel(DIARIO)
    L.codificacao, L.separador = (None if origem and origem.startswith("planilha") else cod), nome_sep
    L.origem = origem
    _do_acumulado(L, passo)
    return L


# o relatório diário do portal (a "Irradiação diária" da Sal, o "Relatório da instalação" do FusionSolar): um valor por
# dia não é a série que esta análise confere; o total do dia vai para o BD pelo Conversor
DIARIO_S = 20 * 3600
DIARIO = ("Este arquivo traz um valor por dia (o relatório diário do portal), não as leituras ao longo do dia. A análise "
          "precisa da série em W/m² do datalogger, do supervisório ou do EMI (de 1 a 15 min); o total do dia vai para o "
          "BD pelo Conversor, em Performance › Validação de dados › Conversor.")


def _ignora(ign, linha, motivo):
    ign.append({"linha": linha, "motivo": motivo})


def _sem_leitura(ign):
    p = ign[0]
    raise Ilegivel(f"Nenhuma leitura deu para ler: {p['motivo']}.", p["linha"])


def _ler_largo(dados, nomes, chaves, sep, ordem) -> Leitura:
    linhas = [c for _, c in dados]
    tipos = _classificar(linhas, len(nomes))
    i_dh = _escolhe(tipos, chaves, "datahora", _DICA_DATAHORA)
    i_d = _escolhe(tipos, chaves, "data", _DICA_DATA)
    i_h = _escolhe(tipos, chaves, "hora", _DICA_HORA)
    if i_dh is None and (i_d is None or i_h is None):
        if i_d is not None and i_h is None:
            datas = [c[i_d].strip() for c in linhas if i_d < len(c) and c[i_d].strip()]
            if datas and len(set(datas)) >= 0.9 * len(datas):
                raise Ilegivel(DIARIO, dados[0][0])
        falta = "a hora" if i_d is not None else "a data"
        raise Ilegivel(f"Não achei a coluna com {falta} (data DD/MM/AAAA, MM/DD/AAAA, AAAA/MM/DD ou AAAA-MM-DD; hora "
                       f"HH:MM:SS). A linha traz “{_mostra(dados[0][1], sep)}”.", dados[0][0])
    tempo = [i_dh] if i_dh is not None else [i_d, i_h]

    def partes(c):
        if i_dh is not None:
            v = c[i_dh].strip() if i_dh < len(c) else ""
            m = _DATAHORA.match(v)
            return (m.group(1), m.group(2).strip()) if m else (v, "")
        return (c[i_d].strip() if i_d < len(c) else "", c[i_h].strip() if i_h < len(c) else "")

    ordem_, ambigua = _ordem({partes(c)[0] for c in linhas}, ordem)
    ts, ok, ign = [], [], []
    cache = {}
    for linha, c in dados:
        ds, hs = partes(c)
        if ds not in cache:
            cache[ds] = _data(ds, ordem_) if ds else None
        d = cache[ds]
        if d is None:
            _ignora(ign, linha, f"a data “{ds}” não é uma data válida" if ds else "a linha não tem data")
            continue
        s = _hora(hs)
        if s is None:
            _ignora(ign, linha, f"a hora “{hs}” não é uma hora válida" if hs else "a linha não tem hora")
            continue
        ts.append(d * 86400 + s)
        ok.append(c)
    if not ts:
        _sem_leitura(ign)
    colunas_tempo = [nomes[i] for i in tempo]
    outras = [i for i in range(len(nomes)) if i not in tempo]
    L = _montar(ts, ok, {nomes[i]: i for i in outras}, ordem_, ambigua, colunas_tempo, ign, "largo")
    return L


def _ler_longo(dados, i_ponto, i_tempo, i_valor, nomes, ordem) -> Leitura:
    """O SCADA (`Nome do data point,Tempo,Valor,...`): uma linha por sensor e horário. Vira uma leitura por horário, com
    uma coluna por ponto, na ordem em que os pontos aparecem.

    Os pontos do mesmo instante nem sempre têm o mesmo segundo (o horizontal às :40 e o inclinado às :43 do mesmo
    minuto): juntar pelo horário exato deixava cada linha com um sensor só, e a Diferença, a Razão e o Maior vazios
    (revisão de 04/12/2026). A referência é o ponto com mais horários (no empate, o primeiro do arquivo): os horários
    dele valem como escritos, e cada leitura vai para o horário dele mais perto, na grade do passo dele (a até meio
    passo, o próprio horário; mais longe, como no buraco da referência, o horário da grade que cai ali).
    Arredondar para o minuto não serve: :29 e :31, ou :59 e :01, cairiam em minutos diferentes. O mesmo ponto duas vezes
    no mesmo horário: fica a 1ª leitura, como no formato largo."""
    brutos = []
    for linha, c in dados:
        ponto = " ".join((c[i_ponto] if i_ponto < len(c) else "").split())
        v = c[i_tempo].strip() if i_tempo < len(c) else ""
        m = _DATAHORA.match(v)
        brutos.append((linha, ponto, m.group(1) if m else v, m.group(2).strip() if m else "",
                       c[i_valor] if i_valor < len(c) else None))
    ordem_, ambigua = _ordem({b[2] for b in brutos}, ordem)
    lidas, pontos, ign, cache = [], {}, [], {}
    ultimo, fora = None, False
    for linha, ponto, ds, hs, valor in brutos:
        if not ponto:
            _ignora(ign, linha, "a linha não tem o nome do ponto")
            continue
        if ds not in cache:
            cache[ds] = _data(ds, ordem_) if ds else None
        d, s = cache[ds], _hora(hs)
        if d is None or s is None:
            _ignora(ign, linha, f"o tempo “{(ds + ' ' + hs).strip()}” não é data e hora válidas")
            continue
        t = d * 86400 + s
        fora = fora or (ultimo is not None and t < ultimo)
        ultimo = t
        pontos.setdefault(ponto, len(pontos))
        lidas.append((t, ponto, valor))
    if not lidas:
        _sem_leitura(ign)
    por_ponto = {}
    for t, p, _ in lidas:
        por_ponto.setdefault(p, []).append(t)
    grades = {p: _grade(por_ponto[p]) for p in pontos}
    ref = max(pontos, key=lambda p: (len(grades[p][0]), -pontos[p]))
    grade, passo = grades[ref]

    def na_grade(t):
        if not passo:
            return t
        k = bisect.bisect_left(grade, t)
        r = min((grade[j] for j in (k - 1, k) if 0 <= j < len(grade)), key=lambda x: abs(x - t))
        return r + round((t - r) / passo) * passo

    por_t, rep = {}, 0
    for t, p, valor in lidas:
        cel = por_t.setdefault(na_grade(t), {})
        if p in cel:
            rep += 1
            continue
        cel[p] = valor
    cols = list(pontos)
    ts = sorted(por_t)
    linhas = [[por_t[t].get(p) for p in cols] for t in ts]
    L = Leitura(None, "", "longo", [], {p: i for i, p in enumerate(cols)}, ts, linhas, ordem_, ambigua,
                [nomes[i_tempo]], ignoradas=ign[:IGNORADAS_MAX], ignoradas_total=len(ign), fora_de_ordem=fora,
                repetidas=rep)
    _colunas_com_numero(L, cols)
    return L


def _grade(ts):
    """(os horários de um ponto do SCADA, o passo dele): o passo é a moda das diferenças, e o horário a menos de meio passo
    do anterior não abre outro (o mesmo ponto gravado duas vezes no mesmo minuto vai para o mesmo horário)."""
    tt = sorted(set(ts))
    passo = _passo(tt)
    grade = []
    for t in tt:
        if passo and grade and t - grade[-1] < passo / 2:
            continue
        grade.append(t)
    return grade, passo


def _montar(ts, linhas, indice, ordem_, ambigua, colunas_tempo, ign, formato) -> Leitura:
    """Põe em ordem de horário (estável) e tira o horário repetido (fica a 1ª leitura do arquivo)."""
    fora = any(ts[i + 1] < ts[i] for i in range(len(ts) - 1))
    pares = sorted(zip(ts, range(len(ts))), key=lambda p: p[0]) if fora else list(zip(ts, range(len(ts))))
    ts2, l2, rep = [], [], 0
    for t, j in pares:
        if ts2 and t == ts2[-1]:
            rep += 1
            continue
        ts2.append(t)
        l2.append(linhas[j])
    L = Leitura(None, "", formato, [], indice, ts2, l2, ordem_, ambigua, colunas_tempo,
                ignoradas=ign[:IGNORADAS_MAX], ignoradas_total=len(ign), fora_de_ordem=fora, repetidas=rep)
    _colunas_com_numero(L, list(indice))
    return L


def _colunas_com_numero(L: Leitura, candidatas):
    """As colunas que a tela oferece: as que têm número em alguma leitura do arquivo (a coluna inteira: o sensor que só
    começa a gravar depois das primeiras 500 leituras ficava fora da lista, revisão de 04/12/2026); e o decimal do
    arquivo, pela maioria das células com vírgula ou com ponto nas primeiras 500. A coluna que já deu número para de ser
    lida depois das 500: o arquivo de um mês não é varrido inteiro por coluna."""
    virg = ponto = 0
    for c in candidatas:
        i = L.indice[c]
        tem = False
        for k, r in enumerate(L.linhas):
            if k >= 500 and tem:
                break
            x = r[i] if i < len(r) else None
            if _num(x) is not None:
                tem = True
                if k < 500:
                    if "," in x:
                        virg += 1
                    elif "." in x:
                        ponto += 1
        if tem:
            L.colunas.append(c)
    L.decimal = ("vírgula" if virg > ponto else "ponto") if (virg or ponto) else None


# ── a proposta das colunas ───────────────────────────────────────────────────────────────────────────────────────────
_ACU = re.compile(r"(?<![A-Z0-9])ACU")                       # "Acum.", "Acu" (o nome cortado do logger), "Acumulada"
_MAX = re.compile(r"(?<![A-Z0-9])MAX(?![A-Z])")
_MIN = re.compile(r"(?<![A-Z0-9])MIN(?![A-Z])")
_MED = re.compile(r"(?<![A-Z0-9])MED(?![A-Z])")
_POARI = re.compile(r"POA[\s_\-.]*RI(?![A-Z])|(?<![A-Z0-9])REAR(?![A-Z])")
_TOTAL_FIM = re.compile(r"[._\s]TOTAL$")                      # "GHI_1.Horizontal.Total": o acumulado do dia (o 8057)
_EMI_POA = re.compile(r"^TOTAL IRRADI\.?\s*\(")              # "Total irradi.(W/m^2)" do EMI; o "Total irradi. 2" fica de fora


def _familia(k: str):
    """De qual sensor o nome é ('ghi', 'poa', 'poari' ou None), pelas regras da planilha; no SCADA, "Horizontal" é o GHI
    e "Inclinada" o POA."""
    if _POARI.search(k):
        return "poari"
    # o plano vale antes do nome do sensor: o datalogger 8057 da PE II chama o inclinado de "GHI_2.Inclinado" (Conversor,
    # 01/12/2026: POA = GHI_2.Inclinado, GHI = GHI_1.Horizontal)
    if "INCLINAD" in k:
        return "poa"
    if "HORIZONTAL" in k or "GHI" in k:
        return "ghi"
    if "POA" in k:
        return "poa"
    # o EMI da Huawei: o "Total irradi." é o sensor do plano dos módulos (o "Daily irradiat" dele bate com o IPOA do BD
    # da Macaíba 1, mediana 1,003 em 88 dias; leitor huawei_emi do Conversor)
    if _EMI_POA.match(k):
        return "poa"
    return None


def _so_acumulado(k: str) -> bool:
    return bool(_ACU.search(k) or _MAX.search(k) or _MIN.search(k) or _TOTAL_FIM.search(k))


def propor(colunas) -> dict:
    """{ghi, poa, poari: coluna ou None}. GHI = "GHI" sem ACUM, MAX, MIN; POA = "POA" sem RI, REAR, ACUM, MAX, MIN; POARI =
    POARI, POA-RI, POA_RI ou REAR, sem ACUM, MAX, MIN. Entre as que valem, a com MED; senão a primeira. A coluna "Acum." (o
    acumulado do datalogger) nunca é proposta como irradiância."""
    out = {}
    for s in SENSORES:
        cands = [c for c in colunas if _familia(_chave(c)) == s and not _so_acumulado(_chave(c))]
        com_med = [c for c in cands if _MED.search(_chave(c))]
        out[s] = (com_med or cands or [None])[0]
    return out


def _do_acumulado(L: Leitura, passo):
    """O sensor que o arquivo traz só acumulado, e acumulado que zera todo dia (o export do supervisório da Apolo:
    "Irradiação Acumulada - POA/GHI", sem a irradiância), ganha a coluna "<sensor> calculado": a irradiância média entre uma leitura e a seguinte do mesmo dia, a
    diferença do acumulado pelos segundos entre as duas. Sem ela a análise não tinha o que conferir nesse formato.

    A unidade sai do total de um dia (a mediana dos maiores de cada dia), não do nome: o ponto da Apolo diz Wh/m² e grava
    J/m² (Conversor, leitor apolo: o maior do dia ÷ 3.600.000 bate com o datalogger de 1 min em ±1,1%). Um dia de sol soma
    de 2 a 9 kWh/m²: em J/m² passa de 100 mil, em Wh/m² fica entre 100 e 100 mil, em kWh/m² abaixo de 100. A primeira
    leitura do dia, a que vem depois de um buraco (mais de 1,5 passo) e a que desce (a zeragem) ficam vazias."""
    if not passo:
        return
    for s in SENSORES:
        fam = [c for c in L.colunas if _familia(_chave(c)) == s]
        if not fam or any(not _so_acumulado(_chave(c)) for c in fam):
            continue
        acu = [c for c in fam if _ACU.search(_chave(c))]
        if not acu:
            continue
        c = acu[0]
        vals = [_num(x) for x in L.bruto(c)]
        maiores, menores = {}, {}
        for t, v in zip(L.ts, vals):
            if v is not None:
                d = int(t // 86400)
                maiores[d] = max(maiores.get(d, v), v)
                menores[d] = min(menores.get(d, v), v)
        if not maiores:
            continue
        # só o acumulado que zera todo dia (o do supervisório): o contador que só cresce (o "Irrad..POA Acum." de um
        # datalogger, 1705,3 às 4h da manhã) não diz a unidade pelo total do dia, e ali a tela segue dizendo que falta o
        # instantâneo
        razoes = sorted(menores[d] / maiores[d] for d in maiores if maiores[d] > 0)
        if not razoes or razoes[len(razoes) // 2] > 0.05:
            continue
        tipico = sorted(maiores.values())[len(maiores) // 2]
        if tipico >= 1e5:
            fator, un = 1.0, "J/m²"
        elif tipico >= 100:
            fator, un = 3600.0, "Wh/m²"
        elif tipico > 0:
            fator, un = 3.6e6, "kWh/m²"
        else:
            continue
        novo = f"{NOME[s]} calculado"
        out = [None]
        for k in range(1, len(L.ts)):
            a, b, dt = vals[k - 1], vals[k], L.ts[k] - L.ts[k - 1]
            mesmo_dia = int(L.ts[k] // 86400) == int(L.ts[k - 1] // 86400)
            ok = a is not None and b is not None and mesmo_dia and 0 < dt <= 1.5 * passo and b >= a
            out.append(f"{(b - a) * fator / dt:.3f}" if ok else None)
        idx = max(max(L.indice.values(), default=-1) + 1, max((len(r) for r in L.linhas), default=0))
        for r, x in zip(L.linhas, out):
            if len(r) < idx:
                r.extend([None] * (idx - len(r)))
            r.append(x)
        L.indice[novo] = idx
        L.colunas.append(novo)
        L.notas.append(f"O arquivo traz o {NOME[s]} só acumulado (“{c}”, lido em {un}): a coluna “{novo}” é a "
                       f"irradiância média entre uma leitura e a seguinte, tirada dele.")


def _avisos_colunas(colunas, proposta, escolha) -> list:
    """O que a tela diz da coluna que ficou "sem" sozinha: o arquivo que só tem o acumulado (o 2º formato real tem só
    "Irrad..POA Acum.") diz que não tem o instantâneo."""
    out = []
    for s in SENSORES:
        if proposta[s] or escolha[s]:
            continue
        acum = [c for c in colunas if _familia(_chave(c)) == s]
        if acum:
            out.append(f"O arquivo não tem {NOME[s]} instantâneo (só " + ", ".join(f"“{c}”" for c in acum) + ").")
        else:
            out.append(f"Não achei coluna de {NOME[s]} pelo nome: escolha uma da lista, se o arquivo tiver.")
    return out


def _escolher(L: Leitura, proposta, pedido) -> dict:
    esc = {}
    for s in SENSORES:
        v = str(pedido.get(s) or "").strip()
        if not v:
            esc[s] = proposta[s]
            continue
        if _chave(v) == "SEM":
            esc[s] = None
            continue
        achada = v if v in L.colunas else next((c for c in L.colunas if _chave(c) == _chave(v)), None)
        if achada is None:
            raise Recusada(f"Não achei a coluna “{v}” no arquivo: escolha uma da lista.")
        esc[s] = achada
    vistos = {}
    for s in SENSORES:
        c = esc[s]
        if c and c in vistos:
            raise Recusada(f"A mesma coluna “{c}” está como {NOME[vistos[c]]} e {NOME[s]}: escolha uma para cada.")
        if c:
            vistos[c] = s
    return esc


# ── o filtro ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def _dia_param(v: str, rotulo: str):
    v = (v or "").strip()
    if not v:
        return None
    d = _data(v, "dm")
    if d is None:
        raise Recusada(f"{rotulo} “{v}” não é uma data.")
    return d


def _hora_param(v: str, rotulo: str):
    v = (v or "").strip()
    if not v:
        return None, None
    s = _hora(v)
    if s is None:
        raise Recusada(f"{rotulo} “{v}” não é uma hora.")
    # a hora "até" vale o minuto inteiro (até 18:00 inclui 18:00:40)
    return s, s + (1 if v.count(":") >= 2 else 60)


def _filtro(de, ate, hora_de, hora_ate):
    d0, d1 = _dia_param(de, "O início do período"), _dia_param(ate, "O fim do período")
    if d0 is not None and d1 is not None and d0 > d1:
        raise Recusada("O início do período vem depois do fim.")
    h0, _ = _hora_param(hora_de, "A hora de início")
    h1, h1_fim = _hora_param(hora_ate, "A hora de fim")

    def ve(t):
        d = int(t // 86400)
        if (d0 is not None and d < d0) or (d1 is not None and d > d1):
            return False
        s = t - d * 86400
        if h0 is not None and h1 is not None and h0 > h1:          # a janela que atravessa a meia-noite (a noite)
            return s >= h0 or s < h1_fim
        return (h0 is None or s >= h0) and (h1 is None or s < h1_fim)
    return ve, (d0, d1, (hora_de or "").strip(), (hora_ate or "").strip())


# ── as contas ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _moda(xs):
    """(a moda, quantas vezes) como o MODO do Excel: no empate, a que aparece primeiro; nenhum valor repetido → (None,
    None), o #N/D da planilha."""
    if not xs:
        return None, None
    c = Counter(xs)
    n = max(c.values())
    if n < 2:
        return None, None
    return next(x for x in xs if c[x] == n), n


def _estat(vals) -> dict:
    xs = [v for v in vals if v is not None]
    if not xs:
        return {"leituras": 0, "media": None, "moda": None, "contagem_moda": None, "maximo": None, "minimo": None}
    moda, cm = _moda(xs)
    return {"leituras": len(xs), "media": math.fsum(xs) / len(xs), "moda": moda, "contagem_moda": cm,
            "maximo": max(xs), "minimo": min(xs)}


def _valores(bruto):
    """(valores, fora da faixa, não numérico) de um sensor: fora de −50 a 1600 W/m² sai das contas; zero é vazio."""
    vals, fora, nn = [], [], []
    for x in bruto:
        v = _num(x)
        if v is None:
            vals.append(None)
            fora.append(False)
            nn.append(bool(x and str(x).strip()))
        elif v < FAIXA_MIN or v > FAIXA_MAX:
            vals.append(None)
            fora.append(True)
            nn.append(False)
        else:
            vals.append(v if v != 0 else None)
            fora.append(False)
            nn.append(False)
    return vals, fora, nn


def _classe(g, p):
    if g is None or p is None:
        return None
    r = p / g
    if r > 1:
        return "POA"
    if r == 1:
        return "IGUAL"
    if r > 0:
        return "GHI"
    return "NEGATIVO"


def _passo(ts):
    """A moda das diferenças entre leituras seguidas, em segundos inteiros (no empate, a menor); None com uma leitura."""
    c = Counter(int(round(ts[i + 1] - ts[i])) for i in range(len(ts) - 1))
    c.pop(0, None)
    if not c:
        return None
    return max(c.items(), key=lambda kv: (kv[1], -kv[0]))[0]


def analisar(entrada, *, ghi=None, poa=None, poari=None, ordem=None, de="", ate="", hora_de="", hora_ate="",
             dia="", usina="", arquivo="") -> dict:
    """A análise inteira de um arquivo (ou texto colado) com as escolhas da tela: as colunas (vazio = a proposta; "sem" =
    nenhuma), a ordem da data ambígua, o filtro (período e janela de horas) e o dia da curva. Tudo o que a tela mostra
    sai daqui: o navegador só desenha."""
    L = ler(entrada, ordem=ordem)
    proposta = propor(L.colunas)
    escolha = _escolher(L, proposta, {"ghi": ghi, "poa": poa, "poari": poari})
    ve, (d0, d1, h0, h1) = _filtro(de, ate, hora_de, hora_ate)
    ts, n = L.ts, len(L.ts)
    vis = [i for i in range(n) if ve(ts[i])]
    passo = _passo(ts)

    S = {s: _valores(L.bruto(escolha[s])) for s in SENSORES if escolha[s]}
    V = {s: S[s][0] for s in S}
    if "ghi" in V and "poa" in V:
        V["diferenca"] = [round(p - g, 9) if g is not None and p is not None else None for g, p in zip(V["ghi"], V["poa"])]
        V["razao"] = [round(p / g, 9) if g is not None and p is not None else None for g, p in zip(V["ghi"], V["poa"])]
        maior = [_classe(g, p) for g, p in zip(V["ghi"], V["poa"])]
    else:
        maior = None
    cong = {s: [i < n - 1 and V[s][i] is not None and V[s][i] == V[s][i + 1] for i in range(n)] for s in S}
    tol = max(1.0, 0.02 * passo) if passo else None
    gap = [bool(passo) and i < n - 1 and abs((ts[i + 1] - ts[i]) - passo) > tol for i in range(n)]

    resumo = {}
    for s in SERIES:
        if s in V:
            resumo[s] = _estat([V[s][i] for i in vis])
    for s in S:
        resumo[s]["congelamentos"] = sum(1 for i in vis if cong[s][i])
    if "diferenca" in resumo:
        cg, cp = resumo["ghi"]["congelamentos"], resumo["poa"]["congelamentos"]
        resumo["diferenca"]["congelamentos"] = cp - cg
        resumo["razao"]["congelamentos"] = cp / cg if cg else None
    resumo["gaps"] = sum(1 for i in vis if gap[i])

    frequencia = None
    if maior is not None:
        c = Counter(maior[i] for i in vis if maior[i])
        total = sum(c.values())
        frequencia = {k: {"n": c[k], "pct": c[k] / total if total else None,
                          "texto": _pct(c[k] / total) if total else None} for k in CLASSES}
        frequencia["total"] = total

    fora_faixa, negativos, nao_num = {}, {}, {}
    for s in S:
        vals, fora, nn = S[s]
        ff = [i for i in vis if fora[i]]
        # no filtro (o que as contas tiraram) e no arquivo inteiro (o sensor caído fora da janela escolhida também importa)
        fora_faixa[s] = {"n": len(ff), "primeiro": _iso(ts[ff[0]]) if ff else None,
                         "ultimo": _iso(ts[ff[-1]]) if ff else None, "n_arquivo": sum(fora)}
        negativos[s] = sum(1 for i in vis if vals[i] is not None and vals[i] < 0)
        nao_num[s] = sum(1 for i in vis if nn[i])

    lista_gaps = [{"de": _iso(ts[i]), "ate": _iso(ts[i + 1]), "segundos": int(round(ts[i + 1] - ts[i])),
                   "texto": duracao(ts[i + 1] - ts[i])} for i in vis if gap[i]]

    por_dia = {}
    for i in vis:
        por_dia.setdefault(int(ts[i] // 86400), []).append(i)
    dias = []
    for d, ii in por_dia.items():
        linha = {"dia": _dia_iso(d), "leituras": len(ii)}
        for s in S:
            xs = [V[s][i] for i in ii if V[s][i] is not None]
            # sem valor do sensor no dia (ou sem passo, com uma leitura só): vazio, nunca zero
            linha[s] = math.fsum(xs) * (passo / 60) / 60000 if xs and passo else None
        dias.append(linha)

    # o SCADA em que, mesmo juntando pelo horário mais perto, a maioria dos horários tem um sensor só (o inclinado de 5 em
    # 5 min e o horizontal de 1 em 1): a Diferença, a Razão e o Maior saem de poucos horários, e a tela diz
    um_sensor = None
    esc_cols = [escolha[s] for s in SENSORES if escolha[s]]
    if L.formato == "longo" and len(esc_cols) >= 2:
        idx = [L.indice[c] for c in esc_cols]
        com = [sum(1 for j in idx if L.linhas[i][j] is not None) for i in vis]
        n_algum, n_um = sum(1 for x in com if x), sum(1 for x in com if x == 1)
        if n_algum and n_um * 2 > n_algum:
            um_sensor = {"n": n_um, "total": n_algum}

    # o quadro dos números, pronto: o navegador não faz conta (a porcentagem com o mesmo arredondamento do parecer)
    congs = [(resumo[s]["congelamentos"], -k, s) for k, s in enumerate(SENSORES) if s in S]
    cong_q = None
    if congs:
        c_n, _, c_s = max(congs)
        lt = resumo[c_s]["leituras"]
        cong_q = {"sensor": c_s, "nome": NOME[c_s], "n": c_n, "texto": _pct(c_n / lt) if lt else None}
    somado = {}
    for s in ("ghi", "poa"):
        if s in S:
            xs = [d[s] for d in dias if d[s] is not None]
            # a média por dia é o número da frente da tela (Levi, 05/12/2026, a tela organizada): só os dias com valor
            somado[s] = {"kwh": math.fsum(xs) if xs else None, "dias": len(xs),
                         "media": math.fsum(xs) / len(xs) if xs else None}
    quadro = {"congeladas": cong_q,
              "fora_faixa": {"n": sum(x["n"] for x in fora_faixa.values()),
                             "n_arquivo": sum(x["n_arquivo"] for x in fora_faixa.values())},
              "poa_abaixo": ({"texto": frequencia["GHI"]["texto"], "total": frequencia["total"]}
                             if frequencia and frequencia["total"] else None),
              "somado": somado}

    brutos = {k: L.bruto(escolha[k]) for k in S}
    curva = _curva(ts, vis, V, por_dia, dia, problema={k: S[k][1] for k in S}, gap=gap, brutos=brutos)
    filtro = {"de": _dia_iso(d0) if d0 is not None else "", "ate": _dia_iso(d1) if d1 is not None else "",
              "hora_de": h0, "hora_ate": h1, "visiveis": len(vis), "total": n,
              "primeira": _iso(ts[vis[0]]) if vis else None, "ultima": _iso(ts[vis[-1]]) if vis else None}
    res = {
        "usina": " ".join(str(usina or "").split()), "arquivo": str(arquivo or ""),
        "leitura": {"codificacao": L.codificacao, "separador": L.separador, "decimal": L.decimal, "formato": L.formato,
                    "linhas": n, "ignoradas": L.ignoradas, "ignoradas_total": L.ignoradas_total,
                    "data": {"ordem": L.data_ordem, "ambigua": L.data_ambigua, "colunas": L.colunas_tempo},
                    "primeira": _iso(ts[0]), "ultima": _iso(ts[-1]), "fora_de_ordem": L.fora_de_ordem,
                    "repetidas": L.repetidas, "origem": L.origem, "notas": L.notas},
        "colunas": L.colunas, "proposta": proposta, "escolha": escolha,
        "avisos_colunas": _avisos_colunas(L.colunas, proposta, escolha),
        "passo": {"segundos": passo, "texto": duracao(passo) if passo else None},
        "faixa": [FAIXA_MIN, FAIXA_MAX], "filtro": filtro, "resumo": resumo, "frequencia": frequencia,
        "fora_faixa": fora_faixa, "negativos": negativos, "nao_numericos": nao_num,
        "gaps": lista_gaps[:GAPS_MAX], "gaps_total": len(lista_gaps),
        "maior_gap": max(lista_gaps, key=lambda g: g["segundos"]) if lista_gaps else None, "dias": dias, "curva": curva,
        "um_sensor": um_sensor, "quadro": quadro,
    }
    res["parecer"] = _parecer(res)
    res["csv"] = _csv(res, lista_gaps)
    return res


def _curva(ts, vis, V, por_dia, dia_pedido, problema=None, gap=None, brutos=None):
    """A curva de um dia: [segundo do dia, GHI, POA, POARI], com None no vazio (o zero, o fora da faixa, o sensor sem
    coluna). Mais de CURVA_MAX leituras: uma a cada N.

    Os buracos vão de segundo a segundo do dia, inclusive o pedaço do começo do dia do buraco que vem do dia de antes.

    O dia: o pedido, se está no filtro; senão o 1º dia com problema (buraco ou leitura fora da faixa física); senão o
    último. Junto vão os buracos do dia ([segundo de, segundo até]) e as leituras fora da faixa ([segundo, sensor, valor
    lido]), para o gráfico MOSTRAR o que o parecer acusa (10/12/2026, a rodada de QA visual: a curva abria no último dia,
    e o pico falso de 1.651 W/m² virava só uma falha na linha, sem destaque)."""
    dias = sorted(por_dia)
    if not dias:
        return {"dia": None, "dias": [], "pontos": [], "a_cada": 1, "buracos": [], "fora": [], "por_problema": False}
    try:
        pedido = _dia_param(dia_pedido, "O dia da curva")
    except Recusada:
        pedido = None
    problema = problema or {}
    gap = gap or []

    def tem_problema(i):
        return (i < len(gap) and gap[i]) or any(f[i] for f in problema.values())
    com_problema = next((x for x in dias if any(tem_problema(i) for i in por_dia[x])), None)
    if pedido in por_dia:
        d, por_problema = pedido, False
    elif com_problema is not None:
        d, por_problema = com_problema, True
    else:
        d, por_problema = dias[-1], False
    base = d * 86400

    def seg(t):
        x = t - base
        return int(x) if x == int(x) else round(x, 3)
    pontos = [[seg(ts[i])] + [V[k][i] if k in V else None for k in SENSORES] for i in por_dia[d]]
    buracos = [[seg(ts[i]), seg(min(ts[i + 1], base + 86400))] for i in por_dia[d] if i < len(gap) and gap[i]]
    # o buraco que atravessa a meia-noite (10/12/2026, Levi: o gráfico das 24 h, "até para entender onde é que tá esses
    # furos de dados"): a leitura anterior do arquivo é do dia de antes e a seguinte, a 1ª deste dia, passou de um passo. O
    # começo do dia até ela também fica hachurado; o buraco segue contado no dia de antes, como na planilha (só o desenho)
    i0 = por_dia[d][0]
    if 0 < i0 <= len(gap) and gap[i0 - 1] and ts[i0 - 1] < base < ts[i0]:
        buracos.insert(0, [0, seg(ts[i0])])
    fora = [[seg(ts[i]), k, _num((brutos or {}).get(k, [None] * (i + 1))[i])]
            for i in por_dia[d] for k, f in problema.items() if f[i]][:200]
    a_cada = max(1, math.ceil(len(pontos) / CURVA_MAX))
    return {"dia": _dia_iso(d), "dias": [_dia_iso(x) for x in dias], "pontos": pontos[::a_cada], "a_cada": a_cada,
            "buracos": buracos, "fora": fora, "por_problema": por_problema}


def _parecer(r) -> list:
    """O parecer curto do topo, na ordem da gravidade: [{nivel: critico | alerta | info | ok, texto}]. O item que fala de
    um número da frente leva "kpi" (buracos, congeladas, poa, fora): o número ganha a cor do nível (10/12/2026, a rodada
    de QA visual: "Buracos 1" e "Fora da faixa 1" ficavam neutros com o parecer dizendo Crítico)."""
    f = r["filtro"]
    if not f["visiveis"]:
        return [{"nivel": "alerta", "texto": "Nenhuma leitura no filtro escolhido: mude o período ou a janela de horas."}]
    out = []
    esc, R = r["escolha"], r["resumo"]
    for s in ("poa", "ghi"):
        if not esc[s]:
            out.append({"nivel": "alerta",
                        "texto": f"Sem {NOME[s]}: as contas de {NOME[s]}, da Diferença, da Razão e do Maior não aparecem."})
    u = r.get("um_sensor")
    if u:
        out.append({"nivel": "alerta", "texto": f"No formato do SCADA, {u['n']} de {u['total']} horários ficaram com um "
                                                "sensor só (os pontos não caem no mesmo horário): a Diferença, a Razão "
                                                "e o Maior só contam os horários com os dois."})
    ff = [(s, r["fora_faixa"][s]) for s in EXIBE if s in r["fora_faixa"] and r["fora_faixa"][s]["n"]]
    if ff:
        partes = [f"{x['n']} leitura{'s' if x['n'] > 1 else ''} do {NOME[s]}" if i == 0 else f"{x['n']} do {NOME[s]}"
                  for i, (s, x) in enumerate(ff)]
        ini = min(x["primeiro"] for _, x in ff)
        fim = max(x["ultimo"] for _, x in ff)
        out.append({"nivel": "critico", "kpi": "fora",
                    "texto": " e ".join(partes) + " fora da faixa física (−50 a 1.600 W/m²), de "
                             f"{ini[8:10]}/{ini[5:7]} {ini[11:16]} a {fim[8:10]}/{fim[5:7]} {fim[11:16]}: ficaram fora das "
                             "contas."})
    fq = r["frequencia"]
    if fq and fq["total"]:
        p = fq["GHI"]["n"] / fq["total"]
        nivel = "critico" if p >= POA_ABAIXO_CRITICO else "alerta" if p >= POA_ABAIXO_ALERTA else "ok"
        out.append({"nivel": nivel, "kpi": "poa", "texto": f"POA abaixo do GHI em {_pct(p)} das leituras com os dois."})
    cs = sorted(((R[s]["congelamentos"], s) for s in SENSORES if s in R and R[s]["congelamentos"]), reverse=True)
    if cs:
        txt = []
        pior = 0.0
        for j, (c, s) in enumerate(cs):
            pc = c / R[s]["leituras"] if R[s]["leituras"] else 0
            pior = max(pior, pc)
            txt.append((f"{c} leitura{'s' if c > 1 else ''} congelada{'s' if c > 1 else ''} no {NOME[s]}" if j == 0
                        else f"{c} no {NOME[s]}") + f" ({_pct(pc)})")
        out.append({"nivel": "critico" if pior >= CONGELADO_CRITICO else "alerta", "kpi": "congeladas",
                    "texto": ", ".join(txt) + ": o valor igual ao da leitura seguinte."})
    elif any(s in R for s in SENSORES):
        out.append({"nivel": "ok", "texto": "Nenhuma leitura congelada."})
    passo = r["passo"]
    if not passo["segundos"]:
        out.append({"nivel": "info", "texto": "Só uma leitura: sem passo para conferir os buracos."})
    elif r["gaps_total"]:
        g, n = r["maior_gap"], R["gaps"]
        quando = f"de {g['de'][8:10]}/{g['de'][5:7]} {g['de'][11:16]} a {g['ate'][8:10]}/{g['ate'][5:7]} {g['ate'][11:16]}"
        txt = (f"{n} buracos, o maior de {g['texto']} ({quando})." if n > 1 else f"1 buraco, de {g['texto']} ({quando}).")
        out.append({"nivel": "critico" if g["segundos"] >= BURACO_CRITICO_S else "alerta", "kpi": "buracos", "texto": txt})
    else:
        out.append({"nivel": "ok", "texto": f"Nenhum buraco: cada leitura a {passo['texto']} da seguinte."})
    ng = [(r["negativos"][s], s) for s in SENSORES if r["negativos"].get(s)]
    if ng:
        out.append({"nivel": "info", "texto": "Leituras negativas (dentro da faixa, entram nas contas): "
                                              + ", ".join(f"{c} no {NOME[s]}" for c, s in ng) + "."})
    ordem = {"critico": 0, "alerta": 1, "info": 2, "ok": 3}
    return sorted(out, key=lambda p: ordem[p["nivel"]])


# ── o arquivo para baixar ────────────────────────────────────────────────────────────────────────────────────────────
def _n(v, casas=6) -> str:
    if v is None:
        return ""
    s = f"{float(v):.{casas}f}".rstrip("0").rstrip(".")
    s = "0" if s in ("-0", "") else s
    return s.replace(".", ",")


def _txt(v) -> str:
    """Texto do arquivo que vai para a planilha: o que começa com =, +, -, @, tabulação ou retorno viraria fórmula no
    Excel (o nome da usina e o do arquivo são digitados; o "-1+2" era conta). Só vale para texto: número sai por _n."""
    v = str(v or "")
    return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def _dh(iso) -> str:
    return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]} {iso[11:19]}" if iso else ""


def _csv(r, gaps) -> str:
    """O resultado em CSV (ponto e vírgula, decimal com vírgula, como o Excel em português abre): o resumo, a frequência,
    o fora da faixa, os buracos e os valores acumulados por dia."""
    b = io.StringIO()
    w = csv.writer(b, delimiter=";", lineterminator="\n")
    f, esc = r["filtro"], r["escolha"]
    w.writerow(["Análise de ETM", _txt(r["usina"])])
    w.writerow(["Arquivo", _txt(r["arquivo"]) or "texto colado"])
    w.writerow(["Leituras no arquivo", r["leitura"]["linhas"]])
    w.writerow(["Leituras no filtro", f["visiveis"]])
    w.writerow(["Período", _dh(f["primeira"]), _dh(f["ultima"])])
    w.writerow(["Filtro", f"dias {f['de'] or 'todos'} a {f['ate'] or 'todos'}",
                f"horas {f['hora_de'] or '00:00'} a {f['hora_ate'] or '23:59'}"])
    w.writerow(["Passo", r["passo"]["texto"] or ""])
    w.writerow(["Colunas"] + [f"{NOME[s]} = {_txt(esc[s]) if esc[s] else 'sem'}" for s in EXIBE])
    w.writerow([])
    series = [s for s in EXIBE_SERIES if s in r["resumo"]]
    R = r["resumo"]
    w.writerow(["Resumo"] + [NOME[s] for s in series])
    for rot, k in (("Leituras com valor", "leituras"), ("Média", "media"), ("Moda", "moda"), ("Máximo", "maximo"),
                   ("Mínimo", "minimo"), ("Contagem da moda", "contagem_moda"), ("Congelamentos", "congelamentos")):
        w.writerow([rot] + [_n(R[s].get(k)) for s in series])
    w.writerow(["Nº de gaps", R["gaps"]])
    if r["frequencia"]:
        w.writerow([])
        w.writerow(["Maior", "Frequência", "Frequência relativa"])
        for k in CLASSES:
            x = r["frequencia"][k]
            w.writerow([k, x["n"], x["texto"] or ""])
    w.writerow([])
    w.writerow(["Fora da faixa física (-50 a 1600 W/m²)", "Leituras no filtro", "Primeiro", "Último",
                "No arquivo inteiro"])
    for s in (x for x in EXIBE if x in r["fora_faixa"]):
        x = r["fora_faixa"][s]
        w.writerow([NOME[s], x["n"], _dh(x["primeiro"]), _dh(x["ultimo"]), x["n_arquivo"]])
    w.writerow([])
    w.writerow(["Buracos", "De", "Até", "Tamanho"])
    for j, g in enumerate(gaps, 1):
        w.writerow([j, _dh(g["de"]), _dh(g["ate"]), g["texto"]])
    w.writerow([])
    w.writerow(["Valores acumulados por dia"])
    sens = [s for s in EXIBE if esc[s]]
    w.writerow(["Dia"] + [f"{NOME[s]} (kWh/m²)" for s in sens] + ["Leituras"])
    for d in r["dias"]:
        w.writerow([f"{d['dia'][8:10]}/{d['dia'][5:7]}/{d['dia'][:4]}"] + [_n(d[s]) for s in sens] + [d["leituras"]])
    return b.getvalue()
