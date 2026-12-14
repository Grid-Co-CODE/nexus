"""Minha equipe, 14/12/2026: a OS pausada pelo técnico no Fracttal, sem motivo do PCM, se justifica pelo menu da linha.

O caso: um supervisor tinha uma OS pausada pelo técnico e não conseguia justificar "na programação semanal". A OS (pausada
em 12/12) não estava na semana do PCM, então não tinha cartão no kanban nem a janela com o "Técnico não consegue
fazer?"; na lista de OS pausadas, o menu só dizia "retome pelo App ou pelo Fracttal". Agora o menu da pausada sem motivo
traz o Justificar: o motivo (o cadastro do PCM) e a observação, gravados em todas as tarefas abertas da OS, pela OS
(valem em todos os ativos), tiradas da semana ou, fora dela, da Gestão PCM. Nunca da página.

Fixtures das outras rodadas da Minha equipe (nomes de mentira; repositório público)."""
import pytest
from test_campo_minha_equipe_01_12 import motivos  # noqa: F401
from test_campo_minha_equipe_30_11 import ALTAIR, CICLANO, URL, _html, pagina  # noqa: F401
from test_campo_minha_equipe_rodada4_01_12 import _copia_limpa, _linha_pausada  # noqa: F401
from test_campo_responsaveis import banco, tela  # noqa: F401  (fixtures)
from test_pcm_publicar import _no_setor, _pessoa

from nexus.cadastro import setor_ids as SID
from nexus.pcm import motivos as M
from nexus.pcm import telas as PT

JUSTIFICAR = URL + "/pausada/justificar"


def _am(app):
    return next(m["id"] for m in M.ativos(M.ler(app.config)) if m["nome"] == "Aguardando material")


def _da_os(app, os_):
    return [m for m in M.vigentes(app.config, M.ler(app.config, forcar=True)).values() if m["os"] == os_]


def test_a_pausada_sem_motivo_tem_o_justificar_no_menu(motivos, logado, app):
    li = _linha_pausada(_html(logado, responsavel=CICLANO), "19533")
    assert 'class="me-mais-b"' in li
    assert f'action="{JUSTIFICAR}"' in li and 'name="os" value="19533"' in li
    assert 'name="motivo_id"' in li and f'value="{_am(app)}">Aguardando material</option>' in li
    assert 'name="obs"' in li and "Justificar" in li and 'name="responsavel" value="Ciclano Chefe"' in li
    assert "retome a OS pelo App ou pelo Fracttal" in li
    # a pausada com motivo segue com o Voltar, sem o Justificar
    li = _linha_pausada(_html(logado, responsavel=CICLANO), "19540")
    assert "Voltar para a programação" in li and JUSTIFICAR not in li


def test_justificar_grava_o_motivo_pela_os(motivos, logado, app):
    am = _am(app)
    r = logado.post(JUSTIFICAR, data={"os": "19533", "motivo_id": str(am), "obs": "aguardando a peça",
                                      "responsavel": CICLANO, "v_inteira": "1"})
    assert r.status_code == 303 and r.headers["Location"].endswith("&inteira=1")
    marcas = _da_os(app, "19533")
    assert marcas and all(m["motivo_id"] == am and m["codigo"] == "" and m["obs"] == "aguardando a peça"
                          for m in marcas)
    html = logado.get(r.headers["Location"]).get_data(as_text=True)
    assert "Motivo marcado na OS 19533." in html


def test_sem_motivo_escolhido_nao_grava(motivos, logado, app):
    r = logado.post(JUSTIFICAR, data={"os": "19533", "motivo_id": "", "responsavel": CICLANO})
    assert r.status_code == 303 and not _da_os(app, "19533")
    assert "Escolha o motivo." in logado.get(r.headers["Location"]).get_data(as_text=True)


def test_a_os_fora_da_semana_vem_da_gestao(motivos, app):
    """A OS pausada que a semana não tem (o caso de 14/12/2026): as tarefas abertas da Gestão PCM."""
    with app.test_request_context("/"):
        ts = PT.tarefas_da_os(app.config, "18877")
    assert ts and all(t["os"] == "18877" and t["codigo"] == "" and t["tarefa"] for t in ts)
    assert ts[0]["usina"] == ALTAIR
    # finalizada não entra, e a OS que ninguém tem dá vazio
    with app.test_request_context("/"):
        assert PT.tarefas_da_os(app.config, "18950") == []
        assert PT.tarefas_da_os(app.config, "99999") == []


def test_os_sem_tarefa_aberta_diz_por_que(motivos, logado, app):
    r = logado.post(JUSTIFICAR, data={"os": "99999", "motivo_id": str(_am(app)), "responsavel": CICLANO})
    html = logado.get(r.headers["Location"]).get_data(as_text=True)
    assert "A OS 99999 não tem tarefa aberta na programação nem na Gestão PCM" in html


def test_so_quem_pode_marcar(motivos, app, monkeypatch):
    c = _pessoa(app)
    _no_setor(monkeypatch, SID.PERFORMANCE)
    dados = {"os": "19533", "motivo_id": str(_am(app)), "responsavel": CICLANO}
    assert c.post(JUSTIFICAR, data=dados).status_code == 403
    _no_setor(monkeypatch, SID.SUPERVISAO_CAMPO)
    assert c.post(JUSTIFICAR, data=dados).status_code == 303 and _da_os(app, "19533")
    # pedido de outro site não grava, nem para quem pode
    assert c.post(JUSTIFICAR, data=dados, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
