"""O link da OS da zeladoria para o terceiro (06/12/2026; reunião "Zeladoria - Nexus" de 25/11/2026; desenho em
`docs/superpowers/specs/2026-12-06-osg-zeladoria-design.md`).

O terceiro não tem conta (Levi, 06/12/2026: "Terceiro, pelo link"). O HEAD da zeladoria manda pelo WhatsApp o link da OS
(`/t/sso/os/<número>/<selo>`, o selo um HMAC do número: nada guardado, outro número não abre); quem abre informa o CPF, que
o Nexus confere com a integração aprovada (`iv_presencas`), ou com a liberação da Grid por até 7 dias ("Bloqueia com
liberação"). Daí em diante o passe (30 dias, no aparelho) diz a OS e o CPF como código, e a página manda a APR do dia, o
EPI, o RDO e a justificativa do dia sem atividade, gravados nos livros do SSO pelo mesmo gravador e com a mesma cifra do
site. As regras (o dia da APR, a janela do RDO, os dias) são do `osg.py`; aqui só o pedido e a gravação.

Rotas públicas conscientes (`api.PUBLICAS` e `auth.ROTAS_PUBLICAS`, o teste cobra). Toda resposta de erro é
`{"erro": "<frase para o terceiro>"}`: a página mostra a frase e guarda o que foi digitado até o envio dar certo.
"""
from __future__ import annotations

import functools
import hashlib
import logging
import uuid
from datetime import date, datetime

from flask import abort, current_app, jsonify, render_template, request
from itsdangerous import BadSignature, URLSafeTimedSerializer

from ..prefixo import na_raiz
from . import api, limite, osg
from . import arquivos as A
from . import gravacao as G
from . import tabelas as T
from .api import _rota
from .esquema import Recusa
from .regras import _do_fornecedor

log = logging.getLogger(__name__)

PASSE_S = 30 * 24 * 3600          # o terceiro entra uma vez com o CPF e segue a OS inteira sem digitar de novo
CABECALHO = "X-OSG-Passe"
TEXTO_MAX = 500
FOTO_MAX = 20 * 1024 * 1024
# o serviço do diário do site tem três chaves (`diario-opcoes.js`); fora delas, o texto do Radar
SERVICO_DIARIO = {"rocagem": "rocagem", "limpeza_modulos": "lavagem", "poda_quimica": "poda"}
GUARDADO = " O que foi digitado fica guardado neste celular."


# ── o que as outras partes usam ─────────────────────────────────────────────────────────────────────────────────────
def _agora() -> datetime:
    return datetime.now(osg.BRT)


def _chave() -> str:
    return hashlib.sha256(("nexus:sso:osg|" + str(current_app.secret_key or "")).encode()).hexdigest()


def selo_de(numero) -> str:
    return osg.selo(_chave(), osg.so_digitos(numero))


def cpf_hmac_de(cpf) -> str:
    return osg.cpf_hmac(_chave(), cpf)


def link_de(numero) -> str:
    """O link da OS como o terceiro abre (o endereço público, nunca o interno do proxy)."""
    n = osg.so_digitos(numero)
    return api.endereco_publico() + na_raiz(f"/t/sso/os/{n}/{selo_de(n)}")


def _radar() -> dict:
    """As abas do Radar (a OS do fornecedor); nos testes, trocado por um Radar falso."""
    from ..zeladoria import leitura as ZL
    return ZL.estado(current_app.config)["abas"]


# ── o pedido ────────────────────────────────────────────────────────────────────────────────────────────────────────
class _Pare(Exception):
    def __init__(self, resposta):
        super().__init__("pare")
        self.resposta = resposta


def _erro(msg: str, status: int = 400, **mais):
    return jsonify(erro=msg, **mais), status


def _respostas(f):
    @functools.wraps(f)
    def envolta(*a, **kw):
        try:
            return f(*a, **kw)
        except _Pare as p:
            return p.resposta
    return envolta


def _passe_serializador():
    return URLSafeTimedSerializer(current_app.secret_key, salt="sso-osg")


def _ler_passe(numero: str) -> dict:
    try:
        d = _passe_serializador().loads(request.headers.get(CABECALHO) or "", max_age=PASSE_S)
    except BadSignature:
        raise _Pare(_erro("Entre de novo com o CPF.", 401)) from None
    if not isinstance(d, dict) or d.get("n") != numero:
        raise _Pare(_erro("Este acesso é de outra OS. Entre de novo com o CPF.", 403))
    return d


def _ainda_pode(g, p: dict, reg: dict, hoje: date) -> bool:
    """A presença aprovada que deu o passe segue aprovada, ou a liberação ainda vale (a de 7 dias vence)."""
    if p.get("p"):
        pres = next((x for x in g.estado["abas"].get("iv_presencas") or [] if str(x.get("id")) == p["p"]), None)
        if pres and pres.get("status_aprovacao") == "aprovado":
            return True
    return osg.cpf_liberado(reg["eventos"], p["n"], p.get("c"), hoje) is not None


def _contexto(numero: str, selo: str, *, passe: bool = True, envio: bool = False):
    """(g, os, passe, registros). Para no 1º problema, com a resposta pronta."""
    if not osg.selo_confere(_chave(), numero, selo):
        abort(404)
    if request.method == "POST" and not api._origem_ok():
        raise _Pare(_erro("pedido de outro site", 403))
    p = _ler_passe(numero) if passe else None
    if envio:
        request.max_content_length = api.MAX_JSON_FORNECEDOR
        ip, tamanho = api._ip(), request.content_length or 0
        if (limite.passou(ip, "envio_bytes", tamanho) or limite.passou(limite.TODOS, "todos_envio_bytes", tamanho)
                or limite.passou(ip, "envio")):
            raise _Pare(_erro("Muitos envios agora. Tente de novo mais tarde." + GUARDADO, 429))
    elif limite.passou(api._ip(), "consulta"):
        raise _Pare(_erro("Muitas consultas agora. Tente de novo mais tarde.", 429))
    try:
        g = G.do_app(current_app.config)
    except G.ForaDoAr as e:
        raise _Pare(_erro(str(e) + "." + GUARDADO, 503)) from None
    try:
        radar = _radar()
    except Exception:  # noqa: BLE001 — o banco fora ou a cópia do Radar incompleta: o mesmo 503, com o motivo no log
        log.warning("osg: a leitura do Radar falhou", exc_info=True)
        raise _Pare(_erro("Não deu para ler as OS da zeladoria agora. Tente de novo em 1 minuto." + GUARDADO, 503)) from None
    o = osg.os_do_radar(radar, numero)
    if o is None:
        raise _Pare(_erro("Esta OS não está no Radar da zeladoria. Fale com a Grid Co.", 404))
    reg = osg.registros(g.estado["abas"], numero)
    if p is not None and not _ainda_pode(g, p, reg, _agora().date()):
        raise _Pare(_erro("O seu acesso a esta OS acabou (a liberação venceu ou a integração deixou de valer). "
                          "Fale com a Grid Co.", 403))
    return g, o, p, reg


def _corpo() -> dict:
    c = request.get_json(silent=True)
    if not isinstance(c, dict):
        raise _Pare(_erro("Pedido inválido. Abra o link de novo." + GUARDADO))
    return c


def _dia(v) -> date:
    try:
        return date.fromisoformat(str(v or "")[:10])
    except ValueError:
        raise _Pare(_erro("Data inválida.")) from None


def _uuid(v) -> str:
    try:
        return str(uuid.UUID(str(v)))
    except (ValueError, TypeError):
        return str(uuid.uuid4())


def _txt(v, teto: int = TEXTO_MAX) -> str | None:
    t = " ".join(str(v or "").split())[:teto]
    return t or None


def _aberta(o: dict) -> None:
    if not o["aberta"]:
        raise _Pare(_erro("A OS fechou no Radar e não recebe mais envios. Fale com a Grid Co." + GUARDADO, 409))


def _gravar(g, numero: str, aba: str, linhas: list):
    """Grava no estado e no diário do SSO (o lote leva ao banco); a recusa do esquema volta como frase."""
    try:
        g.aplicar([{"op": "insert", "aba": aba, "linhas": linhas, "filtros": []}],
                  {"email": f"osg:{numero}", "status": "aprovado"}, g.estado["versao"])
    except Recusa as e:
        raise _Pare(_erro(str(e))) from None
    except OSError:
        log.exception("osg: o diário da gravação não gravou")
        raise _Pare(_erro("O Nexus não conseguiu guardar agora. Tente de novo em instantes." + GUARDADO, 503)) from None
    return jsonify(ok=True)


def _ja_existe(g, aba: str, lid: str, numero: str) -> bool:
    """O reenvio do mesmo formulário (a rede caiu depois de gravar) não duplica: o mesmo id é o mesmo envio."""
    l = g.linha(aba, lid)
    if l is None:
        return False
    if osg.so_digitos(l.get("os_link")) != numero:
        raise _Pare(_erro("Este envio já existe em outra OS."))
    return True


def _fornecedor(g, aba: str, linha: dict) -> dict:
    try:
        return _do_fornecedor(g.estado, aba, linha, api.hosts_do_nexus())
    except Recusa as e:
        raise _Pare(_erro(str(e))) from None


def _data_do_arquivo(url) -> str | None:
    """A data em que a foto foi tirada, lida do arquivo que o terceiro acabou de enviar ao disco do SSO."""
    m = A.URL.match(str(url or ""))
    if not m:
        return None
    try:
        alvo = A.arquivo(current_app.config, m.group("bucket"), m.group("caminho"))
        if not alvo.is_file() or alvo.stat().st_size > FOTO_MAX:
            return None
        d = osg.data_da_foto(alvo.read_bytes())
    except (A.Recusado, OSError):
        return None
    return d.isoformat() if d else None


# ── as rotas ────────────────────────────────────────────────────────────────────────────────────────────────────────
@_rota("/os/<numero>/<selo>", methods=["GET"])
def osg_pagina(numero, selo):
    if not osg.selo_confere(_chave(), numero, selo):
        abort(404)
    return render_template("sso/osg.html", numero=numero, selo=selo, integracao=api.origens()[0],
                           motivos=T.MOTIVOS)


@_rota("/os/<numero>/<selo>/entrar", methods=["POST"])
@_respostas
def osg_entrar(numero, selo):
    g, o, _p, reg = _contexto(numero, selo, passe=False)
    corpo = _corpo()
    cpf = osg.so_digitos(corpo.get("cpf"))
    if len(cpf) != 11:
        return _erro("Digite o CPF com os 11 números.")
    pres = osg.presenca_aprovada(g.estado["abas"], cpf)
    h = cpf_hmac_de(cpf)
    lib = osg.cpf_liberado(reg["eventos"], numero, h, _agora().date())
    if not pres and not lib:
        return _erro("Para entrar, a integração de segurança precisa estar aprovada. Faça a integração no site do SSO; "
                     "se já fez, peça à Grid Co. a aprovação ou a liberação do seu CPF.", 403,
                     integracao=api.origens()[0])
    nome = _txt(pres.get("nome_completo"), 120) if pres else _txt(corpo.get("nome"), 120)
    if not nome:
        return _erro("Diga o seu nome completo para entrar.")
    passe = _passe_serializador().dumps({"n": numero, "c": h, "nome": nome, "p": str(pres["id"]) if pres else None})
    ate = osg._data(lib.get("ate")) if lib and not pres else None
    return jsonify(passe=passe, nome=nome, liberado_ate=ate.isoformat() if ate else None)


def _serial(x: dict) -> dict:
    return {"data": x["data"].isoformat(), "util": x["util"], "estado": x["estado"], "hoje": x["hoje"],
            "apr": x["apr"], "rdo": x["rdo"], "epi": x["epi"], "motivo": x["motivo"],
            "motivo_rotulo": T.MOTIVOS.get(x["motivo"]) if x["motivo"] else None, "liberada": x["liberada"],
            "depois": x["depois"], "pelo_site": x["pelo_site"], "foto_outro_dia": x["foto_outro_dia"],
            "avanco_pct": x["avanco_pct"]}


@_rota("/os/<numero>/<selo>/dia", methods=["GET"])
@_respostas
def osg_dia(numero, selo):
    """O dia de hoje e os anteriores da OS, sem nome de ninguém (nem de quem assinou)."""
    _g, o, _p, reg = _contexto(numero, selo)
    hoje = _agora().date()
    ds = osg.dias(o, reg["apr"], reg["rdo"], reg["epi"], reg["eventos"], hoje)
    c = osg.contagens(ds, reg["eventos"])
    servico = osg.servico_epi(o["servico"])
    abertos = sorted(d for d in reg["dias_apr"] if d not in reg["dias_rdo"] and 0 <= (hoje - d).days <= osg.JANELA_DIAS)
    return jsonify(
        os={"numero": o["numero"], "usina": o["usina"], "servico": o["servico"], "empresa": o["empresa"],
            "aberta": o["aberta"]},
        hoje=hoje.isoformat(), dias=[_serial(x) for x in ds[-14:]], epi_servico=servico,
        epi_pendente=bool(servico) and not reg["epi"], apr_hoje=hoje in reg["dias_apr"],
        rdo_hoje=hoje in reg["dias_rdo"], justificado_hoje=hoje in reg["dias_justificados"],
        liberadas=sorted(d.isoformat() for d in reg["liberadas"]), rdo_abertos=[d.isoformat() for d in abertos],
        contagens={k: (v.isoformat() if isinstance(v, date) else v) for k, v in c.items()})


@_rota("/os/<numero>/<selo>/apr", methods=["POST"])
@_respostas
def osg_apr(numero, selo):
    g, o, p, _reg = _contexto(numero, selo, envio=True)
    corpo = _corpo()
    linha = corpo.get("linha")
    if not isinstance(linha, dict):
        return _erro("Pedido inválido." + GUARDADO)
    with g._trava:
        _aberta(o)
        lid = _uuid(linha.get("id"))
        if _ja_existe(g, "apr_submissoes", lid, numero):
            return jsonify(ok=True)
        reg = osg.registros(g.estado["abas"], numero)
        data = _dia(corpo.get("data"))
        recusa = osg.apr_recusa(data, corpo.get("aberta_em"), _agora(), reg["liberadas"])
        if recusa:
            return _erro(recusa)
        if not _txt(linha.get("descricao_tarefa")):
            return _erro("Descreva a tarefa.")
        assinaturas = [a for a in linha.get("assinaturas") or [] if isinstance(a, dict)
                       and _txt(a.get("nome"), 120) and str(a.get("assinatura_base64") or "").startswith("data:image/")]
        if not assinaturas:
            return _erro("Cada pessoa da equipe assina com nome e traço. Adicione ao menos uma assinatura.")
        nova = {"id": lid, "usina": o["usina"], "numero_os": numero, "data_liberacao": data.isoformat(),
                "empresa_contratada": o["empresa"], "responsavel": p["nome"],
                "descricao_tarefa": _txt(linha.get("descricao_tarefa"), 2000),
                "atividades": [str(x) for x in linha.get("atividades") or []][:50],
                "instalacoes_desenergizadas": [str(x) for x in linha.get("instalacoes_desenergizadas") or []][:20],
                "epis": [str(x) for x in linha.get("epis") or []][:50],
                "riscos": linha.get("riscos") if isinstance(linha.get("riscos"), dict) else {},
                "assinaturas": [{"nome": _txt(a["nome"], 120), "assinatura_base64": a["assinatura_base64"]}
                                for a in assinaturas],
                "assinaturas_urls": [], "observacoes": _txt(linha.get("observacoes"), 2000),
                "desvios_urls": [str(u) for u in linha.get("desvios_urls") or []][:20]}
        nova = _fornecedor(g, "apr_submissoes", nova)
        nova.update(os_link=numero, aberta_em=osg._instante(corpo.get("aberta_em")).isoformat())
        return _gravar(g, numero, "apr_submissoes", [nova])


@_rota("/os/<numero>/<selo>/epi", methods=["POST"])
@_respostas
def osg_epi(numero, selo):
    g, o, _p, _reg = _contexto(numero, selo, envio=True)
    corpo = _corpo()
    servico = osg.servico_epi(o["servico"])
    if not servico:
        return _erro("O serviço desta OS não tem checklist de EPI.")
    linhas = corpo.get("linhas")
    if not isinstance(linhas, list) or not 1 <= len(linhas) <= 20:
        return _erro("Mande de 1 a 20 colaboradores por vez." + GUARDADO)
    with g._trava:
        _aberta(o)
        data = _dia(corpo.get("data"))
        recusa = osg.apr_recusa(data, corpo.get("aberta_em"), _agora(), set(), o_que="O EPI")
        if recusa:
            return _erro(recusa)
        novas = []
        for l in linhas:
            if not isinstance(l, dict):
                return _erro("Pedido inválido." + GUARDADO)
            lid = _uuid(l.get("id"))
            if _ja_existe(g, "epi_submissoes", lid, numero):
                continue
            colaborador = _txt(l.get("colaborador"), 120)
            if not colaborador:
                return _erro("Informe o nome de cada colaborador.")
            if not str(l.get("assinatura") or "").startswith("data:image/"):
                return _erro(f"Falta a assinatura de {colaborador}.")
            itens = [i for i in l.get("itens") or [] if isinstance(i, dict)][:40]
            nova = _fornecedor(g, "epi_submissoes", {
                "id": lid, "servico": servico, "empresa": o["empresa"], "colaborador": colaborador,
                "data": data.isoformat(), "itens": itens, "assinatura": l["assinatura"],
                "pendencias": sum(1 for i in itens if i.get("status") == "nao_possui")})
            nova["os_link"] = numero
            novas.append(nova)
        if not novas:
            return jsonify(ok=True)
        return _gravar(g, numero, "epi_submissoes", novas)


@_rota("/os/<numero>/<selo>/rdo", methods=["POST"])
@_respostas
def osg_rdo(numero, selo):
    g, o, p, _reg = _contexto(numero, selo, envio=True)
    corpo = _corpo()
    linha = corpo.get("linha")
    if not isinstance(linha, dict):
        return _erro("Pedido inválido." + GUARDADO)
    with g._trava:
        _aberta(o)
        lid = _uuid(linha.get("id"))
        if _ja_existe(g, "diario_registros", lid, numero):
            return jsonify(ok=True)
        reg = osg.registros(g.estado["abas"], numero)
        data = _dia(corpo.get("data"))
        recusa = osg.rdo_recusa(data, _agora().date(), reg["dias_apr"], reg["dias_rdo"])
        if recusa:
            return _erro(recusa)
        fotos = [f for f in linha.get("fotos") or [] if isinstance(f, dict) and f.get("url")][:30]
        videos = [v for v in linha.get("videos") or [] if isinstance(v, dict) and v.get("url")][:10]
        if not fotos:
            return _erro("Anexe ao menos uma foto do andamento do dia.")
        pct = linha.get("avanco_pct")
        if pct in (None, ""):
            pct = None
        else:
            try:
                pct = int(pct)
            except (TypeError, ValueError):
                pct = -1
            if not 0 <= pct <= 100:
                return _erro("O avanço é um número de 0 a 100.")

        def arq(f):
            return {"name": _txt(f.get("name"), 200), "url": str(f["url"]), "path": _txt(f.get("path"), 300)}
        nova = _fornecedor(g, "diario_registros", {
            "id": lid, "usina": o["usina"], "data": data.isoformat(),
            "servico": SERVICO_DIARIO.get(osg.servico_epi(o["servico"]) or "") or o["servico"] or "outro",
            "empresa": o["empresa"], "responsavel": p["nome"], "observacao": _txt(linha.get("observacao"), 2000),
            "fotos": [arq(f) for f in fotos], "videos": [arq(v) for v in videos],
            "avanco": _txt(linha.get("avanco")), "avanco_pct": pct, "pendencias": _txt(linha.get("pendencias"), 2000)})
        nova.update(os_link=numero, fotos_datas=[_data_do_arquivo(f["url"]) for f in nova["fotos"]])
        return _gravar(g, numero, "diario_registros", [nova])


@_rota("/os/<numero>/<selo>/justificar", methods=["POST"])
@_respostas
def osg_justificar(numero, selo):
    g, o, p, _reg = _contexto(numero, selo, envio=True)
    corpo = _corpo()
    motivo = corpo.get("motivo")
    if motivo not in T.MOTIVOS:
        return _erro("Escolha o motivo da lista.")
    texto = _txt(corpo.get("texto"))
    if motivo == "outro" and not texto:
        return _erro("Conte o motivo no texto.")
    with g._trava:
        _aberta(o)
        reg = osg.registros(g.estado["abas"], numero)
        data = _dia(corpo.get("data"))
        recusa = osg.justificativa_recusa(data, _agora().date(), reg["dias_apr"], reg["dias_justificados"])
        if recusa:
            return _erro(recusa)
        return _gravar(g, numero, T.ABA_OSG, [{"os_link": numero, "data": data.isoformat(), "evento": "justificativa",
                                                "motivo": motivo, "texto": texto, "por": p["c"]}])
