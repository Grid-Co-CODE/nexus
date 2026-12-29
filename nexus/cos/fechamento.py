"""Fechamento do mês (29/12/2026): o que falta corrigir nas ocorrências da Ronda COS antes de a disponibilidade congelar.

Por quê: a conferência era feita no computador de uma pessoa só, com um script de leitura (`paradas.ps1`, a habilidade
"demandas do COS"). Ela saiu de licença, e quem cobre precisava da chave da Ronda COS no próprio PC. O Nexus já lê a mesma
API de minuto em minuto (`normalizacoes.py`), então a conta passa a morar aqui, sem chave no PC de ninguém.

SÓ LÊ. Corrigir é no Console da Ronda COS, com o login de quem corrige: cada linha abre a ocorrência lá.

As regras são as do script, uma a uma (mudou aqui, é a conta da Performance que está mudando: confira com ela antes):
- o que CONTA como parada (`conta`): desligamento (usina, cabine, SKID, QGBT, inversor), atuação de proteção, inversor
  offline e falha da concessionária. A falha de comunicação só conta se alguém respondeu que o ativo parou. A encerrada
  sem a hora real da volta NÃO conta, de qualquer tipo: é uma parada que some da disponibilidade;
- o horário de sol (`janela`): 07:30 às 17:30 na Thopen, 06:00 às 18:00 nos outros;
- o mês fecha no dia 10 do seguinte (Thopen): a última correção entra até o dia 9.
"""
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from . import andamento as AND
from . import normalizacoes as NO

DIA_DO_FECHAMENTO = 10
CLIENTE_PADRAO = "THOPEN"            # é o mês dela que congela; os outros entram pelo filtro
TODOS = "*"
HORAS_LONGA = 24
BUSCA_MAX = 80

# o que falta conferir: a chave → (o rótulo do filtro, o que se faz no Console). A ordem é a da faixa de números
LISTAS = {
    "aberta": ("Ainda aberta",
               "Se já voltou: no Console, Mudar estado → Normalizada, com a hora em que voltou a gerar. Com OS, o card "
               "da volta vai ao grupo do cliente."),
    "sem_volta": ("Sem a hora da volta",
                  "Não conta enquanto estiver assim. No Console, Fim (Conclusão) → Corrigir, com a hora em que voltou a "
                  "gerar, não a da mensagem."),
    "sem_resposta": ("Falta dizer se parou",
                     "Não conta enquanto ninguém responder se o ativo parou. Aberta: Responder, na linha do Console. "
                     "Normalizada: no painel Informação faltando."),
    "sem_causa": ("Sem causa",
                  "É a causa que o comentário do dia diz. No Console, Causa → Definir. Se ninguém sabe, use Causa não "
                  "identificada; o texto de Outro vai ao cliente como foi escrito."),
    "horario": ("Horário a conferir", ""),
}
CERTAS = frozenset({"aberta", "sem_volta", "sem_resposta"})
FAZER_LONGA = ("Mais de 24 horas: confira o início, a volta e se não gerou no meio. Se gerou, é Dividir ocorrência, que "
               "não tem volta.")
FAZER_REPETIDA = ("O mesmo equipamento parado em duas ocorrências na mesma hora: ou é a mesma parada registrada duas "
                  "vezes, ou uma longa com a volta errada. Confira na curva do dia antes de mexer.")

ESTADOS = {"DETECTADO": "Detectada, não confirmada", "CONFIRMADO": "Identificada", "TRATATIVA_REMOTA": "Em tratativa remota",
           "EM_CAMPO": "Técnico acionado", "EM_EXECUCAO": "Em execução no local", "BLOQUEADO": "Aguardando",
           "NORMALIZADO": "Normalizada", "ENCERRADO": "Encerrada"}
_PARAM = frozenset({"ATUACAO_PROTECAO", "INVERSOR_OFFLINE", "FALHA_CONCESSIONARIA"})
# "Comece pelo que pesa mais: usina inteira antes de cabine, cabine antes de inversor"
_PORTE = {"DESLIGAMENTO_USINA": 0, "FALHA_CONCESSIONARIA": 0, "ATUACAO_PROTECAO": 1, "DESLIGAMENTO_CABINE": 1,
          "DESLIGAMENTO_SKID": 1, "DESLIGAMENTO_QGBT": 1}
CONTA_TXT = {"sim": "Conta", "sem_volta": "Não conta: encerrada sem a hora da volta",
             "sem_resposta": "Não conta: falta dizer se o ativo parou", "comunicacao": "Não conta: só comunicação, sem parada",
             "tipo": "Não conta: este tipo não é parada"}
CSV_COLUNAS = ("usina", "equipamento", "tipo", "os", "inicio", "volta", "duracao", "sol_no_mes_h", "conta", "a_conferir",
               "causa", "protecao", "situacao", "assistida", "comentario_do_cliente", "registro")


@dataclass
class Painel:
    itens: list = field(default_factory=list)       # a lista filtrada, do que pesa mais
    resumo: dict = field(default_factory=dict)      # {chave de LISTAS: quantas}, sem o filtro "o que conferir"
    n_falta: int = 0
    n_todas: int = 0
    n_contam: int = 0
    clientes: list = field(default_factory=list)
    usinas: list = field(default_factory=list)
    carregando: bool = False


def _limpo(s) -> str:
    n = unicodedata.normalize("NFD", str(s or ""))
    return re.sub(r"\s+", " ", "".join(c for c in n if unicodedata.category(c) != "Mn")).strip().lower()


def eh_thopen(cliente) -> bool:
    return str(cliente or "").strip().upper().startswith("THOPEN")


def janela(cliente) -> tuple[float, float]:
    """O horário de sol da conta da Performance, em horas."""
    return (7.5, 17.5) if eh_thopen(cliente) else (6.0, 18.0)


def minutos_de_sol(ini: datetime, fim: datetime, cliente, de: date, ate: date) -> int:
    """Os minutos de [ini, fim) dentro do horário de sol, nos dias de `de` a `ate` (inclusive)."""
    a, b = janela(cliente)
    d, total = max(de, ini.date()), 0.0
    while d <= min(ate, fim.date()):
        zero = datetime(d.year, d.month, d.day, tzinfo=ini.tzinfo)
        x, y = max(ini, zero + timedelta(hours=a)), min(fim, zero + timedelta(hours=b))
        if y > x:
            total += (y - x).total_seconds() / 60
        d += timedelta(days=1)
    return round(total)


def conta(tipo: str, normalizada: bool, hora_real, parou) -> str:
    """"sim", ou por que não conta (as chaves de CONTA_TXT)."""
    if normalizada and hora_real is False:
        return "sem_volta"
    if tipo == "FALHA_COMUNICACAO":
        return "sim" if parou is True else ("sem_resposta" if parou is None else "comunicacao")
    return "sim" if tipo.startswith("DESLIGAMENTO_") or tipo in _PARAM else "tipo"


def _protecao(n: dict) -> str:
    ps = [" ".join(str(p).split()) for p in n.get("protecoes") or [] if str(p or "").strip()]
    return "/".join(ps) or {"SEM_TRIP": "nenhuma atuou",
                            "NAO_IDENTIFICADA": "não foi possível identificar"}.get(str(n.get("protecao_situacao") or ""), "")


def _linha(n: dict, agora: datetime) -> dict | None:
    aberta = NO.eh_aberta(n)
    if not aberta and n.get("normalizada") is False:
        return None                                  # a normalização desfeita: a aberta dela vem com `aberta`
    ini = AND.instante(n.get("inicio"))
    ate = agora if aberta else AND.instante(n.get("normalizado_em"))
    if ini is None or ate is None:
        return None
    ini, ate = ini.astimezone(AND._BRT), ate.astimezone(AND._BRT)
    equip = [e for e in n.get("equipamentos") or [] if isinstance(e, dict)]
    nomes = [str(e.get("nome") or e.get("codigo") or "").strip() for e in equip]
    tipo = str(n.get("tipo_falha") or "").strip().upper()
    causa = n.get("causa") if isinstance(n.get("causa"), dict) else {}
    parou = n.get("geracao_parou") if isinstance(n.get("geracao_parou"), bool) else None
    estado = str(n.get("estado") or "").strip().upper()
    return {
        "registro": str(n.get("registro")), "os": str(n.get("os") or "").strip(),
        "os_relacionadas": [str(x) for x in n.get("os_relacionadas") or [] if str(x or "").strip()],
        "cliente": str(n.get("cliente") or "").strip() or "(sem cliente)",
        "usina": " ".join(str(n.get("usina") or n.get("usina_codigo") or "").split()) or "(sem usina)",
        "usina_codigo": str(n.get("usina_codigo") or ""),
        "codigos": tuple(sorted(str(e.get("codigo") or "") for e in equip)),
        "equipamento": ", ".join(x for x in nomes if x) or "Usina inteira", "n_equipamentos": len(equip),
        "tipo": tipo, "tipo_rotulo": str(n.get("tipo_falha_rotulo") or tipo or "—").strip(),
        "aberta": aberta, "inicio": ini, "ate": ate, "fora": round((ate - ini).total_seconds() / 60),
        "conta": conta(tipo, not aberta, n.get("hora_real"), parou), "causa": str(causa.get("rotulo") or "").strip(),
        "protecao": _protecao(n), "estado": ESTADOS.get(estado, estado.replace("_", " ").capitalize()),
        "assistida": bool(n.get("fora_do_escopo_oem")), "fim_corrigido": bool(n.get("fim_corrigido")),
        "relato": " ".join(str(n.get("relato_cliente") or "").split()), "mudou": AND.instante(n.get("mudou_em")),
        "repetida_com": [], "longa": False, "falta": [],
    }


def linhas(dados: dict | None, agora: datetime) -> list[dict]:
    """Todas as ocorrências da memória (`NO.ler`), uma linha por registro."""
    d = dados or {}
    return [x for n in (*(d.get("itens") or ()), *(d.get("abertas") or ())) if (x := _linha(n, agora))]


def cruzadas(itens: list[dict]) -> list[tuple[dict, dict]]:
    """Os pares de paradas que CONTAM, da mesma usina e do mesmo conjunto de equipamentos, com horários que se cruzam."""
    grupos = defaultdict(list)
    for i in itens:
        if i["conta"] == "sim":
            grupos[(i["cliente"], i["usina_codigo"], i["codigos"])].append(i)
    pares = []
    for g in grupos.values():
        g.sort(key=lambda i: i["inicio"])
        for k, a in enumerate(g):
            for b in g[k + 1:]:
                if b["inicio"] >= a["ate"]:
                    break                            # em ordem de início: as seguintes também começam depois
                pares.append((a, b))
    return pares


def marcar(itens: list[dict]) -> list[dict]:
    """Põe em cada linha o que falta conferir nela (`falta`: as chaves de LISTAS)."""
    for a, b in cruzadas(itens):
        a["repetida_com"].append(b)
        b["repetida_com"].append(a)
    for i in itens:
        i["longa"] = i["conta"] == "sim" and not i["aberta"] and i["fora"] > HORAS_LONGA * 60
        i["falta"] = [k for k, sim in (
            ("aberta", i["conta"] == "sim" and i["aberta"]),
            ("sem_volta", i["conta"] == "sem_volta"),
            ("sem_resposta", i["conta"] == "sem_resposta"),
            ("sem_causa", i["conta"] == "sim" and not i["aberta"] and not i["causa"]),
            ("horario", i["longa"] or bool(i["repetida_com"]))) if sim]
    return itens


def nome_da_os(i: dict) -> str:
    return f"OS {i['os']}" if i["os"] else "sem OS"


def motivos(i: dict) -> list[str]:
    """O que falta, em palavras, para a coluna da lista."""
    out = [LISTAS[k][0] for k in i["falta"] if k != "horario"]
    if i["longa"]:
        out.append("Mais de 24 h")
    if i["repetida_com"]:
        out.append("Repetida com " + ", ".join(nome_da_os(x) for x in i["repetida_com"][:2])
                   + (f" e mais {len(i['repetida_com']) - 2}" if len(i["repetida_com"]) > 2 else ""))
    return out


def o_que_fazer(i: dict) -> list[tuple[str, str]]:
    """(o que falta, o que se faz) da ficha."""
    out = [LISTAS[k] for k in i["falta"] if k != "horario"]
    if i["longa"]:
        out.append(("Mais de 24 h", FAZER_LONGA))
    if i["repetida_com"]:
        out.append(("Repetida", FAZER_REPETIDA))
    return out


# ── o mês ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def mes_padrao(agora: datetime) -> str:
    """Até o dia 9, o mês de antes: é ele que ainda aceita correção e está para fechar."""
    ms = NO.meses(agora)
    return ms[1][0] if agora.astimezone(AND._BRT).day < DIA_DO_FECHAMENTO and len(ms) > 1 else ms[0][0]


def mes_pedido(v, agora: datetime) -> str:
    return v if v in {m[0] for m in NO.meses(agora)} else mes_padrao(agora)


def limites(mes: str) -> tuple[date, date]:
    a, m = map(int, mes.split("-"))
    return date(a, m, 1), date(a + m // 12, m % 12 + 1, 1) - timedelta(days=1)


def fecha_em(mes: str) -> date:
    return limites(mes)[1] + timedelta(days=DIA_DO_FECHAMENTO)


def dia_pedido(v, mes: str) -> date | None:
    try:
        d = date.fromisoformat(str(v or ""))
    except ValueError:
        return None
    de, ate = limites(mes)
    return d if de <= d <= ate else None


def dias_do_mes(mes: str, agora: datetime) -> list[tuple[str, str]]:
    de, ate = limites(mes)
    ate = min(ate, agora.astimezone(AND._BRT).date())
    return [((d := ate - timedelta(days=k)).isoformat(), f"{d:%d/%m}") for k in range((ate - de).days + 1)]


def _no_periodo(i: dict, de: date, ate: date) -> bool:
    a = datetime(de.year, de.month, de.day, tzinfo=AND._BRT)
    b = datetime(ate.year, ate.month, ate.day, tzinfo=AND._BRT) + timedelta(days=1)
    return i["inicio"] < b and i["ate"] > a


def _casa(i: dict, q: str) -> bool:
    n = q.removeprefix("os ").strip()
    if n.isdigit() and (i["os"] == n or n in i["os_relacionadas"]):
        return True
    return q in _limpo(" ".join((i["usina"], i["usina_codigo"], i["equipamento"], i["tipo_rotulo"], i["causa"], i["os"],
                                 *i["os_relacionadas"])))


def painel(leitura, agora: datetime, mes: str, cliente: str = CLIENTE_PADRAO, usina: str = "", dia: date | None = None,
           falta: str = "", todas: bool = False, busca: str = "") -> Painel | None:
    """A tela: as ocorrências que tocam o mês (ou o dia), do que pesa mais para o que pesa menos. As repetidas são achadas
    no mês inteiro do cliente, antes dos filtros: filtrar um dia não pode esconder o par."""
    if leitura is None or not leitura.dados:
        return None
    de, ate = limites(mes)
    do_mes = [i for i in linhas(leitura.dados, agora) if _no_periodo(i, de, ate)]
    clientes = sorted({i["cliente"] for i in do_mes})
    if cliente != TODOS:
        do_mes = [i for i in do_mes if i["cliente"].upper() == cliente.upper()]
    marcar(do_mes)
    for i in do_mes:
        i["sol"] = minutos_de_sol(i["inicio"], i["ate"], i["cliente"], dia or de, dia or ate)
    usinas = sorted({i["usina"] for i in do_mes}, key=_limpo)
    q = _limpo(busca)[:BUSCA_MAX]
    sel = [i for i in do_mes if (not usina or i["usina"] == usina) and (not dia or _no_periodo(i, dia, dia))
           and (not q or _casa(i, q))]
    pendentes = [i for i in sel if i["falta"]]
    itens = sel if todas else [i for i in pendentes if not falta or falta in i["falta"]]
    # primeiro o que está errado com certeza (aberta, sem a volta, sem a resposta); depois o que é só conferir
    itens.sort(key=lambda i: (0 if CERTAS & set(i["falta"]) else 1, 0 if i["codigos"] == () and i["conta"] == "sim" else
                              _PORTE.get(i["tipo"], 2), -i["sol"], _limpo(i["usina"]), i["inicio"]))
    return Painel(itens=itens, resumo={k: sum(1 for i in pendentes if k in i["falta"]) for k in LISTAS},
                  n_falta=len(pendentes), n_todas=len(sel), n_contam=sum(1 for i in sel if i["conta"] == "sim"),
                  clientes=clientes, usinas=usinas, carregando=bool(leitura.dados.get("carregando")))


def opcoes_de_cliente(p: Painel | None, cliente: str) -> list[tuple[str, str]]:
    """Os clientes com ocorrência no mês, com o padrão e o escolhido sempre na lista, e "Todos" no fim."""
    nomes = dict.fromkeys([CLIENTE_PADRAO, *(p.clientes if p else ()), *([] if cliente == TODOS else [cliente])])
    vistos, out = set(), []
    for n in nomes:
        if n.upper() not in vistos:
            vistos.add(n.upper())
            out.append((n, n))
    return [*out, (TODOS, "Todos os clientes")]


def ficha(leitura, agora: datetime, registro: str) -> dict | None:
    """Uma ocorrência, com as repetidas dela. None se a memória não a tem (mudou de registro, ou é de antes da guarda)."""
    todas = linhas(leitura.dados, agora) if leitura is not None and leitura.dados else []
    alvo = next((i for i in todas if i["registro"] == registro), None)
    if alvo:
        marcar([i for i in todas if i["cliente"] == alvo["cliente"] and i["usina_codigo"] == alvo["usina_codigo"]])
    return alvo


def csv_linhas(p: Painel) -> list[list]:
    return [[i["usina"], i["equipamento"], i["tipo_rotulo"], i["os"], f"{i['inicio']:%d/%m/%Y %H:%M}",
             "aberta" if i["aberta"] else f"{i['ate']:%d/%m/%Y %H:%M}", NO.duracao(i["fora"]),
             f"{i['sol'] / 60:.1f}".replace(".", ","), CONTA_TXT[i["conta"]], "; ".join(motivos(i)), i["causa"],
             i["protecao"], i["estado"], "sim" if i["assistida"] else "", i["relato"], i["registro"]] for i in p.itens]
