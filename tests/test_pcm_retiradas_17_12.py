"""As OS retiradas na criação da semana e o Voltar à programação (17/12/2026; o PCM, pelo Levi: "ele marca que não vai ter
a OS X mas o supervisor quer incluir na programação, porém o PCM não consegue voltar para a programação"). A lista sai
das observações da semana no Nexus; o Voltar grava pela fila do Quadro, com a confirmação de sempre."""
import json
from datetime import date

from nexus.pcm import geracao as G
from nexus.pcm import insumos as I
from nexus.pcm import quadro as Q
from nexus.pcm import retiradas as R
from test_pcm_publicar import GitHubFalso, _com_github
from test_pcm_quadro import _banco

OBS = """@usina Usina Teste = seg, qua
# tiradas na criação
6; não
7; NAO
15448; qua; ; tarde; sem: [Grid Co.] - MPM - Trafo, [Grid Co.] - MPA - Inversor @ STB100-INVR1.11
OS 9; não
10; sab
"""
FRACTTAL = [{"os": "6", "estado": "Não iniciada", "tipo": "Corretiva", "usina": "Usina Seis"},
            {"os": "6", "estado": "Finalizada", "tipo": "Corretiva", "usina": "Usina Seis"},
            {"os": "7", "estado": "Finalizada", "tipo": "Preventiva", "usina": "Usina Sete"}]


def test_a_lista_sai_das_observacoes_e_o_robo_nao_leu_a_parte():
    r = R.da_semana(OBS, {"rows": [], "pendentes": []}, FRACTTAL)
    por = {(i["os"], i["como"]): i for i in r["itens"]}
    assert set(por) == {("6", "inteira"), ("7", "inteira"), ("15448", "tarefas")}
    seis = por[("6", "inteira")]
    assert seis["usina"] == "Usina Seis" and seis["tipo"] == "Corretiva" and (seis["abertas"], seis["total"]) == (1, 2)
    assert seis["pode_voltar"] and seis["linha"] == 3 and seis["porque"] == '"não" nas observações'
    assert not por[("7", "inteira")]["pode_voltar"]                    # tudo finalizado no Fracttal: nada a voltar
    t = por[("15448", "tarefas")]
    assert t["tarefas"] == ["[Grid Co.] - MPM - Trafo", "[Grid Co.] - MPA - Inversor @ STB100-INVR1.11"]
    assert t["nomes"][1] == "[Grid Co.] - MPA - Inversor · STB100-INVR1.11" and t["pode_voltar"]   # sem leitura: pode
    assert [x["linha"] for x in r["nao_lidas"]] == [6, 7]               # "OS 9; não" e o sábado
    assert "comece pelo número" in r["nao_lidas"][0]["problema"]
    assert [i["os"] for i in r["itens"]][-1] == "7"                     # as que não podem voltar vão para o fim


def test_a_que_ja_voltou_a_semana_nao_volta_de_novo():
    r = R.da_semana("6; não\n", {"rows": [{"os_id": "6"}], "pendentes": []}, FRACTTAL)
    assert r["itens"][0]["na_semana"] and not r["itens"][0]["pode_voltar"]
    assert R.por_os(r) == {}


def test_linhas_de_volta():
    inteira = {"os": "6", "como": "inteira", "tarefas": []}
    assert R.linhas_de_volta(inteira, "ter") == ["6; ter"]
    assert R.linhas_de_volta(inteira, "ter", "tarde") == ["6; ter; ; tarde"]
    tarefas = {"os": "15448", "como": "tarefas", "tarefas": ["A", "B @ X1"]}
    assert R.linhas_de_volta(tarefas, "qua") == ["15448; qua; ; ; só: A, B @ X1"]
    longas = {"os": "13480", "como": "tarefas", "tarefas": [f"[Grid Co.] - MPA - Inversor @ STB100-INVR1.{n}" for n in range(1, 21)]}
    ls = R.linhas_de_volta(longas, "qui", "manhã")
    assert len(ls) > 1 and all(len(l) <= R.TETO_LINHA for l in ls)
    assert sum(l.count("@") for l in ls) == 20 and all(l.startswith("13480; qui; ; manhã; só: ") for l in ls)


def test_a_fila_so_aceita_a_retirada_que_pode_voltar():
    voltam = R.por_os(R.da_semana(OBS, {"rows": [], "pendentes": []}, FRACTTAL))
    sem = {"rows": [], "pendentes": []}
    linhas, prob = Q.linhas_da_fila(sem, [{"os": "6", "dia": "ter", "turno": "tarde", "volta": 1},
                                          {"os": "15448", "dia": "qua", "volta": 1}], voltam)
    assert prob == [] and linhas == ["6; ter; ; tarde",
                                     "15448; qua; ; ; só: [Grid Co.] - MPM - Trafo, [Grid Co.] - MPA - Inversor @ STB100-INVR1.11"]
    _, prob = Q.linhas_da_fila(sem, [{"os": "7", "dia": "ter", "volta": 1}], voltam)
    assert "não está entre as retiradas" in prob[0]
    _, prob = Q.linhas_da_fila(sem, [{"os": "6", "dia": "sab", "volta": 1}], voltam)
    assert "dia inválido" in prob[0]
    _, prob = Q.linhas_da_fila(sem, [{"os": "6", "dia": "ter", "volta": 1}], None)   # sem a lista: nada volta
    assert prob


# ── a tela e o Voltar ────────────────────────────────────────────────────────────────────────────────────────────
def _semana_em_curso(app, tmp_path, monkeypatch, obs="15448; não\n7; nao\nOS 9; não\n"):
    monkeypatch.setattr(Q, "hoje", lambda: date(2026, 10, 7))
    app.config.update(NEXUS_PCM_FONTE=str(_banco(tmp_path)), NEXUS_PCM_TRABALHO=str(tmp_path / "trab"))
    I.salvar_observacoes(G.pasta_trabalho(app.config), "2026-W41", obs)


def test_tela_mostra_as_retiradas_e_o_voltar(app, logado, tmp_path, monkeypatch):
    _semana_em_curso(app, tmp_path, monkeypatch)
    html = logado.get("/t/pcm/tarefas?semana=2026-W41").get_data(as_text=True)
    bloco = html.split('id="retiradas"', 1)[1].split("</details>", 1)[0]
    assert "Retiradas na criação da semana" in bloco and "15448" in bloco and "A OS inteira" in bloco
    assert "O robô não leu" in bloco and "OS 9; não" in bloco
    assert 'data-volta data-os="15448"' in bloco and 'name="de" value="tarefas"' in bloco
    assert "pcm-retiradas.js" in html


def test_voltar_a_programacao_na_semana_em_curso(app, logado, tmp_path, monkeypatch):
    _semana_em_curso(app, tmp_path, monkeypatch)
    gh = _com_github(app.config, GitHubFalso({"Observacoes_Semana_Atual.txt": b"6; nao\n"}))
    itens = json.dumps([{"os": "15448", "dia": "ter", "turno": "tarde", "volta": 1}])
    r = logado.post("/t/pcm/quadro/reprogramar", data={"semana": "2026-W41", "itens": itens, "de": "tarefas"})
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and not gh.commits                       # primeiro, a confirmação
    assert "15448; ter; ; tarde" in html and 'name="de" value="tarefas"' in html and "Voltar a Tarefas e OS" in html
    sha = html.split('name="sha_visto" value="', 1)[1].split('"', 1)[0]
    r = logado.post("/t/pcm/quadro/reprogramar", data={"semana": "2026-W41", "itens": itens, "de": "tarefas",
                                                       "confirmo": "1", "sha_visto": sha})
    loc = r.headers["Location"]
    assert r.status_code == 303 and "/t/pcm/tarefas?" in loc and "feito=aplicado" in loc and loc.endswith("#retiradas")
    assert gh.arquivos["Observacoes_Semana_Atual.txt"].decode("utf-8").splitlines()[1:] == ["6; nao", "15448; ter; ; tarde"]
    assert "o robô do PCM traz a OS na próxima rodada" in logado.get(loc.split("#")[0]).get_data(as_text=True)


def test_voltar_o_que_nao_foi_retirado_nao_grava(app, logado, tmp_path, monkeypatch):
    _semana_em_curso(app, tmp_path, monkeypatch)
    gh = _com_github(app.config, GitHubFalso({"Observacoes_Semana_Atual.txt": b""}))
    itens = json.dumps([{"os": "999", "dia": "ter", "volta": 1}])
    r = logado.post("/t/pcm/quadro/reprogramar", data={"semana": "2026-W41", "itens": itens, "de": "tarefas"})
    html = r.get_data(as_text=True)                                     # a confirmação mostra o porquê e não deixa gravar
    assert not gh.commits and 'name="confirmo"' not in html and "Voltar a Tarefas e OS" in html
    assert "não está entre as retiradas" in html


def test_o_quadro_mostra_as_mesmas_retiradas(app, logado, tmp_path, monkeypatch):
    """Levi, 18/12/2026: "essas OS que foram tiradas na criação da semana, elas também tem no quadro da semana? ... para
    o cara poder analisar". O mesmo bloco de Tarefas e OS, abaixo do quadro; o Voltar dele grava pela fila e volta ao
    Quadro (sem o `de=tarefas`)."""
    _semana_em_curso(app, tmp_path, monkeypatch)
    html = logado.get("/t/pcm/quadro?semana=2026-W41").get_data(as_text=True)
    bloco = html.split('id="retiradas"', 1)[1].split("</details>", 1)[0]
    assert "Retiradas na criação da semana" in bloco and "15448" in bloco and "A OS inteira" in bloco
    assert "O robô não leu" in bloco and 'data-volta data-os="15448"' in bloco
    assert 'name="de"' not in bloco and "pcm-retiradas.js" in html
    gh = _com_github(app.config, GitHubFalso({"Observacoes_Semana_Atual.txt": b""}))
    itens = json.dumps([{"os": "15448", "dia": "ter", "turno": "tarde", "volta": 1}])
    r = logado.post("/t/pcm/quadro/reprogramar", data={"semana": "2026-W41", "itens": itens})
    sha = r.get_data(as_text=True).split('name="sha_visto" value="', 1)[1].split('"', 1)[0]
    r = logado.post("/t/pcm/quadro/reprogramar", data={"semana": "2026-W41", "itens": itens, "confirmo": "1",
                                                       "sha_visto": sha})
    assert r.status_code == 303 and "/t/pcm/quadro?" in r.headers["Location"]
    assert "15448; ter; ; tarde" in gh.arquivos["Observacoes_Semana_Atual.txt"].decode("utf-8")
