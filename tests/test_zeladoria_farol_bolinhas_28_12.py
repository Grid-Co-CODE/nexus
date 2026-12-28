"""As bolinhas do Farol Contratual e dos Contratos Anuais (28/12/2026).

O HEAD da zeladoria aprovou o desenho e respondeu: as bolinhas recomeçam a cada ano de contrato; na roçagem contínua
dos Contratos Anuais, a quantidade é a que o contrato do cliente pede; a poda química mostra só as feitas. Aqui ficam a
conta do ano de contrato (no clone e na cópia do servidor) e o desenho das duas telas. A data do teste é a do
`_rodar_no_node`: 07/12/2026.
"""
from __future__ import annotations

import json
import re

import pytest

from nexus.zeladoria.contas_radar import ANALISE_IND
import zeladoria_radar_extrato as X
from test_zeladoria_clone import _funcao, _rodar_no_node, _var, html  # noqa: F401 (o `html` é fixture)

HOJE = "2026-12-07"
_CONTA = ("regraCliente", "analiseAddMeses", "analiseDiasEntre", "somarDias", "analiseAnoContrato", "analiseUsinaInfo")

# (nome, mobilização, meta [roçagens, lavagens] ou None, serviços) -> o que a conta tem de dizer
R, L, P = "ROÇAGEM", "LIMPEZA DE MÓDULOS", "PODA QUÍMICA"
CASOS = {
    "primeiro_ano": ("2026-03-10", (2, 1), [(R, "2026-05-02"), (R, "2026-08-02")]),
    "virou_e_recomecou": ("2025-06-15", (1, 1), [(R, "2025-09-01"), (L, "2025-10-01"), (P, "2026-07-01")]),
    "ano_anterior_sem_lavagem": ("2025-06-15", (1, 1), [(R, "2025-09-01"), (R, "2026-07-10")]),
    "ano_anterior_incompleto": ("2025-06-15", (4, 1), [(R, "2025-09-01"), (R, "2026-02-01"), (L, "2026-01-01")]),
    "no_dia_da_virada": ("2025-12-07", (1, 1), [(R, "2026-12-06"), (L, "2026-12-07")]),
    "terceiro_ano": ("2024-02-29", (1, 1), [(R, "2024-05-01"), (L, "2024-05-01"), (R, "2026-03-01")]),
    "ainda_nao_mobilizou": ("2027-01-20", (1, 1), []),
    "sem_mobilizacao": (None, (2, 2), [(R, "2026-09-09")]),
    "data_quebrada": ("10/03/2026", (1, 1), []),
    "sem_meta": ("2025-06-15", None, [(R, "2026-08-08"), (R, "2025-08-08"), (P, None)]),
    "so_lavagem": ("2026-03-10", (None, 4), [(L, "2026-04-04")]),
    "meta_zero": ("2026-03-10", (2, 0), []),
}
CAMPOS = ("mob", "ini", "lim", "ano", "meses", "left", "exp", "venceuHa", "sv1", "lm1", "pq1", "svAnt", "lmAnt",
          "situacaoSv", "situacaoLm", "temMeta", "nadaFeito")


def _entradas():
    saida = {}
    for nome, (mob, meta, servicos) in CASOS.items():
        u = {"id": nome, "usina": nome, "cliente": "Cliente Sem Regra", "dataMobilizacao": mob}
        if meta:
            u["contrato"] = {"rocagens": meta[0], "lavagens": meta[1]}
        saida[nome] = (u, [{"tipo": t, "data": d, "empresa": "Empresa Um", "origem": "manual"} for t, d in servicos])
    return saida


@pytest.fixture(scope="module")
def no_clone(tmp_path_factory):
    html = X.CLONE.read_text(encoding="utf-8")
    saida = _rodar_no_node(html, tmp_path_factory.mktemp("farol"), """
state = {regrasCliente: []}; function zcMetaUsina(u){ return u.contrato || null; }
var casos = %s, out = {};
Object.keys(casos).forEach(function(k){ out[k] = analiseUsinaInfo(casos[k][0], casos[k][1]); });
console.log(JSON.stringify(out));""" % json.dumps(_entradas(), ensure_ascii=False), _CONTA)
    return json.loads(saida)




def _no_servidor(nome):
    """A cópia do servidor com as mesmas entradas, sem montar o Radar inteiro."""
    from nexus.zeladoria.contas_radar import Radar

    class R0(Radar):
        def __init__(self):
            pass

        def hoje(self):
            return HOJE

        def regraCliente(self, _c):
            return None

        def zcMetaUsina(self, u):
            return u.get("contrato")
    u, tl = _entradas()[nome]
    return R0().analiseUsinaInfo(u, tl)


def _pedaco(info, *campos):
    return [info[c] for c in campos]


def test_as_bolinhas_recomecam_a_cada_ano_de_contrato(no_clone):
    i = no_clone["primeiro_ano"]
    assert _pedaco(i, "ano", "ini", "lim", "left", "exp", "venceuHa") == [1, "2026-03-10", "2027-03-09", 92, False, None]
    assert _pedaco(i, "sv1", "lm1", "svAnt", "lmAnt") == [2, 0, None, None]
    assert _pedaco(i, "situacaoSv", "situacaoLm") == ["feito_periodo", "pendente_prazo"]
    i = no_clone["virou_e_recomecou"]                 # fez tudo no 1º ano: no 2º, volta a dever, dentro do prazo
    assert _pedaco(i, "ano", "ini", "lim", "exp", "venceuHa") == [2, "2026-06-15", "2027-06-14", True, 175]
    assert _pedaco(i, "sv1", "lm1", "pq1", "svAnt", "lmAnt") == [0, 0, 1, 1, 1]
    assert _pedaco(i, "situacaoSv", "situacaoLm") == ["pendente_prazo", "pendente_prazo"]


def test_o_ano_que_fechou_sem_o_servico_fica_vencido_e_o_que_fechou_pela_metade_avisa(no_clone):
    i = no_clone["ano_anterior_sem_lavagem"]
    assert _pedaco(i, "situacaoSv", "situacaoLm", "lmAnt") == ["feito_periodo", "nao_feita_vencido", 0]
    i = no_clone["ano_anterior_incompleto"]
    assert _pedaco(i, "situacaoSv", "situacaoLm", "svAnt") == ["faltou_antes", "pendente_prazo", 2]


def test_a_virada_do_ano_no_dia_certo(no_clone):
    """O último dia do ano é a véspera do aniversário: o serviço do dia do aniversário já é do ano novo."""
    i = no_clone["no_dia_da_virada"]
    assert _pedaco(i, "ano", "ini", "sv1", "svAnt", "lm1", "lmAnt") == [2, "2026-12-07", 0, 1, 1, 0]
    i = no_clone["terceiro_ano"]                      # 29/02: o ano que não tem o dia usa o último de fevereiro
    assert _pedaco(i, "ano", "ini", "lim", "sv1", "svAnt") == [3, "2026-02-28", "2027-02-27", 1, 0]


def test_sem_data_sem_meta_e_antes_de_comecar(no_clone):
    assert _pedaco(no_clone["ainda_nao_mobilizou"], "ano", "ini", "exp", "situacaoSv") == [1, "2027-01-20", False, "pendente_prazo"]
    for nome in ("sem_mobilizacao", "data_quebrada"):
        assert _pedaco(no_clone[nome], "mob", "ini", "lim", "ano", "left", "situacaoSv") == [None, None, None, None, None, "sem_mobilizacao"], nome
    i = no_clone["sem_meta"]                          # sem meta a tela ainda mostra o tempo do contrato e o que foi feito
    assert _pedaco(i, "ano", "sv1", "svAnt", "pq1", "temMeta", "exp", "situacaoSv") == [2, 1, 1, 0, False, False, "regra_indefinida"]
    assert _pedaco(no_clone["so_lavagem"], "situacaoSv", "situacaoLm") == ["regra_indefinida", "pendente_prazo"]
    assert _pedaco(no_clone["meta_zero"], "situacaoSv", "situacaoLm") == ["pendente_prazo", "regra_indefinida"]


@pytest.mark.parametrize("nome", list(CASOS))
def test_o_servidor_diz_o_mesmo_ano_que_a_tela(no_clone, nome):
    assert {c: _no_servidor(nome)[c] for c in CAMPOS} == {c: no_clone[nome][c] for c in CAMPOS}


def test_os_indicadores_do_filtro_sao_os_mesmos_dos_dois_lados(html, tmp_path):
    saida = _rodar_no_node(html, tmp_path, _var(html, "ANALISE_IND") + """
var o = {}; Object.keys(ANALISE_IND).forEach(function(k){ o[k] = ANALISE_IND[k].t; }); console.log(JSON.stringify(o));""")
    assert json.loads(saida) == {k: v[0] for k, v in ANALISE_IND.items()}
    assert "sv_fora" not in ANALISE_IND and "sv_antes" in ANALISE_IND


# ── a tela do Farol ──
_BOL = ("zelPlural", "zelFrase", "ultimaDataLista", "analiseAddMeses", "analiseDiasEntre", "somarDias", "analiseAnoContrato", "analisePct",
        "bolLetra", "bolCelulaHtml", "bolTrilhoHtml", "bolPrazoHtml", "bolVistaHtml", "bolLegendaHtml", "bolMesesCabHtml", "bolSoma",
        "bolFaltaTxt", "bolServicoHtml")
_FAROL = """
var ui = { bolVista: 'qtd', ctrAbertos: {} };
function critEtiquetasHtml(){ return ''; } function linkSeguroHtml(){ return ''; }
function sv(data, tipo, extra){ return Object.assign({ data: data, tipo: tipo, origem: 'manual', id: data, empresa: 'Empresa Um' }, extra || {}); }
var RO = 'ROÇAGEM', LM = 'LIMPEZA DE MÓDULOS', PQ = 'PODA QUÍMICA';
function info(id, extra){ return Object.assign({ usina: {id: id, usina: 'Usina ' + id, cliente: 'Cliente Um'}, regra: null, temMeta: true, meses: 12,
  mob: '2025-06-15', ini: '2026-06-15', lim: '2027-06-14', ano: 2, exp: true, venceuHa: 175, minRocagens: 4, minLavagens: 2,
  sv1: 0, lm1: 0, pq1: 0, svAnt: 4, lmAnt: 2, svTotal: 0, lmTotal: 0, pqTotal: 0, ultimaSv: null, ultimaLm: null, nadaFeito: false,
  situacaoSv: 'pendente_prazo', situacaoLm: 'pendente_prazo', responsabilidadeCliente: false, timeline: [] }, extra || {}); }
"""


def _tela(html, tmp_path, fim):
    return json.loads(_rodar_no_node(html, tmp_path, _var(html, "BOL") + _FAROL + fim, _BOL + (
        "farolContas", "farolCelulaHtml", "farolPrazoHtml", "farolFaltaHtml", "analiseDetalheHtml", "farolLinhaHtml", "farolGruposDe",
        "farolGrupoHtml")))


def _celulas(linha):
    """{serviço: (cheias, vazias, vermelhas, texto)} da linha do Farol ou do escopo."""
    saida = {}
    for pedaco in linha.split('<span class="zel-bol-cel" data-rot="')[1:]:
        nome = pedaco[:pedaco.index('"')]
        texto = re.sub(r"<[^>]+>", " ", re.search(r"<small.*", pedaco, re.S).group(0).split("</small></span>")[0])
        saida[nome] = (pedaco.count("zel-bol--ok"), pedaco.count('<i class="zel-bol"></i>'), pedaco.count("zel-bol--venc"), " ".join(texto.split()))
    return saida


def test_uma_bolinha_por_servico_que_o_contrato_pede(html, tmp_path):
    r = _tela(html, tmp_path, """
var a = info('A', {sv1: 2, svTotal: 6, ultimaSv: '2026-11-07', situacaoLm: 'nao_feita_vencido', lmAnt: 0, pq1: 1, pqTotal: 3,
  timeline: [sv('2026-11-07', RO), sv('2026-10-01', PQ)]});
console.log(JSON.stringify({a: farolLinhaHtml(a, false), completa: farolLinhaHtml(info('B', {sv1: 5, lm1: 2, situacaoSv: 'feito_periodo'}), false),
  semMeta: farolLinhaHtml(info('C', {temMeta: false, minRocagens: null, minLavagens: null, sv1: 1, svTotal: 1, ultimaSv: '2026-12-01', lmTotal: 1, ultimaLm: '2025-12-07'}), false),
  semData: farolLinhaHtml(info('D', {mob: null, ini: null, lim: null, ano: null, svTotal: 2, situacaoSv: 'sem_mobilizacao', situacaoLm: 'sem_mobilizacao'}), false)}));""")
    a = _celulas(r["a"])
    assert a["Roçagem"] == (2, 2, 0, "2 de 4, há 30 d")
    assert a["Lavagem"] == (0, 0, 2, "0 de 2 ano anterior: 0 de 2")
    assert a["Poda química"] == (1, 0, 0, "1 feita, há 67 d")
    assert "2º ano, mês 6 de 12, faltam 189 d" in r["a"] and 'aria-expanded="false"' in r["a"] and "zel-farol-det" not in r["a"]
    b = _celulas(r["completa"])                       # a 5ª roçagem de quem pede 4 aparece: foi feita
    assert b["Roçagem"][:3] == (5, 0, 0) and b["Roçagem"][3].startswith("5 de 4") and "zel-tom-ok" in r["completa"]
    c = _celulas(r["semMeta"])
    assert c["Roçagem"] == (1, 0, 0, "1 feita, há 6 d") and c["Lavagem"][3] == "nenhuma neste ano, há 365 d"
    assert c["Poda química"] == (0, 0, 0, "não prevista")
    d = _celulas(r["semData"])                        # sem mobilização não há ano: conta tudo o que foi registrado, sem cobrar
    assert "sem data de mobilização" in r["semData"] and d["Roçagem"] == (2, 0, 0, "2 feitas") and "zel-bol--venc" not in r["semData"]


def test_os_meses_do_contrato_mostram_quando_cada_servico_foi_feito(html, tmp_path):
    r = _tela(html, tmp_path, """
ui.bolVista = 'tempo';
var a = info('A', {sv1: 2, lm1: 1, timeline: [sv('2026-06-15', RO), sv('2026-06-20', LM), sv('2026-11-07', RO), sv('2025-08-01', RO), sv('', RO), sv('2026-07-01', 'OUTRO')]});
console.log(JSON.stringify({a: farolLinhaHtml(a, false), feito: farolLinhaHtml(info('B', {sv1: 4, lm1: 2}), false),
  deve: farolLinhaHtml(info('C', {sv1: 3, lm1: 2, situacaoSv: 'faltou_antes', svAnt: 1}), false), semData: farolLinhaHtml(info('D', {mob: null}), false),
  cab: bolMesesCabHtml([1, 2, 3]), leg: bolLegendaHtml('x'), vista: bolVistaHtml()}));""")
    a = r["a"]
    marcas = re.findall(r'top:calc\((\d+)px\*var\(--k\)\)" title="([^"]+)">(\w)</i>', a)
    assert marcas == [("4", "Roçagem em 15/06/2026, Empresa Um", "R"), ("30", "Lavagem em 20/06/2026, Empresa Um", "L"),
                      ("4", "Roçagem em 07/11/2026, Empresa Um", "R")]                     # a do ano anterior e a sem data ficam fora
    assert "height:calc(58px" in a and "--meses:12" in a and 'class="zel-trilho-hoje"' in a
    assert "15/06/2026 a 14/06/2027" in a and "2 roçagens, 1 lavagem" in a and "zel-bol-cel" not in a
    assert "tudo feito" in r["feito"] and "ano anterior: roçagem 1 de 4" in r["deve"] and "não dá para montar os meses" in r["semData"]
    assert r["cab"].count("<span>") == 3 and "<b>R</b> roçagem" in r["leg"] and "zel-bol--ok" not in r["leg"]
    assert re.findall(r'data-bol-vista="(\w+)" aria-pressed="(\w+)"', r["vista"]) == [("qtd", "false"), ("tempo", "true")]


def test_o_cliente_soma_o_que_falta_e_o_detalhe_diz_o_ano_de_cada_servico(html, tmp_path):
    r = _tela(html, tmp_path, """
var a = info('A', {sv1: 6, lm1: 0}), b = info('B', {sv1: 1, lm1: 1}), c = info('C', {mob: null});
var g = farolGruposDe([a, b, c], false)[0]; var semMeta = farolGruposDe([info('D', {temMeta: false, minRocagens: null, minLavagens: null})], false)[0];
a.timeline = [sv('2026-11-07', RO), sv('2025-08-01', RO, {origem: 'planilha'}), sv('2025-01-01', LM), sv('', PQ)];
console.log(JSON.stringify({g: farolGrupoHtml(g, true, false), s: farolGrupoHtml(semMeta, false, false), aberta: farolLinhaHtml(a, true)}));""")
    # a que fez 6 de 4 vale 4: o excesso de uma não paga a falta da outra; a sem mobilização não entra
    assert re.findall(r'zel-bol-soma" data-rot="([^"]+)"[^>]*>([^<]+)<', r["g"]) == [("Roçagem", "5 de 8"), ("Lavagem", "1 de 4")]
    assert 'data-farol-grupo="Cliente Um"' in r["g"] and "3 usinas" in r["g"] and 'aria-expanded="true"' in r["g"]
    assert "Sem meta de contrato cadastrada" in r["s"] and "zel-bol-soma" not in r["s"]
    det = r["aberta"]
    for texto in ("neste ano de contrato", "1º ano de contrato", "antes da mobilização", "sem data de término", "2º, de 15/06/2026 a 14/06/2027"):
        assert texto in det, texto
    assert 'data-analise-lancar="A"' in det and det.count("data-analise-editar-servico") == 3 and 'data-analise-marcar-cliente="A"' in det


def test_os_filtros_do_farol_e_a_ordem(html):
    corpo = _funcao(html, "renderAnaliseServicos")
    assert "'flt-analise-situacao'" in corpo and "'flt-analise-tempo'" in corpo and "bolVistaHtml()" in corpo
    assert "flt-analise-periodo" not in html and "analiseIndicador" not in html
    assert "ui.analiseSituacao=''; ui.analiseTempo='';" in html and "ui.bolVista = b.getAttribute('data-bol-vista')" in html


# ── os Contratos Anuais ──
_CONTRATOS = """
state = { fornecedores: [], usinas: [{id: 'U1', usina: 'Usina A', cliente: 'Cliente Um', cidade: 'Cidade', uf: 'ES', areaHa: 12, numeroModulos: 3000}] };
function cotacaoEhExtra(id){ return id === 'X'; } function empresaEhDoContrato(e){ return e === 'Empresa Um'; }
function analiseUsinaInfo(u, t){ return { minRocagens: 4, minLavagens: 9 }; }
var c = {id: 'K1', nome: 'Contrato Um', fornecedorNome: 'Empresa Um', dataInicio: '2026-10-24', dataFim: '2027-10-23', escopo: [{}]};
var r = {fim: '2027-10-23', pct: 12, decorridos: 44, restantes: 320, nR: 7, nL: 5, alertas: 1, parcelas: [{}, {}, {}], pagas: [{}]};
var item = {id: 'I1', usinaId: 'U1', rocagem: true, lavagens: 2, areaHa: 10.5, modulos: 3000};
var s = {diasSemRocagem: 128, diasSemLavagem: 30, veg: 4, suj: 2, lavagensEsgotadas: true, lavagensAMais: 0, extras: 1};
var tl = {U1: [sv('2026-11-07', LM), sv('2026-11-20', LM), sv('2026-10-25', RO), sv('2026-01-01', RO), sv('2026-11-21', RO, {empresa: 'Outra'}), sv('2026-11-22', LM, {cotacaoId: 'X'})]};
function x(){ return {item: item, timeline: tl, contas: contratoContas(c, item, tl), s: s}; }
"""


def _contratos(html, tmp_path, fim):
    return json.loads(_rodar_no_node(html, tmp_path, _var(html, "BOL") + _FAROL + _CONTRATOS + fim, _BOL + (
        "menuMaisHtml", "itemMais", "contratoFornecedorNome", "contratoFim", "servicosDoContrato", "contratoContas", "contratoMeses", "contratoSomaTxt",
        "contratoCartaoHtml", "escopoUsina", "escopoUsinaNome", "ctrDiasHtml", "ctrEscopoLinhaHtml", "ctrEscopoDetalheHtml", "contratoSecoesHtml")))


def test_a_usina_do_contrato_com_as_bolinhas_e_as_acoes_nos_tres_pontos(html, tmp_path):
    """A roçagem é contínua para o fornecedor: a meta é a do contrato do cliente (4). A lavagem é a deste contrato (2)."""
    r = _contratos(html, tmp_path, """
var fechada = ctrEscopoLinhaHtml(c, x(), true), leitura = ctrEscopoLinhaHtml(c, x(), false); ui.ctrAbertos['K1|I1'] = true;
var aberta = ctrEscopoLinhaHtml(c, x(), true); ui.bolVista = 'tempo'; var tempo = ctrEscopoLinhaHtml(c, x(), true); item.rocagem = false; ui.bolVista = 'qtd'; ui.ctrAbertos = {};
console.log(JSON.stringify({e: fechada, leitura: leitura, aberta: aberta, tempo: tempo, so: ctrEscopoLinhaHtml(c, x(), true), meses: contratoMeses(c),
  secoes: contratoSecoesHtml('os', [['escopo', 'Usinas do escopo', 7, ''], ['os', 'OS do contrato', 5, '']])}));""")
    e, cel = r["e"], _celulas(r["e"])
    assert cel["Roçagem"] == (1, 3, 0, "1 de 4, há 128 d") and cel["Lavagem"][:3] == (2, 0, 0) and cel["Lavagem"][3].startswith("2 de 2, há 30 d")
    assert cel["Poda química"] == (0, 0, 0, "não prevista") and r["meses"] == 12
    assert "esgotadas" in e and "+1 extra" in e and "Atenção" in e and re.search(r"zel-tom-critico[^>]*>há 128 d", e)
    assert 'data-ctr-os-nova="K1|I1"' in e and 'data-ctr-escopo="K1|I1"' in e and "<td" not in e
    for acao in ("data-ctr-extra-nova", "data-ctr-servico", "data-ctr-escopo-editar", "data-ctr-escopo-excluir"):
        assert re.search(r'class="zel-mais-item[^"]*" %s="K1\|I1"' % acao, e), acao
    assert "data-ctr-os-nova" not in r["leitura"] and "data-ctr-escopo-excluir" not in r["leitura"]
    assert r["aberta"].count("deste contrato") == 3 and "de outra empresa" in r["aberta"] and "lavagem extra" in r["aberta"]
    assert "01/01/2026" not in r["aberta"]                                                  # antes da vigência
    assert r["tempo"].count('class="zel-marca"') == 3 and "3 roçagens" in r["tempo"] and "tudo feito" not in r["tempo"]
    assert _celulas(r["so"])["Roçagem"] == (1, 0, 0, "1 feita")                               # sem roçagem no contrato, sem meta
    assert re.search(r'class="chip active[^"]*" data-ctr-secao="os"', r["secoes"])


def test_o_cartao_do_contrato(html, tmp_path):
    r = _contratos(html, tmp_path, """
var contas = [contratoContas(c, item, tl)];
console.log(JSON.stringify({a: contratoCartaoHtml(c, r, true, contas),
  semData: contratoCartaoHtml(Object.assign({}, c, {id: 'K2', dataInicio: null, dataFim: null}), Object.assign({}, r, {alertas: 0, fim: null, restantes: null}), false, []),
  renovar: contratoCartaoHtml(c, Object.assign({}, r, {restantes: 40}), false, contas),
  venceu: contratoCartaoHtml(Object.assign({}, c, {dataInicio: '2025-11-01', dataFim: '2026-10-31'}), Object.assign({}, r, {fim: '2026-10-31', restantes: -37}), false, contas)}));""")
    a = r["a"]
    assert 'data-ctr-sel="K1"' in a and 'aria-pressed="true"' in a and "mês 2 de 12, até 23/10/2027" in a and "1 usina" in a
    assert "Roçagens 1 de 4, lavagens 2 de 2" in a and "1 alerta" in a and 'class="card' not in a
    assert "sem vigência" in r["semData"] and "alerta" not in r["semData"].replace("zel-tom-alerta", "")
    assert "faltam 40 d" in r["renovar"] and "terminou há 37 d" in r["venceu"] and "zel-vig--venc" in r["venceu"]
