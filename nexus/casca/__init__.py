"""A casca: Início, troca de tema, saúde e o que todo template recebe (menu, setor, tema). A cadeira saiu em 12/10/2026:
os setores (Base → Acessos) dizem o que cada pessoa vê."""
import hmac
import io
import os
import secrets
import subprocess
from datetime import datetime, timezone
from functools import lru_cache

from flask import Blueprint, abort, current_app, jsonify, redirect, render_template, request, send_file, session, url_for
from werkzeug.exceptions import RequestEntityTooLarge

from .. import pocket as nexus_pocket
from ..auth import destino_seguro, setor_telas
from ..prefixo import na_raiz, raiz
from ..torres import montar_menu, tela_no_inicio, telas_com_conteudo
# no topo, e não dentro do Início: o "no ar desde" do cartão da versão é a hora do import, a do boot (13/10/2026)
from . import personaliza, versao
from ..auth.sessao import email_da_sessao as _email_da_sessao

bp = Blueprint("casca", __name__)

# Tema (08/10/2026, Levi: "precisamos de um tema claro também"): o escuro navy é o padrão; o claro é escolha da pessoa,
# guardada no cookie (o servidor já desenha o <html data-tema> certo, sem piscar o tema errado ao carregar) e no
# localStorage do navegador (reserva, aplicada pelo _tema_cabeca.html). Cookie desconhecido ou ausente = escuro.
COOKIE_TEMA = "nexus_tema"
TEMAS = ("escuro", "claro")
UM_ANO_S = 365 * 24 * 3600


def tema_do_pedido() -> str:
    tema = request.cookies.get(COOKIE_TEMA, "")
    return tema if tema in TEMAS else "escuro"


@lru_cache(maxsize=1)
def _commit() -> str:
    """Commit em execução. No servidor vem de NEXUS_COMMIT; local, do git; sem git, 'local'."""
    if os.environ.get("NEXUS_COMMIT"):
        return os.environ["NEXUS_COMMIT"][:7]
    try:
        saida = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                               text=True, timeout=3, cwd=os.path.dirname(__file__))
        return saida.stdout.strip() or "local"
    except (OSError, subprocess.SubprocessError):
        return "local"


def _telas_prontas(app) -> frozenset[str]:
    """As telas com conteúdo (o verde do menu), calculadas uma vez: o mapa de rotas não muda depois do boot."""
    if "nexus_telas_prontas" not in app.extensions:
        app.extensions["nexus_telas_prontas"] = telas_com_conteudo(app)
    return app.extensions["nexus_telas_prontas"]


@bp.route("/", methods=["GET", "POST"])
def inicio():
    """O Início, a primeira página de todos. Honesto (auditoria A3 da porta única, 10/10/2026): até então dizia "fase 0"
    e "Com dado real: 0" com 40 telas prontas no ar, e cada cartão abria a 1ª tela da torre, que em Comando, COS,
    Contratos e Relatórios é "Em construção". O número agora é o das telas prontas, pela mesma conta do verde do menu
    (`telas_com_conteudo`); o cartão leva à 1ª tela PRONTA da torre, e a torre sem nenhuma não vira link.

    A aba Atualizações é `/?aba=atualizacoes` (13/10/2026): nasceu em /atualizacoes, e no servidor o Caddy só manda ao
    Nexus a raiz exata e os caminhos do Nexus (DEPLOY.md, 5b): /atualizacoes ia à plataforma, que respondia "Not Found"
    (tests/test_rotas_no_caminho_do_nexus.py). A aba Sugestões (24/10/2026) é `/?aba=sugestoes` pelo mesmo motivo, e o
    envio dela era o único POST da raiz até a aba Usinas (14/12/2026, `/?aba=usinas`): o "Mostrar" da senha e o envio
    da planilha de acessos também são POST."""
    if setor_telas.visao_de_cliente():
        # o Início do cliente (23/12/2026): o mapa e os cartões; o portão já deixou passar só o GET de quem o tem
        from ..torres.campo.cliente_tela import pagina_do_inicio       # adiado: casca -> torres seria circular no import
        return pagina_do_inicio()
    aba = request.args.get("aba")
    if aba == "sugestoes":
        return _sugestoes()
    if aba == "usinas":
        return _usinas()
    if request.method == "POST":
        abort(405)
    if aba == "atualizacoes":
        return _atualizacoes()
    app = current_app._get_current_object()
    perf = _inicio_do_setor(app)
    parte = request.args.get("parte")
    if parte:
        # só o bloco do setor, para o `inicio-setor.js` trocar na página enquanto falta leitura. A marca no cabeçalho é
        # o que o script confere: a sessão vencida devolve a página de entrada, que não pode entrar no bloco
        if perf is None or perf["parte"] != parte or perf["v"] is None:
            abort(404)
        resp = app.make_response(render_template(perf["template"], v=perf["v"]))
        resp.headers["X-Nexus-Parte"] = "inicio-" + parte
        resp.headers["Cache-Control"] = "no-store"
        return resp
    torres = _torres_da_pessoa()
    liberadas = setor_telas.liberadas_do_menu()
    prontas = _telas_prontas(app)
    cartoes = []
    for t in torres:
        urls = [f"/t/{t.id}/{s.id}" for s in t.telas if liberadas is None or f"{t.id}/{s.id}" in liberadas]
        das_prontas = [u for u in urls if u in prontas]
        cartoes.append({"torre": t, "url": das_prontas[0] if das_prontas else None, "prontas": len(das_prontas),
                        "total": len(urls)})
    das_torres = {t.id for t in torres}         # as prontas e as previstas contam as mesmas torres
    prontas = frozenset(u for u in prontas if u.split("/")[2] in das_torres and (liberadas is None or u[3:] in liberadas))
    return render_template("inicio.html", torres=torres, cartoes=cartoes, total_prontas=len(prontas),
                           total_telas=sum(len([s for s in t.telas if liberadas is None or f"{t.id}/{s.id}" in liberadas])
                                           for t in torres),
                           # a versão no ar: a hora do commit e desde quando está no ar; leva às Atualizações
                           # (casca/versao.py, 13/10/2026). Os pedidos presos saíram do cartão a pedido do Levi
                           # ("tire ... preso em 24hrs"): seguem no log, pelo casca/presos.py
                           versao=versao.cartao(app), aba="inicio", sug_abertas=_sugestoes_abertas(), painel_url=_painel_do_responsavel(),
                           perf=perf)


def _inicio_do_setor(app) -> dict | None:
    """O Início do setor de quem pede (Levi, 12/12/2026: "o início vai ser baseado no setor da pessoa [...] vamos começar
    pela performance"; depois: "já começa a montar o de chamados e o de segurança [...] e o de PCM"): o registro
    `nexus/inicio` diz qual bloco é o dela, e cada bloco lê a cópia dele sem esperar ninguém. O administrador vê todos
    os prontos e troca pelo seletor (`/?setor=<parte>`, lembrado na sessão). None para quem é de setor sem Início (ou
    com o Início ainda não liberado ao time), para o cliente e para o Modo cliente: segue o Início de antes. Nunca
    derruba o Início."""
    try:
        if session.get("via") == "cliente" or setor_telas.em_modo_cliente():
            return None
        from .. import inicio as INI        # adiado: casca -> inicio -> torres seria circular
        setor = setor_telas.acesso().get("setor") or {}
        adm = bool(session.get("admin"))
        pedido = request.args.get("setor")
        quer = request.args.get("parte") or pedido or session.get("inicio_setor")
        p = INI.do_pedido(app, adm, setor.get("id"), quer)
        if p and adm and pedido == p["parte"]:
            session["inicio_setor"] = pedido
        return p
    except Exception:       # noqa: BLE001 — o Início não quebra por causa do bloco do setor
        current_app.logger.exception("Início: o bloco do setor")
        return None


def _painel_do_responsavel() -> str:
    """O endereço do Painel do responsável para o Início levar a pessoa na 1ª abertura do Nexus (Levi, 30/11/2026: "caso o
    responsável esteja acessando o Nexus, ele tem que ser direcionado direto para o painel"); "" para quem não é levado:
    o administrador pela senha (sem `usuario`), o cliente, quem não é responsável no cadastro e quem não abre a tela. Nunca
    derruba o Início: qualquer falha do cadastro vira "" (o responsável só abre no Início, como antes)."""
    try:
        u = session.get("usuario")
        if not (isinstance(u, dict) and u.get("email")) or session.get("via") == "cliente":
            return ""
        from ..torres.campo import _responsavel_logado_pelo_cadastro    # adiado: casca -> torres seria circular no import
        if not _responsavel_logado_pelo_cadastro():
            return ""
        liberadas = setor_telas.liberadas_do_menu()
        if liberadas is not None and not setor_telas.pode("/t/campo/responsaveis", liberadas):
            return ""
        return na_raiz("/t/campo/responsaveis")
    except Exception:       # noqa: BLE001 — o Início não quebra por causa do atalho
        return ""


_POCKET = "/t/os/pocket"


def _torres_da_pessoa() -> list:
    """Só as torres que o setor da pessoa vê (o administrador vê tudo). A do técnico (25/12/2026) fica fora: fora do Modo
    técnico ela não abre para ninguém."""
    liberadas = setor_telas.liberadas_do_menu()
    return [t for t in current_app.extensions["nexus_torres"] if t.id != setor_telas.TORRE_TECNICO and
            (liberadas is None or any(f"{t.id}/{s.id}" in liberadas for s in t.telas))]


# ── Sugestões (24/10/2026) ───────────────────────────────────────────────────────────────────────────────────────────
_CHAVE_CODIGO, _CHAVE_AVISO, _CHAVE_AVISO_STATUS = "sugestoes_codigo", "sugestoes_aviso", "sugestoes_aviso_status"


def _codigo() -> str:
    """O código do formulário desta sessão (o login limpa a sessão e troca o código): outro site não o conhece."""
    if not session.get(_CHAVE_CODIGO):
        session[_CHAVE_CODIGO] = secrets.token_urlsafe(24)
    return session[_CHAVE_CODIGO]


def _sugestoes_abertas():
    """O número ao lado de "Sugestões" nas abas do Início (28/10/2026): as não concluídas (de todos, para o
    administrador; as da pessoa, para ela). Nunca segura a página: sem a cópia, a aba sai sem número. Para o
    administrador, desde 21/11/2026, mais os relatos do App de Campo que esperam a Grid (aberto ou reaberto;
    `casca/relatos_app.py`), que entraram na mesma lista."""
    from . import relatos_app as R
    from . import sugestoes as S
    admin = bool(session.get("admin"))
    try:
        n = S.contador(admin, _email_da_sessao())
    except Exception:            # noqa: BLE001 — o contador nunca derruba o Início
        current_app.logger.exception("contador das sugestões")
        return None
    if n is None or not admin:
        return n
    try:
        return n + (R.esperando() or 0)
    except Exception:            # noqa: BLE001 — sem o App, conta só as sugestões
        current_app.logger.exception("contador dos relatos do App")
        return n


def _sugestoes():
    """A aba Sugestões: o formulário para todos (título, área entre as torres que a pessoa vê, descrição e anexos) e,
    para o administrador, a lista de tudo o que chegou, com quem pediu e os anexos (`casca/sugestoes.py`)."""
    from . import sugestoes as S
    admin = bool(session.get("admin"))
    if request.args.get("anexo"):
        return _anexo_da_sugestao(S, admin)
    areas = {t.id: t.nome for t in _torres_da_pessoa()}
    erro, form = "", {}
    # a troca do status vem pelo endereço (?acao=status), e não pelo corpo: ler o corpo antes da conta do tamanho do envio
    # das sugestões tiraria dela a recusa do pedido grande sem ler
    if request.method == "POST" and request.args.get("acao") == "status":
        return _mudar_status_sugestao(S, admin)
    if request.method == "POST" and request.args.get("acao") == "responder":
        return _responder_sugestao(S, admin)
    if request.method == "POST" and request.args.get("acao") == "responder_app":
        return _responder_relato_app(S, admin)
    if request.method == "POST":
        erro, form = _enviar_sugestao(S, areas)
        if not erro:
            session[_CHAVE_AVISO] = "Sugestão enviada. Os administradores do Nexus recebem e leem por aqui."
            return redirect(url_for("casca.inicio", aba="sugestoes"))
    usuario = session.get("usuario") if isinstance(session.get("usuario"), dict) else {}
    email = _email_da_sessao()
    recebidas, minhas, erro_lista = [], [], ""
    todas = {t.id: t.nome for t in current_app.extensions["nexus_torres"]}
    if (admin or email) and not S.faltam_chaves():
        lista = S.lista(todas)
        erro_lista = S.ler()["erro"]
        if admin:
            # as que faltam concluir primeiro (a mais nova no alto), as concluídas depois
            recebidas = sorted(lista, key=lambda x: x["status"] == "concluida")
        # Minhas sugestões (28/10/2026, Levi: "Do lado direito tem um espaço para 'Minhas sugestões' - a pessoa consegue
        # ver o que mandou e qual status está"): pelo código do e-mail, em claro no livro
        if email:
            from ..cadastro.ligacao_campo import codigo_da_pessoa
            meu = (codigo_da_pessoa(current_app.config.get("NEXUS_PESSOA_HMAC"), email) or "").lower()
            minhas = [x for x in lista if meu and x["pessoa_hmac"] == meu]
    # os relatos do App de Campo (21/11/2026, Levi: "pode ir para sugestões no início com uma tag de App de campo!"): só o
    # administrador, na mesma lista, com a etiqueta; o resolvido vai para o fim como a concluída (casca/relatos_app.py)
    relatos = {"relatos": [], "erro": "", "ligado": False}
    if admin:
        from . import relatos_app as R
        try:
            relatos = R.ler()
        except Exception as ex:  # noqa: BLE001 — o App nunca derruba as Sugestões
            current_app.logger.exception("relatos do App")
            relatos = {"relatos": [], "erro": f"{type(ex).__name__}", "ligado": True}
        if relatos["relatos"]:
            recebidas = sorted(recebidas + list(relatos["relatos"]),
                               key=lambda x: x["quando"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
            recebidas = sorted(recebidas, key=lambda x: x.get("concluido", x.get("status") == "concluida"))
    por_quem, quem_de = _contar_por_quem(recebidas)
    resp = render_template("sugestoes.html", aba="sugestoes", areas=areas, form=form, erro=erro,
                           relatos_ligado=relatos.get("ligado", False), erro_relatos=relatos.get("erro") or "",
                           pode_responder_app=bool(email),
                           aviso=session.pop(_CHAVE_AVISO, None), codigo=_codigo(), novo_id=S.novo_id(),
                           tem_login=bool(str(usuario.get("email") or "").strip()), faltam=S.faltam_chaves(),
                           admin=admin, recebidas=recebidas, minhas=minhas, erro_lista=erro_lista,
                           aceitos=S.aceitos(), status_mudaveis=[(k, S.STATUS[k][0]) for k in S.STATUS_MUDAVEIS],
                           novo_resposta_id=S.novo_resposta_id, resposta_max=S.RESPOSTA_MAX,
                           por_area=_contar_por_area(recebidas), por_quem=por_quem, quem_de=quem_de,
                           por_origem=_contar_por_origem(recebidas),
                           aviso_status=session.pop(_CHAVE_AVISO_STATUS, None),
                           sug_abertas=_sugestoes_abertas(),
                           max_mb=S.MAX_MB_ARQUIVO, max_arquivos=S.MAX_ARQUIVOS, max_total=S.MAX_MB_TOTAL,
                           titulo_max=S.TITULO_MAX, texto_max=S.TEXTO_MAX)
    return resp, (400 if erro else 200)


def _enviar_sugestao(S, areas: dict) -> tuple[str, dict]:
    """(erro, o que a pessoa digitou). O tamanho é conferido antes de ler o corpo: um pedido maior que o limite não
    chega a ocupar a memória nem o disco do servidor."""
    from ..auth.origem import de_outro_site as _de_outro_site
    if _de_outro_site():
        return "Pedido de outro site: nada foi enviado.", {}
    teto = S.MAX_MB_TOTAL * S.MB + S.MB             # os anexos + o texto do formulário, com folga
    if (request.content_length or 0) > teto:
        return (f"Os anexos passam de {S.MAX_MB_TOTAL} MB juntos, o limite por sugestão. Nada foi enviado.", {})
    request.max_content_length = teto                  # o corpo sem tamanho declarado também para no teto
    try:
        form = {k: request.form.get(k, "") for k in ("titulo", "area", "descricao", "novo_id")}
        arquivos = [(f.filename, f.stream) for f in request.files.getlist("anexos")]
    except RequestEntityTooLarge:
        return f"Os anexos passam de {S.MAX_MB_TOTAL} MB juntos, o limite por sugestão. Nada foi enviado.", {}
    certo = session.get(_CHAVE_CODIGO) or ""
    enviado = request.form.get("codigo") or ""
    if not certo or not hmac.compare_digest(enviado.encode(), certo.encode()):
        return "O formulário venceu (a sessão mudou desde que a tela abriu): abra a aba de novo. Nada foi enviado.", form
    usuario = session.get("usuario") if isinstance(session.get("usuario"), dict) else {}
    try:
        S.criar(form, arquivos, usuario, areas)
    except S.Recusada as ex:
        return f"{ex}. Nada foi enviado{'; anexe os arquivos de novo' if arquivos else ''}.", form
    except Exception as ex:      # noqa: BLE001 — banco fora, rede: a pessoa sabe que não foi
        current_app.logger.exception("sugestão não gravada")
        return (f"Não consegui gravar agora ({type(ex).__name__}). Tente de novo em instantes"
                f"{'; anexe os arquivos de novo' if arquivos else ''}.", form)
    return "", form


def _mudar_status_sugestao(S, admin: bool):
    """`POST /?aba=sugestoes` com `acao=status`: o administrador muda o status (Iniciada, Em verificação, Concluída). A
    resposta volta à aba, com o aviso (deu certo ou não) no alto da lista."""
    from ..auth.origem import de_outro_site as _de_outro_site
    if not admin:
        abort(403)
    certo = session.get(_CHAVE_CODIGO) or ""
    enviado = request.form.get("codigo") or ""
    if _de_outro_site() or not certo or not hmac.compare_digest(enviado.encode(), certo.encode()):
        session[_CHAVE_AVISO_STATUS] = ("erro", "O formulário venceu (a sessão mudou desde que a tela abriu): abra a aba "
                                                "de novo. O status não mudou.")
        return redirect(url_for("casca.inicio", aba="sugestoes"))
    usuario = session.get("usuario") if isinstance(session.get("usuario"), dict) else {}
    sid = request.form.get("sugestao")
    try:
        S.mudar_status(sid, request.form.get("status"), usuario)
        session[_CHAVE_AVISO_STATUS] = ("ok", f"Status mudado para {S.STATUS[request.form.get('status')][0]}.")
    except S.Recusada as ex:
        session[_CHAVE_AVISO_STATUS] = ("erro", f"{ex}. O status não mudou.")
    except Exception as ex:      # noqa: BLE001 — banco fora: a pessoa sabe que não foi
        current_app.logger.exception("status da sugestão não gravado")
        session[_CHAVE_AVISO_STATUS] = ("erro", f"Não consegui gravar agora ({type(ex).__name__}). O status não mudou.")
    return redirect(url_for("casca.inicio", aba="sugestoes") + f"#sug-{sid}")


def _responder_sugestao(S, admin: bool):
    """`POST /?aba=sugestoes&acao=responder` (11/11/2026, Levi: "Gostaria de conseguir responder as sugestões"): o
    administrador escreve a resposta; a pessoa que sugeriu lê em Minhas sugestões. Volta à sugestão, com o aviso."""
    from ..auth.origem import de_outro_site as _de_outro_site
    if not admin:
        abort(403)
    sid = request.form.get("sugestao") or ""
    volta = redirect(url_for("casca.inicio", aba="sugestoes") + f"#sug-{sid}")
    certo = session.get(_CHAVE_CODIGO) or ""
    enviado = request.form.get("codigo") or ""
    if _de_outro_site() or not certo or not hmac.compare_digest(enviado.encode(), certo.encode()):
        session[_CHAVE_AVISO_STATUS] = ("erro", "O formulário venceu (a sessão mudou desde que a tela abriu): abra a aba "
                                                "de novo. A resposta não foi gravada.")
        return volta
    usuario = session.get("usuario") if isinstance(session.get("usuario"), dict) else {}
    try:
        S.responder(sid, request.form.get("resposta"), usuario, request.form.get("novo_id"))
        session[_CHAVE_AVISO_STATUS] = ("ok", "Resposta gravada. Quem sugeriu lê em Minhas sugestões.")
    except S.Recusada as ex:
        session[_CHAVE_AVISO_STATUS] = ("erro", f"{ex}. A resposta não foi gravada.")
    except Exception as ex:      # noqa: BLE001 — banco fora: a pessoa sabe que não foi
        current_app.logger.exception("resposta da sugestão não gravada")
        session[_CHAVE_AVISO_STATUS] = ("erro", f"Não consegui gravar agora ({type(ex).__name__}). A resposta não foi "
                                                "gravada.")
    return volta


def _responder_relato_app(S, admin: bool):
    """`POST /?aba=sugestoes&acao=responder_app` (21/11/2026): o administrador responde ao relato do App de Campo. A
    resposta vai ao servidor do App (o caminho A: o App é a fonte do relato), que a grava como a do Admin/Supervisor de
    lá; o técnico lê em Meus relatos. Nada fica no banco do Nexus. Volta ao relato, com o aviso."""
    from ..auth.origem import de_outro_site as _de_outro_site
    from . import relatos_app as R
    if not admin:
        abort(403)
    rid = request.form.get("relato") or ""
    volta = redirect(url_for("casca.inicio", aba="sugestoes") + (f"#sug-app-{rid}" if R.ID_RE.fullmatch(rid) else ""))
    certo = session.get(_CHAVE_CODIGO) or ""
    enviado = request.form.get("codigo") or ""
    if _de_outro_site() or not certo or not hmac.compare_digest(enviado.encode(), certo.encode()):
        session[_CHAVE_AVISO_STATUS] = ("erro", "O formulário venceu (a sessão mudou desde que a tela abriu): abra a aba "
                                                "de novo. A resposta não foi enviada.")
        return volta
    usuario = session.get("usuario") if isinstance(session.get("usuario"), dict) else {}
    try:
        R.responder(rid, request.form.get("resposta"), usuario, request.form.get("novo_id"), S.RESPOSTA_MAX)
        session[_CHAVE_AVISO_STATUS] = ("ok", "Resposta enviada ao App: o técnico lê em Meus relatos.")
    except R.Recusada as ex:
        session[_CHAVE_AVISO_STATUS] = ("erro", f"{ex}. A resposta não foi enviada.")
    except R.FonteErro as ex:
        session[_CHAVE_AVISO_STATUS] = ("erro", f"A resposta não foi enviada: {ex}.")
    except Exception as ex:      # noqa: BLE001 — nunca um 500 por causa do App
        current_app.logger.exception("resposta ao relato do App não enviada")
        session[_CHAVE_AVISO_STATUS] = ("erro", f"Não consegui falar com o App agora ({type(ex).__name__}). A resposta "
                                                "não foi enviada.")
    return volta


def _contar_por_origem(recebidas: list[dict]) -> list[tuple[str, str, int]]:
    """(chave, nome, quantas) por tipo de demanda, para o filtro das recebidas (21/11/2026, Levi: "nas sugestões deve dar
    para filtrar o Tipo de demanda Nexus/App de campo!"): a sugestão escrita no Nexus e o relato do App de Campo. Só o
    tipo que tem alguma entra na lista."""
    n_app = sum(1 for s in recebidas if s.get("origem") == "app")
    return [(k, nome, n) for k, nome, n in (("nexus", "Nexus", len(recebidas) - n_app), ("app", "App de campo", n_app)) if n]


def _contar_por_area(recebidas: list[dict]) -> list[tuple[str, str, int]]:
    """(chave, nome, quantas) por área das sugestões recebidas, para o contador ao lado da lista (11/11/2026, Levi: "Ao
    lado das sugestões tem que ter um contador por setor, eu clico e filtra"). A sugestão sem área vai em "Sem área"."""
    conta: dict[str, list] = {}
    for s in recebidas:
        k = s.get("area") or "_sem"
        conta.setdefault(k, [s.get("area_nome") or "Sem área", 0])[1] += 1
    return sorted(((k, nome, n) for k, (nome, n) in conta.items()), key=lambda x: (x[0] == "_sem", -x[2], x[1]))


def _contar_por_quem(recebidas: list[dict]) -> tuple[list[tuple[str, str, int]], dict[str, str]]:
    """([(chave, nome, quantas)] por quem solicitou, pelo nome; {id da sugestão: chave}), para o filtro Quem solicitou das
    recebidas (12/11/2026, Levi: "filtrar por setor e por quem solicitou"). A pessoa é a do código do e-mail (o mesmo
    nome em duas pessoas não se mistura); a chave é só a ordem nesta página ("q1", "q2"): o código não vai ao HTML."""
    grupos: dict[str, dict] = {}
    de: dict[str, str] = {}
    for s in recebidas:
        nome = s.get("nome") or ""
        g = grupos.setdefault(s.get("pessoa_hmac") or f"nome:{nome}", {"chave": f"q{len(grupos) + 1}", "nome": "", "n": 0})
        g["nome"] = g["nome"] or nome
        g["n"] += 1
        de[s["id"]] = g["chave"]
    lista = sorted(((g["chave"], g["nome"] or "Sem o nome", g["n"]) for g in grupos.values()),
                   key=lambda x: (x[1] == "Sem o nome", x[1].casefold()))
    return lista, de


def _anexo_da_sugestao(S, admin: bool):
    """`/?aba=sugestoes&anexo=<id>&n=<n>`: só o administrador baixa. Imagem abre no navegador; o resto baixa. Com
    `n=todos` (o "Baixar arquivos", 24/10/2026), todos os anexos da sugestão num .zip."""
    if not admin:
        abort(403)
    if request.args.get("n") == "todos":
        pacote = S.zip_da_sugestao(request.args.get("anexo"))
        if not pacote:
            abort(404)
        dados, nome = pacote
        resp = send_file(io.BytesIO(dados), mimetype="application/zip", as_attachment=True, download_name=nome,
                         max_age=0)
        resp.headers["Cache-Control"] = "private, no-store"
        return resp
    achado = S.arquivo(request.args.get("anexo"), request.args.get("n"))
    if not achado:
        abort(404)
    caminho, a = achado
    imagem = S.eh_imagem(a["arquivo"])
    resp = send_file(caminho, mimetype=S.tipo_servido(a["arquivo"]), as_attachment=not imagem,
                     download_name=a.get("nome") or a["arquivo"], max_age=0)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Cache-Control"] = "private, no-store"
    return resp


def _atualizacoes():
    """A aba Atualizações do Início (13/10/2026, Levi: "Inclua no início uma sub aba de atualizações mostrando as últimas
    atualizações dos commits e o que mudou! Ao clicar em versão no ar já leva para lá!"): por dia, com o que mudou; desde
    19/10/2026 só novidade e correção. Desde 12/11/2026 (Levi: "ao lado das atualizações, tivesse os cards de quantos
    commits as pessoas que estão mexendo no Nexus fizeram. E clicando nas pessoas vai ficar filtrado. E também que esteja
    sempre filtrado no mês atual, que dê para filtrar em outros meses também"): um mês por vez (`?mes=AAAA-MM`, o atual no
    padrão), os cartões por pessoa ao lado (`versao.pessoas`) e o filtro por pessoa (`?autor=`, um ou mais). Desde
    01/12/2026 o mês anterior e o seguinte ficam à vista (`versao.vizinhos`; Levi, no dia 1: "cadê meus commits
    antigos???"). Desde 09/12/2026 com os commits da plataforma de Performance na mesma lista
    (`versao.historico_com_a_plataforma`; Levi: "eu fiz várias coisas de performance e não está aparecendo")."""
    historico, erro_plataforma = versao.historico_com_a_plataforma(current_app.config)
    mes = versao.mes_pedido(request.args.get("mes"), historico)
    pessoas = versao.pessoas(historico, mes)
    conhecidas = {p["chave"] for p in pessoas}
    autores = [a for a in request.args.getlist("autor") if a in conhecidas]
    itens = versao.da_aba(historico, mes, autores)
    return render_template("atualizacoes.html", dias=versao.dias(itens), total=len(itens), tem_git=bool(historico),
                           mes=mes, mes_nome=versao.nome_do_mes(mes), meses=versao.meses(historico),
                           mes_atual=versao.mes_pedido(None, historico), pessoas=pessoas, autores=autores,
                           vizinhos=versao.vizinhos(historico, mes), erro_plataforma=erro_plataforma,
                           commits_mes=sum(p["commits"] for p in pessoas),
                           no_ar=versao.local()["sha"], conta=versao.contagem,
                           versao=versao.cartao(current_app._get_current_object()), aba="atualizacoes",
                           sug_abertas=_sugestoes_abertas())


# ── Usinas (14/12/2026) ────────────────────────────────────────────────────────────�
PLANILHA_ACESSOS_MAX = 6 * 1024 * 1024       # o .xlsx de senhas do COS tem 84 KB (14/12/2026); 6 MB é folga de sobra


def _usinas():
    """A aba Usinas do Início (`nexus/inicio/usinas.py`): a tabela das usinas mobilizadas, a ficha de cada uma no clique
    e, nela, os acessos do livro de acessos (`cadastro/acessos_usina.py`), com a senha só no "Mostrar". Nunca para o
    cliente (a conta do cliente nem chega aqui, pelo portão; o Modo cliente do administrador também não vê). O POST é
    `acao=mostrar` (de todos, devolve JSON) ou `acao=conferir|gravar` (o envio da planilha, só do administrador)."""
    from ..inicio import usinas as U
    if setor_telas.visao_de_cliente():
        abort(403)
    app = current_app._get_current_object()
    admin = bool(session.get("admin"))
    conf = conf_emg = None
    if request.method == "POST":
        acao = request.args.get("acao")
        if acao == "mostrar":
            return _mostrar_senha(app)
        if acao not in ("conferir", "gravar"):
            abort(405)
        if not admin:
            abort(403)
        if request.args.get("livro") == "emergencia":
            conf_emg = _enviar_fichas_de_emergencia(app, acao == "gravar")
        else:
            conf = _enviar_planilha_de_acessos(app, U, acao == "gravar")
    v = U.pagina(app)
    vistas = None
    if admin and v.get("lido"):
        from ..cadastro import acessos_usina as A
        from ..campo import visao
        try:
            vistas = A.vistas(app, visao._Base())
            A.agendar(app)
        except Exception as ex:      # noqa: BLE001 — a lista de quem viu nunca derruba a aba
            current_app.logger.warning("senhas vistas: a lista não abriu (%s)", type(ex).__name__)
    return render_template("inicio_usinas.html", aba="usinas", sug_abertas=_sugestoes_abertas(), us=v, admin=admin,
                           conf=conf, conf_emg=conf_emg, vistas=vistas, codigo=_codigo())


def _codigo_confere() -> bool:
    certo = session.get(_CHAVE_CODIGO) or ""
    enviado = request.form.get("codigo") or ""
    return bool(certo) and hmac.compare_digest(enviado.encode(), certo.encode())


SENHAS_POR_PEDIDO = 200      # uma ficha aberta pede as dela de uma vez (a da Thopen: 4 da usina + 13 do cliente)


def _mostrar_senha(app):
    """`POST /?aba=usinas&acao=mostrar`: a senha (e a nota) dos acessos pedidos (`ref`, um ou vários). Desde 21/12/2026
    o bloco Acessos e senhas abre fechado e, aberto, já mostra todas as da ficha num pedido só (Levi: "deixa recolhido.
    Se a pessoa quiser, ela expande e já mostra. E aí é possível copiar"). A linha de quem viu cada uma vai ao disco
    antes; sem ela, nenhuma sai. A resposta não fica em cache nenhum."""
    from ..auth.origem import de_outro_site as _de_outro_site
    from ..cadastro import acessos_usina as A
    if _de_outro_site():
        return jsonify(ok=False, erro="Pedido de outro site."), 403
    if not _codigo_confere():
        return jsonify(ok=False, erro="A página venceu (a sessão mudou desde que ela abriu): recarregue."), 400
    try:
        refs = [r for r in request.form.getlist("ref") if r][:SENHAS_POR_PEDIDO] or [""]
        itens = [(r, A.revelar(r)) for r in refs]
        usina = request.form.get("usina") or ""
        quem = session.get("usuario") if isinstance(session.get("usuario"), dict) else {}
        for _r, item in itens:
            A.registrar_vista(app, quem, int(usina) if usina.isdigit() else None, item)
    except A.Recusada as ex:
        return jsonify(ok=False, erro=str(ex)), 409
    except OSError as ex:
        current_app.logger.error("senhas vistas: o registro não foi ao disco (%s)", type(ex).__name__)
        return jsonify(ok=False, erro="Não consegui gravar o registro de quem viu a senha: sem ele a senha não "
                                      "aparece. Tente de novo em instantes."), 503
    A.agendar(app)
    um = itens[0][1]
    resp = jsonify(ok=True, senha=um["senha"], nota=um["nota"],
                   itens=[{"ref": r, "senha": i["senha"], "nota": i["nota"]} for r, i in itens])
    resp.headers["Cache-Control"] = "private, no-store"
    return resp


def _arquivo_enviado(qual: str) -> tuple[bytes, str]:
    """(o .xlsx que veio no formulário, "") ou (b"", o que dizer à pessoa). Lido na memória, sem guardar o arquivo."""
    from ..auth.origem import de_outro_site as _de_outro_site
    if _de_outro_site():
        abort(403)
    grande = f"O arquivo passa de 6 MB: não é {qual}. Nada foi gravado."
    if (request.content_length or 0) > PLANILHA_ACESSOS_MAX:
        return b"", grande
    request.max_content_length = PLANILHA_ACESSOS_MAX
    try:
        arq = request.files.get("arquivo")
        conteudo = arq.read() if arq and arq.filename else b""
    except RequestEntityTooLarge:
        return b"", grande
    if not _codigo_confere():
        return b"", "O formulário venceu (a sessão mudou desde que a tela abriu): abra a aba de novo. Nada foi gravado."
    return conteudo, "" if conteudo else f"Escolha o arquivo d{qual} (.xlsx)."


def _enviar_fichas_de_emergencia(app, gravar: bool) -> dict:
    """As fichas de emergência (28/12/2026, `cadastro/emergencia.py`), no mesmo pé e do mesmo jeito do Livro de acessos."""
    from ..cadastro import emergencia as E
    from ..campo import visao
    conteudo, erro = _arquivo_enviado("a planilha das fichas de emergência")
    if erro:
        return {"erro": erro}
    try:
        b = visao._Base()
        if not b.por_id:
            raise E.Recusada("Não consegui ler o cadastro das usinas agora: sem ele nenhuma ficha liga. Nada foi gravado")
        res = E.gravar(conteudo, session.get("usuario"), b) if gravar else E.conferir(conteudo, b)
    except E.Recusada as ex:
        return {"erro": f"{str(ex).rstrip('.')}."}
    except Exception as ex:      # noqa: BLE001 — banco fora, rede; só o tipo: o rastro levaria um telefone ao log
        app.logger.error("fichas de emergência não %s (%s)", "gravadas" if gravar else "lidas", type(ex).__name__)
        return {"erro": f"Não consegui {'gravar no' if gravar else 'ler o'} banco agora ({type(ex).__name__}). Tente de novo "
                        "em instantes."}
    if gravar:
        E.renovar(app)
    return dict(res, gravou=gravar)


def _enviar_planilha_de_acessos(app, U, gravar: bool) -> dict:
    """Conferir lê a planilha e mostra o que entraria, sem gravar; Gravar lê de novo e troca o livro. O arquivo não fica
    guardado: é lido na memória e descartado. Devolve o que a tela mostra ({"erro"} ou o resumo, com `gravou`)."""
    from ..cadastro import acessos_usina as A
    from ..campo import visao
    conteudo, erro = _arquivo_enviado("a planilha de senhas")
    if erro:
        return {"erro": erro}
    try:
        b = visao._Base()
        if not b.mobilizadas:
            raise A.Recusada("Não consegui ler o cadastro das usinas agora: sem ele nenhum nome liga. Nada foi gravado")
        if gravar:
            res = A.gravar(conteudo, session.get("usuario") if isinstance(session.get("usuario"), dict) else {}, b)
            U.renovar_acessos(app)
        else:
            res = A.conferir(conteudo, b)
    except A.Recusada as ex:
        return {"erro": f"{str(ex).rstrip('.')}."}
    except Exception as ex:      # noqa: BLE001 — banco fora, rede: a pessoa sabe que não foi
        # só o tipo do erro: o rastro inteiro poderia levar ao log um pedaço do que a planilha traz
        current_app.logger.error("planilha de acessos não %s (%s)", "gravada" if gravar else "lida", type(ex).__name__)
        return {"erro": f"Não consegui {'gravar no' if gravar else 'ler o'} banco agora ({type(ex).__name__}). Nada foi "
                        "gravado; tente de novo em instantes."}
    return dict(res, gravou=gravar)


@bp.route("/tema", methods=["POST"])
def tema():
    """A troca de tema sem JavaScript (o botão do topo é um formulário). Com JavaScript a troca é na hora, no navegador,
    que grava o mesmo cookie; aqui ele é gravado pelo servidor e a pessoa volta para a mesma tela."""
    escolhido = request.form.get("tema", "")
    if escolhido not in TEMAS:
        abort(400)
    resp = redirect(destino_seguro(request.form.get("voltar")))
    # sem HttpOnly de propósito: o botão troca o tema no navegador e grava este mesmo cookie
    resp.set_cookie(COOKIE_TEMA, escolhido, max_age=UM_ANO_S, path="/", samesite="Lax",
                    secure=bool(current_app.config.get("SESSION_COOKIE_SECURE")))
    return resp


@bp.route("/t/base/personalizacao", methods=["GET", "POST"])
def personalizacao():
    """A Personalização (23/12/2026, `casca/personaliza.py`): a barra lateral e o tema de cada pessoa. De todo
    setor (`setor_telas.LIVRES`), menos o cliente. Sem JavaScript: o clique num cartão é um formulário, grava o cookie e volta
    para a página já com a escolha aplicada."""
    if not personaliza.tem():
        abort(403)
    if request.method == "GET":
        return render_template("personalizacao.html", barras=personaliza.BARRAS, paletas=personaliza.PALETAS,
                               amostra=personaliza.amostra,
                               fontes_de_todos=personaliza.fontes(*(o[0] for o in personaliza.PALETAS)))
    for campo, cookie, opcoes in (("barra", personaliza.COOKIE_BARRA, personaliza.BARRAS),
                                  ("paleta", personaliza.COOKIE_PALETA, personaliza.PALETAS)):
        escolha = request.form.get(campo, "")
        if any(escolha == o[0] for o in opcoes):
            resp = redirect(na_raiz("/t/base/personalizacao"))
            resp.set_cookie(cookie, escolha, max_age=UM_ANO_S, path="/", samesite="Lax", httponly=True,
                            secure=bool(current_app.config.get("SESSION_COOKIE_SECURE")))
            return resp
    abort(400)


@bp.route("/t/base/paleta")
def paleta():
    """As cores de uma paleta (`?p=fria`; sem `p`, a da Grid): o escuro ao lado do claro, token a token. Nasceu em 04/11/2026
    como Paleta Nexus, só para administradores; desde 25/12/2026 abre pelos três pontos de cada paleta da Personalização, para
    quem personaliza (Levi: "a pessoa clica em três pontos de cada tema e vê a paleta"). Mora em /t/base/ porque o Caddy do
    servidor só manda ao Nexus a raiz, /t/* e poucos outros caminhos (tests/test_rotas_no_caminho_do_nexus.py)."""
    if not personaliza.tem():
        abort(403)
    qual = request.args.get("p", "grid")
    nome, sub = next(((o[1], o[2]) for o in personaliza.PALETAS if o[0] == qual), (None, None))
    if nome is None:
        abort(404)
    from . import paleta_tokens as PA
    escuro, claro, grupos = PA.grupos(qual)
    return render_template("paleta.html", escuro=escuro, claro=claro, grupos=grupos, qual=qual, nome=nome, sub=sub)


# o ícone de cada tela no menu do cliente, que é uma lista só (16/12/2026): o da torre servia ao grupo, e duas telas da
# mesma torre ficariam com o mesmo ícone lado a lado
_ICONE_DO_CLIENTE = {"/t/campo/rondas": "path", "/t/campo/chamados": "headset", "/t/pcm/quadro": "kanban", "/t/pcm/pecas": "package",
                     "/t/hseq/extintores": "fire-extinguisher", "/t/cos/normalizacoes": "warning-diamond"}
# as telas do cliente que vêm logo depois do Comando, fora da ordem das torres (22/12/2026): as Ocorrências são a segunda
# pergunta de quem abre o Comando
_DEPOIS_DO_COMANDO = ("/t/cos/normalizacoes",)


def _vista_cliente(menu: list[dict]) -> dict | None:
    """O menu lateral do cliente (e do administrador no Modo cliente), no desenho do mockup da Visão do cliente
    (08/11/2026, Levi: "a ideia é ter uma visão parecida com essa para o cliente"): no alto, o cliente e "acesso de
    cliente · só leitura"; a Visão do cliente vira o item **Minhas usinas** ("Comando" até 23/12/2026, Levi: "Troca o
    nome. Comando por minhas usinas"), o primeiro; torre com uma tela só vira um item com
    o nome da tela (Rondas); com mais de uma, o grupo da torre (Segurança: Extintores, EPI e EPC). Desde 23/12/2026 o
    primeiro é o Início dele (o mapa e os cartões, `campo/inicio_cliente.py`), com as Minhas usinas logo depois. None para quem
    não é cliente.
    Sem a divisão por setor desde 16/12/2026 (Levi: "eu também não quero que a gente se apegue à divisão de setores [...]
    A gente vai mostrar tudo como se fosse uma sessão só, que como é para o cliente, a visão é mais simples e direta"):
    cada tela vira um item, na ordem das torres, com o ícone dela (`_ICONE_DO_CLIENTE`; sem ele, o da torre)."""
    modo = setor_telas.em_modo_cliente()
    if session.get("via") != "cliente" and not modo:
        return None
    nome = (session.get("modo_cliente") or {}).get("nome") if modo else (session.get("usuario") or {}).get("nome")
    itens, comando = [], None
    for t in menu:
        telas = []
        for s in t["telas"]:
            if f"/t/{t['id']}/{s['id']}" == "/t/campo/cliente":
                comando = {"tipo": "item", "nome": "Minhas usinas", "url": s["url"], "icone": "gauge",
                           "filhas": s["filhas"]}
            else:
                telas.append(s)
        for s in telas:
            itens.append({"tipo": "item", "nome": s["nome"], "url": s["url"], "filhas": s["filhas"],
                          "icone": _ICONE_DO_CLIENTE.get(f"/t/{t['id']}/{s['id']}", t["icone"])})
    itens.sort(key=lambda x: x["url"] not in _DEPOIS_DO_COMANDO)      # o resto segue a ordem das torres
    mes = setor_telas.mes_do_cliente()
    inicio = [{"tipo": "item", "nome": "Início", "url": "/", "icone": "house", "filhas": ()}] if setor_telas.tem_inicio_do_cliente() else []
    return {"nome": nome or "Cliente", "modo": modo, "itens": inicio + ([comando] if comando else []) + itens,
            "mes": f"{mes:%Y-%m}", "meses": setor_telas.meses_do_cliente()}


# os ícones do menu do técnico, na ordem das telas da torre dele
_ICONE_DO_TECNICO = {"inicio": "house", "caixa": "tray", "programacao": "calendar-blank", "os": "wrench",
                     "usinas": "solar-panel", "rondas": "footprints", "seguranca": "shield-check", "pontos": "medal", "gestor": "clipboard-text"}


def _caixa_do_tecnico() -> int:
    """As demandas que esperam o técnico da sessão, para o número do menu dele. A leitura que falha não derruba a página."""
    from ..campo import tecnicos
    from ..comando import demandas
    t = setor_telas.tecnico_da_sessao()
    try:
        return demandas.esperam(tecnicos.codigo(current_app, t["pessoa_id"])) if t and not demandas.faltam_chaves() else 0
    except Exception:            # noqa: BLE001
        current_app.logger.exception("menu do técnico: a conta da Caixa não saiu")
        return 0


def _vista_tecnico(menu: list[dict]) -> dict | None:
    """O menu lateral do técnico (25/12/2026) e do administrador no Modo técnico: quem é, e uma lista só com as telas
    dele, as da torre primeiro (o gestor de contrato que também executa em usina tem mais a Visão do gestor). None para
    quem não é técnico."""
    t = setor_telas.tecnico_da_sessao()
    if not t and setor_telas.acesso().get("so_tecnico"):       # o Profissional de campo sem usina: o menu dele, vazio
        t = {"nome": (session.get("usuario") or {}).get("nome") or ""}
    if not t:
        return None
    itens = [{"nome": s["nome"], "url": s["url"], "id": s["id"], "conta": s.get("conta"),
              "icone": _ICONE_DO_TECNICO.get(s["id"], "circle"), "prefixos": s["prefixos"]}
             for x in sorted(menu, key=lambda x: x["id"] != setor_telas.TORRE_TECNICO) for s in x["telas"]]
    return {"nome": t["nome"], "modo": setor_telas.em_modo_tecnico(), "itens": itens}


# ── o Modo cliente (07/11/2026) ──────────────────────────────────────────────────────────────────────────────────
# Levi: "Ao clicar no nome deles e abrir o menu lateral ter um 'Modo Cliente' aí aparecer um card na frente dando um blur
# de fundo pedindo para escolher o cliente. No menu lateral também tem que ter 'sair do modo cliente'". O administrador
# vê o Nexus como o cliente escolhido veria (as telas do setor Clientes, com as usinas dele: `setor_telas.portao_cliente`
# e `cliente_da_sessao`). Moram em /t/base/ porque o Caddy só manda ao Nexus a raiz, /t/* e poucos outros.
_CODIGO_CASCA = "casca_codigo"


def _codigo_casca() -> str:
    if not session.get(_CODIGO_CASCA):
        session[_CODIGO_CASCA] = secrets.token_urlsafe(24)
    return session[_CODIGO_CASCA]


def _form_da_casca_ok() -> bool:
    from ..torres.moldura import _de_outro_site
    certo, enviado = session.get(_CODIGO_CASCA) or "", request.form.get("codigo") or ""
    return not _de_outro_site() and bool(certo) and hmac.compare_digest(enviado.encode(), certo.encode())


def _clientes_do_cadastro() -> list[dict]:
    """[{id, nome, usinas}] do cadastro do Nexus, em ordem de nome (o mesmo recorte da Visão do cliente: cliente_id da
    usina)."""
    from ..campo import visao
    from ..dados import fatos as D
    b = visao._Base()
    usinas: dict = {}
    for u in b.por_id.values():
        cid = D._id(u.get("cliente_id"))
        if cid:
            usinas[cid] = usinas.get(cid, 0) + 1
    return sorted(({"id": i, "nome": n, "usinas": usinas.get(i, 0)} for i, n in b.nome_cliente.items() if i and n),
                  key=lambda c: c["nome"].lower())


@bp.route("/t/base/modo-cliente/clientes")
def modo_cliente_clientes():
    """A lista do card de escolha (pedida só quando o card abre)."""
    if not session.get("admin"):
        abort(403)
    try:
        return jsonify(ok=True, clientes=_clientes_do_cadastro())
    except Exception as ex:      # noqa: BLE001 — sem o cadastro, o card diz por quê
        return jsonify(ok=False, clientes=[], erro=f"Não consegui ler os clientes do cadastro ({type(ex).__name__})")


@bp.route("/t/base/modo-cliente", methods=["POST"])
def modo_cliente_entrar():
    """Entra (ou troca) no Modo cliente e leva ao Início do cliente, que abre a 1ª tela dele."""
    if not session.get("admin"):
        abort(403)
    if not _form_da_casca_ok():
        abort(403)
    cid = request.form.get("cliente_id", type=int)
    try:
        cliente = next((c for c in _clientes_do_cadastro() if c["id"] == cid), None)
    except Exception:            # noqa: BLE001
        cliente = None
    if not cliente:
        abort(400)
    session.pop("modo_tecnico", None)
    session["modo_cliente"] = {"id": cliente["id"], "nome": cliente["nome"]}
    current_app.logger.info("Modo cliente: %s vendo como %s.", (session.get("usuario") or {}).get("email") or
                            "senha de administrador", cliente["nome"])
    return redirect(url_for("casca.inicio"), code=303)


@bp.route("/t/base/cliente-mes", methods=["POST"])
def cliente_mes():
    """O mês das telas do cliente, escolhido no topo (08/11/2026): fica na sessão e vale para todas. Volta à tela de onde
    veio (só caminho do próprio Nexus)."""
    if not setor_telas.visao_de_cliente():
        abort(403)
    if not _form_da_casca_ok():
        abort(403)
    mes = request.form.get("mes") or ""
    if mes in {k for k, _ in setor_telas.meses_do_cliente()}:
        session["cliente_mes"] = mes
    volta = request.form.get("volta") or "/"
    return redirect(destino_seguro(volta if volta.startswith("/t/") else "/"), code=303)


@bp.route("/t/base/modo-cliente/sair", methods=["POST"])
def modo_cliente_sair():
    if not _form_da_casca_ok():
        abort(403)
    session.pop("modo_cliente", None)
    return redirect(url_for("casca.inicio"), code=303)


# ── o Modo técnico (25/12/2026): o administrador vê o Nexus como um técnico de campo veria (a visão do técnico) ──
@bp.route("/t/base/modo-tecnico/lista")
def modo_tecnico_lista():
    """A lista do card de escolha (pedida só quando o card abre): quem executa em alguma usina."""
    if not session.get("admin"):
        abort(403)
    from ..campo import tecnicos
    try:
        return jsonify(ok=True, itens=tecnicos.lista(current_app))
    except Exception as ex:      # noqa: BLE001 — sem o banco, o card diz por quê
        return jsonify(ok=False, itens=[], erro=f"Não consegui ler os técnicos no banco ({type(ex).__name__})")


@bp.route("/t/base/modo-tecnico", methods=["POST"])
def modo_tecnico_entrar():
    if not session.get("admin") or not _form_da_casca_ok():
        abort(403)
    from ..campo import tecnicos
    pid = request.form.get("escolha", type=int)
    try:
        t = next((x for x in tecnicos.lista(current_app) if x["id"] == pid), None)
    except Exception:            # noqa: BLE001
        t = None
    if not t:
        abort(400)
    session.pop("modo_cliente", None)
    session["modo_tecnico"] = {"id": t["id"], "nome": t["nome"]}
    # o número da pessoa, e não o nome: o log do servidor não guarda nome de técnico
    current_app.logger.info("Modo técnico: %s vendo como a pessoa %s.", _email_da_sessao() or "senha de administrador", pid)
    return redirect(url_for("casca.inicio"), code=303)


@bp.route("/t/base/modo-tecnico/sair", methods=["POST"])
def modo_tecnico_sair():
    if not _form_da_casca_ok():
        abort(403)
    session.pop("modo_tecnico", None)
    return redirect(url_for("casca.inicio"), code=303)


@bp.route("/t/menu/busca")
def menu_busca():
    """O que a busca do menu lateral (14/11/2026, `static/menu-busca.js`) procura além dos nomes que já estão na página:
    a pergunta de cada tela e as telas que abrem por dentro de outra que a pessoa abre, pelo endereço da tela no menu.
    Pedido só quando a pessoa vai à busca. Na 1ª versão isso ia no HTML de toda página, e as telas conferem o que não
    mostram (a suíte de 14/11 pegou: o Relatório semanal e os Acessos do cliente fora do menu, a pergunta da Caixa de
    entrada fora da Caixa). O cliente e o Modo cliente não têm a busca. Debaixo de `/t/` porque no servidor o Caddy só
    manda ao Nexus a raiz, `/t/*`, `/entrar`, `/sair`, `/saude`, `/tema`, `/os/*` e `/static/*` (um `/menu/busca` caía
    na plataforma); `menu` não é torre, e a rota passa no portão de setor pelo `setor_telas.LIVRES` (devolve só o que
    a pessoa já vê no menu)."""
    if session.get("via") == "cliente" or setor_telas.em_modo_cliente() or setor_telas.visao_de_tecnico():
        abort(403)
    a = setor_telas.acesso()
    menu = montar_menu(current_app.extensions["nexus_torres"], None, _telas_prontas(current_app),
                       None if a["tudo"] else a["telas"])
    telas = {na_raiz(s["url"]): {"pergunta": s["pergunta"],
                                 "dentro": [{"nome": d["nome"], "url": na_raiz(d["url"]), "pergunta": d["pergunta"],
                                             "pronta": d["pronta"]} for d in s["dentro"]]}
             for t in menu for s in t["telas"]}
    resp = jsonify(telas=telas)
    resp.headers["Cache-Control"] = "private, max-age=300"
    return resp


@bp.route("/t/emergencia")
def emergencia():
    """As fichas da janela Emergência (28/12/2026, `cadastro/emergencia.py`), pedidas no 1º clique. De todo setor: numa
    emergência ninguém para por falta de tela marcada (`setor_telas.LIVRES`). O cliente e o técnico não têm o botão.
    Debaixo de `/t/` pelo mesmo motivo do `/t/menu/busca`."""
    if session.get("via") == "cliente" or setor_telas.em_modo_cliente() or setor_telas.visao_de_tecnico():
        abort(403)
    from ..cadastro import emergencia as E
    d = E.fichas(current_app._get_current_object())
    from ..hseq.decisoes import pode_decidir
    editar = pode_decidir((setor_telas.acesso() or {}).get("setor"), bool(session.get("admin")))      # a Segurança corrige
    resp = jsonify(fichas=d.get("fichas") or [], em=d.get("em") or "", editar=editar)
    resp.headers["Cache-Control"] = "private, no-store"
    return resp if d.get("ok") else (resp, 503)


@bp.route("/t/_janela/entrou")
def janela_entrou():
    """Onde termina o login que a Sala de controle abre numa janela própria (Levi, 19/11/2026: "quando tiver deslogado do
    Fractal, aparecer só um pop-up só um cardzinho no meio para logar, porque ele redireciona para uma aba do OS Creator
    que eu não consigo voltar para a sala de comando"). A Sala mostra um cartão no meio dela e abre o Entrar numa janela
    à parte com `next=/t/_janela/entrou`; feito o login (Fracttal ou Microsoft), a janela cai aqui, avisa quem a abriu
    (`{gc: "nexus-entrou"}`, só se for da MESMA origem) e fecha; a Sala segue com tudo o que estava vendo. Atrás do login
    de sempre; não é tela de torre (`_janela` não é torre), por isso está no `setor_telas.LIVRES`. Debaixo de `/t/` pelo
    mesmo motivo do `/t/menu/busca` (o Caddy só manda ao Nexus a raiz, `/t/*`, `/entrar` e mais poucos)."""
    resp = current_app.make_response(render_template("janela_entrou.html"))
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.route("/saude")
def saude():
    # Público de propósito (monitoramento do servidor). Não diz nada além de "está de pé", o commit e, havendo, o commit
    # que espera a vez de subir (16/11/2026: no horário útil o deploy reinicia no máximo uma vez por hora; quem empurrou
    # e não vê o commit aqui lê em `espera` qual é e a que horas sobe; `versao.espera_do_deploy`).
    espera = versao.espera_do_deploy()
    if espera:
        return jsonify(ok=True, commit=_commit(), espera=espera)
    return jsonify(ok=True, commit=_commit())


def _sino():
    """O sino do topo (03/11/2026, os setores conversando): os avisos das OS da pessoa (04/11/2026), os pedidos mandados às
    torres dela que ainda esperam resposta ou passaram do prazo (Fase 3) e as menções a ela ou ao setor dela que ainda não
    leu (Fase 2). Os insights sem dono saíram dele em 04/11/2026 (Levi: "tira insights sem dono do sino"): eram mais de mil
    e escondiam o resto; ficam na Caixa de entrada. Só lê as cópias (a do motor, a das conversas, a dos pedidos e a dos
    avisos): nenhuma página espera uma fonte por causa dele. Sem nenhuma cópia (logo depois de subir), não sai número, e a
    conta começa por trás."""
    # o cliente (07/11/2026) não vê insights, pedidos nem menções da Grid; o administrador no Modo cliente também não
    if not session.get("logado") or session.get("via") == "cliente" or setor_telas.em_modo_cliente():
        return None
    try:
        from ..comando import conversa as CV
        from ..comando import motor as MO
        from ..comando import pedidos as PD
        g = MO.do_cache()
        l_conv, _l_est, l_ped = CV.copias()
        avisos = _avisos_do_sino()
        perf = _perf_do_sino()
        pts = _pts_do_sino()
        if (not g or not g.dados) and not l_conv and not l_ped and not avisos and not perf and not pts:
            return None
        torres = MO.torres_da_pessoa()
        todos = (g.dados.get("insights") or []) if g and g.dados else []
        titulo = {"insight:" + i["id"]: i["titulo"] for i in todos}     # o nome do insight citado num pedido ou numa menção

        def _titulo(ob):
            tipo, _, oid = ob.partition(":")
            return titulo.get(ob) or (f"OS {oid}" if tipo == "os" else "Uma usina" if tipo == "usina" else f"Insight {oid}")
        # os pedidos para as minhas áreas que ainda esperam resposta ou passaram do prazo (sem o texto: a cópia do sino
        # não decifra), o mais atrasado primeiro
        pedidos = [{"link": "/t/comando/conversa/" + p["objeto"].replace(":", "/", 1), "titulo": _titulo(p["objeto"]),
                    "sit_rotulo": p["sit_rotulo"], "sit_tom": p["sit_tom"], "atrasado": p["situacao"] == "atrasado"}
                   for p in sorted(PD.pedidos(l_ped).values(), key=PD.ordem)
                   if (torres is None or p["torre"] in torres)
                   and (p["status"] == "pendente" or p["situacao"] == "atrasado")]
        # e as menções que ainda não li
        from ..torres.comando import _meu_hmac
        mencoes = []
        for x in CV.para_mim(CV.conversas(l_conv), _meu_hmac(), torres):
            tipo, _, oid = x["objeto"].partition(":")
            mencoes.append({"link": "/t/comando/conversa/" + tipo + "/" + oid, "n": x["n"],
                            "titulo": _titulo(x["objeto"])})
        # desde 21/11/2026 o botão do OS Creator mostra só os `avisos` (com o capacete); as menções, os pedidos e o `perf`
        # vão para o sino das notificações do setor (base.html)
        # os avisos do tempo real da Sala (08/12/2026): um por usina a cada publicação, o que a pessoa ainda não viu
        n_perf = perf["n_usinas"] if perf else 0
        pts = pts or []
        return {"n": len(mencoes) + len(pedidos) + len(avisos) + n_perf + len(pts),
                "criticos": sum(1 for p in pedidos if p["atrasado"]) + sum(1 for p in pts if p["parada"]),
                "mencoes": mencoes[:6], "n_mencoes": len(mencoes), "pedidos": pedidos[:6], "n_pedidos": len(pedidos),
                "avisos": avisos[:8], "n_avisos": len(avisos),
                "perf": (perf or {}).get("usinas", [])[:8], "n_perf": n_perf,
                # o pop-up do canto e o "visto" ao abrir o sino (08/12/2026, `sala-avisos.js`)
                "perf_on": bool(perf), "perf_seq": (perf or {}).get("seq"),
                "pts": pts[:6], "n_pts": len(pts)}
    except Exception:            # noqa: BLE001 — o sino nunca derruba uma página
        current_app.logger.exception("sino dos insights")
        return None


def _pts_do_sino() -> list | None:
    """As PTs esperando o De acordo de quem entrou e pode assiná-las (26/11/2026, Levi: "além de receber o e-mail, ele
    também tem que receber notificação no Nexus"; `campo/pt_sino.py`). Só com a pessoa do login (a senha de
    administrador não diz quem é); da cópia de 90 s, refeita por trás."""
    email = str((session.get("usuario") or {}).get("email") or "").strip()
    if not email:
        return None
    try:
        from ..campo import pt_sino as PS
        return PS.para_o_sino(email, str((session.get("usuario") or {}).get("nome") or ""))
    except Exception:            # noqa: BLE001 — o sino nunca derruba uma página
        current_app.logger.exception("PTs do sino")
        return None


_DEM_ROTULO = {"vencida": "Vencida", "vence_hoje": "Vence hoje", "devolvida": "Devolvida", "nova": "Nova",
               "informacao": "Pediram informação", "respondida": "Respondida"}


def _sino_demandas():
    """O sininho das demandas entre setores (12/11/2026; nexus/comando/demandas.py): para quem recebeu, a nova, o prazo
    apertando (faltam 2 dias, falta 1, vence hoje), a vencida e a devolvida; para o setor de quem recebeu, a vencida (Levi,
    12/11: "quem recebeu + todo o setor"); para quem pediu, a respondida (o ok ou a devolução) e o pedido de informação.
    E, desde 16/11/2026, as contestações sem resposta do setor (`_contestacoes_do_sino`; Levi: "as contestações também
    devem notificar nas notificações lá de cima, a que não é do OS Creator!"). Só das cópias dos livros: nenhuma página
    espera o banco por causa dele. O administrador pela senha (sem pessoa) não tem."""
    if not session.get("logado") or session.get("via") == "cliente" or setor_telas.em_modo_cliente():
        return None
    try:
        from ..torres.comando import _meu_hmac
        meu = _meu_hmac()
        if not meu:
            return None
        itens, com_demandas = [], False
        from ..comando import demandas as D
        if not D.faltam_chaves():
            from ..torres.comando.demandas_tela import _meu_setor
            com_demandas, setor = True, _meu_setor()
            for a in D.avisos_do_sino(meu, (setor or {}).get("id")):
                aba = "para" if a["para_mim"] else ("pedi" if a["pedi"] else "setor")
                rot = _DEM_ROTULO.get(a["tipo"]) or ("Falta 1 dia" if a["dias_restantes"] == 1 else
                                                     f"Faltam {a['dias_restantes']} dias")
                quem = (f"para {a['para_nome']}" if (a["pedi"] or not a["para_mim"]) and a["para_nome"]
                        else f"de {a['de_nome']}" if a["de_nome"] else "")
                itens.append({"link": f"/t/comando/caixa-de-entrada?dem={aba}&d={a['demanda_id']}#demandas", "rotulo": rot,
                              "tom": a["tom"], "titulo": a["titulo_curto"] or "Demanda", "detalhe": quem})
        ct = _contestacoes_do_sino()
        if not com_demandas and ct is None:
            return None
        ct = ct or []
        return {"n": len(itens) + len(ct), "criticos": sum(1 for i in itens if i["tom"] == "critico"),
                "itens": itens[:8], "n_demandas": len(itens), "com_demandas": com_demandas,
                "contestacoes": ct[:6], "n_contestacoes": len(ct)}
    except Exception:            # noqa: BLE001 — o sininho nunca derruba uma página
        current_app.logger.exception("sininho das demandas")
        return None


def _sino_fora() -> dict | None:
    """O aviso do Fora da programação ao setor citado (16/11/2026, `pcm/fora_avisos.py`; Levi: "fora da programação deve
    notificar quem é daquele setor caso o setor seja citado! a notificação fica ao lado da notificação do OS Creator"):
    as tarefas que seguem fora da programação com um motivo que cita o setor da pessoa e que ela ainda não marcou como
    lidas. Só para quem tem setor e só se algum motivo o cita (sem isso, o botão não aparece); só das cópias (a dos
    motivos e a dos avisos). O administrador pela senha (sem pessoa) não tem."""
    if not session.get("logado") or session.get("via") == "cliente" or setor_telas.em_modo_cliente():
        return None
    try:
        from ..comando import avisos as AV
        from ..pcm import fora_avisos as FA
        a = setor_telas.acesso()
        setor = a.get("setor") or {}
        meu = AV._codigo(str((session.get("usuario") or {}).get("email") or "").strip().lower())
        if not setor.get("id") or not meu:
            return None
        itens = FA.para_o_sino(current_app.config, setor["id"], AV.lidos(AV.copia(), meu))
        if itens is None:
            return None
        for i in itens:
            i["detalhe"] = " · ".join(x for x in (
                i["usina"], i["obs"][:140] + ("…" if len(i["obs"]) > 140 else ""),
                ("pelo App" if i["pelo_app"] else "pelo PCM") + (f", {i['quem']}" if i["quem"] else ""),
                f"desde {i['quando_txt']}" if i["quando_txt"] else "") if x)
        return {"n": len(itens), "itens": itens[:8], "ids": [i["id"] for i in itens], "setor": setor.get("nome") or "",
                "pode_abrir": a.get("tudo") or "pcm/fora-da-programacao" in (a.get("telas") or set())}
    except Exception:            # noqa: BLE001 — o aviso nunca derruba uma página
        current_app.logger.exception("aviso do Fora da programação")
        return None


def _sino_admin() -> dict | None:
    """O aviso só do administrador (01/12/2026; Levi, sobre a linha "N tarefas da semana sem usina do cadastro… Base →
    Ligações" que a Minha equipe mostrava: "Isso aí tem que chegar de notificação para mim. Não tem que estar na parte de
    equipe"). O número é o que o recorte da semana do PCM já conta (o mesmo para todo responsável: é a semana inteira),
    guardado pela Minha equipe numa cópia curta a cada abertura na semana que vale e lido aqui sem conta nenhuma
    (`minha_equipe_tela.sem_usina_da_semana`; vale no dia em que foi contado). Sai sozinho quando a contagem zera. Nem o
    cliente nem o administrador no Modo cliente o veem. Desde 15/12/2026 leva também a análise diária da intranet com o
    que aprovar (`cadastro/intranet_diaria.aviso`) e a cópia do cadastro que não foi publicada no banco
    (`cadastro/publicacao.aviso`); cada item diz o ícone e a palavra do botão."""
    if (not session.get("logado") or not session.get("admin") or session.get("via") == "cliente"
            or setor_telas.em_modo_cliente()):
        return None
    itens = []
    try:
        from ..torres.campo import minha_equipe_tela as MET
        c = MET.sem_usina_da_semana()
        if c:
            n = c["n"]
            itens.append({
                "link": "/t/base/ligacoes", "icone": "link-break", "acao": "Abrir Ligações",
                "titulo": f"{n} {'tarefa' if n == 1 else 'tarefas'} da semana sem usina do cadastro",
                "detalhe": " · ".join(x for x in (c["semana"], f"contadas às {c['hora']} na Minha equipe" if c["hora"] else "",
                                                   "ligue em Base → Ligações") if x)})
    except Exception:            # noqa: BLE001 — o aviso nunca derruba uma página
        current_app.logger.exception("aviso do administrador: as tarefas sem usina do cadastro")
    # a análise diária da intranet com o que aprovar, e a cópia do banco que não saiu depois de um Aplicar (15/12/2026,
    # Levi: "todo dia ao entrar no Nexus de manhã, tem que ter rodado essa análise do intranet para eu analisar e ver se
    # aprova ou não. Aí aparece só para mim"): cada um lê um arquivo pequeno da pasta de dados, sem conta nem rede
    try:
        from ..cadastro import intranet_diaria, publicacao
        a = intranet_diaria.aviso(current_app.config)
        if a:
            itens.append({**a, "icone": "arrows-clockwise", "acao": "Ver e aprovar"})
        b = publicacao.aviso(current_app.config)
        if b:
            itens.append({**b, "icone": "database", "acao": "Abrir Ligações"})
    except Exception:            # noqa: BLE001 — o aviso nunca derruba uma página
        current_app.logger.exception("aviso do administrador: a intranet e a cópia do banco")
    return {"n": len(itens), "itens": itens} if itens else None


def _contestacoes_do_sino() -> list | None:
    """As contestações SEM RESPOSTA do setor da pessoa, para a bandeja (16/11/2026, `contratos/aviso.py`, as escolhas do
    Levi: some na 1ª resposta de qualquer um do setor ou quando alguém resolve; o administrador recebe só a do setor dele).
    None = a pessoa não tem a tela Contestações, ou não tem setor de contestação e não é administrador (a bandeja não
    aparece por causa delas); [] = tem, e nada espera. A falha aqui não tira as demandas."""
    try:
        from ..contratos import aviso as AV
        from ..contratos import contestacoes as CT
        a = setor_telas.acesso()
        if not (a["tudo"] or "comando/contestacoes" in a["telas"]):
            return None
        from ..torres.comando.contestacoes_tela import _sem_acento
        from ..torres.comando.demandas_tela import _meu_setor
        nome = _sem_acento((_meu_setor() or {}).get("nome"))
        todos = tuple(s for s, _ in CT.SETORES)
        if nome in todos:
            setores = (nome,)
        elif session.get("admin"):
            setores = todos              # o administrador sem setor de contestação: as três (é quem coordena)
        else:
            return None
        rotulos = dict(CT.SETORES)
        out = []
        for x in AV.sem_resposta(setores):
            dias = x["dias"]
            quando = "" if dias is None else ("chegou hoje" if dias <= 0 else
                                             "chegou ontem" if dias == 1 else f"há {dias} dias sem resposta")
            detalhe = " · ".join(v for v in ((", ".join(x["itens"])), (f"dia {x['dia']}" if x["dia"] else ""), quando,
                                            (rotulos.get(x["setor"], "") if len(setores) > 1 else "")) if v)
            out.append({"link": f"/t/comando/contestacoes?setor={x['setor']}&c={x['id']}#ct-detalhe",
                        "titulo": x["usina"] or "Contestação", "detalhe": detalhe})
        return out
    except Exception:            # noqa: BLE001
        current_app.logger.exception("sininho: as contestações")
        return None


def _perf_do_sino() -> dict | None:
    """Os avisos do TEMPO REAL da Sala de controle (08/12/2026, `performance/sala_avisos.py`): o tracker que parou e a
    string sem corrente que começaram hoje, um aviso por usina a cada publicação do pacote de falhas, que a pessoa ainda não
    viu; abrir o sino marca como visto (`sala-avisos.js`). Substitui o novo por usina de 16/11/2026, que acumulava até a
    pessoa abrir cada usina (Levi, 08/12: "Ficou muita notificação"; eram 84 usinas e 724 ocorrências para uma pessoa).
    Só para quem tem a tela E é do setor Performance (17/12/2026), e só da cópia (a leitura da plataforma corre por trás). O administrador pela senha (sem
    pessoa) não tem. Com zero aviso ainda volta (com `n_usinas` 0): o pop-up do canto precisa saber que a pessoa recebe.
    A falha aqui não tira o resto do sino."""
    try:
        a = setor_telas.acesso()
        if not (a["tudo"] or "performance/sala-de-controle" in a["telas"]):
            return None
        from ..performance import sala_avisos
        if not sala_avisos.recebe(a):            # só o setor Performance (17/12/2026, `sala_avisos.recebe`)
            return None
        d = sala_avisos.do_sino(current_app.config, (session.get("usuario") or {}).get("email"))
        if not d:
            return None
        return {"n_usinas": d["n"], "usinas": d["itens"], "seq": d["seq"]}
    except Exception:            # noqa: BLE001
        current_app.logger.exception("sino: os avisos do tempo real")
        return None


def _avisos_do_sino() -> list:
    """Os avisos não lidos das OS da pessoa (04/11/2026, `comando/avisos.py`): "OS x concluída pelo técnico" e "Sua
    solicitação gerou uma OS". A falha aqui não tira o resto do sino."""
    try:
        from ..comando import avisos as AV
        return AV.para_o_sino(session.get("usuario"))
    except Exception:            # noqa: BLE001
        current_app.logger.exception("sino: os avisos das OS")
        return []


@bp.route("/t/comando/aviso/lida", methods=["POST"])
def avisos_lida():
    """O "Marcar como lida" do sino, de um aviso (`aviso`) ou de todos os que ele mostra (`todos=1`). Formulário sem
    JavaScript, como o tema: grava e volta para a mesma tela. O que não gravou (o banco fora, o login sem e-mail) volta com o
    motivo no log, e o aviso segue no sino.
    Mora em /t/comando/ porque o Caddy do servidor só manda ao Nexus a raiz, /t/* e poucos outros caminhos: nasceu em
    /avisos/lida e no servidor caía na plataforma (tests/test_rotas_no_caminho_do_nexus.py). O portão por setor abre o
    caminho a quem tem uma tela do Comando, e a Caixa de entrada é de todo setor. "aviso" no singular, como insight/acao e
    pedido/acao: uma tela "avisos" no Comando casaria com o caminho e trancaria quem não a tem."""
    from ..comando import avisos as AV
    usuario = session.get("usuario")
    ids = request.form.getlist("aviso")
    if request.form.get("todos") == "1":
        ids = [a["id"] for a in AV.para_o_sino(usuario)]
    elif request.form.get("todos") == "fora":    # o "Marcar todas" do aviso do Fora da programação (16/11/2026)
        ids = list((_sino_fora() or {}).get("ids") or [])
    # o sino da página pede por fetch e espera JSON (Levi, 05/11/2026: "cada vez que clico em marcar como lida a tela
    # atualiza... atrapalha a experiência do usuário"): grava e responde, sem recarregar; o formulário sem JavaScript volta
    quer_json = "application/json" in (request.headers.get("Accept") or "")
    try:
        n = AV.marcar_lidos(usuario, ids)
    except AV.Recusada as ex:
        current_app.logger.warning("sino: os avisos não foram marcados como lidos: %s", ex)
        if quer_json:
            return jsonify({"ok": False, "erro": str(ex)}), 400
    except Exception:            # noqa: BLE001 — banco fora: o aviso segue no sino
        current_app.logger.exception("sino: os avisos não foram marcados como lidos")
        if quer_json:
            return jsonify({"ok": False, "erro": "O banco não respondeu: o aviso segue no sino."}), 503
    else:
        if quer_json:
            return jsonify({"ok": True, "lidos": n})
    return redirect(destino_seguro(request.form.get("voltar")))


def instalar_contexto(app) -> None:
    def _ms_ligado() -> bool:
        from ..auth import microsoft
        try:
            return bool(microsoft.ligado(current_app.config))
        except Exception:        # noqa: BLE001 — sem a configuração da Microsoft, a porta é a do Fracttal
            return False

    @app.context_processor
    def _contexto():
        blueprint = request.blueprint or ""
        torre_atual = blueprint.removeprefix("torre_") if blueprint.startswith("torre_") else None
        # a torre do endereço, quando é de uma torre (16/11/2026): a Usinas mora no código do Comando (o `bp_usinas`) e no
        # menu da Usinas 360°, em /t/campo/usinas; pelo nome do blueprint, o menu não abria a torre certa
        if request.path.startswith("/t/"):
            torre_atual = request.path[3:].split("/", 1)[0] or torre_atual
        a = setor_telas.acesso()
        tecnico = setor_telas.visao_de_tecnico() or bool(a.get("so_tecnico"))
        # a tela que o administrador tem no Início dele (14/12/2026, a Visão gerencial: saiu do menu do Comando): com ela
        # aberta quem acende é o Início, e o Comando não abre sozinho com nenhum item aceso
        inicio_aceso = bool(a["tudo"]) and tela_no_inicio(app.extensions["nexus_torres"], request.path)
        # o Nexus Pocket (27/12/2026) é um item à parte, embaixo do Início: com ele aberto nenhuma área se abre
        if inicio_aceso or request.path == _POCKET:
            torre_atual = None
        menu = montar_menu(app.extensions["nexus_torres"], torre_atual, _telas_prontas(app),
                           None if a["tudo"] else a["telas"],
                           cliente=session.get("via") == "cliente" or setor_telas.em_modo_cliente(), tecnico=tecnico)
        # a 1ª tela da área, para onde leva o clique no símbolo: a mesma nas duas barras (personaliza.agrupar muda a ordem)
        for t in menu:
            t["primeira"] = (t["capa"] or t["telas"][0])["url"]     # a capa (o OS Creator) pode vir sem nenhum item
        barra = personaliza.barra()
        if barra == "icones":
            personaliza.agrupar(menu)
        # o técnico (25/12/2026) não tem os sinos: os avisos dele são o número na Caixa de entrada do menu
        sino, sino_dem = (None, None) if tecnico else (_sino(), _sino_demandas())
        # o número vermelho do menu, a mesma conta do sino (23/12/2026)
        personaliza.contar(menu, sino, sino_dem, _caixa_do_tecnico() if tecnico else 0)
        return {
            "menu": menu,
            # a Personalização da pessoa (23/12/2026, casca/personaliza.py): a barra lateral e o tema, com as letras dele
            # (com "minha" no nome: há telas com uma macro `barra` e uma variável `paleta` delas)
            "minha_barra": barra,
            "minha_paleta": personaliza.paleta(),
            "minhas_fontes": personaliza.fontes(personaliza.paleta()),
            "inicio_aceso": inicio_aceso,
            # o Nexus Pocket no menu do celular: o endereço, para quem tem alguma opção dele
            "pocket": _POCKET if nexus_pocket.areas() else "",
            # o setor da pessoa, no topo (Base → Acessos → Pessoas e setores); o administrador sem setor não mostra nada
            "setor": a["setor"],
            "caminho": request.path,
            # a volta do formulário do tema (sem JavaScript) para a mesma tela, com os filtros
            "caminho_completo": request.full_path.rstrip("?"),
            "tema": tema_do_pedido(),
            # o prefixo em que o Nexus roda ('' na raiz, '/nexus' no servidor): todo href/src/action absoluto dos templates
            # começa por ele, e o JavaScript o recebe em window.NEXUS_RAIZ (_raiz_js.html). Ver nexus/prefixo.py
            "raiz": raiz(),
            # o sino dos insights (03/11/2026), só das cópias: ver `_sino`
            "sino": sino,
            # o sininho das demandas entre setores (12/11/2026), ao lado: ver `_sino_demandas`
            "sino_dem": sino_dem,
            # o aviso do Fora da programação ao setor citado (16/11/2026), ao lado do OS Creator: ver `_sino_fora`
            "sino_fora": None if tecnico else _sino_fora(),
            # o aviso só do administrador (01/12/2026): as tarefas da semana sem usina do cadastro; ver `_sino_admin`
            "sino_adm": None if tecnico else _sino_admin(),
            # o Modo cliente do administrador (07/11/2026): o cliente que ele está vendo, e o código dos formulários
            # (`cliente_modo`, não `modo_cliente`: a Visão do cliente passa o seu próprio `modo_cliente`, que venceria)
            "cliente_modo": session.get("modo_cliente") if setor_telas.em_modo_cliente() else None,
            # o que o cliente vê no menu lateral (08/11/2026, o mockup da Visão do cliente): o cliente e "Comando"
            "vista_cliente": _vista_cliente(menu),
            # o menu do técnico e do Modo técnico (25/12/2026)
            "vista_tecnico": _vista_tecnico(menu),
            "codigo_casca": _codigo_casca() if session.get("admin") or tecnico or setor_telas.visao_de_cliente() else "",
            # o pop-up de login (24/11/2026, static/reentrar.js): a raiz, o e-mail para vir preenchido e se a porta é a
            # Microsoft (aí a senha do Fracttal não entra no Nexus)
            "reentrar": {"raiz": raiz(), "email": str((session.get("usuario") or {}).get("email") or ""),
                         "ms": _ms_ligado()},
        }
