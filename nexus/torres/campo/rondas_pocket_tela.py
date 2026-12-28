"""As rotas da área Rondas do Nexus Pocket (27/12/2026): só leitura, só JSON. A conta mora em `nexus/pocket/rondas.py`.
Ficam debaixo de /t/campo/rondas de propósito: o portão já as abre só para quem tem a tela Rondas (`setor_telas.pode`), e o
cliente (só o endereço exato da tela) e o técnico (só a torre dele) levam 403."""
import logging
from datetime import datetime

from flask import abort, jsonify, request, url_for

from . import _do_papel, _gestor, _regiao_campo, _responsavel, bp
from .cliente_tela import _fotos_da_ronda
from ...campo import aprovacao, ronda_checklist, ronda_fotos, visao
from ...pocket import frase, rondas as RP

_log = logging.getLogger("nexus.pocket.rondas")


def _json(corpo, status=200):
    r = jsonify(corpo)
    r.status_code = status
    r.headers["Cache-Control"] = "private, no-store"
    return r


def _erro(texto, status):
    return _json({"ok": False, "erro": texto}, status)


def _dados() -> tuple[dict, str]:
    """(as rondas, a hora da leitura em Brasília). A leitura que falhou responde 503 com o motivo."""
    leitura = visao.rondas()
    if leitura.erro:
        abort(_erro(frase(leitura.erro), 503))
    return leitura.dados, datetime.fromtimestamp(leitura.lido_em, visao._BRT).strftime("%H:%M")


def _uma(ronda_id) -> tuple[dict, dict]:
    dados, _ = _dados()
    r = RP.uma(dados, ronda_id)
    return (r, dados) if r else abort(_erro("Esta ronda não está mais na lista do App, que guarda 90 dias.", 404))


@bp.route("/rondas/pocket")
def pocket_rondas():
    """As últimas rondas e as usinas sem ronda. `dias` de 1 a 30 (7). Quem é responsável, supervisor de campo ou gestor vê as
    usinas dele, como na tela Rondas; `todas=1` tira o filtro."""
    dados, lido = _dados()
    dias = min(max(request.args.get("dias", RP.DIAS_LISTA, type=int), 1), RP.DIAS_MAX)
    papel = ("", "", "") if request.args.get("todas") else (_regiao_campo(), _gestor(), _responsavel())
    return _json({"lido": lido, "filtro": ", ".join(x for x in papel if x),
                  **RP.lista(dados, visao._agora().date(), dias, lambda x: _do_papel(x, *papel))})


@bp.route("/rondas/pocket/usina/<int:usina_id>")
def pocket_rondas_usina(usina_id):
    dados, lido = _dados()
    ronda_checklist.pedir_releitura()         # por trás e com teto próprio, como na página da usina das Rondas
    aprovacao._pedir_releitura()
    return _json({"lido": lido, **RP.da_usina(dados, ronda_checklist.respostas(), usina_id, visao._agora().date())})


@bp.route("/rondas/pocket/ronda/<ronda_id>")
def pocket_ronda(ronda_id):
    r, dados = _uma(ronda_id)
    return _json(RP.detalhe(r, ronda_checklist.respostas(), dados["validacoes"]))


@bp.route("/rondas/pocket/ronda/<ronda_id>/fotos")
def pocket_ronda_fotos(ronda_id):
    """As fotos por grupo, com o endereço das rotas de foto que as Rondas já têm. 1 pedido ao Fracttal por OS a cada 20 min."""
    r, _ = _uma(ronda_id)
    alvo = _fotos_da_ronda(r)
    if alvo is None:
        return _json({"total": 0, "grupos": [], "aviso": RP.sem_fotos(r)})
    if isinstance(alvo, ronda_fotos.RondaApp):
        rota, chave, vazio = "torre_campo.ronda_foto_app", {"ref": alvo.ref, "data": alvo.data}, "Esta ronda não tem fotos no App."
    else:
        rota, chave, vazio = "torre_campo.ronda_foto", {"os_": alvo}, f"A OS {alvo} não tem fotos anexadas no Fracttal."
    try:
        grupos = ronda_fotos.grupos(alvo)
    except Exception as e:      # noqa: BLE001 — o Fracttal fora ou recusando: o celular diz e oferece tentar de novo
        _log.warning("fotos da ronda no Pocket: %s", type(e).__name__)
        return _erro("O Fracttal recusou agora por excesso de pedidos; tente de novo em 1 minuto." if "429" in str(e)
                     else "Não foi possível ler os anexos da OS no Fracttal agora.", 503)
    ronda_fotos.preparar(alvo, ronda_checklist.em_segundo_plano)      # as miniaturas em paralelo, por trás
    return _json(RP.fotos(grupos, lambda i, **k: url_for(rota, i=i, **chave, **k), vazio))
