"""O código antigo do ativo, sem o cliente na frente (25/12/2026).

O caso: em 24/12/2026 o Fracttal passou a trazer o cliente no código dos ativos de dezenas de usinas ("ABC100-INVR1.1" virou
"ZETA-ABC100-INVR1.1"). A OS guarda o código do dia em que nasceu, e ~30% das OS do Histórico ficaram sem cliente e sem usina,
fora do filtro da usina. Usinas, clientes e números inventados."""
import sys
import time

import pytest

from nexus.torres.oscreator import ponte

if ponte.RAIZ_CLONE not in sys.path:
    sys.path.append(ponte.RAIZ_CLONE)

import api  # noqa: E402
import ativos_central as AC  # noqa: E402
from os_web import acomp_nova, acomp_web, chamado_aberto, insp_web, investigar_web as IW, rotas, tradicional_web  # noqa: E402


def _reg(i, code, cliente, usina, tipo="Inversor"):
    return {"id": i, "code": code, "description": "Inversor %d" % i, "cliente": cliente, "usina": usina, "tipo": tipo,
            "id_parent": 1, "id_type_item": 2, "id_group_task": None, "path": ""}


@pytest.fixture(autouse=True)
def catalogo():
    AC.reiniciar()
    AC.trocar([_reg(1, "ZETA-ABC100-INVR1.1", "Zeta", "Zeta - Usina Alfa 1 - PA"),
               _reg(2, "ZETA-ABC100-INVR1.2", "Zeta", "Zeta - Usina Alfa 1 - PA"),
               _reg(3, "ZETA-IPX100-INVR1.1", "Zeta", "Zeta - Usina Beta 1 - PA"),
               _reg(4, "OMG-IPX100-INVR1.1", "Omega", "Omega - Usina Gama 1 - PA"),
               _reg(5, "OMG-IPX100-INVR9.9", "Omega", "Omega - Usina Gama 1 - PA"),
               _reg(6, "NBS100-INVR1.1", "Omega", "Omega - Usina Delta 1 - PA")], "rpc", lido_em=time.time())
    yield
    AC.reiniciar()


def _linha(codigo):
    return api._shape_wo_row({"id": 9, "wo_folio": "21000", "items_log_descriptions": "Inversor 1.1 { %s }" % codigo})


@pytest.mark.parametrize("codigo", ["ZETA-ABC100-INVR1.1", "ABC100-INVR1.1", "NBS100-INVR1.1"])
def test_a_os_com_o_codigo_antigo_tem_cliente_e_usina(codigo):
    d = _linha(codigo)
    assert d["usina"].startswith("Usina Alfa 1" if "ABC100" in codigo else "Usina Delta 1") and d["cliente"] != "—"
    assert d["code"] == codigo                                   # o que a OS guarda não é reescrito


@pytest.mark.parametrize("codigo", ["IPX100-INVR1.1", "IPX100-INVR9.9", "ABC100-INVR7.7", "XYZ999-INVR1.1", ""])
def test_sem_certeza_fica_em_branco(codigo):
    """A sigla de dois clientes não diz de quem é, nem quando só um deles tem aquele ativo hoje: "—", e não um chute."""
    d = _linha(codigo)
    assert (d["cliente"], d["usina"]) == ("—", "—")


def test_o_catalogo_continua_como_ele_e():
    cat = AC.atual()
    assert "ABC100-INVR1.1" not in cat.por_codigo and len(cat.por_codigo) == 6 == len(cat.local_por_codigo)
    assert cat.por_codigo.get("ABC100-INVR1.1") is cat.por_codigo["ZETA-ABC100-INVR1.1"]
    assert AC.registro("ABC100-INVR1.1")["id"] == 1 and AC.registro("IPX100-INVR1.1") is None
    assert AC.codigo_atual("ABC100-INVR1.2") == "ZETA-ABC100-INVR1.2" and AC.codigo_atual("NADA") == "NADA"


def test_investigar_o_ativo_acha_as_os_de_antes_e_de_depois():
    assert AC.codigos_da_os("ZETA-ABC100-INVR1.1") == {"ZETA-ABC100-INVR1.1", "ABC100-INVR1.1"}
    assert AC.codigos_da_os("ZETA-IPX100-INVR1.1") == {"ZETA-IPX100-INVR1.1"}      # pode ser do outro cliente
    for codigo in ("ZETA-ABC100-INVR1.1", "abc100-invr1.1"):
        assert IW.do_ativo({"codigos": ["X", codigo]}, "ZETA-ABC100-INVR1.1")
    assert not IW.do_ativo({"codigos": ["ABC100-INVR1.2"]}, "ZETA-ABC100-INVR1.1") and not IW.do_ativo({"codigos": [""]}, "")


def test_a_marcacao_dos_ativos_e_o_chamado_aberto(monkeypatch):
    monkeypatch.setattr(rotas.lista_central, "codigos_recentes", lambda dias: ["ABC100-INVR1.1", "NBS100-INVR1.1"])
    assert rotas.os_recentes(30) == ["ZETA-ABC100-INVR1.1", "NBS100-INVR1.1"]
    monkeypatch.setattr(chamado_aberto, "_ler", lambda: {"ABC100-INVR1.1": {"inspecao": "7", "adm": "", "coluna": "x"}})
    chamado_aberto.esquecer()
    try:
        assert chamado_aberto.do_ativo("ZETA-ABC100-INVR1.1")["inspecao"] == "7"       # não abre outro
        assert chamado_aberto.do_ativo("ZETA-ABC100-INVR1.2") is None
    finally:
        chamado_aberto.esquecer()


def test_criar_a_partir_da_os_antiga_acha_o_ativo(monkeypatch):
    """O "Solicitar OS", a administrativa que nasce da Inspeção e o tracker do de-para chegam com o código antigo."""
    lista = AC.atual().lista
    monkeypatch.setattr(api, "load_assets_cached", lambda *a, **k: lista)
    assert api._asset_by_code("ABC100-INVR1.1")["id"] == 1
    assert insp_web.ativo_por_code(lista, "ABC100-INVR1.1")["id"] == 1 and insp_web.ativo_por_code(lista, "") is None
    assert tradicional_web.onde_do_ativo(lista, "ABC100-INVR1.1")["code"] == "ZETA-ABC100-INVR1.1"
    achados = acomp_nova.ativos_da_os({"tarefas": [{"code": "ABC100-INVR1.1"}, {"code": "ZETA-ABC100-INVR1.1"}]}, lista)
    assert [a["code"] for a in achados] == ["ZETA-ABC100-INVR1.1"]                      # o mesmo ativo, uma vez


def test_os_outros_chamados_do_mesmo_ativo_com_o_codigo_de_antes():
    novo = {"folio": "2", "code": "ZETA-ABC100-INVR1.1"}
    velho, outro = {"folio": "1", "code": "ABC100-INVR1.1"}, {"folio": "3", "code": "ABC100-INVR1.2"}
    assert acomp_web.outros(novo, [novo, velho, outro])["ativo"] == [velho]
