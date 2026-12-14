"""A Inspeção comum vale como OS de origem da Nova OS de acompanhamento (14/12/2026).

O caso: a equipe de chamados quis abrir o chamado de uma OS de Inspeção em que o técnico viu que vai precisar de garantia,
e o botão recusava ("é Inspeção, que já é da cadeia do chamado"). A recusa de 25/11/2026 era para a Inspeção DO CHAMADO
(a 2ª OS da cadeia), que tem o mesmo tipo de tarefa da inspeção comum. Agora o botão recusa só a Inspeção do chamado,
reconhecida pela etiqueta "Aguardando Garantia" ou pelo título "Inspeção para chamado", e a Administrativa. O "Abrir
chamado" do card segue sem a Inspeção: lá ele cria outra Inspeção, a inspeção da inspeção do caso de 25/11.
Fracttal e banco de mentira (as fixtures do teste de 07/12); OS e ativos inventados."""
import pytest
from test_oscreator_garantias_nova_os_07_12 import INV, _corpo, _os, fr  # noqa: F401 — a fixture é usada pelo nome

from os_web import acomp_nova as AN  # noqa: E402
from os_web import insp_web as iw  # noqa: E402

INSPECAO_COMUM = dict(_os(tipo="Inspeção"), descricao="[Inversor 1.1] - Inspeção semestral do inversor",
                      etiquetas=[{"id": 7, "nome": "Preventiva programada"}])


def test_a_inspecao_comum_vale_como_origem_e_cria_a_administrativa(fr):
    fr.os["12345"] = INSPECAO_COMUM
    c = AN.conferir("12345")
    assert c["ok"] and c["origem"]["tipo"] == "Inspeção"
    r = AN.criar(_corpo())
    assert r["ok"] and r["origem"] == "12345" and len(fr.criadas) == 1
    _asset, plano, kw = fr.criadas[0]
    assert plano["tasks_types_main_description"] == "Administrativa" and kw["id_parent"] == 123450
    assert kw["note"].splitlines()[1].startswith("OS de campo: 12345 · Inspeção: - · Ativo: %s" % INV["code"])


@pytest.mark.parametrize("os_", [
    # a do chamado pela etiqueta com que ela nasce (no App e na web)
    dict(INSPECAO_COMUM, etiquetas=[{"id": 2036, "nome": "Aguardando Garantia"}]),
    # e pelo título, quando a etiqueta saiu à mão
    dict(INSPECAO_COMUM, descricao="[Inversor 1.1 Huawei] - Inspeção para chamado Huawei", etiquetas=[]),
    dict(INSPECAO_COMUM, descricao="[Inversor 1.1] - INSPECAO PARA CHAMADO Huawei", etiquetas=None),
])
def test_a_inspecao_do_chamado_segue_recusada(fr, os_):
    fr.os["12345"] = os_
    erro = AN.conferir("12345")["erro"]
    assert erro.startswith("A OS 12345 é a Inspeção de um chamado de garantia")
    assert AN.criar(_corpo())["erro"] == erro and not fr.criadas


@pytest.mark.parametrize("tipo", ["Administrativa", "Inspeção / Administrativa"])
def test_a_administrativa_segue_recusada_mesmo_sem_etiqueta(fr, tipo):
    fr.os["12345"] = dict(INSPECAO_COMUM, tipo=tipo)
    assert "que já é da cadeia do chamado" in AN.conferir("12345")["erro"]
    assert not fr.criadas


def test_o_abrir_chamado_do_card_segue_sem_a_inspecao():
    # o card cria outra Inspeção, filha desta: a inspeção da inspeção de 25/11/2026
    assert iw.pai_de_origem("Inspeção") is False
    assert iw.pai_de_origem("Preventiva") is True
