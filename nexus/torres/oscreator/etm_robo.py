"""Abrir a OS que o Nexus preparou na aba OS automáticas (Performance › Validação de dados; 28/12/2026).

Levi, na pergunta de como as OS abrem no começo: "Com um clique". A regra que prepara a lista é a do
`nexus/performance/etm/robo.py`; aqui só se cria, com o login do Fracttal de quem clicou (o cookie `os_sessao` só chega em
`/os`; o Nexus não tem conta de serviço no Fracttal).

`POST /os/_nexus/etm/robo/abrir` (JSON `{usina_id}`): UMA usina por pedido, e a tela chama um a um (cada OS leva alguns
segundos, e a barra dela anda por usina). Antes de escrever, refaz a lista com os casos de agora: a usina que ganhou um
caso, ou que outro clique já abriu, é recusada. O pedido fica marcado antes de chamar o Fracttal, para o 2º clique não
criar outra OS. Criada, a cópia das OS de ETM relê só ela, e o caso abre (ou reabre) sozinho, pela regra dos casos.

A usina com mais de uma ETM leva uma OS só, com uma tarefa por estação.
"""
import logging
from urllib.parse import quote, urlencode

from flask import current_app, jsonify, request

from ...prefixo import na_raiz
from .ponte import bp_raiz, clone, sessao_do_os

log = logging.getLogger("nexus.etm.robo")
VOLTA = "/t/performance/etm/automaticas"


def _login() -> str:
    return na_raiz("/os/login") + "?next=" + quote("/os/_nexus/card/voltar?" + urlencode({"de": VOLTA}, safe="/"), safe="")


def _erro(texto: str, status: int = 400, **extra):
    return jsonify(dict({"erro": texto}, **extra)), status


def responsavel_no_fracttal(cfg, b, usina_id: int) -> tuple[int | None, str]:
    """(o id no Fracttal do Responsável O&M da usina, "" ou o que falta). Pela ficha do cadastro ligada à conta do
    Fracttal (o critério do login: o e-mail ou o nome de uma pessoa só), nunca por nome parecido. A pessoa com duas
    contas vale a que tem acesso (medido em 28/12/2026: 10 responsáveis, todos ligados, 2 com uma conta antiga)."""
    from ...cadastro import fracttal_pessoal as FP
    from ...dados import fatos as D
    pid = D._id((b.por_id.get(usina_id) or {}).get("responsavel_om_id"))
    if not pid:
        return None, "A usina não tem Responsável O&M no Registro mestre."
    lido = FP.ler_pessoal()
    contas = [x for x in FP.ligar(lido["pessoas"], FP.fichas(b.pessoas, cfg.get("NEXUS_CHAVE_CADASTRO")))["linhas"]
              if x["ficha"] and x["ficha"]["pessoa_id"] == pid and x["conta_ativa"]]
    if len(contas) != 1:
        return None, lido.get("erro") or "O Responsável O&M da usina não está ligado a uma conta ativa do Fracttal."
    return contas[0]["id"], ""


def criar(os_api, etms: list[str], id_resp, nota: str, ao_enviar=lambda: None) -> dict:
    """A OS no Fracttal, na sessão de quem chama: {"folio", "aviso"} ou {"erro"}. É a OS de campo de ETM de hoje (tipo,
    classificação, prioridade, tempo, etiqueta e subtarefas medidos nas que as pessoas abrem à mão). `ao_enviar` é chamada
    logo antes do pedido que grava: até ali nada saiu, e a falha pode soltar a usina."""
    from ...performance.etm import robo as R
    falta = [c for c in etms if os_api._asset_by_code(c) is None]
    if falta or not etms:
        return {"erro": f"O ativo {', '.join(falta) or 'da estação'} não está no catálogo do Fracttal."}
    resp = next((p for p in os_api.responsaveis_ao_vivo() if p.get("id_personnel") == id_resp), None)
    if not resp:
        return {"erro": "O Responsável O&M da usina não está ativo no Fracttal."}
    c = os_api._classif_ids(*R.OS_CLASSIF)
    tipo = {"id_priorities": R.OS_PRIORIDADE[1]}
    if c.get("id_task_type") is not None:
        tipo.update(id_c1=c["id_task_type"], desc_c1=c.get("tasks_types_description") or "")
    if c.get("id_task_type_2") is not None:
        tipo.update(id_c2=c["id_task_type_2"], desc_c2=c.get("tasks_types_2_description") or "")
    etiqueta = os_api._label_id(R.OS_ETIQUETA)
    ao_enviar()
    r = os_api.create_work_orders_agrupada(etms, R.OS_TITULO, R.OS_TIPO, list(R.OS_SUBTAREFAS), id_responsible=id_resp,
                                           responsible_name=resp.get("name") or "", note=nota, tipo=tipo,
                                           etiqueta_ids=[etiqueta] if etiqueta else None, duracao=R.OS_DURACAO_S)
    if not r.get("ok"):
        erro = r.get("erro") or "sem resposta do Fracttal"
        # o `create_work_orders_agrupada` devolve a queda como texto: a conexão que caiu DEPOIS de sair pode ter gravado
        return {"erro": erro, "incerta": "Erro de conexão" in erro and os_api.SEM_CONEXAO not in erro}
    avisos = [str(r.get("aviso") or "").strip()] + ([f"faltou: {'; '.join(r['erros'])}"] if r.get("erros") else [])
    return {"folio": str((r.get("os") or {}).get("wo_folio") or ""), "aviso": " ".join(x for x in avisos if x)}


@bp_raiz.route("/os/_nexus/etm/robo/abrir", methods=["POST"])
def etm_robo_abrir():
    from ...auth.origem import de_outro_site
    from ...performance.etm import leitura as ETM
    from ...performance.etm import retrato as RET
    from ...performance.etm import robo as R
    from ..engenharia import _quem_pode_etm
    from ..performance import furos_tela
    from ..performance.etm_robo_tela import com_satelite
    if de_outro_site():
        return _erro("Pedido de outro site: nada foi feito.", 403)
    if not _quem_pode_etm()[0]:
        return _erro("Só quem é da Performance ou administrador abre as OS de ETM.", 403)
    try:
        uid = int((request.get_json(silent=True) or {}).get("usina_id"))
    except (TypeError, ValueError):
        return _erro("Pedido sem a usina.")
    app = current_app._get_current_object()
    s = sessao_do_os(app)
    if not str(s.get("jwt") or ""):
        return _erro("Para abrir as OS, entre pelo Fracttal.", 401, login=_login())
    r = RET.retrato()
    if r.erro or not r.lido or not r.livro_lido:
        return _erro("Os casos de ETM não abriram agora: sem eles não dá para saber quem já tem OS. Tente de novo.", 503)
    x = next((x for x in R.quadro(app.config, r, com_satelite(app.config))["listas"]["prontas"] if x["usina_id"] == uid), None)
    if x is None:
        return _erro("Esta usina não está mais na lista: já tem caso ou OS, ou a estação voltou a ler.", 409)
    if not x["etms"]:
        return _erro("A usina não tem estação cadastrada no Fracttal: abra a OS pelo OS Creator.", 409)
    id_resp, falta = responsavel_no_fracttal(app.config, RET._base(), uid)
    if not id_resp:
        return _erro(falta, 409)
    if not R.marcar_aberta(app.config, uid, ""):
        return _erro("Outra pessoa acabou de abrir a OS desta usina.", 409)
    clone(app)
    import api as os_api                                 # noqa: E402 — o `api` do clone (o `clone` põe no sys.path)
    from os_web import sessao as os_sessao               # noqa: E402
    enviou = []
    try:
        with os_sessao.contexto(str(s["jwt"]), str((s.get("conta") or {}).get("email") or "")):
            f = criar(os_api, x["etms"], id_resp, x["nota"], lambda: enviou.append(1))
    except Exception as e:      # noqa: BLE001 — a rede, o catálogo, a sessão: a tela diz
        if isinstance(e, os_api.SessionExpired) and not enviou:
            R.marcar_aberta(app.config, uid, None)
            return _erro("A sessão do Fracttal venceu: entre de novo.", 401, login=_login())
        log.exception("OS automática de ETM: a usina %s parou no meio", uid)
        f = {"erro": type(e).__name__, "incerta": bool(enviou)}
    if f.get("incerta"):                                 # pode ter saído: a marca fica (24 h) para não duplicar
        return _erro("O Fracttal não confirmou a OS. Confira no histórico de OS da usina antes de abrir outra: ela volta à "
                     "lista em 24 horas.", 502)
    if f.get("erro"):
        R.marcar_aberta(app.config, uid, None)
        return _erro(f"O Fracttal não criou a OS: {f['erro']}", 502)
    if not f["folio"]:                                   # a tarefa saiu e a OS não: abrir de novo faria outra tarefa
        return _erro(f"A tarefa foi criada, mas a OS não saiu: {f['aviso'] or 'sem o número'} Conclua no Fracttal.", 502)
    R.marcar_aberta(app.config, uid, f["folio"])
    log.info("OS automática de ETM: usina %s, OS %s", uid, f["folio"])
    try:
        ETM.reler_os(f["folio"])
        furos_tela.limpar_etm(app)
    except Exception as e:      # noqa: BLE001 — a OS existe; a cópia a pega na próxima releitura (5 min)
        log.warning("OS automática de ETM %s: a cópia não releu agora (%s)", f["folio"], type(e).__name__)
    return jsonify({"ok": True, "folio": f["folio"], "aviso": f["aviso"]})
