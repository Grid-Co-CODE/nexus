"""As normalizações da Ronda COS no banco (29/10/2026, Levi: "calcule a disponibilidade por lá usando o de-para como
referência"; o Nexus grava e a plataforma faz a régua da Thopen): a linha do fato (a usina pelo código do Fracttal, só
o de uma usina; o dia de Brasília; as proteções em código; nada de nome nem texto livre), o laço que grava com o banco
falso (as linhas de antes da memória ficam, as recusas) e o catálogo. Dados fictícios."""
from datetime import datetime, timedelta, timezone

import pytest
from pg_falso import ApiPGFalsa

from nexus.cos import andamento as AND
from nexus.cos import normalizacoes as NO
from nexus.cos import normalizacoes_banco as NB
from nexus.dados import catalogo, livros

AGORA = datetime(2026, 10, 29, 15, 22, tzinfo=timezone(timedelta(hours=-3)))
USINAS = [{"usina_id": 1, "codigo": "TSTE-AAA100", "excluido": ""},
          {"usina_id": 2, "codigo": "TSTE-BBB200", "excluido": ""},
          # o mesmo sufixo em dois clientes: o código sem o prefixo não liga (regra 4)
          {"usina_id": 3, "codigo": "TSTE-CCC300", "excluido": ""},
          {"usina_id": 4, "codigo": "OUTR-CCC300", "excluido": ""}]


def _n(registro, **kw):
    n = {"registro": registro, "os": "17001", "os_relacionadas": [], "os_aberta_por": "Fulana de Tal",
         "tecnico": "Beltrano Souza", "cliente": "THOPEN", "usina_codigo": "TSTE-AAA100", "usina": "Usina Teste 1",
         "equipamentos": [], "tipo_falha": "DESLIGAMENTO_USINA", "tipo_falha_rotulo": "Desligamento de usina",
         "severidade": "CRITICO", "estado": "NORMALIZADO", "normalizada": True,
         "inicio": "2026-10-27T09:00:00-03:00", "normalizado_em": "2026-10-27T10:30:00-03:00", "fora_min": 90,
         "hora_real": True, "fim_corrigido": False, "declarada_por": "pessoa", "geracao_parou": None,
         "protecoes": ["27ABC", "86"], "impacto": "texto livre do time", "detalhes": {"descricao": "relato"},
         "informe": {"resumo": "relato curto"}, "fora_do_escopo_oem": False, "mudou_em": "2026-10-27T10:31:00-03:00"}
    n.update(kw)
    return n


def _linha(n):
    return dict(zip(NB.CAB, NB.linha(n, NB.EQ.IndiceUsinas(USINAS))))


def test_a_linha_liga_a_usina_pelo_codigo_e_guarda_a_hora_da_volta():
    l = _linha(_n("r1"))
    assert (l["usina_id"], l["usina_ligada_por"], l["tipo_falha"], l["os"]) == (1, "código cheio", "DESLIGAMENTO_USINA",
                                                                                "17001")
    assert (l["inicio"], l["normalizado_em"], l["fora_min"]) == ("2026-10-27T09:00:00-03:00",
                                                                 "2026-10-27T10:30:00-03:00", 90)
    assert (l["data_id_inicio"], l["data_id_volta"], l["normalizada"], l["hora_real"]) == (20261027, 20261027, 1, 1)
    assert (l["protecoes"], l["geracao_parou"], l["equipamentos_codigos"], l["equipamentos_qtd"]) == ("27ABC;86", "",
                                                                                                    "", 0)


def test_o_dia_e_o_de_brasilia():
    # 02:30Z é o dia anterior em Brasília (regra 7)
    l = _linha(_n("r1", inicio="2026-10-28T02:30:00Z", normalizado_em="2026-10-28T04:00:00Z"))
    assert (l["data_id_inicio"], l["data_id_volta"]) == (20261027, 20261028)
    assert l["inicio"] == "2026-10-27T23:30:00-03:00"


def test_codigo_de_duas_usinas_ou_fora_do_cadastro_nao_liga():
    assert _linha(_n("r1", usina_codigo="CCC300"))["usina_id"] == ""
    sem = _linha(_n("r2", usina_codigo="TSTE-ZZZ900"))
    assert sem["usina_id"] == "" and sem["usina_ligada_por"] == "" and sem["usina_codigo"] == "TSTE-ZZZ900"


def test_comunicacao_com_e_sem_a_geracao_parada_e_os_equipamentos():
    l = _linha(_n("r1", tipo_falha="FALHA_COMUNICACAO", geracao_parou=True, protecoes=[],
                  equipamentos=[{"codigo": "TSTE-AAA100-CABN2", "nome": "Cabine 2"},
                                {"codigo": "tste-aaa100-cabn 3", "nome": "Cabine 3"}]))
    assert (l["geracao_parou"], l["protecoes"], l["equipamentos_codigos"], l["equipamentos_qtd"]) == (
        1, "", "TSTE-AAA100-CABN2;TSTE-AAA100-CABN3", 2)
    assert _linha(_n("r2", tipo_falha="FALHA_COMUNICACAO", geracao_parou=False))["geracao_parou"] == 0


def test_desfeita_e_sem_hora_real_ficam_marcadas():
    l = _linha(_n("r1", normalizada=False, hora_real=False, normalizado_em=None, fora_min=None))
    assert (l["normalizada"], l["hora_real"], l["normalizado_em"], l["data_id_volta"], l["fora_min"]) == (0, 0, "", "",
                                                                                                        "")


def test_protecao_so_em_codigo_curto_sem_repetir():
    assert NB.protecoes(["27abc", "86", "86", "78/81", "Religada remotamente as 15:43 com trip", ""]) == "27ABC;86;78/81"


def test_nenhum_nome_nem_texto_livre_no_fato():
    l = _linha(_n("r1"))
    valores = " ".join(str(v) for v in l.values())
    for proibido in ("Fulana", "Beltrano", "texto livre", "relato", "Usina Teste"):
        assert proibido not in valores
    assert not {"tecnico", "os_aberta_por", "impacto", "detalhes", "informe", "usina"} & set(NB.CAB)



def test_o_relato_ao_cliente_entra_e_o_texto_livre_continua_fora():
    """09/11/2026: o relato que a Ronda COS monta por regras (sem copiar as notas) vai ao fato, para o Comentário do dia
    na Plataforma; o texto livre do time (impacto, detalhes, informe) segue fora. Sem o relato (o Andamento de antes),
    a coluna fica vazia."""
    relato = "Usina desligada de 27/10 às 09:00 a 27/10 às 10:30 (1 h 30 min). A usina voltou a gerar em 27/10 às 10:30."
    continua = "Continuação: Usina desligada de 27/10 às 09:00 a 27/10 às 10:30."
    l = _linha(_n("r1", relato_cliente=relato, relato_continuacao=continua))
    assert l["relato_cliente"] == relato and l["relato_continuacao"] == continua
    assert "texto livre" not in " ".join(str(v) for v in l.values())
    assert _linha(_n("r2"))["relato_cliente"] == "" and _linha(_n("r2"))["relato_continuacao"] == ""

def test_fato_ordenado_pelo_registro_e_conta_as_ligadas():
    linhas, rel = NB.fato([_n("r2"), _n("r1", usina_codigo="TSTE-ZZZ900"), {"sem": "registro"}], USINAS)
    assert [l[0] for l in linhas] == ["r1", "r2"]
    assert rel == {"linhas": 2, "ligadas": 1, "sem_usina": ["TSTE-ZZZ900"]}


# ── o conjunto de usinas repartido (01/12/2026, Levi: "Faz o Nexus repartir o PHS100 pelas três") ──────────────────
CONJ = [{"usina_id": 8, "codigo": "THPN-PHS200", "excluido": ""}, {"usina_id": 9, "codigo": "THPN-PHS300", "excluido": ""},
        {"usina_id": 10, "codigo": "THPN-PHS400", "excluido": ""}]


def _conj(registro, equipamentos=(), **kw):
    return _n(registro, usina_codigo="THPN-PHS100", usina="Pharmas 2, 3 e 4",
              equipamentos=[{"codigo": c} for c in equipamentos], **kw)


def test_o_conjunto_parado_inteiro_vira_uma_linha_por_usina():
    linhas, rel = NB.fato([_conj("r9")], USINAS + CONJ)
    ls = [dict(zip(NB.CAB, l)) for l in linhas]
    assert [(l["registro"], l["usina_codigo"], l["usina_id"]) for l in ls] == [
        ("r9:THPN-PHS200", "THPN-PHS200", 8), ("r9:THPN-PHS300", "THPN-PHS300", 9), ("r9:THPN-PHS400", "THPN-PHS400", 10)]
    assert all(l["usina_ligada_por"] == "repartida do conjunto THPN-PHS100" and l["equipamentos_codigos"] == ""
               for l in ls)
    assert rel["ligadas"] == 3 and rel["sem_usina"] == []
    assert len({l[0] for l in linhas}) == len(linhas)              # a chave segue única: o publicar não recusa


def test_o_equipamento_vai_para_a_usina_do_numero_dele():
    linhas, _ = NB.fato([_conj("r9", ["THPN-PHS100-INVR2.3", "THPN-PHS100-CABN4"])], USINAS + CONJ)
    ls = {l["usina_codigo"]: l for l in (dict(zip(NB.CAB, x)) for x in linhas)}
    assert set(ls) == {"THPN-PHS200", "THPN-PHS400"}                # a Pharma 3 não tem nada parado
    assert ls["THPN-PHS200"]["equipamentos_codigos"] == "THPN-PHS200-INVR1.3"
    assert ls["THPN-PHS400"]["equipamentos_codigos"] == "THPN-PHS400-CABN1"


def test_o_equipamento_sem_o_numero_da_usina_e_de_todas():
    linhas, _ = NB.fato([_conj("r9", ["THPN-PHS100-ESTM1"])], USINAS + CONJ)
    assert sorted(dict(zip(NB.CAB, l))["equipamentos_codigos"] for l in linhas) == [
        "THPN-PHS200-ESTM1", "THPN-PHS300-ESTM1", "THPN-PHS400-ESTM1"]


def test_a_aberta_do_conjunto_tambem_e_repartida_e_o_comentario_sai_por_usina():
    foto = {"usinas": [{"codigo": "THPN-PHS100", "ocorrencias": [
        {"registro": "a1", "tipo": "Desligamento de usina", "inicio": "2026-11-19T14:00:00-03:00", "etapa": "Em campo"}]}]}
    ab, _ = NB.abertas(foto, [], [], USINAS + CONJ)
    assert [dict(zip(NB.CAB_ABERTA, l))["usina_id"] for l in ab] == [8, 9, 10]
    linhas, _ = NB.fato([_conj("r9", inicio="2026-11-05T06:34:00-03:00", normalizado_em="2026-11-05T10:35:00-03:00",
                               relato_cliente="Usina desligada de 05/11 às 06:34 a 05/11 às 10:35.")], USINAS + CONJ)
    com = NB.comentarios_do_dia(linhas, [], AGORA.replace(month=11, day=6), AGORA.replace(month=11, day=1))
    assert [(c[0], c[1], c[5]) for c in com] == [("THPN-PHS200", 8, "2026-11-05"), ("THPN-PHS300", 9, "2026-11-05"),
                                               ("THPN-PHS400", 10, "2026-11-05")]


def test_a_usina_que_ja_liga_nao_e_repartida():
    linhas, _ = NB.fato([_n("r1"), _conj("r9")], USINAS)          # sem as Pharmas no cadastro: nada liga, nada some
    assert {dict(zip(NB.CAB, l))["registro"] for l in linhas} == {"r1", "r9:THPN-PHS200", "r9:THPN-PHS300",
                                                                  "r9:THPN-PHS400"}
    assert all(dict(zip(NB.CAB, l))["usina_ligada_por"] == "" for l in linhas if ":" in l[0])


# ── o laço que grava ────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def banco(app):
    api = ApiPGFalsa()
    app.config.update(GRIDCO_DB_API="http://pg.falso", GRIDCO_SQL_TOKEN="token-de-teste")
    livros.publicar("cadastro_nexus", "cadastro", {"usinas": (("usina_id", "codigo", "excluido"),
                                                              [[u["usina_id"], u["codigo"], u["excluido"]]
                                                               for u in USINAS])},
                    base="http://pg.falso", token="token-de-teste", sessao=api)
    return api


def _leitura(itens, carregando=False):
    return AND.Leitura("", {"itens": itens, "carregando": carregando})


def test_grava_o_fato_e_a_atualizacao_e_mantem_o_que_a_memoria_nao_guarda(app, banco):
    antigo = dict(zip(NB.CAB, NB.linha(_n("r0", inicio="2026-09-20T09:00:00-03:00",
                                          normalizado_em="2026-09-20T11:00:00-03:00"), NB.EQ.IndiceUsinas(USINAS))))
    livros.publicar(NB.LIVRO, NB.NOME_LIVRO, {NB.ABA: (NB.CAB, [[antigo[c] for c in NB.CAB]])},
                    base="http://pg.falso", token="token-de-teste", sessao=banco)
    with app.app_context():
        rel = NB.publicar(app.config, banco, agora=AGORA, forcar=True,
                          leitura=_leitura([_n("r1"), _n("r2", usina_codigo="TSTE-BBB200")]))
    assert rel["gravado"] == {NB.ABA: 3, NB.ABA_ABERTAS: 0, NB.ABA_COMENTARIOS: 0, "atualizacao": 1}
    assert rel["antes_mantidas"] == 1
    assert [(r["registro"], r["usina_id"]) for r in banco.linhas(NB.LIVRO, NB.ABA)] == [("r0", 1), ("r1", 1), ("r2", 2)]
    a = banco.linhas(NB.LIVRO, "atualizacao")[0]
    assert (a["linhas_qtd"], a["desde"], a["ligadas_qtd"]) == (3, NO.inicio_da_guarda(AGORA).date().isoformat(), 3)


def test_a_mesma_normalizacao_que_muda_troca_a_linha(app, banco):
    with app.app_context():
        NB.publicar(app.config, banco, agora=AGORA, forcar=True, leitura=_leitura([_n("r1")]))
        NB.publicar(app.config, banco, agora=AGORA, forcar=True,
                    leitura=_leitura([_n("r1", normalizado_em="2026-10-27T11:00:00-03:00", fim_corrigido=True)]))
    gravadas = banco.linhas(NB.LIVRO, NB.ABA)
    assert len(gravadas) == 1 and gravadas[0]["normalizado_em"] == "2026-10-27T11:00:00-03:00"


def test_gravou_ha_menos_de_50_min_pula(app, banco, monkeypatch):
    monkeypatch.setattr(NB, "_ultima", lambda base, s: AGORA - timedelta(minutes=20))
    with app.app_context():
        assert "pulou" in NB.publicar(app.config, banco, agora=AGORA, leitura=_leitura([_n("r1")]))
    assert not banco.linhas(NB.LIVRO, NB.ABA)


def test_sem_token_ou_sem_cadastro_nao_grava(app, banco):
    app.config["GRIDCO_SQL_TOKEN"] = ""
    with app.app_context():
        assert "erro" in NB.publicar(app.config, banco, agora=AGORA, forcar=True, leitura=_leitura([_n("r1")]))
    app.config["GRIDCO_SQL_TOKEN"] = "token-de-teste"
    vazio = ApiPGFalsa()
    with app.app_context():
        assert "recusou" in NB.publicar(app.config, vazio, agora=AGORA, forcar=True, leitura=_leitura([_n("r1")]))
    assert not vazio.linhas(NB.LIVRO, NB.ABA)


def test_memoria_pela_metade_ou_velha_nao_grava(app, monkeypatch):
    monkeypatch.setattr(NO, "ler", lambda config, agora=None: _leitura([_n("r1")], carregando=True))
    leitura, motivo = NB.memoria_completa(app.config, AGORA, espera_s=0)
    assert leitura is None and "não terminou" in motivo
    monkeypatch.setattr(NO, "ler", lambda config, agora=None: AND.Leitura("", {"itens": [], "carregando": False},
                                                                           erro="o Andamento recusou", velha=True))
    leitura, motivo = NB.memoria_completa(app.config, AGORA, espera_s=0)
    assert leitura is None and "velha" in motivo


def test_sem_a_fonte_do_andamento_so_pula(app):
    with app.app_context():
        assert "pulou" in NB.publicar(app.config, ApiPGFalsa(), agora=AGORA)


def test_o_laco_nao_liga_desligado(app, monkeypatch):
    app.config["NEXUS_NORMALIZACOES_PUBLICAR"] = "0"
    monkeypatch.setitem(NB._LACO, "thread", None)
    NB.ligar(app)
    assert NB._LACO["thread"] is None


def test_catalogo_bate_com_o_modulo():
    f = catalogo.POR_ID["normalizacao"]
    assert f.conformado_em == f"{NB.LIVRO} · {NB.ABA}" and f.chave == NB.CHAVE and f.tipo == NB.TIPO
    assert f.grao == NB.GRAO and {(m.coluna, m.unidade, m.soma) for m in f.medidas} == set(NB.MEDIDAS)
    assert catalogo.LIVRO_POR_NOME[NB.LIVRO].abas == (NB.ABA, NB.ABA_ABERTAS, NB.ABA_COMENTARIOS, "atualizacao")
    c = catalogo.POR_ID["comentario_dia"]
    assert c.conformado_em == f"{NB.LIVRO} · {NB.ABA_COMENTARIOS}" and c.tipo == NB.TIPO_COMENTARIOS
    assert c.grao == NB.GRAO_COMENTARIOS and c.chave == ("usina_codigo", "data_id")
    a = catalogo.POR_ID["ocorrencia_aberta"]
    assert a.conformado_em == f"{NB.LIVRO} · {NB.ABA_ABERTAS}" and a.chave == NB.CHAVE and a.tipo == NB.TIPO_ABERTAS
    assert a.grao == NB.GRAO_ABERTAS and {(m.coluna, m.unidade, m.soma) for m in a.medidas} == set(NB.MEDIDAS_ABERTAS)


# ── o pedido do Atualizar do Dashboard Thopen (03/11/2026) ─────────────────────────────────────────────────────────────
BRT = timezone(timedelta(hours=-3))


def test_o_pedido_do_atualizar_so_vale_depois_da_ultima_gravacao():
    # Levi, 03/11/2026: "sinto falta do botão 'Atualizar' (...) fiz umas alterações nas normalizações e precisava trazer"
    ped = [{"pedido_em": "2026-11-03T15:40:00-03:00"}, {"pedido_em": "2026-11-03T15:10:00-03:00"}, {"pedido_em": "x"}]
    ultima = datetime(2026, 11, 3, 15, 29, tzinfo=BRT)
    assert NB.pedido_a_atender(ped, ultima, None) == datetime(2026, 11, 3, 15, 40, tzinfo=BRT)
    assert NB.pedido_a_atender(ped, datetime(2026, 11, 3, 15, 41, tzinfo=BRT), None) is None   # a volta da hora levou
    assert NB.pedido_a_atender(ped, ultima, datetime(2026, 11, 3, 15, 40, tzinfo=BRT)) is None  # já gravado
    assert NB.pedido_a_atender([{"pedido_em": ""}], ultima, None) is None and NB.pedido_a_atender([], None, None) is None


def test_o_pedido_le_o_livro_so_quando_a_versao_muda_e_respeita_o_intervalo(app, monkeypatch):
    for k in ("pedido_visto", "pedido_feito", "pedida_em"):
        monkeypatch.setitem(NB._LACO, k, None)
    versao, leituras = ["v1"], []
    monkeypatch.setattr(livros, "atualizado_em", lambda base, s, livro: versao[0] if livro == NB.PEDIDO_LIVRO else None)
    monkeypatch.setattr(livros, "ler", lambda base, s, livro, aba=None: leituras.append((livro, aba)) or [
        {"pedido_em": "2026-11-03T15:40:00-03:00"}])
    assert NB._pedido(app.config, None, 1000.0) is None and not leituras        # sem a fonte do Andamento (o PC): nada
    app.config.update(NEXUS_COS_ANDAMENTO_URL="http://andamento.teste", NEXUS_COS_ANDAMENTO_CHAVE="k")
    monkeypatch.setattr(NB, "_ultima", lambda base, s: datetime(2026, 11, 3, 15, 41, tzinfo=BRT))
    assert NB._pedido(app.config, None, 1000.0) is None and leituras == [(NB.PEDIDO_LIVRO, NB.PEDIDO_ABA)]
    assert NB._pedido(app.config, None, 1060.0) is None and len(leituras) == 1    # a mesma versão: não relê
    versao[0] = "v2"
    monkeypatch.setattr(NB, "_ultima", lambda base, s: datetime(2026, 11, 3, 15, 29, tzinfo=BRT))
    assert NB._pedido(app.config, None, 1120.0) == datetime(2026, 11, 3, 15, 40, tzinfo=BRT)
    NB._LACO["pedida_em"] = 1120.0
    versao[0] = "v3"
    assert NB._pedido(app.config, None, 1180.0) is None and len(leituras) == 2    # 2 min entre duas voltas pedidas
    c = catalogo.conhecida(NB.PEDIDO_LIVRO, NB.PEDIDO_ABA)
    assert c and c.papel == "controle"
    from nexus.dados import telas
    assert ("igual", NB.PEDIDO_LIVRO, "Dashboard Thopen (5080)") in telas.QUEM_GRAVA_ORIGEM


# ── as ocorrências ainda abertas (30/10/2026) ──────────────────────────────────────────────────────────────────────────
def _oc(registro, **kw):
    """Uma ocorrência aberta como a fotografia do Andamento manda (o tipo pelo rótulo, os nomes dos equipamentos)."""
    o = {"os": "16958", "registro": registro, "severidade": "Médio", "severidade_classe": "medio",
         "tipo_tarefa": "Corretiva", "tipo_falha": "Desligamento de inversor", "problema": "inv",
         "equipamentos": ["Inversor 2.7"], "falha": "Inversor sem gerar, relato do time", "impacto": "texto livre",
         "protecao": None, "abertura": "2026-07-12T08:00:00-03:00", "dias_aberta": 110, "etapa": "Aguardando peça",
         "aguardando": ["peça"], "ultima_nota": {"quando": "2026-10-29T10:00:00-03:00", "texto": "nota do time"}}
    o.update(kw)
    return o


def _foto(*por_usina):
    return {"usinas": [{"id": i, "codigo": cod, "nome": "Usina Teste", "ocorrencias": list(ocs)}
                       for i, (cod, ocs) in enumerate(por_usina)]}


def test_aberta_com_o_codigo_do_tipo_pelas_normalizacoes_e_a_usina_pelo_codigo():
    linhas, rel = NB.abertas(_foto(("TSTE-AAA100", [_oc("a1")])), [], [_n("r1", tipo_falha="DESLIGAMENTO_INVERSOR",
                                                                         tipo_falha_rotulo="Desligamento de inversor")],
                             USINAS)
    l = dict(zip(NB.CAB_ABERTA, linhas[0]))
    assert (l["registro"], l["os"], l["cliente"], l["usina_id"], l["usina_ligada_por"]) == ("a1", "16958", "THOPEN", 1,
                                                                                            "código cheio")
    assert (l["tipo_falha"], l["etapa"], l["dias_aberta_qtd"], l["inicio"], l["data_id_inicio"]) == (
        "DESLIGAMENTO_INVERSOR", "Aguardando peça", 110, "2026-07-12T08:00:00-03:00", 20260712)
    # sem a tag na fotografia nem na rota de 30 dias: a referência do que o COS cita ("Inversor 2.7"), sem o nome
    assert (l["equipamentos_codigos"], l["equipamentos_qtd"], l["equipamentos_de"]) == ("", 0, "")
    assert l["equipamentos_citados"] == "INV2.7"
    assert rel == {"abertas": 1, "abertas_ligadas": 1, "abertas_ja_normalizadas": 0,
                   "abertas_equipamentos_de": {"sem": 1}, "abertas_da_api": 0, "abertas_so_da_api": 0}


def test_aberta_completa_pela_rota_de_30_dias_e_o_rotulo_sem_normalizacao_vira_codigo():
    extra = {"registro": "a1", "ativos": ["tste-aaa100-invr2.7"], "tipo_falha_codigo": "INVERSOR_OFFLINE",
             "inicio": "2026-10-28T02:30:00Z", "protecoes": ["59C"]}
    l = dict(zip(NB.CAB_ABERTA, NB.abertas(_foto(("TSTE-AAA100", [_oc("a1", protecao="27")])), [extra], [],
                                           USINAS)[0][0]))
    assert (l["equipamentos_codigos"], l["equipamentos_de"], l["tipo_falha"]) == ("TSTE-AAA100-INVR2.7", "ocorrencias",
                                                                                  "INVERSOR_OFFLINE")
    # o início da falha é o da rota de 30 dias (o dia de Brasília), e as proteções das duas, sem repetir
    assert (l["inicio"], l["data_id_inicio"], l["protecoes"]) == ("2026-10-27T23:30:00-03:00", 20261027, "27;59C")
    # a tag da própria fotografia vence; o rótulo que nenhuma normalização trouxe vira código pelo texto
    l = dict(zip(NB.CAB_ABERTA, NB.abertas(_foto(("TSTE-AAA100", [_oc("a2", ativos=["TSTE-AAA100-CABN1"],
                                                                      tipo_falha="Desligamento de cabine")])),
                                           [], [], USINAS)[0][0]))
    assert (l["equipamentos_codigos"], l["equipamentos_de"], l["tipo_falha"]) == ("TSTE-AAA100-CABN1", "fotografia",
                                                                                  "DESLIGAMENTO_DE_CABINE")


def test_aberta_ja_normalizada_sai_e_a_sem_os_fica_sem_o_codigo_interno():
    foto = _foto(("TSTE-AAA100", [_oc("r1"), _oc("a2", os="R-abc123"), _oc("a2"), {"sem": "registro"}]),
                 ("TSTE-ZZZ900", [_oc("a3")]))
    linhas, rel = NB.abertas(foto, [], [_n("r1")], USINAS)
    assert [(l[0], l[1], l[4]) for l in linhas] == [("a2", "", 1), ("a3", "16958", "")]
    assert (rel["abertas"], rel["abertas_ligadas"], rel["abertas_ja_normalizadas"]) == (2, 1, 1)
    # a normalização desfeita reabre: a ocorrência aberta conta
    assert [l[0] for l in NB.abertas(foto, [], [_n("r1", normalizada=False)], USINAS)[0]] == ["a2", "a3", "r1"]


def test_aberta_sem_nome_nem_texto_livre():
    l = dict(zip(NB.CAB_ABERTA, NB.abertas(_foto(("TSTE-AAA100", [_oc("a1")])), [], [], USINAS)[0][0]))
    valores = " ".join(str(v) for v in l.values())
    for proibido in ("relato", "texto livre", "nota do time", "Usina Teste", "Inversor 2.7"):
        assert proibido not in valores
    assert not {"falha", "impacto", "ultima_nota", "aguardando", "equipamentos", "usina"} & set(NB.CAB_ABERTA)


def test_grava_as_abertas_e_na_falha_da_fotografia_o_retrato_de_antes_fica(app, banco, monkeypatch):
    ab = NB.abertas(_foto(("TSTE-AAA100", [_oc("a1")])), [], [], USINAS)
    with app.app_context():
        rel = NB.publicar(app.config, banco, agora=AGORA, forcar=True, leitura=_leitura([_n("r1")]),
                          abertas_lidas=(ab[0], "2026-10-29T15:21:00-03:00", ab[1]))
    # a aberta desde 12/07 é desligamento de inversor: para a geração, então vira comentário em todo dia de sol de 01/10
    # (o começo do corte) até agora, 29/10 (25/11/2026, nível 1)
    assert rel["gravado"] == {NB.ABA: 1, NB.ABA_ABERTAS: 1, NB.ABA_COMENTARIOS: 29, "atualizacao": 1}
    a = banco.linhas(NB.LIVRO, "atualizacao")[0]
    assert (a["abertas_em"], a["abertas_qtd"]) == ("2026-10-29T15:21:00-03:00", 1)
    with app.app_context():
        rel = NB.publicar(app.config, banco, agora=AGORA + timedelta(hours=1), forcar=True,
                          leitura=_leitura([_n("r1")]), abertas_lidas=(None, "", {"abertas_mantidas": "caiu"}))
    assert rel["abertas_mantidas"] == "caiu" and [r["registro"] for r in banco.linhas(NB.LIVRO, NB.ABA_ABERTAS)] == ["a1"]
    a = banco.linhas(NB.LIVRO, "atualizacao")[0]
    assert (a["abertas_em"], a["abertas_qtd"]) == ("2026-10-29T15:21:00-03:00", 1)


def test_ler_abertas_pela_fotografia_e_a_rota_de_30_dias(app, monkeypatch):
    pedidos = []
    monkeypatch.setattr(AND, "ler", lambda config, cliente: pedidos.append(cliente) or AND.Leitura(
        cliente, _foto(("TSTE-AAA100", [_oc("a1")])), lido_em=AGORA.timestamp()))
    monkeypatch.setattr(AND, "ler_ocorrencias", lambda config, cliente, dias: pedidos.append((cliente, dias)) or
                        AND.Leitura(cliente, None, erro="caiu"))
    linhas, em, rel = NB.ler_abertas(app.config, [], USINAS, AGORA)
    assert pedidos == ["Thopen", ("Thopen", 30)] and len(linhas) == 1 and em == "2026-10-29T15:22:00-03:00"
    assert rel["abertas_sem_complemento"] == "caiu"
    monkeypatch.setattr(AND, "ler", lambda config, cliente: AND.Leitura(cliente, {"usinas": []}, erro="x", velha=True))
    assert NB.ler_abertas(app.config, [], USINAS, AGORA)[0] is None


def test_os_equipamentos_citados_pelo_nome_viram_referencia_curta():
    assert NB.citados(["Inversor 2.7", "inv 1.10", "Cabine 2", "SKID 3", "QGBT 1", "Inversor 2.7", "Relé 1"]) == (
        "INV2.7;INV1.10;CAB2;CAB3;CAB1")
    assert NB.citados(None) == "" and NB.citados(["Datalogger"]) == ""


# --- o comentário de cada dia para a Plataforma de Performance (09/11/2026) -------------------------------------------

DESDE = datetime(2026, 10, 1, tzinfo=NB._BRT)
AGORA_DIA = datetime(2026, 11, 9, 12, 0, tzinfo=NB._BRT)
REL = "Cabine 1 desligada de 25/10 às 12:41 a 27/10 às 11:25 (1 dia e 22 h). A Cabine 1 voltou a gerar em 27/10 às 11:25."
CONT = "Continuação: Cabine 1 desligada de 25/10 às 12:41 a 27/10 às 11:25."


def _fato(*ns):
    idx = NB.EQ.IndiceUsinas(USINAS)
    return [NB.linha(n, idx) for n in ns]


def _por_dia(linhas):
    return {r["dia"]: r for r in (dict(zip(NB.CAB_COMENTARIO, l)) for l in linhas)}


def test_o_relato_no_primeiro_dia_e_a_continuacao_nos_seguintes():
    """A ocorrência de 25/10 12:41 a 27/10 11:25: o relato inteiro em 25/10, a linha curta em 26 e 27/10."""
    linhas = NB.comentarios_do_dia(_fato(_n("r1", os="17470", inicio="2026-10-25T12:41:00-03:00",
                                             normalizado_em="2026-10-27T11:25:00-03:00", relato_cliente=REL,
                                             relato_continuacao=CONT)), [], AGORA_DIA, DESDE)
    d = _por_dia(linhas)
    assert list(d) == ["2026-10-25", "2026-10-26", "2026-10-27"]
    assert d["2026-10-25"]["relato_do_dia"] == REL and d["2026-10-26"]["relato_do_dia"] == CONT
    assert d["2026-10-27"]["relato_do_dia"] == CONT
    assert (d["2026-10-25"]["usina_codigo"], d["2026-10-25"]["usina_id"], d["2026-10-25"]["data_id"]) == \
        ("TSTE-AAA100", 1, 20261025)
    assert (d["2026-10-26"]["registros"], d["2026-10-26"]["os"], d["2026-10-26"]["ocorrencias_qtd"]) == ("r1", "17470", 1)


def test_a_parada_da_noite_nao_explica_o_dia():
    """De 07/10 19:27 a 08/10 07:40 (a OS 15789 de Primavera): só 08/10 tem sol parado."""
    linhas = NB.comentarios_do_dia(_fato(_n("r1", inicio="2026-10-07T19:27:00-03:00",
                                             normalizado_em="2026-10-08T07:40:00-03:00", relato_cliente="Relato.",
                                             relato_continuacao="Continuação.")), [], AGORA_DIA, DESDE)
    d = _por_dia(linhas)
    assert list(d) == ["2026-10-08"] and d["2026-10-08"]["relato_do_dia"] == "Relato."


def test_duas_no_mesmo_dia_uma_por_linha_pela_hora_e_sem_relato_nao_entra():
    """O 25/10 da Aparecida: o fim da 17393 e o começo da 17470, na ordem; a normalizada sem relato fica de fora."""
    linhas = NB.comentarios_do_dia(_fato(
        _n("r2", os="17470", inicio="2026-10-25T12:41:00-03:00", normalizado_em="2026-10-27T11:25:00-03:00",
           relato_cliente="Segunda.", relato_continuacao="Segunda, continuação."),
        _n("r1", os="17393", inicio="2026-10-23T16:55:00-03:00", normalizado_em="2026-10-25T12:04:00-03:00",
           relato_cliente="Primeira.", relato_continuacao="Primeira, continuação."),
        _n("r3", os="17999", inicio="2026-10-25T09:00:00-03:00", normalizado_em="2026-10-25T10:00:00-03:00"),
    ), [], AGORA_DIA, DESDE)
    d = _por_dia(linhas)["2026-10-25"]
    assert d["relato_do_dia"] == "Primeira, continuação.\nSegunda."
    assert (d["registros"], d["os"], d["ocorrencias_qtd"]) == ("r1;r2", "17393;17470", 2)


def test_a_aberta_em_atendimento_com_o_equipamento_citado():
    """A aberta não tem relato (falta a volta): o evento, desde quando, e que segue em atendimento, até hoje."""
    aberta = dict.fromkeys(NB.CAB_ABERTA, "")
    aberta.update(registro="a1", os="18001", cliente="THOPEN", usina_codigo="TSTE-AAA100", usina_id=1,
                  tipo_falha="DESLIGAMENTO_CABINE", equipamentos_citados="CAB2", inicio="2026-11-08T10:15:00-03:00")
    linhas = NB.comentarios_do_dia([], [[aberta[c] for c in NB.CAB_ABERTA]], AGORA_DIA, DESDE)
    d = _por_dia(linhas)
    assert list(d) == ["2026-11-08", "2026-11-09"]
    assert d["2026-11-08"]["relato_do_dia"] == "Cabine 2 desligada desde 08/11 às 10:15, em atendimento pelo COS."
    assert d["2026-11-09"]["relato_do_dia"] == "Continuação: Cabine 2 desligada desde 08/11 às 10:15, em atendimento pelo COS."


def _aberta_linha(registro, **kw):
    a = dict.fromkeys(NB.CAB_ABERTA, "")
    a.update(registro=registro, cliente="THOPEN", usina_codigo="TSTE-AAA100", usina_id=1,
             inicio="2026-10-27T09:00:00-03:00", **kw)
    return [a[c] for c in NB.CAB_ABERTA]


def test_so_a_aberta_que_para_a_geracao_entra_no_comentario():
    """25/11/2026, o dono ("Sim, nível 1"): entra o desligamento (pelo código da API ou pelo rótulo), a atuação de
    proteção e a "geração parou?" = sim; a falha de comunicação, a string, o ventilador, o tracker e a sem tipo ficam
    fora (era delas a repetição da Mandaguaçu em 09/11)."""
    entra = NB.aberta_entra_no_comentario
    assert entra(_aberta_linha("a1", tipo_falha="DESLIGAMENTO_INVERSOR"))
    assert entra(_aberta_linha("a2", tipo_falha="DESLIGAMENTO_DE_SKID"))
    assert entra(_aberta_linha("a3", tipo_falha="ATUACAO_PROTECAO"))
    assert entra(_aberta_linha("a4", tipo_falha="INVERSOR_FALHA_STRING", geracao_parou=1))
    assert entra(_aberta_linha("a5", tipo_falha="INVERSOR_FALHA_STRING", geracao_parou="1.0"))
    for tipo, gp in (("FALHA_COMUNICACAO", ""), ("FALHA_COMUNICACAO", 0), ("INVERSOR_FALHA_STRING", 0),
                     ("ANORMALIDADE_VENTILADOR", ""), ("TRACKER_PARADO", 0), ("", 0), ("INVERSOR_OFFLINE", "")):
        assert not entra(_aberta_linha("x", tipo_falha=tipo, geracao_parou=gp)), (tipo, gp)


def test_a_aberta_so_da_api_ganha_o_nome_do_equipamento_pela_tag():
    """A aberta que só a API traz não tem o nome citado pelo COS: o "Inversor 2.7" sai da tag do Fracttal."""
    a = dict(zip(NB.CAB_ABERTA, _aberta_linha("a1", tipo_falha="DESLIGAMENTO_INVERSOR",
                                              equipamentos_codigos="THPN-STR100-INVR2.7")))
    assert NB._evento_aberto(a) == "Inversor 2.7 desligado"
    a = dict(zip(NB.CAB_ABERTA, _aberta_linha("a2", tipo_falha="DESLIGAMENTO_DE_INVERSOR",
                                              equipamentos_codigos="STR100-INVR2.7;STR100-INVR2.8")))
    assert NB._evento_aberto(a) == "Inversor 2.7 e Inversor 2.8 desligados"
    a = dict(zip(NB.CAB_ABERTA, _aberta_linha("a3", tipo_falha="DESLIGAMENTO_USINA", equipamentos_codigos="TSTE-AAA100")))
    assert NB._evento_aberto(a) == "Usina desligada"


def test_a_gravacao_leva_a_aberta_que_para_e_deixa_a_de_comunicacao(app, banco):
    """Na gravação: a de desligamento de inversor ganha uma linha por dia de sol (o 1º com o evento, os outros com a
    continuação); a falha de comunicação aberta no mesmo dia não aparece."""
    ab = [_aberta_linha("a1", tipo_falha="DESLIGAMENTO_INVERSOR", equipamentos_codigos="TSTE-AAA100-INVR2.7"),
          _aberta_linha("a2", tipo_falha="FALHA_COMUNICACAO", geracao_parou=0)]
    with app.app_context():
        rel = NB.publicar(app.config, banco, agora=AGORA, forcar=True, leitura=_leitura([_n("r1")]),
                          abertas_lidas=(ab, "2026-10-29T15:21:00-03:00", {}))
    gravadas = banco.linhas(NB.LIVRO, NB.ABA_COMENTARIOS)
    assert [(g["dia"], g["registros"]) for g in gravadas] == [("2026-10-27", "a1"), ("2026-10-28", "a1"),
                                                              ("2026-10-29", "a1")]
    assert gravadas[0]["relato_do_dia"] == "Inversor 2.7 desligado desde 27/10 às 09:00, em atendimento pelo COS."
    assert gravadas[2]["relato_do_dia"].startswith("Continuação: Inversor 2.7 desligado desde 27/10")
    assert rel["comentarios_dias"] == 3


def test_o_comentario_do_dia_todas_as_usinas_desde_01_10_pelo_dia(app, banco):
    """25/11/2026, o dono ("Sim, subir hoje"): o relatório de outubro da Thopen saía com o comentário em branco ou errado,
    porque o corte de 10/11 deixava outubro para a Plataforma montar sozinha. Agora toda usina tem o texto da Ronda COS
    em todo dia a partir de 01/10: a de 27/10 (antes do corte velho) entra, a Aparecida continua, a que começou às 23h
    de 09/11 entra no 10/11 (o sol dela), junto com a de 10/11, pela hora de início; a de setembro fica fora."""
    assert NB.COMENTARIOS_DESDE.isoformat() == "2026-10-01T00:00:00-03:00"
    novo = "Usina desligada de 10/11 às 07:08 a 10/11 às 07:13 (5 min). Causa: oscilação na rede da concessionária."
    setembro = "Usina desligada de 20/09 às 09:00 a 20/09 às 10:00 (1 h 00 min)."
    with app.app_context():
        rel = NB.publicar(app.config, banco, agora=AGORA, forcar=True,
                          leitura=_leitura([_n("r1", relato_cliente=REL, relato_continuacao=CONT),
                                            _n("r2", usina_codigo="ADT100", relato_cliente=REL, relato_continuacao=CONT),
                                            _n("r3", relato_cliente=novo, inicio="2026-11-10T07:08:00-03:00",
                                               normalizado_em="2026-11-10T07:13:00-03:00"),
                                            _n("r4", relato_cliente=REL, inicio="2026-11-09T23:00:00-03:00",
                                               normalizado_em="2026-11-10T07:30:00-03:00"),
                                            _n("r5", relato_cliente=setembro, inicio="2026-09-20T09:00:00-03:00",
                                               normalizado_em="2026-09-20T10:00:00-03:00")]))
    gravadas = banco.linhas(NB.LIVRO, NB.ABA_COMENTARIOS)
    assert [(g["usina_codigo"], g["dia"]) for g in gravadas] == [
        ("ADT100", "2026-10-27"), ("TSTE-AAA100", "2026-10-27"), ("TSTE-AAA100", "2026-11-10")]
    assert gravadas[1]["relato_do_dia"] == REL
    assert gravadas[2]["relato_do_dia"] == f"{REL}\n{novo}" and gravadas[2]["registros"] == "r4;r3"
    assert rel["comentarios_dias"] == 3


def test_a_ocorrencia_que_comecou_antes_de_01_10_leva_o_relato_em_01_10_e_a_continuacao_depois():
    """A 16956 de Ribeirão Cascalheiras (de 09/09 a 12/11): entra pelo dia; o 1º dia dela na memória (01/10) leva o relato
    inteiro, e os seguintes, a continuação. Setembro fica de fora pelo `desde` (o começo da memória)."""
    linhas = NB.comentarios_do_dia(_fato(_n("r1", os="16956", inicio="2026-09-09T13:32:00-03:00",
                                             normalizado_em="2026-10-03T13:51:00-03:00", relato_cliente="Relato.",
                                             relato_continuacao="Continuação.")), [], AGORA_DIA,
                                   max(DESDE, NB.COMENTARIOS_DESDE))
    d = _por_dia(linhas)
    assert list(d) == ["2026-10-01", "2026-10-02", "2026-10-03"]
    assert [d[k]["relato_do_dia"] for k in d] == ["Relato.", "Continuação.", "Continuação."]


def test_entra_no_comentario_pelo_dia_desde_01_10():
    linha = lambda **kw: [kw.get(c, "") for c in NB.CAB]
    assert NB.entra_no_comentario(linha(usina_codigo="ADT100", inicio="2026-10-01T08:00:00-03:00"))
    assert NB.entra_no_comentario(linha(usina_codigo="TSTE-AAA100", inicio="2026-10-01T00:00:00-03:00"))
    assert NB.entra_no_comentario(linha(usina_codigo="TSTE-AAA100", inicio="2026-11-04T02:22:00-03:00"))
    # a assistida e a de O&M são iguais agora (o corte de 01/11 da assistida caiu)
    assert NB.entra_no_comentario(linha(usina_codigo="THPN-ARA100", inicio="2026-10-21T17:00:00-03:00"))
    # começou antes e voltou depois de 01/10: entra (os dias de antes saem pelo `desde`)
    assert NB.entra_no_comentario(linha(usina_codigo="TSTE-AAA100", inicio="2026-09-09T13:32:00-03:00",
                                        normalizado_em="2026-11-12T13:51:00-03:00"))
    # toda em setembro, não; 01/10 00:30 em UTC ainda é 30/09 em Brasília; sem início, também não
    assert not NB.entra_no_comentario(linha(usina_codigo="TSTE-AAA100", inicio="2026-09-30T22:00:00-03:00",
                                            normalizado_em="2026-09-30T23:59:00-03:00"))
    assert not NB.entra_no_comentario(linha(usina_codigo="TSTE-AAA100", inicio="2026-10-01T00:30:00+00:00"))
    assert not NB.entra_no_comentario(linha(usina_codigo="TSTE-AAA100", inicio=""))


def test_a_gravacao_leva_a_assistida_e_a_de_oem_do_mesmo_dia(app, banco):
    """A ocorrência da assistida de 04/11 (o retroativo) e a de O&M do mesmo dia viram linha do comentário do dia."""
    rel_pcb = "Usina desligada de 04/11 às 02:22 a 04/11 às 12:00 (9 h 38 min). Causa: atuação da proteção de frequência (81)."
    with app.app_context():
        NB.publicar(app.config, banco, agora=AGORA, forcar=True,
                    leitura=_leitura([_n("r1", usina_codigo="THPN-PCB100", relato_cliente=rel_pcb,
                                         inicio="2026-11-04T02:22:00-03:00", normalizado_em="2026-11-04T12:00:00-03:00"),
                                      _n("r2", usina_codigo="THPN-MNG100", relato_cliente=REL,
                                         inicio="2026-11-04T02:22:00-03:00", normalizado_em="2026-11-04T12:00:00-03:00")]))
    gravadas = banco.linhas(NB.LIVRO, NB.ABA_COMENTARIOS)
    assert [(g["usina_codigo"], g["dia"], g["relato_do_dia"]) for g in gravadas] == [
        ("THPN-MNG100", "2026-11-04", REL), ("THPN-PCB100", "2026-11-04", rel_pcb)]


def test_a_gravacao_leva_o_comentario_do_dia(app, banco, monkeypatch):
    with app.app_context():
        rel = NB.publicar(app.config, banco, agora=AGORA, forcar=True,
                          leitura=_leitura([_n("r1", relato_cliente=REL, relato_continuacao=CONT)]))
    gravadas = banco.linhas(NB.LIVRO, NB.ABA_COMENTARIOS)
    assert rel["comentarios_dias"] == len(gravadas) == 1
    assert (gravadas[0]["usina_codigo"], gravadas[0]["dia"], gravadas[0]["relato_do_dia"]) == ("TSTE-AAA100", "2026-10-27", REL)


# ── as abertas pela API das normalizações (`abertas=sim`, 12/11/2026) ────────────────────────────────────────────────
def _aberta_api(registro, **kw):
    """A aberta como a API das normalizações manda com `abertas=sim`: o formato da normalização, `aberta: true` e sem a
    volta."""
    kw.setdefault("relato_cliente", "em andamento")
    return _n(registro, aberta=True, normalizada=False, normalizado_em=None, fora_min=None, hora_real=False,
              estado="EM_CAMPO", **kw)


def test_a_aberta_da_api_vence_a_fotografia_nas_tags_no_tipo_e_no_inicio():
    """O caso que criou a regra: a OS 16956 de Ribeirão Cascalheiras vinha da fotografia como "Desligamento", sem a tag,
    e a plataforma a deixava fora da conta (aberta desde 09/09; a usina saía 100% em outubro e a Thopen dizia 0%)."""
    foto = _foto(("TSTE-AAA100", [_oc("a1", tipo_falha="Desligamento", equipamentos=[], os="16956",
                                      abertura="2026-09-09T13:40:00-03:00")]))
    api = [_aberta_api("a1", os="16956", tipo_falha="DESLIGAMENTO_USINA", inicio="2026-09-09T13:32:00-03:00",
                       equipamentos=[{"codigo": "tste-aaa100"}], geracao_parou=True, protecoes=["27ABC"])]
    linhas, rel = NB.abertas(foto, [], [], USINAS, api)
    l = dict(zip(NB.CAB_ABERTA, linhas[0]))
    assert (l["tipo_falha"], l["equipamentos_codigos"], l["equipamentos_de"]) == ("DESLIGAMENTO_USINA", "TSTE-AAA100",
                                                                                  "normalizacoes")
    assert (l["inicio"], l["data_id_inicio"], l["geracao_parou"]) == ("2026-09-09T13:32:00-03:00", 20260909, 1)
    # a etapa e os dias em aberto seguem da fotografia; as proteções das duas, sem repetir
    assert (l["etapa"], l["dias_aberta_qtd"], l["protecoes"]) == ("Aguardando peça", 110, "27ABC")
    assert (rel["abertas"], rel["abertas_da_api"], rel["abertas_so_da_api"]) == (1, 1, 0)


def test_a_aberta_so_da_api_entra_e_a_de_outro_cliente_nao():
    api = [_aberta_api("b1", os="", usina_codigo="TSTE-BBB200", tipo_falha="FALHA_COMUNICACAO",
                       equipamentos=[{"codigo": "TSTE-BBB200-INVR1.3"}], geracao_parou=True),
           _aberta_api("c1", cliente="OUTRO CLIENTE"), _n("d1")]          # outro cliente; a normalizada não é aberta
    linhas, rel = NB.abertas(_foto(), [], [], USINAS, api)
    assert [l[0] for l in linhas] == ["b1"]
    l = dict(zip(NB.CAB_ABERTA, linhas[0]))
    assert (l["cliente"], l["usina_id"], l["os"], l["equipamentos_codigos"], l["etapa"], l["dias_aberta_qtd"]) == (
        "THOPEN", 2, "", "TSTE-BBB200-INVR1.3", "EM_CAMPO", "")
    assert (rel["abertas_so_da_api"], rel["abertas_ligadas"]) == (1, 1)
    # a que a memória já tem normalizada sai (conta uma vez, pela volta), venha da fotografia ou só da API
    linhas, rel = NB.abertas(_foto(), [], [_n("b1")], USINAS, api)
    assert linhas == [] and rel["abertas_ja_normalizadas"] == 1


def test_a_aberta_nao_entra_no_fato_das_normalizacoes_nem_tira_a_da_fotografia():
    linhas, rel = NB.fato([_n("r1"), _aberta_api("a1")], USINAS)
    assert [l[0] for l in linhas] == ["r1"] and rel["linhas"] == 1
    # a aberta misturada na lista das normalizadas não conta como "já normalizada"
    assert [l[0] for l in NB.abertas(_foto(("TSTE-AAA100", [_oc("a1")])), [], [_aberta_api("a1")], USINAS)[0]] == ["a1"]


def test_a_gravacao_le_as_abertas_da_memoria(app, banco, monkeypatch):
    vistos = []
    monkeypatch.setattr(NB, "ler_abertas", lambda config, normalizacoes, usinas, agora, abertas_api=None: (
        vistos.append(([n["registro"] for n in normalizacoes], [n["registro"] for n in abertas_api or ()])) or
        NB.abertas(_foto(), [], normalizacoes, usinas, abertas_api)[0], "2026-10-29T15:21:00-03:00", {}))
    leitura = AND.Leitura("", {"itens": [_n("r1")], "abertas": [_aberta_api("a1")], "carregando": False})
    with app.app_context():
        rel = NB.publicar(app.config, banco, agora=AGORA, forcar=True, leitura=leitura)
    assert vistos == [(["r1"], ["a1"])]
    assert rel["gravado"][NB.ABA] == 1 and rel["gravado"][NB.ABA_ABERTAS] == 1
    assert [r["registro"] for r in banco.linhas(NB.LIVRO, NB.ABA_ABERTAS)] == ["a1"]


# ── os furtos (30/11/2026) ─────────────────────────────────────────────────────────────────────────────────────────────
def test_o_furto_pelo_texto_do_time_e_o_que_nao_e_furto():
    f = NB.furto_dos_textos
    assert f(["Identificado furto nos inversores 5 e 7. Técnico está realizando o levantamento do material."]) == "FURTO"
    assert f(["UFV: Aparecida 3 | Falha: String zerada", "Identificado furto nos inversores 5 e 7."]) == "FURTO_STRINGS"
    assert f(["Identificado furto em todas as strings do inversor 2 (24 strings)."]) == "FURTO_STRINGS"
    assert f(["Cabos furtados no QGBT."]) == "FURTO_CABOS"
    assert f(["Usina roubada durante a madrugada."]) == "FURTO"
    for nao in ("Verificado, não houve furto nas strings.", "Sem furto, string com umidade.",
                "Suspeita de furto, equipe a caminho.", "Possível furto de cabos.", "Nenhum indício de furto.", "", None):
        assert f([nao]) == "", nao
    # o furto constatado depois da suspeita vale
    assert f(["Suspeita de furto.", "Constatado furto. 1 string - inversor 5"]) == "FURTO_STRINGS"


def test_a_aberta_guarda_so_o_codigo_do_furto_pela_api_e_pela_fotografia():
    api = _n("a1", aberta=True, normalizada=False, normalizado_em=None, tipo_falha="INVERSOR_FALHA_STRING",
             equipamentos=[{"codigo": "TSTE-AAA100-INVR1.4"}, {"codigo": "TSTE-AAA100-INVR1.5"}],
             detalhes={"descricao": "Falha: String zerada", "notas": ["Identificado novo furto nos inversores 04 e 05."]})
    l = dict(zip(NB.CAB_ABERTA, NB.abertas(None, [], [], USINAS, [api])[0][0]))
    assert (l["furto"], l["tipo_falha"], l["equipamentos_codigos"]) == (
        "FURTO_STRINGS", "INVERSOR_FALHA_STRING", "TSTE-AAA100-INVR1.4;TSTE-AAA100-INVR1.5")
    assert "Identificado" not in " ".join(str(v) for v in l.values())          # o texto livre não vai ao banco
    foto = _foto(("TSTE-AAA100", [_oc("a2", ultima_nota={"quando": "x", "texto": "Constatado furto de cabos."})]))
    assert dict(zip(NB.CAB_ABERTA, NB.abertas(foto, [], [], USINAS)[0][0]))["furto"] == "FURTO_CABOS"
    assert dict(zip(NB.CAB_ABERTA, NB.abertas(_foto(("TSTE-AAA100", [_oc("a3")])), [], [], USINAS)[0][0]))["furto"] == ""


def test_a_aberta_com_furto_entra_de_dezembro_em_diante_e_diz_o_furto():
    """A Aparecida 3: o furto de string (fora do nível 1) entra só a partir de 01/12 (novembro ficou com o texto escrito
    na Plataforma); o desligamento com furto diz o furto a partir de 01/12 e, antes, fica com o texto de sempre; a
    string sem furto continua fora."""
    assert NB.FURTO_NO_COMENTARIO_DESDE.isoformat() == "2026-12-01"
    def _ab(registro, inicio, **kw):
        linha = _aberta_linha(registro, **kw)
        linha[NB.CAB_ABERTA.index("inicio")] = inicio
        return linha

    string = _ab("a1", "2026-11-17T13:13:00-03:00", tipo_falha="INVERSOR_FALHA_STRING", furto="FURTO_STRINGS",
                 equipamentos_codigos="APR300-INVR1.4;APR300-INVR1.5;APR300-INVR1.8")
    deslig = _ab("a2", "2026-11-20T06:00:00-03:00", tipo_falha="DESLIGAMENTO_INVERSOR", furto="FURTO_STRINGS",
                 equipamentos_codigos="APR300-INVR1.2")
    so_string = _ab("a3", "2026-11-20T06:00:00-03:00", tipo_falha="INVERSOR_FALHA_STRING",
                    equipamentos_codigos="APR300-INVR1.3")
    assert NB.aberta_entra_no_comentario(string) and NB.aberta_entra_no_comentario(deslig)
    assert not NB.aberta_entra_no_comentario(so_string)
    agora = datetime(2026, 12, 2, 12, 0, tzinfo=NB._BRT)
    d = _por_dia(NB.comentarios_do_dia([], [string, deslig], agora, DESDE))
    assert d["2026-11-20"]["relato_do_dia"] == "Inversor 1.2 desligado desde 20/11 às 06:00, em atendimento pelo COS."
    assert d["2026-11-20"]["registros"] == "a2"                         # a de string não entra em novembro
    # de dezembro em diante, sem o texto da Ronda COS, o fixo termina em "em andamento" (17/12/2026)
    assert d["2026-12-01"]["relato_do_dia"] == (
        "Continuação: Furto de cabos de strings nos inversores 1.4, 1.5 e 1.8 desde 17/11 às 13:13, em andamento.\n"
        "Continuação: Inversor 1.2 desligado por furto de cabos de strings desde 20/11 às 06:00, em andamento.")
    assert d["2026-12-02"]["registros"] == "a1;a2"
    assert "2026-11-17" not in d


def test_o_evento_do_furto_pelo_equipamento():
    ev = lambda **kw: NB._evento_furto(dict(zip(NB.CAB_ABERTA, _aberta_linha("x", **kw))))  # noqa: E731
    assert ev(tipo_falha="INVERSOR_FALHA_STRING", furto="FURTO_STRINGS",
              equipamentos_codigos="GTA500-INVR1.3") == "Furto de cabos de strings no inversor 1.3"
    assert ev(tipo_falha="INVERSOR_FALHA_STRING", furto="FURTO") == "Furto"
    assert ev(tipo_falha="DESLIGAMENTO_USINA", furto="FURTO_CABOS") == "Usina desligada por furto de cabos"
    assert ev(tipo_falha="FALHA_COMUNICACAO", furto="FURTO") == "Perda de comunicação com a usina por furto"
    assert ev(tipo_falha="ANORMALIDADE_VENTILADOR", furto="FURTO", equipamentos_citados="CAB2") == "Furto em Cabine 2"


# ── o texto da Ronda COS na aberta (17/12/2026) ──────────────────────────────────────────────────────────────────────
COS_REL = ("Usina desligada desde 15/12 às 10:17. Causa: falta de tensão na fase B da rede da concessionária, com atuação "
           "da proteção de subtensão (27) e sequência de fase (47) no relé. OS 22371.")
COS_CONT = "Continuação: Usina desligada desde 15/12 às 10:17, aguardando a troca das muflas, agendada para 17/12. OS 22371."


def _ab_em(registro, inicio, **kw):
    linha = _aberta_linha(registro, **kw)
    linha[NB.CAB_ABERTA.index("inicio")] = inicio
    return linha


def test_a_aberta_de_dezembro_leva_o_texto_da_ronda_cos():
    """As Polaris (Ibaté 2, OS 22371): a usina aberta desde 15/12 saía "em atendimento pelo COS" e a Ronda COS tinha o
    trip, a causa e a troca das muflas. Agora o 1º dia leva o relato e os seguintes, a continuação."""
    assert NB.TEXTO_DO_COS_NA_ABERTA_DESDE.isoformat() == "2026-12-01"
    ab = _ab_em("a1", "2026-12-15T10:17:00-03:00", os="22371", tipo_falha="DESLIGAMENTO_USINA")
    agora = datetime(2026, 12, 16, 12, 0, tzinfo=NB._BRT)
    d = _por_dia(NB.comentarios_do_dia([], [ab], agora, DESDE, {"a1": (COS_REL, COS_CONT)}))
    assert d["2026-12-15"]["relato_do_dia"] == COS_REL
    assert d["2026-12-16"]["relato_do_dia"] == COS_CONT
    assert "em atendimento pelo COS" not in " ".join(x["relato_do_dia"] for x in d.values())
    # sem o texto: o fixo, terminando em "em andamento"
    d = _por_dia(NB.comentarios_do_dia([], [ab], agora, DESDE, {}))
    assert d["2026-12-15"]["relato_do_dia"] == "Usina desligada desde 15/12 às 10:17, em andamento."
    assert d["2026-12-16"]["relato_do_dia"] == "Continuação: Usina desligada desde 15/12 às 10:17, em andamento."


def test_a_aberta_que_vem_de_novembro_fica_com_o_fixo_em_novembro():
    """Novembro não muda: a Plataforma troca aquelas linhas exatas (`comentarios_pv`). Dezembro leva a continuação."""
    ab = _ab_em("a1", "2026-11-29T09:00:00-03:00", tipo_falha="DESLIGAMENTO_INVERSOR", equipamentos_codigos="TSTE-AAA100-INVR1.6")
    agora = datetime(2026, 12, 1, 12, 0, tzinfo=NB._BRT)
    d = _por_dia(NB.comentarios_do_dia([], [ab], agora, DESDE, {"a1": ("Relato do COS.", "Continuação: do COS.")}))
    assert d["2026-11-29"]["relato_do_dia"] == "Inversor 1.6 desligado desde 29/11 às 09:00, em atendimento pelo COS."
    assert d["2026-11-30"]["relato_do_dia"] == "Continuação: Inversor 1.6 desligado desde 29/11 às 09:00, em atendimento pelo COS."
    assert d["2026-12-01"]["relato_do_dia"] == "Continuação: do COS."


def test_a_aberta_de_furto_so_leva_o_texto_que_diz_o_furto():
    ab = _ab_em("a1", "2026-12-10T08:00:00-03:00", tipo_falha="INVERSOR_FALHA_STRING", furto="FURTO_STRINGS",
                equipamentos_codigos="TSTE-AAA100-INVR1.3")
    agora = datetime(2026, 12, 10, 15, 0, tzinfo=NB._BRT)
    sem = _por_dia(NB.comentarios_do_dia([], [ab], agora, DESDE, {"a1": ("String 3 do Inversor 1.3 com falha desde 10/12 às 08:00, em andamento.", "x")}))
    assert sem["2026-12-10"]["relato_do_dia"] == "Furto de cabos de strings no inversor 1.3 desde 10/12 às 08:00, em andamento."
    com = _por_dia(NB.comentarios_do_dia([], [ab], agora, DESDE, {"a1": ("Furto de cabos de 3 strings do Inversor 1.3 desde 10/12 às 08:00.", "x")}))
    assert com["2026-12-10"]["relato_do_dia"] == "Furto de cabos de 3 strings do Inversor 1.3 desde 10/12 às 08:00."


def test_os_textos_das_abertas_so_do_cliente_e_com_texto():
    api = [_aberta_api("a1", relato_cliente="  Relato   do COS. ", relato_continuacao="Continuação: do COS."),
           _aberta_api("a2", relato_cliente="Só o relato."),
           _aberta_api("a2b", relato_cliente=""),
           _aberta_api("a3", cliente="OUTRO", relato_cliente="De outro cliente."),
           _n("r1", relato_cliente="Fechada.")]
    assert NB.textos_das_abertas(api) == {"a1": ("Relato do COS.", "Continuação: do COS."),
                                          "a2": ("Só o relato.", "Só o relato.")}
    assert NB.textos_das_abertas(None) == {}


def test_a_gravacao_leva_o_texto_da_ronda_cos_da_aberta(app, banco):
    """Na gravação, o texto vem das abertas da leitura da API (`dados["abertas"]`)."""
    agora = datetime(2026, 12, 16, 12, 0, tzinfo=NB._BRT)
    ab = [_ab_em("a1", "2026-12-15T10:17:00-03:00", tipo_falha="DESLIGAMENTO_USINA")]
    leitura = AND.Leitura("", {"itens": [_n("r1", inicio="2026-12-10T09:00:00-03:00", normalizado_em="2026-12-10T10:00:00-03:00")],
                               "abertas": [_aberta_api("a1", relato_cliente=COS_REL, relato_continuacao=COS_CONT)],
                               "carregando": False})
    with app.app_context():
        NB.publicar(app.config, banco, agora=agora, forcar=True, leitura=leitura, abertas_lidas=(ab, "2026-12-16T11:59:00-03:00", {}))
    gravadas = {g["dia"]: g["relato_do_dia"] for g in banco.linhas(NB.LIVRO, NB.ABA_COMENTARIOS) if g["registros"] == "a1"}
    assert gravadas == {"2026-12-15": COS_REL, "2026-12-16": COS_CONT}
