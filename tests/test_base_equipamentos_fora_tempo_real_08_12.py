"""Base > Metas e equipamentos: a usina que a fonte tem e a plataforma deixa fora do tempo real (08/12/2026).

Levi, na Sapopema: "apareceu 'Falta 1 coisa nesta usina - Nenhuma fonte de dados chega a esta usina' [...] Não achei nada
intuitivo, porquê está aparecendo só três opções de fonte?". A chave "Sapopema (39)" estava ligada e a API PV tem a usina
(18750016), mas a foto da migração de 11/10 a excluiu do tempo real da plataforma: o de-para só lista o tempo real, e o
"Ligar uma fonte" só as linhas dele sem usina no Nexus (as 3 que sobravam). A plataforma passou a mandar no
`/api/admin/de-para` a lista `fora_do_tempo_real`, e a tela diz o porquê e leva a Base › Fontes do tempo real."""
import copy

import pytest

from nexus.cadastro import depara_fontes as DF
from nexus.cadastro import telas_equipamentos as T
from nexus.performance import ponte
from test_base_equipamentos import app_eq, banco, cli, cfg  # noqa: F401 — os fixtures
from test_base_equipamentos_depara_fontes import CFG, LISTA, _Resp

FORA = [{"fonte": "pv", "fonte_nome": "Thopen · API PV", "chave": "91", "nome": "Brodowski 2 (91)",
         "situacao": "excluida", "decidida_em": "2026-10-11T12:24:27Z"},
        {"fonte": "pv", "fonte_nome": "Thopen · API PV", "chave": "5", "nome": "Rondonópolis (5)", "situacao": "excluida",
         "decidida_em": "2026-10-11T12:24:27Z"}]


@pytest.fixture(autouse=True)
def _limpo():
    DF.limpar()
    yield
    DF.limpar()


@pytest.fixture
def plataforma(monkeypatch):
    lista = dict(copy.deepcopy(LISTA), fora_do_tempo_real=FORA)

    def enviar(**pedido):
        caminho = pedido["url"].split("://", 1)[1].split("/", 1)[1]
        if caminho == "api/admin/de-para":
            return _Resp(200, lista)
        return _Resp(403, {"error": "somente leitura (Nexus)"}, ok=False)
    monkeypatch.setattr(ponte, "enviar", enviar)


def test_casa_pela_chave_ligada_e_diz_desde_quando():
    chaves = [{"usina_supervisorio": "Sapopema (39)", "usina_exibicao": ""}]
    fora = [{"fonte_nome": "Thopen · API PV", "nome": "Sapopema (39)", "situacao": "excluida",
             "decidida_em": "2026-10-11T12:24:27Z"},
            {"fonte_nome": "Thopen · API PV", "nome": "Umuarama (41)", "situacao": "excluida"}]
    assert T.fora_do_tempo_real(fora, chaves, "Sapopema") == [
        {"fonte": "Thopen · API PV", "nome": "Sapopema (39)", "situacao": "excluida", "desde": "11/10/2026"}]
    # sem chave ligada: pelo nome parecido com a usina; nada parecido, nada
    assert [f["nome"] for f in T.fora_do_tempo_real(fora, [], "Sapopema 39")] == ["Sapopema (39)"]
    assert T.fora_do_tempo_real(fora, [], "Marabá 200") == []
    # a nova (sem decisão) e a plataforma velha, sem a lista
    nova = [{"fonte": "pv", "nome": "Tabuleiros 1", "situacao": "nova"}]
    assert T.fora_do_tempo_real(nova, [], "Tabuleiros 1")[0]["situacao"] == "nova"
    assert T.fora_do_tempo_real(None, chaves, "Sapopema") == []


def test_a_falta_diz_o_porque():
    x = {"id": 1, "resumo": {"chaves": ["Sapopema (39)"], "inversores": 20, "kwp_inversores": 2500.0},
         "fracttal": [{"chave": "UFV Sapopema"}], "pot": "fecha", "kwp": 2500.0}
    painel = {"fontes": [], "fora_tr": [{"fonte": "Thopen · API PV", "nome": "Sapopema (39)", "situacao": "excluida"}]}
    f = next(f for f in T.faltas_da_usina(x, painel, {}) if f["onde"] == "fontes")
    assert f["texto"] == ("Nenhuma fonte de dados chega a esta usina: “Sapopema (39)” está na Thopen · API PV, mas fora "
                          "do tempo real da plataforma")
    painel["fora_tr"] = []
    assert next(f for f in T.faltas_da_usina(x, painel, {}) if f["onde"] == "fontes")["texto"] == \
        "Nenhuma fonte de dados chega a esta usina"


def test_a_tela_diz_por_que_e_leva_as_fontes_do_tempo_real(app_eq, cli, plataforma):
    app_eq.config.update(CFG)
    r = cli.post("/t/base/equipamentos/chave", data={"usina": 1, "acao": "ligar", "chave": "Brodowski 2 (91)"})
    assert r.status_code == 303
    html = cli.get("/t/base/equipamentos?usina=1").get_data(as_text=True)
    fontes = html.split('id="fontes"', 1)[1].split("</section>", 1)[0]
    assert "<b>Thopen · API PV</b> tem “Brodowski 2 (91)”" in fontes and "fora do tempo real (desde 11/10/2026)" in fontes
    assert 'href="/t/base/fontes-tempo-real"' in fontes and "Rondonópolis" not in fontes
    # a lista do Ligar explica por que é curta
    assert "ainda não chega" in fontes and "não aparece aqui" in fontes
    assert "fora do tempo real da plataforma" in html.split('class="eq-faltas', 1)[1].split("</nav>", 1)[0]
