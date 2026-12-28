"""O Início do administrador = o portfólio da Comando › Visão gerencial (teste), e a leitura do portfólio que não segura
mais o pedido (12/12/2026).

Levi, 12/12/2026, com o Início dos quatro setores no ar: "eu queria que para admin, no início, aparecesse a opção de
dizer como outros setores enxergam [...] E aí a gente vai fazer uma coisa para quem não tem setor nenhum, admin sem setor,
que seria a parte de comando, visão gerencial teste. Aí a gente vai colocar ali no início. [...] A parte de ler portfólio
eu acho que está demorando muito, a gente poderia melhorar, né, essa leitura, otimizar." E sobre a tabela Potência por
cliente: "esse sublinhado aí no nome do cliente, enfim, o estilo da tabela também não tô gostando muito".

Medido no banco real, num processo novo (12/12/2026): a conta fria do portfólio leva 23 s no PC e 0,33 s com as fontes
quentes; a cópia de 1 minuto fazia quem chegasse depois dela esperar a conta inteira no pedido. Os dados dos testes são
inventados (o repositório é público).
"""
import threading
import time
from datetime import date
from pathlib import Path

from nexus import inicio as INI
from nexus.auth import pre_carga as PC
from nexus.auth import setor_telas
from nexus.cadastro import setor_ids as SID
from nexus.comando import gerencial as G
from nexus.torres.comando import gerencial_tela as GT

from conftest import SENHA_TESTE
from test_campo_responsaveis import tela  # noqa: F401  (tela é fixture)
from test_campo_visao import banco  # noqa: F401  (banco é fixture)

RAIZ = Path(__file__).resolve().parent.parent
TELA = "/t/comando/visao-gerencial"


def _entrar(cliente, admin=True):
    assert cliente.post("/entrar", data={"senha": SENHA_TESTE}).status_code == 302
    with cliente.session_transaction() as s:
        s["admin"] = admin
    return cliente


def _no_setor(monkeypatch, setor_id):
    monkeypatch.setattr(setor_telas, "acesso", lambda: {"tudo": True, "telas": set(), "erro": "",
                                                        "setor": {"id": setor_id, "nome": "x"} if setor_id else None})


# ── o registro: quem vê o Início do administrador ──────────────────────────────────────────────────────────────────
def test_o_inicio_do_administrador_e_o_primeiro_do_registro_e_nao_e_de_setor_nenhum():
    assert INI.INICIOS[0] == ("comando", None, "nexus.inicio.comando", False)
    todos = [d["parte"] for d in INI.disponiveis(True, None)]
    assert todos == ["comando", "performance", "seguranca", "chamados", "pcm", "zeladoria"]     # o dele e o de cada setor
    for setor in (SID.PERFORMANCE, SID.SEGURANCA, SID.CHAMADOS, SID.PCM, SID.ZELADORIA):
        assert "comando" not in [d["parte"] for d in INI.disponiveis(False, setor)]  # quem não é administrador nunca


def test_o_administrador_sem_setor_abre_no_portfolio_e_o_de_setor_no_do_setor_dele(app):
    assert INI.do_pedido(app, True, None, None)["parte"] == "comando"
    assert INI.do_pedido(app, True, SID.ENGENHARIA, None)["parte"] == "comando"     # setor sem Início: o do administrador
    assert INI.do_pedido(app, True, SID.ZELADORIA, None)["parte"] == "zeladoria"    # a Zeladoria ganhou o dela em 26/12/2026
    assert INI.do_pedido(app, True, SID.PCM, None)["parte"] == "pcm"                # administrador do PCM: o do PCM
    assert INI.do_pedido(app, True, SID.PCM, "comando")["parte"] == "comando"       # e escolhe o portfólio no seletor
    assert INI.do_pedido(app, False, SID.PCM, "comando")["parte"] == "pcm"          # quem não é administrador não escolhe


# ── a página ───────────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_administrador_ve_o_portfolio_no_inicio_e_o_seletor_de_como_cada_setor_ve(tela, cliente):
    html = _entrar(cliente).get("/").get_data(as_text=True)
    # a capa do portfólio da Visão gerencial, desenhada pelo mesmo script da tela, com o portfólio enxuto
    assert 'id="vg"' in html and 'data-dados="/t/comando/visao-gerencial/dados.json?nivel=portfolio"' in html
    assert 'data-base="/t/comando/visao-gerencial"' in html                          # o clique num cliente leva à tela
    assert "gerencial.js" in html and "gerencial.css" in html and "Lendo o portfólio" in html
    assert 'data-simbolo="/static/comando/grid-simbolo.png"' in html                 # o símbolo da Grid no meio do anel
    assert "Abrir a Visão gerencial (teste)" in html
    # o seletor: o Início dele e o de cada setor (Levi: "a opção de dizer como outros setores enxergam")
    assert "Ver o Início como" in html and 'aria-label="Ver o Início como qual setor"' in html
    for parte, nome in (("comando", "Administrador"), ("performance", "Performance"), ("seguranca", "Segurança"),
                        ("chamados", "Chamados"), ("pcm", "PCM")):
        assert f'href="/?setor={parte}"' in html and f">{nome}</a>" in html
    assert 'href="/?setor=comando" class="ip-on" aria-current="page"' in html
    assert '<details class="ip-nexus">' in html                                     # o Início de antes, fechado embaixo
    # ele troca para o de um setor e volta
    assert 'href="/?setor=pcm" class="ip-on"' in cliente.get("/?setor=pcm").get_data(as_text=True)
    assert 'id="vg"' in cliente.get("/?setor=comando").get_data(as_text=True)


def test_quem_nao_e_administrador_nao_ve_o_portfolio_no_inicio(tela, cliente, monkeypatch):
    _no_setor(monkeypatch, SID.PERFORMANCE)
    c = _entrar(cliente, admin=False)
    for url in ("/", "/?setor=comando"):
        html = c.get(url).get_data(as_text=True)
        assert 'id="vg"' not in html and "Ver o Início como" not in html and "visao-gerencial/dados.json" not in html
    assert c.get("/?parte=comando").status_code == 404


def test_o_bloco_do_administrador_nao_le_nada(app):
    from nexus.inicio import comando
    # sem cópia do portfólio na memória não há o que levar na página (13/12/2026: com ela, vai dentro; ver o teste
    # tests/test_inicio_quente_13_12.py), e conta nenhuma é feita na frente de quem pede
    app.extensions.pop("nexus_gerencial", None)
    assert comando.bloco(app) == {"tela": TELA, "dados": TELA + "/dados.json?nivel=portfolio", "inicial": None}
    assert comando.NOME == "Administrador" and comando.TEMPLATE == "_inicio_comando.html" and comando.CSS == "gerencial.css"


# ── o portfólio enxuto ─────────────────────────────────────────────────────────────────────────────────────────────
def _montado():
    mes = {"meta": 101.0, "pr": 80.0, "pr_prev": 79.0, "disp": 99.6}
    usinas = [{"uid": i, "usina": nome, "cliente": cli, "codigo": "", "mwp": mwp, "pontos": pts, "ronda_dias": 2,
               "nunca_rondada": False, "plano_pct": 100, "plano_txt": "", "os_abertas": 0, "os_urgentes": 0,
               "os_atrasadas_n": 0, "mais_antiga_d": None, "meses": {"2026-12": dict(mes)}}
              for i, (nome, cli, mwp, pts) in enumerate([("Alfa", "Cliente A", 5.0, 90), ("Beta", "Cliente A", 3.0, 60),
                                                         ("Gama", "Cliente B", 2.0, None)], 1)]
    return G.montar(usinas, None, date(2026, 12, 12), "12/12/2026 às 16:00")


def test_o_portfolio_enxuto_guarda_o_que_a_capa_desenha_e_nao_refaz_numero():
    d = _montado()
    p = G.so_o_portfolio(d)
    assert p["nivel"] == "portfolio" and p["ok"] and p["gerado"] == d["gerado"] and p["mes_atual"] == d["mes_atual"]
    for chave in ("totais", "meses", "avisos", "regua", "contratos_ok"):
        assert p[chave] == d[chave]
    assert len(p["clientes"]) == len(d["clientes"]) == 2
    for c, cp in zip(d["clientes"], p["clientes"]):
        # a linha da tabela Potência por cliente: os mesmos números, um a um
        for chave in ("cliente", "mwp", "usinas_n", "valor", "media", "minuta", "tem_contrato", "fim", "dias_fim",
                      "obrigacoes_atrasadas"):
            assert chave in c and cp[chave] == c[chave]
        assert "score" in c and "score" not in cp                                    # a nota por mês é do cliente aberto
        assert len(cp["usinas"]) == len(c["usinas"])
        for u, up in zip(c["usinas"], cp["usinas"]):
            m = u["meses"][d["mes_atual"]]
            assert up == {"usina": u["usina"], "mwp": u["mwp"], "pontos": u["pontos"],
                          "meses": {d["mes_atual"]: {"meta": m["meta"], "pr": m["pr"]}}}
    assert "score" in d["clientes"][0]["usinas"][0]                                  # o original não foi mexido
    assert "score" not in str(p) and "com_expurgo" not in str(p)


def test_o_dados_json_do_inicio_vem_enxuto_e_o_da_tela_inteiro(tela, logado):
    inteiro = logado.get(TELA + "/dados.json").get_json()
    enxuto = logado.get(TELA + "/dados.json?nivel=portfolio")
    assert enxuto.status_code == 200 and enxuto.headers["Cache-Control"] == "no-store"
    p = enxuto.get_json()
    assert p["ok"] and p["nivel"] == "portfolio" and [c["cliente"] for c in p["clientes"]] == [c["cliente"] for c in inteiro["clientes"]]
    assert "score" in inteiro["clientes"][0]["usinas"][0] and "score" not in p["clientes"][0]["usinas"][0]
    assert len(enxuto.get_data()) < len(logado.get(TELA + "/dados.json").get_data())


# ── a leitura que não segura o pedido ──────────────────────────────────────────────────────────────────────────────
def test_o_aquecer_faz_a_conta_e_nao_devolve_o_corpo(tela, logado, monkeypatch):
    feitas = []
    real = GT.dados_gerencial
    monkeypatch.setattr(GT, "dados_gerencial", lambda: feitas.append(1) or real())
    r = logado.get(TELA + "/dados.json?aquecer=1")
    assert r.status_code == 204 and r.get_data() == b"" and feitas == [1]


def _fora_do_teste(app, monkeypatch, conta):
    """A regra de verdade só vale fora dos testes (neles a página lê na hora): desliga o TESTING para este pedaço."""
    monkeypatch.setitem(app.config, "TESTING", False)
    monkeypatch.setattr(GT, "dados_gerencial", conta)
    GT._REFAZENDO["thread"] = None
    app.extensions.pop("nexus_gerencial", None)


def test_sem_copia_o_pedido_nao_espera_a_conta_e_a_tela_recebe_montando(app, monkeypatch):
    solta, comecou = threading.Event(), threading.Event()

    def conta():
        comecou.set()
        solta.wait(5)
        app.extensions["nexus_gerencial"].update(dados={"ok": True, "gerado": "nova"}, ts=time.time(), feita=time.time())
        return app.extensions["nexus_gerencial"]["dados"]
    _fora_do_teste(app, monkeypatch, conta)
    with app.app_context():
        t0 = time.time()
        assert GT.dados_gerencial_sem_esperar(1.5) is None and time.time() - t0 < 1    # nem os 1,5 s: não há o que servir
        assert comecou.wait(2)
        primeira = GT._REFAZENDO["thread"]
        assert GT.dados_gerencial_sem_esperar() is None and GT._REFAZENDO["thread"] is primeira   # não começa outra conta
        solta.set()
        primeira.join(5)
        assert GT.dados_gerencial_sem_esperar() == {"ok": True, "gerado": "nova"}


def test_a_copia_vencida_sai_na_hora_e_a_velha_espera_pouco_e_sai_marcada(app, monkeypatch):
    solta = threading.Event()

    def conta():
        solta.wait(5)
        return {}
    _fora_do_teste(app, monkeypatch, conta)
    with app.app_context():
        # vencida (passou de 1 min, não de 5): sai na hora, sem esperar, e a nova se faz por trás
        app.extensions["nexus_gerencial"] = {"dados": {"ok": True, "gerado": "a de antes"}, "ts": time.time() - 90, "feita": time.time() - 90}
        t0 = time.time()
        assert GT.dados_gerencial_sem_esperar(1.5) == {"ok": True, "gerado": "a de antes"} and time.time() - t0 < 0.5
        assert not GT._velha()
        # velha (mais de 5 min): espera a nova pelo prazo e, sem ela, devolve a velha
        app.extensions["nexus_gerencial"].update(feita=time.time() - 600)
        t0 = time.time()
        assert GT.dados_gerencial_sem_esperar(0.3) == {"ok": True, "gerado": "a de antes"}
        assert 0.25 < time.time() - t0 < 2 and GT._velha()
        solta.set()
        GT._REFAZENDO["thread"].join(5)


def test_a_conta_por_tras_que_falha_nao_e_tentada_a_cada_pedido(app, monkeypatch):
    tentativas = []

    def conta():
        tentativas.append(1)
        raise RuntimeError("o banco caiu")
    _fora_do_teste(app, monkeypatch, conta)
    with app.app_context():
        assert GT.dados_gerencial_sem_esperar() is None
        GT._REFAZENDO["thread"].join(5)
        assert GT.dados_gerencial_sem_esperar() is None and GT.dados_gerencial_sem_esperar() is None
        assert tentativas == [1]                                   # só de novo depois de TENTAR_DEPOIS_S
        app.extensions["nexus_gerencial"]["tentar_depois"] = 0
        GT.dados_gerencial_sem_esperar()
        GT._REFAZENDO["thread"].join(5)
        assert tentativas == [1, 1]


def test_o_dados_json_diz_montando_ou_velho_em_vez_de_segurar(tela, logado, monkeypatch):
    monkeypatch.setattr(GT, "dados_gerencial_sem_esperar", lambda espera_s=0.0: None)
    r = logado.get(TELA + "/dados.json")
    assert r.status_code == 200 and r.get_json() == {"ok": False, "montando": True}
    monkeypatch.setattr(GT, "dados_gerencial_sem_esperar", lambda espera_s=0.0: {"ok": True, "gerado": "a de antes", "clientes": []})
    monkeypatch.setattr(GT, "_velha", lambda: True)
    assert logado.get(TELA + "/dados.json").get_json()["velho"] is True
    monkeypatch.setattr(GT, "_velha", lambda: False)
    assert "velho" not in logado.get(TELA + "/dados.json").get_json()


def test_a_pre_carga_faz_a_conta_do_portfolio_junto_com_a_pagina(app):
    pedidos = []

    class Cliente:
        def get(self, url, headers=None):
            pedidos.append(url)

            class R:
                status_code = 204
            return R()
    PC._portfolio_junto(Cliente(), {})
    assert pedidos == [TELA + "/dados.json?aquecer=1"]
    assert PC.PORTFOLIO_JUNTO == "comando/visao-gerencial" and PC.PORTFOLIO_JUNTO in PC.aqueciveis(app)


# ── a tela: o que o script promete ─────────────────────────────────────────────────────────────────────────────────
def test_o_script_trata_o_montando_o_velho_e_o_inicio():
    js = (RAIZ / "nexus" / "static" / "gerencial.js").read_text(encoding="utf-8")
    assert "d.montando" in js and "Montando o portfólio" in js                       # sem cópia: avisa e pede de novo
    assert "if (d.velho) esperarNova(0)" in js and "data-vg-novo" in js              # velha: OFERECE a nova, não troca
    assert 'raiz.getAttribute("data-base")' in js and "location.href = urlDe(o)" in js   # no Início o clique leva à tela


def test_a_tabela_potencia_por_cliente_sem_sublinhado_e_com_o_numero_neutro():
    """Levi, 12/12/2026: "esse sublinhado aí no nome do cliente, enfim, o estilo da tabela também não tô gostando muito"."""
    css = (RAIZ / "nexus" / "static" / "gerencial.css").read_text(encoding="utf-8")
    js = (RAIZ / "nexus" / "static" / "gerencial.js").read_text(encoding="utf-8")
    assert ".vg-tab td.vg-nm a{text-decoration:none}" in css
    # a saúde é número neutro com o ponto da cor (a cor só no estado), e a potência é o número + a barra na mesma linha
    assert "function saude(v)" in js and 'class="vg-sd"><i class="vg-b-' in js and "sem performance" in js
    assert "function potencia(mwp, mx)" in js and "Potência (MWp)" in js and "Saúde média" in js


def test_a_tela_a_90_por_cento_e_o_que_ela_mede_na_janela_vai_dividido_pelo_zoom():
    """Levi, 12/12/2026, vendo o esboço com o navegador em 80%: "ficou melhor em uso de 80%. Então se puder dar um 90%,
    vai". Sob o zoom o Edge mede o mesmo canvas com 1111 (clientWidth) e 1000 (getBoundingClientRect): o mouse no anel
    erraria o cliente em 10% da distância se a conta misturasse as duas medidas."""
    css = (RAIZ / "nexus" / "static" / "gerencial.css").read_text(encoding="utf-8")
    js = (RAIZ / "nexus" / "static" / "gerencial.js").read_text(encoding="utf-8")
    assert ".vg{--vg-z:.9;zoom:var(--vg-z)}" in css
    assert ".vg-barra{position:sticky;top:calc(var(--topo) / var(--vg-z));" in css     # o que gruda no topo desconta o zoom
    assert "function Z()" in js and "function ret(el)" in js
    assert js.count("ev.clientX / z") == 3 and "ev.clientX - " not in js and "ev.clientY - " not in js
    # o retângulo cru da janela só onde a conta é mesmo na janela: o Z, o ret, as gotas (moram no documento) e a rolagem
    assert js.count(".getBoundingClientRect()") == 5
    assert "q[0] * z" in js and "q[1] * z" in js                                        # o bloco do parque vira px da janela


def test_o_simbolo_do_portfolio_segue_o_mouse_na_pagina_inteira():
    """Levi, 12/12/2026: "Eu também não estou vendo o símbolo da grid [...] é em verde, na verdade, né? Seguindo ali o
    mouse" (no esboço ele não aparecia: a máscara não carrega de arquivo local; no Nexus sempre esteve lá)."""
    js = (RAIZ / "nexus" / "static" / "gerencial.js").read_text(encoding="utf-8")
    assert 'window.addEventListener("mousemove", function (ev) { if (SEGUE) SEGUE(ev); }' in js      # um ouvinte só
    assert "SEGUE = function (ev)" in js and "rato.tem = true" in js
    assert "if (!document.body.contains(cv)) { SEGUE = null; return; }" in js           # a capa saiu: para de ouvir
    assert 'document.documentElement.addEventListener("mouseleave"' in js               # saiu da janela: volta a balançar
