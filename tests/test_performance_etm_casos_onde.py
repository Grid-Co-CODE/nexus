"""Onde está o problema do caso de ETM (Levi, 07/12/2026, rodada 5: "o analista ali da performance, ele conseguir
selecionar onde é que está o problema [...] no ETM a gente tem [IPOA], GHI e [Temperatura]. E chuva, a gente vai setar
esses 4 [...] Justamente para linkar com a parte de coleta de dados").

O bloco "O problema" da gaveta ganha, embaixo do título, "Onde está": quatro botões-chip (IPOA, GHI, Temperatura, Chuva,
`aria-pressed`, mais de um pode). Quem edita o título do problema edita o onde; os demais só leem. Cada mudança é um
evento novo `problema_onde` no livro dos casos, com os canais em quatro colunas 1/0 (regra 3 do Kimball: indicador
sim/não como 1/0) e um espelho cifrado no `dados_cifrados`: a instância antiga do Nexus que regravar o livro com o
cabeçalho de antes derruba as colunas novas, e a releitura as devolve pelo espelho. O valor vigente é o do último evento
do ciclo. A linha do tempo diz o passo, a lista mostra o onde e o dossiê do resumo leva o onde.

Banco de mentira (`pg_falso`), as cópias do Fracttal dubladas e o cadastro de mentira. Nenhuma usina, cliente ou pessoa
real."""
import json
from datetime import date

import pytest

from etm_casos_apoio import ev, liga
from test_engenharia_acompanhamento import _como  # noqa: F401
from test_engenharia_etm import banco  # noqa: F401
from test_performance_etm_casos_gaveta import _no_node
from test_performance_etm_casos_problema import _eventos, _faz, _gaveta, mesa  # noqa: F401
from test_performance_etm_casos_tela import DE_FORA, PESSOA_B, _html, _semear, tela  # noqa: F401
from test_performance_etm_casos_acoes import PESSOA_A
from nexus.dados import dominios, livros
from nexus.engenharia import acompanhamento as AC
from nexus.performance.etm import acoes, livro, onde, resumo as RS, retrato
from nexus.performance.etm import diagnosticos as DG
from nexus.performance.etm.casos import montar

CAB_ANTES = ("id", "registrado_em", "data_id", "caso_id", "usina_id", "usina_ligada_por", "ciclo", "evento", "estado_de",
             "estado_para", "modo", "equipamento_id", "etm_codigo", "regra", "valor_pct", "dias_qtd", "os_id",
             "os_folio", "diagnostico_id", "silencio_dias_qtd", "data_id_conclusao", "origem", "pessoa_hmac",
             "dados_cifrados")
QUEM = {"nome": "Pessoa A", "email": "pessoa.a@exemplo.com", "hmac": "h-a"}


def _uns_e_zeros(e):
    return tuple(e.get(c) for c in onde.COLUNAS)


# ── o domínio, a linha do livro e o espelho cifrado ──────────────────────────────────────────────────────────────────
def test_o_evento_os_canais_e_as_colunas_novas_no_fim():
    assert "problema_onde" in dominios.EVENTOS_CASO_ETM and "onde" in acoes.ACOES
    # os quatro canais da ETM que a coleta grava, na ordem dos botões (a decisão do Levi)
    assert dominios.CANAIS_ETM == ("ipoa", "ghi", "temperatura", "chuva")
    assert [dominios.CANAIS_ETM_NOME[c] for c in dominios.CANAIS_ETM] == ["IPOA", "GHI", "Temperatura", "Chuva"]
    # as colunas de antes não mudam de lugar; as quatro novas vão no fim
    assert livro.CAB[:len(CAB_ANTES)] == CAB_ANTES
    assert livro.CAB[len(CAB_ANTES):] == ("onde_ipoa", "onde_ghi", "onde_temperatura", "onde_chuva") == onde.COLUNAS


def test_o_evento_grava_1_0_em_claro_e_o_espelho_so_cifrado(banco):  # noqa: F811
    cofre = AC._cofre()
    e = livro.novo_evento(cofre, usina_id=42, usina_ligada_por="caso", ciclo=1, evento="problema_onde",
                          origem="pessoa", quem=QUEM, canais=("ghi", "ipoa"))
    assert _uns_e_zeros(e) == (1, 1, 0, 0) and set(e) == set(livro.CAB)
    assert livro.abrir(cofre, e) == {"quem": {"nome": "Pessoa A", "email": "pessoa.a@exemplo.com"},
                                     "canais": ["ipoa", "ghi"]}
    assert "Pessoa A" not in json.dumps(e, ensure_ascii=False)
    # o limpar é um evento com os quatro em 0 (e o espelho com a lista vazia)
    z = livro.novo_evento(cofre, usina_id=42, usina_ligada_por="caso", ciclo=1, evento="problema_onde",
                          origem="pessoa", quem=QUEM, canais=())
    assert _uns_e_zeros(z) == (0, 0, 0, 0) and livro.abrir(cofre, z)["canais"] == []
    # nos outros eventos as quatro colunas ficam vazias (não é "nenhum canal": o evento não fala de canal)
    c = livro.novo_evento(cofre, usina_id=42, usina_ligada_por="caso", ciclo=1, evento="comentario",
                          origem="pessoa", quem=QUEM, texto="ok")
    assert _uns_e_zeros(c) == (None,) * 4 and "canais" not in livro.abrir(cofre, c)
    with pytest.raises(ValueError, match="canal fora do domínio"):
        livro.novo_evento(cofre, usina_id=42, usina_ligada_por="caso", ciclo=1, evento="problema_onde",
                          origem="pessoa", quem=QUEM, canais=("vento",))
    with pytest.raises(ValueError, match="canais"):
        livro.novo_evento(cofre, usina_id=42, usina_ligada_por="caso", ciclo=1, evento="comentario",
                          origem="pessoa", quem=QUEM, canais=("ghi",))
    with pytest.raises(ValueError, match="canais"):
        livro.novo_evento(cofre, usina_id=42, usina_ligada_por="caso", ciclo=1, evento="problema_onde",
                          origem="pessoa", quem=QUEM)


def test_os_canais_da_linha_e_os_textos():
    # o banco devolve número como int, texto ou float; vazio é "o evento não fala de canal"
    assert onde.da_linha({"onde_ipoa": "1", "onde_ghi": 1.0, "onde_temperatura": 0, "onde_chuva": ""}) == ("ipoa", "ghi")
    assert onde.da_linha({"onde_chuva": 1, "onde_ipoa": 1}) == ("ipoa", "chuva")      # sempre na ordem dos botões
    assert onde.da_linha({}) == ()
    assert onde.curto(("ipoa", "ghi")) == "IPOA · GHI" and onde.curto(()) == ""
    assert onde.frase(("ghi",)) == "GHI" and onde.frase(("ipoa", "ghi")) == "IPOA e GHI"
    assert onde.frase(("ipoa", "ghi", "temperatura")) == "IPOA, GHI e Temperatura"
    assert onde.canais(["ghi", "ipoa", "ghi"]) == ("ipoa", "ghi") and onde.canais([]) == ()
    with pytest.raises(ValueError):
        onde.canais(["vento"])


# ── a dobra ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_dobra_o_ultimo_do_ciclo_vale_e_o_ciclo_novo_comeca_sem():
    linhas = [ev("migracao", "2026-11-20T03:00:00Z", usina_id=9, estado_para="res", data_id_conclusao=20261101),
              ev("apontado", "2026-11-21T10:00", usina_id=1),
              ev("problema_onde", "2026-11-21T11:00", usina_id=1, onde_ghi=1, onde_ipoa=0, onde_temperatura=0,
                 onde_chuva=0)]
    casos, contas = montar(linhas, [], {}, {}, liga)
    assert casos[1].atual.onde == ("ghi",) and casos[1].estado == "sug" and contas["ignorados"] == 0
    linhas.append(ev("problema_onde", "2026-11-21T12:00", usina_id=1, onde_ghi="1", onde_ipoa="1.0",
                     onde_temperatura=0, onde_chuva=0))
    casos, _ = montar(linhas, [], {}, {}, liga)
    assert casos[1].atual.onde == ("ipoa", "ghi")
    # o onde não muda o estado e o passo vai à linha do tempo do ciclo
    assert [p["tipo"] for p in casos[1].atual.passos] == ["apontado", "problema_onde", "problema_onde"]
    # o resolvido fecha o ciclo; o problema_onde que chega depois (outra aba aberta) não vale e conta como ignorado
    linhas += [ev("confirmado", "2026-11-22T10:00", usina_id=1, modo="sem"),
               ev("resolvido", "2026-11-23T10:00", usina_id=1),
               ev("problema_onde", "2026-11-23T11:00", usina_id=1, onde_chuva=1)]
    casos, contas = montar(linhas, [], {}, {}, liga)
    assert casos[1].atual.onde == ("ipoa", "ghi") and contas["ignorados"] == 1
    # reaberto: o ciclo novo começa sem onde, e vale o apontado dele
    linhas += [ev("reaberto", "2026-11-24T10:00", usina_id=1, ciclo=2),
               ev("problema_onde", "2026-11-24T11:00", usina_id=1, ciclo=2, onde_temperatura=1)]
    casos, _ = montar(linhas, [], {}, {}, liga)
    assert [c.onde for c in casos[1].ciclos] == [("ipoa", "ghi"), ("temperatura",)]
    # o limpar (os quatro em 0) deixa o ciclo sem onde
    linhas.append(ev("problema_onde", "2026-11-24T12:00", usina_id=1, ciclo=2, onde_ipoa=0, onde_ghi=0,
                     onde_temperatura=0, onde_chuva=0))
    casos, _ = montar(linhas, [], {}, {}, liga)
    assert casos[1].atual.onde == ()


def test_a_linha_ilegivel_nao_mexe_no_apontado_nem_vira_limpar():
    """Revisão de 07/12/2026: a linha `problema_onde` sem as quatro colunas (a instância antiga as derrubou) e sem o
    espelho que abre (sem o Cofre aqui) é ILEGÍVEL: a dobra não mexe no apontado e não conta como limpar; a linha do
    tempo diz isso, em vez de "tirou a marcação"."""
    from nexus.performance.etm import linha_do_tempo as LT
    linhas = [ev("migracao", "2026-11-20T03:00:00Z", usina_id=9, estado_para="res", data_id_conclusao=20261101),
              ev("apontado", "2026-11-21T10:00", usina_id=1),
              ev("problema_onde", "2026-11-21T11:00", usina_id=1, onde_ghi=1, onde_ipoa=0, onde_temperatura=0,
                 onde_chuva=0),
              ev("problema_onde", "2026-11-21T12:00", usina_id=1, onde_ghi=None, onde_ipoa="", onde_temperatura=None,
                 onde_chuva=None)]
    casos, contas = montar(linhas, [], {}, {}, liga)
    assert casos[1].atual.onde == ("ghi",) and contas["ignorados"] == 0
    p_ok, p_ilegivel = [p for p in casos[1].atual.passos if p["tipo"] == "problema_onde"]
    assert LT._do_livro(p_ilegivel, {}, {})[0] == "apontou onde está o problema (canais ilegíveis aqui)"
    assert LT._do_livro(p_ilegivel, {}, {})[3] == []
    assert LT._do_livro(p_ok, {}, {})[0] == "apontou o problema em GHI"
    # o limpar de verdade (os quatro em 0) segue limpando, e diz que tirou
    linhas.append(ev("problema_onde", "2026-11-21T13:00", usina_id=1, onde_ghi=0, onde_ipoa=0, onde_temperatura=0,
                     onde_chuva=0))
    casos, _ = montar(linhas, [], {}, {}, liga)
    assert casos[1].atual.onde == ()
    assert LT._do_livro(casos[1].atual.passos[-1], {}, {})[0] == "tirou a marcação de onde está o problema"


# ── a ação ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_quem_age_aponta_onde_e_limpa(mesa):  # noqa: F811
    r = _faz(1, "onde", canais=["ghi", "ipoa"])
    assert r["mensagem"] == "Onde está o problema: IPOA · GHI."
    (e,) = _eventos(1)
    assert e["evento"] == "problema_onde" and _uns_e_zeros(e) == (1, 1, 0, 0)
    c = retrato.retrato().casos[1]
    assert c.atual.onde == ("ipoa", "ghi") and c.estado == "abe"           # o onde não muda o estado
    with pytest.raises(AC.Recusada, match="O apontado do caso já é esse"):
        _faz(1, "onde", canais=["ipoa", "ghi"])
    with pytest.raises(AC.Recusada, match="Canal desconhecido: vento"):
        _faz(1, "onde", canais=["vento"])
    with pytest.raises(AC.Recusada, match="Escolha os canais"):
        _faz(1, "onde", canais="ghi")
    r = _faz(1, "onde", canais=[])
    assert r["mensagem"] == "Onde está o problema: não apontado."
    assert retrato.retrato().casos[1].atual.onde == () and len(_eventos(1)) == 2


def test_so_quem_age_e_so_no_caso_em_andamento(mesa):  # noqa: F811
    with pytest.raises(AC.Recusada, match="Só o setor Performance"):
        _faz(1, "onde", pode=False, canais=["ghi"])
    with pytest.raises(AC.Recusada, match="não está em andamento"):
        _faz(9, "onde", canais=["ghi"])                                    # a usina 9 está Resolvida
    assert _eventos(1) == []


def test_a_rota_do_onde(mesa, cliente):  # noqa: F811
    from test_performance_etm_casos_tela import SAME
    c = _como(cliente, PESSOA_A)
    url = f"/t/performance/etm/caso/{livro.caso_id_da_usina(1)}"
    # o que os casos explicam nos Furos fica 1 minuto em memória: a gravação aceita o limpa, para quem salva e vai aos
    # Furos ver na hora; a recusada não (revisão de 07/12/2026)
    ext = cliente.application.extensions
    ext["nexus_furos_etm"] = {"em": 0, "janelas": [], "aviso": ""}
    r = c.post(url, json={"acao": "onde", "canais": ["ghi"]}, headers=SAME)
    assert r.status_code == 200 and r.get_json()["mensagem"] == "Onde está o problema: GHI."
    assert "nexus_furos_etm" not in ext
    ext["nexus_furos_etm"] = {"em": 0, "janelas": [], "aviso": ""}
    assert c.post(url, json={"acao": "onde", "canais": ["ghi"]}, headers=SAME).status_code == 400
    assert "nexus_furos_etm" in ext
    mesa["acesso"] = DE_FORA
    assert c.post(url, json={"acao": "onde", "canais": ["ipoa"]}, headers=SAME).status_code == 403
    assert [e["evento"] for e in _eventos(1)] == ["problema_onde"]


# ── a instância antiga que regrava o livro sem as colunas novas ──────────────────────────────────────────────────────
def _cru():
    from flask import current_app  # noqa: F401
    base, sessao = AC._banco()
    return livros.ler_conferido(base, sessao, livro.LIVRO, (livro.ABA,), opcionais=(DG.ABA,))[livro.ABA]


def test_a_instancia_antiga_derruba_as_colunas_e_a_releitura_as_devolve_pelo_espelho(mesa):  # noqa: F811
    """O CUIDADO do brief: só uma instância atualizada grava o livro sem perder coluna. Um Nexus de antes da rodada 5
    relê, acrescenta um comentário e troca o livro inteiro com o cabeçalho dele: as quatro colunas somem do banco. A
    linha do `problema_onde` fica (ela é só mais uma linha para o código antigo), e o espelho cifrado também: a leitura
    da tela e a releitura de quem grava devolvem o onde, e a 1ª gravação do Nexus novo põe as colunas de volta."""
    from flask import current_app
    _faz(1, "onde", canais=["ghi"])
    lido = livro._reler()
    velho = ev("comentario", "2026-12-05T10:00", usina_id=1)
    base, sessao = AC._banco()
    livros.publicar(livro.LIVRO, livro.NOME_LIVRO,
                    {livro.ABA: (list(CAB_ANTES), [[e.get(c) for c in CAB_ANTES] for e in lido["eventos"] + [velho]]),
                     DG.ABA: (list(DG.CAB), [[d.get(c) for c in DG.CAB] for d in DG.para_gravar(lido["diagnosticos"],
                                                                                                 [])])},
                    base=base, token=current_app.config["GRIDCO_SQL_TOKEN"], sessao=sessao)
    livro.limpar()
    assert not [x for x in _cru() if "onde_ghi" in x and x.get("onde_ghi") not in (None, "")]   # sumiu do banco
    # a tela (a leitura de 60 s) e quem grava (a releitura conferida) leem o onde pelo espelho
    assert retrato.retrato().casos[1].atual.onde == ("ghi",)
    (e,) = [x for x in livro._reler()["eventos"] if x["evento"] == "problema_onde"]
    assert _uns_e_zeros(e) == (0, 1, 0, 0)
    # a 1ª gravação do Nexus novo devolve as colunas ao banco
    _faz(1, "problema", texto="A ETM lê zero")
    (e,) = [x for x in _cru() if x["evento"] == "problema_onde"]
    assert tuple(int(float(e[c])) for c in onde.COLUNAS) == (0, 1, 0, 0)
    assert retrato.retrato().casos[1].atual.onde == ("ghi",)


# ── a gaveta, a linha do tempo, a lista e o dossiê ───────────────────────────────────────────────────────────────────
def test_a_gaveta_mostra_o_onde_e_a_linha_do_tempo_diz_o_passo(mesa, cliente):  # noqa: F811
    g = _gaveta(cliente, 1)
    assert g["onde"] == [] and g["onde_texto"] == "" and "onde" in g["acoes"] and "problema" in g["acoes"]
    _faz(1, "onde", canais=["ghi", "ipoa"])
    _faz(1, "onde", canais=[])
    _faz(1, "onde", canais=["ghi"])
    g = _gaveta(cliente, 1)
    assert g["onde"] == ["ghi"] and g["onde_texto"] == "GHI"
    passos = [p for b in g["linha_do_tempo"] for p in b["passos"] if p["tipo"] == "problema_onde"]
    assert sorted((p["titulo"], tuple(p["destaques"])) for p in passos) == sorted([
            ("apontou o problema em IPOA e GHI", ("IPOA", "GHI")),
            ("tirou a marcação de onde está o problema", ()),
            ("apontou o problema em GHI", ("GHI",))])
    assert {p["quem"] for p in passos} == {"Pessoa A"} and not any(p["texto"] for p in passos)
    # quem é de fora lê o onde, mas não ganha os botões
    mesa["acesso"] = DE_FORA
    g = _gaveta(cliente, 1, quem=PESSOA_B)
    assert g["onde"] == ["ghi"] and "onde" not in g["acoes"]


def test_a_lista_mostra_o_onde(tela, cliente):  # noqa: F811
    _semear()
    acoes.executar(livro.caso_id_da_usina(11), "onde", {"canais": ["ghi", "ipoa"]}, PESSOA_A, True)
    livro.limpar()
    lista = _html(cliente, "/t/performance/etm?visao=lista")
    assert "<th>Onde</th>" in lista
    alfa = lista.split('aria-label="Abrir o caso Usina Alfa"', 1)[1].split("</tr>", 1)[0]
    beta = lista.split('aria-label="Abrir o caso Usina Beta"', 1)[1].split("</tr>", 1)[0]
    assert '<td class="e-onde-col">IPOA · GHI</td>' in alfa
    assert '<td class="e-onde-col e-sem">—</td>' in beta


def test_o_dossie_do_resumo_leva_o_onde_so_quando_ha():
    """Sem onde, o dossiê fica como era (a assinatura dos resumos guardados não muda à toa); com onde, a linha entra
    logo depois do problema, e o resumo guardado passa a dizer que o caso mudou."""
    g = {"usina": "Usina Alfa", "cliente": "Cliente X", "estado": "abe", "estado_nome": "Aberto", "fatos": {},
         "problema": "A ETM lê zero", "oss": []}
    sem = RS.dossie(g, [], {}, date(2026, 12, 7))
    assert "Onde está" not in sem
    com = RS.dossie(dict(g, onde_texto="IPOA · GHI"), [], {}, date(2026, 12, 7))
    assert "- Problema: A ETM lê zero\n- Onde está o problema: IPOA · GHI\n" in com
    assert RS.assinatura(com) != RS.assinatura(sem)


# ── o desenho (node) ─────────────────────────────────────────────────────────────────────────────────────────────────
_G = {"usina": "Usina Alfa", "fatos": {}, "frase": "A ETM lê zero", "problema": "A ETM lê zero",
      "problema_escrito": True}
_DESENHA = """
require(process.argv[1]);
const E = globalThis.EtmCasos, gs = JSON.parse(process.argv[2]);
process.stdout.write(JSON.stringify(gs.map(g => E.htmlGaveta(g, {pessoa: true}))));
"""


def test_os_chips_do_onde_no_bloco_do_problema_no_node():
    gs = [dict(_G, acoes=["problema", "onde"], onde=["ghi"]), dict(_G, acoes=["problema", "onde"], onde=[]),
          dict(_G, acoes=["comentar"], onde=["ghi", "ipoa"], onde_texto="IPOA · GHI"),
          dict(_G, acoes=["comentar"], onde=[], onde_texto="")]
    editor, editor_vazio, leitor, leitor_vazio = _no_node(_DESENHA, json.dumps(gs))
    # quem edita: os quatro botões-chip na ordem, com o aria-pressed; um grupo com nome; nada de <select>
    chips = editor.split('data-onde-bloco', 1)[1].split('data-onde-acoes', 1)[0]
    assert [x.split('"', 1)[0] for x in chips.split('data-onde="')[1:]] == ["ipoa", "ghi", "temperatura", "chuva"]
    assert chips.count('aria-pressed="true"') == 1 and 'data-onde="ghi" aria-pressed="true"' in chips
    assert 'role="group" aria-labelledby="e-onde-r"' in editor and '<span class="e-onde-r" id="e-onde-r">Onde está' \
        in editor
    # o "não apontado" fica no lugar, escondido, para a página mostrar quando a pessoa soltar todos
    assert "<select" not in editor and '<span class="e-onde-nada" data-onde-nada hidden>não apontado</span>' in editor
    # o marcado leva o visto do Phosphor (além da cor); a página só troca o aria-pressed
    assert chips.count("ph ph-check e-chip-ok") == 4
    # o onde mora no bloco do problema: depois do título e do texto, antes do resumo e do Fluxo da OS
    assert editor.index("data-problema-txt") < editor.index("data-onde-bloco") < editor.index("data-det-resumo")
    # o Salvar e o Cancelar só aparecem quando a escolha mudou (a página mostra); começam escondidos
    acoes_onde = editor.split("data-onde-acoes", 1)[1].split("</span></div>", 1)[0]
    assert acoes_onde.startswith(" hidden>") and "data-onde-cancelar" in acoes_onde and "data-onde-salvar" in acoes_onde
    # quem edita sem nada marcado: os quatro soltos e o "não apontado" em tom baixo
    assert editor_vazio.count('aria-pressed="false"') == 4 and '<span class="e-onde-nada" data-onde-nada>não ' \
        'apontado</span>' in editor_vazio
    # quem só lê: o texto, sem botão
    assert "data-onde=" not in leitor and '<p class="e-onde e-onde--ler"><span class="e-onde-r">Onde está:</span> ' \
        '<b>IPOA · GHI</b></p>' in leitor
    assert '<p class="e-onde e-onde--ler e-onde-nada"><span class="e-onde-r">Onde está:</span> não apontado</p>' \
        in leitor_vazio


def test_o_onde_escolhido_vira_o_pedido_certo_no_node():
    script = """
    require(process.argv[1]);
    const E = globalThis.EtmCasos;
    process.stdout.write(JSON.stringify([
      E.dadosDoOnde(["ghi", "ipoa"], ["ipoa"]), E.dadosDoOnde(["ipoa"], ["ipoa"]), E.dadosDoOnde([], ["ghi"]),
      E.dadosDoOnde(["chuva", "ghi", "chuva"], []), E.textoOnde(["chuva", "ipoa"])]));
    """
    assert _no_node(script) == [{"acao": "onde", "canais": ["ipoa", "ghi"]}, "O apontado do caso já é esse.",
                                {"acao": "onde", "canais": []}, {"acao": "onde", "canais": ["ghi", "chuva"]},
                                "IPOA · Chuva"]


def test_o_css_dos_chips():
    from pathlib import Path
    css = (Path(__file__).resolve().parents[1] / "nexus" / "static" / "etm.css").read_text(encoding="utf-8")
    css = css.replace("\r\n", "\n")
    regra = lambda sel: css.split("\n" + sel + "{", 1)[1].split("}", 1)[0]
    # o chip marcado no verde Grid, o solto com contorno; o "não apontado" em tom baixo; um nível de superfície
    assert "aria-pressed" in css and "var(--verde" in regra('.e-chip[aria-pressed="true"]')
    assert "var(--mudo)" in regra(".e-onde-nada")
    assert "flex-wrap:wrap" in regra(".e-onde")
