"""Torre Campo · App: a visão do Nexus sobre o trabalho de campo. Leia o CLAUDE.md desta pasta antes de mexer.

Levi, 05/10/2026: "quero parar de referenciar o Azure e ter uma visão nossa!". Nenhuma tela abre mais o painel do App
(que mora no Azure) nem aponta para ele: todas leem o banco do Nexus (API db_performace) — os livros que o próprio App
grava de hora em hora e o cadastro do Nexus. Aprovação e Triagem usam a cópia das regras do painel do App
(`nexus/campo/regras_app.py`); PT, Rondas, Visão do responsável e Zeladoria são contas NOSSAS (`nexus/campo/visao.py`).
Rotas do dia saiu do menu em 12/11/2026 (era o placeholder: o dado dela ainda não chega ao banco). Ordens de serviço, Imagens da ronda e Ranking
saíram em 08/10/2026 (Levi: "ordens de serviço e imagens da ronda e ranking são redundantes"); o endereço antigo leva
à Central.
"""
import re
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote, urlencode

from flask import Response, abort, current_app, jsonify, make_response, redirect, render_template, request, session, url_for
from markupsafe import escape

import logging as _logging
_log_campo = _logging.getLogger("nexus.campo")
from werkzeug.datastructures import ImmutableMultiDict

from ...campo import aprovacao as campo_aprovacao
from ...campo import fonte_pg as campo_fonte
from ...campo import responsaveis as campo_resp
from ...campo import observacao_responsavel as campo_obs
from ...campo import responsaveis_graficos as campo_graficos
from ...campo import verificacao as campo_verif
from ...campo import painel_relatorio as campo_relatorio
from ...campo import regras_app, visao
from ...campo import decisao_pt, mural_rondas, pt_fracttal, ronda_avulsa, ronda_checklist, ronda_fotos
from ...cadastro import setor_ids as SID
from ...performance.clima import fontes as _FONTES
from ..modelo import Tela, Torre
from ...prefixo import na_raiz, raiz
from .papel import papel_da_sessao
from .assinatura import _login as _login_da_pt, _tela as _tela_da_pt, bp_assinatura

FONTE_APP = "Livros que o App de Campo grava no banco do Nexus + cadastro do Nexus"

TORRE = Torre(
    id="campo",
    # "Usinas 360°" (Levi, 05/11/2026, pelo Scrum master: "Como ele engloba pendências e visão geral do supervisor queria
    # que tivesse um nome mais aberto, até para botar a visão do cliente também junto!"); era "Campo · App". Só o nome que
    # aparece mudou: o id e o /t/campo ficam. Logo abaixo de Comando no menu (no mesmo dia: "usina 360 abaixo de Comando")
    nome="Usinas 360°",
    ordem=5,
    icone="hard-hat",
    descricao=("A usina por inteiro: visão do responsável, Central da usina, pendências, aprovação de OS, PT, rondas e "
               "zeladoria; a visão do cliente vem a seguir."),
    telas=[
        # A ORDEM DO MENU (22/12/2026, a lista do Levi: Usinas, Visão do responsável, Visão do gestor, Aprovação, Almoxarifado,
        # Mapa de equipe, Rondas, Ranking e Guia do App; o 11º da lista dele repetia o Mapa de equipe e o Clima e risco não
        # aparecia: entrou nesse lugar; a Central de atenção e a Verificação de OS saíram no mesmo dia). Vale por cima das ordens de 12/10, 16/11,
        # 24/11 e 30/11/2026 que os comentários abaixo contam. A 1ª tela é a que abre ao clicar na torre: agora, a Usinas.
        # As duas que só o cliente vê (Visão do cliente e Chamados) ficam depois da Visão do responsável: a Grid não as tem.
        # Prova: tests/test_campo_ordem_menu_22_12.py
        # a lista das usinas e o prontuário de cada uma (11/11/2026), que vieram do Comando em 16/11/2026 (Levi: "Usinas sai
        # de comando e vai para Usinas 360 abaixo de Visão do responsável!"): o código ficou em nexus/torres/comando (o
        # `bp_usinas`, com o endereço /t/campo/usinas), e o endereço antigo /t/comando/usinas leva para cá
        Tela("usinas", "Usinas",
             "Como está cada usina agora, e o que cada setor diz dela?",
             "Visão do responsável, tempo real, Nexus Insights, extintores e luvas das rondas + cadastro do Nexus"),
        # A tela dos supervisores (Levi, 12/10/2026: "construa a visão dos responsáveis da usina!")
        Tela("responsaveis", "Visão do responsável",
             "Nas minhas usinas, onde focar primeiro e o que pode esperar?",
             "Gerencial, Confiabilidade, COS, tickets, rondas e PT, no banco do Nexus"),
        # a Visão do cliente, fase 1 (05/11/2026; a sugestão "Visão do cliente: Comando com a síntese das usinas dele" e o
        # "Sim, fase 1" do Levi): para a Grid, com o login de hoje; a conta mora em nexus/campo/visao_cliente.py
        # a tela Ocorrências (18/10/2026) saiu em 15/11/2026 (Levi: "tem que matar esse caminho de ocorrências!"; "vai ser
        # substituída por caixa de entrada em comando"): os endereços dela levam à Caixa de entrada (ocorrencias_tela.py)
        # a Visão do cliente (05/11/2026, fase 1): a síntese das usinas de um cliente (nexus/campo/visao_cliente.py)
        # só do cliente desde 09/11/2026 (Levi, pelo Scrum master: "O 'visão do cliente' pode tirar pois já temos no modo
        # cliente do nosso menu"): é o Comando do cliente (casca._vista_cliente, setor_telas.primeira_do_cliente) e a Grid a
        # vê pelo Modo cliente; sai do menu de quem é da Grid, e o endereço leva à Visão do responsável (cliente_tela.py)
        Tela("cliente", "Visão do cliente",
             "Como estão agora as usinas de um cliente, e o que responder a ele sem abrir cinco telas?",
             "Tempo real da plataforma (só leitura) + Gerencial + Andamento da Ronda COS + OS e programação no banco",
             do_cliente=True, so_do_cliente=True),
        # os Chamados do cliente (16/12/2026; no menu do cliente, logo depois do Comando, Levi: "eu quero também uma parte só de chamados para o cliente, para ele
        # acompanhar [...] Tenta trazer um pouco dessa visão para o cliente", a do relatório novo das Garantias): os
        # chamados de equipamento das usinas dele, com o histórico de status e comentários (nexus/campo/chamados_do_cliente.py)
        Tela("chamados", "Chamados", "Como andam os chamados de equipamento das minhas usinas, e com quem está cada um?",
             "Quadro de Garantias (Chamados) do OS Creator, pela cópia que ele guarda", do_cliente=True, so_do_cliente=True),
        # a Visão do gestor (30/11/2026; Levi: "só vai aparecer para administradores e gestores de contrato"): não há setor
        # de gestor de contrato, então a tela NÃO é de setor nenhum: o item do menu vem do gancho em
        # `setor_telas.acesso` (a pessoa é o gestor_contrato_id de uma usina mobilizada) e a rota confere de novo
        # (gestor_tela.py); a marca em Base -> Acessos é descartada pelo `acesso`. No menu, logo depois da
        # Visão do responsável para quem é da Grid
        Tela("gestor", "Visão do gestor",
             "Nas usinas do meu contrato, onde estão os resultados e o que pede minha decisão?",
             "Cadastro do Nexus (gestor de contrato por usina) + as telas donas de cada número"),
        # a Central de atenção saiu do menu em 22/12/2026 (Levi: "são coisas que já temos em visão do responsável"; o que só
        # ela tinha, as PT de usina fora da lista e as usinas sem data de mobilização, foi para lá): o endereço leva à Visão
        Tela("aprovacao", "Aprovação de OS",
             "Que OS esperam a aprovação de cada supervisor de campo, qual dá para aprovar já e qual pede meu olho?",
             "Fila de verificação do Fracttal + notas do App no banco do Nexus"),
        # a Verificação de OS (11/12/2026) saiu do menu em 22/12/2026: a nota, o Devolver, o Aguardar, o Painel e a IA dela
        # passaram para dentro da Aprovação (aprovacao_verificacao.py), e o endereço antigo leva para lá
        # o Almoxarifado (21/12/2026, pedido do PCM com o mockup de 18/12; "das minhas usinas" até 22/12, Levi: "Deixe
        # apenas como almoxarifado"): a visão geral, o inventário e as peças das
        # usinas do supervisor, só leitura (só o PCM edita, no Almoxarifado dele). O recorte por pessoa (as usinas em que
        # ela é o Supervisor de Contrato ou o de Campo; o PCM e o administrador veem todas) é conferido na rota
        # (almox_supervisor.py)
        Tela("almoxarifado", "Almoxarifado",
             "Nas minhas usinas, o inventário do mês foi feito, e quais peças estão abaixo do mínimo ou avariadas?",
             "Andamento do inventário e saldo do almoxarifado do PCM (o livro do App e o do inventário) + cadastro do "
             "Nexus; só leitura",
             do_setor=(SID.PCM, SID.SUPERVISAO_CAMPO, SID.RESPONSAVEL_UFV, SID.SUPERVISOR_CONTRATO)),
        # o Mapa de equipe (08/11/2026; o pedido do Levi: "identificar onde o técnico está e qual seria a melhor rota para
        # ele"): a posição dos técnicos do piloto do Nexus Field, nas rotas de equipe_tela.py. De todo setor da Grid
        # (`de_todos`, desde 27/11/2026); o que cada um vê é da rota (`equipe_tela._quem_ve`, a versão 6 do termo,
        # 17/12/2026): o COS e o Supervisor de Contrato, tudo; a Supervisão Campo, a equipe dela; o PCM e a Performance, o
        # resumo dos deslocamentos; os outros setores, só as usinas (sem técnico). Os donos abaixo são o lugar da tela em
        # Base → Acessos; o cliente nunca vê
        Tela("equipe", "Mapa de equipe", "Onde está cada técnico de campo agora, e qual a rota dele até uma usina?",
             "Posições do Nexus Field (o diário do dia e os livros nexus_equipe_*) + cadastro do Nexus",
             do_setor=(SID.COS, SID.SUPERVISOR_CONTRATO, SID.SUPERVISAO_CAMPO, SID.PCM, SID.PERFORMANCE), de_todos=True),
        # As Permissões de trabalho foram para Segurança · HSEQ > APR e PT em 09/10/2026 (Levi: "quero que esse visual e
        # caminho vá para APR e PT de Segurança · HSEQ"): o código continua aqui (`pagina_pt`, a aprovação, os PDFs), a
        # tela mora lá e o endereço antigo leva para lá.
        # Ordens de serviço, Ranking e Imagens da ronda saíram em 08/10/2026 (Levi: "ordens de serviço e imagens da
        # ronda e ranking são redundantes"): a qualidade do fechamento está na Aprovação e na Triagem, a comparação
        # por região e equipe no Painel das Rondas e as fotos no histórico da usina. O endereço antigo leva à Visão
        # do responsável
        # (TELAS_QUE_SAIRAM).
        # do_cliente (08/11/2026): o cliente vê a versão dele (campo/versao_cliente.rondas, rondas_cliente.html)
        Tela("rondas", "Rondas", "Que usina está sem ronda de campo há mais tempo?", FONTE_APP, do_cliente=True),
        # a Zeladoria e a Triagem de qualidade saíram em 09/11/2026 (Levi, pelo Scrum master: "Exclua o campo
        # 'Zeladoria' pois já temos como uma página"; "Pode excluir o campo triagem de qualidade também, fica redundante
        # pois aprovação de OS traz isso e muito mais"): o endereço antigo leva à tela que ficou no lugar (abaixo, as rotas)
        # o placar do ciclo de pontos do App (Levi, 13/10/2026: "Cria uma seção de Ranking de Pontos no App de Campo!"):
        # quem calcula é o App, que publica no livro ranking_app_campo (visao.ranking_pontos). Não é o Ranking de 08/10
        Tela("ranking", "Ranking de pontos", "Quem lidera a classificação de pontos do App no mês, e por quê?",
             "Livro ranking_app_campo (o placar do ciclo do App) no banco do Nexus"),
        # o Clima e risco veio da Performance em 24/11/2026 (Levi: "clima e risco vai para usinas 360. Mapa de risco pode
        # tirar. Já está tudo lá na parte de mapa de equipe"): a lista e a página da usina, em clima_tela.py; o mapa das
        # usinas com os alertas é o do Mapa de equipe, no botão Usinas. O nome de cada fonte por extenso, de fontes.NOMES
        Tela("clima", "Clima e risco",
             f"Onde há aviso do {_FONTES.extenso('inmet')}, foco de queimada ou risco de fogo perto das usinas?",
             f"avisos do {_FONTES.extenso('inmet')}; focos e risco de fogo do {_FONTES.extenso('inpe')}; cruzados com as "
             "coordenadas do cadastro; só leitura"),
        # o Guia do App de Campo (21/11/2026; Levi, pelo chat do App: "guia do app de campo. E pode ficar no Usina 360 com
        # nova sessão mesmo"): as perguntas que mais chegam, com as telas do App e as regras. O conteúdo é do App
        # (nexus/campo/guia_app.py); a tela, em guia_tela.py
        Tela("guia-app", "Guia do App de Campo",
             "Como funciona cada parte do App de Campo, com as telas e as regras?",
             "Pacote do App de Campo (guia.json e as telas do App, em static/guia-app)"),
        # a Rotas do dia saiu do menu em 12/11/2026 (a revisão de desenho; Levi: "Segue pai"): era o lugar reservado, e
        # quem abria lia "Para construir esta tela, crie a view em nexus/torres/campo/", um aviso para programador. Volta
        # quando existir (a programação do PCM + a localização das usinas); o endereço guardado leva à Visão do responsável
    ],
)

bp = TORRE.criar_blueprint(__name__)
# as rotas de quem assina a PT moram em /os/_nexus (o cookie do login do Fracttal do OS Creator só vale em /os)
bp.record_once(lambda estado: estado.app.register_blueprint(bp_assinatura))

# Ordens de serviço, Ranking e Imagens da ronda saíram do menu em 08/10/2026: quem guardou o endereço cai na Visão do
# responsável (na Central de atenção até 22/12/2026). O
# /ranking voltou em 13/10/2026 com outra tela, o Ranking de pontos (o placar do ciclo do App)
TELAS_QUE_SAIRAM = ("os", "imagens", "rotas")


def _tela_que_saiu():
    return redirect(na_raiz("/t/campo/responsaveis"))


for _id in TELAS_QUE_SAIRAM:
    bp.add_url_rule(f"/{_id}", f"saiu_{_id}", _tela_que_saiu)


TODOS = "*"
_BRT = timezone(timedelta(hours=-3))


# ── Os filtros da estrutura de O&M de 10/2026 ────────────────────────────────────────────────────────────────────
# O filtro "Supervisor" virou dois: a REGIÃO DE CAMPO (com o Supervisor de Campo dela: "Nordeste 02 · vaga") e o GESTOR DE
# CONTRATO (Supervisor PM, pela usina). Quem entra pelo Fracttal já vem filtrado (Levi, 06/10: "Quando um supervisor
# logar, o filtro supervisor já fica para a pessoa automaticamente, mas ela pode mudar o filtro se quiser"): o Supervisor
# de Campo na região dele, o Gestor de contrato nas usinas dele, o Coordenador em todas. "Todas" é uma escolha também:
# vai como "*" (e vence o padrão).
def _regiao_campo() -> str:
    v = request.args.get("regiao_campo")
    if v is None:
        p = papel_da_sessao()
        return (p.get("regioes") or [""])[0] if p.get("papel") == "supervisor_campo" else ""
    return "" if v == TODOS else v


def _gestor() -> str:
    v = request.args.get("gestor")
    if v is None:
        p = papel_da_sessao()
        return p.get("gestor", "") if p.get("papel") == "gestor" else ""
    return "" if v == TODOS else v


def _responsavel() -> str:
    """O Responsável O&M escolhido (Levi, 12/10/2026: "Precisamos deixar filtrado por responsável"): o da ficha da
    usina. Sem escolha, o Responsável UFV que entrou (Levi, 09/11/2026, pelo Scrum master: "Se o usuário do nexus for
    algum responsável por usina sempre que ele for acessar essas telas serão filtradas no nome dele"; até então não
    havia padrão pelo login); quem não é responsável de usina (o administrador, o coordenador) abre em todas. O filtro
    continua trocável; "Todos" vai como "*"."""
    v = request.args.get("responsavel")
    if v is None:
        return _responsavel_logado_pelo_cadastro()
    return "" if v == TODOS else v


def _do_papel(x, regiao_campo, gestor, responsavel="") -> bool:
    """A linha é da região de campo, do gestor e do responsável escolhidos. Linha sem região (equipe de fora da
    estrutura, PT sem usina ligada ao cadastro) conta como "Sem região de campo", sem gestor como "Sem gestor de contrato"
    e sem responsável como "Sem responsável O&M": é o que os cartões próprios mostram, e o clique neles tem de achar as
    mesmas linhas."""
    return ((not regiao_campo or (x.get("regiao_campo") or visao.SEM_REGIAO) == regiao_campo)
            and (not gestor or (x.get("gestor") or visao.SEM_GESTOR) == gestor)
            and (not responsavel or (x.get("responsavel") or visao.SEM_RESPONSAVEL) == responsavel))


def _opcoes_regiao(regioes, linhas, escolhida) -> list[tuple[str, str]]:
    """As regiões de campo do filtro, na ordem da estrutura, com o Supervisor de Campo ("Nordeste 02 · vaga"); depois
    "Sem região de campo", se alguma linha está nela, e a escolhida, se não for nenhuma das duas."""
    out = [(r["nome"], r["rotulo"]) for r in regioes or ()]
    nomes = {v for v, _ in out}
    if any((x.get("regiao_campo") or visao.SEM_REGIAO) == visao.SEM_REGIAO for x in linhas) or escolhida == visao.SEM_REGIAO:
        out.append((visao.SEM_REGIAO, visao.SEM_REGIAO))
        nomes.add(visao.SEM_REGIAO)
    if escolhida and escolhida not in nomes:
        out.append((escolhida, escolhida))
    return out


def _opcoes_gestor(linhas, escolhido) -> list[str]:
    """Os gestores de contrato do filtro (os das usinas das linhas), "Sem gestor de contrato" por último."""
    nomes = {x.get("gestor") for x in linhas if x.get("gestor")} | ({escolhido} if escolhido else set())
    return sorted(nomes - {visao.SEM_GESTOR}) + ([visao.SEM_GESTOR] if visao.SEM_GESTOR in nomes else [])


def _opcoes_responsavel(linhas, escolhido) -> list[str]:
    """Os Responsáveis O&M do filtro (os das usinas das linhas), "Sem responsável O&M" por último."""
    nomes = {x.get("responsavel") for x in linhas if x.get("responsavel")} | ({escolhido} if escolhido else set())
    return sorted(nomes - {visao.SEM_RESPONSAVEL}) + ([visao.SEM_RESPONSAVEL] if visao.SEM_RESPONSAVEL in nomes else [])


def _papeis(d, linhas, regiao_campo, gestor) -> dict:
    """O que os templates dos filtros e do aviso da estrutura precisam (`_filtros_papeis.html`, `_aviso_estrutura.html`)."""
    return {"regiao_campo": regiao_campo, "gestor": gestor, "estrutura_publicada": d.get("estrutura_publicada", True),
            "opcoes_regiao": _opcoes_regiao(d.get("regioes") or [], linhas, regiao_campo),
            "opcoes_gestor": _opcoes_gestor(linhas, gestor), "regioes_info": d.get("regioes") or [],
            "sem_regiao": visao.SEM_REGIAO, "sem_gestor": visao.SEM_GESTOR, "vaga": visao.VAGA}


def _url(**mudar) -> str:
    """O endereço desta tela com os filtros de agora, trocando só o que se pede (None tira o filtro). O filtro de marcar
    (`?tipo=a&tipo=b`, a Aprovação de OS desde 25/11/2026) leva todos os valores: com o `items()` de antes só ia o 1º."""
    args = {k: [v for v in vs if v] for k, vs in request.args.lists()}
    args = {k: vs for k, vs in args.items() if vs}
    for k, v in mudar.items():
        if v in (None, ""):
            args.pop(k, None)
        else:
            args[k] = [v]
    return "?" + urlencode(args, doseq=True) if args else "?"


def _dia_curto(iso) -> str:
    s = str(iso or "")
    return f"{s[8:10]}/{s[5:7]}" if len(s) >= 10 else "—"


def _lido(leitura) -> str:
    return datetime.fromtimestamp(leitura.lido_em).strftime("%H:%M")


def _coleta() -> str:
    """Até quando vão as notas que a fonte serve (o fechamento mais recente do livro do App), "05/10 14:25", no horário
    de Brasília: o App grava em UTC e a tela mostrava 01:23 para um fechamento das 22:23."""
    d = visao._dt(campo_fonte.coleta())
    return d.strftime("%d/%m %H:%M") if d else ""


def _comum(tela_id, leitura, **k):
    base = dict(torre=TORRE, tela=TORRE.tela(tela_id), leitura=leitura, d=leitura.dados, lido=_lido(leitura), url=_url,
                dia_curto=_dia_curto)
    return {**base, **k}


# ── PT: a situação de quem espera e a espera por extenso ─────────────────────────────────────────────────────────
def _status_pt(p) -> str:
    return "parada" if p.get("parada") else "aguardando"


def _idade_min(m) -> str:
    m = int(m or 0)
    if m >= 1440:
        return f"{m // 1440} d {(m % 1440) // 60} h"
    return f"{m // 60} h {m % 60} min" if m >= 60 else f"{m} min"


def _valor_central(x, campo) -> str:
    if campo == "responsavel":
        return x.get("responsavel") or visao.SEM_RESPONSAVEL
    if campo == "equipe":
        return x.get("equipe") or visao.SEM_EQUIPE
    return str(x.get(campo) or "")


# A Central de atenção (rondas pendentes e PT, 05/10 a 22/12/2026) saiu do menu: tudo o que ela mostrava está na Visão do
# responsável. O endereço guardado leva para lá com os filtros que as duas têm
@bp.route("/atencao")
def atencao_mudou():
    args = {k: v for k in ("responsavel", "cliente", "equipe", "q") if (v := request.args.get(k, "").strip())}
    return redirect(na_raiz(url_for("torre_campo.responsaveis", **args)))


# ── Visão do responsável (12/10/2026) ───────────────────────────────────────────────────────────────────────────
# Levi: "Precisamos criar uma visão que os supervisores irão usar, uma visão que ele olha as usinas, as metas, os problemas,
# onde ele deve focar, no que ele deve deixar. No caso seria separado por responsável"; e, no protótipo aprovado: "aposte
# em um formato reduzido que quando eu expanda aparece mais informações / Separe a visão em dois blocos". A conta mora em
# nexus/campo/responsaveis.py (cada número da tela dona dele, com a régua de lá); aqui, os filtros, os cartões e os dois
# blocos (Performance e Acompanhamento), cada usina numa linha que abre o detalhe.
# os links do fim de cada bloco do detalhe saíram em 18/10/2026 (Levi: "Esses links no final com palavras em verde grid
# pode tirar, a ideia é resolver a maior parte por essa tela"): o que se resolve daqui abre por cima (o dia a dia, os
# ativos, a PT, o card da OS, o card da ronda)
# o limite das atrasadas de quem olha (Levi, 18/10/2026: "o supervisor decide, começa com 30 dias mas pode alterar";
# "no navegador dele"): um cookie de preferência de tela, não dado de negócio, então não vai ao banco
COOKIE_LIMITE = "nexus_resp_limite"
CAMPOS_DA_BUSCA = ("usina", "cidade", "equipe", "cliente", "uf", "responsavel", "gestor")


def _responsavel_do_login(d) -> str:
    """O Responsável O&M que entrou pelo Fracttal, para o filtro já vir marcado nele (como o Supervisor de Campo e o
    Gestor nas outras telas do Campo); fica na sessão depois da 1ª conta. Quem não é responsável de nenhuma usina
    mobilizada (o coordenador, o administrador) abre nos cartões de todos."""
    if "responsavel_padrao" in session:
        return session["responsavel_padrao"] or ""
    pid = papel_da_sessao().get("pessoa_id")
    if not pid:
        u = session.get("usuario") or {}
        if not u.get("email"):
            return ""
        try:
            pid = visao.pessoa_do_login(u.get("email", ""), u.get("nome", ""))
        except Exception:       # noqa: BLE001 — sem cadastro: abre sem o filtro
            return ""
    nome = (d.get("responsaveis_por_pessoa") or {}).get(pid, "")
    session["responsavel_padrao"] = nome
    return nome


def _central_da_usina(todas: list[dict], usina_id: int | None = None) -> dict:
    """A aba Central da usina (Levi, 04/11/2026: "pesquisar a usina e ter uma central de informações daquela usina"; "como
    aba alternativa"): a busca com todas as usinas da Visão (decisão dele: as 131, para quem abre a tela) e, com uma
    escolhida (`usina`, o id; sem o script, `nome`), a linha dela na Visão e o que a linha não traz, cada coisa da tela
    dona (nexus/campo/central_usina.py). A fonte que não abre fica de fora com o aviso (`erros`); o resto vale."""
    from ...auth import setor_telas
    from ...campo import central_usina as CU
    from ...campo import painel_responsavel as campo_painel
    nome = request.args.get("nome", "").strip()
    # `usina_id`: o prontuário do Comando > Usinas (11/11/2026) pede a usina pelo endereço dele, /t/campo/usinas/<id> (até 16/11/2026, /t/comando/usinas)
    uid = usina_id or visao.D._id(request.args.get("usina")) or CU.achar(todas, nome)
    u = next((x for x in todas if x["usina_id"] == uid), None)
    out = {"busca": [(i, n, s, url_for("torre_campo.responsaveis", modo="usina", usina=i))
                     for i, n, s in CU.busca(todas, _ordem_do_nome)],
           "u": u, "nome": "" if u else nome, "erros": {}}
    from ...campo import relatorio_usina as RU
    hoje_rel = visao._agora().date()
    out.update(rel_meses=RU.meses(hoje_rel), rel_mes=RU.mes_padrao(hoje_rel), rel_temas=RU.TEMAS,
               rel_campos=RU.campos_por_tema())
    if not u:
        return out
    uid = u["usina_id"]
    hoje = visao._agora().date()
    # as linhas da Visão que cada quadro mostra, com os mesmos botões (o card da ronda, da OS, a janela da PT)
    pendente = (u.get("ronda") or {}).get("tipo") in ("nunca", "sem_ronda", "longa_pendente")
    out.update(ronda_pendente=CU.linhas(u, "acomp", ("Ronda",)) if pendente else [],
               ronda_limpeza=CU.linhas(u, "acomp", ("Ronda", "Limpeza")),
               os_pendentes=CU.linhas(u, "manut", ("Atrasadas", "Pausadas")),
               os_linhas=CU.linhas(u, "manut", ("Parada agora", "OS abertas", "Vencem até amanhã", "Semana", "Zeladoria")),
               # as PT esperando o De acordo, na lista do número da PT do Painel (05/11/2026: "ao clicar no KPI aparece
               # o mesmo card que aparece em visão do responsável > painel")
               pts=campo_painel.pts([u]))
    liberadas = setor_telas.liberadas_do_menu()
    out["link"] = {t: liberadas is None or t in liberadas for t in ("hseq/mesa", "campo/rondas")}
    # os técnicos que o PCM põe na usina hoje (a regra do App desde 29/10/2026); sem ler, a lista fica vazia e a tela diz
    atr = None
    try:
        from ...pcm import atribuicoes as A
        est = A.ler(current_app.config)
        if not (est.get("erro") and not est.get("velha")):
            atr = A.atuais(est, int(hoje.strftime("%Y%m%d")))
    except Exception:           # noqa: BLE001
        _log_campo.exception("Central da usina: as atribuições do PCM não abriram")
    if atr is None:
        out["erros"]["tecnicos"] = "os técnicos por usina do PCM"
    out["pessoas"] = CU.pessoas(uid, visao._Base(), atr)
    try:
        from ..hseq import _pendencias as pendencias_da_mesa
        mesa = pendencias_da_mesa({})
        out["seguranca"] = CU.seguranca(uid, mesa["listas"])
        if mesa["erros"]:
            out["erros"]["seguranca"] = "parte das pendências da Segurança"
    except Exception:           # noqa: BLE001
        _log_campo.exception("Central da usina: a Mesa da Segurança não abriu")
        out["seguranca"], out["erros"]["seguranca"] = [], "as pendências da Segurança"
    try:
        out["chamados_mes"] = campo_resp.chamados_finalizados(uid, hoje)
    except Exception:           # noqa: BLE001
        _log_campo.exception("Central da usina: os chamados finalizados não abriram")
        out["chamados_mes"], out["erros"]["chamados_mes"] = [], "os chamados finalizados no mês"
    # o gráfico da geração do mês no quadro da Performance (05/11/2026, Levi: "Quero que o gráfico de geração também
    # apareça na visão do responsável > central da usina"): o mesmo da janela do PR, do mesmo leitor
    out["graf_ger"], out["serie_ger"] = None, []
    try:
        import calendar
        serie = campo_resp.serie_diaria(uid, hoje.year * 100 + hoje.month, campo_resp.Nomes(visao._Base()))
        out["serie_ger"] = serie["dias"]            # os ofensores do prontuário (`comando/ofensores.py`)
        if serie["dias"]:
            out["graf_ger"] = campo_graficos.geracao(serie["dias"], calendar.monthrange(hoje.year, hoje.month)[1])
    except Exception:           # noqa: BLE001
        _log_campo.exception("Central da usina: a série do dia a dia não abriu")
        out["erros"]["serie"] = "a série do dia a dia da geração (o gráfico)"
    return out


@bp.route("/responsaveis")
def responsaveis():
    """Os cartões dos responsáveis (o padrão de quem não é responsável) ou, com um escolhido (no cartão, no filtro, ou o
    próprio, pelo login), as usinas dele nos dois blocos: Performance (meta, PR, disponibilidade) e Acompanhamento
    (rondas, PT, chamados, extintores); em cada um, o que pede foco, o que pede acompanhamento e o que pode esperar.
    Filtros de responsável, cliente e busca; "Todos" vai como "*"."""
    # a aba "Prontuário da usina" saiu (Levi, 16/11/2026: "Tire a opção de prontuário da Visão do Responsável, no painel na
    # parte de performance vai ter a opção 'ver prontuário' e vai para a parte de UFV"): o endereço guardado vai ao
    # prontuário da Usinas (que veio do Comando para a Usinas 360° no mesmo dia: /t/campo/usinas)
    if request.args.get("modo") == "usina":
        uid = visao.D._id(request.args.get("usina"))
        return redirect(na_raiz(f"/t/campo/usinas/{uid}" if uid else "/t/campo/usinas"))
    leitura = campo_resp.visao_responsaveis()
    d = leitura.dados
    # o bloco Manutenção no limite de quem olha: o parâmetro (o campo do bloco) vence o cookie; sem os dois, 30
    pedido_limite = request.args.get("limite")
    limite = campo_resp.limite_do_pedido(pedido_limite if pedido_limite is not None
                                         else request.cookies.get(COOKIE_LIMITE))
    todas = campo_resp.com_manutencao(d.get("usinas") or [], limite)
    # o responsável que entrou pelo Fracttal vai direto para a Visão geral, nas usinas dele, e não vê os cartões (Levi,
    # 12/10/2026: "caso a pessoa que logue seja algum desses responsáveis não vai aparecer por responsável, já vai direto
    # para Onde Focar!"); o filtro continua, para olhar as usinas de quem ele estiver cobrindo
    logado = "" if leitura.erro else _responsavel_do_login(d)
    pedido = request.args.get("responsavel")
    # o link do e-mail semanal da Segurança (03/11/2026, Levi: "O link do Nexus que vai para o e-mail tem que ser o nexus >
    # campo app > painel (filtrado no responsável)"): o `r` é o número da pessoa no cadastro, porque o livro do e-mail fica
    # na API compartilhada e não leva o nome
    r = request.args.get("r", "").strip()
    if pedido is None and r.isdigit():
        pedido = (d.get("responsaveis_por_pessoa") or {}).get(int(r))
    if pedido is None:
        responsavel = logado
    else:
        responsavel = "" if pedido == TODOS else pedido
    cliente = request.args.get("cliente", "")
    # o Cliente lista os clientes das usinas do responsável escolhido (Levi, 18/10/2026: "O filtro de cliente deve
    # filtrar de acordo com o responsável"); o cliente que não é dele deixa de valer, e a tela não esvazia
    opcoes_cliente = sorted({u.get("cliente") for u in todas if u.get("cliente") and (
        not responsavel or (u.get("responsavel") or visao.SEM_RESPONSAVEL) == responsavel)})
    if cliente not in opcoes_cliente:
        cliente = ""
    # a equipe (18/10/2026): o cartão do Ranking das equipes abre a Visão geral só com as usinas dela; o nome exato do
    # cadastro, nunca um pedaço (a busca continua para isso)
    equipe = request.args.get("equipe", "")
    q = request.args.get("q", "").strip().lower()

    def passa(u):
        return ((not cliente or u.get("cliente") == cliente)
                and (not equipe or u.get("equipe") == equipe)
                and (not q or q in " ".join(str(u.get(c) or "") for c in CAMPOS_DA_BUSCA).lower()))
    base = [u for u in todas if passa(u)]
    usinas = [u for u in base if not responsavel or (u.get("responsavel") or visao.SEM_RESPONSAVEL) == responsavel]
    # as PT esperando em usina que a Visão não lista (22/12/2026, a Central de atenção saiu do menu; Levi: "pode
    # construir"): com os mesmos filtros
    fora_base = [p for p in d.get("pts_fora") or [] if passa(p)]
    pts_fora = [p for p in fora_base if not responsavel or (p.get("responsavel") or visao.SEM_RESPONSAVEL) == responsavel]
    modo = request.args.get("modo")
    # Onde focar virou a Visão geral (Levi, 18/10/2026: "A IDEIA É QUE A VISÃO GERAL SEJA UMA MELHORIA DO ONDE FOCAR,
    # ENTÃO PODE TIRAR O ONDE FOCAR"): o endereço antigo (`modo=foco`, link guardado) abre a Visão geral
    if modo == "foco":
        modo = "geral"
    # o Ranking das equipes saiu em 09/11/2026 (Levi, pelo Scrum master: "Pode remover o ranking das equipes de 'Visão do
    # Responsável'"): o endereço guardado (`modo=ranking`, e o `equipe` que o cartão dele punha) abre o Painel
    if modo == "ranking":
        modo = "painel"
    # o Painel do responsável (28/10/2026, Levi: "quero uma tela feita mesmo para o responsável que não seja um tabelão
    # (...) uma tela inicial claro, se for para se aprofundar aí é outro nível"): a tela de entrada de quem tem um
    # responsável escolhido (pelo login, pelo cartão ou pelo filtro); a Visão geral e o Ranking são o outro nível
    if logado:
        # o responsável logado nunca vê os cartões dos outros responsáveis; o Painel, o Ranking das equipes e a Visão
        # geral das usinas dele, sim (18/10/2026; o Painel em 28/10/2026). Com "Todos" escolhido não há um responsável:
        # fica a Visão geral de todas, como antes
        modo = modo if modo in ("painel", "geral") else ("painel" if responsavel else "geral")
    elif modo not in ("cartoes", "geral", "painel"):
        modo = "painel" if responsavel else "cartoes"
    # a Visão geral (18/10/2026, Levi: "uma visão onde unifica todas as usinas"): todas as usinas do filtro numa lista
    # só, e o clique num bloco, nível ou número do resumo filtra (`filtro`, a condição daquele número no `soma`)
    filtro = campo_resp.filtro_geral(request.args.get("filtro")) if modo == "geral" else None
    # o clique no nome do bloco ORDENA a lista pela régua dele (`bloco`); o filtro só destaca o bloco dele e mantém a
    # ordem do foco (revisão de 18/10/2026: "PT esperando" ordenado pela ronda jogava a PT parada hoje para o fim)
    bloco_ordem = campo_resp.bloco_geral(request.args.get("bloco"), None) if modo == "geral" else None
    bloco_sel = campo_resp.bloco_geral(request.args.get("bloco"), filtro) if modo == "geral" else None
    lista_geral = campo_resp.lista_geral(usinas, filtro, bloco_ordem) if modo == "geral" else []
    contagem_geral = ({k: len(campo_resp.filtrar_geral(usinas, k)) for k in campo_resp.FILTROS_GERAL}
                      if modo == "geral" else {})
    # o Painel: os quadros sobre as MESMAS usinas (nexus/campo/painel_responsavel.py); as Pendências de OS no lugar do
    # Ranking das equipes desde 09/11/2026
    from ...campo import painel_responsavel as campo_painel
    painel = (campo_painel.montar(responsavel or "Todos os responsáveis", usinas, fora=pts_fora) if modo == "painel"
              else None)
    # o Nexus IA Insights de cada usina do responsável (29/11/2026, Levi: "Quero trazer esse Nexus IA Insights de Usinas >
    # Prontuário usinas para Usinas 360° · Visão do responsável [...] vai servir para guiar o supervisor e ele não ter
    # que ficar abrindo a mesma aba"): o MESMO diagnóstico do dia do prontuário (a rota de lá, um por usina por dia, o
    # lote da madrugada já faz o de todas), da pior meta para a melhor, como a Performance do Painel. Só no Painel de um
    # responsável: o de todos seriam todas as usinas
    insights_ia = (sorted(usinas, key=campo_painel.R.ordem_da_meta) if modo == "painel" and responsavel else [])
    nomes = sorted({u.get("responsavel") or visao.SEM_RESPONSAVEL for u in [*todas, *(d.get("pts_fora") or [])]}
                   | ({responsavel} if responsavel else set()),
                   key=lambda n: (n == visao.SEM_RESPONSAVEL, n))
    # a faixa "Parada agora" (18/10/2026): as OS de parada abertas nas usinas DO FILTRO, a mais antiga primeiro
    faixa = sorted(((u, p) for u in usinas for p in u.get("paradas_abertas") or ()),
                   key=lambda up: (up[1]["_ini"], up[0]["usina"]))
    # as mesmas paradas, para a janela que o número "Paradas agora" abre na tabela de todos (23/12/2026), com os dias
    hoje = visao._agora().date()
    paradas = [dict(usina=u["usina"], responsavel=u.get("responsavel") or visao.SEM_RESPONSAVEL, escopo=p["escopo"],
                    os=p["os"], desde=p["inicio"], dias=max(0, (hoje - ini.date()).days) if (ini := visao._dt(p["_ini"])) else None)
               for u, p in faixa] if modo == "cartoes" else []
    from ...campo import manutencao as campo_manut, tarefas_os
    html = render_template("campo/responsaveis.html", **_comum(
        "responsaveis", leitura, responsavel=responsavel, cliente=cliente, q=request.args.get("q", ""), modo=modo,
        equipe=equipe, sem_regiao=visao.SEM_REGIAO, painel=painel, insights_ia=insights_ia,
        temas_relatorio=campo_relatorio.TEMAS,
        filtro=filtro, filtros_geral=campo_resp.FILTROS_GERAL, lista_geral=lista_geral, contagem_geral=contagem_geral,
        bloco_sel=bloco_sel, bloco_ordem=bloco_ordem,
        blocos_geral=[(b, nome, txt, campo_resp.bloco(usinas, b)) for b in campo_resp.BLOCOS_GERAL
                                           for bb, nome, txt in campo_resp.BLOCOS if bb == b],
        base_pequena=visao.BASE_PEQUENA,
        responsavel_logado=logado, aviso=request.args.get("aviso", ""), limite=limite, faixa=faixa, paradas=paradas, estado_os=tarefas_os.estado(),
        limites_atrasada=(campo_manut.LIMITE_MIN, campo_manut.LIMITE_PADRAO, campo_manut.LIMITE_MAX),
        iniciais=_iniciais,
        foto_os=campo_resp.foto_das_os(((d.get("info") or {}).get("manut") or {}).get("gerado_em"), visao._agora()),
        usinas=usinas, cartoes=campo_resp.por_responsavel(base, fora_base),
        resumo=campo_resp.soma(responsavel or "Todos", usinas, pts_fora), pts_fora=pts_fora,
        pts_geral=campo_painel.pts(usinas, pts_fora) if modo == "geral" and pts_fora else None,
        blocos=[(b, nome, txt, campo_resp.bloco(usinas, b)) for b, nome, txt in campo_resp.BLOCOS],
        opcoes_responsavel=nomes, opcoes_cliente=opcoes_cliente,
        sem_responsavel=visao.SEM_RESPONSAVEL, reguas=campo_resp.REGUAS, rotulo_area=campo_resp.ROTULO_AREA,
        sites=(d.get("sites_fracttal") or {}) if modo == "geral" else {}, info=d.get("info") or {},
        erros=d.get("erros") or {},
        mes_id=d.get("mes_id"),
        limites={"meta_ok": campo_resp.META_NA_META, "meta_atencao": campo_resp.META_ATENCAO,
                 "disp_ok": campo_resp.DISP_OK, "disp_critico": campo_resp.DISP_CRITICO}))
    resp = make_response(html)
    if pedido_limite is not None:
        resp.set_cookie(COOKIE_LIMITE, str(limite), max_age=365 * 24 * 3600, path=raiz() or "/", samesite="Lax",
                        secure=bool(current_app.config.get("SESSION_COOKIE_SECURE")))
    return resp


# As janelas por cima da Visão do responsável (Levi, 12/10/2026: "precisamos mostrar para o supervisor de onde está
# vindo!"): um pedaço de página (sem a moldura do Nexus) que a tela carrega num <dialog> com o fundo desfocado. Meta: a
# tabela do dia a dia; PR: a geração com a linha do POA e a curva do PR; Disponibilidade: o mapa diário e as OS que
# formaram o valor. Cada uma lê o MESMO dado da tela dona, publicado no banco pela plataforma.
# Extintores (28/10/2026): a linha do quadro "Extintores vencidos" do Painel do responsável abre os extintores da usina
# que pedem atenção (vencidos, a vencer, sem conferência), a conta do HSEQ que a Visão já leu
PAINEIS = {"meta": "Meta do mês", "pr": "PR do mês", "disp": "Disponibilidade do mês", "ativos": "Ativos falhando",
           "extintores": "Extintores"}


@bp.route("/responsaveis/usina/<int:usina_id>/<painel>")
def responsaveis_painel(usina_id, painel):
    if painel == "ronda":
        return _resp_ronda(usina_id)
    if painel not in PAINEIS:
        abort(404)
    return _resp_painel(usina_id, painel)


def _num(v) -> int | None:
    try:
        return int(float(str(v).strip()))
    except (TypeError, ValueError):
        return None


def _resp_ronda(usina_id):
    """O card da ronda por cima da Visão do responsável (Levi, 18/10/2026: "ao clicar na última ronda aparece um card
    sobreposto sobre a tela com um blur de fundo mostrando como foi a última ronda, fotos, data, quem fez"): a ronda do
    histórico da usina (o mesmo do Rondas › usina, 90 dias) pela OS ou, sem OS (avulsa, validação por foto), pelo dia.
    As fotos são as da OS no Fracttal, pedidas pela janela só quando ela abre (`ronda_fotos_os`). O que quebrar vira a
    mensagem dentro da janela, nunca um 500 cru (como `_resp_painel`)."""
    os_, dia = _num(request.args.get("os")), str(request.args.get("data") or "")[:10]
    try:
        leitura = visao.rondas()
        d = leitura.dados or {}
        hist = [] if leitura.erro else visao.historico_usina(d.get("todas") or [], ronda_checklist.respostas(),
                                                              usina_id, d.get("validacoes") or [])
        r = (next((x for x in hist if _num(x.get("os")) == os_ and not x.get("validada")), None) if os_ else
             next((x for x in hist if dia and x.get("data") == dia), None))
        nome = next((c.get("usina") for c in d.get("mobilizadas") or [] if c.get("usina_id") == usina_id), "")
        erro = leitura.erro or ""
    except Exception as e:      # noqa: BLE001 — a janela diz o erro; a Visão segue
        _log_campo.exception("Visão do responsável: o card da ronda da usina %s não montou", usina_id)
        r, nome, erro = None, "", f"{type(e).__name__}: {str(e)[:160]}"
    return render_template("campo/_resp_ronda.html", r=r, usina=nome, erro=erro, duracao=_duracao,
                           dia_longo=lambda s: f"{s[8:10]}/{s[5:7]}/{s[:4]}" if s and len(s) >= 10 else (s or "—"))


def _filtros_do_painel(d: dict) -> tuple[str, str, str]:
    """(responsável, cliente, busca) do pedido, como o Painel lê: sem `responsavel`, o do login; "Todos" vai como "*"."""
    pedido = request.args.get("responsavel")
    responsavel = _responsavel_do_login(d) if pedido is None else ("" if pedido == TODOS else pedido)
    return responsavel, request.args.get("cliente", ""), request.args.get("q", "").strip().lower()


def _no_painel(u: dict, responsavel: str, cliente: str, q: str) -> bool:
    """A usina entra no Painel do pedido? A mesma conta da rota da Visão (`responsaveis`): responsável, cliente e busca."""
    return ((not responsavel or (u.get("responsavel") or visao.SEM_RESPONSAVEL) == responsavel)
            and (not cliente or u.get("cliente") == cliente)
            and (not q or q in " ".join(str(u.get(c) or "") for c in CAMPOS_DA_BUSCA).lower()))


def _verificacao_das(nomes: set) -> dict:
    """As OSs em verificação das usinas `nomes` (nexus/campo/verificacao.py) e o que a tela diz junto: {"r" (a lista e
    as que ficaram de fora), "lida", "pronta" (a fila já foi lida neste servidor), "cos", "erro_cos"}. A fila é a que a
    Aprovação de OS relê em segundo plano e guarda: nada aqui lê o Fracttal (o COS usa o pessoal do Fracttal já guardado
    por 1 h)."""
    from ...cadastro import fracttal_pessoal
    por_nome = (visao.usinas_do_fracttal().dados or {}).get("por_nome") or {}
    alvo = {k: cad for k, cad in por_nome.items() if cad.get("usina") in nomes}
    campo_aprovacao._pedir_releitura()      # a fila velha (mais de 10 min) é relida em segundo plano, como na Aprovação
    linhas = regras_app._FILA_CACHE.get("linhas")
    lida = campo_aprovacao._lida_em()
    cos, erro_cos = None, ""
    try:
        cos = campo_verif.criadores_cos(visao._base(), visao._sessao(), fracttal_pessoal.ler_pessoal)
        erro_cos = cos.get("erro") or ""
    except Exception as e:      # noqa: BLE001 — sem o setor COS agora: a lista sai sem esse filtro, e diz
        _log_campo.exception("Visão do responsável: quem é do COS não veio")
        erro_cos = f"{type(e).__name__}: {str(e)[:120]}"
    return {"r": campo_verif.oss(linhas or [], alvo, cos, datetime.now(timezone.utc)), "pronta": linhas is not None,
            "lida": datetime.fromtimestamp(lida, _BRT).strftime("%d/%m %H:%M") if lida else "", "cos": cos,
            "erro_cos": erro_cos}


@bp.route("/responsaveis/verificacao")
def responsaveis_verificacao():
    """As OSs em verificação do Painel do responsável (Levi, 29/10/2026; a regra em nexus/campo/verificacao.py): o
    número (`so=n`, em JSON), que a tela pede DEPOIS de abrir ("Pense em como fazer isso sem pesar todo carregamento"), e
    a lista na janela. Os filtros são os do Painel: responsável, cliente e busca."""
    d = campo_resp.visao_responsaveis().dados or {}
    responsavel, cliente, q = _filtros_do_painel(d)
    nomes = {u.get("usina") for u in d.get("usinas") or [] if _no_painel(u, responsavel, cliente, q)}
    # a forma de lista da Minha equipe (`forma=lista`, 01/12/2026) saiu com o Em verificação de lá na rodada 3 do mesmo
    # dia (Levi: "E essas em verificação aí, tem que sair"): a rota é só a do Painel, com a tabela dele
    v = _verificacao_das(nomes)
    if request.args.get("so") == "n":
        return {"n": len(v["r"]["lista"]), "lida": v["lida"], "pronta": v["pronta"]}
    return render_template("campo/_resp_verificacao.html", **v, responsavel=responsavel, fila=campo_aprovacao.estado(),
                           cor_espera=_cor_espera)


@bp.route("/responsaveis/equipe/onde")
def responsaveis_equipe_onde():
    """A coluna "Onde a equipe está agora" da Minha equipe (Levi, 30/11/2026: "na coluna lateral, uma coluna de
    localização da equipe"; "onde minha equipe está agora"): o último ponto do Nexus Field de cada técnico das equipes do
    responsável, pelo Mapa de equipe (equipe_tela.posicoes_do_responsavel; o registro da LGPD é gravado antes). A tela
    pede este pedaço a cada 2 min e ele nunca fica na cópia do navegador. O nome que não é de responsável nenhum: 404.
    Desde a rodada 3 (01/12/2026) cada técnico traz as rondas das usinas dele e o técnico sem o Nexus Field aparece
    (`minha_equipe_tela.coluna`, a mesma conta da página)."""
    from . import minha_equipe_tela
    nome = request.args.get("responsavel", "").strip()
    d = campo_resp.visao_responsaveis().dados or {}
    pid = next((p for p, n in (d.get("responsaveis_por_pessoa") or {}).items() if n == nome), None) if nome else None
    if pid is None:
        abort(404)
    onde = minha_equipe_tela.coluna(current_app.config, equipe_tela.posicoes_do_responsavel(pid), d, nome)
    r = make_response(render_template("campo/_minha_equipe_onde.html", responsavel_pid=pid, **onde))
    r.headers["Cache-Control"] = "no-store"
    return r


@bp.route("/responsaveis/equipe")
def responsaveis_equipe():
    """A Minha equipe (Levi, 30/11/2026: "Kanban da programação semanal do quadro da semana do PCM [...] a pessoa pode
    filtrar por equipe. E embaixo desse Kanban aí pode ter OS pausadas, últimas rondas, backlog, pendências da equipe. Na
    coluna lateral, uma coluna de localização da equipe"): o Quadro só com as usinas do responsável, os quatro blocos e
    onde cada técnico está. A montagem mora em minha_equipe_tela.py; sem UM responsável, volta ao Painel com o aviso."""
    from . import minha_equipe_tela
    return minha_equipe_tela.montar()


@bp.route("/responsaveis/equipe/blocos")
def responsaveis_equipe_blocos():
    """O pedaço da Minha equipe (11/12/2026): o "Não couberam na semana", os blocos (OS pausadas, Tarefas atrasadas,
    Backlog) e a tabela do Fora da programação, que a página leve pede logo depois de abrir. Com os filtros no navegador
    a página do responsável de mais usinas tinha ido a 1,8 MB e 1,2 a 11 s no ar; estas partes ficam por baixo do kanban.
    A mesma conta da página inteira (`minha_equipe_tela.montar(pedaco=True)`), debaixo do mesmo portão, `no-store`."""
    from . import minha_equipe_tela
    return minha_equipe_tela.montar(pedaco=True)


@bp.route("/responsaveis/equipe/fora/voltar", methods=["POST"])
def responsaveis_equipe_fora_voltar():
    """O "Voltar para a programação" da tabela Fora da programação da Minha equipe (Levi, 01/12/2026: "tem um jeito do
    supervisor fazer voltar para a programação, tá certo? Tanto como o PCM faz, ele tem que ter esse poder"): o "Tirar
    motivo" do PCM, com a mesma permissão e a mesma conta (`minha_equipe_tela.voltar`). Mora debaixo de
    /t/campo/responsaveis/ (o portão da Visão do responsável): o supervisor que não abre o painel do PCM também tira."""
    from . import minha_equipe_tela
    return minha_equipe_tela.voltar()


@bp.route("/responsaveis/equipe/pausada/justificar", methods=["POST"])
def responsaveis_equipe_pausada_justificar():
    """O Justificar da OS pausada sem motivo, no menu da linha das OS pausadas da Minha equipe (14/12/2026,
    `minha_equipe_tela.justificar`): o motivo do PCM em todas as tarefas abertas da OS, pela mesma permissão do Voltar."""
    from . import minha_equipe_tela
    return minha_equipe_tela.justificar()


@bp.route("/responsaveis/equipe/pedir")
def responsaveis_equipe_pedir():
    """O pedaço da Nova demanda do "Pedir a um setor" do alto da Minha equipe (a da Caixa de entrada, que volta para cá)."""
    from . import minha_equipe_tela
    return minha_equipe_tela.pedir()


@bp.route("/responsaveis/relatorio.pdf")
def responsaveis_relatorio():
    """O relatório do Painel em PDF (Levi, 29/10/2026: "Botão de baixar relatório (...) será em PDF com basicamente o que
    tem focado no que falta para o supervisor, para não ficar tanta informação, terá um resumo no início e depois
    aprofunda!"): o MESMO painel da tela (os filtros dela), a faixa "Parada agora" e as OSs em verificação, no
    nexus/campo/painel_relatorio.py."""
    from ...campo import painel_responsavel as campo_painel
    painel_relatorio = campo_relatorio
    d = campo_resp.visao_responsaveis().dados or {}
    limite = campo_resp.limite_do_pedido(request.cookies.get(COOKIE_LIMITE))
    todas = campo_resp.com_manutencao(d.get("usinas") or [], limite)
    responsavel, cliente, q = _filtros_do_painel(d)
    usinas = [u for u in todas if _no_painel(u, responsavel, cliente, q)]
    painel = campo_painel.montar(responsavel or "Todos os responsáveis", usinas,
                                 fora=[p for p in d.get("pts_fora") or [] if _no_painel(p, responsavel, cliente, q)])
    faixa = sorted(((u, p) for u in usinas for p in u.get("paradas_abertas") or ()),
                   key=lambda up: (up[1]["_ini"], up[0]["usina"]))
    # os temas que a pessoa marcou na janela do Exportar (Levi, 30/10/2026: "a pessoa possa marcar o tema que ela quer
    # levar"): `tema` repetido no endereço; sem nenhum, todos. As OSs em verificação só são contadas se pedidas
    temas = painel_relatorio.temas_do_pedido(request.args.getlist("tema"))
    v = _verificacao_das({u.get("usina") for u in usinas}) if "verif" in temas else {"r": None, "pronta": False}
    filtros = [x for x in (f"cliente {cliente}" if cliente else "", f"busca \"{q}\"" if q else "") if x]
    agora = datetime.now(_BRT)
    pdf = painel_relatorio.gerar(painel, faixa, v["r"] if v["pronta"] else None, filtros=filtros,
                                 gerado_em=agora.strftime("%d/%m/%Y %H:%M"), temas=temas)
    nome = f"Painel do responsável - {responsavel or 'todos'} - {agora.strftime('%Y-%m-%d')}.pdf"
    return Response(pdf, mimetype="application/pdf",
                    headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(nome),
                             "Cache-Control": "no-store"})



@bp.route("/responsaveis/usina/<int:usina_id>/relatorio.pdf")
def responsaveis_usina_relatorio(usina_id):
    """O relatório da usina em PDF, para o cliente (Levi, 04/11/2026: "é interessante que dê para baixar um relatório da
    usina também! Algo bem profissional para o cliente!"): o mês (`mes`, AAAA-MM: o atual ou um dos dois anteriores; o
    anterior de início), os temas marcados na janela (`tema` repetido; sem nenhum, todos) e, desde 12/11/2026, os campos
    de cada tema (`campo` repetido; sem nenhum, todos os dos temas: "que dê para editar os campos que eu quero que
    apareça"), em nexus/campo/relatorio_usina.py. Só as usinas da Visão (as mobilizadas)."""
    from ...campo import relatorio_usina as RU
    d = campo_resp.visao_responsaveis().dados or {}
    if not any(u["usina_id"] == usina_id for u in d.get("usinas") or []):
        abort(404)
    agora = datetime.now(_BRT)
    hoje = agora.date()
    mes = RU.mes_do_pedido(request.args.get("mes"), hoje)
    temas = RU.temas_do_pedido(request.args.getlist("tema"))
    dados = RU.dados(usina_id, mes, hoje)
    campos = RU.campos_do_pedido(request.args.getlist("campo"), temas)
    temas = RU.temas_dos_campos(temas, campos)
    pdf = RU.gerar(dados, temas, gerado_em=agora.strftime("%d/%m/%Y às %H:%M"), campos=campos)
    nome = f"Relatório {dados['usina']} - {mes}.pdf"
    return Response(pdf, mimetype="application/pdf",
                    headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(nome),
                             "Cache-Control": "no-store"})


def _observacoes(u: dict, d: dict, aviso: str = "", erro: str = "", texto: str = "") -> dict:
    """A Observação do responsável na janela da Meta (Levi, 13/10/2026): as da usina, a mais nova em cima, e se quem
    está na tela pode escrever (Responsável O&M de alguma usina, pelo login do Fracttal; quem cobre outro também)."""
    logado = _responsavel_do_login(d)
    usuario = session.get("usuario") or {}
    try:
        lista, erro_leitura = campo_obs.da_usina(u["usina_id"]), ""
    except Exception as e:      # noqa: BLE001 — banco fora: a janela diz, o resto segue
        lista, erro_leitura = [], f"Não consegui ler as observações no banco ({type(e).__name__})"
    pode = bool(logado and usuario.get("email"))
    return {"lista": lista, "pode": pode, "quem": usuario.get("nome") or logado, "aviso": aviso,
            "erro": erro or erro_leitura, "texto": texto,
            # o mesmo id até gravar: a janela que errou mantém o do envio anterior (não duplica); a salva traz um novo
            "novo_id": (request.form.get("novo_id") or "") if erro else uuid.uuid4().hex[:12],
            "cobrindo": u.get("responsavel") if pode and visao._norm_nome(logado) != visao._norm_nome(u.get("responsavel"))
            else ""}


@bp.route("/responsaveis/usina/<int:usina_id>/observacao", methods=["POST"])
def responsaveis_observacao(usina_id):
    """Grava a Observação do responsável e devolve a janela da Meta de novo (com a observação nova, ou com o motivo da
    recusa e o texto digitado). Só da própria página (a régua da moldura: pedido de outro site é 403)."""
    from ...auth.origem import de_outro_site as _de_outro_site
    if _de_outro_site():
        abort(403)
    leitura = campo_resp.visao_responsaveis()
    u = next((x for x in (leitura.dados or {}).get("usinas") or [] if x["usina_id"] == usina_id), None)
    if u is None:
        abort(404)
    hoje = visao._agora().date()
    texto = request.form.get("texto") or ""
    try:
        campo_obs.escrever(usina_id, texto, session.get("usuario"), _responsavel_do_login(leitura.dados or {}),
                           u.get("responsavel") or "", hoje.year * 100 + hoje.month,
                           novo_id=request.form.get("novo_id") or "")
    except campo_obs.Recusada as e:
        return _resp_painel(usina_id, "meta", obs_erro=str(e), obs_texto=texto)
    except Exception as e:      # noqa: BLE001 — banco fora: a janela diz, o texto digitado não se perde
        return _resp_painel(usina_id, "meta", obs_texto=texto,
                            obs_erro=f"Não consegui gravar no banco ({type(e).__name__}). Tente de novo em instantes")
    return _resp_painel(usina_id, "meta", obs_aviso="Observação salva")


def _resp_painel(usina_id, painel, obs_aviso="", obs_erro="", obs_texto=""):
    """A janela da usina. O que quebrar ao montar vira a mensagem dentro dela, com o tipo e o texto do erro, e vai ao
    log da máquina; nunca um 500 cru (13/10/2026: a janela da Meta dava "HTTP 500" em todas as usinas no servidor
    recém-subido, e a mesma versão abria no PC: sem o texto do erro não havia como saber o que lá era diferente)."""
    from werkzeug.exceptions import HTTPException
    try:
        return _resp_painel_montar(usina_id, painel, obs_aviso, obs_erro, obs_texto)
    except HTTPException:
        raise
    except Exception as e:      # noqa: BLE001 — a janela diz o erro; a Visão segue
        _log_campo.exception("Visão do responsável: a janela %s da usina %s não montou", painel, usina_id)
        return (f'<header class="cr-jan-cab"><div><p class="gc-eyebrow">{escape(PAINEIS.get(painel, ""))}</p>'
                f'<h2>Não consegui montar esta janela</h2></div></header>'
                f'<div class="cn-erro" role="alert"><b>{escape(type(e).__name__)}: {escape(str(e)[:200])}.</b> Feche e '
                f'abra de novo; se repetir, mande este texto a quem cuida do Nexus.</div>')


def _resp_painel_montar(usina_id, painel, obs_aviso="", obs_erro="", obs_texto=""):
    leitura = campo_resp.visao_responsaveis()
    u = next((x for x in (leitura.dados or {}).get("usinas") or [] if x["usina_id"] == usina_id), None)
    if u is None:
        abort(404)
    import calendar
    hoje = visao._agora().date()
    dias_mes = calendar.monthrange(hoje.year, hoje.month)[1]
    ctx = {"u": u, "painel": painel, "titulo": PAINEIS[painel], "mes_txt": hoje.strftime("%m/%Y"), "erro": "",
           "limites": {"meta_ok": campo_resp.META_NA_META, "meta_atencao": campo_resp.META_ATENCAO,
                       "disp_ok": campo_resp.DISP_OK, "disp_critico": campo_resp.DISP_CRITICO}}
    if painel == "extintores":       # nada a ler: a conta do HSEQ já veio com a usina (`responsaveis.extintores`)
        from ...hseq import extintores as EXT
        ctx["ext_alerta"] = EXT.ALERTA_DIAS
        return render_template("campo/_resp_painel.html", **ctx, duracao=_idade_min)
    try:
        nomes = campo_resp.Nomes(visao._Base())
        if painel in ("meta", "pr"):
            serie = campo_resp.serie_diaria(usina_id, hoje.year * 100 + hoje.month, nomes)
            # a Meta leva o POA e a disponibilidade de cada dia (Levi, 13/10/2026): o mapa diário da Disponibilidade
            disp = campo_resp.disp_diaria(usina_id, hoje.strftime("%Y-%m"), nomes) if painel == "meta" else None
            ctx.update(serie=serie, tabela=campo_resp.tabela_meta(serie, disp, (u.get("disp") or {}).get("disp")),
                       graf_ger=campo_graficos.geracao(serie["dias"], dias_mes) if serie["dias"] else None,
                       graf_pr=campo_graficos.pr(serie["dias"], dias_mes) if serie["dias"] else None)
        elif painel == "disp":
            ctx.update(disp=campo_resp.disp_diaria(usina_id, hoje.strftime("%Y-%m"), nomes),
                       oss=campo_resp.os_disponibilidade(usina_id, hoje.strftime("%Y-%m"), nomes))
        elif painel == "ativos":       # os ativos falhando da Engenharia › Confiabilidade (Levi, 13/10/2026)
            ctx.update(at=campo_resp.ativos_da_usina(usina_id, hoje),
                       tela_confiabilidade="torre_engenharia.confiabilidade")
    except Exception as e:      # noqa: BLE001 — banco fora: a janela diz, a tela segue
        _log_campo.exception("Visão do responsável: a leitura da janela %s da usina %s falhou", painel, usina_id)
        ctx["erro"] = f"Não consegui ler o banco do Nexus ({type(e).__name__}: {str(e)[:160]})"
    if painel == "meta":
        ctx["obs"] = _observacoes(u, leitura.dados or {}, obs_aviso, obs_erro, obs_texto)
    return render_template("campo/_resp_painel.html", **ctx, duracao=_idade_min)


@bp.route("/responsaveis/pt/<numero>")
def responsaveis_pt(numero):
    """A PT por cima da Visão do responsável (Levi, 12/10/2026: "não tirar a pessoa da tela pois ela vai ter que voltar
    para ver mais usinas, se pudesse aparecer sobreposto para o supervisor aprovar seria perfeito!"): a mesma linha da
    PT e a mesma decisão da tela da PT (`pt_aprovar`), assinada com o login do Fracttal; o `volta` traz de volta à Visão
    do responsável, com os filtros dela (o portão só aceita /t/campo/ e /t/hseq/)."""
    ativo = request.args.get("ativo")
    volta = request.args.get("volta") or ""
    volta = volta if volta.startswith("/t/campo/") and not volta.startswith("//") else ""
    if request.headers.get("Sec-Fetch-Dest") == "document":
        # aberto como página (o Voltar de um card antigo, o histórico, um link copiado), o pedaço sai cru, sem a moldura
        # nem o estilo (04/12/2026, o print de dois supervisores): a página inteira da PT é o card de assinar
        args = {"ativo": ativo} if ativo is not None else {}
        return redirect(url_for("torre_campo.pt_assinar", numero=numero, de=volta or None, **args))
    leitura = visao.pts()
    p = visao.pt(numero, ativo) if not leitura.erro else None
    nexus, erro_nexus, recusa_app = None, "", ""
    if p:
        try:
            nexus = decisao_pt.da_pt(p["numero"], p.get("codigo") or "")
        except Exception as e:      # noqa: BLE001 — sem o livro de decisões, a janela abre e diz
            erro_nexus = f"Não consegui ler as decisões do Nexus ({type(e).__name__})"
        if nexus and decisao_pt.recusada_pelo_app(p, [nexus]):
            recusa_app, nexus = p.get("nexus_recusa") or "o App não aplicou a decisão", None
    return render_template("campo/_resp_pt.html", p=p, numero=numero, ativo=ativo, volta=volta, erro=leitura.erro,
                           nexus=nexus, erro_nexus=erro_nexus, recusa_app=recusa_app, situacoes=SITUACAO_PT,
                           quem_assina=decisao_pt.aprovadores(p)["texto"] if p else "",
                           entrar=_login_da_pt(p["numero"], p.get("codigo") or "") if p else "",
                           idade_min=_idade_min, decisoes=decisao_pt.DECISOES, quando=visao._dt)


# ── Permissões de trabalho (visão nossa) ─────────────────────────────────────────────────────────────────────────
SITUACAO_PT = {"aguardando": ("Aguardando", "alerta"), "de_acordo": ("De acordo", "ok"),
               "negada": ("Não autorizada", "critico"), "vencida": ("Vencida", "neutro")}


# sem o prefixo, como o roteamento o entende; todo redirecionamento a ela passa pelo na_raiz (debaixo do /nexus, o
# endereço cru levava à plataforma de Performance; porta única, 10/10/2026)
TELA_PT = "/t/hseq/apr-pt"


def _onde_pt():
    """A torre e a tela onde a PT mora desde 09/10/2026: Segurança · HSEQ > APR e PT (import tardio: a torre HSEQ
    importa esta)."""
    from ..hseq import TORRE as HSEQ
    return HSEQ, HSEQ.tela("apr-pt")


def _aviso_pt() -> str:
    """O aviso das telas da PT: o da sessão (a recusa no clique) ou o da decisão desta pessoa que o gravador por trás
    recusou ao gravar (15/12/2026: a linha decidida no App, ou por outro, entre o clique e a gravação)."""
    a = session.pop("pt_aviso", "")
    if a:
        return a
    try:
        return " ".join(decisao_pt.avisos_de((session.get("usuario") or {}).get("email") or ""))
    except Exception:       # noqa: BLE001 — sem a fila, a tela abre sem o aviso (o disco o traz na próxima)
        return ""


def _gravando(numero) -> bool:
    """A decisão desta PT ainda está na fila do gravador (o "salva" no alto diz "gravando no banco")."""
    try:
        n = str(numero or "")
        return bool(n) and any(d.get("pt") == n for d in decisao_pt.na_fila())
    except Exception:       # noqa: BLE001 — sem a fila, vale o texto de sempre
        return False


def com_quem_assina(pts: list) -> list:
    """Põe em cada PT esperando o texto de quem pode dar o De acordo (`decisao_pt.aprovadores`), com um cadastro só."""
    if not pts:
        return pts
    try:
        b = visao._Base()
        for p in pts:
            p["quem_assina"] = decisao_pt.aprovadores(p, b)["texto"]
    except Exception:       # noqa: BLE001 — sem o cadastro, o detalhe só não diz quem assina
        pass
    return pts


@bp.route("/pt")
def pt():
    """O endereço antigo das Permissões de trabalho: a tela foi para Segurança · HSEQ > APR e PT (09/10/2026)."""
    return redirect(na_raiz(TELA_PT) + ("?" + request.query_string.decode() if request.query_string else ""))


# Os filtros de APR e PT (Levi, 24/10/2026: "Tire o filtro de região e gestor de contrato e região do brasil. Quero filtro
# para cliente, usina e responsável com contador para cada! Quero os mesmos filtros no histórico!"), em cascata como os
# da Central, cada opção com quantas PT tem com os outros filtros. O Responsável UFV é o Responsável O&M da ficha da usina.
FILTROS_PT = (("cliente", "Cliente"), ("usina", "Usina"), ("responsavel", "Responsável UFV"))
POR_PAGINA_PT = 20          # o histórico inteiro, de 20 em 20 ("para não pesar tanto")


def _opcoes_pt(linhas, fl: dict, passa) -> dict:
    """{filtro: [(valor, quantas PT)]}: o que existe com os OUTROS filtros aplicados, com a conta de cada um; as
    escolhidas ficam mesmo sem resultado (com 0) e o "Sem responsável" por último. `fl` = {filtro: [valores]}."""
    out = {}
    for campo, _rot in FILTROS_PT:
        n = {}
        for x in linhas:
            if passa(x, campo):
                v = _valor_central(x, campo)
                if v:
                    n[v] = n.get(v, 0) + 1
        for v in fl[campo]:
            n.setdefault(v, 0)
        out[campo] = sorted(n.items(), key=lambda kv: (kv[0] == visao.SEM_RESPONSAVEL, kv[0].lower()))
    return out


def _pagina() -> int:
    try:
        return max(1, int(request.args.get("pag") or 1))
    except ValueError:
        return 1


def pagina_pt():
    """Permissões de trabalho e Análise Preliminar de Risco (em Segurança · HSEQ desde 09/10/2026). Duas abas (Levi,
    05/10): as PT esperando o De acordo, por responsável ou em tabela (a linha abre o detalhe com a assinatura do técnico
    e a decisão), e o histórico das decididas, com o PDF da PT e o da APR em colunas (Levi, 09/10). Desde 24/10/2026
    (Levi: "Tire por equipe e por região de campo e deixe apenas por responsável"; "Em tabela tire a coluna região e
    coloque a coluna responsável"; os filtros de cliente, usina e responsável com contador, os mesmos no histórico; "Em
    histórico quero todo o período mostrando de 20 em 20 para não pesar tanto"). Desde 23/11/2026 só a tabela, enxuta
    (Levi: "tire a visão por responsável e deixe só a tabela"; "esses KPIs aí são inúteis": os números foram para o
    "!"; "Esse APR do dia tal aí tá matando"), com o título curto do menu, APR e PT."""
    leitura = visao.pts()
    d = leitura.dados
    gravada = session.pop("pt_gravada", "")
    aba = request.args.get("aba") if request.args.get("aba") in ("historico", "sem") else "esperando"
    # vários valores por filtro (23/11/2026, o padrão do Histórico de OS: `static/filtros-os.js`); o link de um valor só
    # (a Mesa da Segurança manda ?responsavel=...) continua valendo
    fl = {c: [v.strip() for v in request.args.getlist(c) if v.strip()] for c, _rot in FILTROS_PT}
    sit, q = request.args.get("sit", ""), request.args.get("q", "").strip().lower()
    modo = "tabela"
    campos = ("os", "numero", "tarefa", "usina", "ativo", "codigo", "equipe", "solicitante", "decidida_por", "tecnico")

    def passa(x, menos=None):
        return (all(not v or c == menos or _valor_central(x, c) in v for c, v in fl.items())
                and (not q or q in " ".join(str(x.get(c) or "") for c in campos).lower()))
    aguardando = com_quem_assina([p for p in d.get("aguardando") or [] if passa(p)])
    f = request.args.get("f", "") if request.args.get("f") in visao.PT_STATUS else ""
    contagem_pt = {s_: sum(1 for p in aguardando if _status_pt(p) == s_) for s_ in visao.PT_STATUS}
    lista_pt = [p for p in aguardando if not f or _status_pt(p) == f]
    historico = [p for p in d.get("historico") or [] if passa(p)]
    contagem = {}
    for p in historico:
        contagem[p["situacao"]] = contagem.get(p["situacao"], 0) + 1
    historico = [p for p in historico if not sit or p.get("situacao") == sit]
    # a aba Sem APR ou PT (a TST, 24/10/2026: "preciso de uma visibilidade de atividades realizadas sem APR e sem PT"):
    # a APR que pedia PT e ficou sem, e a OS fechada pelo App sem APR (`hseq/apr.py`, o livro da APR do App)
    tipo, sem, livro_apr, sem_todas = "", [], True, []
    if aba == "sem":
        from ...hseq import apr as APR
        lida = APR.sem_apr_ou_pt()
        da = lida.dados or {}
        livro_apr = bool(da.get("livro_existe"))
        tipo = "apr" if request.args.get("tipo") == "apr" else "pt"
        sem_todas = da.get("sem_apr" if tipo == "apr" else "sem_pt") or []
        sem = [x for x in sem_todas if passa(x)]
    paginada = sem if aba == "sem" else historico
    n_pag = max(1, -(-len(paginada) // POR_PAGINA_PT))
    pag = min(_pagina(), n_pag)
    fonte = {"historico": d.get("historico"), "sem": sem_todas}.get(aba, d.get("aguardando"))
    torre, tela = _onde_pt()
    # a fonte da aba Sem APR ou PT que falhou diz qual (achado 1 da auditoria de 08/11/2026: sem o aviso a tabela vazia
    # parecia "nenhuma OS sem APR")
    erro_sem = lida.erro if aba == "sem" else ""
    return render_template("campo/pt.html", **_comum(
        "pt", leitura, torre=torre, tela=tela, titulo="APR e PT",
        aviso=_aviso_pt() or (f"Não li a aba Sem APR ou PT: {erro_sem}." if erro_sem else ""), gravada=gravada,
        gravando=_gravando(gravada),
        aba=aba, modo=modo, aguardando=aguardando, n_hist=len(historico), contagem_hist=contagem, sit=sit,
        tipo=tipo, sem=sem[(pag - 1) * POR_PAGINA_PT:pag * POR_PAGINA_PT], n_sem=len(sem), livro_apr=livro_apr,
        historico=historico[(pag - 1) * POR_PAGINA_PT:pag * POR_PAGINA_PT], pag=pag, n_pag=n_pag,
        por_pagina=POR_PAGINA_PT, equipe="", q=request.args.get("q", ""), situacoes=SITUACAO_PT,
        idade_min=_idade_min, lista=lista_pt, contagem=contagem_pt, total=len(aguardando), f=f,
        sem_responsavel=visao.SEM_RESPONSAVEL, status=visao.PT_STATUS,
        fl=fl, opcoes=_opcoes_pt(fonte or [], fl, passa), filtros_pt=FILTROS_PT,
        # o relatório em PDF do Histórico (26/11/2026): os meses e os clientes que a escolha oferece
        rel=_opcoes_relatorio_pt(d or {}),
        # o aviso da estrutura de campo segue: sem ela, só um administrador dá o De acordo
        estrutura_publicada=(d or {}).get("estrutura_publicada", True)))


def _opcoes_relatorio_pt(d: dict) -> dict:
    """As escolhas do "Extrair relatório" do Histórico da APR e PT (26/11/2026, Levi: "selecionar um mês e o cliente [...]
    só PT, só APR, os dois"): os meses com PT (o mais novo primeiro, o de agora sempre) e os clientes das usinas com PT.
    O PDF é montado em `torres/hseq` (`apr_pt_relatorio`, `hseq/relatorio_apr_pt.py`)."""
    from ...hseq import relatorio_apr_pt as RAP
    todas = (d.get("historico") or []) + (d.get("aguardando") or [])
    agora = visao._agora().date().replace(day=1)
    meses = sorted({p["criada"].date().replace(day=1) for p in todas if p.get("criada")} | {agora}, reverse=True)[:12]
    return {"meses": [(f"{m:%Y-%m}", RAP.mes_por_extenso(m)) for m in meses],
            "clientes": sorted({p.get("cliente") for p in todas if p.get("cliente")}, key=str.lower),
            "tipos": list(RAP.TIPOS.items())}


@bp.route("/pt/<numero>/pdf")
def pt_pdf(numero):
    """O PDF da PT como o App anexou no Fracttal no De acordo, com a assinatura do técnico e a de quem aceitou (Levi,
    05/10: "exportar o anexo do PDF ... conforme estava no Azure"). O Nexus baixa e entrega: o link do Fracttal não
    sai para o navegador."""
    p = visao.pt(numero)
    # o aviso volta para a linha de onde se pediu o PDF (a PT de mais de uma linha, sem ela, só deixa escolher)
    ativo = request.args.get("ativo")
    try:
        if not p or not p.get("os"):
            raise pt_fracttal.SemArquivo(f"{numero} não está no livro do App")
        corpo = pt_fracttal.pdf(p["os"], p["numero"])
    except pt_fracttal.SemArquivo as e:
        session["pt_aviso"] = f"Sem PDF: {e}."
        return redirect(url_for_pt(numero, ativo))
    except Exception as e:      # noqa: BLE001 — Fracttal fora ou recusando
        session["pt_aviso"] = f"Não consegui buscar o PDF no Fracttal ({type(e).__name__}). Tente de novo em instantes."
        return redirect(url_for_pt(numero, ativo))
    return Response(corpo, mimetype="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{p["numero"]}.pdf"'})


@bp.route("/pt/<numero>/apr.pdf")
def pt_apr_pdf(numero):
    """O PDF da APR que o App anexou na tarefa do Fracttal (desde a v251), ao lado do PDF da PT (Levi, 09/10/2026:
    "terá como baixar o relatório de ambas individualmente"). O Nexus baixa e entrega: o link do Fracttal não sai."""
    p = visao.pt(numero)
    try:
        if not p or not p.get("os"):
            raise pt_fracttal.SemArquivo(f"{numero} não está no livro do App")
        corpo, nome = pt_fracttal.apr_pdf(p["os"], p.get("criada"))
    except pt_fracttal.SemArquivo as e:
        session["pt_aviso"] = f"Sem a APR: {e}."
        return redirect(request.referrer if (request.referrer or "").startswith(request.host_url) else na_raiz(TELA_PT))
    except Exception as e:      # noqa: BLE001 — Fracttal fora ou recusando
        session["pt_aviso"] = f"Não consegui buscar a APR no Fracttal ({type(e).__name__}). Tente de novo em instantes."
        return redirect(request.referrer if (request.referrer or "").startswith(request.host_url) else na_raiz(TELA_PT))
    arq = re.sub(r"[^A-Za-z0-9._ -]+", "", nome).strip().replace(" ", "-") or f"APR-{numero}"
    return Response(corpo, mimetype="application/pdf", headers={"Content-Disposition": f'attachment; filename="{arq}.pdf"'})


def url_for_pt(numero, codigo=None) -> str:
    """A tela da PT; com `codigo` (o código do ativo), a mesma linha (`assinatura._tela`)."""
    return _tela_da_pt(numero, codigo)


@bp.route("/pt/<numero>")
def pt_aprovar(numero):
    """A aprovação da PT no Nexus: uma linha da PT e a decisão dela, assinada com o login do Fracttal do OS Creator. A
    PT de mais de um ativo tem uma linha (e uma decisão) por ativo, como no App: `?ativo=<código>` escolhe qual (decisão
    4 do Levi, 11/10/2026), e a tela lista as outras linhas. Sem ele, ou com um código que a PT não tem, a PT de uma
    linha abre a dela e a de mais de uma só lista os equipamentos para escolher: abrir a 1ª calada punha o código dela
    no formulário, e a decisão caía no equipamento errado (revisão adversarial de 11/10/2026)."""
    leitura = visao.pts()
    ativo = request.args.get("ativo")
    linhas = visao.pt_linhas(numero) if not leitura.erro else []
    p = visao.pt(numero, ativo) if linhas and ativo is not None else None
    if p is None and len(linhas) == 1:
        p = linhas[0]                       # uma linha só: não há o que escolher
    escolher = bool(linhas) and p is None
    nexus, erro_nexus = None, ""
    if p:
        try:
            nexus = decisao_pt.da_pt(p["numero"], p.get("codigo") or "")
        except Exception as e:      # noqa: BLE001 — sem o livro de decisões, a tela abre e diz
            erro_nexus = f"Não consegui ler as decisões do Nexus ({type(e).__name__})"
    # o App recusou a última decisão do Nexus nesta linha: a tela diz por quê e abre o formulário de novo (v257)
    recusa_app = ""
    if p and nexus and decisao_pt.recusada_pelo_app(p, [nexus]):
        recusa_app, nexus = p.get("nexus_recusa") or "o App não aplicou a decisão", None
    torre, tela = _onde_pt()
    return render_template("campo/pt_aprovar.html", **_comum(
        "pt", leitura, torre=torre, tela=tela, p=p, linhas=linhas, escolher=escolher, ativo=ativo, numero=numero,
        nexus=nexus, erro_nexus=erro_nexus, recusa_app=recusa_app, situacoes=SITUACAO_PT,
        quem_assina=decisao_pt.aprovadores(p)["texto"] if p else "",
        # o "entre com o seu login do Fracttal" da decisão volta para ESTA linha (`assinatura._login`)
        entrar=_login_da_pt(p["numero"], p.get("codigo") or "") if p else "",
        idade_min=_idade_min, decisoes=decisao_pt.DECISOES, aviso=_aviso_pt(),
        gravada=request.args.get("gravada") == "1", quando=visao._dt))


# a última releitura forçada do livro de PT pelo card: uma por minuto, no máximo (um link velho, de PT que não existe,
# aberto várias vezes não faz o Nexus reler o livro a cada visita)
_RELIDA_PT = {"em": 0.0}


@bp.route("/pt/assinar")
def pt_assinar_lista():
    """O link fixo para assinar PT pelo celular (Levi, 20/11/2026: "pode fazer um link específico para aprovação de PTs e
    APRs via celular?", depois de uma Responsável UFV não conseguir abrir o App no celular para dar o De acordo numa PT
    de preventiva anual). Um endereço só, para salvar no celular: as PTs esperando que a pessoa da sessão pode decidir
    (`decisao_pt.assinaveis`, a mesma conta das "outras" do card), cada uma abrindo o card de assinar dela. A APR não tem
    aprovação: o técnico a assina no App, e ela aparece dentro da PT."""
    leitura = visao.pts()
    u = session.get("usuario") or {}
    email, nome, admin = u.get("email") or "", u.get("nome") or "", bool(session.get("admin"))
    lista, erro, achada, cos_fora = [], "", True, False
    if not leitura.erro:
        try:
            lista = decisao_pt.assinaveis(leitura.dados.get("aguardando") or [], email, nome, admin)
            achada = admin or bool(visao.pessoa_do_login(email, nome)) or decisao_pt._do_setor_cos(email)
            # o COS fora do plantão vê a lista vazia: o card diz por quê, em vez de parecer que não há PT
            cos_fora = not lista and not decisao_pt.cos_no_plantao() and decisao_pt._do_setor_cos(email)
        except Exception as e:      # noqa: BLE001 — sem o cadastro, a tela diz e não chuta a lista
            erro = f"Não consegui montar a sua lista agora ({type(e).__name__})"
    return render_template("campo/pt_assinar_lista.html", **_comum(
        "pt", leitura, lista=lista, erro=erro, achada=achada, cos_fora=cos_fora, plantao=decisao_pt.PLANTAO_COS,
        idade_min=_idade_min, gravada=session.pop("pt_gravada", ""), aviso=_aviso_pt()))


# para onde o card de assinar volta (30/11/2026, um supervisor: "não tem como depois que eu assinar uma PT ele voltar
# justamente pra tela que estava? toda PT que eu assino ele volta pro Início, aí preciso voltar lá, botar o filtro de novo
# pra ver as que estão pra mim e assinar"). A lista de onde se veio vai no `de` do link; estas duas mostram o "salvo" no
# alto e recebem a volta direta depois de assinar; de outra tela (o sino, a Central), o card fica com o salvo e as outras
# PTs, e o Voltar leva à tela de antes
VOLTA_DIRETA = ("/t/hseq/apr-pt", "/t/campo/pt/assinar")


def _de_seguro(v) -> str:
    """O `de` do card: um caminho deste Nexus (sem o prefixo), nunca um endereço de fora."""
    from ...prefixo import sem_raiz
    d = sem_raiz(str(v or "").strip())
    if not d.startswith("/") or d.startswith("//") or any(c in d for c in ("\\", "\r", "\n")):
        return ""
    return d[:600]


@bp.route("/pt/<numero>/assinar")
def pt_assinar(numero):
    """O card de assinar a PT (Levi, 30/10/2026, pelo chat do App de Campo: "a parte de abrir PT e assinar no e-mail
    automático deve encaminhar para o Nexus para eles assinarem por lá ... um layout próprio como se fosse um card no
    meio da tela dando um blur no fundo e o supervisor pode assinar, ao assinar ele vê também se tem mais alguma aberta
    para alguma usina dele"). É o endereço do botão do e-mail do App (v315), com `?ativo=<Código do ativo>` sempre
    presente (vazio = a linha sem ativo): a mesma linha e a mesma decisão da tela da PT (`pt_aprovar`), assinada com o
    login do Fracttal do OS Creator. O formulário volta ao card (`volta`), e o login do Fracttal também (`card=1`).
    Quem pode assinar é conferido com a pessoa da sessão do Nexus (a mesma conta, no e-mail ou no nome), e o `decidir`
    confere de novo com a do Fracttal. Sem o formulário (assinada, decidida antes ou sem permissão), o card mostra as
    outras PTs esperando nas usinas da pessoa (`decisao_pt.assinaveis`): o link do e-mail nunca acaba sem caminho."""
    ativo = request.args.get("ativo")
    leitura = visao.pts()
    linhas = visao.pt_linhas(numero) if not leitura.erro else []
    if not linhas and not leitura.erro and time.time() - _RELIDA_PT["em"] > 60:
        # a PT que acabou de nascer: o App publica o livro antes do e-mail (v315), mas a cópia do Nexus é de 5 min
        _RELIDA_PT["em"] = time.time()
        visao.esquecer_pt()
        leitura = visao.pts()
        linhas = visao.pt_linhas(numero) if not leitura.erro else []
    p = visao.pt(numero, ativo) if linhas and ativo is not None else None
    if p is None and len(linhas) == 1:
        p = linhas[0]                       # uma linha só: não há o que escolher
    nexus, erro_nexus, recusa_app = None, "", ""
    if p:
        try:
            nexus = decisao_pt.da_pt(p["numero"], p.get("codigo") or "")
        except Exception as e:      # noqa: BLE001 — sem o livro de decisões, o card abre e diz
            erro_nexus = f"Não consegui ler as decisões do Nexus ({type(e).__name__})"
        if nexus and decisao_pt.recusada_pelo_app(p, [nexus]):
            recusa_app, nexus = p.get("nexus_recusa") or "o App não aplicou a decisão", None
    u = session.get("usuario") or {}
    email, nome, admin = u.get("email") or "", u.get("nome") or "", bool(session.get("admin"))
    pode, porque, achada = False, "", True
    if p and p["situacao"] == "aguardando" and not nexus and not erro_nexus:
        try:
            pode, porque = decisao_pt.pode_decidir(p, email, nome, admin)
            # sem poder, o Nexus achou a pessoa no cadastro? Medido em 30/10/2026: 6 dos 7 Responsáveis UFV não têm
            # e-mail na ficha e são achados pelo nome (o do e-mail, fulano.souza@, ou o da conta); quem não é achado lê
            # o que fazer, não só a lista de quem pode
            achada = pode or admin or porque == decisao_pt.QUEM_PEDIU or bool(visao.pessoa_do_login(email, nome))
        except Exception:       # noqa: BLE001 — sem o cadastro, o formulário abre e o `decidir` confere
            pode = True
    gravada = bool(p) and session.pop("pt_gravada", "") == p["numero"]
    outras = None
    if p and not pode:
        try:
            outras = decisao_pt.assinaveis(leitura.dados.get("aguardando") or [], email, nome, admin,
                                           menos=(p["numero"], p.get("codigo") or ""))
        except Exception:       # noqa: BLE001 — sem o cadastro, o card só não lista as outras
            outras = None
    por_nexus = ""
    if nexus:
        por_nexus = visao._nome(visao._quem(), nexus.get("decidida_por_hmac"))
    de = _de_seguro(request.args.get("de"))
    volta = f"/t/campo/pt/{quote(str(numero), safe='')}/assinar?ativo={quote(str(p.get('codigo') or ''), safe='')}" \
        if p else ""
    if volta and de:
        # da lista que mostra o salvo, a volta é direta; das outras telas, o card guarda o `de` para o Voltar
        volta = de if de.split("?")[0] in VOLTA_DIRETA else volta + "&de=" + quote(de, safe="")
    return render_template("campo/pt_assinar.html", **_comum(
        "pt", leitura, p=p, linhas=linhas, escolher=bool(linhas) and p is None, ativo=ativo, numero=numero,
        nexus=nexus, por_nexus=por_nexus, erro_nexus=erro_nexus, recusa_app=recusa_app, situacoes=SITUACAO_PT,
        pode=pode, porque=porque, achada=achada, outras=outras, volta=volta, gravada=gravada, de=de,
        aviso=_aviso_pt(),
        entrar=_login_da_pt(p["numero"], p.get("codigo") or "", card=True) if p else "",
        idade_min=_idade_min, decisoes=decisao_pt.DECISOES, quando=visao._dt))


# ── Rondas e Zeladoria (visão nossa) ─────────────────────────────────────────────────────────────────────────────
# Levi, 08/10/2026: a aba Cobertura saiu ("já não faz sentido tendo o histórico da usina") e entrou a "Sem ronda"; o
# Painel é a "visão a mais, dashboards que mostre de fato" quem está melhor. Os botões de filtro da Sujidade saíram:
# "se a pessoa quiser ordenar ela clica na coluna que ordena e já era!" (o clique no cabeçalho, `_ordenar.html`).
# Rondas enxuta (Levi, 03/11/2026: "tem filtro em cima e filtro na tabela, tá uma bagunça"; "Menos é mais!"): saíram
# o Painel, a Sujidade e vegetação e o Quem ronda, e a Sem ronda virou filtro dos Registros ("Sem ronda some e vira um
# filtro de registros"). O endereço antigo de cada aba cai nos Registros (o da Sem ronda, no filtro)
# O Mural (Levi, 28/12/2026: "tenha esse mural de rondas para acompanhamento"): as usinas sem ronda há 7 dias ou mais, por
# supervisor de campo ou de contrato (nexus/campo/mural_rondas.py)
ABAS_RONDAS = (("mural", "Mural"), ("registros", "Rondas"), ("trackers", "Trackers"))       # a 1ª é a que abre (28/12/2026)
# o que os Registros mostram além das rondas feitas: as usinas sem ronda no período (o padrão do filtro), há 7 dias ou
# mais, ou nunca em todo o registro (a tabela da antiga aba Sem ronda)
FILTROS_SEM_RONDA = ("sem", "atrasadas", "nunca")
# o que a busca olha, na tela (campo-rondas.js) e na planilha
CAMPOS_DA_BUSCA = ("usina", "tecnico", "equipe", "os", "cliente", "cidade")
# o período é fixo, 30 dias: o filtro de dias saiu (Levi, 03/11/2026). As linhas vêm todas, e a página mostra as que
# cabem na tela (static/paginas-lista.js): o "de 300 em 300" saiu em 23/12/2026 (Levi: "Você tem que dar um scroll
# gigante para ir para a próxima página")
DIAS_RONDAS = 30
# o dia da ronda: hoje, ontem ou a última semana, dentro dos 30 dias (o esboço que ele aprovou, 23/12/2026)
DIAS_DA_RONDA = (("hoje", "Hoje"), ("ontem", "Ontem"), ("7", "Últimos 7 dias"))


def _duracao(m) -> str:
    """27 min, 1h04: como o painel de rondas mostrava (Levi, 05/10)."""
    if m is None:
        return "—"
    return f"{m // 60}h{m % 60:02d}" if m >= 60 else f"{m} min"


def _iniciais(nome) -> str:
    partes = [p for p in str(nome or "").split() if p]
    return (partes[0][0] + (partes[-1][0] if len(partes) > 1 else "")).upper() if partes else "?"


def _ordem_do_nome(nome) -> str:
    """Ordem alfabética sem acento e sem caixa ("Águas" junto de "Aguas", não no fim da lista)."""
    import unicodedata
    return unicodedata.normalize("NFKD", str(nome or "")).encode("ascii", "ignore").decode().lower()


PAPEIS_DO_FILTRO = ("regiao_campo", "gestor", "responsavel")


def _papeis_das_rondas(aba) -> tuple[str, dict, dict, list[str]]:
    """(o agrupamento do Mural, os filtros de papel das Rondas e dos Trackers, os do Mural, os do endereço que só repetem o
    login). Nas Rondas, os do login valem juntos, como sempre. No Mural, quem é responsável de umas usinas e gestor de
    contrato de outras abriria vazio com os dois: vale só o do agrupamento de agora. Quem tem um papel só segue nas usinas
    dele nos dois agrupamentos (o supervisor de contrato vê, por campo, quem ele cobra), e quem é só gestor abre por
    contrato. A região do login do Supervisor de Campo não corta o Mural.
    O endereço vence, menos quando só repete o que a aba já faria sozinha: o formulário manda todas as listas, com o nome
    que o login marcou, e na troca de aba ou de agrupamento esse nome virava escolha (28/12/2026: o Mural abria vazio, ou
    com as usinas de outro gestor). As que só repetem saem dos links da barra (`repetidos`)."""
    papel, por = papel_da_sessao(), request.args.get("por")
    gestor = papel.get("gestor", "") if papel.get("papel") == "gestor" else ""
    regiao = (papel.get("regioes") or [""])[0] if papel.get("papel") == "supervisor_campo" else ""
    responsavel = _responsavel_logado_pelo_cadastro()
    if por not in mural_rondas.PAPEIS:
        por = "contrato" if gestor and not responsavel else "campo"
    dois = bool(gestor and responsavel)
    nas_rondas = dict(zip(PAPEIS_DO_FILTRO, (regiao, gestor, responsavel)))
    no_mural = {"regiao_campo": "", "gestor": "" if dois and por == "campo" else gestor,
                "responsavel": "" if dois and por == "contrato" else responsavel}
    aqui, escolhidos, repetidos = no_mural if aba == "mural" else nas_rondas, {}, []
    for nome in PAPEIS_DO_FILTRO:
        if (v := request.args.get(nome)) is not None:
            v = "" if v == TODOS else v
            if v == aqui[nome]:
                repetidos.append(nome)
            else:
                escolhidos[nome] = v
    return por, {**nas_rondas, **escolhidos}, {**no_mural, **escolhidos}, repetidos


# os filtros que são só da ronda FEITA: quem os traz no endereço, sem a aba, quer as Rondas
SO_DA_RONDA = ("cob", "dia", "dur", "nota", "pend", "ind")
PARAMETROS_DO_MURAL = {"aba", "por", "ver", "faixa", "usina", "cliente", "equipe", "regiao", "q", "sujidade", "vegetacao",
                       *PAPEIS_DO_FILTRO}


def _aba_das_rondas(args) -> str:
    """A aba do endereço. Sem nada, o Mural (Levi, 28/12/2026: "O padrão seria abrir no mural"). O endereço guardado de
    antes, com filtro de ronda feita ou com aba que já saiu da tela, segue abrindo as Rondas."""
    pedida = args.get("aba") or ""
    if pedida in ("mural", "trackers"):
        return pedida
    return "registros" if pedida or any(args.get(p) for p in SO_DA_RONDA) else "mural"


def _volta_ao_mural() -> dict:
    """O agrupamento, a faixa e os filtros do Mural de onde a pessoa veio, para o voltar da página da usina (vazio se ela
    não veio dele). Só pelo caminho das Rondas e só os parâmetros daqui: o resto do Referer não entra."""
    from urllib.parse import parse_qsl, urlsplit
    ref = urlsplit(request.referrer or "")
    todos = dict(parse_qsl(ref.query))
    if ref.path != url_for("torre_campo.rondas") or _aba_das_rondas(todos) != "mural":
        return {}
    return {"aba": "mural", **{k: v for k, v in todos.items() if k in PARAMETROS_DO_MURAL}}


def _nivel_do_filtro(nome) -> int:
    v = request.args.get(nome, "")
    return int(v) if v in {str(n) for n in mural_rondas.NIVEIS} else 0


def _limpeza_das_usinas() -> tuple[dict, bool]:
    """({usina_id: a última leitura de sujidade e vegetação}, se a leitura falhou): a mesma conta da Visão do responsável."""
    try:
        return campo_resp.limpeza()[0], False
    except Exception:      # noqa: BLE001 — sem ela o Mural vale: o índice conta só o atraso, e a tela diz isso
        current_app.logger.warning("mural de rondas: sem a leitura de sujidade e vegetação", exc_info=True)
        return {}, True


def _ordem_sem_ronda(c):
    """A mais esquecida primeiro: há mais dias sem ronda (nunca = 999); no empate, a última OS mais antiga (ou nenhuma)."""
    return (-c["dias"], (c.get("ultima_os") or {}).get("data") or "", c["usina"])


def luvas_por_ronda() -> dict:
    """{(usina_id, início da ronda): há luvas isolantes?}, para as Rondas do cliente; sem a leitura, vazio (a coluna diz
    "—", e nunca "Não")."""
    from ...hseq import epi as EPI
    try:
        return (EPI.luvas().dados or {}).get("por_ronda") or {}
    except Exception:      # noqa: BLE001 — sem as luvas, as rondas valem
        return {}


def rondas_do_cliente() -> tuple[dict, bool]:
    """(as rondas das usinas do cliente da sessão no mês do topo, se a leitura falhou): a conta da versão do cliente
    (08/11/2026; sem técnico nem filtro interno), que o Início do cliente usa para o número do cartão."""
    from ...auth import setor_telas
    from ...campo import versao_cliente as VCL
    leitura = visao.rondas()
    return VCL.rondas(leitura.dados or {}, setor_telas.usinas_do_cliente() or set(), setor_telas.mes_do_cliente(),
                      respostas=ronda_checklist.respostas(), hoje=visao._agora().date(),
                      luvas=luvas_por_ronda()), bool(leitura.erro)


def _mural_do_cliente():
    """As Rondas do cliente (29/12/2026): o Dashboard do Mural, com a leitura de sujidade e vegetação que o da Grid usa e os
    filtros no mesmo endereço (`faixa`, `sujidade` e `vegetacao`), o único que o portão do cliente abre."""
    from ...auth import setor_telas
    from ...campo import versao_cliente as VCL
    leitura, (r, _erro), (leituras, sem_limpeza) = visao.rondas(), rondas_do_cliente(), _limpeza_das_usinas()
    m = VCL.mural(r, (leitura.dados or {}).get("cobertura") or [], leituras, faixa=request.args.get("faixa", ""),
                  sujidade=_nivel_do_filtro("sujidade"), vegetacao=_nivel_do_filtro("vegetacao"))
    return render_template("campo/rondas_cliente.html", torre=TORRE, tela=TORRE.tela("rondas"), leitura=leitura, url=_url,
                           r=r, mural=m, sem_limpeza=sem_limpeza,
                           mes_nome=setor_telas.nome_do_mes(setor_telas.mes_do_cliente()))


@bp.route("/rondas")
def rondas():
    """Cobertura, duração e qualidade da ronda dos últimos 30 dias, no padrão de tela de 23/12/2026 (Levi: "O padrão de
    KPI é o mesmo que está em chamados e garantias. O padrão de filtros é o mesmo que está no OS Creator histórico de
    OS"): cinco números numa faixa baixa, que filtram a lista e desde 28/12/2026 abrem no botão KPIs; as abas Mural (a que
    abre), Rondas e Trackers; uma busca e o botão Filtros; e a lista em páginas do tamanho da tela. A troca é no
    lugar (static/campo-rondas.js), com a conta sempre daqui.
    `csv=1` baixa a lista de agora, com os mesmos filtros e a busca."""
    dias = DIAS_RONDAS
    from ...auth import setor_telas
    if setor_telas.visao_de_cliente():
        return _mural_do_cliente()
    leitura = visao.rondas()
    d = leitura.dados
    regiao = request.args.get("regiao", "")
    # cliente pelo cadastro (Levi, 05/10: "filtro por cliente e a cobertura das rondas das UFVs do cliente. Essas usinas
    # tem que bater com as mesmas do registro mestre"): filtra as rondas E a base da cobertura
    cliente, equipe = request.args.get("cliente", ""), request.args.get("equipe", "")
    # usina, Responsável O&M e equipe (Levi, 13/10/2026: "deve dar para filtrar cliente, usina, responsável e
    # equipe!"). O responsável é o da ficha da usina (`usinas.responsavel_om_id`), o mesmo da Central; a usina vai pelo
    # id do cadastro (o nome do livro do App não é chave)
    usina = request.args.get("usina", "")
    pedida, aba = request.args.get("aba") or "", _aba_das_rondas(request.args)
    cob = request.args.get("cob", "") if request.args.get("cob") in FILTROS_SEM_RONDA else ""
    if pedida in ("sem", "cobertura") and not cob:
        cob = "sem"                         # o endereço da antiga aba Sem ronda (e da Cobertura de antes dela)
    dur, q = request.args.get("dur", ""), request.args.get("q", "").strip().lower()
    pend = request.args.get("pend", "") if request.args.get("pend") in visao.FEITA else ""
    # os números filtram a tabela (Levi, 05/10: "quero que esses botões sejam clicáveis e filtre a tabela"); o `ind` dos
    # endereços de antes de 23/12/2026 vira o filtro que ele era
    ind = request.args.get("ind", "")
    dia = request.args.get("dia", "") if request.args.get("dia") in dict(DIAS_DA_RONDA) else ("hoje" if ind == "hoje" else "")
    nota = "baixa" if request.args.get("nota") == "baixa" or ind == "qualidade" else ""
    dur = dur if dur in ("curta", "longa") else ""

    por, papeis_das_rondas, papeis_do_mural, repetidos = _papeis_das_rondas(aba)
    papeis_da_aba = papeis_do_mural if aba == "mural" else papeis_das_rondas

    def filtra(lista, sem_usina=False, papeis=papeis_das_rondas, sem_cliente=False):
        return [x for x in lista if (not regiao or x.get("regiao_br") == regiao)
                and _do_papel(x, **papeis)
                and (sem_cliente or not cliente or x.get("cliente") == cliente)
                and (not equipe or x.get("equipe") == equipe)
                and (sem_usina or not usina or str(x.get("usina_id") or "") == usina)]
    # a cobertura, o sem ronda e o nunca teve: só as usinas de ronda cobrada (Levi, 11/12/2026: a E1 sai da conta); as
    # listas dos filtros e a busca seguem com todas as mobilizadas (`mobilizadas`), e as rondas feitas, todas
    cobertura = filtra(d.get("cobertura") or [])
    mobilizadas = d.get("mobilizadas") or []
    painel = visao.painel_rondas(filtra(d.get("todas") or []), cobertura, dias, d.get("hoje") or visao._agora().date().isoformat())
    k = painel["kpi"]
    # o filtro da própria pessoa da coluna não é recorte: é a coluna
    do_outro = ("supervisor de contrato", papeis_do_mural["gestor"]) if por == "campo" else (
        "supervisor de campo", papeis_do_mural["responsavel"])
    nome_da_usina = next((c["usina"] for c in d.get("cobertura") or [] if str(c["usina_id"]) == usina), usina)
    recorte = [f"{rot} {v}" for rot, v in (("usina", nome_da_usina), ("cliente", cliente), ("equipe", equipe), do_outro,
                                           ("região", regiao), ("região de campo", papeis_do_mural["regiao_campo"])) if v]
    # montado em toda aba (são ~130 linhas já na memória): o seletor diz o total do mural também de fora dele. Os níveis de
    # sujidade e vegetação são filtro só do Mural, e só ele paga a conta da leitura
    no_mural, leituras, sem_limpeza, suj, veg = aba == "mural", {}, False, 0, 0
    if no_mural:
        (leituras, sem_limpeza), suj, veg = _limpeza_das_usinas(), _nivel_do_filtro("sujidade"), _nivel_do_filtro("vegetacao")
        recorte += [f"{rot} nível {n}" for rot, n in (("sujidade", suj), ("vegetação", veg)) if n]
    mural = mural_rondas.montar(filtra(d.get("cobertura") or [], papeis=papeis_do_mural, sem_cliente=True), por,
                                request.args.get("faixa", ""), request.args.get("ver", ""), date.fromisoformat(painel["hoje"]),
                                recorte, cliente=cliente, leituras=leituras, sujidade=suj, vegetacao=veg)
    lim, dia_de_hoje = k["dur_min"], date.fromisoformat(painel["hoje"])
    desde = {"hoje": (0, 0), "ontem": (1, 1), "7": (0, 6)}.get(dia)
    palavras = visao._norm_nome(q).split()

    def achou(x, *campos):
        """A busca, como a da tela: cada palavra em qualquer um dos campos, sem acento e sem caixa."""
        texto = visao._norm_nome(" ".join(str(x.get(c) or "") for c in campos))
        return all(p in texto for p in palavras)

    def da_lista(r):
        return ((dur != "curta" or (r["dur_min"] is not None and r["dur_min"] < lim))
                and (dur != "longa" or (r["dur_min"] or 0) > 120)
                and (not pend or r["pendencia"] == pend)
                and (not desde or desde[0] <= (dia_de_hoje - date.fromisoformat(r["data"])).days <= desde[1])
                and (not nota or (r["nota"] is not None and r["nota"] < k["limite"])))
    registros = [r for r in painel["periodo"] if da_lista(r)]
    trackers = [r for r in painel["trackers"] if da_lista(r)]
    # as usinas sem ronda (Levi, 08/10: "uma tabela chamada 'Sem ronda' que mostrará usina, equipe, técnicos, supervisor
    # e última OS feita na usina"): sem ronda no período, há 7 dias ou mais, ou nunca
    na_aba_sem = {"atrasadas": lambda c: c["dias"] >= visao.DIAS_SEM_RONDA_ALERTA,
                  "nunca": lambda c: c.get("nunca", c["dias"] >= 999)}.get(cob, lambda c: c["dias"] >= dias)
    sem_ronda = sorted((c for c in cobertura if na_aba_sem(c)), key=_ordem_sem_ronda) if cob else []
    if request.args.get("csv") == "1":
        import csv
        import io
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";")
        if aba == "mural":
            # a lista que está na tela: no Dashboard, todas as cobradas pelo índice; no Kanban, as pendentes
            do_painel = mural["ver"] == "painel"
            w.writerow(["Usina", "Cliente", "Cidade", "Estado", "Equipe", "Técnico", "Supervisor de campo",
                        "Supervisor de contrato", "Dias sem ronda", "Última ronda", "Última OS", "Data da última OS",
                        "Sujidade", "Vegetação", "Data da leitura", "Índice"])
            for x in (x for x in mural["prioridade" if do_painel else "lista"] if achou(x, *mural_rondas.CAMPOS_DA_BUSCA)):
                o = x["ultima_os"] or {}
                w.writerow([x["usina"], x["cliente"], x["cidade"], x["uf"], x["equipe"],
                            x["tecnico"] + (" (da equipe)" if x["tecnico_da_equipe"] else ""), x["campo"], x["contrato"],
                            "" if x["dias"] >= 999 else x["dias"],
                            x["ultima"] or ("nunca" if x["faixa"] == "nunca" else "sem data"), o.get("os") or "",
                            o.get("data") or "", x["sujidade"] or "", x["vegetacao"] or "", x["leitura"] or "", x["indice"]])
            arquivo = "onde-atacar-primeiro" if do_painel else "mural-de-rondas"
            return Response("\ufeff" + buf.getvalue(), mimetype="text/csv",
                            headers={"Content-Disposition": f'attachment; filename="{arquivo}.csv"'})
        # a planilha é a lista que está na tela: com as usinas sem ronda à vista, são elas (23/12/2026)
        if cob and aba == "registros":
            w.writerow(["Usina", "Cidade", "Estado", "Equipe", "Técnicos", "Região de campo", "Supervisor de campo",
                        "Gestor de contrato", "Última OS", "Data da última OS", "Última ronda", "Dias sem ronda"])
            for c in (c for c in sem_ronda if achou(c, *CAMPOS_DA_BUSCA)):
                o = c.get("ultima_os") or {}
                w.writerow([c["usina"], c.get("cidade") or "", c.get("uf") or "", c.get("equipe") or "",
                            ", ".join(c.get("tecnicos") or []), c.get("regiao_campo") or "", c.get("supervisor_campo") or "",
                            c.get("gestor") or "", o.get("os") or "", o.get("data") or "", c.get("ultima") or "nunca",
                            "" if c["dias"] >= 999 else c["dias"]])
            return Response("\ufeff" + buf.getvalue(), mimetype="text/csv",
                            headers={"Content-Disposition": f'attachment; filename="usinas-sem-ronda-{cob}.csv"'})
        w.writerow(["Data", "Técnico", "Usina", "Equipe", "Estado", "Região", "Tipo", "Início", "Fim", "Duração (min)",
                    "Qualidade (%)", "Veredito", "Trackers apontados", "Trackers respondidos", "OS", "Pendências",
                    "Região de campo", "Supervisor de campo", "Gestor de contrato"])
        # (a coluna Pendências do CSV leva tudo o que o App anotou, inclusive a ronda longa pendente; as colunas da
        # estrutura de O&M de 10/2026 entraram no fim, para não mudar a posição das de antes)
        for r in (r for r in (trackers if aba == "trackers" else registros) if achou(r, *CAMPOS_DA_BUSCA)):
            w.writerow([r["data"], r["tecnico"], r["usina"], r["equipe"], r["uf"], r["regiao_br"], r["tipo"], r["ini_hm"],
                        r["fim_hm"], r["dur_min"] if r["dur_min"] is not None else "", r["nota"] if r["nota"] is not None else "",
                        r["veredito"][1], r["trk_apontados"], r["trk_respondidos"], r["os"] or "", r["falhas"],
                        r.get("regiao_campo") or "", r.get("supervisor_campo") or "", r.get("gestor") or ""])
        return Response("﻿" + buf.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="rondas-{dias}d.csv"'})
    clientes = sorted({c.get("cliente") for c in mobilizadas if c.get("cliente")})
    # as usinas do filtro: as mobilizadas (e as que tiveram ronda) que passam pelos OUTROS filtros — escolher o cliente
    # ou o responsável encurta a lista de usinas; a escolhida fica sempre
    nomes_usina = {}
    for x in filtra(mobilizadas, True, papeis_da_aba) + filtra(d.get("todas") or [], True, papeis_da_aba):
        if x.get("usina_id") and x.get("usina"):
            nomes_usina.setdefault(str(x["usina_id"]), x["usina"])
    if usina and usina not in nomes_usina:
        uid_ = next((x for x in mobilizadas + (d.get("todas") or []) if str(x.get("usina_id") or "") == usina), None)
        nomes_usina[usina] = (uid_ or {}).get("usina") or f"usina {usina}"
    opcoes_usina = sorted(nomes_usina.items(), key=lambda kv: _ordem_do_nome(kv[1]))
    equipes = sorted({x.get("equipe") for x in mobilizadas + (d.get("todas") or []) if x.get("equipe")}
                     | ({equipe} if equipe else set()), key=_ordem_do_nome)
    # as listas do botão Filtros mostram escolhido o que vale na aba de agora
    regiao_campo, gestor, responsavel = (papeis_da_aba[n] for n in PAPEIS_DO_FILTRO)
    papeis = _papeis(d, mobilizadas, regiao_campo, gestor)
    # a busca que não acha ronda oferece a página da usina de nome parecido (Levi, 03/11/2026: "a pessoa pesquisa o nome
    # da UFV [...] já leva para a página só da usina"): todas as usinas da tela, sem os filtros
    busca = {}
    for x in mobilizadas + (d.get("todas") or []):
        if x.get("usina_id") and x.get("usina"):
            busca.setdefault(x["usina_id"], x["usina"])
    usinas_busca = [[nome, url_for("torre_campo.rondas_usina", usina_id=uid)]
                    for uid, nome in sorted(busca.items(), key=lambda u: _ordem_do_nome(u[1]))]
    return render_template("campo/rondas.html", **_comum(
        "rondas", leitura, dias=dias, regiao=regiao, aba=aba, abas=ABAS_RONDAS, dur=dur, dia=dia, dias_da_ronda=DIAS_DA_RONDA,
        nota=nota, pend=pend, pendencias=[(c, rot) for c, (rot, _cor) in visao.FEITA.items() if c != "ok"], cob=cob,
        q=request.args.get("q", ""), k=k, registros=registros, sem_ronda=sem_ronda, trackers=trackers,
        n_aba={"registros": len(painel["periodo"]), "trackers": len(painel["trackers"]), "mural": mural["total"]},
        mural=mural if no_mural else None, sem_limpeza=sem_limpeza,
        niveis=[(str(n), f"Nível {n}") for n in mural_rondas.NIVEIS], sem_o_login=dict.fromkeys(repetidos),
        longas=sum(1 for r in painel["periodo"] if (r["dur_min"] or 0) > 120),
        registro_desde=d.get("registro_desde") or "", campos_da_busca=CAMPOS_DA_BUSCA, pares=lambda vs: [(v, v) for v in vs],
        regioes=visao.REGIOES, **papeis, duracao=_duracao,
        equipe=equipe, cliente=cliente, clientes=clientes, responsavel=responsavel,
        opcoes_responsavel=_opcoes_responsavel(mobilizadas, responsavel), usina=usina,
        opcoes_usina=opcoes_usina, equipes=equipes,
        usinas_busca=usinas_busca, explicacao_avulsa=ronda_avulsa.EXPLICACAO, clientes_sem_ronda=visao.CLIENTES_SEM_COBRANCA_RONDA,
        cliente_sem_ronda=bool(cliente) and not visao.cobra_ronda(cliente)))


@bp.route("/rondas/buscar-usina")
def rondas_buscar_usina():
    """O "Buscar por usina" sem o script (o script já leva à usina escolhida na lista): o nome igual, sem acento nem
    caixa, ou o único que contém o que se digitou, leva à página da usina; senão volta às Rondas com a busca na tabela."""
    texto = request.args.get("nome", "").strip()
    alvo = visao._norm_nome(texto)
    d = visao.rondas().dados or {}
    nomes = {}
    for x in (d.get("mobilizadas") or []) + (d.get("todas") or []):
        if x.get("usina_id") and x.get("usina"):
            nomes.setdefault(x["usina_id"], x["usina"])
    iguais = [u for u, n in nomes.items() if visao._norm_nome(n) == alvo]
    contem = [u for u, n in nomes.items() if alvo and alvo in visao._norm_nome(n)]
    achada = iguais[0] if iguais else (contem[0] if len(contem) == 1 else None)
    if achada:
        return redirect(na_raiz(f"/t/campo/rondas/usina/{achada}"))
    return redirect(na_raiz("/t/campo/rondas?") + urlencode({"aba": "registros", **({"q": texto} if texto else {})}))


@bp.route("/rondas/usina/<int:usina_id>")
def rondas_usina(usina_id):
    """O histórico de rondas de uma usina, com data, sujidade e vegetação (Levi, 05/10: "quando clicarmos no nome da
    usina já aparece o histórico de rondas ... essas informações são importantes!"). A evolução vem por mês, aberta no
    mês de agora (03/11/2026); a tabela, os 90 dias."""
    leitura = visao.rondas()
    d = leitura.dados or {}
    ronda_checklist.pedir_releitura()
    campo_aprovacao._pedir_releitura()
    hist = visao.historico_usina(d.get("todas") or [], ronda_checklist.respostas(), usina_id, d.get("validacoes") or [])
    usina = next((c for c in d.get("mobilizadas") or [] if c["usina_id"] == usina_id), None) or (hist[0] if hist else None)
    # a validação por foto (08/10/2026) é leitura, não ronda: fora da contagem de rondas; a ronda que ela revisou fica
    # fora da evolução (no dia dela, vale o valor validado)
    rondas_hist = [r for r in hist if not r.get("validada")]
    lidas = [r for r in hist if (r["sujidade"] is not None or r["vegetacao"] is not None) and not r.get("revisada")]
    # a evolução dos últimos 30 dias (Levi, 03/11/2026, depois de ver o filtro de mês: "Quando clica na usina deixa os
    # últimas 30 dias, melhor que por mês"); a tabela segue com os 90 dias
    desde = (visao._agora().date() - timedelta(days=DIAS_RONDAS)).isoformat()
    return render_template("campo/rondas_usina.html", **_comum(
        "rondas", leitura, usina=usina, usina_id=usina_id, volta_ao_mural=_volta_ao_mural(),
        hist=hist, rondas_hist=rondas_hist, lidas=lidas,
        lidas_periodo=[r for r in lidas if (r.get("data") or "") >= desde], dias=DIAS_RONDAS,
        duracao=_duracao, iniciais=_iniciais, suj_estado=ronda_checklist.estado(),
        explicacao_avulsa=ronda_avulsa.EXPLICACAO, explicacao_validada=visao.VALIDADA_EXPLICACAO))


@bp.route("/rondas/usina/<int:usina_id>/ronda")
def rondas_detalhe(usina_id):
    """Tudo da ronda, para a barra lateral (Levi, 03/11/2026: "Tira esse botão 'Fotos' ao clicar na linha já abre uma
    barra lateral mostrando tudo da ronda ... Ficará do lado direito! Não irá mais abrir abaixo da linha"): o pedaço com
    quem fez, quando, a nota, o veredito, a OS, o checklist (sujidade, vegetação, vala, sombreamento, sensores), as
    pendências e o lugar das fotos (a barra as busca depois, pela rota das fotos da OS). A ronda vem pela OS e, sem OS,
    pelo dia e pela hora do início, no histórico da usina (o mesmo do `rondas_usina`)."""
    d = visao.rondas().dados or {}
    hist = visao.historico_usina(d.get("todas") or [], ronda_checklist.respostas(), usina_id, d.get("validacoes") or [])
    os_, dia, ini = request.args.get("os", ""), request.args.get("data", ""), request.args.get("ini", "")
    r = next((x for x in hist if not x.get("validada") and x["data"] == dia
              and (str(x.get("os") or "") == os_ if os_ else (x.get("ini_hm") or "") == ini)), None)
    usina = next((c for c in d.get("mobilizadas") or [] if c["usina_id"] == usina_id), None) or r
    return render_template("campo/_ronda_detalhe.html", r=r, usina=usina, usina_id=usina_id, duracao=_duracao,
                           iniciais=_iniciais, dia_curto=_dia_curto, explicacao_avulsa=ronda_avulsa.EXPLICACAO)


@bp.route("/rondas/avulsa", methods=["GET", "POST"])
def ronda_avulsa_lancar():
    """Lançar uma ronda avulsa (Levi, 07/10/2026: "a pessoa loga pelo fractal dela ... não terá imagens, só informações
    da tabela, salva nome da pessoa, data e hora e diz que foi avulso"). Recusa volta com o motivo e o que foi digitado
    (400); o lançamento gravado e conferido no banco volta para esta página com o aviso (303)."""
    usuario = session.get("usuario")
    erro = None
    if request.method == "POST":
        from ..moldura import _de_outro_site     # o cookie Lax não barra outro subdomínio da empresa (auditoria 08/11/2026)
        if _de_outro_site():
            abort(403)
        try:
            nova = ronda_avulsa.lancar(request.form, usuario)
            session["avulsa_aviso"] = f"Ronda avulsa lançada: {_dia_curto(nova['data'])}, das {nova['inicio'][11:16]} às {nova['fim'][11:16]}."
            return redirect(na_raiz("/t/campo/rondas/avulsa"), code=303)
        except ronda_avulsa.Recusada as e:
            erro = str(e)
        except Exception as e:      # noqa: BLE001 — banco fora: a tela diz, nada some calado
            erro = f"Não consegui gravar no banco ({type(e).__name__}). Tente de novo em instantes."
    leitura = visao.rondas()
    from ...cadastro.ligacao_campo import codigo_da_pessoa
    from flask import current_app
    meu = codigo_da_pessoa(current_app.config.get("NEXUS_PESSOA_HMAC"), (usuario or {}).get("email") or "") if usuario else ""
    minhas = [r for r in (leitura.dados or {}).get("todas") or [] if r.get("avulsa") and meu and r.get("avulsa_hmac") == meu]
    html = render_template("campo/ronda_avulsa.html", **_comum(
        "rondas", leitura, usuario=usuario, erro=erro, aviso=session.pop("avulsa_aviso", None),
        form=request.form if erro else ImmutableMultiDict(), usinas=ronda_avulsa.usinas_para_escolher() if usuario else [],
        minhas=minhas, explicacao_avulsa=ronda_avulsa.EXPLICACAO, hoje=visao._agora().date().isoformat(),
        piso=(visao._agora().date() - timedelta(days=ronda_avulsa.DIAS_ATRAS)).isoformat(),
        tipos=ronda_avulsa.TIPOS, valas=ronda_avulsa.VALAS, sensores=ronda_avulsa.SENSORES,
        estados_sensor=ronda_avulsa.ESTADOS_SENSOR, duracao=_duracao, comentario_max=ronda_avulsa.COMENTARIO_MAX))
    return (html, 400) if erro else html


@bp.route("/rondas/avulsa/<rid>/anular", methods=["POST"])
def ronda_avulsa_anular(rid):
    """Anular a própria ronda avulsa: vira outra linha no banco (o banco não apaga)."""
    from ...auth.origem import de_outro_site as _de_outro_site
    if _de_outro_site():
        abort(403)
    try:
        ronda_avulsa.anular(rid, session.get("usuario"))
    except ronda_avulsa.Recusada as e:
        return render_template("campo/ronda_avulsa.html", **_comum(
            "rondas", visao.rondas(), usuario=session.get("usuario"), erro=str(e), aviso=None, form=ImmutableMultiDict(), usinas=[],
            minhas=[], explicacao_avulsa=ronda_avulsa.EXPLICACAO, hoje="", piso="", tipos=(), valas=(), sensores=[],
            duracao=_duracao, comentario_max=ronda_avulsa.COMENTARIO_MAX)), 400
    session["avulsa_aviso"] = "Ronda avulsa anulada: ela sai das telas e a anulação fica registrada no banco."
    return redirect(na_raiz("/t/campo/rondas/avulsa"), code=303)


def _os_de_ronda(os_):
    """404 para a OS que nenhuma ronda conhece: a rota de fotos abria os anexos de QUALQUER OS do Fracttal da empresa, e
    cada número novo gastava um pedido da cota do App (auditoria de 08/11/2026). Vale a OS das rondas lidas ou do
    checklist (as aprovadas, mais antigas que a janela da tela)."""
    chave = str(os_)
    das_rondas = {str(r.get("os")) for r in (visao.rondas().dados or {}).get("todas") or []}
    if chave not in das_rondas and chave not in ronda_checklist.respostas():
        abort(404)


@bp.route("/rondas/os/<int:os_>/fotos")
def ronda_fotos_os(os_):
    """As fotos da OS de ronda, separadas em sujidade, vegetação e as demais (Levi, 06/10: "ao clicar no botão aparecer
    os anexos, separando vegetação e sujidade"). Pedaço de HTML que o botão Fotos do histórico carrega."""
    _os_de_ronda(os_)
    try:
        gs = ronda_fotos.grupos(os_)
        erro = ""
        ronda_fotos.preparar(os_, ronda_checklist.em_segundo_plano)     # nos testes, na hora
    except Exception as e:      # noqa: BLE001 — Fracttal fora ou recusando: o pedaço diz, a página segue
        gs = []
        erro = ("O Fracttal recusou agora por excesso de pedidos; tente de novo em 1 minuto."
                if "429" in str(e) else f"Não consegui ler os anexos da OS no Fracttal ({type(e).__name__}).")
    return render_template("campo/_ronda_fotos.html", os_=os_, grupos=gs, erro=erro,
                           total=sum(len(g["fotos"]) for g in gs))


@bp.route("/rondas/os/<int:os_>/foto/<int:i>")
def ronda_foto(os_, i):
    """Uma foto da OS de ronda: o Nexus baixa do Fracttal e entrega (o link assinado não sai para o navegador)."""
    # a ampliada é a versão de tela (13/10/2026, Levi: "na hora de ver expandido demora muito para carregar"); a
    # original, com ?original=1
    _os_de_ronda(os_)
    fazer = (ronda_fotos.miniatura if request.args.get("mini")
             else ronda_fotos.foto if request.args.get("original") else ronda_fotos.tela)
    try:
        corpo, mime = fazer(os_, i)
    except ronda_fotos.SemFoto as e:
        return Response(str(e), status=404, mimetype="text/plain")
    except Exception as e:      # noqa: BLE001
        return Response(f"Fracttal: {type(e).__name__}", status=502, mimetype="text/plain")
    # com a versão do arquivo no endereço (?v=, o mesmo arquivo do Fracttal), o navegador guarda 7 dias sem perguntar
    guarda = "private, max-age=604800, immutable" if request.args.get("v") else "private, max-age=3600"
    return Response(corpo, mimetype=mime, headers={"Cache-Control": guarda})


def _ronda_do_app(ref, data):
    """A ronda sem OS com as fotos no App (a da Élis, App v424, 15/12/2026), pela referência e pelo dia. 404 para a que
    nenhuma ronda lida conhece: a rota não pode virar um atalho para pedir ao App qualquer referência."""
    r = next((x for x in (visao.rondas().dados or {}).get("todas") or []
              if x.get("fotos_ref") == ref and x.get("fotos_data") == data), None)
    if not r:
        abort(404)
    from flask import current_app
    ronda_fotos.configurar_app(current_app.config)      # a chave pode ter mudado; a conta é de microssegundos
    return ronda_fotos.RondaApp(ref, data, tuple(r["fotos_rotulos"]))


@bp.route("/rondas/app/<ref>/<data>/fotos")
def ronda_fotos_app(ref, data):
    """As fotos da ronda SEM OS, que ficam no App: o mesmo pedaço e a mesma separação (sujidade, vegetação e as demais
    por tipo) da OS. O Nexus baixa do App pela rota assinada e entrega; o link não sai para o navegador."""
    chave = _ronda_do_app(ref, data)
    if not ronda_fotos.app_ligado():
        # sem a NEXUS_PESSOA_HMAC não há como assinar o pedido ao App: a ronda diz onde as fotos estão, sem erro
        return render_template("campo/_ronda_fotos.html", os_=None, app=chave, grupos=[], erro="", total=0,
                               sem_chave=True)
    gs = ronda_fotos.grupos(chave)
    ronda_fotos.preparar(chave, ronda_checklist.em_segundo_plano)       # nos testes, na hora
    return render_template("campo/_ronda_fotos.html", os_=None, app=chave, grupos=gs, erro="",
                           total=sum(len(g["fotos"]) for g in gs))


@bp.route("/rondas/app/<ref>/<data>/foto/<int:i>")
def ronda_foto_app(ref, data, i):
    """Uma foto da ronda sem OS: a miniatura (?mini=1), a de tela ou a original (?original=1), como a da OS."""
    chave = _ronda_do_app(ref, data)
    fazer = (ronda_fotos.miniatura if request.args.get("mini")
             else ronda_fotos.foto if request.args.get("original") else ronda_fotos.tela)
    try:
        corpo, mime = fazer(chave, i)
    except ronda_fotos.SemFoto as e:
        return Response(str(e), status=404, mimetype="text/plain")
    except Exception as e:      # noqa: BLE001 — App fora ou recusando: a grade pede de novo
        return Response(f"App: {type(e).__name__}", status=502, mimetype="text/plain")
    guarda = "private, max-age=604800, immutable" if request.args.get("v") else "private, max-age=3600"
    return Response(corpo, mimetype=mime, headers={"Cache-Control": guarda})


# ── Zeladoria e Triagem de qualidade: saíram do menu em 09/11/2026 ─────────────────────────────────────────────────
# A Zeladoria da torre (26/10/2026, a vegetação e a sujidade das rondas semana a semana) tem a página dela na torre
# Zeladoria: a Criticidade, a vegetação e a sujidade pela última ronda. Quem guardou o endereço (o da tela e o da gaveta de
# uma usina) cai lá. A conta continua em `nexus/campo/zeladoria.py`: é dela a Zeladoria no banco (`zeladoria_banco.py`,
# a aba Zeladoria do 5080). A Triagem de qualidade cai na Aprovação de OS, que traz o mesmo julgamento e mais (a conta
# `nexus/campo/triagem.py` fica, sem tela).
@bp.route("/zeladoria")
@bp.route("/zeladoria/usina/<int:usina_id>")
def zeladoria(usina_id=None):
    return redirect(na_raiz("/t/zeladoria/criticidade"))


@bp.route("/triagem")
def triagem():
    return redirect(na_raiz("/t/campo/aprovacao"))


# ── Ranking de pontos (13/10/2026) ───────────────────────────────────────────────────────────────────────────────
# Levi: "Quero que traga o ranking de pontos dos técnicos para o Nexus. Cria uma seção de Ranking de Pontos no App de
# Campo!". O placar é o do ciclo do App, como ele publica (visao.ranking_pontos); aqui só o mês (o corrente e o anterior)
# e a região que o App escreve. A posição é a do ciclo inteiro, mesmo com a região escolhida: é a que o técnico vê no App.
MESES_PT = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
            "novembro", "dezembro")


def _nome_do_mes(mes: str) -> str:
    try:
        ano, m = mes.split("-")
        return f"{MESES_PT[int(m) - 1]} de {ano}"
    except (ValueError, IndexError):
        return mes


def _hoje_brt() -> date:
    return datetime.now(_BRT).date()


def _dm(dia: str) -> str:
    return f"{dia[8:10]}/{dia[5:7]}"


def _rotulo_do_ciclo(m: dict) -> dict:
    """Como a tela diz o ciclo: {"nome" (a opção da lista), "de" e "em" (dentro da frase)}. Com as datas que o App publica
    desde a v362 (Levi, 19/11/2026: o ciclo do dia 20 ao 19, com o nome do mês em que termina): "Ciclo de novembro
    (20/10 a 19/11)". O livro de antes, sem as datas, segue pelo mês ("outubro de 2026")."""
    if m.get("inicio") and m.get("fim"):
        try:
            nome = f"ciclo de {MESES_PT[int(m['mes'][5:7]) - 1]} ({_dm(m['inicio'])} a {_dm(m['fim'])})"
        except (ValueError, IndexError):
            nome = ""
        if nome:
            return {"nome": nome[:1].upper() + nome[1:], "de": f"do {nome}", "em": f"no {nome}"}
    nome = _nome_do_mes(m["mes"])
    return {"nome": nome, "de": f"de {nome}", "em": f"em {nome}"}


def _ciclo_corrente(meses: list[dict], hoje: date) -> dict | None:
    """O ciclo que vale hoje: o que tem o dia de hoje entre as datas do App (vira no dia 20, não no dia 1); sem as datas,
    ou antes de o App publicar o ciclo novo (o dia 20 até os :25), o mais novo do livro."""
    h = hoje.isoformat()
    return next((m for m in meses if m.get("inicio") and m.get("fim") and m["inicio"] <= h <= m["fim"]),
                meses[0] if meses else None)


def _dias_nos_dois_ciclos(meses: list[dict], atual: dict) -> str:
    """Os dias que contam no ciclo anterior e também neste (Levi, 19/11/2026: na virada para o dia 20, os dias 20 a 31/10
    contam em outubro e em novembro, só nesta virada), pelas datas que o App publica; "" quando não há sobreposição."""
    antes = next((m for m in meses if m["mes"] < atual["mes"]), None)
    if not (antes and atual.get("inicio") and antes.get("fim") and antes.get("inicio") and atual["inicio"] <= antes["fim"]):
        return ""
    return (f"Os dias {_dm(atual['inicio'])} a {_dm(antes['fim'])} contam no ciclo de "
            f"{MESES_PT[int(antes['mes'][5:7]) - 1]} e também no de {MESES_PT[int(atual['mes'][5:7]) - 1]}, por decisão "
            "da virada para o ciclo do dia 20 ao 19.")


def _hora_do_app(iso: str) -> str:
    """A hora de uma tarefa no extrato do App ("2026-10-10T17:00", sem fuso) em Brasília, "10/10 14:00": o App grava em
    UTC, como o "Registrado em" dos fechamentos (`fatos.data_do_registro`)."""
    try:
        d = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return ""
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(_BRT).strftime("%d/%m %H:%M")


def _hora_brt(iso: str) -> str:
    """A hora (de Brasília) em que o App calculou o placar, "13/10 18:25"."""
    try:
        d = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return ""
    return (d if d.tzinfo else d.replace(tzinfo=_BRT)).astimezone(_BRT).strftime("%d/%m %H:%M")


@bp.route("/ranking")
def ranking():
    leitura = visao.ranking_pontos()
    meses = leitura.dados.get("meses") or []
    # o ciclo corrente vira no dia 20 (App v362): o escolhido na lista, ou o que tem o dia de hoje
    atual = next((m for m in meses if m["mes"] == request.args.get("mes")), None) or _ciclo_corrente(meses, _hoje_brt())
    todos = (atual["classificacao"] + atual["fora"]) if atual else []
    regioes = sorted({p["regiao"] for p in todos if p["regiao"]}, key=str.lower)
    regiao = request.args.get("regiao") or ""
    if regiao not in regioes:
        regiao = ""

    def da_regiao(lista):
        return [p for p in lista if not regiao or p["regiao"] == regiao]
    classificacao = da_regiao(atual["classificacao"]) if atual else []
    fora = da_regiao(atual["fora"]) if atual else []
    # as OS que não pontuaram cheio, da lista que o App publica (18/10/2026): a linha da pessoa abre as dela no mês
    tarefas = visao.ranking_tarefas()
    por = (tarefas.dados or {}).get("por") or {}
    return render_template("campo/ranking.html", **_comum(
        "ranking", leitura, meses=meses, atual=atual, regioes=regioes, regiao=regiao, classificacao=classificacao,
        fora=fora, nome_do_mes=_nome_do_mes, calculado=_hora_brt(atual["calculado_em"]) if atual else "",
        rotulo=_rotulo_do_ciclo, por_ciclo=any(m.get("inicio") for m in meses),
        dias_nos_dois=_dias_nos_dois_ciclos(meses, atual) if atual else "",
        tarefas_de=lambda p: por.get((atual["mes"], p.get("hmac")), []) if atual else [],
        tarefas_publicado=bool((tarefas.dados or {}).get("publicado")), hora_do_app=_hora_do_app,
        media=round(sum(p["total"] for p in classificacao) / len(classificacao)) if classificacao else None))


# ── Aprovação de OS em quadro por fatos (a fila é a do App, nexus/campo/aprovacao.py; as regras, nexus/campo/prefiltro.py;
# as fotos, lidas por trás, nexus/campo/prefiltro_fundo.py) ─────────────────────────────────────────────────────────
def _cor_espera(dias) -> str:
    n = int(dias or 0)
    return "critico" if n >= 30 else ("alerta" if n >= 7 else "ok")


SEM_CADASTRO = "Sem cadastro"
# O quadro (Levi, 04/11/2026: "refaça com essas regras e deixe algo bem fácil e dinâmico para os supervisores!"): as três
# colunas na ordem em que o supervisor trabalha, com o tom e a linha de baixo do cabeçalho de cada uma. A tela de antes (a
# lista por usina, os indicadores e a barra da idade) saiu inteira, no mesmo endereço.
COLUNAS_DO_QUADRO = (("pronta", "Pronta", "ok", "Nenhum fato contra"),
                     ("duvida", "Em dúvida", "alerta", "Um fato pede o seu olho"),
                     ("nao_ok", "Não OK", "critico", "Prova de problema: confira antes"))
NOME_DA_COLUNA = {c[0]: c[1] for c in COLUNAS_DO_QUADRO} | {"conferindo": "Ainda conferindo"}
# 30 OS por seção de cada vez, com o Ver mais (Levi, 15/11/2026, "desenho: Ok": a página mandava a fila inteira, 2.175
# cartões e 3,48 MB, de 3 a 6 s para montar). As seções: as três colunas e os blocos Ainda conferindo e Fora do
# pré-filtro; marcam para o lote só a Pronta e a Em dúvida (a decisão de 04/11)
POR_VEZ = 30
SECOES = ("pronta", "duvida", "nao_ok", "conferindo", "fora")
# as partes da tela desde 22/12/2026 (o esboço aprovado, com a Verificação de OS dentro)
ABAS_DA_APROVACAO = (("decidir", "Para decidir"), ("esperando", "Esperando resposta"), ("painel", "Painel"),
                     ("criterios", "Critérios"))
MARCA_NA_SECAO = ("pronta", "duvida")


# O grupo da OS sai das tarefas dela: quem aprova, aprova a OS inteira (Levi, 05/10: "ele não consegue aprovar uma
# tarefa em si, e sim uma PT ou uma OS"). Basta uma tarefa pedir olho para a OS pedir; sem isso, uma tarefa fechada fora
# do App já tira a OS de "completa"; completa é só a OS com TODAS as tarefas completas.
ORDEM_DO_GRUPO = ("olho", "fora_do_app", "completa")


def _por_os(linhas) -> list[dict]:
    """Uma linha por OS, a partir das tarefas da fila (cada tarefa com o grupo e os motivos do App)."""
    g = {}
    for x in linhas:
        o = g.setdefault(x["os"], {"os": x["os"], "id_wo": None, "tarefas": []})
        o["tarefas"].append(x)
        o["id_wo"] = o["id_wo"] or x.get("id_wo")
    for o in g.values():
        ts = o["tarefas"]
        baldes = {t["balde"] for t in ts}
        o["balde"] = next(b for b in ORDEM_DO_GRUPO if b in baldes)
        o["espera_d"] = max(t.get("espera_d") or 0 for t in ts)              # a tarefa mais antiga
        o["fim"] = max(str(t.get("fim") or "") for t in ts)
        o["tecnicos"] = sorted({t.get("tecnico") or "—" for t in ts})
        primeira = next((t for t in ts if t.get("usina_cad")), ts[0])
        for c in ("usina_cad", "equipe_cad", "regiao_cad", "supervisor_campo_cad", "gestor_cad", "regiao_br",
                  "responsavel_cad", "cliente_cad"):
            o[c] = primeira.get(c) or ""
        o["usina_id_cad"] = primeira.get("usina_id_cad")
        o["cadastrada"] = bool(primeira.get("cadastrada"))
        notas = [int(t["qualidade"]) for t in ts if t.get("pelo_app") and t.get("qualidade") is not None]
        o["nota"] = min(notas) if notas else None                            # a pior tarefa
        o["pelo_app"] = all(t.get("pelo_app") for t in ts)
        o["n_app"] = sum(1 for t in ts if t.get("pelo_app"))
        o["devolvida"] = any(t.get("foi_devolvida") for t in ts)
        o["ronda"] = any(t.get("ronda") for t in ts)
        o["n_por_grupo"] = {b: sum(1 for t in ts if t["balde"] == b) for b in ORDEM_DO_GRUPO}
        # as colunas da tabela do supervisor (Levi, 08/10/2026: "a OS, dia, data da criação da OS, data fim, supervisor,
        # prontas, pedem olho, fora do App, uso do App, nota média e devolvidas"): contadas nas tarefas da OS
        o["criada"] = min((str(t.get("criada")) for t in ts if t.get("criada")), default="")
        o["uso_app"] = round(100 * o["n_app"] / len(ts))
        o["nota_media"] = round(sum(notas) / len(notas)) if notas else None
        o["n_devolvidas"] = sum(1 for t in ts if t.get("foi_devolvida"))
    return sorted(g.values(), key=lambda o: -o["espera_d"])


def _data_br(iso) -> str:
    """dd/mm/aa no horário de Brasília. O Fracttal fala UTC: a data de fim vem sem fuso (o App corta em 19 caracteres)
    e a de criação com "+00:00"; sem converter, a OS fechada às 22 h de Brasília aparecia no dia seguinte."""
    s = str(iso or "").strip().replace("Z", "+00:00")
    if not s:
        return "—"
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return s[:10]
    d = d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    return d.astimezone(_BRT).strftime("%d/%m/%y")


def _responsavel_logado_pelo_cadastro() -> str:
    """O Responsável O&M de quem entrou pelo Fracttal, para o filtro da Aprovação já vir nele (o `_responsavel_do_login`
    da Visão do responsável), com o mapa pessoa → responsável montado da ficha das usinas: sem a conta inteira da Visão,
    que esta tela não usa. Quem não é responsável de nenhuma usina (o coordenador, o administrador) abre em todas."""
    if "responsavel_padrao" in session:
        return session["responsavel_padrao"] or ""
    try:
        b = visao._Base()
    except Exception:       # noqa: BLE001 — sem cadastro: abre em todas
        return ""
    mapa = {}
    for uid in b.mobilizadas:
        pid = visao.D._id((b.por_id.get(uid) or {}).get("responsavel_om_id"))
        if pid:
            mapa[pid] = b.responsavel_da_usina(uid)
    return _responsavel_do_login({"responsaveis_por_pessoa": mapa})


def _sem_acento(s) -> str:
    import unicodedata
    return unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower()


def _cruas_por_wo() -> dict:
    """As tarefas cruas da fila guardada, por id da OS no Fracttal."""
    cruas: dict = {}
    for w in regras_app._FILA_CACHE.get("linhas") or ():
        cruas.setdefault(str(w.get("id_work_order") or ""), []).append(w)
    return cruas


def _quadro(oss, cruas=None, reg=None) -> dict:
    """As OS da visita no quadro: {"pronta", "duvida", "nao_ok", "conferindo", "fora", "esperando"}, cada uma com a lista das
    OS (a que espera há mais tempo primeiro, a ordem do `_por_os`), e cada OS com a coluna, os avisos com a prova e o motivo
    de ficar fora. Desde 22/12/2026 cada OS leva a nota da verificação (`verif`): a Pronta com nota C vai para Em dúvida, e
    a devolvida ou que depende de alguém sai das colunas para a aba Esperando resposta (`aprovacao_verificacao.py`). Só
    memória: a fila guardada, os fatos da leitura de fundo e quem é do COS pela última conta; a visita não lê o
    Fracttal, o banco nem o S3 (o antiobjetivo do desenho de 05/11/2026: "a tela esperar o Fracttal ou ficar lenta")."""
    from ...campo import prefiltro, prefiltro_fundo
    p = prefiltro.parametros(current_app.config)
    if cruas is None:
        from . import aprovacao_verificacao as AV
        cruas = _cruas_por_wo()
        AV.por_a_nota(oss, cruas, reg or AV.registro())
    cos = campo_verif.cos_guardado()
    q = {k: [] for k in SECOES + ("esperando",)}
    for o in oss:
        o["fora_motivo"] = prefiltro.fora_do_escopo(cruas.get(str(o.get("id_wo") or ""), []), cos)
        f = None if o["fora_motivo"] else prefiltro_fundo.fatos(o.get("id_wo"))
        m = None if o["fora_motivo"] else prefiltro_fundo.meta(o.get("id_wo"))
        # quando as fotos foram lidas: a OS é relida por trás (a foto anexada depois só aparece na releitura)
        o["fotos_em"] = datetime.fromtimestamp(float(f["lido_em"]), _BRT).strftime("%d/%m %H:%M") if f else ""
        if o["fora_motivo"]:
            o["coluna"], o["avisos"] = "fora", []        # sem as regras (Levi, 04/11): só o motivo, e aprova pelo cartão
        else:
            fechado = max((str(t.get("fechado_app") or "") for t in o["tarefas"]), default="")
            r = prefiltro.com_a_nota(prefiltro.classificar(o, f, fechado, p, m), o["verif"])
            o["coluna"], o["avisos"], o["ainda"] = r["coluna"], r["avisos"], r["ainda"]
        if o["voltou"]:
            o["avisos"] = o["avisos"] + [{"tipo": "voltou", "nivel": "neutro", "texto": o["voltou"], "fotos": []}]
        q["esperando" if o["espera"] else o["coluna"]].append(o)
    q["esperando"].sort(key=lambda o: o["espera"]["ordem"])
    return q


def _csv_do_quadro(oss) -> Response:
    """O quadro em planilha: as colunas de antes, a nota do App, a coluna do quadro e os motivos (os avisos, em texto)."""
    import csv
    import io
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["OS", "Dias esperando", "Criação da OS", "Data fim", "Responsável O&M", "Usina", "Cliente", "Técnicos",
                "Tarefas", "Nota da verificação", "Classe", "Nota do App", "Coluna", "Motivos"])
    for o in oss:
        coluna = (f"Esperando resposta ({o['espera']['quem']})" if o["espera"] else
                  f"Fora do pré-filtro ({o['fora_motivo']})" if o["fora_motivo"] else NOME_DA_COLUNA[o["coluna"]])
        v = o["verif"] or {"nota": "", "classe": ""}
        w.writerow([o["os"], o["espera_d"], _data_br(o["criada"]) if o["criada"] else "", _data_br(o["fim"]),
                    o["responsavel_cad"], o["usina_cad"], o["cliente_cad"], ", ".join(o["tecnicos"]), len(o["tarefas"]),
                    v["nota"], v["classe"], "" if o["nota"] is None else o["nota"], coluna, " · ".join(a["texto"] for a in o["avisos"])])
    return Response("\ufeff" + buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="aprovacao-os.csv"'})


def _rotulo_fx(v) -> str:
    """O texto de um tipo de tarefa ou de uma etiqueta do Fracttal, como ele vem (a etiqueta pode vir como texto ou como
    {"description": ...}), sem os espaços das pontas."""
    if isinstance(v, dict):
        v = v.get("description")
    return " ".join(str(v or "").split())


# o plano da preventiva no nome da tarefa (25/11/2026): MPM, MPT, MPQ, MPS, MPA... como palavra inteira, em maiúsculas
_PLANO_PREVENTIVA = re.compile(r"(?<![A-Za-z0-9])(MP[A-Z])(?![A-Za-z0-9])")


def _tipo_da_tarefa(w) -> str:
    """O tipo da tarefa para o filtro: o do Fracttal (`tasks_log_task_type_main`) e, na Preventiva, o plano que vem no nome
    da tarefa ("Preventiva MPA"). O Levi, 25/11/2026, testando: "pesquisei por MPA e não filtrou nada"; no Fracttal o
    tipo é só "Preventiva" (221 OS na fila de 25/11) e o MPM, MPT, MPQ, MPS e MPA estão no nome da tarefa. A escolha
    dele: "No Tipo e na busca". A preventiva sem código no nome fica "Preventiva"."""
    tipo = _rotulo_fx(w.get("tasks_log_task_type_main"))
    if _sem_acento(tipo) == "preventiva":
        m = _PLANO_PREVENTIVA.search(regras_app._txt_tarefa(w))
        if m:
            return f"{tipo} {m.group(1)}"
    return tipo


def _no_comeco_de_palavra(termo: str, texto: str) -> bool:
    """O termo (sem acento, sem caixa) começando uma palavra do texto: "mpa" acha "MPA - Limpeza" e não "Limpar"."""
    return bool(termo) and re.search(r"(?<![a-z0-9])" + re.escape(termo), texto) is not None


def _tipos_e_etiquetas(todas_os, cruas) -> None:
    """Põe em cada OS os tipos de tarefa e as etiquetas dela, das linhas do Fracttal que a fila já guarda
    (`regras_app._FILA_CACHE`, as mesmas que o pré-filtro lê): nenhum pedido novo ao Fracttal. O tipo é o
    `tasks_log_task_type_main` de cada tarefa ("Handover", "MPA - ...", "Religamento Remoto"); a etiqueta, o `labels`
    (quem pediu: "PERFORMANCE", "COS", "ENGENHARIA"...)."""
    # o setor de quem criou (25/11/2026): a última conta de quem é de cada setor, a mesma que acha o COS, sem ler nada
    cos = campo_verif.cos_guardado()
    for o in todas_os:
        ws = cruas.get(str(o.get("id_wo") or ""), [])
        o["criado_por"] = sorted({campo_verif.setor_do_criador(w, cos) for w in ws} - {""}, key=_sem_acento)
        o["tipos"] = sorted({_tipo_da_tarefa(w) for w in ws} - {""}, key=_sem_acento)
        # o nome de cada tarefa, para a busca (25/11/2026: "pesquisei por MPA e não filtrou nada")
        o["textos_tarefas"] = [_sem_acento(regras_app._txt_tarefa(w)) for w in ws]
        o["etiquetas"] = sorted({_rotulo_fx(x) for w in ws for x in (w.get("labels") or ())} - {""}, key=_sem_acento)


def _aprovacao_recorte() -> dict:
    """A fila da Aprovação no recorte do endereço: o responsável, a usina, o técnico, o cliente e a busca (todos no
    servidor desde 15/11/2026: com 30 cartões por seção, o filtro na página só enxergaria os 30), e o quadro dela.
    O tipo de tarefa e a etiqueta (25/11/2026, o Otávio, pelo Levi: "Tipo por Handouver, MPA/MPS [...] e também de quem
    solicitou, por exemplo: Performance, COS etc ---> Para esse sei que o pessoal usa uma etiqueta") são de marcar, como
    no Histórico de OS: `?tipo=` e `?etiqueta=` repetidos; a OS entra se alguma tarefa dela tem um dos marcados,
    comparados sem acento e sem caixa."""
    from . import aprovacao_verificacao as AV
    usina_id = visao.D._id(request.args.get("usina"))
    tipos = [t for t in (str(x).strip() for x in request.args.getlist("tipo")) if t]
    etiquetas = [e for e in (str(x).strip() for x in request.args.getlist("etiqueta")) if e]
    # quem criou a OS, pelo setor dele no Nexus (25/11/2026, Levi: "criado por, aí bota entre parênteses setor")
    criados = [c for c in (str(x).strip() for x in request.args.getlist("criado")) if c]
    tecnico = str(request.args.get("tecnico") or "").strip()
    cliente = str(request.args.get("cliente") or "").strip()
    busca = str(request.args.get("q") or "").strip()
    # a nota da verificação e o Gestor de contrato vieram da Verificação de OS com ela (22/12/2026): os dois eram de lá
    # (o gestor: Levi, 11/12/2026, "E [...] Gestor de contrato")
    nota = str(request.args.get("nota") or "").strip().upper()
    nota = nota if nota in ("A", "B", "C") else ""
    gestor = str(request.args.get("gestor") or "").strip()
    gestor = "" if gestor == TODOS else gestor
    v = request.args.get("responsavel")
    if v is None:
        responsavel = "" if usina_id else _responsavel_logado_pelo_cadastro()
    else:
        responsavel = "" if v == TODOS else v
    mapa = visao.usinas_do_fracttal()
    leitura = campo_aprovacao.fila_toda(campo_aprovacao.FILA_INTEIRA)
    todas = _com_cadastro((leitura.dados or {}).get("linhas") or [], mapa)
    todas_os = _por_os(todas)
    cruas, reg = _cruas_por_wo(), AV.registro()
    _tipos_e_etiquetas(todas_os, cruas)
    AV.por_a_nota(todas_os, cruas, reg)
    termo = _sem_acento(busca)
    tipos_n, etiquetas_n = {_sem_acento(t) for t in tipos}, {_sem_acento(e) for e in etiquetas}
    criados_n = {_sem_acento(c) for c in criados}

    def cabe(o):
        if criados_n and not criados_n & {_sem_acento(c) for c in o["criado_por"]}:
            return False
        if tipos_n and not tipos_n & {_sem_acento(t) for t in o["tipos"]}:
            return False
        if etiquetas_n and not etiquetas_n & {_sem_acento(e) for e in o["etiquetas"]}:
            return False
        if responsavel and o["responsavel_cad"] != responsavel or usina_id and o["usina_id_cad"] != usina_id:
            return False
        if tecnico and tecnico not in o["tecnicos"] or cliente and o["cliente_cad"] != cliente:
            return False
        if gestor and o["gestor_cad"] != gestor or nota and (o["verif"] or {}).get("classe") != nota:
            return False
        # a busca de antes (a OS, a usina, o cliente, o responsável e os técnicos, sem acento), agora no servidor; e,
        # desde 25/11/2026, o nome das tarefas, no começo de uma palavra (o "MPA" do plano, sem achar o "Limpar")
        return not termo or termo in _sem_acento(" ".join([str(o["os"]), o["usina_cad"], o["cliente_cad"],
                                                           o["responsavel_cad"], *o["tecnicos"]])) \
            or any(_no_comeco_de_palavra(termo, t) for t in o["textos_tarefas"])
    oss = [o for o in todas_os if cabe(o)]
    return {"usina_id": usina_id, "tecnico": tecnico, "cliente": cliente, "busca": busca, "responsavel": responsavel,
            "tipos": tipos, "etiquetas": etiquetas, "criados": criados, "nota": nota, "gestor": gestor, "reg": reg,
            "mapa": mapa, "leitura": leitura, "todas_os": todas_os, "oss": oss, "q": _quadro(oss, cruas)}


def _opcoes_marcar(todas_os, campo: str, marcados: list) -> list:
    """As opções de uma lista de marcar (o tipo, a etiqueta): o que a fila inteira tem, mais o marcado que ela não tem
    (para ele seguir à vista e poder ser tirado), sem repetir pela grafia, em ordem sem acento."""
    vistos = {}
    for v in [x for o in todas_os for x in o[campo]] + list(marcados):
        vistos.setdefault(_sem_acento(v), v)
    return sorted(vistos.values(), key=_sem_acento)


def _ctx_cartao(responsavel) -> dict:
    """O que o cartão da OS usa (`campo/_aprovacao_cartao.html`), na página e na rota dos próximos."""
    from ...campo import prefiltro
    return {"responsavel": responsavel, "tipos_motivo": prefiltro.TIPOS_DO_MOTIVO, "iniciais": _iniciais,
            "sem_responsavel": visao.SEM_RESPONSAVEL, "sem_cadastro": SEM_CADASTRO}


def _para_decidir(q) -> list:
    """As OS que esperam a decisão: as três colunas e as que o Nexus ainda confere. É a conta da tela e da aba Painel."""
    return [o for k in ("pronta", "duvida", "nao_ok", "conferindo") for o in q[k]]


def _partes(r) -> dict:
    """O que as abas Esperando resposta e Painel mostram, no recorte do endereço."""
    from . import aprovacao_verificacao as AV
    return {"esperando": r["q"]["esperando"], "painel": AV.painel(_para_decidir(r["q"])), "erro_reg": r["reg"]["erro"]}


def _secao(q, k, de=0) -> dict:
    """Os cartões de uma seção a partir de `de`, POR_VEZ de cada vez, com o total e quantos ainda faltam."""
    lista = q[k]
    cartoes = lista[de:de + POR_VEZ]
    return {"cartoes": cartoes, "total": len(lista), "proximo": de + len(cartoes),
            "resta": max(0, len(lista) - de - len(cartoes))}


@bp.route("/aprovacao")
def aprovacao():
    """A Aprovação de OS em quadro por fatos (Levi, 04/11/2026: "No nexus, em campo app crie uma aba de aprovação de OS.
    Pode fazer por cima da aba Aprovação de OS, refaça com essas regras e deixe algo bem fácil e dinâmico para os
    supervisores!"). A fila é a de verificação do Fracttal, contada por OS (o que se aprova) e relida por trás a cada 10
    min; cada OS cai na coluna dos fatos dela (Pronta, Em dúvida, Não OK), com os avisos e a prova, e o Aprovar do cartão
    é o Concluir do OS Creator, com a conta do Fracttal de quem clica, uma a uma ou as marcadas. O filtro do servidor é o
    Responsável O&M da usina (quem entrou pelo Fracttal e é responsável já vem nele; Levi, 18/10/2026: "quero apenas por
    responsável da UFV"); cliente e busca respondem na página, sem recarregar.
    A usina e o técnico também vão ao servidor (Levi, 15/11/2026: "tem que ter o filtro de usina [...] Também tem que ter o
    filtro do técnico, que seria quem executou a OS [...] a ideia seria já vir filtrado na usina correta"): `?usina=` é o
    id do cadastro (o de /t/campo/usinas/<id>, que o "Aprovar N OS em verificação" do prontuário manda) e `?tecnico=`
    o nome de quem executou alguma tarefa da OS no Fracttal. A usina pedida no endereço abre com o responsável em Todos:
    o responsável do login cortaria a usina de outro responsável que ele foi ver."""
    from ...campo import prefiltro, prefiltro_fundo
    r = _aprovacao_recorte()
    q, oss, todas_os, mapa = r["q"], r["oss"], r["todas_os"], r["mapa"]
    if request.args.get("csv") == "1":
        return _csv_do_quadro(oss)
    opcoes_usina = _opcoes_usina(todas_os, mapa, r["usina_id"])
    from ...campo import verificacao_os_nota as VN
    from . import aprovacao_verificacao as AV
    aba = request.args.get("aba")
    return render_template("campo/aprovacao.html", **_comum(
        "aprovacao", r["leitura"], coleta=_coleta(), fila=campo_aprovacao.estado(), fotos=prefiltro_fundo.estado(),
        # o que está fora do pré-filtro não entra na conta (Levi, 05/11/2026: "O que tiver fora do pré filtro não é
        # contabilizado"): o total é o do quadro e do Ainda conferindo; a lista de fora segue no pé, aprovável pelo cartão
        mapa_erro=mapa.erro, colunas=COLUNAS_DO_QUADRO, n_os=len(_para_decidir(q)),
        abas=ABAS_DA_APROVACAO, aba=aba if aba in dict(ABAS_DA_APROVACAO) else "decidir", **_partes(r),
        criterios=VN.CRITERIOS, a_de=VN.A_DE, b_de=VN.B_DE, nota=r["nota"], gestor=r["gestor"],
        gestores=sorted({o["gestor_cad"] for o in todas_os if o["gestor_cad"]} | ({r["gestor"]} if r["gestor"] else set())),
        destinos=AV.VR.DESTINOS,
        secoes={k: _secao(q, k) for k in SECOES}, marca_na_secao=MARCA_NA_SECAO, por_vez=POR_VEZ,
        opcoes_responsavel=_opcoes_responsavel([{"responsavel": o["responsavel_cad"]} for o in todas_os], r["responsavel"]),
        clientes=sorted({o["cliente_cad"] for o in todas_os if o["cliente_cad"]} | ({r["cliente"]} if r["cliente"] else set())),
        cliente=r["cliente"], busca=r["busca"],
        usina_id=r["usina_id"], opcoes_usina=opcoes_usina, usina_nome=dict(opcoes_usina).get(r["usina_id"], ""),
        tecnico=r["tecnico"],
        opcoes_tecnico=sorted(({t for o in todas_os for t in o["tecnicos"]} | ({r["tecnico"]} if r["tecnico"] else set())) - {"—"}),
        opcoes_tipo=_opcoes_marcar(todas_os, "tipos", r["tipos"]), tipos_marcados={_sem_acento(t) for t in r["tipos"]},
        opcoes_etiqueta=_opcoes_marcar(todas_os, "etiquetas", r["etiquetas"]),
        etiquetas_marcadas={_sem_acento(e) for e in r["etiquetas"]}, sem_acento=_sem_acento,
        opcoes_criado=_opcoes_marcar(todas_os, "criado_por", r["criados"]),
        criados_marcados={_sem_acento(c) for c in r["criados"]},
        horas_tarde=prefiltro.parametros(current_app.config)["horas_tarde"], **_ctx_cartao(r["responsavel"])))


@bp.route("/aprovacao/cartoes")
def aprovacao_cartoes():
    """Os cartões da Aprovação em JSON, no recorte do endereço (15/11/2026): com `secao` e `de`, os próximos POR_VEZ daquela
    seção (o Ver mais); sem `secao`, as cinco seções do começo (a busca, que responde enquanto se digita). Só memória,
    como a tela."""
    r = _aprovacao_recorte()
    q, ctx = r["q"], _ctx_cartao(r["responsavel"])

    def html(k, s):
        return render_template("campo/_aprovacao_cartoes.html", cartoes=s["cartoes"], marcar=k in MARCA_NA_SECAO,
                               vazio=s["total"] == 0, **ctx)

    def abas():
        p = _partes(r)
        return {"n_os": len(_para_decidir(q)), "n_esperando": len(p["esperando"]),
                "esperando": render_template("campo/_aprovacao_esperando.html", **p),
                "painel": render_template("campo/_aprovacao_painel.html", **p)}
    k = request.args.get("secao")
    if k == "abas":              # depois de devolver ou aguardar: só as abas e os números, sem mexer nas colunas
        return jsonify(**abas())
    if k:
        if k not in SECOES:
            abort(404)
        s = _secao(q, k, max(0, visao.D._int(request.args.get("de")) or 0))
        return jsonify(secao=k, html=html(k, s), total=s["total"], proximo=s["proximo"], resta=s["resta"])
    secoes = {}
    for k in SECOES:
        s = _secao(q, k)
        secoes[k] = {"html": html(k, s), "total": s["total"], "proximo": s["proximo"], "resta": s["resta"]}
    return jsonify(secoes=secoes, por_vez=POR_VEZ, **abas())


def _opcoes_usina(oss, mapa, escolhida) -> list[tuple[int, str]]:
    """As usinas do filtro: as das OS da fila, (id do cadastro, nome), pelo nome. A usina pedida que não tem OS na fila
    (a conta do prontuário pode estar à frente da releitura) entra com o nome do cadastro: a tela abre nela, vazia."""
    import collections
    nomes = {o["usina_id_cad"]: (o["usina_cad"], o.get("cliente_cad") or "") for o in oss if o.get("usina_id_cad")}
    if escolhida and escolhida not in nomes:
        cad = next((c for c in ((mapa.dados or {}).get("por_nome") or {}).values() if c.get("usina_id") == escolhida), {})
        nomes[escolhida] = (cad.get("usina") or f"Usina {escolhida}", cad.get("cliente") or "")
    # o nome repetido leva o cliente (15/11/2026, conferido em produção: a Linhares 1 da Axis e a da Thopen, ids 27 e 96,
    # saíam como dois "Linhares 1" iguais na lista)
    vezes = collections.Counter(n for n, _ in nomes.values())
    rotulo = {uid: (f"{n} · {c}" if c else f"{n} ({uid})") if vezes[n] > 1 else n for uid, (n, c) in nomes.items()}
    return sorted(rotulo.items(), key=lambda par: _sem_acento(par[1]))


def _com_cadastro(linhas: list[dict], mapa) -> list[dict]:
    """A usina, a equipe, o responsável e o cliente do cadastro em cada tarefa da fila, pela usina do Fracttal."""
    por_nome = (mapa.dados or {}).get("por_nome") or {}
    for x in linhas:
        cad = por_nome.get(regras_app._norm(x.get("usina_fx"))) or {}
        x["usina_cad"], x["equipe_cad"] = cad.get("usina") or x.get("usina_fx") or "", cad.get("equipe") or ""
        x["responsavel_cad"], x["cliente_cad"] = cad.get("responsavel") or "", cad.get("cliente") or ""
        x["gestor_cad"] = cad.get("gestor") or ""
        x["usina_id_cad"] = cad.get("usina_id")
        x["cadastrada"] = bool(cad)
    return linhas


def _detalhe_da_os(o: dict, f: dict | None, m: dict | None = None) -> dict:
    """O que a barra lateral mostra da OS (05/11/2026: "detalhando qual é a pendência, em que tarefa é"): cada fato com a
    prova (a foto, o campo, a tarefa e a hora; a tarefa fechada fora do App; o tempo, a resposta, a distância e o campo
    das regras da leitura rápida), as tarefas da OS com o que o App disse de cada uma, e o estado das fotos e das
    respostas. Só o que a visita já tem em memória: a fila e os fatos das duas leituras de fundo (`m` = a rápida)."""
    texto = {str(t.get("id_wt") or ""): t.get("tarefa") or "" for t in o["tarefas"]}
    fechado = max((str(t.get("fechado_app") or "") for t in o["tarefas"]), default="")
    fotos = {}
    for n, a in enumerate((f or {}).get("anexos") or [], 1):
        fotos[a["id"]] = {"id": a["id"], "rot": f"p{n:02d}", "campo": a.get("desc") or "",
                          "tarefa": texto.get(str(a.get("tarefa") or ""), ""),
                          "anexada": _hora_do_app(a.get("anexada")) if a.get("anexada") else "",
                          "abriu": a.get("hash") is not None or "hash" not in a}
    tarefas = [{"texto": t.get("tarefa") or "(sem título)", "ativo": t.get("ativo") or "", "tecnico": t.get("tecnico") or "—",
                "fim": _hora_do_app(t.get("fim")) if t.get("fim") else "", "pelo_app": bool(t.get("pelo_app")),
                "nota": t.get("qualidade") if t.get("pelo_app") else None,
                "motivos": [txt for cor, txt in campo_aprovacao.motivos(t) if cor != "ok"] if t.get("pelo_app") else []}
               for t in o["tarefas"]]
    # as fotos da leitura rápida (o campo e a tarefa), com o número da leitura das fotos quando ela já passou pela OS
    fotos_m = {x["id"]: fotos.get(x["id"]) or {"id": x["id"], "rot": "foto", "campo": x.get("desc") or "", "anexada": "",
                                               "abriu": True, "tarefa": texto.get(str(x.get("tarefa") or ""), "")}
               for x in (m or {}).get("fotos") or []}
    por_id = {str(t.get("id_wt") or ""): d for t, d in zip(o["tarefas"], tarefas)}
    fatos = []
    for a in o["avisos"]:
        x = {"tipo": a.get("tipo"), "nivel": a.get("nivel"), "texto": a.get("texto"), "fotos": [], "pares": [], "tarefas": [],
             "itens": []}
        if a.get("tipo") in ("tarde", "nao_abriu"):
            x["fotos"] = [fotos[i] for i in a.get("fotos") or [] if i in fotos]
        elif a.get("tipo") == "repetida":
            x["pares"] = [(fotos.get(par["b"]), fotos.get(par["a"])) for par in a.get("pares") or []]
        elif a.get("tipo") == "fora_app":
            x["tarefas"] = [t for t in tarefas if not t["pelo_app"]]
        elif a.get("tipo") == "tempo":
            for i in a.get("tarefas") or []:
                s, n = (a.get("segundos") or {}).get(i, [0, 0])
                if i in por_id:
                    x["tarefas"].append({**por_id[i], "exec": f"executada em {s} s no App, {n} foto{'s' if n != 1 else ''}"})
        elif a.get("tipo") == "vazia":
            x["itens"] = [{"tarefa": texto.get(v["tarefa"], ""), "campo": v.get("campo") or "", "valor": v.get("valor") or ""}
                          for v in a.get("vazias") or []]
        elif a.get("tipo") == "gps":
            km = a.get("longe") or {}
            x["fotos"] = [{**fotos_m[i], "km": str(km[i]).replace(".", ",") if i in km else ""} for i in a.get("fotos") or []
                          if i in fotos_m]
        elif a.get("tipo") == "foto_faltando":
            x["itens"] = [{"tarefa": texto.get(v["tarefa"], ""), "campo": v.get("campo") or "", "tem": v.get("tem"),
                           "pede": v.get("pede")} for v in a.get("faltando") or []]
        fatos.append(x)
    if o["fora_motivo"]:
        estado = f"Fotos não lidas: a OS fica fora do pré-filtro ({o['fora_motivo']})."
    elif not any(t.get("pelo_app") for t in o["tarefas"]):
        estado = "Fotos não lidas: a OS foi fechada inteira fora do App, e as fotos não mudam a coluna dela."
    elif f is None:
        estado = "Fotos ainda não conferidas: o Nexus lê por trás, as OS mais novas primeiro."
    else:
        estado = f"{len(fotos)} foto{'s' if len(fotos) != 1 else ''} das tarefas do App conferida{'s' if len(fotos) != 1 else ''} em {o['fotos_em']}."
    if o["fora_motivo"]:
        respostas = ""
    elif m is None:
        respostas = "Respostas e GPS ainda não lidos: o Nexus lê por trás, as OS mais novas primeiro."
    else:
        respostas = ("Respostas, GPS e fotos pedidas lidos no Fracttal em "
                     f"{datetime.fromtimestamp(float(m['lido_em']), _BRT).strftime('%d/%m %H:%M')}.")
    return {"fatos": fatos, "tarefas": tarefas, "fechado_app": _hora_do_app(fechado) if fechado else "",
            "estado_fotos": estado, "n_fotos": len(fotos), "estado_respostas": respostas}


@bp.route("/aprovacao/<int:id_wo>/detalhe")
def aprovacao_detalhe(id_wo):
    """A barra lateral da OS (Levi, 05/11/2026: "clica no número da OS ou no próprio card da OS e abre uma barra lateral
    detalhando qual é a pendência, em que tarefa é, uma coisa profissional e detalhada! poupa informação inicial e vai
    aprofundando"). Um pedaço de página, buscado no clique; só memória (a fila guardada e os fatos da leitura de fundo),
    como a tela: nada do Fracttal, do banco nem do S3. A OS que não está na fila dá 404."""
    from ...campo import prefiltro, prefiltro_fundo
    leitura = campo_aprovacao.fila_toda(campo_aprovacao.FILA_INTEIRA)
    linhas = [x for x in (leitura.dados or {}).get("linhas") or [] if str(x.get("id_wo") or "") == str(id_wo)]
    if not linhas:
        abort(404)
    from ...campo import verificacao_os_nota as VN
    from . import aprovacao_verificacao as AV
    o = _por_os(_com_cadastro(linhas, visao.usinas_do_fracttal()))[0]
    ts = [w for w in regras_app._FILA_CACHE.get("linhas") or () if str(w.get("id_work_order") or "") == str(id_wo)]
    reg = AV.registro()
    AV.por_a_nota([o], {str(id_wo): ts}, reg)
    _quadro([o], {str(id_wo): ts})
    f = None if o["fora_motivo"] else prefiltro_fundo.fatos(o.get("id_wo"))
    m = None if o["fora_motivo"] else prefiltro_fundo.meta(o.get("id_wo"))
    return render_template("campo/_aprovacao_detalhe.html", o=o, d=_detalhe_da_os(o, f, m),
                           nome_coluna=NOME_DA_COLUNA | {"fora": "Fora do pré-filtro"},
                           horas_tarde=prefiltro.parametros(current_app.config)["horas_tarde"],
                           sem_responsavel=visao.SEM_RESPONSAVEL, sem_cadastro=SEM_CADASTRO,
                           criterios=VN.CRITERIOS, situacao=VN.SITUACAO, pode=AV.pode_decidir(), ia=AV.ia_ligada(),
                           mensagem=AV.mensagem_ao_tecnico(o), dados=AV.dados_da_os(o, ts, reg))


@bp.route("/aprovacao/<int:id_wo>/foto/<foto_id>")
def aprovacao_foto(id_wo, foto_id):
    """Uma foto citada na barra lateral da OS (Levi, 16/11/2026: "Aprovação de OS quando tiver algo que cita Fotos tem que
    carregar as fotos!"): leva ao arquivo no S3, pela lista de anexos da OS (1 pedido ao Fracttal, guardado 10 min por
    OS: `prefiltro_fundo.endereco_da_foto`). A barra lateral abre só da memória, como antes; cada imagem vem depois, por
    aqui. Só a OS da fila e só foto dela; o Fracttal fora dá 503 (a imagem não aparece; a barra segue)."""
    from ...campo import prefiltro_fundo
    if not re.fullmatch(r"[0-9a-f]{16}", foto_id or ""):
        abort(404)
    leitura = campo_aprovacao.fila_toda(campo_aprovacao.FILA_INTEIRA)
    folio = next((str(x.get("os") or "") for x in (leitura.dados or {}).get("linhas") or []
                  if str(x.get("id_wo") or "") == str(id_wo)), "")
    if not folio:
        abort(404)
    try:
        url = prefiltro_fundo.endereco_da_foto(folio, foto_id)
    except Exception:           # noqa: BLE001 — o Fracttal fora ou recusando: sem a imagem, a barra lateral segue
        _log_campo.exception("Aprovação de OS: a lista de anexos da OS %s não veio", folio)
        abort(503)
    if not url:
        abort(404)
    r = redirect(url, code=302)
    r.headers["Cache-Control"] = "private, max-age=300"
    return r


@bp.route("/aprovacao/<int:id_wo>/conferir", methods=["POST"])
def aprovacao_conferir(id_wo):
    """Depois do card da OS (o Concluir do OS Creator aprova; Levi, 18/10/2026: "ao clicar na linha aparece o mesmo card
    que aparece ao clicar na OS do histórico de OS do OS Creator Web"), a tela pede para conferir: a OS que o Fracttal
    já não tem em verificação sai da fila guardada na hora, sem esperar a releitura de 10 min. Só sai o que o Fracttal
    confirma (1 pedido de leitura): ninguém esconde OS da fila (o porquê de a rota /tirar ter saído em 08/10)."""
    from ...auth.origem import de_outro_site as _de_outro_site
    if _de_outro_site():
        abort(403)
    o = campo_aprovacao.os_na_fila(id_wo)
    if not o:
        return {"saiu": True}
    from ...campo import fracttal
    try:
        r = fracttal.ler(f"work_orders?id_status_work_order=2&wo_folio={quote(o['os'])}&limit=1")
    except Exception as e:      # noqa: BLE001 — sem o Fracttal agora: a OS segue na fila até a releitura
        return {"saiu": False, "erro": type(e).__name__}, 502
    if any(str(w.get("wo_folio")) == o["os"] for w in (r or {}).get("data") or []):
        return {"saiu": False}
    campo_aprovacao.tirar_da_fila(id_wo)
    return {"saiu": True}


# Os endereços da tela Ocorrências, que saiu em 15/11/2026, levam à Caixa de entrada do Comando (ocorrencias_tela.py),
# importada aqui no fim porque precisa do `bp` definido acima.
from . import ocorrencias_tela  # noqa: E402,F401
# a Visão do cliente (05/11/2026): as rotas em cliente_tela.py, pelo mesmo motivo
from . import cliente_tela  # noqa: E402,F401
# o Mapa de equipe (08/11/2026): as três rotas públicas do contrato com o Nexus Field e a tela (o mapa, o Abrir rota e o
# piloto), em equipe_tela.py
from . import equipe_tela  # noqa: E402,F401
from . import gestor_tela  # noqa: E402,F401  (a Visão do gestor, 30/11/2026)
# o Guia do App de Campo (21/11/2026), em guia_tela.py
from . import guia_tela  # noqa: E402,F401
# o Clima e risco (veio da Performance em 24/11/2026), em clima_tela.py
from . import clima_tela  # noqa: E402,F401
# as Anotações do responsável da Minha equipe (01/12/2026): salvar, excluir e o histórico, em minha_equipe_notas.py
from . import minha_equipe_notas  # noqa: E402,F401
# a Verificação de OS dentro da Aprovação (22/12/2026): a nota, a espera, decidir e a IA, em aprovacao_verificacao.py
from . import aprovacao_verificacao  # noqa: E402,F401
# a Performance no App de Campo (11/12/2026): as três rotas públicas de "Minhas usinas", em perf_tela.py
from . import perf_tela  # noqa: E402,F401
# o Almoxarifado (21/12/2026): o inventário e as peças das usinas do supervisor, só leitura
from . import almox_supervisor  # noqa: E402,F401
# as Rondas no Nexus Pocket (27/12/2026): as rotas JSON do celular, em rondas_pocket_tela.py
from . import rondas_pocket_tela  # noqa: E402,F401
