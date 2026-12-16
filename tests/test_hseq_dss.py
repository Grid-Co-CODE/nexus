"""DSS (Segurança · HSEQ, 14/12/2026): o relatório de presença do Teams, o casamento com o cadastro, o livro
`nexus_hseq_dss`, as contas do mês, da equipe e da pessoa, a curva, a tela e o relatório. O .csv é montado na memória
(UTF-16, tabulação, as três seções do Teams), com nomes e e-mails fictícios; o cadastro é o banco falso do Campo
(test_campo_visao.py)."""
import io
import json
import re
from datetime import date, datetime

import pytest
from test_campo_visao import CHAVE_CADASTRO, _aba, banco  # noqa: F401  (banco é fixture)

from nexus.cadastro.cifra import Cofre
from nexus.campo import visao
from nexus.hseq import dss as DSSM

AGORA = datetime(2026, 12, 14, 10, 0)


def _ficha(pid, nome, email=None, equipe=10, vinculo="Colaborador de campo", status="Ativo", admissao=None):
    s = {"nome": nome, "nome_padrao": nome}
    if email:
        s["email"] = email
    if admissao:
        s["data_admissao"] = admissao
    return {"pessoa_id": pid, "vinculo": vinculo, "cargo": "Técnico O&M", "equipe_id": equipe, "status": status,
            "excluido": "não", "sensivel_cifrado": Cofre(CHAVE_CADASTRO).cifrar(json.dumps(s), f"banco/pessoas/{pid}")}


FICHAS = [
    _ficha(1, "Bruna Ficticia Lima", "bruna.lima@exemplo.test", admissao="01/01/2025"),
    _ficha(2, "Caio Teste Prado"),
    _ficha(3, "Davi Modelo Souza Neto", "davi.neto@exemplo.test", equipe=20),
    _ficha(4, "Elisa Amostra Reis", equipe=20, admissao="10/12/2026"),       # admitida no meio de dezembro
    _ficha(5, "Fabio Desligado Cruz", "fabio@exemplo.test", status="Desligado"),
    _ficha(92, "Gustavo Lider Alves", "gustavo@exemplo.test", equipe=None, vinculo="Supervisor de Campo"),
    _ficha(7, "Helena Sem Equipe Duarte", equipe=None),
]


@pytest.fixture
def dss(banco, app, tmp_path, monkeypatch):
    _aba(banco, "cadastro_nexus", "pessoas", FICHAS)
    app.config["NEXUS_HSEQ_DSS_ARQUIVO"] = str(tmp_path / "dss.json")
    monkeypatch.setattr(visao, "_agora", lambda: AGORA)
    visao.limpar()
    DSSM.limpar()
    yield banco
    DSSM.limpar()


def _csv(inicio="12/14/26, 7:34:18 AM", fim="12/14/26, 8:23:40 AM", titulo="Dialogo Semanal de Segurança",
         gente=()) -> bytes:
    """O relatório de presença do Teams como ele baixa: UTF-16, tabulação, três seções."""
    linhas = ["1. Resumo", f"Título da reunião\t{titulo}", f"Participantes Atendidos\t{len(gente)}",
              f"Hora de início\t{inicio}", f"Hora de término\t{fim}", "Duração da reunião\t49m 22s",
              "Tempo médio de participação\t21m 31s", "", "2. Participantes",
              "Nome\tPrimeira Entrada\tÚltima Saída\tDuração da Reunião\tEmail\tID do participante (UPN)\tFunção"]
    for nome, dur, email, funcao in gente:
        linhas.append(f"{nome}\t{inicio}\t{fim}\t{dur}\t{email}\t{email}\t{funcao}")
    linhas += ["", "3. Atividades em Reunião", "Nome\tHorário de Entrada\tHorário de Saída\tDuração\tEmail\tFunção",
               f"Alguém Que Saiu\t{inicio}\t{fim}\t1m\t\tParticipante"]
    return "\n".join(linhas).encode("utf-16")


GENTE = [
    ("Bruna F. Lima", "28m 52s", "Bruna.Lima@exemplo.test", "Apresentador"),       # casa pelo e-mail (com maiúscula)
    ("Caio Teste Prado (Não verificado)", "36m", "", "Participante"),                # pelo nome, sem o "(Não verificado)"
    ("Davi Souza Neto", "1h 2m 3s", "outro@fora.test", "Participante"),            # e-mail de fora; nome de 3 nomes
    ("Apelido Estranho", "12m", "", "Participante"),                                 # só pela associação
    ("read.ai meeting notes", "49m", "", "Participante"),                            # robô
    ("Gustavo Lider Alves", "40m", "gustavo@exemplo.test", "Organizador"),
]


# ── o relatório ───────────────────────────────────────────────────────────────────────────────────────────────────
def test_le_o_relatorio_do_teams_com_as_datas_americanas_e_a_duracao_em_texto():
    rel = DSSM.ler_relatorio(_csv(gente=GENTE))
    assert rel["titulo"] == "Dialogo Semanal de Segurança"
    assert rel["inicio"] == datetime(2026, 12, 14, 7, 34, 18) and rel["fim"] == datetime(2026, 12, 14, 8, 23, 40)
    assert rel["duracao_min"] == 49.4
    ps = {p["nome_limpo"]: p for p in rel["participantes"]}
    assert len(rel["participantes"]) == 6                                  # a seção 3 não entra
    assert ps["Bruna F. Lima"]["minutos"] == 28.9 and ps["Caio Teste Prado"]["minutos"] == 36
    assert ps["Davi Souza Neto"]["minutos"] == 62.0
    assert ps["Caio Teste Prado"]["verificado"] is False and ps["Bruna F. Lima"]["verificado"] is True
    assert ps["read.ai meeting notes"]["robo"] is True and not ps["Gustavo Lider Alves"]["robo"]
    assert ps["Bruna F. Lima"]["email"] == "bruna.lima@exemplo.test"


def test_conversores():
    assert DSSM.data_teams("12/14/26, 7:34:18 AM") == datetime(2026, 12, 14, 7, 34, 18)
    assert DSSM.data_teams("1/5/27, 12:05:00 PM") == datetime(2027, 1, 5, 12, 5)
    assert DSSM.data_teams("14/12/2026") is None                            # o brasileiro não é o do Teams
    assert DSSM.minutos_teams("28m 52s") == 28.9 and DSSM.minutos_teams("36m") == 36
    assert DSSM.minutos_teams("45s") == 0.8 and DSSM.minutos_teams("") is None
    assert DSSM.nome_limpo("  Fulano   de Tal (Não verificado) ") == "Fulano de Tal"
    assert DSSM.e_robo("Meeting Bot", "") and not DSSM.e_robo("Meeting Bot", "bot@x.test")


def test_arquivo_que_nao_e_do_teams_e_recusado():
    with pytest.raises(DSSM.Recusada, match="2. Participantes"):
        DSSM.ler_relatorio("Nome;Email\nFulano;x@y".encode("utf-8"))


# ── o casamento ───────────────────────────────────────────────────────────────────────────────────────────────────
def test_casa_pelo_email_pelo_nome_e_pela_associacao_sem_chutar(dss, app):
    with app.app_context():
        lista = DSSM.pessoas().dados["pessoas"]
        rel = DSSM.ler_relatorio(_csv(gente=GENTE))
        chave = app.config["NEXUS_PESSOA_HMAC"]
        cas = DSSM.casar(rel, lista, {}, chave)
        como = {x["nome_limpo"]: (x["pessoa_id"], x["como"]) for x in cas["casados"]}
        assert como["Bruna F. Lima"] == (1, "e-mail")
        assert como["Caio Teste Prado"] == (2, "nome completo")
        assert como["Davi Souza Neto"] == (3, "primeiro e último nome")
        assert como["Gustavo Lider Alves"] == (92, "e-mail")
        assert [x["nome_limpo"] for x in cas["nao_casaram"]] == ["Apelido Estranho"]
        assert [x["nome_limpo"] for x in cas["robos"]] == ["read.ai meeting notes"]
        assert DSSM.apresentador_sugerido(cas) == {"pessoa_id": 1, "nome": "Bruna F. Lima"}
        # a associação: o nome só como HMAC
        h = DSSM.apelido_hmac(chave, "Apelido Estranho (Não verificado)")
        assert h == DSSM.apelido_hmac(chave, "apelido  estranho") and "Apelido" not in h
        cas2 = DSSM.casar(rel, lista, {h: 4}, chave)
        assert {x["nome_limpo"]: x["como"] for x in cas2["casados"]}["Apelido Estranho"] == "associação"
        assert not cas2["nao_casaram"]


def test_nome_curto_e_homonimo_nao_casam():
    lista = [{"pessoa_id": 1, "nome": "Ana Clara Souza", "nome_padrao": "", "com_nome": True, "codigo_email": None},
             {"pessoa_id": 2, "nome": "Ana Beatriz Souza", "nome_padrao": "", "com_nome": True, "codigo_email": None}]
    rel = {"participantes": [dict(nome=n, nome_limpo=n, email="", upn="", funcao="", minutos=1, robo=False,
                                  verificado=True) for n in ("Ana Souza", "Ana Maria Souza")]}
    cas = DSSM.casar(rel, lista, {}, "chave")
    assert not cas["casados"] and len(cas["nao_casaram"]) == 2


# ── o livro ───────────────────────────────────────────────────────────────────────────────────────────────────────
def _usuario():
    return {"email": "tst@exemplo.test", "nome": "TST de teste"}


def test_gravar_duas_vezes_nao_duplica_e_a_associacao_entra_na_segunda(dss, app, tmp_path):
    with app.app_context():
        cfg = app.config
        lista = DSSM.pessoas().dados["pessoas"]
        rel = DSSM.ler_relatorio(_csv(gente=GENTE))
        cas = DSSM.casar(rel, lista, {}, cfg["NEXUS_PESSOA_HMAC"])
        with pytest.raises(DSSM.Recusada, match="tema"):
            DSSM.gravar(cfg, rel, cas, tema="", usuario=_usuario(), pode=True)
        with pytest.raises(DSSM.Recusada, match="Segurança"):
            DSSM.gravar(cfg, rel, cas, tema="x", usuario=_usuario(), pode=False)
        with pytest.raises(DSSM.Recusada, match="login"):
            DSSM.gravar(cfg, rel, cas, tema="x", usuario={}, pode=True)
        r = DSSM.gravar(cfg, rel, cas, tema="Trabalho em altura", apresentador_pessoa_id=1, area="SSO",
                        usuario=_usuario(), pode=True)
        assert r == {"novo_dss": True, "presencas": 4}
        # o mesmo relatório de novo: nada
        assert DSSM.gravar(cfg, rel, cas, tema="", usuario=_usuario(), pode=True) == {"novo_dss": False, "presencas": 0}
        # associar o que não casou e carregar de novo: só a presença nova
        assert DSSM.associar(cfg, [("Apelido Estranho", 4)], usuario=_usuario(), pode=True) == 1
        assert DSSM.associar(cfg, [("Apelido Estranho", 4)], usuario=_usuario(), pode=True) == 0
        est = DSSM.ler(cfg, forcar=True)
        cas2 = DSSM.casar(rel, lista, DSSM.apelidos(est), cfg["NEXUS_PESSOA_HMAC"])
        assert DSSM.gravar(cfg, rel, cas2, tema="", usuario=_usuario(), pode=True) == {"novo_dss": False,
                                                                                       "presencas": 1}
        cru = json.loads((tmp_path / "dss.json").read_text(encoding="utf-8"))
        assert len(cru[DSSM.ABA_DSS]) == 1 and len(cru[DSSM.ABA_PRES]) == 5 and len(cru[DSSM.ABA_APEL]) == 1
        d = DSSM.lista_dss(cfg, DSSM.ler(cfg, forcar=True), {p["pessoa_id"]: p["nome"] for p in lista})[0]
        assert (d["tema"], d["apresentador"], d["area"], d["dia"]) == ("Trabalho em altura", "Bruna Ficticia Lima",
                                                                       "SSO", date(2026, 12, 14))
        assert d["presentes"][3] == 62.0 and d["funcoes"][92] == "Organizador"
        assert DSSM.assinatura(cru[DSSM.ABA_DSS][0], cfg["NEXUS_PESSOA_HMAC"]) == cru[DSSM.ABA_DSS][0]["assinatura"]


def test_nada_de_nome_nem_email_em_claro_no_livro(dss, app, tmp_path):
    with app.app_context():
        cfg = app.config
        lista = DSSM.pessoas().dados["pessoas"]
        rel = DSSM.ler_relatorio(_csv(gente=GENTE))
        cas = DSSM.casar(rel, lista, {}, cfg["NEXUS_PESSOA_HMAC"])
        DSSM.gravar(cfg, rel, cas, tema="Choque elétrico", apresentador_nome="Pessoa De Fora Palestrante", area="RH",
                    usuario=_usuario(), pode=True)
        DSSM.associar(cfg, [("Apelido Estranho", 4)], usuario=_usuario(), pode=True)
    bruto = (tmp_path / "dss.json").read_text(encoding="utf-8").lower()
    for proibido in ("bruna", "caio", "davi", "gustavo", "estranho", "palestrante", "@exemplo", "@fora", "tst de teste",
                     "choque", "dialogo"):
        assert proibido not in bruto, proibido


# ── as contas ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _p(pid, grupo="Equipe A", admissao=None, lideranca=False, sup="Sup A", desligado=False):
    return {"pessoa_id": pid, "nome": f"Pessoa {pid}", "grupo": grupo, "equipe": "" if lideranca else grupo,
            "regiao": "", "supervisor": "" if lideranca else sup, "lideranca": lideranca, "admissao": admissao,
            "desligado": desligado}


def _d(dia, presentes):
    ini = datetime(dia.year, dia.month, dia.day, 7, 30)
    return {"id": f"d{dia}", "inicio": ini, "dia": dia, "semana": DSSM.segunda(dia), "mes": DSSM.mes_de(dia),
            "duracao_min": 30, "tema": "t", "titulo": "", "apresentador": "", "apresentador_pessoa_id": None,
            "area": "", "presentes": {p: 30 for p in presentes}, "funcoes": {}}


def test_a_conta_do_mes_com_4_dss():
    """4 DSS em 4 semanas × 5 pessoas = 20 presenças possíveis; 13 presenças = 65%."""
    base = [_p(1), _p(2), _p(3), _p(4, "Equipe B", sup="Sup B"), _p(5, "Liderança", lideranca=True)]
    dss = [_d(date(2026, 11, 2), {1, 2, 3, 5}), _d(date(2026, 11, 9), {1, 2, 3}), _d(date(2026, 11, 16), {1, 2, 5}),
           _d(date(2026, 11, 23), {1, 2, 3})]
    c = DSSM.mes(base, dss, "2026-11", date(2026, 12, 14))
    assert (c["presencas"], c["possiveis"], c["pct"]) == (13, 20, 65)
    assert len(c["sessoes"]) == 4 and c["semanas"] == 6                     # 01/11/2026 é domingo: 6 semanas
    assert [g["pessoa_id"] for g in c["faltaram"]] == [4]
    assert [e["grupo"] for e in c["equipes"]] == ["Equipe B", "Equipe A"]   # a pior primeiro
    a, b = {e["grupo"]: e for e in c["equipes"]}["Equipe A"], c["equipes"][0]
    assert (a["participaram"], a["pessoas"], a["pct"]) == (3, 3, 92)        # 11 de 12
    assert b["sem_dss"] and [e["grupo"] for e in c["equipes_sem_dss"]] == ["Equipe B"]
    assert c["lideranca"]["grupo"] == "Liderança" and c["lideranca"]["pct"] == 50
    assert c["pessoas"][0]["pessoa_id"] == 4 and c["pessoas"][0]["casas"] == ["nao"] * 4


def test_dois_dss_na_semana_valem_um_e_a_admissao_fica_fora_da_conta():
    base = [_p(1), _p(2, admissao=date(2026, 11, 20))]
    dss = [_d(date(2026, 11, 3), {1}), _d(date(2026, 11, 5), set()),       # a mesma semana: 1 participou
           _d(date(2026, 11, 24), {2})]
    c = DSSM.mes(base, dss, "2026-11", date(2026, 12, 14))
    assert len(c["sessoes"]) == 2 and len(c["dss"]) == 3
    p = {g["pessoa_id"]: g for g in c["pessoas"]}
    assert p[1]["casas"] == ["sim", "nao"] and p[2]["casas"] == ["antes", "sim"]
    assert (c["presencas"], c["possiveis"], c["pct"]) == (2, 3, 67)


def test_mes_sem_dss_e_lacuna_e_a_curva_tem_12_meses():
    base = [_p(1)]
    dss = [_d(date(2026, 10, 5), {1}), _d(date(2026, 12, 7), set())]
    pontos = DSSM.curva(base, dss, "2026-12")
    assert len(pontos) == 12 and pontos[0]["mes"] == "2026-01" and pontos[-1]["mes"] == "2026-12"
    por = {p["mes"]: p["pct"] for p in pontos}
    assert por["2026-10"] == 100 and por["2026-11"] is None and por["2026-12"] == 0
    g = DSSM.grafico(pontos)
    assert len(g["trechos"]) == 2                                           # a lacuna corta a linha
    assert g["meta"] == DSSM.META_ADERENCIA and g["y_meta"] < g["base"]
    c = DSSM.mes(base, dss, "2026-11", date(2026, 12, 14))
    assert c["pct"] is None and not c["sessoes"]


def test_a_base_vem_do_cadastro_com_a_lideranca_e_o_sem_equipe(dss, app):
    with app.app_context():
        lista = DSSM.pessoas().dados["pessoas"]
    p = {x["pessoa_id"]: x for x in lista}
    assert (p[1]["grupo"], p[1]["regiao"], p[1]["supervisor"]) == ("SP Norte 01", "Sudeste 03", "Gustavo Lider Alves")
    assert p[92]["grupo"] == "Liderança" and p[92]["lideranca"] and not p[92]["supervisor"]
    assert p[7]["grupo"] == "Sem equipe"
    assert p[4]["admissao"] == date(2026, 12, 10) and p[5]["desligado"]
    assert "email" not in p[1] and p[1]["codigo_email"]
    base = DSSM.filtrar(lista, {})
    assert 5 not in {x["pessoa_id"] for x in base}
    assert {x["pessoa_id"] for x in DSSM.filtrar(lista, {"equipe": "SC Oeste 01"})} == {3, 4}
    assert {x["pessoa_id"] for x in DSSM.filtrar(lista, {"supervisor": "Gustavo Lider Alves"})} == {1, 2}


# ── a tela, a conferência e o relatório ──────────────────────────────────────────────────────────────────────────
def _como_tst(cliente):
    cliente.application.config["NEXUS_ADMINS"] = "tst@exemplo.test"      # o login de pessoa que é administrador
    with cliente.session_transaction() as s:
        s.update(logado=True, admin=True, usuario=_usuario())


def _texto(html) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def test_carregar_conferir_associar_e_gravar_pela_tela(dss, logado, tmp_path):
    _como_tst(logado)
    vazio = logado.get("/t/hseq/dss").get_data(as_text=True)
    assert "Nenhum DSS em dezembro de 2026" in vazio and 'action="/t/hseq/dss/conferir"' in vazio
    assert 'class="gc-explica-caixa"' in vazio and "Aderência no mês" in vazio
    r = logado.post("/t/hseq/dss/conferir", data={"arquivo": (io.BytesIO(_csv(gente=GENTE)), "presenca.csv")},
                    content_type="multipart/form-data")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "Conferência do relatório do Teams" in html
    texto = _texto(html)
    assert "Casaram 4" in texto and "Não casaram 1" in texto and "Fora da conta 1" in texto
    assert 'value="Bruna Ficticia Lima · SP Norte 01 · #1"' in html                 # quem apresentou, sugerido
    assert not (tmp_path / "dss.json").exists()                                     # conferir não grava
    token = re.search(r'name="token" value="([^"]+)"', html).group(1)
    r = logado.post("/t/hseq/dss/associar", data={"token": token, "nome": "Apelido Estranho",
                                                  "pessoa": "Elisa Amostra Reis · SC Oeste 01 · #4"})
    assert "1 nome(s) do Teams associado(s)." in r.get_data(as_text=True)
    assert "Casaram 5" in _texto(r.get_data(as_text=True))
    r = logado.post("/t/hseq/dss/gravar", data={"token": token, "tema": "Trabalho em altura",
                                                "apresentador": "Bruna Ficticia Lima · SP Norte 01 · #1", "area": "SSO"})
    assert r.status_code == 303 and "mes=2026-12" in r.headers["Location"]
    tela = logado.get(r.headers["Location"]).get_data(as_text=True)
    t = _texto(tela)
    assert "DSS de 14/12/2026 gravado com 5 presença(s)." in t
    assert "Trabalho em altura" in t and "SSO" in t
    # 5 ativos na base (1, 2, 3, 4, 92, 7 = 6 pessoas; 5 desligado fora); presentes: 1, 2, 3, 4, 92
    assert "Aderência no mês 83% 5 de 6 presenças possíveis" in t
    assert "Equipes sem DSS 0" in t and "Faltaram a todos 1" in t
    assert "Liderança" in t and "Sem equipe" in t
    assert 'class="dss-casa dss-casa--nao"' in tela and "bruna.lima@exemplo.test" not in tela
    # o token vale uma vez
    r = logado.post("/t/hseq/dss/gravar", data={"token": token, "tema": "x"})
    assert "venceu" in r.headers["Location"] or "venceu" in r.get_data(as_text=True)


def test_quem_nao_e_da_seguranca_ve_sem_carregar(dss, logado, app, monkeypatch):
    from nexus.torres import hseq as T
    monkeypatch.setattr(T, "_pode", lambda: False)
    html = logado.get("/t/hseq/dss").get_data(as_text=True)
    assert "Carregar o relatório do Teams" not in html
    r = logado.post("/t/hseq/dss/conferir", data={"arquivo": (io.BytesIO(_csv(gente=GENTE)), "p.csv")},
                    content_type="multipart/form-data")
    assert r.status_code == 403


def test_curva_relatorio_pdf_e_excel_com_os_filtros_e_o_mes_vazio(dss, logado, app):
    _como_tst(logado)
    with app.app_context():
        cfg = app.config
        lista = DSSM.pessoas().dados["pessoas"]
        for csv in (_csv(gente=GENTE), _csv("12/7/26, 7:30:00 AM", "12/7/26, 8:00:00 AM", gente=GENTE[:2]),
                    _csv("10/5/26, 7:30:00 AM", "10/5/26, 8:00:00 AM", gente=GENTE[2:3])):
            rel = DSSM.ler_relatorio(csv)
            DSSM.gravar(cfg, rel, DSSM.casar(rel, lista, {}, cfg["NEXUS_PESSOA_HMAC"]), tema="Tema fictício",
                        usuario=_usuario(), pode=True)
    curva = logado.get("/t/hseq/dss/curva?mes=2026-12").get_data(as_text=True)
    assert "sem DSS" in curva and "meta 90% (a definir)" in curva and "<polyline" in curva
    assert "base: cadastro de hoje" in curva.lower()
    comp = logado.get("/t/hseq/dss/curva?mes=2026-12&comparar=1").get_data(as_text=True)
    assert ("dss-serie--0" in comp or "dss-serie-ponto dss-leg--0" in comp) and "SP Norte 01" in comp
    pdf = logado.get("/t/hseq/dss/relatorio.pdf?mes=2026-12&equipe=SP+Norte+01")
    assert pdf.status_code == 200 and pdf.data[:4] == b"%PDF" and "dss-2026-12.pdf" in pdf.headers["Content-Disposition"]
    vazio = logado.get("/t/hseq/dss/relatorio.pdf?mes=2026-11")
    assert vazio.status_code == 200 and vazio.data[:4] == b"%PDF"
    x = logado.get("/t/hseq/dss/relatorio.xlsx?mes=2026-12&equipe=SP+Norte+01")
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(x.data))
    assert wb.sheetnames == ["Meses", "Por equipe", "Por pessoa", "DSS"]
    tudo = " ".join(str(c.value) for ws in wb for row in ws.iter_rows() for c in row if c.value is not None)
    assert "Equipe: SP Norte 01" in tudo and "sem DSS" in tudo and "@" not in tudo
    pp = wb["Por pessoa"]
    cab = next(r for r in pp.iter_rows(values_only=True) if r and r[0] == "Nome")
    assert cab[3:5] == ("07/12", "14/12")
    bruna = next(r for r in pp.iter_rows(values_only=True) if r and r[0] == "Bruna Ficticia Lima")
    assert bruna[3:5] == ("Sim", "Sim")
    assert "Davi Modelo Souza Neto" not in tudo                             # outra equipe, fora do filtro
    dsss = [r for r in wb["DSS"].iter_rows(values_only=True) if r and isinstance(r[0], datetime)]
    assert [r[0].date() for r in dsss] == [date(2026, 12, 7), date(2026, 12, 14)]


def test_catalogo_registra_o_livro_antes_da_gravacao():
    from nexus.hseq import catalogo as C
    fatos = {f.id: f for f in C.FATOS}
    assert {"dss", "presenca_dss", "apelido_teams"} <= set(fatos)
    assert all(fatos[f].livro.startswith("nexus_hseq_dss · ") for f in ("dss", "presenca_dss", "apelido_teams"))
    livro = next(x for x in C.LIVROS if x.nome == DSSM.LIVRO)
    assert set(livro.abas) == {a for a, _ in DSSM.ABAS}
    assert all(k in C.RESUMO and k in C.PARA_QUE for k in ("dss", "presenca_dss", "apelido_teams"))
