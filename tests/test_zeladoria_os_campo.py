"""A tela OS em campo da Zeladoria (06/12/2026, reunião "Zeladoria - Nexus" de 25/11): as OS abertas do Radar com o link
de cada uma para o terceiro, o WhatsApp do fornecedor e o prazo previsto (o evento `prazo` no livro da OS pelo link).
Banco falso, Radar falso, relógio parado; empresas, usinas e telefones fictícios."""
from datetime import datetime, timedelta, timezone

import pytest

from nexus.auth import setor_telas as ST
from nexus.cadastro import setor_ids as SID
from nexus.sso import gravacao as G
from nexus.sso import osg_rotas as O
from nexus.sso import tabelas as T
from nexus.torres import zeladoria as Z
from nexus.zeladoria import leitura as ZL
from tests.test_sso_api import banco, sso  # noqa: F401 — as fixtures do SSO

BRT = timezone(timedelta(hours=-3))
AGORA = datetime(2026, 12, 8, 9, 0, tzinfo=BRT)
MESMO = {"Origin": "http://localhost"}
RADAR = {
    "ordens_servico": [
        {"id": 1, "numero": "15872", "usina_texto": "Usina Teste", "servico": "Roçagem", "fornecedor_texto": "Empresa Y",
         "data": "2026-12-07", "status": "aberta", "excluido": False},
        {"id": 2, "numero": "16000", "usina_texto": "Usina Fechada", "servico": "Lavagem", "fornecedor_texto": "Empresa Y",
         "data": "2026-11-20", "status": "concluida", "excluido": False},
        {"id": 3, "numero": "16001", "usina_texto": "Usina Cancelada", "servico": "Poda", "fornecedor_texto": "Empresa Z",
         "data": "2026-11-20", "status": "cancelada", "excluido": False},
        {"id": 4, "numero": "16002", "usina_texto": "Usina Excluida", "servico": "Poda", "fornecedor_texto": "Empresa Z",
         "data": "2026-11-20", "status": "aberta", "excluido": True},
        {"id": 5, "numero": None, "usina_texto": "Usina Sem Numero", "servico": "Poda", "fornecedor_texto": "Empresa Z",
         "data": "2026-11-20", "status": "aberta", "excluido": False},
        {"id": 6, "numero": "OS 16003", "usina_texto": "Usina Sem Telefone", "servico": "Lavagem",
         "fornecedor_texto": "Empresa Sem Cadastro", "data": "2026-12-01", "status": "aberta", "excluido": False,
         "fracttal": {"data_marcada": "2026-12-02"}},
    ],
    "fornecedores": [{"id": "f1", "empresa": "Empresa  y", "contato": "Contato Um", "telefone": "(11) 90000-0000"}],
}


@pytest.fixture
def tela(sso, monkeypatch):
    radar = {k: [dict(x) for x in v] for k, v in RADAR.items()}
    monkeypatch.setattr(ZL, "estado", lambda cfg: {"abas": radar})
    monkeypatch.setattr(O, "_agora", lambda: AGORA)
    with sso.app_context():
        sso.g = G.do_app(sso.config)
    return sso


def _prazos(app):
    return [e for e in app.g.estado["abas"].get(T.ABA_OSG) or [] if e.get("evento") == "prazo"]


def test_a_os_aberta_aparece_com_o_link_e_o_whatsapp(tela, logado):
    html = logado.get("/t/zeladoria/os-campo").get_data(as_text=True)
    with tela.test_request_context():
        link = O.link_de("15872")
    assert link.startswith("http://localhost/t/sso/os/15872/") and link in html
    assert "https://wa.me/5511900000000?text=" in html            # o telefone casado pelo nome, sem acento e sem caixa
    assert "Usina Teste" in html and "Usina Sem Telefone" in html and "16003" in html
    for fora in ("Usina Fechada", "Usina Cancelada", "Usina Excluida", "Usina Sem Numero"):
        assert fora not in html, fora
    assert "sem telefone" in html.lower()                          # o fornecedor sem cadastro não ganha WhatsApp
    assert 'value="2026-12-02"' in html                             # o início vem da data marcada no Fracttal


def test_o_prazo_grava_o_evento_e_a_remarcacao_pede_motivo(tela, logado):
    r = logado.post("/t/zeladoria/os-campo/prazo", headers=MESMO,
                    data={"numero": "15872", "inicio": "2026-12-07", "fim": "2026-12-18", "motivo": ""})
    assert r.status_code == 303, r.get_data(as_text=True)
    [p] = _prazos(tela)
    assert p["os_link"] == "15872" and p["data"] == "2026-12-07" and p["prazo_fim"] == "2026-12-18"
    assert p["por"] == "administrador" and p["criado_em"]
    assert "18/12" in logado.get("/t/zeladoria/os-campo").get_data(as_text=True)
    r = logado.post("/t/zeladoria/os-campo/prazo", headers=MESMO,
                    data={"numero": "15872", "inicio": "2026-12-07", "fim": "2026-12-22", "motivo": ""})
    assert r.status_code == 400 and "motivo" in r.get_data(as_text=True)
    r = logado.post("/t/zeladoria/os-campo/prazo", headers=MESMO,
                    data={"numero": "15872", "inicio": "2026-12-07", "fim": "2026-12-22", "motivo": "Chuva na semana"})
    assert r.status_code == 303 and len(_prazos(tela)) == 2
    html = logado.get("/t/zeladoria/os-campo").get_data(as_text=True)
    assert "22/12" in html and "1 remarcação" in html


@pytest.mark.parametrize("dados, frase", [
    ({"numero": "15872", "inicio": "2026-12-10", "fim": "2026-12-09"}, "fim"),
    ({"numero": "15872", "inicio": "2026-12-10", "fim": "2028-01-09"}, "ano"),
    ({"numero": "15872", "inicio": "", "fim": "2026-12-09"}, "data"),
    ({"numero": "16000", "inicio": "2026-12-01", "fim": "2026-12-09"}, "aberta"),
    ({"numero": "99999", "inicio": "2026-12-01", "fim": "2026-12-09"}, "aberta"),
])
def test_o_prazo_recusado_diz_por_que(tela, logado, dados, frase):
    r = logado.post("/t/zeladoria/os-campo/prazo", headers=MESMO, data=dados)
    assert r.status_code == 400 and frase in r.get_data(as_text=True).lower()
    assert _prazos(tela) == []


def test_pedido_de_outro_site_e_recusado(tela, logado):
    r = logado.post("/t/zeladoria/os-campo/prazo", headers={"Origin": "https://malicioso.test"},
                    data={"numero": "15872", "inicio": "2026-12-07", "fim": "2026-12-18"})
    assert r.status_code == 403 and _prazos(tela) == []


def test_sem_login_vai_ao_login(tela):
    r = tela.test_client().get("/t/zeladoria/os-campo")
    assert r.status_code == 302 and "/entrar" in r.headers["Location"]


def test_a_tela_e_do_setor_zeladoria_e_o_prazo_vai_com_ela(tela):
    assert Z.TORRE.tela("os-campo").do_setor == SID.ZELADORIA
    with tela.test_request_context():
        assert ST._tela_do_caminho("/t/zeladoria/os-campo/prazo") == ("zeladoria", "zeladoria/os-campo")


def test_sso_carregando_mostra_as_os_e_segura_o_prazo(tela, logado, monkeypatch):
    def fora(cfg):
        raise G.ForaDoAr("carregando o SSO do banco")
    monkeypatch.setattr(G, "do_app", fora)
    html = logado.get("/t/zeladoria/os-campo").get_data(as_text=True)
    assert "Usina Teste" in html and "carregando o SSO do banco" in html
    r = logado.post("/t/zeladoria/os-campo/prazo", headers=MESMO,
                    data={"numero": "15872", "inicio": "2026-12-07", "fim": "2026-12-18"})
    assert r.status_code == 503 and "carregando" in r.get_data(as_text=True)


def test_radar_fora_diz_o_motivo(tela, logado, monkeypatch):
    def fora(cfg):
        raise ZL.BancoFora("o banco não respondeu")
    monkeypatch.setattr(ZL, "estado", fora)
    r = logado.get("/t/zeladoria/os-campo")
    assert r.status_code == 200 and "o banco não respondeu" in r.get_data(as_text=True)


def _linhas(html):
    """Os números das OS nas linhas da tabela (o botão verde que abre o cartão)."""
    import re
    return re.findall(r'class="zo-os" type="button" data-card="zo-card-([^"]+)"', html)


def test_e_uma_aba_de_fornecedores_com_os_filtros_no_lugar_dos_numeros(tela, logado):
    """09/12/2026 (Levi): a tabela mora em Zeladoria → Fornecedores, com as abas, e os números do alto viraram filtros."""
    t = Z.TORRE.tela("os-campo")
    assert t.dentro_de == "fornecedores" and t.nome == "Serviços do App"
    html = logado.get("/t/zeladoria/os-campo").get_data(as_text=True)
    assert 'aria-current="page"' in html and "Contas do App" in html and "Cadastro" in html
    assert "zo-numeros" not in html and 'data-zf-app' in html
    assert "Prazo para terminar" in html
    assert sorted(_linhas(html)) == ["15872", "16003"]
    assert '<td>Roçagem</td>' in html and '<td><b>Usina Teste</b></td>' in html     # a usina e a atividade separadas


@pytest.mark.parametrize("filtro, ficam", [
    ("usina=Usina Teste", ["15872"]),
    ("atividade=Lavagem", ["16003"]),
    ("telefone=com", ["15872"]),
    ("telefone=sem", ["16003"]),
    ("conta=sem", ["15872", "16003"]),          # nenhuma das duas empresas tem conta ativa
    ("conta=com", []),
])
def test_os_filtros_do_painel(tela, logado, filtro, ficam):
    html = logado.get("/t/zeladoria/os-campo?" + filtro).get_data(as_text=True)
    assert sorted(_linhas(html)) == ficam
    if not ficam:
        assert "Nenhum serviço com esses filtros." in html


def test_o_numero_abre_o_cartao_com_o_link_e_o_prazo(tela, logado):
    html = logado.get("/t/zeladoria/os-campo?card=15872").get_data(as_text=True)
    assert 'data-abrir="zo-card-15872"' in html
    cartao = html[html.index('<template id="zo-card-15872">'):]
    cartao = cartao[:cartao.index("</template>")]
    assert "Link para o terceiro" in cartao and "Gravar o prazo" in cartao and "Ver no mural de Segurança" in cartao
