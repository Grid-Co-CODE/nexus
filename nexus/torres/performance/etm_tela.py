"""Performance › ETMs: os casos das Estações Meteorológicas (Levi, 03/12/2026: um caso por usina, para sempre, com
ciclos; "É interessante também que o Kanban seja no estilo da programação semanal do PCM [...] bora sair do padrão
não"). Só o HTTP; fica num módulo à parte, importado no fim do `__init__` da torre, porque precisa do `bp` (como o
`limitacoes_tela` e o `sala_tela`). A tela veio da Engenharia em 24/11/2026 (Levi: "a parte de ETM agora vem para
performance").

- `GET /t/performance/etm`: o Quadro (as cinco colunas do fluxo no `q-col` do PCM) ou a Lista (`?visao=lista`), com a
  barra e o painel de filtros do Quadro da semana (os filtros repetidos na URL: `cli`, `usina`, `estado`, `origem`,
  `regra`, `resp`, `mes`, e a busca `q`); `?caso=<id>` diz à página qual caso abrir ao carregar. `?releia=<nº>` (a volta
  da OS depois de trocar o responsável) relê só aquela OS; `?atualizar=1` relê tudo por trás.
- `GET /t/performance/etm/os/<nº>`: a página da OS de ETM (a mesma da Engenharia, `_pagina_da_os`), com o painel "Caso
  desta OS". O `POST .../marcar` (as marcações por OS) saiu em 03/12/2026: o estado e o diagnóstico são do caso.
- `GET /t/performance/etm/caso/<id>`: a gaveta do caso (o JSON: os fatos, as OS com as filhas, as ações que a pessoa pode
  e a linha do tempo por ciclo, `performance/etm/linha_do_tempo.py`); `POST` no mesmo endereço: as ações do caso
  (`acoes.executar`); `POST /t/performance/etm/apontar`: o Apontar problema (`acoes.apontar`).
- `GET .../usina/demanda`: o que a janela da Nova demanda precisa (a gaveta do caso a abre).
- O "Chat da usina" (`GET .../usina/comentarios`) e o comentário avulso (`POST .../usina/comentar`) saíram em 03/12/2026
  (R6 do plano): a linha do tempo da gaveta lê os mesmos livros, e o comentário novo vai para o caso (ou para a OS).

A conta dos casos é do `performance/etm/retrato.py` (o livro, as cópias do Fracttal e o cadastro), e o que a tela mostra
sai do `performance/etm/vista.py` (puro): aqui só a leitura, a URL e o render. Quem age (arrastar o cartão, as ações do
caso): o setor Performance e o administrador (`_quem_pode_etm`); todos os outros com a tela leem. O Finalizar em lote
das Estações em Aberto saiu com elas (03/12/2026): o caso se resolve pelo fluxo. O endereço antigo
/t/engenharia/etm/... responde 308 para cá (`torre_engenharia.etm_mudou`), e a marca que o setor tinha em
"engenharia/etm" vale para "performance/etm" (`setor_telas.RENOMEADAS`).
"""
import logging
from datetime import datetime
from urllib.parse import urlencode

from flask import current_app, jsonify, render_template, request, session, url_for

from ..engenharia import BRT, _pagina_da_os, _quem_pode_etm
from . import TORRE, bp


# o começo do comentário do antigo Finalizar pela Performance (25/11/2026, Levi: "deve ser obrigatório, eu coloco um
# comentário [...] na linha do tempo [...] caso aquela ETM venha dar falha de novo, quando eu for clicar vai aparecer a
# linha do tempo inteira dela"), no livro dos comentários da OS (`nexus_engenharia_os`). O Finalizar saiu com os casos
# (03/12/2026); o começo fica porque os comentários de antes o têm (a linha do tempo do caso os mostra como "Finalizada
# pela Performance", `linha_do_tempo`), o Concluir não o conta como 1º comentário da OS e a conferência antiga por OS,
# onde ligada (`NEXUS_ETM_CONFERENCIA_POR_OS=1`), ainda grava com ele
COMENTARIO_FIM = "Finalizado pela Performance: "
NOTA_FIM = "o comentário do Finalizar fica no Nexus"


# ── a tela dos casos (03/12/2026) ────────────────────────────────────────────────────────────────────────────────
# Os estados em que o quadro NÃO sai (R17 do plano, nesta ordem). Sem o livro e sem a cópia do Fracttal, montar os
# casos devolveria cada usina ao estado da virada (os passos automáticos saem da cópia): quadro vazio ou errado é pior
# que dizer.
SEM_LIVRO = "Os casos não puderam ser lidos agora: {}. A tela tenta de novo na próxima visita."
LENDO_CASOS = "Lendo as OS de ETM no Fracttal: os casos aparecem quando a 1ª leitura terminar."
# a mesma frase das ações (`acoes.SEM_VIRADA`), escrita aqui para a tela não carregar o módulo das gravações
SEM_VIRADA = "Os casos começam na virada, que ainda não rodou."
# o quadro sai, com esta linha: sem a cópia das filhas, o caso com filha no Fracttal fica em Aberto até ela chegar
FILHAS_LENDO = "As OS filhas ainda estão sendo lidas: um caso pode aparecer em Aberto em vez de Em tratamento."
# o pé do Sugerido: os descartados dos últimos 30 dias (spec, seção 4.2: "N descartados em 30 dias · ver na lista")
DIAS_DESCARTADOS = 30


def _sem_quadro(r) -> tuple[str, bool]:
    """(o aviso que sai no lugar do quadro, ou "" quando ele sai; se é falha). A falha (o livro que não respondeu, o
    cadastro fora) já leva o `r.erro` no texto e sai na cor do crítico (R19: severidade se comunica por cor); o
    "lendo" e o "sem virada" não são falha. O cadastro fora (`usina_da_os` None com a cópia lida) cai no aviso do
    livro: sem ele nenhuma OS liga à usina, e o quadro vazio diria "nenhum caso" (sem dado não se inventa)."""
    def motivo() -> str:
        t = (r.erro or "o livro dos casos não respondeu").strip().rstrip(".")
        return t[:1].lower() + t[1:]
    if not r.livro_lido:
        return SEM_LIVRO.format(motivo()), True
    if not r.lido:
        return LENDO_CASOS, False
    if not r.virada:
        return SEM_VIRADA, False
    if r.usina_da_os is None:
        return SEM_LIVRO.format(motivo()), True
    return "", False


def _reler_a_os(releia: str) -> str:
    """A volta da OS depois de trocar o responsável relê só aquela OS, num pedido (24/11/2026: a tela inteira são 15, e
    a volta de cada OS relia tudo na hora e esbarrava na cota); o Fracttal que recusa deixa a cópia como estava, e a
    tela diz."""
    from ...performance.etm import leitura
    if not releia.isdigit():
        return ""
    try:
        leitura.reler_os(releia)
    except Exception as e:      # noqa: BLE001 — 429 ou rede: a cópia fica como estava
        logging.warning("ETMs: a OS %s não foi relida (%s: %s)", releia, type(e).__name__, str(e)[:160])
        return (f"Não consegui reler a OS {releia} no Fracttal agora ({type(e).__name__}): ela aparece como estava na "
                "cópia; recarregue em instantes.")
    return ""


def _hora(ts) -> str:
    q = datetime.fromtimestamp(ts, BRT)
    return q.strftime("das %H:%M") if q.date() == datetime.now(BRT).date() else q.strftime("de %d/%m às %H:%M")


def _linhas(ld: dict, r, especial: str, falhou: bool) -> list[str]:
    """As linhas discretas em cima do quadro: o que falhou e não esconde a tela."""
    out = []
    if ld.get("lido") and ld.get("erro"):
        # com cópia (a da memória ou a do disco, 24/11/2026), a recusa não esconde a tela: fica dita
        das = f" {_hora(ld['erro_em'])}" if ld.get("erro_em") else ""
        out.append(f"Releitura{das} recusada pelo Fracttal; mostrando a cópia guardada ({ld['erro']}).")
    if ld.get("erro_setores"):
        motivo = str(ld["erro_setores"]).split(":")[0]
        out.append(f"Sem os setores agora ({motivo}): a leitura do Fracttal separa as OS de ETM pela lista do Quadro "
                   "da equipe e pode deixar alguma de fora; recarregue em instantes.")
    if r.erro and not falhou:           # a falha já disse o erro no aviso
        out.append(r.erro)
    if not especial and not r.filhas_lidas:
        out.append(FILHAS_LENDO)
    elif not especial and r.filhas_erro:
        # R31 da revisão final (04/12/2026): a cópia das filhas que não releu tudo (429, rede) seguia em silêncio, e um
        # caso podia ficar em Aberto sem a filha nova; a tela segue com a cópia guardada e diz
        out.append(f"A releitura das OS filhas e das ligadas à mão não veio inteira ({r.filhas_erro}).")
    return out


def _url(filtros: dict, q: str = "", visao: str = "quadro") -> str:
    """O endereço da tela com estes filtros, repetidos como no Quadro do PCM (`estado=Aberto&estado=Em tratamento`). SEM
    o prefixo: o template o põe pelo `|na_raiz`, como no Quadro do PCM (revisão da Task 11, R21: o `href="{{ url }}"` cru
    não mostra ao varredor do `test_prefixo` de onde o prefixo vem, e um `|na_raiz` sobre o `url_for` dependeria de ele
    reconhecer o prefixo já posto)."""
    from ...performance.etm import vista
    from ...prefixo import sem_raiz
    pares = [("q", q)] if q else []
    for campo, *_ in vista.CAMPOS_PAINEL:
        pares += [(campo, v) for v in sorted(filtros.get(campo) or (), key=vista._norm)]
    if visao == "lista":
        pares.append(("visao", "lista"))
    base = sem_raiz(url_for("torre_performance.etm"))
    return base + ("?" + urlencode(pares) if pares else "")


def _contas(painel: dict, filtros: dict) -> dict:
    """A contagem de cada opção do painel, na conta do `pcm-quadro-filtros.js` (a página reconta ao marcar): o caso que
    passa por todos os campos conta em todos; o que falha num só conta só nele (o campo não filtra a si mesmo). O campo
    sem marca vale o `padrao` dele, quando há (a Lista: o Estado sem marca é "todos menos o Descartado")."""
    campos, valores, padrao = painel["campos"], painel["valores"], painel.get("padrao") or {}
    quer = []
    for c in campos:
        escolhidos = filtros.get(c) or (set(padrao[c]) if c in padrao else None)
        quer.append(None if escolhidos is None else {i for i, v in enumerate(valores[c]) if v in escolhidos})
    contas = [{} for _ in campos]
    for linha in painel["linhas"]:
        falhas = [k for k, q in enumerate(quer) if q is not None and linha[k] not in q]
        for k in (range(len(campos)) if not falhas else falhas if len(falhas) == 1 else ()):
            if linha[k] >= 0:
                v = valores[campos[k]][linha[k]]
                contas[k][v] = contas[k].get(v, 0) + 1
    return dict(zip(campos, contas))


def _etiquetas(filtros: dict, q: str, visao: str) -> list[dict]:
    """As etiquetas do que está aplicado, cada uma com o × que tira só aquele filtro."""
    from ...performance.etm import vista
    out = []
    for campo, rot, _todos, plural in vista.CAMPOS_PAINEL:
        sel = sorted(filtros.get(campo) or (), key=vista._norm)
        if sel:
            sem = {c: v for c, v in filtros.items() if c != campo}
            out.append({"campo": campo, "rot": rot, "texto": sel[0] if len(sel) == 1 else f"{len(sel)} {plural}",
                        "todos": ", ".join(sel), "href": _url(sem, q, visao)})
    return out


def _ordem_da_lista(k: dict) -> tuple:
    """A Lista na ordem do fluxo; em cada estado o mais parado primeiro (o Resolvido e o Descartado, o mais novo)."""
    from ...performance.etm import fluxo
    ordem = list(fluxo.ESTADOS).index(k["estado"]) if k["estado"] in fluxo.ESTADOS else 99
    return ordem, k["dias"] if k["estado"] in ("res", "des") else -k["dias"]


@bp.route("/etm")
def etm():
    """Os casos de ETM no Quadro ou na Lista. A leitura do Fracttal vai sempre por trás (a tela mostra a cópia); sem
    nenhuma cópia, a tela diz que está lendo e volta sozinha em 8 s."""
    from flask import current_app

    from ...engenharia import acompanhamento as AC
    from ...performance.etm import conferencia as C
    from ...performance.etm import fluxo, leitura, livro, vista
    from ...performance.etm import retrato as RT
    leitura.marcar_uso()            # relida por trás nas próximas 2 h (`etm.manter_quente`), e as filhas junto
    C.pedir(current_app._get_current_object())       # a conferência antiga por OS: só onde NEXUS_ETM_CONFERENCIA_POR_OS=1
    aviso_releia = _reler_a_os(str(request.args.get("releia") or ""))
    leitura.pedir_releitura(esperar=False, forcar=request.args.get("atualizar") == "1")
    ld = leitura.dados()
    r = RT.retrato()
    pode, _meu = _quem_pode_etm()
    # a pessoa do login: o administrador da senha age, mas o Apontar e o comentário pedem quem é (spec 8.1)
    pessoa = bool(str((session.get("usuario") or {}).get("email") or "").strip())
    visao = "lista" if request.args.get("visao") == "lista" else "quadro"
    hoje = datetime.now(BRT).date()
    especial, falhou = _sem_quadro(r)
    cartoes = []
    if not especial:
        # a frase do cartão é o problema escrito (05/12/2026) ou o texto de quem apontou, cifrados no livro: abre só os
        # dos ciclos da tela
        apontados = {x for c in r.casos.values() for x in (c.atual.apontado_id, c.atual.problema_id) if x}
        cofre = AC._cofre_ou_nada() if apontados else None
        textos = {str(e.get("id") or "").strip(): livro.abrir(cofre, e) for e in r.eventos
                  if str(e.get("id") or "").strip() in apontados}
        cartoes = [vista.cartao(c, r, textos, hoje) for c in r.casos.values()]
    filtros, q = vista.filtros_da_url(request.args)
    vis = vista.filtrar(cartoes, filtros, q)
    colunas = vista.colunas(vis, hoje)
    # o painel conta o que a visão pode mostrar (spec 8.4): a 1ª versão contava todos os casos, e o Quadro dizia
    # "Cliente X (6)" com 5 cartões (o Resolvido de 60 dias e o Descartado não são coluna; revisão da tarefa 10). A conta
    # "N de M casos" embaixo da barra saiu (Levi, 06/12/2026: "Ali tem 57 casos abertos e logo abaixo tem 64 casos.
    # [...] alguém perguntou isso?"; nenhum script lia o #conta)
    if visao == "lista":
        # todos os casos, os resolvidos antigos inclusive; o descartado só com o filtro de estado (spec 8, item 7)
        ver_des = fluxo.NOME["des"] in (filtros.get("estado") or ())
        linhas = sorted((k for k in vis if k["estado"] != "des" or ver_des), key=_ordem_da_lista)
        painel = vista.painel(cartoes, filtros, q)
        # o Estado sem marca vale "todos menos o Descartado": o descartado conta só na opção dele até ela ser marcada
        painel["padrao"] = {"estado": [v for v in painel["valores"]["estado"] if v != fluxo.NOME["des"]]}
    else:
        linhas = []
        no_quadro = [k for c in vista.colunas(cartoes, hoje) for k in c["cartoes"]]
        painel = vista.painel(no_quadro, filtros, q)
    caso = str(request.args.get("caso") or "")
    return render_template(
        "performance/etm.html", torre=TORRE, tela=TORRE.tela("etm"), especial=especial,
        linhas_erro=_linhas(ld, r, especial, falhou), especial_falhou=falhou,
        visao=visao, colunas=colunas, linhas=linhas, painel=painel,
        # os selos ao lado do título (Levi, 06/12/2026: "só as informações diretas"), com as contas do parecer de antes,
        # sobre todos os casos (não o filtrado); o das sugestões filtra pelo Sugerido, o filtro que a URL já tem
        avisos=vista.avisos(cartoes), url_sugeridos=_url({"estado": {fluxo.NOME["sug"]}}, "", visao),
        contas=_contas(painel, filtros), filtros=filtros, q=q, campos_painel=vista.CAMPOS_PAINEL,
        # o Limpar tudo limpa também a busca, como no Quadro da semana do PCM (R31 da revisão final); o × de cada
        # etiqueta tira só o filtro dela e mantém a busca
        etiquetas=_etiquetas(filtros, q, visao), url_limpar=_url({}, "", visao),
        url_quadro=_url(filtros, q, "quadro"), url_lista=_url(filtros, q, "lista"),
        descartados=sum(1 for k in vis if k["estado"] == "des" and k["dias"] <= DIAS_DESCARTADOS),
        url_descartados=_url(dict(filtros, estado={"Descartado"}), q, "lista"), dias_descartados=DIAS_DESCARTADOS,
        filtrado=bool(filtros or q), pode=pode, sem_ligacao=(r.contas or {}).get("sem_ligacao") or 0,
        sem_hora=(r.contas or {}).get("sem_hora") or 0,     # o passo sem hora legível, fora da dobra (M3 da revisão final)
        nome_estado=fluxo.NOME, dias_resolvido=vista.DIAS_RESOLVIDO, dias_vermelho=vista.DIAS_VERMELHO,
        admin=bool(session.get("admin")),           # o painel do histórico do app de ETM (uma vez, só o administrador)
        # a 1ª leitura em curso recarrega; com o Fracttal recusando (`erro`) a aba esquecida recarregava a página
        # inteira de 8 em 8 s, cada recarga com uma leitura (auditoria de 08/11/2026)
        recarregar=not ld.get("lido") and not ld.get("erro"),
        aviso_releia=aviso_releia,
        # a volta da Nova demanda (`demandas_tela.demanda_nova`, ?etm=1): o aviso dela na tela
        aviso_ok=(request.args.get("ok") or "")[:300], aviso_erro=(request.args.get("erro") or "")[:300],
        dados={"pode": pode, "pessoa": pessoa, "caso": caso if any(k["caso_id"] == caso for k in cartoes) else "",
               # a OS do cartão ("<usina> · OS N", a pai corrente): o Raio X que abre ao lado da gaveta no clique do
               # cartão (rodada 4, Levi, 06/12/2026), sem esperar o JSON da gaveta; "" = Sem OS, só a gaveta
               "casos": {k["caso_id"]: {"usina": k["usina"], "estado": k["estado"],
                                        "os": k["os_topo"][3:] if k["os_topo"].startswith("OS ") else ""}
                         for k in cartoes}},
        usinas_apontar=[] if especial else _usinas_do_apontar(r))


def _usinas_do_apontar(r) -> list[dict]:
    """As usinas do cadastro para o Apontar problema (o campo digitável, spec 8.1: "a usina digitável"): `{"id",
    "rotulo"}`, o rótulo único (a usina com o mesmo nome de outra leva o cliente e, se ainda repete, o número)."""
    from ...performance.etm import vista
    itens = []
    for uid in r.cadastro:
        u = r.usina(uid)
        itens.append((uid, " · ".join(x for x in (u.get("usina"), u.get("cliente")) if x) or f"Usina {uid}"))
    vistos: dict[str, int] = {}
    for _uid, rot in itens:
        vistos[rot] = vistos.get(rot, 0) + 1
    out = [{"id": uid, "rotulo": rot if vistos[rot] == 1 else f"{rot} ({uid})"} for uid, rot in itens]
    return sorted(out, key=lambda x: vista._norm(x["rotulo"]))


# ── a gaveta do caso, as ações e o Apontar (03/12/2026) ─────────────────────────────────────────────────────────────
# Levi, 03/12/2026: "conseguir mover de uma para outra [...] A ideia mesmo é ficar bem direto". A gaveta lê no clique (o
# retrato, os textos do caso e as quatro fontes da linha do tempo, cada uma com o seu prazo); nada dela lê o Fracttal (a
# cota de 200 por minuto é da empresa inteira): a OS do "Ligar" é conferida pelas `acoes`, no clique de quem liga.
LIVRO_FORA = "O livro dos casos não respondeu agora ({}); tente de novo em instantes."
ERRO_DO_NEXUS = "Não deu para fazer isso agora por um erro do Nexus; a equipe foi avisada pelo registro."
OUTRO_SITE = "Pedido de outro site: nada foi gravado."


def _livro_fora(e: Exception) -> bool:
    """O banco recusou a gravação (`GravacaoRecusada`, a releitura incompleta) ou não respondeu (a rede): nada foi gravado e
    tentar de novo resolve. O resto é bug nosso (revisão da Task 11: um KeyError numa regra chegava à pessoa como "o livro
    não respondeu, tente de novo", e ela tentaria para sempre)."""
    import requests

    from ...dados import livros
    return isinstance(e, (livros.GravacaoErro, livros.LeituraIncompleta, ConnectionError, TimeoutError,
                          requests.RequestException))


def _nao_gravou(e: Exception, o_que: str, *args):
    """A resposta do POST que não gravou, com o traceback no registro (chamada de dentro do `except`): 503 com a frase do
    livro quando é o banco; 500 com um texto neutro, em JSON, quando é erro do Nexus (nunca o traceback na tela)."""
    logging.exception("Casos de ETM: " + o_que, *args)
    if _livro_fora(e):
        return jsonify({"erro": LIVRO_FORA.format(type(e).__name__)}), 503
    return jsonify({"erro": ERRO_DO_NEXUS}), 500


def _corpo_json() -> dict | None:
    """O corpo do POST, só JSON e só objeto (o formulário de outro lugar não chega às ações)."""
    c = request.get_json(silent=True)
    return c if isinstance(c, dict) else None


def _gaveta_do_caso(r, caso, *, com_linha: bool = True) -> tuple[dict, list, dict, int, list]:
    """(o JSON da gaveta, a linha do tempo, os erros das fontes, os textos que não abriram, os nomes de quem escreveu no
    livro da usina) de um caso. É a mesma conta para a gaveta e para o resumo do caso (rodada 4, parte B): o dossiê do
    resumo sai do que a gaveta mostra, e os nomes são apagados dele (revisão da parte B, 07/12/2026)."""
    from ...engenharia import acompanhamento as AC
    from ...performance.etm import leitura, livro, vista
    from ...performance.etm import linha_do_tempo as LT
    pode, _meu = _quem_pode_etm()
    pessoa = bool(str((session.get("usuario") or {}).get("email") or "").strip())
    hoje = datetime.now(BRT).date()
    # o quem e o texto de cada passo do caso vão cifrados no livro (leitura aberta): abre só os deste caso, aqui
    eventos = [e for e in r.eventos if AC._int(e.get("usina_id")) == caso.usina_id]
    cofre = AC._cofre_ou_nada() if any(e.get("dados_cifrados") for e in eventos) else None
    textos = {str(e.get("id") or "").strip(): livro.abrir(cofre, e) for e in eventos if str(e.get("id") or "").strip()}
    # o `leitura.eh_etm` decide o endereço de cada OS: a que a cópia diz não ser de ETM vai direto à página da Engenharia
    # (sem a 2ª leitura no Fracttal do redirecionamento; revisão da rodada 4, 07/12/2026)
    g = vista.gaveta(caso, r, textos, hoje, pode=pode, pessoa=pessoa, eh_etm=leitura.eh_etm)
    nomes = LT.nomes_da_usina(r, caso.usina_id, leitura.dados().get("etms") or {})
    g["demanda_usina"] = nomes[0] if nomes else ""
    if not com_linha:
        return g, [], {}, 0, []
    folios, wids = LT.folios_do_caso(caso, r)
    f = LT.fontes({"id": caso.usina_id, "nomes": nomes}, folios, wids)
    sem_abrir = sum(1 for e in eventos if e.get("dados_cifrados") and not textos.get(str(e.get("id") or "").strip()))
    # o `oss` do retrato: o selo da linha da OS na linha do tempo é o status ATUAL, o mesmo do Fluxo da OS (estilo A,
    # Levi, 06/12/2026). Cada linha de OS leva os itens do menu de três pontos dela (rodada 4: as ações da OS saíram do
    # Fluxo e foram para lá)
    linha = vista.pendurar_menus(g, LT.montar(caso, f, textos, hoje, r.diagnosticos, oss=r.oss), caso.atual.n,
                                 r=r, eh_etm=leitura.eh_etm)
    nomes = [str((t.get("quem") or {}).get("nome") or "") for t in textos.values() if isinstance(t.get("quem"), dict)]
    return g, linha, LT.erros(f), f["ilegiveis"] + sem_abrir, nomes


def _dossie_do_caso(r, caso, g: dict, linha: list, nomes=()) -> str:
    from ...performance.etm import resumo as RS
    cic = caso.atual
    return RS.dossie(g, linha, r.oss, datetime.now(BRT).date(), aberto_em=cic.aberto_em,
                     resolvido_em=cic.resolvido_em or cic.mudou_em, nomes=nomes)


def _pode_pedir_resumo() -> bool:
    """Pede o resumo quem entrou com o login dele, ou o administrador (rodada 4, parte B); quem não pode pedir lê o
    guardado."""
    return bool(str((session.get("usuario") or {}).get("email") or "").strip()) or bool(session.get("admin"))


def _quem_pediu_resumo() -> str:
    """Quem gastou a cota, para o registro do mês da Nexus IA: o mesmo código (HMAC do e-mail) que o chat grava, e o
    "administrador" para quem entrou pela senha sem pessoa (o `contratos_ia` faz igual); nunca o nome nem o e-mail
    (revisão da parte B da rodada 4, 07/12/2026: gravava "resumo-etm", e o painel de uso não dizia quem pediu)."""
    from .. import comando as TC
    try:
        meu = TC._meu_hmac()
    except Exception:                # noqa: BLE001 — sem a chave do HMAC, o registro diz só que não houve código
        meu = ""
    return meu or ("administrador" if session.get("admin") else "sem login de pessoa")


@bp.route("/etm/caso/<caso_id>")
def etm_caso(caso_id: str):
    """O JSON da gaveta do caso (`vista.gaveta` + a linha do tempo + o bloco do resumo). `?linha=0`: sem a linha do
    tempo (o arrastar que abre a janela do Confirmar ou do Resolver só precisa do caso, e não paga a leitura das quatro
    fontes). Abrir a gaveta NUNCA chama a IA: o resumo guardado vem pronto, e o novo só no clique (a cota grátis é de 50
    pedidos por dia na conta inteira)."""
    from ...performance.etm import leitura
    from ...performance.etm import resumo as RS
    from ...performance.etm import retrato as RT
    r = RT.retrato()
    especial, _falhou = _sem_quadro(r)
    if especial:
        if not r.lido:                  # a cópia vazia depois de subir: "nenhum caso" seria mentira; a leitura vai por trás
            leitura.pedir_releitura(esperar=False)
        return jsonify({"erro": especial}), 503
    caso = RT.caso_por_id(r, caso_id)
    if caso is None:
        return jsonify({"erro": "Caso não encontrado: recarregue a página."}), 404
    if request.args.get("linha") == "0":
        g, _l, _e, _i, _n = _gaveta_do_caso(r, caso, com_linha=False)
        return jsonify(dict(g, linha_do_tempo=[], erros={}, ilegiveis=0))
    g, linha, erros, ilegiveis, nomes = _gaveta_do_caso(r, caso)
    cfg = current_app.config
    # a assinatura do caso agora (o "O caso mudou depois deste resumo"): com uma fonte faltando ou um texto que não
    # abriu, a linha do tempo veio menor e a conta diria "mudou" sem ter mudado; aí ela não é feita, e o botão espera
    # tudo abrir (revisão da parte B da rodada 4, 07/12/2026: os ilegíveis ficavam de fora)
    sha = RS.assinatura(_dossie_do_caso(r, caso, g, linha, nomes))
    resumo = RS.para_tela(cfg, caso.caso_id, sha, pode=_pode_pedir_resumo(), completo=not erros and not ilegiveis)
    return jsonify(dict(g, linha_do_tempo=linha, erros=erros, ilegiveis=ilegiveis, resumo=resumo))


@bp.route("/etm/caso/<caso_id>/resumo", methods=["GET", "POST"])
def etm_caso_resumo(caso_id: str):
    """O resumo do caso pela Nexus IA grátis (rodada 4, parte B). `GET ?sha=<assinatura>`: só lê (a gaveta pergunta a cada
    poucos segundos enquanto o resumo é feito; nunca chama a IA). `POST`: o clique em "Resumir o caso"; o mesmo caso sem
    mudança devolve o guardado, o erro recente segura o botão, e o resto começa o resumo num fio de fundo e responde na
    hora com `andamento`. Com uma fonte da linha do tempo fora ou um texto que não abriu, o resumo NÃO começa
    (`incompleto`): sem dado não se inventa, e o dossiê pela metade daria um resumo errado. Pede quem entrou com o login
    (ou o administrador)."""
    from ...auth.origem import de_outro_site
    from ...performance.etm import resumo as RS
    from ...performance.etm import retrato as RT
    cfg = current_app.config
    if request.method == "POST" and de_outro_site():
        return jsonify({"erro": OUTRO_SITE}), 403
    r = RT.retrato()
    especial, _falhou = _sem_quadro(r)
    if especial:
        return jsonify({"erro": especial}), 503
    caso = RT.caso_por_id(r, caso_id)
    if caso is None:
        return jsonify({"erro": "Caso não encontrado: recarregue a página."}), 404
    pode = _pode_pedir_resumo()
    if request.method == "GET":
        sha = str(request.args.get("sha") or "")
        sha = sha if len(sha) == 64 and all(c in "0123456789abcdef" for c in sha) else ""
        return jsonify(RS.para_tela(cfg, caso.caso_id, sha, pode=pode))
    if not pode:
        return jsonify({"erro": "Para pedir o resumo, entre com o seu login."}), 403
    if not RS.disponivel(cfg):
        return jsonify(RS.para_tela(cfg, caso.caso_id, pode=pode))
    g, linha, erros, ilegiveis, nomes = _gaveta_do_caso(r, caso)
    dz = _dossie_do_caso(r, caso, g, linha, nomes)
    sha = RS.assinatura(dz)
    if erros or ilegiveis:                 # o dossiê pela metade: o guardado continua na tela, e nada vai à IA
        return jsonify(RS.para_tela(cfg, caso.caso_id, sha, pode=pode, completo=False))
    d = RS.guardado(cfg, caso.caso_id)
    if d and d.get("sha") == sha:          # o mesmo caso sem mudança: o guardado, sem chamar a IA
        return jsonify(RS.para_tela(cfg, caso.caso_id, sha, pode=pode))
    if RS.erro_guardado(cfg, caso.caso_id) or RS.em_andamento(cfg, caso.caso_id) or not RS.travar(cfg, caso.caso_id):
        return jsonify(RS.para_tela(cfg, caso.caso_id, sha, pode=pode))
    try:
        RS.comecar(cfg, caso.caso_id, caso.usina_id, dz, sha, quem=_quem_pediu_resumo())
    except BaseException:
        RS.soltar(cfg, caso.caso_id)
        raise
    return jsonify(RS.para_tela(cfg, caso.caso_id, sha, pode=pode))


@bp.route("/etm/caso/<caso_id>", methods=["POST"])
def etm_caso_agir(caso_id: str):
    """Uma ação no caso: JSON `{"acao", ...os dados dela}` (spec 4.2). 200 `{"ok", "mensagem", "ir"}` (`ir`: o Criar OS
    do Confirmar que abre a OS pai); 400 a recusa; 403 de outro site ou de fora do setor (menos o comentário); 409 a
    página velha (`janela`: o arrastar que pede o Confirmar ou o Resolver); 503 o livro que não gravou; 500 o erro do
    Nexus (`_nao_gravou`)."""
    from ...auth.origem import de_outro_site
    from ...engenharia import acompanhamento as AC
    from ...performance.etm import acoes, vista
    if de_outro_site():
        return jsonify({"erro": OUTRO_SITE}), 403
    corpo = _corpo_json()
    if corpo is None or not isinstance(corpo.get("acao"), str):
        return jsonify({"erro": "Pedido sem a ação."}), 400
    acao = corpo["acao"]
    pode, _meu = _quem_pode_etm()
    # spec 8.1: quem tem a tela e é de fora do setor só comenta; o resto é 403 antes de qualquer leitura (nem a OS do
    # "Ligar" vai ao Fracttal)
    if acao != "comentar" and not pode:
        return jsonify({"erro": acoes.SO_O_SETOR}), 403
    dados = {k: v for k, v in corpo.items() if k != "acao"}
    try:
        out = acoes.executar(caso_id, acao, dados, session.get("usuario"), pode)
    except acoes.Conflito as e:
        return jsonify(dict({"erro": str(e)}, **({"janela": e.janela} if e.janela else {}))), 409
    except AC.Recusada as e:
        return jsonify({"erro": str(e)}), 400
    except Exception as e:      # noqa: BLE001 — o livro fora (503) ou um erro do Nexus (500): a pessoa lê, o registro guarda
        return _nao_gravou(e, "a ação %s do caso %s não gravou", acao, caso_id)
    # o que os casos explicam nos Furos de coleta (rodada 5) fica 1 minuto em memória: a gravação aceita (o Onde está, o
    # Resolver, o Reabrir, a OS ligada ou tirada, o mover) muda a janela, e quem salva e vai aos Furos tem de ver na
    # hora (revisão de 07/12/2026). Outra máquina do Nexus só vê no tempo dela (até ~2 min: o livro e as janelas)
    from .furos_tela import limpar_etm
    limpar_etm()
    ir = out.get("ir")
    return jsonify({"ok": True, "mensagem": out["mensagem"],
                    "ir": vista.criar_os_url(ir["etm"], ir["observacao"]) if ir else None})


@bp.route("/etm/apontar", methods=["POST"])
def etm_apontar():
    """Apontar problema numa ETM (todos com a tela; pede a pessoa do login): JSON `{"usina_id", "texto"}`. Sem caso em
    andamento abre o Sugerido; com caso, o apontamento vai à linha do tempo dele. `caso_id` volta para a página abrir a
    gaveta."""
    from ...auth.origem import de_outro_site
    from ...engenharia import acompanhamento as AC
    from ...performance.etm import acoes
    if de_outro_site():
        return jsonify({"erro": OUTRO_SITE}), 403
    corpo = _corpo_json()
    if corpo is None:
        return jsonify({"erro": "Pedido sem a usina e o texto."}), 400
    try:
        out = acoes.apontar(corpo.get("usina_id"), corpo.get("texto"), session.get("usuario"))
    except AC.Recusada as e:
        return jsonify({"erro": str(e)}), 400
    except Exception as e:      # noqa: BLE001 — o livro fora (503) ou um erro do Nexus (500)
        return _nao_gravou(e, "o apontamento não gravou")
    return jsonify({"ok": True, "mensagem": out["mensagem"], "caso_id": out["caso_id"]})


@bp.route("/etm/os/<int:folio>")
def etm_os(folio: int):
    """A OS de ETM (26/10/2026): a página da OS da Engenharia com o painel "Caso desta OS" no lugar do status e da
    prioridade (desde 03/12/2026; antes, as marcações do app de ETM), o checklist da OS e as marcações de antes dos casos
    na linha do tempo. OS que não é de ETM abre a página comum."""
    return _pagina_da_os(folio, "etm")


# ── a Nova demanda da ETM (25/11/2026) ───────────────────────────────────────────────────────────────────────────────
# Levi, 25/11/2026: "poder criar demanda [...] alguém da performance poder passar para outra pessoa da performance". É a
# demanda da Caixa de entrada (o mesmo livro, os mesmos passos, o sininho), como a do chamado de Garantias
# (`demandas_tela.contexto_do_chamado`): o setor Performance fixo, o tema "Verificação de ativo" já escolhido, a usina pela
# OS aberta de ETM no retrato das OS (`fato_tarefa_os`) e só as OS que o retrato tem (a Caixa recusa a OS fora da usina).
# A janela pede isto no clique, para a tela não pagar a leitura do retrato a cada abertura.
TEMA_DA_ETM = "Verificação de ativo"


def _usina_no_retrato(folios: set) -> tuple:
    """(usina_id do Nexus, {nº das OS que o retrato tem}) das OS de ETM abertas de uma usina; (None, set()) fora dele."""
    from ...campo import visao
    from ...dados import fato_tarefa_os as FT
    uid, achadas = None, set()
    for t in visao._livro(FT.LIVRO, FT.ABA):
        try:
            n, u = int(t.get("os") or 0), int(t.get("usina_id") or 0)
        except (TypeError, ValueError):
            continue
        if n in folios and u:
            uid = uid or u
            if u == uid:
                achadas.add(n)
    return uid, achadas


@bp.route("/etm/usina/demanda")
def etm_usina_demanda():
    """O que a janela da Nova demanda da usina precisa: a chave do formulário, as pessoas do setor Performance (menos quem
    pede), os temas da Performance (sem os da área Chamados), a usina do Nexus e as OS abertas que dá para vincular."""
    from ...cadastro import setor_ids as SID
    from ...comando import demandas as D
    from ...performance.etm import leitura as ETM
    from ...prefixo import na_raiz
    from ..comando import _codigo, _meu_hmac
    usina = request.args.get("usina") or ""
    falta = D.faltam_chaves()
    if falta:
        return jsonify({"erro": "As demandas não gravam neste servidor (falta " + ", ".join(falta) + ")."}), 503
    meu = _meu_hmac()
    if not meu:
        return jsonify({"erro": "Para pedir, entre com a sua conta da Grid (Microsoft ou Fracttal)."}), 403
    d = ETM.dados()
    abertas = sorted((o for o in d["os"] if o.get("usina") == usina and o.get("coluna_etm") in ("nao_iniciada", "em_andamento")),
                     key=lambda o: o.get("criada_iso") or "", reverse=True)
    try:
        temas = [t for t in D.temas(SID.PERFORMANCE) if not t.get("area")]
        pessoas = [p for p in D.pessoas_com_setor() if p["setor_id"] == SID.PERFORMANCE and p["hmac"] != meu]
        uid, no_retrato = _usina_no_retrato({int(o["os"]) for o in abertas if str(o.get("os")).isdigit()})
    except Exception as e:      # noqa: BLE001 — o banco fora: a janela diz, nada é enviado
        import logging
        logging.exception("ETMs: a Nova demanda da usina %s não abriu", usina)
        return jsonify({"erro": f"Não consegui ler o banco agora ({type(e).__name__}). Tente de novo em instantes."}), 503
    nome_usina = ""
    if uid:
        try:
            from ...campo import visao
            nome_usina = (visao._Base().por_id.get(uid) or {}).get("nome") or ""
        except Exception:       # noqa: BLE001 — sem o nome do cadastro, vai o do Fracttal
            nome_usina = ""
    dia = lambda n: f"{n} {'dia útil' if n == 1 else 'dias úteis'}"   # noqa: E731
    return jsonify({
        "codigo": _codigo(), "novo_id": D.novo_id("d"), "setor_id": str(SID.PERFORMANCE),
        "acao": na_raiz("/t/comando/caixa-de-entrada/demandas/nova?etm=1"),
        "usina": [uid, nome_usina or ETM.usina_curta(usina)] if uid else None,
        "oss": [{"os": str(o["os"]), "titulo": o.get("titulo") or ""} for o in abertas if int(o["os"]) in no_retrato],
        "pessoas": [{"hmac": p["hmac"], "nome": p["nome"]} for p in sorted(pessoas, key=lambda p: p["nome"].lower())],
        "temas": [{"tema_id": t["tema_id"], "nome": f"{t['nome']} ({dia(t['prazo_dias_uteis'])})"} for t in temas],
        "tema_padrao": next((t["tema_id"] for t in temas if t["nome"] == TEMA_DA_ETM), ""),
        "limites": {"titulo": D.TITULO_MAX, "texto": D.TEXTO_MAX}})


# ── as demandas na linha do tempo (25/11/2026) ───────────────────────────────────────────────────────────────────────
# Levi, 25/11/2026: "Quando eu criar uma nova demanda, vai aparecer também na linha do tempo? Tem que aparecer [...] Na
# linha do tempo da OS". Entram as demandas da Caixa de entrada que citam uma OS de ETM da usina (a da abertura ou a de uma
# mensagem, o `oss` da demanda) ou a usina do Nexus; cada uma com quem pediu, para quem, o tema, a situação e o último
# passo, e o link para a Caixa, onde a conversa mora. Sem as chaves das demandas ou com o banco fora, não entram (e quem
# chama diz).
def demandas_das(folios, usina_id=None) -> list[dict]:
    """As demandas que citam alguma das OS (`folios`) ou a usina (`usina_id`), a mais nova primeiro."""
    from ...comando import demandas as D
    from ...prefixo import na_raiz
    if D.faltam_chaves():
        return []
    alvo = {int(f) for f in folios if str(f).isdigit()}
    hoje = datetime.now(BRT).date()
    out = []
    for d in D.lista(hoje, D.ler()):
        oss = set(d.get("oss") or [])
        if not (oss & alvo or (usina_id and any(u == usina_id for u, _ in d.get("usinas") or []))):
            continue
        q = d.get("registrado_em") or ""
        u = (d.get("passos") or [None])[-1]
        out.append({"id": d["demanda_id"], "titulo": d.get("titulo") or "(sem o texto)", "de": d.get("de_nome") or "",
                    "para": d.get("para_nome") or "", "tema": d.get("tema_nome") or "",
                    "situacao": (d.get("estado") or {}).get("rotulo") or "", "tom": (d.get("estado") or {}).get("tom") or "",
                    "aberta": bool((d.get("estado") or {}).get("aberta")), "iso": q,
                    "quando": d.get("aberta_txt") or "", "os": next((str(n) for n in d.get("oss") or [] if n in alvo), ""),
                    "ultimo": (f"{u['nome'] or 'Alguém'} {u['rotulo']}" + (f": {u['texto']}" if u.get("texto") else "")
                               + (f" · {u['quando_txt']}" if u.get("quando_txt") else "")) if u else "",
                    # o último passo em campos separados, para o resumo do caso montar a linha SEM o nome de quem deu o
                    # passo (revisão da parte B da rodada 4, 07/12/2026: o `ultimo` acima ia inteiro ao provedor grátis,
                    # com o nome); o `ultimo_nome` só serve para o resumo apagar esse nome de todo texto do dossiê
                    "ultimo_rotulo": (u or {}).get("rotulo") or "", "ultimo_texto": (u or {}).get("texto") or "",
                    "ultimo_quando": (u or {}).get("quando_txt") or "", "ultimo_nome": (u or {}).get("nome") or "",
                    "caixa": na_raiz("/t/comando/caixa-de-entrada") + f"?d={d['demanda_id']}#demandas"})
    return sorted(out, key=lambda x: x["iso"], reverse=True)


# a conferência automática das OS de ETM pelos dados diários do PG (25/11/2026): a guardada em disco na subida e a rodada
# de meia em meia hora (fora dos testes), `performance/etm/conferencia.py`. Desde os casos (04/12/2026, I4/R29) só onde
# NEXUS_ETM_CONFERENCIA_POR_OS=1: ela grava no livro antigo, que o caso não lê
def _ligar_conferencia(estado):
    from ...performance.etm import conferencia as C
    C.ligar(estado.app)


bp.record_once(_ligar_conferencia)
