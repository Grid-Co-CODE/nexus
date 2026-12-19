"""As OS retiradas na criação da semana também na Minha equipe (19/12/2026; Levi, 18/12: "essas OS que foram tiradas na
criação da semana ... para o cara poder analisar"; a Minha equipe ficou para depois). Só as das usinas do responsável,
pela usina da OS no Fracttal (a Gestão PCM) ligada ao cadastro; as linhas que o robô não leu não têm usina e ficam no
Quadro do PCM. O Voltar grava pela fila do Quadro e volta à Minha equipe (`volta_equipe`). Nomes de mentira."""
import json

from test_campo_minha_equipe_30_11 import CICLANO, SEMANA, _html, pagina  # noqa: F401  (fixtures)
from test_campo_responsaveis import _responsavel, banco, tela  # noqa: F401  (fixtures)
from test_pcm_publicar import GitHubFalso, _com_github

from nexus.pcm import geracao as G
from nexus.pcm import insumos as I


def _obs(app):
    # 18877 é da Altair (do Ciclano), 18900 da Coração 1 (de outro responsável); "OS 9" o robô não lê
    I.salvar_observacoes(G.pasta_trabalho(app.config), SEMANA, "18877; não\n18900; não\nOS 9; não\n")


def test_so_as_retiradas_das_usinas_dele(app, pagina, logado):
    _obs(app)
    html = _html(logado, responsavel=CICLANO)
    bloco = html.split('id="retiradas"', 1)[1].split("</details>", 1)[0]
    assert "Retiradas na criação da semana" in bloco and 'data-volta data-os="18877"' in bloco
    assert "18900" not in bloco and "O robô não leu" not in bloco
    assert f'name="volta_equipe" value="{CICLANO}"' in bloco and 'name="de"' not in bloco
    assert "pcm-retiradas.js" in html


def test_sem_retirada_dele_o_bloco_nao_aparece(app, pagina, logado):
    I.salvar_observacoes(G.pasta_trabalho(app.config), SEMANA, "18900; não\n")
    assert 'id="retiradas"' not in _html(logado, responsavel=CICLANO)


def test_o_voltar_volta_a_minha_equipe(app, pagina, logado):
    _obs(app)
    gh = _com_github(app.config, GitHubFalso({"Observacoes_Semana_Atual.txt": b""}))
    itens = json.dumps([{"os": "18877", "dia": "qui", "turno": "manha", "volta": 1}])
    dados = {"semana": SEMANA, "itens": itens, "volta_equipe": CICLANO}
    html = logado.post("/t/pcm/quadro/reprogramar", data=dados).get_data(as_text=True)
    sha = html.split('name="sha_visto" value="', 1)[1].split('"', 1)[0]
    r = logado.post("/t/pcm/quadro/reprogramar", data=dict(dados, confirmo="1", sha_visto=sha))
    assert r.status_code == 303 and "/t/campo/responsaveis/equipe?" in r.headers["Location"]
    assert "18877; qui" in gh.arquivos["Observacoes_Semana_Atual.txt"].decode("utf-8")
