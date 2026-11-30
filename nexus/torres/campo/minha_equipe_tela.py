"""A página Minha equipe (Usinas 360° > Visão do responsável, 30/11/2026): a montagem, fora do `__init__` da torre (que
já passa de 2 mil linhas). A rota é `torre_campo.responsaveis_equipe` (`/t/campo/responsaveis/equipe`), debaixo de
`/t/campo/responsaveis/`: herda o portão da Visão do responsável.

Levi, 30/11/2026: "Kanban da programação semanal do quadro da semana do PCM [...] vai estar escrito ali qual é a equipe
[...] a pessoa pode filtrar por equipe. E embaixo desse Kanban aí pode ter OS pausadas, últimas rondas, backlog,
pendências da equipe. Na coluna lateral, uma coluna de localização da equipe"; "clicando ali no onde a equipe está agora
[...] vai marcar as OS desse lugar na programação semanal"; "Dinamismo e garanta que o back-end está bom".

Nenhuma regra de dado nova: cada número vem da tela dona (o Quadro do PCM pelo `_ctx_quadro` com o recorte das usinas
dele, a Visão do responsável, o Radar de Backlog do Acompanhamento PCM, o Mapa de equipe) e as contas puras moram em
`nexus/campo/minha_equipe.py`. Cada fonte no `try` dela, como o `campo_resp._ler_fonte`: a que falha vira um aviso curto
no bloco dela e a página abre com as outras. Nada no pedido da página lê o Fracttal (só as cópias): as OS em verificação
chegam DEPOIS dela, pela rota do Painel (`responsaveis_verificacao`), porque quem é do COS (`_verificacao_das` ->
`criadores_cos`) lê o pessoal do Fracttal quando a cópia de 1 h dele está fria (depois de cada deploy)."""
from __future__ import annotations

import logging
import unicodedata
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from flask import abort, current_app, make_response, redirect, render_template, request, session
from werkzeug.datastructures import ImmutableMultiDict

from ...campo import minha_equipe as ME
from ...campo import responsaveis as campo_resp
from ...campo import visao
from ...pcm import quadro as Q
from ...prefixo import na_raiz

_log = logging.getLogger(__name__)
_BRT = timezone(timedelta(hours=-3))
CAMINHO = "/t/campo/responsaveis/equipe"
TODAS = "Todas as equipes"
# o motivo do botão apagado (a senha de administrador não diz quem é a pessoa: `demandas._quem` recusa)
SEM_LOGIN = "Pedir a um setor exige o login de pessoa (Microsoft ou Fracttal)"
# o que o endereço da Minha equipe leva e o Quadro não lê (a pessoa e o aviso da demanda que voltou)
_SO_DAQUI = ("responsavel", "ok", "erro")
# o que cada fonte que falhou diz no bloco dela
FONTES = {"cadastro": "o cadastro do Nexus", "quadro": "a semana do PCM", "backlog": "o Radar de Backlog (Gestão PCM)",
          "onde": "onde a equipe está agora", "pessoas": "os técnicos do cadastro"}


def _sem_acento(s) -> str:
    return " ".join(unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower().split())


def _hoje():
    return datetime.now(_BRT).date()


def _fonte(nome, f, avisos: dict, vazio=None):
    """Uma fonte da página (a regra 13, a mesma do `campo_resp._ler_fonte`): a que falha volta `vazio` e a página diz qual
    foi, no bloco dela; as outras seguem."""
    try:
        return f()
    except Exception as e:      # noqa: BLE001 — fonte fora: o bloco dela avisa, a página abre
        _log.exception("Minha equipe: %s não abriu", FONTES.get(nome, nome))
        avisos[nome] = type(e).__name__
        return vazio


def responsavel_pedido(d: dict, leitura) -> tuple[str, int | None]:
    """(nome, pessoa_id) do responsável da página: o do endereço; sem ele, o do login (como o Painel). O pessoa_id sai da
    Visão (`responsaveis_por_pessoa`): o nome que não é de responsável nenhum, "Todos" ou vazio dão None."""
    from . import TODOS, _responsavel_do_login
    pedido = request.args.get("responsavel")
    nome = ("" if leitura.erro else _responsavel_do_login(d)) if pedido is None else pedido.strip()
    if not nome or nome == TODOS:
        return nome, None
    return nome, next((p for p, n in (d.get("responsaveis_por_pessoa") or {}).items() if n == nome), None)


# ── as cópias desta página (o que pesava em cada abertura) ─────────────────────────────────────────────────────────
# o mapa nome -> pessoa do cadastro: decifrar as fichas a cada abertura pesava; vale enquanto a Visão serve a MESMA lista
# de pessoas (o `_livro` de 2 min). Guarda a própria lista: o `is` não confunde uma lista nova com a velha
_PESSOAS: dict = {"lista": None, "mapa": {}}
# o Radar de Backlog: as contas sobre as ~14 MB de tarefas da Gestão PCM só se refazem quando a cópia dela muda ou o dia vira
_RADAR: dict = {"chave": None, "itens": []}


def _pessoa_por_nome(cfg, b) -> dict:
    """{nome normalizado: pessoa_id} do cadastro: o MESMO mapa do fato da programação (`ligacao_campo.mapas_de`, com as
    linhas que a Visão já leu), para o técnico do cartão (`resp_os`) ser a pessoa da coluna da posição."""
    from ...cadastro.ligacao_campo import mapas_de
    if _PESSOAS["lista"] is not b.pessoas:
        _PESSOAS.update(mapa=mapas_de(cfg, b.de_para, b.pessoas)["pessoa"], lista=b.pessoas)
    return _PESSOAS["mapa"]


def _radar(cfg, hoje) -> list[dict] | None:
    """Os itens do Radar de Backlog do Acompanhamento PCM (`acompanhamento.dados.backlog`, OS em processo abertas há mais
    de `IDADE_BACKLOG` dias), pela cópia da Gestão PCM que já está na memória (`ler_gestao_sem_esperar`: a página não
    espera o GitHub, o caso do Comando › Usinas preso 37 s em 16/11/2026). None = a 1ª leitura ainda está a caminho."""
    from ...pcm import fonte
    from ...pcm.acompanhamento import dados as AD
    lei = fonte.ler_gestao_sem_esperar(cfg)
    if lei is None:
        return None
    if lei.dados is None:
        raise RuntimeError(lei.erro or "a Gestão PCM não abriu")
    chave = (lei.fonte, lei.baixado_em, hoje)
    if lei.baixado_em is None or _RADAR["chave"] != chave:
        tarefas = lei.dados.get("tarefas") or []
        _RADAR.update(chave=chave, itens=AD.backlog(tarefas, AD.abertas(tarefas, hoje), hoje))
    return _RADAR["itens"]


def _args_do_quadro(b) -> ImmutableMultiDict:
    """O endereço como o Quadro lê: sem o que é só daqui; "Todas as equipes" (a 1ª opção da lista) tira o filtro, e cada
    equipe (`equipe=` repetido ou "A|B", o `Q.SEP` que a volta do Gravar leva) ganha a grafia do cadastro ("sp norte 02"
    acha "SP Norte 02"; o filtro digitável do Nexus)."""
    nomes = {_sem_acento(n): n for n in ((b.nome_equipe.values() if b else ()) or ()) if n}
    out = []
    for k, v in request.args.items(multi=True):
        if k in _SO_DAQUI:
            continue
        if k == "equipe":
            out += [(k, nomes.get(_sem_acento(e), e)) for e in sorted(Q.varios(v))
                    if _sem_acento(e) != _sem_acento(TODAS)]
            continue
        out.append((k, v))
    return ImmutableMultiDict(out)


def _so_as_dele(args: ImmutableMultiDict, dele: list[str]) -> tuple[ImmutableMultiDict, list[str]]:
    """(o endereço só com as equipes dele, na grafia da lista; as pedidas que não são dele). Revisão final de 30/11/2026:
    o texto digitado no campo da equipe e não confirmado ia junto quando o Enter era dado na busca, e o quadro voltava
    vazio, com "0,0 h" e sem dizer por quê. A equipe que não é das usinas dele sai do filtro e a página avisa (como o
    "Nenhuma equipe com esse nome" do JS); nunca um quadro vazio por ela."""
    lista = {_sem_acento(e): e for e in dele}
    pedidas = [e for v in args.getlist("equipe") for e in Q.varios(v)]
    boas = sorted({lista[_sem_acento(e)] for e in pedidas if _sem_acento(e) in lista})
    fora = sorted({e[:80] for e in pedidas if _sem_acento(e) not in lista})
    resto = [(k, v) for k, v in args.items(multi=True) if k != "equipe"]
    return ImmutableMultiDict(resto + [("equipe", e) for e in boas]), fora


def _aviso_de_equipe(fora: list[str], sobraram: int) -> str:
    """A frase ao lado do campo da equipe (o mesmo lugar do "Nenhuma equipe com esse nome" do JS)."""
    if not fora:
        return ""
    quais = (f"A equipe {fora[0]} não é" if len(fora) == 1
             else "As equipes " + ", ".join(fora[:-1]) + f" e {fora[-1]} não são")
    resto = ("a página mostra todas as equipes dele." if not sobraram
             else "vale só a outra escolhida." if sobraram == 1 else "valem só as outras escolhidas.")
    return f"{quais} das usinas deste responsável: {resto}"


def _url_quadro(sem, rodada, equipes) -> str:
    """O "Abrir no Quadro da semana": a mesma semana com as equipes dele (`equipe=` repetido). O Quadro não filtra por
    usina, e 78 das 80 equipes têm um Responsável O&M só (medido em 23/11/2026)."""
    q = [("rodada", rodada)] if rodada else [("semana", sem["week"])] if sem else []
    return "/t/pcm/quadro?" + urlencode(q + [("equipe", e) for e in equipes])


def _janela(uid, os_=None) -> str:
    """A janela "Pedir a um setor" da usina (a do prontuário: `comando.conversa_janela`, aba Pedir), com a OS já escolhida
    quando a linha tem uma (o `pre.os` de lá aceita só número)."""
    s = f"/t/comando/conversa/usina/{int(uid)}/janela?aba=pedir"
    return s + (f"&os={os_}" if str(os_ or "").isdigit() else "")


def _pode_a_janela() -> bool:
    """A pessoa abre a janela da conversa da usina? A régua do portão (`setor_telas.pode`), como o prontuário faz."""
    from ...auth import setor_telas as ST
    liberadas = ST.liberadas_do_menu()
    return liberadas is None or ST.pode("/t/comando/conversa/usina/1/janela", liberadas)


def _aviso_do_pedido() -> tuple[str, str] | None:
    """O `?ok=`/`?erro=` da Nova demanda que voltou para cá (`demandas_tela._no_chamado`, contexto `equipe=`)."""
    from ..comando import _AVISO
    for tipo in ("ok", "erro"):
        txt = " ".join(str(request.args.get(tipo) or "").split())[:400]
        if txt:
            # o formulário vencido também deixa o aviso na sessão do Comando: já foi dito aqui, não se repete na Caixa
            session.pop(_AVISO, None)
            return tipo, txt
    return None


def montar():
    """A resposta da rota: a página, ou o redirecionamento ao Painel quando não há UM responsável (Todos, vazio ou um
    nome que não é de responsável: a Minha equipe não abre com o dado de outro)."""
    from . import _comum, _responsavel_do_login, equipe_tela
    from ...pcm import telas as PT
    from ..comando import _meu_hmac
    if session.get("via") == "cliente":
        abort(403)                  # o portão do cliente já barra; a posição dos técnicos nunca vai ao cliente
    leitura = campo_resp.visao_responsaveis()
    d = leitura.dados or {}
    nome, pid = responsavel_pedido(d, leitura)
    if pid is None:
        from . import TODOS
        q = ([("responsavel", TODOS)] if nome == TODOS else []) + \
            ([("aviso", "minha_equipe")] if d.get("responsaveis_por_pessoa") else [])
        return redirect(na_raiz("/t/campo/responsaveis") + ("?" + urlencode(q) if q else ""))
    cfg = current_app.config
    avisos: dict = {}
    hoje = _hoje()
    minhas = ME.usinas_do_responsavel(d.get("usinas") or [], nome)
    uids = {u["usina_id"] for u in minhas}
    b = _fonte("cadastro", visao._Base, avisos)
    pessoas = _fonte("pessoas", lambda: _pessoa_por_nome(cfg, b), avisos, {}) if b else {}
    from ...dados.programacao import _pessoa
    conta = {"sem_usina": 0}

    def recorte(sem):
        # Levi, 30/11/2026: só as usinas dele, pela usina do cadastro (nunca o `responsavel` da linha, o gestor de contrato)
        novo, fora = ME.recortar_semana(sem, uids, lambda t, c: b.lig.usina(t, c)[0], lambda n: _pessoa(pessoas, n))
        conta["sem_usina"] = fora
        return novo
    args = _args_do_quadro(b)
    # sem o cadastro nenhuma linha liga: o kanban fica de fora com o aviso (e não "todas sem usina do cadastro")
    qctx = _fonte("quadro", lambda: PT._ctx_quadro(cfg, args, recorte=recorte), avisos) if b else None
    sem = (qctx or {}).get("sem")
    rows = (sem or {}).get("rows") or []
    # as equipes dele: as da semana recortada (antes dos filtros) e as do cadastro das usinas dele
    equipes = ME.equipes(rows, minhas)
    # a equipe pedida que não é dele sai do filtro, com o aviso; a semana se refaz sem ela (só nesse caso: raro). Sem a
    # semana do PCM a lista dele é só a do cadastro, e o filtro nem vale (os blocos ficam com todas): não se confere
    fora: list[str] = []
    if sem:
        args_dele, fora = _so_as_dele(args, equipes)
        if sorted(args_dele.getlist("equipe")) != sorted(args.getlist("equipe")):
            args = args_dele
            qctx = _fonte("quadro", lambda: PT._ctx_quadro(cfg, args, recorte=recorte), avisos)
            sem = (qctx or {}).get("sem")
            rows = (sem or {}).get("rows") or []
    filtros = (qctx or {}).get("filtros") or {}
    sel = Q.filtrar(rows, filtros) if sem else []
    # a equipe escolhida vale nos blocos também ("a página volta com a equipe, as horas e as contas refeitas"): as usinas
    # dela no cadastro e as que ela tem na semana do PCM (a equipe da linha pode não ser a da ficha da usina)
    escolhidas = Q.varios(filtros.get("equipe"))
    if escolhidas:
        da_equipe = ({u["usina_id"] for u in minhas if u.get("equipe") in escolhidas}
                     | {r["_uid"] for r in rows if str(r.get("cluster") or "").strip() in escolhidas})
        usinas = [u for u in minhas if u["usina_id"] in da_equipe]
    else:
        usinas = minhas
    vis = {u["usina_id"] for u in usinas}
    radar = _fonte("backlog", lambda: _radar(cfg, hoje), avisos)
    # o Radar diz a idade em `idade`; a ordem do `ME.backlog` lê `dias`. A ligação pela usina do Fracttal fica no `try` da
    # fonte também (revisão final de 30/11/2026): o de-para que estoura vira o aviso do bloco, nunca um 500 na página
    backlog = (_fonte("backlog", lambda: ME.backlog([dict(x, dias=x.get("idade")) for x in radar], vis,
                                                   b.lig.usina_do_fracttal), avisos, [])
               if radar is not None and b else [])
    pend = Q.filtrar_pendentes((sem or {}).get("pendentes") or [], filtros) if sem else []
    onde = _fonte("onde", lambda: equipe_tela.posicoes_do_responsavel(pid), avisos)
    if onde is None:
        onde = {"pode": False, "aviso": "Não consegui ler onde a equipe está agora: a coluna tenta de novo em 2 minutos.",
                "linhas": [], "resumo": [], "hora": ""}
    logado = "" if leitura.erro else _responsavel_do_login(d)
    # o endereço desta página sem o "mostrar todas" e sem o aviso do Gravar (que não se repete ao pedir as colunas inteiras)
    semana_args = [(k, v) for k, v in args.items(multi=True) if k not in ("todos", "feito", "n", "commit")]
    # o Quadro que não abriu (ou a semana pedida que não existe) deixa a página com os blocos e a coluna
    ctx = {"sem": None, "q": None, "filtros": {}, "ok": None, "ok_link": "", "rodada": None, "destino": None,
           "origem_txt": "", "fonte_erro": "", "fonte_velha": False, "motivos_erro": "", **(qctx or {})}
    ctx.update(_comum(
        "responsaveis", leitura, responsavel=nome, responsavel_pid=pid,
        titulo="Minha equipe" if logado and logado == nome else "Equipe",
        # o campo leva as equipes com o "|" do Quadro (`Q.SEP`), o que o servidor separa (com ", " voltava como uma equipe
        # só, que não existe); a pedida que não é dele vem no aviso ao lado do campo
        equipes=equipes, equipe_atual=Q.SEP.join(sorted(escolhidas)), todas_rot=TODAS,
        aviso_equipe=_aviso_de_equipe(fora, len(escolhidas)),
        # as OS pausadas são da equipe, não da busca: a busca vale no kanban e nas horas, como no Quadro (revisão final de
        # 30/11/2026: a metade do Quadro seguia a busca e a das paradas da Visão não)
        horas=ME.horas(sel), pausadas=ME.pausadas(Q.filtrar(rows, {**filtros, "q": ""}), usinas, hoje),
        rondas=ME.rondas_pela_falta(usinas),
        backlog=backlog, lendo_backlog=radar is None and "backlog" not in avisos,
        nao_couberam={"n": len(pend), "usinas": len({p.get("_uid") for p in pend}),
                      "horas": round(sum(Q._num(p.get("duracao")) for p in pend), 1),
                      "grupos": (qctx["q"]["pendentes"] if sem else []),
                      "mostradas": bool(sem and qctx["q"]["pend_mostradas"])},
        # as atrasadas aqui; as em verificação chegam depois da página (o `url_verif`, a rota do Painel), como no Painel
        pendencias=ME.pendencias(usinas, []), sem_usina=conta["sem_usina"],
        url_verif="/t/campo/responsaveis/verificacao?" + urlencode({"responsavel": nome}),
        onde=onde, mostrar_equipe=True, volta_equipe=nome, avisos=avisos, fontes=FONTES,
        tem_login=bool(_meu_hmac()), sem_login=SEM_LOGIN, pode_janela=_pode_a_janela(), janela=_janela,
        aviso_pedido=_aviso_do_pedido(),
        url_quadro=_url_quadro(sem, (qctx or {}).get("rodada"), sorted(escolhidas) or equipes),
        url_painel="/t/campo/responsaveis?" + urlencode({"responsavel": nome}),
        url_onde=CAMINHO + "/onde?" + urlencode({"responsavel": nome}),
        url_pedir=CAMINHO + "/pedir?" + urlencode({"responsavel": nome}),
        # o "mostrar todas" das colunas cheias: o endereço DESTA página (o do Quadro perderia o responsável)
        url_todos="?" + urlencode([("responsavel", nome)] + semana_args + [("todos", "1")])))
    r = make_response(render_template("campo/minha_equipe.html", **ctx))
    # a posição dos técnicos está na página: nunca na cópia do navegador (como o pedaço da coluna)
    r.headers["Cache-Control"] = "no-store"
    return r


def pedir():
    """O pedaço da Nova demanda do botão do alto (sem usina): os campos de sempre da Caixa de entrada
    (`comando/_demanda_nova.html`, o mesmo `demandas_tela.contexto`), que a página põe na janela no clique; o Enviar vai à
    rota de sempre (`demandas.abrir`) com `?equipe=` e volta para a Minha equipe com o aviso."""
    from ..comando import _codigo, _meu_hmac
    from ..comando.demandas_tela import contexto
    leitura = campo_resp.visao_responsaveis()
    nome, pid = responsavel_pedido(leitura.dados or {}, leitura)
    if pid is None:
        abort(404)
    tem_login = bool(_meu_hmac())
    dem = contexto() if tem_login else {"falta": []}
    r = make_response(render_template("campo/_minha_equipe_pedir.html", dem=dem, codigo=_codigo(), tem_login=tem_login,
                                      sem_login=SEM_LOGIN, responsavel=nome,
                                      acao="/t/comando/caixa-de-entrada/demandas/nova?" + urlencode({"equipe": nome})))
    r.headers["Cache-Control"] = "no-store"
    return r
