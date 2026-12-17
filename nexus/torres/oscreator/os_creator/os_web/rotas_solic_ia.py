# os_creator/os_web/rotas_solic_ia.py
"""Rotas do Pedir com IA (15/11/2026): o preencher. As regras moram no `solic_ia`; a ficha conferida volta para a tela de
sempre do setor, que se preenche com ela (`solic_ia.js` + o `SolicForm` de cada tela), e quem CRIA é o botão de sempre: a
Nova solicitação do PCM (`/os/api/solic/criar`) e a da Performance e da Engenharia (`/os/api/solicitacao/<setor>/criar`,
com `origem: "ia"` para a data de 6 dias e as subtarefas da tela)."""
from __future__ import annotations

from flask import Blueprint, jsonify, redirect, request

import api
import catalogos
import solic_spec as sp

from . import solic_eng_web as reg
from . import solic_ia as IA
from . import solic_pops as POPS
from . import solic_web as sw
from . import tradicional_web as trad
from . import rotas
from .rotas import exige_sessao

bp = Blueprint("os_web_solic_ia", __name__, url_prefix="/os")


def _chave() -> str:
    try:
        return str(IA.CHAVE() or "").strip() if IA.CHAVE else ""
    except Exception:            # noqa: BLE001 — sem a pasta do Nexus, sem a chave: a tela diz
        return ""


# No Nexus, a ponte diz em cada pedido se o Pedir com IA está liberado para quem pede (de todos desde 02/12/2026; a
# NEXUS_PEDIR_COM_IA=0 volta a deixar só o administrador). O OS Creator sozinho (sem a ponte) não tem a marca: liberado.
IA_LIBERADA = "os_web.ia_liberada"
IA_QUEM = "os_web.ia_quem"       # quem pede (o usuário do Nexus), para o registro do gasto do mês
EM_TESTE = "O Pedir com IA está em teste: por enquanto só os administradores do Nexus o usam."


def _equipe(setor: str) -> list:
    """A equipe do setor, a mesma lista do campo Responsável da tela (o catálogo em memória, sem ir ao Fracttal). Sem ela,
    o responsável fica para a pessoa escolher: o Pedir com IA não cai por isso."""
    if not IA.setor_de(setor)["responsavel"]:
        return []
    try:
        return reg.equipe(rotas.responsaveis_fracttal(), setor)[0]
    except Exception:  # noqa: BLE001  (catálogo fora: a pergunta "Quem é o responsável?" fica, e a pessoa escolhe na tela)
        return []


def _cabe_no_teto() -> bool:
    """O gasto do mês da Nexus IA ainda cabe no teto (o gancho da ponte). Sem o gancho (o OS Creator sozinho): cabe."""
    try:
        return bool(IA.LIBERADO()) if IA.LIBERADO else True
    except Exception:            # noqa: BLE001 — sem o registro do mês, o pedido segue (o teto é do Nexus, não do clone)
        return True


def _registrar(res: dict, setor: str) -> None:
    """O gasto do pedido no registro do mês da Nexus IA (o gancho da ponte). Falha aqui não tira a ficha da tela."""
    if not IA.REGISTRAR or "custo_usd" not in res:
        return
    try:
        IA.REGISTRAR(res, setor, str(request.environ.get(IA_QUEM) or ""))
    except Exception:            # noqa: BLE001
        pass


def _liberada() -> bool:
    v = request.environ.get(IA_LIBERADA)
    return True if v is None else bool(v)


def contexto_ia() -> dict:
    """O que a janela do Pedir com IA precisa nas telas da Nova solicitação (`_solic_ia.html`): sem a chave, ou para quem ela
    ainda não foi liberada, nada aparece."""
    return {"tem_chave": bool(_chave()) and _liberada(), "setores": IA.SETORES, "dias": IA.DIAS, "tipos_sub": IA.TIPOS_SUB,
            "programada": IA.programada(trad.agora_brt()).strftime("%d/%m/%Y")}


@bp.route("/solicitacao/ia")
@exige_sessao
def tela():
    """O Pedir com IA mora na Nova solicitação (Levi, 15/11/2026: "tudo é preenchido dentro da tela original mesmo"): este
    endereço (o cartão do Início) abre a do PCM com a caixa de texto aberta."""
    return redirect("/os/solicitacao?ia=1")


def _opcoes_c1() -> list:
    """[{id, txt}] da Classificação 1 da SOLICITAÇÃO (o impacto no ativo: "Para o Ativo", "Grave (Parou o Ativo)"...)."""
    try:
        c1 = (catalogos.tipos_solicitacao() or {}).get("classif1") or []
    except api.FracttalError:
        return []
    return [{"id": x.get("id"), "txt": x.get("description") or ""} for x in c1 if isinstance(x, dict) and x.get("id") is not None]


def _com_c1(f: dict, opcoes: list, pista: str = "") -> dict:
    """A Classificação 1 do PCM: a do tema (como na Nova solicitação, o tema decide); senão a que a IA propôs, se for da
    lista. Sem nenhuma, a pessoa escolhe na tela (na 1ª prova no ar, 15/11/2026, o pedido sem tema vinha sem a
    Classificação)."""
    o = None
    if f.get("tema_c1"):
        o = next((x for x in opcoes if IA.norm(x["txt"]) == IA.norm(f["tema_c1"])), None)
    if o is None and pista:
        o, _cand = IA.escolher(pista, opcoes, rotulo=lambda x: x["txt"])
    f["classif1"], f["classif1_opcoes"] = (o or {}), opcoes
    return f


@bp.route("/api/solic/ia/preencher", methods=["POST"])
@exige_sessao
def preencher():
    corpo = request.get_json(silent=True) or {}
    setor = str(corpo.get("setor") or "").strip().lower()
    if not _liberada():
        return jsonify({"erro": EM_TESTE}), 403
    if not IA.setor_de(setor):
        return jsonify({"erro": "Escolha o setor: PCM, Performance ou Engenharia."}), 400
    texto = str(corpo.get("texto") or "").strip()
    if not texto:
        return jsonify({"erro": "Escreva a OS que você precisa."}), 400
    chave = _chave()
    if not chave:
        return jsonify({"erro": IA.SEM_CHAVE, "sem_chave": True}), 503
    if not _cabe_no_teto():
        return jsonify({"erro": IA.SEM_TETO}), 503
    assets = api.load_assets_cached() or []
    clientes = trad.clientes(assets)
    usinas = {c: trad.usinas_de(assets, c) for c in clientes}
    temas = sw.temas_para_tela() if IA.setor_de(setor)["subtarefas"] else []      # a Performance e a Engenharia não têm tema
    agora = trad.agora_brt()
    anterior = corpo.get("anterior") if isinstance(corpo.get("anterior"), dict) else None
    opcoes_c1 = _opcoes_c1() if setor == "pcm" else []
    codigos = IA.codigos_das_usinas(assets)
    pops = POPS.blocos() if IA.setor_de(setor)["subtarefas"] else []                # os POPs, só onde há subtarefas
    res = IA.chamar(chave, IA.instrucoes(setor, temas, usinas, [o["txt"] for o in opcoes_c1], codigos, pops=pops),
                    IA.mensagem(texto, anterior, agora))
    _registrar(res, setor)
    if res.get("erro"):
        return jsonify({"erro": res["erro"]}), 502
    lido = IA.ler_json(res["texto"])
    if not lido:
        return jsonify({"erro": "A IA respondeu fora do formato. Tente escrever de outro jeito."}), 502
    # o código da usina que a pessoa escreveu ("de CPP100") vale mais que o palpite da IA: é o nome que o campo usa
    pelo_codigo = IA.usina_pelo_codigo("%s %s" % (texto, lido.get("ativo") or ""), codigos)
    if pelo_codigo:
        lido["usina"] = pelo_codigo
        lido["cliente"] = next((c for c, lista in usinas.items() if pelo_codigo in lista), lido.get("cliente"))
    f = IA.ficha(setor, lido, assets, clientes, lambda c: usinas.get(c) or [],
                 lambda u: reg.ativos_da_usina(assets, u, api._asset_short_name), temas,
                 lambda tema, tipo: sp.de_api(sw.subtarefas_do_tema(tema, tipo)), agora, nome_tipo=reg.rotulo_tipo,
                 pessoas=_equipe(setor), anterior=anterior, pops=pops, texto=texto)
    if setor == "pcm":
        _com_c1(f, opcoes_c1, pista=str(lido.get("classif1") or ""))
        _com_os_pai(f, anterior)
    f["anterior"] = IA.resumo(f)
    # o que respondeu, em quanto tempo e quantos tokens (os lidos do cache também): a medida do esforço do raciocínio
    f["ia_info"] = {"modelo": res.get("modelo") or "", "segundos": res.get("segundos"), "tokens": res.get("tokens") or {}}
    return jsonify(f)


def _com_os_pai(f: dict, anterior: dict | None) -> None:
    """A OS pai que o pedido citou vira a do campo OS pai (Levi, 17/12/2026: "não está marcando a OS pai
    automaticamente"), achada pela mesma busca do campo (`/os/api/pcm/os-pai`): o id que vai na criação vem do Fracttal,
    nunca do texto. A mesma que a tela já tem não é buscada de novo; a que o Fracttal não acha vira aviso, e o campo fica
    como estava (uma OS pai errada ligaria a OS a outra, e a API do Fracttal não desfaz)."""
    folio = str(f.get("os_pai_folio") or "")
    if not folio or folio == str((anterior or {}).get("os_pai") or "").strip():
        return
    achada = next((x for x in api.buscar_os_pai(folio, limit=20) or [] if str(x.get("folio") or "") == folio), None)
    if achada:
        f["os_pai"] = {"id": achada["id"], "folio": folio}
    else:
        f.setdefault("avisos", []).append("A OS pai %s não foi achada no Fracttal: confira o número no campo OS pai."
                                          % folio)


@bp.route("/api/solic/ia/pop")
@exige_sessao
def pop():
    """Trocar o POP sem gastar a IA (30/11/2026): a pessoa clica num dos outros POPs do tipo, ou em "Sem POP", e a tela
    troca só as subtarefas que vieram do POP. `chave` vazia = sem POP. O bloco tem de valer para o `tipo` do ativo."""
    if not _liberada():
        return jsonify({"erro": EM_TESTE}), 403
    chave, tipo = str(request.args.get("chave") or "").strip(), str(request.args.get("tipo") or "").strip()
    if not chave:
        return jsonify({"pop": None, "subtarefas": [], "linha": ""})
    b = next((x for x in POPS.do_tipo(POPS.blocos(), tipo) if x["chave"] == chave), None)
    if b is None:
        return jsonify({"erro": "Este POP não vale para o tipo do ativo marcado."}), 404
    return jsonify({"pop": POPS.resumo(b), "subtarefas": POPS.subtarefas(b), "linha": POPS.linha_desc(b)})
