"""A Visão do gestor (Usinas 360°, 30/11/2026): quem vê, a página e os dois pedaços que ela pede no clique (a gaveta de
uma semana e o ofensor de uma usina). As contas são puras, em `nexus/campo/visao_gestor.py`; aqui, as fontes (cada uma no
try dela) e o filtro.

Levi, 30/11/2026: "só vai aparecer para administradores e gestores de contrato". Não existe setor de gestor de contrato:
a pessoa é gestora quando o e-mail do login é o da ficha do `gestor_contrato_id` de alguma usina MOBILIZADA do cadastro
(só pelo e-mail, nunca pelo nome; a conta mora em `nexus/campo/gestores.py`). Usina que saiu da operação ou ainda não mobilizou não faz
ninguém gestor: o gestor dela não tem o que ver ali.

Duas guardas, de propósito: o item do menu (`setor_telas.acesso`, que pergunta a `campo/gestores`) e o portão da própria
tela (`quem_ve_o_gestor`), porque o portão por setor fica desligado sem a NEXUS_PESSOA_HMAC (e nos testes) e a marca de
outro setor em Base -> Acessos abriria a tela. O cliente (sessão de cliente ou Modo cliente) nunca vê."""

import logging
import threading
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from flask import current_app, render_template, request, session

from ...auth import setor_telas
from ...campo import gestores, visao, visao_gestor
from . import CAMPOS_DA_BUSCA, bp

_log = logging.getLogger(__name__)

REGRA = "A Visão do gestor é dos administradores e dos gestores de contrato do cadastro."


def _usuario() -> tuple[str, str]:
    u = session.get("usuario")
    if not isinstance(u, dict):
        return "", ""
    return str(u.get("email") or "").strip().lower(), str(u.get("nome") or "").strip()


def _e_cliente() -> bool:
    return session.get("via") == "cliente" or setor_telas.em_modo_cliente()


def quem_ve_o_gestor() -> dict:
    """{"pode", "aviso", "pessoa_id", "nome"}: o administrador, ou o gestor de contrato do cadastro; o cliente, nunca."""
    vazio = {"pode": False, "aviso": REGRA, "pessoa_id": None, "nome": ""}
    if _e_cliente():
        return vazio
    email, nome = _usuario()
    # a rota não é o portão: pode esperar a lista de gestores (esperar=True); só o e-mail da ficha vale, nunca o nome
    p = gestores.gestor_do_login(current_app, email, esperar=True)
    if session.get("admin"):
        return {"pode": True, "aviso": "", "pessoa_id": p["pessoa_id"] if p else None,
                "nome": (p or {}).get("nome") or nome}
    if not session.get("logado") or not email:
        return vazio
    if not p:
        return vazio
    return {"pode": True, "aviso": "", "pessoa_id": p["pessoa_id"], "nome": p["nome"]}


@bp.route("/gestor")
def gestor():
    """A Visão do gestor: o raio-x PR × OS, os chamados em aberto, as tarefas por semana e os contratos das usinas do
    filtro (`_pagina`). Sem poder: 403 com a regra."""
    quem = quem_ve_o_gestor()
    extra = _pagina(request.args, quem) if quem["pode"] else {}
    r = current_app.make_response(render_template("campo/gestor.html", quem=quem, regra=REGRA, **extra))
    r.status_code = 200 if quem["pode"] else 403
    r.headers["Cache-Control"] = "no-store"
    return r


# ── a página (Levi, 30/11/2026; maquete aprovada em docs/mockups/visao-do-gestor) ─────────────────────────────────────
# Cada número é o da tela dona e cada fonte está no try dela: a que falha vira o aviso do quadro dela e o resto sai
# ("sem dado não se inventa": nunca um zero no lugar do que não foi lido). Nada aqui chama o Fracttal, a SunOp, a PV
# Operation ou a plataforma: a cascata do ofensor é lida no clique (`gestor_ofensor`) e a gaveta da semana também
# (`gestor_semana`). A Gestão PCM nunca é esperada (`ler_gestao_sem_esperar`: sem a cópia, "carregando" e o JS tenta de
# novo em 15 s).
SEMANAS_NA_TELA = 8          # Levi, 30/11/2026: as últimas 8 semanas, a corrente à direita, com setas para as anteriores
RECUO_MAX = 104              # as setas voltam até 2 anos (a Gestão PCM traz o ano)
# o desenho do gráfico (o da maquete aprovada): um grupo de 3 colunas por semana, o número em cima de cada coluna
_G = {"x0": 30, "passo": 166, "grupo": 150, "barra": 38, "vao": 44, "base": 200, "alto": 170, "larg_extra": 14}
_COLUNAS = (("programadas", "vg-b1"), ("criadas", "vg-b2"), ("executadas", "vg-b3"))


def _n(v) -> str:
    """Um inteiro em pt-BR (ponto no milhar); sem número, o travessão."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return "—"
    return f"{int(v):,}".replace(",", ".")


def _pct(v, casas: int = 1) -> str:
    """Um percentual em pt-BR ("71,2%"); sem número, o travessão."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return "—"
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".") + "%"


def _curto(erro) -> str:
    return str(erro or "").strip()[:140]


def _recuo(args) -> int:
    """Quantas semanas antes da corrente termina o gráfico (as setas): múltiplo de 8, de 0 a `RECUO_MAX`."""
    try:
        n = int(str(args.get("recuo") or "0").strip())
    except ValueError:
        return 0
    return max(0, min(RECUO_MAX, n)) // SEMANAS_NA_TELA * SEMANAS_NA_TELA


def _filtros(args) -> dict:
    """Os filtros do pedido que seguem adiante (o relatório, a gaveta, as setas), na ordem da tela. O `gestor` vazio
    segue (é "todos"); sem `gestor` no endereço, o padrão (as usinas de quem entrou)."""
    out = {}
    for k in ("gestor", "cliente", "equipe", "q"):
        v = args.get(k)
        if v is not None and (str(v).strip() or k == "gestor"):
            out[k] = str(v).strip()
    return out


def _endereco(caminho: str, params: dict) -> str:
    return caminho + ("?" + urlencode(params) if params else "")


def _grafico(semanas: list[dict]) -> dict:
    """As coordenadas do SVG das tarefas por semana (o desenho da maquete): a altura de cada coluna proporcional à maior
    das três contas na janela; o número sempre em cima (zero também, na linha da base)."""
    g = _G
    maior = max((s[c] for s in semanas for c, _ in _COLUNAS), default=0)
    grupos = []
    for i, s in enumerate(semanas):
        x = g["x0"] + i * g["passo"]
        barras = []
        for j, (campo, cls) in enumerate(_COLUNAS):
            # a conta acima de zero nunca vira coluna de altura zero ao lado de uma grande: no mínimo 2 px
            h = max(round(g["alto"] * s[campo] / maior), 2 if s[campo] > 0 else 0) if maior else 0
            bx = x + 10 + j * g["vao"]
            barras.append({"campo": campo, "cls": cls, "v": s[campo], "x": bx, "y": g["base"] - h, "h": h,
                           "cx": bx + g["barra"] // 2, "ty": g["base"] - h - 6})
        grupos.append({**s, "x": x, "cx": x + g["grupo"] // 2, "barras": barras})
    return {"grupos": grupos, "larg": g["x0"] + len(semanas) * g["passo"] + g["larg_extra"], "base": g["base"],
            "grupo": g["grupo"], "barra": g["barra"]}


def _pagina(args, quem: dict) -> dict:
    """Tudo o que a página mostra, cada fonte no try dela: a que falha vira o aviso do quadro dela."""
    from collections import Counter

    from ...campo import responsaveis as campo_resp
    from ...pcm import fonte as pcm_fonte
    agora = visao._agora()
    hoje = agora.date()

    # as usinas: as linhas da Visão do responsável (a conta pronta de 5 min) e o cadastro (o gestor de cada usina)
    todas, erros, sem_usinas, info = [], {}, "", {}
    try:
        leitura_v = campo_resp.visao_responsaveis()
        d = leitura_v.dados or {}
        todas, erros = d.get("usinas") or [], d.get("erros") or {}
        info = d.get("info") or {}
        if getattr(leitura_v, "erro", None) and not todas:
            sem_usinas = _curto(leitura_v.erro)
        elif not todas:
            sem_usinas = "a Visão do responsável veio sem nenhuma usina"
    except Exception as e:      # noqa: BLE001 — sem a Visão a página diz, nunca mostra "nenhuma usina"
        _log.exception("Visão do gestor: a Visão do responsável não abriu")
        sem_usinas = type(e).__name__
    base, por_id, sem_cadastro, cadastro_velho = None, {}, "", ""
    try:
        base, cadastro_velho = _base_guardada()
        por_id = getattr(base, "por_id", None) or {}
    except Exception as e:      # noqa: BLE001 — sem o cadastro, o filtro do gestor cai no nome e as semanas não ligam
        _log.exception("Visão do gestor: o cadastro não abriu")
        sem_cadastro = _curto(e) or type(e).__name__
    gestor_id_de = (lambda uid: visao.D._id((por_id.get(uid) or {}).get("gestor_contrato_id"))) if base else None
    args, grafia_padrao = _sem_o_gestor_padrao(args, quem, todas, gestor_id_de)
    uids = usinas_do_filtro(args, quem, todas, gestor_id_de)
    usinas = [u for u in todas if u.get("usina_id") in uids]

    # o cabeçalho e os filtros digitáveis (as listas são das usinas do gestor escolhido, como o Cliente do Painel)
    pedido = args.get("gestor")
    so_gestor = usinas_do_filtro({} if pedido is None else {"gestor": pedido}, quem, todas, gestor_id_de)
    do_gestor = [u for u in todas if u.get("usina_id") in so_gestor]
    if (pedido is None and not quem.get("pessoa_id")) or (pedido is not None and _e_todos(pedido)):
        nome, valor_gestor, carteira = "Todos os gestores", TODOS, True
    elif pedido is None:
        valor_gestor = grafia_padrao
        nome, carteira = quem.get("nome") or valor_gestor, False
    else:
        nome = next((u.get("gestor") for u in todas
                     if _sem_acento(u.get("gestor") or visao.SEM_GESTOR) == _sem_acento(pedido)), pedido.strip())
        valor_gestor, carteira = nome, False
    clientes_f = Counter(str(u.get("cliente")).strip() for u in usinas if str(u.get("cliente") or "").strip())
    equipes_f = {u.get("equipe") for u in usinas if u.get("equipe") and u.get("equipe") != visao.SEM_EQUIPE}
    cab = {"nome": nome, "carteira": carteira, "usinas": len(usinas), "clientes": len(clientes_f),
           "equipes": len(equipes_f)}
    cliente_pedido, equipe_pedida = args.get("cliente") or "", args.get("equipe") or ""
    # `padrao`: o campo do gestor com o gestor de quem entrou; o JS não o manda junto com a busca e os outros filtros
    filtro = {"gestor": valor_gestor, "padrao": valor_gestor if pedido is None and quem.get("pessoa_id") else "",
              "cliente": "" if _e_todos(cliente_pedido) else cliente_pedido,
              "equipe": "" if _e_todos(equipe_pedida) else equipe_pedida, "q": args.get("q") or "",
              "gestores": [TODOS] + sorted({u.get("gestor") or visao.SEM_GESTOR for u in todas},
                                           key=lambda n: (n == visao.SEM_GESTOR, _sem_acento(n))),
              "clientes": [TODOS_CLIENTES] + sorted({u.get("cliente") for u in do_gestor if u.get("cliente")},
                                                    key=_sem_acento),
              "equipes": [TODAS_EQUIPES] + sorted({u.get("equipe") for u in do_gestor if u.get("equipe")},
                                                  key=_sem_acento)}

    # o raio-x por usina e os três números do alto (sem o PR ou sem as OS, os alertas não se fazem: sem dado)
    rx = visao_gestor.raio_x(usinas)
    sem_pr, sem_os = _curto(erros.get("metas")), _curto(erros.get("manut"))
    # revisão final, 01/12/2026: o livro de origem vazio (`publicado` False, sem erro nenhum) é fonte fora do mesmo jeito:
    # "nenhuma OS que mapeie a perda" e "0 atrasadas" seriam inventados. A chave `publicado` ausente = publicado
    def _nao_publicado(k):
        return not sem_usinas and (info.get(k) or {}).get("publicado") is False
    pr_nao_pub = not sem_pr and _nao_publicado("metas")
    os_nao_pub = not sem_os and _nao_publicado("manut")
    if pr_nao_pub:
        sem_pr = "livro ainda vazio"
    if os_nao_pub:
        sem_os = "livro ainda vazio"
    if sem_os or pr_nao_pub:      # sem o livro das metas o PR de uma linha velha não vale para acusar ofensor
        for l in rx["linhas"]:
            l["alertas"], l["alerta"] = [], ""
    # revisão final, 01/12/2026: sem nenhuma usina avaliável (todas sem PR/previsto, ou nenhuma linha) o 0 verde seria um
    # "tudo bem" que ninguém mediu: os números ficam em "—"
    avaliavel = any(not l.get("sem_dado") for l in rx["linhas"])
    alertas_ok = not (sem_usinas or sem_pr or sem_os) and avaliavel
    kpis = {"ofensor": rx["n_ofensor"] if alertas_ok else None, "campo": rx["n_campo"] if alertas_ok else None,
            "os": rx["os_abertas"] if not (sem_usinas or sem_os) else None,
            "atrasadas": rx["atrasadas"] if not (sem_usinas or sem_os) else None}
    rx_avisos = []
    if sem_usinas:
        rx_avisos.append(f"Não consegui ler as usinas agora ({sem_usinas}): sem dado, e nada aqui vira zero.")
    if pr_nao_pub:
        rx_avisos.append("A meta do mês ainda não chegou ao banco (a plataforma publica o Gerencial de hora em hora): o "
                         "PR e os dois alertas ficam sem dado.")
    elif sem_pr:
        rx_avisos.append(f"Não consegui ler o PR do mês agora ({sem_pr}): o PR e os dois alertas ficam sem dado.")
    if os_nao_pub:
        rx_avisos.append("As OS do Fracttal ainda não chegaram ao banco (o Nexus as lê de hora em hora): as colunas de "
                         "OS e os dois alertas ficam sem dado.")
    elif sem_os:
        rx_avisos.append(f"Não consegui ler as OS agora ({sem_os}): as colunas de OS e os dois alertas ficam sem dado.")
    if erros.get("limpeza"):
        rx_avisos.append(f"Não consegui ler a sujidade e a vegetação das rondas agora ({_curto(erros['limpeza'])}).")
    if sem_cadastro and not sem_usinas:
        rx_avisos.append(f"Não consegui ler o cadastro agora ({sem_cadastro}): o filtro do gestor vale pelo nome.")
    if cadastro_velho and not sem_usinas:
        rx_avisos.append(f"Cadastro: {cadastro_velho}.")

    # os chamados em aberto (o fato dos chamados, pela Visão) e a última observação de cada um (o OS Creator)
    ch, ch_aviso, obs_aviso, obs_velha = None, "", "", ""
    if sem_usinas:
        ch_aviso = f"Não consegui ler as usinas agora ({sem_usinas})."
    elif erros.get("chamados"):
        ch_aviso = f"Não consegui ler os chamados agora ({_curto(erros['chamados'])})."
    elif (info.get("chamados") or {}).get("publicado") is False:
        ch_aviso = ("Os chamados ainda não chegaram ao banco: o Nexus publica as OS de acompanhamento de chamado de hora "
                    "em hora.")
    else:
        try:
            ultimas, obs_aviso = _ultimas_obs()
        except Exception as e:      # noqa: BLE001 — sem as observações, a coluna Atualizado fica sem dado
            _log.exception("Visão do gestor: as observações dos chamados não abriram")
            ultimas, obs_aviso = None, type(e).__name__
        try:
            ch = visao_gestor.chamados(usinas, ultimas or {}, hoje)
            if ultimas is None:
                # sem as observações a abertura NÃO vale como a última atualização (essa régua é para o chamado sem
                # observação nenhuma): a coluna fica "—" e o número dos 10+ dias some
                for g in ch["grupos"]:
                    for i in g["itens"]:
                        i["atualizado_ha"], i["atualizado_cor"] = None, ""
                ch["sem_atualizacao_10"] = None
                obs_aviso = obs_aviso or "sem resposta"
            else:
                obs_aviso, obs_velha = "", obs_aviso
        except Exception as e:      # noqa: BLE001
            _log.exception("Visão do gestor: os chamados não montaram")
            ch, ch_aviso = None, f"Não consegui montar os chamados agora ({type(e).__name__})."

    # as tarefas por semana (a Gestão PCM, sem esperar o download)
    recuo = _recuo(args)
    sem, sem_estado, sem_aviso, graf = None, "", "", None
    try:
        leitura_g = pcm_fonte.ler_gestao_sem_esperar(current_app.config)
        if leitura_g is None:
            sem_estado, tarefas = "carregando", None
        elif leitura_g.dados is None:
            sem_estado, tarefas = "erro", None
            sem_aviso = f"Não consegui ler a Gestão PCM agora ({_curto(getattr(leitura_g, 'erro', '')) or 'sem dado'})."
        else:
            tarefas = leitura_g.dados.get("tarefas") or []
    except Exception as e:      # noqa: BLE001 — a Gestão fora vira o aviso do quadro
        _log.exception("Visão do gestor: a Gestão PCM não abriu")
        sem_estado, tarefas, sem_aviso = "erro", None, f"Não consegui ler a Gestão PCM agora ({type(e).__name__})."
    if tarefas is not None:
        if sem_usinas:
            sem_estado, sem_aviso = "erro", f"Não consegui ler as usinas agora ({sem_usinas})."
        elif base is None or getattr(base, "lig", None) is None:
            sem_estado, sem_aviso = "erro", (f"Não consegui ler o cadastro agora ({sem_cadastro or 'sem dado'}): as "
                                             "tarefas não ligam às usinas.")
        else:
            try:
                ref = hoje - timedelta(weeks=recuo)
                ultima = ref - timedelta(days=ref.weekday())
                janela = _tarefas_da_janela(tarefas, ultima - timedelta(weeks=SEMANAS_NA_TELA - 1), ultima)
                sem = visao_gestor.semanas(janela, uids, base.lig.usina_do_fracttal, ref, SEMANAS_NA_TELA)
                graf = _grafico(sem["semanas"])
            except Exception as e:      # noqa: BLE001
                _log.exception("Visão do gestor: as semanas não montaram")
                sem, sem_estado, sem_aviso = None, "erro", f"Não consegui montar as semanas agora ({type(e).__name__})."

    # os contratos dos clientes das usinas do filtro (o Comando › Contratos)
    ct, ct_aviso, ct_velha = None, "", ""
    if sem_usinas:
        ct_aviso = f"Não consegui ler as usinas agora ({sem_usinas})."
    else:
        try:
            dados_ct, aviso = _ler_contratos(hoje)
            if dados_ct is None:
                ct_aviso = f"Não consegui ler os contratos agora ({aviso or 'sem dado'})."
            else:
                ct, ct_velha = visao_gestor.contratos(dados_ct, clientes_f, hoje), aviso or ""
        except Exception as e:      # noqa: BLE001 — o Contratos fora vira o aviso do quadro
            _log.exception("Visão do gestor: os contratos não abriram")
            ct, ct_aviso = None, f"Não consegui ler os contratos agora ({type(e).__name__})."

    # revisão final, 01/12/2026: o chamado cuja OS não liga a usina nenhuma do cadastro não está em linha alguma; na
    # carteira inteira ("Todos") a página diz quantos ficam fora, como o Painel do responsável
    ch_sem_usina = 0
    sem_u = (info.get("chamados") or {}).get("sem_usina")
    if cab["carteira"] and not (args.get("cliente") or args.get("equipe") or args.get("q")) and isinstance(sem_u, int)             and not isinstance(sem_u, bool) and sem_u > 0:
        ch_sem_usina = sem_u

    filtros = _filtros(args)
    com_recuo = lambda n: _endereco("/t/campo/gestor", {**filtros, **({"recuo": n} if n else {})})  # noqa: E731
    return {"cab": cab, "filtro": filtro, "kpis": kpis, "rx": rx, "rx_avisos": rx_avisos, "sem_os": bool(sem_os),
            "sem_pr": bool(sem_pr), "sem_usinas": bool(sem_usinas), "sem_avaliavel": not avaliavel,
            "ch_sem_usina": ch_sem_usina, "ch": ch, "ch_aviso": ch_aviso, "obs_aviso": obs_aviso,
            "obs_velha": obs_velha, "ct_velha": ct_velha,
            "sem": sem, "sem_estado": sem_estado, "sem_aviso": sem_aviso, "graf": graf, "recuo": recuo,
            "url_antes": com_recuo(min(recuo + SEMANAS_NA_TELA, RECUO_MAX)) if recuo < RECUO_MAX else "",
            "url_depois": com_recuo(recuo - SEMANAS_NA_TELA) if recuo else "",
            "ct": ct, "ct_aviso": ct_aviso,
            "filtros_qs": urlencode(filtros), "url_relatorio_pdf": _endereco("/t/campo/gestor/relatorio.pdf", filtros),
            "url_relatorio_xlsx": _endereco("/t/campo/gestor/relatorio.xlsx", filtros),
            "n": _n, "pct": _pct, "atrasadas_campo": visao_gestor.OS_ATRASADAS_CAMPO,
            "dias_critico": visao_gestor.DIAS_SEM_ATUALIZAR_CRITICO}


def _sem_acento(s) -> str:
    return visao_gestor._sem_acento(s)


# o "todos" dos filtros digitáveis: a 1ª opção de cada lista ("Todos", "Todos os clientes", "Todas as equipes"), o "*"
# de antes e o campo vazio. "gestor=Todos" é a carteira inteira; sem `gestor` no endereço, o padrão (as usinas dele)
TODOS = "Todos"
TODOS_CLIENTES = "Todos os clientes"
TODAS_EQUIPES = "Todas as equipes"
_TODOS = {"", "*", "todos", "todas", "todos os gestores", "todos os clientes", "todas as equipes"}


def _e_todos(v) -> bool:
    return _sem_acento(v) in _TODOS


def _sem_o_gestor_padrao(args, quem: dict, todas: list[dict], gestor_id_de=None) -> tuple[dict, str]:
    """(os filtros do pedido, o gestor de quem entrou como a Visão o escreve). O campo Gestor de contrato abre com o
    gestor de quem entrou escrito como a Visão o escreve (para o Enter achar); a busca e os outros filtros enviados pelo
    formulário o mandariam junto (`gestor=<o nome>`), e o padrão, que é pelo NÚMERO da pessoa, viraria o nome: o homônimo
    entraria e o título mudaria (revisão de 30/11/2026). O `gestor` igual ao nome de quem entrou (o da Visão ou o da
    ficha) sai do pedido e o padrão segue; "Todos" e outro nome valem como antes."""
    d = {k: args.get(k) for k in args}
    pid = quem.get("pessoa_id")
    if not pid:
        return d, ""
    minhas = usinas_do_filtro({}, quem, todas, gestor_id_de)
    grafia = next((u.get("gestor") for u in todas if u.get("usina_id") in minhas and u.get("gestor")), "") \
        or str(quem.get("nome") or "")
    pedido = d.get("gestor")
    if pedido is not None and not _e_todos(pedido) \
            and _sem_acento(pedido) in {_sem_acento(grafia), _sem_acento(quem.get("nome"))} - {""}:
        d.pop("gestor")
    return d, grafia


def usinas_do_filtro(args, quem: dict, todas: list[dict], gestor_id_de=None) -> set[int]:
    """Os `usina_id` das usinas do filtro da página, sobre as linhas da Visão (`gestor`, `cliente`, `equipe`, e a busca
    `q` nos mesmos campos da Visão do responsável). Padrão do gestor (sem `gestor` na URL): as usinas dele PELO NÚMERO da
    pessoa (`gestor_id_de(usina_id)` = o `gestor_contrato_id` do cadastro, contra `quem["pessoa_id"]`), para que uma
    grafia diferente entre o nome da ficha e o texto da linha da Visão não esvazie a tela; sem `gestor_id_de`, cai no
    nome. O administrador sem usina (sem `pessoa_id`) abre em todos. O gestor digitado vale pelo nome; "Todos" (ou "*",
    ou vazio) = a carteira inteira. Cliente e equipe pelo nome do cadastro; "Todos os clientes"/"Todas as equipes" (ou
    vazio) = sem filtro. Os três textos sem acento e sem maiúscula: o filtro é digitável (lista-sugestoes.js) e o que se
    digita e confirma com Enter, sem o script, chega como foi escrito. A gaveta das semanas e a página usam esta conta."""
    pedido = args.get("gestor")
    pid = quem.get("pessoa_id")
    cliente, equipe = args.get("cliente") or "", args.get("equipe") or ""
    cliente, equipe = ("" if _e_todos(cliente) else _sem_acento(cliente)), ("" if _e_todos(equipe) else _sem_acento(equipe))
    q = str(args.get("q") or "").strip().lower()
    saida = set()
    for u in todas:
        uid = u.get("usina_id")
        if uid is None:
            continue
        if pedido is None:
            if pid:
                if gestor_id_de is not None:
                    if gestor_id_de(uid) != pid:
                        continue
                elif _sem_acento(u.get("gestor") or visao.SEM_GESTOR) != _sem_acento(quem.get("nome")):
                    continue
        elif not _e_todos(pedido) and _sem_acento(u.get("gestor") or visao.SEM_GESTOR) != _sem_acento(pedido):
            continue
        if cliente and _sem_acento(u.get("cliente")) != cliente:
            continue
        if equipe and _sem_acento(u.get("equipe")) != equipe:
            continue
        if q and q not in " ".join(str(u.get(c) or "") for c in CAMPOS_DA_BUSCA).lower():
            continue
        saida.add(uid)
    return saida


# ── as fontes da página que não são contas guardadas da Visão ──────────────────────────────────────────────────────────
# Levi, 30/11/2026: "se inspire na visão dos responsáveis". A página não pode ficar mais lenta que o Painel do
# responsável, que só lê contas prontas na memória. Três fontes daqui não eram: o cadastro (`visao._Base()`, cinco livros
# de 2 min), o livro das edições do Comando › Contratos (a Visão gerencial o lê a cada abertura: a listagem do banco e as
# linhas, ~1 s) e as observações dos chamados do OS Creator (a loja dele guarda 60 s e relê por trás, mas a 1ª leitura
# do processo espera o banco). Cada uma fica pronta na memória (`_guardada`):
# - a leitura FRIA é uma só por fonte: quem chega enquanto ela roda espera a mesma (até `ESPERA_S`), como o `visao._fria`
#   (19/10/2026: duas Visões frias calculando juntas pararam o Nexus). O `_fria` não serve aqui como está: a validade
#   dele é uma só (5 min) para toda conta, não lembra a falha e guarda a cópia entre os testes;
# - vencida, a cópia sai na hora e a nova vem por trás, uma por vez;
# - a cópia com mais de `VELHA_VEZES` validades sai com o aviso da hora dela ("cópia de 10:00 (a leitura nova
#   falhou)"): a releitura que falhou não faz uma leitura de horas atrás parecer de agora (sem dado não se inventa);
# - a FALHA sem cópia fica lembrada 60 s: com o banco fora, cada abertura esperaria o tempo-limite da leitura (20 s na
#   loja das observações, 60 s nos Contratos).
# Nos testes a leitura é sempre na hora (nada fica guardado de um teste para o outro).
FALHA_S = 60
ESPERA_S = 60               # quem espera a leitura fria de outro desiste aqui (o `visao.ESPERA_S`)
VELHA_VEZES = 3             # passada de 3 validades, a cópia diz a hora dela
CONTRATOS_S = 300           # 5 min, a cópia das contas da Visão (`visao.TTL_S`): marcar uma entrega aparece em até isso
_BRT = timezone(timedelta(hours=-3))
_FONTES: dict = {}          # nome -> {"em", "v", "lendo", "falhou_em", "aviso", "evento"}
_TRAVA_FONTES = threading.Lock()


# as costuras dos testes: o relógio (segundos de época; a hora da cópia sai dele) e o disparo da releitura por trás. Os
# testes trocam estas duas, nunca o `time` e o `threading` do processo inteiro
_agora = time.time


def _disparar(fn, nome: str) -> None:
    threading.Thread(target=fn, daemon=True, name=f"nexus-gestor-{nome}").start()


def esquecer() -> None:
    """Tira da memória as cópias das fontes da página e o índice das tarefas (os testes; e quem quiser reler)."""
    with _TRAVA_FONTES:
        _FONTES.clear()
    with _TRAVA_INDICE:
        _INDICE.update(lista=None, por_semana={})


def _esquecer_cadastro() -> None:
    """O cadastro guardado sai junto com a invalidação da casa (`visao.esquecer` e `visao.limpar`): ele é feito dos
    mesmos livros. Revisão final, 01/12/2026: `visao.esquecer` só é chamado pelas decisões de PT e pelas rondas avulsas;
    o gestor trocado em Base aparece em até `CADASTRO_S` (a validade da cópia) e antes se uma delas limpar a Visão."""
    with _TRAVA_FONTES:
        _FONTES.pop("cadastro", None)


visao.ao_esquecer(_esquecer_cadastro)


# as tarefas da janela do gráfico: a Gestão PCM traz o ano inteiro (~20 mil tarefas) e varrer todas a cada abertura
# custava ~45 ms (medido em 30/11/2026: quase toda a diferença entre esta página e o Painel do responsável sobre o mesmo
# banco). O índice (a segunda-feira de cada uma das três datas -> as posições das tarefas) é feito uma vez por cópia da
# Gestão: a lista é a mesma por 5 min, e fica guardada aqui para a conferência ser pela identidade dela (um `id()` pode
# ser reaproveitado por outra lista). As contas recebem só as tarefas que têm alguma data na janela, na ordem da Gestão:
# o resultado é o da varredura inteira (o `visao_gestor._conta` deixa de fora as outras do mesmo jeito).
_INDICE: dict = {"lista": None, "por_semana": {}}
_TRAVA_INDICE = threading.Lock()


def _tarefas_da_janela(tarefas: list[dict], ini, fim) -> list[dict]:
    """As tarefas com a data programada, a de criação ou a de fim entre as segundas-feiras `ini` e `fim` (as semanas
    inteiras), na ordem da lista."""
    with _TRAVA_INDICE:
        if _INDICE["lista"] is not tarefas:
            por: dict = {}
            for i, t in enumerate(tarefas):
                for c in ("dataProg", "criacao", "dataFinal"):
                    d = visao_gestor._dia(t.get(c))
                    if d is not None:
                        por.setdefault(d - timedelta(days=d.weekday()), set()).add(i)
            _INDICE.update(lista=tarefas, por_semana=por)
        por = _INDICE["por_semana"]
    pos: set = set()
    s = ini
    while s <= fim:
        pos |= por.get(s, set())
        s += timedelta(weeks=1)
    return [tarefas[i] for i in sorted(pos)]


def _tentar(nome: str, ler, e: dict | None):
    """Uma leitura: (valor, aviso). Grava em `e` (a entrada da fonte; None nos testes): a boa troca a cópia; a falha fica
    marcada e, com uma cópia boa, não a apaga (ela segue saindo, com a hora dela quando ficar velha)."""
    try:
        v, aviso = ler()
    except Exception as ex:      # noqa: BLE001 — a fonte fora vira o aviso do quadro dela
        _log.warning("Visão do gestor: %s não abriu (%s)", nome, type(ex).__name__)
        v, aviso = None, type(ex).__name__
    if e is not None:
        with _TRAVA_FONTES:
            if v is not None:
                e.update(em=_agora(), v=v, falhou_em=None, aviso="")
            else:
                e.update(falhou_em=_agora(), aviso=aviso or "sem resposta")
    return v, aviso


def _aviso_da_copia(e: dict, validade: float, agora: float) -> str:
    """A cópia passada de `VELHA_VEZES` validades diz a hora dela (UTC-3) e por que é velha; antes disso, nada."""
    if agora - e["em"] <= VELHA_VEZES * validade:
        return ""
    hora = datetime.fromtimestamp(e["em"], _BRT).strftime("%H:%M")
    return f"cópia de {hora} ({'a leitura nova falhou' if e['falhou_em'] is not None else 'a leitura nova está a caminho'})"


def _guardada(nome: str, ler, validade: float):
    """(valor, aviso) de `ler()` (que devolve (valor, aviso) e pode levantar), com a cópia de `validade` s: dentro dela,
    da memória; vencida, a cópia sai na hora (com a hora dela, se passou de `VELHA_VEZES` validades) e a nova vem por trás,
    uma por vez; sem cópia, a leitura é na hora e UMA só (quem chega junto espera a mesma); falhou sem cópia há menos de
    `FALHA_S`, o aviso da falha sem ler de novo. Valor None = a fonte não abriu (o aviso diz por quê)."""
    if current_app.config.get("TESTING"):
        return _tentar(nome, ler, None)
    agora = _agora()
    with _TRAVA_FONTES:
        e = _FONTES.setdefault(nome, {"em": 0.0, "v": None, "lendo": False, "falhou_em": None, "aviso": "",
                                      "evento": None})
        if e["v"] is not None:
            if agora - e["em"] < validade:
                return e["v"], ""
            velha = _aviso_da_copia(e, validade, agora)
            if e["lendo"]:
                return e["v"], velha
            e["lendo"] = True
            fria, evento, dono = False, None, False
        else:
            if e["falhou_em"] is not None and agora - e["falhou_em"] < FALHA_S:
                return None, e["aviso"]
            fria, evento = True, e["evento"]
            dono = evento is None
            if dono:
                evento = e["evento"] = threading.Event()

    if not fria:
        app = current_app._get_current_object()

        def renovar():
            try:
                with app.app_context():
                    _tentar(nome, ler, e)
            finally:
                with _TRAVA_FONTES:
                    e["lendo"] = False
        try:
            _disparar(renovar, nome)
        except Exception:            # noqa: BLE001 — a thread não subiu: sem isto a fonte ficaria "lendo" para sempre
            _log.exception("Visão do gestor: a releitura de %s não subiu", nome)
            with _TRAVA_FONTES:
                e["lendo"] = False
        return e["v"], velha
    if not dono:
        evento.wait(ESPERA_S)
        with _TRAVA_FONTES:
            return (e["v"], "") if e["v"] is not None else (None, e["aviso"] or "a leitura ainda está sendo feita")
    try:
        return _tentar(nome, ler, e)
    finally:
        with _TRAVA_FONTES:
            e["evento"] = None
        evento.set()


CADASTRO_S = 300            # 5 min, a mesma cópia da conta da Visão do responsável, de onde vêm as linhas da página


def _base_guardada():
    """(o cadastro, o aviso da cópia velha ou ""): o `visao._Base()` (o gestor de contrato de cada usina e a ligação das
    usinas do Fracttal), guardado 5 min como as linhas da Visão. O `visao._livro` dura 2 min: montado a cada pedido, a cada
    2 min uma abertura esperaria os cinco livros do cadastro (o Painel do responsável não monta o cadastro no pedido). Sai
    da memória com o `visao.esquecer` (`_esquecer_cadastro`). Levanta se ele não abre."""
    b, aviso = _guardada("cadastro", lambda: (visao._Base(), ""), CADASTRO_S)
    if b is None:
        raise visao.SemBanco(f"o cadastro não abriu ({aviso or 'sem resposta'})")
    return b, aviso


def _ler_contratos(hoje):
    """(o `edicao.visao` do Comando › Contratos, o aviso da cópia velha ou None) ou (None, o aviso da falha): a MESMA
    leitura da Visão gerencial (`gerencial_tela._contratos`: a carga da planilha + as edições decifradas do livro),
    guardada 5 min. O `visao_gestor.contratos` refaz as contas de hoje (`controle.com_datas`), então a cópia de alguns
    minutos vale hoje."""
    def ler():
        from ...contratos import edicao as E
        from ..comando.contratos_tela import _base
        base = _base()
        if not base["itens"]["cliente"]:
            return None, "a carga inicial do Comando › Contratos não está neste servidor"
        return E.visao(base, E.aplicar(base, E.abrir(E.ler_banco())), hoje, [], None, False), ""
    d, aviso = _guardada("contratos", ler, CONTRATOS_S)
    return d, (aviso or None)


def _ultimas_obs() -> tuple[dict | None, str]:
    """({nº da OS: quando da última observação}, o aviso da cópia velha ou "") ou (None, o aviso da falha). A régua do
    Acompanhamento de chamados: a
    `chamados_obs_store.ultima_por_os()` do OS Creator, lida num try como o `rotas_acomp._ultimas` lê. A aba mora no
    mesmo banco do Nexus (o db_performace): o teste sem a sessão do banco nunca vai à rede (a régua do
    `dados/conexao.sessao`, que levanta `SemBanco`)."""
    def ler():
        from ...dados import conexao
        conexao.sessao()
        from ..oscreator import ponte
        return ponte.modulo_do_clone("chamados_obs_store").ultima_por_os(), ""
    # a loja já guarda 60 s e relê por trás; a cópia daqui só evita esperar a 1ª leitura e lembra a falha
    return _guardada("observacoes", ler, 60)


def _sem_poder(quem: dict, codigo: int = 403):
    r = current_app.make_response(quem["aviso"] or REGRA)
    r.status_code = codigo
    r.headers["Cache-Control"] = "no-store"
    return r


def _relatorio(formato: str):
    """O relatório (PDF ou Excel) com os filtros da tela: o MESMO `_pagina` da página (as mesmas contas, as mesmas fontes
    guardadas e os mesmos avisos), só escrito em outro formato. Sem poder, 403 com a regra, como a página (o cliente
    nunca vê); sempre `no-store` e `attachment`, com a data em UTC-3 no nome."""
    quem = quem_ve_o_gestor()
    if not quem["pode"]:
        return _sem_poder(quem)
    from ...campo import gestor_relatorio
    d = _pagina(request.args, quem)
    agora = visao._agora()
    gerado_em = agora.strftime("%d/%m/%Y %H:%M")
    if formato == "pdf":
        corpo, mime = gestor_relatorio.gerar_pdf(d, gerado_em=gerado_em), "application/pdf"
    else:
        corpo = gestor_relatorio.gerar_xlsx(d, gerado_em=gerado_em)
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    r = current_app.make_response(corpo)
    r.mimetype = mime
    r.headers["Content-Disposition"] = f'attachment; filename="visao-do-gestor-{agora.strftime("%Y-%m-%d")}.{formato}"'
    r.headers["Cache-Control"] = "no-store"
    return r


@bp.route("/gestor/relatorio.pdf")
def gestor_relatorio_pdf():
    """O PDF da Visão do gestor: o resumo, o raio-x, os chamados, as semanas e os contratos, com os filtros da tela."""
    return _relatorio("pdf")


@bp.route("/gestor/relatorio.xlsx")
def gestor_relatorio_xlsx():
    """O Excel da Visão do gestor: as abas "Raio-x" e "Chamados", com os filtros da tela."""
    return _relatorio("xlsx")


@bp.route("/gestor/semana")
def gestor_semana():
    """A gaveta de uma semana (`?w=AAAA-Wnn`, mais os filtros da página: gestor, cliente, equipe, q): as tarefas da Gestão
    PCM das usinas do filtro, usina por usina. Nunca espera a cópia da Gestão (`ler_gestao_sem_esperar`): sem ela, a gaveta
    diz que está carregando e o JS tenta de novo. Sem poder, 403 com a regra, como a página."""
    quem = quem_ve_o_gestor()
    if not quem["pode"]:
        return _sem_poder(quem)
    w = request.args.get("w", "")
    try:
        visao_gestor.segunda(w)
    except ValueError:
        return _sem_poder({"aviso": "Semana inválida: use AAAA-Wnn (por exemplo 2026-W49)."}, 400)
    from ...campo import responsaveis as campo_resp
    from ...pcm import fonte as pcm_fonte
    # revisão final, 01/12/2026: a Visão e o cadastro fora davam 500 aqui (a página já os tinha no try); agora a gaveta diz
    # o motivo, como a página
    todas, motivo = [], ""
    try:
        leitura_v = campo_resp.visao_responsaveis()
        todas = (leitura_v.dados or {}).get("usinas") or []
        # sem a Visão (erro ou sem linhas) o filtro daria zero usinas e a gaveta mostraria "nenhuma tarefa": um zero que
        # não é dado. Diz que não leu as usinas agora (revisão de 30/11/2026)
        if getattr(leitura_v, "erro", None) or not todas:
            motivo = _curto(getattr(leitura_v, "erro", None)) or "a Visão do responsável veio sem nenhuma usina"
    except Exception as e:      # noqa: BLE001
        _log.exception("Visão do gestor: a Visão do responsável não abriu (gaveta)")
        motivo = type(e).__name__
    base = None
    try:
        base, _velho = _base_guardada()
    except Exception as e:      # noqa: BLE001
        _log.exception("Visão do gestor: o cadastro não abriu (gaveta)")
        motivo = motivo or f"o cadastro não respondeu ({type(e).__name__})"
    if getattr(base, "lig", None) is None:
        motivo = motivo or "o cadastro veio sem a ligação das usinas"
    sem_usinas = bool(motivo)
    por_id = getattr(base, "por_id", None) or {}
    gestor_id_de = lambda uid: visao.D._id((por_id.get(uid) or {}).get("gestor_contrato_id"))  # noqa: E731
    uids = usinas_do_filtro(_sem_o_gestor_padrao(request.args, quem, todas, gestor_id_de)[0], quem, todas, gestor_id_de)
    try:
        leitura = pcm_fonte.ler_gestao_sem_esperar(current_app.config)
        tarefas = None if leitura is None or leitura.dados is None else (leitura.dados.get("tarefas") or [])
    except Exception:       # noqa: BLE001 — sem as tarefas, a gaveta diz que está carregando em vez de cair
        _log.exception("Visão do gestor: a Gestão PCM não abriu")
        tarefas = None
    d = visao_gestor.semana_detalhe(None if sem_usinas else tarefas, uids,
                                    None if sem_usinas else base.lig.usina_do_fracttal, w, visao._agora().date())
    r = current_app.make_response(render_template("campo/_gestor_semana.html", d=d, sem_usinas=sem_usinas,
                                                  motivo=motivo))
    r.headers["Cache-Control"] = "no-store"
    return r


# ── o ofensor não mapeado, detalhado pela cascata da Análise da usina (no clique) ───────────────────────────────────────
# Levi, 30/11/2026: o alerta "Ofensor não mapeado" tem que dizer ONDE a energia foi. A resposta é a cascata que a
# plataforma já monta (`/api/cascata`): possível - geração = perda de irradiação (externo) + trackers + desligamentos +
# o que NENHUM desses explica (o ofensor não mapeado). Cópia de 10 min por (usina, ano, mês): a conta da plataforma é
# pesada (série diária, livro de paradas, Fracttal) e o gestor abre a mesma usina várias vezes. A falha NÃO é guardada:
# a próxima abertura tenta de novo.
_COPIA_S = 600
_COPIA: dict = {}
_TRAVA_COPIA = threading.Lock()


def _ler_cascata(usina: str, ano: int, mes: int) -> tuple[dict | None, str]:
    """(cascata, "") ou (None, motivo curto). Nunca levanta: sem dado não se inventa (Levi, 30/11/2026)."""
    chave = (usina, ano, mes)
    with _TRAVA_COPIA:
        c = _COPIA.get(chave)
        if c and time.monotonic() - c[0] < _COPIA_S:
            return c[1], ""
    url, token = current_app.config.get("NEXUS_PLATAFORMA_URL"), current_app.config.get("NEXUS_PLATAFORMA_TOKEN")
    if not url or not token:
        return None, "a plataforma não está ligada neste servidor"
    from ...performance import ponte
    try:
        r = ponte.enviar(**ponte.montar_pedido(url, token, "GET", "/api/cascata",
                                               [("usina", usina), ("ano", str(ano)), ("mes", str(mes))], None, None))
        if r.status_code != 200:
            return None, f"a plataforma respondeu {r.status_code}"
        d = r.json()
    except ValueError:
        return None, "a resposta da plataforma não pôde ser lida"
    except Exception as e:      # noqa: BLE001 — a rota nunca cai por causa da plataforma
        _log.warning("Visão do gestor: a cascata de %s não veio (%s)", usina, type(e).__name__)
        return None, f"a plataforma não respondeu ({type(e).__name__})"
    if not isinstance(d, dict):
        return None, "a resposta da plataforma não pôde ser lida"
    if not d.get("ok"):
        return None, str(d.get("motivo") or "a plataforma não montou a cascata")[:120]
    with _TRAVA_COPIA:
        agora = time.monotonic()
        for k in [k for k, v in _COPIA.items() if agora - v[0] >= _COPIA_S]:      # a cópia vencida não fica para sempre
            del _COPIA[k]
        _COPIA[chave] = (agora, d)
    return d, ""


def _mwh(v) -> str:
    """Energia em MWh com vírgula decimal e ponto de milhar (pt-BR); sem número, o travessão."""
    if not isinstance(v, (int, float)):
        return "—"
    return f"{v:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".") + " MWh"


def _data_br(iso) -> str:
    p = str(iso or "")[:10].split("-")
    return f"{p[2]}/{p[1]}/{p[0]}" if len(p) == 3 and all(p) else ""


@bp.route("/gestor/ofensor/<int:usina_id>")
def gestor_ofensor(usina_id: int):
    """O pedaço do ofensor de uma usina (`?ano=&mes=`, padrão o mês corrente em UTC-3). Sem poder, 403 com a regra."""
    quem = quem_ve_o_gestor()
    if not quem["pode"]:
        return _sem_poder(quem)
    hoje = visao._agora()
    try:
        ano, mes = int(request.args.get("ano") or hoje.year), int(request.args.get("mes") or hoje.month)
        if not (1 <= mes <= 12 and 2000 <= ano <= 2100):
            raise ValueError
    except ValueError:
        return _sem_poder({"aviso": "Mês inválido: use ano e mês numéricos (por exemplo ano=2026&mes=11)."}, 400)
    # revisão final, 01/12/2026: o cadastro pela cópia de 5 min (`_base_guardada`), não direto, e com o motivo se falhar
    try:
        base, _velho = _base_guardada()
    except Exception as e:      # noqa: BLE001
        _log.exception("Visão do gestor: o cadastro não abriu (ofensor)")
        r = current_app.make_response(render_template(
            "campo/_gestor_ofensor.html", d=None, motivo=f"não consegui ler o cadastro: {type(e).__name__}", usina="",
            ano=ano, mes=mes, mwh=_mwh))
        r.headers["Cache-Control"] = "no-store"
        return r
    usina = str(((getattr(base, "por_id", None) or {}).get(usina_id) or {}).get("nome") or "")
    if not usina:
        return _sem_poder({"aviso": "Usina não encontrada no cadastro."}, 404)
    d, motivo = _ler_cascata(usina, ano, mes)
    if d:
        ger, pos = d.get("geracao"), d.get("possivel")
        d = dict(d, abaixo=(pos - ger) if isinstance(pos, (int, float)) and isinstance(ger, (int, float)) else None,
                 deslig=sum(d.get(k) or 0 for k in ("perda_rede", "perda_equip")),
                 # Fracttal fora: a plataforma devolve 0 nas quedas e põe tudo no "não explicado"; trackers fora, o
                 # mesmo no degrau dele. Nenhum dos dois é leitura (Levi, 30/11/2026: sem dado não se inventa)
                 sem_fracttal=d.get("fracttal_ok") is False, sem_trk=d.get("trk_ok") is False,
                 abertos=[dict(a, desde_br=_data_br(a.get("desde"))) for a in (d.get("abertos") or [])
                          if isinstance(a, dict)])
    r = current_app.make_response(render_template("campo/_gestor_ofensor.html", d=d, motivo=motivo, usina=usina,
                                                  ano=ano, mes=mes, mwh=_mwh))
    r.headers["Cache-Control"] = "no-store"
    return r
