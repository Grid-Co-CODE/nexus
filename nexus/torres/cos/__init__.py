"""Torre COS: Mesa do operador: ver, informar o cliente e acionar o campo em minutos.

Ronda padronizada, Parede de eventos e Ocorrências leem o Andamento da Ronda COS (22/10/2026, nexus/cos/andamento.py;
os prazos das Ocorrências em nexus/cos/ocorrencias.py). Religamentos e Acionamentos (26/10/2026) também: as contas em
nexus/cos/religamentos.py e nexus/cos/acionamentos.py. A Passagem de turno (26/10/2026) grava no livro nexus_cos_turno
(nexus/cos/turno.py). OS em aberto (27/10/2026) é o Panorama da Ronda COS, pelo Andamento (os filtros e as contas em
nexus/cos/os_abertas.py). Normalizações (27/10/2026) lê a API de normalizações do Andamento, de minuto em minuto pelo
cursor (nexus/cos/normalizacoes.py). As outras telas caem no placeholder da casca. Para dar vida a uma tela, crie uma view com a
mesma rota (ela vence a genérica), por exemplo:

    @bp.route("/mesa")
    def mesa():
        return render_template("cos/mesa.html")
"""
import csv
import io
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from urllib.parse import urlencode

from flask import Response, abort, current_app, jsonify, make_response, redirect, render_template, request, session

from ...auth import setor_telas as ST
from ...cadastro import setor_ids as SID
from ...cos import acionamentos as AC
from ...cos import andamento as AND
from ...cos import desempenho as DE
from ...cos import fechamento as FE
from ...cos import ficha as FI
from ...cos import mesa as ME
from ...cos import mapa as MAPA
from ...cos import monitoramento as MO
from ...cos import normalizacoes as NO
from ...cos import ocorrencias as OC
from ...cos import ocorrencias_planilha as OP
from ...cos import os_abertas as OA
from ...cos import religamentos as RE
from ...cos import religamentos_pdf as RP
from ...cos import turno as TU
from ...pocket import frase, ocorrencias as PK
from ...prefixo import na_raiz
from ..modelo import Tela, Torre
from ..moldura import _de_outro_site, registrar_molduras

_log = logging.getLogger(__name__)

TORRE = Torre(
    id="cos",
    nome="COS",
    ordem=10,
    icone="broadcast",
    descricao="Mesa do operador: ver, informar o cliente e acionar o campo em minutos.",
    telas=[
        # Porta única (09/10/2026): o /cos da Plataforma de Performance (MTTA das OS), numa moldura do Nexus. A view sai do
        # mapa das telas da plataforma (nexus/performance/porta.py), pelo registrar_molduras abaixo.
        Tela("acompanhamento", "Acompanhamento COS",
             "As OS do COS estão sendo atendidas no prazo (MTTA)?",
             "Plataforma de Performance (/cos)"),
        # 05/11/2026: a Mesa do operador e o Desempenho da equipe (spec R04) leem o Andamento: a carteira de cada operador
        # da Ronda COS (sem e-mail: o HMAC com a chave do Nexus), a fotografia e o ciclo das ocorrências. Logo depois do
        # Acompanhamento, que segue sendo a 1ª tela pronta (o cartão do COS no Início).
        Tela("mesa", "Mesa do operador",
             "O que está aberto na minha mesa e o que falta avisar ao cliente?",
             "Andamento da Ronda COS (a carteira de cada operador, a fotografia e o ciclo das ocorrências)"),
        Tela("desempenho", "Desempenho da equipe",
             "As mesas estão dentro do MTTA e do aviso no prazo?",
             "Andamento da Ronda COS (o ciclo das ocorrências, com a hora em que o COS viu)"),
        # 09/11/2026 (o dono: "geração em kw ao vivo com a curva de cada usina atualizando constantemente, somente as que
        # tem logger e as que são sunop"): o cartão da tela de monitoramento da Ronda COS, pelo Andamento. Do setor COS sem
        # marca em Base → Acessos (Tela.do_setor), para os operadores a verem no dia em que ela entra.
        # 12/11/2026 (o dono, no protótipo do COS): o Console e a Conferência de OS da Ronda COS dentro do Nexus, numa
        # moldura (`cos/moldura_ronda.html`), pelo site dela em HTTPS (`AND.web_da_ronda`). O site sabe que está dentro do
        # Nexus: o tema dele, sem a barra lateral. O login é o da Ronda COS, na 1ª vez em cada navegador.
        Tela("console", "Console",
             "O que está aberto agora, e o que eu faço em cada ocorrência?",
             "Ronda COS (o Console, dentro do Nexus)", do_setor=SID.COS),
        Tela("conferencia-os", "Conferência de OS",
             "As OS do COS estão com a hora certa no Fracttal, e o que falta para finalizar?",
             "Ronda COS (a Conferência de OS, dentro do Nexus)", do_setor=SID.COS),
        # 07/12/2026 (sugestão do supervisor): a Validação das normalizações da Ronda COS, na mesma moldura. O card de
        # volta espera até 15 min pela validação e sai sozinho depois. O menu não tem contador: o número que espera fica
        # no topo da própria página.
        # 09/12/2026, o dono: "Liberar para o COS". Nasceu SEM do_setor (só da gestão, marcada à mão em Base → Acessos) e
        # não aparecia para o supervisor nem para os operadores; agora é do setor COS, como o Console e a Conferência. A
        # Ronda COS passou a aceitar gestão, operador e supervisor, o operador só com a carteira dele.
        Tela("validacao", "Validação",
             "Que normalizações esperam a validação do COS antes de o card de volta ir ao cliente?",
             "Ronda COS (a Validação das normalizações, dentro do Nexus)", do_setor=SID.COS),
        Tela("monitoramento", "Monitoramento",
             "Quanto cada usina com logger ou do SunOP está gerando agora, e como foi a curva do dia?",
             "Andamento da Ronda COS (o kW ao vivo do SCADA Grid e do SunOP, e a curva do dia)", do_setor=SID.COS),
        # As duas do Andamento (22/10/2026) vêm DEPOIS do Acompanhamento de propósito: o cartão do COS na página inicial
        # leva à primeira tela pronta, e o Acompanhamento (com a porta ligada) continua sendo ela. A Ronda e a Parede
        # contam como prontas mesmo antes de a fonte ser ligada no servidor (a conta de telas_com_conteudo é pela rota).
        # 22/10/2026: a ronda é a do Andamento da Ronda COS (a fotografia de hora em hora que vai ao cliente). As nove
        # verificações da spec R04 ainda não têm de onde ler: a pergunta diz o que a tela responde hoje.
        # 22/10/2026: as Ocorrências também vêm do Andamento (o ciclo de cada uma: quando cada etapa aconteceu); o prazo
        # da spec R04 e o veredito são daqui (nexus/cos/ocorrencias.py).
        # 12/11/2026, a reorganização do COS (o dono): a tela do prazo de cada etapa vira "Prazos da R04", e o nome
        # "Ocorrências" passa à lista das em andamento e das normalizadas (a tela `normalizacoes`). O id fica (o endereço,
        # os favoritos e as marcas de Base → Acessos são pelo id).
        Tela("ocorrencias", "Prazos da R04",
             "Cada ocorrência cumpriu as cinco etapas no prazo?",
             "Andamento da Ronda COS (registro, envios ao cliente, mudanças de estado)"),
        Tela("ronda", "Ronda padronizada",
             "A fotografia da hora saiu, e o que está aberto agora em cada usina?",
             "Andamento da Ronda COS (fotografia de hora em hora)"),
        Tela("eventos", "Parede de eventos",
             "O que aconteceu na frota nas últimas horas?",
             "Andamento da Ronda COS (eventos das ocorrências)"),
        # 26/10/2026: Religamentos e Acionamentos também leem o Andamento (o ciclo das ocorrências, com a tag da cabine e o
        # religamento de cada uma; e as UCs, os canais e os chamados à concessionária). Depois do Acompanhamento pelo
        # mesmo motivo da Ronda e da Parede. O "quem aciono" é do cadastro do Nexus (nexus/cos/acionamentos.py).
        Tela("religamentos", "Religamentos",
             "Onde o religamento remoto resolve e onde se repete na mesma cabine?",
             "Andamento da Ronda COS (as ocorrências de 30 dias, com o religamento e a cabine de cada uma)"),
        Tela("acionamentos", "Acionamentos e distribuidoras",
             "Quem aciono e qual o canal da distribuidora desta UF?",
             "Cadastro do Nexus (quem aciono) + Andamento da Ronda COS (UCs, canais e chamados à concessionária)"),
        # 26/10/2026: a passagem de turno da spec R12 ("sem registro, ela não aconteceu"), gravada no livro
        # nexus_cos_turno (nexus/cos/turno.py). Depois do Acompanhamento pelo mesmo motivo da Ronda e da Parede.
        Tela("turno", "Passagem de turno",
             "O que o próximo turno precisa saber e quem assumiu?",
             "Passagens registradas no Nexus + o que está aberto no Andamento da Ronda COS"),
        # 27/10/2026: o Panorama da Ronda COS (as OS abertas no Fracttal que o COS abriu), pelo Andamento; depois da
        # Passagem de turno, como o dono pediu.
        # 12/11/2026: sai do menu (o dono, na reorganização do COS) e abre por dentro da Ocorrências: o status da OS de
        # cada ocorrência já está lá; quem tinha a tela marcada continua vendo
        Tela("os-abertas", "OS em aberto",
             "Que OS o COS abriu e seguem abertas no Fracttal, e há quanto tempo?",
             "Andamento da Ronda COS (o Panorama das OS abertas no Fracttal)", dentro_de="normalizacoes"),
        # 27/10/2026 (Levi: "Gostaria de inserir no COS" a API de normalizações): a hora em que cada usina voltou, pela
        # Ronda COS, ao lado da OS que segue aberta no Fracttal. Depois das OS em aberto, que é o outro lado da mesma conta.
        # 12/11/2026 (o dono, no protótipo do COS: a tela unificada "segue o padrão da tela de Normalizações"): vira
        # "Ocorrências", com as em andamento no topo da mesma lista e o filtro Situação. O id fica.
        Tela("normalizacoes", "Ocorrências",
             "Quais ocorrências seguem em andamento, quando cada usina voltou, e a OS dela já fechou no Fracttal?",
             "Andamento da Ronda COS (as ocorrências abertas agora e as normalizações, com a hora da volta registrada "
             "pelo COS)",
             # do_cliente (22/12/2026, Levi: "Pode seguir com as ocorrências"): o cliente vê a versão dele, no mesmo
             # formato de linha (campo/versao_cliente.ocorrencias, cos/ocorrencias_cliente.html)
             do_cliente=True),
        # 29/12/2026 (Levi, cobrindo quem cuidava das correções): o que falta corrigir nas ocorrências antes de a
        # disponibilidade do mês congelar. A conta era um script no PC de uma pessoa; as regras em nexus/cos/fechamento.py.
        # SEM do_setor: nasce só da gestão (e de quem for marcado em Base → Acessos)
        Tela("fechamento", "Fechamento do mês",
             "O que falta corrigir nas ocorrências antes de o mês fechar?",
             "Andamento da Ronda COS (as normalizações e as abertas, com a hora, a parada e a causa de cada uma)"),
    ],
)
# A ordem do menu (12/11/2026, a reorganização do COS pelo dono): o que se usa no turno (Monitoramento, Passagem de turno,
# Ronda, Parede), a consulta (Ocorrências) e os indicadores (Mesa, Desempenho, Prazos da R04, Religamentos, Acionamentos).
# O Acompanhamento segue o 1º: o cartão do COS no Início leva à 1ª tela pronta, e é ele (`test_casca_inicio`).
_ORDEM_DO_MENU = ("acompanhamento", "console", "monitoramento", "conferencia-os", "validacao", "turno", "ronda", "eventos",
                  "normalizacoes", "fechamento", "mesa", "desempenho", "ocorrencias", "religamentos", "acionamentos", "os-abertas")
TORRE.telas.sort(key=lambda t: _ORDEM_DO_MENU.index(t.id) if t.id in _ORDEM_DO_MENU else len(_ORDEM_DO_MENU))

bp = TORRE.criar_blueprint(__name__)
registrar_molduras(bp, TORRE)
_AQUECIDO = {"feito": False}


@bp.before_request
def _aquecer_uma_vez():
    """No 1º pedido a uma tela do COS, as cópias das leituras do Andamento enchem por trás (`AND.aquecer`, 12/11/2026):
    a tela seguinte já abre com a cópia, sem esperar a Ronda COS. Uma vez por processo; no registro do blueprint não dá
    (lá a config dos testes ainda não tem o TESTING, e a thread subiria nos testes). Nos testes, `aquecer` não faz nada."""
    if not _AQUECIDO["feito"]:
        _AQUECIDO["feito"] = True
        AND.aquecer(current_app.config)

# A Parede mostra até 300 linhas: 7 dias de 3 clientes passam disso em dia agitado, e o filtro afunila.
LIMITE_EVENTOS = 300


def _url(**mudar) -> str:
    """O endereço desta tela com os filtros de agora, trocando só o que se pede (None tira o filtro; uma lista põe um
    valor por item). O filtro de vários valores (`cliente=A&cliente=B`, o Monitoramento desde 11/12/2026) atravessa
    inteiro: a versão de antes lia só o 1º valor de cada nome, e a pílula da situação perderia os outros clientes."""
    pares, trocados = [], set()

    def valores(k, v):
        return [(k, x) for x in (v if isinstance(v, (list, tuple)) else [v]) if x not in (None, "")]
    for k, v in request.args.items(multi=True):
        if not v:
            continue
        if k in mudar:
            if k not in trocados:            # o 1º valor marca o lugar dele, como o dicionário de antes fazia
                trocados.add(k)
                pares += valores(k, mudar[k])
        else:
            pares.append((k, v))
    for k, v in mudar.items():
        if k not in trocados:
            pares += valores(k, v)
    return "?" + urlencode(pares) if pares else "?"


def _lido(leituras) -> str:
    """A hora da leitura mais velha em uso, em Brasília (o servidor roda em UTC)."""
    lidos = [x.lido_em for x in leituras if x.lido_em]
    return datetime.fromtimestamp(min(lidos), AND._BRT).strftime("%H:%M") if lidos else ""


@bp.route("/ronda")
def ronda():
    """Ronda padronizada (22/10/2026, o dono: "o ANDAMENTO e o RONDA COS vão ser somente base de dados pra esse NEXUS"):
    a fotografia de hora em hora do Andamento, por cliente. A regra mora lá; aqui só se mostra (nexus/cos/andamento.py)."""
    cfg = current_app.config
    fonte = AND.fonte(cfg)
    clientes, erro_clientes = AND.clientes(cfg)
    cliente = request.args.get("cliente", "")
    if cliente not in clientes:
        cliente = clientes[0] if clientes else ""
    leitura = AND.ler(cfg, cliente) if cliente else AND.Leitura("", None, erro=erro_clientes or (
        "" if not fonte.ligada else "o Andamento não informou nenhum cliente"))
    if not fonte.ligada:
        leitura.erro = ""
    return render_template(
        "cos/ronda.html", torre=TORRE, tela=TORRE.tela("ronda"), ligada=fonte.ligada, clientes=clientes,
        cliente=cliente, leitura=leitura, r=AND.ronda(leitura), lido=_lido([leitura]), url=_url)


@bp.route("/eventos")
def eventos():
    """Parede de eventos (22/10/2026): os eventos das ocorrências de todos os clientes do Andamento (nova, atualizada,
    normalizada), do mais novo para o mais velho, em janelas de 8 h, 24 h e 7 dias."""
    cfg = current_app.config
    fonte = AND.fonte(cfg)
    clientes, erro_clientes = AND.clientes(cfg)
    cliente = request.args.get("cliente", "")
    if cliente not in clientes:
        cliente = ""
    leituras = [AND.ler(cfg, c) for c in clientes]
    agora = AND.agora()
    janela = request.args.get("janela", AND.JANELA_PADRAO)
    p = AND.eventos(leituras, agora, janela, cliente=cliente, problema=request.args.get("problema", ""),
                    situacao=request.args.get("situacao", ""))
    problemas = {}
    for lt in leituras:
        if lt.dados:
            problemas.update(AND.nomes_dos_problemas(lt.dados))
    erros = [(lt.cliente, lt.erro, lt.velha) for lt in leituras if lt.erro]
    return render_template(
        "cos/eventos.html", torre=TORRE, tela=TORRE.tela("eventos"), ligada=fonte.ligada, clientes=clientes,
        cliente=cliente, erro_clientes=erro_clientes if fonte.ligada else "", erros=erros, p=p, problemas=problemas,
        situacoes=AND.SITUACOES, janelas=AND.JANELAS, problema=request.args.get("problema", ""),
        situacao=request.args.get("situacao", ""), lido=_lido(leituras), url=_url, limite=LIMITE_EVENTOS)


@bp.route("/ocorrencias")
def ocorrencias():
    """Ocorrências (22/10/2026): o ciclo de cada ocorrência registrada no período — detectada, cliente informado, campo
    acionado, normalizada, encerrada — com o prazo da spec R04. Os fatos vêm do Andamento; o veredito, de
    nexus/cos/ocorrencias.py. Só lê: agir na ocorrência é na Ronda COS (o link de cada linha).

    11/11/2026 (pedido do COS): `?cliente=todos` junta os clientes numa tabela só, cada linha diz o que aconteceu
    (causa, ação, informe, descrição e notas, como na tela Normalizações) e `?formato=csv` baixa a lista com os filtros."""
    cfg = current_app.config
    fonte = AND.fonte(cfg)
    clientes, erro_clientes = AND.clientes(cfg)
    cliente = request.args.get("cliente", "")
    todos = cliente == OC.TODOS and len(clientes) > 1
    if not todos and cliente not in clientes:
        cliente = clientes[0] if clientes else ""
    dias = OC.dias_pedidos(request.args.get("dias"))
    if todos:
        # Uma leitura por cliente, cada uma com o próprio cache de 60 s (a mesma da aba de cada um), pedidas JUNTAS
        # (11/11/2026): uma depois da outra, a página esperava a soma das sete — a Thopen de 30 dias sozinha tem ~1 MB.
        with ThreadPoolExecutor(max_workers=min(8, len(clientes))) as ex:
            leituras = list(ex.map(lambda c: AND.ler_ocorrencias(cfg, c, dias), clientes))
        erros = [f"{x.cliente}: {x.erro}" for x in leituras if x.erro]
        leitura = AND.Leitura(OC.TODOS, None, erro="; ".join(erros), velha=any(x.velha for x in leituras))
    else:
        leitura = AND.Leitura("", None, erro=erro_clientes or (
            "" if not fonte.ligada else "o Andamento não informou nenhum cliente"))
        if cliente:
            leitura = AND.ler_ocorrencias(cfg, cliente, dias)
        leituras = [leitura]
    if not fonte.ligada:
        leitura.erro = ""
    situacao = request.args.get("situacao", "")
    if situacao not in OC.SITUACOES:
        situacao = ""
    # Os filtros da tela Normalizações (11/11/2026): falha, usina, criado por, técnico, status no Fracttal e a lupa.
    filtros = OC.filtros_pedidos(request.args)
    p = OC.painel(leituras if todos else leitura, AND.agora(), situacao, _console_no_nexus(cfg), filtros)
    if request.args.get("formato") == "csv":
        if not p:
            abort(404)
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";")
        w.writerow(OC.CSV_COLUNAS)
        w.writerows([[_celula_csv(v) for v in linha] for linha in OC.csv_linhas(p)])
        # com o BOM, o Excel abre os acentos certos (o mesmo da tela Normalizações)
        resp = Response(BOM + buf.getvalue(), mimetype="text/csv; charset=utf-8")
        nome = "todos" if todos else "".join(ch if ch.isalnum() else "-" for ch in cliente).strip("-").lower()
        resp.headers["Content-Disposition"] = f'attachment; filename="ocorrencias-{nome}-{dias}d.csv"'
        resp.headers["Cache-Control"] = "private, no-store"
        return resp
    if request.args.get("formato") == "xlsx":
        # O Excel (11/11/2026, o dono: "melhora a exportação do CSV, está muito feia") — nexus/cos/ocorrencias_planilha.py
        if not p:
            abort(404)
        nome = "todos" if todos else "".join(ch if ch.isalnum() else "-" for ch in cliente).strip("-").lower()
        resp = Response(OP.gerar(p, titulo="Ocorrências do COS", topo=_topo_da_planilha(p, todos, cliente, dias,
                                                                                         situacao, filtros)),
                        mimetype=OP.MIME)
        resp.headers["Content-Disposition"] = f'attachment; filename="ocorrencias-{nome}-{dias}d.xlsx"'
        resp.headers["Cache-Control"] = "private, no-store"
        return resp
    return render_template(
        "cos/ocorrencias.html", torre=TORRE, tela=TORRE.tela("ocorrencias"), ligada=fonte.ligada, clientes=clientes,
        cliente=OC.TODOS if todos else cliente, todos=todos, leitura=leitura, p=p, dias=dias,
        dias_opcoes=AND.DIAS_DAS_OCORRENCIAS, situacao=situacao, situacoes=OC.SITUACOES, etapas=OC.ETAPAS,
        prazos=OC.PRAZOS, lido=_lido(leituras), url=_url, o_que_aconteceu=OC.o_que_aconteceu,
        status_da_os=OC.status_da_os, filtros=filtros, status_filtro=OC.STATUS_FILTRO)


def _topo_da_planilha(p, todos: bool, cliente: str, dias: int, situacao: str, filtros: dict) -> list[str]:
    """As linhas de cima da planilha das Ocorrências: quando, o recorte (o mesmo da tela) e de onde os prazos contam."""
    rotulos = {"falha": "Falha", "usina": "Usina", "criado_por": "Criado por", "tecnico": "Técnico",
               "status": "Status Fracttal", "q": "Busca"}
    ativos = [f"{rotulos[k]}: {OC.STATUS_FILTRO.get(v, v) if k == 'status' else v}" for k, v in filtros.items() if v]
    if situacao:
        ativos.insert(0, f"Situação: {OC.SITUACOES[situacao]}")
    periodo = "último dia" if dias == 1 else f"últimos {dias} dias"
    return [
        f"Gerada em {AND.agora():%d/%m/%Y %H:%M} · {periodo}"
        + (f" (registradas desde {p.desde:%d/%m/%Y %H:%M})" if p.desde else ""),
        f"Cliente: {'todos os clientes' if todos else cliente}",
        "Filtros: " + (" · ".join(ativos) if ativos else "nenhum"),
        f"Os prazos contam do {OC.RELOGIO}. {len(p.itens)} ocorrência{'s' if len(p.itens) != 1 else ''}.",
    ]


@bp.route("/religamentos")
def religamentos():
    """Religamentos (26/10/2026): onde o religamento remoto resolve e onde se repete na mesma cabine. As ocorrências do
    período vêm do Andamento (a rota das Ocorrências, com a tag da cabine e o religamento de cada uma); o desfecho e a
    repetição são de nexus/cos/religamentos.py. Só lê."""
    cfg = current_app.config
    fonte = AND.fonte(cfg)
    clientes, erro_clientes = AND.clientes(cfg)
    cliente = request.args.get("cliente", "")
    if cliente not in clientes:
        cliente = clientes[0] if clientes else ""
    dias = RE.dias_pedidos(request.args.get("dias"))
    leitura = AND.ler_ocorrencias(cfg, cliente, dias) if cliente else AND.Leitura("", None, erro=erro_clientes or (
        "" if not fonte.ligada else "o Andamento não informou nenhum cliente"))
    if not fonte.ligada:
        leitura.erro = ""
    ver = request.args.get("ver", "repetem")
    if ver not in RE.VER:
        ver = "repetem"
    return render_template(
        "cos/religamentos.html", torre=TORRE, tela=TORRE.tela("religamentos"), ligada=fonte.ligada, clientes=clientes,
        cliente=cliente, leitura=leitura, p=RE.painel(leitura, ver), dias=dias, dias_opcoes=RE.DIAS_OPCOES, ver=ver,
        vers=RE.VER, desfechos=RE.DESFECHOS, repete=RE.REPETE_A_PARTIR, reincidente=RE.REINCIDENTE_A_PARTIR,
        lido=_lido([leitura]), url=_url, pdf=_pdf_da_tela(cliente))


def _pdf_da_tela(cliente: str) -> dict:
    """O formulário do relatório dos religamentos remotos com falha: o período padrão e o aviso da última tentativa."""
    hoje = AND.agora().date()
    desde, ate = RP.periodo_pedido(None, None, hoje)
    return {"desde": max(desde, RP.DESDE_O_CAMPO).isoformat(), "ate": ate.isoformat(), "min": RP.DESDE_O_CAMPO.isoformat(),
            "max": hoje.isoformat(), "dias_max": RP.DIAS_MAX,
            "falhou": request.args.get("pdf") == "falhou", "periodo_ruim": request.args.get("pdf") == "periodo"}


@bp.route("/religamentos/remotos.pdf")
def religamentos_remotos_pdf():
    """O relatório dos religamentos remotos que falharam ou não foram tentados, de um cliente num período (01/12/2026,
    o dono: "coloca uma opção de download desses relatorios por cliente no nexus"). A lista e os prints vêm do Andamento
    na hora (sem cópia); o PDF é de nexus/cos/religamentos_pdf.py. Só lê. O acesso é o da tela Religamentos (a sub-rota
    segue a marca da tela). Erro: volta à tela, com o aviso."""
    cfg = current_app.config
    if not AND.fonte(cfg).ligada:
        abort(404)
    clientes, _erro = AND.clientes(cfg)
    cliente = request.args.get("cliente", "")
    if cliente not in clientes:
        abort(404)
    voltar = na_raiz("/t/cos/religamentos") + "?" + urlencode({"cliente": cliente})
    periodo = RP.periodo_pedido(request.args.get("desde") or None, request.args.get("ate") or None, AND.agora().date())
    if not periodo:
        return redirect(voltar + "&pdf=periodo#relatorio")
    desde, ate = periodo
    try:
        dados = AND.ler_religamentos_remotos(cfg, cliente, desde.isoformat(), ate.isoformat())
        ids = [p.get("id") for r in dados["religamentos"] for p in (r.get("prints") or []) if isinstance(p, dict)]
        prints = AND.ler_prints_dos_religamentos(cfg, cliente, ids)
    except AND.FonteErro as ex:
        _log.warning("relatório dos religamentos remotos de %s: %s", cliente, ex)
        return redirect(voltar + "&pdf=falhou#relatorio")
    resp = Response(RP.montar(dados, prints, AND.agora()), mimetype="application/pdf")
    resp.headers["Content-Disposition"] = f'attachment; filename="{RP.nome_do_arquivo(cliente, desde, ate)}"'
    resp.headers["Cache-Control"] = "private, no-store"
    return resp


@bp.route("/acionamentos")
def acionamentos():
    """Acionamentos e distribuidoras (26/10/2026): quem aciono e qual o canal da distribuidora desta UF. Quem aciono é do
    cadastro do Nexus (o contato decifrado só para a tela); a UC, o canal e os chamados à concessionária, do Andamento
    (nexus/cos/acionamentos.py). Só lê."""
    cfg = current_app.config
    fonte = AND.fonte(cfg)
    clientes, erro_clientes = AND.clientes(cfg)
    leituras = [AND.ler_distribuidoras(cfg, c) for c in clientes] if fonte.ligada else []
    cliente, uf = request.args.get("cliente", ""), request.args.get("uf", "")
    busca = " ".join((request.args.get("q") or "").split())[:80]
    chave = cfg.get("NEXUS_CHAVE_CADASTRO")
    try:
        from ...cadastro.cifra import Cofre
        from ...campo import visao
        p, erro_cadastro = AC.painel(visao._Base(), Cofre(chave) if chave else None, leituras, AND.agora(), cliente, uf,
                                     busca), ""
    except Exception as e:      # noqa: BLE001 — cadastro fora: a tela diz, sem lista pela metade
        _log.exception("Acionamentos: o cadastro não foi lido")
        p, erro_cadastro = None, f"Não consegui ler o cadastro do Nexus ({type(e).__name__})"
    return render_template(
        "cos/acionamentos.html", torre=TORRE, tela=TORRE.tela("acionamentos"), ligada=fonte.ligada, p=p,
        erro_cadastro=erro_cadastro, erro_clientes=erro_clientes if fonte.ligada else "", cliente=cliente, uf=uf,
        busca=busca, com_chave=bool(chave), confianca=AC.CONFIANCA, lido=_lido(leituras), url=_url)


# ── Passagem de turno (26/10/2026) ───────────────────────────────────────────────────────────────────────────────────
_TURNO_AVISO = "cos_turno_aviso"


def _aberto_agora(cfg) -> dict | None:
    """O que está aberto no Andamento agora, por cliente (a cópia de 30 s de cada um); None sem a fonte ligada."""
    if not AND.fonte(cfg).ligada:
        return None
    clientes, erro = AND.clientes(cfg)
    a = TU.aberto_no_andamento([AND.ler(cfg, c) for c in clientes])
    a["erro_clientes"] = erro
    return a


def _turno(erro: str = "", texto: str = "", status: int = 200):
    """A tela: o turno em curso, o formulário de quem sai, a troca que quem entra assume e o histórico de 7 dias. Na
    recusa volta com o motivo e o texto digitado (o texto não cabe no cookie da sessão)."""
    cfg = current_app.config
    usuario = session.get("usuario")
    eu = TU.codigo(usuario) if usuario else None
    try:
        p, erro_livro = TU.painel(AND.agora(), eu=eu), ""
    except Exception as e:      # noqa: BLE001 — banco fora: a tela diz, sem um histórico de "sem registro" falso
        _log.exception("Passagem de turno: o livro não foi lido")
        p, erro_livro = None, f"Não consegui ler as passagens no banco ({type(e).__name__})"
    return render_template(
        "cos/turno.html", torre=TORRE, tela=TORRE.tela("turno"), p=p, erro_livro=erro_livro,
        aberto=_aberto_agora(cfg), com_login=bool((usuario or {}).get("email")), aviso=session.pop(_TURNO_AVISO, None), erro=erro, texto=texto,
        tolerancia=TU.TOLERANCIA_MIN, turnos=TU.TURNOS, texto_max=TU.TEXTO_MAX, situacoes=TU.SITUACOES), status


@bp.route("/turno")
def turno():
    """Passagem de turno (R12: "a passagem é registrada no sistema; sem registro, ela não aconteceu"): quem sai escreve o
    que o próximo turno precisa saber, quem entra diz que assumiu, e as trocas de 7 dias ficam com a situação de cada
    uma. Grava no livro nexus_cos_turno (nexus/cos/turno.py)."""
    return _turno()


@bp.route("/turno/passar", methods=["POST"])
def turno_passar():
    if _de_outro_site():
        abort(403)
    texto = request.form.get("texto") or ""
    a = _aberto_agora(current_app.config) or {}
    try:
        nova = TU.passar(session.get("usuario"), texto, AND.agora(), a.get("abertas"), a.get("criticas"))
    except TU.Recusada as e:
        return _turno(erro=str(e), texto=texto, status=422)
    except Exception as e:      # noqa: BLE001 — banco fora: o texto digitado não se perde
        _log.exception("Passagem de turno: a passagem não gravou")
        return _turno(erro=f"Não consegui gravar no banco ({type(e).__name__}). Tente de novo em instantes.",
                      texto=texto, status=503)
    troca = TU._brt(datetime.fromisoformat(nova["troca_em"]))
    session[_TURNO_AVISO] = (f"Passagem registrada na troca de {troca.strftime('%d/%m')} às {troca.strftime('%H:%M')} "
                             f"({TU.rotulo_da_troca(troca)})")
    return redirect(na_raiz("/t/cos/turno"), code=303)


@bp.route("/turno/assumir", methods=["POST"])
def turno_assumir():
    if _de_outro_site():
        abort(403)
    try:
        troca = TU._brt(datetime.fromisoformat(request.form.get("troca") or ""))
    except ValueError:
        abort(400)
    try:
        TU.assumir(session.get("usuario"), troca, AND.agora())
    except TU.Recusada as e:
        return _turno(erro=str(e), status=422)
    except Exception as e:      # noqa: BLE001 — banco fora: a tela diz, nada mudou
        _log.exception("Passagem de turno: o assumir não gravou")
        return _turno(erro=f"Não consegui gravar no banco ({type(e).__name__}). Tente de novo em instantes.",
                      status=503)
    session[_TURNO_AVISO] = f"Você assumiu o turno ({TU.rotulo_da_troca(troca)} das {troca.strftime('%H:%M')})"
    return redirect(na_raiz("/t/cos/turno"), code=303)


# ── OS em aberto (27/10/2026) ─────────────────────────────────────────────────────────────────────────────────────────
@bp.route("/os-abertas")
def os_abertas():
    """OS em aberto: o Panorama da Ronda COS, as OS abertas no Fracttal que o COS abriu, a mais antiga primeiro. O que
    entra, a situação e o alerta vêm do Andamento; os filtros e as contas, de nexus/cos/os_abertas.py. Só lê: a OS abre
    no card do Fracttal, com o login de quem clica."""
    cfg = current_app.config
    fonte = AND.fonte(cfg)
    leitura = AND.ler_os_abertas(cfg) if fonte.ligada else AND.Leitura("", None)
    a = request.args
    situacao = OA.situacao_pedida(a.get("situacao"))
    faixa = a.get("faixa", "") if a.get("faixa") in OA.FAIXAS else ""
    sem_registro = a.get("sem_registro") == "1"
    busca = " ".join((a.get("q") or "").split())[:OA.BUSCA_MAX]
    cliente, tipo = a.get("cliente", ""), a.get("tipo", "")
    p = OA.painel(leitura, AND.agora(), situacao, cliente, tipo, faixa, sem_registro, busca)
    return render_template(
        "cos/os_abertas.html", torre=TORRE, tela=TORRE.tela("os-abertas"), ligada=fonte.ligada, leitura=leitura, p=p,
        situacao=situacao, cliente=cliente, tipo=tipo, faixa=faixa, sem_registro=sem_registro, busca=busca,
        situacoes=OA.SITUACOES, faixas=OA.FAIXAS, lido=_lido([leitura]), url=_url)


# ── Normalizações (27/10/2026) ────────────────────────────────────────────────────────────────────────────────────────
# O BOM do UTF-8 na frente do CSV: com ele, o Excel abre os acentos certos (escrito pelo código, e não como o caractere
# invisível no meio do texto, que um editor pode perder sem ninguém ver).
BOM = "\ufeff"


def _celula_csv(v):
    """O texto que o Excel leria como fórmula (=, +, -, @ no começo) vai com um apóstrofo na frente."""
    t = "" if v is None else str(v)
    return "'" + t if t[:1] in ("=", "+", "-", "@") else t


def _andamento_cos(cfg, agora, leitura=None):
    """As ocorrências em andamento de todos os clientes, para a tela Ocorrências: a fotografia de cada um (o que está aberto
    agora, de qualquer data), o ciclo de 7 dias (o detalhe: início, tipo, proteções, notas, quem abriu a OS) e o Panorama
    das OS abertas (o status no Fracttal). → (itens, leituras, erros). O cliente cuja fotografia não veio fica fora e é
    dito na tela; sem o ciclo ou o Panorama a linha só perde o detalhe. As leituras são as cópias das outras telas do COS
    (a fotografia é a da Ronda, o ciclo o da Prazos da R04), então abrir esta tela quase nunca vai à Ronda COS.
    `leitura`: a das normalizações (30/11/2026): as abertas da operação assistida vêm das abertas dela, porque a
    fotografia não as traz."""
    lista, erro_clientes = AND.clientes(cfg)
    fotos = [(c, AND.ler(cfg, c)) for c in lista]
    ciclos = [AND.ler_ocorrencias(cfg, c, 7) for c in lista]
    panorama = AND.ler_os_abertas(cfg)
    ocorrencias = {str(o.get("registro")): o for x in ciclos if x.dados for o in x.dados.get("ocorrencias") or []
                   if isinstance(o, dict)}
    abertas_api = ((leitura.dados or {}).get("abertas") if leitura is not None else None) or []
    itens = NO.andamento([(c, x.dados) for c, x in fotos if x.dados], ocorrencias, panorama.dados, agora, abertas_api)
    erros = ([f"a lista de clientes: {erro_clientes}"] if erro_clientes else [])
    erros += [f"{c}: {x.erro}" for c, x in fotos if x.erro and not x.dados]
    return itens, [x for _c, x in fotos] + ciclos + [panorama], erros


def ocorrencias_do_cliente(cfg, agora, chave) -> dict | None:
    """As ocorrências das usinas do cliente da sessão no mês `chave` (AAAA-MM), com as em andamento quando é o mês corrente: a
    conta da tela, que o Início do cliente usa para o número do cartão (`campo/inicio_cliente.py`). None sem a leitura."""
    from ...campo import chamados_do_cliente as CDC
    from ...campo import versao_cliente as VCL
    from ...campo import visao
    leitura = NO.ler(cfg, agora)
    andamento, falta = None, False
    if chave == NO.meses(agora)[0][0]:
        andamento, _l, erros = _andamento_cos(cfg, agora, leitura)
        falta = bool(erros)
    p = NO.painel(leitura, agora, chave, andamento=andamento)
    if not p:
        return None
    b = visao._Base()
    nomes = {uid: str(u.get("nome") or "") for uid, u in b.por_id.items()}
    minhas = ST.usinas_do_cliente() or set()
    usina_de, ligadas = VCL.usina_do_cos(b, CDC._catalogo())
    todas = [*(andamento or ()), *(i for k in ("itens", "abertas") for i in (leitura.dados or {}).get(k) or ())]
    if not p.carregando and not any(u in minhas for i in todas for u in VCL._usinas_da_ocorrencia(i, usina_de)):
        # o COS nunca registrou nada deste cliente (27/12/2026): achar a usina no Fracttal não quer dizer que o COS a acompanha,
        # e a tela dizia "nenhuma ocorrência" a quem ele não atende. Só fica a que tem o código no cadastro
        ligadas = {uid for uid in minhas if usina_de((b.por_id.get(uid) or {}).get("codigo")) == uid}
    return {"r": VCL.ocorrencias(p.itens, usina_de, minhas, nomes), "falta": falta, "carregando": p.carregando, "b": b,
            "nomes": nomes, "minhas": minhas, "usina_de": usina_de, "leitura": leitura,
            # a usina que o COS não tem como ligar não é "sem ocorrência": sai dita pelo nome
            "sem_leitura": sorted(nomes.get(uid, "") for uid in minhas - ligadas)}


def _ocorrencias_do_cliente():
    """As Ocorrências na versão do cliente (22/12/2026, Levi: "Pode seguir com as ocorrências"): as usinas dele, no mês do
    topo, no mesmo formato de linha (`campo.versao_cliente.ocorrencias`), com o gráfico da disponibilidade que sai delas
    (`campo.disponibilidade_cliente`). Do endereço só valem os filtros desta tela, sempre dentro das usinas dele, e o
    `?formato=xlsx` com eles; o CSV da Grid, que leva os nomes, não. O aviso não diz qual fonte falhou, porque o texto dela
    traz o nome de outros clientes."""
    from ...campo import cliente_relatorio as CR
    from ...campo import disponibilidade_cliente as DC
    from ...campo import versao_cliente as VCL
    cfg, agora, mes = current_app.config, AND.agora(), ST.mes_do_cliente()
    fonte, chave = AND.fonte(cfg), f"{mes:%Y-%m}"
    antes = chave not in {m[0] for m in NO.meses(agora)}
    r, falta, carregando, sem_leitura, minhas = None, False, False, [], set()
    disp, emitido, nomes = None, False, {}
    cliente = str((session.get("modo_cliente") or session.get("usuario") or {}).get("nome") or "")
    if fonte.ligada and not antes:
        try:
            d = ocorrencias_do_cliente(cfg, agora, chave)
            if d:
                r, falta, carregando, sem_leitura = d["r"], d["falta"], d["carregando"], d["sem_leitura"]
                b, nomes, minhas, usina_de, leitura = d["b"], d["nomes"], d["minhas"], d["usina_de"], d["leitura"]
        except Exception as e:      # noqa: BLE001 — a tela abre com o aviso, como as outras do cliente
            _log.warning("Ocorrências do cliente: não consegui montar (%s)", type(e).__name__)
            r = None
        if r:
            try:
                nome = b.nome_cliente.get(ST.cliente_da_sessao()) or cliente
                disp = DC.das_ocorrencias(leitura.dados, b, usina_de, minhas, mes, agora.astimezone(AND._BRT), nome)
                emitido = bool(DC.emitidas(cfg, minhas, mes))
            except Exception as e:      # noqa: BLE001 — sem a conta, a lista continua
                _log.warning("Disponibilidade das ocorrências: não consegui montar (%s)", type(e).__name__)
    pedido = {k: request.args.getlist(k) for k, *_ in VCL.FILTROS_OCORRENCIAS}
    dia, busca = str(request.args.get("dia") or "")[:10], str(request.args.get("q") or "")[:NO.BUSCA_MAX]
    if request.args.get("formato") == "xlsx":
        if not r:
            abort(503)
        alvo = {"cliente": cliente, "linhas": VCL.filtrar_ocorrencias(r["linhas"], pedido, dia, busca), "disp": disp,
                "usinas": {int(u) for u in pedido["usina"] if u.isdigit()}, "nomes": nomes}
        return CR.resposta("ocorrencias", alvo, "xlsx", mes_nome=ST.nome_do_mes(mes))
    return render_template("cos/ocorrencias_cliente.html", torre=TORRE, tela=TORRE.tela("normalizacoes"), r=r,
                           filtros=VCL.FILTROS_OCORRENCIAS, pedido=pedido, dia=dia, busca=busca,
                           opcoes=VCL.opcoes_das_ocorrencias(r["linhas"], nomes, disp["usinas"] if disp else ()) if r else {},
                           chaves=VCL.chaves_da_ocorrencia, texto_da_busca=VCL.busca_da_ocorrencia,
                           grafico=DC.para_o_grafico(disp, nomes, mes) if disp else None, emitido=emitido,
                           disp_mes=DC.media(disp)[1] if disp else None,
                           assistidas=sorted(nomes.get(u) or "" for u in disp["assistidas"]) if disp else [],
                           janela=DC.janela_txt(disp["janela"]) if disp else "", 
                           sem_peso=disp["sem_peso"] if disp and session.get("via") != "cliente" else 0,
                           antes=antes, falta=falta, carregando=carregando, sem_leitura=sem_leitura, n_usinas=len(minhas),
                           mes_nome=ST.nome_do_mes(mes), inicio=ST.nome_do_mes(datetime(*NO.PRIMEIRO_MES, 1)))


@bp.route("/normalizacoes")
def normalizacoes():
    """Ocorrências (até 12/11/2026, Normalizações): no mês corrente, as em andamento no topo e as normalizadas do mês, com o
    filtro Situação; nos meses de antes, só as normalizadas (o mês é o da volta). A hora em que cada usina voltou,
    registrada pelo COS, e se a OS segue aberta no Fracttal. As normalizações vêm do Andamento (guardadas em memória pelo
    cursor, nexus/cos/normalizacoes.py); os filtros e as contas são daqui. Só lê: a OS abre no card do Fracttal.
    `?formato=csv` baixa a lista com os filtros."""
    if ST.visao_de_cliente():
        return _ocorrencias_do_cliente()
    cfg = current_app.config
    fonte = AND.fonte(cfg)
    agora = AND.agora()
    leitura = NO.ler(cfg, agora) if fonte.ligada else AND.Leitura("", None)
    a = request.args
    mes = NO.mes_pedido(a.get("mes"), agora)
    status = a.get("status", "") if a.get("status") in NO.STATUS_FILTRO else ""
    situacao = a.get("situacao", "") if a.get("situacao") in NO.SITUACAO_FILTRO else ""
    cliente, usina = a.get("cliente", ""), a.get("usina", "")
    operador, tecnico, falha = a.get("criado_por", ""), a.get("tecnico", ""), a.get("falha", "")
    busca = " ".join((a.get("q") or "").split())[:NO.BUSCA_MAX]
    andamento, lidas_andamento, erros_andamento = None, [], []
    if fonte.ligada and mes == NO.meses(agora)[0][0]:
        andamento, lidas_andamento, erros_andamento = _andamento_cos(cfg, agora, leitura)
    p = NO.painel(leitura, agora, mes, cliente, usina, status, busca, operador, tecnico, falha, situacao, andamento)
    if a.get("formato") == "csv":
        if not p:
            abort(404)
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";")
        w.writerow(NO.CSV_COLUNAS)
        w.writerows([[_celula_csv(v) for v in linha] for linha in NO.csv_linhas(p)])
        # com o BOM, o Excel abre os acentos certos
        resp = Response(BOM + buf.getvalue(), mimetype="text/csv; charset=utf-8")
        resp.headers["Content-Disposition"] = f'attachment; filename="ocorrencias-{mes}.csv"'
        resp.headers["Cache-Control"] = "private, no-store"
        return resp
    return render_template(
        "cos/normalizacoes.html", torre=TORRE, tela=TORRE.tela("normalizacoes"), ligada=fonte.ligada, leitura=leitura,
        p=p, mes=mes, meses=NO.meses(agora), cliente=cliente, usina=usina, status=status, busca=busca,
        operador=operador, tecnico=tecnico, falha=falha, situacao=situacao, situacao_filtro=NO.SITUACAO_FILTRO,
        erros_andamento=erros_andamento, status_filtro=NO.STATUS_FILTRO, lido=_lido([leitura, *lidas_andamento]),
        url=_url)


# ── Fechamento do mês (29/12/2026) ───────────────────────────────────────────────────────────────────────────────────
def _abrir_no_console(cfg):
    """registro -> o endereço da ocorrência no Console (abre a de qualquer idade, mesmo sem OS); vazio sem o Console."""
    base = _console_no_nexus(cfg)
    return lambda registro: base + "?" + urlencode({"registro": registro}) if base else ""


@bp.route("/fechamento")
def fechamento():
    """Fechamento do mês: as ocorrências do mês com algo a corrigir (aberta, sem a hora da volta, sem dizer se parou, sem
    causa, horário a conferir), do que pesa mais. Lê a memória da tela Ocorrências (`NO.ler`); as regras em
    nexus/cos/fechamento.py. Só lê: a correção é no Console. `?formato=csv` baixa a lista com os filtros."""
    cfg, a = current_app.config, request.args
    fonte, agora = AND.fonte(cfg), AND.agora()
    leitura = NO.ler(cfg, agora) if fonte.ligada else AND.Leitura("", None)
    mes = FE.mes_pedido(a.get("mes"), agora)
    dia = FE.dia_pedido(a.get("dia"), mes)
    cliente, usina = (a.get("cliente") or FE.CLIENTE_PADRAO).strip(), a.get("usina", "")
    falta, todas = a.get("falta", "") if a.get("falta") in FE.LISTAS else "", a.get("ver") == "todas"
    busca = " ".join((a.get("q") or "").split())[:FE.BUSCA_MAX]
    p = FE.painel(leitura, agora, mes, cliente, usina, dia, falta, todas, busca)
    if a.get("formato") == "csv":
        if not p:
            abort(404)
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";")
        w.writerow(FE.CSV_COLUNAS)
        w.writerows([[_celula_csv(v) for v in linha] for linha in FE.csv_linhas(p)])
        resp = Response(BOM + buf.getvalue(), mimetype="text/csv; charset=utf-8")
        resp.headers["Content-Disposition"] = f'attachment; filename="fechamento-{mes}.csv"'
        resp.headers["Cache-Control"] = "private, no-store"
        return resp
    fecha = FE.fecha_em(mes) if FE.eh_thopen(cliente) else None
    return render_template(
        "cos/fechamento.html", torre=TORRE, tela=TORRE.tela("fechamento"), ligada=fonte.ligada, leitura=leitura, p=p,
        mes=mes, opcoes_mes=[(m[0], m[1]) for m in NO.meses(agora)], dia=dia.isoformat() if dia else "",
        dias=FE.dias_do_mes(mes, agora), cliente=cliente, opcoes_cliente=FE.opcoes_de_cliente(p, cliente), usina=usina,
        opcoes_usina=[(u, u) for u in p.usinas] if p else [], falta=falta, todas=todas, busca=busca,
        opcoes_falta=[(k, v[0]) for k, v in FE.LISTAS.items()],
        cliente_padrao=FE.CLIENTE_PADRAO, mes_padrao=FE.mes_padrao(agora), motivos=FE.motivos, conta_txt=FE.CONTA_TXT,
        fecha=fecha, ultimo_dia=fecha - timedelta(days=1) if fecha else None,
        fechado=bool(fecha and agora.date() >= fecha), duracao=NO.duracao, lido=_lido([leitura]), url=_url)


@bp.route("/fechamento/ficha")
def fechamento_ficha():
    """A ficha de uma ocorrência (`?registro=`), para a gaveta da tela: o que falta, como se corrige e o link do Console."""
    cfg, agora = current_app.config, AND.agora()
    leitura = NO.ler(cfg, agora) if AND.fonte(cfg).ligada else None
    i = FE.ficha(leitura, agora, (request.args.get("registro") or "").strip()[:80])
    if not i:
        return jsonify(erro="Esta ocorrência não está mais na leitura da Ronda COS. Atualize a tela."), 404
    resp = jsonify(html=render_template("cos/_fechamento_ficha.html", i=i, fazer=FE.o_que_fazer(i), duracao=NO.duracao,
                                        conta_txt=FE.CONTA_TXT, nome_da_os=FE.nome_da_os, abrir=_abrir_no_console(cfg)))
    resp.headers["Cache-Control"] = "private, no-store"
    return resp


# ── Nexus Pocket: as Ocorrências no celular (27/12/2026) ─────────────────────────────────────────────────────────────
# Debaixo de /t/cos/normalizacoes/: o portão dá a quem tem a tela Ocorrências, e recusa o cliente e o técnico.
def _ligar_as_usinas():
    """(usinas_de(item) -> [usina_id], {usina_id: nome}, {as que o COS consegue ligar}, aviso): a ligação da versão do
    cliente (`versao_cliente.usina_do_cos`). Sem o cadastro a lista segue, com o nome que o COS escreveu."""
    from ...campo import chamados_do_cliente as CDC
    from ...campo import versao_cliente as VCL
    from ...campo import visao
    try:
        b = visao._Base()
        usina_de, ligadas = VCL.usina_do_cos(b, CDC._catalogo())
        nomes = {uid: str(u.get("nome") or "").strip() for uid, u in b.por_id.items()}
    except Exception as e:      # noqa: BLE001 — o cadastro fora não derruba a lista
        _log.warning("Ocorrências do Pocket: não consegui ligar as usinas (%s)", type(e).__name__)
        return (lambda i: []), {}, set(), "Não foi possível ler o cadastro das usinas agora."
    return (lambda i: sorted({u for u in VCL._usinas_da_ocorrencia(i, usina_de) if u})), nomes, ligadas, ""


def _ler_para_o_pocket(cfg, agora) -> dict:
    """As leituras da tela Ocorrências, com o que o celular precisa saber delas (o que veio e a idade da mais velha)."""
    leitura = NO.ler(cfg, agora)
    # a `leitura` vai junto: sem ela, a ocorrência aberta da operação assistida não entra
    andamento, leituras, erros = _andamento_cos(cfg, agora, leitura)
    todas, fotos = [leitura, *leituras], [x.dados for x in leituras[:(len(leituras) - 1) // 2] if x.dados]
    lidas = [x.lido_em for x in todas if x.lido_em]
    return {"leitura": leitura, "andamento": andamento, "fotos": fotos, "panorama": bool(leituras and leituras[-1].dados),
            "erros": erros, "lido": _lido(todas), "idade_s": max(0, int(agora.timestamp() - min(lidas))) if lidas else None,
            "carregando": bool((leitura.dados or {}).get("carregando"))}


SEM_COS = "A leitura do COS ainda não está ligada neste servidor."


@bp.route("/normalizacoes/pocket")
def ocorrencias_do_pocket():
    """As Ocorrências para o Nexus Pocket: `?usina=<usina_id>`, `?mes=AAAA-MM` (só as normalizadas) e `?pagina=` (até ela). Só lê."""
    if ST.visao_de_cliente():
        abort(403)
    if not (request.args.get("usina") or "0").isdigit():
        abort(400)                                      # senão a resposta seria a de todas as usinas, como se fosse a dela
    cfg, agora = current_app.config, AND.agora()
    if not AND.fonte(cfg).ligada:
        return _do_andamento(200, {"ligada": False, "avisos": [SEM_COS]})
    x = _ler_para_o_pocket(cfg, agora)
    leitura, fotos, erros = x["leitura"], x["fotos"], x["erros"]
    usinas_de, nomes, ligadas, aviso = _ligar_as_usinas()
    usina, mes = request.args.get("usina", type=int), NO.mes_pedido(request.args.get("mes"), agora)
    corpo = PK.lista(leitura, x["andamento"], agora, usinas_de, nomes, usina, mes,
                     request.args.get("pagina", 1, type=int), x["panorama"])
    A, N = corpo["andamento"], corpo["normalizadas"]
    # a usina que nenhuma fotografia trouxe não é "sem ocorrência": é "sem leitura" (a régua de Comando › Usinas). A da
    # operação assistida nunca vem na fotografia: as abertas dela chegam pela leitura das normalizações
    A["lida"] = bool(fotos) and (usina is None or A["total"] > 0 or any(
        usina in usinas_de({"usina_codigo": u.get("codigo")}) for d in fotos for u in d.get("usinas") or [])
        or not x["carregando"] and any(n.get("fora_do_escopo_oem") and usina in usinas_de(n)
                                       for n in (leitura.dados or {}).get("itens") or []))
    A["parcial"] = bool(erros) and usina is None        # falta a fotografia de um cliente: a contagem de todas é pela metade
    # na 1ª carga depois do reinício chegam as mais antigas antes: o mês vazio ainda não quer dizer nada. Nem o da usina que o
    # COS nunca registrou e que nenhuma fotografia trouxe: pode ser de um cliente que ele não atende
    N["lida"] = leitura.dados is not None and (N["total"] > 0 or not x["carregando"] and (usina is None or usina in ligadas and (
        A["lida"] or any(usina in usinas_de(n) for n in leitura.dados.get("itens") or []))))
    avisos = [aviso] if aviso else []
    if leitura.erro:
        avisos.append(frase(leitura.erro)
                      + (f" As normalizadas são as lidas até as {x['lido']}." if leitura.velha else ""))
    if x["carregando"]:
        avisos.append("Carregando o histórico: já chegaram as mais antigas, faltam as mais novas.")
    if not fotos:
        avisos.append("Não foi possível ler as ocorrências em andamento agora.")
    elif erros:
        avisos.append(frase("Faltam as em andamento de parte dos clientes: " + "; ".join(erros)))
    return _do_andamento(200, {
        "ligada": True, "lido": x["lido"], "idade_s": x["idade_s"], "carregando": x["carregando"], "avisos": avisos,
        "usina": usina, "usina_nome": nomes.get(usina, "") if usina else "",
        "mes": mes, "mes_nome": next(m[1] for m in NO.meses(agora) if m[0] == mes), **corpo})


@bp.route("/normalizacoes/pocket/<registro>")
def ocorrencia_do_pocket(registro):
    """A ficha de uma ocorrência, pelo `registro` da Ronda COS. Leva os dois nomes e o texto livre do turno: só na tela."""
    if ST.visao_de_cliente():
        abort(403)
    cfg, agora = current_app.config, AND.agora()
    if not AND.fonte(cfg).ligada:
        return _do_andamento(503, {"erro": SEM_COS})
    x = _ler_para_o_pocket(cfg, agora)
    i = PK.achar(registro, x["leitura"], x["andamento"], agora)
    if not i:
        falta = not x["fotos"] or x["erros"] or not x["leitura"].dados or x["carregando"]
        return _do_andamento(503 if falta else 404, {
            "erro": "Não foi possível ler esta ocorrência agora." if falta else "Esta ocorrência não está mais na lista do COS."})
    usinas_de, nomes, _ligadas, _aviso = _ligar_as_usinas()
    return _do_andamento(200, {"lido": x["lido"], "ficha": PK.ficha(i, usinas_de(i), nomes, x["panorama"])})


# ── Mesa do operador e Desempenho da equipe (05/11/2026) ─────────────────────────────────────────────────────────────
def _carteiras(cfg, fonte):
    return AND.ler_carteiras(cfg) if fonte.ligada else AND.Leitura("", None)


@bp.route("/mesa")
def mesa():
    """Mesa do operador (spec R04: "cada operador tem uma carteira de clientes, e o líder enxerga todas"): o que está
    aberto nos clientes da carteira de quem entrou (a da Ronda COS, pelo HMAC do e-mail) e o que falta avisar ao cliente
    ou acionar o campo, com os prazos da tela Ocorrências. Sem carteira, todas as mesas. Só lê (nexus/cos/mesa.py)."""
    cfg = current_app.config
    fonte = AND.fonte(cfg)
    clientes, erro_clientes = AND.clientes(cfg)
    carteiras = _carteiras(cfg, fonte)
    email = (session.get("usuario") or {}).get("email") or ""
    m = ME.escolher(email, fonte.chave, carteiras, clientes, request.args.get("mesa", ""))
    fotos = [AND.ler(cfg, c) for c in m.clientes] if fonte.ligada else []
    ciclos = [AND.ler_ocorrencias(cfg, c, ME.DIAS_DA_MESA) for c in m.clientes] if fonte.ligada else []
    p = ME.painel(fotos, ciclos, AND.agora(), _console_no_nexus(cfg)) if fonte.ligada and m.clientes else None
    return render_template(
        "cos/mesa.html", torre=TORRE, tela=TORRE.tela("mesa"), ligada=fonte.ligada, mesa=m, p=p,
        erro_clientes=erro_clientes if fonte.ligada else "", ver=request.args.get("mesa", ""), prazos=OC.PRAZOS,
        dias=ME.DIAS_DA_MESA,
        lido=_lido(fotos + ciclos), url=_url)


@bp.route("/desempenho")
def desempenho():
    """Desempenho da equipe (spec R04: "MTTA, informado no prazo e religamento remoto"): por cliente e por turno, sem
    nome de operador, e as mesas como os conjuntos de clientes das carteiras. MTTA até a hora em que o COS viu. Só lê
    (nexus/cos/desempenho.py)."""
    cfg = current_app.config
    fonte = AND.fonte(cfg)
    clientes, erro_clientes = AND.clientes(cfg)
    dias = DE.dias_pedidos(request.args.get("dias"))
    leituras = [AND.ler_ocorrencias(cfg, c, dias) for c in clientes] if fonte.ligada else []
    carteiras = _carteiras(cfg, fonte)
    email = (session.get("usuario") or {}).get("email") or ""
    minha, _fora = ME.carteira_de(email, carteiras, fonte.chave)
    p = DE.painel(leituras, AND.agora(), ME.mesas(carteiras, clientes), minha) if fonte.ligada else None
    return render_template(
        "cos/desempenho.html", torre=TORRE, tela=TORRE.tela("desempenho"), ligada=fonte.ligada, p=p, dias=dias,
        dias_opcoes=DE.DIAS_OPCOES, turnos=TU.TURNOS, prazos=OC.PRAZOS, carteiras=carteiras,
        erro_clientes=erro_clientes if fonte.ligada else "", lido=_lido(leituras), url=_url)


# ── Ficha da usina (09/11/2026) ──────────────────────────────────────────────────────────────────────────────────────
def _ve(tela_id: str) -> bool:
    """A pessoa abre esta tela do COS? Cada bloco da ficha segue a marca da tela dona (Base → Acessos): a ficha abre
    para quem tem ao menos uma tela do COS (setor_telas.pode), e o "quem aciono", com os telefones, só para quem
    abre Acionamentos. Ninguém vê na ficha o que a própria tela não lhe mostraria."""
    a = ST.acesso()
    return bool(a["tudo"] or ST.chave(TORRE.id, tela_id) in a["telas"])


@bp.route("/usina")
@bp.route("/usina/<codigo>")
def usina(codigo: str = ""):
    """A ficha da usina (nexus/cos/ficha.py): tudo o que as telas do COS sabem de UMA usina, numa página. O nome da usina
    em cada tela do COS leva aqui. Não é tela do menu (não tem marca própria): abre para quem tem ao menos uma tela do
    COS. Sem código, ou com um código que o Andamento não tem, a lista de usinas com a busca. Só lê."""
    cfg = current_app.config
    fonte = AND.fonte(cfg)
    clientes, erro_clientes = AND.clientes(cfg)
    fotos = [AND.ler(cfg, c) for c in clientes] if fonte.ligada else []
    busca = " ".join((request.args.get("q") or "").split())[:FI.BUSCA_MAX]
    foto, u = FI.achar(fotos, codigo) if codigo else (None, None)
    comum = dict(torre=TORRE, ligada=fonte.ligada, erro_clientes=erro_clientes if fonte.ligada else "",
                 erros=[(lt.cliente, lt.erro, lt.velha) for lt in fotos if lt.erro], lido=_lido(fotos))
    if u is None:
        return render_template("cos/usinas.html", usinas=FI.lista(fotos, busca), busca=busca, pedido=codigo,
                               **comum), (404 if codigo and fonte.ligada and any(lt.dados for lt in fotos) else 200)
    agora = AND.agora()
    ve = {t: _ve(t) for t in ("ronda", "ocorrencias", "religamentos", "eventos", "os-abertas", "normalizacoes",
                              "acionamentos")}
    ciclo = AND.ler_ocorrencias(cfg, foto.cliente, FI.DIAS_DO_CICLO) \
        if ve["ocorrencias"] or ve["religamentos"] or ve["ronda"] else None
    f = FI.painel(foto, u, ciclo, AND.ler_os_abertas(cfg) if ve["os-abertas"] else None,
                  NO.ler(cfg, agora) if ve["normalizacoes"] else None, agora, _console_no_nexus(cfg))
    acionar, erro_cadastro = None, ""
    chave = cfg.get("NEXUS_CHAVE_CADASTRO")
    if ve["acionamentos"]:
        try:
            from ...cadastro.cifra import Cofre
            from ...campo import visao
            acionar = FI.acionar(visao._Base(), Cofre(chave) if chave else None,
                                 AND.ler_distribuidoras(cfg, foto.cliente), agora, u.get("nome"), u.get("codigo"))
        except Exception as e:      # noqa: BLE001 — cadastro fora: o bloco diz, a ficha segue
            _log.exception("Ficha da usina: o cadastro não foi lido")
            erro_cadastro = f"Não consegui ler o cadastro do Nexus ({type(e).__name__})"
    return render_template(
        "cos/usina.html", f=f, ve=ve, acionar=acionar, erro_cadastro=erro_cadastro, com_chave=bool(chave),
        confianca=AC.CONFIANCA, prazos=OC.PRAZOS, etapas=OC.ETAPAS, desfechos=RE.DESFECHOS,
        dias=FI.DIAS_DO_CICLO, agora=agora, **comum)


# ── Console e Conferência de OS: a Ronda COS dentro do Nexus (12/11/2026) ───────────────────────────────────────────
# O caminho de cada tela no site da Ronda COS. O Console aceita `?registro=` (abre com a ocorrência), como o link
# "abrir na Ronda COS" das outras telas.
CAMINHO_NA_RONDA = {"console": "/console", "conferencia-os": "/conferencia-os", "validacao": "/validacao"}


def _moldura_da_ronda(tela_id: str):
    cfg = current_app.config
    base = AND.web_da_ronda(cfg)
    # o endereço completo da tela no site da Ronda COS (de outro sistema: o nome leva "plataforma", test_prefixo)
    plataforma_ronda = ""
    if base:
        plataforma_ronda = base + CAMINHO_NA_RONDA[tela_id]
        registro = (request.args.get("registro") or "").strip()
        if tela_id == "console" and registro:
            plataforma_ronda += "?" + urlencode({"registro": registro[:80]})
    return render_template("cos/moldura_ronda.html", torre=TORRE, tela=TORRE.tela(tela_id),
                           plataforma_ronda=plataforma_ronda, origem=base)


@bp.route("/console")
def console():
    """Console: o da Ronda COS, dentro do Nexus (12/11/2026). Só a moldura: tudo o que se faz nele é a Ronda COS."""
    return _moldura_da_ronda("console")


@bp.route("/conferencia-os")
def conferencia_os():
    """Conferência de OS: a da Ronda COS, dentro do Nexus (12/11/2026)."""
    return _moldura_da_ronda("conferencia-os")


@bp.route("/validacao")
def validacao():
    """Validação das normalizações: a da Ronda COS, dentro do Nexus (07/12/2026). Só da gestão, lá e aqui."""
    return _moldura_da_ronda("validacao")


# ── Monitoramento (09/11/2026) ───────────────────────────────────────────────────────────────────────────────────────
def _console_no_nexus(cfg) -> str:
    """O Console da Ronda COS DENTRO do Nexus (a moldura de /t/cos/console, com o prefixo): o link "abrir na Ronda COS"
    das Ocorrências, da Mesa e da ficha da usina, e o "Console" da janela dos inversores. Vazio quando a pessoa não abre
    o Console (Base → Acessos: o link levaria a uma tela que ela não vê) ou o site da Ronda COS não está ligado (a moldura
    só diria isso). ⚠ Até 30/11/2026 era o site da Ronda COS na porta 3000 do servidor do Andamento, que deixou de
    existir quando o Andamento passou a HTTPS (`ocorrencias.link_do_console`)."""
    if not (_ve("console") and AND.web_da_ronda(cfg)):
        return ""
    return na_raiz("/t/cos/console")


def _inversores_abertos(cfg) -> dict:
    """As ocorrências abertas que citam um inversor, pelas fotografias de cada cliente (as cópias da Ronda padronizada)."""
    lista, _erro = AND.clientes(cfg)
    return MO.abertas_de_inversor([x.dados for x in (AND.ler(cfg, c) for c in lista) if x.dados])


# Os inversores ao vivo pelo servidor do Nexus (12/11/2026): a janela dos inversores (static/cos/inversores.js) pede os
# mesmos caminhos que pediria à API da Ronda COS, e daqui saem só estes dois, lidos do Andamento com a chave de máquina.
# Debaixo de /t/cos/monitoramento/: o portão de setores dá a quem vê o Monitoramento (auth/setor_telas.py).
_CURVA_DOS_INVERSORES = re.compile(r"scada/curva/([A-Za-z0-9_-]{1,40}(?:,[A-Za-z0-9_-]{1,40}){0,7})")
# 13/11/2026: o histórico das strings e dos MPPT de UM inversor num dia (o logger e o número modbus dele)
_ENTRADAS_DO_INVERSOR = re.compile(r"scada/entradas/([A-Za-z0-9_-]{1,40})/(\d{1,5})")
_DIA = re.compile(r"\d{4}-\d{2}-\d{2}")


def _dia_pedido() -> tuple[str, bool]:
    """O `?dia=` (recusado com 400 fora do formato) e se ele já passou: o dia passado não muda, e a cópia é maior."""
    dia = request.args.get("dia", "")
    if dia and not _DIA.fullmatch(dia):
        abort(400)
    return dia, bool(dia) and dia < AND.agora().date().isoformat()


@bp.route("/monitoramento/ronda-api/<path:caminho>")
def monitoramento_ronda_api(caminho):
    """Os inversores ao vivo: `scada/monitoramento` (os cartões do SCADA com os inversores, 2 s de cópia),
    `scada/curva/<loggers>?dia=` (a curva com a série de cada inversor, 60 s) e, desde 13/11/2026,
    `scada/entradas/<logger>/<modbus>?dia=` (as strings e os MPPT de um inversor no dia, 60 s). Dia que já passou: 1 h
    de cópia. Desde 25/11/2026, `sunop/monitoramento`: as plantas do SunOP com os inversores (15 s de cópia; o portal é
    lido uma vez por minuto na Ronda COS), e a curva delas pelo mesmo `scada/curva/SUNOP-<código>`. Desde 30/11/2026,
    `solaredge/monitoramento`: as sete usinas da RenoGrid (portal SolarEdge) com os inversores, nos mesmos campos do
    SunOP, e a curva pelo mesmo `scada/curva/SOLAREDGE-<código>`. O resto, 404. Só lê."""
    cfg = current_app.config
    if caminho == "scada/monitoramento":
        chave_ao_vivo = "/api/nexus/geracao/scada"
        dados, erro = AND.ler_ao_vivo(cfg, chave_ao_vivo, AND.TTL_AO_VIVO_S)
    elif caminho == "sunop/monitoramento":
        chave_ao_vivo = "/api/nexus/geracao/sunop"
        dados, erro = AND.ler_ao_vivo(cfg, chave_ao_vivo, AND.TTL_SUNOP_AO_VIVO_S)
    elif caminho == "solaredge/monitoramento":
        chave_ao_vivo = "/api/nexus/geracao/solaredge"
        dados, erro = AND.ler_ao_vivo(cfg, chave_ao_vivo, AND.TTL_SUNOP_AO_VIVO_S)
    elif m := _CURVA_DOS_INVERSORES.fullmatch(caminho):
        dia, passado = _dia_pedido()
        q = urlencode({"ids": m.group(1), **({"dia": dia} if dia else {})})
        chave_ao_vivo = f"/api/nexus/geracao/scada-curva?{q}"
        dados, erro = AND.ler_ao_vivo(cfg, chave_ao_vivo,
                                      AND.TTL_DIA_PASSADO_S if passado else AND.TTL_CURVA_INVERSORES_S)
    elif m := _ENTRADAS_DO_INVERSOR.fullmatch(caminho):
        dia, passado = _dia_pedido()
        q = urlencode({"logger": m.group(1), "modbus": m.group(2), **({"dia": dia} if dia else {})})
        chave_ao_vivo = f"/api/nexus/geracao/scada-entradas?{q}"
        dados, erro = AND.ler_ao_vivo(cfg, chave_ao_vivo,
                                      AND.TTL_DIA_PASSADO_S if passado else AND.TTL_ENTRADAS_S)
    else:
        abort(404)
    if dados is not None and request.accept_encodings.quality("gzip") > 0:
        # Em gzip, feito uma vez por leitura (15/12/2026, `AND.corpo_em_gzip`): a leitura ao vivo tinha 1,78 MB de JSON.
        resp = current_app.response_class(AND.corpo_em_gzip(cfg, chave_ao_vivo, dados), mimetype="application/json")
        resp.headers["Content-Encoding"] = "gzip"
        resp.headers["Vary"] = "Accept-Encoding"
    else:
        resp = jsonify(dados) if dados is not None else jsonify(error=erro or "a leitura ao vivo falhou")
    if dados is None:
        resp.status_code = 503
    resp.headers["Cache-Control"] = "private, no-store"
    return resp


# ── O nome de campo do inversor (26/11/2026) ───────────────────────────────────────────────────────────────────────
# O dono, com o detalhe do INV02 do Altair 1 aberto: "o operador so iria precisar renomear o nome do inversor e do Nº de
# série, buscando os dados de um novo". A janela pede aqui (a sessão do Nexus, na mesma origem) e o Nexus repassa ao
# Andamento, que repassa à API da Ronda COS, que grava e decide (o nome segue o S/N, a troca de lugar, os 409). Daqui: a
# forma do que se pede, o `quem` (o nome de quem está logado no Nexus, nunca o que o navegador mandar) e a cópia do ao vivo
# esquecida depois de gravar. As recusas passam com a frase da API (`erro`).
_SERIE_PEDIDA = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{3,31}")
_CARTAO_PEDIDO = re.compile(r"scada-[a-z0-9_-]{1,200}")


def _quem_esta_logado() -> str:
    u = session.get("usuario") or {}
    return (" ".join(str(u.get("nome") or "").split()) or str(u.get("email") or "").strip())[:80]


def _do_andamento(status: int, corpo: dict):
    resp = jsonify(corpo)
    resp.status_code = status
    resp.headers["Cache-Control"] = "private, no-store"
    return resp


def _recusa(codigo: str, erro: str):
    return _do_andamento(400, {"erro": erro, "codigo": codigo})


@bp.route("/monitoramento/ronda-api/inversor-campo/serie")
def inversor_campo_serie():
    """Onde um S/N está sendo lido agora (o "Buscar" do detalhe do inversor), e se ele já tem nome de campo."""
    serie = (request.args.get("serie") or "").strip()
    cartao = request.args.get("cartao") or ""
    if not _SERIE_PEDIDA.fullmatch(serie):
        return _recusa("SERIE_INVALIDA", "Esse texto não tem forma de número de série (4 a 32 letras e números, sem espaço).")
    if cartao and not _CARTAO_PEDIDO.fullmatch(cartao):
        return _recusa("CARTAO_INVALIDO", "Cartão inválido.")
    q = urlencode({"serie": serie, **({"cartao": cartao} if cartao else {})})
    return _do_andamento(*AND.pedir_inversor_campo(current_app.config, "GET", f"/api/nexus/inversor-campo/serie?{q}"))


@bp.route("/monitoramento/ronda-api/inversor-campo", methods=["PUT"])
def inversor_campo_gravar():
    """Grava o nome de campo e o S/N de um inversor."""
    if _de_outro_site():
        abort(403)
    c = request.get_json(silent=True)
    if not isinstance(c, dict):
        return _recusa("PEDIDO_INVALIDO", "Mande o pedido em JSON.")
    corpo = {"cartao": c.get("cartao"), "serie_atual": c.get("serie_atual"), "nome": c.get("nome"),
             "numero_serie": c.get("numero_serie"), "quem": _quem_esta_logado()}
    cfg = current_app.config
    status, d = AND.pedir_inversor_campo(cfg, "PUT", "/api/nexus/inversor-campo", corpo)
    if status == 200:
        AND.esquecer_ao_vivo(cfg, "/api/nexus/geracao/scada")
    return _do_andamento(status, d)


@bp.route("/monitoramento/ronda-api/inversor-campo/remover", methods=["POST"])
def inversor_campo_remover():
    """Tira o nome de campo de um S/N: o inversor volta ao nome do coletor."""
    if _de_outro_site():
        abort(403)
    c = request.get_json(silent=True)
    if not isinstance(c, dict):
        return _recusa("PEDIDO_INVALIDO", "Mande o pedido em JSON.")
    corpo = {"cartao": c.get("cartao"), "numero_serie": c.get("numero_serie"), "quem": _quem_esta_logado()}
    cfg = current_app.config
    status, d = AND.pedir_inversor_campo(cfg, "POST", "/api/nexus/inversor-campo/remover", corpo)
    if status == 200:
        AND.esquecer_ao_vivo(cfg, "/api/nexus/geracao/scada")
    return _do_andamento(status, d)


@bp.route("/monitoramento/ronda-api/inversor-campo/historico")
def inversor_campo_historico():
    """Quem renomeou ou trocou o S/N de um inversor da usina, e quando (o mais novo primeiro)."""
    cartao = request.args.get("cartao") or ""
    if not _CARTAO_PEDIDO.fullmatch(cartao):
        return _recusa("CARTAO_INVALIDO", "Informe o cartão.")
    q = urlencode({"cartao": cartao})
    return _do_andamento(*AND.pedir_inversor_campo(current_app.config, "GET", f"/api/nexus/inversor-campo/historico?{q}"))


def _url_da_pagina(**mudar) -> str:
    """O `_url` sem o `parcial`: o corpo pedido pelo JavaScript leva os links da página, e não o do pedaço."""
    return _url(parcial=None, **mudar)


@bp.route("/monitoramento")
def monitoramento():
    """Monitoramento: a geração em kW ao vivo e a curva do dia de cada usina com logger (SCADA Grid) e do SunOP, o cartão
    da tela de monitoramento da Ronda COS, pelo Andamento (nexus/cos/monitoramento.py). Só lê. `?parcial=1` devolve só o
    corpo, em JSON, para a página se atualizar sozinha a cada 30 s (static/cos/monitoramento.js)."""
    cfg = current_app.config
    fonte = AND.fonte(cfg)
    a = request.args
    grupo = a.get("situacao", "") if a.get("situacao") in (*MO.GRUPOS, "velhas") else ""
    busca = " ".join((a.get("q") or "").split())[:MO.BUSCA_MAX]
    # o videowall (?tv=1, 09/11/2026; o dono: "preciso de uma tela de monitoramento adequada pra videowall"): a mesma
    # leitura e a mesma conta, sem a casca, na ordem fixa e só com o cliente (cada tela da parede pode ter o seu)
    tv = a.get("tv") == "1"
    escala = MO.escala_pedida(a.get("escala"))
    if tv:
        grupo, busca = "", ""
    # a escolha de clientes e usinas (11/12/2026): pelo endereço, ou a guardada neste navegador (nexus/cos/monitoramento.py)
    escolha = MO.escolha_do_pedido(a, request.cookies.get(MO.COOKIE_ESCOLHA), tv=tv)
    guardar = MO.cookie_da_escolha(escolha) if escolha.origem == "pedido" else None
    geracao = AND.ler_geracao(cfg) if fonte.ligada else AND.Leitura("", None)
    curvas = AND.ler_curvas(cfg) if fonte.ligada else AND.Leitura("", None)
    agora = AND.agora()
    # as curvas de ontem (16/12/2026), para a faixa comparar hoje com ontem: sem esperar na primeira leitura (a comparação
    # entra na troca seguinte do corpo) e nunca no videowall, que não tem a faixa nova
    ontem = (AND.ler_curvas(cfg, (agora - timedelta(days=1)).strftime("%Y-%m-%d"), esperar=False)
             if fonte.ligada and not tv else None)
    p = MO.painel(geracao, curvas, agora, grupo=grupo, busca=busca, fixa=tv, escolha=escolha, ontem=ontem)
    # o mapa (16/12/2026, a etapa 2 do v4): a POSIÇÃO de cada usina no plano do mapa, do cadastro do Nexus (o número da
    # coordenada nunca vai à página, nexus/cos/mapa.py); só na tela normal
    posicoes, erro_mapa = MAPA.posicoes() if fonte.ligada and not tv else ({}, "")
    lido = _lido([x for x in (geracao,) if x.dados])
    ctx = dict(torre=TORRE, tela=TORRE.tela("monitoramento"), ligada=fonte.ligada, geracao=geracao, curvas=curvas, p=p,
               cliente=", ".join(escolha.clientes), escolha=escolha,
               # guardada neste navegador: a que veio do cookie, ou a aplicada agora que coube nele
               guardada=escolha.origem == "guardada" or (escolha.origem == "pedido" and guardar is not None),
               grupo=grupo, busca=busca, grupos=MO.GRUPOS, kw_txt=MO.kw_txt, largura=MO.LARGURA,
               numero_e_unidade=MO.numero_e_unidade, variacao_txt=MO.variacao_txt,
               posicao=lambda codigo: posicoes.get(MAPA.curto(codigo)), mapa_ligado=bool(posicoes), erro_mapa=erro_mapa,
               altura=MO.ALTURA, curva_de=MO.CURVA_DE_H, curva_ate=MO.CURVA_ATE_H, passo=AND.PASSO_DAS_CURVAS_MIN,
               lido=lido, url=_url_da_pagina, agora=agora, parede=MO.parede(p) if p else None,
               anormal=MO.anormal, escala=escala,
               # 12/11/2026, os inversores de cada usina ao clicar no cartão (cos/_inversores.html): o navegador lê a API
               # da Ronda COS direto, com o login da pessoa. Sem o endereço (NEXUS_COS_API_URL), a janela não entra e o
               # cartão não é botão. As ocorrências abertas de inversor só se leem quando a janela entra.
               # o ao vivo pelo servidor do Nexus (a rota abaixo), sem login da Ronda COS; com NEXUS_COS_API_URL, o
               # navegador lê a API direto, com o login da pessoa
               cos_api=AND.api_da_ronda(cfg) or (na_raiz("/t/cos/monitoramento/ronda-api") if fonte.ligada else ""),
               cos_pela_porta=fonte.ligada and not AND.api_da_ronda(cfg), cos_console=_console_no_nexus(cfg),
               cos_inversores_abertos=lambda: _inversores_abertos(cfg) if fonte.ligada else {})
    corpo = "cos/_monitoramento_tv_corpo.html" if tv else "cos/_monitoramento_corpo.html"
    if a.get("parcial") == "1":
        resp = jsonify(html=render_template(corpo, **ctx), lido=lido)
        resp.headers["Cache-Control"] = "private, no-store"
        return resp
    resp = make_response(render_template("cos/monitoramento_tv.html" if tv else "cos/monitoramento.html", **ctx))
    # só a página inteira grava a escolha (o pedaço de 30 s não): uma aba esquecida com a escolha velha no endereço não
    # desfaz a que a pessoa aplicou noutra aba
    if escolha.origem == "pedido":
        caminho = na_raiz("/t/cos/monitoramento")
        if guardar:
            resp.set_cookie(MO.COOKIE_ESCOLHA, guardar, max_age=365 * 24 * 3600, path=caminho, httponly=True,
                            samesite="Lax", secure=bool(current_app.config.get("SESSION_COOKIE_SECURE")))
        else:
            # o "Mostrar todas" (vazia) apaga; a que não coube também apaga a anterior: guardada ela voltaria na próxima
            # vez, no lugar da que a pessoa acabou de escolher
            resp.delete_cookie(MO.COOKIE_ESCOLHA, path=caminho)
    return resp
