"""O Gravar da fila volta para a Minha equipe (Levi, 30/11/2026: quem reprograma a equipe dele na Minha equipe
continua nela, não cai no Quadro do PCM). O campo `volta_equipe` (o nome do responsável) desvia só o redirecionamento
de "salvo" e "aplicado"; o caminho é fixo e o nome vai só na query. Sem o campo, tudo como antes.

Revisão final (30/11/2026): a volta leva a MESMA semana (`semana`, `rodada`) e os filtros que existem na Minha equipe
(`equipe`, `q`): sem a semana, a frase "N linhas gravadas…" dizia outra semana e o `D.feito` limpava a fila errada. A
confirmação da semana em curso leva os filtros adiante, e o "Voltar" dela volta à Minha equipe."""
import json
from datetime import date
from urllib.parse import urlencode

from nexus.pcm import quadro as Q
from test_pcm_geracao import config, origem  # noqa: F401 (fixtures)
from test_pcm_publicar import _rodada
from test_pcm_quadro import _banco, _com_github, GitHubFalso


def _preparar_nexus(app, config, origem, monkeypatch):
    monkeypatch.setattr(Q, "hoje", lambda: date(2026, 10, 2))        # a W41 ainda vai começar
    app.config.update({k: v for k, v in config.items() if k != "TESTING"})
    gravou = []
    monkeypatch.setattr(Q, "salvar_no_nexus", lambda *a, **k: gravou.append(a))
    return _rodada(app.config, origem), gravou


ITENS = json.dumps([{"os": "15021", "tarefa": "MPM cabine", "dia": "sex", "turno": "tarde"}])


def test_o_gravar_nas_observacoes_volta_para_a_minha_equipe(app, logado, config, origem, monkeypatch):
    rid, gravou = _preparar_nexus(app, config, origem, monkeypatch)
    r = logado.post("/t/pcm/quadro/reprogramar", data={"semana": "2026-W41", "rodada": rid, "itens": ITENS,
                                                       "volta_equipe": "Ciclano Chefe"})
    assert r.status_code == 303 and gravou
    assert r.headers["Location"].endswith("/t/campo/responsaveis/equipe?" + urlencode(
        {"responsavel": "Ciclano Chefe", "semana": "2026-W41", "rodada": rid, "feito": "salvo", "n": 1}))


def test_a_volta_leva_a_equipe_e_a_busca_da_minha_equipe(app, logado, config, origem, monkeypatch):
    """Os filtros que existem na Minha equipe (equipe e busca) voltam; o que ela não tem (o tipo) não vai."""
    rid, _ = _preparar_nexus(app, config, origem, monkeypatch)
    r = logado.post("/t/pcm/quadro/reprogramar", data={
        "semana": "2026-W41", "rodada": rid, "itens": ITENS, "volta_equipe": "Ciclano Chefe",
        "f_equipe": "SP Norte 01|SP Norte 02", "f_q": "cabine", "f_tipo": "Corretiva"})
    assert r.status_code == 303
    assert r.headers["Location"].endswith("/t/campo/responsaveis/equipe?" + urlencode(
        {"responsavel": "Ciclano Chefe", "semana": "2026-W41", "rodada": rid, "equipe": "SP Norte 01|SP Norte 02",
         "q": "cabine", "feito": "salvo", "n": 1}))


def test_sem_volta_equipe_segue_no_quadro(app, logado, config, origem, monkeypatch):
    rid, _ = _preparar_nexus(app, config, origem, monkeypatch)
    r = logado.post("/t/pcm/quadro/reprogramar", data={"semana": "2026-W41", "rodada": rid, "itens": ITENS})
    assert r.status_code == 303 and "/t/pcm/quadro?" in r.headers["Location"]
    assert "responsaveis/equipe" not in r.headers["Location"]


def test_a_volta_e_limpa(app, logado, config, origem, monkeypatch):
    rid, _ = _preparar_nexus(app, config, origem, monkeypatch)
    r = logado.post("/t/pcm/quadro/reprogramar", data={"semana": "2026-W41", "rodada": rid, "itens": ITENS,
                                                       "volta_equipe": "  Fulano\r\nX" + "y" * 300})
    loc = r.headers["Location"]
    assert "%0D" not in loc and "%0A" not in loc and "/t/campo/responsaveis/equipe?responsavel=FulanoX" in loc


def test_a_confirmacao_leva_a_volta_adiante(app, logado, tmp_path, monkeypatch):
    monkeypatch.setattr(Q, "hoje", lambda: date(2026, 10, 7))
    app.config.update(NEXUS_PCM_FONTE=str(_banco(tmp_path)), NEXUS_PCM_TRABALHO=str(tmp_path / "trab"))
    gh = _com_github(app.config, GitHubFalso({"Observacoes_Semana_Atual.txt": b"15448; nao\n"}))
    itens = json.dumps([{"os": "6", "tarefa": "Troca de fusível", "dia": "qui", "turno": "manhã"}])
    r = logado.post("/t/pcm/quadro/reprogramar", data={"semana": "2026-W41", "itens": itens,
                                                       "volta_equipe": "Ciclano Chefe", "f_equipe": "SP Norte 02"})
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and 'name="volta_equipe" value="Ciclano Chefe"' in html
    # a equipe vai adiante na confirmação, e o "Voltar" dela volta à Minha equipe (na mesma semana e equipe)
    assert 'name="f_equipe" value="SP Norte 02"' in html
    volta = "/t/campo/responsaveis/equipe?" + urlencode(
        {"responsavel": "Ciclano Chefe", "semana": "2026-W41", "equipe": "SP Norte 02"})
    assert f'href="{volta.replace("&", "&amp;")}"' in html
    assert "Voltar à Minha equipe" in html and "Voltar ao quadro" not in html
    sha = html.split('name="sha_visto" value="', 1)[1].split('"', 1)[0]
    r = logado.post("/t/pcm/quadro/reprogramar", data={"semana": "2026-W41", "itens": itens, "confirmo": "1",
                                                       "sha_visto": sha, "volta_equipe": "Ciclano Chefe",
                                                       "f_equipe": "SP Norte 02"})
    assert r.status_code == 303 and gh.commits
    assert (volta + "&feito=aplicado&n=1&commit=") in r.headers["Location"]


def test_a_confirmacao_sem_volta_equipe_volta_ao_quadro(app, logado, tmp_path, monkeypatch):
    """Sem o campo, o "Voltar ao quadro" de sempre."""
    monkeypatch.setattr(Q, "hoje", lambda: date(2026, 10, 7))
    app.config.update(NEXUS_PCM_FONTE=str(_banco(tmp_path)), NEXUS_PCM_TRABALHO=str(tmp_path / "trab"))
    _com_github(app.config, GitHubFalso({"Observacoes_Semana_Atual.txt": b"15448; nao\n"}))
    itens = json.dumps([{"os": "6", "tarefa": "Troca de fusível", "dia": "qui", "turno": "manhã"}])
    html = logado.post("/t/pcm/quadro/reprogramar", data={"semana": "2026-W41", "itens": itens}).get_data(as_text=True)
    assert 'href="/t/pcm/quadro?semana=2026-W41">Voltar ao quadro' in html and "Voltar à Minha equipe" not in html


def test_o_502_do_publicar_segue_a_tela_de_erro(app, logado, config, origem, monkeypatch):
    """Regressão (30/11/2026): a troca do volta_equipe pegou o Publicar por engano e a falha do GitHub virava 500."""
    from nexus.pcm import publicar as PB
    from test_pcm_publicar import SABADO_ANTES
    monkeypatch.setattr(PB, "_agora", lambda: SABADO_ANTES)
    app.config.update({k: v for k, v in config.items() if k != "TESTING"})
    rid = _rodada(app.config, origem)
    _com_github(app.config, GitHubFalso({}))

    def _fora(*a, **k):
        raise ConnectionError("fora")
    monkeypatch.setattr(PB, "publicar", _fora)
    r = logado.post("/t/pcm/gerar/publicar", data={"rodada": rid, "repo_ja_tem": "1", "confirmo": "1", "substituir": "1"})
    assert r.status_code == 502 and "O GitHub não respondeu (ConnectionError)" in r.get_data(as_text=True)
