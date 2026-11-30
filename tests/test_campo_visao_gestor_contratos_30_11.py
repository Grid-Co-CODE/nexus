"""O quadro Contratos da Visão do gestor (30/11/2026), puro. Levi: "E cadê a parte de contratos aí também? [...] Pesquise
em comando contratos". Um cartão por cliente das usinas do filtro, lido do Comando › Contratos como a tela dele entrega
(`edicao.visao` sobre a carga e as mudanças, o mesmo caminho da Visão gerencial): os entregáveis e as medições do mês
(e as atrasadas de antes), as recorrências do calendário, os adicionais aprovados sem NF e o aniversário.

Clientes, obrigações, adicionais e pastas INVENTADOS (o repositório é público: nada de contrato real aqui)."""
from collections import Counter
from datetime import date

from nexus.campo import visao_gestor as G
from nexus.contratos import edicao as E

HOJE = date(2026, 11, 27)          # uma sexta
ENT, BM = "Entregável ao cliente (RMO, relatório)", "Medição / faturamento (BM)"


def _contrato(cliente, inicio="2025-01-10", fim="2028-03-31", pasta=""):
    return {"cliente": cliente, "gestor": "", "recortes": [], "usinas": [], "inicio": inicio, "fim": fim, "pasta": pasta}


def _obr(cliente, descricao, vencimento, status="Não iniciado", tipo=ENT, entrega=None, alerta_dias=None):
    return {"cliente": cliente, "tipo": tipo, "descricao": descricao, "vencimento": vencimento, "status": status,
            "entrega": entrega, "alerta_dias": alerta_dias}


def _adic(cliente, servico, resposta, nf="", faturamento=None, memoria="2026-10-25"):
    return {"cliente": cliente, "servico": servico, "execucao": "2026-10-20", "memoria": memoria,
            "resposta": resposta, "nf": nf, "faturamento": faturamento}


def _inclui(item_tipo, iid, cliente, quando, **depois):
    """Uma mudança já decifrada do livro (`edicao.abrir`): a inclusão de uma recorrência ou de um check de entregue."""
    return {"item_tipo": item_tipo, "item_id": iid, "evento": "inclusao", "quando_txt": quando, "edicao_id": "e" + iid,
            "cliente": cliente, "hmac": "", "quem": {"nome": "Pessoa Teste"}, "depois": depois}


def _visao(contratos, obrigacoes=(), adicionais=(), mudancas=(), hoje=HOJE):
    base = E.carga({"contratos": list(contratos), "obrigacoes": list(obrigacoes), "adicionais": list(adicionais),
                    "parametros": {"alerta_padrao": 7}}, None)
    return E.visao(base, E.aplicar(base, list(mudancas)), hoje, [], None, False)


def _cartao(r, cliente):
    return next(c for c in r["cartoes"] if c["cliente"] == cliente)


def test_entregavel_a_vencer_atrasado_e_entregue():
    a = "Cliente Alfa"
    dados = _visao([_contrato(a)], [
        _obr(a, "Relatório de manutenção (outubro)", "2026-11-05", "Entregue", entrega="2026-11-04"),
        _obr(a, "Relatório de geração", "2026-11-10", "Entregue", entrega="2026-11-12"),
        _obr(a, "BM de outubro", "2026-11-25", "Em andamento", tipo=BM),
        _obr(a, "BM de setembro", "2026-10-20", tipo=BM),                         # atrasada de antes: entra
        _obr(a, "Relatório de performance (novembro)", "2026-12-02"),             # mês que vem, dentro dos 7 dias
        _obr(a, "Relatório anual", "2026-11-30", alerta_dias=1),                  # do mês, fora da antecedência da linha
        _obr(a, "Relatório de usina (dezembro)", "2026-12-03", alerta_dias=2),    # mês que vem, 6 dias: entra e conta
        _obr(a, "Relatório semestral", "2026-12-07", alerta_dias=15),             # 10 dias: âmbar pela linha, não conta
        # fora: o mês que vem além da antecedência, o que não é entregável nem medição, o cancelado, o entregue de antes
        _obr(a, "Relatório de dezembro", "2026-12-20"),
        _obr(a, "Reunião mensal", "2026-11-26", tipo="Reunião periódica com cliente"),
        _obr(a, "Relatório cancelado", "2026-11-10", "Cancelado / não se aplica"),
        _obr(a, "Relatório de setembro", "2026-10-05", "Entregue", entrega="2026-10-03")])
    r = G.contratos(dados, {a}, HOJE)
    c = _cartao(r, a)
    assert not c["sem_contrato_lido"]
    # a cor é o semáforo da planilha (a antecedência de cada linha); o número do alto é a régua do Levi, "a vencer em 7
    # dias": a cor e a conta podem divergir (o semestral é âmbar a 10 dias e não conta; o anual é neutro a 3 e conta)
    assert [(i["o_que"], i["quando"], i["situacao"], i["cor"]) for i in c["itens"]] == [
        ("BM de setembro", "venceu 20/10", "atrasado 38 dias", "critico"),
        ("BM de outubro", "venceu 25/11", "atrasado 2 dias", "critico"),
        ("Relatório de performance (novembro)", "até 02/12", "a vencer em 5 dias", "alerta"),
        ("Relatório semestral", "até 07/12", "a vencer em 10 dias", "alerta"),
        ("Relatório anual", "até 30/11", "a vencer em 3 dias", "neutro"),
        ("Relatório de usina (dezembro)", "até 03/12", "a vencer em 6 dias", "neutro"),
        ("Relatório de manutenção (outubro)", "entregue 04/11", "entregue", "ok"),
        ("Relatório de geração", "entregue 12/11 · com atraso", "entregue", "ok")]
    ate_7 = [i for i in c["itens"] if i["situacao"].startswith("a vencer em ")
             and int(i["situacao"].split()[3]) <= G.A_VENCER_DIAS]
    assert r["pronto"] and (r["atrasados"], r["a_vencer_7"]) == (2, 3) == (2, len(ate_7))


def test_sem_vencimento_e_sem_data():
    a = "Cliente Alfa"
    dados = _visao([_contrato(a)], [_obr(a, "BM de novembro", None, "A levantar", tipo=BM),
                                    _obr(a, "Reunião de abertura", None, tipo="Reunião periódica com cliente")])
    r = G.contratos(dados, {a}, HOJE)
    assert [(i["o_que"], i["quando"], i["situacao"], i["cor"]) for i in _cartao(r, a)["itens"]] == [
        ("BM de novembro", "sem data na planilha", "sem data", "neutro")]
    assert (r["atrasados"], r["a_vencer_7"]) == (0, 0)                    # sem data não é atraso nem "a vencer"


def test_adicionais_aprovados_sem_nf():
    a, b, g = "Cliente Alfa", "Cliente Beta", "Cliente Gama"
    dados = _visao([_contrato(a), _contrato(b), _contrato(g)], adicionais=[
        _adic(a, "Lavagem extra", "Aprovado"),
        _adic(a, "Troca de string box", "Aprovado parcial"),
        _adic(a, "Poda fora do escopo", "Aprovado", nf="NF 123"),             # com a NF: já cobrado
        _adic(a, "Limpeza de canaleta", "Aprovado", faturamento="2026-11-10"),  # faturado: já cobrado
        _adic(a, "Roçada avulsa", "Pendente"),
        _adic(a, "Pintura", "Reprovado"),
        # a resposta diz aprovado, mas a memória não foi enviada: a situação do Contratos é "Memória atrasada", não NF
        _adic(a, "Troca de cabo", "Aprovado", memoria=None),
        _adic(b, "Lavagem extra", "Aprovado"),
        _adic(g, "Roçada avulsa", "Aprovado", nf="NF 9")])
    r = G.contratos(dados, {a, b, g}, HOJE)
    assert r["adicionais_sem_nf"] == 3 and r["atrasados"] == 0           # o adicional não tem prazo: não é atraso
    assert _cartao(r, a)["itens"] == [{"o_que": "Adicionais", "quando": "2 aprovados sem NF", "situacao": "cobrar a NF",
                                       "cor": "alerta", "tipo": "adicionais"}]
    assert _cartao(r, b)["itens"][-1]["quando"] == "1 aprovado sem NF"
    assert _cartao(r, g)["itens"] == []                                   # tudo com NF: a linha não aparece


def test_aniversario_em_60_dias():
    dados = _visao([_contrato("Cliente Alfa", inicio="2025-01-10"),        # 10/01/2027: 44 dias
                    _contrato("Cliente Beta", inicio="2025-01-26"),        # 26/01/2027: 60 dias, entra
                    _contrato("Cliente Gama", inicio="2024-03-01"),        # 01/03/2027: 94 dias, fora
                    _contrato("Cliente Delta", inicio=None, fim=None),     # sem início da vigência: sem aniversário
                    _contrato("Cliente Épsilon", inicio="2025-11-27")])    # hoje: conta
    r = G.contratos(dados, {"Cliente Alfa", "Cliente Beta", "Cliente Gama", "Cliente Delta", "Cliente Épsilon"}, HOJE)
    assert {c["cliente"]: c["aniversario_em"] for c in r["cartoes"]} == {
        "Cliente Alfa": 44, "Cliente Beta": 60, "Cliente Gama": 94, "Cliente Delta": None, "Cliente Épsilon": 0}
    assert r["aniversarios_60"] == 3
    assert _cartao(r, "Cliente Alfa")["vigencia_ate"] == "03/2028" and _cartao(r, "Cliente Delta")["vigencia_ate"] is None


def test_cliente_sem_contrato_lido_aparece_assim():
    # a ligação é a da Visão gerencial e da aba Indicadores (`gerencial.chave_cliente`: sem acento, sem caixa, romano em
    # número): "SOL NASCENTE 2" do cadastro liga a "Sol Nascente II" do Contratos. O "Cliente Ômega" não tem contrato
    # nenhum no Contratos: o cartão diz "sem contrato lido", no fim, e não some
    dados = _visao([_contrato("Solar Fictícia"), _contrato("Sol Nascente II")],
                   [_obr("Solar Fictícia", "BM de outubro", "2026-11-20", tipo=BM)])
    r = G.contratos(dados, Counter({"Cliente Ômega": 12, "SOL NASCENTE 2": 2}), HOJE)
    assert [c["cliente"] for c in r["cartoes"]] == ["Sol Nascente II", "Cliente Ômega"]
    assert _cartao(r, "Sol Nascente II")["n_usinas"] == 2 and not _cartao(r, "Sol Nascente II")["sem_contrato_lido"]
    assert _cartao(r, "Cliente Ômega") == {"cliente": "Cliente Ômega", "n_usinas": 12, "vigencia_ate": None,
                                          "aniversario_em": None, "url_contrato": None, "url_pasta": None, "itens": [],
                                          "sem_contrato_lido": True}
    assert r["atrasados"] == 0          # o BM atrasado da "Solar Fictícia" não é de um cliente do filtro: não se soma


def test_so_os_clientes_do_filtro():
    a, b = "Cliente Alfa", "Cliente Beta"
    dados = _visao([_contrato(a), _contrato(b), _contrato("Cliente Gama")],
                   [_obr(a, "BM de outubro", "2026-11-20", tipo=BM), _obr(b, "BM de outubro", "2026-11-20", tipo=BM),
                    _obr(b, "BM de setembro", "2026-10-20", tipo=BM)],
                   [_adic(b, "Lavagem extra", "Aprovado")])
    r = G.contratos(dados, {a}, HOJE)
    assert [c["cliente"] for c in r["cartoes"]] == [a]
    assert (r["atrasados"], r["adicionais_sem_nf"]) == (1, 0)
    assert r["cartoes"][0]["n_usinas"] is None                 # um set não diz quantas usinas: não se inventa
    # duas grafias do cadastro do mesmo cliente do Contratos: um cartão, as usinas somadas
    r = G.contratos(dados, {"Cliente Alfa": 3, "CLIENTE ALFA": 1}, HOJE)
    assert [(c["cliente"], c["n_usinas"]) for c in r["cartoes"]] == [(a, 4)]


def test_recorrencia_do_calendario_entra_no_mes():
    hoje, a = date(2026, 11, 30), "Cliente Alfa"
    mud = [
        # 5º dia útil (Finados em 02/11): 09/11 entregue; 07/12 a vencer em 7 dias; 07/10 é de um mês anterior e de antes
        # de a recorrência entrar no calendário (18/11): não há prova nem de entrega nem de falta, então não vira atraso
        _inclui("recorrencia", "r1", a, "18/11/2026 às 10:00", nome="Relatório de manutenção", tipo=ENT,
                frequencia="mensal", dia_util=5),
        _inclui("entrega", "n1", a, "20/11/2026 às 15:00", recorrencia_id="r1", data="2026-11-09"),
        # no calendário desde 01/10: o 10/10 sem o check é atrasado; 10/11 entregue; 10/12 fora da antecedência
        _inclui("recorrencia", "r2", a, "01/10/2026 às 09:00", nome="BM mensal", tipo=BM, frequencia="mensal", dia_mes=10),
        _inclui("entrega", "n2", a, "11/11/2026 às 08:00", recorrencia_id="r2", data="2026-11-10"),
        # do mês corrente, mesmo antes de entrar no calendário: o calendário do Contratos pinta de vermelho
        _inclui("recorrencia", "r3", a, "18/11/2026 às 10:00", nome="Relatório trimestral", tipo=ENT,
                frequencia="trimestral", mes_inicio=2, dia_mes=15),
        # vale a partir de dezembro; o 6º dia útil de dezembro é 08/12, a 8 dias: fora dos 7, não aparece
        _inclui("recorrencia", "r5", a, "18/11/2026 às 10:00", nome="Relatório de performance", tipo=ENT,
                frequencia="mensal", dia_util=6, inicio="2026-12-01"),
        # reunião não é entregável nem medição
        _inclui("recorrencia", "r4", a, "18/11/2026 às 10:00", nome="Reunião semanal", tipo="Reunião periódica com cliente",
                frequencia="semanal", dia_semana="segunda")]
    r = G.contratos(_visao([_contrato(a)], mudancas=mud, hoje=hoje), {a}, hoje)
    # o check de entregue guarda só o dia da ocorrência e a hora em que foi marcado: o cartão não chama a hora do clique
    # de data da entrega ("entregue 20/11" seria inventado); diz o dia previsto e quando foi marcado
    assert [(i["o_que"], i["quando"], i["situacao"], i["cor"]) for i in _cartao(r, a)["itens"]] == [
        ("BM mensal", "venceu 10/10 · dia 10", "atrasado 51 dias", "critico"),
        ("Relatório trimestral", "venceu 15/11 · dia 15", "atrasado 15 dias", "critico"),
        ("Relatório de manutenção", "até 07/12 · 5º dia útil", "a vencer em 7 dias", "alerta"),
        ("Relatório de manutenção", "previsto 09/11 · marcado em 20/11", "entregue", "ok"),
        ("BM mensal", "previsto 10/11 · marcado em 11/11", "entregue", "ok")]
    assert (r["atrasados"], r["a_vencer_7"]) == (2, 1)


def test_abrir_contrato_e_a_pasta():
    dados = _visao([_contrato("Cliente Alfa", pasta="https://exemplo.sharepoint.com/sites/Contratos/Alfa"),
                    _contrato("Cliente Beta", pasta="\\\\servidor\\contratos\\beta"),
                    _contrato("Cliente Gama", pasta="javascript:alert(1)"), _contrato("Cliente Delta")])
    r = G.contratos(dados, {"Cliente Alfa", "Cliente Beta", "Cliente Gama", "Cliente Delta"}, HOJE)
    alfa = _cartao(r, "Cliente Alfa")
    # o Comando › Contratos daquele cliente, na aba em que se marca a entrega (o endereço da própria tela: #/c/<cliente>/<aba>)
    assert alfa["url_contrato"] == "/t/comando/contratos#/c/Cliente%20Alfa/calendario"
    assert alfa["url_pasta"] == "https://exemplo.sharepoint.com/sites/Contratos/Alfa"
    # só a pasta do SharePoint vira link (a régua da tela do Contratos); o resto, nenhum botão
    assert [_cartao(r, x)["url_pasta"] for x in ("Cliente Beta", "Cliente Gama", "Cliente Delta")] == [None, None, None]


def test_contratos_fora_nao_e_pronto():
    r = G.contratos(None, {"Cliente Alfa"}, HOJE)
    assert r == {"pronto": False, "atrasados": None, "a_vencer_7": None, "adicionais_sem_nf": None,
                 "aniversarios_60": None, "cartoes": []}
