"""Os filtros da tabela do Histórico valendo ANTES do teto (23/12/2026).

Levi: "Lê-se 3.000 OS de usinas, de todas as usinas possíveis, e aí filtra a usina que a pessoa quer. E aí diz que não conseguiu
pegar tudo, porque o limite era 3.000. Mas dentro desses 3.000 aí, tinha só tipo 200 daquela usina específica".

O que estes testes seguram:
- o período maior que o teto: a usina escolhida traz TODAS as OS dela, da lista central e ao vivo, e o aviso do teto some;
- o período que cabe no teto continua indo inteiro para a tela, com a usina marcada: quem filtra ali é a tela, sem pedido;
- as opções das listas e o aviso saem do período inteiro; a Visão COS já corta pelos tipos do COS;
- na página, o Aplicar pergunta ao servidor quando a lista veio cortada (ou já filtrada), e o Enter da busca também.
Usinas, clientes e pessoas são inventados (o repositório é público)."""
import re

import pytest
from test_oscreator_historico_aplicar import _rodar
from test_oscreator_historico_central import TODA, _cliente, _encher, _hist, fr  # noqa: F401  (fixture)

import api
import os_historico
from os_web import historico_recorte as HR

TODOS = "modo=criadas&pessoa=TODOS"
PARES = [i for i in range(1, 61) if i % 2 == 0]                # as OS da Usina Beta no universo


def _ids(html) -> list:
    return sorted(int(x) for x in re.findall(r'<tr data-id="(\d+)"', html))


def _teto(html) -> str:
    m = re.search(r'<p class="hf-teto">(.*?)</p>', html, re.S)
    return m.group(1) if m else ""


def _marcadas(html, nome) -> list:
    bloco = re.search(r'data-nome="%s".*?</details>' % nome, html, re.S).group(0)
    return re.findall(r'value="([^"]*)" checked', bloco)


@pytest.fixture
def usina(fr):                                                  # noqa: F811
    """O nome da Usina Beta como a tela a mostra (o do catálogo)."""
    _encher()
    h = _hist(_cliente(TODA), TODOS)
    return re.search(r'<tr data-id="60"[^>]*data-usina="([^"]*)"', h).group(1)


def test_a_usina_vem_inteira_quando_o_periodo_passa_do_teto(fr, usina, monkeypatch):   # noqa: F811
    monkeypatch.setattr(api, "HISTORICO_CAP", 30)               # o período tem 60 OS e a tela carrega 30
    c = _cliente(TODA)
    h = _hist(c, TODOS)
    assert len(_ids(h)) == 30 and "O período tem 60 OS e a tela carrega as 30 mais novas" in _teto(h)
    assert "var NO_SERVIDOR = true;" in h                        # a lista veio cortada: o filtro é do servidor
    h = _hist(c, TODOS + "&filtros=1&usina=" + usina)
    assert _ids(h) == PARES                                     # as 30 dela, inclusive as mais velhas do período
    assert _teto(h) == "" and "var NO_SERVIDOR = true;" in h and _marcadas(h, "usina") == [usina]
    assert not [p for p in fr.pedidos if p[0] == "lista"]        # tudo da lista central


def test_o_filtro_que_ainda_passa_do_teto_diz_quantas_sao(fr, usina, monkeypatch):     # noqa: F811
    monkeypatch.setattr(api, "HISTORICO_CAP", 20)
    h = _hist(_cliente(TODA), TODOS + "&filtros=1&usina=" + usina)
    assert _ids(h) == PARES[-20:]
    assert "Com estes filtros são 30 OS" in _teto(h) and "as 10 mais antigas ficaram de fora" in _teto(h)


def test_o_periodo_que_cabe_vai_inteiro_e_quem_filtra_e_a_tela(fr, usina):             # noqa: F811
    h = _hist(_cliente(TODA), TODOS + "&filtros=1&usina=" + usina)
    assert len(_ids(h)) == 60 and "var NO_SERVIDOR = false;" in h and _marcadas(h, "usina") == [usina]


def test_a_busca_tambem_procura_no_periodo_inteiro(fr, usina, monkeypatch):            # noqa: F811
    monkeypatch.setattr(api, "HISTORICO_CAP", 10)
    c = _cliente(TODA)
    assert _ids(_hist(c, TODOS + "&busca=OS central 3")) == list(range(30, 40))   # as 10 mais novas das 11
    assert _ids(_hist(c, TODOS + "&busca=10003")) == [3]


def test_a_visao_cos_corta_pelos_tipos_dela_antes_do_teto(fr, usina, monkeypatch):     # noqa: F811
    monkeypatch.setattr(api, "HISTORICO_CAP", 38)
    c = _cliente(TODA)
    h = _hist(c, "modo=cos")
    corretivas = [i for i in range(1, 61) if i % 3 and not 51 <= i <= 55]
    assert _ids(h) == corretivas and _teto(h) == ""              # antes, as corretivas mais velhas ficavam de fora
    assert "Administrativa" in re.search(r'data-nome="tarefa".*?</details>', h, re.S).group(0)   # as opções são do período
    h = _hist(c, "modo=cos&filtros=1")                           # a pessoa tirou os tipos: vêm todos, até o teto
    assert _marcadas(h, "tarefa") == [] and len(_ids(h)) == 38


# ══ ao vivo (a pessoa de visão restrita, o PC): o Fracttal não filtra por usina, e a listagem é lida até o RECORTE_CAP ═══════
@pytest.fixture
def ao_vivo(monkeypatch):
    """500 OS no Fracttal, uma em cada 10 da Usina Rara; conta as páginas e as OS que foram ao RPC das tarefas."""
    pedidos = {"paginas": [], "tarefas": []}
    todas = [{"id": i, "creation_date": "2026-12-%02dT10:00:00" % (1 + (i - 1) // 25), "wo_folio": str(i),
              "items_log_descriptions": "Inversor { %s }" % ("RARA" if i % 10 == 0 else "COMUM")} for i in range(500, 0, -1)]

    def rpc(metodo, corpo):
        assert metodo == api.RPC_WO_LIST
        pedidos["paginas"].append(corpo["start"])
        return {"total": len(todas), "data": todas[corpo["start"]:corpo["start"] + corpo["limit"]]}

    def meta(ids, passo=None):
        pedidos["tarefas"].extend(ids)
        return api._MetaLida()
    monkeypatch.setattr(api, "_rpc_call", rpc)
    monkeypatch.setattr(api, "_meta_tarefa_por_os", meta)
    monkeypatch.setattr(api, "_code_to_loc", lambda: {"RARA": ("Cliente R", "Usina Rara", "Inversor"),
                                                      "COMUM": ("Cliente C", "Usina Comum", "Inversor")})
    return pedidos


def _ler(recorte, cap=200, **k):
    info = {}
    linhas = os_historico.list_minhas_os(id_account="TODOS", cap=cap, info=info,
                                         recortar=(lambda ls: HR.recortar(ls, recorte)) if recorte else None, **k)
    return linhas, info


def test_ao_vivo_le_a_listagem_toda_e_as_tarefas_so_das_que_ficaram(ao_vivo):
    linhas, info = _ler(HR.Recorte({"usina": ["Usina Rara"]}))
    assert len(linhas) == 50 and {l["usina"] for l in linhas} == {"Usina Rara"}
    assert sorted(ao_vivo["paginas"]) == [0, 200, 400] and len(ao_vivo["tarefas"]) == 50
    assert (info["total"], info["do_periodo"], info["recortada"], info["nao_lidas"]) == (50, 500, True, 0)
    assert info["opcoes"]["tipo"] == {"Inversor"}


def test_ao_vivo_sem_filtro_ou_cabendo_no_teto_nada_muda(ao_vivo):
    linhas, info = _ler(None)
    assert len(linhas) == 200 and ao_vivo["paginas"] == [0] and info == {"total": 500, "cap": 200}
    ao_vivo["paginas"].clear()
    linhas, info = _ler(HR.Recorte({"usina": ["Usina Rara"]}), cap=1000)
    assert len(linhas) == 500 and "recortada" not in info        # cabe: vai inteira, e quem filtra é a tela


def test_ao_vivo_a_barra_fecha_em_100_com_o_total_dito_na_1a_pagina(ao_vivo):
    vistos = []
    _ler(HR.Recorte({"usina": ["Usina Rara"]}), progresso=lambda f, t: vistos.append((f, t)))
    assert len({t for _f, t in vistos}) == 1 and vistos[-1][0] == vistos[-1][1]


def test_o_recorte_faz_a_mesma_conta_da_pagina():
    l = {"id": 1, "cliente": "C", "usina": "U", "tipo": "Tracker", "tipo_tarefa": "Corretiva / Inspeção", "atribuido_a": "Fulano",
         "descricao": "Limpeza", "etiquetas": [{"id": 1, "nome": "GARANTIA"}]}
    for campos, busca, serve in (({"usina": ["U", "V"]}, "", True), ({"usina": ["V"]}, "", False), ({"tarefa": ["Inspeção"]}, "", True),
                                 ({"tarefa": ["Inspe"]}, "", False), ({"resp": ["Fulano"], "cliente": ["D"]}, "", False),
                                 ({}, "garantia", True), ({}, "LIMPEZA", True), ({}, "corretiva", True), ({}, "outra", False)):
        assert HR.Recorte(campos, busca).serve(l) is serve, (campos, busca)
    assert not HR.Recorte({"usina": []}, " ") and HR.Recorte({"tarefa": ["X"]}) and not HR.Recorte({"tarefa": ["X"]}).sem_tarefa()


# ══ a página ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_na_lista_cortada_o_aplicar_e_o_enter_perguntam_ao_servidor(fr, usina, monkeypatch):   # noqa: F811
    monkeypatch.setattr(api, "HISTORICO_CAP", 30)
    c = _cliente(TODA)
    r = _rodar(_hist(c, TODOS), """(pag) => {
      pag.clicar("#b_filtros"); caixa("usina", %r).click(); pag.clicar("#b_aplicar");
      const s = {envios: pag.envios.length, usina: campo("usina"), filtros: campo("filtros")};
      pag.digitar(pag.$("#busca_no"), "central 3"); pag.avanca(300);
      s.dica = pag.texto("#hint"); s.semEnter = pag.envios.length;
      pag.tecla("#busca_no", "Enter");
      s.enter = pag.envios.length; s.busca = campo("busca"); s.usinas = campo("usina");
      return s;
    }""" % usina)
    assert (r["envios"], r["usina"], r["filtros"]) == (1, [usina], ["1"])
    assert "Enter procura no período inteiro" in r["dica"] and r["semEnter"] == 1
    assert r["enter"] == 2 and r["busca"] == ["central 3"] and r["usinas"] == [usina]   # uma vez só, sem repetir o campo


def test_tirar_a_usina_da_lista_filtrada_no_servidor_busca_de_novo(fr, usina, monkeypatch):    # noqa: F811
    monkeypatch.setattr(api, "HISTORICO_CAP", 30)
    r = _rodar(_hist(_cliente(TODA), TODOS + "&filtros=1&usina=" + usina), """(pag) => {
      const s = {visiveis: pag.visiveis().length, etiquetas: etiquetas(), aplicar: aplicarLigado()};
      pag.clicar('.fl-chip[data-filtro="usina"] .fl-chip-x');
      s.envios = pag.envios.length; s.usina = campo("usina"); s.filtros = campo("filtros");
      return s;
    }""")
    assert r["visiveis"] == 30 and "Usina " + usina in r["etiquetas"] and r["aplicar"] is False
    assert (r["envios"], r["usina"], r["filtros"]) == (1, [], ["1"])


def test_na_lista_que_coube_a_usina_segue_filtrando_so_a_tabela(fr, usina):                     # noqa: F811
    r = _rodar(_hist(_cliente(TODA), TODOS), """(pag) => {
      pag.clicar("#b_filtros"); caixa("usina", %r).click(); pag.clicar("#b_aplicar");
      return {envios: pag.envios.length, visiveis: pag.visiveis().length};
    }""" % usina)
    assert r == {"envios": 0, "visiveis": 30}
