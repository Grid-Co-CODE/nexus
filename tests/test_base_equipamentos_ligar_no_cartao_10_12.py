"""O "Ligar a…" do cartão da fonte decide o par na própria tela Equipamentos (10/12/2026).

Levi, com a União (a 2C manda "UG1 INVERSOR01" e a plataforma não tinha a usina; a janela da plataforma dizia "Nenhuma
usina do cadastro com esse nome"): "se dá para ligar já pela janela de equipamento de usina e de-para, então é melhor nem
ter o abrir para a plataforma, fazer tudo pela usina e de-para [...] e o que não tem, a gente adiciona".

O comportamento (a escolha vai ao rascunho da tabela, o Salvar grava, o cartão diz "→ Inversor 1 · falta Salvar" e
depois "salvo") foi provado na bancada com o navegador; aqui fica o que não pode voltar: a janela da plataforma e o
"Abrir na plataforma" fora, e a ponte entre o cartão e a tabela."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DEPARA = (RAIZ / "nexus/static/cadastro-depara.js").read_text(encoding="utf-8")
TABELA = (RAIZ / "nexus/static/cadastro-equipamentos.js").read_text(encoding="utf-8")
DIALOGOS = (RAIZ / "nexus/templates/cadastro/_depara_dialogos.html").read_text(encoding="utf-8")


def test_o_cartao_nao_abre_mais_a_plataforma():
    # nem o botão do pé do cartão, nem a janela por cima, nem o código que a abria
    assert "Abrir na plataforma</button>" not in DEPARA
    assert "abrirJanela" not in DEPARA and "data-dpx-ligar" not in DEPARA
    assert 'id="dpx-janela"' not in DIALOGOS


def test_a_linha_sem_par_escolhe_um_inversor_desta_usina_ou_um_novo():
    assert "data-dpx-liga=" in DEPARA
    assert "+ inversor novo com este nome" in DEPARA
    # a lista enche ao chegar nela, com o rascunho da tabela de agora
    assert "function encherLigar(sel)" in DEPARA and "T.opcoes()" in DEPARA


def test_a_escolha_vai_ao_rascunho_da_tabela_e_o_cartao_diz_o_escolhido():
    for parte in ("window.__eqTabela = {", "ligar: ligarDoCartao", "quem: function (sid, nome, fk, id)",
                  "opcoes: function ()"):
        assert parte in TABELA, parte
    # sem o alvo da plataforma (a União), o nome da fonte vai ao Equipamento Supervisório e a chave vai junto
    assert "x.chave = sid;" in TABELA and "x.equipamento_supervisorio = linha.fonte;" in TABELA
    # a tabela avisa a cada desenho; o cartão troca só o rótulo da lista (o aberto e o fechado ficam)
    assert "new CustomEvent('eq-rascunho')" in TABELA
    assert "addEventListener('eq-rascunho'" in DEPARA
    assert "falta Salvar a estrutura" in DEPARA and "salvo: a plataforma liga na próxima leitura" in DEPARA
