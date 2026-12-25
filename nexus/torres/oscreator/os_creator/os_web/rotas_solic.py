# os_creator/os_web/rotas_solic.py
"""Aba Solicitação / PCM na web — a criação do pedido e as quatro páginas do PCM: Painel, Fila do PCM, Histórico e Temas.

Espelha `steps/solicitacao.py` (criar), `steps/solic_pcm.py` (painel + fila), `steps/historico_solic.py` (histórico) e
`steps/temas.py` (temas), com o MESMO motor: `api.create_solicitacoes_bulk`, `api.list_minhas_solicitacoes`,
`api.aprovar_solicitacao`, `api.mudar_status_solicitacao`, `api.editar_observacao_solicitacao`,
`api.cancelar_solicitacao` e o `temas_store`. As regras que não são de rede estão em `solic_web.py`.

AS PÁGINAS SÃO AS DO APP (Levi, 13/10/2026: "Fila do PCM não está levando para a fila do PCM, referência é a fila do app
desktop, nem painel do PCM nem histórico nem temas"). Desde 21/09 a web juntava o painel e a fila numa tabela com um
painel de aprovação ("com menos estilo de dinamicidade"), o histórico era uma tabela sem filtro e os temas não existiam.
Agora: Painel = o kanban das três colunas; Fila = a lista à esquerda e a ficha à direita, com a OS nascendo na aprovação
e a fila passando para a próxima; Histórico = os filtros, a ficha, os anexos e o cancelar; Temas = o cadastro do PCM. A
barra de cima é a da `SolicPcmTab` ("‹ PCM", Nova solicitação, Painel, Fila do PCM, Histórico, Temas).

A LISTA É UMA SÓ, E FICA NA MEMÓRIA (o mesmo pedido: "Também está demorando demais para carregar!"). Cada abertura da
Fila fazia de 7 a 10 pedidos ao Fracttal, um depois do outro e sem memória nenhuma — as 400 solicitações, o pessoal de
100 em 100, as etiquetas, o catálogo de status —, e o Histórico baixava as mesmas 400 de novo. Agora Painel, Fila e
Histórico leem a MESMA lista, guardada por LISTA_TTL; os catálogos, pelo dono deles (`catalogos.py`, desde 31/10/2026); a
carga fria pede tudo ao mesmo tempo (`_ao_mesmo_tempo`); e quem grava (criar, aprovar, status, observação, cancelar)
esquece a lista: a próxima página já a lê do Fracttal. O "Atualizar" de cada página força a releitura (a lista, não os
catálogos). A página do setor PCM pede a lista ao abrir
(`api_aquecer`), e a porta escolhida abre com ela pronta.

O CATÁLOGO DE ATIVOS NÃO VEM DO NAVEGADOR. O ativo da OS é resolvido no servidor por id_item/código
(`solic_web.asset_da`), nunca por nome: "Chave Seccionadora 1" existe em várias usinas, e casar por
nome já escolheu o ativo de outro cliente uma vez (solicitação 3534, em 02/09).
"""
from __future__ import annotations
import datetime as dt
import os

import mimetypes
from urllib.parse import quote

import requests
from flask import Blueprint, Response, abort, jsonify, redirect, render_template, request, session, url_for
from werkzeug.exceptions import RequestEntityTooLarge

import api
import ativos_central
import catalogos
import solic_spec as sp
import temas_store as ts

from . import ativo_curto, lista_central, sessao, solic_anexos
from . import solic_eng_web as reg
from . import solic_web as sw
from . import tradicional_web as trad
from .rotas import _MEMO, _MEMO_LOCK, _conta, _memo, exige_sessao
from .rotas_solic_eng import _abrir_limite, _corpo_e_anexos
from .rotas_solic_ia import contexto_ia

bp = Blueprint("os_web_solic", __name__, url_prefix="/os")

# O aviso "Sua solicitação gerou uma OS" no sino do Nexus (04/11/2026, `nexus/comando/avisos.py`): a ponte põe aqui a
# função que o grava, e a aprovação a chama com a solicitação e a OS nascida. Sozinho (o oem), sem a função: nada.
AO_APROVAR = None

LIMITE = 400            # o mesmo do painel do app (steps/solic_pcm.py: list_minhas_solicitacoes("TODOS", 400))
LISTA_TTL = 120         # s: a lista vale isto entre Painel, Fila e Histórico; quem grava a esquece antes
_LISTA = "solic_lista"


@bp.before_request
def _temas_em_dia():
    """Os temas que o PCM salva na tela de Temas do app valem para a Solicitação deste servidor: relê o banco quando a
    última leitura passou do TTL (o store nunca levanta — sem banco, fica o que já estava, e o código por baixo).

    Até 27/09/2026 a web lia só o `solic_spec`: tema novo não aparecia, e na aprovação um tema que só o banco tinha
    "não existia" — a OS nascia com as 3 subtarefas da base, sem erro nenhum."""
    ts.garantir()


# ── quem pode a Área PCM (a Fila do PCM e os Temas) ──────────────────────────────────────────────────────────────────
# Quem serve esta web pode fechar a Área PCM pondo a decisão no pedido: `request.environ["os_web.area_pcm"]` =
# {"pode": bool, "aviso": str}. O Nexus põe (`ponte.area_pcm`: só o setor PCM ou administrador — Levi, 13/10/2026: "Só
# o setor PCM ou administrador! Quem não é nenhum dos dois recebe a notificação!"): no lugar da tela vem o aviso, e as
# gravações da Fila e dos Temas voltam 403 com ele. Sem a chave — o OS Creator servido sozinho, o 5090 — a área fica
# aberta como sempre foi (no app ela pede a senha do PCM, `pcm_acesso`). O Painel, o Histórico e a Nova solicitação são
# a Área do Solicitante do app: ficam abertos.
AREA_PCM = "os_web.area_pcm"
AVISO_PCM = "A Fila do PCM e os Temas são da área do PCM."


def _area_pcm() -> dict:
    v = request.environ.get(AREA_PCM)
    return v if isinstance(v, dict) else {"pode": True, "aviso": ""}


def _sem_area_pcm_api():
    """A gravação da Área PCM pedida por quem não pode: 403 com o aviso (a tela o mostra no aviso de canto)."""
    a = _area_pcm()
    if a.get("pode", True):
        return None
    return jsonify({"erro": a.get("aviso") or AVISO_PCM, "area_pcm": False}), 403


def _sem_area_pcm_pagina(titulo: str, nav: str):
    """A página da Área PCM aberta por quem não pode: o aviso, com a barra de sempre (o Painel e o Histórico seguem)."""
    a = _area_pcm()
    if a.get("pode", True):
        return None
    return render_template("solic_sem_acesso.html", conta=_conta(), aba="solic", nav=nav, nav_pcm=sw.NAV_PCM,
                           titulo=titulo, aviso=a.get("aviso") or AVISO_PCM), 403


# ── a lista e os catálogos, na memória ───────────────────────────────────────────────────────────────────────────────
def _lista(forcar: bool = False) -> list:
    """As 400 solicitações mais novas (de todo mundo, como no app), já lidas pela `sw.linha`. Guardadas POR PESSOA: a
    lista vem com a sessão de quem pediu, e o que cada um vê é a permissão dele no Fracttal."""
    return _memo((_LISTA, sessao.email_atual() or ""), LISTA_TTL,
                 lambda: [sw.linha(s) for s in (api.list_minhas_solicitacoes("TODOS", LIMITE) or [])], forcar)


def minhas(limite: int, forcar: bool = False) -> list:
    """Só as solicitações de quem está logado (o OS Creator Pocket, 25/12/2026): quem separa é o Fracttal, pela conta, e as
    da pessoa não somem atrás das 400 mais novas de todo mundo. Quem grava esquece esta junto com a `_lista`."""
    return _memo((_LISTA, "minhas", sessao.email_atual() or ""), LISTA_TTL,
                 lambda: [sw.linha(s) for s in (api.list_minhas_solicitacoes(None, limite) or [])], forcar)


def _esquecer_lista() -> None:
    """Alguém gravou: a lista de TODO MUNDO fica velha (a solicitação mudou para todos)."""
    with _MEMO_LOCK:
        for k in [k for k in _MEMO if isinstance(k, tuple) and k and k[0] == _LISTA]:
            _MEMO.pop(k, None)


def _catalogo(fn, padrao):
    """Um catálogo do Fracttal pelo dono dele (`catalogos.py`, 31/10/2026, etapa 4 do canto central: até então uma cópia de
    30 min daqui, ao lado das outras telas). O erro não derruba a página (a Fila abre sem a lista de etiquetas, como no app) e
    não é guardado: a próxima página tenta de novo; o catálogo vazio também não (20/10/2026). Sessão caída sobe — é o login."""
    try:
        return fn()
    except api.SessionExpired:
        raise
    except Exception:                                       # noqa: BLE001
        return padrao


def _pessoas() -> list:
    return _catalogo(catalogos.pessoas, [])


def _etiquetas() -> list:
    return _catalogo(catalogos.etiquetas, [])


def _tipos() -> dict:
    """O Tipo de tarefa e as Classificações da OS (a decisão da Fila). A Solicitação tem outro catálogo, o Grupo e as
    Classificações da SOLICITAÇÃO (`catalogos.tipos_solicitacao`): os dois na mesma chave se apagavam (20/10/2026)."""
    return _catalogo(catalogos.tipos_classif, {})


def _status_cat() -> list:
    """[(id, código, rótulo)] do que o Fracttal aceita — sem os dois que a fila não deve oferecer.

    "Aberta" e "Pendente" são o estado de quem ESTÁ na fila; oferecê-los como ação só produziria
    uma mudança de status que não muda nada. Sem o Fracttal, a lista local (`catalogos.status`)."""
    return [t for t in catalogos.status() if t[1] not in ("OPEN_STATUS", "REQUEST_TODO")]


def _ao_mesmo_tempo(*fns) -> list:
    """As leituras de uma página ao mesmo tempo: a carga fria custa a mais lenta delas, não a soma. Cada uma passa pela
    memória (a quente, volta na hora). O executor do `api` leva a sessão do Fracttal de quem pediu para as threads."""
    with api._ExecutorComContexto(max_workers=len(fns)) as ex:
        futuros = [ex.submit(f) for f in fns]
    return [f.result() for f in futuros]


# ── o catálogo de ativos das páginas do PCM, sem esperar ────────────────────────────────────────────────────────────
def _indice_ativos():
    """O catálogo central COMO ESTIVER — mesmo vencido (as 24 h do `api.ASSETS_TTL`) —, para o que as páginas do PCM precisam: o
    tipo de cada ativo por id e por código (a ficha da Fila: o ativo existe? as subtarefas do tema mudam com o tipo) e a
    contagem por tipo (o combo dos Temas), pelos índices que o `ativos_central` monta uma vez por versão. O mesmo catálogo dá
    nome às solicitações (`api._code_to_loc`, que a lista usa) antes de a lista ser pedida.

    Por que não o `api.load_assets_cached()` com o ativo em dia: vencido, ele baixa os ~22 mil ativos de novo NA HORA, de 200
    em 200 — mais de cem pedidos ao Fracttal, a página parada por minutos (a 1ª Fila do dia). Para nomear e contar, o de ontem
    serve; vencido, ele é renovado por trás (`api._renovar_catalogo_por_tras`). Quem RESOLVE o ativo da OS continua lendo o
    catálogo em dia (`_catalogo_para_aprovar`). Até 31/10/2026 esta função lia o arquivo do catálogo por conta própria e tinha
    o renovador dela; hoje é o mesmo catálogo de todas as telas. Devolve o `Catalogo` (ou o vazio, sem catálogo nesta máquina:
    a lista segue o caminho normal e baixa uma vez)."""
    cat = ativos_central.atual()
    if cat is None:
        return ativos_central.VAZIO
    if api.catalogo_vencido(cat):
        api._renovar_catalogo_por_tras()
    return cat


def _catalogo_para_aprovar():
    """O catálogo COMPLETO, para resolver o ativo da OS: em dia. Vencido e já sendo baixado por trás, espera esse download
    (`api._ASSETS_RECARGA`) em vez de começar outro."""
    return api.load_assets_cached(em_dia=True)


def _ativo_para_aprovar(s: dict):
    """O ativo da solicitação no catálogo em dia (`sw.asset_da`). Com o leitor do servidor pronto, quem NÃO acha o ativo espera
    os ativos novos do Fracttal (até poucos segundos: o ativo cadastrado agora) e procura de novo; quem acha não espera nada
    (revisão 1 da 2.2: cada aprovação esperava a leitura dos novos, mesmo com o ativo já no catálogo)."""
    asset = sw.asset_da(s, _catalogo_para_aprovar())
    if asset is None and ativos_central.leitor_pronto():
        api.esperar_os_novos(so_em_curso=False)
        asset = sw.asset_da(s, api.load_assets_cached())
    return asset


def _tipo_do_ativo(s: dict, cat):
    """O tipo do ativo da solicitação no catálogo — ou None quando não há certeza. Só id e código, como o `asset_da`."""
    if s.get("id_item") is not None:
        a = cat.por_id.get(s["id_item"])
        if a is not None:
            return a.get("tipo") or ""
    code = str(s.get("code") or "").strip()
    a = cat.por_codigo.get(code) if code else None
    return (a.get("tipo") or "") if a is not None else None


def _ficha(s: dict, cat, agora) -> dict:
    tipo = _tipo_do_ativo(s, cat)
    return sw.ficha(s, {"tipo": tipo} if tipo is not None else None, agora)


# ── criar a solicitação ──────────────────────────────────────────────────────────────────────
@bp.route("/solicitacao")
@exige_sessao
def solicitacao():
    """O formulário. A cascata (cliente→usina→ativo) usa o catálogo cacheado, como o app."""
    assets = api.load_assets_cached()
    try:
        # o Grupo e as Classificações da SOLICITAÇÃO, no catálogo dele (`catalogos.tipos_solicitacao`): até 20/10/2026 ficavam
        # na mesma chave do Tipo de tarefa e das Classificações da OS da Fila (`_tipos`). Quem abria a Fila primeiro deixava
        # a Classificação 1 daqui sem opção ("não consigo solicitar pelo nexus porque a classificação 1 não abre opção
        # de preencher", o programador do PCM), e o contrário esvaziava a Fila. A lista sem a Classificação 1 não fica
        # guardada.
        tipos = catalogos.tipos_solicitacao()
    except api.FracttalError:                       # a tela abre mesmo sem o catálogo de classificação:
        tipos = {}                                  # a pessoa recarrega, em vez de levar um erro na cara
    pessoas = _pessoas()                            # "técnico sugerido" é opcional: sem a lista, a tela abre
    agora = trad.agora_brt()
    return render_template(
        "solic.html", conta=_conta(), aba="solic", clientes=trad.clientes(assets),
        todos_cliente=trad.TODOS_CLIENTE, todos_usina=trad.TODOS_USINA, todos_tipo=trad.TODOS_TIPO,
        grupos=tipos.get("grupo") or [], c1=tipos.get("classif1") or [], c2=tipos.get("classif2") or [],
        temas=sw.temas_para_tela(), pessoas=pessoas, sugestao=trad.sugestao(assets, request.args),
        agora=agora.strftime("%Y-%m-%dT%H:%M"),
        # +2 dias: o mesmo default da data sugerida no app (`SolicitacaoTab.reset`)
        sugerida=(agora.replace(hour=8, minute=0) + dt.timedelta(days=2)).strftime("%Y-%m-%dT%H:%M"),
        # os anexos (29/10/2026): os limites e os tipos são os do servidor, que confere tudo de novo ao criar
        anexo_aceitar=reg.ACEITAR, anexo_max=reg.MAX_ARQUIVOS, anexo_mb=reg.MAX_MB_ARQUIVO,
        anexo_total_mb=reg.MAX_MB_TOTAL, anexo_tipos=reg.tipos_aceitos(),
        ia=contexto_ia())          # a janela do Pedir com IA (15/11/2026), só com a chave da Anthropic no Nexus


@bp.route("/api/solic/subtarefas")
@exige_sessao
def api_subtarefas():
    """As subtarefas que o tema traz — a lista que o supervisor (e o PCM, na Fila) pode editar antes de enviar."""
    tema = (request.args.get("tema") or "").strip()
    tipo_ativo = (request.args.get("tipo") or "").strip()
    subs = sw.subtarefas_do_tema(tema, tipo_ativo)
    return jsonify({"tema": tema, "subtarefas": sp.de_api(subs), "n": len(subs)})


@bp.route("/api/solic/criar", methods=["POST"])
@exige_sessao
def api_criar():
    # os anexos (29/10/2026) vêm em multipart, no molde da Solicitação de Engenharia: `payload` com o mesmo JSON de sempre
    # e cada arquivo em `anexos`; sem anexo, o JSON puro de antes. Só esta rota abre o limite do pedido para eles.
    _abrir_limite()
    corpo, brutos = _corpo_e_anexos()
    erro = sw.validar_criar(corpo)
    if erro:
        return jsonify({"erro": erro}), 400
    assets = api.load_assets_cached()
    por_code = {str(a.get("code") or ""): a for a in assets}
    escolhidos = [por_code[c] for c in (corpo.get("ativos") or []) if c in por_code]
    if not escolhidos:
        return jsonify({"erro": sw.ERRO_SEM_ASSET}), 400
    try:
        # a OS pai (24/10/2026) viaja no bloco [PCM], como o tema e a data sugerida: a solicitação do Fracttal não tem
        # campo para ela, e é a Fila que a manda no id_parent da OS
        os_pai = sw.os_pai_escolhida(corpo.get("os_pai"))
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400
    # os anexos ANTES de criar, com as regras da Solicitação de Engenharia (tipo, tamanho, conteúdo que bate com a
    # extensão): anexo recusado = nenhuma solicitação criada
    anexos, erro = reg.anexos(brutos, nada=" Nenhuma solicitação foi criada.")
    if erro:
        return jsonify({"erro": erro}), 400
    obs = sw.observacao(corpo.get("observacao") or "", corpo.get("tema") or "",
                        corpo.get("tecnico") or "", corpo.get("data_sugerida") or "",
                        corpo.get("subtarefas") or [], os_pai=os_pai, anexos=[a["nome"] for a in anexos])
    desc = str(corpo.get("descricao") or "").strip()
    campos = dict(id_type=corpo.get("grupo") or None, id_type_2=corpo.get("classif2") or None,
                  observation=obs, date_incident=sw.data_brt(corpo.get("data")),
                  is_urgent=bool(corpo.get("urgente")),
                  desc_type_1=corpo.get("classif1_txt") or "", desc_type=corpo.get("grupo_txt") or "",
                  desc_type_2=corpo.get("classif2_txt") or "")
    # uma chamada por ativo, cada uma com o nome DELE na frente do título (`titulo_do_ativo`): a de lote repetiria a
    # mesma descrição em todas, e o lote já era uma chamada por ativo. As frases do tipo são as do Histórico (1 h).
    frases = _memo(("frases_ativo",), 3600, lambda: ativo_curto.frases(api._read_asset_cache() or []))
    res = []
    for a in escolhidos:
        res += api.create_solicitacoes_bulk([a], sw.titulo_do_ativo(desc, a, frases), corpo.get("classif1"), **campos)
    _esquecer_lista()
    out = sw.mensagem_bulk(res)
    if anexos:
        # cada solicitação criada guarda os anexos com o nº dela; vão para a OS quando o PCM aprovar na Fila
        numeros = [r.get("id_code") for r in res if r.get("ok") and r.get("id_code")]
        falhou = []
        for n in numeros:
            try:
                solic_anexos.guardar(n, anexos)
            except OSError as e:
                falhou.append("%s (%s)" % (n, e))
        if numeros:
            out["mensagem"] = (out.get("mensagem") or "") + (
                "\n%d anexo(s) guardado(s) no Nexus: vão para a OS quando o PCM aprovar na Fila." % len(anexos))
        if falhou:
            out["mensagem"] += "\nNão consegui guardar os anexos da(s) solicitação(ões) " + ", ".join(falhou) + "."
            out["falhas"] = (out.get("falhas") or 0) + len(falhou)
    return jsonify(out)


@bp.errorhandler(RequestEntityTooLarge)
def _pedido_grande(_e):
    """A tela confere os anexos antes de enviar; passou do limite mesmo assim, a resposta é JSON legível (e não um 413
    em HTML), e nada foi criado: o corpo nem chegou a ser lido."""
    limite = (request.max_content_length or reg.LIMITE_PEDIDO) // reg.MB
    return jsonify({"erro": "Os anexos passam de %d MB no total. Nenhuma solicitação foi criada." % limite}), 413


@bp.route("/api/solic/<id_code>/anexo-guardado")
@exige_sessao
def api_anexo_guardado(id_code):
    """Um anexo guardado da solicitação (o que ainda não foi para a OS), aberto no navegador: o PDF no leitor, a foto
    na tela. Só um nome que está na pasta da solicitação (`solic_anexos.ler`)."""
    nome = request.args.get("nome") or ""
    dados = solic_anexos.ler(id_code, nome)
    if dados is None:
        abort(404)
    tipo = mimetypes.guess_type(nome)[0] or "application/octet-stream"
    ascii_ = nome.encode("ascii", "ignore").decode().replace('"', "") or "anexo"
    return Response(dados, mimetype=tipo, headers={
        "Content-Disposition": "inline; filename=\"%s\"; filename*=UTF-8''%s" % (ascii_, quote(nome, safe="")),
        "Cache-Control": "private, no-store"})


def _link_guardado(id_code, nome) -> str:
    return "/os/api/solic/%s/anexo-guardado?nome=%s" % (id_code, quote(nome, safe=""))


# ── o painel ────────────────────────────────────────────────────────────────────────────────
@bp.route("/solicitacao/painel")
@exige_sessao
def painel():
    """O Painel (`_Painel`): o kanban das três colunas, até 40 cartões em cada uma (a contagem diz o total), com a busca
    na própria tela. O cartão inteiro abre a Fila nele: pendente para analisar, das outras colunas só para ler."""
    _indice_ativos()
    lista = _lista(request.args.get("atualizar") == "1")
    cartoes = {c: [] for c, _r, _a in sw.COLUNAS}
    fora = []
    for s in lista:
        c = s.get("_coluna")
        if c in cartoes:
            cartoes[c].append(sw.cartao(s))
        else:                     # devolvidas para refazer: fora do quadro, só a contagem (e a busca as conta também)
            fora.append(sw.cartao(s)["busca"])
    return render_template("solic_painel.html", conta=_conta(), aba="solic", nav="painel", nav_pcm=sw.NAV_PCM,
                           colunas=sw.COLUNAS, cartoes=cartoes, fora=fora, por_coluna=sw.POR_COLUNA,
                           # fora da Área PCM o cartão abre a ficha da solicitação no Histórico, e não a Fila
                           pode_pcm=bool(_area_pcm().get("pode", True)))


# ── a fila do PCM ───────────────────────────────────────────────────────────────────────────
@bp.route("/solicitacao/fila")
@exige_sessao
def fila():
    """A Fila do PCM (`_Fila`): as pendentes à esquerda, a ficha da escolhida à direita — o pedido, a decisão, o tema e as
    subtarefas —, e a OS nascendo na aprovação. `?sel=<nº>` abre nela; se ela já saiu da fila (o Painel abriu uma
    em andamento ou finalizada), ela entra no fim da lista SÓ PARA LER, como o `set_somente_leitura` do app."""
    negado = _sem_area_pcm_pagina("Fila do PCM", "fila")
    if negado:
        return negado
    # a volta do "Recarregar o catálogo de ativos" (que pediu os ativos novos ao leitor do servidor e voltou na hora): espera a
    # leitura em curso, poucos segundos, para a ficha já achar o ativo cadastrado agora, e a tela diz como ela terminou
    desfecho = api.esperar_os_novos() if request.args.get("novos") == "1" else None
    cat = _indice_ativos()
    forcar = request.args.get("atualizar") == "1"
    lista, pessoas, etiquetas, tipos, status = _ao_mesmo_tempo(lambda: _lista(forcar), _pessoas, _etiquetas, _tipos,
                                                               _status_cat)
    pend = [s for s in lista if s.get("_coluna") == sw.PENDENTE]
    sel = (request.args.get("sel") or "").strip()
    leitura = ""
    if sel and not any(str(s.get("id_code")) == sel for s in pend):
        alvo = next((s for s in lista if str(s.get("id_code")) == sel), None)
        if alvo is not None:
            pend, leitura = pend + [alvo], sel
        else:
            sel = ""
    agora = dt.datetime.now(dt.timezone.utc)
    fichas = [_ficha(s, cat, agora) for s in pend]
    for f in fichas:                     # os anexos da Nova solicitação que vão para a OS ao aprovar (29/10/2026)
        f["anexos_nexus"] = [dict(a, url=_link_guardado(f["id"], a["nome"]), tam=reg.tamanho_br(a["tamanho"]))
                               for a in solic_anexos.listar(f["id"])]
    return render_template(
        "solic_fila.html", conta=_conta(), aba="solic", nav="fila", nav_pcm=sw.NAV_PCM,
        fichas=fichas, sel=sel, leitura=leitura,
        n_hoje=sum(1 for f in fichas if f["hoje"] and str(f["id"]) != leitura),
        # o id do responsável é o id_personnel do api.get_responsaveis (= id_responsible da OS, como no app)
        pessoas=[{"id": p.get("id_personnel"), "nome": p.get("name") or ""} for p in pessoas if p.get("id_personnel")],
        etiquetas=[{"id": e.get("id"), "nome": e.get("description") or ""} for e in etiquetas if e.get("id")],
        # todos os tipos do Fracttal, a Inspeção também (de 18 a 30/11/2026 ela ficou de fora: ver o `api.py`)
        tipos=[t.get("description") for t in (tipos.get("tipos") or []) if t.get("description")],
        cl1=[t.get("description") for t in (tipos.get("c1") or []) if t.get("description")],
        cl2=[t.get("description") for t in (tipos.get("c2") or []) if t.get("description")],
        status=[{"id": i, "cod": cod, "rot": rot} for i, cod, rot in status],
        temas=sw.temas_da_fila(), tipos_sub=sw.TIPOS_SUB, tipo_padrao=sw.TIPO_PADRAO,
        classif1_padrao=sw.CLASSIF1_PADRAO, nenhuma=sw.SEM_CLASSIF, etiqueta_perf=sp.ETIQUETA_PERFORMANCE,
        tempo_padrao=api.DURACAO_OS_AVULSA, juntar_max=api.JUNTAR_MAX,
        # de quando é o catálogo de ativos (as duas horas no `title`, Ruling AL) e se o servidor lê os novos sozinho (o link
        # dele demora segundos, não minutos); na volta do link do catálogo, o desfecho da busca dos novos, e a leitura recusada
        # ou o download que falhou, com o texto do SERVIDOR: a URL só traz o sinal (`?recusa=1`, `?falha=1`), e nenhum texto
        # dela vai à tela (revisão 1 da 2.2: qualquer link punha qualquer frase na faixa)
        ativos_de=api.ativos_de(), ativos_de_titulo=api.ativos_de_titulo(), leitor=ativos_central.leitor_pronto(),
        novos_txt=(desfecho or {}).get("texto") or "",
        recusa=api.aviso_da_recusa() if request.args.get("recusa") else "",
        falha=api.aviso_da_falha() if request.args.get("falha") else "")


@bp.route("/api/solic/<id_code>")
@exige_sessao
def api_detalhe(id_code):
    """Uma solicitação lida do Fracttal NA HORA (a que não está na lista: o Histórico busca pelo nº)."""
    row = api._solicitacao_row(id_code)
    if not row:
        return jsonify({"erro": "Não achei a solicitação nº %s." % id_code}), 404
    s = sw.linha(api._req_row_to_d(row, api._code_to_loc()))
    tipo = _tipo_do_ativo(s, _indice_ativos())
    subs = s.get("_subs") or sp.de_api(sw.subtarefas_do_tema(s.get("_tema") or "", tipo or ""))
    return jsonify(dict(
        sw.linha_hist(s), id_code=s.get("id_code"), descricao=s.get("descricao_full") or s.get("descricao"),
        ativo_curto=s.get("_ativo"), relato=s.get("_relato"), tema=s.get("_tema"), tema_nome=s.get("_tema_nome"),
        tecnico=s.get("_tecnico"), data_sugerida=s.get("_data_sug"), coluna=s.get("_coluna"),
        subtarefas=subs, ativo_ok=tipo is not None, ativo_aviso="" if tipo is not None else sw.ERRO_SEM_ASSET))


@bp.route("/api/solic/<id_code>/aprovar", methods=["POST"])
@exige_sessao
def api_aprovar(id_code):
    """Vira OS numerada (`_Fila._aprovar`). O ativo é resolvido AQUI, e não enviado pela tela (ver o topo do módulo); o
    título, as subtarefas (com o anexo), o tipo, as classificações, as etiquetas e a OS pai são os da ficha."""
    negado = _sem_area_pcm_api()
    if negado:
        return negado
    corpo = request.get_json(silent=True) or {}
    if not corpo.get("id_responsible"):
        return jsonify({"erro": "Escolha o responsável pela OS. Sem responsável a tarefa é criada "
                                "mas NÃO vira OS numerada — ela fica pendente no kanban do "
                                "Fracttal e ninguém a vê."}), 400
    row = api._solicitacao_row(id_code)
    if not row:
        return jsonify({"erro": "Não achei a solicitação nº %s." % id_code}), 404
    s = sw.linha(api._req_row_to_d(row, api._code_to_loc()))
    asset = _ativo_para_aprovar(s)
    if not asset:
        return jsonify({"erro": sw.ERRO_SEM_ASSET}), 400
    # a lista da TELA (o PCM pode ter editado); a tela que esvaziou a lista leva a base, como o app
    # (`editor_subs.para_api() or sp.subtarefas_base()`); sem a chave (quem chama sem a ficha), as do tema
    subs = corpo.get("subtarefas")
    if subs is None:
        subs = sw.subtarefas_do_tema(s.get("_tema") or "", asset.get("tipo") or "")
    else:
        subs = sw.subs_para_api(subs) or sp.subtarefas_base()
    titulo = str(corpo.get("titulo") or corpo.get("descricao") or s.get("descricao_full") or "").strip()
    try:
        id_parent = int(corpo.get("id_parent")) if corpo.get("id_parent") not in (None, "") else None
    except (TypeError, ValueError):
        return jsonify({"erro": "OS pai inválida: escolha a OS na lista que aparece ao digitar o número."}), 400
    # a OS nasce PROGRAMADA na data sugerida da solicitação (15/10/2026, Levi: "No OS Creator em fila a OS programada do
    # PCM tem que ser a data sugerida da solicitação!"); sem data sugerida legível, como antes (programada agora). A
    # sugerida vem da própria solicitação (o bloco [PCM]). O PCM pode trocá-la no "Data:" da decisão, como no app
    # (20/10/2026, o programador do PCM: "não consigo alterar a data, o campo não abre mais"): a do campo vale.
    prog = sw.data_sugerida_dt(s.get("_data_sug"))
    if str(corpo.get("data_programada") or "").strip():
        prog = sw.data_programada_escolhida(corpo.get("data_programada"))
        if prog is None:
            return jsonify({"erro": "Data programada inválida: escolha o dia e a hora no campo Data da decisão."}), 400
    # o TEMPO ESTIMADO da tarefa (21/10/2026, Levi: "Gostaria que o PCM conseguisse mudar o tempo estimado para cada
    # atividade na fila de PCM"): o do campo vale; sem ele (o PCM não mexeu), o de sempre do `create_os_rpc`
    dur = None
    if corpo.get("duracao") not in (None, ""):
        dur = sw.duracao_escolhida(corpo.get("duracao"))
        if dur is None:
            return jsonify({"erro": "Tempo estimado inválido: escreva de 00:01 a 23:59 (HH:mm) no campo da decisão."}), 400
    res = api.aprovar_solicitacao(
        asset, titulo, subs, s.get("id_code"), corpo.get("id_responsible"), corpo.get("responsavel") or "",
        # a nota da OS é o que a PESSOA escreveu: o bloco [PCM] (tema, data sugerida, subtarefas) é o transporte da Fila e
        # ia inteiro para a nota (15/11/2026, Levi: "As subtarefa, nota da OS não deveria estar aparecendo")
        tipo=corpo.get("tipo") or sw.TIPO_PADRAO, note=sp.sem_bloco(s.get("observacao") or ""),
        etiqueta_ids=corpo.get("etiquetas") or None, id_parent=id_parent,
        classif=(corpo.get("classif1") or "", corpo.get("classif2") or ""), prog_date=prog, duracao=dur)
    out = sw.mensagem_aprovacao(res, id_code)
    if out.get("ok"):
        out["programada"] = prog.strftime("%d/%m/%Y %H:%M") if prog else ""
        out["tempo"] = sw.tempo_hhmm(dur or api.DURACAO_OS_AVULSA)
        out = _levar_anexos(out, s.get("id_code") or id_code)
    lista_central.criadas(res)         # a OS que a aprovação criou entra na lista central na hora (31/10/2026, tarefa 3.3)
    if out.get("ok") and AO_APROVAR is not None:
        conta = session.get("conta") or {}
        try:
            AO_APROVAR({"solicitacao": s.get("id_code") or id_code, "solicitante": s.get("criado_por") or "",
                        "folio": out.get("folio"), "id_work_order": out.get("id_work_order"),
                        "aprovador": conta.get("nome") or "", "aprovador_email": conta.get("email") or ""})
        except Exception:              # noqa: BLE001 — o aviso nunca derruba a aprovação (a OS já nasceu no Fracttal)
            pass
    if out.get("ok") or (res or {}).get("ok"):
        _esquecer_lista()              # nasceu OS (ou a tarefa): a solicitação saiu da fila para todo mundo
    return (jsonify(out), 200) if out.get("ok") else (jsonify({"erro": out["mensagem"]}), 400)


@bp.route("/api/solic/juntar", methods=["POST"])
@exige_sessao
def api_juntar():
    """VÁRIAS solicitações numa OS só (30/11/2026, o PCM: "Algumas pessoas solicitam várias SSs pra uma mesma OS, aí eu preciso
    fazer esse processo na mão pelo Fracttal, porque não consigo juntar todas as SS em uma OS só no Nexus"). No Fracttal web ela
    cria uma tarefa por SS, marca as que vão juntas nas Tarefas Pendentes e clica em "Criar OS" com o técnico; aqui é o mesmo
    caminho (`api.aprovar_solicitacoes_juntas`). O que é da OS inteira (técnico, data, tipo, classificações, etiquetas) vem da
    janela do Juntar; o título, as subtarefas e o tempo de cada SS, da ficha dela (`itens`), e sem eles, os da ficha lida aqui.
    O ativo de cada uma é resolvido AQUI, como no aprovar. Nada é criado se alguma SS não tiver o ativo no catálogo."""
    negado = _sem_area_pcm_api()
    if negado:
        return negado
    corpo = request.get_json(silent=True) or {}
    ids = []
    for x in corpo.get("ids") or []:
        x = str(x).strip()
        if x and x not in ids:
            ids.append(x)
    if len(ids) < 2:
        return jsonify({"erro": "Marque pelo menos duas solicitações para juntar numa OS."}), 400
    if len(ids) > api.JUNTAR_MAX:
        return jsonify({"erro": "Uma OS junta até %d solicitações; marque menos." % api.JUNTAR_MAX}), 400
    if not corpo.get("id_responsible"):
        return jsonify({"erro": "Escolha o técnico da OS. Sem ele as tarefas nascem e NÃO viram OS numerada — ficam "
                                "pendentes no kanban do Fracttal e ninguém as vê."}), 400
    prog = None
    if str(corpo.get("data_programada") or "").strip():
        prog = sw.data_programada_escolhida(corpo.get("data_programada"))
        if prog is None:
            return jsonify({"erro": "Data programada inválida: escolha o dia e a hora no campo Data."}), 400
    pedidos = corpo.get("itens") if isinstance(corpo.get("itens"), dict) else {}
    itens, sols, sugeridas = [], [], []
    for idc in ids:
        row = api._solicitacao_row(idc)
        if not row:
            return jsonify({"erro": "Não achei a solicitação nº %s. Nada foi criado." % idc}), 404
        s = sw.linha(api._req_row_to_d(row, api._code_to_loc()))
        asset = _ativo_para_aprovar(s)
        if not asset:
            return jsonify({"erro": "Solicitação %s: %s Nada foi criado." % (idc, sw.ERRO_SEM_ASSET)}), 400
        p = pedidos.get(idc) if isinstance(pedidos.get(idc), dict) else {}
        subs = p.get("subtarefas")
        if subs is None:      # sem a ficha: a do supervisor (o bloco [PCM]) ou a do tema, como a ficha mostra
            subs = (sw.subs_para_api(s.get("_subs")) if s.get("_subs") else None) or \
                sw.subtarefas_do_tema(s.get("_tema") or "", asset.get("tipo") or "")
        else:
            subs = sw.subs_para_api(subs) or sp.subtarefas_base()
        dur = None
        if p.get("duracao") not in (None, ""):
            dur = sw.duracao_escolhida(p.get("duracao"))
            if dur is None:
                return jsonify({"erro": "Solicitação %s: tempo estimado inválido (de 00:01 a 23:59). Nada foi criado."
                                        % idc}), 400
        titulo = str(p.get("titulo") or "").strip() or sw.ficha(s, asset)["titulo"]
        itens.append({"asset": asset, "descricao": titulo, "subtarefas": subs, "id_request": s.get("id_code") or idc,
                      "note": sp.sem_bloco(s.get("observacao") or ""), "duracao": dur})
        sols.append(s)
        sugeridas.append(sw.data_sugerida_dt(s.get("_data_sug")))
    if prog is None:          # sem a data da janela: a mais cedo das sugeridas (sem nenhuma, agora)
        prog = min((d for d in sugeridas if d), default=None)
    res = api.aprovar_solicitacoes_juntas(
        itens, corpo.get("id_responsible"), corpo.get("responsavel") or "", tipo=corpo.get("tipo") or sw.TIPO_PADRAO,
        etiqueta_ids=corpo.get("etiquetas") or None, classif=(corpo.get("classif1") or "", corpo.get("classif2") or ""),
        prog_date=prog)
    out = sw.mensagem_juntas(res, ids)
    if out.get("ok"):
        out["programada"] = prog.strftime("%d/%m/%Y %H:%M") if prog else ""
        out = _levar_anexos_de_varias(out, [s.get("id_code") or i for s, i in zip(sols, ids)])
    lista_central.criadas(res)
    if out.get("ok") and AO_APROVAR is not None:
        conta = session.get("conta") or {}
        entraram = {str(x) for x in out.get("entraram") or []}
        for s in sols:
            if str(s.get("id_code")) not in entraram:
                continue
            try:
                AO_APROVAR({"solicitacao": s.get("id_code"), "solicitante": s.get("criado_por") or "",
                            "folio": out.get("folio"), "id_work_order": out.get("id_work_order"),
                            "aprovador": conta.get("nome") or "", "aprovador_email": conta.get("email") or ""})
            except Exception:          # noqa: BLE001 — o aviso nunca derruba a aprovação (a OS já nasceu no Fracttal)
                pass
    if out.get("ok") or (res or {}).get("ok"):
        _esquecer_lista()
    return (jsonify(out), 200) if out.get("ok") else (jsonify({"erro": out["mensagem"]}), 400)


@bp.route("/api/solic/<id_code>/status", methods=["POST"])
@exige_sessao
def api_status(id_code):
    """Mudar o status / devolver ao supervisor. O MOTIVO é obrigatório aqui, e no Fracttal não é.

    É escolha, a mesma do app: status trocado sem motivo vira o tipo de registro que ninguém
    consegue explicar três meses depois."""
    negado = _sem_area_pcm_api()
    if negado:
        return negado
    corpo = request.get_json(silent=True) or {}
    motivo = str(corpo.get("motivo") or "").strip()
    if not motivo:
        return jsonify({"erro": "Escreva o motivo — ele fica no histórico da solicitação."}), 400
    codigo = str(corpo.get("codigo") or "").strip()
    alvo = next((t for t in api.STATUS_SOLICITACAO if t[1] == codigo), None)
    if not alvo:
        return jsonify({"erro": "Escolha um status da lista."}), 400
    api.mudar_status_solicitacao(id_code, alvo[0], alvo[1], motivo)
    _esquecer_lista()
    return jsonify({"ok": True, "status": alvo[2],
                    "mensagem": "A solicitação %s passou para “%s”." % (id_code, alvo[2])})


@bp.route("/api/solic/<id_code>/observacao", methods=["POST"])
@exige_sessao
def api_observacao(id_code):
    """Reescreve a observação MANTENDO o bloco [PCM] (`_Fila._gravar_obs`: relato + linha em branco + bloco).

    Gravar só o texto novo apagaria tema, técnico e subtarefas editadas — e a fila perderia a
    sugestão que justifica ela existir."""
    negado = _sem_area_pcm_api()
    if negado:
        return negado
    corpo = request.get_json(silent=True) or {}
    row = api._solicitacao_row(id_code)
    if not row:
        return jsonify({"erro": "Não achei a solicitação nº %s." % id_code}), 404
    bloco = sp.so_bloco(str(row.get("observation") or ""))
    relato = str(corpo.get("relato") or "").strip()
    api.editar_observacao_solicitacao(id_code, (relato + "\n\n" + bloco).strip() if bloco else relato)
    _esquecer_lista()
    return jsonify({"ok": True, "mensagem": "Observação da solicitação %s gravada no Fracttal." % id_code})


# ── histórico ────────────────────────────────────────────────────────────────────────────────
def _com_a_data_da_os(linhas: list) -> list:
    """A data em que a OS gerada foi criada (Levi, 25/11/2026: "qual foi a OS gerada, quando a OS foi criada"), da lista
    central de OS, pelo id da OS e, sem ele, pelo nº: nada vai ao Fracttal. A OS que a lista não tem (mais velha que a
    janela dela, ou a lista ainda sem leitura) fica sem a data."""
    try:
        import os_central
        lista = os_central.atual()
    except Exception:                                    # noqa: BLE001 — sem a lista central: a coluna fica vazia
        lista = None
    for l in linhas:
        rec = None
        if lista is not None:
            try:
                rec = lista.por_id.get(int(l.get("id_work_order")))
            except (TypeError, ValueError):
                rec = None
            if rec is None and l.get("os_folio"):
                rec = lista.por_folio.get(str(l["os_folio"]))
        l["os_criada"] = sw.data_br(rec.data) if rec is not None and rec.data else ""
    return linhas


@bp.route("/solicitacao/historico")
@exige_sessao
def historico():
    """O Histórico (`HistoricoSolic`): tudo o que já passou pela fila — inclusive as "Reabertas (refazer)", que o painel
    esconde —, com os filtros do app (criado por, cliente, usina, tipo de ativo, status e período, que abre nos últimos
    30 dias), a busca, o exportar e a ficha de cada uma (`SolicitacaoDialog`). Os filtros rodam na tela."""
    _indice_ativos()
    lista = _lista(request.args.get("atualizar") == "1")
    hoje = dt.datetime.now(sw.BRT).date()
    return render_template("solic_hist.html", conta=_conta(), aba="solic", nav="hist", nav_pcm=sw.NAV_PCM,
                           linhas=_com_a_data_da_os([sw.linha_hist(s) for s in lista]),
                           busca=(request.args.get("busca") or "").strip(),
                           de=(hoje - dt.timedelta(days=30)).isoformat(), ate=hoje.isoformat())


@bp.route("/api/solic/historico")
@exige_sessao
def api_historico():
    """A lista do Histórico de novo do Fracttal, sem recarregar a página: o "↻" e a atualização de 15 em 15 minutos do
    app (`_auto_refresh`) mantêm os filtros que a pessoa marcou."""
    _indice_ativos()
    return jsonify({"linhas": _com_a_data_da_os([sw.linha_hist(s) for s in _lista(True)])})


@bp.route("/api/solic/<id_code>/anexos")
@exige_sessao
def api_anexos(id_code):
    """Os anexos da solicitação (a ficha do Histórico: Imagens × Documentos): os do Fracttal e os guardados no Nexus que
    ainda não foram para a OS (29/10/2026)."""
    lista = [{"nome": a.get("nome") or "arquivo", "url": a.get("url") or "", "imagem": bool(a.get("is_image"))}
             for a in (api.get_solic_anexos(id_code) or [])]
    lista += [{"nome": a["nome"], "url": _link_guardado(id_code, a["nome"]), "guardado": True,
               "imagem": reg.TIPOS_ANEXO.get(os.path.splitext(a["nome"])[1].lower(), ("", ""))[1] == "imagem"}
              for a in solic_anexos.listar(id_code)]
    return jsonify({"anexos": lista})


def _levar_anexos(out: dict, id_code) -> dict:
    """Os anexos guardados da solicitação sobem na tarefa da OS que acabou de nascer (Levi, 29/10/2026: "quando o PCM
    gere uma OS pela fila de PCM com aquela solicitação o anexo vá junto!"), pelo caminho dos anexos da Engenharia
    (`solic_eng_web.anexar`: nenhum erro escapa, a mensagem diz o que subiu e o que não). O que subiu sai do servidor; o
    que falhou fica guardado."""
    guardados = solic_anexos.listar(id_code)
    if not guardados or not out.get("id_work_order"):
        return out
    anexos_ok = [dict(g, bytes=solic_anexos.ler(id_code, g["nome"])) for g in guardados]
    alvos = [{"folio": out.get("folio"), "id_work_order": out["id_work_order"]}]
    with api._ExecutorComContexto(max_workers=reg.ENVIOS_PARALELOS) as ex:
        resultados = reg.anexar(alvos, anexos_ok, api.attach_imagem_os, api._ids_tarefas_da_os, mapa=ex.map)
    solic_anexos.apagar(id_code, [r["nome"] for r in resultados if r["ok"] and not r["falhas"]])
    return reg.com_anexos(out, resultados, len(anexos_ok))


def _levar_anexos_de_varias(out: dict, ids: list) -> dict:
    """Os anexos guardados de cada SS juntada sobem na OS (como o `_levar_anexos` de uma): na tarefa da SS quando a OS tem uma
    tarefa por SS, na mesma ordem (o `os_juntar` casa assim as fotos); senão, na 1ª tarefa da OS. Uma mensagem só, no fim."""
    if not out.get("id_work_order"):
        return out
    guardados = [(i, g) for i in ids for g in solic_anexos.listar(i)]
    if not guardados:
        return out
    try:
        tarefas = api._ids_tarefas_da_os(out["id_work_order"]) or []
    except Exception:                  # noqa: BLE001 — o reg.anexar diz a falha de cada envio
        tarefas = None
    alvos = [{"folio": out.get("folio"), "id_work_order": out["id_work_order"]}]
    resultados = []
    with api._ExecutorComContexto(max_workers=reg.ENVIOS_PARALELOS) as ex:
        for k, i in enumerate(ids):
            meus = [g for j, g in guardados if j == i]
            if not meus:
                continue
            if tarefas is not None and len(tarefas) == len(ids):
                def da_os(_wo, t=tarefas[k]):
                    return [t]
            else:
                da_os = api._ids_tarefas_da_os
            anexos_ok = [dict(g, bytes=solic_anexos.ler(i, g["nome"])) for g in meus]
            rs_ = reg.anexar(alvos, anexos_ok, api.attach_imagem_os, da_os, mapa=ex.map)
            solic_anexos.apagar(i, [r["nome"] for r in rs_ if r["ok"] and not r["falhas"]])
            resultados += rs_
    return reg.com_anexos(out, resultados, len(guardados))


@bp.route("/api/solic/<id_code>/cancelar", methods=["POST"])
@exige_sessao
def api_cancelar(id_code):
    """"Cancelar solicitação" da ficha do Histórico (`cancelar_solic.py`): o status vai para Cancelada, com a nota
    (opcional). Quem autoriza é a conta da pessoa no Fracttal: sem permissão, ele recusa e a ficha mostra o motivo."""
    nota = str((request.get_json(silent=True) or {}).get("nota") or "").strip()
    api.cancelar_solicitacao(id_code, nota)
    _esquecer_lista()
    return jsonify({"ok": True, "mensagem": "Solicitação Nº %s cancelada." % id_code})


# ── temas ────────────────────────────────────────────────────────────────────────────────────
def _temas_da_tela(itens) -> list:
    return [sw.tema_para_tela(t) for t in (itens or [])]


@bp.route("/solicitacao/temas")
@exige_sessao
def temas():
    """Os Temas (`TemasTab`): a lista à esquerda, o cadastro à direita, salvar por tema e arquivar em vez de excluir. Lê o
    BANCO na hora, como o app ao entrar na tela; com o banco fora mostra os temas do código, avisando, e não grava."""
    negado = _sem_area_pcm_pagina("Temas", "temas")
    if negado:
        return negado
    cat = _indice_ativos()
    erro = ""
    try:
        itens = ts.do_banco()
        if not itens:
            itens, erro = ts.da_semente(), "O banco ainda não tem temas — mostrando os do app."
    except Exception as e:                                  # noqa: BLE001
        itens, erro = ts.da_semente(), "Erro ao carregar do banco: %s — mostrando os temas do app." % str(e)[:140]
    nomes = sorted({str(e.get("description") or "").strip() for e in _etiquetas()} - {""}, key=str.lower)
    return render_template("solic_temas.html", conta=_conta(), aba="solic", nav="temas", nav_pcm=sw.NAV_PCM,
                           temas=_temas_da_tela(itens), erro=erro, etiquetas=nomes, tipos=cat.tipos,
                           tipos_os=sw.TIPOS_OS, classif1=sw.CLASSIF1_TEMA, tipos_sub=sw.TIPOS_SUB,
                           pode_gravar=ts.pode_gravar())


def _depois_de_gravar_tema():
    """O tema gravado vale NA HORA neste servidor (Nova solicitação e Fila), e a tela recebe a lista do banco. Relê do
    banco e aplica só o que veio dele: a semente por cima, por uma queda de rede logo depois de gravar, desfaria os temas
    do PCM em memória (o `garantir` acerta na próxima janela)."""
    try:
        itens = ts.do_banco()
    except Exception:                                       # noqa: BLE001
        return None
    if itens:
        ts.aplicar_no_spec(itens)
    _esquecer_lista()                                       # o nome do tema mora em cada linha da lista
    return _temas_da_tela(itens)


def _erro_banco(e):
    if isinstance(e, PermissionError):
        return jsonify({"erro": str(e)}), 403
    return jsonify({"erro": "O banco da Gridco não respondeu: %s" % str(e)[:160]}), 502


@bp.route("/api/solic/temas/salvar", methods=["POST"])
@exige_sessao
def api_tema_salvar():
    """"Salvar tema" (`TemasTab._salvar`): nome obrigatório, a chave nasce do nome e nunca muda depois, nome repetido
    não entra. RELÊ o banco antes (o `temas_store.salvar` acha a linha pela chave, nunca pelo número da linha)."""
    negado = _sem_area_pcm_api()
    if negado:
        return negado
    try:
        atuais = ts.do_banco()
    except Exception as e:                                  # noqa: BLE001
        return _erro_banco(e)
    novo, erro = sw.tema_para_salvar(request.get_json(silent=True) or {}, atuais)
    if erro:
        return jsonify({"erro": erro}), 400
    try:
        ts.salvar(novo)
    except (PermissionError, requests.RequestException) as e:
        return _erro_banco(e)
    return jsonify({"ok": True, "chave": novo["chave"], "temas": _depois_de_gravar_tema(),
                    "mensagem": "salvo — vale para as próximas OS"})


@bp.route("/api/solic/temas/<chave>/arquivar", methods=["POST"])
@exige_sessao
def api_tema_arquivar(chave):
    """Arquivar (ou desarquivar): o tema some da escolha na Solicitação e na Fila, e as OS que já nasceram com ele não
    mudam. Excluir não existe — um tema usado em 751 solicitações não pode sumir."""
    negado = _sem_area_pcm_api()
    if negado:
        return negado
    on = bool((request.get_json(silent=True) or {}).get("arquivar", True))
    try:
        ts.arquivar(chave, on)
    except KeyError:
        return jsonify({"erro": "Esse tema não está no banco."}), 404
    except (PermissionError, requests.RequestException) as e:
        return _erro_banco(e)
    return jsonify({"ok": True, "chave": chave, "temas": _depois_de_gravar_tema(),
                    "mensagem": "arquivado — some da escolha na Solicitação e na Fila" if on else "desarquivado"})


# ── atualizar e aquecer ──────────────────────────────────────────────────────────────────────
@bp.route("/solicitacao/atualizar")
@exige_sessao
def atualizar():
    """Recarrega o CATÁLOGO DE ATIVOS e volta à Fila (o aviso "não consegui identificar o ativo" da ficha leva aqui).
    Existe porque a causa mais comum desse aviso é catálogo velho — um ativo cadastrado hoje de manhã. Com o leitor do
    servidor pronto (31/10/2026), pede os ativos NOVOS por trás e volta na hora, com `novos=1` (a Fila espera essa leitura,
    poucos segundos); sem ele (o PC), baixa o catálogo pelo RPC com a sessão de quem clicou e, se o catálogo já está sendo
    baixado por trás, espera esse em vez de baixar duas vezes."""
    negado = _sem_area_pcm_pagina("Fila do PCM", "fila")
    if negado:
        return negado
    novos = ativos_central.leitor_pronto()
    # sem o leitor, se o catálogo já está sendo baixado por trás, este pedido espera esse download e o usa (o `force` do
    # `load_assets_cached` confere se o catálogo foi conferido depois do pedido), em vez de baixar duas vezes
    api.load_assets_cached(True)
    _esquecer_lista()
    # este botão é um link que navega: não há JSON, então a volta leva só o SINAL da recusa e da falha (`recusa=1`, `falha=1`),
    # e a Fila mostra o texto do servidor no alto
    sinais = {k: 1 for k, texto in (("novos", novos), ("recusa", api.aviso_da_recusa()), ("falha", api.aviso_da_falha()))
              if texto}
    return redirect(url_for("os_web_solic.fila", sel=request.args.get("sel") or "", atualizar=1, **sinais))


@bp.route("/api/solic/aquecer", methods=["POST"])
@exige_sessao
def api_aquecer():
    """A página do setor PCM pede isto ao abrir: a lista e os catálogos chegam à memória enquanto a pessoa escolhe a
    porta, e o Painel, a Fila ou o Histórico abrem já com eles."""
    _indice_ativos()
    _ao_mesmo_tempo(_lista, _pessoas, _etiquetas, _tipos, _status_cat)
    return ("", 204)
