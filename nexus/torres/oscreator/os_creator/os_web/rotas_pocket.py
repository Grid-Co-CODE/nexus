# os_creator/os_web/rotas_pocket.py
"""O que o OS Creator Pocket (23/12/2026, a tela `/t/os/pocket` do Nexus) lê do OS Creator: o começo da tela, o Histórico
(as OS e as solicitações da pessoa) em páginas e a IA de criar OS. As regras moram no `pocket_web`; quem CRIA são as rotas de sempre: `/os/api/solic/criar`,
`/os/api/solicitacao/<setor>/criar`, `/os/api/performance/criar` e `/os/api/tradicional/criar`.

A IA mora em `/os/api/solic/ia/os`, e não em `/os/api/pocket`: é nesse caminho que a ponte do Nexus diz quem pede e se a IA
está liberada (`IA_QUEM`, `IA_LIBERADA`)."""
from __future__ import annotations
import datetime as dt

from flask import Blueprint, jsonify, request

import api

from . import lista_central, pocket_web as P, rotas, rotas_solic, solic_eng_web as reg, solic_ia as IA, solic_web as sw
from . import tradicional_web as trad
from .rotas import _conta, exige_sessao
from .rotas_solic_ia import EM_TESTE, _cabe_no_teto, _chave, _liberada, _opcoes_c1, _registrar

bp = Blueprint("os_web_pocket", __name__, url_prefix="/os")


@bp.route("/api/pocket/inicio")
@exige_sessao
def inicio():
    """Tudo o que a tela precisa para abrir, numa leitura: no celular, cada pedido a mais é espera."""
    assets = api.load_assets_cached() or []
    return jsonify({
        "usinas": P.usinas(assets),
        "atividades": [{"chave": a["chave"], "nome": a["nome"], "frase": a["frase"], "modo": a["modo"],
                        "ocorrencia": P.ocorrencia(a)} for a in P.ATIVIDADES],
        "temas": sw.temas_para_tela(), "classif1": _opcoes_c1(), "subs_zero": trad.SUBS_PADRAO,
        "setores": {k: {"nome": s["nome"], "responsavel": s["responsavel"]} for k, s in IA.SETORES.items()},
        "ia": bool(_chave()) and _liberada(), "agora": trad.agora_brt().strftime("%Y-%m-%dT%H:%M"),
        "quem": (_conta() or {}).get("nome") or "",      # o autor do comentário automático na Performance, como no perf.js
        "limites": {"os_mb": 4, "solic_mb": reg.MAX_MB_TOTAL, "arquivos": reg.MAX_ARQUIVOS, "texto": IA.MAX_TEXTO}})


@bp.route("/api/pocket/historico")
@exige_sessao
def historico():
    """O Histórico resumido: as visões do OS Creator, na MESMA lista (`rotas.ler_lista`), em páginas. A busca corre no
    servidor e vale antes do teto da lista (`P.Busca`)."""
    modo, conta = P.VISOES.get(request.args.get("visao") or "criadas", P.VISOES["criadas"])
    hoje = trad.agora_brt().date()
    de, ate = (hoje - dt.timedelta(days=P.DIAS_HISTORICO)).isoformat(), hoje.isoformat()
    busca = P.Busca(*(request.args.get(c) or "" for c in ("busca", "usina", "cliente")))
    lista, linhas, _info, erro = rotas.ler_lista(modo, conta, None, de, ate, None, forcar=request.args.get("atualizar") == "1",
                                                 mudou=request.args.get("mudou") == "1",
                                                 central=lista_central.periodo_valido(de, ate), recorte=busca)
    rotas.preparar_linhas(lista)
    return jsonify(dict(P.pagina(linhas or [], busca, _pagina(), api.fmt_data_br), dias=P.DIAS_HISTORICO, erro=erro or ""))


def _pagina() -> int:
    n = request.args.get("pagina") or "1"
    return int(n) if n.isdigit() else 1


@bp.route("/api/pocket/solicitacoes")
@exige_sessao
def solicitacoes():
    """O que a pessoa pediu ao PCM, e se virou OS. A solicitação à Performance e à Engenharia já nasce como OS: está nas OS."""
    linhas = rotas_solic.minhas(P.MAX_SOLICITACOES, forcar=request.args.get("atualizar") == "1")
    return jsonify(P.pagina_solic(linhas, request.args.get("busca") or "", _pagina(), request.args.get("usina") or "",
                                  request.args.get("cliente") or ""))


@bp.route("/api/solic/ia/os", methods=["POST"])
@exige_sessao
def ia_criar_os():
    """A pessoa diz a OS numa frase e a ficha do Criar OS volta preenchida. As mesmas travas do Pedir com IA."""
    corpo = request.get_json(silent=True) or {}
    if not _liberada():
        return jsonify({"erro": EM_TESTE}), 403
    texto = str(corpo.get("texto") or "").strip()
    if not texto:
        return jsonify({"erro": "Diga ou escreva a OS que você precisa."}), 400
    chave = _chave()
    if not chave:
        return jsonify({"erro": IA.SEM_CHAVE, "sem_chave": True}), 503
    if not _cabe_no_teto():
        return jsonify({"erro": IA.SEM_TETO}), 503
    assets = api.load_assets_cached() or []
    usinas, agora = P.usinas(assets), trad.agora_brt()
    anterior = corpo.get("anterior") if isinstance(corpo.get("anterior"), dict) else None
    res = IA.chamar(chave, P.instrucoes(usinas), IA.mensagem(texto, anterior, agora))
    _registrar(res, "criar_os")
    if res.get("erro"):
        return jsonify({"erro": res["erro"]}), 502
    lido = IA.ler_json(res["texto"])
    if not lido:
        return jsonify({"erro": "A IA respondeu fora do formato. Tente dizer de outro jeito."}), 502
    # o código que a pessoa disse vale mais que o palpite da IA (a mesma regra do Pedir com IA)
    lido["usina"] = IA.usina_pelo_codigo(texto, IA.codigos_das_usinas(assets)) or lido.get("usina")
    f = P.ficha(lido, usinas, lambda u: reg.ativos_da_usina(assets, u, api._asset_short_name), agora,
                rotas.responsaveis_fracttal(), eu=(_conta() or {}).get("nome") or "", anterior=anterior,
                nome_tipo=reg.rotulo_tipo)
    f["ia_info"] = {"modelo": res.get("modelo") or "", "segundos": res.get("segundos")}
    return jsonify(f)
