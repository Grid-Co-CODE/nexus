"""O Mural de rondas (Levi, 28/12/2026: "plotar uma visão de Kanban por supervisor de campo e por supervisor de contrato. E
aí conseguir cobrar cada um ali individualmente"): a conta (nexus/campo/mural_rondas.py), o técnico da ficha na linha da
cobertura (visao.py), a rota (`?aba=mural`) e o HTML dela. Banco falso do test_campo_visao, com o relógio parado; nomes
fictícios (o repositório é público)."""
import csv
import html as HTML
import io
import json
import re
from collections import Counter
from datetime import date, datetime, time

import pytest
from test_campo_visao import (BRT, CHAVE_CADASTRO, CLIENTES, HOJE, USINAS, _MOB, _aba, _dia, _pessoas,  # noqa: F401
                              _ronda, banco)
from test_clientes_nove_pedidos_22_12 import entrar  # noqa: F401  (fixture: o Modo cliente da Thopen)

from nexus.cadastro.cifra import Cofre
from nexus.campo import mural_rondas as MU
from nexus.campo import versao_cliente as VCL
from nexus.campo import visao
from nexus.torres import campo

AGORA = datetime.combine(HOJE, time(12), BRT)
BELTRANO, CICLANO, DA_FICHA, DA_EQUIPE = "Beltrano Supervisor", "Ciclano Chefe", "Fulana Ficha", "Fulano Equipe"
CHAVES_LINHA = {"usina_id", "usina", "cliente", "cidade", "uf", "equipe", "dias", "faixa", "ultima", "tecnico",
                "tecnico_da_equipe", "tecnicos", "campo", "contrato", "sem_campo", "sem_contrato", "ultima_os",
                "sujidade", "vegetacao", "leitura", "indice"}


def _c(uid, dias, usina=None, responsavel=CICLANO, gestor=BELTRANO, **kw):
    """Uma linha de `visao.rondas()["cobertura"]`, só com o que o mural lê."""
    return {"usina_id": uid, "usina": usina or f"Usina {uid:02d}", "cliente": "Thopen", "cidade": "Altair", "uf": "SP",
            "equipe": "SP Norte 01", "dias": dias, "ultima": None if dias >= 999 else "2026-12-01",
            "responsavel": responsavel, "gestor": gestor, "supervisor_campo": visao.VAGA, "tecnico": "Quem Rondou",
            "tecnico_da_usina": "", "tecnicos": [], "ultima_os": None, **kw}


# ── a conta ──────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("dias, faixa", [(0, ""), (6, ""), (7, "7"), (13, "7"), (14, "14"), (29, "14"), (30, "30"),
                                         (998, "30"), (999, "nunca")])
def test_a_faixa_nos_limites(dias, faixa):
    assert MU.faixa_de({"dias": dias}) == faixa


def test_nunca_e_o_do_registro_e_a_ronda_sem_dia_nao_vira_nunca():
    """A usina cujas rondas vieram todas sem o dia tem 999 dias e `nunca` falso: as Rondas não a contam em "Nunca tiveram"."""
    m = MU.montar([_c(1, 999, nunca=False), _c(2, 999, nunca=True)], hoje=date(2026, 12, 28))
    assert m["faixas"] == {"nunca": 1, "30": 1, "14": 0, "7": 0}
    assert "- Usina 01 (Thopen): ronda sem data no registro;" in m["colunas"][0]["cobranca"]


def test_a_regua_e_a_do_nexus():
    """7 dias ou mais: mudou a régua da ronda pendente, muda a do mural."""
    assert min(piso for _f, piso in MU.FAIXAS) == visao.DIAS_SEM_RONDA_ALERTA


def test_o_contrato_com_a_tela():
    m = MU.montar([_c(1, 8), _c(2, 2)], "campo", hoje=date(2026, 12, 28))
    assert set(m) == {"por", "ver", "faixa", "papel", "recorte", "cobradas", "total", "faixas", "colunas", "lista",
                      "em_dia", "atrasadas", "clientes", "prioridade", "matriz", "sem_30", "sujidade", "vegetacao"}
    assert (m["por"], m["ver"], m["faixa"], m["papel"], m["cobradas"], m["total"]) == (
        "campo", "painel", "", "Supervisor de campo", 2, 1)
    assert m["faixas"] == {"nunca": 0, "30": 0, "14": 0, "7": 1}
    assert set(m["colunas"][0]) == {"nome", "sem_dono", "n", "carteira", "faixas", "usinas", "cobranca"}
    assert set(m["lista"][0]) == CHAVES_LINHA
    json.dumps(m)                                                     # nada de datetime solto (a última OS tem um)


def test_as_colunas_somam_o_total_e_a_de_quem_deve_mais_vem_primeiro_a_sem_dono_por_ultimo():
    cob = ([_c(i, 10, responsavel=visao.SEM_RESPONSAVEL) for i in range(1, 5)]        # a maior, e mesmo assim no fim
           + [_c(5, 999), _c(6, 40), _c(7, 1)]
           + [_c(8, 20, responsavel=BELTRANO), _c(9, 0, responsavel="Só Em Dia")])
    m = MU.montar(cob, "campo", hoje=date(2026, 12, 28))
    assert [(c["nome"], c["sem_dono"], c["n"], c["carteira"]) for c in m["colunas"]] == [
        (CICLANO, False, 2, 3), (BELTRANO, False, 1, 1), ("Sem supervisor de campo", True, 4, 4)]
    assert sum(c["n"] for c in m["colunas"]) == m["total"] == sum(m["faixas"].values()) == 7
    assert m["cobradas"] == 9 and m["faixas"] == {"nunca": 1, "30": 1, "14": 1, "7": 4}
    assert all(c["n"] == len(c["usinas"]) == sum(c["faixas"].values()) for c in m["colunas"])
    assert [x["sem_campo"] for x in m["colunas"][-1]["usinas"]] == [True] * 4


def test_empate_de_quantidade_vai_pelo_nome_sem_acento():
    m = MU.montar([_c(1, 8, responsavel="Zilda Teste"), _c(2, 8, responsavel="Álvaro Teste")], "campo")
    assert [c["nome"] for c in m["colunas"]] == ["Álvaro Teste", "Zilda Teste"]


def test_a_ordem_das_linhas_nunca_depois_mais_dias_e_no_empate_o_nome():
    m = MU.montar([_c(1, 8, "Beta"), _c(2, 8, "Água"), _c(3, 31, "Zeta"), _c(4, 999, "Yara"), _c(5, 999, "Órion")])
    assert [x["usina"] for x in m["lista"]] == ["Órion", "Yara", "Zeta", "Água", "Beta"]
    assert m["colunas"][0]["usinas"] == m["lista"]


def test_a_faixa_recorta_as_colunas_e_a_lista_mas_nao_os_numeros_do_alto():
    cob = [_c(1, 8), _c(2, 20), _c(3, 20, responsavel=BELTRANO), _c(4, 999)]
    m = MU.montar(cob, "campo", faixa="14", ver="quadro")
    assert (m["faixa"], m["ver"], m["total"], m["faixas"]) == ("14", "quadro", 4, {"nunca": 1, "30": 0, "14": 2, "7": 1})
    assert [x["usina_id"] for x in m["lista"]] == [2, 3]
    # a carteira segue inteira: "1 de 3" é das usinas da pessoa, não das da faixa
    assert [(c["nome"], c["n"], c["carteira"], c["faixas"]["14"]) for c in m["colunas"]] == [
        (BELTRANO, 1, 1, 1), (CICLANO, 1, 3, 1)]


def test_por_contrato_agrupa_pelo_gestor_da_ficha():
    m = MU.montar([_c(1, 8), _c(2, 9, gestor=visao.SEM_GESTOR)], "contrato")
    assert m["papel"] == "Supervisor de contrato"
    assert [(c["nome"], c["sem_dono"]) for c in m["colunas"]] == [(BELTRANO, False), ("Sem supervisor de contrato", True)]
    a, b = m["colunas"][0]["usinas"][0], m["colunas"][1]["usinas"][0]
    assert (a["campo"], a["contrato"], a["sem_contrato"]) == (CICLANO, BELTRANO, False)
    assert (b["contrato"], b["sem_contrato"], b["sem_campo"]) == ("Sem supervisor de contrato", True, False)


def test_valor_fora_da_lista_cai_no_padrao():
    m = MU.montar([_c(1, 8)], "gerente", faixa="90", ver="mapa")
    assert (m["por"], m["ver"], m["faixa"], len(m["lista"])) == ("campo", "painel", "", 1)


def test_o_tecnico_e_o_da_ficha_e_sem_ele_os_da_equipe_ditos_como_tais():
    linhas = {x["usina_id"]: x for x in MU.montar([
        _c(1, 8, tecnico_da_usina=DA_FICHA, tecnicos=[DA_FICHA, DA_EQUIPE]), _c(2, 8, tecnicos=[DA_EQUIPE, "Outro Tal"]),
        _c(3, 8)])["lista"]}
    dele = lambda u: (linhas[u]["tecnico"], linhas[u]["tecnico_da_equipe"], linhas[u]["tecnicos"])
    assert dele(1) == (DA_FICHA, False, [DA_FICHA])
    assert dele(2) == (f"{DA_EQUIPE}, Outro Tal", True, [DA_EQUIPE, "Outro Tal"])
    assert dele(3) == ("", False, [])                                 # quem fez a última ronda não é o responsável


def test_o_espaco_que_nao_quebra_do_cadastro_vira_espaco_comum():
    """O nome com U+00A0 não quebrava entre as palavras e o cartão cortava a última letra."""
    x = MU.montar([_c(1, 8, "Nome\u00a0Comprido  Dois")])["lista"][0]
    assert x["usina"] == "Nome Comprido Dois"


def test_a_ultima_os_so_com_o_que_a_tela_mostra():
    os_ = {"os": "800", "quando": AGORA, "data": "2026-12-20", "tipo": "Preventiva", "tecnico": DA_FICHA}
    x = MU.montar([_c(1, 8, ultima_os=os_)])["lista"][0]
    assert x["ultima_os"] == {"os": "800", "data": "2026-12-20", "tipo": "Preventiva", "tecnico": DA_FICHA}


def test_montar_nao_mexe_nas_linhas_da_memoria():
    """As linhas são da cópia que as outras telas usam (2 min): nenhuma muda aqui."""
    cob = [_c(1, 8, tecnicos=[DA_EQUIPE])]
    antes = json.dumps(cob)
    MU.montar(cob)["lista"][0]["tecnicos"].append("x")
    assert json.dumps(cob) == antes


# ── a cobrança ───────────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_texto_da_cobranca():
    cob = [_c(1, 999, "Altair", tecnico_da_usina=DA_FICHA), _c(2, 14, "Brodowski 1", tecnicos=[DA_EQUIPE, "Outro Tal"]),
           _c(3, 8, "Coração 1", cliente=""), _c(4, 1)]
    texto = MU.montar(cob, "campo", hoje=date(2026, 12, 28))["colunas"][0]["cobranca"]
    assert texto == (
        "Olá! Rondas pendentes em 28/12/2026.\n"
        "Supervisor de campo: Ciclano Chefe\n"
        "Usinas sem ronda há 7 dias ou mais: 3 (de 4 com ronda cobrada)\n"
        "\n"
        "- Altair (Thopen): nunca teve ronda; técnico: Fulana Ficha\n"
        "- Brodowski 1 (Thopen): 14 dias sem ronda; técnicos da equipe: Fulano Equipe, Outro Tal\n"
        "- Coração 1: 8 dias sem ronda; sem técnico no cadastro\n"
        "\n"
        "Por favor, confirme a data prevista de cada ronda.")


def test_a_cobranca_segue_a_faixa_e_o_papel_e_um_tecnico_so_vai_no_singular():
    cob = [_c(1, 20, tecnicos=[DA_EQUIPE]), _c(2, 8), _c(3, 999)]
    t = lambda faixa: MU.montar(cob, "contrato", faixa=faixa, hoje=date(2026, 12, 28))["colunas"][0]["cobranca"]
    assert "Supervisor de contrato: Beltrano Supervisor\nUsinas sem ronda de 14 a 29 dias: 1 (de 3 com ronda cobrada)" in t("14")
    assert "técnico da equipe: Fulano Equipe" in t("14") and "Usina 02" not in t("14")
    assert "Usinas sem ronda de 7 a 13 dias: 1 (" in t("7")
    assert "Usinas que nunca tiveram ronda: 1 (" in t("nunca")


def test_a_cobranca_com_filtro_diz_o_recorte():
    """Com o filtro de um cliente, "2 (de 2 com ronda cobrada)" sozinho diria que a pessoa só deve essas duas."""
    m = MU.montar([_c(1, 20), _c(2, 8)], "campo", hoje=date(2026, 12, 28), recorte=("cliente Thopen", "equipe SP Norte 01"))
    assert m["recorte"] == ["cliente Thopen", "equipe SP Norte 01"]
    assert ("Supervisor de campo: Ciclano Chefe\nRecorte: cliente Thopen; equipe SP Norte 01\nUsinas sem ronda há 7 dias ou "
            "mais: 2 (de 2 com ronda cobrada)\n") in m["colunas"][0]["cobranca"]


def test_a_coluna_sem_dono_nao_tem_a_quem_cobrar():
    m = MU.montar([_c(1, 8, responsavel=visao.SEM_RESPONSAVEL)], "campo")
    assert m["colunas"][0]["cobranca"] == ""


# ── o banco e a rota ─────────────────────────────────────────────────────────────────────────────────────────────────
E1 = 15
# usina -> (cliente, responsável O&M, gestor de contrato, técnico da ficha, equipe). O Beltrano (90) é gestor da Altair e
# da Brodowski e responsável da Coração: os dois papéis em usinas diferentes
FICHAS = {1: (1, 91, 90, 5, 10), 2: (1, 91, 90, None, 10), 3: (2, 90, 91, None, 20), 6: (E1, 91, 90, 5, 10),
          9: (1, 91, 90, 5, 10), 10: (1, None, None, None, 30)}
NOVAS = {6: ("Poconé", "E1EN-PCN100"), 9: ("Em Dia", "THPN-EMD100"), 10: ("Sem Dono", "THPN-SDN100")}


def _tecnico(pid, nome, equipe, status="Ativo"):
    return {"pessoa_id": pid, "vinculo": visao.CAMPO, "cargo": "Técnico O&M", "equipe_id": equipe, "status": status,
            "supervisor_id": None, "excluido": "não", "sensivel_cifrado": Cofre(CHAVE_CADASTRO).cifrar(
                json.dumps({"nome": nome, "nome_padrao": nome, "email": None}), f"banco/pessoas/{pid}")}


@pytest.fixture
def mural(banco, monkeypatch):  # noqa: F811
    """O banco falso com seis usinas de ronda possível: Altair há 14 dias, Brodowski 1 há 8, Coração 1 nunca, a da E1 há 30
    (não cobrada), uma em dia e uma há 40 sem supervisor nenhum."""
    monkeypatch.setattr(visao, "_agora", lambda: AGORA)
    novas = [{"usina_id": u, "nome": n, "codigo": cod, "status": "OPERAÇÃO", "data_mobilizacao": _MOB, "uf": "MT",
              "cidade": n, "cluster": "MT Sul"} for u, (n, cod) in NOVAS.items()]
    usinas = []
    for u in USINAS + novas:
        cli, resp, gestor, tec, eq = FICHAS.get(u["usina_id"], (1, None, None, None, 20))
        usinas.append({**u, "cliente_id": cli, "responsavel_om_id": resp, "gestor_contrato_id": gestor,
                       "tecnico_om_id": tec, "equipe_id": eq})
    cab = {k: None for u in usinas for k in u}                    # a aba falsa tira o cabeçalho da 1ª linha
    _aba(banco, "cadastro_nexus", "usinas", [{**cab, **u} for u in usinas])
    _aba(banco, "cadastro_nexus", "clientes", CLIENTES + [{"cliente_id": E1, "nome": "E1"}])
    _aba(banco, "cadastro_nexus", "pessoas", _pessoas() + [_tecnico(5, DA_FICHA, 10), _tecnico(6, DA_EQUIPE, 20)])
    r = lambda dias, cod, usina: _ronda(_dia(dias), usina=usina, ativo=cod, OS=str(900 + dias))
    _aba(banco, "rondas_app_campo", "OS de ronda", [
        r(14, "THPN-ALT100", "Thopen - Altair 1 - SP"), r(8, "THPN-BWK100", "Thopen - Brodowski 1 - SP"),
        r(30, "E1EN-PCN100", "E1 - Poconé - MT"), r(2, "THPN-EMD100", "Thopen - Em Dia - MT"),
        r(40, "THPN-SDN100", "Thopen - Sem Dono - MT")])
    visao.limpar()
    return banco


@pytest.fixture
def pedir(mural, logado, monkeypatch):
    """`pedir("&por=contrato", login=...)`: o que a rota entrega ao template."""
    pego = {}
    monkeypatch.setattr(campo, "render_template", lambda nome, **k: (pego.clear(), pego.update(k, _nome=nome), "ok")[-1])

    def _pedir(q="", aba="mural", login=None):
        with logado.session_transaction() as s:
            s["responsavel_padrao"] = (login or {}).get("responsavel", "")
            s["supervisor_padrao"] = (login or {}).get("papel", {})
        r = logado.get(f"/t/campo/rondas?aba={aba}{q}")
        assert r.status_code == 200
        return dict(pego)
    return _pedir


def _ids(m):
    return [x["usina_id"] for x in m["lista"]]


def _gestor(nome):
    return {"pessoa_id": 90, "nome": nome, "papel": "gestor", "gestor": nome}


def test_a_linha_da_cobertura_ganha_o_tecnico_da_ficha_sem_decifrar_a_mais(mural, monkeypatch):
    pedidas, original = Counter(), visao._Base._nomes

    def contando(ids, pessoas):
        pedidas.update(ids)
        return original(ids, pessoas)
    monkeypatch.setattr(visao._Base, "_nomes", staticmethod(contando))
    visao.limpar()
    d = visao.rondas().dados
    assert {c["usina_id"]: c["tecnico_da_usina"] for c in d["mobilizadas"]} == {
        1: DA_FICHA, 2: "", 3: "", 6: DA_FICHA, 9: DA_FICHA, 10: ""}
    # o 5 é o técnico da ficha e também é da equipe: cada pessoa decifrada uma vez por conta
    assert pedidas[5] == 1 and set(pedidas.values()) == {1}


def test_o_tecnico_desligado_da_ficha_da_lugar_aos_da_equipe(mural):
    """Medido em 28/12/2026: 2 das 90 usinas do mural tinham na ficha um técnico já desligado, e a cobrança saía com ele."""
    _aba(mural, "cadastro_nexus", "pessoas",
         _pessoas() + [_tecnico(5, DA_FICHA, 10, "Desligado"), _tecnico(6, DA_EQUIPE, 10)])
    visao.limpar()
    d = visao.rondas().dados
    x = next(x for x in MU.montar(d["cobertura"])["lista"] if x["usina_id"] == 1)
    assert (x["tecnico"], x["tecnico_da_equipe"]) == (DA_EQUIPE, True)


def test_sem_a_chave_do_cadastro_o_tecnico_sai_pelo_numero_como_os_outros_papeis(app, mural):
    app.config["NEXUS_CHAVE_CADASTRO"] = None
    visao.limpar()
    c = next(c for c in visao.rondas().dados["cobertura"] if c["usina_id"] == 1)
    assert (c["tecnico_da_usina"], c["gestor"]) == ("Técnico 5", "Gestor 90")


def test_a_rota_entrega_o_mural_sem_a_e1_e_a_aba_diz_o_total(pedir):
    k = pedir()
    m = k["mural"]
    assert k["_nome"] == "campo/rondas.html" and k["aba"] == "mural" and ("mural", "Mural") in k["abas"]
    assert _ids(m) == [3, 10, 1, 2] and (m["cobradas"], m["total"], k["n_aba"]["mural"]) == (5, 4, 4)
    assert m["faixas"] == {"nunca": 1, "30": 1, "14": 1, "7": 1}
    assert [(c["nome"], c["n"], c["carteira"]) for c in m["colunas"]] == [
        (CICLANO, 2, 3), (BELTRANO, 1, 1), ("Sem supervisor de campo", 1, 1)]
    por = {x["usina_id"]: x for x in m["lista"]}
    assert (por[1]["tecnico"], por[1]["tecnico_da_equipe"]) == (DA_FICHA, False)
    assert (por[3]["tecnico"], por[3]["tecnico_da_equipe"]) == (DA_EQUIPE, True)
    assert (por[1]["dias"], por[1]["ultima"], por[3]["dias"], por[3]["ultima"]) == (14, _dia(14), 999, None)
    assert por[1]["ultima_os"]["os"] == "800" and set(por[1]) == CHAVES_LINHA
    assert m["colunas"][0]["cobranca"].startswith(f"Olá! Rondas pendentes em {HOJE:%d/%m/%Y}.")


def test_as_outras_abas_nao_levam_o_mural_mas_contam(pedir):
    for aba in ("registros", "trackers"):
        k = pedir(aba=aba, q="&faixa=30")
        assert k["mural"] is None and k["n_aba"]["mural"] == 4 and k["aba"] == aba


def test_o_endereco_escolhe_o_agrupamento_a_visao_e_a_faixa_e_o_invalido_cai_no_padrao(pedir):
    m = pedir("&por=contrato&ver=quadro&faixa=30")["mural"]
    assert (m["por"], m["ver"], m["faixa"], _ids(m), m["total"]) == ("contrato", "quadro", "30", [10], 4)
    m = pedir("&por=x&ver=lista&faixa=z")["mural"]                   # "lista" foi a 2ª visão por algumas horas
    assert (m["por"], m["ver"], m["faixa"], len(m["lista"])) == ("campo", "painel", "", 4)


def test_os_filtros_de_sempre_valem_no_mural(pedir):
    assert _ids(pedir("&usina=1")["mural"]) == [1]
    assert _ids(pedir("&cliente=Outro+Cliente")["mural"]) == [3]
    assert _ids(pedir("&equipe=SP+Norte+01")["mural"]) == [1, 2]
    assert _ids(pedir("&regiao=Sul")["mural"]) == [3]
    assert _ids(pedir("&responsavel=Ciclano+Chefe")["mural"]) == [1, 2]
    assert _ids(pedir("&gestor=Ciclano+Chefe")["mural"]) == [3]
    assert _ids(pedir("&regiao_campo=Sul+01")["mural"]) == [3]
    k = pedir("&cliente=E1")                                     # sem ronda cobrada: vazio, e a tela diz por quê
    assert k["mural"]["cobradas"] == 0 and k["mural"]["lista"] == [] and k["cliente_sem_ronda"]
    # a busca filtra na página (campo-rondas.js), como nas outras abas: o servidor manda todas, para o apagar trazer de volta
    k = pedir("&q=altair")
    assert len(k["mural"]["lista"]) == 4 and k["q"] == "altair"


def test_quem_tem_os_dois_papeis_abre_so_com_o_do_agrupamento_de_agora(pedir):
    """O Beltrano é responsável da Coração e gestor da Altair e da Brodowski: com os dois filtros do login juntos, vazio."""
    login = {"responsavel": BELTRANO, "papel": _gestor(BELTRANO)}
    k = pedir(login=login)
    assert k["mural"]["por"] == "campo" and _ids(k["mural"]) == [3] and (k["responsavel"], k["gestor"]) == (BELTRANO, "")
    assert k["n_aba"]["mural"] == 1
    k = pedir("&por=contrato", login=login)
    assert _ids(k["mural"]) == [1, 2] and (k["responsavel"], k["gestor"]) == ("", BELTRANO)
    # a lista de usinas do filtro segue o que vale no mural
    assert [n for _u, n in k["opcoes_usina"]] == ["Altair", "Brodowski 1", "Em Dia", "Poconé"]
    # as outras abas seguem com os dois, como sempre; e o número do Mural nelas é o que ele abre
    k = pedir(aba="registros", login=login)
    assert (k["responsavel"], k["gestor"], k["registros"]) == (BELTRANO, BELTRANO, []) and k["n_aba"]["mural"] == 1


def test_quem_e_so_gestor_de_contrato_abre_por_contrato(pedir):
    k = pedir(login={"papel": _gestor(BELTRANO)})
    assert (k["mural"]["por"], k["gestor"], _ids(k["mural"])) == ("contrato", BELTRANO, [1, 2])
    # o agrupamento do endereço vence, e as usinas seguem as dele: são os supervisores de campo que ele cobra
    k = pedir("&por=campo", login={"papel": _gestor(BELTRANO)})
    assert (k["mural"]["por"], k["gestor"], _ids(k["mural"])) == ("campo", BELTRANO, [1, 2])
    assert k["mural"]["recorte"] == [f"supervisor de contrato {BELTRANO}"]
    # quem é só responsável abre por campo, nas dele
    k = pedir(login={"responsavel": CICLANO})
    assert (k["mural"]["por"], k["responsavel"], _ids(k["mural"])) == ("campo", CICLANO, [1, 2])


def test_o_filtro_do_endereco_vence_o_do_login(pedir):
    login = {"responsavel": BELTRANO, "papel": _gestor(BELTRANO)}
    assert _ids(pedir("&responsavel=*", login=login)["mural"]) == [3, 10, 1, 2]
    assert _ids(pedir("&responsavel=Ciclano+Chefe", login=login)["mural"]) == [1, 2]
    # o do outro papel, escolhido de propósito, vale junto
    assert _ids(pedir("&gestor=Ciclano+Chefe", login=login)["mural"]) == [3]
    # a região que o login do Supervisor de Campo traz não vale no mural; a escolhida, sim
    regiao = {"papel": {"pessoa_id": 92, "papel": "supervisor_campo", "regioes": ["Sul 01"]}}
    k = pedir(login=regiao)
    assert len(k["mural"]["lista"]) == 4 and k["regiao_campo"] == ""
    assert _ids(pedir("&regiao_campo=Sul+01", login=regiao)["mural"]) == [3]


def _link(html, rotulo):
    """O endereço de um link da barra pelo nome dele, com o `&amp;` desfeito."""
    achado = re.search(r'<a href="([^"]*)" data-troca[^>]*>' + rotulo, html) or re.search(
        r'<a href="([^"]*)" data-troca aria-label="' + rotulo + '"', html)
    return HTML.unescape(achado.group(1))


@pytest.fixture
def abrir(mural, logado):
    """`abrir(q, login=...)`: o HTML de verdade da tela."""
    def _abrir(q="?aba=mural", login=None):
        with logado.session_transaction() as s:
            s["responsavel_padrao"] = (login or {}).get("responsavel", "")
            s["supervisor_padrao"] = (login or {}).get("papel", {})
        r = logado.get("/t/campo/rondas" + q)
        assert r.status_code == 200
        return r.get_data(as_text=True)
    return _abrir


def _colunas_na_tela(html):
    return [HTML.unescape(x) for x in re.findall(r'<h3 class="rm-nome"[^>]*>([^<]*)</h3>', html)]


def test_o_filtro_que_so_veio_do_login_nao_vira_escolha_ao_trocar_de_agrupamento(abrir):
    """O formulário manda todas as listas, com o nome que o login marcou. O Beltrano aplicava um filtro no Mural, clicava em
    "contrato" e via as usinas de outro gestor; vindo das Rondas, via o Mural vazio."""
    login = {"responsavel": BELTRANO, "papel": _gestor(BELTRANO)}
    from urllib.parse import urlencode
    do_form = "?" + urlencode({"aba": "mural", "por": "campo", "ver": "quadro", "cliente": "Outro Cliente",
                               "responsavel": BELTRANO, "gestor": "*", "regiao_campo": "*"})
    html = abrir(do_form, login)
    assert _colunas_na_tela(html) == [BELTRANO]
    destino = _link(html, "Supervisor de contrato")
    assert "responsavel" not in destino and "gestor" not in destino and "cliente=Outro+Cliente" in destino
    # das Rondas, com os dois nomes no endereço: o número da aba e o que ela abre são os do Mural de sempre
    html = abrir("?" + urlencode({"aba": "registros", "responsavel": BELTRANO, "gestor": BELTRANO, "regiao_campo": "*"}), login)
    assert "Mural <b>1</b>" in html
    destino = _link(html, "Mural")
    assert _colunas_na_tela(abrir(destino + "&ver=quadro", login)) == [BELTRANO]


def test_o_nome_escolhido_de_proposito_segue_na_troca(abrir):
    login = {"responsavel": BELTRANO, "papel": _gestor(BELTRANO)}
    html = abrir("?aba=mural&ver=quadro&por=campo&responsavel=Ciclano+Chefe&gestor=*", login)
    assert "responsavel=Ciclano+Chefe" in _link(html, "Supervisor de contrato")
    # "Todos" escolhido por quem tem filtro no login também é escolha
    html = abrir("?aba=mural&por=campo&responsavel=*", login)
    assert "responsavel=%2A" in _link(html, "Rondas")


def test_passar_pelo_mural_nao_tira_o_filtro_do_login_das_rondas(abrir):
    login = {"papel": _gestor(BELTRANO)}
    html = abrir("?aba=mural&por=contrato&responsavel=*&gestor=Beltrano+Supervisor&regiao_campo=*", login)
    destino = _link(html, "Rondas")
    assert "gestor" not in destino and "responsavel" not in destino and "regiao_campo" not in destino


def test_o_quadro_na_tela(abrir):
    html = abrir("?aba=mural&ver=quadro")
    assert _colunas_na_tela(html) == [CICLANO, BELTRANO, "Sem supervisor de campo"]
    cartoes = re.findall(r'<li data-busca="[^"]*"><a class="rm-cartao".*?</a></li>', html, re.S)
    assert len(cartoes) == 4
    altair = next(c for c in cartoes if ">Altair</span>" in c)
    assert DA_FICHA in altair and BELTRANO in altair and "14 dias" in altair and "OS " in altair
    textos = [HTML.unescape(x) for x in re.findall(r'data-rm-copiar="([^"]*)"', html)]
    assert len(textos) == 2 and textos[0].splitlines()[1] == f"Supervisor de campo: {CICLANO}"     # a sem dono não tem
    # a linha "- ..." de cada usina está na ordem dos cartões da coluna: o script corta por ela quando há busca
    col = html.split('<section class="rm-col"')[1]
    nomes = [HTML.unescape(x) for x in re.findall(r'<span class="rm-usina"[^>]*>([^<]*)</span>', col)]
    assert [x[2:].split(" (")[0] for x in textos[0].splitlines() if x.startswith("- ")] == nomes == ["Altair", "Brodowski 1"]


def test_o_nome_do_cadastro_nao_vira_html_no_mural(mural, abrir):
    bloco = mural._id("cadastro_nexus", "usinas")["linhas"]
    usinas = [dict(zip(x["headers"], x["values"])) for x in bloco]
    for u in usinas:
        if u["usina_id"] == 1:
            u["nome"] = 'Alt"air <img src=x onerror=alert(1)>'
    _aba(mural, "cadastro_nexus", "usinas", usinas)
    visao.limpar()
    for q in ("?aba=mural", "?aba=mural&ver=lista"):
        html = abrir(q)
        assert "&lt;img src=x" in html and "<img src=x" not in html, q


def test_a_pagina_da_usina_volta_ao_mural_como_ele_estava(mural, logado):
    pagina = lambda ref: logado.get("/t/campo/rondas/usina/1", headers={"Referer": ref} if ref else {}).get_data(as_text=True)
    html = pagina("http://localhost/t/campo/rondas?aba=mural&por=contrato&faixa=14&cliente=Thopen&x=1")
    volta = HTML.unescape(re.search(r'<p class="cn-voltar"><a class="cn-link" href="([^"]*)">Voltar para o Mural</a>', html).group(1))
    assert volta == "/t/campo/rondas?aba=mural&por=contrato&faixa=14&cliente=Thopen"
    for ref in ("", "http://localhost/t/campo/rondas?aba=registros", "https://outro.site/x?aba=mural", "http://localhost/t/campo/usinas?aba=mural"):
        html = pagina(ref)
        assert "Voltar para o Mural" not in html and 'href="/t/campo/rondas?aba=registros">Voltar para Rondas</a>' in html


def _csv(cliente, q=""):
    r = cliente.get("/t/campo/rondas?aba=mural&csv=1" + q)
    texto = r.get_data(as_text=True)
    assert r.mimetype == "text/csv" and texto.startswith("\ufeff")
    return r.headers["Content-Disposition"], list(csv.DictReader(io.StringIO(texto[1:]), delimiter=";"))


def test_a_planilha_do_mural(mural, logado):
    nome, linhas = _csv(logado, "&ver=quadro")
    assert 'filename="mural-de-rondas.csv"' in nome and [x["Usina"] for x in linhas] == ["Coração 1", "Sem Dono", "Altair", "Brodowski 1"]
    assert list(linhas[0]) == ["Usina", "Cliente", "Cidade", "Estado", "Equipe", "Técnico", "Supervisor de campo",
                               "Supervisor de contrato", "Dias sem ronda", "Última ronda", "Última OS", "Data da última OS",
                               "Sujidade", "Vegetação", "Data da leitura", "Índice"]
    cor, _sem, alt, _bro = linhas
    assert (cor["Técnico"], cor["Dias sem ronda"], cor["Última ronda"], cor["Última OS"]) == (f"{DA_EQUIPE} (da equipe)", "", "nunca", "")
    assert (alt["Técnico"], alt["Supervisor de campo"], alt["Supervisor de contrato"]) == (DA_FICHA, CICLANO, BELTRANO)
    assert (alt["Dias sem ronda"], alt["Última ronda"], alt["Última OS"]) == ("14", _dia(14), "800")
    assert _sem["Supervisor de campo"] == "Sem supervisor de campo"


def test_a_planilha_segue_a_faixa_os_filtros_e_a_busca(mural, logado):
    usinas = lambda q: [x["Usina"] for x in _csv(logado, "&ver=quadro" + q)[1]]
    assert usinas("&faixa=14") == ["Altair"] and usinas("&cliente=Outro+Cliente") == ["Coração 1"]
    # a busca, como a da tela: cada palavra, sem acento e sem caixa, também no supervisor e no técnico
    assert usinas("&q=CORACAO") == ["Coração 1"] and usinas("&q=thopen+ciclano") == ["Altair", "Brodowski 1"]
    assert usinas("&q=fulana") == ["Altair", "Brodowski 1"] and usinas("&q=xique") == []        # na ficha e na equipe


# ── quem não pode ver ────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_cliente_continua_na_tela_dele_sem_o_mural_nem_o_tecnico(mural, entrar):  # noqa: F811
    c = entrar()
    for q in ("?aba=mural", "?aba=mural&csv=1", "?aba=mural&por=contrato&ver=lista"):
        r = c.get("/t/campo/rondas" + q)
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and r.mimetype == "text/html"
        for fora in ("data-rm-copiar", "Copiar cobrança", "Mural", DA_FICHA, DA_EQUIPE, CICLANO, BELTRANO):
            assert fora not in html, (q, fora)


def test_o_tecnico_da_ficha_nao_sai_para_o_cliente_nem_para_o_banco_nem_para_os_insights(mural):
    """Quem lê as linhas da cobertura copia campo a campo; a chave nova não pode ir de carona."""
    from nexus.comando import regras
    d = visao.rondas().dados
    assert any(c["tecnico_da_usina"] for c in d["cobertura"])
    saidas = {"cliente": VCL.rondas(d, {1, 2, 3, 9}, HOJE.replace(day=1), hoje=HOJE),
              "insights": regras.r11_sem_ronda(d["cobertura"]),
              "limpeza": visao.sujidade_vegetacao(d["todas"], d["mobilizadas"], {}, 90, d["hoje"]),
              "pendentes": [visao._item_pendente(c) for c in d["cobertura"]]}
    for quem, saida in saidas.items():
        texto = json.dumps(saida, default=str, ensure_ascii=False)
        assert "tecnico_da_usina" not in texto and DA_FICHA not in texto, quem
