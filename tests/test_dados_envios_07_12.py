"""O que vai ao banco a cada envio (a T.I., 07/12/2026).

A API guarda uma versão de cada linha que muda, para sempre, e a T.I. mediu que quase toda linha mudava a cada envio no
`nexus_paradas`, `nexus_fatos`, `nexus_zeladoria_fracttal`, `nexus_kpi_usina_mes` e `nexus_cos_normalizacoes`. Os
porquês, cada um com a prova aqui: a aba igual ia de novo, a hora do cálculo em toda linha, a cifra sorteada a cada
gravação, a ordem das linhas que mudava (pelo texto do registro, pela ordem das abas na listagem) e os pontos da equipe
a cada 5 min. Banco falso (tests/pg_falso.py)."""
import io

from openpyxl import load_workbook
from pg_falso import ApiPGFalsa

from nexus.cadastro.cifra import Cofre, gerar_chave
from nexus.cos import normalizacoes_banco as NB
from nexus.dados import carga, geracao, livros

B = "http://pg.falso"


class _Api(ApiPGFalsa):
    """O banco falso que lembra quais abas cada envio levou."""

    def __init__(self):
        super().__init__()
        self.enviadas = []

    def post(self, url, headers=None, json=None, params=None, files=None, timeout=None):
        if files:
            self.enviadas.append([ws.title for ws in load_workbook(io.BytesIO(files["file"][1])).worksheets])
        return super().post(url, headers=headers, json=json, params=params, files=files, timeout=timeout)


def _tab(n_fato=300, valor=1):
    return {"fato_x": (["id", "v"], [[i, valor] for i in range(n_fato)]),
            "atualizacao": (["gerado_em"], [[f"2026-12-07T10:0{valor}:00"]])}


def _pub(api, tab):
    return livros.publicar("nexus_teste_envio", "teste", tab, base=B, token="tk", sessao=api)


def test_a_aba_grande_igual_nao_vai_de_novo_e_a_pequena_vai_sempre():
    api = _Api()
    assert _pub(api, _tab()) == {"fato_x": 300, "atualizacao": 1}
    assert api.enviadas[-1] == ["fato_x", "atualizacao"]
    t = _tab()
    t["atualizacao"] = (["gerado_em"], [["2026-12-07T11:00:00"]])
    assert _pub(api, t) == {"fato_x": 300, "atualizacao": 1}       # a conferência diz as duas
    assert api.enviadas[-1] == ["atualizacao"]                       # e só a pequena foi
    assert len(api.linhas("nexus_teste_envio", "fato_x")) == 300


def test_a_aba_que_mudou_vai():
    api = _Api()
    _pub(api, _tab(valor=1))
    _pub(api, _tab(valor=2))
    assert api.enviadas[-1] == ["fato_x", "atualizacao"]
    assert api.linhas("nexus_teste_envio", "fato_x")[0]["v"] == 2


def test_a_aba_trocada_por_outra_gravacao_vai_mesmo_igual():
    """Outro sistema (ou a outra máquina) trocou o livro: a aba tem id novo, e "igual à última que EU gravei" não prova
    mais que o banco tem o mesmo conteúdo."""
    api = _Api()
    _pub(api, _tab())
    api.abas[("nexus_teste_envio", "fato_x")]["id"] = 999
    _pub(api, _tab())
    assert api.enviadas[-1] == ["fato_x", "atualizacao"]


def test_a_aba_com_outra_contagem_no_banco_vai():
    api = _Api()
    _pub(api, _tab())
    api.abas[("nexus_teste_envio", "fato_x")]["linhas"].pop()
    _pub(api, _tab())
    assert api.enviadas[-1] == ["fato_x", "atualizacao"]
    assert len(api.linhas("nexus_teste_envio", "fato_x")) == 300


def test_sem_memoria_vai_tudo():
    api = _Api()
    _pub(api, _tab())
    livros.esquecer_gravadas()                                       # o processo reiniciou
    _pub(api, _tab())
    assert api.enviadas[-1] == ["fato_x", "atualizacao"]


def test_manter_hora_guarda_a_hora_da_linha_que_nao_mudou():
    cab = ["kpi_id", "pr_pct", "calculado_em"]
    banco = [{"kpi_id": "1", "pr_pct": "80.5", "calculado_em": "ontem"},   # do banco: número como texto
             {"kpi_id": "2", "pr_pct": 70, "calculado_em": "ontem"}]
    novas = [["1", 80.5, "agora"], ["2", 71, "agora"], ["3", 60, "agora"]]
    assert livros.manter_hora(novas, banco, cab, "kpi_id", "calculado_em") == [
        ["1", 80.5, "ontem"], ["2", 71, "agora"], ["3", 60, "agora"]]


def test_manter_hora_nao_copia_hora_vazia():
    cab = ["id", "v", "calculado_em"]
    assert livros.manter_hora([[1, 5, "agora"]], [{"id": 1, "v": 5.0, "calculado_em": None}], cab, "id",
                              "calculado_em") == [[1, 5, "agora"]]


def test_a_cifra_estavel_e_a_mesma_para_o_mesmo_texto_e_abre_como_sempre():
    c = Cofre(gerar_chave())
    a = c.cifrar_estavel("Fornecedor X", "zeladoria/fornecedores/7/nome")
    assert a == c.cifrar_estavel("Fornecedor X", "zeladoria/fornecedores/7/nome")
    assert a != c.cifrar_estavel("Fornecedor Y", "zeladoria/fornecedores/7/nome")
    assert a != c.cifrar_estavel("Fornecedor X", "zeladoria/fornecedores/8/nome")
    assert c.decifrar(a, "zeladoria/fornecedores/7/nome") == "Fornecedor X"
    assert Cofre(gerar_chave()).cifrar_estavel("Fornecedor X", "zeladoria/fornecedores/7/nome") != a


def test_a_zeladoria_regravada_sai_igual():
    from nexus.zeladoria import guardar
    c = Cofre(gerar_chave())
    colunas = [("id", "bigint"), ("nome", "text"), ("obs", "text")]
    linhas = [{"id": 1, "nome": "Usina A", "obs": "texto livre"}]
    assert guardar.para_aba("fornecedores", colunas, linhas, c, "id") == guardar.para_aba("fornecedores", colunas,
                                                                                         linhas, c, "id")


def test_o_registro_do_cos_em_ordem_de_numero():
    regs = ["101", "1000", "100", "100:THPN-PHA200", "9", "abc"]
    assert sorted(regs, key=NB.ordem) == ["9", "100", "100:THPN-PHA200", "101", "1000", "abc"]
    assert NB.ordem("100.0") == NB.ordem("100")[:2] + ("100.0",)          # o número que volta do banco como 100.0


def test_os_fatos_vao_pelo_dia_e_pela_chave():
    cab = ["fechamento_id", "data_id", "v"]
    linhas = [["b", 20261207, 1], ["a", 20261207, 2], ["z", 20261201, 3], ["c", None, 4]]
    assert [l[0] for l in carga._em_ordem(cab, linhas, "data_id", "fechamento_id")] == ["c", "z", "a", "b"]
    assert carga._em_ordem(["x"], linhas, "data_id", "fechamento_id") is linhas


def test_o_mes_do_inversor_nao_depende_da_ordem_das_abas():
    def l(gid, dia, aba, inv):
        return [gid, dia, 1, None, None, "bd_thopen", aba, inv, 10.0, 0]
    a = [l("g1", 20261101, "Usina B", "1.1"), l("g2", 20261101, "Usina A", "1.1"), l("g3", 20261102, "Usina A", "1.2")]
    b = [a[2], a[0], a[1]]                               # a listagem do banco devolveu as abas em outra ordem
    ma, mb = geracao.inversor_por_mes(a), geracao.inversor_por_mes(b)
    assert ma == mb
    assert geracao.sha_linhas(next(iter(ma.values()))) == geracao.sha_linhas(next(iter(mb.values())))


def test_o_mes_do_inversor_trava_no_dia_10_do_seguinte():
    """Levi, 08/12/2026: "Trava no dia 10". Novembro corrigido no BD em dezembro: até o dia 9 regrava, do 10 em diante
    fica como está no banco; o mês nunca gravado vai uma vez; a linha do `meses` do travado é a gravada."""
    from datetime import date
    nov, dez = "nexus_geracao_inversor_2026_11", "nexus_geracao_inversor_2026_12"
    assert not geracao.mes_travado(nov, date(2026, 12, 9)) and geracao.mes_travado(nov, date(2026, 12, 10))
    assert geracao.mes_travado(dez, date(2027, 1, 10)) and not geracao.mes_travado(dez, date(2027, 1, 9))
    por_mes = {nov: [["a", 1]], dez: [["b", 2]]}
    gravados = [dict(zip(geracao.CAB_MESES, l)) for l in geracao.linhas_meses(por_mes, [], sorted(por_mes), "t0")]
    gravados = [{k: (str(v) if k in ("mes", "linhas") else v) for k, v in g.items()} for g in gravados]  # o banco
    corrigido = {nov: [["a", 9]], dez: [["b", 3]]}
    assert geracao.meses_que_mudaram(corrigido, gravados, date(2026, 12, 9)) == [nov, dez]
    assert geracao.meses_que_mudaram(corrigido, gravados, date(2026, 12, 10)) == [dez]
    linhas = geracao.linhas_meses(corrigido, gravados, [dez], "t1", date(2026, 12, 10))
    assert linhas[0] == [nov, 202611, 1, geracao.sha_linhas([["a", 1]]), "t0"]      # a gravada, não a corrigida
    assert linhas[1][4] == "t1"
    # o BD que não traz mais novembro não tira a linha dele do `meses`
    assert [l[0] for l in geracao.linhas_meses({dez: [["b", 3]]}, gravados, [dez], "t1", date(2026, 12, 10))] == [nov, dez]
    # nunca gravado e já travado: vai uma vez
    assert geracao.meses_que_mudaram({nov: [["a", 1]]}, [], date(2027, 3, 1)) == [nov]
