"""O Andamento do inventário (21/12/2026): a situação da auditoria do mês por almoxarifado, por usina e por cliente. A conta
é uma só (`nexus/pcm/inventario/andamento.py`) para o Andamento do PCM, o selo do Por almoxarifado e a tela do supervisor."""
from datetime import datetime, timezone

from nexus.pcm.inventario import andamento as AN

DEZ = (2026, 12)


def _c(almox, dia, estado, recontagem_de="", cid=None):
    return {"contagem_id": cid or f"c-{almox}-{dia}-{estado}", "id_almox": almox, "contada_em": f"{dia}T12:00:00+00:00",
            "estado": estado, "recontagem_de": recontagem_de}


def test_auditada_e_a_contagem_inteira_do_mes_gravada():
    r = AN.por_almoxarifado([_c("10", "2026-12-05", "gravada"), _c("11", "2026-12-06", "concluida"),
                             _c("12", "2026-12-07", "gravada_com_conflitos")], [], DEZ)
    assert {a: o["situacao"] for a, o in r.items()} == {"10": "auditada", "11": "auditada", "12": "auditada"}
    assert r["10"]["ultima"].strftime("%d/%m/%Y") == "05/12/2026" and not r["10"]["recontagem"]


def test_a_recusada_inteira_do_mes_conta_como_auditada_com_a_marca():
    """A regra do PCM: o técnico foi lá e contou; a recontagem fica como pendência à parte."""
    r = AN.por_almoxarifado([_c("10", "2026-12-05", "recontagem_pedida")], [], DEZ)
    assert r["10"]["situacao"] == "auditada" and r["10"]["recontagem"]
    # com uma gravada no mesmo mês, a marca sai
    r = AN.por_almoxarifado([_c("10", "2026-12-05", "recontagem_pedida"), _c("10", "2026-12-09", "gravada")], [], DEZ)
    assert r["10"]["situacao"] == "auditada" and not r["10"]["recontagem"]


def test_em_andamento_enquanto_o_pcm_revisa_ou_grava():
    for estado in ("nova", "revisada", "gravando"):
        assert AN.por_almoxarifado([_c("10", "2026-12-05", estado)], [], DEZ)["10"]["situacao"] == "andamento"


def test_a_refazer_quando_a_ultima_e_de_outro_mes():
    r = AN.por_almoxarifado([_c("10", "2026-11-20", "gravada")], [], DEZ)
    assert r["10"]["situacao"] == "refazer" and r["10"]["ultima"].month == 11


def test_a_substituida_a_cancelada_e_a_recontagem_de_pecas_nao_auditam():
    r = AN.por_almoxarifado([_c("10", "2026-12-05", "substituida"), _c("11", "2026-12-05", "cancelada"),
                             _c("12", "2026-12-05", "gravada", recontagem_de="c-velha")], [], DEZ)
    assert r == {}                      # nenhum dos três tem contagem que valha: seguem "nunca"


def test_o_mes_e_o_de_brasilia():
    """A contagem das 22h do dia 30/11 em Brasília é 01h de 01/12 em UTC: é de novembro."""
    c = {"contagem_id": "x", "id_almox": "10", "contada_em": "2026-12-01T01:00:00+00:00", "estado": "gravada", "recontagem_de": ""}
    assert AN.por_almoxarifado([c], [], DEZ)["10"]["situacao"] == "refazer"
    assert AN.por_almoxarifado([c], [], (2026, 11))["10"]["situacao"] == "auditada"
    assert AN.mes_de(datetime(2026, 12, 1, 1, 0, tzinfo=timezone.utc)) == (2026, 11)


def test_o_evento_do_livro_tira_o_nunca_de_quem_saiu_da_janela_do_app():
    ev = [{"tipo": "peca_gravada", "id_almoxarifado": "10", "quando": "2026-08-10T12:00:00+00:00"},
          {"tipo": "aprovada", "id_almoxarifado": "11", "quando": "2026-08-10T12:00:00+00:00"}]
    r = AN.por_almoxarifado([], ev, DEZ)
    assert r["10"]["situacao"] == "refazer" and "11" not in r


def test_o_almoxarifado_de_teste_fica_de_fora():
    assert AN.por_almoxarifado([_c("99", "2026-12-05", "gravada")], [], DEZ, teste=("99",)) == {}


USINAS = {1: {"id": 1, "nome": "Usina A", "cliente": "Cliente X", "local": "Cliente X - Usina A"},
          2: {"id": 2, "nome": "Usina B", "cliente": "Cliente X", "local": "Cliente X - Usina B"},
          3: {"id": 3, "nome": "Usina C", "cliente": "Cliente Y", "local": "Cliente Y - Usina C"},
          4: {"id": 4, "nome": "Usina D", "cliente": "Cliente Y", "local": "Cliente Y - Usina D"},
          5: {"id": 5, "nome": "Usina E", "cliente": "", "local": "Cliente Z - Usina E"}}


def _linhas():
    do_almox = AN.por_almoxarifado([_c("10", "2026-12-05", "gravada"), _c("20", "2026-12-06", "gravada"),
                                    _c("21", "2026-11-06", "gravada")], [], DEZ)
    marcadas = {3: {"situacao": "compartilha", "usina_dona": "Cliente Y - Usina D"}, 5: {"situacao": "proprio"}}
    return AN.por_usina(USINAS, marcadas, {1: {"10": "Almox A"}, 2: {"20": "Almox B1", "21": "Almox B2"}}, do_almox)


def test_por_usina_vale_a_pior_e_quem_fica_fora_da_conta():
    por = {x["nome"]: x for x in _linhas()}
    assert por["Usina A"]["situacao"] == "auditada" and por["Usina A"]["ultima"] == "05/12/2026"
    assert por["Usina B"]["situacao"] == "refazer"          # dois almoxarifados: só auditada com os dois
    assert por["Usina C"]["situacao"] == "fora" and "guarda no de" in por["Usina C"]["nota"]
    assert por["Usina D"]["situacao"] == "fora" and "falta marcar" in por["Usina D"]["nota"]     # sem almoxarifado nem marcação
    assert por["Usina E"]["situacao"] == "nunca"            # marcada "próprio" e sem almoxarifado ligado: tem o que contar
    assert por["Usina E"]["cliente"] == "Cliente Z"         # sem cliente no cadastro, o 1º nó do local no Fracttal


def test_as_contas_e_a_barra_por_cliente():
    ls = _linhas()
    c = AN.contas(ls)
    assert (c["total"], c["auditada"], c["refazer"], c["nunca"], c["fora"], c["pct"]) == (3, 1, 1, 1, 2, 33)
    por = {g["cliente"]: g for g in AN.por_cliente(ls)}
    assert (por["Cliente X"]["auditada"], por["Cliente X"]["total"], por["Cliente X"]["pct"]) == (1, 2, 50)
    assert por["Cliente Y"]["total"] == 0 and por["Cliente Y"]["pct"] is None        # só usina fora da conta: "–", não 0%
    assert AN.contas([])["pct"] is None


def test_o_mes_a_mes_e_o_recorte_por_usina():
    assert AN.meses_ate((2026, 1)) == [(2025, 11), (2025, 12), (2026, 1)]
    ids = {1: "auditada", 2: "refazer", 3: "fora", 4: "nunca"}
    assert AN.pct_do_mes(ids) == 33 and AN.pct_do_mes(ids, {1, 3}) == 100 and AN.pct_do_mes(ids, {3}) is None


# ── a revisão de 22/12/2026 ─────────────────────────────────────────────────────────────────────────────────────────────

def test_o_meio_por_cento_arredonda_para_cima_como_na_pagina():
    ids = {i: "auditada" if i <= 3 else "nunca" for i in range(1, 25)}             # 3 de 24 = 12,5%
    assert AN.pct_do_mes(ids) == 13 and AN.contas([{"situacao": s} for s in ids.values()])["pct"] == 13


def test_a_marca_de_recontagem_sai_quando_ele_reconta():
    """A contagem inteira mais nova que a recusada tira a marca, mesmo sem o PCM ter gravado (o que falta passou a ser do PCM); a
    mais velha não tira."""
    r = AN.por_almoxarifado([_c("10", "2026-12-05", "recontagem_pedida"), _c("10", "2026-12-09", "nova")], [], DEZ)
    assert not r["10"]["recontagem"]
    r = AN.por_almoxarifado([_c("10", "2026-12-09", "recontagem_pedida"), _c("10", "2026-12-05", "nova")], [], DEZ)
    assert r["10"]["recontagem"]


def test_a_leitura_pela_metade_nao_vira_numero(app, monkeypatch):
    """Sem o saldo do App toda usina "Próprio" virava "Nunca auditada" (com a cobrança pronta para o técnico); sem as marcações o
    % subia sozinho. A leitura pela metade não vale: fica a cópia boa de antes, e sem nenhuma a tela diz o que faltou."""
    from nexus.campo import visao
    inteira = {"almox_lido": True, "marcacoes_lidas": True, "contas": {"pct": 40}}
    try:
        for falta, frase in (("almox_lido", "O saldo do Fracttal"), ("marcacoes_lidas", "As marcações de Usinas")):
            visao.limpar()
            monkeypatch.setattr(AN, "montar", lambda cfg, f=falta: dict(inteira, **{f: False}))
            d, erro = AN.lido(app.config)
            assert d is None and erro.startswith(frase), falta
        visao.limpar()
        monkeypatch.setattr(AN, "montar", lambda cfg: inteira)
        assert AN.lido(app.config) == (inteira, "")
        monkeypatch.setattr(AN, "montar", lambda cfg: dict(inteira, almox_lido=False, contas={"pct": 2}))
        assert AN.lido(app.config)[0]["contas"]["pct"] == 40           # a cópia boa segue
    finally:
        visao.limpar()
