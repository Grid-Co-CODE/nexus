"""A Aprovação de OS com a Verificação dentro (22/12/2026, o esboço que o Levi aprovou: "pode construir").

O que estes testes seguram, no quadro falso da Aprovação (16001 Pronta; 15088 e 15002 Em dúvida; 15102 Não OK; 17001 fora):
- a tela antiga saiu do menu e o endereço dela leva para cá com o filtro;
- a nota no cartão e a regra da nota C: a Pronta com C vai para Em dúvida, dizendo os critérios;
- Devolver e Aguardar tiram a OS das colunas para a aba Esperando resposta, cifrados no livro e sem tocar no Fracttal;
  Voltar para decidir devolve ao quadro e resolve a pendência; a OS que mudou no Fracttal volta sozinha;
- quem decide é o PCM, a Supervisão de Campo, o Responsável UFV e o administrador; o cliente e o outro site, nunca;
- ler a OS na hora (3 GET, dublados) e a IA.

Nomes de mentira (repositório público)."""
import json
import re
from pathlib import Path

import pytest
from test_campo_aprovacao_responsavel import _cartao, _coluna, _folios, fila_resp, quadro  # noqa: F401  (fixtures)
from test_campo_aprovacao_supervisor import fila  # noqa: F401  (fixture)
from test_campo_visao import CHAVE, CHAVE_CADASTRO

from nexus.auth import setor_telas
from nexus.cadastro import setor_ids as SID
from nexus.cadastro.cifra import Cofre
from nexus.campo import fracttal, regras_app
from nexus.campo import verificacao_os as VO
from nexus.campo import verificacao_os_ia as VIA
from nexus.campo import verificacao_os_nota as VN
from nexus.campo import verificacao_os_registro as VR

URL = "/t/campo/aprovacao"
RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _limpo(app, monkeypatch):
    """Sem leitura, sem nota e sem decisão guardada; o gravador do livro roda na hora."""
    def zera():
        VO.limpar(), VN.limpar(), VR.esquecer_fila(), VR.limpar()
    zera()
    app.config.update(NEXUS_PESSOA_HMAC=CHAVE, GRIDCO_SQL_TOKEN="token-de-teste")
    monkeypatch.setattr(VR, "_disparar", lambda fn: fn())
    monkeypatch.setattr(VR, "_esperar", lambda s: (_ for _ in ()).throw(RuntimeError("o gravador falhou (teste)")))
    yield
    zera()


def _pessoa(cliente, setor=SID.PCM, monkeypatch=None):
    with cliente.session_transaction() as s:
        s["usuario"] = {"email": "pessoa@exemplo.test", "nome": "Pessoa de Teste", "perfil": ""}
    if monkeypatch is not None:
        monkeypatch.setattr(setor_telas, "setor_da_pessoa",
                            lambda cfg, email, base, sessao: {"id": setor, "nome": "x"} if setor else None)
    return cliente


@pytest.fixture
def decisor(logado, monkeypatch):
    return _pessoa(logado, SID.PCM, monkeypatch)


def _lida(folio, anexos=0, subs=()):
    """A leitura de fundo da OS (as respostas e os anexos), que é o que falta para ela ter nota."""
    VO._DET[folio] = {"v": VO.VERSAO, "chave": "x", "lido_em": 1.0, "subtarefas": list(subs), "recursos": [],
                      "anexos": anexos, "por_tarefa": {str(w["id_work_orders_tasks"]): anexos for w in _tarefas(folio)}}


def _tarefas(folio):
    return [w for w in regras_app._FILA_CACHE.get("linhas") or () if str(w["wo_folio"]) == folio]


def _tela(c, q="?responsavel=*"):
    return c.get(URL + q).get_data(as_text=True)


def _esperando(html):
    i = html.index('data-vq-parte="esperando"')
    return html[i:html.index('data-vq-parte="painel"')]


def _livro(app):
    with app.app_context():
        return VR._ler_banco()


# ── a tela ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_verificacao_saiu_do_menu_e_o_endereco_leva_para_a_aprovacao(quadro, logado):
    from nexus.torres.campo import TORRE
    nomes = [t.nome for t in TORRE.telas]
    assert "Verificação de OS" not in nomes and "Aprovação de OS" in nomes
    r = logado.get("/t/campo/verificacao-os?responsavel=Ciclano+Chefe")
    assert r.status_code == 302 and r.headers["Location"].endswith("/t/campo/aprovacao?responsavel=Ciclano+Chefe")
    assert setor_telas.RENOMEADAS["campo/verificacao-os"] == "campo/aprovacao"
    for arq in ("templates/campo/verificacao_os.html",):
        assert not (RAIZ / "nexus/torres/campo" / arq).exists()


def test_as_quatro_partes_e_os_criterios(quadro, logado):
    html = _tela(logado)
    assert re.findall(r'data-aba="(\w+)"', html) == ["decidir", "esperando", "painel", "criterios"]
    criterios = html[html.index('data-vq-parte="criterios"'):]
    for _k, nome, peso in VN.CRITERIOS:
        assert f"<td>{nome}</td><td class=\"n\">{peso}</td>" in criterios, nome
    assert 'data-vq-parte="decidir" hidden' in _tela(logado, "?responsavel=*&aba=painel")


def test_a_nota_no_cartao_e_a_regra_da_nota_c(quadro, logado):
    html = _tela(logado)
    assert "16001" in _folios(_coluna(html, "pronta"))
    assert "vq-nota--sem" in _cartao(html, "16001")                 # sem a leitura não há nota, e ela não muda a coluna
    _lida("16001")                                                  # lida: sem foto, sem relato e sem código de falha
    html = _tela(logado)
    c = _cartao(html, "16001")
    assert "16001" in _folios(_coluna(html, "duvida")) and "16001" not in _folios(_coluna(html, "pronta"))
    assert 'data-classe="C"' in c and "Nota C: " in c and "vq-nota--sem" not in c
    _lida("15102")                                                  # o que um fato já pôs em Não OK fica em Não OK
    assert "15102" in _folios(_coluna(_tela(logado), "nao_ok"))


def test_o_filtro_da_nota_e_o_painel(quadro, logado):
    _lida("16001"), _lida("15102")
    so_c = _tela(logado, "?responsavel=*&nota=C")
    assert {f for k in ("pronta", "duvida", "nao_ok") for f in _folios(_coluna(so_c, k))} == {"16001", "15102"}
    painel = _tela(logado, "?responsavel=*&aba=painel")
    painel = painel[painel.index('data-vq-parte="painel"'):painel.index('data-vq-parte="criterios"')]
    assert "Onde as 2 OS perdem nota" in painel and "Mais 2 OS ainda sem nota" in painel


def test_a_barra_mostra_de_onde_vem_a_nota_e_o_pe_com_as_decisoes(quadro, decisor):
    _tela(decisor)
    sem = decisor.get(f"{URL}/16001/detalhe").get_data(as_text=True)
    assert 'data-vq-lida="0"' in sem and "ainda não leu as respostas" in sem
    _lida("16001")
    d = decisor.get(f"{URL}/16001/detalhe").get_data(as_text=True)
    assert 'data-vq-lida="1"' in d and all(nome in d for _k, nome, _p in VN.CRITERIOS)
    pe = d[d.index("data-vq-pe "):]
    assert "data-apq-aprovar-de" in pe and 'data-vq="devolver"' in pe and 'data-vq="aguardar"' in pe
    msg = pe[pe.index("<textarea"):pe.index("</textarea>")]
    assert "OS 16001 (Usina" in msg and "\n1. " in msg and "Nota C" not in msg
    dados = json.loads(re.search(r"data-vq-dados>(.*?)</script>", d, re.S).group(1))
    assert dados["linhas"][0]["wo_folio"] == "16001" and set(dados) == {"linhas", "usinas", "detalhe", "pendencias", "falhas"}


# ── devolver, aguardar e voltar ────────────────────────────────────────────────────────────────────────────────────
def _decidir(c, **k):
    return c.post(URL + "/decidir", json=k)


def test_devolver_tira_das_colunas_grava_cifrado_e_a_os_que_mudou_volta_sozinha(app, quadro, decisor):
    _lida("16001", anexos=1)
    html = _tela(decisor)
    antes = html.count("data-vq-espera ")
    r = _decidir(decisor, os="16001", situacao="devolvida", comentario="Olá! Ajuste:\n\n1. Falta a foto da placa.\n2. Falta o relato.")
    assert r.status_code == 200, r.get_data(as_text=True)
    [x] = _livro(app)[VR.ABA_V]
    assert (x["os_folio"], x["situacao"]) == ("16001", "devolvida") and x["classe"] in "ABC"
    assert "foto da placa" not in json.dumps(x, default=str) and "Pessoa de Teste" not in json.dumps(x, default=str)
    corpo = json.loads(Cofre(CHAVE_CADASTRO).decifrar(x["dados_cifrados"], VR.contexto(VR.ABA_V, x["id"])))
    assert corpo["comentario"].startswith("Olá!") and corpo["quem"] == "Pessoa de Teste" and corpo["retrato"]
    html = _tela(decisor)
    assert antes == 0 and not any("16001" in _folios(_coluna(html, k)) for k in ("pronta", "duvida", "nao_ok"))
    linha = _esperando(html)
    assert 'data-folio="16001"' in linha and "Falta a foto da placa; Falta o relato" in linha and "hoje" in linha
    assert "3</b> OS esperando aprovação" in html
    pe = decisor.get(f"{URL}/16001/detalhe").get_data(as_text=True)
    assert 'data-vq="voltar"' in pe and 'data-vq="devolver"' not in pe and "Devolvida ao técnico" in pe
    # o técnico completou a OS no Fracttal: ela volta ao quadro, dizendo por quê
    _tarefas("16001")[0]["note"] = "Trocado o fusível da string 3 e medido 780 V."
    VN.limpar()
    html = _tela(decisor)
    assert 'data-folio="16001"' not in _esperando(html)
    assert re.search(r"Devolvida em \d\d/\d\d, e a OS mudou depois", _cartao(html, "16001"))


def test_aguardar_guarda_de_quem_depende_e_voltar_resolve_a_pendencia(app, quadro, decisor):
    _tela(decisor)
    assert _decidir(decisor, os="15088", situacao="cliente", pendencia={"destino": "Cliente"}).status_code == 400
    ruim = _decidir(decisor, os="15088", situacao="cliente", pendencia={"destino": "Marketing", "descricao": "x y z"})
    assert ruim.status_code == 400 and "Destino" in ruim.get_json()["erro"]
    assert _livro(app)[VR.ABA_V] == [] and _livro(app)[VR.ABA_P] == []          # a recusa não grava pela metade
    r = _decidir(decisor, os="15088", situacao="cliente",
                 pendencia={"destino": "Cliente", "descricao": "Enviar o fusível de 15 A", "previsao": "2026-12-01"})
    assert r.status_code == 200, r.get_data(as_text=True)
    linha = _esperando(_tela(decisor))
    assert "Cliente · Thopen" in linha and "Enviar o fusível de 15 A" in linha and "01/12/2026" in linha and "vencida" in linha
    assert _decidir(decisor, os="15088", situacao="").status_code == 200
    html = _tela(decisor)
    assert "15088" in _folios(_coluna(html, "duvida")) and 'data-folio="15088"' not in _esperando(html)
    with app.app_context():
        [p] = VR.estado(app.config)["pendencias"]
    assert p["status"] == "Resolvida" and len(_livro(app)[VR.ABA_P]) == 2        # o livro só cresce


def test_a_aprovada_so_no_nexus_da_tela_antiga_nao_tira_a_os(app, quadro, decisor):
    with app.app_context():
        VR.enfileirar(app.config, VR.ABA_V, VR.linha_decisao(app.config, folio="15088", situacao="aprovada", nota=90, classe="A",
                                                             comentario="", usina_id=1, agora=VR._agora(), pessoa_id=1,
                                                             pessoa_hmac="h", quem="Pessoa de Teste"))
    assert "15088" in _folios(_coluna(_tela(decisor), "duvida"))
    assert _decidir(decisor, os="15088", situacao="aprovada").status_code == 400


def test_sem_o_livro_a_fila_abre_e_a_aba_diz(quadro, logado, monkeypatch):
    monkeypatch.setattr(VR, "estado", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("banco fora")))
    html = _tela(logado)
    assert "4</b> OS esperando aprovação" in html and "Não consegui ler as decisões agora" in _esperando(html)


# ── quem decide ────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("setor,pode", [(SID.PCM, True), (SID.SUPERVISAO_CAMPO, True), (SID.RESPONSAVEL_UFV, True),
                                        (SID.COS, False), (None, False)])
def test_quem_decide_e_pcm_supervisao_de_campo_e_responsavel_ufv(quadro, logado, monkeypatch, setor, pode):
    c = _pessoa(logado, setor, monkeypatch)
    _tela(c)
    r = _decidir(c, os="15088", situacao="devolvida", comentario="1. Falta a foto")
    assert (r.status_code == 200) is pode, r.get_data(as_text=True)
    if not pode:
        assert r.status_code == 403 and "PCM" in r.get_json()["erro"]
        assert c.post(URL + "/ia", json={"dados": {"os": "15088"}}).status_code == 403
        pe = c.get(f"{URL}/15088/detalhe").get_data(as_text=True)
        assert 'data-vq="devolver"' not in pe and "data-apq-aprovar-de" in pe      # aprovar segue o OS Creator, como antes


def test_o_cliente_e_o_outro_site_sao_recusados(quadro, decisor):
    _tela(decisor)
    fora = {"Origin": "https://outro.exemplo.test"}
    for rota, corpo in (("/decidir", {"os": "15088", "situacao": "devolvida"}), ("/ler/15088", {}), ("/ia", {"dados": {"os": "1"}})):
        assert decisor.post(URL + rota, json=corpo, headers=fora).status_code == 403, rota
    with decisor.session_transaction() as s:
        s["via"] = "cliente"
    assert _decidir(decisor, os="15088", situacao="devolvida").status_code in (302, 401, 403)


# ── ler na hora e a IA ─────────────────────────────────────────────────────────────────────────────────────────────
def test_ler_na_hora_so_a_os_da_fila_e_a_nota_sai(quadro, logado, monkeypatch):
    _tela(logado)
    chamadas = []
    monkeypatch.setattr(fracttal, "ler", lambda path: chamadas.append(path) or {"data": []})
    assert logado.post(URL + "/ler/16001").get_json()["ok"] and len(chamadas) == 3
    assert 'data-vq-lida="1"' in logado.get(f"{URL}/16001/detalhe").get_data(as_text=True)
    assert logado.post(URL + "/ler/99999").status_code == 404 and len(chamadas) == 3
    monkeypatch.setattr(fracttal, "ler", lambda path: (_ for _ in ()).throw(fracttal.Recusado("429")))
    assert logado.post(URL + "/ler/15102").status_code == 503


def test_a_ia_devolve_a_analise(quadro, decisor, monkeypatch):
    monkeypatch.setattr(VIA, "analisar", lambda cfg, dados, usina_id=None, quem="": {
        "ok": True, "analise": {"classificacao": "A", "parecer": "Boa."}, "servido_por": "modelo-x", "custo_usd": 0.001, "ms": 9})
    r = decisor.post(URL + "/ia", json={"dados": {"os": "100"}, "usina_id": 1}).get_json()
    assert r["ok"] and r["analise"]["classificacao"] == "A" and r["modelo"] == "modelo-x"
    assert decisor.post(URL + "/ia", json={"dados": {}}).status_code == 400
