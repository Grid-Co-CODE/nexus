"""O mural Segurança das OS (06/12/2026, reunião "Zeladoria - Nexus" de 25/11): os últimos 14 dias de cada OS em campo
(verde APR e RDO, amarelo incompleto, azul justificado, vermelho nada, cinza fim de semana ou feriado, fora do período),
o detalhe do dia com as fotos pelo link assinado, e as duas exceções da Grid (liberar um CPF por até 7 dias, liberar a
APR de um dia anterior). Banco falso, Radar falso, relógio parado; pessoas, empresas e usinas fictícias."""
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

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
    os_cel = linha[:linha.index("</td>")]
    assert 'class="zm-tag zm-tag--crit"' in os_cel and "1 sem integração" in os_cel   # o Responsável Teste, sem integração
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


def test_as_acoes_da_linha_ficam_nos_tres_pontos(mural, logado):
    """Levi, 06/12/2026: "pôr prazo, liberar o CPF, pode muito bem ser uma coisa que aparece em uns 3 pontos quando a
    pessoa passa o mouse em cima da linha", e a tabela fica com o espaço. A coluna Ações sai; os três pontos (o modelo
    dos Extintores da Segurança) abrem o menu com o Levar à nota, o prazo e o Liberar CPF, que abre um diálogo só."""
    html = logado.get("/t/zeladoria/seguranca-os").get_data(as_text=True)
    assert "<th>Ações</th>" not in html and "zm-acoes" not in html
    linha = _linha_da_os(html, "15872")
    assert 'class="zm-tres"' in linha and 'aria-haspopup="menu"' in linha
    menu = linha[linha.index('role="menu"'):]
    assert 'data-levar="15872"' in menu and "Levar à nota (2)" in menu          # 01/12 verde e 03/12 justificado
    assert "/t/zeladoria/os-campo#os-15872" in menu and "Pôr o prazo" in menu
    assert 'data-liberar="15872"' in menu and "Liberar CPF" in menu
    assert html.count('<dialog class="zm-dialogo" id="zm-liberar"') == 1      # o formulário é um só, fora da tabela
    dialogo = html[html.index('id="zm-liberar"'):]
    assert 'name="numero"' in dialogo and 'name="cpf"' in dialogo and 'name="motivo"' in dialogo


def test_os_filtros_no_painel_do_historico(mural, logado):
    """Levi, 06/12/2026: os filtros "no estilo do OS Creator Web, parte de históricos": o painel suspenso da Zeladoria
    (zf-*, o modelo A do Histórico), com a busca na barra. Os campos seguem no formulário GET (sem JavaScript, o Filtrar
    continua valendo); o painel acha os `flt-*` dentro do `data-zf-app`."""
    html = logado.get("/t/zeladoria/seguranca-os?vermelho=1").get_data(as_text=True)
    assert "/static/zeladoria/filtros.css" in html and "/static/zeladoria/filtros.js" in html
    form = html[html.index('class="zm-filtros"'):html.index("</form>", html.index('class="zm-filtros"'))]
    assert "data-zf-app" in form
    for campo, nome in (("flt-fornecedor", "fornecedor"), ("flt-usina", "usina"), ("flt-servico", "servico")):
        assert f'id="{campo}" name="{nome}"' in form, campo
    assert 'id="flt-vermelho" name="vermelho"' in form and 'data-zf-padrao="0"' in form and "checked" in form
    assert 'id="flt-busca"' in form and 'type="search"' in form
    assert 'id="zm-limpar"' in form
    linha = _linha_da_os(html, "15872")
    assert 'data-busca="15872 usina teste rocagem empresa y"' in linha     # a busca casa sem acento nem caixa


def test_o_painel_de_filtros_serve_a_tela_do_nexus():
    """A peça do painel nasceu para o clone do Radar (o #app); a tela do Nexus marca o formulário com `data-zf-app`, e a
    marca que já vem ligada pelo endereço (?vermelho=1) diz o padrão dela em `data-zf-padrao` (senão o painel acharia
    que ligada é o padrão, e nem a etiqueta nem o Limpar a tirariam)."""
    js = (Path(__file__).resolve().parent.parent / "nexus" / "static" / "zeladoria" / "filtros.js").read_text(encoding="utf-8")
    assert "[data-zf-app]" in js and "data-zf-padrao" in js


def test_sem_espaco_a_linha_vira_cartao():
    """"Deixa responsivo" (Levi, 06/12/2026). A revisão de design mediu: a 1024 e a 1280 px, com o menu lateral, a tabela
    rolava de lado e escondia o resumo e os três pontos. Pelo espaço que a tabela tem (não pela janela: o menu lateral
    recolhe), abaixo de 900 px a linha da OS vira um cartão (o nome, os 14 dias numa grade de 7 com a data em cada um, o
    resumo), dois por linha no tablet e um no celular."""
    css = (Path(__file__).resolve().parent.parent / "nexus" / "static" / "zeladoria" / "osg.css").read_text(encoding="utf-8")
    assert "container:zm-mural/inline-size" in css.replace(" ", "")
    bloco = css[css.index("@container zm-mural (max-width:899px)"):]
    assert ".zm-t tr" in bloco and "grid-template-columns:repeat(7" in bloco and ".zm-cel-data" in bloco
    assert "repeat(auto-fill,minmax(" in bloco.replace(" ", "")              # dois cartões por linha quando cabem
    assert "@media (max-width:639px)" not in css[css.index(".zm-t{"):]       # o cartão não depende mais da janela


def test_o_resumo_em_colunas_centradas(mural, logado):
    """Levi, 06/12/2026: "colunas centralizadas bonitinho, não ter tanto texto espalhado na tela". O resumo era um bloco
    de 3 a 4 linhas de texto por OS ("0/13 completos", "0 just. · 8 sem nada", "sem prazo", "2 sem integração"); vira
    três colunas curtas e centradas (Completos, Sem nada, Prazo), com a frase no passar do mouse, e a marca de quem não
    tem integração (ou do CPF liberado) vai ao lado do número da OS."""
    html = logado.get("/t/zeladoria/seguranca-os").get_data(as_text=True)
    assert ">Números<" not in html
    cab = html[html.index("<thead>"):html.index("</thead>")]
    for rot in ("Completos", "Sem nada", "Prazo"):
        assert f'data-rot="{rot}"' not in cab and f">{rot}</th>" in cab, rot
    linha = _linha_da_os(html, "15872")
    res = [linha[i:linha.index("</td>", i)] for i in range(len(linha)) if linha.startswith('<td class="zm-res', i)]
    assert len(res) == 3
    assert 'data-rot="Completos"' in res[0] and "<b>1</b>" in res[0] and "/8" in res[0] and "1 justificado" in res[0]
    assert 'data-rot="Sem nada"' in res[1] and "zm-res--crit" in res[1] and "<b>2</b>" in res[1]   # 04 e 07/12
    assert 'data-rot="Prazo"' in res[2] and "pelos três pontos" in res[2]
    assert "completos</span>" not in linha and "just.</span>" not in linha


def test_hoje_ainda_aberto_nao_e_falta(mural, logado):
    """A revisão de design (06/12/2026): o dia de hoje sem nada aparecia "Falta" em vermelho, igual a um dia perdido,
    mas a conta já não o cobra ("sem nada" fora o de hoje): o terceiro ainda tem o dia. Hoje sem nada é "Hoje", neutro."""
    linha = _linha_da_os(logado.get("/t/zeladoria/seguranca-os").get_data(as_text=True), "15872")
    i = linha.index('data-dia="2026-12-08"')
    hoje = linha[i:linha.index("</a>", i)]
    assert "zm-dia--aberto" in hoje and "zm-dia--vermelho" not in hoje and hoje.endswith(">Hoje")
    assert "ainda está aberto" in hoje


def test_os_numeros_do_alto_numa_faixa_curta(mural, logado):
    """Levi, 06/12/2026: "Esses KPIs precisam ocupar tanto espaço assim, eles são ridiculamente grandes". As duas telas da
    zeladoria trocam as três caixas largas (gc-numeros) por uma faixa curta: o número e o nome numa pastilha, o
    detalhe no passar do mouse. O número com dia sem nada vem em vermelho (a gravidade pela cor e pela palavra)."""
    for url in ("/t/zeladoria/seguranca-os", "/t/zeladoria/os-campo"):
        html = logado.get(url).get_data(as_text=True)
        assert 'class="gc-numeros"' not in html, url
        faixa = html[html.index('class="zo-numeros"'):]
        faixa = faixa[:faixa.index("</div>\n</div>")]                        # a faixa inteira, as três pastilhas
        assert faixa.count('<div class="zo-num') == 3 and 'class="d"' not in faixa, url
        assert faixa.count("title=") == 3, url
        assert html.count("<div") == html.count("</div>"), url                 # a troca não deixou div sobrando
    html = logado.get("/t/zeladoria/seguranca-os").get_data(as_text=True)
    faixa = html[html.index('class="zo-numeros"'):]
    assert 'class="zo-num zo-num--crit"' in faixa[:faixa.index("Com dia sem nada")]


def test_o_aviso_do_sso_nao_repete_o_tente_de_novo(mural, logado, monkeypatch):
    """O print do Levi (06/12/2026): "O mural não abre agora: o Nexus está lendo os dados do SSO agora (cerca de 1
    minuto): tente de novo em instantes. Recarregue em instantes." A espera do SSO já traz o "tente de novo"."""
    from nexus.torres.zeladoria import os_campo
    espera = "o Nexus está lendo os dados do SSO agora (cerca de 1 minuto): tente de novo em instantes"

    def fora(cfg):
        raise G.ForaDoAr(espera)
    monkeypatch.setattr(G, "do_app", fora)
    html = logado.get("/t/zeladoria/seguranca-os").get_data(as_text=True)
    assert html.count("em instantes") == 1 and "Recarregue em instantes" not in html
    dia = logado.get("/t/zeladoria/seguranca-os/15872/2026-12-01?parcial=1").get_data(as_text=True)
    assert dia.count("em instantes") == 1
    assert os_campo.tente_de_novo(f"O prazo não foi gravado: {espera}").count("em instantes") == 1
    assert os_campo.tente_de_novo("Não foi gravado: o banco caiu") == "Não foi gravado: o banco caiu. Tente de novo em instantes."


def _cabecalho_dos_dias(html):
    """As datas (title) das colunas de dia, na ordem da tabela."""
    cab = html[html.index("<thead>"):html.index("</thead>")]
    out, i = [], cab.find('<th class="zm-cab')
    while i != -1:
        t = cab.index('title="', i) + 7
        out.append(cab[t:cab.index('"', t)])
        i = cab.find('<th class="zm-cab', i + 1)
    return out


@pytest.mark.parametrize("args, n, primeiro, ultimo, titulo", [
    ("", 14, "25/11", "08/12", "Últimos 14 dias"),
    ("?periodo=7", 7, "02/12", "08/12", "Últimos 7 dias"),
    ("?periodo=30", 30, "09/11", "08/12", "Últimos 30 dias"),
    ("?periodo=mes", 8, "01/12", "08/12", "Este mês"),
    ("?periodo=mes-passado", 30, "01/11", "30/11", "Mês passado"),
    ("?periodo=datas&de=2026-11-20&ate=2026-12-05", 16, "20/11", "05/12", "De 20/11 a 05/12"),
])
def test_o_periodo_e_escolhivel(mural, logado, args, n, primeiro, ultimo, titulo):
    """Levi, 07/12/2026: "essa parte aí de últimos 14 dias, beleza, mas tem que ser filtrável esses dias... Lá na parte de
    filtro, essa opção de escolher o período". O período vira um filtro do painel: 7, 14 (o padrão), 30 dias, este mês,
    o mês passado ou as datas escolhidas; as colunas e o título acompanham."""
    html = logado.get("/t/zeladoria/seguranca-os" + args).get_data(as_text=True)
    dias = _cabecalho_dos_dias(html)
    assert len(dias) == n and primeiro in dias[0] and ultimo in dias[-1], dias
    assert f'<h2 class="ui-kicker">{titulo}' in html
    assert "Os últimos 14 dias" not in html
    assert ("(hoje)" in dias[-1]) == (ultimo == "08/12")


@pytest.mark.parametrize("args, primeiro, ultimo", [
    ("?periodo=datas&de=2026-12-05&ate=2027-01-10", "05/12", "08/12"),     # o futuro não tem o que mostrar: até hoje
    ("?periodo=datas&de=2026-12-05&ate=2026-12-01", "01/12", "05/12"),     # de e até trocados
    ("?periodo=datas&de=2026-01-01&ate=2026-12-08", "08/09", "08/12"),     # no máximo 92 dias, contados do até
    ("?periodo=datas&de=lixo&ate=", "25/11", "08/12"),                     # data que não é data: o padrão
    ("?periodo=qualquer", "25/11", "08/12"),
])
def test_o_periodo_escolhido_fica_no_razoavel(mural, logado, args, primeiro, ultimo):
    dias = _cabecalho_dos_dias(logado.get("/t/zeladoria/seguranca-os" + args).get_data(as_text=True))
    assert primeiro in dias[0] and ultimo in dias[-1], (dias[0], dias[-1])
    assert len(dias) <= 92


def test_o_periodo_no_painel_de_filtros(mural, logado):
    """O Período é uma lista do painel com o padrão declarado (data-zf-padrao="14"), senão o painel tomaria o período do
    endereço por padrão e nem a etiqueta nem o Limpar o tirariam. As datas (De e Até) só vêm preenchidas nas datas
    escolhidas; com um período pronto, ficam vazias."""
    def form(url):
        h = logado.get(url).get_data(as_text=True)
        return h[h.index('class="zm-filtros"'):h.index("</form>", h.index('class="zm-filtros"'))]
    f = form("/t/zeladoria/seguranca-os?periodo=7")
    i = f.index('id="flt-periodo"')
    sel = f[f.rindex("<select", 0, i):f.index("</select>", i)]
    assert 'name="periodo"' in sel and 'data-zf-padrao="14"' in sel
    assert '<option value="7" selected>' in sel
    for v in ("7", "14", "30", "mes", "mes-passado", "datas"):
        assert f'<option value="{v}"' in sel, v
    for campo, nome in (("flt-de", "de"), ("flt-ate", "ate")):
        j = f.index(f'id="{campo}"')
        entrada = f[f.rindex("<input", 0, j):f.index(">", j)]
        assert f'name="{nome}"' in entrada and 'type="date"' in entrada and 'data-zf-padrao=""' in entrada
        assert 'value=""' in entrada
    f = form("/t/zeladoria/seguranca-os?periodo=datas&de=2026-11-20&ate=2026-12-05")
    assert 'value="2026-11-20"' in f and 'value="2026-12-05"' in f and '<option value="datas" selected>' in f


def test_dia_sem_nada_conta_so_o_periodo(mural, logado):
    """"Com dia sem nada" e o "Só com dia sem nada" olham o período escolhido: de 01 a 03/12 a OS 15872 teve APR e RDO,
    só a APR e um dia justificado, nenhum dia vazio (os vazios dela são 04 e 07/12)."""
    def pastilha(h):
        i = h.index("Com dia sem nada</span>")
        return h[h.rindex('<b class="gc-num">', 0, i):i]
    base = "/t/zeladoria/seguranca-os?periodo=datas&de=2026-12-01&ate=2026-12-03"
    assert ">0</b>" in pastilha(logado.get(base).get_data(as_text=True))
    assert 'data-os="15872"' not in logado.get(base + "&vermelho=1").get_data(as_text=True)
    assert ">1</b>" in pastilha(logado.get("/t/zeladoria/seguranca-os").get_data(as_text=True))


def test_periodo_longo_estreita_os_dias():
    """Com mais de 14 dias a tabela marca zm-t--longo: o cabeçalho mostra só o dia (o mês fica no passar do mouse), os
    dias estreitam, e a linha vira cartão mais cedo, porque 31 dias não cabem onde 14 cabiam."""
    css = (Path(__file__).resolve().parent.parent / "nexus" / "static" / "zeladoria" / "osg.css").read_text(encoding="utf-8")
    assert ".zm-t--longo" in css
    assert "@container zm-mural (max-width:1329px)" in css


def test_o_painel_mostra_a_data_como_se_le():
    """A etiqueta do filtro De mostraria "2026-11-20"; a data vai como 20/11/2026."""
    js = (Path(__file__).resolve().parent.parent / "nexus" / "static" / "zeladoria" / "filtros.js").read_text(encoding="utf-8")
    assert 'tipoInput === "date"' in js
