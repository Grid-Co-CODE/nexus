"""Torre Performance: Quanto gerou, o que caiu e qual a causa provável.

Porta única (09/10/2026; Levi: "a partir de segunda quero o Nexus como link principal; o Nexus será o centro de tudo,
precisamos trazer o tempo real de performance painel para o Nexus"): as telas da Plataforma de Performance abrem aqui
numa moldura, uma por item do mapa (`nexus/performance/porta.py`; as views saem de `registrar_molduras`, em
`nexus/torres/moldura.py`). Clima e risco e Mapa de risco são telas do próprio Nexus.
"""
from datetime import datetime

from flask import Response, current_app, jsonify, redirect, render_template, request

from ...performance import ponte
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
        # As telas da Plataforma de Performance (porta única, 09/10/2026): cada uma é uma moldura com a tela da plataforma,
        # na ordem do mapa (nexus/performance/porta.py). Os ids que já existiam no menu não mudam (viram endereço).
        # a Análise das usinas (Levi, 25/11/2026: "aquela nova visão que vai substituir painel NOC, histórico de PR,
        # disponibilidade, vai trazer os expurgos"; "a gente vai chamar de análise das usinas"): as usinas em cards por
        # cliente e o diagnóstico de cada uma. Tela da Plataforma de Performance na moldura; entrega 1, a visão inicial
        Tela("analise-das-usinas", "Análise das usinas",
             "Como está cada usina no mês, o que tirou energia e o que fazer?",
             "Plataforma de Performance: o Gerencial e a régua do COS"),
        Tela("tempo-real", "Tempo real",
             "O que está fora do normal agora na frota?",
             "Plataforma de Performance, ao vivo"),
        # A Sala de controle (Levi, 16/11/2026: "uma visão parecida com essa para performance", a partir do Control room de
        # um portal de fora): a fonte do tempo real na lateral, o que falta acompanhar na frente, e a usina com as strings, os
        # trackers e a estação. É uma tela da Plataforma de Performance na moldura; entrega 1, só leitura
        Tela("sala-de-controle", "Sala de controle",
             "O que está em falha agora, o que ninguém está acompanhando e o que apareceu de novo?",
             "Plataforma de Performance: o tempo real por fonte e as falhas do mês"),
        Tela("noc", "Painel NOC",
             "Como está a carteira inteira de relance?",
             "Plataforma de Performance"),
        Tela("diagnostico", "Diagnóstico",
             "Qual anomalia é falha real e qual é clima, e virou OS?",
             "Plataforma de Performance + Fracttal, por usina"),
        # o Vincular OS (20/10/2026): a tela da plataforma grava e lê a OS ligada a cada falha no livro nexus_falhas do
        # banco (catálogo em nexus/dados/catalogo.py), como as Fontes do tempo real e o De-para gravam os deles
        Tela("strings-trackers", "Strings e trackers",
             "Quais strings e trackers estão perdendo energia?",
             "Plataforma de Performance e o livro nexus_falhas no banco (as OS vinculadas a cada falha)"),
        # as ETMs (24/11/2026, Levi: "a parte de ETM agora vem para performance"): a tela que era da Engenharia, com as
        # OS das estações meteorológicas; do setor Performance (quem age nelas). As rotas em etm_tela.py
        Tela("etm", "ETMs",
             "Quais estações meteorológicas têm OS aberta, com quem e há quanto tempo?",
             "OS de ETM do Fracttal (cópia em disco, relida por trás) e as marcações da Performance (banco)",
             do_setor=SID.PERFORMANCE),
        Tela("gerencial", "Visão gerencial",
             "O mês fecha dentro da meta de PR e geração?",
             "Plataforma de Performance (BD_Performance e BD_Thopen)"),
        Tela("disponibilidade", "Disponibilidade",
             "Quanto tempo cada usina ficou disponível no mês, e o que a parou?",
             "Plataforma de Performance (antes só pelo Gerencial)"),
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
        Tela("gemeo", "Gêmeo digital",
             "Quanto a usina deveria ter gerado com o sol que teve?",
             "Gêmeo digital, pela Plataforma de Performance"),
        Tela("monitor-ronda", "Rondas de Trackers",
             "A ronda dos trackers saiu em cada horário, e onde falhou?",
             "Plataforma de Performance"),
        # Comentários (03/11/2026, Levi: "Ter um campo na performance de Comentários"): a tela da plataforma com todos os
        # comentários das usinas; o autor é quem entrou no Nexus (o nome do passe), sem digitar
        Tela("comentarios", "Comentários",
             "O que a equipe anotou sobre cada usina, e quem anotou?",
             "Plataforma de Performance (os comentários do Tempo real, do Painel NOC e do Diagnóstico)"),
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
        Tela("coletas", "Coletas",
             "O que este relatório de portal, SCADA ou datalogger traz que ainda falta no BD, e onde colar?",
             "os arquivos que a pessoa solta; BD_Performance e BD_Thopen do banco (com o mapa de fórmulas da coleta) ou "
             "o Excel solto junto; os furos de coleta calculados do banco e das paradas do COS"),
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

bp = TORRE.criar_blueprint(__name__)


# Tempo real (04/10/2026): a Entrada e o Monitoramento da própria plataforma, só leitura, pela ponte. Levi: "tudo da
# plataforma, só leitura", "em paralelo por enquanto". A plataforma segue sendo o motor; o Nexus não pede nada a mais
# às fontes. A regra mora em nexus/performance/ponte.py.
def _config_ponte():
    url = current_app.config.get("NEXUS_PLATAFORMA_URL")
    token = current_app.config.get("NEXUS_PLATAFORMA_TOKEN")
    falta = [n for n, v in (("NEXUS_PLATAFORMA_URL", url), ("NEXUS_PLATAFORMA_TOKEN", token)) if not v]
    return url, token, falta


def _tempo_real_pela_ponte(motivo: str):
    """A reserva do Tempo real com a porta desligada: a ponte de 04/10, como ela funcionava (nada afeta o que funciona
    hoje, spec 10). Com a NEXUS_SSO_CHAVE o item abre a moldura e a ponte sai do menu; a rota dela (/plataforma/...)
    fica no código até a Operação em tempo real entrar. Sem a ponte configurada, None: a tela diz que não está ligada."""
    url, _token, falta = _config_ponte()
    if falta:
        return None
    return render_template("performance/tempo_real.html", torre=TORRE, tela=TORRE.tela("tempo-real"),
                           prefixo=ponte.PREFIXO, plataforma=url, falta=falta, porta_motivo=motivo)


# As molduras das telas da plataforma (uma view por item do mapa); o Tempo real cai na ponte enquanto a porta não liga.
# O Painel NOC tem modo TV (11/10/2026; Levi: "onde eu quiser que tenha TV já deixe um botão de TV, no caso só mapa e NOC
# mesmo! não precisa de conta fixa"): o botão "Modo TV" na faixa e o ?tv=1 sem a casca (o do Mapa mora em mapa_tela.py).
registrar_molduras(bp, TORRE, reserva={"tempo-real": _tempo_real_pela_ponte}, tv={"noc"})


# Os relatórios saíram da Performance para Relatórios → Central de emissão (13/10/2026): o favorito e o link antigos
# levam ao endereço novo, com o ?p= junto
@bp.route("/relatorio", defaults={"tela": "relatorio"})
@bp.route("/relatorio-semanal", defaults={"tela": "relatorio-semanal"})
def _relatorio_mudou(tela):
    consulta = request.query_string.decode("latin-1")
    return redirect(na_raiz(f"/t/relatorios/{tela}") + ("?" + consulta if consulta else ""))


_TITULO_PADRAO = "Plataforma de Performance sem resposta"
# Fora da máquina local, http levaria a chave de leitura em texto puro pela rede.
_LOCAL = ("localhost", "127.0.0.1", "::1")


def _erro(texto: str, titulo: str = _TITULO_PADRAO, status: int = 502) -> Response:
    hora = datetime.now().strftime("%H:%M")
    html = render_template("performance/ponte_erro.html", texto=texto, hora=hora, titulo=titulo)
    return Response(html, status=status, mimetype="text/html")


def _url_invalida(url: str) -> bool:
    # A mesma leitura do salto da ponte: barra invertida, espaço ou controle na URL configurada, ou uma URL que o
    # `requests` não entende como http(s), é recusada. Com o `urlsplit`, "http://evil.com", barra invertida,
    # "@localhost:5050" parecia localhost e passava pela regra do http, mas o `requests` conectava em evil.com, em texto
    # puro e com a chave (revisão, 04/10/2026).
    try:
        ponte.origem_configurada(url)
    except ValueError:
        return True
    return False


def _http_fora_da_maquina_local(url: str) -> bool:
    # Esquema e host vêm da URL como o `requests` a vai usar (`origem_configurada`), e não do `urlsplit`; chame depois de
    # `_url_invalida`. O host de IPv6 já vem sem colchetes ("::1").
    esquema, host, _porta = ponte.origem_configurada(url)
    return esquema == "http" and host not in _LOCAL


def _confirmou_a_chave(r) -> bool:
    # Plataforma sem NEXUS_LEITURA_TOKEN (aberta) ignora a chave e deixa passar até gravação: só a que a cumpre devolve
    # `X-Nexus-Leitura-Ok: 1`. Sem ele, nada é mostrado (falha fechada). Nome de cabeçalho não tem caixa fixa.
    return {str(k).lower(): v for k, v in r.headers.items()}.get("x-nexus-leitura-ok") == "1"


@bp.route("/plataforma/<path:caminho>", methods=["GET", "HEAD", "POST"])
def plataforma(caminho: str):
    url, token, falta = _config_ponte()
    if falta:
        return _erro("A ponte não está configurada: falta " + " e ".join(falta) + " no .env do Nexus.",
                     titulo="Ponte não configurada")
    if _url_invalida(url):
        return _erro("NEXUS_PLATAFORMA_URL é inválida: use https://servidor[:porta], sem barra invertida, espaço ou "
                     "caractere de controle.", titulo="Ponte não configurada")
    if _http_fora_da_maquina_local(url):
        return _erro("NEXUS_PLATAFORMA_URL tem de ser https fora da máquina local: a chave iria sem criptografia.",
                     titulo="Ponte não configurada")
    # A barra inicial é obrigatória: o <path:> chega sem ela, e "@evil.com/x" colado em "http://plat:5050" viraria
    # usuário "plat" no servidor evil.com, levando a chave de leitura para fora (revisão da Tarefa 8).
    c = "/" + caminho
    # O Flask decodifica %3F e %23 dentro do <path:>: "/api/x%3Fforce=1%26run=1" chegaria aqui como "api/x?force=1&run=1"
    # e iria à plataforma como query de verdade, por fora do filtro do montar_pedido (que só limpa a query real) e
    # com o POST de consulta passando no pode_passar mesmo com a query colada. Caminho não leva "?" nem "#".
    if "?" in c or "#" in c:
        return jsonify({"ok": False, "error": "caminho inválido"}), 400
    if not ponte.pode_passar(request.method, c):
        return jsonify({"ok": False, "error": "somente leitura (Nexus)"}), 403
    if ponte.fora_por_api_pv(c):
        return jsonify({"ok": False, "error": ponte.AVISO_API_PV}), 403
    # o caminho da ponte como o navegador o vê (com o prefixo em que o Nexus roda): a plataforma escreve os links com ele
    prefixo = na_raiz(ponte.PREFIXO)
    pedido = ponte.montar_pedido(url, token, request.method, c, list(request.args.items(multi=True)),
                                 request.get_data() if request.method == "POST" else None, request.content_type,
                                 prefixo=prefixo)
    try:
        r = ponte.enviar(**pedido)
    except ponte.Ocupada:
        return _erro("A ponte está ocupada com outros pedidos à plataforma. Tente de novo em instantes.",
                     titulo="Ponte ocupada", status=503)
    except ponte.RedirecionamentoRecusado as e:
        # O motivo vem da exceção (outro servidor, redirecionamentos demais ou endereço inválido): antes a tela dizia
        # sempre "outro servidor", e quem lia ia procurar a causa errada. É texto fixo da ponte, nunca a Location.
        return _erro(f"A ponte não seguiu o redirecionamento da plataforma ({e.motivo}); a chave de leitura não sai do "
                     "servidor configurado.", titulo="Redirecionamento recusado")
    except ponte.ForaDoAr:
        return _erro(f"Plataforma de Performance sem resposta em {ponte.TEMPO_LIMITE_S} s.")
    destino = {str(k).lower(): v for k, v in r.headers.items()}.get("location", "")
    # 401 é a chave errada; 3xx para /login é a plataforma sem sessão e sem a chave valendo (a ponte não o segue)
    if r.status_code == 401 or (300 <= r.status_code < 400 and ponte.vai_para_login(destino)):
        return _erro("A plataforma recusou a chave de leitura do Nexus. Confira NEXUS_PLATAFORMA_TOKEN no .env do "
                     "Nexus e NEXUS_LEITURA_TOKEN na plataforma.", titulo="A plataforma recusou a chave")
    if 200 <= r.status_code < 300 and not _confirmou_a_chave(r):
        return _erro("A plataforma não confirmou a chave de leitura: ela pode estar aberta sem NEXUS_LEITURA_TOKEN. "
                     "Nada foi mostrado.", titulo="Plataforma não confirmou a chave")
    status, cab, corpo = ponte.ajustar_resposta(r.status_code, dict(r.headers), r.content, prefixo=prefixo)
    return Response(corpo, status=status, headers=cab)


# Clima e risco (06/10/2026): alertas públicos por usina. A rota mora em clima_tela.py, importada aqui no fim porque precisa
# do `bp` e da `TORRE` definidos acima; a regra mora em nexus/performance/clima/.
# Os endereços antigos do Clima e risco (foi para a Usinas 360°) e do Mapa de risco (saiu), em 24/11/2026.
from . import mapa_tela  # noqa: E402,F401
from . import coletas_tela  # noqa: E402,F401
from . import furos_tela  # noqa: E402,F401
from . import sala_tela  # noqa: E402,F401
from . import limitacoes_tela  # noqa: E402,F401
from . import etm_tela  # noqa: E402,F401
from . import etm_satelite_tela  # noqa: E402,F401  (a aba Satélite das ETMs, 02/12/2026)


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
