"""A OS no nome da equipe de chamados entra no quadro de Garantias e no fato (14/12/2026).

Uma colega subiu à mão, no Fracttal, nove OS de acompanhamento para a equipe de chamados (22169 a 22177), com a etiqueta
CHAMADOS mas sem o título "Acompanhamento de chamado" nem a marca na nota, e o quadro não as mostrou. Levi: "se a OS
tiver para [a equipe de chamados] e tiver etiqueta de chamados, já aparece para ela"."""
import datetime as dt
from collections import Counter

from nexus.dados import fato_chamado as F
from nexus.dados import fatos as D
from nexus.torres.oscreator import ponte

ponte.modulo_do_clone("api")
from os_web import acomp_web as aw  # noqa: E402

EQUIPE = (77, "Equipe de Chamados")
HOJE = dt.datetime(2026, 12, 14, 10, 0)


def _linha(folio=22169, id_atrib=77, nome="Equipe de Chamados", descricao="[PRB100-ETKR26.100] - Tracker 26",
           tipo_tarefa="Corretiva", nota="Linha V02: 409"):
    return {"id": folio, "folio": str(folio), "descricao": descricao, "tipo_tarefa": tipo_tarefa, "note": nota,
            "id_atribuido": id_atrib, "atribuido_a": nome, "status_id": 1, "data": "2026-12-12T12:00:00",
            "cliente": "Cliente", "usina": "Usina", "ativo": "Tracker 26", "code": "PRB100-ETKR26.100", "tipo": "Tracker"}


def test_a_os_no_nome_da_equipe_entra_no_quadro_sem_titulo_nem_marca(monkeypatch):
    monkeypatch.setattr(aw, "equipe", lambda: EQUIPE)
    assert aw.eh_os3(_linha())
    assert aw.eh_os3(_linha(id_atrib=None))                                    # sem o id, pelo nome
    assert not aw.eh_os3(_linha(id_atrib=78, nome="Outra Pessoa"))             # de outra pessoa: fica de fora
    q = aw.montar_quadro([_linha(), _linha(22170, id_atrib=78, nome="Outra Pessoa")], {}, {}, HOJE)
    assert [c["folio"] for c in q["colunas"]["chegou"] + q["colunas"]["ticket"] + q["colunas"]["fim"]] == ["22169"]


def test_sem_a_equipe_definida_a_porta_fica_fechada(monkeypatch):
    """`da_equipe` diz sim a todas quando ninguém foi definido: aqui isso poria as 55 antigas no quadro."""
    monkeypatch.setattr(aw, "equipe", lambda: (0, ""))
    assert not aw.eh_os3(_linha())
    # as de antes seguem como eram
    assert aw.eh_os3(_linha(nota="[CHAMADO] Acompanhamento — STI · Tracker"))
    assert aw.eh_os3(_linha(descricao="[Tracker 1] - Acompanhamento de chamado STI", tipo_tarefa="Administrativa"))


def _w(folio=22169, labels=({"description": "CHAMADOS"},), **kw):
    d = {"wo_folio": str(folio), "id_status_work_order": "1", "creation_date": "2026-12-12T12:00:00+00:00",
         "task_note": "Linha V02: 409", "groups_1_description": "Site", "code": "PRB100-ETKR26.100",
         "description": "[PRB100-ETKR26.100] - Tracker 26", "tasks_log_task_type_main": "Administrativa",
         "labels": list(labels), "id_personnel": 77, "personnel_description": "Equipe de Chamados"}
    d.update(kw)
    return d


def test_o_fato_segue_a_mesma_regra():
    assert F.eh_os3(_w(), EQUIPE)
    assert F.eh_os3(_w(id_personnel=None), EQUIPE)                               # pelo nome
    assert F.eh_os3(_w(labels=[{"name": "Chamados"}]), EQUIPE)
    assert not F.eh_os3(_w(labels=[]), EQUIPE)                                     # sem a etiqueta, não
    assert not F.eh_os3(_w(id_personnel=78, personnel_description="Outra"), EQUIPE)
    assert not F.eh_os3(_w(), None) and not F.eh_os3(_w(), (0, ""))                # sem a equipe, porta fechada
    lig = D.Ligador([], [], [], {})
    assert [r[0] for r in F.linhas([_w()], lig, {}, dt.date(2026, 12, 14), {}, Counter(), equipe=EQUIPE)] == [22169]
    assert F.linhas([_w()], lig, {}, dt.date(2026, 12, 14), {}, Counter()) == []
