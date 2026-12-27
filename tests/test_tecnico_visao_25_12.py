"""A visão do técnico (25/12/2026, `nexus/torres/tecnico`). Levi: o técnico entra pelo computador e vê só as usinas dele.

O que estes testes seguram: quem é técnico (sem setor + executa em alguma usina + e-mail exato da ficha), a tela que só
abre marcada em Base › Acessos, o resto do Nexus fechado, e o recorte em TODA rota: a usina, a OS, a ronda, a PT, a APR e a
demanda de outra pessoa respondem 404. E a leitura que falha fecha, nunca abre tudo. Banco falso; nomes de mentira."""
import json
import re
import time
from datetime import timedelta

import pytest
from test_campo_ranking_pontos import _linha as _placar
from test_campo_responsaveis import _tarefa as _os
from test_campo_visao import (CHAVE, CHAVE_CADASTRO, HOJE, USINAS, _aba, _pessoas, _pt, _ronda, banco)  # noqa: F401
from test_hseq_extintores import _atribuicao
from test_hseq_sem_apr import _apr

from nexus.auth import setor_telas as ST
from nexus.cadastro import setor_ids as SID
from nexus.cadastro import setores as S
from nexus.cadastro.cifra import Cofre
from nexus.cadastro.ligacao_campo import codigo_da_pessoa
from nexus.campo import mapa_responsaveis, perf_campo, tecnicos, visao
from nexus.casca import _CODIGO_CASCA
from nexus.comando import demandas as DM
from nexus.comando import ia as IA
from nexus.pcm import atribuicoes as ATR
from nexus.pcm import quadro as Q
from nexus.torres.tecnico import dados as D

ACESSOS = "/t/base/acessos"
EU, COLEGA, OUTRO = "tec1@exemplo.test", "tec2@exemplo.test", "tec4@exemplo.test"
NOMES = {1: "Técnico Um da Silva", 2: "Técnico Dois Souza", 4: "Técnico Quatro Lima"}
TELAS = ["inicio", "caixa", "programacao", "os", "usinas", "rondas", "seguranca", "pontos"]
ALTAIR, BRODOWSKI, CORACAO = "Thopen - Altair 1 - SP", "Thopen - Brodowski 1 - SP", "Thopen - Coração 1 - SC"
DIAS = ("Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira", "Sexta-feira", "Sábado", "Domingo")
CHEFE = {"nome": "Beltrano Supervisor", "email": "beltrano@exemplo.test"}


def _h(email):
    return codigo_da_pessoa(CHAVE, email)


def _prog(os_, usina, codigo, quem, dia=None, status="Não Iniciada", **kw):
    return dict({"os_id": str(os_), "dia": dia or DIAS[HOJE.weekday()], "h_ini": "08:00", "h_fim": "10:00",
                 "tarefa": f"Tarefa {os_}", "tipo": "Corretiva", "cluster": "SP Norte 01", "usina": usina, "codigo": codigo,
                 "cliente": "Thopen", "duracao": 2.0, "status": status, "vezes": 1, "reprog": "Não", "responsavel": "",
                 "resp_os": quem}, **kw)


@pytest.fixture
def campo(app, banco, tmp_path, monkeypatch):          # noqa: F811
    """O técnico 1 na Altair; o colega da mesma equipe na Altair e na Brodowski 1; o técnico de outra equipe na Coração 1. A
    equipe é a do Responsável UFV: a Altair e a Brodowski 1 são do 90; a Coração 1, do 91."""
    _aba(banco, "cadastro_nexus", "usinas", [dict(u, responsavel_om_id={1: 90, 2: 90, 3: 91}.get(u["usina_id"])) for u in USINAS])
    cofre = Cofre(CHAVE_CADASTRO)
    email = {1: EU, 2: COLEGA, 4: OUTRO}
    _aba(banco, "cadastro_nexus", "pessoas", [
        dict(p, sensivel_cifrado=cofre.cifrar(json.dumps({"nome": NOMES[p["pessoa_id"]], "nome_padrao": NOMES[p["pessoa_id"]],
                                                          "email": email[p["pessoa_id"]]}), f"banco/pessoas/{p['pessoa_id']}"))
        if p["pessoa_id"] in NOMES else p for p in _pessoas()])
    _aba(banco, "cadastro_nexus", "de_para", [{"usina_id": u, "sistema": "Fracttal · Classificação 1", "chave_externa": n}
                                              for u, n in ((1, ALTAIR), (2, BRODOWSKI), (3, CORACAO))])
    arq = tmp_path / "atrib.json"
    arq.write_text(json.dumps({ATR.ABA: [_atribuicao(1, 1), _atribuicao(1, 2), _atribuicao(2, 2), _atribuicao(3, 4)]}),
                   encoding="utf-8")
    # as OS abertas: 901 na Altair (atrasada), 903 na Coração 1
    _aba(banco, "nexus_os", "fato_tarefa_os", [_os(1, 901, 1, 31), _os(2, 903, 3, 12)])
    _aba(banco, "nexus_os", "qualidade", [{"fato": "tarefa_os", "gerado_em": f"{HOJE.isoformat()}T09:10:00-03:00"}])
    ano, num, _ = HOJE.isocalendar()
    fonte = tmp_path / "banco_dados.json"
    fonte.write_text(json.dumps({"geradoEm": f"{HOJE}T12:00:00Z", "semana_ativa": f"{ano}-W{num:02d}", "semanas": [
        {"week": f"{ano}-W{num:02d}", "num": num, "label": f"Semana {num}", "pendentes": [], "geradaEm": f"{HOJE}T12:00:00Z",
         "dates": {}, "rows": [
             _prog(901, ALTAIR, "THPN-ALT100-INVR1", NOMES[1]),
             _prog(901, ALTAIR, "THPN-ALT100-INVR2", NOMES[1]),                      # a mesma OS, outro ativo: um cartão
             _prog(911, ALTAIR, "THPN-ALT100", NOMES[2], tarefa="Tarefa do colega"),
             _prog(912, BRODOWSKI, "THPN-BWK100", NOMES[2], tarefa="Tarefa do colega noutra usina"),
             _prog(913, BRODOWSKI, "THPN-BWK100", NOMES[1], tarefa="Minha em usina que não é minha"),
             _prog(903, CORACAO, "THPN-COR100", NOMES[4], tarefa="Tarefa de outra equipe")]}]}), encoding="utf-8")
    ontem = (HOJE - timedelta(days=1)).isoformat()
    _aba(banco, "rondas_app_campo", "OS de ronda", [
        _ronda(ontem, **{"ID da OS no Fracttal": "5001", "Técnico": NOMES[1], "Técnico (HMAC)": _h(EU)}),
        _ronda(ontem, OS="501", **{"ID da OS no Fracttal": "5002", "Início": f"{ontem}T14:00:00.000Z", "Fim": f"{ontem}T14:40:00.000Z",
                                      "Técnico": NOMES[2], "Nota da ronda": 71, "Técnico (HMAC)": _h(COLEGA)}),
        _ronda(ontem, usina=CORACAO, ativo="THPN-COR100", OS="502", **{"ID da OS no Fracttal": "5003", "Início": f"{ontem}T15:00:00.000Z",
                                                                            "Técnico": NOMES[4], "Técnico (HMAC)": _h(OUTRO)})])
    _aba(banco, "pt_app_campo", "PT", [
        _pt("PT-1", 30), _pt("PT-3", 50, "de_acordo", 49),
        dict(_pt("PT-9", 5, "de_acordo", 4), **{"Solicitante (HMAC)": _h(OUTRO), "Tarefa": "PT de outra pessoa"})])
    _aba(banco, "apr_app_campo", "APR", [
        _apr("901", ontem, **{"Técnico (HMAC)": _h(EU), "Tarefa": "Troca de string"}),
        _apr("903", ontem, **{"Técnico (HMAC)": _h(OUTRO), "Tarefa": "APR de outra pessoa", "Usina": CORACAO})])
    mes = f"{HOJE:%Y-%m}"
    _aba(banco, "ranking_app_campo", "Ranking", [_placar(mes, COLEGA, 1480, 1), _placar(mes, EU, 1137, 2)])
    _aba(banco, "ranking_tarefas_app_campo", "Tarefas", [
        {"Mês": mes, "Técnico (HMAC)": _h(e), "OS": o, "Tarefa": "Troca de fusível", "Situação": s, "Nota": 55, "Pontos": 0,
         "Motivo": m, "Registrado em": "2026-10-10T17:00"}
        for e, o, s, m in ((EU, "16001", "devolvida", "Faltou a foto do antes"),
                           (EU, "16001", "anulada", "anulada por 1 abaixo do piso"),
                           (COLEGA, "17001", "devolvida", "Motivo do colega"))])
    monkeypatch.setattr(perf_campo, "estado", lambda cfg, forcar=False: _tempo_real())
    app.config.update(NEXUS_PCM_ATRIBUICOES_ARQUIVO=str(arq), NEXUS_PCM_FONTE=str(fonte), NEXUS_DADOS=str(tmp_path / "dados"),
                      NEXUS_PCM_TRABALHO=str(tmp_path / "trab"), NEXUS_ACESSO_POR_SETOR="1")
    monkeypatch.setattr(Q, "hoje", lambda: HOJE)
    for x in (S._CACHE.clear, ST.limpar, ATR.limpar, tecnicos.limpar, visao.limpar, DM.limpar):
        x()
    S.criar("Performance", app.config, "http://pg.falso", banco)
    yield banco
    for x in (S._CACHE.clear, ST.limpar, ATR.limpar, tecnicos.limpar, visao.limpar, DM.limpar):
        x()


def _tempo_real():
    agora = visao._agora()
    lida = {"ultima_leitura": agora.replace(tzinfo=None).isoformat(), "str_esp": 100, "qtd_inversores": 10, "inv_off": 0}
    return {"agora": agora, "tr": {1: dict(lida, status="critico", strings_ativas=60, strings_faltando=40, causa="40 string(s) abaixo do esperado"),
                                   3: dict(lida, status="ok", strings_ativas=97, strings_faltando=0, causa="Normal")}, "tr_erro": "", "nome": {1: "Altair", 2: "Brodowski 1", 3: "Coração 1"},
            "chamados": {}, "chamados_ok": True, "chamados_lido": "09:00", "todas": {1, 2, 3}, "responsavel": {},
            "atribs": {(1, 1, "executa"): {}, (1, 2, "executa"): {}, (2, 2, "executa"): {}, (3, 4, "executa"): {}}}


def _marcar(logado, telas=TELAS):
    html = logado.get(ACESSOS).get_data(as_text=True)
    cod = re.search(r'name="codigo" value="([^"]+)"', html.split("<main", 1)[1]).group(1)
    r = logado.post(ACESSOS, data={"codigo": cod, "acao": "telas_setor", "setor": str(SID.TECNICOS),
                                   "tela": [f"tecnico/{t}" for t in telas]})
    assert r.status_code == 303
    ST.limpar()


def _como(app, email, nome="Pessoa Teste"):
    c = app.test_client()
    with c.session_transaction() as s:
        s["logado"], s["admin"] = True, False
        s["usuario"] = {"email": email, "nome": nome, "perfil": ""}
        s["via"], s["ms_ate"] = "microsoft", time.time() + 3600         # a do Fracttal cairia no /os, sem o cookie dele
    return c


def _main(html):
    return html.split("<main", 1)[1].split("</main>", 1)[0]


@pytest.fixture
def eu(app, campo, logado):
    _marcar(logado)
    return _como(app, EU)


def _txt(c, url):
    r = c.get(url)
    assert r.status_code == 200, (url, r.status_code)
    html = r.get_data(as_text=True)
    assert "Não carregou agora" not in html, (url, re.search(r"Não carregou agora[^<]*", html).group(0))
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", _main(html)))


# ── quem entra ───────────────────────────────────────────────────────────────────────────────────────────────────────
def test_sem_tela_marcada_nada_muda_para_o_tecnico(app, campo):
    r = _como(app, EU).get("/")
    assert r.status_code == 403 and "tecnico" not in r.headers.get("Location", "")


def test_o_tecnico_entra_no_inicio_dele_e_o_resto_fica_fechado(app, eu):
    r = eu.get("/")
    assert r.status_code == 302 and r.headers["Location"].endswith("/t/tecnico/inicio")
    for url in ("/t/campo/pt", "/t/campo/responsaveis", "/t/pcm/quadro", "/t/comando/caixa-de-entrada", "/t/campo/cliente/os/901",
                "/t/base/acessos", "/os/", "/t/tecnico", "/t/campo/ranking", "/t/os/pocket", "/t/os/pocket/dados/usinas",
                "/t/campo/rondas/pocket", "/t/performance/sala-de-controle/pocket"):
        assert eu.get(url).status_code == 403, url
    menu = eu.get("/t/tecnico/inicio").get_data(as_text=True).split('<nav class="menu"', 1)[1].split("</nav>", 1)[0]
    assert {u for u in re.findall(r'href="(/t/[^"]+)"', menu)} == {f"/t/tecnico/{t}" for t in TELAS}


def test_so_abre_a_tela_marcada(app, campo, logado):
    _marcar(logado, ["os", "pontos"])
    c = _como(app, EU)
    assert c.get("/").headers["Location"].endswith("/t/tecnico/os")
    assert c.get("/t/tecnico/pontos").status_code == 200
    for t in ("inicio", "usinas", "usinas/1", "rondas", "seguranca", "caixa", "programacao"):
        assert c.get(f"/t/tecnico/{t}").status_code == 403, t
    # sem a tela Minhas OS, o número da OS aparece sem link
    _marcar(logado, ["pontos"])
    html = _main(_como(app, EU).get("/t/tecnico/pontos").get_data(as_text=True))
    assert "16001" in html and "/t/tecnico/os/" not in html


def test_a_matriz_de_acessos_separa_as_telas_do_tecnico(campo, logado):
    """Base › Acessos: o setor Técnicos de campo só tem as oito telas dele, e nenhum outro setor as oferece."""
    dele = _main(logado.get(f"{ACESSOS}?setor={SID.TECNICOS}").get_data(as_text=True))
    assert set(re.findall(r'name="tela" value="([^"]+)"', dele)) == {f"tecnico/{t}" for t in TELAS}
    de_setor = _main(logado.get(ACESSOS).get_data(as_text=True))
    telas = set(re.findall(r'name="tela" value="([^"]+)"', de_setor))
    assert telas and not any(t.startswith("tecnico/") for t in telas)


def test_quem_nao_e_tecnico_nao_entra(app, eu, campo):
    from nexus.cadastro.setores import definir
    assert _como(app, "ninguem@exemplo.test").get("/t/tecnico/os").status_code == 403      # e-mail de ninguém
    assert _como(app, EU.replace("@", "@outro.")).get("/t/tecnico/os").status_code == 403  # o e-mail é exato
    # quem tem setor segue com o setor, mesmo executando em alguma usina
    definir([{"id": 701, "email": EU, "ficha": None, "por": ""}], 1, app.config, "http://pg.falso", campo)
    ST.limpar()
    assert _como(app, EU).get("/t/tecnico/os").status_code == 403


def test_o_email_repetido_em_ficha_que_nao_e_de_tecnico_nao_abre(app, campo):
    """A ficha 3 não executa em usina nenhuma: com o e-mail do técnico 1, o login não é de ninguém."""
    with app.app_context():
        assert tecnicos.tecnico_do_login(app, EU)["pessoa_id"] == 1
        fichas = visao._livro("cadastro_nexus", "pessoas")
        dado = Cofre(CHAVE_CADASTRO).cifrar(json.dumps({"nome": "Outra Pessoa", "email": EU}), "banco/pessoas/33")
        _aba(campo, "cadastro_nexus", "pessoas", fichas + [{"pessoa_id": 33, "sensivel_cifrado": dado, "status": "Ativo"}])
        visao.limpar(), tecnicos.limpar()
        assert tecnicos.tecnico_do_login(app, EU) is None
        assert tecnicos.tecnico_do_login(app, COLEGA)["pessoa_id"] == 2


def test_a_primeira_leitura_tem_prazo_e_nao_repete(app, monkeypatch):
    """Banco lento depois de um reinício: quem espera, espera pouco, e a leitura é uma só."""
    import threading
    solta, leituras = threading.Event(), []

    def monta(cfg):
        leituras.append(1)
        solta.wait(10)
        return dict(tecnicos._VAZIO, por_email={EU: 1}, por_id={1: "Técnico"})
    monkeypatch.setitem(app.config, "TESTING", False)
    monkeypatch.setattr(tecnicos, "_montar", monta)
    monkeypatch.setattr(tecnicos, "ESPERA_S", 0.2)
    tecnicos.limpar()
    try:
        ini = time.monotonic()
        for _ in range(3):
            with pytest.raises(tecnicos.SemLeitura):
                tecnicos.tecnico_do_login(app, EU)
        assert time.monotonic() - ini < 2 and leituras == [1]                # o prazo conta do começo da leitura
        solta.set()
        assert tecnicos._ACABOU.wait(5)
        assert tecnicos.tecnico_do_login(app, EU)["pessoa_id"] == 1 and leituras == [1]
        # a que falha solta quem espera e não se repete a cada clique
        monkeypatch.setattr(tecnicos, "_montar", lambda cfg: leituras.append(2) or 1 / 0)
        tecnicos.limpar()
        for _ in range(3):
            with pytest.raises(tecnicos.SemLeitura):
                tecnicos.tecnico_do_login(app, EU)
        assert leituras == [1, 2]
    finally:
        solta.set()
        tecnicos._ACABOU.wait(5)
        tecnicos.limpar()


def test_o_gestor_de_contrato_que_tambem_executa_ve_as_duas(app, eu, monkeypatch):
    from nexus.campo import gestores
    monkeypatch.setattr(gestores, "gestor_do_login", lambda app, email, esperar=False: {"pessoa_id": 1, "nome": "X"})
    menu = _html(eu, "/t/tecnico/inicio").split("<main", 1)[0]
    assert "/t/campo/gestor" in menu and "/t/tecnico/pontos" in menu
    # sem ler os técnicos, ele perde só a visão do técnico: a do gestor segue, e o motivo é a leitura
    monkeypatch.setattr(tecnicos, "tecnico_do_login", lambda *a: (_ for _ in ()).throw(tecnicos.SemLeitura("x")))
    ST.limpar()
    with app.test_request_context("/"):
        from flask import session
        session.update(logado=True, admin=False, usuario={"email": EU})
        a = ST.acesso()
    assert a["telas"] == {"campo/gestor"} and a["erro"] == "SemLeitura"


def test_o_inicio_do_administrador_nao_tem_o_cartao_da_torre_do_tecnico(app, eu):
    from flask import session

    from nexus.casca import _torres_da_pessoa
    with app.test_request_context("/"):
        session.update(logado=True, admin=True)
        torres = {t.id for t in _torres_da_pessoa()}
    assert "tecnico" not in torres and "campo" in torres


def test_o_administrador_fora_do_modo_vai_ao_inicio(eu, logado):
    r = logado.get("/t/tecnico/os")
    assert r.status_code == 302 and r.headers["Location"].endswith("/")


def test_sem_ler_as_usinas_a_visao_fecha(app, eu, monkeypatch):
    def quebra(*a):
        raise tecnicos.SemLeitura("fora")
    monkeypatch.setattr(tecnicos, "usinas", quebra)
    assert "901" not in _txt(eu, "/t/tecnico/os")
    assert eu.get("/t/tecnico/usinas/1").status_code == 404
    assert eu.get("/t/tecnico/os/901").status_code == 404


# ── o que cada tela mostra ───────────────────────────────────────────────────────────────────────────────────────────
def test_as_telas_mostram_o_dele_e_nada_de_outro(eu):
    for t in TELAS:
        texto = _txt(eu, f"/t/tecnico/{t}")
        for alheio in ("Coração", "903", "Quatro", "outra pessoa", "outra equipe", "Motivo do colega", "PT-9", "17001"):
            assert alheio not in texto, (t, alheio)


def test_a_semana_abre_na_equipe_inteira_no_kanban_do_pcm(eu):
    """Levi, 25/12/2026: "o cara entra pelo e-mail dele e já mostra a equipe dele inteira" e "a programação eu quero no mesmo
    estilo que a gente tem na programação semanal". A equipe = as usinas do mesmo Responsável UFV."""
    html = _html(eu, "/t/tecnico/programacao")
    texto = _txt(eu, "/t/tecnico/programacao")
    cartoes = re.findall(r'<(a|div) class="q-cartao([^"]*)"(.*?)</\1>\s*(?=<|$)', html, re.S)
    assert html.count('class="q-cartao ') == 5                                # um por tarefa, como no Quadro do PCM: 901 (2), 911, 912, 913
    assert "Tarefa do colega noutra usina" in texto and "Minha em usina que não é minha" in texto
    assert "OS 903" not in texto and "Tarefa de outra equipe" not in texto     # o Responsável UFV é outro
    assert cartoes and "draggable" not in html and "data-cartao" not in html   # só leitura: sem arrastar nem reprogramar
    assert "/t/tecnico/os/911" in html                                         # a OS da usina dele abre
    assert "/t/tecnico/os/912" not in html and "/t/tecnico/os/913" not in html  # a de usina que não é dele, não
    for dia in ("Segunda", "Terça", "Quarta", "Quinta", "Sexta"):
        assert f"{dia} " in texto                                              # os cinco dias, com ou sem tarefa
    assert html.count("q-col--hoje") == 1


def test_a_semana_so_a_minha(eu):
    texto = _txt(eu, "/t/tecnico/programacao?ver=minha")
    assert texto.count("OS 901") == 2 and "Tarefa do colega" not in texto and "Minha em usina que não é minha" in texto
    assert "ainda não foi publicada" in _txt(eu, "/t/tecnico/programacao?semana=proxima")


def test_a_minha_os_fora_das_usinas_da_equipe_so_e_contada(eu, banco):          # noqa: F811
    _aba(banco, "cadastro_nexus", "usinas", [dict(u, responsavel_om_id={1: 90, 2: 91, 3: 91}.get(u["usina_id"])) for u in USINAS])
    visao.limpar()
    texto = _txt(eu, "/t/tecnico/programacao")
    assert "1 OS sua nesta semana é de usina que ainda não está ligada a você" in texto
    assert "OS 913" not in texto and "OS 912" not in texto


def test_o_inicio_ja_mostra_a_equipe(eu):
    html = _html(eu, "/t/tecnico/inicio")
    bloco = html[html.index('id="vt-eq"'):]
    bloco = bloco[:bloco.index("</section>")]
    assert "Você" in bloco and "Técnico Souza" in bloco and "Lima" not in bloco
    assert "tecnico=" in bloco and "ver=equipe" not in bloco                   # leva à semana daquela pessoa
    assert not re.search(r"\bpontos?\b|\bnota\b|qualidade", bloco)             # nada que avalie o colega


def test_as_os_a_em_meu_nome_e_as_das_usinas(eu):
    t = _txt(eu, "/t/tecnico/os")
    assert "901" in t and "Atrasada" in t and "há 31 dias" in t
    # vistos na prova do navegador: sem a lista central o título é a tarefa da programação, e a hora da foto por extenso
    assert "Tarefa 901" in t and "OS do Fracttal" in t and "'quando'" not in t
    assert "Nenhuma OS nesta situação" in _txt(eu, "/t/tecnico/os?sit=pausada")


def test_a_observacao_da_usina_nao_repete_o_numero_de_chamados(eu, monkeypatch):
    est = {**_tempo_real(), "chamados": {1: [{"os": 1, "ativo": "Inversor 1", "dias": 3}]}}
    monkeypatch.setattr(perf_campo, "estado", lambda cfg, forcar=False: est)
    linha = re.search(r"<tr data-vt-ir.*?</tr>", _html(eu, "/t/tecnico/usinas"), re.S).group(0)
    assert "chamado aberto" not in linha and '<td data-rot="Chamados">1</td>' in linha
    # nem as strings, que têm coluna própria
    assert '<td data-rot="Strings abaixo do esperado">40</td>' in linha and linha.count("abaixo do esperado") == 1


def _com_tr(monkeypatch, **linha):
    est = _tempo_real()
    est["tr"] = {1: {**est["tr"][3], **linha}, 3: est["tr"][3]}
    monkeypatch.setattr(perf_campo, "estado", lambda cfg, forcar=False: est)


@pytest.mark.parametrize("linha, rotulo, cor, diz", [
    ({"status": "critico", "inv_off": 1, "causa": "1 inversor(es) parado(s)"}, "Crítica", "critico", "1 de 10 inversores parados"),
    ({"status": "atencao", "strings_faltando": 3, "causa": "3 string(s) abaixo do esperado"}, "Atenção", "severo", "3 strings abaixo do esperado"),
    ({"status": "sem_producao", "strings_ativas": 0, "inv_off": 10, "causa": "Sem produção · 10/10 inversores parados"}, "Parada", "critico", "Usina parada"),
    ({"status": "ok", "strings_ativas": 0, "inv_off": 10, "causa": "Sem sol na usina"}, "Sem sol", "neutro", "Sem sol agora"),
    ({"status": "ok", "strings_ativas": 0, "inv_off": 10, "causa": "Baixa irradiância"}, "Normal", "ok", "Pouca luz agora")])
def test_a_cor_da_usina_e_a_da_sala_de_controle(eu, monkeypatch, linha, rotulo, cor, diz):
    """27/12/2026: a tela tinha uma conta própria (menos de 85% das strings) e deixava verde a usina com inversor parado."""
    _com_tr(monkeypatch, **linha)
    lista = re.search(r"<tr data-vt-ir.*?</tr>", _html(eu, "/t/tecnico/usinas"), re.S).group(0)
    assert f'gc-status--{cor}">{rotulo}<' in lista
    monkeypatch.setattr(mapa_responsaveis, "coordenadas", lambda: ({"1": (-20.93, -49.06, "SP")}, ""))
    mapa = _html(eu, "/t/tecnico/usinas?ver=mapa")
    assert f'vt-pino--{cor}"' in mapa and f'gc-status--{cor}">{rotulo}<' in mapa
    assert diz in _txt(eu, "/t/tecnico/inicio")
    pagina = _html(eu, "/t/tecnico/usinas/1")
    assert f'gc-status--{cor}">{rotulo}<' in pagina
    if rotulo in ("Sem sol", "Normal"):         # a falta de sol não acusa nada: nem número vermelho nem "10 de 10 parados"
        assert "kb-kpi-v--" not in _main(pagina) and diz in pagina and "inversores parados" not in pagina
    assert "%" not in lista


@pytest.mark.parametrize("estado, aviso", [({"tr_montando": True}, "ainda não está pronto"), ({"tr_erro": "x"}, "não respondeu agora")])
def test_sem_o_tempo_real_a_tela_diz_por_que(eu, monkeypatch, estado, aviso):
    """25/12/2026, em produção: com a plataforma recém-reiniciada, todas as usinas saíam "Sem leitura" sem o motivo, e o
    número de usinas abaixo era 0, como se estivessem todas bem."""
    est = {**_tempo_real(), "tr": {}, "chamados": {1: [{"os": 1, "ativo": "Inversor 1", "dias": 3}]}, **estado}
    monkeypatch.setattr(perf_campo, "estado", lambda cfg, forcar=False: est)
    for url in ("/t/tecnico/usinas", "/t/tecnico/usinas?ver=mapa", "/t/tecnico/usinas/1", "/t/tecnico/inicio"):
        t = _txt(eu, url)
        assert t.count(aviso) == 1 and "não trouxe esta usina" not in t, url          # uma vez só, no alto, e não em cada linha
    for url, rotulo in (("/t/tecnico/usinas", "paradas ou críticas"), ("/t/tecnico/usinas", "em atenção"), ("/t/tecnico/inicio", "usinas abaixo")):
        assert re.search(rotulo + r"\s+–", _txt(eu, url), re.I), rotulo                # nunca 0: nada foi lido
    assert "1 chamado aberto" in _txt(eu, "/t/tecnico/inicio")                        # o que se sabe continua


def test_a_qualidade_da_ronda_so_na_propria(eu):
    t = _txt(eu, "/t/tecnico/rondas")
    assert "90%" in t and "71%" not in t and "Você" in t
    assert "501" not in _txt(eu, "/t/tecnico/rondas?ver=minhas")


def test_os_pontos_sao_so_os_dele(eu):
    t = _txt(eu, "/t/tecnico/pontos")
    assert "1.137" in t and "faltam 343 para o 1º" in t and "1480" not in t and "1.480" not in t
    assert t.count("16001") == 2 and "Faltou a foto do antes" in t


def test_a_apr_e_a_pt_sem_nenhum_caminho_para_autorizar(app, eu):
    r = eu.get("/t/tecnico/seguranca")
    html = _main(r.get_data(as_text=True))
    assert "PT-1" in html and "PT-3" in html and "Sem a PT pedida" in html
    assert D._atividades(["Trabalho com escada: 5 sim, 0 não", "Trabalho com escada: 2 sim", ""]) == "Trabalho com escada"
    assert "<form" not in html and "decidir" not in html and "/t/campo/pt" not in html
    # as rotas da PT, inclusive a de assinar, que são do supervisor, seguem fechadas para ele
    rotas = [(m, x.rule) for x in app.url_map.iter_rules() for m in x.methods & {"GET", "POST"}
             if re.search(r"/pt(/|$)", x.rule) and not x.rule.startswith("/t/tecnico/")]
    assert ("POST", "/t/campo/pt/<numero>/assinar") in rotas or any(m == "POST" for m, _ in rotas), rotas
    for m, rota in rotas:
        r = eu.open(re.sub(r"<[^>]+>", "PT-1", rota), method=m, data={"decisao": "de_acordo"} if m == "POST" else None)
        assert r.status_code in (403, 404), (m, rota, r.status_code)


# ── o que é de outro ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_que_e_de_outro_responde_404(app, eu, monkeypatch):
    from nexus.campo.versao_cliente import chave_da_ronda
    with app.app_context():
        todas = visao.rondas().dados["todas"]
        dele = chave_da_ronda(next(r for r in todas if r["usina_id"] == 1))
        alheia = chave_da_ronda(next(r for r in todas if r["usina_id"] == 3))
    assert eu.get(f"/t/tecnico/rondas/1/{dele}").status_code == 200
    for url in ("/t/tecnico/usinas/3", "/t/tecnico/usinas/2", "/t/tecnico/usinas/999", "/t/tecnico/os/903", "/t/tecnico/os/903?parcial=1",
                f"/t/tecnico/rondas/3/{alheia}", f"/t/tecnico/rondas/1/{alheia}", f"/t/tecnico/rondas/3/{alheia}/fotos",
                f"/t/tecnico/rondas/3/{alheia}/foto/0", "/t/tecnico/seguranca/pt/PT-9.pdf?ativo=THPN-ALT100-INVR1",
                "/t/tecnico/seguranca/pt/PT-1.pdf?ativo=THPN-ALT100-INVR1",          # é dele, mas ainda não tem PDF
                "/t/tecnico/seguranca/apr/20261020T000000-903.pdf", "/t/tecnico/caixa/d00000000001/anexo/0"):
        assert eu.get(url).status_code == 404, url
    r = _como(app, OUTRO).get("/t/tecnico/usinas/3")
    assert r.status_code == 200                                                       # o dono abre: o 404 era do recorte


def test_as_fotos_da_ronda_abrem_pelo_endereco_da_propria_tela(eu, monkeypatch):
    """Visto na prova do navegador: a barra lateral pedia ".../fotos/fotos" e mostrava "Not Found"."""
    from nexus.campo import ronda_fotos as RF
    foto = {"i": 4, "desc": "Sujidade", "resposta": "2", "rotulo": "Sujidade", "tipo": "sujidade", "grupo": "sujidade", "v": "abc"}
    capa = dict(foto, i=0, tipo="capa", grupo="demais")
    monkeypatch.setattr(RF, "grupos", lambda alvo, ler=None: [
        {"chave": "sujidade", "titulo": "Sujidade", "fotos": [dict(foto)]}, {"chave": "vegetacao", "titulo": "Vegetação", "fotos": []},
        {"chave": "demais", "titulo": "Demais", "fotos": [dict(capa)], "tipos": [{"chave": "capa", "titulo": "Capa", "fotos": [dict(capa)]}]}])
    monkeypatch.setattr(RF, "preparar", lambda alvo, em_segundo_plano=None: None)
    monkeypatch.setattr(RF, "miniatura", lambda alvo, i, ler=None: (b"mini", "image/jpeg"))
    monkeypatch.setattr(RF, "tela", lambda alvo, i, ler=None: (b"foto", "image/jpeg"))
    ronda = re.search(r"/t/tecnico/rondas/1/[\w-]+", _html(eu, "/t/tecnico/rondas")).group(0)
    fotos = re.search(r'data-fotos-url="([^"]+)"', eu.get(ronda).get_data(as_text=True)).group(1)
    grade = eu.get(fotos)
    assert grade.status_code == 200
    img = re.search(r'src="([^"]+/foto/4[^"]*)"', grade.get_data(as_text=True)).group(1).replace("&amp;", "&")
    assert eu.get(img).data in (b"mini", b"foto")
    assert "/foto/0" not in grade.get_data(as_text=True)                       # a capa traz a nota de quem fez
    assert eu.get(f"{ronda}/foto/0").status_code == 404


def test_o_card_da_os_so_recebe_as_usinas_do_tecnico(eu, monkeypatch):
    from nexus.campo import fracttal
    from nexus.campo import os_completa as OC
    pedidos = []

    def nega(numero, *a, **k):
        assert k["esconder"] is OC.anexo_pessoal                             # a nota da ronda e a assinatura de colega
        pedidos.append(next(x for x in a if isinstance(x, set)))
        raise OC.OSDeOutro()
    monkeypatch.setattr(fracttal, "configurado", lambda: True)
    for f in ("ler", "pdf", "anexo"):
        monkeypatch.setattr(OC, f, nega)
    for url in ("/t/tecnico/os/901", "/t/tecnico/os/901/pdf", "/t/tecnico/os/901/anexo/0"):
        assert eu.get(url).status_code == 404, url
    assert pedidos == [{1}, {1}, {1}]                                                 # nunca None (que seria todas)


def test_o_card_da_os_sem_a_nota_nem_a_assinatura_de_colega(eu, monkeypatch):
    """Revisão do acesso, 25/12/2026: pela OS da ronda de um colega saíam a capa com a nota dele e a APR assinada."""
    from nexus.campo import fracttal
    from nexus.campo import os_completa as OC
    link = "https://arquivo.falso/{}.jpg".format
    cru = {"tarefas": [{"wo_folio": "501", "id_work_order": 9, "id_work_orders_tasks": 7, "id_status_work_order": 1,
                        "description": "Ronda da usina"}], "subtarefas": [], "uids": {1}, "nomes": ["Altair"], "anexos": [
        {"description": "Ronda 2026-12-20 — Altair · qualidade 71%", "value": link(0)}, {"description": "Portão", "value": link(1)},
        {"description": "APR OS 501 20-12-2026 07h42", "value": link(2)},
        {"description": "Permissão de Trabalho PT-501-2012-0800", "value": link(3)}]}
    monkeypatch.setattr(fracttal, "configurado", lambda: True)
    monkeypatch.setattr(OC, "_guardado", lambda *a, **k: cru)
    monkeypatch.setattr(OC, "_solicitacao", lambda wid: "")
    html = eu.get("/t/tecnico/os/501?parcial=1").get_data(as_text=True)
    assert "Portão" in html and "/os/501/anexo/1" in html                    # o anexo comum guarda o número dele
    assert not re.search(r"qualidade 71|APR OS 501|Permissão de Trabalho|/anexo/[023]", html)
    for i in (0, 2, 3):
        assert eu.get(f"/t/tecnico/os/501/anexo/{i}").status_code == 404, i
    _d, _sub, da_os = OC.modelo_pdf(OC.ler(501, {1}, None, esconder=OC.anexo_pessoal), cru)
    assert [a["url"] for a in da_os] == [link(1)]
    assert len(OC.ler(501, {1}, None)["anexos"]) == 4                        # o do cliente segue inteiro


def test_o_card_da_os_sem_a_nota_no_texto_da_ronda(eu, monkeypatch):
    """Conferência em produção, 25/12/2026: a capa já não saía, mas o App escreve a nota também na resposta da subtarefa."""
    from nexus.campo import fracttal
    from nexus.campo import os_completa as OC
    texto = "Ronda 2026-12-20 · Altair · qualidade {} · duração real 86 min (10:18 às 11:44) — Computador: Ligado".format
    cru = {"tarefas": [{"wo_folio": "501", "id_work_order": 9, "id_work_orders_tasks": 7, "id_status_work_order": 1,
                        "description": "Ronda da usina", "note": texto("72%"), "task_note": texto("None%")}],
           "subtarefas": [{"id_work_order_task": 7, "description": "Registro da ronda", "id_task_form_item_type": 1,
                           "value": texto("71%")}],
           "uids": {1}, "nomes": ["Altair"], "anexos": []}
    monkeypatch.setattr(fracttal, "configurado", lambda: True)
    monkeypatch.setattr(OC, "_guardado", lambda *a, **k: cru)
    monkeypatch.setattr(OC, "_solicitacao", lambda wid: "")
    html = eu.get("/t/tecnico/os/501?parcial=1").get_data(as_text=True)
    assert "qualidade" not in html.lower()
    assert html.count("Altair · duração real 86 min") == 2                   # o resto do texto fica: a resposta e a nota da OS
    d, _sub, _os = OC.modelo_pdf(OC.ler(501, {1}, None, esconder=OC.anexo_pessoal), cru)
    assert "qualidade" not in str(d).lower() and "duração real" in d["tarefas"][0]["nota"]        # a nota da tarefa, no PDF
    assert "qualidade 71%" in str(OC.ler(501, {1}, None))                    # o do cliente segue inteiro


@pytest.mark.parametrize("corpo, tipo, nome, jeito", [
    (b"\xff\xd8\xff\xe0" + b"x" * 40, "image/jpeg", "Portao.jpg", "inline"),
    (b"\x89PNG\r\n\x1a\n" + b"x" * 40, "image/png", "Portao.png", "inline"),
    (b"%PDF-1.7\n" + b"x" * 40, "application/pdf", "Portao.pdf", "inline"),
    (b"<svg onload=alert(1)>" + b"x" * 40, "binary/octet-stream", "Portao", "attachment"),
])
def test_o_anexo_da_os_abre_na_aba_pelo_que_o_arquivo_e(eu, monkeypatch, corpo, tipo, nome, jeito):
    """OS 22051, 25/12/2026: o armazenamento do Fracttal entrega tudo como binary/octet-stream, e o clique baixava um arquivo
    sem extensão em vez de abrir a foto."""
    import requests

    from nexus.campo import os_completa as OC

    class Resp:
        content, headers = corpo, {"Content-Type": "binary/octet-stream"}

        def raise_for_status(self):
            pass
    monkeypatch.setattr(OC, "_guardado", lambda *a, **k: {"anexos": [{"description": "Portao", "value": "https://arquivo.falso/0"}]})
    monkeypatch.setattr(requests, "get", lambda *a, **k: Resp())
    r = eu.get("/t/tecnico/os/501/anexo/0")
    assert (r.status_code, r.mimetype, r.data) == (200, tipo, corpo)
    assert r.headers["Content-Disposition"] == f"{jeito}; filename*=UTF-8''{nome}"


def test_os_dois_quadros_de_anexo_da_os_abrem_as_fotos(eu, monkeypatch):
    """OS 22051, 25/12/2026: "17 anexos das subtarefas e 2 de OS. Eu não consigo abrir nenhum dos dois"."""
    from nexus.campo import fracttal
    from nexus.campo import os_completa as OC
    foto = lambda d, i: {"description": d, "value": f"https://arquivo.falso/{i}.jpg", "id_work_order_task": 7}        # noqa: E731
    cru = {"tarefas": [{"wo_folio": "501", "id_work_order": 9, "id_work_orders_tasks": 7, "id_status_work_order": 1,
                        "description": "Troca do cabo"}],
           "subtarefas": [{"id_work_order_task": 7, "description": "Foto do cabo novo", "id_task_form_item_type": 1}],
           "uids": {1}, "nomes": ["Altair"], "anexos": [foto("Foto do cabo novo", 0), foto("Portão", 1)]}
    monkeypatch.setattr(fracttal, "configurado", lambda: True)
    monkeypatch.setattr(OC, "_guardado", lambda *a, **k: cru)
    monkeypatch.setattr(OC, "_solicitacao", lambda wid: "")

    def quadros(html):
        return re.findall(r'<details class="det-card det-anexo-q ([va])".*?</details>', html, re.S), re.findall(
            r'<details class="det-card det-anexo-q [va]"(.*?)</details>', html, re.S)
    quais, dentro = quadros(eu.get("/t/tecnico/os/501?parcial=1").get_data(as_text=True))
    assert quais == ["v", "a"]
    assert "/os/501/anexo/0" in dentro[0] and "/anexo/1" not in dentro[0]     # o das subtarefas abre a galeria delas
    assert "/os/501/anexo/1" in dentro[1] and "/anexo/0" not in dentro[1]
    cru["anexos"] = cru["anexos"][:1]
    quais, _ = quadros(eu.get("/t/tecnico/os/501?parcial=1").get_data(as_text=True))
    assert quais == ["v"]                                                    # sem anexo, o quadro não promete abrir


def test_a_apr_do_colega_na_mesma_os_nao_sai_no_lugar_da_dele(monkeypatch):
    from datetime import datetime, timezone

    from nexus.campo import nota_fracttal, pt_fracttal
    anexos = [{"description": "APR OS 901 20-12-2026 09h15", "value": "colega"}]
    monkeypatch.setattr(nota_fracttal, "anexos_da_os", lambda os_, ler=None: anexos)
    monkeypatch.setattr(pt_fracttal, "_baixar", lambda url, limite: b"%PDF " + url.encode())
    minha = datetime(2026, 12, 20, 10, 42, 31, tzinfo=timezone.utc)          # 07h42 em Brasília
    with pytest.raises(pt_fracttal.SemArquivo):                             # a dele ainda está na fila do App
        pt_fracttal.apr_pdf(901, minha, exata=True)
    with pytest.raises(pt_fracttal.SemArquivo):
        pt_fracttal.apr_pdf(901, None, exata=True)
    anexos.append({"description": "APR OS 901 20-12-2026 07h42", "value": "minha"})
    assert pt_fracttal.apr_pdf(901, minha, exata=True)[0] == b"%PDF minha"
    assert pt_fracttal.apr_pdf(901, None)[0] == b"%PDF colega"               # as outras telas seguem como eram


def test_o_pdf_da_pt_e_da_apr_dele(eu, monkeypatch):
    from nexus.campo import pt_fracttal
    vistos = []
    monkeypatch.setattr(pt_fracttal, "pdf", lambda os_, numero: vistos.append((os_, numero)) or b"%PDF-1")
    monkeypatch.setattr(pt_fracttal, "apr_pdf", lambda os_, criada, exata: vistos.append((os_, criada.date(), exata)) or (b"%PDF-2", "APR 901"))
    r = eu.get("/t/tecnico/seguranca/pt/PT-3.pdf?ativo=THPN-ALT100-INVR1")
    assert r.status_code == 200 and r.data == b"%PDF-1" and r.headers["Cache-Control"] == "private, no-store"
    assert eu.get("/t/tecnico/seguranca/apr/20261020T000000-901.pdf").data == b"%PDF-2"
    assert vistos == [(700, "PT-3"), (901, HOJE - timedelta(days=1), True)]

    def sem(*a):
        raise pt_fracttal.SemArquivo("a OS não tem o PDF")
    monkeypatch.setattr(pt_fracttal, "pdf", sem)
    r = eu.get("/t/tecnico/seguranca/pt/PT-3.pdf?ativo=THPN-ALT100-INVR1", follow_redirects=True)
    assert "Sem PDF: a OS não tem o PDF" in r.get_data(as_text=True)


# ── o assistente dos pontos ──────────────────────────────────────────────────────────────────────────────────────────
def test_o_assistente_usa_so_o_haiku_com_o_extrato_dele(app, eu, monkeypatch):
    visto = {}

    def responder(cfg, m, dossie, pergunta, historico, **kw):
        visto.update(modelo=m.modelo, dossie=dossie, pergunta=pergunta, **kw)
        return {"ok": True, "texto": "Faltou a foto do antes.", "erro": ""}
    monkeypatch.setattr(IA, "responder", responder)
    monkeypatch.setattr(IA, "registrar", lambda *a, **k: None)
    monkeypatch.setattr(IA, "chave", lambda cfg, prov: "")
    assert "vt-ia" not in _main(eu.get("/t/tecnico/pontos").get_data(as_text=True))       # sem a chave, sem o botão
    assert eu.post("/t/tecnico/pontos/perguntar", json={"pergunta": "Oi"}).status_code == 503
    monkeypatch.setattr(IA, "chave", lambda cfg, prov: "k" if prov == "anthropic" else "")
    monkeypatch.setattr(IA, "pago_liberado", lambda cfg: True)
    assert 'id="vt-ia"' in eu.get("/t/tecnico/pontos").get_data(as_text=True)
    r = eu.post("/t/tecnico/pontos/perguntar", json={"pergunta": "Por que a 16001 não pontuou?"})
    assert r.get_json() == {"ok": True, "texto": "Faltou a foto do antes."}
    d = visto["dossie"]
    assert visto["modelo"].startswith("claude-haiku") and "Faltou a foto do antes" in d and "1137" in d
    for fora in ("Técnico Um", "Dois", "Motivo do colega", "1480", EU, _h(EU), "[fa:"):
        assert fora not in d, fora
    # o teto do mês e o pedido de outro site
    monkeypatch.setattr(IA, "pago_liberado", lambda cfg: False)
    assert eu.post("/t/tecnico/pontos/perguntar", json={"pergunta": "Oi"}).status_code == 429
    r = eu.post("/t/tecnico/pontos/perguntar", json={"pergunta": "Oi"}, headers={"Origin": "https://outro.test"})
    assert r.status_code == 403


def test_o_assistente_tem_teto_por_pessoa_no_dia(eu, monkeypatch):
    """O teto do mês é do Nexus inteiro: uma pessoa em laço não gasta o de todos."""
    from nexus.torres.tecnico import assistente as A
    monkeypatch.setattr(A, "MAX_POR_DIA", 2)
    monkeypatch.setattr(A, "_HOJE", {})
    monkeypatch.setattr(A, "ligado", lambda cfg: True)
    monkeypatch.setattr(IA, "pago_liberado", lambda cfg: True)
    monkeypatch.setattr(IA, "registrar", lambda *a: None)
    pedidos = []
    monkeypatch.setattr(IA, "responder", lambda *a, **k: pedidos.append(1) or {"ok": True, "texto": "Certo."})
    assert [eu.post("/t/tecnico/pontos/perguntar", json={"pergunta": "x"}).status_code for _ in range(3)] == [200, 200, 429]
    assert len(pedidos) == 2


def test_a_duvida_vai_as_sugestoes_em_nome_dele(eu, monkeypatch):
    from nexus.casca import sugestoes as SUG
    visto = []
    monkeypatch.setattr(SUG, "criar", lambda form, arqs, usuario, areas: visto.append((form, usuario)) or {})
    r = eu.post("/t/tecnico/pontos/sugerir", json={"pergunta": "Por que parou?", "resposta": "Não encontrei."})
    assert r.get_json()["ok"] and visto[0][1]["email"] == EU
    assert visto[0][0]["titulo"] == "Pontos: Por que parou?" and "Não encontrei." in visto[0][0]["descricao"]


# ── a Caixa de entrada: do supervisor ao técnico ──────────────────────────────────────────────────────────────────────
CAIXA = "/t/tecnico/caixa"


@pytest.fixture
def chefe(app, eu, campo, monkeypatch):
    """O supervisor, com setor (Performance) e um tema de 2 dias úteis, pronto para mandar uma demanda."""
    from nexus.cadastro import fracttal_pessoal as FP
    S.definir([{"id": 11, "email": CHEFE["email"], "ficha": None, "por": ""}], 1, app.config, "http://pg.falso", campo)
    monkeypatch.setattr(FP, "ler_pessoal", lambda forcar=False, ler=None: {"pessoas": [{"id": 11, "nome": CHEFE["nome"]}],
                                                                           "lido_em": 1, "erro": ""})
    ST.limpar()
    with app.test_request_context():
        tema = DM.salvar_tema(1, "Informação de campo", 2, CHEFE)["tema_id"]
        DM.salvar_tema(1, "Desligamento programado", 2, CHEFE)
    DM.limpar()
    return {"tema": tema}


def _html(c, url):
    r = c.get(url)
    assert r.status_code == 200, (url, r.status_code)
    return r.get_data(as_text=True)


def _demanda(app, chefe, para=EU, arquivos=(), **kw):
    form = {"para_hmac": _h(para), "para_setor_id": str(SID.TECNICOS), "tema_id": chefe["tema"], "titulo": "Foto do trafo",
            "descricao": "Mande a foto da placa.", "usinas": ["1"], "os": "901", "novo_id": DM.novo_id("d"), **kw}
    with app.test_request_context():
        d = DM.abrir(form, list(arquivos), CHEFE)
    DM.limpar()
    return d["demanda_id"]


def _passo(c, did, acao, texto=""):
    html = _html(c, f"{CAIXA}?d={did}")
    v = {k: re.search(rf'name="{k}" value="([^"]+)"', html.split("data-vt-resp", 1)[1]).group(1) for k in ("codigo", "novo_id")}
    r = c.post(f"{CAIXA}/{did}/passo", data={**v, "acao": acao, "texto": texto})
    assert r.status_code == 303
    DM.limpar()
    return _main(_html(c, f"{CAIXA}?d={did}"))


def test_a_nova_demanda_oferece_o_tecnico_com_os_temas_de_quem_manda(app, chefe, logado):
    c = _como(app, CHEFE["email"], CHEFE["nome"])
    url = "/t/comando/caixa-de-entrada/demandas/pessoas"
    j = c.get(url).get_json()
    assert {p["hmac"] for p in j["tecnicos"]} == {_h(e).lower() for e in (EU, COLEGA, OUTRO)}
    assert {(p["setor_id"], p["setor_nome"]) for p in j["tecnicos"]} == {(901, "Técnicos de campo")}
    assert j["temas_do_tecnico"] == [chefe["tema"]]                        # o desligamento programado é pedido ao COS
    # sem a Caixa marcada para os técnicos, ninguém manda a quem não tem onde ler
    _marcar(logado, ["inicio"])
    j = c.get(url).get_json()
    assert j["tecnicos"] == [] and j["temas_do_tecnico"] == []
    with pytest.raises(DM.Recusada, match="Escolha o técnico"):
        _demanda(app, chefe)


def test_quem_nao_e_tecnico_ou_tema_de_outro_setor_e_recusado(app, chefe):
    with pytest.raises(DM.Recusada, match="Escolha o técnico"):
        _demanda(app, chefe, para="ninguem@exemplo.test")
    with app.test_request_context():
        outro = DM.salvar_tema(5, "Verificação de alarme", 1, CHEFE)["tema_id"]
    with pytest.raises(DM.Recusada, match="temas do seu setor"):
        _demanda(app, chefe, tema_id=outro)


def test_sem_ler_os_tecnicos_a_demanda_e_recusada_com_o_motivo(app, chefe, monkeypatch):
    def fora(_app):
        raise tecnicos.SemLeitura("banco fora")
    monkeypatch.setattr(tecnicos, "lista", fora)
    with app.test_request_context("/"), pytest.raises(DM.Recusada, match="ler os técnicos de campo"):
        DM.abrir({"para_setor_id": str(SID.TECNICOS), "para_hmac": _h(EU)}, [], CHEFE)


def test_a_demanda_chega_ao_tecnico_e_so_a_ele(app, chefe, eu):
    did = _demanda(app, chefe)
    html = _html(eu, CAIXA)
    corpo = _main(html)
    for x in ("Foto do trafo", "Mande a foto da placa.", CHEFE["nome"], "Performance", "901", "Responder e finalizar"):
        assert x in corpo, x
    assert '<b class="menu-conta" title="1 esperando você">' in html          # o número no menu dele
    for email in (COLEGA, OUTRO):
        c = _como(app, email)
        html = _html(c, CAIXA)
        assert "Foto do trafo" not in html and "menu-conta" not in html.split("<main", 1)[0]
        assert c.post(f"{CAIXA}/{did}/passo", data={"acao": "respondeu", "texto": "oi"}).status_code == 404
        assert c.get(f"{CAIXA}/{did}/anexo/1").status_code == 404
    # quem mandou a vê em "Que eu pedi", com o nome do setor de quem recebeu
    html = _como(app, CHEFE["email"], CHEFE["nome"]).get("/t/comando/caixa-de-entrada?dem=pedi").get_data(as_text=True)
    assert "Foto do trafo" in html and "Técnicos de campo" in html


def test_o_tecnico_pede_informacao_e_responde(app, chefe, eu):
    did = _demanda(app, chefe)
    assert "Escreva" in _passo(eu, did, "respondeu")                            # sem texto, nada se grava
    assert "Pedido enviado ao supervisor." in _passo(eu, did, "pediu_informacao", "Qual dos dois trafos?")
    html = _html(eu, CAIXA)
    assert "Aguardando o supervisor" in _main(html) and "menu-conta" not in html.split("<main", 1)[0]
    with app.test_request_context():
        DM.registrar(did, "informou", "O da cabine 1.", CHEFE)
    DM.limpar()
    corpo = _passo(eu, did, "respondeu", "Segue a placa: 1.000 kVA.")
    assert "Resposta enviada." in corpo and "O da cabine 1." in corpo and "Segue a placa" in corpo
    assert "data-vt-resp" not in corpo                                        # respondida: a vez é de quem pediu
    assert "Nenhuma demanda aberta para você." in _main(_html(eu, CAIXA))
    assert "Foto do trafo" in _main(_html(eu, f"{CAIXA}?ver=respondidas"))


def test_o_anexo_da_demanda_abre_para_o_tecnico(app, chefe, eu):
    import io
    did = _demanda(app, chefe, arquivos=[("placa.pdf", io.BytesIO(b"%PDF-1.4\n" + b"x" * 200))])
    corpo = _main(_html(eu, CAIXA))
    assert "placa.pdf" in corpo
    r = eu.get(re.search(rf'href="([^"]*{CAIXA}/{did}/anexo/[^"]+)"', corpo).group(1))        # o endereço que a tela dá
    assert r.status_code == 200 and r.data.startswith(b"%PDF")
    assert eu.get(f"{CAIXA}/{did}/anexo/9").status_code == 404


# ── o Modo técnico do administrador ───────────────────────────────────────────────────────────────────────────────────
def _codigo_da_casca(c):
    c.get("/")
    with c.session_transaction() as s:
        return s[_CODIGO_CASCA]


def test_o_modo_tecnico_mostra_o_nexus_do_tecnico_e_so_leitura(app, chefe, logado):
    did = _demanda(app, chefe)
    _marcar(logado, ["inicio", "caixa"])
    itens = logado.get("/t/base/modo-tecnico/lista").get_json()["itens"]
    assert {i["id"] for i in itens} == {1, 2, 4}
    assert logado.post("/t/base/modo-tecnico", data={"escolha": 1}).status_code == 403       # sem o código do formulário
    cod = _codigo_da_casca(logado)
    assert logado.post("/t/base/modo-tecnico", data={"codigo": cod, "escolha": 99}).status_code == 400
    assert logado.post("/t/base/modo-tecnico", data={"codigo": cod, "escolha": 1}).status_code == 303
    assert logado.get("/").headers["Location"].endswith("/t/tecnico/inicio")
    for t in TELAS:                                                          # todas, marcadas ou não: ele as confere antes
        assert logado.get(f"/t/tecnico/{t}").status_code == 200, t
    corpo = _main(_html(logado, f"{CAIXA}?d={did}"))
    assert "Foto do trafo" in corpo and "só para consulta" in corpo and "data-vt-resp" not in corpo
    assert logado.post(f"{CAIXA}/{did}/passo", data={"codigo": cod, "acao": "respondeu", "texto": "x"}).status_code == 403
    assert logado.post("/t/tecnico/pontos/sugerir", json={"pergunta": "x"}).status_code == 403
    assert logado.get("/t/base/acessos").status_code == 403                    # no modo, só o que o técnico vê
    assert logado.post("/t/base/modo-tecnico/sair", data={"codigo": cod}).status_code == 303
    assert logado.get("/t/base/acessos").status_code == 200


def test_o_tecnico_nao_usa_o_modo_tecnico(eu):
    assert eu.get("/t/base/modo-tecnico/lista").status_code == 403
    assert eu.post("/t/base/modo-tecnico", data={"escolha": 4}).status_code == 403
