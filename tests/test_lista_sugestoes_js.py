"""A lista de sugestões do Nexus (lista-sugestoes.js), o filtro no node: sem acento, sem caixa, as que começam primeiro.

Levi, 12/11/2026: o <datalist> do campo "usina do cadastro" das Ligações abria solto e fora do estilo."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "nexus" / "static" / "lista-sugestoes.js"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
LISTA = ["1 · Sol do Norte 1", "2 · Parque Eólico São João", "3 · Usina Açaí", "4 · Norte Verde", "5 · Fazenda Sol Nascente"]


def filtrar(q):
    script = ("require(process.argv[1]); const E = globalThis.ListaSugestoes;"
              "process.stdout.write(JSON.stringify(E.filtrar(JSON.parse(process.argv[2]), process.argv[3])));")
    r = subprocess.run(["node", "-e", script, str(JS), json.dumps(LISTA), q], capture_output=True, text=True,
                       encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_sem_texto_todas_na_ordem_da_pagina():
    assert filtrar("") == LISTA


def test_sem_acento_sem_caixa_e_as_que_comecam_primeiro():
    assert filtrar("acai") == ["3 · Usina Açaí"]
    assert filtrar("SAO  joao") == ["2 · Parque Eólico São João"]
    assert filtrar("xyz") == []


def test_as_que_comecam_com_o_texto_vem_antes():
    lista = ["Casa do Sol", "Sol Nascente", "Solar Norte"]
    script = ("require(process.argv[1]); process.stdout.write(JSON.stringify(globalThis.ListaSugestoes.filtrar("
              "JSON.parse(process.argv[2]), 'sol')));")
    r = subprocess.run(["node", "-e", script, str(JS), json.dumps(lista)], capture_output=True, text=True, timeout=60)
    assert json.loads(r.stdout) == ["Sol Nascente", "Solar Norte", "Casa do Sol"]


def test_o_campo_com_data_novo_oferece_criar_o_que_nao_esta_na_lista():
    """Levi, 05/12/2026 (os casos de ETM): no campo de diagnóstico, digitar um nome que não existe oferece "Adicionar
    «nome» como diagnóstico". Só no campo que traz `data-novo` (o modelo, com {} no lugar do texto); a comparação é sem
    acento, sem caixa e sem espaço, a mesma do servidor."""
    lista = ["Sujidade", "Falha de Comunicação"]
    modelo = "Adicionar «{}» como diagnóstico"
    script = ("require(process.argv[1]); const E = globalThis.ListaSugestoes, a = JSON.parse(process.argv[2]);"
              "process.stdout.write(JSON.stringify(a.map(x => E.novoDe(x[0], x[1], x[2]))));")
    casos = [[lista, "Cabo  rompido ", modelo], [lista, "falha de  comunicacao", modelo], [lista, "FALHADECOMUNICAÇÃO", modelo],
             [lista, "   ", modelo], [lista, "Cabo rompido", ""], [lista, "Cabo rompido", None]]
    r = subprocess.run(["node", "-e", script, str(JS), json.dumps(casos)], capture_output=True, text=True,
                       encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == ["Adicionar «Cabo rompido» como diagnóstico", "", "", "", "", ""]


def test_o_criar_usa_a_chave_do_servidor():
    """Revisão da rodada 2 (05/12/2026): a comparação do "Adicionar" é a `diagnosticos.chave` do servidor (NFKD sem as
    marcas de acento, sem caixa, sem espaço): o "sensor 1o" é o "Sensor 1º" que já existe (não oferece criar), e o texto
    de chave vazia (só marcas de acento) não tem o que criar."""
    modelo = "Adicionar «{}» como diagnóstico"
    script = ("require(process.argv[1]); const E = globalThis.ListaSugestoes, a = JSON.parse(process.argv[2]);"
              "process.stdout.write(JSON.stringify(a.map(x => E.novoDe(x[0], x[1], x[2]))));")
    casos = [[["Sensor 1º"], "sensor 1o", modelo], [["Ｃａｂｏ rompido"], "cabo rompido", modelo],
             [[], "́́", modelo], [["Falha"], "Falha ±", modelo]]
    r = subprocess.run(["node", "-e", script, str(JS), json.dumps(casos)], capture_output=True, text=True,
                       encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == ["", "", "", "Adicionar «Falha ±» como diagnóstico"]


def test_so_a_pessoa_abre_a_lista_fora_do_clique():
    """10/12/2026, as rodadas de QA visual da Validação de dados: o foco posto por código (a janela que abre) não abre a
    lista, e o input que o escolher() dispara depois de fechar não a reabre (ela cobria a linha de baixo e só fechava
    com Esc). Abrem a lista: o Tab, o toque no campo ou no rótulo, a digitação da pessoa (isTrusted) e a seta."""
    js = JS.read_text(encoding="utf-8")
    assert 'c.addEventListener("focus", function () { if (focoDaPessoa(c)) abrir(c); });' in js
    assert 'if (campo === c) { inteira = false; desenhar(); } else if (ev.isTrusted) abrir(c);' in js
    escolher = js[js.index("function escolher("):js.index("function desenhar(")]
    assert escolher.index("fechar();") < escolher.index('dispatchEvent(new Event("input"')
    foco = js[js.index("function focoDaPessoa("):js.index("function ligar(")]
    assert '"Tab"' in foco and "rot.control === c" in foco and "> 1000" in foco


def ao_abrir(lista, q):
    script = ("require(process.argv[1]); const E = globalThis.ListaSugestoes;"
              "process.stdout.write(JSON.stringify(E.aoAbrir(JSON.parse(process.argv[2]), process.argv[3])));")
    r = subprocess.run(["node", "-e", script, str(JS), json.dumps(lista), q], capture_output=True, text=True,
                       encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_ao_abrir_com_uma_opcao_inteira_no_campo_a_lista_vem_toda():
    """10/12/2026, Levi, na Curva do dia da Análise de ETM: "só está aparecendo o último dia. Eu quero conseguir
    selecionar [...] qualquer dia do período". O campo vinha com o dia que a tela pôs (10/11/2026) e a lista abria filtrada
    por ele, só com ele. Ao abrir, o valor que é uma opção inteira mostra todas, com ela marcada; digitar filtra."""
    dias = ["11/10/2026", "12/10/2026", "09/11/2026", "10/11/2026"]
    assert ao_abrir(dias, "10/11/2026") == {"itens": dias, "atual": 3}
    assert ao_abrir(LISTA, "3 · usina acai") == {"itens": LISTA, "atual": 2}     # sem acento e sem caixa
    # pedaço de texto, vazio ou o que não está na lista: o filtro de sempre, nada marcado
    assert ao_abrir(dias, "09/1") == {"itens": ["09/11/2026"], "atual": -1}
    assert ao_abrir(dias, "") == {"itens": dias, "atual": -1}
    assert ao_abrir(dias, "01/01/2027") == {"itens": [], "atual": -1}


def test_a_lista_inteira_vale_ate_a_pessoa_digitar():
    js = JS.read_text(encoding="utf-8")
    assert "inteira = true;\n    desenhar();" in js                # abrir
    assert "var vez = inteira ? aoAbrir(todas, campo.value)" in js
    assert "marcar(marcada);" in js                                   # a opção do campo vem marcada
