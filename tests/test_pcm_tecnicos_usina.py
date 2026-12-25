"""A visão da tela Técnicos por usina (17/10/2026, nexus/pcm/tecnicos_usina.py).

O que estes testes seguram: a carga inicial pela regra da equipe (a mesma do App: cada pessoa da equipe vê as usinas da
equipe), a linha da usina com os técnicos, a evidência de campo (rondas e fechamentos de 30 dias, a programação da
semana, o técnico do cadastro) e os avisos; os filtros em cascata; a visão por técnico; a tela sem a chave do cadastro;
a usina que mudou de nome no Fracttal (reenviar ao App); e a comparação com a foto do App (só no App, só no Nexus,
pendências para a troca). Banco falso (pg_falso), datas fixas (hoje = 17/10/2026, sábado da W42)."""
import json

import pytest

from pg_falso import ApiPGFalsa
from nexus.cadastro.cifra import Cofre, gerar_chave
from nexus.campo import visao
from nexus.cadastro.ligacao_campo import codigo_da_pessoa
from nexus.pcm import atribuicoes as A
from nexus.pcm import tecnicos_usina as T
from test_pcm_atribuicoes import Relogio

HOJE = 20261017
SEGUNDA = 20261012
HMAC = "chave-hmac-de-teste"
CHAVE_CADASTRO = gerar_chave()
F1, F2 = "Cliente A - Usina 1 - SP", "Cliente A - Usina 2 - SP"
PESSOA = {"email": "pcm.teste@exemplo.test", "nome": "Pcm Teste"}


def _aba(api, livro, aba, linhas):
    api.workbooks[livro] = {}
    cab = list(linhas[0]) if linhas else ["vazio"]
    api._id(livro, aba)["linhas"] = [{"headers": cab, "values": [l.get(c) for c in cab]} for l in linhas]


def _usina(uid, nome, equipe, status="OPERAÇÃO", **kw):
    d = {"usina_id": uid, "nome": nome, "codigo": f"CLA-U{uid}", "status": status, "equipe_id": equipe,
         "data_mobilizacao": "2025-10-01", "cliente_id": 1, "excluido": "não", "tecnico_om_id": None,
         "responsavel_om_id": 90}
    d.update(kw)
    return d


USINAS = [_usina(1, "Usina Um", 10, tecnico_om_id=10), _usina(2, "Usina Dois", 10), _usina(3, "Usina Três", 20, cliente_id=2),
          _usina(4, "Usina Parada", 20, status="DESMOBILIZADA")]
EQUIPES = [{"equipe_id": 10, "nome": "SP Norte 01", "regiao_campo_id": 1},
           {"equipe_id": 20, "nome": "SC Oeste 01", "regiao_campo_id": 2}]
REGIOES = [{"regiao_campo_id": 1, "nome": "Sudeste 03", "ordem": 1, "excluido": "não"},
           {"regiao_campo_id": 2, "nome": "Sul 01", "ordem": 2, "excluido": "não"}]
DE_PARA = [{"usina_id": 1, "sistema": "Fracttal · Classificação 1", "chave_externa": F1},
           {"usina_id": 2, "sistema": "Fracttal · Classificação 1", "chave_externa": F2}]


def _pessoas():
    cofre = Cofre(CHAVE_CADASTRO)

    def p(pid, vinculo, equipe, status, nome, email=None):
        return {"pessoa_id": pid, "vinculo": vinculo, "cargo": "Técnico O&M", "equipe_id": equipe, "status": status,
                "excluido": "não",
                "sensivel_cifrado": cofre.cifrar(json.dumps({"nome": nome, "nome_padrao": nome, "email": email}),
                                                 f"banco/pessoas/{pid}")}
    return [p(10, "Colaborador de campo", 10, "Ativo", "Técnico Dez", "t10@exemplo.test"),
            p(11, "Colaborador de campo", 10, "Ativo", "Técnico Onze", "t11@exemplo.test"),
            p(12, "Colaborador de campo", 20, "Ativo", "Técnico Doze", "t12@exemplo.test"),
            p(13, "Colaborador de campo", None, "Ativo", "Técnico Treze"),
            p(14, "Colaborador de campo", 10, "Desligado", "Técnico Catorze", "t14@exemplo.test"),
            p(90, "Supervisor", None, None, "Responsável Noventa", "r90@exemplo.test")]


def _h(email):
    return codigo_da_pessoa(HMAC, email)


@pytest.fixture
def banco(app, tmp_path, monkeypatch):
    # O relógio da gravação no mesmo 17/10/2026 da tela (`HOJE`). Sem ele, `decidir` contava com o dia de verdade, e o
    # apoio "até 31/10" da fixture virou passado em 01/11/2026: a regra recusou, como deve ("A data final já passou").
    Relogio(monkeypatch)
    api = ApiPGFalsa()
    _aba(api, "cadastro_nexus", "usinas", USINAS)
    _aba(api, "cadastro_nexus", "equipes", EQUIPES)
    _aba(api, "cadastro_nexus", "clientes", [{"cliente_id": 1, "nome": "Cliente A"}, {"cliente_id": 2, "nome": "Cliente B"}])
    _aba(api, "cadastro_nexus", "de_para", DE_PARA)
    _aba(api, "cadastro_nexus", "pessoas", _pessoas())
    _aba(api, "cadastro_nexus", "regioes_campo", REGIOES)
    _aba(api, "nexus_fatos", "fato_ronda", [{"data_id": 20261012, "usina_id": 1, "pessoa_id": 12},
                                            {"data_id": 20260907, "usina_id": 1, "pessoa_id": 10}])
    _aba(api, "nexus_fatos", "fato_fechamento", [{"data_id": 20261014, "usina_id": 2, "pessoa_id": 11}])
    _aba(api, "nexus_programacao", "fato_programacao", [{"data_id_semana": SEGUNDA, "usina_id": 1,
                                                         "pessoa_id_tecnico": 10},
                                                        {"data_id_semana": 20261005, "usina_id": 2,
                                                         "pessoa_id_tecnico": 12}])
    app.config.update(GRIDCO_DB_API="http://pg.falso", NEXUS_PESSOA_HMAC=HMAC, NEXUS_CHAVE_CADASTRO=CHAVE_CADASTRO,
                      NEXUS_PCM_ATRIBUICOES_ARQUIVO=str(tmp_path / "atribuicoes.json"))
    app.extensions["nexus_dados_sessao"] = api
    visao.limpar()
    A.limpar()
    yield api
    app.extensions.pop("nexus_dados_sessao", None)
    visao.limpar()          # o cadastro de mentira não fica no cache das telas do Campo para o teste seguinte


def _por(app, uid, pid, fracttal=None, hmac=None, **kw):
    A.decidir(app.config, usina_id=uid, usina_fracttal={1: F1, 2: F2}.get(uid, "") if fracttal is None else fracttal,
              pessoa_id=pid, pessoa_hmac=_h(f"t{pid}@exemplo.test") if hmac is None else hmac, na_usina=True,
              usuario=PESSOA, **kw)


def _montar(app, **args):
    with app.test_request_context():
        return T.montar(app.config, args, hoje=HOJE)


def _linha(ctx, uid):
    return next(l for l in ctx["linhas"] if l["usina_id"] == uid)


def test_carga_inicial_e_a_regra_da_equipe(app, banco):
    with app.test_request_context():
        base = visao._Base()
        pessoas = T.pessoas_de_campo(base, app.config)
        peds = T.pedidos_da_carga_inicial(base, pessoas)
    # só as usinas em operação (Levi, 17/10: "preenche os técnicos!!"; a desmobilizada 4 fica de fora)
    assert {(p["usina_id"], p["pessoa_id"]) for p in peds} == {(1, 10), (1, 11), (2, 10), (2, 11), (3, 12)}
    p1 = next(p for p in peds if (p["usina_id"], p["pessoa_id"]) == (1, 10))
    assert p1["usina_fracttal"] == F1 and p1["pessoa_hmac"] == _h("t10@exemplo.test") and p1["na_usina"] is True
    assert next(p for p in peds if p["usina_id"] == 3)["usina_fracttal"] == ""
    assert 14 not in pessoas and 90 not in pessoas and pessoas[13]["hmac"] == ""


def test_linha_mostra_tecnicos_evidencia_e_avisos(app, banco):
    _por(app, 1, 10)
    _por(app, 1, 13, hmac="")
    ctx = _montar(app)
    l1 = _linha(ctx, 1)
    assert {t["pessoa_id"]: t["sem_email"] for t in l1["tecnicos"]} == {10: False, 13: True}
    ev = {e["pessoa_id"]: e for e in l1["evidencia"]}
    assert ev[12]["rondas"] == 1 and not ev[12]["na_programacao"]
    assert ev[10]["rondas"] == 0 and ev[10]["na_programacao"] and ev[10]["do_cadastro"]   # a ronda de 40 dias não conta
    avisos = " | ".join(l1["avisos"]).lower()
    assert "técnico doze rondou aqui e não está na lista" in avisos and "técnico treze sem e-mail" in avisos
    assert "sem técnico" not in avisos
    assert _linha(ctx, 2)["evidencia"][0]["pessoa_id"] == 11 and _linha(ctx, 2)["evidencia"][0]["fechamentos"] == 1
    a3 = " | ".join(_linha(ctx, 3)["avisos"]).lower()
    assert "sem técnico" in a3 and "sem nome do fracttal" in a3
    assert l1["equipe"] == "SP Norte 01" and l1["regiao"] == "Sudeste 03" and l1["responsavel"] == "Responsável Noventa"
    assert l1["cliente"] == "Cliente A" and _linha(ctx, 3)["cliente"] == "Cliente B"
    assert ctx["pessoas_json"] and all(set(p) == {"id", "nome", "equipe_id"} for p in ctx["pessoas_json"])


def test_filtros_em_cascata(app, banco):
    _por(app, 1, 10)
    assert {l["usina_id"] for l in _montar(app)["linhas"]} == {1, 2, 3}
    assert {l["usina_id"] for l in _montar(app, todas="1")["linhas"]} == {1, 2, 3, 4}
    # o filtro de cliente no lugar do de região (Levi, 17/10: "troque o filtro de região e coloque o de cliente")
    assert "regiao" not in T.FILTROS and "cliente" in T.FILTROS
    ctx = _montar(app, equipe="SP Norte 01")
    assert {l["usina_id"] for l in ctx["linhas"]} == {1, 2}
    assert [v for v, _n in ctx["opcoes"]["cliente"]] == ["Cliente A"]
    assert {v for v, _n in ctx["opcoes"]["equipe"]} == {"SP Norte 01", "SC Oeste 01"}      # não restringe a si mesmo
    vazio = _montar(app, equipe="SP Norte 01", cliente="Cliente B")
    assert vazio["linhas"] == [] and "SP Norte 01" in {v for v, _n in vazio["opcoes"]["equipe"]}
    assert "Cliente B" in {v for v, _n in vazio["opcoes"]["cliente"]}                     # a escolhida fica
    assert {l["usina_id"] for l in _montar(app, cliente="Cliente B")["linhas"]} == {3}
    assert {l["usina_id"] for l in _montar(app, situacao="sem_tecnico")["linhas"]} == {2, 3}
    assert {l["usina_id"] for l in _montar(app, q="tecnico dez")["linhas"]} == {1}
    assert {l["usina_id"] for l in _montar(app, q="usina tres")["linhas"]} == {3}


def test_visao_por_tecnico(app, banco):
    _por(app, 1, 10)
    _por(app, 2, 10)
    ctx = _montar(app, ver="tecnico")
    por = {t["pessoa_id"]: t for t in ctx["tecnicos"]}
    assert {u["usina_id"] for u in por[10]["usinas"]} == {1, 2} and por[10]["n_usinas"] == 2
    assert por[12]["n_usinas"] == 0 and por[12]["rondas"] == 1
    assert 14 not in por and 90 not in por
    assert {t["pessoa_id"] for t in _montar(app, ver="tecnico", equipe="SC Oeste 01")["tecnicos"]} == {12}
    # na visão por técnico, o cliente filtra quem tem usina dele
    assert {t["pessoa_id"] for t in _montar(app, ver="tecnico", cliente="Cliente A")["tecnicos"]} == {10}


def test_sem_chave_do_cadastro_a_tela_abre_e_avisa(app, banco):
    _por(app, 1, 10)
    app.config.pop("NEXUS_CHAVE_CADASTRO")
    ctx = _montar(app)
    assert _linha(ctx, 1)["tecnicos"][0]["nome"] == "Pessoa 10"
    assert any("chave do cadastro" in a.lower() for a in ctx["avisos_gerais"])


def test_usina_que_mudou_de_nome_no_fracttal(app, banco):
    _por(app, 1, 10, fracttal="Nome Antigo", ate="2026-10-31")
    assert _linha(_montar(app), 1)["fracttal_mudou"] is True
    with app.test_request_context():
        base = visao._Base()
        peds = T.pedidos_da_reemissao(base, T.pessoas_de_campo(base, app.config), A.ler(app.config, forcar=True), 1,
                                      HOJE)
    assert [(p["pessoa_id"], p["usina_fracttal"], p["ate"]) for p in peds] == [(10, F1, "2026-10-31")]
    assert A.decidir_varias(app.config, peds, PESSOA, "reemissao") == 1
    assert _linha(_montar(app), 1)["fracttal_mudou"] is False


def test_comparacao_com_a_foto_do_app(app, banco):
    _por(app, 1, 10)
    _por(app, 2, 11)
    assert _montar(app)["app"]["existe"] is False

    def linha(usina, email, papel="executa"):
        return {"Usina": usina, "Pessoa (HMAC)": _h(email), "Papel": papel, "De": "2026-09-01", "Ate": None,
                "Origem": "bd_operacoes"}
    _aba(banco, "organizacao_app_campo", "Atribuicoes", [
        linha(F1, "t10@exemplo.test"), linha(F1, "t11@exemplo.test"), linha(F1, "quem.nao.tem.ficha@exemplo.test"),
        linha("Usina Fantasma - XX", "t10@exemplo.test"), linha(F2, "t12@exemplo.test", "responsavel")])
    visao.limpar()
    app_ = _montar(app)["app"]
    assert app_["existe"] is True
    assert [(x["usina_id"], x["pessoa_id"]) for x in app_["so_no_app"]] == [(1, 11)]
    assert [(x["usina_id"], x["pessoa_id"]) for x in app_["so_no_nexus"]] == [(2, 11)]
    assert len(app_["pendencias"]) == 2


def test_reenviar_nao_apaga_o_codigo_que_o_app_tem(app, banco):
    """Sem o código de hoje (o Nexus sem a chave do cadastro, ou o técnico promovido, que sai das pessoas de campo), a
    reemissão leva o código gravado, e a linha não diz "sem e-mail" (o App reconhece o código gravado)."""
    _por(app, 1, 10, fracttal="Nome Antigo")
    app.config.pop("NEXUS_CHAVE_CADASTRO")
    with app.test_request_context():
        base = visao._Base()
        peds = T.pedidos_da_reemissao(base, T.pessoas_de_campo(base, app.config), A.ler(app.config, forcar=True), 1,
                                      HOJE)
    assert [(p["pessoa_id"], p["pessoa_hmac"]) for p in peds] == [(10, _h("t10@exemplo.test"))]
    assert _linha(_montar(app), 1)["tecnicos"][0]["sem_email"] is False


def test_comparacao_fala_a_lingua_do_app(app, banco):
    """O App acha a usina pela grafia e a pessoa pelo código que VÃO na linha: outra grafia da mesma usina no App, ou a
    linha sem código, não podem sair "iguais" (o portão da troca; revisão de 17/10)."""
    _aba(banco, "cadastro_nexus", "de_para", DE_PARA + [
        {"usina_id": 1, "sistema": "Fracttal · Classificação 1", "chave_externa": "Cliente A - Usina Um - SP"}])
    visao.limpar()
    _por(app, 1, 10)                                  # vai ao App como F1 (a 1ª em ordem alfabética)
    _por(app, 2, 13, hmac="")                         # vai sem código: o App não aplica
    _aba(banco, "organizacao_app_campo", "Atribuicoes", [
        {"Usina": "Cliente A - Usina Um - SP", "Pessoa (HMAC)": _h("t10@exemplo.test"), "Papel": "executa"}])
    visao.limpar()
    app_ = _montar(app)["app"]
    assert [(x["usina_id"], x["pessoa_id"], x["grafia"]) for x in app_["so_no_app"]] == [
        (1, 10, "Cliente A - Usina Um - SP")]
    assert [(x["usina_id"], x["pessoa_id"], x["grafia"]) for x in app_["so_no_nexus"]] == [(1, 10, F1)]
    assert any("sem o código" in p for p in app_["pendencias"])


def test_numeros_do_topo_chips_e_situacao(app, banco):
    """O topo e os chips no estilo da tela de PT (Levi, 17/10: "quero que a tabela seja no mesmo estilo de PT e APR"):
    usinas em operação, sem técnico, pessoas de campo, apoios e com aviso; os chips contam cada situação."""
    _por(app, 1, 10)
    _por(app, 1, 11, ate="2026-10-31")
    ctx = _montar(app)
    r = ctx["resumo"]
    assert (r["usinas"], r["com_tecnico"], r["sem_tecnico"], r["pessoas"], r["com_usina"], r["apoios"]) ==         (3, 1, 2, 4, 2, 1)
    assert r["com_aviso"] == sum(1 for l in ctx["linhas"] if l["avisos"])
    assert ctx["chips"]["todas"] == 3 and ctx["chips"]["com_tecnico"] == 1 and ctx["chips"]["sem_tecnico"] == 2
    assert {l["usina_id"] for l in _montar(app, situacao="com_tecnico")["linhas"]} == {1}
    assert _linha(ctx, 3)["sit"] == ("critico", "Sem técnico")
    por = {t["pessoa_id"]: t for t in ctx["tecnicos"]}
    assert por[10]["sit"] == ("ok", "Com usina") and por[12]["sit"] == ("critico", "Sem usina")
    assert por[13]["sit"] == ("critico", "Sem usina")
    assert ctx["lido"] and len(ctx["lido"]) == 5


class _Contador(ApiPGFalsa):
    """O banco falso que conta as listagens (/api/sheets) e as páginas lidas de cada aba."""

    def __init__(self):
        super().__init__()
        self.listagens, self.paginas = 0, []

    def get(self, url, params=None, headers=None, timeout=None):
        if url.endswith("/api/sheets"):
            self.listagens += 1
        elif "/rows" in url:
            self.paginas.append((int(url.split("/api/sheets/")[1].split("/")[0]), int((params or {}).get("offset", 0))))
        return super().get(url, params=params, headers=headers, timeout=timeout)


def test_a_tela_fria_lista_o_banco_poucas_vezes_e_acha_a_semana_espalhada(app, banco):
    """Levi, 17/10: "Quando clico em Todas e Por técnico não carrega, demora". Medido no banco real: 11,6 s na 1ª
    abertura, porque cada livro pedia de novo a lista de todas as tabelas (~0,6 s cada) e a programação era lida página
    depois de página. Desde 25/12/2026 a aba é lida inteira, com as páginas juntas: a semana em curso não fica mais toda no
    fim (`campo/programacao_semanas.py`); aqui, um técnico dela está na 1ª página e o outro na última."""
    api = _Contador()
    api.workbooks, api.abas = banco.workbooks, banco.abas
    velhas = [{"data_id_semana": 20260928, "usina_id": 2, "pessoa_id_tecnico": 12}] * 2300
    _aba(api, "nexus_programacao", "fato_programacao",
         [{"data_id_semana": SEGUNDA, "usina_id": 1, "pessoa_id_tecnico": 11}] + velhas
         + [{"data_id_semana": SEGUNDA, "usina_id": 1, "pessoa_id_tecnico": 10}] * 200)
    app.extensions["nexus_dados_sessao"] = api
    visao.limpar()
    T.limpar()
    ctx = _montar(app)
    assert api.listagens <= 2, api.listagens
    sid = api.abas[("nexus_programacao", "fato_programacao")]["id"]
    assert sorted(p for p in api.paginas if p[0] == sid) == [(sid, 0), (sid, 1000), (sid, 2000)]      # inteira, uma vez
    ev = {e["pessoa_id"]: e for e in _linha(ctx, 1)["evidencia"]}
    assert ev[10]["na_programacao"] and ev[11]["na_programacao"]
    # a semana velha (a pessoa 12 na usina 2) não conta como programação da semana
    assert not any(e["na_programacao"] for e in _linha(ctx, 2)["evidencia"] if e["pessoa_id"] == 12)
    antes = len(api.paginas)
    _montar(app, ver="tecnico")
    assert len(api.paginas) == antes                         # a 2ª aba não volta ao banco


# ── o nome da usina que vai ao App (05/11/2026) ──────────────────────────────────────────────────────────────────
SIS = "Fracttal · Classificação 1"
SEM_CLASSE = "(sem Classificação 1) CLA100"


def _com_nomes(banco, extra, foto=None):
    """O de-para com os nomes de `extra` ({usina_id: [nomes]}) somados aos de sempre e, se vier, a foto do App."""
    _aba(banco, "cadastro_nexus", "de_para", DE_PARA + [{"usina_id": u, "sistema": SIS, "chave_externa": n}
                                                        for u, ns in extra.items() for n in ns])
    if foto is not None:
        _aba(banco, "organizacao_app_campo", "Atribuicoes", [{"Usina": u, "Pessoa (HMAC)": "f" * 24, "Papel": p}
                                                              for u, p in foto])
    visao.limpar()


def test_o_nome_sem_classificacao_nunca_vai_ao_app_quando_a_usina_tem_outro(app, banco):
    """Medido em 05/11/2026: o 1º do de-para em ordem alfabética ia ao App, e o "(sem Classificação 1) …" (o agrupamento
    do Fracttal para o ativo sem classificação) vem antes das letras. Quatro usinas (6 vínculos) iam com ele tendo o
    nome de verdade ao lado; o App não acha a usina por ele."""
    _com_nomes(banco, {1: [SEM_CLASSE], 3: ["(sem Classificação 1) CLB300"]})
    with app.test_request_context():
        base = visao._Base()
        assert T._fracttal(base)[1] == [F1, SEM_CLASSE]                 # o de verdade primeiro; o aviso segue vendo os dois
        assert T.nome_no_fracttal(base, 1) == F1
        assert T.nome_no_fracttal(base, 3) == "(sem Classificação 1) CLB300"      # é o único: vai ele
        peds = T.pedidos_da_carga_inicial(base, T.pessoas_de_campo(base, app.config))
    assert {p["usina_fracttal"] for p in peds if p["usina_id"] == 1} == {F1}
    l1 = _linha(_montar(app), 1)
    assert l1["fracttal"] == F1 and "Duas grafias no Fracttal: vai ao App " + F1 in l1["avisos"]


def test_entre_dois_nomes_de_verdade_a_foto_do_app_desempata(app, banco):
    """Uma usina com "… - CE" e "… - MT" no de-para: vai a grafia que o App já usa (a foto `organizacao_app_campo ·
    Atribuicoes`, a mesma da Comparação, casada sem acento, caixa nem espaço no hífen) e, sem ela, a 1ª em ordem
    alfabética. Nem a foto traz de volta o "(sem Classificação …)"."""
    ce, mt = "Cliente A - Usina 2 - CE", "Cliente A - Usina 2 - MT"
    _com_nomes(banco, {1: [SEM_CLASSE], 2: [ce, mt]})
    with app.test_request_context():
        assert T.nome_no_fracttal(visao._Base(), 2) == ce                # sem a foto: a ordem alfabética
    _com_nomes(banco, {1: [SEM_CLASSE], 2: [ce, mt]},
               foto=[("cliente a - usina 2-mt", "executa"), (SEM_CLASSE, "responsavel")])
    with app.test_request_context():
        base = visao._Base()
        assert T.nome_no_fracttal(base, 2) == mt
        assert T.nome_no_fracttal(base, 1) == F1
        from nexus.pcm import responsaveis as R
        peds, _conta = R.pedidos(base, {90: "c" * 24}, A.ler(app.config, forcar=True), HOJE)
    # a linha do Responsável UFV leva o mesmo nome que a do técnico
    assert {p["usina_id"]: p["usina_fracttal"] for p in peds if p["na_usina"]}[2] == mt
    ctx = _montar(app)
    assert _linha(ctx, 2)["fracttal"] == mt and _linha(ctx, 1)["fracttal"] == F1


# ── o "Reenviar tudo ao App" (05/11/2026) ────────────────────────────────────────────────────────────────────────
def test_reenviar_tudo_leva_so_as_ligacoes_que_mudaram_numa_gravacao(app, banco, monkeypatch):
    """As ligações vigentes de todas as usinas cujo nome do Fracttal ou código de hoje difere do que foi ao App, e só
    elas: a mesma decisão não grava de novo, e o código bom nunca vira vazio."""
    _por(app, 1, 10, fracttal="Nome Antigo", ate="2026-10-31")        # o nome mudou (o apoio vai com as datas)
    _por(app, 1, 11)                                                  # nada mudou
    _por(app, 2, 11, hmac="c" * 24)                                   # o código mudou (e-mail corrigido no cadastro)
    _por(app, 2, 13, hmac="")                                         # sem código hoje nem gravado: não há o que mandar
    with app.test_request_context():
        base = visao._Base()
        pessoas = T.pessoas_de_campo(base, app.config)
        peds = T.pedidos_da_reemissao_geral(base, pessoas, A.ler(app.config, forcar=True), HOJE)
    assert [(p["usina_id"], p["pessoa_id"], p["usina_fracttal"], p["pessoa_hmac"], p["ate"]) for p in peds] == [
        (1, 10, F1, _h("t10@exemplo.test"), "2026-10-31"), (2, 11, F2, _h("t11@exemplo.test"), "")]
    ctx = _montar(app)
    assert ctx["reenviar_total"] == 2 and ctx["reenviar_usinas"] == 2
    gravou = []
    original = A._gravar_cru
    monkeypatch.setattr(A, "_gravar_cru", lambda c, t, *a: (gravou.append(1), original(c, t, *a)))
    assert A.decidir_varias(app.config, peds, PESSOA, "reemissao") == 2 and len(gravou) == 1
    ctx = _montar(app)
    assert ctx["reenviar_total"] == 0 and not any(l["reenviar"] for l in ctx["todas_linhas"])
    with app.test_request_context():
        base = visao._Base()
        assert T.pedidos_da_reemissao_geral(base, T.pessoas_de_campo(base, app.config),
                                            A.ler(app.config, forcar=True), HOJE) == []


CE, MT = "Cliente A - Usina 2 - CE", "Cliente A - Usina 2 - MT"


def _usina2_com_duas_grafias(banco, foto=None):
    """A usina 2 com dois nomes de verdade no de-para (CE e MT) e, se vier, a foto do App com as grafias dela."""
    _aba(banco, "cadastro_nexus", "de_para", [DE_PARA[0]] + [{"usina_id": 2, "sistema": SIS, "chave_externa": n}
                                                             for n in (CE, MT)])
    if foto is not None:
        _aba(banco, "organizacao_app_campo", "Atribuicoes", [{"Usina": u, "Pessoa (HMAC)": "f" * 24,
                                                               "Papel": "executa"} for u in foto])
    visao.limpar()


def test_sem_a_foto_do_app_a_usina_de_duas_grafias_fica_com_o_nome_do_livro(app, banco):
    """Revisão de 05/11/2026 (achado 3): sem a foto do App (ausente, vazia ou fora do ar), o desempate entre dois nomes de
    verdade virava a ordem alfabética, e o laço, a reemissão e o Reenviar tudo trocariam o nome que o App já usa. Sem a
    foto, a usina fica com o nome que já vale no livro; o Pôr usa o das linhas que valem; sem nenhuma, o 1º em ordem
    alfabética. A tela diz que a foto não veio."""
    from nexus.pcm import responsaveis as R
    _usina2_com_duas_grafias(banco)
    with app.test_request_context():
        assert T.usinas_do_app() is None
        assert T.nome_no_fracttal(visao._Base(), 2, A.ler(app.config, forcar=True)) == CE        # sem linha: a 1ª
    _por(app, 2, 11, fracttal=MT)
    _por(app, 2, 10, fracttal=MT)
    with app.test_request_context():
        base, est = visao._Base(), A.ler(app.config, forcar=True)
        assert T.nome_no_fracttal(base, 2, est) == MT                                            # a do livro
        assert T.pedidos_da_reemissao_geral(base, T.pessoas_de_campo(base, app.config), est, HOJE) == []
        peds, _conta = R.pedidos(base, {90: "c" * 24}, est, HOJE)
    assert {p["usina_id"]: p["usina_fracttal"] for p in peds if p["na_usina"]}[2] == MT
    ctx = _montar(app)
    l2 = _linha(ctx, 2)
    assert l2["fracttal"] == MT and not l2["reenviar"] and ctx["reenviar_total"] == 0
    assert not any("mudou" in a for a in l2["avisos"])
    assert any(a.startswith("A foto do App não veio: o nome das usinas com duas grafias não muda até ela voltar")
               for a in ctx["avisos_gerais"])


def test_com_a_foto_do_app_a_grafia_que_ele_usa_vale_e_a_linha_vai_de_novo(app, banco):
    _usina2_com_duas_grafias(banco, foto=[CE])
    _por(app, 2, 11, fracttal=MT)
    with app.test_request_context():
        base, est = visao._Base(), A.ler(app.config, forcar=True)
        assert T.usinas_do_app() == {"cliente a-usina 2-ce"}
        assert T.nome_no_fracttal(base, 2, est) == CE
        peds = T.pedidos_da_reemissao_geral(base, T.pessoas_de_campo(base, app.config), est, HOJE)
    assert [(p["usina_id"], p["pessoa_id"], p["usina_fracttal"]) for p in peds] == [(2, 11, CE)]
    ctx = _montar(app)
    assert _linha(ctx, 2)["reenviar"] and ctx["reenviar_total"] == 1
    assert not any(a.startswith("A foto do App não veio") for a in ctx["avisos_gerais"])


def test_o_resumo_da_reemissao_e_dos_pares_nao_so_da_conta():
    """Revisão de 05/11/2026 (achado 2): a tela confirma o resumo das ligações a reenviar, e o envio confere o mesmo
    resumo; a mesma quantidade com outras ligações é outra conta."""
    a = [{"usina_id": 1, "pessoa_id": 10, "usina_fracttal": "N1", "pessoa_hmac": "c" * 24},
         {"usina_id": 2, "pessoa_id": 11, "usina_fracttal": "N2", "pessoa_hmac": "d" * 24}]
    b = [dict(a[0]), dict(a[1], pessoa_id=12)]
    assert T.resumo_da_reemissao(a) == T.resumo_da_reemissao(list(reversed(a)))
    assert T.resumo_da_reemissao(a) != T.resumo_da_reemissao(b)
    assert T.resumo_da_reemissao(a).startswith("2-") and T.resumo_da_reemissao([]).startswith("0-")


def test_reenviar_tudo_sem_a_chave_do_cadastro_leva_o_codigo_gravado(app, banco):
    """Sem o código de hoje (o Nexus sem a chave do cadastro), a linha vai com o código que o App já tem: trocar o bom
    por vazio tiraria a usina da pessoa no App sem o PCM decidir (a mesma regra do Reenviar de uma usina)."""
    _por(app, 1, 10, fracttal="Nome Antigo")
    _por(app, 2, 11)
    app.config.pop("NEXUS_CHAVE_CADASTRO")
    with app.test_request_context():
        base = visao._Base()
        peds = T.pedidos_da_reemissao_geral(base, T.pessoas_de_campo(base, app.config),
                                            A.ler(app.config, forcar=True), HOJE)
    assert [(p["usina_id"], p["pessoa_id"], p["pessoa_hmac"]) for p in peds] == [(1, 10, _h("t10@exemplo.test"))]
