"""As metas de PR da Thopen pela aba Dados Mensais da BD Thopen (04/12/2026, Levi: "Thopen algumas usinas sem metas.
Porém Thopen a meta tem uma aba própria de metas no BD_Thopen", "Dados Mensais").

Tudo com dados inventados (usinas, nomes e números fictícios):
- `relatorios_emitidos.usina_do_nome`: a régua que o pacote dos relatórios emitidos e as metas usam (o nome de uma usina
  só, o nome que é de duas usinas do cadastro, as partes de uma usina);
- `contratos_tela._metas_pr_bd`: a Dados Mensais vence a Dados Mensais 2026, que só preenche o mês que faltou; o nome de
  duas usinas dá o mesmo PR às duas com a potência conferida; as partes somam pela meta; cada BD vale para o cliente dela.
"""
from nexus.comando import relatorios_emitidos as RE
from nexus.torres.comando import contratos_tela as CT

USINAS = {
    1: {"nome": "Morro Alto 1", "potencia_real": 2.0},
    2: {"nome": "Solar Beta 1", "potencia_real": 2.5, "potencia_contratual": 2.5},
    3: {"nome": "Solar Beta 2", "potencia_real": 2.5, "potencia_contratual": 2.5},
    4: {"nome": "Vale Verde", "potencia_real": 3.0},
    5: {"nome": "Rio Claro", "potencia_real": 1.0},
}
DE_PARA = [
    {"usina_id": 2, "chave_externa": "Solar Beta", "sistema": "BD"},
    {"usina_id": 3, "chave_externa": "Solar Beta", "sistema": "BD"},
]


class _Nomes:
    """A régua do Nexus de mentira: só o nome exato do cadastro liga (o de-para dos sistemas de nome fica de fora)."""

    def __init__(self, usinas=USINAS):
        self.b = type("Cad", (), {"por_id": usinas, "de_para": DE_PARA})()

    def usina(self, nome):
        achou = [u for u, x in self.b.por_id.items() if x["nome"] == nome]
        return (achou[0], "nome") if len(achou) == 1 else (None, None)


def test_a_regua_liga_o_nome_divide_e_junta():
    n = _Nomes()
    assert RE.usina_do_nome("Rio Claro", USINAS, DE_PARA, n) == (5, "nome")
    assert RE.usina_do_nome("Morro Alto", USINAS, DE_PARA, n) == (1, "nome no cliente")       # o "1" do cadastro
    assert RE.usina_do_nome("Solar Beta", USINAS, DE_PARA, n) == ((2, 3), RE.DIVIDIDA)       # o de-para diz: as duas
    assert RE.usina_do_nome("Vale Verde II", USINAS, DE_PARA, n) == (4, RE.PARTE)             # romano vira número
    assert RE.usina_do_nome("Serra Azul", USINAS, DE_PARA, n) == (None, None)
    # a potência: a soma das usinas, pela real ou pela contratual, em até 3%
    assert RE.potencia_bate(5000, (2, 3), USINAS) and RE.potencia_bate(5140, (2, 3), USINAS)
    assert not RE.potencia_bate(5200, (2, 3), USINAS) and not RE.potencia_bate(None, (2, 3), USINAS)


def _bd(monkeypatch, abas):
    from nexus.campo import visao
    monkeypatch.setattr(visao, "_livro", lambda livro, aba: abas[(livro, aba)])


def _dm(nome, mes, pr, meta=None):
    return {"Usina": nome, "Mês": f"{mes}-01", "PR Previsto 1° Ano (%)": pr, "Meta (kWh)": meta}


def _d26(nome, mes, pr):
    return {"Usina": nome, "Mês": f"{mes}-01", "PR (2026)": pr, "Meta (2026)": None}


GERAIS = [{"Usina": "Solar Beta", "Potência (MWp)": 5.0}, {"Usina": "Vale Verde I", "Potência (MWp)": 2.0},
          {"Usina": "Vale Verde II", "Potência (MWp)": 1.0}]


def test_a_thopen_pela_dados_mensais(monkeypatch):
    _bd(monkeypatch, {
        ("bd_thopen", "Dados Mensais"): [
            _dm("Rio Claro", "2026-01", 0.80), _dm("Morro Alto", "2026-01", 0.78), _dm("Solar Beta", "2026-01", 0.83),
            _dm("Vale Verde I", "2026-01", 0.80, 200000), _dm("Vale Verde II", "2026-01", 0.75, 90000),
            _dm("Vale Verde I", "2026-02", 0.81, 210000),                                 # fev sem a parte II
        ],
        ("bd_thopen", "Dados Mensais 2026"): [_d26("Rio Claro", "2026-01", 0.70), _d26("Rio Claro", "2026-02", 0.79)],
        ("bd_thopen", "Dados Gerais Usinas"): GERAIS,
        ("bd_performance", "Info Mensal"): [_dm("Rio Claro", "2026-03", 0.77)],
    })
    out = CT._metas_pr_bd(set(USINAS), _Nomes(), "Thopen")
    assert out[5] == {"2026-01": 80.0, "2026-02": 79.0, "2026-03": 77.0}   # a Dados Mensais vence; a 2026 e a BD Performance preenchem
    assert out[1] == {"2026-01": 78.0}
    assert out[2] == out[3] == {"2026-01": 83.0}                            # o mesmo PR nas duas
    # as partes: PR = (200.000 + 90.000) ÷ (200.000 ÷ 0,80 + 90.000 ÷ 0,75) = 78,4%; fev, sem a parte II, fica sem meta
    assert out[4] == {"2026-01": round(290000 / (200000 / 0.80 + 90000 / 0.75) * 100, 1)}


def test_sem_a_potencia_nao_divide_nem_junta(monkeypatch):
    _bd(monkeypatch, {
        ("bd_thopen", "Dados Mensais"): [_dm("Solar Beta", "2026-01", 0.83), _dm("Vale Verde I", "2026-01", 0.80, 200000),
                                         _dm("Vale Verde II", "2026-01", 0.75, 90000)],
        ("bd_thopen", "Dados Mensais 2026"): [],
        ("bd_thopen", "Dados Gerais Usinas"): [{"Usina": "Solar Beta", "Potência (MWp)": 9.0},
                                               {"Usina": "Vale Verde I", "Potência (MWp)": 2.0}],   # a II sem potência
        ("bd_performance", "Info Mensal"): [],
    })
    assert CT._metas_pr_bd(set(USINAS), _Nomes(), "Thopen") == {}


def test_cada_bd_vale_para_o_cliente_dela(monkeypatch):
    """A régua só na BD Thopen e só para a Thopen: na BD Performance (de vários clientes) e para outro cliente, só o nome
    que é de uma usina. Caso: com a régua, a "Linhares" de outro cliente caía na Linhares 1 da Thopen (04/12/2026)."""
    _bd(monkeypatch, {
        ("bd_thopen", "Dados Mensais"): [_dm("Morro Alto", "2026-01", 0.78)],
        ("bd_thopen", "Dados Mensais 2026"): [_d26("Morro Alto", "2026-01", 0.78), _d26("Rio Claro", "2026-01", 0.80)],
        ("bd_thopen", "Dados Gerais Usinas"): GERAIS,
        ("bd_performance", "Info Mensal"): [_dm("Morro Alto", "2026-02", 0.70)],
    })
    thopen = CT._metas_pr_bd(set(USINAS), _Nomes(), "Thopen")
    assert thopen[1] == {"2026-01": 78.0}                                   # o "Morro Alto" da BD Performance não liga
    outro = CT._metas_pr_bd(set(USINAS), _Nomes(), "Solar Alfa")
    assert 1 not in outro and outro[5] == {"2026-01": 80.0}                 # para outro cliente, só o nome exato
