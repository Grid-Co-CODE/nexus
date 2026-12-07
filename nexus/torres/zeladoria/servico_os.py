"""A OS do Fracttal do serviço de zeladoria (07/12/2026; o serviço em `nexus/sso/servicos.py`).

Levi, 07/12/2026: "Depois da Zeladoria revisar e aprovar tudo ela cria e já finaliza, com a data de início e fim já seta
o início e fim da atividade" e "O padrão preenchido leva em consideração as OSs com o tipo de tarefa 'Zeladoria' no
fractal". Duas rotas, debaixo de `/os` porque a gravação no Fracttal é com o login de quem clica (o cookie `os_sessao` só
chega em `/os`; o Nexus não tem conta de serviço no Fracttal, ver `osg_nota.py`):
- `GET /os/_nexus/servico/<S n>/padrao`: o ativo, a tarefa, as classificações e as subtarefas da última OS do tipo
  Zeladoria da mesma usina (as OS do Radar dessa usina, a mais nova primeiro, a de mesma atividade antes, lidas no REST do
  Fracttal até achar uma do tipo Zeladoria), e a lista de responsáveis;
- `POST /os/_nexus/servico/<S n>/aprovar`: cria a OS já finalizada (Concluída, o "já realizada" do OS Creator, um pedido
  só) com o início e o fim aprovados e todo o histórico do serviço na nota (a nota não muda depois de concluída). O
  Fracttal vem antes do Nexus; o pedido fica marcado antes de chamar, para o 2º clique não criar outra OS.
"""
from __future__ import annotations

import logging
from datetime import date, datetime, time
from urllib.parse import quote, urlencode

from flask import Blueprint, current_app, jsonify, request, session

from ...auth import setor_telas as ST
from ...auth.origem import de_outro_site
from ...prefixo import na_raiz
from ...sso import arquivos as SA
from ...sso import checklist as K
from ...sso import gravacao as SG
from ...sso import osg, osg_rotas
from ...sso import servicos as S
from ...sso.esquema import Recusa
from ...zeladoria import leitura
from .os_campo import tente_de_novo

bp = Blueprint("zeladoria_servico_os", __name__, url_prefix="/os/_nexus/servico")
log = logging.getLogger(__name__)
TELA = "/t/zeladoria/os-campo"
TIPO = "Zeladoria"
CANDIDATAS_MAX = 5           # OS do Radar lidas no Fracttal até achar a do tipo Zeladoria (1 pedido cada)
HORA_INICIO, HORA_FIM = time(7, 0), time(17, 0)   # o dia de trabalho da zeladoria, quando só a data é aprovada
RESPOSTA = "Feito"
# as fotos do checklist vão uma por uma (sobe ao arquivo do Fracttal e grava o valor da subtarefa: alguns segundos cada);
# três por pedido cabem no tempo do proxy, e a tela repete até acabar
FOTOS_POR_PEDIDO = 3


def registrar(bp_torre) -> None:
    """A rota na raiz do app (o cookie do Fracttal só vai para /os). Idempotente."""
    def _no_app(estado):
        if bp.name not in estado.app.blueprints:
            estado.app.register_blueprint(bp)
    bp_torre.record_once(_no_app)


def _quem() -> str:
    return str((session.get("usuario") or {}).get("email") or "administrador")


def _login(codigo: str) -> str:
    de = f"{TELA}/servico/{codigo}"
    return na_raiz("/os/login") + "?next=" + quote("/os/_nexus/card/voltar?" + urlencode({"de": de}, safe="/"), safe="")


# ── o padrão (puro, para provar sem o Fracttal) ─────────────────────────────────────────────────────────────────────
def candidatas(radar: dict, o: dict) -> list[str]:
    """Os nºs das OS do Radar da mesma usina, a de mesma atividade primeiro, a mais nova primeiro."""
    serv = osg._sem_acento(o.get("servico") or "")[:5]
    oss = [x for x in osg.oss_do_radar(radar) if str(x.get("usina_id") or "") == str(o.get("usina_id") or "")
           or (not x.get("usina_id") and osg.chave_empresa(x["usina"]) == osg.chave_empresa(o.get("usina")))]
    oss.sort(key=lambda x: (osg._sem_acento(x["servico"])[:5] != serv, -(x["data"] or date.min).toordinal()))
    return [x["numero"] for x in oss]


def base_zeladoria(ler, folios: list[str]) -> dict | None:
    """A 1ª OS do tipo Zeladoria entre as candidatas (REST, 1 pedido cada, no máximo CANDIDATAS_MAX)."""
    from ...campo import tarefas_os
    for f in folios[:CANDIDATAS_MAX]:
        try:
            linhas = tarefas_os.ler_os(ler, f)
        except Exception:  # noqa: BLE001 — a OS que não lê não segura as outras
            log.warning("servico: a OS %s não leu no Fracttal", f, exc_info=True)
            continue
        z = next((l for l in linhas if str(l.get("tasks_log_task_type_main") or "").strip().lower() == TIPO.lower()), None)
        if z and z.get("id_work_order"):
            return {"folio": str(f), "id_work_order": z["id_work_order"], "code": z.get("code"),
                    "ativo": str(z.get("items_log_description") or "").split("{")[0].strip()}
    return None


def _subtarefas(lista) -> list[str]:
    out = []
    for s in lista or []:
        t = s if isinstance(s, str) else (s.get("description") or s.get("descricao") or s.get("nome") or "")
        t = " ".join(str(t).split())
        if t:
            out.append(t[:250])
    return out or ["Procedimento"]


def nota(o: dict, dias_: list, final_texto: str, quem: str) -> str:
    """O histórico do serviço na nota da OS: a abertura, cada dia (a mesma linha do Levar à nota) e o fim."""
    ini, fim = o.get("inicio"), o.get("fim")
    linhas = [f"{o['rotulo']} da zeladoria pelo Nexus · {o['usina']} · {o['servico']} · {o['empresa']}",
              f"Período combinado: {ini:%d/%m/%Y} a {fim:%d/%m/%Y}" if ini and fim else ""]
    linhas += [osg.linha_da_nota(d) for d in dias_ if d["estado"] in ("verde", "azul", "amarelo")]
    if final_texto:
        linhas.append("Fim pelo terceiro: " + final_texto)
    linhas.append(f"Revisado e aprovado pela zeladoria ({quem})")
    return "\n".join(l for l in linhas if l)


# ── o Fracttal na sessão de quem clicou ─────────────────────────────────────────────────────────────────────────────
def _no_fracttal(app, s: dict, fazer):
    from ..oscreator import ponte as P
    P.clone(app)                                  # põe o `api` do clone no sys.path
    import api as os_api                          # noqa: E402
    from os_web import sessao as os_sessao        # noqa: E402
    with os_sessao.contexto(str(s.get("jwt") or ""), str((s.get("conta") or {}).get("email") or "")):
        return fazer(os_api)


def _sessao_caiu(codigo: str):
    from ...auth import encerrar, os_cookie_path, via_fracttal
    if via_fracttal():
        return encerrar("caiu", json=True)
    resp = jsonify({"erro": "A sessão do Fracttal venceu: entre de novo.", "login": _login(codigo)})
    resp.status_code = 401
    resp.delete_cookie("os_sessao", path=os_cookie_path())
    return resp


def _comecar(codigo: str):
    """(app, g, radar, serviço como OS, sessão do Fracttal) ou a resposta de erro pronta."""
    a = ST.acesso()
    if not a["tudo"] and not ST.pode(TELA, a["telas"]):
        return jsonify({"erro": "A tela OS em campo não está liberada para o seu setor."}), 403
    app = current_app._get_current_object()
    try:
        radar = leitura.estado(app.config)["abas"]
        g = SG.do_app(app.config)
    except leitura.CopiaAusente as e:
        return jsonify({"erro": f"O Radar não abriu agora ({e}). Tente de novo."}), 503
    except SG.ForaDoAr as e:
        return jsonify({"erro": tente_de_novo(e)}), 503
    o = S.do_codigo(g.estado["abas"], codigo) if osg.eh_servico(codigo) else None
    if not o:
        return jsonify({"erro": "Serviço não encontrado."}), 404
    from ..oscreator import ponte as P
    s = P.sessao_do_os(app)
    if not str(s.get("jwt") or ""):
        return jsonify({"erro": "Para criar a OS no Fracttal, entre pelo Fracttal.", "login": _login(o["numero"])}), 401
    return app, g, radar, o, s


def _eu(responsaveis: list) -> int | None:
    nome = osg._sem_acento((session.get("usuario") or {}).get("nome") or "")
    return next((r.get("id_personnel") for r in responsaveis if nome and osg._sem_acento(r.get("name")) == nome), None)


@bp.route("/<codigo>/padrao")
def padrao(codigo):
    r = _comecar(codigo)
    if not isinstance(r, tuple) or len(r) != 5:
        return r
    app, _g, radar, o, s = r
    ck = o.get("checklist")
    from ...campo import fracttal
    base = base_zeladoria(fracttal.ler, candidatas(radar, o))

    def ler(os_api):
        resp = [{"id": p.get("id_personnel"), "nome": p.get("name")} for p in os_api.get_responsaveis()
                if p.get("id_personnel")]
        out = {"responsaveis": resp, "eu": _eu(os_api.get_responsaveis()), "base": None,
               "descricao": f"{o['servico']} - {o['usina']}", "subtarefas": ["Procedimento"], "classif_1": "",
               "classif_2": "", "ativo": None}
        if base:
            c = os_api.get_os_para_clonar(base["id_work_order"])
            t = next(iter(c.get("tarefas") or []), None) or {}
            ativo = t.get("asset") or {}
            out.update(base=base["folio"], descricao=t.get("descricao") or out["descricao"],
                       subtarefas=_subtarefas(t.get("subtarefas")), classif_1=t.get("classif_1") or "",
                       classif_2=t.get("classif_2") or "",
                       ativo={"code": ativo.get("code") or base.get("code"),
                              "nome": t.get("ativo_nome") or ativo.get("description") or base.get("ativo")})
        if ck:                                    # o checklist do serviço vence as subtarefas da OS de padrão
            out.update(subtarefas=[i["desc"] for i in ck["itens"]], checklist=ck.get("nome") or "")
        return out
    try:
        return jsonify(_no_fracttal(app, s, ler))
    except Exception as e:  # noqa: BLE001
        if type(e).__name__ == "SessionExpired":
            return _sessao_caiu(o["numero"])
        log.warning("servico %s: o padrão não leu no Fracttal (%s)", codigo, e)
        return jsonify({"erro": f"O Fracttal não respondeu agora ({type(e).__name__}). Tente de novo."}), 502


def _data(v) -> date | None:
    try:
        return date.fromisoformat(str(v or "")[:10])
    except ValueError:
        return None


@bp.route("/<codigo>/aprovar", methods=["POST"])
def aprovar(codigo):
    if de_outro_site():
        return jsonify({"erro": "Pedido de outro site: nada foi gravado."}), 403
    r = _comecar(codigo)
    if not isinstance(r, tuple) or len(r) != 5:
        return r
    app, g, _radar, o, s = r
    corpo = request.get_json(silent=True) or {}
    hoje = osg_rotas._agora().date()
    ini, fim = _data(corpo.get("inicio")), _data(corpo.get("fim"))
    code = " ".join(str(corpo.get("ativo") or "").split())
    descricao = " ".join(str(corpo.get("descricao") or "").split())[:250]
    subs = _subtarefas(corpo.get("subtarefas"))
    respostas = [RESPOSTA] * len(subs)
    ck = o.get("checklist")
    if ck:                                        # as respostas do terceiro no link, cada uma no tipo dela
        subs, respostas = K.para_o_fracttal(ck)
    try:
        id_resp = int(corpo.get("responsavel"))
    except (TypeError, ValueError):
        id_resp = None
    if not ini or not fim or fim < ini or fim > hoje:
        return jsonify({"erro": "Confira o início e o fim: o fim não vem antes do início nem depois de hoje."}), 400
    if not code or not descricao or not id_resp:
        return jsonify({"erro": "Falta o ativo, a descrição da tarefa ou o responsável."}), 400
    with g._trava:
        reg = osg.registros(g.estado["abas"], o["numero"])
        dias_ = osg.dias(o, reg["apr"], reg["rdo"], reg["epi"], reg["eventos"], hoje)
    texto = nota(o, dias_, o["final_texto"], _quem())
    try:
        S.reservar_os(g, o["numero"], _quem(), ini, fim)
    except S.Invalido as e:
        return jsonify({"erro": e.frase}), e.status
    except (Recusa, OSError):
        log.exception("servico %s: o pedido da OS não foi marcado", codigo)
        return jsonify({"erro": "O Nexus não conseguiu guardar agora. Nada foi ao Fracttal; tente de novo."}), 503
    agora = osg_rotas._agora()
    ini_dt = datetime.combine(ini, HORA_INICIO, osg.BRT)
    fim_dt = min(datetime.combine(fim, HORA_FIM, osg.BRT), agora)

    def criar(os_api):
        if os_api._asset_by_code(code) is None:
            return {"ok": False, "erro": f"O ativo {code} não está no catálogo do Fracttal."}
        resp = next((p for p in os_api.get_responsaveis() if p.get("id_personnel") == id_resp), None)
        if not resp:
            return {"ok": False, "erro": "O responsável escolhido não está ativo no Fracttal."}
        c = os_api._classif_ids(str(corpo.get("classif_1") or ""), str(corpo.get("classif_2") or ""))
        tipo = {}
        if c.get("id_task_type") is not None:
            tipo.update(id_c1=c["id_task_type"], desc_c1=c.get("tasks_types_description") or "")
        if c.get("id_task_type_2") is not None:
            tipo.update(id_c2=c["id_task_type_2"], desc_c2=c.get("tasks_types_2_description") or "")
        fin = {"to_in_review": False, "final_date": max(fim_dt, ini_dt), "id_assigned_user": id_resp,
               "name": resp.get("name") or "", "respostas": respostas}
        res = os_api.create_work_orders_bulk([code], descricao, TIPO, subs, id_responsible=id_resp,
                                             responsible_name=resp.get("name") or "", note=texto, tipo=tipo or None,
                                             finalizar=fin, event_date=ini_dt, prog_date=ini_dt)
        return (res or [{}])[0] or {}
    try:
        r0 = _no_fracttal(app, s, criar)
    except Exception as e:  # noqa: BLE001 — sessão vencida, Fracttal fora
        S.os_falhou(g, o["numero"], _quem(), f"{type(e).__name__}: {e}")
        if type(e).__name__ == "SessionExpired":
            return _sessao_caiu(o["numero"])
        log.warning("servico %s: o Fracttal falhou (%s)", codigo, e)
        return jsonify({"erro": f"O Fracttal não criou a OS ({type(e).__name__}). Tente de novo."}), 502
    os_ = r0.get("os") or {}
    if not r0.get("ok") or not os_.get("wo_folio"):
        S.os_falhou(g, o["numero"], _quem(), r0.get("erro") or "o Fracttal não devolveu a OS")
        return jsonify({"erro": f"O Fracttal não criou a OS: {r0.get('erro') or 'sem resposta'}."}), 502
    folio, aviso = str(os_["wo_folio"]), os_.get("aviso")
    try:
        S.os_criada(g, o["numero"], _quem(), folio, str(os_.get("id_work_order") or "") or None)
        if aviso:
            S.os_falhou(g, o["numero"], _quem(), f"A OS {folio} foi criada, mas o Fracttal disse: {aviso}",
                        folio, str(os_.get("id_work_order") or "") or None)
    except (Recusa, OSError):
        log.exception("servico %s: a OS %s foi criada, mas o Nexus não marcou", codigo, folio)
        return jsonify({"ok": True, "folio": folio, "aviso": f"A OS {folio} foi criada no Fracttal, mas o Nexus não "
                        "marcou o serviço como concluído. Não crie de novo: avise o administrador."})
    return jsonify({"ok": True, "folio": folio, "aviso": aviso, "fotos": len(K.fotos_pendentes(ck))})


@bp.route("/<codigo>/fotos", methods=["POST"])
def fotos(codigo):
    """As fotos do checklist nos anexos da OS já criada, cada uma com o item no nome (`checklist.nome_na_os`): a OS nasce
    concluída e o Fracttal recusa ligar a foto à subtarefa depois disso (a OS 21643 do TESTE - PA, 07/12/2026), mas
    aceita o anexo da OS. Poucas por pedido; a tela repete até acabar, e o botão "Levar as fotos que faltam" retoma o que
    parou. A que já está na OS com o mesmo nome (subiu e o Nexus não marcou) só é marcada, sem subir de novo."""
    if de_outro_site():
        return jsonify({"erro": "Pedido de outro site: nada foi gravado."}), 403
    r = _comecar(codigo)
    if not isinstance(r, tuple) or len(r) != 5:
        return r
    app, g, _radar, o, s = r
    ck, wid = o.get("checklist"), str(o.get("os_fracttal_id") or "")
    if o["status"] != "concluido" or not wid.isdigit():
        return jsonify({"erro": "A OS ainda não foi criada no Fracttal: aprove primeiro."}), 409
    lote = K.fotos_pendentes(ck)[:FOTOS_POR_PEDIDO]
    levadas = []

    def levar(os_api):
        tid = next(iter(os_api._ids_tarefas_da_os(int(wid)) or []), None)
        if not tid:
            raise LookupError("a OS não tem tarefa no Fracttal")
        with os_api.enxuta("url"):                # só o nome importa: sem a URL de cada foto (um pedido a mais cada)
            na_os = {str(a.get("value") or "").rsplit("/", 1)[-1].lower() for a in os_api.get_os_anexos(int(wid)) or []
                     if isinstance(a, dict)}
        for i, j, f in lote:
            nome = K.nome_na_os(ck["itens"][i], j, f)
            if nome.lower() not in na_os:
                try:
                    dados = SA.arquivo(app.config, "diario-midia", str(f.get("path") or "")).read_bytes()
                except (OSError, ValueError):
                    S.foto_na_os(g, o["numero"], i, j, _quem(), perdida="a foto não está no disco do Nexus")
                    continue
                os_api.attach_imagem_os(int(wid), tid, dados, nome)
            S.foto_na_os(g, o["numero"], i, j, _quem())
            levadas.append((i, j))
    if lote:
        try:
            _no_fracttal(app, s, levar)
        except Exception as e:  # noqa: BLE001 — sessão vencida, Fracttal fora: o que foi fica marcado
            if type(e).__name__ == "SessionExpired":
                return _sessao_caiu(o["numero"])
            log.warning("servico %s: as fotos pararam no Fracttal (%s)", codigo, e)
            return jsonify({"erro": f"O Fracttal parou no meio ({type(e).__name__}); {len(levadas)} foto(s) foram. "
                                    "Tente de novo para levar as que faltam."}), 502
    resto = K.fotos_pendentes(S.do_codigo(g.estado["abas"], o["numero"]).get("checklist"))
    return jsonify({"ok": True, "levadas": len(levadas), "faltam": len(resto)})
