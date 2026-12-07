"""O link da OS da zeladoria para o terceiro (06/12/2026; reunião "Zeladoria - Nexus" de 25/11/2026; desenho em
`docs/superpowers/specs/2026-12-06-osg-zeladoria-design.md`).

O link da OS (`/t/sso/os/<número>/<selo>`, o selo um HMAC do número: nada guardado, outro número não abre) abre com a
conta da empresa terceira (07/12/2026, `contas.py`; o CPF de 06/12 saiu: "o jeito que tá aí com o CPF não dá certo
não"). O passe da conta (30 dias, no aparelho) vale para todas as OS da empresa, e a cada pedido o Nexus confere que a
conta segue ativa, com a mesma senha, e que a OS é da empresa (pelo nome do fornecedor no Radar). A página manda a APR do
dia (só quem tem a integração aprovada assina: "Pro cara fazer a APR ele tem que fazer a integração"), o EPI, o RDO e a
justificativa do dia sem atividade, gravados nos livros do SSO pelo mesmo gravador e com a mesma cifra do site. As
regras (o dia da APR, a janela do RDO, os dias) são do `osg.py`; aqui só o pedido e a gravação.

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
from itsdangerous import URLSafeTimedSerializer

from ..prefixo import na_raiz
from . import api, limite, osg
from . import checklist as K
from . import contas as C
from . import servicos as S
from . import arquivos as A
from . import gravacao as G
from . import tabelas as T
from .api import _rota
from .esquema import Recusa
from .regras import _do_fornecedor

log = logging.getLogger(__name__)

CABECALHO = "X-OSG-Passe"
TEXTO_MAX = 500
FOTO_MAX = 20 * 1024 * 1024
# o serviço do diário do site tem três chaves (`diario-opcoes.js`); fora delas, o texto do Radar
SERVICO_DIARIO = {"rocagem": "rocagem", "limpeza_modulos": "lavagem", "poda_quimica": "poda"}
GUARDADO = " O que foi digitado fica guardado neste celular."
# o RDO pede de 5 a 10 fotos, como o Diário de Obra do SSO (Levi, 07/12/2026: "Diário com 5 a 10 fotos, igual ao SSO")
RDO_FOTOS = (5, 10)


# ── o que as outras partes usam ─────────────────────────────────────────────────────────────────────────────────────
def _agora() -> datetime:
    return datetime.now(osg.BRT)


def _chave() -> str:
    return hashlib.sha256(("nexus:sso:osg|" + str(current_app.secret_key or "")).encode()).hexdigest()


def selo_de(numero) -> str:
    return osg.selo(_chave(), osg.chave_os(numero))


def link_de(numero) -> str:
    """O link da OS ou do serviço (S<n>) como o terceiro abre (o endereço público, nunca o interno do proxy)."""
    n = osg.chave_os(numero)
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
    """O serializador do passe do CPF de 06/12/2026, que deixou de valer (o teste prova que o passe velho volta 401)."""
    return URLSafeTimedSerializer(current_app.secret_key, salt="sso-osg")


OUTRA_EMPRESA = "Esta OS é de outra empresa. Entre com a conta da empresa que faz a OS."


def _conta_do_passe(g) -> dict:
    try:
        return C.ler_passe(g.estado["abas"], request.headers.get(CABECALHO))
    except C.Invalido as e:
        raise _Pare(_erro(e.frase, e.status)) from None


def _entrar_conta(g) -> dict:
    """Usuário e senha da conta da empresa (o link da OS e a lista das OS). Só a senha errada conta no teto por IP."""
    corpo = _corpo()
    usuario, senha = corpo.get("usuario"), corpo.get("senha")
    if not str(usuario or "").strip() or not senha:
        raise _Pare(_erro("Entre com o usuário e a senha da empresa."))
    ip = api._ip()
    if limite.cheio(ip, "entrar") or limite.cheio(limite.TODOS, "todos_entrar"):
        raise _Pare(_erro("Muitas tentativas de entrar agora. Espere uma hora ou peça um link novo à zeladoria da "
                          "Grid Co.", 429))
    try:
        return C.entrar(g.estado["abas"], usuario, senha)
    except C.Invalido as e:
        if e.status == 401:
            limite.passou(ip, "entrar")
            limite.passou(limite.TODOS, "todos_entrar")
        raise _Pare(_erro(e.frase, e.status)) from None


def _gravador():
    try:
        return G.do_app(current_app.config)
    except G.ForaDoAr as e:
        raise _Pare(_erro(str(e) + "." + GUARDADO, 503)) from None


def _ler_radar() -> dict:
    try:
        return _radar()
    except Exception:  # noqa: BLE001 — o banco fora ou a cópia do Radar incompleta: o mesmo 503, com o motivo no log
        log.warning("osg: a leitura do Radar falhou", exc_info=True)
        raise _Pare(_erro("Não deu para ler as OS da zeladoria agora. Tente de novo em 1 minuto." + GUARDADO, 503)) from None


def _contexto(numero: str, selo: str, *, passe: bool = True, envio: bool = False):
    """(g, os, conta, registros). Para no 1º problema, com a resposta pronta."""
    if not osg.selo_confere(_chave(), numero, selo):
        abort(404)
    if request.method == "POST" and not api._origem_ok():
        raise _Pare(_erro("pedido de outro site", 403))
    if envio:
        request.max_content_length = api.MAX_JSON_FORNECEDOR
        ip, tamanho = api._ip(), request.content_length or 0
        if (limite.passou(ip, "envio_bytes", tamanho) or limite.passou(limite.TODOS, "todos_envio_bytes", tamanho)
                or limite.passou(ip, "envio")):
            raise _Pare(_erro("Muitos envios agora. Tente de novo mais tarde." + GUARDADO, 429))
    elif limite.passou(api._ip(), "consulta"):
        raise _Pare(_erro("Muitas consultas agora. Tente de novo mais tarde.", 429))
    g = _gravador()
    c = _conta_do_passe(g) if passe else None
    radar = _ler_radar()
    o = osg.trabalho(radar, g.estado["abas"], numero)
    if o is None:
        raise _Pare(_erro("Este serviço não existe mais. Fale com a zeladoria da Grid Co." if osg.eh_servico(numero)
                          else "Esta OS não está no Radar da zeladoria. Fale com a Grid Co.", 404))
    if c is not None and not C.os_da_conta(c, radar, o):
        raise _Pare(_erro(OUTRA_EMPRESA, 403))
    return g, o, c, osg.registros(g.estado["abas"], numero)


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


def _aberta(o: dict, data: date | None = None) -> None:
    """Recebe envios? E o dia do envio não vem antes do início do serviço (o período combinado com a zeladoria)."""
    if not o["aberta"]:
        if o.get("tipo") == "servico":
            frase = ("O serviço foi finalizado e está com a zeladoria." if o["status"] == "finalizado"
                     else f"O serviço está {o['status_nome'].lower()} e não recebe mais envios.")
            raise _Pare(_erro(frase + " Fale com a zeladoria da Grid Co." + GUARDADO, 409))
        raise _Pare(_erro("A OS fechou no Radar e não recebe mais envios. Fale com a Grid Co." + GUARDADO, 409))
    if data and o.get("tipo") == "servico" and o.get("inicio") and data < o["inicio"]:
        raise _Pare(_erro(f"O serviço começa em {o['inicio']:%d/%m}. Para trabalhar antes, peça à zeladoria para "
                          "mudar o início." + GUARDADO, 409))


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
    if osg.chave_os(l.get("os_link")) != numero:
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
    g, o, _c, _reg = _contexto(numero, selo, passe=False)
    c = _entrar_conta(g)
    radar = _ler_radar()
    if not C.os_da_conta(c, radar, o):
        return _erro(OUTRA_EMPRESA, 403)
    return jsonify(passe=C.passe_de(c), empresa=C.empresa_atual(c, radar))


def _serial(x: dict) -> dict:
    return {"data": x["data"].isoformat(), "util": x["util"], "estado": x["estado"], "hoje": x["hoje"],
            "apr": x["apr"], "rdo": x["rdo"], "epi": x["epi"], "motivo": x["motivo"],
            "motivo_rotulo": T.MOTIVOS.get(x["motivo"]) if x["motivo"] else None, "liberada": x["liberada"],
            "depois": x["depois"], "pelo_site": x["pelo_site"], "foto_outro_dia": x["foto_outro_dia"],
            "avanco_pct": x["avanco_pct"]}


@_rota("/os/<numero>/<selo>/dia", methods=["GET"])
@_respostas
def osg_dia(numero, selo):
    """O dia de hoje e os anteriores da OS, sem nome de quem assinou; a `equipe` (a sugestão de quem assina a APR) são os
    nomes com a integração aprovada da empresa da OS, que a conta já mostrou ser a dela."""
    g, o, _c, reg = _contexto(numero, selo)
    hoje = _agora().date()
    ds = osg.dias(o, reg["apr"], reg["rdo"], reg["epi"], reg["eventos"], hoje)
    c = osg.contagens(ds, reg["eventos"])
    servico = osg.servico_epi(o["servico"])
    abertos = sorted(d for d in reg["dias_apr"] if d not in reg["dias_rdo"] and 0 <= (hoje - d).days <= osg.JANELA_DIAS)
    extra = {}
    if o.get("tipo") == "servico":
        extra = {"status": o["status"], "status_nome": o["status_nome"], "descricao": o["descricao"],
                 "inicio": o["inicio"].isoformat() if o["inicio"] else None,
                 "fim": o["fim"].isoformat() if o["fim"] else None, "devolvido_motivo": o["devolvido_motivo"],
                 "pendencias": S.pendencias(ds), "tem_dia_completo": any(x["estado"] == "verde" for x in ds),
                 "checklist": _checklist_do_link(o.get("checklist"))}
    return jsonify(
        os={"numero": o["numero"], "rotulo": o["rotulo"], "tipo": o["tipo"], "usina": o["usina"],
            "servico": o["servico"], "empresa": o["empresa"], "aberta": o["aberta"], **extra},
        hoje=hoje.isoformat(), dias=[_serial(x) for x in ds[-14:]], epi_servico=servico,
        epi_pendente=bool(servico) and not reg["epi"], apr_hoje=hoje in reg["dias_apr"],
        rdo_hoje=hoje in reg["dias_rdo"], justificado_hoje=hoje in reg["dias_justificados"],
        liberadas=sorted(d.isoformat() for d in reg["liberadas"]), rdo_abertos=[d.isoformat() for d in abertos],
        contagens={k: (v.isoformat() if isinstance(v, date) else v) for k, v in c.items()},
        equipe=C.equipe(g.estado["abas"], o["empresa"]))


def _checklist_do_link(ck: dict | None) -> dict | None:
    """O checklist para a página do terceiro: os itens e, das respostas já enviadas, o valor e quantas fotos (a foto
    guardada só abre com o link assinado da Gestão)."""
    if not ck:
        return None
    resp = {i: {"valor": r.get("valor") or "", "fotos": len(r.get("fotos") or [])}
            for i, r in (ck.get("respostas") or {}).items()}
    return {"nome": ck.get("nome") or "", "itens": ck.get("itens") or [], "respostas": resp,
            "inicial_em": ck.get("inicial_em"), "final_em": ck.get("final_em"), "precisa_inicial": K.precisa_inicial(ck),
            "fotos_max": K.FOTOS_MAX}


def _foto_do_link(numero: str):
    """A foto do checklist só vale se foi enviada por este link: arquivo deste Nexus, no `diario-midia`, na pasta da OS
    (`osg/<número>/...`), com o caminho igual ao do endereço."""
    hosts = api.hosts_do_nexus()

    def aceita(f: dict) -> bool:
        url = str(f.get("url") or "").strip()
        m = A.URL.match(url)
        return bool(m) and not A.estranhas(url, hosts) and m.group("bucket") == "diario-midia"             and m.group("caminho").startswith(f"osg/{numero}/") and str(f.get("path") or "") == m.group("caminho")
    return aceita


@_rota("/os/<numero>/<selo>/checklist", methods=["POST"])
@_respostas
def osg_checklist(numero, selo):
    """A inspeção inicial do checklist do serviço (07/12/2026; Levi: "O terceiro, pelo link"): uma vez, antes do 1º RDO.
    O fechamento vai junto com o Finalizar."""
    g, o, c, _reg = _contexto(numero, selo, envio=True)
    if o.get("tipo") != "servico":
        return _erro("Esta OS não tem checklist pelo link.")
    _aberta(o)
    corpo = _corpo()
    if corpo.get("momento") != "inicial":
        return _erro("Pedido inválido." + GUARDADO)
    try:
        # o endereço da foto vai ao banco sem a assinatura de 12 h que o envio devolveu para a miniatura
        S.checklist_inicial(g, numero, c, A.sem_assinatura(corpo.get("respostas")), aceita=_foto_do_link(numero))
    except S.Invalido as e:
        return _erro(e.frase + (GUARDADO if e.status >= 500 else ""), e.status)
    except Recusa as e:
        return _erro(str(e))
    except OSError:
        log.exception("osg: o diário da gravação não gravou a inspeção inicial")
        return _erro("O Nexus não conseguiu guardar agora. Tente de novo em instantes." + GUARDADO, 503)
    return jsonify(ok=True)


@_rota("/os/<numero>/<selo>/apr", methods=["POST"])
@_respostas
def osg_apr(numero, selo):
    g, o, _c, _reg = _contexto(numero, selo, envio=True)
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
        _aberta(o, data)
        recusa = osg.apr_recusa(data, corpo.get("aberta_em"), _agora(), reg["liberadas"])
        if recusa:
            return _erro(recusa)
        if not _txt(linha.get("descricao_tarefa")):
            return _erro("Descreva a tarefa.")
        assinaturas = [a for a in linha.get("assinaturas") or [] if isinstance(a, dict)
                       and _txt(a.get("nome"), 120) and str(a.get("assinatura_base64") or "").startswith("data:image/")]
        if not assinaturas:
            return _erro("Cada pessoa da equipe assina com nome e traço. Adicione ao menos uma assinatura.")
        aprovados = osg.nomes_aprovados(g.estado["abas"])
        sem = [_txt(a["nome"], 120) for a in assinaturas if not osg.tem_integracao(a["nome"], aprovados)]
        if sem:
            return _erro("Sem a integração de segurança aprovada: " + ", ".join(sem) + ". Só assina a APR quem fez a "
                         "integração e foi aprovado pela Grid Co. (a integração é feita uma vez, no site do SSO)."
                         + GUARDADO, integracao=api.origens()[0])
        nova = {"id": lid, "usina": o["usina"], "numero_os": numero, "data_liberacao": data.isoformat(),
                "empresa_contratada": o["empresa"], "responsavel": _txt(assinaturas[0]["nome"], 120),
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
        data = _dia(corpo.get("data"))
        _aberta(o, data)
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
    g, o, _c, _reg = _contexto(numero, selo, envio=True)
    corpo = _corpo()
    linha = corpo.get("linha")
    if not isinstance(linha, dict):
        return _erro("Pedido inválido." + GUARDADO)
    with g._trava:
        _aberta(o)
        lid = _uuid(linha.get("id"))
        if _ja_existe(g, "diario_registros", lid, numero):
            return jsonify(ok=True)
        if o.get("tipo") == "servico" and K.precisa_inicial(o.get("checklist")):
            return _erro("Antes do 1º RDO, faça a inspeção inicial do checklist." + GUARDADO, 409)
        reg = osg.registros(g.estado["abas"], numero)
        data = _dia(corpo.get("data"))
        recusa = osg.rdo_recusa(data, _agora().date(), reg["dias_apr"], reg["dias_rdo"])
        if recusa:
            return _erro(recusa)
        fotos = [f for f in linha.get("fotos") or [] if isinstance(f, dict) and f.get("url")]
        videos = [v for v in linha.get("videos") or [] if isinstance(v, dict) and v.get("url")][:10]
        if not RDO_FOTOS[0] <= len(fotos) <= RDO_FOTOS[1]:
            return _erro(f"O RDO pede de {RDO_FOTOS[0]} a {RDO_FOTOS[1]} fotos do andamento do dia "
                         f"(veio {len(fotos)}).")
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
            "empresa": o["empresa"], "responsavel": _responsavel_do_dia(reg, data, o),
            "observacao": _txt(linha.get("observacao"), 2000),
            "fotos": [arq(f) for f in fotos], "videos": [arq(v) for v in videos],
            "avanco": _txt(linha.get("avanco")), "avanco_pct": pct, "pendencias": _txt(linha.get("pendencias"), 2000)})
        nova.update(os_link=numero, fotos_datas=[_data_do_arquivo(f["url"]) for f in nova["fotos"]])
        return _gravar(g, numero, "diario_registros", [nova])


def _responsavel_do_dia(reg: dict, data: date, o: dict) -> str:
    """O RDO leva o responsável da APR do dia (o 1º a assinar); a APR do site sem responsável cai no nome da empresa."""
    apr = next((a for a in reg["apr"] if osg._data(a.get("data_liberacao")) == data and a.get("responsavel")), None)
    return _txt((apr or {}).get("responsavel"), 120) or o["empresa"] or "Equipe da empresa"


@_rota("/os/<numero>/<selo>/justificar", methods=["POST"])
@_respostas
def osg_justificar(numero, selo):
    g, o, c, _reg = _contexto(numero, selo, envio=True)
    corpo = _corpo()
    motivo = corpo.get("motivo")
    if motivo not in T.MOTIVOS:
        return _erro("Escolha o motivo da lista.")
    texto = _txt(corpo.get("texto"))
    if motivo == "outro" and not texto:
        return _erro("Conte o motivo no texto.")
    with g._trava:
        reg = osg.registros(g.estado["abas"], numero)
        data = _dia(corpo.get("data"))
        _aberta(o, data)
        recusa = osg.justificativa_recusa(data, _agora().date(), reg["dias_apr"], reg["dias_justificados"])
        if recusa:
            return _erro(recusa)
        return _gravar(g, numero, T.ABA_OSG, [{"os_link": numero, "data": data.isoformat(), "evento": "justificativa",
                                                "motivo": motivo, "texto": texto, "por": f"conta:{c['id']}"}])


@_rota("/os/<numero>/<selo>/finalizar", methods=["POST"])
@_respostas
def osg_finalizar(numero, selo):
    """O terceiro finaliza o serviço (só serviço: a OS antiga do Radar fecha no Fracttal). Os dias têm de estar fechados;
    a zeladoria revisa e aprova, e aí o Nexus cria a OS no Fracttal (`nexus/torres/zeladoria/servicos_tela.py`)."""
    g, o, c, _reg = _contexto(numero, selo, envio=True)
    if o.get("tipo") != "servico":
        return _erro("A OS do Radar se finaliza no Fracttal, não por aqui.")
    corpo = _corpo()
    try:
        S.finalizar(g, numero, c, corpo.get("texto"), hoje=_agora().date(), respostas=A.sem_assinatura(corpo.get("respostas")),
                    aceita=_foto_do_link(numero))
    except S.Invalido as e:
        return _erro(e.frase, e.status)
    except Recusa as e:
        return _erro(str(e))
    except OSError:
        log.exception("osg: o diário da gravação não gravou o fim do serviço")
        return _erro("O Nexus não conseguiu guardar agora. Tente de novo em instantes.", 503)
    return jsonify(ok=True)


# a conta da empresa terceira registra as rotas dela no mesmo `bp` e usa o pedido daqui (07/12/2026)
from . import conta_rotas  # noqa: E402,F401
