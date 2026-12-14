"""A Nova OS de acompanhamento (07/12/2026): o chamado que chegou por Teams ou WhatsApp vira a OS de acompanhamento na hora,
SÓ com a OS de origem conferida no Fracttal (decisão do Levi: "só com OS"). `os_web/acomp_nova.py` e as rotas
`/os/api/acomp/nova*`. Fracttal, banco e lista central de mentira; nada sai da máquina. Ativos, códigos e OS inventados (o
repositório é público)."""
import datetime as dt

import pytest
from test_oscreator_garantias_28_10 import tela  # noqa: F401 — a fixture é usada pelo nome

import api  # noqa: E402 — o api.py do clone (o sys.path vem do módulo acima)
from os_web import acomp_cadeia as AC  # noqa: E402
from os_web import acomp_equipe as AE  # noqa: E402
from os_web import acomp_nova as AN  # noqa: E402
from os_web import acomp_web as aw  # noqa: E402

BRT = dt.timezone(dt.timedelta(hours=-3))
AGORA = dt.datetime(2026, 12, 7, 10, 0, tzinfo=BRT)
INV = {"id": 501, "code": "TST-UFV100-INV1.1", "description": "Inversor 1.1 Huawei SUN2000 { TST-UFV100-INV1.1 }",
       "tipo": "Inversor", "usina": "Usina Teste", "cliente": "Cliente Teste"}
CAB = {"id": 502, "code": "TST-UFV100-TRF1", "description": "Transformador 1 { TST-UFV100-TRF1 }", "tipo": "Transformador",
       "usina": "Usina Teste", "cliente": "Cliente Teste"}


def _os(folio="12345", tipo="Corretiva", status=1, tarefas=(INV["code"],), code=INV["code"]):
    return {"folio": folio, "id_work_order": int(folio) * 10, "tipo": tipo, "status_id": status,
            "descricao": "Inversor desligado", "usinas": ["Usina Teste"], "event_date": "2026-12-05T14:30:00Z",
            "code": code, "ativo": "Inversor 1.1", "tarefas": [{"code": c} for c in tarefas]}


class Fracttal:
    def __init__(self):
        self.os = {"12345": _os()}
        self.vivas = {}              # {id da OS de origem: [nº das administrativas vivas]}; None = a leitura falhou
        self.criadas, self.etiquetas, self.na_lista = [], [], []
        self.abertos = {}            # {código: {inspecao, adm}}: a foto dos chamados em aberto

    def create_planned_os(self, asset, plan, **kw):
        self.criadas.append((asset, plan, kw))
        return {"id_work_order": 7770, "wo_folio": "777", "id_work_order_task": 1}


@pytest.fixture
def fr(monkeypatch):
    f = Fracttal()
    monkeypatch.setattr(api, "get_os_detalhes_por_folio", lambda folio: f.os.get(str(folio)))
    monkeypatch.setattr(api, "load_assets_cached", lambda *a, **k: [INV, CAB])
    monkeypatch.setattr(api, "create_planned_os", f.create_planned_os)
    monkeypatch.setattr(api, "label_id_por_nome", lambda n: 9001 if n == "CHAMADOS" else None)
    monkeypatch.setattr(api, "apply_labels", lambda wid, ids: f.etiquetas.append((wid, ids)) or {})
    monkeypatch.setattr(api, "_rpc_subtasks", lambda subs: [dict(s, id="x") for s in subs])
    monkeypatch.setattr(AC, "_vivas_ao_vivo", lambda wid: f.vivas.get(wid, []))
    monkeypatch.setattr(AC, "na_lista", lambda r: f.na_lista.append(r))
    monkeypatch.setattr(AN, "_chamado_aberto", lambda code: f.abertos.get(code))
    monkeypatch.setattr(AN, "agora_brt", lambda: AGORA)            # o relógio parado (a regra do CLAUDE.md)
    monkeypatch.setenv("OS_WEB_CHAMADO_RESP_ID", "4242")
    monkeypatch.setenv("OS_WEB_CHAMADO_RESP_NOME", "Equipe de Chamados")
    AE.configurar_pasta(None)
    return f


def _corpo(**kw):
    c = {"os": "12345", "ativo": INV["code"], "marca": "Huawei", "data_falha": "2026-12-05T11:30", "canal": "Teams",
         "pedido": "O cliente avisou\n pelo grupo · inversor parado"}
    c.update(kw)
    return c


def test_sem_a_os_de_origem_nada_nasce(fr):
    assert AN.conferir("")["erro"] == AN.ERRO_SEM_OS
    assert AN.conferir("abc")["erro"] == AN.ERRO_SEM_OS
    assert AN.conferir("999")["erro"].startswith("Não achei a OS 999 no Fracttal")
    assert AN.criar(_corpo(os=""))["erro"] == AN.ERRO_SEM_OS and not fr.criadas


@pytest.mark.parametrize("os_, motivo", [
    (_os(status=4), "está cancelada"),
    # a Inspeção do chamado (a etiqueta Aguardando Garantia); a Inspeção comum vale desde 14/12/2026
    # (`test_oscreator_garantias_origem_inspecao_14_12.py`)
    (dict(_os(tipo="Inspeção"), etiquetas=[{"id": 1, "nome": "Aguardando Garantia"}]),
     "é a Inspeção de um chamado de garantia, que já é da cadeia do chamado"),
    (_os(tipo="Administrativa"), "é Administrativa, que já é da cadeia do chamado"),
    (_os(tarefas=("TST-FORA-DO-CATALOGO",), code="TST-FORA-DO-CATALOGO"), "não está no catálogo"),
])
def test_a_os_que_nao_serve_de_origem_e_recusada_com_o_motivo(fr, os_, motivo):
    fr.os["12345"] = os_
    assert motivo in AN.conferir("12345")["erro"]
    assert motivo in AN.criar(_corpo())["erro"] and not fr.criadas


def test_a_origem_com_acompanhamento_vivo_ou_sem_leitura_nao_ganha_outra(fr):
    fr.vivas[123450] = ["700"]
    assert AN.conferir("OS 12.345")["erro"] == "A OS 12345 já tem a OS de acompanhamento 700: siga por ela no quadro."
    fr.vivas[123450] = None
    assert "Não consegui conferir no Fracttal" in AN.conferir("12345")["erro"]
    assert AN.criar(_corpo())["erro"] and not fr.criadas


def test_o_ativo_com_chamado_em_aberto_nao_ganha_outro(fr):
    fr.abertos[INV["code"]] = {"inspecao": "600", "adm": "601", "coluna": "ticket"}
    assert "já tem chamado em aberto (inspeção 600 e administrativa 601)" in AN.conferir("12345")["erro"]
    # na preventiva com dois ativos, o do chamado aberto fica marcado e o outro segue
    fr.os["12345"] = _os(tipo="Preventiva", tarefas=(INV["code"], CAB["code"], INV["code"]))
    c = AN.conferir("12345")
    assert [(a["code"], bool(a["aberto"])) for a in c["ativos"]] == [(INV["code"], True), (CAB["code"], False)]
    assert "já tem chamado em aberto" in AN.criar(_corpo())["erro"] and not fr.criadas


def test_conferir_traz_a_origem_os_ativos_e_a_marca_sugerida(fr):
    c = AN.conferir("12345")
    assert c["ok"] and c["origem"]["folio"] == "12345" and c["origem"]["id"] == 123450
    assert (c["origem"]["tipo"], c["origem"]["status"], c["origem"]["usina"]) == ("Corretiva", "Em Processo", "Usina Teste")
    assert c["origem"]["incidente"] == "05/12/2026 11:30"               # o UTC do Fracttal na hora de Brasília
    assert c["data_falha"] == "2026-12-05T11:30" and c["canais"] == list(AN.CANAIS)
    [a] = c["ativos"]
    assert (a["code"], a["tipo"], a["sugerida"]) == (INV["code"], "Inversor", "Huawei") and "Huawei" in a["marcas"]
    # o ativo sem processo de chamado escrito (o transformador) escolhe entre todas as marcas conhecidas, sem sugestão
    fr.os["12345"] = _os(tarefas=(CAB["code"],), code=CAB["code"])
    [a] = AN.conferir("12345")["ativos"]
    assert a["sugerida"] == "" and len(a["marcas"]) > 3


def test_criar_cria_a_administrativa_filha_da_origem_com_a_etiqueta(fr):
    r = AN.criar(_corpo())
    assert r == {"ok": True, "folio": "777", "id_work_order": 7770, "origem": "12345", "aviso": ""}
    [(asset, plano, kw)] = fr.criadas
    assert asset is INV and kw["id_parent"] == 123450 and kw["id_responsible"] == 4242
    assert kw["responsible_name"] == "Equipe de Chamados" and kw["linkar_plano"] is False
    assert plano["tasks_types_main_description"] == "Administrativa"
    assert [s["description"] for s in plano["subtasks"]] == ["Nº do ticket / protocolo aberto no fabricante"]
    assert kw["descricao"] == "[Inversor 1.1 Huawei SUN2000] - Acompanhamento de chamado Huawei"
    assert fr.etiquetas == [(7770, [9001])] and fr.na_lista and fr.na_lista[0]["wo_folio"] == "777"


def test_a_nota_e_a_que_o_quadro_le(fr):
    AN.criar(_corpo())
    nota = fr.criadas[0][2]["note"]
    assert nota.splitlines()[0] == "[CHAMADO] Acompanhamento — Huawei · Inversor"
    n = aw.ler_nota(nota)
    assert (n["marca"], n["tipo"], n["os_campo"], n["inspecao"], n["ativo"]) == ("Huawei", "Inversor", "12345", "",
                                                                                INV["code"])
    assert n["data_falha"] == "05/12/2026 11:30" and n["menos7_nota"] is True and n["abertura"] == ""
    info = {x["rotulo"]: x["valor"] for x in n["info"]}
    assert info["Solicitação recebida por"] == "Teams" and info["Aberta pelo Nexus em"] == "07/12/2026 10:00"
    assert info["Pedido"] == "O cliente avisou pelo grupo - inversor parado"     # uma linha, sem o '·' que separa
    linha = {"id": 7770, "folio": "777", "status_id": 1, "note": nota, "tipo_tarefa": "Administrativa",
             "descricao": fr.criadas[0][2]["descricao"], "data": "2026-12-07T13:00:00", "data_fim": ""}
    assert aw.eh_os3(linha)
    c = aw.cartao(linha, None, "", AGORA.replace(tzinfo=None))
    assert (c["canal"], c["os_campo"], c["retroativa"], c["col"]) == ("Teams", "12345", False, "chegou")
    chegada = aw.linha_do_tempo(c, [])[-1]
    assert chegada["texto"] == "Criada no Nexus a partir da OS 12345: a solicitação chegou por Teams."


def test_a_marca_a_confirmar_e_o_pedido_opcional(fr):
    AN.criar(_corpo(marca=AN.A_CONFIRMAR, pedido="", canal="WhatsApp"))
    kw = fr.criadas[0][2]
    assert kw["note"].splitlines()[0] == "[CHAMADO] Acompanhamento — marca a confirmar · Inversor"
    assert "Pedido:" not in kw["note"] and "Solicitação recebida por: WhatsApp" in kw["note"]
    assert kw["descricao"] == "[Inversor 1.1 Huawei SUN2000] - Acompanhamento de chamado"


@pytest.mark.parametrize("mexe, erro", [
    ({"canal": "Pombo"}, AN.ERRO_CANAL),
    ({"canal": ""}, AN.ERRO_CANAL),
    ({"data_falha": "ontem"}, AN.ERRO_DATA),
    ({"data_falha": ""}, AN.ERRO_DATA),
    ({"data_falha": "2026-12-08T09:00"}, AN.ERRO_DATA_FUTURA),
    ({"ativo": CAB["code"]}, AN.ERRO_ATIVO),                       # o transformador não é ativo desta OS de origem
    ({"marca": "Marca Inventada"}, AN.ERRO_MARCA),
])
def test_o_corpo_do_navegador_e_conferido_de_novo(fr, mexe, erro):
    assert AN.criar(_corpo(**mexe))["erro"] == erro and not fr.criadas


def test_sem_a_equipe_de_chamados_nao_cria(fr, monkeypatch):
    monkeypatch.delenv("OS_WEB_CHAMADO_RESP_ID")
    assert "equipe de chamados" in AN.criar(_corpo())["erro"] and not fr.criadas


def test_a_tela_tem_o_botao_e_as_rotas_conferem_e_criam(tela, fr, monkeypatch):
    c, _, rotas_acomp = tela
    h = c.get("/os/chamados/acompanhamento").get_data(as_text=True)
    assert "data-nova " in h and "+ Nova OS de acompanhamento" in h and "data-dlg-nova" in h
    assert 'data-abrir="/os/chamados/acompanhamento/"' in h                # sem o Nexus, a tela do chamado do OS Creator
    r = c.get("/os/api/acomp/nova/conferir?os=999")
    assert r.status_code == 422 and "Não achei a OS 999" in r.get_json()["erro"]
    j = c.get("/os/api/acomp/nova/conferir?os=12345").get_json()
    assert j["origem"]["folio"] == "12345" and "_ativos" not in j and "asset" not in j["ativos"][0]
    esquecidos = []
    monkeypatch.setattr(rotas_acomp, "_esquecer", lambda wid=None: esquecidos.append(wid))
    r = c.post("/os/api/acomp/nova", json=_corpo(canal="Pombo"))
    assert r.status_code == 422 and r.get_json()["erro"] == AN.ERRO_CANAL and not esquecidos
    j = c.post("/os/api/acomp/nova", json=_corpo()).get_json()
    assert j["mensagem"] == "OS 777 de acompanhamento criada, ligada à OS 12345." and j["folio"] == "777"
    assert esquecidos == [None]                                             # a próxima abertura do quadro relê
