"""O mural Segurança das OS (06/12/2026, reunião "Zeladoria - Nexus" de 25/11): os últimos 14 dias de cada OS em campo
(verde APR e RDO, amarelo incompleto, azul justificado, vermelho nada, cinza fim de semana ou feriado, fora do período),
o detalhe do dia com as fotos pelo link assinado, e as duas exceções da Grid (liberar um CPF por até 7 dias, liberar a
APR de um dia anterior). Banco falso, Radar falso, relógio parado; pessoas, empresas e usinas fictícias."""
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from test_setor_telas import ANA, _como, _sem_copias, setores  # noqa: F401 — o portão por setor

from nexus.sso import gravacao as G
from nexus.sso import osg
from nexus.sso import osg_rotas as O
from nexus.sso import tabelas as T
from nexus.zeladoria import leitura as ZL
from tests.test_sso_api import banco, sso  # noqa: F401 — as fixtures do SSO

BRT = timezone(timedelta(hours=-3))
AGORA = datetime(2026, 12, 8, 9, 0, tzinfo=BRT)          # terça
MESMO = {"Origin": "http://localhost"}
FOTO = "http://localhost/t/sso/storage/v1/object/public/diario-midia/osg/15872/2026-12-01/foto.jpg"
RADAR = {
    "ordens_servico": [
        {"id": 1, "numero": "15872", "usina_texto": "Usina Teste", "servico": "Roçagem", "fornecedor_texto": "Empresa Y",
         "data": "2026-12-01", "status": "aberta", "excluido": False},
        {"id": 2, "numero": "15999", "usina_texto": "Usina Dois", "servico": "Lavagem", "fornecedor_texto": "Empresa Z",
         "data": "2026-12-08", "status": "aberta", "excluido": False},
    ],
    "fornecedores": [],
}


def _inserir(app, aba, linha):
    app.g.aplicar([{"op": "insert", "aba": aba, "linhas": [linha], "filtros": []}],
                  {"email": "teste", "status": "aprovado"}, app.g.estado["versao"])


def _apr_linha(dia, **mais):
    return {"id": str(uuid.uuid4()), "usina": "Usina Teste", "numero_os": "15872", "data_liberacao": dia,
            "empresa_contratada": "Empresa Y", "responsavel": "Responsável Teste", "descricao_tarefa": f"Roçagem {dia}",
            "assinaturas": [{"nome": "Assinante Um", "assinatura_base64": "data:image/png;base64,AAAA"}],
            "os_link": "15872", "aberta_em": f"{dia}T07:30:00-03:00", **mais}


@pytest.fixture
def mural(sso, monkeypatch):
    radar = {k: [dict(x) for x in v] for k, v in RADAR.items()}
    monkeypatch.setattr(ZL, "estado", lambda cfg: {"abas": radar})
    monkeypatch.setattr(O, "_radar", lambda: radar)
    monkeypatch.setattr(O, "_agora", lambda: AGORA)
    monkeypatch.setattr(osg, "COBRA_DESDE", date(2026, 1, 1))      # as cores sem o corte do lançamento
    sso.config["NEXUS_PESSOA_HMAC"] = "chave-de-teste-das-pessoas"   # o portão por setor acha a pessoa (setores)
    with sso.app_context():
        sso.g = G.do_app(sso.config)
    _inserir(sso, "apr_submissoes", _apr_linha("2026-12-01"))
    _inserir(sso, "diario_registros", {
        "id": str(uuid.uuid4()), "usina": "Usina Teste", "data": "2026-12-01", "servico": "rocagem",
        "empresa": "Empresa Y", "responsavel": "Responsável Teste", "os_link": "15872", "avanco": "trecho norte",
        "avanco_pct": 30, "fotos": [{"name": "foto.jpg", "url": FOTO, "path": "osg/15872/2026-12-01/foto.jpg"}],
        "fotos_datas": ["2026-11-29"]})
    _inserir(sso, "apr_submissoes", _apr_linha("2026-12-02"))
    _inserir(sso, T.ABA_OSG, {"id": str(uuid.uuid4()), "os_link": "15872", "data": "2026-12-03",
                              "evento": "justificativa", "motivo": "chuva", "texto": "chuva forte", "por": "x"})
    return sso


def _eventos(app, evento):
    return [e for e in app.g.estado["abas"].get(T.ABA_OSG) or [] if e.get("evento") == evento]


def _linha_da_os(html, numero):
    """O trecho da linha da OS na tabela do mural."""
    i = html.index(f'data-os="{numero}"')
    return html[i:html.index("</tr>", i)]


def test_as_cores_de_cada_dia(mural, logado):
    html = logado.get("/t/zeladoria/seguranca-os").get_data(as_text=True)
    linha = _linha_da_os(html, "15872")
    for d, cor in (("2026-12-01", "verde"), ("2026-12-02", "amarelo"), ("2026-12-03", "azul"),
                   ("2026-12-04", "vermelho"), ("2026-12-06", "cinza"), ("2026-11-28", "fora")):
        assert f'data-dia="{d}" class="zm-dia zm-dia--{cor}' in linha, (d, cor)
    assert "2026-11-24" not in linha and 'data-dia="2026-11-25"' in linha    # 14 dias, o de hoje à direita
    assert "Usina Dois" in html


def test_os_filtros(mural, logado):
    html = logado.get("/t/zeladoria/seguranca-os?fornecedor=Empresa Z").get_data(as_text=True)
    assert 'data-os="15999"' in html and 'data-os="15872"' not in html
    html = logado.get("/t/zeladoria/seguranca-os?vermelho=1").get_data(as_text=True)
    assert 'data-os="15872"' in html and 'data-os="15999"' not in html      # a 15999 começou hoje: nada atrasado


def test_antes_do_link_o_dia_nao_cobra(mural, logado, monkeypatch):
    monkeypatch.setattr(osg, "COBRA_DESDE", date(2026, 12, 7))
    linha = _linha_da_os(logado.get("/t/zeladoria/seguranca-os").get_data(as_text=True), "15872")
    assert 'data-dia="2026-12-04" class="zm-dia zm-dia--fora" title="Antes do link da OS"' in linha
    assert 'data-dia="2026-12-07" class="zm-dia zm-dia--vermelho' in linha
    assert 'data-dia="2026-12-01" class="zm-dia zm-dia--verde' in linha    # o que chegou antes aparece


def test_o_filtro_junta_a_mesma_grafia(mural, logado):
    """O Radar real tem "Empresa X", "EMPRESA X" e "EMPRESAX" (06/12/2026): uma opção só, e ela acha as três."""
    radar = O._radar()
    for i, (forn, usina) in enumerate((("EMPRESA Y", "USINA TESTE"), ("EmpresaY", "Usina  Teste"))):
        radar["ordens_servico"].append({"id": 10 + i, "numero": f"1600{i}", "usina_texto": usina, "servico": "Roçagem",
                                        "fornecedor_texto": forn, "data": "2026-12-01", "status": "aberta",
                                        "excluido": False})
    html = logado.get("/t/zeladoria/seguranca-os?fornecedor=EMPRESA Y").get_data(as_text=True)
    for n in ("15872", "16000", "16001"):
        assert f'data-os="{n}"' in html, n
    assert 'data-os="15999"' not in html
    seletor = html[html.index('name="fornecedor"'):html.index("</select>", html.index('name="fornecedor"'))]
    assert seletor.count("<option") == 3                                    # Todos, Empresa Y e Empresa Z
    seletor = html[html.index('name="usina"'):html.index("</select>", html.index('name="usina"'))]
    assert seletor.count("<option") == 3                                    # Todos, Usina Teste e Usina Dois


def test_quem_mandou_ou_assinou_sem_integracao_aparece_em_vermelho(mural, logado):
    """O desenho (seção 2): quem assina a APR ou faz o EPI sem integração não trava o envio, mas aparece em vermelho no
    mural (a revisão final de 06/12/2026 achou que faltava). O nome casa com a presença aprovada sem acento, caixa nem
    "da/de/do", e o aprovado pode ter partes a mais ("Assinante Um" casa com "ASSINANTE UM DA COSTA")."""
    mural.g.estado["abas"].setdefault("iv_presencas", []).append(
        {"id": "p-assinante", "cpf": "11111111111", "nome_completo": "ASSINANTE UM DA COSTA",
         "status_aprovacao": "aprovado"})
    linha = _linha_da_os(logado.get("/t/zeladoria/seguranca-os").get_data(as_text=True), "15872")
    assert "<b>1</b> sem integração" in linha              # o Responsável Teste mandou as APRs sem integração
    dia = logado.get("/t/zeladoria/seguranca-os/15872/2026-12-01?parcial=1").get_data(as_text=True)
    assert 'Responsável Teste <span class="zm-crit">(sem integração aprovada)</span>' in dia
    assert "Assinante Um" in dia and 'Assinante Um <span class="zm-crit">' not in dia


def test_o_detalhe_do_dia_traz_a_foto_assinada(mural, logado):
    r = logado.get("/t/zeladoria/seguranca-os/15872/2026-12-01")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "Roçagem 2026-12-01" in html and "trecho norte" in html
    assert "/storage/v1/object/public/diario-midia/osg/15872/2026-12-01/foto.jpg?a=" in html
    assert "outro dia" in html                                              # a foto tirada em 29/11
    assert logado.get("/t/zeladoria/seguranca-os/15872/2026-13-01").status_code == 404
    assert logado.get("/t/zeladoria/seguranca-os/99999/2026-12-01").status_code == 404


def test_a_hora_de_recebida_sai_em_brasilia(mural, logado):
    """A prova de 06/12/2026: a gaveta dizia "06/12 às 20:26 (UTC)" para uma APR das 17:26 de Brasília."""
    _inserir(mural, "apr_submissoes", _apr_linha("2026-12-05", criado_em="2026-12-06T01:30:00+00:00"))
    html = logado.get("/t/zeladoria/seguranca-os/15872/2026-12-05").get_data(as_text=True)
    assert "05/12 às 22:30" in html and "UTC" not in html


def test_liberar_cpf_grava_o_hmac_e_o_link_passa_a_aceitar(mural, logado):
    r = logado.post("/t/zeladoria/seguranca-os/liberar-cpf", headers=MESMO,
                    data={"numero": "15872", "cpf": "333.333.333-33", "dias": "3",
                          "motivo": "integração feita, esperando a aprovação"})
    assert r.status_code == 303, r.get_data(as_text=True)
    [e] = _eventos(mural, "excecao_cpf")
    with mural.app_context():
        assert e["cpf_hmac"] == O.cpf_hmac_de("33333333333")
    assert e["ate"] == "2026-12-10" and e["os_link"] == "15872" and e["data"] == "2026-12-08"
    assert not any("33333333333" in str(v) or "333.333" in str(v) for v in e.values())    # o CPF nunca em claro
    with mural.app_context():
        url = f"/t/sso/os/15872/{O.selo_de('15872')}/entrar"
    r = mural.test_client().post(url, headers=MESMO, json={"cpf": "33333333333", "nome": "Pessoa Liberada"})
    assert r.status_code == 200 and r.get_json()["liberado_ate"] == "2026-12-10"


@pytest.mark.parametrize("dados, frase", [
    ({"numero": "15872", "cpf": "123", "dias": "3", "motivo": "x"}, "cpf"),
    ({"numero": "15872", "cpf": "33333333333", "dias": "8", "motivo": "x"}, "7 dias"),
    ({"numero": "15872", "cpf": "33333333333", "dias": "3", "motivo": " "}, "motivo"),
    ({"numero": "16000", "cpf": "33333333333", "dias": "3", "motivo": "x"}, "aberta"),
])
def test_liberar_cpf_recusado(mural, logado, dados, frase):
    r = logado.post("/t/zeladoria/seguranca-os/liberar-cpf", headers=MESMO, data=dados)
    assert r.status_code == 400 and frase in r.get_data(as_text=True).lower()
    assert _eventos(mural, "excecao_cpf") == []


def test_liberar_apr_deixa_o_link_mandar_aquele_dia_uma_vez(mural, logado):
    r = logado.post("/t/zeladoria/seguranca-os/liberar-apr", headers=MESMO,
                    data={"numero": "15872", "data": "2026-12-04", "motivo": "celular sem bateria"})
    assert r.status_code == 303, r.get_data(as_text=True)
    [e] = _eventos(mural, "excecao_apr")
    assert e["data"] == "2026-12-04" and e["texto"] == "celular sem bateria"
    p = next(x for x in mural.g.estado["abas"]["iv_presencas"] if x["cpf"] and "000" in x["cpf"])
    p["status_aprovacao"] = "aprovado"
    cli = mural.test_client()
    with mural.app_context():
        base = f"/t/sso/os/15872/{O.selo_de('15872')}"
    passe = cli.post(base + "/entrar", headers=MESMO, json={"cpf": "000.000.000-00"}).get_json()["passe"]
    cab = {**MESMO, "X-OSG-Passe": passe}
    corpo = {"data": "2026-12-04", "aberta_em": "2026-12-08T08:30:00-03:00", "linha": {
        "id": str(uuid.uuid4()), "descricao_tarefa": "Roçagem", "atividades": [], "instalacoes_desenergizadas": [],
        "epis": [], "riscos": {}, "assinaturas": [{"nome": "Assinante", "assinatura_base64": "data:image/png;base64,AA"}]}}
    assert cli.post(base + "/apr", headers=cab, json=corpo).status_code == 200
    corpo["linha"]["id"] = str(uuid.uuid4())
    assert cli.post(base + "/apr", headers=cab, json=corpo).status_code == 400          # uma vez
    html = logado.get("/t/zeladoria/seguranca-os/15872/2026-12-04").get_data(as_text=True)
    assert "APR liberada pela Grid" in html


@pytest.mark.parametrize("dia, frase", [
    ("2026-12-08", "hoje"), ("2026-11-30", "7 dias"), ("2026-12-01", "já tem apr"), ("2026-12-09", "hoje")])
def test_liberar_apr_recusado(mural, logado, dia, frase):
    r = logado.post("/t/zeladoria/seguranca-os/liberar-apr", headers=MESMO,
                    data={"numero": "15872", "data": dia, "motivo": "celular sem bateria"})
    assert r.status_code == 400 and frase in r.get_data(as_text=True).lower()
    assert _eventos(mural, "excecao_apr") == []


def test_pedido_de_outro_site_e_recusado(mural, logado):
    r = logado.post("/t/zeladoria/seguranca-os/liberar-cpf", headers={"Origin": "https://malicioso.test"},
                    data={"numero": "15872", "cpf": "33333333333", "dias": "3", "motivo": "x"})
    assert r.status_code == 403 and _eventos(mural, "excecao_cpf") == []


def test_quem_nao_tem_a_tela_recebe_403(mural, setores):
    c = _como(mural, ANA)                       # setor Performance, sem a tela
    assert c.get("/t/zeladoria/seguranca-os").status_code == 403
    assert c.post("/t/zeladoria/seguranca-os/liberar-cpf", headers=MESMO,
                  data={"numero": "15872", "cpf": "33333333333", "dias": "3", "motivo": "x"}).status_code == 403
