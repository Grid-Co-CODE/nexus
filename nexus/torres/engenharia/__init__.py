"""Torre Engenharia: Confiabilidade dos ativos, criticidade e causa raiz.

A Confiabilidade é nossa desde 06/10/2026 (Levi: "traga a aba Confiabilidade do pcm.gridco.com.br, não referenciando
diretamente esse caminho mas construindo algo nosso!"): o Nexus lê as OS de falha do Fracttal (`nexus/engenharia/
os_falhas.py`) e faz as contas (`nexus/engenharia/confiabilidade.py`). Desde 18/10/2026 a Confiabilidade tem o
acompanhamento dos ativos com sinal (pegar, encaminhar, diagnóstico, comentários; `nexus/engenharia/acompanhamento.py`).
O Quadro da equipe também é nosso, e a tela ETMs (26/10/2026) traz o app de ETM da Engenharia; as outras telas seguem
no placeholder da casca.
Leia o CLAUDE.md desta pasta antes de mexer.
"""
import re
import collections
import time
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlencode

from flask import abort, current_app, redirect, render_template, request, session, url_for

from ...cadastro import setor_ids as SID
from ..modelo import Tela, Torre

TORRE = Torre(
    id="engenharia",
    nome="Engenharia",
    ordem=40,
    icone="gear-six",
    descricao="Confiabilidade dos ativos, criticidade e causa raiz.",
    telas=[
        # a primeira tela da Engenharia (Levi, 18/10/2026: "Sim, a primeira"), do setor Engenharia: quem é dele a vê
        # sem marcá-la em Base → Acessos
        Tela("mesa", "Mesa do engenheiro",
             "O que está comigo, o que me encaminharam e o que precisa de dono?",
             "Acompanhamento dos ativos da Engenharia (banco) e as OS de falha do Fracttal",
             do_setor=SID.ENGENHARIA),
        # do setor Engenharia também (revisão final, 18/10/2026): as ações da gaveta da Mesa vão para as rotas daqui, e o
        # portão do setor pede a marca desta tela; sem ela, o Pegar da Mesa voltava HTTP 403. A marca em Base → Acessos
        # segue valendo para os outros setores
        Tela("confiabilidade", "Confiabilidade",
             "Quais ativos falham mais e demoram mais a voltar?",
             "OS de falha do Fracttal, lidas pelo Nexus",
             do_setor=SID.ENGENHARIA),
        Tela("equipe", "Quadro da equipe",
             "Quem da engenharia está com o quê, o que atrasou e o que vem por aí?",
             "OS do Fracttal dos responsáveis da engenharia"),
        # as ETMs foram para a Performance em 24/11/2026 (Levi: "a parte de ETM agora vem para performance"): a tela mora
        # em nexus/torres/performance/etm_tela.py e /t/engenharia/etm/... responde 308 para lá (`etm_mudou`, abaixo)
        Tela("criticidade", "Matriz de criticidade",
             "Qual ativo, se parar, dói mais?",
             "engenharia.json do painel PCM"),
        # o FMEA e a causa raiz dos ativos da Confiabilidade (Levi, 29/10/2026: "Tem que ter emitir FEMEA emitir causa
        # raiz do pcm.gridco.com.br use como referência e implemente"); do setor Engenharia, como a Confiabilidade: o
        # Emitir da gaveta abre as rotas desta tela, e sem a marca o portão do setor devolvia 403
        Tela("fmea", "FMEA e causa raiz",
             "Por que a falha acontece e o que a elimina?",
             "Relatórios emitidos pela Engenharia (banco), sobre as OS de falha do Fracttal",
             do_setor=SID.ENGENHARIA),
        Tela("laudos", "Laudos MPS/MPA",
             "Que laudos estão pendentes ou vencidos?",
             "engenharia.json do painel PCM"),
    ],
)

bp = TORRE.criar_blueprint(__name__)

BRT = timezone(timedelta(hours=-3))
CACHE_S = 300
_CACHE: dict = {}
# as abas do acompanhamento (18/10/2026): o ativo pego sai de Ativos com sinal e vai para Em acompanhamento; o encerrado,
# para Encerrados; o cadastro dos diagnósticos só para quem pode mexer nele
ABAS = (("ativos", "Ativos com sinal"), ("acompanhamento", "Em acompanhamento"), ("encerrados", "Encerrados"),
        ("indicadores", "Indicadores"), ("diagnosticos", "Diagnósticos"))


def _url(**mudar) -> str:
    args = {k: v for k, v in request.args.items() if v}
    for k, v in mudar.items():
        if v in (None, ""):
            args.pop(k, None)
        else:
            args[k] = v
    return "?" + urlencode(args) if args else "?"


def _onde_do_cadastro():
    """A ligação com o cadastro do Nexus (o registro mestre): a mesma do Campo · App, pelo de-para do Fracttal."""
    from ...campo import visao
    try:
        b = visao._Base()
    except Exception as e:  # noqa: BLE001 — banco fora: segue com o que o Fracttal escreve, e a tela avisa
        import logging
        logging.warning("confiabilidade: o cadastro não respondeu (%s: %s)", type(e).__name__, str(e)[:160])
        b = None
    memo = {}

    def onde(texto: str, cod: str) -> dict:
        chave = (texto, cod.split("-")[0])
        if chave in memo:
            return memo[chave]
        uid, como = b.lig.usina(texto, cod) if b else (None, None)
        u = (b.por_id.get(uid) or {}) if b else {}
        if u:
            mob = None
            try:
                mob = datetime.fromisoformat(str(u.get("data_mobilizacao") or "")[:10]).replace(tzinfo=BRT)
            except ValueError:
                pass
            o = b.onde(uid)
            r = {"usina_id": uid, "usina": o["usina"], "cliente": o["cliente"] or "—", "cluster": o["cluster"],
                 "uf": o["uf"], "equipe": o["equipe"], "mobilizacao": mob, "ligada_por": como}
        else:
            partes = [p.strip() for p in texto.split(" - ")]
            r = {"usina_id": None, "usina": " - ".join(partes[1:]) if len(partes) > 1 else texto or "—",
                 "cliente": partes[0] if partes and partes[0] else "—", "cluster": "", "uf": "", "equipe": "",
                 "mobilizacao": None, "ligada_por": None}
        memo[chave] = r
        return r
    onde.sem_cadastro = b is None
    return onde


def _dados() -> dict:
    """As contas, refeitas quando a leitura do Fracttal muda ou a cada 5 min (são ~13 mil linhas: menos de 1 s)."""
    from ...engenharia import confiabilidade, os_falhas
    os_falhas.pedir_releitura()
    est = os_falhas.estado()
    marca = (est["n"], est["vivas_em"])
    g = _CACHE.get("conf")
    # sem o cadastro, a conta vale só 30 s: a próxima visita tenta de novo
    if g and g["marca"] == marca and time.time() - g["em"] < (30 if g.get("sem_cadastro") else CACHE_S):
        return g
    onde = _onde_do_cadastro()
    d = confiabilidade.calcular(os_falhas.linhas(), onde)
    g = {"marca": marca, "em": time.time(), "dados": d, "sem_cadastro": getattr(onde, "sem_cadastro", False)}
    _CACHE["conf"] = g
    return g


def _h(x) -> str:
    """Horas: 5.737 h, 25,9 h."""
    if x is None:
        return "—"
    return f"{x:,.0f}".replace(",", ".") + " h" if x >= 100 else f"{x:.1f}".replace(".", ",") + " h"


def _pct(x) -> str:
    return "—" if x is None else f"{100 * x:.1f}".replace(".", ",") + "%"


def _gavetas_e_listas(d: dict, f: dict, aba: str) -> dict:
    """O acompanhamento na Confiabilidade (18/10/2026; desenho em docs/superpowers/specs/2026-10-18-engenharia-
    acompanhamento-design.md): as três listas das abas, com os filtros, e a gaveta de cada cartão da aba aberta."""
    from ...dados.equipamento import canon
    from ...engenharia import acompanhamento as AC
    lido = AC.ler()
    erro_acomp = "" if lido.get("lido_em") else (lido.get("erro") or "").split(":")[0]
    acomps = AC.estado(lido["eventos"], d.get("codigoHoje"))
    diags = AC.diagnosticos(lido["diagnosticos"])
    falhas_em = d.get("falhasEm") or {}
    sep = AC.separar(d["sinais"], acomps, falhas_em)
    # o ativo de um acompanhamento sem sinal agora: o da conta de disponibilidade, ou só o que o livro guardou
    base = {canon(a["cod"]): a for a in d["ativos"]}
    base.update({canon(s["cod"]): s for s in d["sinais"]})

    def ativo_de(x):
        return x["ativo"] or base.get(canon(x["acomp"]["cod"])) or {
            "cod": x["acomp"]["cod"], "nome": x["acomp"]["cod"], "usina": "", "cliente": "", "fam": "", "crit": ""}
    q = f["q"].strip().lower()

    def passa(a, nivel, quem=None):
        return ((not f["cliente"] or a.get("cliente") == f["cliente"]) and (not f["usina"] or a.get("usina") == f["usina"])
                and (not f["fam"] or a.get("fam") == f["fam"]) and (not f["crit"] or a.get("crit") == f["crit"])
                and (not f["nivel"] or nivel == f["nivel"]) and (quem is None or not f["quem"] or quem == f["quem"])
                and (not q or q in f"{a.get('cod')} {a.get('nome')} {a.get('usina')} {a.get('cliente')}".lower()))
    sinais = [s for s in sep["sinal"] if passa(s, s.get("nivel"))]
    # em acompanhamento vale o nível de agora; no encerrado, o da entrada (encerrado quase nunca tem sinal agora)
    abertos = [dict(x, a=ativo_de(x)) for x in sep["aberto"]
               if passa(ativo_de(x), (x["ativo"] or {}).get("nivel"), x["acomp"]["responsavel"]["hmac"])]
    encerrados = [dict(x, a=ativo_de(x), voltou_dia=x["voltou"].astimezone(BRT).strftime("%d/%m") if x["voltou"] else "")
                  for x in sep["encerrado"]
                  if passa(ativo_de(x), x["acomp"]["nivel_entrada"], x["acomp"]["responsavel"]["hmac"])]
    anteriores = {}
    for x in sep["encerrado"]:
        anteriores.setdefault(canon(x["acomp"]["cod"]), []).append(x["acomp"])

    chamados, rels = _chamados_por_ativo(d.get("codigoHoje")), _relatorios_por_ativo(d.get("codigoHoje"))

    def gaveta(i, a, acomp, novas):
        c = canon(a.get("cod") or (acomp or {}).get("cod"))
        return _montar_gaveta(f"g{i}", a, acomp, novas,
                              [x for x in anteriores.get(c, []) if not acomp or x["id"] != acomp["id"]],
                              falhas_em.get(c, []) if a.get("nivel") else [], chamados.get(c, []), rels.get(c, []))
    if aba == "ativos":
        gavetas = [gaveta(i, s, None, []) for i, s in enumerate(sinais)]
    elif aba == "acompanhamento":
        gavetas = [gaveta(i, x["a"], x["acomp"], x["novas"]) for i, x in enumerate(abertos)]
    elif aba == "encerrados":
        gavetas = [gaveta(i, x["a"], x["acomp"], []) for i, x in enumerate(encerrados)]
    else:
        gavetas = []
    fonte_quem = sep["aberto"] if aba == "acompanhamento" else sep["encerrado"]
    quem_opcoes = sorted({x["acomp"]["responsavel"]["hmac"]: x["acomp"]["responsavel"]["nome"] or "(sem nome)"
                          for x in fonte_quem if x["acomp"]["responsavel"]["hmac"]}.items(), key=lambda kv: kv[1].lower())
    return {"sinais": sinais, "abertos": abertos, "encerrados": encerrados, "gavetas": gavetas, "diags": diags,
            "diags_ativos": [x for x in diags if not x["excluido"]], "diag_nome": {x["id"]: x["nome"] for x in diags},
            "quem_opcoes": quem_opcoes, "erro_acomp": erro_acomp, "erro_leitura": bool(erro_acomp),
            "velha_em": datetime.fromtimestamp(lido["lido_em"], BRT).strftime("%H:%M") if lido.get("velha") else "",
            "piso": AC.PISO.isoformat(),
            "uso": collections.Counter(a["diagnostico_id"] for a in acomps.values() if a["diagnostico_id"]),
            # sem ler o livro, os números de Em acompanhamento e Encerrados não são 0: são desconhecidos (revisão final)
            "contas": {"ativos": len(sinais), "acompanhamento": "—" if erro_acomp else len(abertos),
                       "encerrados": "—" if erro_acomp else len(encerrados)}}


def _montar_gaveta(gid: str, a: dict, acomp: dict | None, novas: list, anteriores: list, falhas: list,
                   chamados=(), relatorios=()) -> dict:
    """O que a gaveta de um ativo mostra (engenharia/_gaveta.html), na página e na resposta das ações: o ativo, o
    acompanhamento, as falhas novas com o dia, os encerrados anteriores, o dia de cada falha do ativo (o aviso de que o
    fim escolhido faz o ativo voltar para Ativos com sinal) e os chamados de garantia dele (`_chamados_por_ativo`).
    `falhas` vazio para o ativo sem o sinal de 30 dias: ele não volta para a lista, e o aviso não vale (acabamento da
    revisão final). `relatorios`: o FMEA e a causa raiz emitidos do ativo (29/10/2026)."""
    return {"id": gid, "a": a, "acomp": acomp,
            "novas": [dict(x, dia=x["quando"].astimezone(BRT).strftime("%d/%m")) for x in novas],
            "anteriores": anteriores,
            "falhas_dias": sorted({x["quando"].astimezone(BRT).strftime("%Y-%m-%d") for x in falhas}),
            "chamados": list(chamados), "relatorios": list(relatorios), "os": _links_da_os(acomp, falhas)}


def _links_da_os(acomp: dict | None, falhas: list) -> dict:
    """O Solicitar OS e o Criar OS da OS do acompanhamento, como na página da OS do Quadro da equipe (Levi, 29/10/2026:
    "Quero também que tenha um botão de criar solicitação e criar OS que nem funciona no quadro da equipe"): o ativo, a
    OS como OS pai e a data do evento dela (a 2ª falha da janela quando o acompanhamento começou). Sem prefixo: a gaveta
    põe com o `na_raiz`."""
    if not (acomp and acomp.get("os_id")):
        return {}
    from ...engenharia import os_analise as OA
    ev = OA.data_do_evento(falhas, acomp["desde"]) if acomp.get("desde") else None
    sugestao = urlencode({"ativo": acomp["cod"], "os_pai": acomp["os_id"], "os_pai_folio": acomp["os_folio"],
                          "data": ev.astimezone(BRT).strftime("%Y-%m-%dT%H:%M") if ev else ""})
    return {"solicitar": "/os/_nexus/ir?" + urlencode({"url": "/os/solicitacao?" + sugestao}),
            "criar": "/os/_nexus/ir?" + urlencode({"url": "/os/tradicional?" + sugestao})}


SITUACAO_CHAMADO = {"aberto": ("Aberto", "alerta"), "verificacao": ("Em verificação", "info"),
                    "concluido": ("Concluído", "neutro")}


def _ler_chamados() -> list[dict]:
    """As OS de acompanhamento de chamado de garantia no banco (`nexus_chamados · fato_chamado`, a etiqueta CHAMADOS do
    Fracttal; ver nexus/dados/fato_chamado.py): o mesmo dado do quadro de Garantias, sem ler o Fracttal."""
    from ...campo import visao
    return visao._livro("nexus_chamados", "fato_chamado")


def _chamados_por_ativo(hoje: dict | None = None) -> dict:
    """{código canônico: os chamados de garantia do ativo}, o aberto primeiro (Levi, 29/10/2026: "Em confiabildade
    gostaria também mostrasse as OSs com etiqueta de chamados, caso tenha"). `hoje` = {código antigo: o de hoje} da
    Confiabilidade. O banco dos chamados fora não derruba a gaveta: ela segue sem o bloco."""
    import logging

    from ...dados.equipamento import canon
    try:
        linhas = _ler_chamados() or []
    except Exception as e:      # noqa: BLE001
        logging.warning("confiabilidade: os chamados de garantia não vieram (%s: %s)", type(e).__name__, str(e)[:160])
        return {}
    ordem = {"aberto": 0, "verificacao": 1, "concluido": 2}
    por: dict = {}
    for r in linhas:
        c, sit = canon(str(r.get("codigo_ativo") or "").strip()), str(r.get("situacao") or "")
        os_ = str(r.get("os") or "").split(".")[0]
        c = canon((hoje or {}).get(c, c))
        if not c or not os_ or sit not in SITUACAO_CHAMADO:
            continue
        dia = str(r.get("data_id_abertura") or "").split(".")[0]
        por.setdefault(c, []).append({
            "os": os_, "situacao": sit, "rotulo": SITUACAO_CHAMADO[sit][0], "cor": SITUACAO_CHAMADO[sit][1],
            "fabricante": str(r.get("fabricante") or "").strip(), "componente": str(r.get("componente") or "").strip(),
            "status": str(r.get("status") or "").strip(),
            "desde": f"{dia[6:8]}/{dia[4:6]}/{dia[:4]}" if len(dia) == 8 and dia.isdigit() else ""})
    for lista in por.values():
        lista.sort(key=lambda x: (ordem[x["situacao"]], -int(x["os"]) if x["os"].isdigit() else 0))
    return por


def _quem_pode() -> tuple[bool, str | None]:
    """(pode agir no acompanhamento, o código da pessoa do login): o administrador e quem é do setor Engenharia."""
    from ...auth import setor_telas as ST
    from ...engenharia import acompanhamento as AC
    setor = (ST.acesso() or {}).get("setor")
    return AC.pode_agir(setor, bool(session.get("admin"))), AC.codigo(session.get("usuario"))


def _quem_pode_na_os() -> tuple[bool, str | None]:
    """O `_quem_pode` da página da OS: além da Engenharia e do administrador, quem tem o Quadro da Performance ou
    Garantias, as telas que abrem a página (09/11/2026, Levi: "Tudo, inclusive comentários"). Só a página da OS e as rotas
    dela (classificar, comentar); o acompanhamento da Confiabilidade segue com o `_quem_pode`."""
    pode, meu = _quem_pode()
    if not pode:
        from ...auth import setor_telas as ST
        a = ST.acesso() or {}
        pode = bool(a.get("tudo")) or bool(set(a.get("telas") or ()) & set(ST.TELAS_DA_PAGINA_DA_OS))
    return pode, meu


# a volta pedida no `?de=` (09/11/2026): o Quadro da Performance e a tela do chamado de Garantias abrem a página da OS
_DE_CHAMADO = re.compile(r"^/t/chamados/garantias\?abrir=/os/chamados/acompanhamento/(\d+)$")


def _volta_de(de) -> tuple[str, str] | None:
    """(o endereço, o texto) da volta pedida, ou None (a volta da tela). Só os dois de fora conhecidos: o "performance"
    (o Quadro da equipe da Performance) e a tela do chamado de Garantias pelo nº; outro valor é ignorado."""
    de = str(de or "").strip()
    if de == "performance":
        return url_for("torre_performance.equipe"), "Quadro da equipe"
    if de == "garantias":                                 # o quadro de Garantias abre o Raio X da OS (11/11/2026)
        from ...prefixo import na_raiz
        return na_raiz("/t/chamados/garantias"), "Garantias"
    m = _DE_CHAMADO.match(de)
    if m:
        from ...prefixo import na_raiz
        return na_raiz(de), "Chamado " + m.group(1)
    return None


def _e_chamado(folio, de) -> bool:
    """A OS é de chamado de garantia: veio do quadro de Garantias (ou da tela de um chamado) ou o livro dos chamados a tem
    (`nexus_chamados · fato_chamado`, o mesmo do quadro). O banco fora não derruba a página: vale só o `de`."""
    de = str(de or "").strip()
    if de == "garantias" or _DE_CHAMADO.match(de):
        return True
    try:
        alvo = str(folio)
        return any(str(r.get("os") or "").split(".")[0] == alvo for r in (_ler_chamados() or []))
    except Exception:           # noqa: BLE001
        return False


def _pessoas(pode: bool) -> list[dict]:
    """As pessoas da Engenharia para o Encaminhar (o setor no banco e o nome no Fracttal); sem elas, a lista fica vazia
    e a gaveta diz por quê."""
    if not pode:
        return []
    from ...engenharia import acompanhamento as AC
    try:
        return AC.pessoas_da_engenharia()
    except Exception as e:      # noqa: BLE001 — setor ou Fracttal fora: o Encaminhar diz que não há a quem
        import logging
        logging.warning("confiabilidade: as pessoas da Engenharia não vieram (%s: %s)", type(e).__name__, str(e)[:160])
        return []


@bp.route("/confiabilidade")
def confiabilidade():
    from ...engenharia import confiabilidade as C
    from ...engenharia import os_falhas
    g = _dados()
    d = g["dados"]
    pode, meu = _quem_pode()
    abas = tuple(x for x in ABAS if x[0] != "diagnosticos" or pode)
    f = {k: request.args.get(k, "") for k in ("cliente", "usina", "fam", "crit", "nivel", "q", "quem")}
    aba = request.args.get("aba") if request.args.get("aba") in dict(abas) else "ativos"
    q = f["q"].strip().lower()

    def passa(a, com_nivel=True):
        return ((not f["cliente"] or a.get("cliente") == f["cliente"]) and (not f["usina"] or a.get("usina") == f["usina"])
                and (not f["fam"] or a["fam"] == f["fam"]) and (not f["crit"] or a["crit"] == f["crit"])
                and (not com_nivel or not f["nivel"] or a.get("nivel") == f["nivel"])
                and (not q or q in f"{a['cod']} {a['nome']} {a.get('usina')} {a.get('cliente')}".lower()))
    # todos os ativos com sinal (acompanhados ou não): o painel ao lado e a faixa descrevem a frota (escolha de 18/10)
    todos = [a for a in d["sinais"] if passa(a)]
    ativos = [a for a in d["ativos"] if passa(a, com_nivel=False)]
    por = request.args.get("por") if request.args.get("por") in ("cliente", "usina") else "cliente"
    clientes = sorted({a.get("cliente") for a in d["ativos"] + d["sinais"] if a.get("cliente")})
    usinas = sorted({a.get("usina") for a in d["ativos"] + d["sinais"] if a.get("usina")
                     and (not f["cliente"] or a.get("cliente") == f["cliente"])})
    # o painel ao lado: os clientes com mais ativos com sinal (com os filtros de agora)
    por_cliente = {}
    for a in todos:
        x = por_cliente.setdefault(a.get("cliente") or "—", {"nome": a.get("cliente") or "—", "sinais": 0, "criticos": 0})
        x["sinais"] += 1
        x["criticos"] += a["nivel"] == "critico"
    top_clientes = sorted(por_cliente.values(), key=lambda x: (-x["sinais"], -x["criticos"], x["nome"]))[:6]
    ac = _gavetas_e_listas(d, f, aba)
    return render_template(
        "engenharia/confiabilidade.html", fams=d.get("familias") or [], crit_dist=d.get("critDist") or {},
        top_clientes=top_clientes, torre=TORRE, tela=TORRE.tela("confiabilidade"), d=d, k=d["kpi"],
        todos=todos, total_sinais=len(d["sinais"]), ativos=ativos, f=f, aba=aba, abas=abas,
        por=por, indicadores=C.indicadores(ativos, todos, por) if aba == "indicadores" else [],
        clientes=clientes, usinas=usinas, familias=C.FAMILIAS, niveis=C.NIVEIS, meta=C.META_DISP,
        janela=C.JANELA_DIAS, url=_url, h=_h, pct=_pct, est=os_falhas.estado(), sem_cadastro=g.get("sem_cadastro"),
        lido=datetime.fromtimestamp(g["em"], BRT).strftime("%H:%M"), pode=pode, meu=meu,
        admin=bool(session.get("admin")), login_fracttal=_login_fracttal(),
        pessoas=_pessoas(pode) if aba in ("ativos", "acompanhamento") else [],
        hoje=datetime.now(BRT).date().isoformat(),
        aviso_dg=session.pop(_AVISO_DG, None), erro_dg=session.pop(_ERRO_DG, None),
        periodo=f"{d['periodo']['de'].astimezone(BRT):%d/%m} a {d['periodo']['ate'].astimezone(BRT):%d/%m/%Y}", **ac)


# ── as ações do acompanhamento (18/10/2026) ─────────────────────────────────────────────────────────────────────────
# Toda ação é POST, só da própria página (`_de_outro_site`), e responde a gaveta do ativo relida do banco, com o aviso
# ou o erro: a gaveta grava sem sair dela, como o card das Contestações. O cadastro dos diagnósticos é a aba dele,
# com o vai-e-volta de sempre (303 e o aviso na sessão).
_AVISO_DG, _ERRO_DG = "engenharia_diag_aviso", "engenharia_diag_erro"
FALHOU_BANCO = "Não consegui gravar no banco ({}). Nada mudou; tente de novo em instantes."


# ── a Mesa do engenheiro (18/10/2026) ───────────────────────────────────────────────────────────────────────────────
# Levi: a primeira tela da Engenharia; cada um vê a sua mesa (o administrador escolhe de quem ver), com "Encaminhados
# para você" (até a pessoa mexer no ativo), "Com você" e "Críticos sem dono", e a faixa com os três números no modelo do
# Acompanhamento de chamados. O clique abre a mesma gaveta da Confiabilidade (_gaveta.html), com as mesmas ações.
def _ativos_por_codigo(d: dict) -> dict:
    """O ativo de cada código canônico: o item de sinais (com o nível) ou, sem sinal agora, o da disponibilidade."""
    from ...dados.equipamento import canon
    base = {canon(a["cod"]): a for a in d["ativos"]}
    base.update({canon(s["cod"]): s for s in d["sinais"]})
    return base


def _ativo_do(x: dict, base: dict) -> dict:
    """O ativo de um acompanhamento: o de agora, ou só o que o livro guardou (o código)."""
    from ...dados.equipamento import canon
    return x["ativo"] or base.get(canon(x["acomp"]["cod"])) or {
        "cod": x["acomp"]["cod"], "nome": x["acomp"]["cod"], "usina": "", "cliente": "", "fam": "", "crit": ""}


def _faixa_da_mesa(caixa: list, comigo: list, sem_dono: list, erro: str, *, quem: str = "você",
                   sem_pessoa: bool = False, os_pela_metade: bool = False) -> list[dict]:
    """Os três números do topo, no modelo do Acompanhamento de chamados (o rótulo, o número pela gravidade, o detalhe).
    Cada número é o da lista de mesmo nome (o encaminhado conta só na caixa). Sem ler o livro, os números são "—", nunca
    0; sem pessoa escolhida (a senha de administrador), os dois dela também; com as OS lidas pela metade, o dos críticos
    (revisão final, 18/10/2026: a Mesa dizia "todo crítico tem dono" com 0 na 1ª leitura das OS)."""
    from ...engenharia import confiabilidade as C
    rotulos = (f"Encaminhados para {quem}", f"Críticos com {quem}", "Críticos sem dono")
    if erro:
        return [{"rotulo": r, "valor": "—", "grav": "", "nota": [("não consegui ler os acompanhamentos", False)]}
                for r in rotulos]
    agora = datetime.now(BRT)
    if caixa:
        dias = max(0, (agora - min(x["acomp"]["com_desde"] or agora for x in caixa)).days)
        n1 = ([("o mais antigo chegou ", False), ("hoje", True), (", sem resposta", False)] if dias == 0 else
              [("o mais antigo há ", False), (_dias(dias), True), (", sem resposta", False)])
    else:
        n1 = [(f"nada esperando {quem}", False)]
    novas = sum(1 for x in comigo if x["novas"])
    n2 = ([(str(novas), True), (" com falha nova desde que entrou" if novas == 1 else
                                " com falha nova desde que entraram", False)] if novas else
          [("nenhum com falha nova", False)])
    if sem_dono:
        pior = max(sem_dono, key=lambda s: s.get("nFalha") or 0)
        n3 = [("o pior: ", False), (f"{pior.get('nFalha')} falhas em {C.JANELA_DIAS} dias", True)]
    else:
        n3 = [("todo crítico tem dono", False)]
    faixa = [{"rotulo": rotulos[0], "valor": len(caixa), "grav": "alerta" if caixa else "", "nota": n1},
             {"rotulo": rotulos[1], "valor": len(comigo), "grav": "", "nota": n2},
             {"rotulo": rotulos[2], "valor": len(sem_dono), "grav": "critico" if sem_dono else "", "nota": n3}]
    if sem_pessoa:
        for k in faixa[:2]:
            k.update(valor="—", grav="", nota=[("escolha de quem ver a mesa", False)])
    if os_pela_metade:
        faixa[2].update(valor="—", grav="", nota=[("a leitura das OS de falha ainda não terminou", False)])
    return faixa


@bp.route("/mesa")
def mesa():
    from ...dados.equipamento import canon
    from ...engenharia import acompanhamento as AC
    from ...engenharia import confiabilidade as C
    from ...engenharia import os_falhas
    g = _dados()
    d = g["dados"]
    pode, meu = _quem_pode()
    admin = bool(session.get("admin"))
    pessoas = _pessoas(pode)
    # cada um vê a sua; só o administrador escolhe de quem ver (o `pessoa` de outra pessoa é ignorado para os demais)
    alvo, pedida = meu, request.args.get("pessoa", "")
    if admin and pedida and any(p["hmac"] == pedida for p in pessoas):
        alvo = pedida
    nome_alvo = next((p["nome"] for p in pessoas if p["hmac"] == alvo), "")
    # a mesa de outra pessoa diz de quem é nos títulos e nos números (o administrador vendo a mesa de alguém)
    quem = "você" if not alvo or alvo == meu else (nome_alvo or "a pessoa")
    lido = AC.ler()
    erro = "" if lido.get("lido_em") else (lido.get("erro") or "").split(":")[0]
    acomps = AC.estado(lido["eventos"], d.get("codigoHoje"))
    falhas_em = d.get("falhasEm") or {}
    sep = AC.separar(d["sinais"], acomps, falhas_em)
    base = _ativos_por_codigo(d)
    nunca = datetime.min.replace(tzinfo=BRT)
    meus = [dict(x, a=_ativo_do(x, base)) for x in sep["aberto"] if alvo and x["acomp"]["responsavel"]["hmac"] == alvo]
    # a caixa: o que outra pessoa passou e quem recebeu ainda não mexeu (Levi: "Até eu mexer nele"), o mais antigo antes
    caixa = sorted((x for x in meus if x["acomp"]["encaminhado_por"] and not x["acomp"]["respondeu"]),
                   key=lambda x: x["acomp"]["com_desde"] or nunca)
    na_caixa = {x["acomp"]["id"] for x in caixa}
    comigo = [x for x in meus if x["acomp"]["id"] not in na_caixa]
    sem_dono = [s for s in sep["sinal"] if s.get("nivel") == "critico"] if not erro else []
    anteriores = {}
    for x in sep["encerrado"]:
        anteriores.setdefault(canon(x["acomp"]["cod"]), []).append(x["acomp"])
    gavetas = []
    chamados, rels = _chamados_por_ativo(d.get("codigoHoje")), _relatorios_por_ativo(d.get("codigoHoje"))

    def gaveta(a, acomp, novas) -> str:
        c = canon(a.get("cod") or (acomp or {}).get("cod"))
        gv = _montar_gaveta(f"g{len(gavetas)}", a, acomp, novas,
                            [x for x in anteriores.get(c, []) if not acomp or x["id"] != acomp["id"]],
                            falhas_em.get(c, []) if a.get("nivel") else [], chamados.get(c, []), rels.get(c, []))
        gavetas.append(gv)
        return gv["id"]
    caixa = [dict(x, gid=gaveta(x["a"], x["acomp"], x["novas"])) for x in caixa]
    comigo = [dict(x, gid=gaveta(x["a"], x["acomp"], x["novas"])) for x in comigo]
    sem_dono = [dict(s, gid=gaveta(s, None, [])) for s in sem_dono]
    diags = AC.diagnosticos(lido["diagnosticos"])
    est = os_falhas.estado()
    pessoa = next((p for p in pessoas if p["hmac"] == alvo), None) if alvo else None
    return render_template(
        "engenharia/mesa.html", torre=TORRE, tela=TORRE.tela("mesa"), alvo=alvo, meu=meu, admin=admin,
        login_fracttal=_login_fracttal("/t/engenharia/mesa"),
        # a OS do crítico conta em Críticos com a pessoa, não nas OS dela (Levi, 30/10/2026: "Não deve contar duas
        # vezes, conta nos críticos e não conta nas OSs, mesmo o crítico tendo OS")
        mesa_os=_os_da_pessoa(pessoa, fora={str(a["os_id"]) for a in acomps.values() if a.get("os_id")}),
        pessoa_fid=(pessoa or {}).get("fid") or "",
        nome_alvo=nome_alvo, quem=quem, pessoas=pessoas, caixa=caixa, comigo=comigo, sem_dono=sem_dono,
        gavetas=gavetas, erro_acomp=erro, erro_leitura=bool(erro),
        kpis=_faixa_da_mesa(caixa, comigo, sem_dono, erro, quem=quem, sem_pessoa=not alvo,
                            os_pela_metade=not est.get("completa")),
        velha_em=datetime.fromtimestamp(lido["lido_em"], BRT).strftime("%H:%M") if lido.get("velha") else "",
        pode=pode, diags_ativos=[x for x in diags if not x["excluido"]], diag_nome={x["id"]: x["nome"] for x in diags},
        niveis=C.NIVEIS, meta=C.META_DISP, janela=C.JANELA_DIAS, h=_h, pct=_pct,
        hoje=datetime.now(BRT).date().isoformat(), piso=AC.PISO.isoformat(), est=est,
        sem_cadastro=g.get("sem_cadastro"), lido=datetime.fromtimestamp(g["em"], BRT).strftime("%H:%M"))


def _da_pessoa(o: dict, pessoa: dict) -> bool:
    """A OS é da pessoa da mesa: pelo id do Fracttal quando a lista do setor o traz; sem ele, pelo nome (sem acento nem
    caixa), como o Fracttal escreve o responsável."""
    from ...engenharia import os_equipe
    if pessoa.get("fid"):
        return str(o.get("pid")) == str(pessoa["fid"])
    return bool(pessoa.get("nome")) and os_equipe._norm(o.get("pessoa")) == os_equipe._norm(pessoa["nome"])


# o tipo de ativo das OS da pessoa (Levi, 30/10/2026: "conta o total inicialmente e separe por tipo de ativo! Inversor,
# Tracker, Disjuntor, ETM etc"): pelo nome do ativo da OS, na ordem (o relé da cabine é relé, não cabine); a ETM pela
# lista da tela ETMs (ou pelo nome, sem a lista lida)
TIPOS_DE_ATIVO = (("Relé", r"\brele\b"), ("Disjuntor", r"\bdisjuntor"), ("Inversor", r"\binversor|\binv\b"),
                  ("Tracker", r"\btracker|\brastreador|\btcu\b"), ("Transformador", r"\btransformador|\btrafo\b"),
                  ("Cabine", r"\bcabine|\bskid\b"), ("QGBT", r"\bqgbt\b|\bquadro geral"),
                  ("String e módulo", r"\bstring|\bmodulo"), ("Usina", r"\bufv\b|\busina\b"))


def _tipo_do_ativo(o: dict) -> str:
    import re

    from ...engenharia import os_equipe
    if _eh_da_etm(o):
        return "ETM"
    nome = os_equipe._norm(o.get("ativo") or "")
    if not nome:
        m = re.match(r"\s*\[([^\]]+)\]", o.get("titulo") or "")
        nome = os_equipe._norm(m.group(1)) if m else ""
    return next((t for t, rx in TIPOS_DE_ATIVO if re.search(rx, nome)), "Outros")


def _os_da_pessoa(pessoa: dict | None, fora=frozenset()) -> dict | None:
    """As OS da pessoa da mesa no Quadro da equipe (Levi, 29/10/2026: "Quero informações das OSs daquela pessoa"): os
    quatro números do quadro só com as dela e as abertas, a atrasada primeiro, separadas por tipo de ativo (30/10/2026).
    `fora` = os ids das OS dos críticos (contam em Críticos com a pessoa). A leitura é a do Quadro (relida por trás
    enquanto alguma das telas é usada); sem leitura ainda, a Mesa não espera: diz que está lendo."""
    if not pessoa:
        return None
    from ...engenharia import os_equipe
    os_equipe.marcar_uso()
    os_equipe.pedir_releitura()
    d = os_equipe.dados()
    if not d["lido"]:
        return {"lendo": True, "kpis": [], "abertas": [], "erro": d.get("erro") or ""}
    velha = (datetime.fromtimestamp(d["lido"], BRT).strftime("%H:%M") if d.get("erro") else "")
    # o Quadro lê só a equipe do .env (OS_WEB_ENGENHARIA_RESPONSAVEIS), não o setor: quem está fora dela teria um zero
    # falso (revisão de 29/10/2026: "dado pela metade não vai para a tela")
    if not any(_da_pessoa({"pid": e.get("id"), "pessoa": e.get("nome")}, pessoa)
               or (not pessoa.get("fid") and os_equipe._norm(e.get("nome_fracttal")) == os_equipe._norm(pessoa.get("nome")))
               for e in d.get("equipe") or []):
        return {"lendo": False, "fora": True, "kpis": [], "abertas": [], "erro": "", "velha": velha}
    dela = [o for o in d["os"] if _da_pessoa(o, pessoa)]
    criticos = sum(1 for o in dela if str(o.get("wid")) in fora)
    minhas, erro_eng = _com_a_engenharia([o for o in dela if str(o.get("wid")) not in fora])
    hoje = datetime.now(BRT).date()
    ordem = {"atrasada": 0, "vence": 1}
    abertas = sorted((o for o in minhas if o["coluna"] in ("fazer", "execucao", "verificacao")),
                     key=lambda o: (ordem.get(o["prazo"], 2), o["programada_iso"] or "9999", o["os"]))
    por: dict = {}
    for o in abertas:
        por.setdefault(_tipo_do_ativo(o), []).append(o)
    grupos = [{"tipo": t, "oss": l} for t, l in sorted(por.items(), key=lambda x: (-len(x[1]), x[0]))]
    return {"lendo": False, "kpis": faixa_kpis(minhas, hoje, JANELA_CONCLUIDAS, sem_engenharia=bool(erro_eng)),
            "abertas": abertas, "grupos": grupos, "criticos": criticos, "erro": d.get("erro") or "", "velha": velha,
            "colunas": dict(os_equipe.COLUNAS)}


def _para_gravar(s: dict) -> dict:
    """O item de sinais da Confiabilidade no formato do livro (a ligação da usina vem como `ligada_por`)."""
    return {"cod": s["cod"], "usina_id": s.get("usina_id"), "usina_ligada_por": s.get("ligada_por"),
            "nivel": s.get("nivel"), "nFalha": s.get("nFalha"), "n7": s.get("n7")}


def _agora_do_livro():
    """A Confiabilidade, os acompanhamentos relidos agora e a separação das abas: a base de cada ação."""
    from ...engenharia import acompanhamento as AC
    d = _dados()["dados"]
    lido = AC.ler(forcar=True)
    acomps = AC.estado(lido["eventos"], d.get("codigoHoje"))
    return d, lido, acomps, AC.separar(d["sinais"], acomps, d.get("falhasEm") or {})


def _gaveta_de(cod: str, acomp_id: str | None = None, aviso: str = "", erro: str = "", status: int = 200,
               digitado: dict | None = None, entrar: str = ""):
    """A gaveta do ativo como está no banco agora: o acompanhamento `acomp_id` (o que acabou de ser encerrado) ou o
    aberto, e os encerrados dele embaixo."""
    from ...dados.equipamento import canon
    from ...engenharia import acompanhamento as AC
    from ...engenharia import confiabilidade as C
    d, lido, acomps, sep = _agora_do_livro()
    hoje = d.get("codigoHoje") or {}
    c = canon(hoje.get(canon(cod), cod))
    pode, meu = _quem_pode()
    aberto = next((x for x in sep["aberto"] if canon(x["acomp"]["cod"]) == c), None)
    acomp = acomps.get(acomp_id) if acomp_id else (aberto or {}).get("acomp")
    base = {canon(a["cod"]): a for a in d["ativos"]}
    base.update({canon(s["cod"]): s for s in d["sinais"]})
    a = base.get(c) or {"cod": cod, "nome": cod, "usina": "", "cliente": "", "fam": "", "crit": ""}
    novas = aberto["novas"] if aberto and acomp is aberto["acomp"] else []
    anteriores = [x["acomp"] for x in sep["encerrado"] if canon(x["acomp"]["cod"]) == c
                  and (not acomp or x["acomp"]["id"] != acomp["id"])]
    gv = _montar_gaveta("g", a, acomp, novas, anteriores,
                        (d.get("falhasEm") or {}).get(c, []) if a.get("nivel") else [],
                        _chamados_por_ativo(hoje).get(c, []), _relatorios_por_ativo(hoje).get(c, []))
    diags = AC.diagnosticos(lido["diagnosticos"])
    erro_leitura = bool(lido.get("erro") and not lido.get("lido_em"))
    if erro_leitura and not erro:
        erro = f"Não consegui ler os acompanhamentos ({lido['erro'].split(':')[0]}). Recarregue em instantes."
    return render_template("engenharia/_gaveta.html", gv=gv, niveis=C.NIVEIS, pode=pode, meu=meu,
                           pessoas=_pessoas(pode), diags_ativos=[x for x in diags if not x["excluido"]],
                           diag_nome={x["id"]: x["nome"] for x in diags}, meta=C.META_DISP, janela=C.JANELA_DIAS,
                           h=_h, pct=_pct, hoje=datetime.now(BRT).date().isoformat(), piso=AC.PISO.isoformat(),
                           aviso=aviso, erro=erro, erro_leitura=erro_leitura, digitado=digitado or {},
                           entrar=entrar, admin=bool(session.get("admin")),
                           login_fracttal=_login_fracttal("/t/engenharia/mesa" if "/t/engenharia/mesa" in
                                                          (request.referrer or "") else "/t/engenharia/confiabilidade")), status


def _acao(cod: str, fazer, aviso: str = "", acomp_id=None, form: str = ""):
    """Roda a ação e responde a gaveta. `fazer()` devolve o aviso (ou None para o de `aviso`) e pode trocar o
    acompanhamento mostrado (o encerrado) devolvendo (aviso, acomp_id). Na recusa e no banco fora, o que foi digitado
    no formulário `form` volta preenchido (revisão final: o comentário de até 2.000 letras se perdia)."""
    from ...auth.origem import de_outro_site as _de_outro_site
    if _de_outro_site():
        abort(403)
    from ...engenharia import acompanhamento as AC
    digitado = dict(request.form.items(), form=form)
    try:
        r = fazer()
    except AC.Recusada as e:
        # a recusa da ponte sem a sessão do Fracttal leva o login dele (`entrar`), que a gaveta mostra
        return _gaveta_de(cod, erro=str(e), digitado=digitado, entrar=getattr(e, "entrar", ""))
    except Exception as e:      # noqa: BLE001 — banco fora: a gaveta diz o que aconteceu
        import logging

        from ...dados import livros
        logging.exception("confiabilidade: a ação do acompanhamento em %s não gravou", cod)
        # a GravacaoErro vem da conferência DEPOIS da troca: a troca já foi feita, e repetir pode gravar duas vezes. A
        # GravacaoRecusada (a trava dos livros que só crescem, quando existir) é antes: aí nada mudou mesmo
        recusada = getattr(livros, "GravacaoRecusada", None)
        if isinstance(e, livros.GravacaoErro) and not (recusada and isinstance(e, recusada)):
            erro = ("Gravei, mas a conferência do banco não bateu: confira a lista (recarregue a página) antes de repetir, "
                    "para não gravar duas vezes.")
        else:
            erro = FALHOU_BANCO.format(type(e).__name__)
        return _gaveta_de(cod, erro=erro, digitado=digitado)
    if isinstance(r, tuple):
        aviso, acomp_id = r
    elif r:
        aviso = r
    return _gaveta_de(cod, acomp_id=acomp_id, aviso=aviso)


def _cod_do(acompanhamento_id: str) -> str:
    from ...engenharia import acompanhamento as AC
    a = AC.estado(AC.ler(forcar=True)["eventos"]).get(acompanhamento_id)
    return a["cod"] if a else ""


def _salvar_acompanhamento(aid: str, cod: str, extra: str = ""):
    """O salvar do formulário da gaveta (a rota da ponte, que antes conclui a OS no Fracttal): o aviso, e no encerrar o
    acompanhamento mostrado (o encerrado). `extra` = o que a ponte fez no Fracttal."""
    from ...engenharia import acompanhamento as AC
    pode, _ = _quem_pode()
    ev = AC.salvar(aid, request.form.get("inicio", ""), request.form.get("fim", ""), request.form.get("diagnostico", ""),
                   session.get("usuario"), pode)
    if ev["evento"] != "encerrou":
        return "Salvo." + extra
    # encerrar com falha depois do fim faz o ativo voltar para Ativos com sinal (a regra do Levi, 18/10/2026): só
    # se ele ainda tem o sinal de 30 dias (acabamento da revisão final)
    from ...dados.equipamento import canon
    d = _dados()["dados"]
    marco = AC._depois_do_fim(AC._dia(ev["data_id_fim_analise"]))
    tem_sinal = any(canon(s["cod"]) == canon(cod) for s in d["sinais"])
    volta = tem_sinal and any(x["quando"] >= marco for x in (d.get("falhasEm") or {}).get(canon(cod), []))
    return ("Encerrado." + (" O ativo volta para Ativos com sinal: teve falha depois do fim." if volta else "") + extra,
            aid)


@bp.route("/confiabilidade/acompanhamento/<aid>/diagnostico-novo", methods=["POST"])
def acompanhamento_diagnostico_novo(aid):
    """O diagnóstico novo pela própria gaveta (Levi, 29/10/2026: "gostaria que abaixo tivesse um botão para adicionar
    diagnósticos, eu digito, salvo, assim que salvar a lista de diagnósticos se atualiza"): entra no cadastro (o mesmo da
    aba Diagnósticos) e volta já escolhido no formulário, com as datas que a pessoa tinha digitado. O acompanhamento só
    muda no Salvar: escolher não é gravar."""
    import logging

    from ...engenharia import acompanhamento as AC
    from ...auth.origem import de_outro_site as _de_outro_site
    if _de_outro_site():
        abort(403)
    cod = request.form.get("cod") or _cod_do(aid)
    digitado = dict(request.form.items(), form="salvar")
    nome = " ".join(request.form.get("novo_diag", "").split())
    try:
        pode, _ = _quem_pode()
        novo = AC.criar_diagnostico(nome, "", session.get("usuario"), pode)
    except AC.Recusada as e:
        return _gaveta_de(cod, erro=str(e), digitado=digitado)
    except Exception as e:      # noqa: BLE001 — banco fora: nada entrou no cadastro
        logging.exception("confiabilidade: o diagnóstico novo da gaveta não gravou")
        return _gaveta_de(cod, erro=FALHOU_BANCO.format(type(e).__name__), digitado=digitado)
    digitado.update(diagnostico=str(novo["diagnostico_id"]), novo_diag="")
    return _gaveta_de(cod, aviso=f"Diagnóstico {novo['nome']} criado e escolhido: salve para gravar no acompanhamento.",
                      digitado=digitado)


def _cadastro(fazer, aviso: str):
    """As ações da aba Diagnósticos: grava, guarda o aviso (ou o erro) na sessão e volta à aba."""
    from ...auth.origem import de_outro_site as _de_outro_site
    if _de_outro_site():
        abort(403)
    from ...engenharia import acompanhamento as AC
    from ...prefixo import na_raiz
    try:
        pode, _ = _quem_pode()
        fazer(pode)
        session[_AVISO_DG] = aviso
    except AC.Recusada as e:
        session[_ERRO_DG] = str(e)
    except Exception as e:      # noqa: BLE001 — banco fora: a aba diz, nada mudou
        import logging
        logging.exception("confiabilidade: o cadastro dos diagnósticos não gravou")
        session[_ERRO_DG] = FALHOU_BANCO.format(type(e).__name__)
    return redirect(na_raiz("/t/engenharia/confiabilidade?aba=diagnosticos"), code=303)


@bp.route("/confiabilidade/diagnosticos/criar", methods=["POST"])
def diagnostico_criar():
    from ...engenharia import acompanhamento as AC
    nome = " ".join(request.form.get("nome", "").split())
    return _cadastro(lambda pode: AC.criar_diagnostico(nome, request.form.get("descricao", ""),
                                                       session.get("usuario"), pode), f"Diagnóstico {nome} criado.")


@bp.route("/confiabilidade/diagnosticos/<int:did>/salvar", methods=["POST"])
def diagnostico_salvar(did):
    from ...engenharia import acompanhamento as AC
    nome = " ".join(request.form.get("nome", "").split())
    return _cadastro(lambda pode: AC.mudar_diagnostico(did, nome, request.form.get("descricao", ""),
                                                       session.get("usuario"), pode), f"Diagnóstico {nome} salvo.")


@bp.route("/confiabilidade/diagnosticos/<int:did>/excluir", methods=["POST"])
def diagnostico_excluir(did):
    from ...engenharia import acompanhamento as AC
    return _cadastro(lambda pode: AC.excluir_diagnostico(did, session.get("usuario"), pode),
                     "Diagnóstico excluído: saiu da escolha; os acompanhamentos que já o usam continuam com ele.")


# ── Quadro da equipe (06/10/2026) ───────────────────────────────────────────────────────────────────────────────────
# Levi: "uma tela que fique no setor de engenharia que agregue todas as OSs que estão abertas ou já foram fechadas ou
# que serão abertas para essas pessoas" e "FAÇA UMA TELA DINÂMICA, ESTILO KANBAN E SUPERCARDS, DEIXE ALGO BOM DE
# GERENCIAR!". A leitura está em nexus/engenharia/os_equipe.py; aqui, os supercards (por pessoa) e o quadro.
CORES_PESSOA = ("#7fb8ff", "#a3d900", "#f2b84b", "#4fd1c5", "#ff8a65", "#e88fb4", "#c7cede")
DIAS_FAIXA = 14
JANELA_CONCLUIDAS = 30
ESPERA_VERIFICACAO = 7      # dias: a OS feita esperando a verificação há mais que isso pinta o número de âmbar


def _iniciais(nome: str) -> str:
    p = [x for x in str(nome or "").split() if x]
    return (p[0][0] + (p[-1][0] if len(p) > 1 else "")).upper() if p else "?"


def supercards(oss: list[dict], equipe: list[dict], hoje) -> list[dict]:
    """Um supercard por pessoa: a carga por etapa, o que atrasou, o que fechou em 30 dias e a faixa dos próximos 14 dias
    (as OS a fazer pela data programada: o "que serão abertas")."""
    piso = (hoje - timedelta(days=JANELA_CONCLUIDAS)).isoformat()
    out = []
    for i, p in enumerate(equipe):
        minhas = [o for o in oss if o["pid"] == p["id"]]
        cont = {c: sum(1 for o in minhas if o["coluna"] == c) for c in ("fazer", "execucao", "verificacao", "concluida", "cancelada")}
        faixa = []
        for d in range(DIAS_FAIXA):
            dia = hoje + timedelta(days=d)
            n = [o for o in minhas if o["coluna"] in ("fazer", "execucao") and o["programada_iso"] == dia.isoformat()]
            faixa.append({"dia": dia.strftime("%d/%m"), "sem": "STQQSSD"[dia.weekday()], "fim_de_semana": dia.weekday() >= 5,
                          "n": len(n), "oss": ", ".join(o["os"] for o in n)})
        abertas = [o for o in minhas if o["coluna"] in ("fazer", "execucao")]
        proxima = min((o for o in abertas if o["dias"] is not None and o["dias"] >= 0), key=lambda o: o["dias"], default=None)
        out.append({"id": p["id"], "nome": p["nome"], "nome_fracttal": p.get("nome_fracttal") or p["nome"],
                    "iniciais": _iniciais(p.get("nome_fracttal") or p["nome"]), "cor": CORES_PESSOA[i % len(CORES_PESSOA)],
                    "cont": cont, "carga": cont["fazer"] + cont["execucao"] + cont["verificacao"],
                    "atrasadas": sum(1 for o in abertas if o["prazo"] == "atrasada"),
                    "vence": sum(1 for o in abertas if o["prazo"] == "vence"),
                    "fechadas30": sum(1 for o in minhas if o["coluna"] == "concluida" and (o["fim_iso"] or "") >= piso),
                    "faixa": faixa, "proxima": proxima, "total": len(minhas)})
    return out


def _dias(n: int) -> str:
    return "1 dia" if n == 1 else f"{n} dias"


def faixa_kpis(oss: list[dict], hoje, janela: int = JANELA_CONCLUIDAS, sem_engenharia: bool = False) -> list[dict]:
    """A faixa de números do quadro no modelo do Acompanhamento de chamados do OS Creator (Levi, 08/10/2026: "Precisamos
    padronizar a estética ... o card de KPIS eu gostei mais do de chamados"): o rótulo em cima, o número grande colorido
    pela gravidade e, ao lado, o detalhe que diz por onde começar (a OS mais atrasada, a próxima a vencer, a que espera a
    verificação há mais tempo). As contagens são as dos supercards: a coluna e o prazo de cada OS vêm do os_equipe.

    Cada item: {rotulo, valor, grav ("critico" | "alerta" | "ok" | ""), nota: [(texto, negrito)]}. A nota vai em pedaços
    para o template pôr o nº da OS em negrito sem montar HTML aqui (o título vem do Fracttal e é escapado lá)."""
    col = {c: [o for o in oss if o["coluna"] == c] for c in ("fazer", "execucao", "verificacao", "concluida")}
    abertas = col["fazer"] + col["execucao"]
    piso = (hoje - timedelta(days=janela)).isoformat()
    atrasadas = sorted((o for o in abertas if o["prazo"] == "atrasada"), key=lambda o: (o["dias"], o["os"]))
    # as que pulsam no quadro (Levi, 24/10/2026: "tire o VENCEM EM 2 DIAS e bote OSs sem atualização"): a mais parada é
    # a de atualização mais antiga
    paradas = sorted((o for o in oss if o.get("parada")), key=lambda o: (o.get("ultima_iso") or "", o["os"]))
    fechadas = sorted((o for o in col["concluida"] if (o["fim_iso"] or "") >= piso), key=lambda o: o["fim_iso"], reverse=True)
    # em verificação a OS já foi feita: espera desde o fim da execução (a tarefa fechada); sem ele, a data programada
    verif = sorted(col["verificacao"], key=lambda o: (o["fim_iso"] or o["programada_iso"] or "9999", o["os"]))
    carga = len(abertas) + len(col["verificacao"])

    def os_(o):
        return (f"OS {o['os']}", True)

    k_aberto = {"rotulo": "Em aberto", "valor": carga, "grav": "",
                "nota": [(str(len(col["fazer"])), True), (" a fazer, ", False), (str(len(col["execucao"])), True),
                         (" em execução e ", False), (str(len(col["verificacao"])), True), (" em verificação", False)]
                if carga else [("nenhuma OS em aberto", False)]}
    k_atraso = {"rotulo": "Atrasadas", "valor": len(atrasadas), "grav": "critico" if atrasadas else "",
                "nota": [("a mais atrasada: ", False), os_(atrasadas[0]), (f", {_dias(-atrasadas[0]['dias'])}", False)]
                if atrasadas else [("nenhuma passou da data programada", False)]}
    if sem_engenharia:
        # sem ler o livro da engenharia não se sabe se ela mexeu: nunca um 0 chutado
        k_parada = {"rotulo": "OSs sem atualização", "valor": "—", "grav": "",
                    "nota": [("sem ler o registro da engenharia", False)]}
    else:
        if paradas:
            ult = _iso(paradas[0].get("ultima_iso"))
            d = max(0, (hoje - ult.date()).days) if ult else 0
            nota_parada = [("a mais parada: ", False), os_(paradas[0]), (f", há {_dias(d)}", False)]
        else:
            nota_parada = [("nenhuma parada há mais de 7 dias", False)]
        k_parada = {"rotulo": "OSs sem atualização", "valor": len(paradas), "grav": "alerta" if paradas else "",
                    "nota": nota_parada}
    grav_verif, nota_verif = "", [("nenhuma esperando", False)]
    if verif:
        o = verif[0]
        desde = o["fim_iso"] or o["programada_iso"]
        espera = max(0, (hoje - date.fromisoformat(desde)).days) if desde else None
        if o["fim_iso"]:
            quando = "feita hoje" if espera == 0 else "feita ontem" if espera == 1 else f"feita há {_dias(espera)}"
        else:
            quando = f"programada {o['programada'][:5]}" if o["programada"] else "sem data"
        nota_verif = [("a mais antiga: ", False), os_(o), (f", {quando}", False)]
        grav_verif = "alerta" if espera is not None and espera > ESPERA_VERIFICACAO else ""
    k_verif = {"rotulo": "Esperando verificação", "valor": len(verif), "grav": grav_verif, "nota": nota_verif}
    k_fechadas = {"rotulo": f"Fechadas em {janela} dias", "valor": len(fechadas), "grav": "ok" if fechadas else "",
                  "nota": [("a última: ", False), os_(fechadas[0]), (f", em {fechadas[0]['fim'][:5]}", False)]
                  if fechadas else [(f"nenhuma nos últimos {janela} dias", False)]}
    return [k_aberto, k_atraso, k_parada, k_verif, k_fechadas]


# ── a OS do Quadro da equipe (24/10/2026) ───────────────────────────────────────────────────────────────────────────
# Levi: "Ao clicar quero uma visão parecida com o que aparece quando clica na OS da parte de CHAMADOS > GARANTIA", com os
# números da engenharia, o status dela no lugar do ticket do fornecedor, a prioridade (média, alta, urgente), todo
# comentário na nota da OS, o "Solicitar OS" com esta como OS pai e, no "Demais respostas do técnico", a resposta de
# "Descreva a atividade realizada" da OS filha. Regras e livro em nexus/engenharia/os_acompanhamento.py; o comentário
# vai à nota pela ponte do OS Creator (oscreator/ponte.py, na sessão do Fracttal da pessoa).
PRIORIDADE_FRACTTAL = {"VERY_HIGH": "Muito alta", "HIGH": "Alta", "MEDIUM": "Média", "LOW": "Baixa",
                       "VERY_LOW": "Muito baixa"}
GRAV_PRIORIDADE = {2: "alerta", 3: "critico"}


def _os_para_gravar(o: dict) -> dict:
    """A OS no formato do livro: o id, o nº, o ativo e a usina ligada ao cadastro (a mesma ligação da Confiabilidade)."""
    onde = _onde_do_cadastro()(o.get("usina") or "", o.get("codigo") or "")
    return {"wid": o.get("wid"), "folio": o.get("os"), "codigo": o.get("codigo"), "usina_id": onde.get("usina_id"),
            "usina_ligada_por": onde.get("ligada_por")}


def _iso(v):
    try:
        d = datetime.fromisoformat(str(v or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(BRT)


def _ultima_da_os(o: dict, est: dict, extra=()) -> tuple:
    """(a última atualização, de onde ela veio): o mais novo entre o registro da Engenharia, a mexida nas tarefas no
    Fracttal e a criação da OS (a mesma conta do pulso do quadro), e as fontes `extra` [(data, de onde)] da página: na OS
    de chamado, a última observação do chamado (18/12/2026: a 20751 dizia "há 14 dias" com observação do dia anterior)."""
    from ...engenharia import os_acompanhamento as O
    fontes = [(est.get("ultimo"), "o último registro da Engenharia"),
              (_iso(o.get("atividade_iso")), "a última mexida nas tarefas no Fracttal"),
              (_iso(o.get("criada_iso")), "a criação da OS")] + [x for x in extra if x[0]]
    ultima = O.ultima_atualizacao([d for d, _ in fontes])
    return ultima, next((q for d, q in fontes if d and d == ultima), "")


def _faixa_da_os(o: dict, est: dict, agora, sem_livro: bool = False, extra=()) -> list[dict]:
    """Os quatro números da OS, no modelo da faixa do Acompanhamento de chamados: Status e Prioridade da engenharia,
    Programada e Última atualização. Sem escolha, "—" (nunca um padrão chutado); sem ler o livro, a última atualização
    também é "—" (só as datas do Fracttal chutariam uma OS parada, o que o quadro já não faz), menos quando a página traz
    uma fonte do Nexus em `extra` (a observação do chamado, `_ultima_da_os`)."""
    from ...engenharia import os_acompanhamento as O
    st, pr = est.get("status_id"), est.get("prioridade_id")
    ult = next((e for e in est.get("eventos") or [] if e["evento"] == "status"), None)
    n1 = ([("por ", False), (ult["nome"] or "alguém", True), (" em " + ult["quando"].strftime("%d/%m"), False)]
          if ult and ult.get("quando") else [("a engenharia ainda não deu", False)])
    pf = PRIORIDADE_FRACTTAL.get(o.get("prioridade_fracttal") or "", o.get("prioridade_fracttal") or "—")
    col, dias = o["coluna"], o.get("dias")
    v3, g3 = (o.get("programada") or "—")[:5], ""
    if col == "concluida":
        v3, n3 = (o.get("fim") or "—")[:5], [("concluída", False)]
    elif col == "cancelada":
        n3 = [("cancelada", False)]
    elif col == "verificacao":
        n3 = [("em verificação: já foi feita", False)]
    elif dias is None:
        n3 = [("sem data programada", False)]
    elif dias < 0:
        g3, n3 = "critico", [("atrasada há ", False), (_dias(-dias), True)]
    elif dias == 0:
        g3, n3 = "alerta", [("vence ", False), ("hoje", True)]
    elif dias <= 2:
        g3, n3 = "alerta", [("vence em ", False), (_dias(dias), True)]
    else:
        n3 = [("abre em " if col == "fazer" else "vence em ", False), (_dias(dias), True)]
    ultima, de_onde = _ultima_da_os(o, {} if sem_livro else est, extra)
    if sem_livro and not any(d for d, _ in extra):
        v4, g4, n4 = "—", "", [("sem ler o registro da engenharia", False)]
    elif ultima:
        d = max(0, (agora - ultima).days)
        parada = O.parada(col, ultima, agora)
        v4, g4 = ("hoje" if d == 0 else "há " + _dias(d)), ("alerta" if parada else "")
        n4 = [("sem atualização há mais de 7 dias", True)] if parada else [(de_onde, False)]
    else:
        v4, g4, n4 = "—", "", [("sem data no Fracttal", False)]
    return [{"rotulo": "Status", "valor": O.nome_status(st) or "—", "grav": "", "nota": n1},
            {"rotulo": "Prioridade", "valor": O.nome_prioridade(pr) or "—", "grav": GRAV_PRIORIDADE.get(pr, ""),
             "nota": [("criticidade no Fracttal: ", False), (pf, True)]},
            {"rotulo": "Programada", "valor": v3, "grav": g3, "nota": n3},
            {"rotulo": "Última atualização", "valor": v4, "grav": g4, "nota": n4}]


def _topo_da_os(o: dict, est: dict, agora, sem_livro: bool = False, extra=()) -> dict:
    """A pílula e o local do topo, no desenho da tela do chamado da Garantia (Levi, 24/10/2026: "quero quase idêntico na
    estrutura mesmo"): a cor diz o estado como o semáforo de lá (vermelho = atrasada, âmbar = aberta, verde = concluída,
    apagada = cancelada) e o texto diz o que pede atenção, como o "COM O FORNECEDOR · HÁ 39 DIAS SEM ATUALIZAÇÃO" de lá.
    Sem ler o livro, não se diz "sem atualização" (só as datas do Fracttal chutariam)."""
    from ...engenharia import os_acompanhamento as O
    rot = {"fazer": "A fazer", "execucao": "Em execução", "verificacao": "Em verificação", "concluida": "Concluída",
           "cancelada": "Cancelada"}
    col = o["coluna"]
    texto, cor = rot.get(col, col), "a"
    if col == "cancelada":
        cor = "m"
    elif col == "concluida":
        cor = "g"
        texto += (" em " + o["fim"][:5]) if o.get("fim") else ""
    elif o.get("prazo") == "atrasada" and o.get("dias") is not None:
        cor = "r"
        texto += " · atrasada há " + _dias(-o["dias"])
    elif not sem_livro or any(d for d, _ in extra):
        ultima, _de = _ultima_da_os(o, {} if sem_livro else est, extra)
        if ultima and O.parada(col, ultima, agora):
            texto += " · há " + _dias((agora - ultima).days) + " sem atualização"
    # o local como o da tela do chamado ("Athon · Santa Maria do Pará 1"): o cliente e a usina do grupo do Fracttal
    partes = [x.strip() for x in str(o.get("usina") or "").split(" - ") if x.strip()]
    local = " · ".join(partes[:2]) if len(partes) >= 2 else (o.get("usina") or "—")
    return {"texto": texto, "cor": cor, "local": local}


@bp.route("/equipe/os/<int:folio>")
def equipe_os(folio: int):
    return _pagina_da_os(folio, "equipe")


@bp.route("/etm", defaults={"resto": ""}, methods=("GET", "POST"))
@bp.route("/etm/<path:resto>", methods=("GET", "POST"))
def etm_mudou(resto):
    """O endereço antigo das ETMs (até 24/11/2026, quando a tela foi para a Performance): 308 para o mesmo caminho em
    /t/performance/etm, com a consulta e o `#` que o navegador guarda (308, e não 302, para o POST de uma aba aberta no
    endereço antigo, o Finalizar e as marcações, chegar como POST)."""
    from ...prefixo import na_raiz
    consulta = request.query_string.decode("latin-1")
    return redirect(na_raiz("/t/performance/etm" + ("/" + resto if resto else "")) + ("?" + consulta if consulta else ""),
                    308)


def _quem_pode_etm() -> tuple[bool, str | None]:
    """(pode agir nas ETMs, o código da pessoa do login): o administrador e quem é do setor Performance, dono das ETMs desde
    24/11/2026 (Levi: "a parte de ETM agora vem para performance"; até ali eram a Engenharia e o administrador). Desde os
    casos (03/12/2026): as ações do caso (confirmar, ligar e desligar OS, a ETM, o diagnóstico, resolver, reabrir, mover,
    abrir a OS pai e criar a filha) e o Concluir no Fracttal. As marcações por OS, o Finalizar em lote e o painel das
    marcações saíram."""
    from ...auth import setor_telas as ST
    from ...engenharia import acompanhamento as AC
    setor = (ST.acesso() or {}).get("setor") or {}
    return bool(session.get("admin")) or setor.get("id") == SID.PERFORMANCE, AC.codigo(session.get("usuario"))


def _torre_performance():
    """A torre Performance, dona da tela ETMs: o eyebrow, o item do menu que acende e a volta da OS de ETM."""
    return next((x for x in current_app.extensions.get("nexus_torres", []) if x.id == "performance"), TORRE)


def _codigo_da_etm(o: dict) -> str | None:
    """O código da ETM da OS: o 1º ativo dela que é de ETM, pela lista das ETMs da tela (se já lida) ou pelo nome do
    ativo no Fracttal. A OS de várias tarefas pode ter um inversor antes da ETM (revisão final de 26/10/2026: a página
    voltava para o Quadro, e a marcação ia com o código do inversor)."""
    from ...performance.etm import leitura as ETM
    from ...engenharia import os_equipe
    alvo = os_equipe._norm(ETM.ETM)
    for a in o.get("ativos") or [{"codigo": o.get("codigo"), "nome": o.get("ativo")}]:
        r = ETM.eh_etm(a.get("codigo"))
        if r or (r is None and alvo in os_equipe._norm(a.get("nome"))):
            return a.get("codigo")
    return None


def _eh_da_etm(o: dict) -> bool:
    return _codigo_da_etm(o) is not None


def _na_etm(o: dict) -> dict:
    """A OS com o código da ETM no lugar do 1º ativo: é ele que vai ao livro das marcações."""
    return dict(o, codigo=_codigo_da_etm(o) or o.get("codigo"))


# o que cada marcação diz na linha do tempo da OS
def _rotulo_da_marca(e: dict) -> str:
    from ...performance.etm import marcas as M
    ev, v, lig = e["evento"], e.get("valor_id"), e.get("ligado")
    if ev == "diagnostico":
        return "Diagnóstico: " + M.nome(M.DIAGNOSTICOS, v) if v else "Diagnóstico limpo"
    if ev == "status_pos":
        return "Status pós-OS: " + M.nome(M.STATUS_POS, v) if v else "Status pós-OS limpo"
    if ev == "etiqueta":
        return f"Etiqueta {M.nome(M.ETIQUETAS, v)} {'ligada' if lig else 'desligada'}"
    if ev == "acompanhamento":
        return "Em acompanhamento" if lig else "Saiu do acompanhamento"
    return "Finalizado pela Performance" if lig else "Reaberto para a Performance"


def _faixa_da_etm(o: dict, est: dict, marcas: dict, agora) -> list[dict]:
    """Os dois números da OS de ETM: há quanto tempo a OS está aberta e a última atualização (o registro da Engenharia, a
    marcação de antes dos casos, as tarefas no Fracttal ou a criação). O Diagnóstico e o Status pós-OS saíram da faixa em
    03/12/2026 (Levi: o diagnóstico é do ciclo do caso, que o painel "Caso desta OS" mostra)."""
    from ...engenharia import os_acompanhamento as O

    criada = _iso(o.get("criada_iso"))
    if o["coluna"] in ("concluida", "cancelada"):
        k3 = {"rotulo": "Em aberto", "valor": (o.get("fim") or "—")[:5], "grav": "",
              "nota": [("cancelada" if o["coluna"] == "cancelada" else "fechada no Fracttal", False)]}
    elif criada:
        d = max(0, (agora - criada).days)
        k3 = {"rotulo": "Em aberto", "valor": "hoje" if d == 0 else _dias(d), "grav": "alerta" if d >= 7 else "",
              "nota": [("criada em ", False), (criada.strftime("%d/%m/%Y"), True)]}
    else:
        k3 = {"rotulo": "Em aberto", "valor": "—", "grav": "", "nota": [("sem a data de criação", False)]}
    fontes = [(est.get("ultimo"), "o último comentário da Engenharia"), (marcas.get("ultima"), "a última marcação"),
              (_iso(o.get("atividade_iso")), "a última mexida nas tarefas no Fracttal"), (criada, "a criação da OS")]
    ultima = O.ultima_atualizacao([d for d, _ in fontes])
    if ultima:
        d = max(0, (agora - ultima).days)
        k4 = {"rotulo": "Última atualização", "valor": "hoje" if d == 0 else "há " + _dias(d), "grav": "",
              "nota": [(next((q for x, q in fontes if x and x == ultima), ""), False)]}
    else:
        k4 = {"rotulo": "Última atualização", "valor": "—", "grav": "", "nota": [("sem data no Fracttal", False)]}
    return [k3, k4]


def _caso_da_os(folio) -> dict:
    """O caso a que a OS pertence, para o painel "Caso desta OS" da página (spec 6.2). `{"estado": "ok", ...}` com o caso,
    `{"estado": "antes", ...}` para a OS de antes da virada (só no ciclo 0) com o caso da usina, `{"estado": "sem"}` sem
    caso e `{"estado": "fora"}` quando o retrato não respondeu (a cópia do Fracttal, o livro ou o cadastro): sem ele não
    se sabe se há caso, e dizer "sem caso" seria inventar. Nunca levanta: a página da OS segue."""
    import logging
    from ...performance.etm import fluxo, retrato as RT
    try:
        r = RT.retrato()
        if not (r.lido and r.livro_lido and r.usina_da_os is not None):
            return {"estado": "fora"}
        c = RT.caso_da_os(r, folio)
        if c is None:
            return {"estado": "sem"}
        # a OS que só está no ciclo 0 (aberta e encerrada antes da virada) cai no caso da usina pelo `caso_da_os`, mas não
        # é dele: a página diz que é de antes e o estado do caso da usina, sem o diagnóstico do ciclo (M5 da revisão
        # final, 04/12/2026: dizia "Estado do caso: Aberto" como se ela fosse desse caso)
        f = str(folio or "").strip()
        no_caso = any(f in cic.pais or any(f in fs for fs in cic.filhas.values()) for cic in c.ciclos)
        antes = not no_caso and any(str(p.get("os") or "") == f for p in c.antes)
        return {"estado": "antes" if antes else "ok", "situacao": fluxo.NOME.get(c.estado, c.estado),
                # o nome pelo catálogo do livro dos casos (05/12/2026: os 4 do app e os acrescentados na gaveta)
                "diagnostico": r.diagnosticos.get(c.atual.diagnostico_id) or "",
                "usina": (r.usina(c.usina_id) or {}).get("usina") or "",
                "caso_id": c.caso_id}
    except Exception:       # noqa: BLE001 — o caso não derruba a página da OS: o painel diz que não respondeu
        logging.exception("OS de ETM %s: o caso não veio do retrato", folio)
        return {"estado": "fora"}


def _checklist(folio) -> tuple[list[dict], str]:
    """O checklist da OS (as subtarefas e o que o técnico respondeu), na ordem do Fracttal."""
    from ...engenharia import os_equipe
    try:
        linhas = os_equipe._paginas_ate(f"work_orders_subtasks/?folio={int(folio)}")
    except Exception as e:      # noqa: BLE001 — o checklist não derruba a página: o bloco diz que não leu
        return [], type(e).__name__
    linhas = sorted(linhas, key=lambda s: (int(s.get("order_number") or 0)))
    return [{"pergunta": str(s.get("description") or "").strip(), "resposta": str(s.get("value") or "").strip(),
             "grupo": str(s.get("group") or "").strip()} for s in linhas], ""


def _ticket_da_os(folio) -> str | None:
    """A resposta da subtarefa do ticket ("ticket"/"protocolo", a mesma regra do `acomp_web.item_do_ticket`), lida agora no
    REST. None quando não deu para ler (vale a da cópia do quadro de Garantias)."""
    from ...engenharia import os_equipe
    try:
        subs = os_equipe._paginas_ate(f"work_orders_subtasks/?folio={int(folio)}", teto=1)
    except Exception:           # noqa: BLE001
        return None
    for s in subs:
        d = str(s.get("description") or "").lower()
        if "ticket" in d or "protocolo" in d:
            v = str(s.get("value") or "").strip()
            return "" if v in ("None", "False") else v
    return None


def _chamado_no_raiox(o: dict) -> dict:
    """Os blocos do chamado para o Raio X (`os_web/acomp_raiox.py` do OS Creator), com quem edita e exclui as observações
    (a regra da ponte). → o dicionário dos blocos, ou {"erro": motivo}: o resto da página abre do mesmo jeito."""
    import logging

    from ..oscreator import ponte
    try:
        ch = ponte.modulo_do_clone("os_web.acomp_raiox").blocos(o["os"], o, ticket=_ticket_da_os(o["os"]))
        ch["pode_obs"] = bool(ponte.obs_chamados().get("pode"))
    except Exception as e:      # noqa: BLE001 — o chamado que não monta não derruba a página da OS
        logging.warning("Raio X: o chamado da OS %s não montou (%s: %s)", o.get("os"), type(e).__name__, str(e)[:160])
        return {"erro": type(e).__name__}
    # as demandas do chamado (24/11/2026): a Nova demanda da Caixa de entrada dentro do chamado, para o supervisor de
    # campo da usina (ver `torres/comando/demandas_tela.contexto_do_chamado`)
    try:
        from ..comando.demandas_tela import contexto_do_chamado
        ch["demandas"] = contexto_do_chamado(int(o["os"]))
    except Exception as e:      # noqa: BLE001 — sem as demandas, o resto do chamado abre igual
        logging.warning("Raio X: as demandas da OS %s não abriram (%s)", o.get("os"), type(e).__name__)
        ch["demandas"] = {"erro": type(e).__name__, "demandas": []}
    return ch


def _kpi_das_demandas(ch: dict) -> dict | None:
    """O 2º número do Raio X na OS de chamado: as demandas abertas e o prazo mais perto (o mockup de 24/11/2026)."""
    dm = ch.get("demandas") or {}
    if dm.get("falta") or dm.get("erro"):
        return None
    n = dm.get("abertas") or 0
    valor = "Nenhuma aberta" if not n else ("1 aberta" if n == 1 else f"{n} abertas")
    nota = [("a mais perto vence ", False), (dm["proximo"], True)] if dm.get("proximo") else \
        [(f"{len(dm.get('demandas') or [])} no total", False)]
    return {"rotulo": "Demandas", "valor": valor, "grav": "alerta" if n else "", "nota": nota}


def _kpi_do_chamado(ch: dict) -> dict:
    """O 1º número do Raio X na OS de chamado: o status do chamado e o status geral, no lugar do status da Engenharia."""
    st = ch["c"].get("status_ch") or ""
    return {"rotulo": "Status do chamado", "valor": st or "Sem status", "grav": "",
            "nota": [("status geral: ", False), (ch.get("status_geral") or "—", True)]}


def _resposta_da_os(html: str, status: int, embutido: bool):
    """A resposta da página da OS. No modo embutido (o Raio X ao lado da gaveta do caso de ETM, rodada 4, Levi,
    06/12/2026), só a moldura da MESMA origem pode desenhá-la: `frame-ancestors 'self'` (e o `X-Frame-Options` para o
    navegador que não lê o CSP). A página de sempre não leva cabeçalho nenhum: segue fugindo da moldura pelo base.html."""
    from flask import make_response
    r = make_response(html, status)
    if embutido:
        r.headers["Content-Security-Policy"] = "frame-ancestors 'self'"
        r.headers["X-Frame-Options"] = "SAMEORIGIN"
    return r


def _embutido_do_pedido() -> bool:
    """O modo embutido só com o pedido explícito (`?embutido=1`; nos formulários da página, o campo `embutido`)."""
    return (request.values.get("embutido") or "") == "1"


def _pagina_da_os(folio: int, tela_id: str):
    import logging
    from urllib.parse import quote, urlencode

    from ...prefixo import na_raiz
    from ...engenharia import os_acompanhamento as O
    from ...engenharia import os_equipe
    eh_etm = tela_id == "etm"
    # o modo embutido (rodada 4, 06/12/2026): a página sem a casca, numa moldura da tela ETMs › Casos, ao lado da gaveta
    # (`base_embutido.html`); os links e as voltas que ficam na página da OS levam o `embutido` junto
    embutido = _embutido_do_pedido()
    # quem chega do Quadro da Performance ou de Garantias age na página como a Engenharia (09/11/2026); na OS de ETM,
    # quem age é a Performance, dona da tela desde 24/11/2026 (`_quem_pode_etm`)
    pode, _meu = _quem_pode_etm() if eh_etm else _quem_pode_na_os()
    # a volta e a OS de cada tela: o Quadro da equipe ou a tela ETMs; ou a de onde veio, pelo `?de=` (09/11/2026)
    fora = None if eh_etm else _volta_de(request.args.get("de"))
    torre, rota = (_torre_performance(), "torre_performance.") if eh_etm else (TORRE, "torre_engenharia.")
    base = {"torre": torre, "tela": torre.tela(tela_id), "folio": folio,
            "msg_ok": request.args.get("ok", ""), "msg_erro": request.args.get("erro", ""),
            "volta_endpoint": rota + tela_id, "volta_texto": fora[1] if fora else torre.tela(tela_id).nome,
            "volta_href": fora[0] if fora else url_for(rota + tela_id),
            # depois de trocar o responsável, a volta relê o Fracttal: o Quadro inteiro (?atualizar=1); nas ETMs, só esta
            # OS (?releia=<nº>, um pedido: a tela inteira são 15, e a volta de cada OS esbarrava na cota; 24/11/2026)
            "volta_atualizar": fora[0] if fora else (url_for(rota + tela_id, releia=folio) if eh_etm else
                                                     url_for(rota + tela_id, atualizar=1)),
            "de": str(request.args.get("de") or "").strip() if fora else "",
            "rota_os": "torre_performance.etm_os" if eh_etm else "torre_engenharia.equipe_os", "embutido": embutido}
    try:
        o = os_equipe.ler_os(folio)
    except Exception as e:      # noqa: BLE001 — Fracttal fora ou cota: a página diz, sem número chutado
        logging.warning("quadro da equipe: a OS %s não veio do Fracttal (%s: %s)", folio, type(e).__name__, str(e)[:160])
        return _resposta_da_os(render_template("engenharia/os_quadro.html", o=None, erro_fracttal=type(e).__name__,
                                               **base), 502, embutido)
    if not o:
        return _resposta_da_os(render_template("engenharia/os_quadro.html", o=None, nao_achou=True, **base), 404,
                               embutido)
    if eh_etm and not _eh_da_etm(o):
        return redirect(url_for("torre_engenharia.equipe_os", folio=folio, embutido=1 if embutido else None))
    lido = O.ler()
    erro_livro = "" if lido.get("lido_em") else (lido.get("erro") or "").split(":")[0]
    est = O.estado(lido["eventos"]).get(str(o["wid"])) or {}
    extra = {}
    kpis = _faixa_da_os(o, est, datetime.now(BRT), sem_livro=bool(erro_livro))
    if eh_etm:
        from ...performance.etm import marcas as M
        lm = M.ler()
        erro_marcas = "" if lm.get("lido_em") else (lm.get("erro") or "").split(":")[0]
        marcas = (M.estado(lm["eventos"]).get(str(o["wid"])) or {}) if not erro_marcas else {}
        checklist, erro_checklist = _checklist(o["os"])
        kpis = _faixa_da_etm(o, est, marcas, datetime.now(BRT))
        # as marcações entram na linha do tempo, junto do que a Engenharia comentou
        linha = list(est.get("eventos") or []) + [dict(e, evento="marca", texto="", rotulo=_rotulo_da_marca(e))
                                                  for e in marcas.get("eventos") or []]
        # as demandas da Caixa de entrada que citam esta OS (25/11/2026, Levi: "Tem que aparecer [...] Na linha do tempo
        # da OS"), com quem pediu, para quem, a situação e o último passo; o banco fora não derruba a página
        try:
            from ..performance.etm_tela import demandas_das
            for d in demandas_das({o["os"]}):
                q = datetime.fromisoformat(d["iso"].replace("Z", "+00:00")) if d["iso"] else None
                linha.append({"evento": "demanda", "texto": "", "quando": q, "quando_txt": d["quando"], "nome": d["de"],
                              "rotulo": f"Demanda para {d['para'] or 'alguém'}: {d['titulo']} ({d['situacao']})"
                                        + (f" · {d['ultimo']}" if d["ultimo"] else "")})
        except Exception:       # noqa: BLE001
            logging.exception("OS de ETM %s: as demandas não vieram para a linha do tempo", folio)
        linha.sort(key=lambda e: e.get("quando") or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
        # a marcação também é atualização (revisão final de 26/10/2026: a pílula dizia "sem atualização" com a
        # marcação de hoje e o número da Última atualização dizendo "hoje")
        ultimos = [d for d in (est.get("ultimo"), marcas.get("ultima")) if d]
        est = dict(est, eventos=linha, ultimo=max(ultimos) if ultimos else None)
        # as marcações por OS saíram da página em 03/12/2026: o diagnóstico e o estado são do caso da usina (o painel
        # "Caso desta OS"); as de antes dos casos seguem só na linha do tempo, acima
        extra["etm"] = {"caso": _caso_da_os(o["os"]), "checklist": checklist, "erro_checklist": erro_checklist}
    erro_filhas = ""
    try:
        fs = os_equipe.filhas(o["wid"])
        for f in fs:
            try:
                f["atividade"] = os_equipe.resposta_da_atividade(f["os"], f.get("coluna") == "concluida")
            except Exception:  # noqa: BLE001 — a resposta de uma filha não derruba a página: a linha diz que não leu
                f["atividade"] = None
    except Exception as e:      # noqa: BLE001
        fs, erro_filhas = [], type(e).__name__
    # a OS de chamado de garantia mostra o chamado no Raio X (16/11/2026, Levi: "A OS de garantia está abrindo um chamado
    # dentro do chamado ... o raio x da OS é uma evolução dessa visão de dentro"; no quiz, "Uma página só"): os blocos do
    # chamado entram na própria página, montados aqui (`_chamado_no_raiox`), e o status do chamado vira o 1º número. De
    # 11/11 a 16/11 era a tela do chamado do OS Creator numa moldura. É chamado quem veio de Garantias ou a OS que o livro
    # dos chamados tem
    chamado, extra_ult = None, []
    if _e_chamado(o["os"], request.args.get("de")):
        chamado = _chamado_no_raiox(o)
        if not chamado.get("erro"):
            kpis[0] = _kpi_do_chamado(chamado)
            kd = _kpi_das_demandas(chamado)
            if kd:
                kpis[1] = kd
            # a última observação do chamado também é atualização (18/12/2026), no número e na pílula do topo
            if not eh_etm and _iso(chamado.get("ultima_obs")):
                extra_ult = [(_iso(chamado["ultima_obs"]), "a última observação do chamado")]
                kpis[3] = _faixa_da_os(o, est, datetime.now(BRT), sem_livro=bool(erro_livro), extra=extra_ult)[3]
    # a cadeia do Raio X da OS (11/11/2026): as OS incluídas à mão, depois das filhas
    from ...engenharia import cadeia_os as C
    incluidas, erro_cadeia = C.do_banco(o["wid"])
    # quem pediu (11/11/2026, Levi: "se a OS tiver sido criada por solicitação deve ter quem foi o solicitante!"): a
    # leitura das solicitações do Fracttal que o sino já faz (as dos últimos 30 dias, sem pedido a mais); a OS mais
    # velha pergunta ao OS Creator depois que a página abre (engenharia-os.js, `data-solicitante-url`)
    try:
        from ...comando import solicitacoes_fracttal as SF
        solicitacao = SF.da_os(o["wid"], current_app._get_current_object())
    except Exception:           # noqa: BLE001 — sem a leitura: a página pergunta depois
        solicitacao = None
    # Levi, 24/10/2026: "Ao clicar em criar Solicitar OS a data do incidente deve ser a mesma da OS pai". O "Criar OS"
    # (25/10/2026: "Fará os mesmos preenchimentos automáticos que já faz na solicitação") leva a mesma sugestão ao Criar
    # OS do zero, que abre com as subtarefas padrão (`tradicional_web.SUBS_PADRAO`)
    sugestao = urlencode({"ativo": o.get("codigo") or "", "os_pai": o.get("wid") or "", "os_pai_folio": o["os"],
                          "data": o.get("evento_local") or ""})
    return _resposta_da_os(render_template(
        "engenharia/os_quadro.html", o=o, est=est, filhas=fs, erro_filhas=erro_filhas, erro_livro=erro_livro,
        incluidas=incluidas, erro_cadeia=erro_cadeia, solicitacao=solicitacao, chamado=chamado,
        solicitante_url=na_raiz(f"/os/api/os/{o['wid']}/solicitacao"),
        velha_em=datetime.fromtimestamp(lido["lido_em"], BRT).strftime("%H:%M") if lido.get("velha") else "",
        kpis=kpis, pode=pode and not erro_livro, **extra,
        topo=_topo_da_os(o, est, datetime.now(BRT), sem_livro=bool(erro_livro), extra=extra_ult),
        status=O.STATUS,
        prioridades=O.PRIORIDADES, nome_status=O.nome_status, nome_prioridade=O.nome_prioridade,
        prioridade_fracttal=PRIORIDADE_FRACTTAL.get(o.get("prioridade_fracttal") or "",
                                                    o.get("prioridade_fracttal") or ""),
        solicitar_url=na_raiz("/os/_nexus/ir") + "?" + urlencode({"url": "/os/solicitacao?" + sugestao}),
        criar_url=na_raiz("/os/_nexus/ir") + "?" + urlencode({"url": "/os/tradicional?" + sugestao}),
        # a seta do PDF de cada OS da cadeia vai ao OS Creator na sessão do Fracttal: sem ela, este login volta para cá
        login_fracttal=na_raiz("/os/login") + "?next=" + quote(
            "/os/_nexus/card/voltar?" + urlencode({"de": f"/t/{'performance' if eh_etm else 'engenharia'}/{tela_id}/os/{o['os']}"}, safe="/"), safe=""),
        comentar_url=na_raiz(f"/os/_nexus/engenharia/os/{o['wid']}/comentar"),
        # editar e apagar o comentário (30/10/2026): quem escreveu ou o administrador, pela ponte (a nota muda junto)
        comentario_url=na_raiz(f"/os/_nexus/engenharia/os/{o['wid']}/comentario"), meu=_meu,
        # as ações da OS (06/11/2026): os anexos e o Incluir anexo, pelo OS Creator; o accept e as regras são as dele
        anexos_url=na_raiz(f"/os/os/{o['wid']}/anexos"), incluir_url=na_raiz(f"/os/api/os/{o['wid']}/anexos"),
        regras_anexo=_regras_do_anexo(),
        # as tarefas da OS, uma a uma (06/11/2026): o cronômetro e as respostas pelo OS Creator
        tarefas_url=na_raiz(f"/os/api/os/{o['wid']}/tarefas"), tarefa_url=na_raiz(f"/os/api/os/{o['wid']}/tarefa"),
        motivos_url=na_raiz("/os/api/execucao/motivos"),
        acoes_tarefa=bool(pode and (session.get("admin") or TAREFAS_PARA_A_EQUIPE)),
        admin=bool(session.get("admin")),
        # a página de onde o comentário sai, sem o prefixo: o login do Fracttal volta para ela (a ponte confere)
        de_pagina=f"/t/{'performance' if eh_etm else 'engenharia'}/{tela_id}/os/{o['os']}", **base), 200, embutido)


# O cronômetro e as respostas por tarefa na página da OS (06/11/2026): os botões ficaram só com o administrador até a
# prova no Fracttal, e a prova passou (TESTE - PA, OS 18750 e 18751, 06/11/2026): iniciar, pausar com o motivo, retomar e
# concluir lidos de volta; encerrar o cronômetro deixa a tarefa Finalizada (o check); o concluir não lança outro registro
# (as horas não dobram); o anexo da tarefa fica nela. Desde então a Engenharia (quem classifica a OS) os vê. Voltar a
# False devolve os botões só ao administrador, se o Fracttal mudar.
TAREFAS_PARA_A_EQUIPE = True


def _regras_do_anexo() -> tuple[str, str]:
    """(o accept do seletor, a frase das regras) do Incluir anexo: os do OS Creator (`solic_eng_web`, os anexos da
    Solicitação de Engenharia), uma fonte só. Sem o clone, o seletor aceita tudo e o servidor recusa o que não vale."""
    from flask import current_app
    try:
        from ..oscreator.ponte import clone
        clone(current_app._get_current_object())
        from os_web import solic_eng_web as SE                 # noqa: E402
        return SE.ACEITAR, "%s · até %d MB cada, %d por vez" % (SE.tipos_aceitos(), SE.MAX_MB_ARQUIVO, SE.MAX_ARQUIVOS)
    except Exception:                                          # noqa: BLE001
        return "", ""


@bp.route("/equipe/os/<int:folio>/classificar", methods=["POST"])
def equipe_os_classificar(folio: int):
    import logging
    from urllib.parse import urlencode

    from ...engenharia import os_acompanhamento as O
    from ...engenharia import os_equipe
    from ...auth.origem import de_outro_site as _de_outro_site
    if _de_outro_site():
        abort(403)
    pode, _meu = _quem_pode_na_os()
    volta = url_for("torre_engenharia.equipe_os", folio=folio)
    # o `de` (de onde a página veio) segue no aviso da volta, se for um dos conhecidos (09/11/2026)
    de = str(request.form.get("de") or "").strip()
    de = {"de": de} if _volta_de(de) else {}
    if _embutido_do_pedido():           # a página no painel do Raio X volta no painel (rodada 4, 06/12/2026)
        de["embutido"] = "1"
    try:
        o = os_equipe.ler_os(folio)                     # a OS conferida agora no Fracttal, não o que o formulário diz
        if not o:
            raise O.Recusada(f"Não achei a OS {folio} no Fracttal")
        r = O.classificar(_os_para_gravar(o), request.form.get("status_id"), request.form.get("prioridade_id"),
                          session.get("usuario"), pode)
        partes = [x for x in (r["status"] and "status " + r["status"],
                              r["prioridade"] and "prioridade " + r["prioridade"]) if x]
        return redirect(volta + "?" + urlencode({"ok": "Salvo: " + " e ".join(partes) + ".", **de}), 303)
    except O.Recusada as e:
        return redirect(volta + "?" + urlencode({"erro": str(e), **de}), 303)
    except Exception as e:      # noqa: BLE001 — banco ou Fracttal fora: nada mudou (a trava recusa antes de gravar)
        logging.exception("quadro da equipe: o status da OS %s não gravou", folio)
        return redirect(volta + "?" + urlencode({"erro": FALHOU_BANCO.format(type(e).__name__), **de}), 303)


# A cadeia do Raio X da OS (Levi, 11/11/2026: "a pessoa digita a OS e ela é incluída na cadeia das OSs, a pessoa pode
# renomear como ficará a nomenclatura dessa OS na cadeia"): incluir, renomear e tirar, com quem pode mexer na página (o
# mesmo do status). A OS incluída é conferida no Fracttal antes de gravar; a volta é a da tela de onde veio (o Quadro da
# equipe ou ETMs, com o `de`)
# (a OS de ETM é da Performance desde 24/11/2026: a rota "torre_engenharia.etm_os" não existe mais, e a cadeia incluída
# na página da ETM voltava para um endpoint que não monta)
_ROTAS_DA_OS = ("torre_engenharia.equipe_os", "torre_performance.etm_os")


@bp.route("/equipe/os/<int:folio>/cadeia", methods=["POST"])
def equipe_os_cadeia(folio: int):
    import logging
    from urllib.parse import urlencode

    from ...engenharia import cadeia_os as C
    from ...engenharia import os_equipe
    from ...auth.origem import de_outro_site as _de_outro_site
    if _de_outro_site():
        abort(403)
    pode, _meu = _quem_pode_na_os()
    rota = request.form.get("rota") if request.form.get("rota") in _ROTAS_DA_OS else _ROTAS_DA_OS[0]
    volta = url_for(rota, folio=folio)
    de = str(request.form.get("de") or "").strip()
    de = {"de": de} if _volta_de(de) else {}
    if _embutido_do_pedido():           # a página no painel do Raio X volta no painel (rodada 4, 06/12/2026)
        de["embutido"] = "1"
    acao = request.form.get("acao")
    try:
        o = os_equipe.ler_os(folio)
        if not o:
            raise C.Recusada(f"Não achei a OS {folio} no Fracttal")
        osg = _os_para_gravar(o)
        if acao == "incluir":
            n = C.numero(request.form.get("os"))
            inc = os_equipe.ler_os(int(n))                # a OS incluída existe? (e o id dela, para o PDF da cadeia)
            if not inc:
                raise C.Recusada(f"Não achei a OS {n} no Fracttal")
            C.incluir(osg, n, inc.get("wid"), session.get("usuario"), pode, request.form.get("rotulo"))
            msg = f"OS {n} incluída na cadeia."
        elif acao == "renomear":
            C.renomear(osg, request.form.get("id"), request.form.get("rotulo"), session.get("usuario"), pode)
            msg = "Nome na cadeia salvo."
        elif acao == "tirar":
            C.tirar(osg, request.form.get("id"), session.get("usuario"), pode)
            msg = "OS tirada da cadeia."
        else:
            raise C.Recusada("Ação desconhecida na cadeia")
        return redirect(volta + "?" + urlencode({"ok": msg, **de}), 303)
    except C.Recusada as e:
        return redirect(volta + "?" + urlencode({"erro": str(e), **de}), 303)
    except Exception as e:      # noqa: BLE001 — banco ou Fracttal fora: nada mudou (a trava recusa antes de gravar)
        logging.exception("Raio X da OS: a cadeia da OS %s não gravou", folio)
        return redirect(volta + "?" + urlencode({"erro": FALHOU_BANCO.format(type(e).__name__), **de}), 303)


def _com_a_engenharia(oss: list[dict]) -> tuple[list[dict], str]:
    """Cada OS do quadro com o status e a prioridade da engenharia (o livro da OS) e o pulso da parada: a OS aberta sem
    atualização há mais de 7 dias, contando o registro da engenharia, as tarefas no Fracttal e a criação. Sem ler o
    livro, nenhum pulso: não dá para saber se a engenharia mexeu nela (o erro volta para a tela dizer)."""
    from ...engenharia import os_acompanhamento as O
    lido = O.ler()
    erro = "" if lido.get("lido_em") else (lido.get("erro") or "").split(":")[0] or "sem leitura"
    est = O.estado(lido["eventos"]) if not erro else {}
    agora = datetime.now(BRT)
    out = []
    for o in oss:
        e = est.get(str(o.get("wid"))) or {}
        ultima, _de = _ultima_da_os(o, e)
        out.append(dict(o, eng_status=O.nome_status(e.get("status_id")),
                        eng_prioridade=O.nome_prioridade(e.get("prioridade_id")),
                        eng_prioridade_id=e.get("prioridade_id") or 0,
                        ultima_iso=ultima.isoformat() if ultima else "",
                        parada=bool(not erro and O.parada(o["coluna"], ultima, agora))))
    return out, erro


@bp.route("/equipe")
def equipe():
    """O clique numa OS abre a página da OS da engenharia (Levi, 24/10/2026; até então era o card do OS Creator). Cada
    cartão leva o status e a prioridade da engenharia e o pulso da parada (`_com_a_engenharia`). Quem volta com
    ?atualizar=1 faz o quadro reler o Fracttal na hora."""
    from ...engenharia import os_equipe
    os_equipe.marcar_uso()          # o quadro segue relido por trás nas próximas 2 h (`os_equipe.manter_quente`)
    if request.args.get("atualizar") == "1":
        os_equipe.pedir_releitura(esperar=True, forcar=True)
    else:
        os_equipe.pedir_releitura(esperar=not os_equipe.dados()["lido"])
    d = os_equipe.dados()
    hoje = datetime.now(BRT).date()
    cards = supercards(d["os"], d["equipe"], hoje)
    cor = {c["id"]: c["cor"] for c in cards}
    ini = {c["id"]: c["iniciais"] for c in cards}          # as do supercard (pelo nome no Fracttal)
    oss = [dict(o, cor=cor.get(o["pid"], CORES_PESSOA[-1]), iniciais=ini.get(o["pid"]) or _iniciais(o["pessoa"]))
           for o in d["os"]]
    oss, erro_eng = _com_a_engenharia(oss)
    # a OS de análise de um crítico da Confiabilidade ganha o visual dele (Levi, 30/10/2026: "quero que o crítico também
    # tenha um visual diferente no quadro da equipe. Pode ser uma cor quente lembrando algo crítico")
    from ...engenharia import acompanhamento as AC
    lido_ac = AC.ler()
    dos_criticos = ({str(a["os_id"]) for a in AC.estado(lido_ac["eventos"]).values() if a.get("os_id")}
                    if lido_ac.get("lido_em") else set())
    oss = [dict(o, critico=str(o.get("wid")) in dos_criticos) for o in oss]
    piso = (hoje - timedelta(days=JANELA_CONCLUIDAS)).isoformat()
    return render_template(
        "engenharia/equipe.html", torre=TORRE, tela=TORRE.tela("equipe"), cards=cards, oss=oss,
        kpis=faixa_kpis(oss, hoje, JANELA_CONCLUIDAS, sem_engenharia=bool(erro_eng)),
        faltam=d["faltam"], erro=d["erro"], colunas=os_equipe.COLUNAS, erro_eng=erro_eng,
        hoje=hoje.isoformat(), piso_concluidas=piso, janela=JANELA_CONCLUIDAS, dias_faixa=DIAS_FAIXA,
        lido=datetime.fromtimestamp(d["lido"], BRT).strftime("%H:%M") if d["lido"] else "—")


# ── FMEA e causa raiz (29/10/2026) ──────────────────────────────────────────────────────────────────────────────────
# Levi: "Tem que ter emitir FEMEA emitir causa raiz do pcm.gridco.com.br use como referência e implemente". As folhas são
# as do painel do PCM (o livro e as regras em nexus/engenharia/fmea.py; a biblioteca em biblioteca_falhas.py). Aqui: a
# folha de emitir (os campos, já com o que o Nexus mede e o que a biblioteca sugere), a página do emitido (só leitura,
# para imprimir ou salvar em PDF pelo navegador), a lista e o bloco da gaveta. Emite quem pode agir no acompanhamento (o
# administrador e o setor Engenharia, com login de pessoa); ler, quem vê a tela.
# as três ações da causa raiz sem padrão da biblioteca: o texto vira a dica do campo e a nota GUT já vem (o PCM)
SUGESTAO_GUT = (("Corretiva definitiva", 5, 5, 4), ("Bloqueio da recorrência", 4, 4, 4),
                ("Revisão do plano preventivo", 3, 3, 4))


def _ativo_da_conf(cod: str) -> dict | None:
    """O ativo da Confiabilidade pelo código: o de Ativos com sinal (com as OS da janela) ou o da conta de
    disponibilidade (sem OS na janela)."""
    from ...dados.equipamento import canon
    d = _dados()["dados"]
    c = canon(cod)
    c = canon((d.get("codigoHoje") or {}).get(c, c))
    if not c:
        return None
    return (next((s for s in d["sinais"] if canon(s["cod"]) == c), None)
            or next((a for a in d["ativos"] if canon(a["cod"]) == c), None))


def _ativo_da_revisao(u: dict) -> dict:
    """O ativo como a revisão anterior o guardou: a nova revisão de um ativo que saiu da janela da Confiabilidade."""
    return {**(u.get("medido") or {}), **(u.get("ativo") or {}), "cod": u["cod"], "os": u.get("os") or [],
            "usina_id": u.get("usina_id"), "ligada_por": u.get("usina_ligada_por")}


def _sugestoes(tipo: str, a: dict) -> dict:
    """O que a biblioteca sugere para a folha nova, pelo que reconhece nas OS do ativo (o que a folha pinta de verde).
    Sem padrão reconhecido, só a nota GUT da causa raiz vem (a do PCM); a severidade e a detecção da criticidade são o
    valor de partida das listas, não sugestão da biblioteca."""
    from ...engenharia import biblioteca_falhas as B
    p = B.pre(a)
    b = p["padrao"]
    s: dict = {}
    if tipo == "fmea":
        if b:
            s.update(modo_1=b["modo"], efeito_1=b["efeito"], causa_1=b["causa"], tipo_falha=b["tipo_falha"],
                     sev=b["sev"], det=b["det"], **{f"acao_{i}": t for i, (t, *_n) in enumerate(b["acoes"], 1)})
        return s
    for i, (t, g, u, tt) in enumerate(b["acoes"] if b else SUGESTAO_GUT, 1):
        s.update({f"g_{i}": g, f"u_{i}": u, f"t_{i}": tt})
        if b:
            s[f"acao_{i}"] = t
    if b:
        ultima = ((a.get("os") or [{}])[0] or {}).get("d") or ""
        s.update(descricao=f"{b['modo']}. {p['n_padrao']} ocorrências em 30 dias ({p['fontes']})."
                           + (f" Última: {ultima}." if ultima else ""),
                 causa_raiz=b["pq"][4], tipo_falha=b["tipo_falha"], causa=b["causa"], deteccao_metodo=b["det_txt"],
                 **{f"pq_{i}": t for i, t in enumerate(b["pq"], 1)})
    return s


def _login_fracttal(de: str = "/t/engenharia/confiabilidade") -> str:
    """O login do Fracttal do OS Creator, que volta para a tela `de` (o aviso do PDF da OS, sem a sessão dele)."""
    from urllib.parse import quote

    from ...prefixo import na_raiz
    return na_raiz("/os/login") + "?next=" + quote("/os/_nexus/card/voltar?" + urlencode({"de": de}, safe="/"), safe="")


def _faixa_rpn(r) -> str:
    return "" if not r else "alto" if r >= 150 else "medio" if r >= 60 else "baixo"


def _br(iso) -> str:
    try:
        return date.fromisoformat(str(iso)[:10]).strftime("%d/%m/%Y")
    except ValueError:
        return str(iso or "")


def _nome_do_login() -> str:
    u = session.get("usuario") or {}
    return " ".join(str(u.get("nome") or "").split())


def _acomp_txt(acomp: dict | None) -> str:
    if not acomp:
        return "sem acompanhamento aberto"
    desde = acomp.get("desde")
    return (f"com {acomp['responsavel']['nome'] or 'alguém da Engenharia'}"
            + (f" desde {desde.strftime('%d/%m/%Y')}" if desde else ""))


def _folha_ctx(**kw) -> dict:
    from ...engenharia import fmea as F
    return dict(torre=TORRE, tela=TORRE.tela("fmea"), TIPOS=F.TIPOS, tipos_falha=F.TIPOS_FALHA,
                rotulo_falha=dict(F.TIPOS_FALHA), h=_h, pct=_pct, br=_br, faixa_rpn=_faixa_rpn,
                acoes_ph=[t for t, *_n in SUGESTAO_GUT], **kw)


def _folha(tipo: str, a: dict, valores: dict, sug: dict, *, ant: dict | None = None, erro: str = "",
           status: int = 200):
    """A folha de emitir. `valores` = o que vai nos campos; `sug` = o que a biblioteca e o Nexus sugerem (o campo que
    ainda tem a sugestão fica verde); `ant` = o relatório do qual esta é a nova revisão."""
    from ...engenharia import acompanhamento as AC
    from ...engenharia import biblioteca_falhas as B
    pode, _ = _quem_pode()
    p = B.pre(a)
    lido = AC.ler()
    hoje = _dados()["dados"].get("codigoHoje")
    acomp = AC.aberto_de(AC.estado(lido["eventos"], hoje), a["cod"], hoje) if lido.get("lido_em") else None
    v = {k: ("" if x is None else str(x)) for k, x in valores.items()}
    marcados = {k for k, x in sug.items() if str(x) == v.get(k, "")}
    occ = B.ocorrencia(a.get("nFalha"))
    sev, det = AC._int(v.get("sev")) or p["sev"], AC._int(v.get("det")) or p["det"]
    n_os = len(a.get("os") or [])
    if ant:
        dica = (f"Nova revisão do {ant['numero']}: a folha vem com a {ant['ultima']['rev_txt']}; mude o que for preciso "
                "e emita. A revisão anterior continua guardada.")
    elif p["padrao"]:
        dica = (f"A biblioteca reconheceu o padrão \"{p['padrao']['nome']}\" em {p['n_padrao']} de {n_os} OS "
                f"({p['fontes']}): os campos verdes vieram dela; os amarelos são da engenharia.")
    elif p["so_servico"]:
        dica = "As OS deste ativo são serviço, não falha: a biblioteca não tem o que sugerir."
    else:
        dica = (f"A biblioteca não reconheceu padrão nas {n_os} OS deste ativo: preencha à mão (o padrão novo entra na "
                "biblioteca depois).")
    proxima = (max(r["revisao"] for r in ant["revisoes"]) + 1) if ant else 0
    return render_template(
        "engenharia/fmea_folha.html", **_folha_ctx(
            editar=True, tipo=tipo, a=a, m=a, oss=a.get("os") or [], p=p, v=v, sug=marcados, pode=pode,
            numero=ant["numero"] if ant else "", de=ant["numero"] if ant else "", rev_txt=f"R{proxima:02d}",
            data_txt=datetime.now(BRT).strftime("%d/%m/%Y"), occ=occ, sev=sev, det=det, rpn=occ * sev * det,
            acomp_txt=_acomp_txt(acomp), funcao=B.funcao(a.get("fam")), dica=dica, erro=erro, aviso="",
            autor="", revisoes=[], rev=None,
            volta_endpoint="torre_engenharia.fmea_ver" if ant else "torre_engenharia.confiabilidade",
            volta_args={"numero": ant["numero"]} if ant else {},
            volta_texto=ant["numero"] if ant else "Confiabilidade")), status


@bp.route("/fmea")
def fmea():
    from ...engenharia import fmea as F
    return _lista_fmea(F)


def _lista_fmea(F, erro_ativo: str = "", status: int = 200):
    lido = F.ler()
    rels = F.relatorios(lido["linhas"])
    tipo = request.args.get("tipo") if request.args.get("tipo") in F.TIPOS else ""
    q = (request.args.get("q") or "").strip().lower()

    def passa(r):
        u = r["ultima"]
        texto = f"{r['numero']} {u['cod']} {u['ativo'].get('nome') or ''} {u['ativo'].get('usina') or ''} {u['autor']}"
        return (not tipo or r["tipo"] == tipo) and (not q or q in texto.lower())
    pode, _ = _quem_pode()
    return render_template(
        "engenharia/fmea.html", torre=TORRE, tela=TORRE.tela("fmea"), lista=[r for r in rels if passa(r)],
        contas={"todos": len(rels), **{t: sum(r["tipo"] == t for r in rels) for t in F.TIPOS}}, TIPOS=F.TIPOS,
        tipo=tipo, q=request.args.get("q", ""), pode=pode, url=_url, faixa_rpn=_faixa_rpn, erro_ativo=erro_ativo,
        erro="" if lido.get("lido_em") else (lido.get("erro") or "").split(":")[0],
        velha_em=datetime.fromtimestamp(lido["lido_em"], BRT).strftime("%H:%M") if lido.get("velha") else ""), status


@bp.route("/fmea/novo")
def fmea_novo():
    from ...engenharia import fmea as F
    pode, _ = _quem_pode()
    if not pode:
        abort(403)
    de, ant = (request.args.get("de") or "").strip(), None
    if de:
        ant = F.achar(F.relatorios(F.ler(forcar=True)["linhas"]), de)
        if not ant:
            abort(404)
        tipo, cod = ant["tipo"], ant["ultima"]["cod"]
    else:
        tipo, cod = request.args.get("tipo", ""), (request.args.get("ativo") or "").strip()
        if tipo not in F.TIPOS:
            abort(404)
    # a nova revisão corrige a análise sobre o que a anterior mediu (a foto dela): medir de novo trocaria a ocorrência e
    # o RPN sem ninguém pedir (revisão de 29/10/2026)
    a = _ativo_da_revisao(ant["ultima"]) if ant else _ativo_da_conf(cod)
    if not a:
        return _lista_fmea(F, erro_ativo=f"O ativo {cod or '(sem código)'} não está na Confiabilidade agora (sem OS de "
                                         "falha lida): abra o ativo pela Confiabilidade para emitir.", status=404)
    sug = _sugestoes(tipo, a)
    # a folha nova já diz quem elabora (o login); a nova revisão vem como a anterior estava
    valores = dict(ant["ultima"]["campos"]) if ant else dict(sug, **({"elaboracao": _nome_do_login()}
                                                                    if tipo == "fmea" and _nome_do_login() else {}))
    return _folha(tipo, a, valores, sug, ant=ant)


@bp.route("/fmea/emitir", methods=["POST"])
def fmea_emitir():
    import logging

    from ...dados import livros
    from ...engenharia import acompanhamento as AC
    from ...engenharia import fmea as F
    from ...auth.origem import de_outro_site as _de_outro_site
    if _de_outro_site():
        abort(403)
    pode, _ = _quem_pode()
    if not pode:
        abort(403)
    form = request.form.to_dict()
    tipo, cod, de = form.get("tipo", ""), (form.get("cod") or "").strip(), (form.get("de") or "").strip()
    ant = F.achar(F.relatorios(F.ler(forcar=True)["linhas"]), de) if de else None
    a = _ativo_da_revisao(ant["ultima"]) if ant else _ativo_da_conf(cod)
    if tipo not in F.TIPOS or not a:
        return _lista_fmea(F, erro_ativo=f"O ativo {cod or '(sem código)'} não está na Confiabilidade agora: nada foi "
                                         "emitido.", status=404)
    sug = _sugestoes(tipo, a)
    lido = AC.ler(forcar=True)
    hoje = _dados()["dados"].get("codigoHoje")
    acomp = AC.aberto_de(AC.estado(lido["eventos"], hoje), cod, hoje) if lido.get("lido_em") else None
    try:
        nova = F.emitir(tipo, a, form, session.get("usuario"), pode, acompanhamento_id=(acomp or {}).get("id"),
                        de=de or None, hoje=hoje)
    except F.Recusada as e:
        return _folha(tipo, a, form, sug, ant=ant, erro=str(e), status=400)
    except Exception as e:      # noqa: BLE001 — banco fora: a folha volta com o que foi digitado
        logging.exception("fmea: a emissão do %s de %s não gravou", tipo, cod)
        recusada = getattr(livros, "GravacaoRecusada", None)
        if isinstance(e, livros.GravacaoErro) and not (recusada and isinstance(e, recusada)):
            erro = ("Gravei, mas a conferência do banco não bateu: confira a lista do FMEA e causa raiz antes de emitir "
                    "de novo, para não emitir duas vezes.")
        else:
            erro = FALHOU_BANCO.format(type(e).__name__)
        return _folha(tipo, a, form, sug, ant=ant, erro=erro, status=503)
    return redirect(url_for("torre_engenharia.fmea_ver", numero=nova["numero"], emitido=1), 303)


@bp.route("/fmea/<numero>")
def fmea_ver(numero: str):
    from ...engenharia import acompanhamento as AC
    from ...engenharia import biblioteca_falhas as B
    from ...engenharia import fmea as F
    r = F.achar(F.relatorios(F.ler()["linhas"]), numero)
    if not r:
        abort(404)
    rev = request.args.get("rev", "")
    u = next((x for x in r["revisoes"] if str(x["revisao"]) == rev), r["ultima"])
    pode, _ = _quem_pode()
    a = {**(u["ativo"] or {}), "cod": u["cod"]}
    acomp = None
    if u["acompanhamento_id"]:
        lido = AC.ler()
        acomp = AC.estado(lido["eventos"]).get(u["acompanhamento_id"]) if lido.get("lido_em") else None
    aviso = (f"Emitido: {r['numero']} {u['rev_txt']}. Para imprimir ou salvar em PDF, use Imprimir / PDF."
             if request.args.get("emitido") else "")
    return render_template(
        "engenharia/fmea_folha.html", **_folha_ctx(
            editar=False, tipo=u["tipo"], a=a, m=u["medido"] or {}, oss=u["os"],
            p=dict(B.pre({**(u["medido"] or {}), **a, "os": u["os"]}), padrao=B.POR_CHAVE.get(u["padrao"])),
            v={k: ("" if x is None else str(x)) for k, x in (u["campos"] or {}).items()}, sug=set(), pode=pode,
            numero=r["numero"], de="", rev_txt=u["rev_txt"], data_txt=u["data_txt"], occ=u["occ"], sev=u["sev"],
            det=u["det"], rpn=u["rpn"],
            acomp_txt=_acomp_txt(acomp) if u["acompanhamento_id"] else "sem acompanhamento aberto na emissão",
            funcao=B.funcao(a.get("fam")), dica="", erro="", aviso=aviso, autor=u["autor"], revisoes=r["revisoes"],
            rev=u, volta_endpoint="torre_engenharia.fmea", volta_args={}, volta_texto="FMEA e causa raiz"))


def _relatorios_por_ativo(hoje: dict | None = None) -> dict:
    """{código canônico: os relatórios do ativo} para a gaveta (`hoje` = {código antigo: o de hoje}); o banco fora não
    derruba a gaveta (fica sem a lista)."""
    import logging

    from ...engenharia import fmea as F
    try:
        return F.por_ativo(F.relatorios(F.ler()["linhas"]), hoje)
    except Exception as e:      # noqa: BLE001
        logging.warning("confiabilidade: os relatórios de FMEA e causa raiz não vieram (%s: %s)", type(e).__name__,
                        str(e)[:160])
        return {}
