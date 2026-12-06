"""O que a tela dos casos de ETM mostra (Levi, 03/12/2026): o cartão, as colunas, os avisos do topo e os filtros.
A vista é pura: os testes montam o Retrato e os casos à mão, sem livro, sem Flask e sem rede. Dados de exemplo."""
import re
from datetime import date, datetime, timedelta, timezone

from nexus.performance.etm import casos as c, fluxo, vista
from nexus.performance.etm.retrato import Retrato
from tests.etm_casos_apoio import os_

BRT = timezone(timedelta(hours=-3))
HOJE = date(2026, 12, 3)


def _h(dia: str, hora="12:00") -> datetime:
    return datetime.fromisoformat(f"{dia}T{hora}").replace(tzinfo=BRT)


def _ciclo(estado="abe", *, origem="fracttal", aberto="2026-12-01", mudou=None, pais=(), etms=(), **k) -> c.Ciclo:
    return c.Ciclo(n=1, aberto_em=_h(aberto), origem=origem, estado=estado, mudou_em=_h(mudou or aberto),
                   pais=list(pais), etms=list(etms), **k)


def _caso(uid=1, ciclos=None) -> c.Caso:
    return c.Caso(caso_id=f"caso{uid}", usina_id=uid, ciclos=ciclos or [_ciclo()])


def _retrato(oss=None, etms=None, usinas=None) -> Retrato:
    nomes = usinas or {1: ("Usina Alfa", "Cliente X"), 2: ("Usina Beta", "Cliente Y")}
    return Retrato(casos={}, contas={}, oss=oss or {}, etms_da_usina=etms or {},
                   usina=lambda uid: dict(zip(("usina", "cliente"), nomes.get(uid, (f"Usina {uid}", "")))), lido=True, filhas_lidas=True,
                   virada=True, erro="")


def _cartao(caso, r=None, textos=None, hoje=HOJE):
    return vista.cartao(caso, r or _retrato(), textos or {}, hoje)


def test_cartao_sugerido_pela_pessoa():
    cic = _ciclo("sug", origem="pessoa", apontado_id="e1")
    k = _cartao(_caso(ciclos=[cic]), textos={"e1": {"texto": "Sem leitura há dois dias"}})
    assert (k["estado"], k["os_topo"], k["sinal"], k["sinal_palavra"]) == ("sug", "Sem OS", "info", "Apontado")
    assert (k["regra"], k["origem"], k["frase"], k["n_os"], k["voltou"]) == ("Apontado", "Pessoa",
                                                                           "Sem leitura há dois dias", 0, 0)
    assert (k["usina"], k["cliente"], k["caso_id"]) == ("Usina Alfa", "Cliente X", "caso1")
    assert k["responsavel"] == ""


def test_cartao_aberto_com_os_e_sem_os():
    r = _retrato(oss={"18430": os_(18430, titulo="Corretiva antiga", responsavel="Pessoa A"),
                      "18431": os_(18431, titulo="Trocar o modem", responsavel="Pessoa B")}, etms={1: ["ETM 01"]})
    k = _cartao(_caso(ciclos=[_ciclo("abe", pais=["18430", "18431"])]), r)
    assert (k["os_topo"], k["sinal"], k["sinal_palavra"], k["regra"], k["origem"]) == (
        "OS 18431", "ale", "Em OS", "OS do Fracttal", "Fracttal")
    assert (k["frase"], k["responsavel"], k["n_os"], k["etm"]) == ("Trocar o modem", "Pessoa B", 2, "ETM 01")
    s = _cartao(_caso(ciclos=[_ciclo("abe")]), r)
    assert (s["os_topo"], s["sinal"], s["sinal_palavra"], s["frase"]) == ("Sem OS", "info", "Sem OS", "Sem OS no ciclo")
    for estado in ("tra", "con"):
        assert _cartao(_caso(ciclos=[_ciclo(estado, pais=["18431"])]), r)["sinal_palavra"] == "Em OS"


def test_pai_corrente_e_a_aberta_mais_nova_e_nunca_a_ordem_de_entrada():
    """C1/R25 (revisão final, 04/12/2026): no caso migrado o R15 põe no ciclo as concluídas a conferir DEPOIS das abertas,
    e o `pais[-1]` mostrava a OS de setembro, já concluída, como topo, responsável e frase do cartão. O pai corrente é a
    OS pai aberta de maior `criada_iso`; sem aberta, a de maior `criada_iso`. A ordem de gravação não muda nada."""
    nova = os_(18480, criada="2026-11-28T09:00", titulo="Sem leitura do piranômetro", responsavel="Pessoa B")
    velha = os_(18000, criada="2026-09-10T09:00", status="Concluída", fim="2026-09-20", titulo="Limpeza do piranômetro",
                responsavel="Pessoa C")
    r = _retrato(oss={"18480": nova, "18000": velha})
    for ordem in (["18480", "18000"], ["18000", "18480"]):
        k = _cartao(_caso(ciclos=[_ciclo("abe", origem="migracao", pais=ordem)]), r)
        assert (k["os_topo"], k["responsavel"], k["frase"]) == ("OS 18480", "Pessoa B", "Sem leitura do piranômetro"), \
            ordem
    # a aberta mais VELHA ainda vence a concluída mais nova: quem cuida agora é o da OS aberta
    concluida_nova = os_(18600, criada="2026-12-01T09:00", status="Concluída", fim="2026-12-02", responsavel="Pessoa C")
    r = _retrato(oss={"18480": nova, "18600": concluida_nova})
    assert _cartao(_caso(ciclos=[_ciclo("abe", pais=["18480", "18600"])]), r)["os_topo"] == "OS 18480"
    # sem aberta (o Em conferência): a de maior `criada_iso`, em qualquer ordem
    r = _retrato(oss={"18000": velha, "18600": concluida_nova})
    for ordem in (["18600", "18000"], ["18000", "18600"]):
        k = _cartao(_caso(ciclos=[_ciclo("con", pais=ordem)]), r)
        assert (k["os_topo"], k["responsavel"]) == ("OS 18600", "Pessoa C"), ordem


def test_cartao_resolvido_e_descartado():
    pessoa = _ciclo("res", origem="pessoa", pais=["1"], mudou="2026-11-20", resolvido_em=_h("2026-11-20"),
                    resolvido_por="pessoa")
    k = _cartao(_caso(ciclos=[pessoa]))
    assert (k["sinal"], k["sinal_palavra"], k["quando"], k["frase"]) == (
        "ok", "Normal", "em 20/11", "Resolvido em 20/11 pelo analista")
    antigo = _ciclo("res", origem="migracao", pais=["1"], resolvido_em=_h("2026-11-05"), resolvido_por="migracao")
    m = _cartao(_caso(ciclos=[antigo]))
    assert (m["frase"], m["regra"], m["origem"]) == ("Resolvido em 05/11 (antes dos casos)", "Antes dos casos", "Virada")
    d = _cartao(_caso(ciclos=[_ciclo("des", origem="pessoa")]))
    assert (d["sinal"], d["sinal_palavra"]) == ("des", "Descartado")


def test_o_resolvido_de_outro_ano_leva_o_ano():
    """Levi, 06/12/2026: a data sem ano de outro ano parece do futuro (o "aberto em 19/12" da Timon 100, a 06/12/2026).
    O "Resolvido em" do cartão, da Lista (a frase e o "em" do cartão) e da gaveta segue a régua da linha do tempo
    (`linha_do_tempo._dia_txt`): no ano corrente, DD/MM; em outro ano, DD/MM/AAAA."""
    hoje = date(2026, 1, 5)
    velho = _ciclo("res", origem="pessoa", pais=["1"], mudou="2025-12-20", resolvido_em=_h("2025-12-20"),
                   resolvido_por="pessoa")
    k = _cartao(_caso(ciclos=[velho]), hoje=hoje)
    assert (k["quando"], k["frase"]) == ("em 20/12/2025", "Resolvido em 20/12/2025 pelo analista")
    migrado = _ciclo("res", origem="migracao", pais=["1"], resolvido_em=_h("2025-11-05"), resolvido_por="migracao")
    assert _cartao(_caso(ciclos=[migrado]), hoje=hoje)["frase"] == "Resolvido em 05/11/2025 (antes dos casos)"
    g = vista.gaveta(_caso(ciclos=[velho]), _retrato(), {}, hoje, pode=False, pessoa=False)
    assert g["fatos"]["Resolvido em"] == "20/12/2025"
    # no ano corrente, como era
    novo = _ciclo("res", origem="pessoa", pais=["1"], mudou="2026-01-02", resolvido_em=_h("2026-01-02"),
                  resolvido_por="pessoa")
    k = _cartao(_caso(ciclos=[novo]), hoje=hoje)
    assert (k["quando"], k["frase"]) == ("em 02/01", "Resolvido em 02/01 pelo analista")
    assert vista.gaveta(_caso(ciclos=[novo]), _retrato(), {}, hoje, pode=False, pessoa=False)["fatos"][
        "Resolvido em"] == "02/01"


def test_etm_segue_a_cadeia_da_spec():
    oss = {"1": os_(1) | {"codigo": "ETM 02"}, "2": os_(2) | {"codigo": "ETM 99"}}
    # 1) as etms do ciclo
    assert _cartao(_caso(ciclos=[_ciclo(etms=["ETM 03"])]), _retrato(oss, {1: ["ETM 01", "ETM 02"]}))["etm"] == "ETM 03"
    # 2) os códigos das OS pai que são ETM da usina (a ETM 99 não é)
    r = _retrato(oss, {1: ["ETM 01", "ETM 02"]})
    assert _cartao(_caso(ciclos=[_ciclo(pais=["1", "2"])]), r)["etm"] == "ETM 02"
    # 3) a única ETM da usina no Fracttal
    assert _cartao(_caso(ciclos=[_ciclo()]), _retrato(oss, {1: ["ETM 01"]}))["etm"] == "ETM 01"
    # 4) nenhuma (ou duas sem escolha)
    for etms in ({}, {1: ["ETM 01", "ETM 02"]}):
        assert _cartao(_caso(ciclos=[_ciclo()]), _retrato(oss, etms))["etm"] == "ETM sem cadastro no Fracttal"


def test_o_texto_da_etm_que_encolhe_no_pe():
    """Revisão da rodada 3: com duas ETMs ("X-ESTM1, X-ESTM2") o texto era tratado como um código que não encolhe, e a
    1440 px o "N OS" saía cortado no meio. Encolhe (com reticências, a lista inteira no title) o que não é UM código: a
    lista de ETMs e o aviso da ETM sem cadastro."""
    oss = {"1": os_(1) | {"codigo": "ETM 01"}, "2": os_(2) | {"codigo": "ETM 02"}}
    r = _retrato(oss, {1: ["ETM 01", "ETM 02"]})
    duas = _cartao(_caso(ciclos=[_ciclo(pais=["1", "2"])]), r)
    assert (duas["etm"], duas["etm_encolhe"]) == ("ETM 01, ETM 02", True)
    assert _cartao(_caso(ciclos=[_ciclo(etms=["ETM 01", "ETM 02"])]), r)["etm_encolhe"] is True
    assert _cartao(_caso(ciclos=[_ciclo(etms=["ETM 01"])]), r)["etm_encolhe"] is False
    assert _cartao(_caso(ciclos=[_ciclo()]), r)["etm_encolhe"] is True            # o aviso


def test_quando_conta_no_dia_de_brasilia():
    # 01:30 UTC de 04/12 = 22:30 de 03/12 em Brasília: é de hoje (03/12), não de amanhã
    cic = _ciclo("abe", aberto="2026-12-03")
    cic.aberto_em = cic.mudou_em = datetime(2026, 12, 4, 1, 30, tzinfo=timezone.utc)
    k = _cartao(_caso(ciclos=[cic]))
    assert (k["novo_hoje"], k["quando"], k["quando_mal"]) == (True, "hoje", False)
    assert _cartao(_caso(ciclos=[_ciclo(aberto="2026-12-02")]))["quando"] == "1 dia"
    k = _cartao(_caso(ciclos=[_ciclo(aberto="2026-11-21")]))
    assert (k["quando"], k["novo_hoje"]) == ("12 dias", False)


def test_quando_conta_desde_que_o_caso_abriu_e_nao_desde_a_coluna():
    """I3/R28 (revisão final, 04/12/2026; spec 8.6: "há quanto tempo o caso está aberto"): o `quando`, o `dias` e o
    vermelho contam do `aberto_em` do ciclo. Contados da coluna, todo caso migrado dizia "hoje" no dia da virada (com OS
    aberta havia meses), nada ficava vermelho e o cartão e a gaveta ("Aberto há") discordavam do mesmo número. O "entrou
    hoje" da coluna segue no `mudou_em`: é o que ENTROU na coluna hoje."""
    movido_hoje = _ciclo("tra", aberto="2026-11-01", mudou="2026-12-03")
    k = _cartao(_caso(ciclos=[movido_hoje]))
    assert (k["quando"], k["dias"], k["quando_mal"], k["novo_hoje"]) == ("32 dias", 32, True, True)
    # o caso migrado na virada (ontem): o ciclo começa na OS mais antiga dele (o `casos` já põe o `aberto_em` nela)
    migrado = _ciclo("abe", origem="migracao", aberto="2026-09-10", mudou="2026-12-02")
    k = _cartao(_caso(ciclos=[migrado]))
    assert (k["quando"], k["quando_mal"], k["novo_hoje"]) == ("84 dias", True, False)


def test_vermelho_a_partir_de_30_dias():
    assert _cartao(_caso(ciclos=[_ciclo(aberto="2026-11-04")]))["quando_mal"] is False     # 29 dias
    assert _cartao(_caso(ciclos=[_ciclo(aberto="2026-11-03")]))["quando_mal"] is True      # 30 dias
    res = _ciclo("res", resolvido_em=_h("2026-10-01"), resolvido_por="pessoa", mudou="2026-10-01")
    assert _cartao(_caso(ciclos=[res]))["quando_mal"] is False       # resolvido nunca é vermelho


def test_voltou_e_mes():
    caso = _caso(ciclos=[_ciclo("res", resolvido_em=_h("2026-10-05"), resolvido_por="pessoa", aberto="2026-10-01"),
                         _ciclo("abe", aberto="2026-12-01")])
    k = _cartao(caso)
    assert (k["voltou"], k["mes"]) == (1, "dez/2026")


def test_resolvido_so_30_dias_no_quadro():
    dentro = _cartao(_caso(1, [_ciclo("res", resolvido_em=_h("2026-11-03"), resolvido_por="pessoa")]))
    fora = _cartao(_caso(2, [_ciclo("res", resolvido_em=_h("2026-11-02"), resolvido_por="pessoa")]))
    cols = {x["id"]: x for x in vista.colunas([dentro, fora], HOJE)}
    assert [k["caso_id"] for k in cols["res"]["cartoes"]] == ["caso1"]
    assert cols["res"]["n"] == 1


def test_resolvido_migrado_conta_pela_conclusao_e_nao_pela_virada():
    # o ciclo migrado tem aberto_em = mudou_em = a virada (ontem), MUITO depois do resolvido_em: se a vista usasse
    # mudou_em, este caso de 60 dias atrás entraria no Resolvido de 30 dias com "em 02/12"
    virada = _h("2026-12-02")
    cic = c.Ciclo(n=1, aberto_em=virada, origem="migracao", estado="res", mudou_em=virada, pais=["7"],
                  resolvido_em=_h("2026-10-04"), resolvido_por="migracao")
    k = _cartao(_caso(ciclos=[cic]))
    assert k["quando"] == "em 04/10" and k["novo_hoje"] is False
    cols = {x["id"]: x for x in vista.colunas([k], HOJE)}
    assert cols["res"]["cartoes"] == []


def test_colunas_nome_contagem_ordem_e_descartado_fora():
    a = _cartao(_caso(1, [_ciclo("abe", aberto="2026-11-21")]))
    b = _cartao(_caso(2, [_ciclo("abe", aberto="2026-12-03")]))
    s = _cartao(_caso(3, [_ciclo("sug", origem="pessoa", aberto="2026-12-03")]))
    d = _cartao(_caso(4, [_ciclo("des", origem="pessoa")]))
    cols = vista.colunas([b, a, s, d], HOJE)
    assert [x["id"] for x in cols] == list(fluxo.COLUNAS)
    abe = cols[1]
    assert (abe["nome"], abe["n"], abe["unidade"], abe["novas"]) == ("Aberto", 2, "casos", 1)
    # o subtítulo de quem age saiu do cabeçalho das colunas (Levi, 06/12/2026): o "Entenda esta tela" explica cada uma
    assert "h" not in abe
    assert [k["caso_id"] for k in abe["cartoes"]] == ["caso1", "caso2"]       # o mais antigo em cima
    assert (abe["pico"], abe["largura"]) == (True, 100)
    sug = cols[0]
    assert (sug["unidade"], sug["pico"], sug["largura"]) == ("caso", False, 50)
    assert all("caso4" not in [k["caso_id"] for k in x["cartoes"]] for x in cols)


def _aberto(uid, estado, dia, voltou=False, nome=None):
    ciclos = [_ciclo("res", resolvido_em=_h("2026-10-01"), resolvido_por="pessoa")] if voltou else []
    return _cartao(_caso(uid, ciclos + [_ciclo(estado, origem="pessoa", aberto=dia)]),
                   _retrato(usinas={uid: (nome or f"Usina {uid}", "")}))


def test_os_avisos_do_topo_so_o_que_pede_acao():
    """Levi, 06/12/2026: "Essa página inicial quase metade é de mera formalidade [...] bota em paralelo com o título
    'ETMs' só as informações diretas". O parecer numa frase virou selos curtos ao lado do título: as sugestões que esperam
    o analista e os casos que voltaram (só com N > 0) e o mais antigo, com as MESMAS contas do parecer de antes (os casos
    em andamento: nem o resolvido nem o descartado); nenhuma contagem total de casos ou de usinas."""
    assert vista.avisos([]) == []
    um = vista.avisos([_aberto(1, "sug", "2026-11-23")])
    assert um == [{"tipo": "sug", "texto": "1 sugestão espera o analista", "tom": "info"},
                  {"tipo": "antigo", "texto": "Mais antigo: Usina 1, 10 dias", "tom": "", "caso_id": "caso1",
                   "usina": "Usina 1"}]
    varios = vista.avisos([_aberto(1, "sug", "2026-11-23", voltou=True), _aberto(2, "sug", "2026-12-01"),
                           _aberto(3, "abe", "2026-12-02", voltou=True)])
    assert [(a["tipo"], a["texto"], a["tom"]) for a in varios] == [
        ("sug", "2 sugestões esperam o analista", "info"), ("volta", "2 voltaram depois de resolvidos", "ale"),
        ("antigo", "Mais antigo: Usina 1, 10 dias", "")]
    assert [a["texto"] for a in vista.avisos([_aberto(1, "abe", "2026-12-02", voltou=True)])] == [
        "1 voltou depois de resolvido", "Mais antigo: Usina 1, 1 dia"]
    # sem sugestão e sem volta, só o mais antigo; o de hoje diz "hoje", como o cartão
    assert vista.avisos([_aberto(1, "abe", "2026-12-03")]) == [
        {"tipo": "antigo", "texto": "Mais antigo: Usina 1, hoje", "tom": "", "caso_id": "caso1", "usina": "Usina 1"}]
    # o resolvido e o descartado não são caso em andamento
    assert vista.avisos([_cartao(_caso(1, [_ciclo("des", origem="pessoa")])),
                         _cartao(_caso(2, [_ciclo("res", resolvido_em=_h("2026-12-01"), resolvido_por="pessoa")]))]) == []
    # nenhuma contagem total: o texto não diz quantos casos nem quantas usinas
    assert not [a for a in varios if re.search(r"\d+ (casos?|usinas?)\b", a["texto"])]


def test_o_mais_antigo_e_o_que_abriu_primeiro_e_fica_vermelho_como_o_cartao():
    """I3/R28: o mais antigo é o caso aberto há mais tempo, não o que está há mais tempo na coluna (a 1ª frase do dia da
    virada dizia "há 0 dias"). Vermelho a partir de 30 dias (`DIAS_VERMELHO`), a mesma regra do "quando" do cartão."""
    r = _retrato(usinas={1: ("Usina Velha", ""), 2: ("Usina Parada", "")})
    velha = _cartao(_caso(1, [_ciclo("tra", aberto="2026-11-01", mudou="2026-12-03")]), r)
    parada = _cartao(_caso(2, [_ciclo("abe", aberto="2026-11-20", mudou="2026-11-20")]), r)
    antigo = vista.avisos([parada, velha])[-1]
    assert antigo == {"tipo": "antigo", "texto": "Mais antigo: Usina Velha, 32 dias", "tom": "crit", "caso_id": "caso1",
                      "usina": "Usina Velha"}
    assert velha["quando_mal"] is True
    # 29 dias ainda não é vermelho (o cartão também não)
    quase = _aberto(1, "abe", "2026-11-04")
    assert quase["dias"] == 29 and quase["quando_mal"] is False and vista.avisos([quase])[-1]["tom"] == ""
    assert vista.avisos([_aberto(1, "abe", "2026-11-03")])[-1]["tom"] == "crit"


def test_o_parecer_e_a_conta_sairam():
    """Levi, 06/12/2026: "Ali tem 57 casos abertos e logo abaixo tem 64 casos. [...] alguém perguntou isso?" A frase do
    parecer e a conta embaixo da barra saíram (nenhum script lia o #conta)."""
    assert not hasattr(vista, "parecer") and not hasattr(vista, "conta")


def _varios_cartoes():
    r = _retrato(oss={"10": os_(10, titulo="Modem sem sinal", responsavel="Pessoa A")},
                 usinas={1: ("Fernandópolis", "Cliente X"), 2: ("Usina Beta", "Cliente Y"), 3: ("Usina Gama", "")})
    return [_cartao(_caso(1, [_ciclo("abe", pais=["10"])]), r),
            _cartao(_caso(2, [_ciclo("sug", origem="pessoa")]), r),
            _cartao(_caso(3, [_ciclo("tra", aberto="2026-11-10", mudou="2026-11-10")]), r)]


def test_filtros_varios_valores_e_busca_sem_acento():
    cs = _varios_cartoes()
    assert [k["caso_id"] for k in vista.filtrar(cs, {}, "fernandopolis")] == ["caso1"]
    assert [k["caso_id"] for k in vista.filtrar(cs, {}, "MODEM")] == ["caso1"]
    assert [k["caso_id"] for k in vista.filtrar(cs, {"estado": {"Aberto", "Sugerido"}}, "")] == ["caso1", "caso2"]
    assert vista.filtrar(cs, {"estado": {"Aberto"}, "cli": {"Cliente Y"}}, "") == []
    assert [k["caso_id"] for k in vista.filtrar(cs, {"resp": {"Sem responsável"}}, "")] == ["caso2", "caso3"]
    assert [k["caso_id"] for k in vista.filtrar(cs, {"mes": {"nov/2026"}}, "")] == ["caso3"]


class _Args(dict):
    def getlist(self, k):
        return self.get(k, [])


def test_filtros_da_url():
    args = _Args(estado=["Aberto", "Sugerido"], cli=["Cliente X"], q="  fern ")
    f, q = vista.filtros_da_url(args)
    assert f == {"estado": {"Aberto", "Sugerido"}, "cli": {"Cliente X"}} and q == "fern"
    assert vista.filtros_da_url(_Args()) == ({}, "")


def test_valor_dos_campos():
    k = _varios_cartoes()[0]
    assert [vista.valor(k, x) for x in ("cli", "usina", "estado", "origem", "regra", "resp", "mes")] == [
        "Cliente X", "Fernandópolis", "Aberto", "Fracttal", "Sem regra do robô", "Pessoa A", "dez/2026"]
    assert vista.valor(_varios_cartoes()[1], "resp") == "Sem responsável"


def test_painel_no_formato_do_pcm():
    cs = _varios_cartoes()
    p = vista.painel(cs, {"estado": {"Descartado"}}, "")
    assert p["campos"] == [x[0] for x in vista.CAMPOS_PAINEL] and p["fora"] == []
    assert p["valores"]["cli"] == ["Cliente X", "Cliente Y"]                    # o caso sem cliente não lista valor
    assert p["valores"]["estado"] == ["Sugerido", "Aberto", "Em tratamento", "Descartado"]   # o escolhido vai ao fim
    assert p["valores"]["resp"] == ["Pessoa A", "Sem responsável"]
    assert p["valores"]["mes"] == ["dez/2026", "nov/2026"] or p["valores"]["mes"] == ["nov/2026", "dez/2026"]
    assert len(p["linhas"]) == 3 and all(len(l) == len(p["campos"]) for l in p["linhas"])
    i_cli, i_est = p["campos"].index("cli"), p["campos"].index("estado")
    assert p["linhas"][2][i_cli] == -1                                          # sem cliente = -1
    assert [p["valores"]["estado"][l[i_est]] for l in p["linhas"]] == ["Aberto", "Sugerido", "Em tratamento"]
    # a busca vale para as linhas; o filtro escolhido não as tira (a página reconta)
    so = vista.painel(cs, {}, "gama")
    assert len(so["linhas"]) == 1 and so["valores"]["usina"] == ["Usina Gama"]
