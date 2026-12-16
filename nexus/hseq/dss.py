"""DSS, o Diálogo Semanal de Segurança (Segurança · HSEQ, 14/12/2026): quem da operação participou de cada DSS, pelo
relatório de presença do Teams, e a aderência por mês, por equipe e por pessoa.

O pedido da Segurança (o mockup de 14/12/2026): a meta é 1 DSS por semana; cada pessoa participa individualmente e a
equipe mostra quantas das suas pessoas participaram; a liderança (supervisores, coordenadores e heads) numa linha
própria.

**O relatório do Teams** (`ler_relatorio`): UTF-16, separado por tabulação, em três seções ("1. Resumo", "2.
Participantes", "3. Atividades em Reunião"); só a 2 conta. As datas vêm no formato americano ("12/14/26, 7:34:18 AM",
na hora de Brasília de quem baixou) e a duração em texto ("28m 52s", "36m", "1h 2m"). No relatório real de 14/12/2026:
65 linhas, 17 sem e-mail, 10 com "(Não verificado)" no nome e 1 robô de anotações. O arquivo é lido na memória e
descartado: nome e e-mail do Teams nunca vão ao banco.

**O casamento com o cadastro** (`casar`), nesta ordem, sem chutar:
1. pelo e-mail (ou o UPN) contra o e-mail da ficha, pelo código (HMAC com a NEXUS_PESSOA_HMAC, o mesmo do login);
2. pelo nome, sem o " (Não verificado)", com a régua da Colaboradores (`documentacao.casar`: o nome completo, ou o
   primeiro e o último quando o Teams traz 3 nomes ou mais e só uma ficha serve);
3. pela associação gravada (o nome do Teams só como HMAC → `pessoa_id`), que quem carrega faz na conferência;
4. o resto fica em "Não casaram", com a escolha da pessoa. Robô (sem e-mail e com "notes", "bot" ou "read.ai" no nome)
   fica fora da conta.

**O livro `nexus_hseq_dss`** (no `catalogo.py` antes da 1ª gravação), só acrescenta:
- `fato_dss`: 1 linha = 1 DSS (a reunião), pela chave `dss_id` (o início + o título; o mesmo relatório duas vezes não
  duplica). O tema, o título e o nome de quem apresentou fora do cadastro vão cifrados (texto livre).
- `fato_presenca_dss`: 1 linha = 1 pessoa do cadastro num DSS, com os minutos e a função no Teams.
- `fato_apelido_teams`: 1 linha = 1 nome do Teams (só o HMAC) ligado a 1 `pessoa_id`; vale a última de cada nome.
Carregar de novo grava só as linhas novas (a pessoa associada depois entra na 2ª carga).

**As contas** (`mes`, `curva`):
- A base é a operação ativa do cadastro (a mesma da Colaboradores, sem os desligados). O cadastro guarda a data de
  admissão, mas NÃO a de desligamento: a base de um dia passado é o cadastro de hoje, sem quem foi admitido depois do
  DSS (o quadrado cinza). A curva diz isso ("base: cadastro de hoje").
- A meta é 1 DSS por semana, de segunda a domingo, pelo dia do DSS em Brasília. Dois DSS na mesma semana valem como um
  (a pessoa que entrou em qualquer um deles participou da semana): cada semana com DSS é uma "sessão".
- **Aderência do mês = presenças ÷ (pessoas da base × sessões do mês)**, contando só as casas em que a pessoa já tinha
  sido admitida. Exemplo: 4 sessões × 80 pessoas = 320 possíveis; 250 presenças = 78%. Nunca "ao menos um DSS no mês".
- Mês sem DSS é lacuna ("sem DSS"), nunca 0%.
- Equipe = a equipe da ficha, com a região de campo e o Supervisor de Campo dela. A liderança (vínculo de supervisor,
  coordenador ou gestor de contrato) fica na linha "Liderança"; "Sem equipe" é só a ficha da operação sem equipe.
"""
import hashlib
import hmac
import json
import re
import threading
import time
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path

from ..dados import fatos as D
from ..dados import livros
from . import decisoes as DEC
from . import documentacao as DOC

LIVRO, NOME_LIVRO = "nexus_hseq_dss", "Nexus · DSS, o Diálogo Semanal de Segurança"
ABA_DSS, ABA_PRES, ABA_APEL = "fato_dss", "fato_presenca_dss", "fato_apelido_teams"
CAB_DSS = ("dss_id", "data_id", "inicio", "duracao_min", "semana_id", "apresentador_pessoa_id", "apresentador_area",
           "origem", "carregado_em", "carregado_por_hmac", "dados_cifrados", "assinatura")
CAB_PRES = ("dss_id", "data_id", "pessoa_id", "minutos", "funcao_teams", "carregado_em")
CAB_APEL = ("apelido_hmac", "pessoa_id", "gravado_em", "gravado_por_hmac")
ABAS = ((ABA_DSS, CAB_DSS), (ABA_PRES, CAB_PRES), (ABA_APEL, CAB_APEL))

# A meta de aderência da linha do gráfico, em %. O mockup diz "meta 90% (a definir)": a Segurança ainda decide o número;
# mudou, muda aqui (a tela, o PDF e o Excel leem daqui).
META_ADERENCIA = 90
AREAS = ("SSO", "RH", "Liderança")
FUNCOES = ("Organizador", "Apresentador", "Participante")
TEMA_MAX = 120
MESES_MEDIA, MESES_CURVA = 6, 12
TTL_S = 60
ROTULO_APELIDO = b"nexus:hseq:dss-apelido"
ROTULO_ASSINATURA = b"nexus:hseq:dss"
NAO_VERIFICADO = re.compile(r"\s*\(\s*n[ãa]o verificado\s*\)\s*$", re.I)
ROBO = ("notes", "bot", "read.ai")
# os vínculos da liderança no cadastro (`esquema.VINCULOS`, o valor gravado e o rótulo da lista)
LIDERANCA = ("supervisor de campo", "coordenador de campo", "gestor de contrato", "supervisor", "supervisor (legado)",
             "gestor de contrato (supervisor pm)")
GRUPO_LIDERANCA, GRUPO_SEM_EQUIPE = "Liderança", "Sem equipe"
MESES_PT = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")
MESES_LONGO = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
               "novembro", "dezembro")
_TRAVA = threading.Lock()
_CACHE: dict = {}


class Recusada(DEC.Recusada):
    """Nada foi gravado: o texto diz por quê (a tela mostra)."""


def _txt(v) -> str:
    return " ".join(str(v or "").split())


def _int(v) -> int | None:
    try:
        return int(float(v)) if D._txt(v) else None
    except (TypeError, ValueError):
        return None


def _agora() -> datetime:
    """O relógio da tela (`visao._agora`, Brasília)."""
    from ..campo import visao
    return visao._agora()


def rotulo_mes(m: str, longo: bool = False) -> str:
    """"2026-12" → "dez/26" (ou "dezembro de 2026")."""
    a, n = int(m[:4]), int(m[5:7])
    return f"{MESES_LONGO[n - 1]} de {a}" if longo else f"{MESES_PT[n - 1]}/{str(a)[2:]}"


def mes_de(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def meses_ate(m: str, n: int) -> list[str]:
    """Os n meses que terminam em m, do mais velho para o mais novo."""
    a, mm = int(m[:4]), int(m[5:7])
    out = []
    for _ in range(n):
        out.append(f"{a:04d}-{mm:02d}")
        mm -= 1
        if not mm:
            a, mm = a - 1, 12
    return out[::-1]


def segunda(d: date) -> date:
    """A segunda-feira da semana do dia (a semana do DSS vai de segunda a domingo)."""
    return d - timedelta(days=d.weekday())


# ── o relatório do Teams ──────────────────────────────────────────────────────────────────────────────────────────
def _decodificar(conteudo: bytes) -> str:
    if conteudo[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return conteudo.decode("utf-16")
    if conteudo[:3] == b"\xef\xbb\xbf":
        return conteudo[3:].decode("utf-8")
    try:
        return conteudo.decode("utf-8")
    except UnicodeDecodeError:
        return conteudo.decode("utf-16")


def data_teams(texto) -> datetime | None:
    """"12/14/26, 7:34:18 AM" (mês/dia/ano, como o Teams em inglês escreve) → datetime; o que não for isso, None."""
    t = _txt(texto).replace(" ", " ")
    for fmt in ("%m/%d/%y, %I:%M:%S %p", "%m/%d/%Y, %I:%M:%S %p", "%m/%d/%y, %I:%M %p", "%m/%d/%Y, %I:%M %p",
                "%m/%d/%y, %H:%M:%S", "%m/%d/%Y, %H:%M:%S"):
        try:
            return datetime.strptime(t, fmt)
        except ValueError:
            continue
    return None


def minutos_teams(texto) -> float | None:
    """"28m 52s" → 28,9; "36m" → 36; "1h 2m 3s" → 62,1; "45s" → 0,8. Sem número, None."""
    t = _txt(texto).lower()
    partes = re.findall(r"(\d+(?:[.,]\d+)?)\s*(h|m|s)\b", t)
    if not partes:
        return None
    seg = sum(float(v.replace(",", ".")) * {"h": 3600, "m": 60, "s": 1}[u] for v, u in partes)
    return round(seg / 60, 1)


def nome_limpo(nome) -> str:
    """O nome do Teams sem o " (Não verificado)" do fim e sem espaço sobrando."""
    return _txt(NAO_VERIFICADO.sub("", _txt(nome)))


def e_robo(nome, email) -> bool:
    """Robô de anotações: sem e-mail e com "notes", "bot" ou "read.ai" no nome (o "read.ai meeting notes" de 14/12)."""
    n = _txt(nome).lower()
    return not _txt(email) and any(r in n for r in ROBO)


def _secoes(texto: str) -> dict:
    """{número da seção: [linhas]}: a seção começa na linha "N. Título" sozinha."""
    out, atual = {}, None
    for linha in texto.splitlines():
        cel = linha.split("\t")
        m = re.match(r"^\s*(\d)\.\s+\S", cel[0]) if len([c for c in cel if c.strip()]) == 1 else None
        if m:
            atual = int(m.group(1))
            out[atual] = []
            continue
        if atual is not None:
            out[atual].append(cel)
    return out


def _cab(s) -> str:
    return DOC._norm(s)


def ler_relatorio(conteudo: bytes) -> dict:
    """O relatório de presença do Teams lido na memória: {"titulo", "inicio" (datetime), "fim", "duracao_min",
    "participantes": [{nome, nome_limpo, verificado, entrada, minutos, email, upn, funcao, robo}]}. Recusada com o
    motivo quando não é o relatório do Teams."""
    try:
        texto = _decodificar(conteudo)
    except UnicodeDecodeError:
        raise Recusada("Não consegui ler o arquivo: use o relatório de presença do Teams (.csv), como ele baixa.") from None
    sec = _secoes(texto)
    if 2 not in sec:
        raise Recusada("O arquivo não tem a seção \"2. Participantes\" do relatório de presença do Teams.")
    resumo = {_cab(c[0]): _txt(c[1]) for c in sec.get(1, []) if len(c) >= 2 and _txt(c[0])}
    titulo = resumo.get("titulo da reuniao", "")
    inicio = data_teams(resumo.get("hora de inicio"))
    fim = data_teams(resumo.get("hora de termino"))
    linhas = [c for c in sec[2] if any(_txt(x) for x in c)]
    if not linhas:
        raise Recusada("A seção \"2. Participantes\" está vazia.")
    cab = [_cab(x) for x in linhas[0]]

    def col(*nomes):
        return next((cab.index(n) for n in nomes if n in cab), None)
    i_nome, i_ent = col("nome"), col("primeira entrada", "horario de entrada")
    i_dur, i_mail = col("duracao da reuniao", "duracao"), col("email", "e-mail")
    i_upn, i_fun = col("id do participante (upn)", "upn"), col("funcao")
    if i_nome is None:
        raise Recusada("A seção \"2. Participantes\" não tem a coluna Nome.")

    def cel(c, i):
        return _txt(c[i]) if i is not None and i < len(c) else ""
    parts = []
    for c in linhas[1:]:
        nome = cel(c, i_nome)
        if not nome:
            continue
        email = cel(c, i_mail).lower()
        parts.append({"nome": nome, "nome_limpo": nome_limpo(nome), "verificado": not NAO_VERIFICADO.search(nome),
                      "entrada": data_teams(cel(c, i_ent)), "minutos": minutos_teams(cel(c, i_dur)),
                      "email": email, "upn": cel(c, i_upn).lower(), "funcao": cel(c, i_fun),
                      "robo": e_robo(nome, email)})
    if inicio is None:      # o Resumo sem a hora: a 1ª entrada
        ents = [p["entrada"] for p in parts if p["entrada"]]
        inicio = min(ents) if ents else None
    if inicio is None:
        raise Recusada("Não achei a hora de início da reunião no relatório (Resumo, \"Hora de início\").")
    dur = round((fim - inicio).total_seconds() / 60, 1) if fim and fim > inicio else minutos_teams(
        resumo.get("duracao da reuniao"))
    return {"titulo": titulo, "inicio": inicio, "fim": fim, "duracao_min": dur, "participantes": parts}


def dss_id(inicio: datetime, titulo: str) -> str:
    """A identidade do DSS: o início (ao segundo) + o título. O mesmo relatório carregado duas vezes dá a mesma."""
    base = f"{inicio:%Y-%m-%dT%H:%M:%S}|{DOC._norm(titulo)}"
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:20]


# ── as pessoas do cadastro ────────────────────────────────────────────────────────────────────────────────────────
def _data_cadastro(v) -> date | None:
    t = _txt(v)
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(t[:19] if "T" in t else t[:10], fmt).date()
        except ValueError:
            continue
    return None


def lideranca(vinculo) -> bool:
    return _txt(vinculo).lower() in LIDERANCA


def montar_pessoas(pessoas_cru: list, equipes_cru: list, regioes_cru: list, chave_cadastro, chave_hmac) -> list[dict]:
    """Uma linha por ficha não excluída: {pessoa_id, nome, nome_padrao, com_nome, codigo_email (HMAC do e-mail; o e-mail
    não sai daqui), admissao, vinculo, equipe, regiao, supervisor, grupo, lideranca, desligado}. Sem a chave do cadastro,
    sem nome nem e-mail (nada casa pelo nome nem pelo e-mail)."""
    from ..cadastro.ligacao_campo import codigo_da_pessoa
    cofre = None
    if chave_cadastro:
        from ..cadastro.cifra import Cofre
        cofre = Cofre(chave_cadastro)
    segredos = {}
    for p in pessoas_cru:
        pid = D._id(p.get("pessoa_id"))
        if not pid or not cofre or not p.get("sensivel_cifrado"):
            continue
        try:
            segredos[pid] = json.loads(cofre.decifrar(p["sensivel_cifrado"], f"banco/pessoas/{pid}"))
        except Exception:  # noqa: BLE001 — cifra de outra chave: a pessoa fica sem nome
            continue
    nomes = {pid: _txt(s.get("nome") or s.get("nome_padrao")) for pid, s in segredos.items()}
    regioes = {D._id(r.get("regiao_campo_id")): r for r in regioes_cru
               if D._id(r.get("regiao_campo_id")) and _txt(r.get("excluido")).lower() != "sim"}
    equipes = {D._id(e.get("equipe_id")): e for e in equipes_cru if D._id(e.get("equipe_id"))}
    out = []
    for p in pessoas_cru:
        pid = D._id(p.get("pessoa_id"))
        if not pid or _txt(p.get("excluido")).lower() == "sim":
            continue
        s = segredos.get(pid) or {}
        e = equipes.get(D._id(p.get("equipe_id"))) or {}
        r = regioes.get(D._id(e.get("regiao_campo_id"))) or {}
        sup = D._id(r.get("supervisor_campo_id"))
        lid = lideranca(p.get("vinculo"))
        equipe = _txt(e.get("nome"))
        grupo = GRUPO_LIDERANCA if lid else (equipe or GRUPO_SEM_EQUIPE)
        out.append({"pessoa_id": pid, "nome": nomes.get(pid) or f"Pessoa {pid}", "com_nome": bool(nomes.get(pid)),
                    "nome_padrao": _txt(s.get("nome_padrao")),
                    "codigo_email": codigo_da_pessoa(chave_hmac, s.get("email")) if s.get("email") else None,
                    "admissao": _data_cadastro(s.get("data_admissao")), "vinculo": _txt(p.get("vinculo")),
                    "equipe": "" if lid else equipe, "regiao": "" if lid else _txt(r.get("nome")),
                    "supervisor": "" if lid else (nomes.get(sup, "") if sup else ""),
                    "grupo": grupo, "lideranca": lid,
                    "desligado": _txt(p.get("status")).lower() == "desligado"})
    out.sort(key=lambda x: (not x["com_nome"], DOC._norm(x["nome"]), x["pessoa_id"]))
    return out


def pessoas():
    """As pessoas do cadastro (`montar_pessoas`), pelo banco, cópia de 5 min (`visao._ler`)."""
    from ..campo import visao

    def calcular():
        from flask import current_app
        cfg = current_app.config
        lista = montar_pessoas(visao._livro("cadastro_nexus", "pessoas"), visao._livro("cadastro_nexus", "equipes"),
                               visao._livro("cadastro_nexus", "regioes_campo"), cfg.get("NEXUS_CHAVE_CADASTRO"),
                               cfg.get("NEXUS_PESSOA_HMAC"))
        return {"pessoas": lista, "sem_chave": not cfg.get("NEXUS_CHAVE_CADASTRO")}
    return visao._ler(("hseq_dss_pessoas",), calcular)


# ── o casamento ───────────────────────────────────────────────────────────────────────────────────────────────────
def apelido_hmac(chave_base, nome) -> str | None:
    """O nome do Teams como código (HMAC com a chave derivada da NEXUS_PESSOA_HMAC): é só isso que vai ao banco."""
    base = _txt(chave_base)
    n = DOC._norm(nome_limpo(nome))
    if not base or not n:
        return None
    chave = hmac.new(base.encode("utf-8"), ROTULO_APELIDO, hashlib.sha256).digest()
    return hmac.new(chave, n.encode("utf-8"), hashlib.sha256).hexdigest()[:32]


def _indice(lista: list) -> tuple[dict, dict]:
    """O índice de nomes da Colaboradores, com o nome e o nome padrão de cada ficha, sem contar a mesma ficha duas
    vezes (senão ela ficaria "de mais de uma ficha")."""
    completo, curto = {}, {}
    for p in lista:
        if not p.get("com_nome"):
            continue
        for nome in {p["nome"], p.get("nome_padrao") or ""}:
            n = DOC._norm(DOC.nome_da_pessoa(nome))
            if not n:
                continue
            completo.setdefault(n, set()).add(p["pessoa_id"])
            partes = n.split()
            if len(partes) >= 2:
                curto.setdefault(f"{partes[0]} {partes[-1]}", set()).add(p["pessoa_id"])
    return ({k: sorted(v) for k, v in completo.items()}, {k: sorted(v) for k, v in curto.items()})


def casar(rel: dict, lista: list, apelidos: dict, chave_hmac) -> dict:
    """Cada participante com a pessoa do cadastro: {"casados": [participante + pessoa_id, como], "nao_casaram":
    [participante + motivo], "robos": [participante]}. Na ordem: o e-mail (ou o UPN) pelo código, o nome, a associação
    gravada. Nunca chuta."""
    from ..cadastro.ligacao_campo import codigo_da_pessoa
    por_codigo = {}
    for p in lista:
        if p.get("codigo_email"):
            por_codigo.setdefault(p["codigo_email"], set()).add(p["pessoa_id"])
    indice = _indice(lista)
    casados, nao, robos = [], [], []
    for x in rel["participantes"]:
        if x["robo"]:
            robos.append(x)
            continue
        pid, como = None, ""
        for em in (x["email"], x["upn"]):
            ids = por_codigo.get(codigo_da_pessoa(chave_hmac, em)) if em and "@" in em else None
            if ids and len(ids) == 1:
                pid, como = next(iter(ids)), "e-mail"
                break
        motivo = ""
        if not pid:
            pid, motivo = DOC.casar(x["nome_limpo"], indice)
            como = motivo if pid else ""
        if not pid:
            a = apelidos.get(apelido_hmac(chave_hmac, x["nome_limpo"]) or "")
            if a:
                pid, como = a, "associação"
        if pid:
            casados.append(dict(x, pessoa_id=pid, como=como))
        else:
            nao.append(dict(x, motivo=motivo or "não está no cadastro"))
    return {"casados": casados, "nao_casaram": nao, "robos": robos}


def apresentador_sugerido(casamento: dict) -> dict:
    """A pessoa com a função "Apresentador" no Teams (casada com o cadastro ou não); sem ela, vazio."""
    for x in casamento["casados"] + casamento["nao_casaram"]:
        if _txt(x.get("funcao")).lower() == "apresentador":
            return {"pessoa_id": x.get("pessoa_id"), "nome": x["nome_limpo"]}
    return {}


# ── ler o livro ───────────────────────────────────────────────────────────────────────────────────────────────────
def _arquivo_local(cfg) -> Path | None:
    p = cfg.get("NEXUS_HSEQ_DSS_ARQUIVO")
    return Path(p) if p else None


def _ler_cru(cfg) -> dict:
    """{aba: [linhas]}. Livro que ainda não existe = vazio; erro de leitura sobe. Teste sem o arquivo nunca vai à rede."""
    loc = _arquivo_local(cfg)
    vazio = {a: [] for a, _ in ABAS}
    if loc is not None:
        try:
            j = json.loads(loc.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return vazio
        return {a: [dict(x) for x in j.get(a) or []] for a, _ in ABAS}
    if cfg.get("TESTING"):
        return vazio
    from ..pcm.motivos import _banco
    base, sessao = _banco(cfg)
    a = livros.abas_conferidas(base, sessao, LIVRO, tuple(x for x, _ in ABAS))   # "não li" não vira "nenhum DSS"
    return {aba: (list(livros._linhas(base, sessao, a[aba])) if aba in a else []) for aba, _ in ABAS}


def ler(cfg, forcar: bool = False) -> dict:
    """{"cru", "erro", "lido_em"}, guardado por 1 minuto. Leitura que falha devolve a última boa com o erro."""
    chave = str(_arquivo_local(cfg) or "banco")
    g = _CACHE.get(chave)
    if g and not forcar and time.time() - g["lido_em"] < TTL_S:
        return g
    try:
        cru = _ler_cru(cfg)
    except Exception as ex:  # noqa: BLE001 — banco fora, rede: a tela diz
        erro = f"{type(ex).__name__}: {str(ex)[:160]}"
        return dict(g, erro=erro, velha=True) if g else {"cru": {a: [] for a, _ in ABAS}, "erro": erro,
                                                          "lido_em": None}
    g = _CACHE[chave] = {"cru": cru, "erro": "", "lido_em": time.time()}
    return g


def limpar() -> None:
    _CACHE.clear()


def apelidos(est: dict) -> dict:
    """{apelido_hmac: pessoa_id}: vale a última associação de cada nome."""
    out = {}
    for x in sorted(est["cru"][ABA_APEL], key=lambda r: D._txt(r.get("gravado_em"))):
        pid = _int(x.get("pessoa_id"))
        if D._txt(x.get("apelido_hmac")) and pid:
            out[D._txt(x["apelido_hmac"])] = pid
    return out


def _ctx(did: str) -> str:
    return f"hseq/dss/{did}"


def lista_dss(cfg, est: dict, nomes: dict | None = None) -> list[dict]:
    """Os DSS decifrados, do mais velho para o mais novo: {id, inicio, dia, semana, mes, duracao_min, tema, titulo,
    apresentador (nome), apresentador_pessoa_id, area, presentes {pessoa_id: minutos}, funcoes {pessoa_id: função}}."""
    cofre = DEC._cofre(cfg)
    nomes = nomes or {}
    pres = {}
    for p in est["cru"][ABA_PRES]:
        did, pid = D._txt(p.get("dss_id")), _int(p.get("pessoa_id"))
        if did and pid:
            g = pres.setdefault(did, ({}, {}))
            g[0][pid] = (g[0].get(pid) or 0) + (float(p.get("minutos") or 0) if D._txt(p.get("minutos")) else 0)
            g[1][pid] = D._txt(p.get("funcao_teams"))
    out, vistos = [], set()
    for x in est["cru"][ABA_DSS]:
        did = D._txt(x.get("dss_id"))
        if not did or did in vistos:
            continue
        vistos.add(did)
        try:
            ini = datetime.fromisoformat(D._txt(x.get("inicio")))
        except ValueError:
            continue
        dados = DEC._decifrar(cofre, x, _ctx(did))
        apid = _int(x.get("apresentador_pessoa_id"))
        p, f = pres.get(did, ({}, {}))
        out.append({"id": did, "inicio": ini, "dia": ini.date(), "semana": segunda(ini.date()), "mes": mes_de(ini.date()),
                    "duracao_min": float(x["duracao_min"]) if D._txt(x.get("duracao_min")) else None,
                    "tema": dados.get("tema", ""), "titulo": dados.get("titulo", ""),
                    "apresentador": nomes.get(apid) or dados.get("apresentador", "") if apid else dados.get(
                        "apresentador", ""),
                    "apresentador_pessoa_id": apid, "area": D._txt(x.get("apresentador_area")), "presentes": p,
                    "funcoes": f})
    return sorted(out, key=lambda d: d["inicio"])


# ── gravar ────────────────────────────────────────────────────────────────────────────────────────────────────────
def assinatura(linha: dict, chave_base) -> str:
    """HMAC-SHA256 em hex, com a chave derivada da NEXUS_PESSOA_HMAC, de "dss|dss_id|data_id|inicio|apresentador|área|
    carregado_em". Sem chave, ""."""
    base = _txt(chave_base)
    if not base:
        return ""
    chave = hmac.new(base.encode("utf-8"), ROTULO_ASSINATURA, hashlib.sha256).digest()
    partes = ("dss", linha.get("dss_id"), linha.get("data_id"), linha.get("inicio"), linha.get("apresentador_pessoa_id"),
              linha.get("apresentador_area"), linha.get("carregado_em"))
    return hmac.new(chave, "|".join(D._txt(p) for p in partes).encode("utf-8"), hashlib.sha256).hexdigest()


def _gravar_cru(cfg, cru: dict) -> None:
    vazio = (lambda v: None if v in ("", None) else v)      # noqa: E731
    tabelas = {aba: (list(cab), [[vazio(x.get(c)) for c in cab] for x in cru[aba]]) for aba, cab in ABAS}
    loc = _arquivo_local(cfg)
    if loc is not None:
        loc.parent.mkdir(parents=True, exist_ok=True)
        tmp = loc.with_suffix(".tmp")
        tmp.write_text(json.dumps({a: [dict(zip(cab, l)) for l in corpo] for a, (cab, corpo) in tabelas.items()},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(loc)
        return
    token = cfg.get("GRIDCO_SQL_TOKEN")
    if not token:
        raise Recusada("Este Nexus não tem a chave de gravação do banco (GRIDCO_SQL_TOKEN): nada foi gravado.")
    from ..pcm.motivos import _banco
    base, sessao = _banco(cfg)
    livros.publicar(LIVRO, NOME_LIVRO, tabelas, base=base, token=token, sessao=sessao)


def _ler_para_gravar(cfg) -> dict:
    try:
        return _ler_cru(cfg)
    except Exception as ex:  # noqa: BLE001
        raise Recusada(f"Não consegui ler o DSS no banco ({type(ex).__name__}): nada foi gravado, para não apagar o que "
                       "já está lá.") from ex


def _quem(cfg, usuario) -> tuple[str, str]:
    """O `decisoes._quem` com a recusa desta tela: as rotas do DSS pegam a `Recusada` daqui (a de lá viraria erro 500)."""
    try:
        return DEC._quem(cfg, usuario)
    except DEC.Recusada as e:
        raise Recusada(str(e)) from None


def _exige_chaves(cfg) -> None:
    if not _txt(cfg.get("NEXUS_PESSOA_HMAC")):
        raise Recusada("Este Nexus não tem a NEXUS_PESSOA_HMAC: sem ela nenhum e-mail casa e nada é gravado.")
    if DEC._cofre(cfg) is None:
        raise Recusada("Este Nexus não tem a chave do cadastro (NEXUS_CHAVE_CADASTRO): o tema vai cifrado, e sem ela "
                       "nada é gravado.")


def a_gravar(est_cru: dict, rel: dict, casamento: dict) -> dict:
    """O que a gravação acrescentaria, sem gravar: {"novo_dss": bool, "presencas": [linhas novas]}. A pessoa que já está
    no DSS não entra de novo; a mesma pessoa duas vezes no relatório soma os minutos."""
    did = dss_id(rel["inicio"], rel["titulo"])
    existe = any(D._txt(x.get("dss_id")) == did for x in est_cru[ABA_DSS])
    ja = {_int(p.get("pessoa_id")) for p in est_cru[ABA_PRES] if D._txt(p.get("dss_id")) == did}
    novas = {}
    for x in casamento["casados"]:
        pid = x["pessoa_id"]
        if pid in ja:
            continue
        g = novas.setdefault(pid, {"dss_id": did, "data_id": int(rel["inicio"].strftime("%Y%m%d")), "pessoa_id": pid,
                                   "minutos": 0.0, "funcao_teams": ""})
        g["minutos"] = round(g["minutos"] + (x["minutos"] or 0), 1)
        if x["funcao"] in FUNCOES and (not g["funcao_teams"] or g["funcao_teams"] == "Participante"):
            g["funcao_teams"] = x["funcao"]
    return {"dss_id": did, "novo_dss": not existe, "presencas": list(novas.values())}


def gravar(cfg, rel: dict, casamento: dict, *, tema: str, apresentador_pessoa_id=None, apresentador_nome: str = "",
           area: str = "", usuario: dict | None, pode: bool) -> dict:
    """Grava o DSS (se ainda não existe) e as presenças novas. {"novo_dss", "presencas"}; Recusada com o motivo."""
    if not pode:
        raise Recusada("Só quem é da Segurança ou administrador carrega o DSS.")
    _exige_chaves(cfg)
    tema = _txt(tema)
    if len(tema) > TEMA_MAX:
        raise Recusada(f"O tema vai até {TEMA_MAX} letras.")
    if area and area not in AREAS:
        raise Recusada("A área de quem apresentou é SSO, RH ou Liderança.")
    codigo, quem = _quem(cfg, usuario)
    agora = _agora().isoformat(timespec="seconds")
    with _TRAVA:
        cru = _ler_para_gravar(cfg)
        g = a_gravar(cru, rel, casamento)
        if g["novo_dss"] and not tema:
            raise Recusada("Escreva o tema do DSS antes de gravar.")
        if not g["novo_dss"] and not g["presencas"]:
            return {"novo_dss": False, "presencas": 0}
        if g["novo_dss"]:
            apid = _int(apresentador_pessoa_id)
            dados = {k: v for k, v in {"tema": tema, "titulo": _txt(rel["titulo"]), "quem": quem,
                                       "apresentador": "" if apid else _txt(apresentador_nome)}.items() if v}
            linha = {"dss_id": g["dss_id"], "data_id": int(rel["inicio"].strftime("%Y%m%d")),
                     "inicio": rel["inicio"].isoformat(timespec="seconds"), "duracao_min": rel["duracao_min"],
                     "semana_id": int(segunda(rel["inicio"].date()).strftime("%Y%m%d")),
                     "apresentador_pessoa_id": apid or "", "apresentador_area": area, "origem": "teams",
                     "carregado_em": agora, "carregado_por_hmac": codigo,
                     "dados_cifrados": DEC._cofre(cfg).cifrar(json.dumps(dados, ensure_ascii=False), _ctx(g["dss_id"]))}
            linha["assinatura"] = assinatura(linha, cfg.get("NEXUS_PESSOA_HMAC"))
            cru[ABA_DSS] = cru[ABA_DSS] + [linha]
        cru[ABA_PRES] = cru[ABA_PRES] + [dict(p, carregado_em=agora) for p in g["presencas"]]
        _gravar_cru(cfg, cru)
        _CACHE[str(_arquivo_local(cfg) or "banco")] = {"cru": cru, "erro": "", "lido_em": time.time()}
    return {"novo_dss": g["novo_dss"], "presencas": len(g["presencas"])}


def associar(cfg, pares: list, *, usuario: dict | None, pode: bool) -> int:
    """Grava as associações [(nome do Teams, pessoa_id)]: o nome só como HMAC. Devolve quantas mudaram."""
    if not pode:
        raise Recusada("Só quem é da Segurança ou administrador associa nomes do Teams.")
    if not _txt(cfg.get("NEXUS_PESSOA_HMAC")):
        raise Recusada("Este Nexus não tem a NEXUS_PESSOA_HMAC: nada foi gravado.")
    codigo, _ = _quem(cfg, usuario)
    agora = _agora().isoformat(timespec="seconds")
    with _TRAVA:
        cru = _ler_para_gravar(cfg)
        atuais = apelidos({"cru": cru})
        novas = []
        for nome, pid in pares:
            h, pid = apelido_hmac(cfg.get("NEXUS_PESSOA_HMAC"), nome), _int(pid)
            if h and pid and atuais.get(h) != pid:
                atuais[h] = pid
                novas.append({"apelido_hmac": h, "pessoa_id": pid, "gravado_em": agora, "gravado_por_hmac": codigo})
        if not novas:
            return 0
        cru[ABA_APEL] = cru[ABA_APEL] + novas
        _gravar_cru(cfg, cru)
        _CACHE[str(_arquivo_local(cfg) or "banco")] = {"cru": cru, "erro": "", "lido_em": time.time()}
    return len(novas)


# ── as contas ─────────────────────────────────────────────────────────────────────────────────────────────────────
def sessoes(dss: list, mes: str) -> list[dict]:
    """As sessões do mês: uma por semana com DSS (dois DSS na mesma semana valem como um). {semana, dias, ultimo,
    dss, presentes (a união)}."""
    out = {}
    for d in dss:
        if d["mes"] != mes:
            continue
        s = out.setdefault(d["semana"], {"semana": d["semana"], "dias": [], "dss": [], "presentes": set()})
        s["dias"].append(d["dia"])
        s["dss"].append(d)
        s["presentes"] |= set(d["presentes"])
    for s in out.values():
        s["ultimo"] = max(s["dias"])
    return [out[k] for k in sorted(out)]


def _casa(p: dict, s: dict) -> str:
    """"antes" (admitida depois da sessão: cinza, fora da conta), "sim" ou "nao"."""
    if p.get("admissao") and p["admissao"] > s["ultimo"]:
        return "antes"
    return "sim" if p["pessoa_id"] in s["presentes"] else "nao"


def _soma(base: list, ss: list) -> tuple[int, int]:
    pres = poss = 0
    for p in base:
        for s in ss:
            c = _casa(p, s)
            if c != "antes":
                poss += 1
                pres += c == "sim"
    return pres, poss


def _pct(pres, poss):
    return round(100 * pres / poss) if poss else None


def semanas_do_mes(mes: str, hoje: date) -> int:
    """As semanas (de segunda a domingo) que tocam o mês até hoje: a meta de DSS do mês até agora."""
    a, m = int(mes[:4]), int(mes[5:7])
    ini = date(a, m, 1)
    fim = (date(a + (m == 12), m % 12 + 1, 1) - timedelta(days=1))
    fim = min(fim, hoje)
    if fim < ini:
        return 0
    return len({segunda(ini + timedelta(days=i)) for i in range((fim - ini).days + 1)})


def filtrar(lista: list, fl: dict) -> list:
    """A base da conta: ativos, com os filtros de região, equipe e supervisor (a liderança não tem nenhum dos três)."""
    return [p for p in lista if not p["desligado"]
            and (not fl.get("regiao") or p["regiao"] == fl["regiao"])
            and (not fl.get("equipe") or p["grupo"] == fl["equipe"])
            and (not fl.get("supervisor") or p["supervisor"] == fl["supervisor"])]


def aderencia(base: list, dss: list, mes: str) -> dict:
    """{mes, pct, presencas, possiveis, base, sessoes, dss}; pct None quando o mês não teve DSS (lacuna)."""
    ss = sessoes(dss, mes)
    pres, poss = _soma(base, ss)
    return {"mes": mes, "pct": _pct(pres, poss) if ss else None, "presencas": pres, "possiveis": poss,
            "base": len(base), "sessoes": len(ss), "dss": sum(len(s["dss"]) for s in ss)}


def mes(base: list, dss: list, m: str, hoje: date) -> dict:
    """As contas da tela para o mês m e a base filtrada: os números, as equipes, as pessoas e os DSS do mês."""
    ss = sessoes(dss, m)
    pres, poss = _soma(base, ss)
    meses6 = meses_ate(m, MESES_MEDIA)
    ss6 = [s for mm in meses6 for s in sessoes(dss, mm)]
    p6, q6 = _soma(base, ss6)
    # por pessoa: as casas do mês e a aderência de 6 meses
    gente = []
    for p in base:
        casas = [_casa(p, s) for s in ss]
        a6 = _soma([p], ss6)
        gente.append({**p, "casas": casas, "presencas": casas.count("sim"),
                      "possiveis": sum(c != "antes" for c in casas), "pct6": _pct(*a6), "possiveis6": a6[1]})
    faltaram = [g for g in gente if g["possiveis"] and not g["presencas"]]
    # por equipe (a liderança e o sem equipe também, mas só as equipes contam no "Equipes sem DSS")
    grupos = {}
    for g in gente:
        e = grupos.setdefault(g["grupo"], {"grupo": g["grupo"], "supervisor": g["supervisor"], "regiao": g["regiao"],
                                           "pessoas": 0, "participaram": 0, "presencas": 0, "possiveis": 0,
                                           "lideranca": g["grupo"] == GRUPO_LIDERANCA,
                                           "sem_equipe": g["grupo"] == GRUPO_SEM_EQUIPE})
        if g["possiveis"]:
            e["pessoas"] += 1
            e["participaram"] += bool(g["presencas"])
            e["presencas"] += g["presencas"]
            e["possiveis"] += g["possiveis"]
        e["supervisor"] = e["supervisor"] or g["supervisor"]
    for e in grupos.values():
        e["pct"] = _pct(e["presencas"], e["possiveis"])
        e["sem_dss"] = bool(ss) and e["pessoas"] > 0 and not e["participaram"]
    equipes = sorted((e for e in grupos.values() if not e["lideranca"] and e["pessoas"]),
                     key=lambda e: (e["pct"] if e["pct"] is not None else 101, e["grupo"].lower()))
    lid = grupos.get(GRUPO_LIDERANCA)
    gente.sort(key=lambda g: (not g["possiveis"], g["pct6"] if g["pct6"] is not None else 101,
                              g["presencas"], DOC._norm(g["nome"])))
    no_mes = [d for d in dss if d["mes"] == m]
    for d in no_mes:
        d["da_operacao"] = sum(1 for p in base if p["pessoa_id"] in d["presentes"])
    return {"mes": m, "sessoes": ss, "dss": no_mes, "pct": _pct(pres, poss) if ss else None, "presencas": pres,
            "possiveis": poss, "base": len(base), "faltaram": faltaram,
            "equipes": equipes, "lideranca": lid if lid and lid["pessoas"] else None,
            "equipes_sem_dss": [e for e in equipes if e["sem_dss"] and not e["sem_equipe"]],
            "n_equipes": sum(1 for e in equipes if not e["sem_equipe"]),
            "semanas": semanas_do_mes(m, hoje), "media6": _pct(p6, q6) if ss6 else None,
            "meses6_com_dss": sum(1 for mm in meses6 if sessoes(dss, mm)),
            "pessoas": gente}


def curva(base: list, dss: list, m: str, n: int = MESES_CURVA) -> list[dict]:
    """A aderência dos n meses que terminam em m (o mais velho primeiro); o mês sem DSS vem com pct None (lacuna)."""
    return [aderencia(base, dss, mm) for mm in meses_ate(m, n)]


def curva_equipes(base: list, dss: list, m: str, limite: int = 6, n: int = MESES_CURVA) -> list[dict]:
    """Para o "comparar equipes": as equipes da base (as de pior aderência no período primeiro, até `limite`), cada uma
    com a curva dela."""
    grupos = {}
    for p in base:
        if not p["lideranca"] and p["grupo"] != GRUPO_SEM_EQUIPE:
            grupos.setdefault(p["grupo"], []).append(p)
    meses = meses_ate(m, n)
    ss = [s for mm in meses for s in sessoes(dss, mm)]
    ordem = sorted(grupos, key=lambda g: (_pct(*_soma(grupos[g], ss)) or 0, g.lower()))
    return [{"grupo": g, "pontos": [aderencia(grupos[g], dss, mm) for mm in meses]} for g in ordem[:limite]]


def grafico(pontos: list, series: list | None = None, largura: int = 720, altura: int = 240) -> dict:
    """As medidas do SVG da curva (desenhado no template, as cores pelas classes do `hseq.css`): a escala de 0 a 100%,
    a linha da meta, os pontos de cada mês e os trechos da linha (a lacuna corta a linha e ganha o "sem DSS")."""
    esq, dir_, topo, base = 36, 12, 14, altura - 30
    n = max(1, len(pontos))
    passo = (largura - esq - dir_) / max(1, n - 1) if n > 1 else 0

    def y(v):
        return round(base - (base - topo) * v / 100, 1)

    def linha(ps):
        trechos, atual = [], []
        for i, p in enumerate(ps):
            if p["pct"] is None:
                if atual:
                    trechos.append(atual)
                atual = []
                continue
            atual.append((round(esq + passo * i, 1), y(p["pct"])))
        if atual:
            trechos.append(atual)
        return [" ".join(f"{a},{b}" for a, b in t) for t in trechos]
    marcados = [dict(p, x=round(esq + passo * i, 1), y=None if p["pct"] is None else y(p["pct"]),
                     rotulo=rotulo_mes(p["mes"])) for i, p in enumerate(pontos)]
    return {"largura": largura, "altura": altura, "esq": esq, "base": base, "topo": topo, "dir": largura - dir_,
            "pontos": marcados, "trechos": linha(pontos), "meta": META_ADERENCIA, "y_meta": y(META_ADERENCIA),
            "marcas": [{"v": v, "y": y(v)} for v in (0, 25, 50, 75, 100)],
            "series": [{"grupo": s["grupo"], "trechos": linha(s["pontos"]), "n": i}
                       for i, s in enumerate(series or [])]}


def mes_valido(texto, padrao: str) -> str:
    t = _txt(texto)
    return t if re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", t) else padrao


def opcoes(lista: list) -> dict:
    """As listas dos filtros (região, equipe, supervisor), da base ativa."""
    ativos = [p for p in lista if not p["desligado"]]
    return {"regiao": sorted({p["regiao"] for p in ativos if p["regiao"]}, key=str.lower),
            "equipe": sorted({p["grupo"] for p in ativos if p["grupo"]}, key=lambda g: (g in (GRUPO_LIDERANCA,
                                                                                              GRUPO_SEM_EQUIPE), g.lower())),
            "supervisor": sorted({p["supervisor"] for p in ativos if p["supervisor"]}, key=str.lower)}


def sem_acento(s) -> str:
    return unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
