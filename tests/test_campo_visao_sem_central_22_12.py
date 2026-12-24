"""A Central de atenção saiu do menu (Levi, 22/12/2026: "creio que coisas como [...] central de atenção são coisas que já
temos em visão do responsável"; "pode construir"). O que só ela mostrava foi antes para a Visão do responsável: a PT
esperando em usina que a Visão não lista (10 das 32 daquele dia, a mais velha há 27 dias) e o aviso das usinas em operação
sem data de mobilização (49). Banco falso do test_campo_responsaveis: a Sem Data (usina 5) está em OPERAÇÃO sem a data, com
o Beltrano Supervisor de responsável, e tem uma PT parada; a PT-8 é de um site sem ligação com o cadastro."""
import re

import pytest
from test_campo_responsaveis import RESPONSAVEL, tela  # noqa: F401  (tela é fixture)
from test_campo_visao import USINAS, _aba, _pt, banco  # noqa: F401  (banco é fixture)

from nexus.campo import painel_responsavel as P
from nexus.campo import responsaveis as R
from nexus.campo import visao

BELTRANO, CICLANO = "Beltrano Supervisor", "Ciclano Chefe"
VISAO = "/t/campo/responsaveis"


@pytest.fixture
def com_fora(tela):
    _aba(tela, "cadastro_nexus", "usinas",
         [dict(u, responsavel_om_id={**RESPONSAVEL, 5: 90}.get(u["usina_id"])) for u in USINAS])
    _aba(tela, "pt_app_campo", "PT", [
        _pt("PT-1", 30), _pt("PT-2", 1),
        dict(_pt("PT-5", 27 * 24), **{"OS": "705", "Código do ativo": "THPN-SDT100-INVR1", "Usina": "Sem Data"}),
        dict(_pt("PT-8", 2.5), **{"OS": "708", "Código do ativo": "", "Usina": "Thopen · Thopen - Pharmas - PR", "Ativo": ""})])
    visao.limpar()
    return tela


def test_a_pt_de_usina_fora_da_lista_chega_com_o_porque(com_fora):
    d = R.visao_responsaveis().dados
    fora = {p["numero"]: p for p in d["pts_fora"]}
    assert set(fora) == {"PT-5", "PT-8"}
    assert (fora["PT-5"]["usina"], fora["PT-5"]["responsavel"], fora["PT-5"]["fora"]) == (
        "Sem Data", BELTRANO, "usina sem data de mobilização")
    assert fora["PT-8"]["fora"] == "usina não ligada ao cadastro" and "Pharmas" in fora["PT-8"]["usina"]
    # nenhuma PT some e nenhuma conta duas vezes: as da lista mais as de fora são as que a APR e PT mostra
    na_lista = [p["numero"] for u in d["usinas"] for p in u["pt"]["lista"]]
    assert sorted(na_lista + list(fora)) == sorted(p["numero"] for p in visao.pts().dados["aguardando"])


def test_a_conta_do_responsavel_leva_a_pt_de_fora_e_so_ela(com_fora):
    d = R.visao_responsaveis().dados
    sem, com = ({c["responsavel"]: c for c in R.por_responsavel(d["usinas"], f)} for f in ((), d["pts_fora"]))
    assert (sem[BELTRANO]["pts"], com[BELTRANO]["pts"], com[BELTRANO]["paradas"]) == (0, 1, 1)
    assert com[CICLANO] == sem[CICLANO]                                    # quem não tem PT de fora não muda
    muda = ("pts", "paradas", "agora", "pendencias")
    assert {k: v for k, v in com[BELTRANO].items() if k not in muda} == {
        k: v for k, v in sem[BELTRANO].items() if k not in muda}
    # e entra no total de pendências dele (23/12/2026), uma vez só
    assert com[BELTRANO]["pendencias"] == sem[BELTRANO]["pendencias"] + 1
    # a PT sem usina no cadastro é do "Sem responsável O&M", que aparece mesmo sem usina nenhuma na lista
    assert visao.SEM_RESPONSAVEL not in sem
    assert (com[visao.SEM_RESPONSAVEL]["usinas"], com[visao.SEM_RESPONSAVEL]["pts"]) == (0, 1)
    p = P.montar(BELTRANO, [u for u in d["usinas"] if u["responsavel"] == BELTRANO],
                 fora=[x for x in d["pts_fora"] if x["responsavel"] == BELTRANO])
    assert (p["pts"]["aguardando"], [x["numero"] for x in p["pts"]["linhas"]]) == (1, ["PT-5"])


def test_o_painel_e_a_visao_geral_mostram_a_pt_de_fora(com_fora, logado):
    html = logado.get(VISAO, query_string={"responsavel": BELTRANO}).get_data(as_text=True)
    assert "PT-5 · Sem Data" in html and "usina sem data de mobilização" in html and "PT-8" not in html
    geral = logado.get(VISAO + "?modo=geral&responsavel=*").get_data(as_text=True)
    assert re.search(r'data-pn-pts[^>]*><b>2</b> PT de usina fora da lista', geral)
    janela = geral[geral.index('<template id="pn-pts-lista">'):]
    janela = janela[:janela.index("</template>")]
    assert all(n in janela for n in ("PT-1", "PT-2", "PT-5", "PT-8"))
    # quem não tem PT de fora não vê o botão
    dele = logado.get(VISAO, query_string={"modo": "geral", "responsavel": CICLANO}).get_data(as_text=True)
    assert "PT de usina fora da lista" not in dele


def test_a_visao_nao_avisa_das_usinas_sem_data_de_mobilizacao(com_fora, logado):
    """O aviso veio da Central em 22/12/2026 e saiu no dia seguinte (Levi: "Isso daqui é um problema de outro setor"): a
    data é do cadastro. A PT parada numa dessas usinas continua à vista."""
    for q in ({"responsavel": "*"}, {"modo": "geral", "responsavel": "*"}, {"modo": "geral", "responsavel": BELTRANO}):
        html = logado.get(VISAO, query_string=q).get_data(as_text=True)
        assert "sem data de mobilização no cadastro" not in html and "cr-sem-mob" not in html, q
    assert "PT-5" in html


def test_a_central_saiu_e_o_endereco_leva_a_visao_com_o_filtro(banco, logado):
    from nexus.torres.campo import TORRE
    assert not {"atencao", "verificacao-os"} & {t.id for t in TORRE.telas}
    for url, vai in (("/t/campo/atencao", VISAO), ("/t/campo/atencao?vista=pt&modo=tabela&f=parada", VISAO),
                     ("/t/campo/atencao?responsavel=*&modo=tabela", VISAO + "?responsavel=*"),
                     ("/t/campo/atencao?responsavel=Ciclano+Chefe&usina=Altair", VISAO + "?responsavel=Ciclano+Chefe"),
                     ("/t/campo/os", VISAO), ("/t/campo/rotas", VISAO), ("/t/campo/imagens", VISAO)):
        r = logado.get(url)
        assert r.status_code == 302 and r.headers["Location"].replace("%2A", "*").endswith(vai), url
    assert "/t/campo/atencao" not in logado.get("/t/campo/rondas").get_data(as_text=True)


def test_quem_tinha_a_visao_fechada_no_setor_nao_a_ganha_pela_central(banco):
    """A decisão gravada para a tela que saiu passa a valer para a que ficou no lugar (`setor_telas.RENOMEADAS`)."""
    from nexus.auth import setor_telas as ST
    assert ST.RENOMEADAS["campo/atencao"] == "campo/responsaveis" and ST.RENOMEADAS["campo/verificacao-os"] == "campo/aprovacao"


# ── o que a conta da Central ainda serve à Visão, à Minha equipe e aos e-mails (12 e 19/10/2026) ─────────────────────────
@pytest.fixture
def com_responsavel(banco):
    _aba(banco, "cadastro_nexus", "usinas", [dict(u, responsavel_om_id=RESPONSAVEL.get(u["usina_id"])) for u in USINAS])
    visao.limpar()
    return banco


def test_o_responsavel_e_o_da_ficha_da_usina_e_nao_o_gestor(com_responsavel):
    d = visao.atencao(14).dados
    u = {x["usina"]: x for x in d["usinas"]}
    assert (u["Altair"]["responsavel"], u["Altair"]["gestor"]) == (CICLANO, BELTRANO)
    assert (u["Coração 1"]["responsavel"], u["Coração 1"]["gestor"]) == (BELTRANO, CICLANO)
    assert u["Brodowski 1"]["ultima"] and u["Brodowski 1"]["usina_id"] == 2
    p = {x["usina"]: x for x in d["pendentes"]}
    assert p["Altair"]["responsavel"] == CICLANO and p["Altair"]["tipo"] == "longa_pendente"


def test_a_equipe_da_usina_pode_ser_mais_de_uma(com_responsavel, monkeypatch):
    # a do cadastro e as dos técnicos que a tela Técnicos por usina do PCM põe nela (um técnico da SC Oeste 01 na Altair)
    from nexus.pcm import atribuicoes as A
    monkeypatch.setattr(A, "ler", lambda cfg, forcar=False: {"decisoes": [], "erro": "", "lido_em": 0})
    monkeypatch.setattr(A, "atuais", lambda est, hoje: {(1, 4, "titular"): {"status": "vale"},
                                                       (2, 1, "titular"): {"status": "agendado"}})
    eq = visao.equipes_das_usinas([1, 2, 3])
    assert eq == {1: ["SC Oeste 01", "SP Norte 01"], 2: ["SP Norte 01"], 3: ["SC Oeste 01"]}
    # sem as atribuições, só a do cadastro
    monkeypatch.setattr(A, "ler", lambda cfg, forcar=False: (_ for _ in ()).throw(ConnectionError("banco fora")))
    assert visao.equipes_das_usinas([1]) == {1: ["SP Norte 01"]}
