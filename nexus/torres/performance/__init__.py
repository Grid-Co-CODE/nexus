"""Torre Performance: Quanto gerou, o que caiu e qual a causa provável.

Porta única (09/10/2026; Levi: "a partir de segunda quero o Nexus como link principal; o Nexus será o centro de tudo,
precisamos trazer o tempo real de performance painel para o Nexus"): as telas da Plataforma de Performance abrem aqui
numa moldura, uma por item do mapa (`nexus/performance/porta.py`; as views saem de `registrar_molduras`, em
`nexus/torres/moldura.py`). Clima e risco e Mapa de risco são telas do próprio Nexus.
"""
from datetime import datetime

from flask import redirect, render_template, request

from ...prefixo import na_raiz
from ...cadastro import setor_ids as SID
from ..modelo import Tela, Torre
from ..moldura import registrar_molduras

TORRE = Torre(
    id="performance",
    nome="Performance",
    ordem=30,
    icone="chart-line-up",
    descricao="Quanto gerou, o que caiu e qual a causa provável.",
    telas=[
        # As telas da Plataforma de Performance (porta única, 09/10/2026): cada uma é uma moldura com a tela da plataforma
        # (nexus/performance/porta.py). A ordem do menu é a `_ORDEM_DO_MENU`, abaixo, não a desta lista. Os ids que já
        # existiam no menu não mudam (viram endereço).
        # a Análise das usinas (Levi, 25/11/2026: "aquela nova visão que vai substituir painel NOC, histórico de PR,
        # disponibilidade, vai trazer os expurgos"; "a gente vai chamar de análise das usinas"): as usinas em cards por
        # cliente e o diagnóstico de cada uma. Tela da Plataforma de Performance na moldura; entrega 1, a visão inicial
        # Saíram em 03/12/2026, para a Sala de controle e a Análise das usinas: o Tempo real, o Painel NOC, o Diagnóstico,
        # Strings e trackers, a Disponibilidade e o Gêmeo digital (os endereços antigos: `telas_que_mudaram`, abaixo)
        Tela("analise-das-usinas", "Análise das usinas",
             "Como está cada usina no mês, o que tirou energia e o que fazer?",
             "Plataforma de Performance: o Gerencial e a régua do COS"),
        # a Análise de inversores (16/12/2026; Levi: "a Gabriela fez essa visão aí, eu quero que você coloque [...] como
        # análise de inversores logo abaixo de análise das usinas, e aí eu vou olhar como está no Nexus, e uma parte eu vou
        # trazer para análise das usinas"): o painel de desvio de inversores da Gabriela (Performance), refeito na
        # plataforma com os BDs do banco. Do setor Performance: quem é dele vê sem marcar
        Tela("analise-de-inversores", "Análise de inversores",
             "Qual inversor gera menos que os outros, desde quando, e o dado da estação é confiável?",
             "Plataforma de Performance: BD_Performance e BD_Thopen do banco, as strings do cadastro e as metas do mês",
             do_setor=SID.PERFORMANCE),
        # A Sala de controle (Levi, 16/11/2026: "uma visão parecida com essa para performance", a partir do Control room de
        # um portal de fora): a fonte do tempo real na lateral, o que falta acompanhar na frente, e a usina com as strings, os
        # trackers e a estação. É uma tela da Plataforma de Performance na moldura; entrega 1, só leitura
        Tela("sala-de-controle", "Sala de controle",
             "O que está em falha agora, o que ninguém está acompanhando e o que apareceu de novo?",
             "Plataforma de Performance: o tempo real por fonte e as falhas do mês"),
        # Validação de dados (09/12/2026, Levi: "eu quero unir ETMs e coletas e montar um chamado validação de dados"): o
        # item do menu, no lugar das ETMs, com as abas da Coletas e das ETMs (validacao_tela.py). As duas seguem telas de
        # Base → Acessos (`dentro_de`), com os endereços e as marcas de antes; quem tem uma vê o item
        Tela("validacao", "Validação de dados",
             "O dado que vai para os BDs está completo e confere: o que falta coletar, o que converter e se as estações "
             "meteorológicas medem direito?",
             "as telas Coletas e ETMs (as abas delas)",
             do_setor=SID.PERFORMANCE),
        # as ETMs (24/11/2026, Levi: "a parte de ETM agora vem para performance"): a tela que era da Engenharia, com as
        # OS das estações meteorológicas; do setor Performance (quem age nelas). As rotas em etm_tela.py. Desde 09/12/2026,
        # abas da Validação de dados (sem item próprio no menu)
        Tela("etm", "ETMs",
             "Quais estações meteorológicas têm OS aberta, com quem e há quanto tempo?",
             "OS de ETM do Fracttal (cópia em disco, relida por trás) e as marcações da Performance (banco)",
             dentro_de="validacao", do_setor=SID.PERFORMANCE),
        Tela("gerencial", "Visão gerencial",
             "O mês fecha dentro da meta de PR e geração?",
             "Plataforma de Performance (BD_Performance e BD_Thopen)"),
        # as Limitações de potência dos inversores (19/11/2026; Levi: "crie [...] um campo onde as pessoas consigam colocar
        # limitações de potência dos inversores. E aí vai ser usado também para o cálculo dos expurgos" e, à noite, "limitação
        # de potência quero na parte de performance e quero algo bem feito e construído!"): uma tela do Nexus (não da
        # plataforma), logo depois da Disponibilidade; as rotas em limitacoes_tela.py, a regra em nexus/campo/limitacoes.py
        Tela("limitacoes", "Limitações de potência",
             "Que inversores estão com a potência limitada agora, quanto isso retém e o que vai para o expurgo?",
             "Cadastro do time no banco do Nexus (nexus_limitacao_inversor) + inversores do Fracttal",
             do_setor=SID.PERFORMANCE),
        # Metas das usinas saiu daqui para a Base em 25/11/2026, horas depois de nascer (Levi: "metas das usinas tem que
        # estar na parte de base"): /t/performance/metas responde 308 para /t/base/metas (`metas_mudou`, no fim)
        # O Criador de relatório e o Relatório semanal foram para Relatórios → Central de emissão em 13/10/2026 (Levi:
        # "Sai da parte de Performance!"); os endereços antigos levam para lá (`_relatorio_mudou`, abaixo)
        Tela("monitor-ronda", "Rondas de Trackers",
             "A ronda dos trackers saiu em cada horário, e onde falhou?",
             "Plataforma de Performance"),
        # Comentários (03/11/2026, Levi: "Ter um campo na performance de Comentários"): a tela da plataforma com todos os
        # comentários das usinas; o autor é quem entrou no Nexus (o nome do passe), sem digitar
        Tela("comentarios", "Comentários",
             "O que a equipe anotou sobre cada usina, e quem anotou?",
             "Plataforma de Performance (os comentários das usinas)"),
        # o Quadro da equipe da Engenharia clonado para a Performance (Levi, 04/11/2026: "clone o quadro de equipe da
        # engenharia para o time de performance com as pessoas da performance"); a equipe é o setor Performance de
        # Base → Acessos → Pessoas e setores, e quem é dele vê a tela sem marcá-la
        Tela("equipe", "Quadro da equipe",
             "Quem da performance está com o quê, o que atrasou e o que vem por aí?",
             "OS do Fracttal das pessoas do setor Performance (Base → Acessos → Pessoas e setores)",
             do_setor=SID.PERFORMANCE),
        # Coletas (11/11/2026, Levi: "Quero uma aba na performance do nexus de controle de coleta! monte com base no .exe"):
        # o Conversor Grid Co. do backoffice dentro do Nexus, com o BD lido do banco e o mapa de fórmulas que a coleta sobe
        # (nexus/performance/coletas/CLAUDE.md); a saída segue sendo a planilha para colar, nada vai ao BD por aqui
        # Desde 09/12/2026, abas da Validação de dados (sem item próprio no menu)
        Tela("coletas", "Coletas",
             "O que este relatório de portal, SCADA ou datalogger traz que ainda falta no BD, e onde colar?",
             "os arquivos que a pessoa solta; BD_Performance e BD_Thopen do banco (com o mapa de fórmulas da coleta) ou "
             "o Excel solto junto; os furos de coleta calculados do banco e das paradas do COS",
             dentro_de="validacao"),
        # A recoleta pela fonte (17/11/2026, Levi no chat da Coleta: "quero formas de coletar os dados novamente pelas
        # nossas fontes de dados e gerar uma planilha para colar nos BDs"; aqui: "pode!"): mora dentro da Coletas, mas é
        # uma permissão à parte porque busca na fonte e gasta cota paga (a da API PV é dividida com a coleta da noite).
        # Sem item no menu. E do setor Performance (Levi, 17/11/2026: "so quem e do setor Performance", tambem nas fontes
        # pagas): quem e do setor ve o botao "Recoletar pela API" e passa pelas rotas recoleta_* sem marcar nada
        Tela("coletas/recoleta", "Recoleta pelas fontes",
             "O que falta no BD e dá para buscar de novo direto na fonte, sem baixar relatório?",
             "a fonte de cada usina pela plataforma (hoje a API PV, conta principal); passa pela mesma montagem da "
             "conversão e sai como planilha para colar",
             dentro_de="coletas", do_setor=SID.PERFORMANCE),
        # Clima e risco foi para a Usinas 360° e o Mapa de risco saiu em 24/11/2026 (Levi: "clima e risco vai para usinas 360.
        # Mapa de risco pode tirar. Já está tudo lá na parte de mapa de equipe"); os endereços antigos, em mapa_tela.py
    ],
)

# A ordem do menu (22/12/2026, a lista do Levi: "Refaz a ordem no nexus"). As telas de dentro da Validação de dados não são
# itens: ficam junto dela para a lista de Base → Acessos. A 1ª é a que o cartão da Performance no Início abre.
_ORDEM_DO_MENU = ("sala-de-controle", "analise-das-usinas", "analise-de-inversores", "gerencial",
                  "validacao", "etm", "coletas", "coletas/recoleta", "limitacoes", "monitor-ronda", "comentarios", "equipe")
TORRE.telas.sort(key=lambda t: _ORDEM_DO_MENU.index(t.id) if t.id in _ORDEM_DO_MENU else len(_ORDEM_DO_MENU))

bp = TORRE.criar_blueprint(__name__)


# As molduras das telas da plataforma (uma view por item do mapa). Com o Tempo real (03/12/2026) saíram a reserva dele
# (a ponte de 04/10 na tela, com a rota /t/performance/plataforma/...) e o modo TV, que era só do Painel NOC; o módulo
# `nexus/performance/ponte.py` fica: o de-para, a Visão do cliente e o sino leem a plataforma por ele, sem rota.
registrar_molduras(bp, TORRE)

# As telas que foram para a Sala de controle e a Análise das usinas (03/12/2026): o favorito e o link antigos levam à
# tela nova. Quem tinha a antiga marcada em Base → Acessos ganha a nova (`setor_telas.RENOMEADAS`).
TELAS_QUE_MUDARAM = {"tempo-real": "sala-de-controle", "strings-trackers": "sala-de-controle",
                     "gemeo": "sala-de-controle", "noc": "analise-das-usinas", "diagnostico": "analise-das-usinas",
                     "disponibilidade": "analise-das-usinas"}


def telas_que_mudaram(antiga):
    return redirect(na_raiz(f"/t/performance/{TELAS_QUE_MUDARAM[antiga]}"), code=308)


# Uma rota fixa por endereço, e não um `<any(...)>`: o placeholder da torre (`/<tela_id>`) vencia o `any` no mapa de
# rotas, e o endereço antigo dava 404 (visto no teste, 03/12/2026). Caminho fixo vence conversor.
for _antiga in TELAS_QUE_MUDARAM:
    bp.add_url_rule(f"/{_antiga}", endpoint="telas_que_mudaram_" + _antiga.replace("-", "_"),
                    view_func=telas_que_mudaram, defaults={"antiga": _antiga})


# Os relatórios saíram da Performance para Relatórios → Central de emissão (13/10/2026): o favorito e o link antigos
# levam ao endereço novo, com o ?p= junto
@bp.route("/relatorio", defaults={"tela": "relatorio"})
@bp.route("/relatorio-semanal", defaults={"tela": "relatorio-semanal"})
def _relatorio_mudou(tela):
    consulta = request.query_string.decode("latin-1")
    return redirect(na_raiz(f"/t/relatorios/{tela}") + ("?" + consulta if consulta else ""))


# Clima e risco (06/10/2026): alertas públicos por usina. A rota mora em clima_tela.py, importada aqui no fim porque precisa
# do `bp` e da `TORRE` definidos acima; a regra mora em nexus/performance/clima/.
# Os endereços antigos do Clima e risco (foi para a Usinas 360°) e do Mapa de risco (saiu), em 24/11/2026.
from . import mapa_tela  # noqa: E402,F401
from . import coletas_tela  # noqa: E402,F401
from . import furos_tela  # noqa: E402,F401
from . import sala_tela  # noqa: E402,F401
from . import limitacoes_tela  # noqa: E402,F401
from . import etm_tela  # noqa: E402,F401
from . import etm_robo_tela  # noqa: E402,F401  (a aba OS automáticas, 28/12/2026)
from . import etm_satelite_tela  # noqa: E402,F401  (a aba Satélite das ETMs, 02/12/2026)
from . import etm_analise_tela  # noqa: E402,F401  (a aba Análise das ETMs, a planilha da Engenharia, 04/12/2026)
from . import validacao_tela  # noqa: E402,F401  (a Validação de dados: Coletas e ETMs num item só, 09/12/2026)
from . import analise_tela  # noqa: E402,F401  (o supervisor de campo e o gestor de contrato para a Análise, 16/12/2026)


# ── Quadro da equipe (04/11/2026) ───────────────────────────────────────────────────────────────────────────────────
# O clone do Quadro da equipe da Engenharia (Levi: "clone o quadro de equipe da engenharia para o time de performance com
# as pessoas da performance"): a leitura em nexus/performance/quadro_equipe.py; os supercards, a faixa de números e o
# template são os da Engenharia (a mesma tela, com o texto da área). Diferenças: a equipe é o setor Performance (Base →
# Acessos), o clique abre o card da OS do OS Creator (a página da OS da Engenharia carrega o status e a prioridade DELA) e
# o pulso da OS parada conta só o Fracttal (as tarefas e a criação), porque a Performance não tem livro de OS.
@bp.route("/equipe")
def equipe():
    from datetime import timedelta, timezone

    from ...engenharia import os_acompanhamento as O
    from ...performance import quadro_equipe as Q
    from .. import engenharia as ENG
    brt = timezone(timedelta(hours=-3))
    Q.marcar_uso()
    if request.args.get("atualizar") == "1":
        Q.pedir_releitura(esperar=True, forcar=True)
    else:
        Q.pedir_releitura(esperar=not Q.dados()["lido"])
    d = Q.dados()
    agora = datetime.now(brt)
    hoje = agora.date()
    cards = ENG.supercards(d["os"], d["equipe"], hoje)
    cor = {c["id"]: c["cor"] for c in cards}
    ini = {c["id"]: c["iniciais"] for c in cards}
    oss = []
    for o in d["os"]:
        ultima = O.ultima_atualizacao([ENG._iso(o.get("atividade_iso")), ENG._iso(o.get("criada_iso"))])
        oss.append(dict(o, cor=cor.get(o["pid"], ENG.CORES_PESSOA[-1]), iniciais=ini.get(o["pid"]) or ENG._iniciais(o["pessoa"]),
                        ultima_iso=ultima.isoformat() if ultima else "", parada=O.parada(o["coluna"], ultima, agora)))
    piso = (hoje - timedelta(days=ENG.JANELA_CONCLUIDAS)).isoformat()
    return render_template(
        "engenharia/equipe.html", torre=TORRE, tela=TORRE.tela("equipe"), cards=cards, oss=oss,
        kpis=ENG.faixa_kpis(oss, hoje, ENG.JANELA_CONCLUIDAS), area="performance",
        faltam=d["faltam"], erro=d["erro"], colunas=Q.COLUNAS, erro_eng="",
        hoje=hoje.isoformat(), piso_concluidas=piso, janela=ENG.JANELA_CONCLUIDAS, dias_faixa=ENG.DIAS_FAIXA,
        lido=datetime.fromtimestamp(d["lido"], brt).strftime("%H:%M") if d["lido"] else "—")


@bp.route("/metas", defaults={"resto": ""}, methods=("GET", "POST"))
@bp.route("/metas/<path:resto>", methods=("GET", "POST"))
def metas_mudou(resto):
    """O endereço das Metas das usinas na Performance (25/11/2026, de 01:40 até a ida para a Base no mesmo dia): 308 para
    o mesmo caminho em /t/base/metas (308 para um POST de aba aberta chegar como POST)."""
    consulta = request.query_string.decode("latin-1")
    return redirect(na_raiz("/t/base/metas" + ("/" + resto if resto else "")) + ("?" + consulta if consulta else ""), 308)
