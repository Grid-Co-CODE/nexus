"""O problema escrito do caso de ETM (Levi, 05/12/2026, rodada 2 da gaveta: "O problema" mostrava o título da OS, "Teste
dos sensores...", que não é o problema). Quem age no caso escreve o problema (lápis, campo de uma linha, Salvar/Cancelar);
o evento novo `problema` vai ao livro dos casos com o texto só cifrado, e o texto escrito vale no lugar do derivado na
gaveta, no cartão do Quadro e na Lista. Na linha do tempo: "<quem> mudou o problema para" com o texto embaixo (o
estilo A, Levi, 06/12/2026).

Banco de mentira (`pg_falso`), as cópias do Fracttal dubladas (o `_dublar` das ações) e o cadastro de mentira da tela.
Nenhuma usina, cliente ou pessoa real."""
import json

import pytest

from etm_casos_apoio import ev, liga
from test_engenharia_acompanhamento import _como
from test_engenharia_etm import banco  # noqa: F401
from test_performance_etm_casos_acoes import OS_ALFA, PESSOA_A, VIRADA, _dublar
from test_performance_etm_casos_gaveta import _no_node
from test_performance_etm_casos_tela import (DE_FORA, PERFORMANCE, PESSOA_B, SAME, TEXTO_PERIGOSO, _html, _secao,
                                             _semear, tela)  # noqa: F401
from nexus.auth import setor_telas as ST
from nexus.dados import dominios
from nexus.engenharia import acompanhamento as AC
from nexus.performance.etm import acoes, conferencia, leitura, livro, retrato
from nexus.performance.etm.casos import montar

URL = "/t/performance/etm"
ESCAPADO = "&lt;script&gt;alert(1)&lt;/script&gt; sem leitura"


@pytest.fixture
def mesa(banco, monkeypatch):  # noqa: F811
    est = _dublar(monkeypatch)
    est.update(acesso=PERFORMANCE, fracttal_pedidos=[])
    monkeypatch.setattr(leitura, "pedir_releitura", lambda app=None, esperar=False, forcar=False: None)
    monkeypatch.setattr(conferencia, "pedir", lambda app: None)
    monkeypatch.setattr(ST, "acesso", lambda: est["acesso"])
    livro.gravar_com(lambda antes: [VIRADA])
    est["os"] = [OS_ALFA]                       # a Alfa (usina 1) em Aberto, com a OS pai "Corretiva · ETM"
    livro.limpar()
    yield est
    livro.limpar()


def _faz(uid, acao, quem=PESSOA_A, pode=True, **dados):
    r = acoes.executar(livro.caso_id_da_usina(uid), acao, dados, quem, pode)
    livro.limpar()
    return r


def _eventos(uid):
    return [e for e in livro._reler()["eventos"] if AC._int(e.get("usina_id")) == uid]


def _gaveta(cli, uid, quem=PESSOA_A):
    r = _como(cli, quem).get(f"{URL}/caso/{livro.caso_id_da_usina(uid)}")
    assert r.status_code == 200
    return r.get_json()


# ── o evento e a ação ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_evento_problema_esta_na_lista_fechada():
    assert "problema" in dominios.EVENTOS_CASO_ETM and "problema" in acoes.ACOES


def test_quem_age_escreve_o_problema_e_o_texto_vai_so_cifrado(mesa):
    r = _faz(1, "problema", texto="  A ETM lê zero\n desde 01/12 ")
    assert r["mensagem"] == "Problema salvo."
    (e,) = _eventos(1)
    assert e["evento"] == "problema" and "lê zero" not in json.dumps(e, ensure_ascii=False)
    assert livro.abrir(AC._cofre(), e)["texto"] == "A ETM lê zero desde 01/12"
    c = retrato.retrato().casos[1]
    assert c.atual.problema_id == str(e["id"]) and c.estado == "abe"      # o problema não muda o estado


def test_o_problema_tem_teto_e_nao_repete(mesa):
    with pytest.raises(AC.Recusada, match="Escreva o problema"):
        _faz(1, "problema", texto="   ")
    with pytest.raises(AC.Recusada, match="Até 120 caracteres no problema: o texto tem 121"):
        _faz(1, "problema", texto="x" * 121)
    _faz(1, "problema", texto="x" * 120)
    with pytest.raises(AC.Recusada, match="O problema do caso já é esse"):
        _faz(1, "problema", texto=" " + "x" * 120)
    assert len(_eventos(1)) == 1


def test_so_quem_age_e_so_no_caso_em_andamento(mesa):
    with pytest.raises(AC.Recusada, match="Só o setor Performance"):
        _faz(1, "problema", pode=False, texto="lê zero")
    with pytest.raises(AC.Recusada, match="não está em andamento"):
        _faz(9, "problema", texto="lê zero")                           # a usina 9 está Resolvida
    assert _eventos(1) == [] and [e["evento"] for e in _eventos(9)] == ["migracao"]


def test_a_dobra_ignora_o_problema_fora_do_andamento():
    # o `problema` que cai depois do resolvido (duas abas) não muda nada; o do ciclo novo vale só nele
    linhas = [ev("migracao", "2026-11-20T03:00:00Z", usina_id=9, estado_para="res", data_id_conclusao=20261101),
              ev("problema", "2026-11-21T03:00:00Z", usina_id=9, id="p1")]
    casos, contas = montar(linhas, [], {}, {}, liga)
    assert casos[9].atual.problema_id == "" and contas["ignorados"] == 1
    linhas += [ev("reaberto", "2026-11-22T03:00:00Z", usina_id=9, ciclo=2),
               ev("problema", "2026-11-23T03:00:00Z", usina_id=9, ciclo=2, id="p2")]
    casos, _ = montar(linhas, [], {}, {}, liga)
    assert casos[9].atual.problema_id == "p2" and casos[9].ciclos[0].problema_id == ""


# ── a gaveta, o Criar OS e a linha do tempo ───────────────────────────────────────────────────────────────────────────
def test_a_gaveta_mostra_o_problema_escrito_no_lugar_do_titulo_da_os(mesa, cliente):
    g = _gaveta(cliente, 1)
    assert g["frase"] == "Corretiva · ETM" and g["problema"] == "" and g["problema_escrito"] is False
    assert "problema" in g["acoes"]
    _faz(1, "problema", texto="A ETM lê zero desde 01/12")
    g = _gaveta(cliente, 1)
    assert (g["frase"], g["problema"], g["problema_escrito"]) == ("A ETM lê zero desde 01/12",) * 2 + (True,)
    passos = [p for b in g["linha_do_tempo"] for p in b["passos"] if p["tipo"] == "problema"]
    assert [(p["titulo"], p["quem"], p["texto"]) for p in passos] == [
        ("mudou o problema para", "Pessoa A", "A ETM lê zero desde 01/12")]
    # quem é de fora lê o problema, mas não ganha o lápis
    mesa["acesso"] = DE_FORA
    g = _gaveta(cliente, 1, quem=PESSOA_B)
    assert g["frase"] == "A ETM lê zero desde 01/12" and "problema" not in g["acoes"]


def test_o_problema_escrito_vence_o_texto_de_quem_apontou_e_vai_ao_criar_os(mesa, cliente):
    acoes.apontar(2, "a ETM 2 parou", PESSOA_A)
    livro.limpar()
    g = _gaveta(cliente, 2)
    assert (g["frase"], g["problema"], g["problema_escrito"]) == ("a ETM 2 parou", "a ETM 2 parou", False)
    _faz(2, "problema", texto="A ETM 2 trava às 10:00")
    g = _gaveta(cliente, 2)
    assert (g["frase"], g["problema"], g["problema_escrito"]) == ("A ETM 2 trava às 10:00",) * 2 + (True,)
    # no Sugerido, o Confirmar abrindo a OS leva o problema escrito à observação do Criar OS
    r = _faz(2, "confirmar", modo="abrir", etm="BET200-ESTM1")
    assert r["ir"]["observacao"] == "Caso de ETM · Usina Beta: A ETM 2 trava às 10:00"


def test_o_texto_perigoso_sai_escapado_na_gaveta_e_na_linha_do_tempo_no_node(mesa, cliente):
    _faz(1, "problema", texto=TEXTO_PERIGOSO)
    g = _gaveta(cliente, 1)
    script = """
    require(process.argv[1]);
    const E = globalThis.EtmCasos, g = JSON.parse(process.argv[2]);
    process.stdout.write(JSON.stringify({corpo: E.htmlGaveta(g, {pessoa: true}), linha: E.htmlLinha(g)}));
    """
    d = _no_node(script, json.dumps(g))
    for parte in (d["corpo"], d["linha"]):
        assert "<script>alert" not in parte and ESCAPADO in parte
    # o lápis só para quem age, com o nome para o leitor de tela; o campo de uma linha com o teto e o texto de agora
    assert 'data-problema-editar' in d["corpo"] and 'aria-label="Editar o problema"' in d["corpo"]
    assert "ph-pencil-simple" in d["corpo"] and 'maxlength="120"' in d["corpo"]
    assert 'value="' + ESCAPADO + '"' in d["corpo"]
    assert "mudou o problema para</p><p class=\"e-tl-x\">" + ESCAPADO in d["linha"]
    g["acoes"] = ["comentar"]
    d = _no_node(script, json.dumps(g))
    assert "data-problema-editar" not in d["corpo"] and "maxlength" not in d["corpo"]


def test_o_problema_digitado_vira_o_pedido_certo_no_node():
    script = """
    require(process.argv[1]);
    const E = globalThis.EtmCasos;
    process.stdout.write(JSON.stringify([
      E.dadosDoProblema("  A ETM\\n lê zero ", ""), E.dadosDoProblema("   ", "x"), E.dadosDoProblema("x".repeat(121), ""),
      E.dadosDoProblema(" lê zero ", "lê  zero")]));
    """
    assert _no_node(script) == [
        {"acao": "problema", "texto": "A ETM lê zero"}, "Escreva o problema antes de salvar.",
        "Até 120 caracteres no problema: o texto tem 121.", "O problema do caso já é esse."]


# ── o cartão do Quadro e a Lista ──────────────────────────────────────────────────────────────────────────────────────
def test_o_cartao_e_a_lista_mostram_o_problema_escrito_escapado(tela, cliente):  # noqa: F811
    _semear()
    acoes.executar(livro.caso_id_da_usina(11), "problema", {"texto": TEXTO_PERIGOSO + " na Alfa"}, PESSOA_A, True)
    livro.limpar()
    html = _html(cliente)
    alfa = _secao(html, "abe")
    assert ESCAPADO + " na Alfa" in alfa and "<script>alert(1)</script> sem leitura na Alfa" not in html
    lista = _html(cliente, URL + "?visao=lista")
    assert ESCAPADO + " na Alfa" in lista and "<script>alert(1)</script> sem leitura na Alfa" not in lista


def test_a_rota_do_problema(mesa, cliente):
    c = _como(cliente, PESSOA_A)
    r = c.post(f"{URL}/caso/{livro.caso_id_da_usina(1)}", json={"acao": "problema", "texto": "lê zero"}, headers=SAME)
    assert r.status_code == 200 and r.get_json()["mensagem"] == "Problema salvo."
    mesa["acesso"] = DE_FORA
    r = c.post(f"{URL}/caso/{livro.caso_id_da_usina(1)}", json={"acao": "problema", "texto": "outro"}, headers=SAME)
    assert r.status_code == 403
    assert [e["evento"] for e in _eventos(1)] == ["problema"]


def test_cancelar_e_salvar_do_problema_ficam_juntos_a_direita_no_node():
    """Acabamento (05/12/2026): com o lápis aberto, a ajuda dividia a linha com o Cancelar e o Salvar caía sozinho para a
    linha de baixo. Os dois botões vão num grupo que não se parte (Cancelar e Salvar, a ordem das outras janelas da
    gaveta), à direita; a ajuda fica à esquerda e encolhe; sem caber (375 px), a ajuda fica em cima e o grupo inteiro
    desce, à direita."""
    from pathlib import Path
    script = """
    require(process.argv[1]);
    const E = globalThis.EtmCasos;
    process.stdout.write(JSON.stringify(E.htmlGaveta({usina: "Usina Alfa", fatos: {}, acoes: ["problema"], frase: "x",
      problema: "x", problema_escrito: true}, {pessoa: true})));
    """
    h = _no_node(script)
    bt = h.split('<div class="e-problema-bt">', 1)[1].split("</div>", 1)[0]
    assert bt.startswith('<span class="e-ajuda" id="e-problema-ajuda">')
    grupo = bt.split('<span class="e-problema-acoes">', 1)[1]
    assert grupo.index("data-problema-cancelar") < grupo.index("data-problema-salvar")
    css = (Path(__file__).resolve().parents[1] / "nexus" / "static" / "etm.css").read_text(encoding="utf-8")
    css = css.replace("\r\n", "\n")
    regra = lambda sel: css.split("\n" + sel + "{", 1)[1].split("}", 1)[0]
    assert "flex-wrap:wrap" in regra(".e-problema-bt")
    assert "flex:0 0 auto" in regra(".e-problema-acoes") and "margin-left:auto" in regra(".e-problema-acoes")
    assert "white-space:nowrap" in regra(".e-problema-acoes")
    assert "flex:1 1 200px" in regra(".e-problema-bt .e-ajuda")
