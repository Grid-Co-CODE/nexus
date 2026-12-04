"""O Criar OS abre com a Observação já escrita pelo endereço (Levi, 03/12/2026: o caso de ETM abre a OS com o problema
escrito, sem a pessoa redigitar). Clone com o Fracttal e o banco falsos: nada vai à rede."""
import re
from urllib.parse import parse_qs, urlparse

from test_oscreator_solic_pcm import USINA, WEB, cli  # noqa: F401 — `cli` é a fixture do clone com os dublês

from nexus.performance.etm import vista

JS = (WEB / "static" / "tradicional.js").read_text(encoding="utf-8")


def _sugestao(h):
    return dict(re.findall(r'data-sug-([a-z-]+)="([^"]*)"', h.split('id="sug"', 1)[1].split(">", 1)[0]))


def _sug(args):
    from os_web import tradicional_web
    return tradicional_web.sugestao([], args)


def test_sugestao_leva_a_observacao():
    assert _sug({"observacao": "  Caso de ETM \n\n Usina   X:  sem   dado\t hoje "})["observacao"] == \
        "Caso de ETM Usina X: sem dado hoje"
    assert len(_sug({"observacao": "a" * 1500})["observacao"]) == 1000
    assert _sug({})["observacao"] == ""


def test_template_poe_no_sug(cli):
    h = cli.get("/os/tradicional?ativo=TST-INV11&observacao=Caso+de+ETM+%C2%B7+Usina%3A+sem+dado").get_data(as_text=True)
    assert 'data-sug-observacao="Caso de ETM · Usina: sem dado"' in h
    # o JS põe no #obs só quando vazio: a pessoa pode já ter escrito
    sug = JS.split("async function sugerir()", 1)[1].split("\n  }\n", 1)[0]
    assert "s.sugObservacao" in sug and "$('obs').value" in sug


def test_criar_os_url_passa_pelo_ir():
    u = urlparse(vista.criar_os_url("TST-INV11", "Caso de ETM · Usina: sem dado"))
    assert u.path.endswith("/os/_nexus/ir")
    destino = urlparse(parse_qs(u.query)["url"][0])
    assert destino.path == "/os/tradicional"
    q = {k: v[0] for k, v in parse_qs(destino.query).items()}
    assert q == {"ativo": "TST-INV11", "observacao": "Caso de ETM · Usina: sem dado"}
    com_pai = vista.criar_os_url("TST-INV11", "x", {"wid": 555, "os": 16784})
    q = {k: v[0] for k, v in parse_qs(urlparse(parse_qs(urlparse(com_pai).query)["url"][0]).query).items()}
    assert q["os_pai"] == "555" and q["os_pai_folio"] == "16784" and q["ativo"] == "TST-INV11"


def test_sem_observacao_nada_muda(cli):
    vazia = {"cliente": "", "usina": "", "ativo": "", "os-pai": "", "os-pai-folio": ""}
    assert _sugestao(cli.get("/os/tradicional").get_data(as_text=True)) == vazia
    # a Nova solicitação usa a mesma `sugestao`: sem `observacao` no endereço, o resto sai idêntico
    assert _sug({"os_pai": "555", "os_pai_folio": "16784"}) == {
        "cliente": "", "usina": "", "ativo": "", "os_pai": "555", "os_pai_folio": "16784", "data": "", "observacao": ""}
    assert "data-sug-observacao" not in cli.get("/os/tradicional").get_data(as_text=True)
