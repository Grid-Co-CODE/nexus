"""O dossiê pronto quando a pessoa pergunta (29/11/2026). Levi: "Por que o Next está demorando tanto para montar o
dossiê? Sendo que já era para ele vir montado [...] Bora otimizar nosso tempo, sem perder qualidade".

O que a medida mostrou (no banco real, num processo novo; DESEMPENHO.md): o dossiê é montado na hora da pergunta, de
propósito (é o "de agora"), e montar o texto leva 0,3 a 0,8 s quando as fontes estão prontas. A demora era das fontes
que não estavam: a programação do PCM numa cópia de 10 min que vencia e se relia na frente da pergunta (3,6 s, até 14 s
com o banco ocupado), as leituras de 1 e 2 min das outras telas, e, depois de cada deploy, tudo frio (48 a 55 s, 35 s
deles a conta da carteira inteira). O que se prova:
- a fonte do dossiê que serve a todas as usinas (a programação, os contratos) volta NA HORA quando vence, e se relê por
  trás; só sem cópia nenhuma (ou velha demais) a pergunta espera a leitura;
- o dossiê se monta antes da pergunta: quando a pessoa vai escrever (a caixa da usina), quando clica na usina do Painel e
  na pré-carga depois do deploy, pelo `dossie.md?aquecer=1`, que monta e não devolve o texto."""
import re
import time
from pathlib import Path

from test_campo_responsaveis import tela  # noqa: F401  (tela é fixture)
from test_campo_visao import banco  # noqa: F401  (banco é fixture)

RAIZ = Path(__file__).resolve().parent.parent


def _guarda(app):
    return app.extensions.setdefault("nexus_dossie_fontes", {})


def test_a_fonte_vencida_volta_na_hora_e_se_rele_por_tras(app, monkeypatch):
    from nexus.torres import comando as TC
    lidas, por_tras = [], []
    monkeypatch.setattr(TC, "_por_tras", lambda f: por_tras.append(f))
    with app.test_request_context():
        assert TC._guardado_do_dossie(("programacao", 1), lambda: lidas.append(1) or "a de antes") == "a de antes"
        assert lidas == [1] and not por_tras
        # venceu (os 10 min): a cópia de antes volta, sem ler na frente da pergunta
        fim, valor = _guarda(app)[("programacao", 1)]
        _guarda(app)[("programacao", 1)] = (time.time() - 1, valor)
        assert TC._guardado_do_dossie(("programacao", 1), lambda: lidas.append(2) or "a nova") == "a de antes"
        assert lidas == [1] and len(por_tras) == 1
        # a 2ª pergunta durante a releitura não pede outra
        assert TC._guardado_do_dossie(("programacao", 1), lambda: lidas.append(3) or "outra") == "a de antes"
        assert len(por_tras) == 1
    por_tras[0]()                                       # a releitura por trás (numa thread, com o contexto do app)
    assert lidas == [1, 2]
    with app.test_request_context():
        assert TC._guardado_do_dossie(("programacao", 1), lambda: lidas.append(4) or "x") == "a nova"
    assert lidas == [1, 2]


def test_a_releitura_que_falha_por_tras_deixa_a_copia_de_antes(app, monkeypatch):
    from nexus.torres import comando as TC
    por_tras = []
    monkeypatch.setattr(TC, "_por_tras", lambda f: por_tras.append(f))
    with app.test_request_context():
        TC._guardado_do_dossie(("contratos", 1), lambda: {"fichas": 1})
        _fim, valor = _guarda(app)[("contratos", 1)]
        _guarda(app)[("contratos", 1)] = (time.time() - 1, valor)

        def fora():
            raise RuntimeError("banco fora")
        assert TC._guardado_do_dossie(("contratos", 1), fora) == {"fichas": 1}
    por_tras[0]()                                       # falhou: o erro vai para o log, a cópia fica
    with app.test_request_context():
        assert TC._guardado_do_dossie(("contratos", 1), fora) == {"fichas": 1}
    assert len(por_tras) == 2                           # e a próxima pergunta tenta reler de novo, por trás


def test_a_copia_velha_demais_espera_a_leitura(app, monkeypatch):
    """Passou de 1 h da hora em que venceu (o Nexus parado de madrugada, ninguém perguntando): a pergunta espera a
    leitura de agora, para não responder com a programação de ontem."""
    from nexus.torres import comando as TC
    por_tras = []
    monkeypatch.setattr(TC, "_por_tras", lambda f: por_tras.append(f))
    with app.test_request_context():
        TC._guardado_do_dossie(("programacao", 2), lambda: "a de ontem")
        _fim, valor = _guarda(app)[("programacao", 2)]
        _guarda(app)[("programacao", 2)] = (time.time() - TC.DOSSIE_FONTE_VELHA_S - 1, valor)
        assert TC._guardado_do_dossie(("programacao", 2), lambda: "a de agora") == "a de agora"
    assert not por_tras


def test_o_aquecer_monta_o_dossie_e_nao_devolve_o_texto(tela, logado, monkeypatch):
    from nexus.torres import comando as TC
    montados = []
    real = TC._dossie
    monkeypatch.setattr(TC, "_dossie", lambda uid: montados.append(uid) or real(uid))
    r = logado.get("/t/campo/usinas/1/dossie.md?aquecer=1")
    assert r.status_code == 204 and r.get_data() == b"" and montados == [1]
    assert r.headers["Cache-Control"] == "no-store"
    assert logado.get("/t/campo/usinas/999/dossie.md?aquecer=1").status_code == 404
    # sem o aquecer, o texto de sempre
    assert logado.get("/t/campo/usinas/1/dossie.md").get_data(as_text=True).startswith("# Dossiê da usina Altair")


def test_a_caixa_da_usina_aquece_o_dossie_quando_a_pessoa_vai_escrever(tela, logado):
    h = logado.get("/t/campo/usinas/1/ia?parcial=1").get_data(as_text=True)
    assert 'data-ia-dossie-url="/t/campo/usinas/1/dossie.md?aquecer=1"' in h
    js = (RAIZ / "nexus" / "static" / "comando" / "ia.js").read_text(encoding="utf-8")
    # ao entrar na caixa de texto (o foco), uma vez por minuto por caixa: o dossiê se monta enquanto a pessoa escreve
    assert "document.addEventListener('focusin', aquecerDossie)" in js and "data-ia-dossie-url" in js
    assert "document.addEventListener('input', aquecerDossie)" in js        # e de novo enquanto digita
    assert re.search(r"AQUECER_DE_NOVO_MS\s*=\s*60000", js)


def test_a_caixa_da_carteira_nao_aquece_dossie_de_usina(tela, logado):
    # o atributo só na caixa da usina: a da carteira (e a dos Insights) tem o `ia_base` e não tem o dossiê de uma usina
    h = logado.get("/t/campo/usinas/ia?parcial=1").get_data(as_text=True)
    assert "data-ia-url=" in h and "data-ia-dossie-url" not in h


def test_o_clique_na_usina_do_painel_ja_monta_o_dossie():
    """Desde 25/12/2026 quem monta é o pedido da frase e dos ofensores da usina clicada (`/ia/insights`), que precisa do
    mesmo dossiê: um pedido só, em vez de dois."""
    tpl = (RAIZ / "nexus" / "torres" / "campo" / "templates" / "campo" / "responsaveis.html").read_text(encoding="utf-8")
    assert "fetch(nexusRota('/t/campo/usinas/' + id + '/ia/insights')," in tpl and "aquecer=1" not in tpl


def test_a_pre_carga_depois_do_deploy_monta_o_dossie_da_primeira_usina():
    """Depois de cada deploy tudo esfria (a 1ª pergunta montava o dossiê em 48 a 55 s): a pré-carga, que já abre o
    prontuário da 1ª usina, monta o dossiê dela também, e as fontes do dossiê que servem a todas ficam prontas."""
    from nexus.auth import pre_carga as PC
    pedidos = []

    class Cliente:
        def get(self, url, headers=None):
            pedidos.append(url)

            class R:
                status_code = 200
            return R()
    PC._prontuario_junto(Cliente(), {}, '<a href="/t/campo/usinas/60">Marabá 200</a>')
    assert pedidos == ["/t/campo/usinas/60", "/t/campo/usinas/60/dossie.md?aquecer=1"]
