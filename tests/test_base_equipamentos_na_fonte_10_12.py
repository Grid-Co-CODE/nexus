"""A ligação do inversor à fonte mora na tabela dos inversores, coluna Na fonte (10/12/2026).

Levi, com a União (a 2C manda "UG1 INVERSOR01", e o Nexus tinha "Inversor 1.1"): "tem que ligar duas coisas duas vezes
[...] Adiciona mais uma coluna de na fonte [...] se fizer sentido, já linka automático. Se não fizer, a pessoa vai lá e
faz. E aí inclui isso na parte da tabela de inversores [...] do jeito que tá, ficou meio redundante". E: "faz esse farol
do equipamento supervisório ficar ao lado da caixa de texto, na mesma linha"; "todas as colunas desses inversores
deveriam estar centralizadas, tanto o cabeçalho quanto os valores".

Antes, no mesmo dia, o "Ligar a…" do cartão abria a plataforma numa janela (saiu: "melhor nem ter o abrir para a
plataforma") e depois virou uma lista no cartão (saiu: a mesma ligação em dois lugares). O comportamento (ao abrir, os
12 da União vêm ligados pelo número e amarelos; um Salvar grava e eles ficam verdes; o cartão diz "→ Inversor 2.1 ·
salvo"; a usina que a plataforma já conhece mostra a ligação dela) foi provado na bancada com o navegador."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
STATIC = RAIZ / "nexus" / "static"
DEPARA = (STATIC / "cadastro-depara.js").read_text(encoding="utf-8")
TABELA = (STATIC / "cadastro-equipamentos.js").read_text(encoding="utf-8")
CSS = (STATIC / "cadastro.css").read_text(encoding="utf-8")
DIALOGOS = (RAIZ / "nexus/templates/cadastro/_depara_dialogos.html").read_text(encoding="utf-8")
pede_node = pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")


def _sugerir(nexus, fonte):
    prog = ("const L=require(process.argv[1]);const a=JSON.parse(process.argv[2]);"
            "process.stdout.write(JSON.stringify(L.sugerirPeloNumero(a.nexus,a.fonte)))")
    r = subprocess.run(["node", "-e", prog, str(STATIC / "eq-ligacao.js"), json.dumps({"nexus": nexus, "fonte": fonte})],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


@pede_node
def test_a_uniao_liga_os_12_pelos_numeros_do_nome():
    # a fonte como a 2C manda (ids da API PV de 10/12/2026); o Nexus com o nome do equipamento e o da chave antiga
    fonte = [{"id": str(401322 + k), "nome": f"UG1 INVERSOR0{k + 1}"} for k in range(6)] + \
            [{"id": str(401313 + k), "nome": f"UG2 INVERSOR0{k + 1}"} for k in range(6)]
    nexus = [{"k": f"{g}.{n}", "nomes": [f"Inversor {g}.{n}", f"UNI_Inv_{g}.{n}"]} for g in (1, 2) for n in range(1, 7)]
    pares = {p["k"]: p["id"] for p in _sugerir(nexus, fonte)}
    assert len(pares) == 12
    assert pares["1.1"] == "401322" and pares["1.6"] == "401327" and pares["2.1"] == "401313" and pares["2.6"] == "401318"


@pede_node
def test_sem_par_de_mao_unica_nao_sugere_nada():
    # dois do Nexus com os mesmos números: nenhum leva
    assert _sugerir([{"k": "a", "nomes": ["Inversor 1.1"]}, {"k": "b", "nomes": ["Inversor 1.1 B"]}],
                    [{"id": "1", "nome": "UG1 INVERSOR01"}]) == []
    # dois da fonte com os mesmos números (o substituído ao lado do novo): nenhum leva
    assert _sugerir([{"k": "a", "nomes": ["Inversor 4"]}], [{"id": "1", "nome": "INVERSOR04"}, {"id": "2", "nome": "INVERSOR04"}]) == []
    # o do Nexus que casou com dois da fonte (o número do nome e o do supervisório antigo): fica sem
    assert _sugerir([{"k": "a", "nomes": ["Inversor 1.1", "UNI_Inv_2.3"]}],
                    [{"id": "1", "nome": "UG1 INVERSOR01"}, {"id": "2", "nome": "UG2 INVERSOR03"}]) == []
    # o nome sem número não casa com nada
    assert _sugerir([{"k": "a", "nomes": ["Central"]}], [{"id": "1", "nome": "Central"}]) == []


def test_a_tabela_tem_o_nome_digitado_e_a_coluna_na_fonte():
    assert ">Equipamento Supervisório</th>" in TABELA and ">Na fonte</th>" in TABELA
    assert "'<td class=\"eq-w-fonte\">' + celFonte(x, i) + '</td>'" in TABELA
    # o Equipamento Supervisório é sempre a caixa de texto; a escolha (com o farol) é no Na fonte
    sup = TABELA.split("  function celSup(x, i) {")[1].split("\n  }\n")[0]
    assert "campo('inv', i, 'equipamento_supervisorio'" in sup and "select" not in sup
    # ao ler as fontes, a ligação que faz sentido entra no rascunho, marcada; nada grava sem o Salvar
    assert "if (st) { sugerir(); desenhar(); }" in TABELA and "L.sugerirPeloNumero(" in TABELA
    assert "Sugerido pelos números do nome" in TABELA and "Escolhido agora: grava com o Salvar" in TABELA


def test_o_farol_na_mesma_linha_e_os_valores_no_centro():
    assert ".eq-w-fonte .eq-liga{display:flex;align-items:center;justify-content:center;gap:6px" in CSS
    assert ".eq-liga select{flex:1 1 0;min-width:0;width:auto}" in CSS
    assert ".eq-tab-inv td{text-align:center}" in CSS and "text-align-last:center" in CSS


def test_o_cartao_nao_liga_mais_so_diz_o_que_a_tabela_escolheu():
    assert "Abrir na plataforma</button>" not in DEPARA and "abrirJanela" not in DEPARA
    assert 'id="dpx-janela"' not in DIALOGOS
    assert "<select" not in DEPARA.split("function ligarA(")[1].split("\n  }\n")[0]
    assert "ligue na tabela dos inversores, coluna Na fonte" in DEPARA
    assert "falta Salvar a estrutura" in DEPARA and "salvo: a plataforma liga na próxima leitura" in DEPARA
    assert "addEventListener('eq-rascunho'" in DEPARA and "new CustomEvent('eq-rascunho')" in TABELA
    # a ponte só responde o que está escolhido
    ponte = TABELA.split("window.__eqTabela = {")[1].split("\n  };")[0]
    assert "quem: function" in ponte and "ligar" not in ponte
