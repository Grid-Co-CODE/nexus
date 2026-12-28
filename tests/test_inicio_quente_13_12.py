"""O Início já vem carregado, ocupa a largura toda e tem o cabeçalho numa linha só (13/12/2026).

Levi, 12/12/2026, com os cinco Inícios no ar: "sobre o início, ele já tem que vir carregado, tá? E a gente pode bolar uma
forma de esquentar toda manhã, algo do tipo. Mas está demorando muito para carregar administrador, performance,
segurança, chamados, PCM, e tem que ser responsivo com a tela, entendeu? Eu abri aqui e tem muito espaço lateral [...] E
esse ver início como, ele pode estar na mesma linha de visão geral, atualizações e sugestões, só que no extremo direito.
[...] Essa mensagem aí segue em parágrafo, mas ele poderia ficar como uma notificação ali em paralelo com o nome início".

O caso do "demorando": cada deploy esvaziava as cópias e a 1ª abertura via "Lendo..." até a leitura fria acabar (medido
em 12/12, banco real: Segurança 10,5 s, PCM 4,9 s, o portfólio 23 s). Os dados dos testes são inventados.
"""
import json
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from nexus import inicio as INI
from nexus.inicio import chamados as CH
from nexus.inicio import chamados_vista as CV
from nexus.inicio import comando as CO
from nexus.inicio import pcm as PCM
from nexus.inicio import pcm_vista as PV
from nexus.inicio import quente as Q
from nexus.inicio import seguranca as SEG
from nexus.inicio import seguranca_vista as SV
from nexus.inicio import zeladoria as ZEL
from nexus.inicio.copia import Copia
from nexus.performance import inicio as IP
from nexus.torres.comando import gerencial_tela as GT

from conftest import SENHA_TESTE
from test_campo_responsaveis import tela  # noqa: F401  (tela é fixture)
from test_campo_visao import banco  # noqa: F401  (banco é fixture)
from test_inicio_comando_12_12 import _montado

RAIZ = Path(__file__).resolve().parent.parent
BRT = timezone(timedelta(hours=-3))


def _entrar(cliente):
    assert cliente.post("/entrar", data={"senha": SENHA_TESTE}).status_code == 302
    with cliente.session_transaction() as s:
        s["admin"] = True
    return cliente


# ── a cópia: aquece na thread de quem chama e diz quando está renovando ─────────────────────────────────────────
def test_o_aquecer_da_copia_le_agora_e_nao_comeca_uma_segunda_leitura(app):
    lidas = []
    c = Copia("teste", {"a": lambda app: lidas.append(1) or {"ok": True, "n": len(lidas)}})
    assert c.aquecer(app) is True and lidas == [1]
    lido = c.ler(app)
    assert lido["lido"] and lido["partes"]["a"]["n"] == 1 and lido["renovando"] is False
    c._em_curso = True                              # outra releitura em curso (a da página que alguém abriu)
    assert c.aquecer(app) is False and lidas == [1]
    assert c.ler(app)["renovando"] is True          # e quem lê fica sabendo que a nova está vindo
    c._em_curso = False
    assert c.aquecer(app) is True and lidas == [1, 1] and c._em_curso is False


def test_a_copia_vencida_sai_na_hora_dizendo_que_renova(app, monkeypatch):
    solta, comecou = threading.Event(), threading.Event()

    def lenta(app):
        comecou.set()
        solta.wait(5)
        return {"ok": True, "n": 2}
    c = Copia("teste", {"a": lambda app: {"ok": True, "n": 1}}, validade_s=60)
    c.atualizar(app)
    c.fontes = {"a": lenta}
    c._c["t"] -= 120                                # a cópia venceu há um minuto
    monkeypatch.setitem(app.config, "TESTING", False)
    t0 = time.time()
    lido = c.ler(app)
    assert time.time() - t0 < 0.5 and lido["partes"]["a"]["n"] == 1 and lido["renovando"] is True
    assert comecou.wait(2)
    assert c.ler(app)["renovando"] is True          # enquanto a nova não chega, segue dizendo
    solta.set()
    for _ in range(50):
        if not c._em_curso:
            break
        time.sleep(0.05)
    depois = c.ler(app)
    assert depois["partes"]["a"]["n"] == 2 and depois["renovando"] is False


def test_o_bloco_pede_de_novo_enquanto_a_copia_renova(app):
    # Segurança e PCM: com a cópia em dia a página não pergunta; renovando, busca o bloco de novo
    for vista in (SV.vista, PV.vista):
        assert vista({"lido": True, "partes": {}, "lido_em": "13/12 10:00", "renovando": False})["espera"] is False
        assert vista({"lido": True, "partes": {}, "lido_em": "13/12 10:00", "renovando": True})["espera"] is True
    hoje = datetime(2026, 12, 13).date()
    assert CV.vista({"lido": True, "partes": {}, "renovando": False}, hoje)["espera"] is False
    assert CV.vista({"lido": True, "partes": {}, "renovando": True}, hoje)["espera"] is True
    # Performance: a cópia diz que renova e a vista leva isso para a espera
    IP.limpar()
    assert IP.copia(app)["renovando"] is False
    IP._EM_CURSO[0] = True
    try:
        assert IP.copia(app)["renovando"] is True
    finally:
        IP._EM_CURSO[0] = False
    assert 'bool(c.get("renovando"))' in (RAIZ / "nexus/performance/inicio_vista.py").read_text(encoding="utf-8")


def test_o_aquecer_da_performance_nao_comeca_uma_segunda_leitura(app, monkeypatch):
    feitas = []
    monkeypatch.setattr(IP, "atualizar", lambda app: feitas.append(1) or IP._EM_CURSO.__setitem__(0, False))
    assert IP.aquecer(app) is True and feitas == [1]
    IP._EM_CURSO[0] = True
    try:
        assert IP.aquecer(app) is False and feitas == [1]
    finally:
        IP._EM_CURSO[0] = False


# ── a ronda ────────────────────────────────────────────────────────────────────────────────────────────────────
def test_todo_inicio_do_registro_tem_o_aquecer():
    for _parte, _sid, caminho, _lib in INI.INICIOS:
        assert callable(getattr(INI._modulo(caminho), "aquecer", None)), caminho


def test_a_ronda_le_cada_inicio_e_o_que_falha_nao_leva_os_outros(app, monkeypatch):
    lidos = []
    monkeypatch.setattr(CO, "aquecer", lambda app: lidos.append("comando"))
    monkeypatch.setattr(IP, "aquecer", lambda app: lidos.append("performance"))
    monkeypatch.setattr(SEG, "aquecer", lambda app: (_ for _ in ()).throw(TimeoutError("o banco não respondeu")))
    monkeypatch.setattr(CH, "aquecer", lambda app: lidos.append("chamados"))
    monkeypatch.setattr(PCM, "aquecer", lambda app: lidos.append("pcm"))
    monkeypatch.setattr(ZEL, "aquecer", lambda app: lidos.append("zeladoria"))        # entrou no registro em 26/12/2026
    # 14/12/2026: a aba Usinas não é de um setor, mas guarda cópia e entra na ronda, no fim (`quente.ABAS`)
    from nexus.inicio import usinas as US
    monkeypatch.setattr(US, "aquecer", lambda app: lidos.append("usinas"))
    from nexus.cadastro import emergencia as EMG                                      # 28/12/2026: as fichas de emergência
    monkeypatch.setattr(EMG, "aquecer", lambda app: lidos.append("emergencia"))
    Q.desligar()
    out = Q.aquecer_todos(app)
    assert lidos == ["comando", "performance", "chamados", "pcm", "zeladoria", "usinas", "emergencia"]
    assert out["seguranca"] == "TimeoutError" and all(isinstance(out[p], float) for p in lidos)
    assert Q.estado()["rondas"] == 1 and Q.estado()["ultima"] == out
    # na volta do boot cada um espera a vez dele na fila de subida
    vezes = []

    class Vez:
        def __init__(self, nome):
            vezes.append(nome)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    Q.aquecer_todos(app, vez=Vez)
    assert vezes == ["nexus-inicio-" + p for p in ("comando", "performance", "seguranca", "chamados", "pcm", "zeladoria",
                                                   "usinas", "emergencia")]
    # com um registro de fora (os testes), só ele: as abas entram com o registro de verdade
    assert set(Q.aquecer_todos(app, registro=(("comando", None, "nexus.inicio.comando", False),))) == {"comando"}
    Q.desligar()


def test_a_ronda_vale_das_5h30_as_20h():
    dia = lambda h, m: datetime(2026, 12, 14, h, m, tzinfo=BRT)      # noqa: E731
    assert not Q.na_janela(dia(5, 29)) and Q.na_janela(dia(5, 30)) and Q.na_janela(dia(12, 0))
    assert Q.na_janela(dia(19, 59)) and not Q.na_janela(dia(20, 0)) and not Q.na_janela(dia(2, 0))
    assert Q.RONDA_S == 15 * 60


def test_a_ronda_nao_roda_nos_testes_nem_sem_a_pre_carga_e_roda_no_servidor(app, monkeypatch):
    Q.desligar()
    assert Q.ligar(app) is False and Q._E["thread"] is None                  # nos testes, nada
    monkeypatch.setitem(app.config, "TESTING", False)
    monkeypatch.setitem(app.config, "NEXUS_PRE_CARGA", "0")
    assert Q.ligar(app) is False                                             # com a pré-carga desligada, também não
    monkeypatch.setitem(app.config, "NEXUS_PRE_CARGA", "1")
    voltas, janela = [], [True, False, True]
    monkeypatch.setattr(Q, "aquecer_todos", lambda app, registro=None, vez=None: voltas.append("boot" if vez else "ronda"))
    monkeypatch.setattr(Q, "na_janela", lambda agora=None: janela.pop(0))
    assert Q.ligar(app, dormir=lambda s: None, voltas=3) is True
    assert Q.ligar(app) is False                                             # uma thread só
    Q._E["thread"].join(5)
    assert voltas == ["boot", "ronda", "ronda"]                              # a volta do boot e, fora do horário, nada
    Q.desligar()


def test_quem_liga_a_ronda_e_o_servir_e_o_app_e_nunca_o_create_app():
    for arq in ("servir.py", "app.py"):
        assert "inicio_quente.ligar(app)" in (RAIZ / arq).read_text(encoding="utf-8"), arq
    assert "quente" not in (RAIZ / "nexus/__init__.py").read_text(encoding="utf-8")


# ── o portfólio do administrador já vem na página ───────────────────────────────────────────────────────────────
def test_o_portfolio_refeito_pela_ronda_so_quando_venceu(app, monkeypatch):
    feitas = []

    def conta():
        feitas.append(1)
        app.extensions["nexus_gerencial"].update(dados={"ok": True, "gerado": "nova"}, ts=time.time(), feita=time.time())
        return app.extensions["nexus_gerencial"]["dados"]
    monkeypatch.setattr(GT, "dados_gerencial", conta)
    GT._REFAZENDO["thread"] = None
    app.extensions["nexus_gerencial"] = {"dados": {"ok": True, "gerado": "em dia"}, "ts": time.time(), "feita": time.time()}
    assert GT.aquecer(app) is False and feitas == []                         # em dia: fica
    app.extensions["nexus_gerencial"]["ts"] = time.time() - 90
    assert GT.aquecer(app) is True and feitas == [1]                         # vencida: refeita, e quem chamou esperou
    assert app.extensions["nexus_gerencial"]["dados"]["gerado"] == "nova"
    app.extensions.pop("nexus_gerencial", None)


def test_a_copia_do_portfolio_vai_dentro_da_pagina_e_conta_nenhuma_e_feita_na_frente(tela, cliente, app, monkeypatch):
    d = _montado()
    contas = []
    monkeypatch.setattr(GT, "dados_gerencial", lambda: contas.append(1) or d)
    app.extensions["nexus_gerencial"] = {"dados": d, "ts": time.time(), "feita": time.time()}
    v = CO.bloco(app)
    assert v["inicial"]["nivel"] == "portfolio" and v["inicial"]["totais"] == d["totais"] and "velho" not in v["inicial"]
    assert "score" not in str(v["inicial"])                                  # a enxuta, a mesma do dados.json do Início
    html = _entrar(cliente).get("/?setor=comando").get_data(as_text=True)
    ini = html.split('<script type="application/json" id="vg-inicial">', 1)[1].split("</script>", 1)[0]
    veio = json.loads(ini)
    assert veio["ok"] and veio["gerado"] == d["gerado"] and [c["cliente"] for c in veio["clientes"]] == [c["cliente"] for c in d["clientes"]]
    assert veio["totais"] == d["totais"]
    # com a cópia na página o recado de leitura nasce escondido, e a capa não tem o "Lendo" dentro dela
    assert '<p class="ip-lendo" data-topo="lendo" role="status" hidden>' in html
    assert '<div id="vg-tela" aria-live="polite"></div>' in html
    # a cópia velha (mais de 5 min) vai marcada: a tela mostra de quando é e oferece a nova
    app.extensions["nexus_gerencial"]["feita"] = time.time() - 600
    assert CO.bloco(app)["inicial"]["velho"] is True
    assert contas == []
    # sem cópia (o Nexus acabou de subir): nada vai na página, o recado aparece e a página pede o portfólio
    app.extensions.pop("nexus_gerencial", None)
    html = cliente.get("/?setor=comando").get_data(as_text=True)
    assert "vg-inicial" not in html and '<p class="ip-lendo" data-topo="lendo" role="status">Lendo o portfólio.' in html
    assert contas == []


def test_fora_dos_testes_a_copia_vencida_sai_na_pagina_e_a_nova_comeca_por_tras(app, monkeypatch):
    solta, comecou = threading.Event(), threading.Event()

    def conta():
        comecou.set()
        solta.wait(5)
        return {}
    monkeypatch.setitem(app.config, "TESTING", False)
    monkeypatch.setattr(GT, "dados_gerencial", conta)
    GT._REFAZENDO["thread"] = None
    app.extensions["nexus_gerencial"] = {"dados": {"ok": True, "gerado": "a de antes"}, "ts": time.time() - 90, "feita": time.time() - 90}
    t0 = time.time()
    dados, velha = GT.copia_na_hora(app)
    assert dados == {"ok": True, "gerado": "a de antes"} and velha is False and time.time() - t0 < 0.5
    assert comecou.wait(2)
    solta.set()
    GT._REFAZENDO["thread"].join(5)
    app.extensions.pop("nexus_gerencial", None)


def test_a_capa_desenha_da_copia_que_veio_na_pagina():
    js = (RAIZ / "nexus/static/gerencial.js").read_text(encoding="utf-8")
    assert 'document.getElementById("vg-inicial")' in js and "JSON.parse(veio.textContent)" in js
    assert "if (INICIAL && INICIAL.ok) { D = INICIAL; ler(); desenhar(); if (INICIAL.velho) esperarNova(0); }" in js
    assert "else carregar(0);" in js                                         # sem ela, pede como antes
    # no Início o recado de leitura fica no parágrafo do bloco (que vai ao lado do título); na tela, dentro dela
    assert 'document.querySelector("#ip > [data-topo]")' in js and 'new CustomEvent("nexus:inicio-aviso")' in js
    assert "if (!recado(montando)) tela.innerHTML" in js


# ── o cabeçalho: o seletor na linha das abas, o recado ao lado do título, a largura toda ────────────────────────
def test_o_ver_o_inicio_como_fica_na_linha_das_abas_na_ponta_direita(tela, cliente):
    html = _entrar(cliente).get("/?setor=pcm").get_data(as_text=True)
    linha = html.split('<div class="ini-abas">', 1)[1].split("</div>", 1)[0]
    assert 'class="gc-subabas"' in linha and ">Visão geral</a>" in linha and ">Sugestões" in linha
    assert linha.index('class="gc-subabas"') < linha.index('class="ip-setores"')      # as abas, depois o seletor
    assert "Ver o Início como" in linha and 'class="ip-setores-op"' in linha
    assert 'href="/?setor=pcm" class="ip-on" aria-current="page"' in linha
    assert html.count('class="ip-setores"') == 1                                      # não há mais a linha só dele
    assert html.index('<div class="ini-abas">') < html.index('id="ip"')
    # as outras abas do Início seguem com a linha delas, sem o seletor
    for aba in ("atualizacoes", "sugestoes"):
        outra = cliente.get("/?aba=" + aba).get_data(as_text=True)
        assert '<div class="ini-abas">' in outra and "ip-setores" not in outra
    css = (RAIZ / "nexus/static/nexus.css").read_text(encoding="utf-8")
    assert ".ini-abas{display:flex;flex-wrap:wrap;align-items:flex-end;justify-content:space-between" in css
    assert ".ini-abas>.gc-subabas{border-bottom:0;margin:0}" in css
    assert "margin:0 0 5px auto" in (RAIZ / "nexus/static/inicio-setor.css").read_text(encoding="utf-8")


def test_o_recado_do_bloco_vai_ao_lado_do_titulo(tela, cliente):
    SEG.limpar()
    html = _entrar(cliente).get("/?setor=seguranca").get_data(as_text=True)
    topo = html.split('<div class="ini-topo">', 1)[1].split("</div></div>", 1)[0]
    assert '<h1 class="titulo-pagina">Início</h1>' in topo and 'id="ini-aviso" role="status" hidden>' in topo
    assert '<p class="ip-lendo" data-topo="lendo" role="status">Lendo as telas da Segurança' in html
    assert html.index("inicio-setor.css") < html.index('<div class="ini-topo">')      # o desenho chega antes do título
    # todo recado do topo dos blocos vem marcado; o script o copia para o lado do título e o CSS o tira do lugar
    marcas = {"_inicio_performance.html": ("lendo", "velho", "falha"), "_inicio_seguranca.html": ("lendo", "velho"),
              "_inicio_chamados.html": ("lendo", "velho", "falha"), "_inicio_pcm.html": ("lendo",),
              "_inicio_comando.html": ("lendo",)}
    for arq, tipos in marcas.items():
        t = (RAIZ / "nexus/templates" / arq).read_text(encoding="utf-8")
        for tipo in tipos:
            assert f'data-topo="{tipo}" role="status"' in t, (arq, tipo)
        assert '<p class="ip-lendo" role="status">' not in t and '<p class="ip-velho" role="status">' not in t
    js = (RAIZ / "nexus/static/inicio-setor.js").read_text(encoding="utf-8")
    assert 'document.getElementById("ini-aviso")' in js and 'r.querySelectorAll("[data-topo]")' in js
    assert "if (ps[i].hidden) continue;" in js and "lugar.hidden = !n;" in js
    assert "atual.replaceWith(novo); reabrir(a); avisar();" in js                     # a cada troca do bloco
    assert 'document.addEventListener("nexus:inicio-aviso", avisar)' in js
    css = (RAIZ / "nexus/static/inicio-setor.css").read_text(encoding="utf-8")
    assert ".ini-topo~#ip [data-topo]{display:none}" in css
    assert ".ini-av--velho::before{background:var(--alerta-cheio)}" in css and ".ini-av--falha::before{background:var(--critico-cheio)}" in css
    assert "animation" not in css.split(".ini-topo{", 1)[1].split(".ini-topo~#ip", 1)[0]   # sem pulsar


def test_quem_nao_tem_inicio_de_setor_segue_com_o_titulo_de_antes(tela, cliente, monkeypatch):
    from nexus.auth import setor_telas
    from nexus.cadastro import setor_ids as SID
    monkeypatch.setattr(setor_telas, "acesso", lambda: {"tudo": True, "telas": set(), "erro": "",
                                                        "setor": {"id": SID.ZELADORIA, "nome": "x"}})
    assert cliente.post("/entrar", data={"senha": SENHA_TESTE}).status_code == 302
    with cliente.session_transaction() as s:
        s["admin"] = False
    html = cliente.get("/").get_data(as_text=True)
    assert '<h1 class="titulo-pagina">Início</h1>' in html and "ini-topo" not in html and "inicio-setor.css" not in html
    assert '<div class="ini-abas">' in html and "ip-setores" not in html


def test_o_inicio_ocupa_a_largura_toda():
    css = (RAIZ / "nexus/static/inicio-setor.css").read_text(encoding="utf-8")
    assert ".ip{max-width:none}" in css and "max-width:1280px" not in css
