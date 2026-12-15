"""As etapas de Serviços › Em andamento que o Nexus marca sozinho (11/12/2026), pelo link do terceiro e pela OS do Radar.
Estado montado à mão, com o gravador de verdade; nomes fictícios. Desenho:
docs/superpowers/specs/2026-12-11-etapas-automaticas-zeladoria-design.md"""
from datetime import date

import pytest

from nexus.cadastro.cifra import Cofre, gerar_chave
from nexus.sso.tabelas import ABA_OSG
from nexus.zeladoria import etapas_auto, gravacao

HOJE = date(2026, 12, 11)
ESC = "Fornecedor Escolhido"


def _cot(id_, numero="15222", head=ESC, **extra):
    return {"id": id_, "usina": "Usina A", "servico": "Roçagem", "status_head": head, "numero_os": numero,
            "etapas": {}, "data_execucao_inicio": None, "data_execucao_fim": None, "excluido": False, **extra}


TIPOS = {
    "cotacoes": {"id": "text", "usina": "text", "servico": "text", "status_head": "text", "numero_os": "text",
                 "etapas": "jsonb", "data_execucao_inicio": "date", "data_execucao_fim": "date", "excluido": "boolean"},
    "contrato_os": {"id": "text", "servico": "text", "numero_os": "text", "etapas": "jsonb",
                    "data_execucao_inicio": "date", "data_execucao_fim": "date", "excluido": "boolean"},
    "ordens_servico": {"id": "text", "numero": "text", "vinculo": "text", "observacao": "text", "data": "date",
                       "status": "text", "concluida_em": "date", "fracttal": "jsonb", "excluido": "boolean"},
    "log": {"id": "bigint", "em": "date", "quem": "text", "acao": "text", "alvo": "text", "cotacao_id": "text",
            "obs": "text"},
}


def _gravador(tmp_path, cotacoes=(), contrato=(), oss=()):
    abas = {"cotacoes": list(cotacoes), "contrato_os": list(contrato), "ordens_servico": list(oss), "log": []}
    g = gravacao.Gravador(base="http://pg.falso", token="t", sessao=None, cofre=Cofre(gerar_chave()),
                          diario=tmp_path / "diario.jsonl")
    g.carregar({"abas": abas, "tipos": TIPOS, "chaves": {a: "id" for a in abas}, "versao": 0, "versoes": {}})
    return g


def _sso(apr=(), rdo=(), eventos=()):
    return {"apr_submissoes": list(apr), "diario_registros": list(rdo), "epi_submissoes": [], ABA_OSG: list(eventos)}


def _apr(dia, numero="15222", link=True):
    return {"os_link": numero, "data_liberacao": dia} if link else {"numero_os": numero, "data_liberacao": dia}


def _rdo(dia, numero="15222"):
    return {"os_link": numero, "data": dia}


def _linha(g, aba, id_):
    return next(l for l in g.estado["abas"][aba] if l["id"] == id_)


def test_a_1a_apr_do_link_marca_documentos_e_inicio(tmp_path):
    g = _gravador(tmp_path, [_cot("C1")])
    r = etapas_auto.sincronizar(g, _sso(apr=[_apr("2026-12-09"), _apr("2026-12-08")]), HOJE)
    c = _linha(g, "cotacoes", "C1")
    assert c["etapas"]["documentosSeguranca"] == {"feito": True, "data": "2026-12-08", "auto": "apr"}
    assert c["data_execucao_inicio"] == "2026-12-08"
    assert c["etapas"]["execucaoInicio"]["auto"] == "apr"
    assert r["etapas"] == 2
    log = g.estado["abas"]["log"]
    assert len(log) == 1 and log[0]["acao"] == "etapa-automatica" and log[0]["quem"] == etapas_auto.SISTEMA["email"]
    assert "Documentos de segurança" in log[0]["obs"] and "1ª APR" in log[0]["obs"]


def test_a_apr_do_futuro_nao_conta(tmp_path):
    g = _gravador(tmp_path, [_cot("C1")])
    etapas_auto.sincronizar(g, _sso(apr=[_apr("2026-12-12"), _apr("2026-12-12", link=False)]), HOJE)
    c = _linha(g, "cotacoes", "C1")
    assert c["etapas"] == {} and c["data_execucao_inicio"] is None
    assert g.estado["versao"] == 0


def test_a_apr_do_site_antigo_marca_os_documentos_e_nao_o_inicio(tmp_path):
    """Levi, 14/12/2026, sobre a APR feita no site antigo, com o número da OS digitado: "As duas marcam". Ela marca os
    Documentos de segurança, com a origem dita; o Início do serviço segue só pela APR do link."""
    g = _gravador(tmp_path, [_cot("C1")])
    r = etapas_auto.sincronizar(g, _sso(apr=[_apr("2026-12-08", link=False)]), HOJE)
    c = _linha(g, "cotacoes", "C1")
    assert c["etapas"] == {"documentosSeguranca": {"feito": True, "data": "2026-12-08", "auto": "apr_site"}}
    assert c["data_execucao_inicio"] is None and r["etapas"] == 1
    log = g.estado["abas"]["log"]
    assert len(log) == 1 and "Documentos de segurança pela 1ª APR do site antigo" in log[0]["obs"]
    assert "Início do serviço" not in log[0]["obs"]
    # a de outra OS, com outro número digitado, não marca esta
    g2 = _gravador(tmp_path / "outra", [_cot("C1")])
    etapas_auto.sincronizar(g2, _sso(apr=[_apr("2026-12-08", numero="99999", link=False)]), HOJE)
    assert _linha(g2, "cotacoes", "C1")["etapas"] == {}


def test_com_as_duas_apr_os_documentos_vao_pela_primeira_e_o_inicio_pela_do_link(tmp_path):
    g = _gravador(tmp_path, [_cot("C1")])
    etapas_auto.sincronizar(g, _sso(apr=[_apr("2026-12-10"), _apr("2026-12-08", link=False)]), HOJE)
    c = _linha(g, "cotacoes", "C1")
    assert c["etapas"]["documentosSeguranca"] == {"feito": True, "data": "2026-12-08", "auto": "apr_site"}
    assert c["data_execucao_inicio"] == "2026-12-10" and c["etapas"]["execucaoInicio"]["auto"] == "apr"
    # no mesmo dia, vale a do link
    g2 = _gravador(tmp_path / "mesmo-dia", [_cot("C1")])
    etapas_auto.sincronizar(g2, _sso(apr=[_apr("2026-12-08", link=False), _apr("2026-12-08")]), HOJE)
    assert _linha(g2, "cotacoes", "C1")["etapas"]["documentosSeguranca"]["auto"] == "apr"


def test_o_cartao_diz_a_origem_da_apr_do_site():
    from pathlib import Path
    clone = (Path(etapas_auto.__file__).parents[1] / "torres" / "zeladoria" / "clone" / "radar.html").read_text(encoding="utf-8")
    linha = next(l for l in clone.splitlines() if l.startswith("var ORIGEM_AUTO"))
    assert "apr_site: 'pela APR do site antigo'" in linha and set(etapas_auto.ORIGEM) <= set(
        k.strip() for k in linha[linha.index("{") + 1:linha.index("}")].replace("'", "").split(",") for k in [k.split(":")[0]])


def test_nunca_passa_por_cima_do_que_foi_marcado_ou_mexido(tmp_path):
    feita = _cot("C1", etapas={"documentosSeguranca": {"feito": True, "data": "2026-12-01"}},
                 data_execucao_inicio="2026-12-02")
    desmarcada = _cot("C2", numero="15300", etapas={"documentosSeguranca": {"feito": False, "manual": True},
                                                     "execucaoInicio": {"previsto": None, "manual": True}})
    g = _gravador(tmp_path, [feita, desmarcada])
    etapas_auto.sincronizar(g, _sso(apr=[_apr("2026-12-08"), _apr("2026-12-08", "15300")]), HOJE)
    c1, c2 = _linha(g, "cotacoes", "C1"), _linha(g, "cotacoes", "C2")
    assert c1["etapas"]["documentosSeguranca"]["data"] == "2026-12-01" and c1["data_execucao_inicio"] == "2026-12-02"
    assert c2["etapas"]["documentosSeguranca"] == {"feito": False, "manual": True}
    assert c2["data_execucao_inicio"] is None


def test_agendamento_pelo_primeiro_prazo(tmp_path):
    g = _gravador(tmp_path, [_cot("C1")])
    eventos = [{"os_link": "15222", "evento": "prazo", "data": "2026-12-10", "prazo_fim": "2026-12-20",
                "criado_em": "2026-12-09T10:00:00"},
               {"os_link": "15222", "evento": "prazo", "data": "2026-12-08", "prazo_fim": "2026-12-15",
                "criado_em": "2026-12-07T10:00:00"}]
    etapas_auto.sincronizar(g, _sso(eventos=eventos), HOJE)
    assert _linha(g, "cotacoes", "C1")["etapas"]["agendamento"] == {
        "feito": True, "dataInicio": "2026-12-08", "dataFim": "2026-12-15", "auto": "prazo"}


def test_o_fim_so_com_a_os_fechada_e_o_ultimo_rdo_enquanto_aberta(tmp_path):
    os_aberta = {"id": "O1", "numero": "15222", "vinculo": "cot:C1", "status": "aberta", "fracttal": None,
                 "excluido": False}
    g = _gravador(tmp_path, [_cot("C1")], oss=[os_aberta])
    sso = _sso(apr=[_apr("2026-12-08")], rdo=[_rdo("2026-12-08"), _rdo("2026-12-10"), _rdo("2026-12-09")])
    etapas_auto.sincronizar(g, sso, HOJE)
    c = _linha(g, "cotacoes", "C1")
    assert c["data_execucao_fim"] is None and c["etapas"]["execucaoFim"]["ultimoRdo"] == "2026-12-10"
    assert "Fim do serviço" not in g.estado["abas"]["log"][0]["obs"]
    os_aberta["fracttal"] = {"status": 3, "concluida_em": "2026-12-11"}                      # concluída no Fracttal
    g.estado["abas"]["ordens_servico"] = [dict(os_aberta)]
    etapas_auto.sincronizar(g, sso, HOJE)
    c = _linha(g, "cotacoes", "C1")
    assert c["data_execucao_fim"] == "2026-12-10" and c["etapas"]["execucaoFim"]["auto"] == "rdo"
    assert "Fim do serviço" in g.estado["abas"]["log"][-1]["obs"]


def test_as_vistorias_pela_observacao_da_os_ligada(tmp_path):
    oss = [{"id": "V1", "numero": "16000", "vinculo": "cot:C1", "observacao": "Vistoria inicial - com o PCM",
            "data": "2026-12-01", "status": "aberta", "excluido": False},
           {"id": "V2", "numero": "16001", "vinculo": "cot:C1", "observacao": "Vistoria final", "data": "2026-12-09",
            "status": "concluida", "concluida_em": "2026-12-10", "excluido": False},
           {"id": "V3", "numero": "16002", "vinculo": "cot:C2", "observacao": "Vistoria inicial", "data": "2026-12-01",
            "status": "cancelada", "excluido": False},
           {"id": "V4", "numero": "16003", "vinculo": "cot:C2", "observacao": "Vistoria final", "data": "2026-12-01",
            "status": "aberta", "excluido": False}]
    g = _gravador(tmp_path, [_cot("C1"), _cot("C2", numero="15300")], oss=oss)
    etapas_auto.sincronizar(g, _sso(), HOJE)
    c1, c2 = _linha(g, "cotacoes", "C1"), _linha(g, "cotacoes", "C2")
    assert c1["etapas"]["osVistoriaInterna"] == {"feito": True, "data": "2026-12-01", "auto": "os"}
    assert c1["etapas"]["vistoriaFinalInterna"] == {"feito": True, "data": "2026-12-10", "auto": "os"}
    assert c2["etapas"] == {}                       # a cancelada não conta; a final aberta ainda não


def test_a_os_do_contrato_anual_tambem_e_a_cotacao_fora_de_andamento_nao(tmp_path):
    contrato = {"id": "K1", "servico": "Limpeza de módulos", "numero_os": "17000", "etapas": {},
                "data_execucao_inicio": None, "data_execucao_fim": None, "excluido": False}
    g = _gravador(tmp_path, [_cot("C1", head="Aguardando Decisão"), _cot("C2", excluido=True)], contrato=[contrato])
    etapas_auto.sincronizar(g, _sso(apr=[_apr("2026-12-08"), _apr("2026-12-09", "17000")]), HOJE)
    assert _linha(g, "contrato_os", "K1")["data_execucao_inicio"] == "2026-12-09"
    assert _linha(g, "cotacoes", "C1")["etapas"] == {} and _linha(g, "cotacoes", "C2")["etapas"] == {}


def test_a_segunda_volta_nao_grava_nada(tmp_path):
    g = _gravador(tmp_path, [_cot("C1")])
    sso = _sso(apr=[_apr("2026-12-08")], rdo=[_rdo("2026-12-08")])
    etapas_auto.sincronizar(g, sso, HOJE)
    v = g.estado["versao"]
    r = etapas_auto.sincronizar(g, sso, HOJE)
    assert g.estado["versao"] == v and r["etapas"] == 0 and len(g.estado["abas"]["log"]) == 1


def test_sem_numero_de_os_so_as_vistorias_pelo_vinculo(tmp_path):
    oss = [{"id": "V1", "numero": "16000", "vinculo": "cot:C1", "observacao": "vistoria inicial", "data": "2026-12-01",
            "status": "aberta", "excluido": False}]
    g = _gravador(tmp_path, [_cot("C1", numero=None)], oss=oss)
    etapas_auto.sincronizar(g, _sso(apr=[_apr("2026-12-08")]), HOJE)
    c = _linha(g, "cotacoes", "C1")
    assert set(c["etapas"]) == {"osVistoriaInterna"} and c["data_execucao_inicio"] is None


@pytest.mark.parametrize("obs", ["Vistoriaa inicial", "Fazer vistoria inicial", ""])
def test_so_a_observacao_que_comeca_com_vistoria_conta(tmp_path, obs):
    oss = [{"id": "V1", "numero": "16000", "vinculo": "cot:C1", "observacao": obs, "data": "2026-12-01",
            "status": "aberta", "excluido": False}]
    g = _gravador(tmp_path, [_cot("C1")], oss=oss)
    etapas_auto.sincronizar(g, _sso(), HOJE)
    assert _linha(g, "cotacoes", "C1")["etapas"] == {}


def test_a_os_com_vinculo_escrito_para_outro_servico_ou_nenhum_nao_casa_pelo_numero(tmp_path):
    """O clone (vinculoEfetivoOS) respeita o vínculo escrito: "nenhum" ou outro serviço. Pelo número, só a OS sem."""
    oss = [{"id": "V1", "numero": "15222", "vinculo": "nenhum", "observacao": "Vistoria inicial", "data": "2026-12-01",
            "status": "aberta", "excluido": False},
           {"id": "V2", "numero": "15300", "vinculo": "cot:C9", "observacao": "Vistoria inicial", "data": "2026-12-01",
            "status": "aberta", "excluido": False},
           {"id": "V3", "numero": "15400", "observacao": "Vistoria inicial", "data": "2026-12-02", "status": "aberta",
            "excluido": False}]
    g = _gravador(tmp_path, [_cot("C1"), _cot("C2", numero="15300"), _cot("C3", numero="15400")], oss=oss)
    etapas_auto.sincronizar(g, _sso(), HOJE)
    assert _linha(g, "cotacoes", "C1")["etapas"] == {} and _linha(g, "cotacoes", "C2")["etapas"] == {}
    assert _linha(g, "cotacoes", "C3")["etapas"]["osVistoriaInterna"]["data"] == "2026-12-02"
