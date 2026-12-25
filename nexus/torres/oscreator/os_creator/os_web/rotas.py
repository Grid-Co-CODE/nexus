# os_creator/os_web/rotas.py
"""As rotas da área /os. Cada tela espelha uma do app; o motor é sempre o `api.py`, dentro da sessão da pessoa."""
from __future__ import annotations
import datetime as dt
import functools
import os
import threading
import time
from urllib.parse import quote, urlencode

from flask import (Blueprint, abort, current_app, jsonify, redirect, render_template, request, send_from_directory, session,
                   url_for)

import api
import ativos_central
import catalogos
import catalogos_planos

from . import ativo_curto, lancador, lista_central, oauth_fracttal, perf_web, sessao, sso
from . import historico_recorte
from . import historico_store as HS
from markupsafe import Markup

_AQUI = os.path.dirname(os.path.abspath(__file__))
_ASSETS = os.path.join(os.path.dirname(_AQUI), "assets")           # os_creator/assets (logo e ícone do app)

bp = Blueprint("os_web", __name__, url_prefix="/os", template_folder="templates",
               static_folder=os.path.join(_AQUI, "static"), static_url_path="/static")

STATUS_COR = {"Em Processo": "#F5A623", "Em Verificação": "#4A9EF5", "Concluída": "#48D07A", "Cancelada": "#F5766B"}


def _api_path() -> bool:
    return request.path.startswith("/os/api/")


def _caminho_atual() -> str:
    """O caminho COM a consulta, para o login devolver a pessoa exatamente onde estava. Com o `request.path`, o
    "Abrir chamado" (/os/chamados/inspecao?pai=13926) voltava do login sem a OS de referência — e todo link com
    filtro (Tickets, Performance com o plano) perdia o filtro do mesmo jeito (27/09)."""
    return request.full_path.rstrip("?")


def _destino_local(n: str) -> str:
    n = (n or "").strip()
    return n if (n.startswith("/os") and not n.startswith("//")) else url_for("os_web.home")


def exige_sessao(f):
    @functools.wraps(f)
    def _w(*a, **k):
        if not session.get("jwt"):
            if _api_path():
                return jsonify({"erro": "Entre no Fracttal para continuar.", "login": True}), 401
            return redirect(url_for("os_web.login") + "?next=" + quote(_caminho_atual(), safe=""))
        return f(*a, **k)
    return _w


@bp.app_errorhandler(api.FracttalError)
def _erro_fracttal(e):
    """Sessão morta → volta ao login com o aviso; outro erro do Fracttal → mensagem, nunca 500."""
    if sessao.morta() or isinstance(e, api.SessionExpired):
        for k in ("jwt", "conta"):
            session.pop(k, None)
        session["aviso"] = "A sessão do Fracttal caiu (outro login na sua conta ou o token venceu). Entre de novo."
        if _api_path():
            return jsonify({"erro": str(e), "login": True}), 401
        return redirect(url_for("os_web.login") + "?next=" + quote(_caminho_atual(), safe=""))
    if _api_path():
        return jsonify({"erro": str(e)}), 502
    return render_template("erro.html", conta=session.get("conta") or {}, aba="", mensagem=str(e)), 200


def _conta() -> dict:
    """Nome + cargo do Fracttal, buscados uma vez por sessão (o app busca no boot)."""
    c = session.get("conta")
    if not c:
        try:
            c = api.get_conta_info()
        except api.FracttalError:
            raise
        except Exception:                               # noqa: BLE001 — sem perfil a tela ainda abre
            c = {"nome": sessao.email_do_jwt(session.get("jwt") or "") or "Usuário", "perfil": ""}
        session["conta"] = c
    return c


# ── porta ─────────────────────────────────────────────────────────────────────
def _na_janela_da_sala(prox: str) -> bool:
    """O `next` do login é a criação aberta pela janela da Sala de controle (`janela=1` e `origem=sala-de-controle...`)?
    Só muda o DESENHO do login (fica na janela, 19/11/2026); quem entra e para onde volta seguem iguais."""
    from urllib.parse import parse_qs, urlsplit
    try:
        q = parse_qs(urlsplit(prox or "").query)
    except ValueError:
        return False
    return (q.get("janela") or [""])[0] == "1" and str((q.get("origem") or [""])[0]).startswith("sala-de-controle")


def _tela_login(erro=None, email="", prox="", aviso=None, sso_aberto=False, status=200):
    # `sso_aberto` sobrevive porque as rotas do OAuth ainda o passam ao devolver erro; a tela
    # simplesmente nao o usa mais desde que o login virou so e-mail e senha (Levi, 21/09).
    return render_template("login.html", erro=erro, email=email, next=prox, aviso=aviso,
                           em_janela=_na_janela_da_sala(prox)), status


def _abrir_sessao(jwt: str, email: str, prox: str, conta: dict | None = None):
    """Sessão aberta (por senha, SSO ou OAuth): o JWT vai para o cookie e o perfil é lido uma vez, como no boot do app."""
    session.clear()
    session["jwt"] = jwt
    session.permanent = True
    try:
        session["conta"] = conta or api.get_conta_info()
        if email and not session["conta"].get("email"):
            session["conta"]["email"] = email
    except Exception:                                   # noqa: BLE001 — perfil é enfeite; a porta não trava por ele
        session["conta"] = {"nome": email or sessao.email_do_jwt(jwt) or "Usuário", "email": email, "perfil": ""}
    if _pede_json():
        return jsonify({"ok": True})
    return redirect(_destino_local(prox))


def _pede_json() -> bool:
    """O pop-up de login do Nexus (static/reentrar.js, 24/11/2026) entra por aqui quando só a sessão do Fracttal do OS
    Creator caiu (quem entrou no Nexus pela senha de administrador ou pela Microsoft) e pede a resposta em JSON."""
    return "application/json" in (request.headers.get("Accept") or "")


@bp.route("/api/sessao")
def api_sessao():
    """{"ok": true} quando a sessão do Fracttal deste navegador vale: o "Já entrei em outra aba" do pop-up de login confere
    por aqui antes de fechar. Sem a sessão, {"ok": false} (e não o 401 do portão: quem pergunta é o próprio pop-up)."""
    if not session.get("jwt"):
        return jsonify({"ok": False})
    try:
        return jsonify({"ok": bool(api.is_logged_in())})
    except Exception:                                    # noqa: BLE001 — Fracttal fora: o pop-up segue aberto
        return jsonify({"ok": False})


@bp.route("/login", methods=["GET", "POST"])
def login():
    aviso = session.pop("aviso", None)
    prox = request.values.get("next") or ""
    if request.method == "POST":
        colado = request.form.get("token") or ""
        if colado.strip():                              # Entrar com Microsoft / SSO: a sessão copiada pelo favorito
            jwt = sso.extrair_jwt(colado)
            if not jwt:
                return _tela_login(erro=sso.ERRO_SEM_TOKEN, prox=prox, sso_aberto=True, status=401)
            api._save_jwt(jwt)                          # entra no contexto da requisição (sessao)
            if not api.is_logged_in():                  # exp + 1 RPC barato: a sessão pode estar morta server-side
                sessao.descartar()
                return _tela_login(erro=sso.ERRO_SESSAO_MORTA, prox=prox, sso_aberto=True, status=401)
            return _abrir_sessao(jwt, sessao.email_do_jwt(jwt), prox)
        email = (request.form.get("email") or "").strip()
        senha = request.form.get("senha") or ""
        try:
            api.fracttal_login(email, senha)              # grava o JWT na sessão da requisição (sessao._save_jwt)
        except api.FracttalError as e:
            if _pede_json():
                return jsonify({"ok": False, "erro": str(e)}), 401
            return _tela_login(erro=str(e), email=email, prox=prox, status=401)
        jwt = sessao.jwt_atual()
        if not jwt:
            if _pede_json():
                return jsonify({"ok": False, "erro": "Login sem token de sessão. Tente de novo."}), 401
            return _tela_login(erro="Login sem token de sessão. Tente de novo.", email=email, prox=prox, status=401)
        return _abrir_sessao(jwt, email, prox)
    # A tela abre no FORMULARIO. Ate 21/09 ela redirecionava sozinha para a tela do Fracttal
    # (Levi, 13/09) e o formulario so aparecia com ?manual=1 — agora e o contrario: o caminho
    # unico e e-mail e senha, e o OAuth ficou sem porta de entrada.
    return _tela_login(prox=prox, aviso=aviso)


@bp.route("/login/fracttal")
def login_fracttal():
    """Entrar pela tela do Fracttal (OAuth authorization_code). A página manda o callback público (o serviço, atrás do
    proxy, não sabe o host que o navegador vê); só a nossa casa é aceita."""
    volta = (request.args.get("volta") or "").strip()
    if not oauth_fracttal.callback_valido(volta):
        return render_template("erro.html", conta={}, aba="", mensagem="Callback do OAuth fora da plataforma: recusado."), 400
    if not (api.CLIENT_ID and api.CLIENT_SECRET):
        return render_template("erro.html", conta={}, aba="", mensagem="Sem FRACTTAL_CLIENT_ID/FRACTTAL_CLIENT_SECRET no .env do os_creator."), 503
    # o callback que o Fracttal vê é o FIXO (relay) quando configurado — o consumidor deles só aceita um endereço e o túnel muda;
    # o state leva a volta real desta sessão para o relay devolver o navegador aqui
    state = oauth_fracttal.novo_state(volta)
    redirect_uri = oauth_fracttal.volta_fixa() or volta
    session["oauth_state"], session["oauth_volta"], session["oauth_redirect"] = state, volta, redirect_uri
    session["oauth_next"] = request.args.get("next") or ""
    return redirect(oauth_fracttal.url_autorizacao(api.CLIENT_ID, redirect_uri, state))


@bp.route("/login/fracttal/volta")
def login_fracttal_volta():
    """O Fracttal devolveu: confere o state, troca o code pelo token e diagnostica ao vivo o que ele pode fazer."""
    if request.args.get("error"):
        motivo = request.args.get("error_description") or request.args.get("error")
        return _tela_login(erro=f"O Fracttal não autorizou: {motivo}", sso_aberto=True, status=401)
    state, esperado = request.args.get("state") or "", session.get("oauth_state") or ""
    if not state or state != esperado:
        return render_template("erro.html", conta={}, aba="", mensagem="O state do OAuth não confere com o desta sessão. Comece de novo em /os/login."), 401
    volta, prox = session.get("oauth_volta") or "", session.get("oauth_next") or ""
    redirect_uri = session.get("oauth_redirect") or volta           # a troca repete o redirect_uri do authorize (RFC 6749 §4.1.3)
    for k in ("oauth_state", "oauth_volta", "oauth_redirect", "oauth_next"):
        session.pop(k, None)
    try:
        t = oauth_fracttal.trocar_codigo(request.args.get("code") or "", redirect_uri)
    except api.FracttalError as e:
        return _tela_login(erro=str(e), sso_aberto=True, status=502)
    token = str(t.get("access_token") or "")
    d = oauth_fracttal.diagnosticar(token)
    if not d.get("rpc_ok"):
        sessao.descartar()
        return render_template("oauth_diag.html", conta={}, aba="", d=d, expira=t.get("expires_in")), 200
    email = d.get("email") or sessao.email_do_jwt(token)
    conta = {"nome": d.get("nome") or email or "Usuário", "email": email, "perfil": d.get("perfil") or ""}
    return _abrir_sessao(token, email, prox, conta=conta)


@bp.route("/os/<int:wid>/anexos")
@exige_sessao
def os_anexos_contagem(wid):
    """Contagem dos anexos da OS para os dois cards do detalhe (verde = das subtarefas, azul = da OS), como a janela do app:
    o anexo que ja e de uma subtarefa nao conta de novo na OS (`_os_uniq` do steps/os_detalhe.py). Vem depois do detalhe,
    por fetch, porque sao duas chamadas RPC a mais e o card tem de abrir na hora; falha aqui vira '—', nunca erro.

    Para CONTAR não precisa da URL pré-assinada de cada arquivo (Levi, 08/10/2026: "a tela que abre quando clica na OS
    está demorando"): era um s3_object_get por foto, na cota da empresa, só para mostrar um número. A chave da conta é
    o caminho do arquivo, que vem sem a URL, então o número é o mesmo. As duas listas vão ao mesmo tempo."""
    from flask import jsonify
    def chave(a):
        return str(a.get("value") or a.get("url") or a.get("nome") or "").lower()
    def contar(ler):
        with api.enxuta("url"):
            return ler(wid) or []
    try:
        with api._ExecutorComContexto(max_workers=2) as ex:
            f_subs, f_oss = ex.submit(contar, api.get_os_subtarefa_anexos), ex.submit(contar, api.get_os_anexos)
            subs, oss = f_subs.result(), f_oss.result()
    except api.FracttalError as e:
        if sessao.morta() or isinstance(e, api.SessionExpired):
            raise
        return jsonify({"sub": None, "os": None, "erro": str(e)[:160]})
    vistos = {chave(a) for a in subs if chave(a)}
    # e quantos de cada tarefa (Levi, 04/11/2026: "quero que dê para ver o anexo especificamente daquela tarefa"): a OS de
    # vários ativos mostra no ativo quantos anexos a tarefa dele tem
    por_tarefa = {}
    for a in subs:
        if a.get("id_tarefa") is not None:
            por_tarefa[str(a["id_tarefa"])] = por_tarefa.get(str(a["id_tarefa"]), 0) + 1
    # e os arquivos da aba Anexos de cada tarefa (06/11/2026: o "Anexar" da tarefa na página da OS da Engenharia grava lá,
    # não numa subtarefa), à parte: o `por_tarefa` é o que o botão dos anexos da tarefa no card mostra (as fotos dela)
    arquivos_por_tarefa = {}
    for a in oss:
        if a.get("id_tarefa") is not None and chave(a) not in vistos:
            arquivos_por_tarefa[str(a["id_tarefa"])] = arquivos_por_tarefa.get(str(a["id_tarefa"]), 0) + 1
    return jsonify({"sub": len(subs), "os": sum(1 for a in oss if chave(a) not in vistos), "por_tarefa": por_tarefa,
                    "arquivos_por_tarefa": arquivos_por_tarefa})


@bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("os_web.login"))


@bp.route("/assets/<nome>")
def assets(nome):
    if not nome.lower().endswith((".png", ".ico")):
        abort(404)
    return send_from_directory(_ASSETS, nome, max_age=86400)


# ── a tela inicial: consultar, os setores e as solicitações (Levi, 27/09/2026) ────────────────────────────
_BRT = dt.timezone(dt.timedelta(hours=-3))


def _rota_existe(rota: str) -> bool:
    """A tela já nasceu na web? É o que acende a porta que esperava por ela (`lancador.portas_vivas`)."""
    return any(r.rule == rota for r in current_app.url_map.iter_rules())


def _info_catalogo() -> dict:
    """De quando é o catálogo local e quantos ativos ele tem pela MESMA régua da tela de Ativos (só ativo com código):
    o catálogo tem registro sem código, e a tela inicial dizia 21.639 enquanto a de Ativos dizia 21.635 (27/09). O catálogo
    vencido segue contado, com a marca de desatualizado (`assets_cache_info`)."""
    info = dict(api.assets_cache_info())
    cat = ativos_central.atual()
    if cat is not None:
        info["n"] = cat.n_com_codigo            # os registros com código, repetidos inclusive: a conta da tela de Ativos
    return info


def _pilulas_ativos(agora) -> list:
    """'21.635 ativos' e de quando é o catálogo — do arquivo local, com memória de 5 min: ler os 21 mil ativos do disco a
    cada abertura da tela inicial custaria mais do que a própria tela."""
    info = _memo(("ativos_info",), 300, _info_catalogo)
    n = int(info.get("n") or 0)
    if not n:
        return []
    out = [f"{n:,} ativos".replace(",", ".")]
    ts = float(info.get("ts") or 0)
    if ts:
        quando = dt.datetime.fromtimestamp(ts, _BRT)
        dia = "hoje" if quando.date() == agora.date() else quando.strftime("%d/%m")
        out.append("catálogo de %s, %s%s" % (dia, quando.strftime("%H:%M"), " · desatualizado" if info.get("expirado") else ""))
    return out


# O selo "N atribuídas a você" do card Performance pede o Fracttal (até 45 s com ele lento). Até 14/10/2026 a tela inicial
# esperava por ele antes de sair, e era o "quando clico no OS Creator, fica carregando por um bom tempo" do Levi: com o
# Fracttal lento, cada pessoa que abria o OS Creator prendia uma thread do Nexus até ele responder, e com algumas juntas o
# Nexus inteiro ficava lento (o /saude chegou a 17 s). Agora a tela sai na hora com o selo da memória (2 min, por pessoa)
# e, sem ele, o navegador pede depois em /api/selo.
SELO_TTL_S = 120


def _chave_selo():
    return ("selo", sessao.email_do_jwt(session.get("jwt") or "") or (session.get("conta") or {}).get("nome") or "")


def _selo_guardado() -> str:
    """O selo da memória, se ainda vale; nunca vai ao Fracttal."""
    with _MEMO_LOCK:
        v = _MEMO.get(_chave_selo())
    return lancador.texto_selo(v[1]) if v and time.monotonic() - v[0] < SELO_TTL_S else ""


@bp.route("/api/selo")
@exige_sessao
def api_selo():
    """O selo do card Performance, pedido pelo navegador depois que a tela inicial abriu (memória de 2 min por pessoa)."""
    try:
        n = _memo(_chave_selo(), SELO_TTL_S, api.contar_minhas_analises)
    except api.FracttalError:
        if sessao.morta():                              # a sessão morreu no Fracttal: o tratador leva ao login
            raise
        return jsonify({"selo": ""})
    except Exception:                                   # noqa: BLE001 — o selo é informativo, nunca derruba a tela
        return jsonify({"selo": ""})
    return jsonify({"selo": lancador.texto_selo(n)})


@bp.route("/")
@exige_sessao
def home():
    conta = _conta()
    selo = _selo_guardado()                             # sem ele, o navegador pede em /api/selo (acima)
    agora = dt.datetime.now(_BRT)
    try:
        pilulas = _pilulas_ativos(agora)
    except Exception:                                   # noqa: BLE001 — informativo, como o selo
        pilulas = []
    nome = ((conta or {}).get("nome") or "").split()
    ola = lancador.saudacao(agora.hour) + (", " + nome[0] if nome else "")
    setores = [dict(s, portas=lancador.portas_vivas(s.get("portas"), _rota_existe))
               for s in lancador.portas_vivas(lancador.SETORES, _rota_existe)]
    # casca=True: a tela inicial é a CASCA das abas abertas (28/09) — o Início mora nela, as outras telas em abas
    return render_template("home.html", conta=conta, aba="criar", selo=selo, ola=ola, consulta=lancador.CONSULTA,
                           pilulas_ativos=pilulas, setores=setores, tradicional=lancador.TRADICIONAL,
                           solicitacoes=lancador.SOLICITACOES, casca=True)


@bp.route("/buscar")
@exige_sessao
def buscar():
    """A busca da tela inicial: um NÚMERO abre a OS (o mesmo "Buscar OS" do Histórico); TEXTO procura no catálogo de
    ativos, com o campo da tela de Ativos já preenchido."""
    q = " ".join((request.args.get("q") or "").split())
    if not q:
        return redirect(url_for("os_web.home"))
    num = q.lstrip("#").strip()
    if num.isdigit():
        return redirect(url_for("os_web.os_detalhe_por_folio", folio=int(num)))
    return redirect("/os/ativos?" + urlencode({"busca": q}))


def render_setor(chave: str):
    """A página de um setor: as partes dele, cada uma uma porta (o molde nasceu no Chamados, 27/09)."""
    s = lancador.PORTAS_SETOR.get(chave)
    if not s:
        abort(404)
    return render_template("setor.html", conta=_conta(), aba="criar", chave=chave, s=s,
                           portas=lancador.portas_vivas(s["portas"], _rota_existe))


@bp.route("/setor/<chave>")
@exige_sessao
def setor(chave):
    if chave == "chamados":                             # o de Chamados já morava em /os/chamados
        return redirect(url_for("os_web_chamados.chamados"))
    return render_setor(chave)


@bp.route("/em-breve/<chave>")
@exige_sessao
def em_breve(chave):
    info = lancador.NO_APP.get(chave)
    if not info:
        abort(404)
    aba = "solic" if chave == "solic" else "criar"
    return render_template("em_breve.html", conta=_conta(), aba=aba, titulo=info[0], faz=info[1])


# ── Performance ───────────────────────────────────────────────────────────────
@bp.route("/performance")
@exige_sessao
def performance():
    return render_template("performance.html", conta=_conta(), aba="criar", planos=perf_web.PLANOS)


@bp.route("/performance/criar")
@exige_sessao
def performance_criar():
    frase = request.args.get("frase") or ""
    plano = perf_web.plano_por_frase(frase)
    if not plano:
        abort(404)
    assets = api.load_assets_cached()
    clientes = sorted(perf_web.clientes_reais(assets))
    usinas = perf_web.usinas_para(assets, None)
    return render_template("perf_criar.html", conta=_conta(), aba="criar", plano=plano, clientes=clientes, usinas=usinas,
                           tem_modos=perf_web.tem_modos(frase), modos=perf_web.MODOS, coluna_qtd=perf_web.coluna_qtd(frase),
                           aba_ticket=perf_web.aba_ticket(frase), eh_tracker=perf_web.eh_tracker(frase),
                           sugestao=perf_web.sugestao_do_link(request.args),
                           agora=dt.datetime.now(perf_web.BRT).strftime("%Y-%m-%dT%H:%M"),
                           programada=(dt.datetime.now(perf_web.BRT) + dt.timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M"))


@bp.route("/api/performance/qtd")
@exige_sessao
def api_qtd_ticket():
    """Quantas ocorrências a observação daquele ativo vale, pela regra do app.

    A tela pergunta em vez de contar: a regra ("PV"/"STR"/"String", cada uma uma vez) foi medida
    no corpus e vive em `tickets_nasce.contar_strings`. Portá-la para o JavaScript criaria uma
    segunda verdade, e a primeira divergência apareceria numa planilha de produção."""
    return jsonify(perf_web.qtd_sugerida(request.args.get("frase") or "",
                                         request.args.get("texto") or ""))


@bp.route("/api/performance/usinas")
@exige_sessao
def api_usinas():
    cliente = (request.args.get("cliente") or "").strip() or None
    return jsonify({"usinas": perf_web.usinas_para(api.load_assets_cached(), cliente), "cliente": cliente})


@bp.route("/api/performance/alvos")
@exige_sessao
def api_alvos():
    usina, frase = (request.args.get("usina") or "").strip(), request.args.get("frase") or ""
    assets = api.load_assets_cached()
    ativos_usi = perf_web.ativos_da_usina(assets, usina, frase)
    if not ativos_usi:
        return jsonify({"ativos": [], "base": "", "is_tracker": perf_web.eh_tracker(frase), "cliente": perf_web.cliente_da_usina(assets, usina),
                        "erro": "Sem inversores/trackers/estação nesta usina."})
    res = api.get_performance_alvos(ativos_usi, frase) or {}
    base = res.get("base") or (perf_web.plano_por_frase(frase) or {}).get("titulo") or ""
    ativos = []
    for al in res.get("ativos") or []:
        a = al.get("asset") or {}
        ativos.append({"id": a.get("id"), "label": api._asset_short_name(a), "code": a.get("code"), "tipo": a.get("tipo"),
                       "plano_id_task": al.get("plano_id_task"), "plano_id_item": al.get("plano_id_item"),
                       "linkar": bool(al.get("linkar", True)), "titulo": api.perf_os_nome(a, base)})
    out = {"ativos": ativos, "base": base, "is_tracker": bool(res.get("is_tracker", perf_web.eh_tracker(frase))),
           "cliente": perf_web.cliente_da_usina(assets, usina)}
    if res.get("erro"):
        out["erro"] = res["erro"]
    return jsonify(out)


@bp.route("/api/performance/alvo/<int:aid>")
@exige_sessao
def api_alvo(aid):
    """O ativo inteiro (o app guarda o dict do catálogo e o manda na criação); a tela pede na hora de criar."""
    a = next((x for x in api.load_assets_cached() if x.get("id") == aid), None)
    if not a:
        abort(404)
    return jsonify(a)


@bp.route("/api/performance/plano")
@exige_sessao
def api_plano():
    # o tipo de tarefa que a OS vai levar (a Inspeção Geral do Inversor sai Corretiva, 29/10/2026), e não o do plano. O plano
    # vem do catálogo dos planos (`catalogos_planos`, 31/10/2026, etapa 4 do canto central): a 2ª escolha da mesma usina não
    # pede nada
    plan = api.com_tipo_da_tarefa(catalogos_planos.detalhe_do_plano(request.args.get("id_task"), request.args.get("id_item")))
    # e o tipo do padrão do Nexus da atividade, quando salvo (05/11/2026): o resumo diz o que a OS vai levar
    plano = perf_web.plano_por_frase(request.args.get("frase") or "")
    if plano:
        plan = api.com_tipo_padrao(plan, _padrao_da_atividade(plano["frase"]).get("tipo_tarefa"))
    return jsonify({"resumo": perf_web.resumo_plano(plan)})


# As subtarefas de cada plano da Performance (o "N subtarefas" dos cards) são as mesmas para todo mundo e mudam quando o
# PCM mexe num plano: ficam 6 h na memória. Até 14/10/2026 cada abertura da tela pedia ao Fracttal os planos e as
# subtarefas de novo, e com o Fracttal lento o pedido prendia uma thread por minutos (o "GET /os/api/performance/
# contagens, 2 min 50 s" dos pedidos presos de 13/10). Erro não fica guardado.
CONTAGENS_TTL_S = 6 * 3600


@bp.route("/api/performance/contagens")
@exige_sessao
def api_contagens():
    try:
        d = _memo(("perf_contagens",), CONTAGENS_TTL_S,
                  lambda: perf_web.contar_subtarefas(api.load_assets_cached()))
    except Exception as e:                              # noqa: BLE001 — a contagem é enfeite do card
        return jsonify({"contagens": {}, "erro": str(e)})
    # a atividade com padrão salvo no Nexus (05/11/2026) conta as subtarefas dele, que são as que a OS leva
    d = dict(d)
    for p in perf_web.PLANOS:
        lista = _padrao_da_atividade(p["frase"]).get("lista")
        if lista:
            d[p["frase"]] = [x.get("desc") for x in lista]
    return jsonify({"contagens": d})


def _padrao_da_atividade(frase: str) -> dict:
    """O padrão do Nexus da atividade (`perf_web.SUBTAREFAS_PADRAO.atual`): {"lista" (None = a do plano), "tipo_tarefa" ("" =
    o do plano), "evento", "quando", "por", "erro"}. Sem o gancho (o OS Creator sozinho), o do plano, sem erro; o gancho que
    falha vira `erro`."""
    vazio = {"lista": None, "tipo_tarefa": "", "evento": "", "quando": "", "por": "", "erro": ""}
    gancho = perf_web.SUBTAREFAS_PADRAO
    if gancho is None:
        return vazio
    try:
        return dict(vazio, **gancho.atual(frase))
    except Exception as e:                              # noqa: BLE001 — quem pediu decide o que dizer
        return dict(vazio, erro="%s: %s" % (type(e).__name__, str(e)[:160]))


def _subtarefas_da_atividade(frase: str) -> dict:
    """O que o bloco "Tipo e subtarefas da atividade" mostra: a lista e o tipo de tarefa em vigor (o padrão do Nexus ou o do
    plano), de onde vêm, quem salvou e quando, os do plano (para o "Voltar ao do Fracttal") e as opções do editor."""
    padrao = _padrao_da_atividade(frase)
    erro = ""
    try:
        do_plano = _memo(("perf_padrao_plano", frase), CONTAGENS_TTL_S,
                         lambda: perf_web.padrao_do_fracttal(frase, api.load_assets_cached()))
    except Exception as e:                              # noqa: BLE001 — sem o plano, mostra o padrão (se houver) e diz
        do_plano, erro = {"lista": [], "tipo_tarefa": ""}, "Não consegui ler o plano no Fracttal (%s)." % str(e)[:120]
    if padrao.get("erro"):
        erro = ("Não consegui ler o padrão salvo no Nexus agora (%s): a OS sai com as subtarefas do plano do Fracttal."
                % padrao["erro"][:120])
    nexus = bool(padrao.get("lista"))
    return {"frase": frase, "lista": padrao.get("lista") or do_plano["lista"], "origem": "nexus" if nexus else "fracttal",
            "tipo_tarefa": (padrao.get("tipo_tarefa") if nexus else "") or do_plano["tipo_tarefa"],
            "quando": padrao.get("quando") or "", "por": padrao.get("por") or "", "evento": padrao.get("evento") or "",
            "do_plano": do_plano["lista"], "tipo_do_plano": do_plano["tipo_tarefa"], "tipos": perf_web.TIPOS_SUB,
            "tipos_tarefa": perf_web.TIPOS_TAREFA, "pode_salvar": perf_web.SUBTAREFAS_PADRAO is not None,
            "max": perf_web.MAX_SUBTAREFAS, "max_texto": perf_web.MAX_TEXTO, "erro": erro}


@bp.route("/api/performance/subtarefas")
@exige_sessao
def api_perf_subtarefas():
    plano = perf_web.plano_por_frase(request.args.get("frase") or "")
    if not plano:
        return jsonify({"erro": "Atividade desconhecida."}), 400
    return jsonify(_subtarefas_da_atividade(plano["frase"]))


@bp.route("/api/performance/subtarefas", methods=["POST"])
@exige_sessao
def api_perf_subtarefas_salvar():
    """Salvar padrão (`lista`) ou Voltar ao do Fracttal (`voltar`): vale para toda OS nova da atividade, para todo mundo
    (Levi, 05/11/2026: quem muda é "Qualquer um"). Quem salvou e quando ficam no livro do Nexus."""
    corpo = request.get_json(silent=True) or {}
    plano = perf_web.plano_por_frase(corpo.get("frase") or "")
    if not plano:
        return jsonify({"erro": "Atividade desconhecida."}), 400
    gancho = perf_web.SUBTAREFAS_PADRAO
    if gancho is None:
        return jsonify({"erro": "Este OS Creator não está ligado ao banco do Nexus: o padrão não pode ser salvo."}), 503
    conta = session.get("conta") or {}
    try:
        if corpo.get("voltar"):
            gancho.voltar(plano["frase"], conta)
        else:
            lista, erro = perf_web.validar_lista(corpo.get("lista"))
            tipo, erro_tipo = perf_web.validar_tipo(corpo.get("tipo_tarefa"))
            if erro or erro_tipo:
                return jsonify({"erro": erro or erro_tipo}), 400
            gancho.salvar(plano["frase"], lista, conta, tipo)
    except gancho.Recusada as e:
        return jsonify({"erro": str(e)}), 400
    except Exception as e:                              # noqa: BLE001 — o banco fora: nada foi salvo, e a tela diz
        current_app.logger.exception("subtarefas padrão: não gravou")
        return jsonify({"erro": "Não consegui gravar no banco do Nexus (%s). Nada foi salvo." % type(e).__name__}), 502
    return jsonify(_subtarefas_da_atividade(plano["frase"]))


@bp.route("/api/responsaveis")
@exige_sessao
def api_responsaveis():
    pessoas = sorted(responsaveis_fracttal(), key=lambda x: (x.get("name") or "").lower())
    return jsonify({"pessoas": pessoas})


@bp.route("/api/performance/criar", methods=["POST"])
@exige_sessao
def api_performance_criar():
    corpo = request.get_json(silent=True) or {}
    itens, kwargs, erro = perf_web.montar_itens(corpo)
    if erro:
        return jsonify({"erro": erro}), 400
    # a tela manda o ativo enxuto (id, code, label); o `create_performance_os` quer o registro INTEIRO do catálogo
    # (description, tipo_code, id_group_task…) — é dele que sai o título e a estrutura da OS. Completa pelo id.
    catalogo = {x.get("id"): x for x in api.load_assets_cached()}
    for it in itens:
        cheio = catalogo.get(it["asset"].get("id"))
        if cheio:
            it["asset"] = cheio
    # as subtarefas padrão da atividade (05/11/2026): o salvo no Nexus vai no lugar das do plano; sem conseguir ler o
    # padrão, a OS sai com as do plano e a tela diz
    plano = perf_web.plano_por_frase(corpo.get("frase") or "")
    padrao = _padrao_da_atividade(plano["frase"]) if plano else {}
    kwargs["subtarefas_padrao"] = padrao.get("lista")
    kwargs["tipo_tarefa_padrao"] = (padrao.get("tipo_tarefa") or None) if padrao.get("lista") else None
    aviso_padrao = ("Não consegui ler as subtarefas padrão do Nexus agora: a OS saiu com as subtarefas e o tipo do plano "
                    "do Fracttal." if padrao.get("erro") else "")
    if perf_web.quer_agrupar(corpo):
        # "Agrupar em UMA OS com várias tarefas" (Levi, 13/10/2026, como no app: `PerfCriar._criar`): o mesmo `itens`,
        # com a OS pai e o título únicos, e a observação da OS inteira
        res = api.create_performance_os_agrupada(itens, note_os=perf_web.obs_da_os(corpo), **kwargs)
        lista_central.criadas(res)                      # a OS criada entra na lista central na hora (31/10/2026)
        # `comentario` (03/11/2026): o nº, o ativo e a observação de cada OS que saiu, para a página gravar o comentário
        # automático na Plataforma de Performance (perf.js, `comentarNaPlataforma`)
        msg = perf_web.mensagem_agrupada(res, corpo.get("frase") or "", bool(corpo.get("gerar_ticket", True)))
        return jsonify(dict(perf_web.com_aviso(msg, aviso_padrao),
                            comentario=perf_web.criadas_para_comentario(itens, res, corpo, True)))
    res = api.create_performance_os(itens, **kwargs)
    lista_central.criadas(res)
    # a frase e a caixa vao junto: e delas que sai o "N tickets criados na aba X" (e o "sem ticket")
    msg = perf_web.mensagem_resultado(res, corpo.get("frase") or "", bool(corpo.get("gerar_ticket", True)))
    return jsonify(dict(perf_web.com_aviso(msg, aviso_padrao),
                        comentario=perf_web.criadas_para_comentario(itens, res, corpo, False)))


# ── Históricos de OS ──────────────────────────────────────────────────────────
# As três visões (Histórico Geral / Atribuídas a mim / Visão COS) são TRÊS BUSCAS diferentes no Fracttal — criadas por
# mim, atribuídas a mim, a equipe inteira —, não três filtros da mesma lista: a da equipe passa de 2.000 OS em 30 dias,
# então filtrar as outras duas a partir dela perderia OS. O que dá para fazer, e faz (Levi, 27/09: "está demorando demais,
# por que não funciona como um filtro?"), é não repetir a busca: cada visão fica guardada alguns minutos por pessoa, e
# voltar a ela é instantâneo. O botão de atualizar (e a atualização de 10 em 10 min) passam por cima da memória.
TTL_HISTORICO = 180          # s — a lista de uma visão; o botão ↻ busca de novo na hora
TTL_APOIO = 600              # s — o "Criado por" de cada pessoa (as contas e o "eu"), que quase não muda
_MEMO: dict = {}
_MEMO_LOCK = threading.Lock()
# o 1º elemento das chaves que o teto da memória tira POR ÚLTIMO (quem guarda por muito tempo se registra aqui). Caso: o
# quadro do Acompanhamento de chamados vale 30 min (20/10/2026) e, sendo o guardado há mais tempo, seria o 1º a sair
# quando os anexos dos cards do Histórico enchem a memória: a volta ao quadro releria o Fracttal na frente de quem voltou
MEMO_FICA: set = set()


# Uma leitura por chave (03/11/2026). O Raio-X do Nexus mostrou 828 pedidos ao Fracttal num minuto às 10h, contra a cota
# de 200 da empresa toda: o servidor reinicia a cada push na `main`, a memória volta vazia, e quem abria o Acompanhamento
# de chamados antes de a 1ª leitura terminar (até ~90 s) fazia a leitura inteira dele. Agora quem chega com a leitura da
# MESMA chave em curso espera por ela e leva o mesmo resultado, o que levaria da memória um instante depois. A leitura que
# falha, ou que o `guardar` não guarda, não serve a quem esperou: ele lê com a sessão dele, como antes. Uma leitura que
# pedisse a própria chave já seria uma recursão sem fim antes disto, então ninguém espera por si mesmo; o prazo é só a rede.
ESPERA_DA_LEITURA_S = 180.0
_EM_CURSO: dict = {}                                     # chave -> _Leitura em curso (sob a _MEMO_LOCK)


class _Leitura:
    """A leitura de uma chave em curso: quem espera por ela e o que ela deu (`serve`: terminou e foi guardada)."""
    __slots__ = ("pronta", "serve", "valor", "esperando")

    def __init__(self):
        self.pronta, self.serve, self.valor, self.esperando = threading.Event(), False, None, 0


def _ler_e_guardar(chave, fn, guardar, agora) -> tuple:
    """(resultado, se foi guardado)."""
    r = fn()
    if guardar is not None and not guardar(r):
        return r, False
    with _MEMO_LOCK:
        _MEMO[chave] = (agora, r)
        if len(_MEMO) > 300:                              # memória com teto: sai o que foi guardado há mais tempo
            def fica(k):                                  # (e o do MEMO_FICA por último)
                return isinstance(k, tuple) and bool(k) and k[0] in MEMO_FICA
            for k in sorted(_MEMO, key=lambda k: (fica(k), _MEMO[k][0]))[:len(_MEMO) - 300]:
                _MEMO.pop(k, None)
    return r, True


def _memo(chave, ttl: float, fn, forcar: bool = False, guardar=None):
    """O resultado de `fn()` guardado por `ttl` segundos, com uma leitura só por chave de cada vez (ver acima). Erro não é
    guardado (sobe como sempre). `guardar(r)` falso = devolve sem guardar: o catálogo que veio vazio (a sessão de alguém
    sem a permissão no Fracttal) não esvazia a tela de todo mundo pelo TTL inteiro (20/10/2026). `forcar` lê sempre."""
    agora = time.monotonic()
    if forcar:
        return _ler_e_guardar(chave, fn, guardar, agora)[0]
    with _MEMO_LOCK:
        v = _MEMO.get(chave)
        if v and agora - v[0] < ttl:
            return v[1]
        leitura = _EM_CURSO.get(chave)
        minha = leitura is None
        if minha:
            leitura = _EM_CURSO[chave] = _Leitura()
        else:
            leitura.esperando += 1
    if not minha:
        if leitura.pronta.wait(ESPERA_DA_LEITURA_S) and leitura.serve:
            return leitura.valor
        return _ler_e_guardar(chave, fn, guardar, time.monotonic())[0]
    try:
        leitura.valor, leitura.serve = _ler_e_guardar(chave, fn, guardar, agora)
        return leitura.valor
    finally:
        with _MEMO_LOCK:
            if _EM_CURSO.get(chave) is leitura:
                del _EM_CURSO[chave]
        leitura.pronta.set()


# ── o círculo de carga do Histórico (Levi, 27/09: "no período de carregamento poderia ter um círculo mostrando o
# progresso"). O navegador manda um `p=<token>` junto com a busca e pergunta em /historico/progresso quanto já veio;
# quem responde é o `api.list_minhas_os`, a cada página e a cada lote do meta das tarefas que termina. ──────────────
_PROGRESSO: dict = {}
_PROG_LOCK = threading.Lock()


def _token_ok(t) -> str:
    t = str(t or "").strip()
    return t if 6 <= len(t) <= 40 and all(c.isalnum() or c in "-_" for c in t) else ""


def _progresso_de(token):
    """O `progresso(feito, total)` que a busca chama, gravando no registro deste token. Sem token válido, None."""
    token = _token_ok(token)
    if not token:
        return None
    with _PROG_LOCK:
        _PROGRESSO[token] = {"feito": 0, "total": 0, "quando": time.time()}
        if len(_PROGRESSO) > 200:                       # teto: sai o mais velho
            for k in sorted(_PROGRESSO, key=lambda k: _PROGRESSO[k]["quando"])[:len(_PROGRESSO) - 200]:
                _PROGRESSO.pop(k, None)

    def _aviso(feito, total):
        with _PROG_LOCK:
            _PROGRESSO[token] = {"feito": int(feito), "total": int(total), "quando": time.time()}
    return _aviso


# Os catálogos do Fracttal iguais para todos: o pessoal ativo, as etiquetas e os motivos de cancelamento eram relidos a cada
# tela e a cada clique, por cada pessoa, até 19/10/2026 (superplano do OS Creator: 10 min na memória, um para todos). Desde
# 31/10/2026 (etapa 4 do canto central) o dono de cada um é o `catalogos.py`: um prazo por assunto, a cópia em disco (o
# reinício não pede nada) e a renovação por trás. As OS recentes da tinta dos Ativos seguem aqui (`os_recentes`), quando a
# lista central de OS não cobre o período.
TTL_CATALOGO = 600


def responsaveis_fracttal() -> list:
    return catalogos.pessoas()


def etiquetas_fracttal() -> list:
    return catalogos.etiquetas()


def motivos_cancelamento() -> list:
    return catalogos.motivos()


def os_recentes(dias: int) -> list:
    """A marcação verde dos Ativos: da lista central de OS quando ela cobre os `dias` (31/10/2026, tarefa 3.3: nenhum pedido);
    senão a de sempre, uma para todos (`api.codigos_os_recentes`, ~17 páginas, 10 min na memória)."""
    central = lista_central.codigos_recentes(dias)
    if central is None:
        central = _memo(("cat", "os_recentes", dias), TTL_CATALOGO, lambda: api.codigos_os_recentes(dias) or [], guardar=bool)
    return [ativos_central.codigo_atual(c) for c in central]          # a tela casa pelo código de agora


def _em_segundo_plano(fn):
    """Onde a renovação do Histórico roda: uma thread solta (os testes trocam para rodar quando querem)."""
    threading.Thread(target=fn, daemon=True, name="os-web-historico").start()


def _quem() -> str:
    """A pessoa, para a memória não servir a lista de um para outro ("criadas por MIM" depende de quem é o mim)."""
    return (session.get("conta") or {}).get("email") or sessao.email_do_jwt(session.get("jwt") or "") or "?"


COLS = [("Nº", "folio"), ("Cliente", "cliente"), ("Usina", "usina"), ("Ativo", "ativo"), ("Descrição", "descricao"),
        ("Data de Criação", "data"), ("Data do Evento", "event_date"), ("Data Fim", "data_fim"), ("Status", "status"),
        ("Etiqueta", "etiqueta")]
# Visão COS: espelha a do Power BI, na ordem do print do Levi (steps/historico.py::COLS_COS)
COLS_COS = [("Data da programação", "programada"), ("Tipo de tarefa", "tipo_tarefa"), ("Usina", "usina"), ("Cliente", "cliente"),
            ("Descrição", "descricao"), ("Equipe", "equipe"), ("Data Início da OS", "inicio"), ("Data Fim da OS", "data_fim"),
            ("Descrição gatilho", "gatilho"), ("Descrição EQP", "ativo"), ("Nº Da OS", "folio"), ("Criado por", "criado_por")]
DATAS = {"data", "event_date", "data_fim", "programada", "inicio"}


def _catalogo_clientes_usinas() -> dict:
    """{cliente: {usinas}} do catálogo de ativos — só pares de PLANTA (api.CARTEIRA_EQUIP), como o `_catalogo_loc` do app:
    sem o discriminador o combo listava o almoxarifado inteiro como se fosse usina (print do Levi, 28/07). Best-effort."""
    m: dict = {}
    try:
        for cli, usi, tipo in api._code_to_loc().values():
            if cli and usi and tipo in api.CARTEIRA_EQUIP:
                m.setdefault(cli, set()).add(usi)
    except Exception:                                   # noqa: BLE001 — sem catálogo, valem só as linhas carregadas
        pass
    return m


def _contas_do_filtro() -> list:
    """As contas do "Criado por" (o mesmo que a tela mostra, guardado POR PESSOA: `_contas_da_pessoa`): o nome da conta
    escolhida."""
    return (_contas_da_pessoa() or {}).get("pessoas") or []


def _contas_da_pessoa() -> dict:
    """O "Criado por" do Histórico (as contas e o "eu"), lido com a sessão de quem abre e guardado 10 min para ela. Não é do
    catálogo comum de pessoas (`catalogos.py`): quem não tem a permissão de pessoal no Fracttal recebe a lista vazia, e não
    as contas da empresa (revisão da 4.1, 31/10/2026: a etapa 4 o tinha posto no catálogo, e voltou a ser como antes)."""
    return _memo(("pessoas", _quem()), TTL_APOIO, lambda: api.get_pessoas_contas() or {})


def ler_lista(modo_srv, id_account, id_label, de, ate, status_ids, *, forcar=False, aviso=None, mudou=False, cos=False,
              central=True, recorte=None):
    """(a Lista ou None, as linhas, o info, o erro) do Histórico.

    `recorte` (23/12/2026, `historico_recorte`): os filtros da tabela (a usina, o cliente...). Com o período maior que o teto,
    valem antes do corte, e o `info` diz `recortada`; com ele cabendo, a lista vem inteira e quem filtra é a tela.

    Desde 31/10/2026 (tarefa 3.3 do canto central), da LISTA CENTRAL DE OS primeiro (`lista_central.historico`): quando ela
    cobre o período, tem os campos que a tela mostra e a pessoa passou na conferência do período (o "Todos" dela no Fracttal
    contado até a marca d'água da lista, igual ao da lista: 1 pedido de uma página na sessão dela, a cada 30 min ou quando a
    lista ganha OS que ela ainda não provou). Então nenhum pedido a mais: nem a lista inteira, nem as novas, nem a de 10 em 10
    min. `cos`: a Visão COS (mostra o gatilho, a programação, o início e quem criou). `central=False`: só o caminho de hoje
    (quem já tentou a lista pelo seu atalho, o Investigar).

    Senão, o CAMINHO DE HOJE: a lista guardada e renovada sem repetir o Fracttal (19/10/2026, `historico_store`). A de "Todos"
    é uma só para quem vê o mesmo total no Fracttal (1 pedido na sessão da pessoa, a cada 30 min) quando a lista central não
    está em uso PARA O PERÍODO (o PC, a lista vazia, a janela que começa depois do começo dele: a de 7 dias do dia do deploy);
    com ela em uso, coberta ou vencida, só para quem passou há pouco na conferência do
    período (`lista_central.divide_a_todos`), e cada outra pessoa que chega aqui segue com a DELA (Rulings BU e BX da 3.3):
    quem vê tudo lê da lista central e não ancorava a "Todos" dividida, a 1ª pessoa restrita a achava vazia e a lista dela
    virava a de todos, e outra restrita com o mesmo total a herdava (a sonda mostrou as 30 OS de uma usina para quem só vê a
    outra; e a lista vencida a devolvia). A de cada pessoa segue dela. `mudou`: o card acabou de mudar
    uma OS; aqui a lista vem de novo do Fracttal (o que o `atualizar=1` forçado ao fechar o card fazia até 31/10/2026), e na
    lista central ela já entrou pela ação. Saiu de dentro do `historico` em 26/10/2026 para o "Investigar ativo" do Tempo
    real (`rotas_investigar`) ler a MESMA lista da Visão COS."""
    if central:
        v = lista_central.historico(modo_srv, id_account, id_label, de, ate, status_ids, pessoa=_quem(), forcar=forcar,
                                    cos=cos, pessoal=responsaveis_fracttal, contas=_contas_do_filtro,
                                    etiquetas=etiquetas_fracttal, recorte=recorte)
        if v is not None:
            return v, v.linhas, v.info, None
    forcar = forcar or mudou
    linhas, erro, info, lista = [], None, {}, None
    filtros = (modo_srv, id_account, id_label, de, ate, tuple(status_ids or ()))
    chave = ("hist", _quem()) + filtros
    if id_account == "TODOS" and lista_central.divide_a_todos(_quem(), de, ate):
        comum = ("hist", "TODOS") + filtros
        if HS.mesma_visao(_quem(), comum, lambda: (api.list_minhas_os_pagina(
                modo_srv, "TODOS", id_label, de, ate, status_ids, "", 1, 1) or {}).get("total") or 0):
            chave = comum
    # o recorte só muda a leitura quando o período passa do teto: se a lista inteira dele já está guardada e coube, é ela
    ao_vivo = recorte.sem_tarefa() if recorte else None
    if ao_vivo:
        inteira = HS.guardada(chave)
        if inteira is not None and int(inteira.info.get("total") or 0) <= int(inteira.info.get("cap") or 0):
            ao_vivo = None
        else:
            chave += (ao_vivo.chave,)

    def _recortar(ls):
        return historico_recorte.recortar(ls, ao_vivo)

    def _inteira():
        inf = {}
        g = HS.guardada(chave)
        ja = {d["id"]: {k: d.get(k) for k in ("status_id", "tipo_tarefa", "event_date", "data_fim", "note", "inicio",
                                               "gatilho")}
              for d in (g.linhas if g else []) if d.get("status_id") in api.STATUS_FECHADOS}
        return (api.list_minhas_os(modo=modo_srv, id_account=id_account, id_label=id_label, de=de, ate=ate,
                                   status_ids=status_ids, info=inf, progresso=aviso, meta_ja=ja,
                                   **({"recortar": _recortar} if ao_vivo else {})) or []), inf

    def _novas(desde):
        inf = {}
        ls = api.list_minhas_os(modo=modo_srv, id_account=id_account, id_label=id_label, de=desde, ate=ate,
                                status_ids=status_ids, info=inf) or []
        g = HS.guardada(chave)
        if ao_vivo and g is not None and g.info.get("recortada"):      # as novas da lista recortada passam pelo mesmo filtro
            ls = [l for l in ls if ao_vivo.serve(l)]
        return ls, inf

    jwt, email = sessao.jwt_atual(), sessao.email_atual()

    def _por_tras(fn):
        def rodar():
            with sessao.contexto(jwt, email):
                fn()
        _em_segundo_plano(rodar)
    try:
        lista, _como = HS.ler(chave, _inteira, _novas, forcar=forcar, por_tras=_por_tras)
        linhas, info = lista.linhas, lista.info
    except api.FracttalError as e:
        if sessao.morta() or isinstance(e, api.SessionExpired):
            raise
        erro = str(e)
        # o ↻ que o Fracttal não respondeu fica com a lista que já estava, com a hora dela (21/10/2026): a busca pela
        # metade não é guardada (`api._lista_pela_metade`), e a tela sem nenhuma linha parecia "nenhuma OS no período"
        lista = HS.guardada(chave)
        if lista is not None:
            linhas, info = lista.linhas, lista.info
    except (TimeoutError, LookupError) as e:
        erro = str(e)
    return lista, linhas, info, erro


def preparar_linhas(lista) -> None:
    """O que a tabela mostra de cada linha, uma vez por versão da lista (a lista é dividida entre quem a vê)."""
    if lista is None or getattr(lista, "preparada", False):
        return
    # o nome curto do ativo ("Inversor 1.10", "Tracker 35.100"): a frase de cada tipo sai do catálogo que já está no disco
    # — ler o do Fracttal aqui (quando o cache venceu) poria minutos na frente do Histórico por um detalhe de exibição
    frases = _memo(("frases_ativo",), 3600, lambda: ativo_curto.frases(api._read_asset_cache() or []))
    for l in lista.linhas:
        # a OS de vários ativos (a agrupada da Performance: 16 inversores numa OS só) diz "Vários" e não o 1º deles (Levi,
        # 04/11/2026: "no ativo apareça 'VÁRIOS' ao invés de aparecer o 1° ativo"); cada ativo fica no card da OS
        l["_n_ativos"] = len({str(c).strip() for c in (l.get("codigos") or []) if str(c or "").strip()})
        l["_ativo_curto"] = ("Vários" if l["_n_ativos"] > 1
                             else ativo_curto.curto(l.get("ativo"), frases.get(l.get("tipo"))))
        l["_status_cor"] = STATUS_COR.get(l.get("status") or "")
        l["_etiqueta"] = ", ".join(e.get("nome") or "" for e in (l.get("etiquetas") or []) if isinstance(e, dict))
        l["_texto"] = (" ".join(str(l.get(k) or "") for k in ("folio", "cliente", "usina", "ativo", "descricao", "status")) + " " + l["_etiqueta"]).lower()
    lista.preparada = True


@bp.route("/historico")
@exige_sessao
def historico():
    """Históricos de OS com os filtros do app (steps/historico.py): três visões (Histórico Geral / Atribuídas a mim /
    Visão COS), Buscar OS pelo nº (direto, ignora filtros), Buscar (local), Limpar filtros, e a grade Criado por, Etiqueta,
    Status, Cliente, Usina, Tipo de ativo, Tipo de tarefa, Período. Como no app: Visão, Criado por, Etiqueta, Status e
    Período valem NO SERVIDOR (re-buscam). Cliente, Usina, Tipo de ativo, Tipo de tarefa, Responsável, Solicitante e a busca
    são locais (JS sobre a lista carregada) quando o período cabe no teto; quando passa, valem no servidor, antes do corte
    (23/12/2026, `historico_recorte`: as OS antigas da usina escolhida ficavam de fora). O tipo de tarefa já vem na lista
    (`list_minhas_os` junta o meta da tarefa na mesma busca).

    "Pq não funciona como um filtro?" (Levi, 27/09): porque as três visões são três buscas DIFERENTES no Fracttal
    (criadas por mim, atribuídas a mim, a equipe inteira) e a da equipe passa do teto de 2.000 em 30 dias — filtrar as
    outras a partir dela perderia OS. O que dá para cortar, cortou-se: a lista guardada e dividida de 19/10/2026
    (`historico_store`), e a tela deixou de buscar de novo, em 34 lotes sequenciais de 60, o meta que o servidor já tinha
    mandado. Desde 31/10/2026 (tarefa 3.3 do canto central) as visões são filtros da LISTA CENTRAL DE OS, que o servidor lê
    em faixas, depois da conferência de cada pessoa (`ler_lista`, `lista_central`); o caminho de 19/10 fica para quem a lista
    não cobre (o período fora da janela, a visão restrita, o PC sem leitor)."""
    modo = request.args.get("modo") or "criadas"
    if modo not in ("criadas", "atribuidas", "cos"):
        modo = "criadas"
    modo_srv = "atribuidas" if modo == "atribuidas" else "criadas"      # a COS é a busca de 'criadas' com outras colunas
    hoje = dt.date.today()
    de = request.args.get("de") or (hoje - dt.timedelta(days=30)).isoformat()
    ate = request.args.get("ate") or hoje.isoformat()
    busca = (request.args.get("busca") or "").strip()
    # Criado por: o padrão do app é o usuário logado (None); a Visão COS é de EQUIPE (Todos); em Atribuídas não existe
    pessoa = (request.args.get("pessoa") or "").strip()
    if modo == "atribuidas":
        id_account = None
    elif pessoa == "TODOS" or (modo == "cos" and not pessoa):
        id_account = "TODOS"
    elif pessoa.isdigit():
        id_account = int(pessoa)
    else:
        id_account = None
    etq = (request.args.get("etiqueta") or "").strip()
    id_label = int(etq) if etq.isdigit() else None
    nome_para_id = {v: k for k, v in api.WO_STATUS.items()}
    status_sel = [x for x in request.args.getlist("status") if x in nome_para_id]
    status_ids = [nome_para_id[x] for x in status_sel] or None
    forcar = request.args.get("atualizar") == "1"
    # os filtros da tabela vão no endereço (23/12/2026; até aqui atravessavam a busca no sessionStorage, sem o servidor saber).
    # `filtros=1`: vieram da própria tela, e a lista de tipos de tarefa vazia é escolha da pessoa, e não o padrão da COS
    da_tabela = {c: [v for v in request.args.getlist(c) if v] for c in historico_recorte.CAMPOS}
    if modo == "cos" and not da_tabela["tarefa"] and request.args.get("filtros") != "1":
        da_tabela["tarefa"] = list(api.TIPOS_COS)                    # a COS já vem com os tipos do COS marcados
    recorte = historico_recorte.Recorte(da_tabela, busca, SOLICITANTE_DA_OS)
    # `mudou=1`: o card fechou depois de mudar uma OS (31/10/2026: a tela não força mais o atualizar=1; a ação já pôs a OS na
    # lista central, e no caminho de hoje a lista vem de novo, como vinha). O período inválido (o "de" depois do "até", a data
    # torta) vai ao caminho de hoje: o invertido dava 0 OS na lista e 0 no Fracttal, e a conferência "batia" (rodada 1 da 3.3)
    lista, linhas, info, erro = ler_lista(modo_srv, id_account, id_label, de, ate, status_ids, forcar=forcar,
                                          aviso=_progresso_de(request.args.get("p")),
                                          mudou=request.args.get("mudou") == "1", cos=modo == "cos",
                                          central=lista_central.periodo_valido(de, ate), recorte=recorte)
    # o teto de 2.000 corta as OS MAIS ANTIGAS do período em silêncio — dizer, com o total do servidor e o que CHEGOU (a
    # conta é total − carregadas, antes da busca local; o teto só entra para saber se houve corte)
    total_srv, teto = int(info.get("total") or 0), int(info.get("cap") or 0)
    cortadas = max(0, total_srv - len(linhas)) if teto and total_srv > teto else 0
    recortada = bool(info.get("recortada"))              # os filtros da tabela já valeram no servidor
    # só as OS de acompanhamento no meu nome sem a etiqueta CHAMADOS (17/12/2026): o link do número de Garantias
    # (`rotas_acomp.api_sem_etiqueta`), para a analista de chamados pôr a etiqueta e a OS entrar no quadro. Só em Atribuídas
    # a mim, que é a leitura do número; nas outras visões o pedido não vale
    sem_etiqueta = modo == "atribuidas" and request.args.get("sem_etiqueta") == "1"
    if sem_etiqueta:
        from . import acomp_web
        linhas = [l for l in linhas if acomp_web.falta_etiqueta(l)]
    labels, pessoas, eu = [], [], None
    # etiquetas e pessoas quase não mudam: o ↻ não as busca de novo. As etiquetas vêm do catálogo (`catalogos.py`,
    # 31/10/2026); as contas e o "eu" do "Criado por", da pessoa, guardados 10 min para ela (`_contas_da_pessoa`)
    try:
        labels = sorted(etiquetas_fracttal(), key=lambda x: (x.get("description") or "").lower())
    except Exception:                                    # noqa: BLE001 — sem etiquetas o filtro fica em 'Todas'
        pass
    try:
        r = _contas_da_pessoa() or {}
        pessoas, eu = (r.get("pessoas") or []), r.get("eu")
    except Exception:                                    # noqa: BLE001 — idem
        pass
    cat = _catalogo_clientes_usinas()
    # as opções de cada lista: as das OS carregadas; do período inteiro, quando ele passou do teto (`Opcoes`); e as marcadas,
    # que têm de estar lá para a pessoa poder tirar
    do_periodo = info.get("opcoes") or {}

    def opcoes(campo, das_linhas):
        return set(das_linhas) | set(do_periodo.get(campo) or ()) | set(da_tabela[campo])
    clientes = sorted(opcoes("cliente", cat) | {l.get("cliente") for l in linhas if l.get("cliente") and l.get("cliente") != "—"})
    usina_cli = {u: c for c, us in cat.items() for u in us}
    for l in linhas:
        if l.get("usina") and l.get("usina") != "—":
            usina_cli.setdefault(l["usina"], l.get("cliente") or "")
    for u in da_tabela["usina"]:
        usina_cli.setdefault(u, "")
    tipos_ativo = sorted(opcoes("tipo", (l.get("tipo") for l in linhas if l.get("tipo") and l.get("tipo") != "—")))
    # o Responsável e o Solicitante (12/11/2026, Levi: "Adição de filtros: Responsável (atribuição da OS), Solicitante (quem
    # fez a abertura da solicitação, quando a OS foi gerada por uma solicitação e não direto de OS)"): filtros da tabela,
    # como o Cliente. Quem pediu vem das solicitações do Fracttal lidas por trás no Nexus (o gancho da ponte); sem ele, vazio
    sol = SOLICITANTE_DA_OS
    for l in linhas:
        l["_solicitante"] = (sol(l.get("id")) if sol else "") or ""
    responsaveis = sorted(opcoes("resp", (str(l.get("atribuido_a") or "").strip() for l in linhas)) - {"", "—"}, key=str.lower)
    solicitantes = sorted(opcoes("solicitante", (l["_solicitante"] for l in linhas)) - {""}, key=str.lower)
    tipos_tarefa = sorted(opcoes("tarefa", (t for l in linhas for t in historico_recorte.tarefas_da(l)))
                          | (set(api.TIPOS_COS) if modo == "cos" else set()))
    preparar_linhas(lista)
    cols_v = COLS_COS if modo == "cos" else COLS
    # as linhas da tabela montadas UMA vez por versão da lista e visão (eram 2.000 linhas a cada pedido: 43 s no
    # servidor, Raio-X de 19/10/2026 às 17:15)
    # o Solicitante novo (o mapa do dia ou a leitura de 5 min mudou) refaz as linhas guardadas desta versão da lista
    if lista and sol and getattr(lista, "html", None) is not None and lista.html.get("_solicitantes") != sol.versao():
        lista.html.clear()
        lista.html["_solicitantes"] = sol.versao()
    linhas_html = Markup(HS.html_das_linhas(lista, (modo,) + (("sem_etiqueta",) if sem_etiqueta else ()), lambda: render_template(
        "_historico_linhas.html", linhas=linhas, cols=cols_v, datas=DATAS, fmt=api.fmt_data_br))) if lista else Markup("")
    pessoa_sel = "TODOS" if id_account == "TODOS" else (str(id_account) if isinstance(id_account, int) else (str(eu) if eu is not None else ""))
    return render_template("historico.html", conta=_conta(), aba="hist", linhas=linhas, modo=modo, de=de, ate=ate, busca=busca, erro=erro,
                           cols=cols_v, datas=DATAS, fmt=api.fmt_data_br, linhas_html=linhas_html,
                           lista_de=(dt.datetime.fromtimestamp(lista.criada_em, api._BR_TZ).strftime("%H:%M")
                                     if lista else ""),
                           da_lista_central=bool(getattr(lista, "central", False)),
                           labels=labels, pessoas=pessoas, pessoa_sel=pessoa_sel, etiqueta_sel=str(id_label or ""),
                           status_opts=list(api.WO_STATUS.values()), status_sel=status_sel, clientes=clientes,
                           usinas=sorted(usina_cli), usina_cli=usina_cli, tipos_ativo=tipos_ativo,
                           tipos_tarefa=tipos_tarefa, da_tabela=da_tabela, recortada=recortada,
                           no_servidor=recortada or cortadas > 0, cortadas=cortadas, total_srv=total_srv, teto=teto,
                           responsaveis=responsaveis, solicitantes=solicitantes, sem_etiqueta=sem_etiqueta,
                           url_sem_filtro=("/os/historico?" + urlencode([(k, v) for k, v in request.args.items(multi=True)
                                                                         if k not in ("sem_etiqueta", "p", "nx_auto")])
                                           if sem_etiqueta else ""))


# quem pediu a solicitação que gerou cada OS (12/11/2026): a ponte do Nexus põe a função (`ponte._criar_clone`); o OS
# Creator sozinho fica sem o filtro Solicitante cheio
SOLICITANTE_DA_OS = None


@bp.route("/historico/progresso")
@exige_sessao
def historico_progresso():
    """Quanto da busca deste token já veio: {feito, total}. total=0 = ainda na 1ª página (o círculo gira sem número)."""
    token = _token_ok(request.args.get("p"))
    with _PROG_LOCK:
        p = dict(_PROGRESSO.get(token) or {})
    return jsonify({"feito": p.get("feito", 0), "total": p.get("total", 0), "conhecido": bool(p)})


@bp.route("/historico/meta")
@exige_sessao
def historico_meta():
    """Tipo de tarefa e datas da tarefa por OS, em lote. A tela nova não chama mais (desde 27/09 o tipo já vem na lista);
    fica para a página aberta antes da troca, cujo JS ainda pede o meta depois da lista."""
    from flask import jsonify
    ids = [int(x) for x in (request.args.get("ids") or "").split(",") if x.strip().isdigit()]
    if not ids:
        return jsonify({})
    try:
        meta = api.meta_tarefas_por_os(ids) or {}
    except api.FracttalError as e:
        if sessao.morta() or isinstance(e, api.SessionExpired):
            raise
        return jsonify({})
    return jsonify({str(k): v for k, v in meta.items()})


# ── o card da OS começa a ser lido antes do clique (Levi, 09/10/2026: "teria como utilizarmos essas requisições de forma
# mais inteligente?") ───────────────────────────────────────────────────────────────────────────────────────────────
# O mouse que PARA em cima de um cartão (Quadro da equipe da Engenharia do Nexus, Acompanhamento de chamados) pede o
# detalhe da OS por trás (`/os/api/os/<id>/preparar`); o clique que vem depois pega essa leitura, ou espera a que já está
# em curso, em vez de começar do zero no Fracttal. As regras são pela confiabilidade e pela cota da empresa (200/min):
# - vale PREPARO_S e UMA vez: o clique seguinte lê de novo (o card mostra o que a pessoa acabou de mudar);
# - toda gravação numa OS (POST com o id dela) joga fora o que foi lido antes (`_gravou_esquece_preparo`);
# - teto por pessoa e no total, por minuto: passar o mouse pelo quadro inteiro não vira rajada no Fracttal (no pior caso,
#   12 leituras de ~5 pedidos por minuto, somando todo mundo);
# - com a sessão DA PESSOA no Fracttal (`sessao.contexto`): a thread nasce sem o contexto da requisição.
PREPARO_S = 30
PREPARO_PESSOA_MIN = 6
PREPARO_TOTAL_MIN = 12
_PREPARO: dict = {}                # (pessoa, wid, modo) -> (quando, Future)
_PREPARO_PEDIDOS: list = []        # (quando, pessoa) dos pedidos aceitos no último minuto, para o teto
_PREPARO_LOCK = threading.Lock()
_PREPARO_EXEC = None               # nasce no 1º pedido: teste e desktop não abrem threads à toa


def _executor_preparo():
    global _PREPARO_EXEC
    with _PREPARO_LOCK:
        if _PREPARO_EXEC is None:
            from concurrent.futures import ThreadPoolExecutor
            _PREPARO_EXEC = ThreadPoolExecutor(max_workers=3, thread_name_prefix="os-web-preparo")
        return _PREPARO_EXEC


def preparar(pessoa, wid, modo: str = "card") -> bool:
    """Começa a ler, por trás, o detalhe da OS `wid` para `pessoa`. O modo "chamado" lê enxuto (a tela de um chamado não
    mostra solicitação nem OS pai: 2 pedidos a menos). False se já está pronto ou lendo, ou se passou do teto."""
    agora = time.monotonic()
    chave = (pessoa, int(wid), modo)
    jwt, email = sessao.jwt_atual(), sessao.email_atual()

    def ler():
        with sessao.contexto(jwt, email):
            if modo == "chamado":
                with api.enxuta("vinculos"):
                    return api.get_os_detalhes(int(wid)) or {}
            return api.get_os_detalhes(int(wid)) or {}
    executor = _executor_preparo()
    with _PREPARO_LOCK:
        for k in [k for k, (t, _f) in _PREPARO.items() if agora - t > PREPARO_S]:
            _PREPARO.pop(k, None)
        if chave in _PREPARO:
            return False
        _PREPARO_PEDIDOS[:] = [(t, p) for t, p in _PREPARO_PEDIDOS if agora - t < 60]
        if (len(_PREPARO_PEDIDOS) >= PREPARO_TOTAL_MIN
                or sum(1 for _t, p in _PREPARO_PEDIDOS if p == pessoa) >= PREPARO_PESSOA_MIN):
            return False
        _PREPARO_PEDIDOS.append((agora, pessoa))
        _PREPARO[chave] = (agora, executor.submit(ler))
    return True


def preparado(wid, modo: str = "card", pessoa=None):
    """O detalhe que o mouse parado pediu, se ainda vale: espera a leitura em curso, em vez de pedir de novo, e entrega
    UMA vez. None se não há, se venceu ou se deu erro: quem chama lê na hora, como sempre, e o erro aparece ali."""
    chave = (pessoa or _quem(), int(wid), modo)
    with _PREPARO_LOCK:
        v = _PREPARO.pop(chave, None)
    if not v or time.monotonic() - v[0] > PREPARO_S:
        return None
    try:
        det = v[1].result(timeout=45)
    except Exception:                   # noqa: BLE001 — sessão caída, 429, rede
        return None
    return det if det and det.get("folio") else None


def _esquecer_preparo(wid) -> None:
    with _PREPARO_LOCK:
        for k in [k for k in _PREPARO if k[1] == int(wid)]:
            _PREPARO.pop(k, None)


@bp.after_app_request
def _gravou_esquece_preparo(resp):
    """Toda gravação numa OS (as rotas POST com o id dela: concluir, nota, responsável, etiquetas, tarefa, cancelar...)
    tira o que foi lido antes dela: o card aberto depois mostra a OS como ficou."""
    wid = (request.view_args or {}).get("wid") if request.method == "POST" else None
    if wid:
        _esquecer_preparo(wid)
    return resp


@bp.route("/api/os/<int:wid>/preparar")
@exige_sessao
def os_preparar(wid):
    modo = "chamado" if request.args.get("modo") == "chamado" else "card"
    return jsonify({"pedido": preparar(_quem(), wid, modo)}), 202


@bp.route("/api/os/<int:wid>/previa")
@exige_sessao
def os_previa(wid):
    """A 1ª pintura do card (31/10/2026, tarefa 3.3 do canto central): o que a lista central de OS sabe desta OS (o nº, o tipo,
    o status, o ativo, as datas, quem criou e com quem está), na hora e sem pedido ao Fracttal, enquanto o card inteiro vem ao
    vivo (as subtarefas, os anexos, a OS pai e a solicitação, como sempre). 204 quando a lista não pode dizer (a OS que ela não
    tem, quem não conferiu que vê no Fracttal o mesmo que ela, o PC sem leitor): o card abre como sempre. Fica em /os/api/:
    sem a sessão, 401 em JSON, e a tela não pinta a página do login por engano."""
    linha = lista_central.previa(wid)
    if linha is None:
        return "", 204
    return render_template("_os_previa.html", l=linha, fmt=api.fmt_data_br)


@bp.route("/os/folio/<int:folio>")
@exige_sessao
def os_detalhe_por_folio(folio):
    """Buscar OS pelo nº — direto, ignora filtros e período (a barra do app). Resolve o nº para o id e cai no detalhe."""
    wid = api._wo_id_por_folio(str(folio))
    if not wid:
        msg = f"Não achei nenhuma OS com o nº {folio}."
        if request.args.get("parcial") or request.headers.get("X-Requested-With") == "fetch":
            return f'<p class="os-erro" style="padding:24px">{msg}</p>', 404
        return render_template("erro.html", conta=_conta(), aba="hist", mensagem=msg), 404
    return os_detalhe(wid, folio=folio)


@bp.route("/os/<int:wid>")
@exige_sessao
def os_detalhe(wid, folio=None):
    # o Historico abre a OS num card sobreposto (Levi, 13/09): ?parcial=1 (ou fetch) devolve so o fragmento do detalhe,
    # sem o cabecalho/abas, para injetar no card. Sem isso, e a pagina cheia de sempre (fallback quando o JS nao roda).
    parcial = bool(request.args.get("parcial")) or request.headers.get("X-Requested-With") == "fetch"
    det = preparado(wid) or api.get_os_detalhes(wid) or {}      # o que o mouse parado no cartão já pediu (09/10/2026)
    if not det.get("folio"):
        # aberta pelo nº, o recado diz o nº: o id pode ter vindo da lista central de OS, de uma OS que o Fracttal não mostra à
        # pessoa, e não sai na tela (rodada 4 da 3.3)
        msg = (f"Não achei nenhuma OS com o nº {folio}." if folio is not None
               else f"Não achei a OS de id {wid} no Fracttal.")
        if parcial:
            return f'<p class="os-erro" style="padding:24px">{msg}</p>', 404
        return render_template("erro.html", conta=_conta(), aba="hist", mensagem=msg), 404
    status = request.args.get("status") or ""
    template = "os_detalhe_conteudo.html" if parcial else "os_detalhe.html"
    from .insp_web import pai_de_origem      # o "Abrir chamado" só na OS de origem (25/11/2026)
    from . import pausa_da_os                # a pausa do técnico, com o porquê (10/12/2026, o caso do supervisor)
    pausa = pausa_da_os.da_os(det.get("folio")) if det.get("status_id") in (None, 1) else None
    return render_template(template, conta=_conta(), aba="hist", d=det, wid=wid, status=status, parcial=parcial,
                           status_cor=STATUS_COR.get(status), fmt=api.fmt_data_br, duracao=api.duracao_os,
                           pode_chamado=pai_de_origem(det.get("tipo")), pausa=pausa)
