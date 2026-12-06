"""O link da OS para o terceiro (06/12/2026, reunião "Zeladoria - Nexus" de 25/11): o selo, o CPF da integração, a APR
do dia, o EPI, o RDO e o dia justificado, gravados nos livros do SSO. Banco falso, Radar falso, relógio parado; pessoas,
empresas e usinas fictícias."""
import io
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from nexus.sso import arquivos as A
from nexus.sso import gravacao as G
from nexus.sso import osg
from nexus.sso import osg_rotas as O
from nexus.sso import tabelas as T
from tests.test_sso_api import CHAVE, banco, sso  # noqa: F401 — as fixtures do SSO

BRT = timezone(timedelta(hours=-3))
AGORA = datetime(2026, 12, 8, 9, 0, tzinfo=BRT)          # terça
ORIGEM = {"Origin": "http://localhost"}
RADAR = {"ordens_servico": [
    {"id": 1, "numero": "15872", "usina_texto": "Usina Teste", "servico": "Roçagem", "fornecedor_texto": "Empresa Y",
     "data": "2026-12-07", "status": "aberta", "excluido": False},
    {"id": 2, "numero": "15999", "usina_texto": "Usina Dois", "servico": "Lavagem", "fornecedor_texto": "Empresa Z",
     "data": "2026-12-07", "status": "aberta", "excluido": False}]}


@pytest.fixture
def link(sso, monkeypatch):
    radar = {"ordens_servico": [dict(o) for o in RADAR["ordens_servico"]]}
    monkeypatch.setattr(O, "_radar", lambda: radar)
    monkeypatch.setattr(O, "_agora", lambda: AGORA)
    with sso.app_context():
        g = G.do_app(sso.config)
    sso.radar, sso.g = radar, g
    return sso


def _url(app, numero="15872", resto=""):
    with app.app_context():
        return f"/t/sso/os/{numero}/{O.selo_de(numero)}{resto}"


def _aprovar(app, cpf="000.000.000-00"):
    p = next(x for x in app.g.estado["abas"]["iv_presencas"] if osg.so_digitos(x["cpf"]) == osg.so_digitos(cpf))
    p["status_aprovacao"] = "aprovado"


def _entrar(app, cli, numero="15872", **corpo):
    r = cli.post(_url(app, numero, "/entrar"), headers=ORIGEM, json={"cpf": "000.000.000-00", **corpo})
    assert r.status_code == 200, r.get_json()
    return {**ORIGEM, "X-OSG-Passe": r.get_json()["passe"]}


def _apr(**mais):
    return {"data": "2026-12-08", "aberta_em": "2026-12-08T08:30:00-03:00",
            "linha": {"id": str(uuid.uuid4()), "descricao_tarefa": "Roçagem da área norte",
                      "atividades": ["Roçagem e limpeza de vegetação"], "instalacoes_desenergizadas": [],
                      "epis": ["Capacete com jugular"], "riscos": {"Superfície quente": "conforme"},
                      "assinaturas": [{"nome": "Assinante Um", "assinatura_base64": "data:image/png;base64,AAAA"}],
                      "observacoes": None, "desvios_urls": [], "usina": "Outra usina", "responsavel": "Outro nome"},
            **mais}


# ── o link ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_selo_errado_404(link):
    cli = link.test_client()
    assert cli.get("/t/sso/os/15872/aaaaaaaaaa").status_code == 404
    assert cli.post("/t/sso/os/15872/aaaaaaaaaa/entrar", headers=ORIGEM, json={"cpf": "0"}).status_code == 404
    assert cli.get(_url(link, "15872").replace("15872/", "15873/", 1)).status_code == 404


def test_pagina_abre_sem_dado_pessoal(link):
    _aprovar(link)
    html = link.test_client().get(_url(link)).get_data(as_text=True)
    assert "15872" in html and "Fulano" not in html and "000.000.000" not in html


def test_rotas_do_link_sao_publicas_e_estao_na_lista():
    from nexus.auth import ROTAS_PUBLICAS
    from nexus.sso import api
    novas = {"sso.osg_pagina", "sso.osg_entrar", "sso.osg_dia", "sso.osg_apr", "sso.osg_epi", "sso.osg_rdo",
             "sso.osg_justificar"}
    assert novas <= api.PUBLICAS and novas <= ROTAS_PUBLICAS


# ── quem entra ──────────────────────────────────────────────────────────────────────────────────────────────────────
def test_entrar_sem_integracao_bloqueia(link):
    r = link.test_client().post(_url(link, resto="/entrar"), headers=ORIGEM, json={"cpf": "000.000.000-00"})
    assert r.status_code == 403
    j = r.get_json()
    assert j["erro"] and j["integracao"].startswith("https://")


def test_entrar_aprovado_devolve_passe(link):
    _aprovar(link)
    r = link.test_client().post(_url(link, resto="/entrar"), headers=ORIGEM, json={"cpf": " 00000000000 "})
    j = r.get_json()
    assert r.status_code == 200 and j["passe"] and j["nome"] == "Fulano de Tal" and j["liberado_ate"] is None
    assert "00000000000" not in j["passe"]


def test_entrar_liberado_passa(link):
    with link.app_context():
        h = O.cpf_hmac_de("222.222.222-22")
    link.g.aplicar([{"op": "insert", "aba": T.ABA_OSG, "linhas": [
        {"os_link": "15872", "data": "2026-12-08", "evento": "excecao_cpf", "cpf_hmac": h, "ate": "2026-12-10",
         "texto": "integração feita, esperando a aprovação", "por": "x"}], "filtros": []}],
        {"email": "teste", "status": "aprovado"}, link.g.estado["versao"])
    cli = link.test_client()
    r = cli.post(_url(link, resto="/entrar"), headers=ORIGEM, json={"cpf": "222.222.222-22"})
    assert r.status_code == 400 and "nome" in r.get_json()["erro"]                 # liberado sem presença: diga o nome
    r = cli.post(_url(link, resto="/entrar"), headers=ORIGEM, json={"cpf": "222.222.222-22", "nome": "Pessoa Liberada"})
    assert r.status_code == 200 and r.get_json()["liberado_ate"] == "2026-12-10"
    r = cli.post(_url(link, "15999", "/entrar"), headers=ORIGEM, json={"cpf": "222.222.222-22", "nome": "Pessoa"})
    assert r.status_code == 403                                                     # a liberação é desta OS


def test_passe_de_outra_os_recusado(link):
    _aprovar(link)
    cli = link.test_client()
    cab = _entrar(link, cli)
    assert cli.get(_url(link, "15999", "/dia"), headers=cab).status_code == 403
    assert cli.get(_url(link, resto="/dia"), headers={**ORIGEM, "X-OSG-Passe": "mexido"}).status_code == 401


def test_pedido_de_outro_site_recusado(link):
    _aprovar(link)
    r = link.test_client().post(_url(link, resto="/entrar"), headers={"Origin": "https://outro.test"},
                                json={"cpf": "000.000.000-00"})
    assert r.status_code == 403


# ── o que se envia ──────────────────────────────────────────────────────────────────────────────────────────────────
def test_apr_grava_com_os_link_e_dados_do_radar(link):
    _aprovar(link)
    cli = link.test_client()
    cab = _entrar(link, cli)
    corpo = _apr()
    r = cli.post(_url(link, resto="/apr"), headers=cab, json=corpo)
    assert r.status_code == 200 and r.get_json() == {"ok": True}
    l = link.g.linha("apr_submissoes", corpo["linha"]["id"])
    assert (l["os_link"], l["numero_os"], l["usina"], l["empresa_contratada"], l["responsavel"]) == (
        "15872", "15872", "Usina Teste", "Empresa Y", "Fulano de Tal")
    assert str(l["data_liberacao"])[:10] == "2026-12-08" and l["aberta_em"]
    assert cli.post(_url(link, resto="/apr"), headers=cab, json=corpo).status_code == 200   # o reenvio não duplica
    assert sum(1 for x in link.g.estado["abas"]["apr_submissoes"] if x.get("os_link") == "15872") == 1


def test_apr_de_outro_dia_recusada(link):
    _aprovar(link)
    cli = link.test_client()
    cab = _entrar(link, cli)
    r = cli.post(_url(link, resto="/apr"), headers=cab,
                 json=_apr(data="2026-12-05", aberta_em="2026-12-08T08:30:00-03:00"))
    assert r.status_code == 400 and "liberação" in r.get_json()["erro"]


def test_dia_diz_o_que_falta_sem_nomes(link):
    _aprovar(link)
    cli = link.test_client()
    cab = _entrar(link, cli)
    cli.post(_url(link, resto="/apr"), headers=cab, json=_apr())
    r = cli.get(_url(link, resto="/dia"), headers=cab)
    j = r.get_json()
    assert r.status_code == 200
    assert j["os"]["usina"] == "Usina Teste" and j["apr_hoje"] is True and j["rdo_hoje"] is False
    assert j["epi_servico"] == "rocagem" and j["epi_pendente"] is True
    assert j["dias"][-1]["data"] == "2026-12-08" and j["dias"][-1]["estado"] == "amarelo"
    texto = r.get_data(as_text=True)
    assert "Assinante" not in texto and "Fulano" not in texto and "data:image" not in texto


def test_rdo_antes_da_apr_recusado(link):
    _aprovar(link)
    cli = link.test_client()
    cab = _entrar(link, cli)
    r = cli.post(_url(link, resto="/rdo"), headers=cab, json={"data": "2026-12-08", "linha": {"fotos": []}})
    assert r.status_code == 400 and "APR" in r.get_json()["erro"]


def _foto_com_data(app, caminho):
    from PIL import Image
    img = Image.new("RGB", (8, 8))
    exif = Image.Exif()
    exif.get_ifd(0x8769)[36867] = "2026:12:06 10:15:00"
    b = io.BytesIO()
    img.save(b, "JPEG", exif=exif)
    alvo = A.arquivo(app.config, "diario-midia", caminho)
    alvo.parent.mkdir(parents=True, exist_ok=True)
    alvo.write_bytes(b.getvalue())
    return {"name": "foto.jpg", "path": caminho,
            "url": f"http://localhost/t/sso/storage/v1/object/public/diario-midia/{caminho}"}


def test_rdo_grava_avanco_e_a_data_da_foto(link):
    _aprovar(link)
    cli = link.test_client()
    cab = _entrar(link, cli)
    cli.post(_url(link, resto="/apr"), headers=cab, json=_apr())
    foto = _foto_com_data(link, "osg/15872/foto-1.jpg")
    rid = str(uuid.uuid4())
    r = cli.post(_url(link, resto="/rdo"), headers=cab, json={"data": "2026-12-08", "linha": {
        "id": rid, "avanco": "trecho norte", "avanco_pct": 40, "pendencias": "cerca", "fotos": [foto], "videos": []}})
    assert r.status_code == 200, r.get_json()
    l = link.g.linha("diario_registros", rid)
    assert (l["os_link"], l["usina"], l["servico"], l["avanco_pct"], l["responsavel"]) == (
        "15872", "Usina Teste", "rocagem", 40, "Fulano de Tal")
    assert l["fotos_datas"] == ["2026-12-06"]                       # a foto é de outro dia: grava e o mural marca
    r = cli.post(_url(link, resto="/rdo"), headers=cab, json={"data": "2026-12-08", "linha": {"fotos": [foto]}})
    assert r.status_code == 400                                     # um RDO por dia
    r = cli.post(_url(link, resto="/rdo"), headers=cab,
                 json={"data": "2026-12-08", "linha": {"id": rid, "avanco_pct": 140, "fotos": [foto]}})
    assert r.status_code in (200, 400)


def test_rdo_sem_foto_recusado(link):
    _aprovar(link)
    cli = link.test_client()
    cab = _entrar(link, cli)
    cli.post(_url(link, resto="/apr"), headers=cab, json=_apr())
    r = cli.post(_url(link, resto="/rdo"), headers=cab, json={"data": "2026-12-08", "linha": {"fotos": []}})
    assert r.status_code == 400 and "foto" in r.get_json()["erro"]


def test_epi_grava_pelo_servico_da_os(link):
    _aprovar(link)
    cli = link.test_client()
    cab = _entrar(link, cli)
    eid = str(uuid.uuid4())
    r = cli.post(_url(link, resto="/epi"), headers=cab, json={
        "data": "2026-12-08", "aberta_em": "2026-12-08T08:40:00-03:00",
        "linhas": [{"id": eid, "colaborador": "Colaborador Um", "assinatura": "data:image/png;base64,AAAA",
                    "itens": [{"item": "Capacete", "status": "ok", "obs": None, "foto_url": None},
                              {"item": "Bota", "status": "nao_possui", "obs": "rasgou", "foto_url": None}]}]})
    assert r.status_code == 200, r.get_json()
    l = link.g.linha("epi_submissoes", eid)
    assert (l["servico"], l["empresa"], l["os_link"], l["pendencias"]) == ("rocagem", "Empresa Y", "15872", 1)


def test_justificar_grava_evento(link):
    _aprovar(link)
    cli = link.test_client()
    cab = _entrar(link, cli)
    r = cli.post(_url(link, resto="/justificar"), headers=cab,
                 json={"data": "2026-12-07", "motivo": "chuva", "texto": "Chuva desde cedo"})
    assert r.status_code == 200, r.get_json()
    ev = [e for e in link.g.estado["abas"][T.ABA_OSG] if e.get("evento") == "justificativa"]
    assert len(ev) == 1 and ev[0]["motivo"] == "chuva" and ev[0]["os_link"] == "15872"
    assert "000" not in str(ev[0]["por"]) and ev[0]["por"]
    assert cli.post(_url(link, resto="/justificar"), headers=cab,
                    json={"data": "2026-12-07", "motivo": "sol"}).status_code == 400
    dias = cli.get(_url(link, resto="/dia"), headers=cab).get_json()["dias"]
    assert next(d for d in dias if d["data"] == "2026-12-07")["estado"] == "azul"


def test_os_concluida_recusa_envio(link):
    """Revisão: a OS concluída no Radar com o link aberto no celular: 409, e a página guarda o rascunho."""
    _aprovar(link)
    cli = link.test_client()
    cab = _entrar(link, cli)
    link.radar["ordens_servico"][0]["status"] = "concluida"
    r = cli.post(_url(link, resto="/apr"), headers=cab, json=_apr())
    assert r.status_code == 409 and "fechou" in r.get_json()["erro"]


def test_sso_carregando_responde_503_com_mensagem(link, monkeypatch):
    """Revisão: logo depois do deploy o SSO ainda está lendo os livros; o link diz isso e a página guarda o rascunho."""
    def lendo(config, **_kw):
        raise G.ForaDoAr("o Nexus está lendo os dados do SSO agora (cerca de 1 minuto): tente de novo em instantes")
    monkeypatch.setattr(G, "do_app", lendo)
    r = link.test_client().post(_url(link, resto="/entrar"), headers=ORIGEM, json={"cpf": "000.000.000-00"})
    assert r.status_code == 503 and "lendo" in r.get_json()["erro"]


def test_radar_fora_responde_503(link, monkeypatch):
    from nexus.zeladoria import leitura as ZL

    def fora():
        raise ZL.CopiaAusente("banco fora")
    monkeypatch.setattr(O, "_radar", fora)
    _aprovar(link)
    r = link.test_client().post(_url(link, resto="/entrar"), headers=ORIGEM, json={"cpf": "000.000.000-00"})
    assert r.status_code == 503 and r.get_json()["erro"]
