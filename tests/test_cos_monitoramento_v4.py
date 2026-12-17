"""Torre COS: o Monitoramento no desenho do protótipo v4 (16/12/2026).

O dono, com a faixa do protótipo v2 na mão: "coloca essa tela no v4, é mais bonita que a atual"; e, aprovado o v4, "vamos
seguir". E, no mesmo dia: "no nexus é pra alterar so a aba de monitoramento do COS, nada além disso". Daqui: a faixa de
quatro cartões (a energia do dia e a comparação com ontem saem das curvas, `MO.faixa`), e a prova de que o CSS e o
movimento do v4 só entram nesta aba e não tocam o menu, o topo nem o fundo do Nexus. Dados fictícios; nada vai à rede."""
import re
import shutil
import subprocess
import urllib.parse
from pathlib import Path

import pytest

from nexus.cos import andamento as AND
from nexus.cos import monitoramento as MO

RAIZ = Path(__file__).resolve().parents[1]
STATIC = RAIZ / "nexus" / "static"
TEMPLATES = RAIZ / "nexus" / "torres" / "cos" / "templates"
CHAVE = "chave-de-teste-do-andamento"
AGORA = AND.instante("2026-11-09T14:01:00-03:00")


def _curvas(series: dict, dia="2026-11-09"):
    """As curvas de um dia, de 15 em 15 min desde a meia-noite: {id: {índice: kW}} (o índice 40 é 10:00)."""
    curvas = []
    for id_, pontos in series.items():
        kw = [None] * 96
        for i, v in pontos.items():
            kw[i] = v
        curvas.append({"id": id_, "kw": kw})
    return {"versao": 1, "gerado_em": f"{dia}T14:00:40-03:00", "dia": dia, "hoje": dia == "2026-11-09", "passo_min": 15,
            "inicio": f"{dia}T00:00:00-03:00", "curvas": curvas, "sem_serie": []}


# --- a conta da faixa --------------------------------------------------------------------------------------------------

def test_a_energia_e_a_soma_das_medias_de_15_min():
    # cada ponto é a média de 15 min: 100 kW e 200 kW são 25 + 50 kWh
    f = MO.faixa([{"id": "scada-a1"}], _curvas({"scada-a1": {40: 100.0, 41: 200.0}}), {})
    assert f["energia_kwh"] == pytest.approx(75.0)
    assert f["kw_vs_ontem"] is None and f["energia_vs_ontem"] is None and f["comparadas"] == 0
    # sem curva nenhuma das usinas da lista: "—", nunca zero
    assert MO.faixa([{"id": "scada-x"}], _curvas({"scada-a1": {40: 100.0}}), {})["energia_kwh"] is None


def test_a_comparacao_com_ontem_so_conta_quem_tem_as_duas_e_ate_a_ultima_amostra_de_hoje():
    hoje = _curvas({"scada-a1": {40: 100.0, 41: 200.0},            # até 10:15
                    "scada-b1": {40: 400.0},                         # calou às 10:00
                    "scada-c1": {41: 1000.0}})                       # sem a curva de ontem
    ontem = _curvas({"scada-a1": {40: 100.0, 41: 100.0, 42: 999.0},   # o 10:30 de ontem fica fora: hoje ainda não chegou lá
                     "scada-b1": {40: 400.0}}, dia="2026-11-08")
    lista = [{"id": "scada-a1"}, {"id": "scada-b1"}, {"id": "scada-c1"}]
    f = MO.faixa(lista, hoje, ontem)
    assert f["energia_kwh"] == pytest.approx(75 + 100 + 250)          # a energia é de todas as da lista
    assert f["comparadas"] == 2                                       # a sem curva de ontem fica fora da comparação
    # a energia até a última amostra de hoje de cada uma: (75 + 100) contra (50 + 100)
    assert f["energia_vs_ontem"] == pytest.approx((175 / 150 - 1) * 100)
    # a potência "neste horário": a última amostra de cada usina recente (até 30 min do horário mais novo) contra a de
    # ontem no mesmo horário: a (10:15) 200 contra 100 e b (10:00) 400 contra 400
    assert f["kw_vs_ontem"] == pytest.approx((600 / 500 - 1) * 100)
    # a que calou há mais de 30 min não fala pela potência de agora
    tarde = _curvas({"scada-a1": {40: 100.0, 44: 200.0}, "scada-b1": {40: 400.0}})
    so_a = MO.faixa(lista[:2], tarde, _curvas({"scada-a1": {44: 100.0}, "scada-b1": {40: 400.0}}, dia="2026-11-08"))
    assert so_a["kw_vs_ontem"] == pytest.approx(100.0)
    # só a usina da lista entra (a escolha de clientes e usinas, a situação, a busca)
    assert MO.faixa([{"id": "scada-b1"}], hoje, ontem)["energia_vs_ontem"] == pytest.approx(0.0)


def test_abaixo_do_limiar_a_faixa_nao_compara():
    # o amanhecer: 20 kW contra 10 kW seria "+100%", que é ruído
    hoje, ontem = _curvas({"scada-a1": {21: 20.0}}), _curvas({"scada-a1": {21: 10.0}}, dia="2026-11-08")
    f = MO.faixa([{"id": "scada-a1"}], hoje, ontem)
    assert f["kw_vs_ontem"] is None and f["comparadas"] == 1
    assert MO.variacao(1.0, MO.LIMIAR_KWH_PARA_COMPARAR - 0.01, MO.LIMIAR_KWH_PARA_COMPARAR) is None
    # passos diferentes entre os dois dias não se comparam
    o = _curvas({"scada-a1": {40: 100.0}}, dia="2026-11-08")
    o["passo_min"] = 5
    assert MO.faixa([{"id": "scada-a1"}], _curvas({"scada-a1": {40: 100.0}}), o)["comparadas"] == 0


def test_o_numero_e_a_unidade_e_a_variacao_na_faixa():
    assert MO.numero_e_unidade(1613900, "kWh") == ("1.613,9", "MWh")
    assert MO.numero_e_unidade(159700, "kW") == ("159,7", "MW") and MO.numero_e_unidade(812.4, "kW") == ("812", "kW")
    assert MO.numero_e_unidade(None, "kW") == ("—", "")             # a Ronda COS não sabe: nunca zero
    assert MO.variacao_txt(3.21) == ("▲ 3,2%", "up") and MO.variacao_txt(-2.7) == ("▼ 2,7%", "dn")
    assert MO.variacao_txt(0.0) == ("▲ 0,0%", "up") and MO.variacao_txt(None) == ("", "")


# --- as curvas de ontem pelo Andamento ---------------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def _limpa():
    AND.limpar_cache()
    yield
    AND.limpar_cache()


@pytest.fixture
def ligada(app):
    app.config.update(NEXUS_COS_ANDAMENTO_URL="http://andamento.exemplo:3002", NEXUS_COS_ANDAMENTO_CHAVE=CHAVE,
                      NEXUS_COS_ANDAMENTO_CLIENTES="Cliente A,Cliente B")
    return app


def _u(id_, codigo, nome, cliente, kw=812.4, chave="GERANDO", texto="Gerando", fresca=True, minutos=0, fonte="SCADA"):
    return {"id": id_, "fonte": fonte, "usina_codigo": codigo, "nome": nome, "sub_usina": None, "cliente": cliente, "kw": kw,
            "inversores_online": 9, "inversores_total": 10, "situacao": {"chave": chave, "texto": texto},
            "lido_em": "2026-11-09T17:00:20.000Z", "minutos_atras": minutos, "fresca": fresca, "tem_curva": True}


def _geracao():
    return {"versao": 1, "gerado_em": "2026-11-09T14:00:30-03:00",
            "fontes": {"scada": {"configurado": True, "ok": True, "motivo": None, "canal_calado": False}},
            "usinas": [_u("scada-a1", "EX-UM100", "Usina Exemplo Um", "Cliente A", kw=812.4),
                       _u("scada-b1", "EX-DOIS100", "Usina Exemplo Dois", "Cliente A", kw=0, chave="PAROU", texto="Parou"),
                       _u("scada-d1", "EX-QUATRO100", "Usina Exemplo Quatro", "Cliente B", kw=None,
                          chave="SEM_COMUNICACAO", texto="Sem comunicação"),
                       _u("scada-c1", "EX-TRES100", "Usina Exemplo Três", "Cliente B", kw=1500.0, fresca=False, minutos=42)]}


def _servir(monkeypatch):
    """O Andamento falso: a curva de hoje, e a de ontem pelo `dia=` (o caminho é o mesmo)."""
    pedidos = []

    def pedir(f, caminho, timeout=AND.TIMEOUT_S):
        pedidos.append((caminho, timeout))
        partes = urllib.parse.urlsplit(caminho)
        if partes.path == "/api/nexus/geracao":
            return _geracao()
        if partes.path == "/api/nexus/geracao/curvas":
            if "dia=2026-11-08" in partes.query:
                return _curvas({"scada-a1": {40: 400.0, 41: 400.0}}, dia="2026-11-08")
            return _curvas({"scada-a1": {40: 500.0, 41: 500.0}})
        raise AND.FonteErro("o Andamento não tem este cliente, ou a rota do Nexus está desligada lá", 404)
    monkeypatch.setattr(AND, "_pedir", pedir)
    monkeypatch.setattr(AND, "agora", lambda: AGORA)
    return pedidos


def test_as_curvas_de_ontem_pelo_mesmo_caminho_com_o_dia(ligada, monkeypatch):
    pedidos = _servir(monkeypatch)
    with ligada.app_context():
        lt = AND.ler_curvas(ligada.config, "2026-11-08")
        assert lt.dados["dia"] == "2026-11-08"
        assert pedidos[-1] == ("/api/nexus/geracao/curvas?dia=2026-11-08&passo=15", AND.TIMEOUT_CURVAS_S)
        # a leitura de um dia que passou fica uma hora (e a de hoje, 60 s), cada dia na sua chave
        chave = (AND.fonte(ligada.config).url, "|curvas|2026-11-08")
        assert chave in AND._cache and AND.TTL_DIA_PASSADO_S == 3600.0
        # nos testes (sem leitura por trás) o "sem esperar" é síncrono, como o resto
        AND.limpar_cache()
        assert AND.ler_curvas(ligada.config, "2026-11-08", esperar=False).dados["dia"] == "2026-11-08"
        # a de hoje continua no caminho de sempre (o Mapa de equipe da Usinas 360° lê esta mesma)
        AND.ler_curvas(ligada.config)
        assert pedidos[-1][0] == "/api/nexus/geracao/curvas?passo=15"


def test_sem_esperar_a_primeira_leitura_sai_por_tras_e_a_tela_segue(ligada, monkeypatch):
    _servir(monkeypatch)
    disparadas = []
    monkeypatch.setattr(AND, "_por_tras", lambda config: True)
    monkeypatch.setattr(AND, "_ler_por_tras", lambda chave, buscar: disparadas.append(chave))
    with ligada.app_context():
        lt = AND.ler_curvas(ligada.config, "2026-11-08", esperar=False)
        assert lt.dados is None and lt.erro == "" and len(disparadas) == 1
        assert disparadas[0][1] == "|curvas|2026-11-08"


# --- a faixa na tela ---------------------------------------------------------------------------------------------------

@pytest.fixture
def tela(ligada, logado, monkeypatch):
    _servir(monkeypatch)
    return logado


def _faixa(html: str) -> str:
    return html.split('class="cos-mon-faixa"', 1)[1].split('<form class="cn-filtros"', 1)[0]


def test_a_faixa_tem_os_quatro_cartoes_e_nenhum_numero_de_antes_some(tela):
    html = tela.get("/t/cos/monitoramento").get_data(as_text=True)
    f = _faixa(html)
    assert f.count('class="cos-mon-sum') == 4 and 'class="cn-numeros"' not in html
    # Gerando agora: 812,4 kW (a parada gera 0; a sem leitura nova fica fora da soma; a sem comunicação não tem kW)
    assert '<span class="n">812</span><small class="u">kW</small>' in f and "gerando agora · 4 usinas" in f
    # Usinas gerando: 2 de 4 (a sem leitura nova continua no grupo dela, como na faixa de antes), com a parada e a sem
    # comunicação separadas, e a sem leitura nova embaixo
    assert '<span class="n">2</span><small>/4</small>' in f and "usinas gerando" in f
    assert '<span class="p">1 parada</span> · <span class="s">1 sem comunicação</span>' in f and "1 sem leitura nova" in f
    # Energia gerada hoje: 500 + 500 kW em duas médias de 15 min = 250 kWh, e +25% contra ontem (400 + 400)
    assert '<span class="n">250</span><small class="u">kWh</small>' in f and "energia gerada hoje" in f
    assert '<span class="delta up"' in f and "▲ 25,0% vs. ontem até esta hora" in f
    assert "▲ 25,0% vs. ontem neste horário" in f
    # Inversores gerando agora: preenchido pela leitura ao vivo (o inversores.js), com o fora e o sem comunicação
    assert 'id="cos-mon-inv"' in f and 'data-inv="gerando"' in f and 'data-inv="anel"' in f
    assert 'data-inv="fora"' in f and 'data-inv="semcom"' in f and "lendo os inversores ao vivo" in f
    # o corpo de 30 s traz a mesma faixa
    d = tela.get("/t/cos/monitoramento?parcial=1").get_json()
    assert 'class="cos-mon-faixa"' in d["html"] and "vs. ontem até esta hora" in d["html"]


def test_sem_a_curva_de_ontem_a_faixa_nao_inventa_comparacao(tela, monkeypatch):
    original = AND._pedir

    def sem_ontem(f, caminho, timeout=AND.TIMEOUT_S):
        if "dia=" in caminho:
            raise AND.FonteErro("o Andamento respondeu 503", 503)
        return original(f, caminho, timeout)
    monkeypatch.setattr(AND, "_pedir", sem_ontem)
    f = _faixa(tela.get("/t/cos/monitoramento").get_data(as_text=True))
    assert "vs. ontem" not in f and '<span class="n">250</span>' in f


def test_o_v4_so_entra_na_aba_monitoramento(tela):
    html = tela.get("/t/cos/monitoramento").get_data(as_text=True)
    assert 'class="campo-nativa cos-mon-v4"' in html and "cos/monitoramento-v4.css" in html and "cos/monitoramento-v4.js" in html
    assert 'id="mv-aurora"' in html and 'id="mv-aviso"' in html
    # o videowall é outra tela: fica como estava
    tv = tela.get("/t/cos/monitoramento?tv=1").get_data(as_text=True)
    assert "monitoramento-v4" not in tv and "cos-mon-v4" not in tv
    # nenhum outro template carrega o v4
    quem = [p.name for p in TEMPLATES.rglob("*.html") if "monitoramento-v4" in p.read_text(encoding="utf-8")]
    assert quem == ["monitoramento.html"]


def _seletores(css: str) -> list:
    """Os seletores de cada regra do CSS (sem os comentários e sem o corpo das regras, @keyframes inclusive)."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    saida, pilha, atual = [], [], ""                       # a pilha: o seletor de cada bloco aberto
    for ch in css:
        if ch == "{":
            sel = atual.strip()
            if not pilha or pilha[-1].startswith("@media"):  # a regra de fora e a de dentro de um @media
                saida.append(sel)
            pilha.append(sel)
            atual = ""
        elif ch == "}":
            if pilha:
                pilha.pop()
            atual = ""
        elif not pilha or pilha[-1].startswith("@media"):
            atual += ch
    return [s for s in saida if s and not s.startswith("@keyframes")]


def test_o_css_do_v4_nao_toca_o_menu_o_topo_nem_o_fundo_do_nexus():
    css = (STATIC / "cos" / "monitoramento-v4.css").read_text(encoding="utf-8")
    proibido = re.compile(r"(^|[\s,>+~(])(\.menu|\.topo|\.torre|\.conteudo|html|body)(?![\w-])")
    for sel in _seletores(css):
        if sel.startswith("@media"):
            continue
        assert not proibido.search(sel), sel
        # :root só para ler o tema, sempre seguido do escopo da aba ou da janela dos inversores
        for parte in sel.split(","):
            parte = parte.strip()
            if parte.startswith(":root"):
                assert re.match(r':root\[data-tema="claro"\]\s+(\.cos-mon-v4|#cos-inv-dlg)', parte), parte
    # a cor do v4 só dentro da aba e da janela: os tokens do Nexus no :root ficam como estão
    assert ".cos-mon-v4,#cos-inv-dlg{--fundo:" in css and re.search(r"(^|\n):root\s*\{", css) is None
    # o que é fixo na tela fica na coluna da aba (à direita do menu, abaixo do topo)
    for fixo in ("#mv-aurora{", "#mv-progresso{", "#mv-particulas{"):
        regra = css.split(fixo, 1)[1].split("}", 1)[0]
        assert "left:var(--mv-esq" in regra, fixo
        assert "inset:0" not in regra, fixo


def test_o_movimento_do_v4_nao_mexe_fora_da_aba():
    js = (STATIC / "cos" / "monitoramento-v4.js").read_text(encoding="utf-8")
    # nada vai para o <body> (o que a camada cria mora dentro da aba) e o menu não é animado
    assert "document.body.appendChild" not in js and 'gsap.from(".menu"' not in js
    assert "ESCOPO.appendChild(barra)" in js and "ESCOPO.appendChild(pc)" in js
    # sem GSAP (a rede que não deixou chegar), a aba fica como o Nexus a desenha
    assert "if (!ESCOPO || !corpo || !window.gsap || !window.Flip || !window.ScrollTrigger) { return; }" in js
    # os números da janela saem do que o inversores.js já leu, nunca de um pedido próprio
    assert "fetch(" not in js and "window.NexusCosJanela" in js


def test_os_cartoes_ficam_no_lugar_da_grade_na_rolagem():
    """No ar, o balanço de cada cartão com a rolagem (do protótipo) deixava os cartões tortos e por cima dos títulos dos
    clientes (o dono, 16/12/2026: "Os cards tão ficando tortos, sobrepondo as palavras"). Só o fundo, a barra de leitura e
    o título andam com a rolagem."""
    js = (STATIC / "cos" / "monitoramento-v4.js").read_text(encoding="utf-8")
    alvos = re.findall(r"gsap\.(?:to|from|fromTo)\(([^,]+),[^\n]*scrollTrigger", js)
    assert alvos == ["barra", "aurora", '".cn-titulo"']
    assert "cartoesNaRolagem" not in js and "rotate:" not in js
    css = (STATIC / "cos" / "monitoramento-v4.css").read_text(encoding="utf-8")
    cartao = css.split(".cos-mon-u{", 1)[1].split("}", 1)[0]
    # o pé em duas linhas (o "máx." e, embaixo, a fonte e a ficha) e nenhum will-change em 170 cartões
    assert 'grid-template-areas:"cab" "st" "curva" "det" "pe"' in cartao and "will-change" not in cartao
    # na "Atenção agora", o estado e o cliente vão de ponta a ponta: a coluna da direita é só a do kW
    for sel in (".cos-mon-at-i .st{", ".cos-mon-at-i .det{"):
        assert "grid-column:1/-1" in css.split(sel, 1)[1].split("}", 1)[0]


def test_o_verde_da_volta_aparece_mesmo_com_usina_parada_na_grade():
    """No ar, a troca de 30 s repintava o fundo de vermelho logo depois de anunciar a volta, sempre que outra usina da
    grade estava parada: o verde nunca aparecia (o dono, 16/12/2026: "teve uma ocorrência normalizada e o fundo não ficou
    verde"). O verde fica 8 s, o tempo do aviso; o caso mais grave da troca é anunciado por último."""
    js = (STATIC / "cos" / "monitoramento-v4.js").read_text(encoding="utf-8")
    troca = js.split('document.addEventListener("cos-mon:depois-da-troca"', 1)[1].split("\n  });", 1)[0]
    assert 'if (temVermelho()) { pintarFundo("red"); }' not in troca
    assert "if (!mud.length && !fundoTimer)" in troca and "PESO_DA_COR" in troca and ".forEach(anunciar)" in troca
    assert 'c === "grn" ? 8000 : 4000' in js and "PESO_DA_COR = { grn: 0, amb: 1, red: 2 }" in js


def test_a_janela_nao_prende_a_caixa_da_curva():
    """A caixa da curva (`#cos-inv-dica`) é fixa e posicionada pelo mouse na tela, dentro da janela. Um backdrop-filter (ou
    transform, filter, perspective, contain, will-change) na própria janela a prendia à janela: ela ia parar à direita do
    mouse e era cortada pela borda (o dono, 17/12/2026: "fica sumindo conforme vou passando na curva")."""
    proibidos = ("backdrop-filter", "transform", "filter", "perspective", "contain", "will-change")
    for nome in ("monitoramento-v4.css", "inversores.css"):
        css = re.sub(r"/\*.*?\*/", "", (STATIC / "cos" / nome).read_text(encoding="utf-8"), flags=re.S)   # o comentário não é seletor
        achou = 0
        for bloco in css.split("}"):                      # cada regra, inclusive a de dentro de um @media
            if "{" not in bloco:
                continue
            seletores, corpo = bloco.rsplit("{", 1)
            alvos = [x.strip() for x in seletores.split(",")]
            if any(re.fullmatch(r"(\.cos-inv-dlg|#cos-inv-dlg)(\[open\])?", x) for x in alvos):
                props = [d.split(":", 1)[0].strip() for d in corpo.split(";") if ":" in d]
                assert not set(props) & set(proibidos), (nome, seletores, props)
                achou += 1
        assert achou, nome                                  # a regra da janela existe nos dois arquivos: o teste não é cego


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
def test_os_scripts_da_aba_abrem_no_node():
    for nome in ("monitoramento-v4.js", "monitoramento.js", "inversores.js"):
        r = subprocess.run(["node", "--check", str(STATIC / "cos" / nome)], capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, (nome, r.stderr)


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
def test_o_inversores_js_expoe_a_janela_so_para_ler():
    js = (STATIC / "cos" / "inversores.js").read_text(encoding="utf-8")
    bloco = js.split("raiz.NexusCosJanela = {", 1)[1].split("};", 1)[0]
    assert set(re.findall(r"^\s*(\w+):", bloco, re.M)) == {"cartao", "curva", "dia", "ontem"}
    # a troca de 30 s avisa antes e depois (o movimento leva o cartão que mudou de grupo ao lugar novo)
    mon = (STATIC / "cos" / "monitoramento.js").read_text(encoding="utf-8")
    assert mon.index('avisar("cos-mon:antes-da-troca")') < mon.index("corpo.innerHTML = d.html") < mon.index('avisar("cos-mon:depois-da-troca")')
