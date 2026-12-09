# -*- coding: utf-8 -*-
"""O BD_Performance e o BD_Thopen lidos do banco (API db_performace) para a tela Coletas, com a MESMA cara do BD lido do
Excel pelo Conversor (`nucleo.BD`): `abas()`, `aba(nome)` -> `AbaBD`, `estilos()`, `lido_em`, `fechar()`.

Levi, 11/11/2026: "a ideia seria criar um campo chamado 'Coletas' que faz a mesma coisa que faz nas coletas só que lá no
nexus, ficaria mais fácil para todo mundo, e leria direto do PG!". O que o banco tem e o que não tem:

- tem: o número da linha no Excel (`row_number`), o cabeçalho, os valores e a hora da última subida (`updated_at`). É o
  que a montagem precisa para dizer "cole na célula C123" e não cobrir dado.
- NÃO tem fórmula nem cor: o `sync_gridco_api.py` da coleta sobe só valores (decisão de 27/08/2026). Sem saber quais
  células são fórmula, o Conversor escreveria por cima do IPOA da Vitesse (= Hortina) e partiria o bloco no lugar errado
  (a Nova Iguaçu tem a Energia digitada até 08/11 e fórmula de tabela a partir de 09/11: a marca é POR CÉLULA). A escolha
  do Levi (11/11/2026, "Aceito também sua recomendação"): a coleta sobe, na MESMA subida, o livro `bd_formulas` com as
  células que são fórmula e a lista de abas do Excel. **A tela lê SEMPRE o BD do banco, nunca uma cópia em Excel** (Levi,
  09/12/2026: "eu quero que ele leia o BD Performance e o BD Thopen que a gente sobe no PG, não uma cópia do Excel"). O
  mapa de outra subida (nem toda subida leva o mapa: a de 09/12 01:09 subiu o BD e o mapa ficou no de 08/12 16:48, e a
  tela mandou soltar o Excel) vale assim mesmo: a coluna que era fórmula até o fim da aba segue fórmula nas linhas que
  entraram depois dele (`_estende_o_fim`). Só sem mapa nenhum, ou com um ilegível, o BD do banco não é usado.
- as abas renomeadas no Excel ficam velhas no banco (o replace=true só troca as abas que sobem: "Vitesse", "Carosa",
  "Salvales", "Hortina" e "SunPower" pararam em 30/09/2026 e hoje são "Quixadá 2 (Vitesse)" etc.). Vale só a aba que
  está na lista de abas da última subida (`abas_<bd>` do `bd_formulas`).
- a cor (o amarelo do valor digitado à mão, o vermelho de falta) não sobe: a planilha de colar sai sem ela. A regra de
  não cobrir dado olha o valor, não a cor.

O mapa vem em TRECHOS (16/11/2026): 1 linha por trecho de células com fórmula seguidas na mesma coluna (aba, coluna,
linha_de, linha_ate). Os dois BDs têm 167 mil células com fórmula, que cabem em ~1.400 trechos (Excel de 16/11). Quem
escreve é o `src/mapa_formulas.py` da coleta: mudou o formato lá, muda aqui. O texto guardado é o da 1ª célula do
trecho, porque o Conversor só pergunta SE a célula é fórmula (`nucleo.formula`), nunca qual.
"""
import datetime as dt
import threading
import time

from . import motor  # noqa: F401 — põe o motor no caminho como `conversor` (ver o __init__)
from conversor.nucleo import BD_PERFORMANCE, BD_THOPEN, AbaBD  # noqa: E402

CHAVE = {BD_PERFORMANCE: "bd_performance", BD_THOPEN: "bd_thopen"}
LIVRO_FORMULAS = "bd_formulas"
CAB_FORMULAS = ("aba", "coluna", "linha_de", "linha_ate", "cabecalho", "formula", "subida_em")
CAB_ABAS = ("aba", "linhas", "colunas", "subida_em")
# o mapa sobe na mesma rodada do BD, minutos depois dele (o BD primeiro): mais velho que isto = é de outra subida, e as
# linhas novas desde ele herdam a fórmula do fim da coluna (`_estende_o_fim`)
FOLGA_MAPA_S = 30 * 60
ATE_O_FIM = 10 ** 7                             # "até a última linha": a coluna de fórmula de tabela que desce sozinha
PAGINA = 1000
VALE_S = 600                    # a leitura do banco vale 10 min se o updated_at não mudou


def aba_formulas(destino):
    return "formulas_" + CHAVE[destino]


def aba_abas(destino):
    return "abas_" + CHAVE[destino]


class SemMapa(Exception):
    """O BD do banco não pode ser usado: falta o mapa de fórmulas desta subida."""


def _quando(txt):
    """O `updated_at` da API ("2026-11-11T12:45:59.514480-03:00") na hora de Brasília, sem fuso; None se não der."""
    if not txt:
        return None
    try:
        d = dt.datetime.fromisoformat(str(txt).replace("Z", "+00:00"))
    except ValueError:
        return None
    if d.tzinfo is not None:
        d = d.astimezone(dt.timezone(dt.timedelta(hours=-3))).replace(tzinfo=None)
    return d


def _data(v):
    """A coluna Data vem do banco como texto ISO; o Conversor espera a data do openpyxl (datetime)."""
    if isinstance(v, str) and len(v) >= 10 and v[4] == "-" and v[7] == "-":
        try:
            return dt.datetime.fromisoformat(v[:19] if "T" in v else v[:10])
        except ValueError:
            return v
    return v


def _int(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


class Banco:
    """As leituras cruas da API (uma sessão requests). Separado para o teste dublar a API sem rede."""

    def __init__(self, base, sessao):
        self.base, self.s = base.rstrip("/"), sessao

    def livros(self):
        r = self.s.get(f"{self.base}/api/workbooks", timeout=60)
        r.raise_for_status()
        return {w.get("key"): w for w in r.json()}

    def abas(self):
        r = self.s.get(f"{self.base}/api/sheets", timeout=60)
        r.raise_for_status()
        out = {}
        for x in r.json():
            out.setdefault(x.get("workbook_key"), {})[x["sheet_name"]] = x
        return out

    def linhas(self, sid):
        """[{row_number, headers, values}] da aba inteira, na ordem do banco."""
        out, offset = [], 0
        while True:
            r = self.s.get(f"{self.base}/api/sheets/{sid}/rows", params={"limit": PAGINA, "offset": offset}, timeout=90)
            r.raise_for_status()
            j = r.json()
            rows = j.get("rows", j) if isinstance(j, dict) else j
            out += rows
            if len(rows) < PAGINA:
                return out
            offset += PAGINA


def _dicts(rows):
    return [dict(zip(x.get("headers") or [], x.get("values") or [])) for x in rows]


def _estende_o_fim(trechos, linhas_no_mapa):
    """O mapa de outra subida: o trecho que chega ao fim da aba (o último das fórmulas dela, e no fim das linhas que a aba
    tinha quando o mapa foi lido) vale até a última linha. É a fórmula de tabela que desce sozinha a cada dia novo (a
    Energia Produzida `=SUM(T_...[[#This Row],...])`): sem isto, o dia que entrou depois do mapa sairia como valor e o
    bloco colaria por cima da soma. A coluna cuja fórmula parou antes do fim (o IPOA da Salvales = Carosa de 21 a 25/10)
    não se estende: a linha nova dela é valor."""
    if not trechos:
        return trechos
    fundo = max(ate for _, _, ate, _ in trechos)
    if fundo < linhas_no_mapa - 1:               # as fórmulas param antes do fim da aba: nada desce sozinho
        return trechos
    return [(j, de, ATE_O_FIM if ate == fundo else ate, f) for j, de, ate, f in trechos]


class BDdoBanco:
    """Um BD (BD_Performance ou BD_Thopen) lido do banco, com as fórmulas do `bd_formulas` por cima dos valores."""

    def __init__(self, destino, banco, livros=None, abas=None, so_valores=False):
        self.destino = destino
        self._b = banco
        chave = CHAVE[destino]
        livros = livros if livros is not None else banco.livros()
        abas = abas if abas is not None else banco.abas()
        w = livros.get(chave)
        if not w:
            raise LookupError(f"o banco não tem o livro {chave}")
        self.lido_em = _quando(w.get("updated_at") or w.get("atualizado_em")) or dt.datetime.now()
        self.subida_txt = w.get("updated_at") or w.get("atualizado_em")
        self.caminho = f"banco · {chave}"
        self._sheets = abas.get(chave) or {}
        if so_valores:
            # só para LER o valor (o mural de baixa performance, Conversor 1.0.11): sem colar nada, a fórmula não
            # importa e o valor que subiu é o que vale. Sem o mapa não há a lista de abas do Excel: entram todas (a aba
            # velha, renomeada, parou em 30/09 e não tem dia no mês pedido)
            self.mapa_em, self._lista, self._formulas, self._abas, self.velhas = None, list(self._sheets), {}, {}, []
            self.mapa_velho = False
            return
        mapa = abas.get(LIVRO_FORMULAS) or {}
        sf, sa = mapa.get(aba_formulas(destino)), mapa.get(aba_abas(destino))
        if not sf or not sa:
            # o detalhe técnico (o livro bd_formulas e as abas dele) mora no CLAUDE.md: a tela diz o que fazer
            raise SemMapa(f"o banco ainda não tem o mapa de fórmulas do {destino}, que sobe com a coleta. Sem ele, a "
                          f"tela poderia escrever por cima de uma fórmula: solte o {destino} em Excel junto com os "
                          f"arquivos (ou clique no botão do {destino}).")
        lista = _dicts(banco.linhas(sa["id"]))
        quando = max((_quando(x.get("subida_em")) for x in lista if _quando(x.get("subida_em"))), default=None)
        self.mapa_em = quando
        # mapa de outra subida (ou sem hora): vale, com o fim de cada coluna estendido às linhas que entraram depois
        self.mapa_velho = quando is None or (self.lido_em - quando).total_seconds() > FOLGA_MAPA_S
        self._lista = [str(x.get("aba") or "").strip() for x in lista if str(x.get("aba") or "").strip()]
        self._formulas = {}                     # aba -> [(coluna 0-based, linha_de, linha_ate, "=texto")]
        linhas_mapa = _dicts(banco.linhas(sf["id"]))
        for x in linhas_mapa:
            col, de, ate = _int(x.get("coluna")), _int(x.get("linha_de")), _int(x.get("linha_ate"))
            f = str(x.get("formula") or "").strip()
            if col and de:
                # a coleta grava o texto sem o "=" (no .xlsx do mapa, "=..." viraria fórmula de verdade e chegaria vazio)
                self._formulas.setdefault(str(x.get("aba") or "").strip(), []).append(
                    (col - 1, de, max(de, ate or de), "=" + (f[1:] if f.startswith("=") else (f or "?"))))
        if not self._formulas:
            # mapa sem nenhum trecho legível (outro formato, ou vazio): ler o BD assim seria ler SEM proteção nenhuma,
            # o pior caso (o valor parado colado por cima da soma dos inversores). Os dois BDs têm milhares de fórmulas
            raise SemMapa(f"o mapa de fórmulas do {destino} no banco veio sem nenhum trecho legível "
                          f"({len(linhas_mapa)} linha(s)). Solte o {destino} em Excel junto com os arquivos.")
        if self.mapa_velho:
            linhas_no_mapa = {str(x.get("aba") or "").strip(): _int(x.get("linhas")) or 0 for x in lista}
            self._formulas = {a: _estende_o_fim(ts, linhas_no_mapa.get(a, 0)) for a, ts in self._formulas.items()}
        self._abas = {}
        self.velhas = sorted(a for a in self._sheets if a not in set(self._lista))

    def abas(self):
        """As abas do Excel na última subida (as velhas, que ficaram no banco depois de renomeadas, não contam)."""
        return [a for a in self._lista if a in self._sheets]

    def aba(self, nome):
        if nome in self._abas:
            return self._abas[nome]
        if nome not in self.abas():
            return None
        sh = self._sheets[nome]
        rows = self._b.linhas(sh["id"])
        cab = None
        linhas = {}
        for x in rows:
            if cab is None:
                cab = [str(h).strip() if h is not None else "" for h in (x.get("headers") or [])]
            vals = list(x.get("values") or [])
            n = _int(x.get("row_number"))
            if n is None:
                continue
            linhas[n] = vals
        hr = _int(sh.get("header_row")) or (min(linhas) - 1 if linhas else 1)
        if cab is None or not any(c.lower() == "data" for c in cab):
            self._abas[nome] = None
            return None
        idata = [c.lower() for c in cab].index("data")
        for j, de, ate, f in self._formulas.get(nome) or ():
            # pelas linhas que o banco tem (a linha 100% vazia não sobe, limpeza B do sync): o trecho estendido vai até
            # ATE_O_FIM, e um range até lá seriam 10 milhões de voltas por trecho
            for ln in (range(de, ate + 1) if ate - de < len(linhas) else sorted(linhas)):
                if not de <= ln <= ate:
                    continue
                v = linhas.get(ln)
                if v is None:
                    continue
                if j >= len(v):
                    v += [None] * (j + 1 - len(v))
                v[j] = f
        final = {}
        for n, v in linhas.items():
            if idata < len(v):
                v[idata] = _data(v[idata])
            final[n] = tuple(v)
        a = AbaBD(nome, hr, cab, final)
        self._abas[nome] = a
        return a

    def estilos(self, nome, r1, r2, c1, c2):
        return {}                                   # a cor não sobe ao banco: a planilha sai sem ela (ver o topo)

    def fechar(self):
        self._abas.clear()


# A leitura do banco é a mesma para todo mundo até a próxima subida: uma por (BD, updated_at), guardada 10 min
_GUARDA = {}
_TRAVA = threading.Lock()


def bd_do_banco(destino, banco):
    """(BDdoBanco ou None, erro em texto ou None). O mesmo objeto serve a todas as sessões enquanto a subida não muda."""
    try:
        livros, abas = banco.livros(), banco.abas()
    except Exception as e:                                   # noqa: BLE001 — banco fora: a tela diz
        return None, f"o banco não respondeu ({type(e).__name__})"
    w = livros.get(CHAVE[destino]) or {}
    marca = (destino, w.get("updated_at"), ((abas.get(LIVRO_FORMULAS) or {}).get(aba_abas(destino)) or {}).get("id"))
    with _TRAVA:
        g = _GUARDA.get(destino)
        if g and g[0] == marca and time.time() - g[1] < VALE_S:
            return g[2], g[3]
    try:
        bd, erro = BDdoBanco(destino, banco, livros, abas), None
    except SemMapa as e:
        bd, erro = None, str(e)
    except LookupError as e:
        bd, erro = None, str(e)
    except Exception as e:                                   # noqa: BLE001
        bd, erro = None, f"não consegui ler o {destino} do banco ({type(e).__name__}: {e})"
    with _TRAVA:
        _GUARDA[destino] = (marca, time.time(), bd, erro)
    return bd, erro
