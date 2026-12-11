"""Os Insights das usinas do supervisor: o lembrete ao entrar, o check e a visão no Início e na Visão geral (Levi,
11/12/2026: "bora testar uns pop-ups de lembrete para os supervisores. Assim que eles entram, já aparece na tela coisas
que eles poderiam fazer. E outra, poderia ter um check para os supervisores [...] no início, todas as usinas deles tem
tem que fazer, pode fazer, pendente em outros. Esses mais urgentes, a gente poderia botar para aparecer para eles").

O dado é SÓ o diagnóstico do dia já guardado de cada usina (`comando/diagnostico.py`: `guardado`, `anterior`,
`para_tela`); nada no pedido da página chama a IA. Banco falso do test_campo_responsaveis: a Altair (1) e a Brodowski 1
(2) são do Ciclano Chefe, a Coração 1 (3) do Beltrano Supervisor. Nomes e textos inventados."""
import json
import re
import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from test_campo_responsaveis import tela  # noqa: F401  (fixture)
from test_campo_visao import banco  # noqa: F401  (fixture)

from conftest import SENHA_TESTE
from nexus.campo import insights_supervisor as IS
from nexus.comando import diagnostico as DG
from nexus.comando import ia as IA

RAIZ = Path(__file__).resolve().parents[1]


def _item(texto, os_="", destino=None, ver=""):
    return {"texto": texto, "os": os_, "os_tipo": "os" if os_ else "", "destino": destino, "ver": ver, "pedido": ""}


def _diag(prefixo, ttf=2, pend=1, pode=1, situacao=None):
    return {"situacao": situacao or f"{prefixo}: situação do dia.",
            "tem_que_fazer": [_item(f"{prefixo} obrigação {i + 1}") for i in range(ttf)],
            "pendente": [_item(f"{prefixo} espera {i + 1}") for i in range(pend)],
            "pode_fazer": [_item(f"{prefixo} melhoria {i + 1}") for i in range(pode)]}


def _registro(uid, dia, diag=None, ok=True):
    d = {"usina_id": uid, "dia": dia, "ts": time.time(), "gerado_em": f"{dia}T03:10:00-03:00", "ok": ok,
         "rotulo": "Modelo de teste", "erro": "" if ok else "limite de uso", "versao": DG.VERSAO}
    if ok:
        d["diag"] = diag
    return d


def _guarda(tmp_path, uid, dia, diag=None, ok=True):
    pasta = tmp_path / "ia" / "diagnosticos" / dia
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / f"{uid}.json").write_text(json.dumps(_registro(uid, dia, diag, ok), ensure_ascii=False), encoding="utf-8")


HOJE = "2026-12-11"
USINAS = [{"usina_id": 1, "usina": "Alfa"}, {"usina_id": 2, "usina": "Beta"}, {"usina_id": 3, "usina": "Gama"}]


# ── a conta pura ────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_ordem_do_mais_urgente():
    """Primeiro todos os "Tem que fazer", na ordem da IA, o 1º de cada usina primeiro; depois "Pendente com outros";
    depois "Pode fazer". Cada item com a usina, a lista, o texto, a OS, o destino e a data do diagnóstico."""
    regs = {1: _registro(1, HOJE, _diag("Alfa", ttf=3)), 2: _registro(2, HOJE, _diag("Beta", ttf=1, pend=2)),
            3: _registro(3, HOJE, _diag("Gama", ttf=2, pode=2))}
    j = IS.juntar(USINAS, regs, HOJE)
    assert [x["texto"] for x in j["itens"]] == [
        "Alfa obrigação 1", "Beta obrigação 1", "Gama obrigação 1",          # o 1º de cada usina
        "Alfa obrigação 2", "Gama obrigação 2", "Alfa obrigação 3",          # depois o 2º, o 3º
        "Alfa espera 1", "Beta espera 1", "Gama espera 1", "Beta espera 2",  # os pendentes com outros
        "Alfa melhoria 1", "Beta melhoria 1", "Gama melhoria 1", "Gama melhoria 2"]
    x = j["itens"][1]
    assert (x["usina_id"], x["usina"], x["lista"], x["dia"], x["data"], x["de_hoje"]) == (2, "Beta", "tem_que_fazer",
                                                                                           HOJE, "11/12", True)
    assert x["situacao"] == "Beta: situação do dia."              # vai no texto do "Fazer", como no prontuário
    # as três colunas da tela, com o número de cada uma, na ordem do Insights
    assert [(c["lista"], c["titulo"], c["n"]) for c in j["colunas"]] == [
        ("tem_que_fazer", "Tem que fazer", 6), ("pode_fazer", "Pode fazer", 4), ("pendente", "Pendente com outros", 4)]
    assert [x["texto"] for x in j["colunas"][0]["itens"]][:3] == ["Alfa obrigação 1", "Beta obrigação 1",
                                                                 "Gama obrigação 1"]
    # o id do check é estável: a mesma usina, o mesmo texto e a mesma data dão o mesmo id; outro dia, outro id
    assert x["id"] == IS.id_do_item(2, "Beta obrigação 1", HOJE) == IS.juntar(USINAS, regs, HOJE)["itens"][1]["id"]
    assert IS.id_do_item(2, "Beta obrigação 1", "2026-12-12") != x["id"]
    assert len({i["id"] for i in j["itens"]}) == len(j["itens"])
    assert j["completo"] and not j["sem_diagnostico"] and not j["de_antes"]


def test_o_que_e_da_performance_nao_chega_ao_supervisor():
    """A conferência de dado da Performance sai do item, como no prontuário (`para_tela`, Levi, 09/12/2026)."""
    diag = _diag("Alfa", ttf=1)
    diag["tem_que_fazer"].insert(0, _item("Conferir a geração e o PR com a Performance"))
    j = IS.juntar(USINAS[:1], {1: _registro(1, HOJE, diag)}, HOJE)
    assert [x["texto"] for x in j["itens"] if x["lista"] == "tem_que_fazer"] == ["Alfa obrigação 1"]


def test_o_teto_do_lembrete():
    """Os mais urgentes = os "Tem que fazer" não marcados, até o teto (8); o resto fica na visão."""
    assert IS.TETO_LEMBRETE == 8
    us = [{"usina_id": i, "usina": f"Usina {i}"} for i in range(1, 6)]
    regs = {i: _registro(i, HOJE, _diag(f"U{i}", ttf=2, pend=1, pode=1)) for i in range(1, 6)}
    itens = IS.juntar(us, regs, HOJE)["itens"]
    u = IS.urgentes(itens)
    assert len(u["itens"]) == 8 and u["restam"] == 2 and u["total"] == 10
    assert {x["lista"] for x in u["itens"]} == {"tem_que_fazer"}
    assert [x["texto"] for x in u["itens"]][:5] == [f"U{i} obrigação 1" for i in range(1, 6)]
    # o marcado sai antes do teto: entra o próximo da fila
    vistos = {u["itens"][0]["id"], u["itens"][1]["id"]}
    u2 = IS.urgentes(itens, vistos)
    assert len(u2["itens"]) == 8 and u2["restam"] == 0 and not vistos & {x["id"] for x in u2["itens"]}
    assert IS.urgentes(itens, teto=3)["restam"] == 7
    assert IS.urgentes([x for x in itens if x["lista"] != "tem_que_fazer"]) == {"itens": [], "restam": 0, "total": 0}


def test_a_usina_sem_diagnostico():
    """Sem diagnóstico guardado: "sem diagnóstico hoje", nunca inventado. O de um dia antes (o `anterior`) vale com a
    data dele; o diagnóstico só em texto (sem as listas) não vira item."""
    ontem = "2026-12-10"
    regs = {1: None, 2: _registro(2, ontem, _diag("Beta", ttf=1)),
            3: {**_registro(3, HOJE, None), "texto": "Diagnóstico corrido, sem o JSON."}}
    j = IS.juntar(USINAS, regs, HOJE)
    assert [u["usina"] for u in j["sem_diagnostico"]] == ["Alfa"]
    assert [(u["usina"], u["data"]) for u in j["de_antes"]] == [("Beta", "10/12")]
    assert [u["usina"] for u in j["sem_lista"]] == ["Gama"]
    assert {x["usina"] for x in j["itens"]} == {"Beta"}
    b = j["itens"][0]
    assert (b["dia"], b["data"], b["de_hoje"]) == (ontem, "10/12", False)
    assert not j["completo"]
    assert IS.juntar([], {}, HOJE)["itens"] == []


def test_guardados_le_o_de_hoje_e_senao_o_anterior(tmp_path):
    """A leitura: o de hoje guardado; sem ele, ou com o erro dos últimos 20 minutos, o último que deu certo de até 7
    dias. Nada gera: só lê."""
    cfg = {"NEXUS_DADOS": str(tmp_path)}
    _guarda(tmp_path, 1, HOJE, _diag("Alfa"))
    _guarda(tmp_path, 2, HOJE, ok=False)                      # o de hoje falhou agora há pouco
    _guarda(tmp_path, 2, "2026-12-09", _diag("Beta"))
    _guarda(tmp_path, 3, "2026-12-01", _diag("Gama"))         # velho demais (10 dias)
    regs = IS.guardados(cfg, [1, 2, 3], HOJE)
    assert regs[1]["dia"] == HOJE and regs[2]["dia"] == "2026-12-09" and regs[3] is None


# ── as telas ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _hoje():
    return DG.hoje()


@pytest.fixture
def com_diagnosticos(tela, app, tmp_path, monkeypatch):
    """Hoje: a Altair com 2 "Tem que fazer", 1 pendente e 1 "Pode fazer"; a Brodowski 1 sem o de hoje, com o de ontem;
    a Coração 1 (do outro responsável) com o dela. E a IA dublada para explodir: nada no pedido da página a chama."""
    app.config.update(NEXUS_DADOS=str(tmp_path), OPENROUTER_API_KEY="k")
    hoje = _hoje()
    ontem = f"{datetime.fromisoformat(hoje) - timedelta(days=1):%Y-%m-%d}"
    _guarda(tmp_path, 1, hoje, _diag("Altair", ttf=2, pend=1, pode=1))
    _guarda(tmp_path, 2, ontem, _diag("Brodowski", ttf=1, pend=0, pode=0))
    _guarda(tmp_path, 3, hoje, _diag("Coração", ttf=1, pend=0, pode=0))
    monkeypatch.setattr(IA, "perguntar", lambda *a, **k: (_ for _ in ()).throw(AssertionError("chamou a IA")))
    monkeypatch.setattr(DG, "gerar", lambda *a, **k: (_ for _ in ()).throw(AssertionError("mandou fazer")))
    monkeypatch.setattr(DG, "travar", lambda *a, **k: (_ for _ in ()).throw(AssertionError("pegou a trava")))
    return tmp_path


def _entra(cliente, email="ciclano@exemplo.test", nome="Ciclano Chefe", via=None):
    assert cliente.post("/entrar", data={"senha": SENHA_TESTE}).status_code == 302
    with cliente.session_transaction() as s:
        if email:
            s["usuario"] = {"email": email, "nome": nome, "perfil": ""}
        if via:
            s["via"] = via
    return cliente


def _bloco(html):
    m = re.search(r'<section class="isv[^"]*" id="isv".*?</section>\s*<!-- /isv -->', html, re.S)
    return m.group(0) if m else ""


def test_o_bloco_no_inicio(com_diagnosticos, cliente):
    """Para o supervisor, "Nas suas usinas hoje" no Início: as três colunas com o número, o mais urgente em cima, cada
    item com a usina (o link do Insights no prontuário), o texto, os botões do Insights e o check."""
    html = _entra(cliente).get("/").get_data(as_text=True)
    b = _bloco(html)
    assert b and "Nas suas usinas hoje" in b
    assert [t for t in re.findall(r'<h3 class="isv-col-t">(.*?)</h3>', b, re.S)] and \
        [re.sub(r"<[^>]+>", " ", t).split()[0:4] for t in re.findall(r'<h3 class="isv-col-t">(.*?)</h3>', b, re.S)] == [
            ["Tem", "que", "fazer", "3"], ["Pode", "fazer", "1"], ["Pendente", "com", "outros", "1"]]
    # o mais urgente em cima: o 1º da Altair, o 1º da Brodowski 1 (de ontem), o 2º da Altair
    ttf = b.split('data-isv-lista="tem_que_fazer"', 1)[1].split('data-isv-lista="pode_fazer"', 1)[0]
    assert ttf.index("Altair obrigação 1") < ttf.index("Brodowski obrigação 1") < ttf.index("Altair obrigação 2")
    assert "/t/campo/usinas/1#pu-par-t" in b and "/t/campo/usinas/2#pu-par-t" in b
    assert "Coração" not in b                                     # é do outro responsável
    assert b.count('data-isv-check="') == 5 and b.count("data-isv-item=") == 5
    assert "de " + f"{(datetime.fromisoformat(_hoje()) - timedelta(days=1)):%d/%m}" in b       # o de ontem diz a data
    assert "neste navegador" in b                                 # o check é deste navegador, e a tela diz
    assert "insights-supervisor.js" in html and "comando/diag-ia.js" in html


def test_a_usina_sem_diagnostico_aparece_sem_inventar(com_diagnosticos, cliente):
    (com_diagnosticos / "ia" / "diagnosticos").rename(com_diagnosticos / "ia" / "outra")
    b = _bloco(_entra(cliente).get("/").get_data(as_text=True))
    assert b and "Sem diagnóstico hoje" in b and "Altair" in b and "Brodowski 1" in b
    assert 'data-isv-check="' not in b


def test_quem_nao_e_supervisor_nao_ve_o_bloco_nem_o_lembrete(com_diagnosticos, cliente, logado):
    # o administrador pela senha (sem pessoa): nem bloco, nem lembrete
    html = logado.get("/").get_data(as_text=True)
    assert 'id="isv"' not in html and "NEXUS_LEMBRETE" not in html
    # quem entrou pelo Fracttal e não é responsável de usina nenhuma
    cliente.get("/sair")
    html = _entra(cliente, "outra@exemplo.test", "Pessoa Sem Usina").get("/").get_data(as_text=True)
    assert 'id="isv"' not in html and "NEXUS_LEMBRETE" not in html
    j = cliente.get("/t/campo/responsaveis/insights").get_json()
    assert j["supervisor"] is False and j["itens"] == []


def test_o_lembrete_so_para_o_supervisor(com_diagnosticos, cliente, app):
    """O lembrete vai em toda página do supervisor (a 1ª página do dia decide, no navegador); o cliente nunca."""
    html = _entra(cliente).get("/t/campo/responsaveis?modo=geral").get_data(as_text=True)
    m = re.search(r"window\.NEXUS_LEMBRETE = (\{.*?\});", html)
    assert m, "o supervisor recebe o lembrete"
    cfg = json.loads(m.group(1))
    assert cfg["url"].endswith("/t/campo/responsaveis/insights") and cfg["dia"] == _hoje()
    assert cfg["pessoa"] and "ciclano" not in cfg["pessoa"]       # a marca da pessoa, nunca o e-mail
    assert cfg["inicio"].endswith("/#isv")
    # o cliente e o administrador no Modo cliente: nunca
    from nexus import casca
    for sessao in ({"via": "cliente"}, {"modo_cliente": {"cliente_id": 1}}):
        with app.test_request_context("/"):
            from flask import session
            session.update({"logado": True, "admin": True, "responsavel_padrao": "Ciclano Chefe",
                            "usuario": {"email": "ciclano@exemplo.test", "nome": "Ciclano Chefe", "perfil": ""},
                            **sessao})
            assert casca._lembrete_insights() is None
    # a rota recusa o cliente
    with cliente.session_transaction() as s:
        s["via"] = "cliente"
    r = cliente.get("/t/campo/responsaveis/insights")
    assert r.status_code != 200 or r.get_json().get("itens") == []


def test_o_lembrete_traz_os_mais_urgentes_e_o_check_tira(com_diagnosticos, cliente, monkeypatch):
    j = _entra(cliente).get("/t/campo/responsaveis/insights").get_json()
    assert j["ok"] and j["supervisor"] and j["dia"] == _hoje()
    assert [x["texto"] for x in j["itens"]] == ["Altair obrigação 1", "Brodowski obrigação 1", "Altair obrigação 2"]
    assert j["restam"] == 0 and j["total"] == 3 and j["completo"] is False      # a Brodowski 1 está com o de ontem
    assert all(x["usina"] in ("Altair", "Brodowski 1") for x in j["itens"])
    # o check (deste navegador) vai no pedido: o marcado some do lembrete
    primeiro = j["itens"][0]["id"]
    j2 = cliente.get(f"/t/campo/responsaveis/insights?vistos={primeiro},lixo").get_json()
    assert [x["texto"] for x in j2["itens"]] == ["Brodowski obrigação 1", "Altair obrigação 2"]
    # o teto
    monkeypatch.setattr(IS, "TETO_LEMBRETE", 2)
    j3 = cliente.get("/t/campo/responsaveis/insights").get_json()
    assert len(j3["itens"]) == 2 and j3["restam"] == 1
    assert j3["ver_tudo"].endswith("/#isv")


def test_o_check_e_da_pessoa_e_do_dia_neste_navegador():
    """O check mora no navegador (localStorage), por pessoa e por dia: a chave leva a marca da pessoa e o dia, o
    marcado some do lembrete (vai no `vistos`) e fica riscado na visão. A 1ª página do dia abre o lembrete uma vez
    (a marca do dia, por pessoa); Fechar não marca nada."""
    js = (RAIZ / "nexus" / "static" / "insights-supervisor.js").read_text(encoding="utf-8")
    assert "localStorage" in js and "'nexus.isv.' + " in js
    assert "vistos=" in js and "isv-item--visto" in js
    assert "nexus.isv.lembrete." in js and "showModal" in js
    assert "NEXUS_VAI_AO_PAINEL" in js                # o Início que vai levar ao Painel não abre o lembrete
    inicio = (RAIZ / "nexus" / "templates" / "inicio.html").read_text(encoding="utf-8")
    assert "window.NEXUS_VAI_AO_PAINEL = true" in inicio
    assert "Para hoje nas suas usinas" in js and "Ver tudo" in js and "Fechar" in js
    # o desenho do botão do Insights é o do prontuário, num código só
    diag = (RAIZ / "nexus" / "static" / "comando" / "diag-ia.js").read_text(encoding="utf-8")
    assert "botoesDoItem" in diag and "NexusDiag.botoesDoItem" in js


def test_o_bloco_na_visao_geral(com_diagnosticos, logado, monkeypatch):
    """Na Visão geral (Visão do responsável, modo geral), o mesmo bloco, recortado pelas usinas e filtros dela."""
    html = logado.get("/t/campo/responsaveis?responsavel=Ciclano+Chefe&modo=geral").get_data(as_text=True)
    b = _bloco(html)
    assert b and "Altair obrigação 1" in b and "Brodowski obrigação 1" in b and "Coração" not in b
    # o outro responsável: só as dele
    b = _bloco(logado.get("/t/campo/responsaveis?responsavel=Beltrano+Supervisor&modo=geral").get_data(as_text=True))
    assert "Coração obrigação 1" in b and "Altair" not in b
    # o filtro da visão recorta (a busca pela usina)
    b = _bloco(logado.get("/t/campo/responsaveis?responsavel=Ciclano+Chefe&modo=geral&q=brodowski").get_data(as_text=True))
    assert "Brodowski obrigação 1" in b and "Altair obrigação" not in b
    # "Todos": só se couber sem pesar; acima do teto de usinas, pede o responsável
    b = _bloco(logado.get("/t/campo/responsaveis?responsavel=*&modo=geral").get_data(as_text=True))
    assert "Coração obrigação 1" in b and "Altair obrigação 1" in b
    monkeypatch.setattr(IS, "TETO_USINAS_TODOS", 2)
    html = logado.get("/t/campo/responsaveis?responsavel=*&modo=geral").get_data(as_text=True)
    assert 'id="isv"' not in html and "Escolha um responsável para ver os Insights" in html


def test_o_bloco_leve_e_o_ver_mais(com_diagnosticos, cliente, monkeypatch):
    """O Início leva só os mais urgentes de cada coluna (o supervisor de 34 usinas tem ~340 itens: a página ia de 44 KB a
    408 KB); o "Ver mais" traz o resto, na mesma ordem, do mesmo desenho, e conta os marcados de toda a coluna."""
    from nexus.torres.campo import insights_tela
    monkeypatch.setattr(insights_tela, "VISIVEIS", 1)
    b = _bloco(_entra(cliente).get("/").get_data(as_text=True))
    ttf = b.split('data-isv-lista="tem_que_fazer"', 1)[1].split('data-isv-lista="pode_fazer"', 1)[0]
    assert "Altair obrigação 1" in ttf and "Brodowski obrigação 1" not in ttf and "Altair obrigação 2" not in ttf
    assert 'data-isv-mais="tem_que_fazer"' in ttf and "Ver mais 2" in ttf
    ids = re.search(r'data-isv-ids="([^"]*)"', ttf).group(1).split(",")
    assert len(ids) == 3                                          # os ids da coluna inteira, para contar os marcados
    assert 'data-isv-usinas="1,2"' in b and "/t/campo/responsaveis/insights/mais" in b
    r = cliente.get("/t/campo/responsaveis/insights/mais?lista=tem_que_fazer&usinas=1,2")
    h = r.get_data(as_text=True)
    assert r.status_code == 200 and "Altair obrigação 1" not in h
    assert h.index("Brodowski obrigação 1") < h.index("Altair obrigação 2")
    assert h.count('data-isv-check="') == 2 and h.count("data-isv-item=") == 2
    assert cliente.get("/t/campo/responsaveis/insights/mais?lista=outra&usinas=1").status_code == 400
    with cliente.session_transaction() as s:
        s["via"] = "cliente"
    assert cliente.get("/t/campo/responsaveis/insights/mais?lista=tem_que_fazer&usinas=1").status_code != 200


def test_o_inicio_le_o_disco_numa_copia_curta(com_diagnosticos, cliente, monkeypatch):
    """O Início é a 1ª página de todos: os diagnósticos das usinas são lidos do disco uma vez por minuto (a cópia curta
    do `insights_tela`), não a cada abertura."""
    from nexus.torres.campo import insights_tela
    leituras = []
    original = IS.guardados
    monkeypatch.setattr(IS, "guardados", lambda *a, **k: leituras.append(1) or original(*a, **k))
    _entra(cliente)
    for _ in range(3):
        assert 'id="isv"' in cliente.get("/").get_data(as_text=True)
    assert len(leituras) == 1
    monkeypatch.setattr(insights_tela, "COPIA_S", 0)
    cliente.get("/")
    assert len(leituras) == 2


def test_nenhuma_chamada_a_ia_no_pedido(com_diagnosticos, cliente):
    """A IA, a geração e a trava dubladas para explodir (fixture): o Início, o lembrete e a Visão geral só leem."""
    _entra(cliente)
    for url in ("/", "/t/campo/responsaveis/insights", "/t/campo/responsaveis?modo=geral",
                "/t/campo/responsaveis?responsavel=*&modo=geral"):
        assert cliente.get(url).status_code == 200, url
