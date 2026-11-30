"""O Pedir com IA monta as subtarefas pelos POPs quando não há tema, e o pedido pode ser falado (Levi, 30/11/2026, da
reunião do PCM): "se não tiver no tema, ele vai procurar nos POPs, no Markdown dos POPs, e aí já vai montar todas as
subtarefas de acordo com o tema que ele encontrou". Os POPs daqui são de mentira (o de verdade mora no banco, cifrado); a
IA e o Fracttal também."""
import json
import sys
from pathlib import Path

import pytest
from test_oscreator_pedir_com_ia_15_11 import RESPOSTA, ia  # noqa: F401  (fixture)
from test_oscreator_solic_engenharia import api, cli, reg  # noqa: F401  (fixture)

from os_web import solic_ia as IA
from os_web import solic_pops as P

POP_INV = """---
codigo: POP_TST_01
titulo: Garantia de Inversores
grupo: Sob demanda   # comentário do cabeçalho não entra
situacao: finalizado
palavras: garantia do inversor, inversor desligado
---

# POP_TST_01 · Garantia de Inversores

## Objetivo
Diagnosticar o inversor antes de acionar o fabricante.

## Procedimento: Ventoinhas
tipos: Inversor, PGINVR
palavras: ventoinha, cooler, troca da ventoinha
flash: POP_TST_01_FLASH_03

### Passos
1. Desenergizar o inversor.
2. Trocar a ventoinha.

### Subtarefas
- [verif] Confirmar a ausência de tensão antes de abrir
- [num] Medir a temperatura interna (°C)
- [simnao] Ventoinha nova girando sem ruído?
- [foto] Fotografar a ventoinha trocada
- [lista] marcador que o editor não tem fica de fora

## Procedimento: Erros de comunicação
tipos: Inversor
palavras: sem comunicação, erro de comunicação

### Subtarefas
- [texto] Registrar o código do alarme na IHM
"""
POP_TRAFO = """---
codigo: POP_TST_02
titulo: Coleta de Óleo do Transformador
situacao: em revisão
palavras: coleta de óleo, óleo do trafo
---

## Procedimento: Coleta de Óleo do Transformador
tipos: Transformador
palavras: coletar óleo, amostra de óleo

### Subtarefas
- [verif] Conferir o nível de óleo
- [foto] Fotografar o frasco identificado
"""
FONTE = {"POP_TST_01": POP_INV, "POP_TST_02": POP_TRAFO}


@pytest.fixture
def pops(ia, monkeypatch):
    monkeypatch.setattr(P, "FONTE", lambda: dict(FONTE))
    return ia


# ── o Markdown ───────────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_markdown_vira_blocos_com_as_subtarefas_do_editor():
    pop = P.ler(POP_INV)
    assert (pop["codigo"], pop["grupo"], pop["situacao"]) == ("POP_TST_01", "Sob demanda", "finalizado")
    assert pop["objetivo"].startswith("Diagnosticar") and pop["palavras"] == ["garantia do inversor", "inversor desligado"]
    b = pop["blocos"][0]
    assert (b["nome"], b["tipos"], b["flash"]) == ("Ventoinhas", ["Inversor", "PGINVR"], "POP_TST_01_FLASH_03")
    assert b["passos"] == ["Desenergizar o inversor.", "Trocar a ventoinha."]
    # a foto é Texto com o anexo obrigatório; o marcador que o editor não tem fica de fora
    assert [(s["tipo"], s["anexo"]) for s in b["subtarefas"]] == [("verif", False), ("num", False), ("simnao", False),
                                                                   ("texto", True)]
    todos = P.blocos(FONTE)
    assert [x["chave"] for x in todos] == ["POP_TST_01/1", "POP_TST_01/2", "POP_TST_02/1"]
    assert P.rotulo(todos[0]) == "POP_TST_01 · Garantia de Inversores › Ventoinhas"
    assert P.rotulo(todos[2]) == "POP_TST_02 · Coleta de Óleo do Transformador"       # nome igual ao título: uma vez só


def test_o_que_nao_e_pop_nao_entra():
    assert P.ler("# só um título") is None
    assert P.ler("---\ncodigo: POP_X\n---\n## Procedimento: A\ntipos: Inversor\n") is None      # bloco sem subtarefa
    assert P.blocos({"lixo": "nada", "POP_TST_02": POP_TRAFO})[0]["codigo"] == "POP_TST_02"
    assert P.blocos({}) == []


# ── a escolha ────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_pop_vale_so_para_o_tipo_do_ativo():
    todos = P.blocos(FONTE)
    # a chave que a IA propôs vale se for do tipo
    assert P.escolher("POP_TST_01/2", "x", "Inversor", todos)[0]["chave"] == "POP_TST_01/2"
    # a do transformador não monta a OS do inversor: cai, e o Nexus procura pelas palavras do pedido
    achado, outros = P.escolher("POP_TST_02/1", "troca da ventoinha do inversor 1.1", "Inversor", todos)
    assert achado["chave"] == "POP_TST_01/1" and [b["chave"] for b in outros] == ["POP_TST_01/2"]
    # tipo sem POP nenhum: nada (fica a base)
    assert P.escolher("", "trocar o nobreak", "NBRK", todos) == (None, [])
    # palavras de menos: nenhum POP (melhor a base que o POP errado), mas os do tipo viram opção
    achado, outros = P.escolher("", "olhar o inversor", "Inversor", todos)
    assert achado is None and len(outros) == 2
    # sem o tipo, as opções são só os POPs que o pedido cita
    assert [b["chave"] for b in P.escolher("", "coletar óleo do trafo", "", todos)[1]] == []
    assert P.escolher("", "coletar óleo do trafo", "", todos)[0]["chave"] == "POP_TST_02/1"


def test_a_linha_do_relato_diz_de_onde_vieram():
    b = P.blocos(FONTE)[2]
    assert P.linha_desc(b) == "Subtarefas pelo POP_TST_02 · Coleta de Óleo do Transformador (POP em revisão)."
    texto = P.com_linha("O trafo está vazando.", b)
    assert texto == "O trafo está vazando.\n\nSubtarefas pelo POP_TST_02 · Coleta de Óleo do Transformador (POP em revisão)."
    assert P.com_linha(texto, None) == "O trafo está vazando."               # sem POP, a linha sai
    assert P.com_linha(texto, P.blocos(FONTE)[0]).count("Subtarefas pelo") == 1


# ── o Pedir com IA ───────────────────────────────────────────────────────────────────────────────────────────────────
def test_sem_tema_as_subtarefas_vem_do_pop_antes_da_base(pops):
    pops.resposta["j"] = dict(RESPOSTA, tema="", pop="POP_TST_01/1", subtarefas=[], descricao="A ventoinha parou.")
    f = pops.post("/os/api/solic/ia/preencher", json={"setor": "pcm", "texto": "troca da ventoinha do inversor 1.1"}).get_json()
    assert f["tema"] == "" and f["pop"]["chave"] == "POP_TST_01/1" and f["pop"]["n_subs"] == 4
    descs = [s["desc"] for s in f["subtarefas"]]
    assert descs[0] == "Confirmar a ausência de tensão antes de abrir" and descs[-1] == "Descreva a atividade realizada"
    assert [s.get("do_pop", False) for s in f["subtarefas"]] == [True] * 4 + [False]
    assert f["descricao"] == "A ventoinha parou.\n\nSubtarefas pelo POP_TST_01 · Garantia de Inversores › Ventoinhas."
    assert [o["chave"] for o in f["pops_opcoes"]] == ["POP_TST_01/2"]          # o outro do tipo, para trocar
    assert f["anterior"]["pop"] == "POP_TST_01/1"                               # o 2º pedido mantém o POP
    # à IA foram a chave, o rótulo e os tipos de cada bloco; o texto do POP não
    sistema = pops.pedidos[-1]["sistema"]
    assert '"pop"' in sistema and "POP_TST_01/1: POP_TST_01 · Garantia de Inversores › Ventoinhas (tipos: Inversor, PGINVR)" in sistema
    assert "Confirmar a ausência de tensão" not in sistema


def test_a_ia_sem_pop_e_o_nexus_acha_pelas_palavras(pops):
    pops.resposta["j"] = dict(RESPOSTA, tema="", pop="", subtarefas=[])
    f = pops.post("/os/api/solic/ia/preencher", json={"setor": "pcm", "texto": "inversor 1.1 sem comunicação"}).get_json()
    assert f["pop"]["chave"] == "POP_TST_01/2"


def test_o_tema_cadastrado_vence_o_pop(pops):
    pops.resposta["j"] = dict(RESPOSTA, pop="POP_TST_01/1")                     # a IA escolheu o tema inversor_inspecao
    f = pops.post("/os/api/solic/ia/preencher", json={"setor": "pcm", "texto": "troca da ventoinha do inversor 1.1"}).get_json()
    assert f["tema"] == "inversor_inspecao" and f["pop"] is None and f["pops_opcoes"] == []
    assert not any(s.get("do_pop") for s in f["subtarefas"]) and "Subtarefas pelo" not in f["descricao"]


def test_o_tema_so_do_mesmo_equipamento_nao_tira_o_pop(pops):
    """A 1ª prova no ar (30/11/2026): "coletar óleo do transformador" vinha com o tema da proteção do transformador, só por
    ser o mesmo equipamento, e o tema tirava o POP da Coleta de Óleo. Aqui, "Inspeção de inversor" para trocar a
    ventoinha: o tema cai e vem o POP. Com "inspeção" no pedido, o tema fica."""
    pops.resposta["j"] = dict(RESPOSTA, titulo="Trocar a ventoinha", pop="", subtarefas=[])          # a IA: tema de inspeção
    f = pops.post("/os/api/solic/ia/preencher", json={"setor": "pcm", "texto": "troca da ventoinha do inversor 1.1"}).get_json()
    assert f["tema"] == "" and f["pop"]["chave"] == "POP_TST_01/1" and f["subtarefas"][0]["do_pop"] is True
    sistema = pops.pedidos[-1]["sistema"]
    assert "MESMO serviço" in sistema and "mesmo quando houver tema" in sistema
    assert P.tema_e_o_servico({"nome": "Proteção — transformador e cabine", "tipos": ["Transformador", "Cabine"]},
                              "coletar óleo do transformador") is False
    assert P.tema_e_o_servico({"nome": "Inversor — inspeção e medição", "tipos": ["Inversor"]}, "inspecionar o inversor 2.1")
    assert P.tema_e_o_servico({"nome": "Nobreak", "tipos": ["NBRK"]}, "trocar a bateria", ["Nobreak"])  # nada a comparar


def test_na_engenharia_e_na_performance_nao_ha_pop(pops):
    for setor in ("engenharia", "performance"):
        pops.resposta["j"] = dict(RESPOSTA, pop="POP_TST_01/1")
        f = pops.post("/os/api/solic/ia/preencher", json={"setor": setor, "texto": "ventoinha do inversor 1.1"}).get_json()
        assert f["pop"] is None and f["subtarefas"] == [] and "Subtarefas pelo" not in f["descricao"]
        assert "POP_TST" not in pops.pedidos[-1]["sistema"] and '"pop"' not in pops.pedidos[-1]["sistema"]


def test_sem_pops_no_banco_tudo_segue_como_antes(ia, monkeypatch):
    monkeypatch.setattr(P, "FONTE", lambda: (_ for _ in ()).throw(RuntimeError("banco fora")))
    ia.resposta["j"] = dict(RESPOSTA, tema="", subtarefas=[])
    f = ia.post("/os/api/solic/ia/preencher", json={"setor": "pcm", "texto": "ventoinha do inversor 1.1"}).get_json()
    assert f["pop"] is None and [s["desc"] for s in f["subtarefas"]] == ["Descreva a atividade realizada"]
    assert '"pop"' not in ia.pedidos[-1]["sistema"]


def test_trocar_o_pop_sem_gastar_a_ia(pops):
    r = pops.get("/os/api/solic/ia/pop?chave=POP_TST_01/2&tipo=Inversor").get_json()
    assert r["pop"]["chave"] == "POP_TST_01/2" and [s["desc"] for s in r["subtarefas"]] == ["Registrar o código do alarme na IHM"]
    assert r["linha"] == "Subtarefas pelo POP_TST_01 · Garantia de Inversores › Erros de comunicação." and not pops.pedidos
    # o POP de outro tipo não entra; a chave vazia é o "Sem POP"
    assert pops.get("/os/api/solic/ia/pop?chave=POP_TST_02/1&tipo=Inversor").status_code == 404
    assert pops.get("/os/api/solic/ia/pop?chave=").get_json() == {"pop": None, "subtarefas": [], "linha": ""}
    assert pops.get("/os/api/solic/ia/pop?chave=POP_TST_01/2", environ_overrides={"os_web.ia_liberada": False}).status_code == 403


def test_a_tela_tem_a_voz_e_a_linha_do_pop(pops):
    h = pops.get("/os/solicitacao").get_data(as_text=True)
    assert 'id="sia_voz" hidden' in h and ">Falar<" in h and 'id="sia_pop"' in h
    # o PCM troca só as subtarefas do POP; o estado leva o POP ao 2º pedido
    assert "trocarPop: function" in h and "doPop: true" in h and "pop: popAtual" in h
    for url in ("/os/solicitacao/engenharia", "/os/solicitacao/performance"):    # sem subtarefas, sem a linha do POP
        h = pops.get(url).get_data(as_text=True)
        assert 'id="sia_voz"' in h and 'id="sia_pop"' not in h, url
    js = pops.get("/os/static/solic_ia.js").get_data(as_text=True)
    # a voz em pt-BR, só onde o navegador ouve, e nada vai sozinho: a pessoa confere e clica em Preencher
    assert 'rec.lang = "pt-BR"' in js and "webkitSpeechRecognition" in js and "btnVoz.hidden = false" in js
    assert "/os/api/solic/ia/pop?chave=" in js


# ── o banco e a ferramenta ───────────────────────────────────────────────────────────────────────────────────────────
def test_a_ponte_le_os_pops_da_area_pops_om(monkeypatch):
    from flask import Flask

    from nexus.dados import textos_reservados as TR
    from nexus.torres.oscreator import pops_reservados
    assert "pops_om" in TR.AREAS
    lidas = []
    monkeypatch.setattr(TR, "ler", lambda area: lidas.append(area) or {"textos": dict(FONTE)})
    assert pops_reservados.ligar(Flask("t"))() == FONTE and lidas == ["pops_om"]


def test_a_ferramenta_recusa_e_mail_link_e_codigo_trocado(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parent.parent / "ferramentas"))
    import pops as F
    (tmp_path / "POP_TST_01.md").write_text(POP_INV, encoding="utf-8")
    assert list(F.ler_pasta(str(tmp_path))) == ["POP_TST_01"]
    (tmp_path / "POP_TST_02.md").write_text(POP_INV.replace("Desenergizar", "Ligar para fulano@exemplo.com e desenergizar"),
                                             encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        F.ler_pasta(str(tmp_path))
    assert "o código de dentro é POP_TST_01" in str(e.value) and "e-mail" in str(e.value)
    sys.modules.pop("pops", None)


def test_o_pop_grande_vai_em_partes_e_volta_inteiro():
    """A 1ª publicação (30/11/2026): a célula do banco guarda até 32.767 caracteres, e a cifra dos dois POPs maiores
    voltou cortada. O POP grande vai em partes, cortadas antes de um bloco, e volta inteiro; parte faltando = sem o POP."""
    md = POP_INV + "".join("\n## Procedimento: Extra %d\ntipos: Inversor\n\n### Subtarefas\n- [verif] %s\n" % (i, "x" * 300)
                           for i in range(10))
    partes = P.partir("POP_TST_01", md, limite=1200)
    assert len(partes) > 2 and all(len(t) <= 1200 + 50 for t in partes.values())
    assert "partes: %d" % len(partes) in partes["POP_TST_01"] and "POP_TST_01~2" in partes
    assert all(t.lstrip().startswith("## Procedimento:") for k, t in partes.items() if "~" in k)   # o bloco não se divide
    assert [b["chave"] for b in P.blocos(partes)] == [b["chave"] for b in P.blocos({"POP_TST_01": md})]
    assert len(P.blocos(partes)) == 12
    falta = dict(partes)
    falta.pop("POP_TST_01~2")
    assert P.blocos(falta) == []                                           # pela metade, não entra
    # a parte que sobrou de uma versão maior (o livro só cresce) não entra: vale o `partes` da 1ª
    assert P.juntar_partes({"POP_TST_02": POP_TRAFO, "POP_TST_02~2": "## Procedimento: Velho\n"}) == {"POP_TST_02": POP_TRAFO}
    assert P.partir("POP_TST_02", POP_TRAFO) == {"POP_TST_02": POP_TRAFO}  # o que cabe vai inteiro


def test_o_resumo_volta_com_o_pop_para_a_ia():
    r = IA.resumo({"pop": {"chave": "POP_TST_01/1"}, "subtarefas": []})
    assert r["pop"] == "POP_TST_01/1" and json.dumps(r)
