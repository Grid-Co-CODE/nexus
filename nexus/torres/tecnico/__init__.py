"""A torre do técnico de campo (25/12/2026, a 1ª etapa: consulta). Levi: o técnico entra no Nexus pelo computador e vê só as
usinas dele.

Quem entra e o que cada um vê é do portão (`nexus/auth/setor_telas.py`, "a visão do técnico"); aqui, toda rota recorta de
novo pela pessoa da sessão (`_eu`) e pelas usinas em que ela executa (`_uids`). O que é de outro responde 404, sem dizer que
existe. Nada daqui grava no Fracttal nem no App: as gravações são a resposta da demanda, pela porta da Caixa de entrada, e o
motivo de a tarefa não ter sido feita (`justificar.py`).
Leia o `CLAUDE.md` desta pasta."""
from __future__ import annotations

import logging
import re
from urllib.parse import quote

from flask import Response, abort, current_app, jsonify, redirect, render_template, request, send_file, session, url_for

from ...auth import setor_telas
from ...cadastro.ligacao_campo import codigo_da_pessoa
from ...campo import tecnicos, visao
from ...pcm import motivos as M
from ...prefixo import na_raiz
from ..modelo import Tela, Torre

_log = logging.getLogger("nexus.tecnico")

TORRE = Torre("tecnico", "Técnico de campo", ordem=90, icone="hard-hat",
              descricao="O dia do técnico: as OS, a programação e as usinas dele.",
              telas=[
                  Tela("inicio", "Início", "O que eu tenho para fazer hoje?", "A programação do PCM, o Fracttal e o App de Campo",
                       do_tecnico=True),
                  Tela("caixa", "Caixa de entrada", "O que o supervisor me pediu?", "As demandas da Caixa de entrada",
                       do_tecnico=True),
                  Tela("programacao", "Programação", "Qual é a minha semana, e a da equipe?", "A programação publicada pelo PCM",
                       do_tecnico=True),
                  Tela("os", "Minhas OS", "Quais OS a minha equipe tem abertas?", "O Fracttal", do_tecnico=True),
                  Tela("usinas", "Minhas usinas", "Como as minhas usinas estão agora?", "O tempo real e os chamados de garantia",
                       do_tecnico=True),
                  Tela("rondas", "Rondas", "Quais rondas eu fiz e quais faltam?", "O livro de rondas do App", do_tecnico=True),
                  Tela("seguranca", "APR e PT", "Em que situação estão as minhas APR e PT?", "O livro do App", do_tecnico=True),
                  Tela("pontos", "Meus pontos", "Quantos pontos eu tenho no ciclo?", "O placar do App de Campo", do_tecnico=True),
              ])
bp = TORRE.criar_blueprint(__name__)

from . import assistente, caixa, dados, justificar, usina_hoje as UH  # noqa: E402 — o `dados` importa a torre Campo, que já está carregada aqui

SITUACOES = tuple(dados.SITUACAO_OS)


@bp.before_request
def _so_tecnico():
    """O administrador fora do Modo técnico (e qualquer outro que passe pelo portão) não tem pessoa para recortar: Início."""
    if setor_telas.tecnico_da_sessao() is None:
        return redirect(na_raiz("/"))
    return None


def _eu() -> dict:
    """{"pessoa_id", "nome", "cod"} da sessão; o `cod` é o código dela nos livros do App ("" quando não há)."""
    if not hasattr(request, "_vt_eu"):
        t = setor_telas.tecnico_da_sessao()
        try:
            cod = tecnicos.codigo(current_app, t["pessoa_id"])
        except Exception:       # noqa: BLE001 — sem o cadastro, as telas que dependem do código dizem que não carregou
            cod = ""
        request._vt_eu = {**t, "cod": cod}
    return request._vt_eu


def _ordens(b, dev) -> dict:
    """As OS abertas da equipe dele (Levi, 29/12/2026: "deveria ser OSs da minha equipe")."""
    eq = dados.equipe(b, _eu()["pessoa_id"], _uids())
    return dados.ordens(b, _eu()["pessoa_id"], eq["usinas"], dev, eq["pessoas"])


def _uids() -> set[int]:
    if not hasattr(request, "_vt_uids"):
        request._vt_uids = setor_telas.usinas_do_tecnico()
    return request._vt_uids


def _tem(tela: str) -> bool:
    return setor_telas.chave(TORRE.id, tela) in setor_telas.acesso()["telas"]


def _pagina(tela: str, f: dados.Fontes, **ctx):
    ctx = {"os_abre": _tem("os"), "eu": _eu(), "faltou": f.faltou, "n_usinas": len(_uids()), "tem": _tem, "minhas_us": _uids(),
           "justificou": session.pop("vt_just", None) if tela in ("os", "programacao") else None, **ctx}
    return render_template(f"tecnico/{tela}.html", torre=TORRE, tela=TORRE.tela(tela), **ctx)


def _volta(padrao: str) -> str:
    v = request.values.get("volta") or ""
    return v if v.startswith("/t/tecnico/") and "//" not in v and "\\" not in v else padrao


# ── o Início ─────────────────────────────────────────────────────────────────────────────────────────────────────────
@bp.route("/inicio")
def inicio():
    eu, uids, f = _eu(), _uids(), dados.Fontes()
    b = f.ler("o cadastro", visao._Base, None)
    ctx = {"hoje": [], "sem": None, "resolver": [], "contas": None, "us": None, "rondas": None, "seg": None, "pts": None,
           "demandas": None}
    if b is not None:
        if _tem("programacao"):
            ctx["sem"] = f.ler("a programação da semana", lambda: dados.semana(b, eu["pessoa_id"], uids), None)
            ctx["hoje"] = sorted((ctx["sem"] or {}).get("hoje") or [], key=lambda g: g["feita"])      # o que falta, antes do que foi feito
        if _tem("os"):
            dev = f.ler("as OS devolvidas", lambda: dados.devolvidas(eu["cod"]), {})
            o = f.ler("as OS do Fracttal", lambda: _ordens(b, dev), None)
            if o:
                ctx["contas"] = {s: sum(1 for x in o["linhas"] if x["sit"] == s) for s in SITUACOES}
                # a pausada que já está na lista de hoje não aparece duas vezes
                de_hoje = {g["os"] for g in ctx["hoje"]}
                ctx["resolver"] = [x for x in o["linhas"] if x["sit"] in ("devolvida", "atrasada")
                                   or (x["sit"] == "pausada" and x["os"] not in de_hoje)]
        if _tem("seguranca"):
            ctx["seg"] = f.ler("as APR e PT", lambda: dados.seguranca(b, eu["pessoa_id"], eu["cod"], uids)["contagens"], None)
    if _tem("usinas"):
        ctx["us"] = f.ler("o tempo real das usinas", lambda: dados.usinas(eu["pessoa_id"], uids), None)
    if _tem("rondas"):
        ctx["rondas"] = f.ler("as rondas", lambda: dados.rondas(eu["pessoa_id"], uids), None)
    if _tem("pontos"):
        ctx["pts"] = f.ler("os pontos", lambda: dados.pontos(eu["pessoa_id"], eu["cod"]), None)
    if _tem("caixa"):
        ctx["demandas"] = f.ler("a Caixa de entrada", lambda: caixa.abertas(eu["cod"]), None)
    agora = visao._agora()
    ctx["saudacao"] = "Bom dia" if agora.hour < 12 else "Boa tarde" if agora.hour < 18 else "Boa noite"
    ctx["data_txt"] = f"{dados.DIAS_PT[agora.weekday()]}, {agora:%d/%m}"
    return _pagina("inicio", f, **ctx)


# ── a programação ────────────────────────────────────────────────────────────────────────────────────────────────────
@bp.route("/programacao")
def programacao():
    eu, f = _eu(), dados.Fontes()
    qual = 1 if request.args.get("semana") == "proxima" else 0
    so_eu = request.args.get("ver") == "minha"          # abre na equipe inteira (Levi, 25/12/2026)
    b = f.ler("o cadastro", visao._Base, None)
    sem = f.ler("a programação da semana", lambda: dados.semana(b, eu["pessoa_id"], _uids(), qual), None) if b else None
    q = dados.kanban(sem, _uids(), so_eu, _tem("os")) if sem else None
    return _pagina("programacao", f, sem=sem, q=q, qual=qual, so_eu=so_eu, tecnico=request.args.get("tecnico") or "")


# ── as OS ────────────────────────────────────────────────────────────────────────────────────────────────────────────
@bp.route("/os")
def ordens():
    eu, f = _eu(), dados.Fontes()
    b = f.ler("o cadastro", visao._Base, None)
    dev = f.ler("as OS devolvidas", lambda: dados.devolvidas(eu["cod"]), {})
    o = f.ler("as OS do Fracttal", lambda: _ordens(b, dev), None) if b else None
    so_eu = request.args.get("de") == "minha"           # abre nas da equipe (Levi, 29/12/2026)
    linhas = [x for x in (o or {}).get("linhas", ()) if x["minha"] or not so_eu]
    contas = {s: sum(1 for x in linhas if x["sit"] == s) for s in SITUACOES}
    sit = request.args.get("sit") if request.args.get("sit") in SITUACOES else ""
    return _pagina("os", f, o=o, linhas=[x for x in linhas if not sit or x["sit"] == sit], contas=contas, sit=sit, so_eu=so_eu,
                   total=len(linhas), usinas=sorted({x["usina"] for x in linhas}, key=str.lower),
                   tipos=sorted({x["tipo"] for x in linhas if x["tipo"]}))


@bp.route("/os/<int:numero>")
def os_card(numero):
    """O card da OS (`campo/os_completa.py`), o mesmo do cliente, só leitura: a janela por cima da tela (?parcial=1) e a
    página do link direto. OS de usina que não é dele: "não achamos", sem dizer se existe. Sem o anexo que avalia ou é
    assinado por uma pessoa (a capa da ronda com a nota, a APR e a PT): a OS pode ser de um colega."""
    from ...campo import fracttal
    from ...campo import os_completa as OC
    from ...campo import os_do_cliente as OSC
    uids = _uids()
    c, falhou = None, False
    try:
        if not fracttal.configurado():
            raise RuntimeError("sem a credencial do Fracttal")
        c = OC.ler(numero, uids, visao._Base(), esconder=OC.anexo_pessoal)
    except OC.OSDeOutro:
        pass
    except Exception as e:      # noqa: BLE001 — sem o Fracttal agora, o cartão do banco
        _log.warning("OS %s do técnico: o Fracttal não respondeu (%s)", numero, type(e).__name__)
        o = OSC.os_do_cliente(numero, uids)
        falhou = not o
        c = OC.do_banco(o) if o else None
    rota = "/t/tecnico/os"
    if request.args.get("parcial") == "1":
        return render_template("campo/_os_card.html", c=c, parcial=True, rota_os=rota) if c else ("", 404)
    return render_template("campo/cliente_os.html", torre=TORRE, tela=TORRE.tela("os"), c=c, numero=numero, rota_os=rota,
                           volta=_volta(rota), falhou=falhou), (200 if c else 404)


@bp.route("/os/<int:numero>/justificar", methods=["GET", "POST"])
def os_justificar(numero):
    """Por que a tarefa não foi feita, como no Nexus Field (`justificar.py`): a janela por cima da tela (?parcial=1) ou a página do
    link direto. O administrador no Modo técnico só vê: não justifica no lugar da pessoa."""
    from ...casca import _form_da_casca_ok
    eu, so_ve, volta = _eu(), setor_telas.em_modo_tecnico(), _volta("/t/tecnico/os")
    if request.method == "POST":
        if so_ve:
            abort(403)
        if not _form_da_casca_ok():
            session["vt_just"] = ("erro", "O formulário venceu: abra o Justificar de novo. Nada foi gravado.")
        else:
            aviso = justificar.gravar(visao._Base(), eu, _uids(), numero, request.form)
            if aviso is None:
                abort(404)
            session["vt_just"] = aviso
        return redirect(na_raiz(volta), code=303)
    j = justificar.abrir(visao._Base(), eu["pessoa_id"], _uids(), numero)
    if j is None:
        if request.args.get("parcial") == "1":
            return render_template("tecnico/_justificar.html", j=None, numero=numero), 404
        abort(404)
    so = M.norm(request.args.get("tarefa"))
    escolhidas = [t["nome"] for t in j["tarefas"] if M.norm(t["nome"]) == so] or [t["nome"] for t in j["tarefas"]]
    parcial = request.args.get("parcial") == "1"
    return render_template("tecnico/_justificar.html" if parcial else "tecnico/justificar.html", torre=TORRE, tela=TORRE.tela("os"),
                           j=j, numero=numero, escolhidas=escolhidas, so_ve=so_ve, volta=volta)


@bp.route("/os/<int:numero>/pdf")
def os_pdf(numero):
    from ...campo import os_completa as OC
    try:
        corpo, nome = OC.pdf(numero, _uids(), visao._Base(), esconder=OC.anexo_pessoal)
    except OC.OSDeOutro:
        abort(404)
    except Exception as e:      # noqa: BLE001 — o Fracttal fora: a janela diz que não deu
        _log.warning("PDF da OS %s do técnico: %s", numero, type(e).__name__)
        abort(502)
    return _arquivo(corpo, "application/pdf", nome)


@bp.route("/os/<int:numero>/anexo/<int:i>")
def os_anexo(numero, i):
    from ...campo import os_completa as OC
    try:
        corpo, tipo, nome = OC.anexo(numero, i, _uids(), visao._Base(), esconder=OC.anexo_pessoal)
    except OC.OSDeOutro:
        abort(404)
    except Exception as e:      # noqa: BLE001
        _log.warning("anexo %s da OS %s do técnico: %s", i, numero, type(e).__name__)
        abort(502)
    # a imagem e o PDF abrem na aba; o resto (e o SVG, que roda script) só baixa
    na_aba = (tipo.startswith("image/") and "svg" not in tipo) or tipo == "application/pdf"
    return _arquivo(corpo, tipo, (nome or "anexo")[:80], na_aba, "private, max-age=300")


def _arquivo(corpo, tipo, nome, na_aba=False, guarda="private, no-store") -> Response:
    return Response(corpo, mimetype=tipo, headers={
        "Cache-Control": guarda, "X-Content-Type-Options": "nosniff",
        "Content-Disposition": f"{'inline' if na_aba else 'attachment'}; filename*=UTF-8''{quote(nome)}"})


# ── as usinas ────────────────────────────────────────────────────────────────────────────────────────────────────────
@bp.route("/usinas")
def usinas():
    eu, f = _eu(), dados.Fontes()
    us = f.ler("o tempo real das usinas", lambda: dados.usinas(eu["pessoa_id"], _uids()), None)
    mapa = None
    ver = "mapa" if request.args.get("ver") == "mapa" else "lista"
    if ver == "mapa" and us:
        mapa = f.ler("o mapa", lambda: dados.mapa(us["linhas"]), None)
    return _pagina("usinas", f, us=us, ver=ver, mapa=mapa)


@bp.route("/usinas/<int:usina_id>")
def usina(usina_id):
    if usina_id not in _uids():
        abort(404)
    eu, f = _eu(), dados.Fontes()
    b = f.ler("o cadastro", visao._Base, None)
    u = f.ler("o tempo real das usinas", lambda: dados.usina(usina_id), None)
    o = r = None
    if b is not None and _tem("os"):
        o = f.ler("as OS do Fracttal", lambda: dados.ordens(b, eu["pessoa_id"], {usina_id}, dados.devolvidas(eu["cod"])), None)
    if _tem("rondas"):
        r = f.ler("as rondas", lambda: dados.rondas(eu["pessoa_id"], {usina_id}), None)
    nome = (b.por_id.get(usina_id) or {}).get("nome") if b is not None else (u or {}).get("usina", {}).get("nome")
    return _pagina("usina", f, usina_id=usina_id, nome=nome or f"Usina {usina_id}", u=u, o=o, r=r)


@bp.route("/usinas/<int:usina_id>/hoje")
def hoje_da_usina(usina_id):
    """Os blocos da visão de Usina da Sala, pedidos pela tela depois de aberta: ela não espera a plataforma. Sem a leitura liberada
    lá, 204, e a tela segue sem eles."""
    if usina_id not in _uids():
        abort(404)
    from ...campo import perf_campo
    tr = perf_campo.estado(current_app.config)["tr"].get(usina_id)
    if not tr:
        return "", 204
    try:
        h = UH.montar(UH.ler(current_app.config, usina_id, tr))
    except UH.SemAcesso:
        return "", 204
    except Exception as e:      # noqa: BLE001 — a plataforma fora não derruba a tela
        _log.warning("visão do técnico: a usina %s hoje não carregou (%s: %s)", usina_id, type(e).__name__, str(e)[:160])
        h = None
    return render_template("tecnico/_usina_hoje.html", h=h, os_abre=_tem("os"))


# ── as rondas ────────────────────────────────────────────────────────────────────────────────────────────────────────
@bp.route("/rondas")
def rondas():
    eu, f = _eu(), dados.Fontes()
    """O dashboard das usinas dele (o que abre) e, em `?ver=feitas` ou `minhas`, as rondas feitas, uma a uma. As duas moram
    no mesmo endereço, e a troca é no lugar (campo-rondas.js)."""
    from ..campo import _nivel_do_filtro, _url
    ver = request.args.get("ver") if request.args.get("ver") in ("feitas", "minhas") else ""
    if ver:
        ctx = {"feitas": (f.ler("as rondas", lambda: dados.rondas(eu["pessoa_id"], _uids()), None) or {}).get("feitas")}
    else:
        ctx = f.ler("as rondas", lambda: dados.mural_das_rondas(
            _uids(), request.args.get("faixa", ""), _nivel_do_filtro("sujidade"), _nivel_do_filtro("vegetacao")), None) or {}
    return _pagina("rondas", f, ver=ver, url=_url, mes_nome=setor_telas.nome_do_mes(visao._agora().date().replace(day=1)), **ctx)


def _ronda_ou_404(usina_id: int, chave: str) -> dict:
    if usina_id not in _uids():
        abort(404)
    crua = dados.ronda(usina_id, chave)
    if crua is None:
        abort(404)
    return crua


@bp.route("/rondas/<int:usina_id>/<chave>")
def ronda(usina_id, chave):
    """A ronda na barra lateral: quem fez, o checklist e as fotos. A nota só na ronda da própria pessoa."""
    from ..campo.cliente_tela import _fotos_da_ronda
    crua, pid = _ronda_ou_404(usina_id, chave), _eu()["pessoa_id"]
    # as outras rondas da usina nos 90 dias, da mais nova à mais antiga, para passar de uma à outra na própria barra
    outras = [{"url": url_for("torre_tecnico.ronda", usina_id=usina_id, chave=x["chave"]), "data": x["data"], "ini": x["ini"],
               "esta": x["chave"] == chave} for x in dados.rondas(pid, {usina_id})["feitas"]]
    return render_template("tecnico/_ronda.html", r=dados.ronda_detalhe(crua, pid), os_abre=_tem("os"), outras=outras,
                           fotos=url_for("torre_tecnico.ronda_fotos", usina_id=usina_id, chave=chave)
                           if _fotos_da_ronda(crua) is not None else "")


@bp.route("/rondas/<int:usina_id>/<chave>/fotos")
def ronda_fotos(usina_id, chave):
    from ...campo import ronda_checklist
    from ...campo import ronda_fotos as RF
    from ..campo.cliente_tela import _fotos_da_ronda, _grupos_do_cliente
    alvo, gs, erro = _fotos_da_ronda(_ronda_ou_404(usina_id, chave)), [], ""
    if alvo is not None:
        try:
            gs = _grupos_do_cliente(alvo)       # sem a capa: ela traz a nota de quem fez
            RF.preparar(alvo, ronda_checklist.em_segundo_plano)
        except Exception as e:  # noqa: BLE001 — a fonte das fotos fora: o pedaço diz, a barra tenta de novo
            _log.warning("fotos da ronda do técnico: %s", type(e).__name__)
            gs, erro = [], "As fotos não carregaram agora."
    return render_template("campo/_ronda_fotos.html", os_=None, app=None, grupos=gs, erro=erro,
                           total=sum(len(g["fotos"]) for g in gs),
                           base=url_for("torre_tecnico.ronda", usina_id=usina_id, chave=chave))


@bp.route("/rondas/<int:usina_id>/<chave>/foto/<int:i>")
def ronda_foto(usina_id, chave, i):
    from ...campo import ronda_fotos as RF
    from ..campo.cliente_tela import _fotos_da_ronda, _grupos_do_cliente
    alvo = _fotos_da_ronda(_ronda_ou_404(usina_id, chave))
    if alvo is None:
        abort(404)
    try:
        achou = i in {x["i"] for g in _grupos_do_cliente(alvo) for x in g["fotos"]}
        corpo, mime = (RF.miniatura if request.args.get("mini") else RF.tela)(alvo, i) if achou else (None, "")
    except RF.SemFoto:
        abort(404)
    except Exception as e:      # noqa: BLE001
        _log.warning("foto da ronda do técnico: %s", type(e).__name__)
        abort(502)
    if corpo is None:
        abort(404)
    guarda = "private, max-age=604800, immutable" if request.args.get("v") else "private, max-age=3600"
    return Response(corpo, mimetype=mime, headers={"Cache-Control": guarda, "X-Content-Type-Options": "nosniff"})


# ── a APR e a PT ─────────────────────────────────────────────────────────────────────────────────────────────────────
@bp.route("/seguranca")
def seguranca():
    """Só consulta: nenhum endereço daqui decide uma PT (a decisão é do supervisor, em /t/campo/pt, que o portão barra)."""
    eu, f = _eu(), dados.Fontes()
    b = f.ler("o cadastro", visao._Base, None)
    s = f.ler("as APR e PT", lambda: dados.seguranca(b, eu["pessoa_id"], eu["cod"], _uids()), None) if b else None
    sit = request.args.get("sit") or ""
    sit = sit if s and sit in s["contagens"] else ""
    linhas = [x for x in (s or {}).get("linhas", ()) if not sit or x["sit"] == sit or (sit == "apr" and x["tipo"] == "APR")]
    return _pagina("seguranca", f, s=s, sit=sit, linhas=linhas, aviso=session.pop("vt_aviso", ""))


def _documento(tipo, chave, ativo=""):
    eu = _eu()
    d = dados.documento(visao._Base(), eu["pessoa_id"], eu["cod"], _uids(), tipo, chave, ativo)
    if not d or not d["os"]:
        abort(404)
    return d


def _sem_arquivo(e) -> Response:
    from ...campo import pt_fracttal
    session["vt_aviso"] = (f"Sem PDF: {e}." if isinstance(e, pt_fracttal.SemArquivo)
                           else "O PDF não veio do Fracttal agora. Tente de novo em instantes.")
    return redirect(url_for("torre_tecnico.seguranca"), code=303)


@bp.route("/seguranca/pt/<numero>.pdf")
def pt_pdf(numero):
    from ...campo import pt_fracttal
    d = _documento("PT", numero, request.args.get("ativo") or "")
    try:
        return _arquivo(pt_fracttal.pdf(d["os"], d["numero"]), "application/pdf", f"{d['numero']}.pdf")
    except Exception as e:      # noqa: BLE001
        return _sem_arquivo(e)


@bp.route("/seguranca/apr/<codigo>.pdf")
def apr_pdf(codigo):
    from ...campo import pt_fracttal
    d = _documento("APR", codigo)
    try:
        corpo, nome = pt_fracttal.apr_pdf(d["os"], d["quando"], exata=True)
    except Exception as e:      # noqa: BLE001
        return _sem_arquivo(e)
    return _arquivo(corpo, "application/pdf", (re.sub(r"[^A-Za-z0-9._ -]+", "", nome).strip().replace(" ", "-") or "APR") + ".pdf")


# ── os pontos ────────────────────────────────────────────────────────────────────────────────────────────────────────
@bp.route("/pontos")
def pontos():
    eu, f = _eu(), dados.Fontes()
    p = f.ler("os pontos", lambda: dados.pontos(eu["pessoa_id"], eu["cod"], request.args.get("mes") or ""), None)
    return _pagina("pontos", f, p_=p, ia=assistente.ligado(current_app.config), sugestoes=assistente.SUGESTOES,
                   max_pergunta=assistente.MAX_PERGUNTA)


@bp.route("/pontos/perguntar", methods=["POST"])
def pontos_perguntar():
    from ...auth.origem import de_outro_site
    if de_outro_site():
        return jsonify(ok=False, erro="Pedido de outro site."), 403
    # no Modo técnico quem pergunta é o administrador, conferindo o assistente: o registro leva o código dele
    quem = codigo_da_pessoa(current_app.config.get("NEXUS_PESSOA_HMAC"), (session.get("usuario") or {}).get("email"))
    corpo, status = assistente.perguntar(_eu(), request.get_json(silent=True) or {}, quem or "")
    resp = jsonify(corpo)
    resp.headers["Cache-Control"] = "no-store"
    return resp, status


@bp.route("/pontos/sugerir", methods=["POST"])
def pontos_sugerir():
    """A dúvida que o assistente não resolveu vira uma sugestão da própria pessoa, a mesma da tela Sugestões."""
    from ...auth.origem import de_outro_site
    if de_outro_site():
        return jsonify(ok=False, erro="Pedido de outro site."), 403
    if setor_telas.em_modo_tecnico():
        return jsonify(ok=False, erro="No modo técnico nada é enviado."), 403
    corpo, status = assistente.sugerir(session.get("usuario"), request.get_json(silent=True) or {})
    return jsonify(corpo), status


# ── a Caixa de entrada ───────────────────────────────────────────────────────────────────────────────────────────────
@bp.route("/caixa")
def caixa_de_entrada():
    f = dados.Fontes()
    ds = f.ler("a Caixa de entrada", lambda: caixa.minhas(_eu()["cod"]), None)
    fechadas = request.args.get("ver") == "respondidas"
    lista = [d for d in ds or () if d["fechada"] == fechadas]
    sel = next((d for d in ds or () if d["demanda_id"] == request.args.get("d")), None)
    if sel and sel["fechada"] != fechadas:
        fechadas, lista = sel["fechada"], [d for d in ds if d["fechada"] == sel["fechada"]]
    return _pagina("caixa", f, ds=ds, lista=lista, sel=sel or (lista[0] if lista else None), escolheu=bool(sel), fechadas=fechadas,
                   contas=(sum(1 for d in ds or () if not d["fechada"]), sum(1 for d in ds or () if d["fechada"])),
                   so_ve=setor_telas.em_modo_tecnico(), aviso=session.pop("vt_caixa", None), novo_evento=caixa.novo_evento(),
                   passo_max=caixa.PASSO_MAX)


@bp.route("/caixa/<demanda_id>/passo", methods=["POST"])
def caixa_passo(demanda_id):
    """Colocar em análise, pedir informação ou responder: a mesma gravação da Caixa de entrada, com quem recebeu conferido
    lá. O administrador no Modo técnico só vê: não responde no lugar da pessoa."""
    from ...casca import _form_da_casca_ok
    caixa.uma_ou_404(_eu()["cod"], demanda_id)
    destino = url_for("torre_tecnico.caixa_de_entrada", d=demanda_id)
    if setor_telas.em_modo_tecnico():
        abort(403)
    if not _form_da_casca_ok():
        session["vt_caixa"] = ("erro", "O formulário venceu: abra a demanda de novo. Nada foi gravado.")
    else:
        session["vt_caixa"] = caixa.passo(demanda_id, request.form, session.get("usuario"))
    return redirect(destino, code=303)


@bp.route("/caixa/<demanda_id>/anexo/<int:n>")
def caixa_anexo(demanda_id, n):
    from ...casca import sugestoes as SUG
    from ...comando import demandas as D
    caixa.uma_ou_404(_eu()["cod"], demanda_id)
    achado = D.arquivo(demanda_id, n)
    if not achado:
        abort(404)
    caminho, a = achado
    return send_file(caminho, mimetype=SUG.tipo_servido(caminho.name), as_attachment=not SUG.eh_imagem(caminho.name),
                     download_name=a.get("nome") or caminho.name)
