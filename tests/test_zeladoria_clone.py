"""O clone do app do Radar (nexus/torres/zeladoria/clone/radar.html), limpo pelo ferramentas/zeladoria_limpar_clone.py.

Ele entra no repositório público sem o Supabase (sem endereço, sem chave, sem o carregador das CDNs) e sem e-mail de
gente; os nomes de colega o test_sem_nomes_no_repositorio.py cobre. Os dois marcadores são onde a torre, ao servir,
põe a configuração e a ponte (nexus/static/zeladoria/ponte.js)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
CLONE = RAIZ / "nexus" / "torres" / "zeladoria" / "clone" / "radar.html"


@pytest.fixture(scope="module")
def html():
    return CLONE.read_text(encoding="utf-8")


def test_sem_supabase(html):
    for proibido in ("supabase.co", "sb_publishable", "cdn.jsdelivr.net/npm/@supabase", "unpkg.com/@supabase",
                     "SUPABASE_URL", "SUPABASE_ANON_KEY"):
        assert proibido not in html, proibido
    assert html.count("window.supabase.createClient()") == 1


def test_marcadores(html):
    assert html.count("<!--ZELADORIA:CONFIG-->") == 1 and html.count("<!--ZELADORIA:PONTE-->") == 1
    assert html.index("<!--ZELADORIA:CONFIG-->") < html.index("<script")      # a configuração vem antes de tudo


def test_abre_na_aba_pedida(html):
    assert "tab: (window.ZELADORIA_ABA || 'overview')" in html


def test_sem_email_da_empresa(html):
    assert not re.search(r"[\w.+-]+@gridco\.com\.br", html, re.IGNORECASE)


def test_js_valido(html, tmp_path):
    if not shutil.which("node"):
        pytest.skip("sem node nesta máquina")
    scripts = re.findall(r"<script(?: id=\"[^\"]*\")?>(.*?)</script>", html, re.S)
    assert len(scripts) >= 2
    for i, js in enumerate(scripts):
        arq = tmp_path / f"s{i}.js"
        arq.write_text(js, encoding="utf-8")
        r = subprocess.run(["node", "--check", str(arq)], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-800:]


def test_origem_da_planilha_sem_nome_de_gente(html):
    """A planilha histórica levava o primeiro nome de quem a mantinha, no comentário e no valor gravado (`origem`).
    O valor passa a ser `planilha_historica`, aqui e nos dados copiados (a cópia aplica o mesmo de-para)."""
    assert "planilha_historica:1" in html and "origem='planilha_historica'" in html


def test_rota_da_equipe_casa_pelo_comeco(html):
    """O cronograma importado (arquivo do PCM) escreve "Rota do <supervisor>" com o nome de verdade: a regra que
    reconhecia a rota pelo nome não pode depender dele, senão as paradas da rota viram cotação."""
    assert "rota (do )?equipe" not in html
    # as 3 seguem sozinhas (31/12/2026): o import não hardcoda mais nome de fornecedor pra reconhecer um contrato
    # anual (pedido do HEAD — "Eco Clean" também tem contrato anual e não entrava, só os dois fixos de antes
    # entravam). Qualquer fornecedor de contrato anual ativo casa pelo nome (contratoDoExecutorTexto).
    assert html.count(r"/^\s*rota\b") == 3
    assert not re.search(r"/\^\\s\*rota\\b\|zlfornecedor\d\d\|zlfornecedor\d\d/i", html)
    # só sobra o hardcode nas duas telas do OS Creator (penalidadeExecutorOS e o de-para de escopo da OS), que são
    # outra funcionalidade (sugestão de executor ao criar OS), não o import do cronograma
    assert html.count("zlfornecedor05|zlfornecedor07") == 2


# ── o visual da Zeladoria (etapa 3, 03/11/2026): as três cores do Levi, as fontes do Nexus, sem emoji ──
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿⏩-⏺]")
VARIAVEIS_DO_CLONE = ("--bg", "--surface", "--surface-2", "--surface-sunken", "--border", "--ink", "--ink-2",
                      "--ink-muted", "--accent", "--accent-strong", "--accent-ink", "--accent-soft", "--good",
                      "--good-soft", "--warn", "--warn-soft", "--critical", "--critical-soft", "--info", "--info-soft",
                      "--frozen", "--frozen-soft", "--neutral-pill", "--shadow", "--fx-aberto", "--fx-prov")


def _paleta(html):
    m = re.search(r'<style id="zeladoria-paleta">(.*?)</style>', html, re.S)
    assert m, "sem a paleta da Zeladoria"
    blocos = re.findall(r':root\[data-theme\]\s*\{([^}]*)\}', m.group(1))
    assert len(blocos) == 1, "a paleta é um bloco só: os tokens do Nexus é que mudam com o tema"
    return m.group(1), dict(re.findall(r"(--[a-z0-9-]+)\s*:\s*([^;]+);", blocos[0]))


def _tokens_do_nexus():
    css = (Path(__file__).resolve().parent.parent / "nexus" / "static" / "nexus.css").read_text(encoding="utf-8")
    return set(re.findall(r"(--[a-z0-9-]+)\s*:", css[:css.index("*{box-sizing:border-box}")]))


def test_sem_emoji(html):
    achados = sorted({c for c in EMOJI.findall(html)})
    assert not achados, [f"U+{ord(c):04X}" for c in achados]


def test_a_paleta_e_a_do_nexus(html):
    """Levi, 03/11/2026: "bote aquele azul nexus para ficar no padrão nexus de planilha e cards". Cada variável do clone
    aponta para um token do nexus.css; o --info tem o mesmo nome nos dois e vem do Nexus (a torre põe os tokens)."""
    texto, v = _paleta(html)
    tokens = _tokens_do_nexus()
    assert set(VARIAVEIS_DO_CLONE) - {"--info"} <= set(v), set(VARIAVEIS_DO_CLONE) - set(v)
    assert "--info" not in v and "--info" in tokens
    for nome, valor in v.items():
        usados = re.findall(r"var\((--[a-z0-9-]+)\)", valor)
        assert usados and set(usados) <= tokens, (nome, valor)
    assert v["--bg"] == "var(--fundo)" and v["--surface"] == "var(--superficie)" and v["--accent"] == "var(--verde)"
    assert not re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", texto)                 # nenhuma cor fixa: só token
    assert "zel-preto" not in html and "zel-lima" not in html and "zel-azul" not in html


def test_paleta_depois_do_css_do_clone(html):
    cabeca = html[:html.index("</head>")]
    assert cabeca.rindex('<style id="zeladoria-paleta">') > cabeca.index("<style>")     # vem depois, e vence


def test_fontes_do_nexus(html):
    assert "family=Poppins" in html and "family=Raleway" in html
    assert "family=Inter" not in html and '"Inter"' not in html and "font-family:Inter" not in html


def test_css_sem_cor_fixa_fora_da_paleta(html):
    css = "".join(re.findall(r"<style>(.*?)</style>", html, re.S))           # o CSS do clone, sem a paleta
    regras = re.sub(r"--[a-z0-9-]+\s*:[^;]+;", "", css)
    assert not re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", regras)


def test_cores_de_aviso_do_js_viram_variavel(html):
    """O relatório de impressão fica de fora: a folha é sempre papel branco, nos dois temas (DESIGN.md)."""
    ini = html.index("var css = '@page{size:A4 landscape")
    html = html[:ini] + html[html.index("';\n", ini) + 3:]
    html = re.sub(r"--[a-zA-Z0-9-]+\s*:[^;]+;", "", html)          # as definições da paleta (a original, vencida)
    # a cor de DADO fica igual nos dois temas: o avatar de cada pessoa e a escala de dias de atraso
    html = re.sub(r"var AVATAR_COLORS = \[[^\]]*\];|function raCorFaixa\(f\)\{[^\n]*", "", html)
    for fixa in ("rgb(196,61,48)", "rgb(185,112,11)", "rgb(46,158,82)", "#5b5fc7", "#2e9e52", "#c43d30", "#b9700b",
                 "#d9921c", "#5c9a22"):
        assert fixa not in html.lower(), fixa


def test_o_tema_vem_do_nexus(html):
    assert "var t = window.ZELADORIA_TEMA || localStorage.getItem('rf_tema');" in html


def test_o_carregamento_e_discreto(html):
    """Levi, 05/11/2026: "tire esse carregamento feio sempre carrega!". A tela inteira com o G saiu."""
    corpo = html[html.index("function renderCarregando(){"):]
    corpo = corpo[:corpo.index("}")]
    assert '<div class="zel-carregando">Carregando a Zeladoria' in corpo and "auth-loading" not in corpo


def test_o_card_do_fornecedor_e_a_visao_de_75(html):
    """Levi, 05/11/2026: "em fornecedores as palavras estão passando os cards" e "a mesma visão que tenho quando o
    zoom está em 75%". Só no desktop: no celular o tamanho é o de sempre."""
    texto, _v = _paleta(html)
    assert "minmax(320px, 1fr)" in texto and ".forn-card .top { flex-wrap: wrap; }" in texto
    assert re.search(r"@media \(min-width: 1000px\) \{ html \{ zoom: 0\.75; \} \}", texto)


# ── a decisão do Head e a Lixeira (07/12/2026): o código do clone rodado no node, com dado fictício ──
def _funcao(html, nome):
    """O texto da função de topo `nome`: de uma linha só, ou até o `}` na coluna 0."""
    ini = html.index(f"\nfunction {nome}(") + 1
    linha = html[ini:html.index("\n", ini)]
    if linha.rstrip().endswith("}"):
        return linha
    return html[ini:html.index("\n}\n", ini) + 2]


def _rodar_no_node(html, tmp_path, cenario, extras=()):
    if not shutil.which("node"):
        pytest.skip("sem node nesta máquina")
    farol = re.search(r"\nvar FAROL_BLOQUEIA_APROVACAO = [^\n]*", html).group(0)
    funcoes = ("esc", "fmtMoney", "fmtDate", "fornecedorById", "nomeFornecedor", "tipoFornecedor", "groupKeyOf",
               "usinaById", "rotuloUsina", "farolQueTravaEscolha", "onEscolherFornecedor", "onMudarStatusCotacao",
               "lixeiraItens", "periodoById", "escolhidoDaRodada", "recusaDoAnalista", *extras)
    js = "\n".join([
        "var state, currentUserPapel, toasts = [], salvou = 0;",
        "function hoje(){ return '2026-12-07'; } function whoami(){ return 'teste'; }",
        "function persist(){ salvou++; } function showToast(m){ toasts.push(m); }",
        "function farolFornecedor(id){ var f = fornecedorById(id); return (f && f.farol) || 'Liberado'; }",
        "function usinaNomeDaOS(){ return ''; } function fornecedorDaOS(){ return ''; }",
        farol, *(_funcao(html, n) for n in funcoes), cenario])
    arq = tmp_path / "cenario.js"
    arq.write_text(js, encoding="utf-8")
    r = subprocess.run(["node", str(arq)], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr[-1500:]
    return r.stdout


_COTACOES = """
function cot(id, forn, analista, head, extra){ return Object.assign({id: id, fornecedorId: forn, usina: 'Usina A', servico: 'Roçagem',
  periodoId: 'P1', statusAnalista: analista, statusHead: head, excluido: false}, extra || {}); }
var APR = 'Aprovado p/ Head Zeladoria', AGU = 'Aguardando Decisão';
function novoEstado(){ return { log: [], fornecedores: [
    {id: 'F1', empresa: 'Empresa Um'}, {id: 'F2', empresa: 'Empresa Dois'}, {id: 'F3', empresa: 'Empresa Tres'},
    {id: 'F4', empresa: 'Empresa Quatro', tipo: 'Primarizado', farol: 'Não Liberado'}],
  cotacoes: [cot('C1', 'F1', APR, AGU), cot('C2', 'F2', APR, AGU), cot('C3', 'F3', 'Aguardando Análise', AGU),
    cot('C4', 'F4', APR, AGU, {periodoId: 'P2'}), cot('C5', 'F1', APR, AGU, {periodoId: 'P2'})] }; }
function seletor(kind, id, valor){ var a = {'data-kind': kind, 'data-cotid': id}; return {value: valor, getAttribute: function(k){ return a[k]; }}; }
function status(id){ return state.cotacoes.find(function(c){ return c.id === id; }).statusHead; }
"""


def test_so_o_head_escolhe_o_fornecedor_no_historico(html, tmp_path):
    """O seletor "Head da Zeladoria" do Histórico de Cotações deixava o Analista marcar "Fornecedor Escolhido", e os
    concorrentes ficavam aguardando o Head para sempre (a revisão de 07/12/2026). Agora segue a Fila de Aprovação."""
    saida = _rodar_no_node(html, tmp_path, _COTACOES + r"""
var r = {};
state = novoEstado(); currentUserPapel = 'ANALISTA';
var s = seletor('head', 'C1', 'Fornecedor Escolhido'); onMudarStatusCotacao(s);
r.analista = [status('C1'), s.value, salvou, toasts.pop()];
var a = seletor('analista', 'C3', APR); onMudarStatusCotacao(a);
r.analista_aprova = [state.cotacoes[2].statusAnalista, salvou];
state = novoEstado(); currentUserPapel = 'HEAD'; salvou = 0;
onMudarStatusCotacao(seletor('head', 'C1', 'Fornecedor Escolhido'));
r.head = [status('C1'), status('C2'), status('C3'), salvou];
var s2 = seletor('head', 'C2', 'Fornecedor Escolhido'); onMudarStatusCotacao(s2);
r.segundo = [status('C2'), s2.value, toasts.pop()];
onMudarStatusCotacao(seletor('head', 'C3', 'Fornecedor Escolhido'));
r.sem_aprovacao = [status('C3'), toasts.pop()];
onMudarStatusCotacao(seletor('head', 'C4', 'Fornecedor Escolhido'));
r.farol = [status('C4'), toasts.pop()];
onMudarStatusCotacao(seletor('head', 'C4', 'Não Escolhido'));
r.nao_escolhido = status('C4');
console.log(JSON.stringify(r));
""")
    import json
    r = json.loads(saida)
    assert r["analista"][:3] == ["Aguardando Decisão", "Aguardando Decisão", 0] and "Só o Head" in r["analista"][3]
    assert r["analista_aprova"] == ["Aprovado p/ Head Zeladoria", 1]      # o lado do Analista segue livre
    assert r["head"] == ["Fornecedor Escolhido", "Não Escolhido", "Aguardando Decisão", 1]
    assert r["segundo"][:2] == ["Não Escolhido", "Não Escolhido"] and "já é o escolhido" in r["segundo"][2]
    assert r["sem_aprovacao"][0] == "Aguardando Decisão" and "ainda não foi aprovada" in r["sem_aprovacao"][1]
    assert r["farol"][0] == "Aguardando Decisão" and "Não Liberado" in r["farol"][1]
    assert r["nao_escolhido"] == "Não Escolhido"


def test_a_lixeira_mostra_tudo_que_diz_mandar_para_ela(html, tmp_path):
    """Seis tipos diziam "movido para a lixeira" e não apareciam nela (a revisão de 07/12/2026); a contagem do menu
    também somava à parte. Todo tipo que o excluirItem aceita aparece na lista, e a contagem é a lista."""
    tipos_do_excluir = set(re.findall(r"excluirItem\('([a-z]+)'", html))
    saida = _rodar_no_node(html, tmp_path, r"""
var X = {excluido: true, excluidoEm: '2026-12-07', excluidoPor: 'teste'};
function ex(o){ return Object.assign({}, X, o); }
state = { fornecedores: [{id: 'F1', empresa: 'Empresa Um', documentos: []}], cotacoes: [], usinas: [{id: 'U1', usina: 'Usina A', cliente: ''}],
  colaboradores: [ex({id: 1, nome: 'Pessoa Ficticia', fornecedorIds: ['F1']})],
  gastosEquipe: [ex({id: 'GJ-0001', data: '2026-12-01', tipoGasto: 'Diesel', valor: 10, fornecedorId: 'F1'})],
  orcamentoEquipeSemanal: [ex({id: 'S1', dataInicio: '2026-12-01', dataFim: '2026-12-07', totalPrevisto: 100})],
  simulacoesAprovacao: [ex({id: 'SIM-0001', nome: 'Cenario', itens: [1, 2]})],
  rotaEquipe: [ex({id: 'RJ-001', usinaId: 'U1', dataInicio: '2026-12-02'})],
  servicosZeladoria: [ex({id: 'SZ1', usinaId: 'U1', tipo: 'Lavagem', dataTermino: '2026-12-03', empresa: 'Empresa Um'}),
    {id: 'SZ2', usinaId: 'U1', tipo: 'Lavagem', excluido: false}] };
console.log(JSON.stringify(lixeiraItens()));
""")
    import json
    itens = json.loads(saida)
    tipos = {i["tipo"] for i in itens}
    seis = {"colaborador", "gastoequipe", "orcamentoequipesemanal", "simulacaoaprovacao", "rotaequipe", "servicozeladoria"}
    assert tipos == seis and len(itens) == 6
    assert seis <= tipos_do_excluir
    assert all(i["label"] and i["excluidoPor"] == "teste" for i in itens)
    assert "var lixeiraCount = lixeiraItens().length;" in html
    chips = html[html.index("function renderLixeira(){"):]
    chips = chips[:chips.index("var html")]
    for t in tipos_do_excluir - {"documento"}:
        assert f"['{t}'," in chips, f"o tipo {t} vai para a lixeira mas não tem filtro nela"



# ── a escolha do Head, de novo (10/12/2026): dois escolhidos na mesma rodada e o Analista mexendo no que já foi
#    decidido. A rodada fecha sozinha quando o Head escolhe, e a exceção do farol vale para a cotação, não para a empresa
_DECISAO = ("setAnalistaStatus", "onDesfazerDecisaoHead", "onSalvarExcecaoAprovacao")


def test_a_rodada_tem_um_escolhido_so(html, tmp_path):
    """Com um escolhido na rodada, escolher outro pelo botão da fila (onEscolherFornecedor) deixava dois "Fornecedor
    Escolhido" no mesmo grupo (a sonda de 10/12/2026). Agora recusa, e o primeiro fica."""
    saida = _rodar_no_node(html, tmp_path, _COTACOES + r"""
state = novoEstado(); state.periodos = [{id: 'P1', status: 'Aberto'}, {id: 'P2', status: 'Aberto'}];
currentUserPapel = 'HEAD';
onEscolherFornecedor('C1'); var fechou = state.periodos[0].status;
state.cotacoes[1].statusHead = AGU;                  // o concorrente reaberto à mão, como na sonda
onEscolherFornecedor('C2');
var r = {c1: status('C1'), c2: status('C2'), toast: toasts.pop(), fechou: fechou};
onDesfazerDecisaoHead('C1'); r.reabriu = state.periodos[0].status; r.depois = [status('C1'), status('C2')];
console.log(JSON.stringify(r));
""", _DECISAO)
    import json
    r = json.loads(saida)
    assert r["c1"] == "Fornecedor Escolhido" and r["c2"] == "Aguardando Decisão"
    assert "já é o escolhido" in r["toast"]
    assert r["fechou"] == "Fechado" and r["reabriu"] == "Aberto"           # a rodada fecha e reabre com a decisão
    assert r["depois"] == ["Aguardando Decisão", "Aguardando Decisão"]


def test_o_analista_nao_mexe_no_que_o_head_decidiu(html, tmp_path):
    """O Aprovar p/ Head numa rodada já decidida punha mais um concorrente na frente do Head, e o seletor do Analista
    no Histórico de Cotações tirava a aprovação da cotação escolhida (a sonda de 10/12/2026)."""
    saida = _rodar_no_node(html, tmp_path, _COTACOES + r"""
state = novoEstado(); state.periodos = [{id: 'P1', status: 'Aberto'}];
currentUserPapel = 'HEAD'; onEscolherFornecedor('C1');
currentUserPapel = 'ANALISTA'; salvou = 0;
var r = {};
setAnalistaStatus('C3', APR); r.aprovar = [state.cotacoes[2].statusAnalista, toasts.pop(), salvou];
var s = seletor('analista', 'C1', 'Reprovado'); onMudarStatusCotacao(s);
r.seletor = [state.cotacoes[0].statusAnalista, s.value, toasts.pop(), salvou];
var s3 = seletor('analista', 'C3', APR); onMudarStatusCotacao(s3);
r.seletor_aprovar = [state.cotacoes[2].statusAnalista, s3.value];
setAnalistaStatus('C3', 'Reprovado'); r.reprovar_aberta = state.cotacoes[2].statusAnalista;
console.log(JSON.stringify(r));
""", _DECISAO)
    import json
    r = json.loads(saida)
    assert r["aprovar"][0] == "Aguardando Análise" and "desfaça a decisão" in r["aprovar"][1] and r["aprovar"][2] == 0
    assert r["seletor"][:2] == ["Aprovado p/ Head Zeladoria", "Aprovado p/ Head Zeladoria"] and r["seletor"][3] == 0
    assert "desfaça a decisão" in r["seletor"][2]
    assert r["seletor_aprovar"] == ["Aguardando Análise", "Aguardando Análise"]
    assert r["reprovar_aberta"] == "Reprovado"                  # reprovar a que ficou de fora segue livre


def test_a_excecao_do_farol_vale_para_a_cotacao(html, tmp_path):
    """A exceção marcava a empresa (excecaoLiberada) e liberava todas as cotações dela, para sempre. Agora fica no
    log da cotação escolhida, e a próxima cotação da mesma empresa volta a travar."""
    saida = _rodar_no_node(html, tmp_path, _COTACOES + r"""
state = novoEstado(); state.periodos = [];
state.cotacoes.push(cot('C6', 'F4', APR, AGU, {periodoId: 'P3'}));
var campos = {'exc-motivo': {value: 'motivo de teste'}};
var overlay = {getAttribute: function(){ return 'C4'; }, classList: {remove: function(){}}};
global.document = {getElementById: function(id){ return id === 'overlay-excecao' ? overlay : campos[id]; }};
currentUserPapel = 'HEAD';
onSalvarExcecaoAprovacao();
var f4 = state.fornecedores[3], log = state.log.filter(function(l){ return l.acao === 'liberar-excecao'; })[0];
var c6 = state.cotacoes.filter(function(c){ return c.id === 'C6'; })[0];
console.log(JSON.stringify({c4: status('C4'), empresa: !!f4.excecaoLiberada, log: [log.cotacao, log.obs], c6: farolQueTravaEscolha(c6)}));
""", _DECISAO)
    import json
    r = json.loads(saida)
    assert r["c4"] == "Fornecedor Escolhido" and r["empresa"] is False
    assert r["log"] == ["C4", "motivo de teste"] and r["c6"] == "Não Liberado"


def test_a_subaba_troca_mesmo_quando_muda_a_aba_do_radar(html, tmp_path):
    """10/12/2026, na cópia de prova: em Serviços, clicar em Feitos voltava para Em andamento (e em Cotações, Fechadas
    voltava para Analista), porque o clique trocava a sub-aba e não a aba do Radar, e o resolvedor lia isso como um
    atalho de dentro do clone. Um atalho de verdade (ui.tab = 'financeiro') sai da família."""
    familias = re.search(r"\nvar FAMILIAS = \{.*?\n\};", html, re.S).group(0)
    saida = _rodar_no_node(html, tmp_path, familias + r"""
var ui = {}, r = {}; window = {}; currentUserPapel = 'HEAD';
function podeVerAba(){ return true; }
ui = { tab: 'fam-servicos' }; familiaResolver(); r.inicio = [ui.sub, ui.tab];
familiaIrPara('feitos'); r.feitos = [ui.sub, ui.tab];
familiaIrPara('ranking'); r.ranking = [ui.sub, ui.tab];
ui = { tab: 'fam-cotacoes' }; familiaResolver(); r.head = [ui.sub, ui.tab];
familiaIrPara('tabela'); r.tabela = [ui.sub, ui.tab];
familiaIrPara('fechadas'); r.saiu = [ui.sub, ui.tab];
ui = { tab: 'fam-cotacoes' }; window.ZELADORIA_SUB = 'fechadas'; familiaResolver(); r.antiga = [ui.sub, ui.tab]; window = {};
ui = { tab: 'fam-cotacoes' }; familiaResolver();
ui.tab = 'financeiro'; familiaResolver(); r.atalho = [ui.familia, ui.tab];
console.log(JSON.stringify(r));
""", extras=("familiaSubsVisiveis", "familiaResolver", "familiaIrPara"))
    r = json.loads(saida)
    assert r["inicio"] == ["andamento", "andamento"]
    assert r["feitos"] == ["feitos", "historico"] and r["ranking"] == ["ranking", "historico"]
    assert r["head"] == ["head", "aprovacao"] and r["tabela"] == ["tabela", "cotacoes"]
    # 11/12/2026: as Rodadas encerradas foram para Todas as cotações; a sub-aba saiu, e o endereço salvo abre o histórico
    assert r["saiu"] == ["tabela", "cotacoes"] and r["antiga"] == ["tabela", "cotacoes"]
    assert [x for x in re.findall(r"\{ id: '(\w+)'", familias)][:4] == ["abertas", "analista", "head", "tabela"]
    assert r["atalho"] == [None, "financeiro"]


# ── as etapas marcadas pelo Nexus (11/12/2026, nexus/zeladoria/etapas_auto.py) ──
def test_a_etapa_marcada_pelo_nexus_diz_de_onde_veio(html, tmp_path):
    """Ao lado da data, a origem da etapa que o servidor marcou; a marcada à mão, só a data; com a OS aberta, o fim
    mostra o último RDO do link."""
    origem = re.search(r"\nvar ORIGEM_AUTO = [^\n]*", html).group(0)
    saida = _rodar_no_node(html, tmp_path, origem + r"""
var c = { dataExecucaoInicio: '2026-12-08', dataExecucaoFim: null, etapas: {
  execucaoInicio: {previsto: null, auto: 'apr'}, documentosSeguranca: {feito: true, data: '2026-12-08', auto: 'apr'},
  osVistoriaInterna: {feito: true, data: '2026-12-01', manual: true},
  agendamento: {feito: true, dataInicio: '2026-12-08', dataFim: '2026-12-15', auto: 'prazo'},
  execucaoFim: {ultimoRdo: '2026-12-10'} } };
console.log(JSON.stringify(['execucaoInicio', 'documentosSeguranca', 'osVistoriaInterna', 'agendamento', 'execucaoFim']
  .map(function(k){ return etapaDataLabel(c, k); })));
""", extras=("etapaOrigem", "etapaPrevisto", "etapaDataLabel"))
    assert json.loads(saida) == ["08/12/2026 · pela APR do link", "08/12/2026 · pela APR do link", "01/12/2026",
                                 "08/12/2026 a 15/12/2026 · pelo prazo do link", "último RDO 10/12/2026"]


def test_marcar_ou_desmarcar_pela_tela_vira_manual(html):
    """A volta do servidor nunca passa por cima do que alguém mexeu: toda gravação de etapa pela tela leva `manual`."""
    salvar, desmarcar = _funcao(html, "onSalvarEtapa"), _funcao(html, "onDesmarcarEtapa")
    assert len(re.findall(r"manual: ?true", salvar)) == 5 and len(re.findall(r"manual: ?true", desmarcar)) == 1


# ── o Kanban de Em andamento por situação e o resumo do cronograma (11/12/2026) ──
_SERVICOS_KB = r"""
function serv(id, ini, fim, extra){
  var o = Object.assign({id: id, fornecedorId: 'F1', dataExecucaoInicio: ini, dataExecucaoFim: fim, etapas: {}}, extra || {});
  return { grupo: {usina: 'Usina ' + id, servico: 'ROÇAGEM'}, cotacao: o, faseAtualIdx: 0,
    fases: [{label: 'Preparação (documentos)', concluidas: 0, total: 1}],
    etapas: [{key: 'documentosSeguranca', label: 'Documentos de segurança', feito: false},
             {key: 'execucaoInicio', label: 'Início do serviço', feito: !!ini}, {key: 'execucaoFim', label: 'Fim do serviço', feito: !!fim}] };
}
state = { fornecedores: [{id: 'F1', empresa: 'Empresa Um'}] };
var lista = [serv('A', null, null, {dataPrevista: '2026-12-20'}), serv('B', null, null, {dataPrevista: '2026-12-01'}),
  serv('C', '2026-12-02', null), serv('D', '2026-11-20', '2026-11-30'), serv('E', null, null)];
"""


def test_o_kanban_de_em_andamento_e_por_situacao(html, tmp_path):
    """Levi, 11/12/2026: "muito pequeno... não entendi muito bem esse Kanban". As colunas eram as quatro fases, e os 132
    serviços caíam todos em "Preparação" (a fase atual é a 1ª com etapa aberta, e o Contrato com o jurídico quase nunca
    se marca). Agora a coluna é onde o serviço está: a começar, em execução, executado e falta fechar; o atrasado
    primeiro; a letra pela classe (nada de tamanho fixo, que o zoom de 75% encolhia para 7 px)."""
    situacoes = re.search(r"\nvar KANBAN_SITUACOES = \[.*?\n\];", html, re.S).group(0)
    saida = _rodar_no_node(html, tmp_path, situacoes + _SERVICOS_KB + r"""
var h = renderAndamentoKanban(lista);
console.log(JSON.stringify({ sit: lista.map(andamentoSituacao), html: h }));
""", extras=("zelFrase", "zelPlural", "etapaPrevisto", "andamentoPrevisto", "andamentoFaltas", "faseCurta",
             "andamentoEstado", "andamentoAtrasoHtml", "andamentoSituacao", "andamentoChave", "andamentoQuem",
             "andamentoKanbanCardHtml", "renderAndamentoKanban"))
    r = json.loads(saida)
    assert r["sit"] == ["comecar", "comecar", "execucao", "fechar", "comecar"]
    colunas = dict(re.findall(r'data-kanban-coluna="(\w+)"(.*?)(?=data-kanban-coluna="|$)', r["html"], re.S))
    assert list(colunas) == ["comecar", "execucao", "fechar"]
    assert re.findall(r'data-kb-ir="cot:(\w)"', colunas["comecar"]) == ["B", "A", "E"]     # o atrasado, a data, o sem data
    assert re.findall(r'data-kb-ir="cot:(\w)"', colunas["execucao"]) == ["C"]
    assert re.findall(r'data-kb-ir="cot:(\w)"', colunas["fechar"]) == ["D"]
    assert "Devia ter começado em 01/12" in colunas["comecar"] and "Executado em 30/11" in colunas["fechar"]
    assert "font-size" not in r["html"] and "Usina B" in r["html"] and "Roçagem" in r["html"]


_ITENS_TL = r"""
var TL_COR = {'ROÇAGEM': [46, 158, 82]};
var TL_STATUS_LABEL = {feito: 'Finalizado', execucao: 'Em andamento', confirmado: 'Planejado'};
function item(n, extra){ return Object.assign({chave: 'os:' + n, usinaNome: 'Usina ' + n, servico: 'ROÇAGEM', inicio: '2026-10-24',
  fim: '2026-11-25', planIni: '2026-10-24', planFim: '2026-11-25', fonte: 'os', fonteLabel: 'Empresa Um', status: 'feito'}, extra || {}); }
var itens = [item(1, {realIni: '2026-10-22', realFim: '2026-11-25'}),
  item(2, {realIni: '2026-11-13', status: 'execucao', atrasado: true}),
  item(3, {partes: [['2026-12-01', '2026-12-03'], ['2026-12-08', '2026-12-10']], status: 'confirmado', emergencial: true})];
for (var n = 4; n <= 10; n++) itens.push(item(n));
"""


def test_o_resumo_do_cronograma_com_uma_letra_so(html, tmp_path):
    """Levi, 11/12/2026: "o jeito que tá cabendo tá meio quebrado, tem uma fonte que tá menor que a outra". A tabela
    vinha em duas metades que não cabiam (rolava de lado dentro de cada uma), as datas na fonte mono e a situação num
    tamanho fixo menor. Agora uma tabela só enquanto duas não cabem, o período numa linha ("24/10 a 25/11"), o real em
    aberto como "desde", e nenhum tamanho de letra escrito na linha."""
    saida = _rodar_no_node(html, tmp_path, _ITENS_TL + r"""
var ui = {familia: 'fam-servicos'}; window = {innerWidth: 1227};
var uma = resumoLinhaDoTempoHtml(itens, 'andamento', false);
window = {innerWidth: 1900};
var duas = resumoLinhaDoTempoHtml(itens, 'andamento', false);
console.log(JSON.stringify({ uma: uma, tabelasLarga: duas.split('<table').length - 1 }));
""", extras=("zelPlural", "nomeServicoCurto", "resumoLinhaDoTempoHtml"))
    r = json.loads(saida)
    h = r["uma"]
    assert h.count("<table") == 1 and r["tabelasLarga"] == 2
    assert "font-size" not in h and 'class="mono"' not in h
    assert "24/10 a 25/11" in h and "22/10 a 25/11" in h and "desde 13/11" in h
    assert h.count('class="tl-res-per"') >= 2 and "01/12 a 03/12" in h and "08/12 a 10/12" in h
    assert h.count("tl-res-atraso") == 1 and "emergencial" in h and "Em andamento" in h
    assert h.count('data-tl-resumo-item="') == 10


def test_pdf_do_cronograma_marca_standby(html, tmp_path):
    """Pedido do HEAD (29/12/2026): "quero que se tenha standby, saia como standby" — a barra do item em Standby saía
    no PDF do cronograma igual uma barra normal (a cor do serviço, com os trechos de planejado/atraso por baixo), sem
    nenhuma marca; só na tela (o Gantt do app) é que aparecia "STANDBY" em laranja. Agora o PDF desenha a mesma barra
    sólida laranja com "STANDBY" escrito (sem os trechos por baixo), e a legenda do rodapé ganha o item."""
    saida = _rodar_no_node(html, tmp_path, r"""
var TL_COR = {'ROÇAGEM': [46, 158, 82]};
var MESES_PT = ['janeiro','fevereiro','março','abril','maio','junho','julho','agosto','setembro','outubro','novembro','dezembro'];
function usinaPorNome(){ return null; }
function mapaCriticidadePorUsina(){ return {}; }
function item(over){ return Object.assign({ usinaId: null, usinaNome: 'Usina A', servico: 'ROÇAGEM', fonteLabel: 'Empresa Um',
  inicio: '2026-12-01', fim: '2026-12-10', planIni: '2026-12-01', planFim: '2026-12-10', realIni: null, realFim: null,
  partes: null, status: 'confirmado', atrasado: false, segmentos: [{de: '2026-12-01', ate: '2026-12-10', tipo: 'plan'}] }, over || {}); }
var normal = item({});
var standby = item({ status: 'standby', obs: 'Fornecedor sem pagamento, avisou que ia parar',
  segmentos: [{de: '2026-12-01', ate: '2026-12-10', tipo: 'atraso'}] });
var ini = '2026-11-24', dias = 91;
_tlExportDados = { ini: ini, fim: somarDias(ini, dias - 1), dias: dias, semanas: 13, itens: [normal, standby] };
var r = htmlExportCronograma({});
console.log(JSON.stringify({ html: r.html }));
""", extras=("somarDias", "analiseDiasEntre", "estiloSegmentoTL", "htmlExportCronograma", "rotuloEquipePlanejamento"))
    r = json.loads(saida)
    h = r["html"]
    assert h.count(">STANDBY<") == 1
    assert "Fornecedor sem pagamento, avisou que ia parar" in h
    assert h.count("#ef9a1a") >= 3          # a barra (borda + fundo) e a legenda
    assert "standby (parado)" in h
    assert 'class="seg"' in h               # o item normal continua com os trechos de sempre


def test_pdf_do_cronograma_renomeia_equipe_so_na_tela(html, tmp_path):
    """Pedido do HEAD (29/12/2026): no Planejamento, "Rota da Equipe" (toda parada da rota, hoje a equipe do
    Lafaete) deve aparecer como "Equipe Lafaete", e o fornecedor "Joel Sudeste" como "Equipe Joel" — só nessa
    tela (Gantt, resumo, filtro, PDF); o cadastro continua com o nome de sempre em Rondas/Cotações/Financeiro."""
    saida = _rodar_no_node(html, tmp_path, r"""
var TL_COR = {'ROÇAGEM': [46, 158, 82]};
var MESES_PT = ['janeiro','fevereiro','março','abril','maio','junho','julho','agosto','setembro','outubro','novembro','dezembro'];
function usinaPorNome(){ return null; }
function mapaCriticidadePorUsina(){ return {}; }
function item(over){ return Object.assign({ usinaId: null, usinaNome: 'Usina A', servico: 'ROÇAGEM', fonte: 'cotacao', fonteLabel: 'Empresa Um',
  inicio: '2026-12-01', fim: '2026-12-10', planIni: '2026-12-01', planFim: '2026-12-10', realIni: null, realFim: null,
  partes: null, status: 'confirmado', atrasado: false, segmentos: [{de: '2026-12-01', ate: '2026-12-10', tipo: 'plan'}] }, over || {}); }
var rota = item({ usinaNome: 'Usina B', fonte: 'rota', fonteLabel: 'Rota da Equipe' });
var joel = item({ usinaNome: 'Usina C', fonte: 'planejado', fonteLabel: 'Joel Sudeste' });
var outro = item({ usinaNome: 'Usina D', fonte: 'cotacao', fonteLabel: 'Outro Fornecedor' });
var ini = '2026-11-24', dias = 91;
_tlExportDados = { ini: ini, fim: somarDias(ini, dias - 1), dias: dias, semanas: 13, itens: [rota, joel, outro] };
var r = htmlExportCronograma({});
console.log(JSON.stringify({ html: r.html }));
""", extras=("somarDias", "analiseDiasEntre", "estiloSegmentoTL", "htmlExportCronograma", "rotuloEquipePlanejamento"))
    r = json.loads(saida)
    h = r["html"]
    assert "Equipe Lafaete" in h and "Rota da Equipe" not in h
    assert "Equipe Joel" in h and "Joel Sudeste" not in h
    assert "Outro Fornecedor" in h


def test_rotulo_equipe_planejamento_nao_mexe_fora_do_fonteLabel_esperado(html, tmp_path):
    saida = _rodar_no_node(html, tmp_path, r"""
console.log(JSON.stringify({
  rota: rotuloEquipePlanejamento('Rota da Equipe', 'rota'),
  joel: rotuloEquipePlanejamento('Joel Sudeste', 'planejado'),
  outro: rotuloEquipePlanejamento('Outro Fornecedor', 'cotacao'),
  semFonte: rotuloEquipePlanejamento('Joel Sudeste', undefined)
}));
""", extras=("rotuloEquipePlanejamento",))
    r = json.loads(saida)
    assert r["rota"] == "Equipe Lafaete"
    assert r["joel"] == "Equipe Joel"
    assert r["outro"] == "Outro Fornecedor"
    assert r["semFonte"] == "Equipe Joel"


# ── Esperando a escolha do Head: a barra que compara e o total ao lado (11/12/2026) ──
_OFERTAS_HEAD = r"""
var ui = { headAbertas: {'t:Usina A': true}, aprovSel: {} };
function avatar(){ return ''; } function farolPill(){ return ''; } function critEtiquetasHtml(){ return ''; }
function dataRefCotacao(){ return null; } function menuMaisHtml(){ return ''; } function itemMais(){ return ''; }
function historicoDe(c){ return c.hist || []; }
function of(id, forn, servico, per, ticket, valor, extra){ return Object.assign({id: id, fornecedorId: forn, usina: 'Usina A',
  servico: servico, periodoId: per, ticket: ticket, valor: valor, excluido: false}, extra || {}); }
state = { fornecedores: [{id: 'F1', empresa: 'Empresa Um'}, {id: 'F2', empresa: 'Empresa Dois'}, {id: 'F3', empresa: 'Empresa Tres'}],
  periodos: [{id: 'P1', dataInicio: '2026-11-24', dataFim: '2026-12-04'}, {id: 'P2', dataInicio: '2026-11-24', dataFim: '2026-12-04'}] };
currentUserPapel = 'HEAD';
var itens = [of('C1', 'F1', 'ROÇAGEM', 'P1', 3500, 11200), of('C2', 'F2', 'ROÇAGEM', 'P1', 2100, 6720, {hist: [1, 2]}),
  of('C3', 'F3', 'ROÇAGEM', 'P1', 4200, 13440), of('C4', 'F1', 'LIMPEZA DE MÓDULOS', 'P2', 2, 8000),
  of('C5', 'F2', 'LIMPEZA DE MÓDULOS', 'P2', 1.5, 6000), of('C6', 'F3', 'PODA QUÍMICA', null, 900, 2700)];
"""


def test_a_escolha_do_head_tem_a_barra_e_o_total_ao_lado(html, tmp_path):
    """Levi, 11/12/2026: "dá para colocar aquelas barras que tinha na primeira versão, comparando os valores, e aí teria a
    barra, os valores, o total do lado dos valores, e aí eu não queria o total de baixo dos valores". Cada disputa da
    usina é uma lista do mais barato ao mais caro: quem, a barra (o valor sobre o mais caro da disputa), o valor por
    hectare ou por módulo e o total, na mesma linha."""
    saida = _rodar_no_node(html, tmp_path, _OFERTAS_HEAD + r"""
console.log(JSON.stringify(headUsinaHtml({chave: 't:Usina A', nome: 'Usina A', rotulo: 'Usina A', itens: itens})));
""", extras=("grupos", "zelPlural", "zelFrase", "nomeServicoCurto", "fmtTicket", "sufixoTicket", "ehServicoPorModulo",
             "aprovCheckboxHtml", "headUsinaAberta", "headUsinaHtml", "headDisputaHtml", "headOfertaHtml"))
    h = json.loads(saida)
    disputas = re.findall(r'data-head-disputa="[^"]*"(.*?)(?=data-head-disputa="|$)', h, re.S)
    assert len(disputas) == 3 and "zel-valor" not in h and "zel-matriz" not in h and "font-size" not in h
    limpeza, poda, rocagem = disputas                       # a ordem do `grupos`: pelo nome do serviço
    assert "24/11 a 04/12" in rocagem and "3 ofertas" in rocagem and "avulsa" in poda and "1 oferta" in poda

    def ofertas(trecho):
        return re.findall(r'<div class="zel-oferta( zel-oferta--barata)?" data-head-oferta="(\w+)">(.*?)(?=<div class="zel-oferta|$)',
                          trecho, re.S)
    r = ofertas(rocagem)
    assert [(bool(barata), cid) for barata, cid, _ in r] == [(True, "C2"), (False, "C1"), (False, "C3")]
    assert [re.search(r'zel-barra-cheia" style="width:([\d.]+)%', corpo).group(1) for _, _, corpo in r] == ["50.0", "83.3", "100.0"]
    for (_, cid, corpo), valor, total in zip(r, ("R$ 2.100,00/ha", "R$ 3.500,00/ha", "R$ 4.200,00/ha"),
                                             ("R$ 6.720,00", "R$ 11.200,00", "R$ 13.440,00")):
        assert re.search(r'class="zel-oferta-valor">[^<]*(<small[^>]*>[^<]*</small>)?\s*' + re.escape(valor) + "<", corpo), cid
        assert f'class="zel-oferta-total">{total}<' in corpo and " total" not in corpo, cid
        assert corpo.index("zel-barra") < corpo.index("zel-oferta-valor") < corpo.index("zel-oferta-total") < corpo.index("data-escolher")
    assert 'title="Valor ajustado 1x"' in r[0][2] and "ajustado" not in r[1][2]
    assert "O mais barato desta disputa" in r[0][2] and "67% acima do mais barato" in r[1][2] and "100% acima" in r[2][2]
    assert "R$ 1,50/módulo" in limpeza and "R$ 2,00/módulo" in limpeza and limpeza.index("C5") < limpeza.index("C4")
    (barata, _, corpo), = ofertas(poda)                      # sozinha na disputa: sem "mais barato", a barra não compara
    assert not barata and "Oferta única nesta disputa" in corpo and "zel-barra-cheia" in corpo


_HISTORICO = r"""
var ui = { cotChip: 'todas', cotBusca: '', rodadaExpandida: null, cotExpandida: null };
function avatar(){ return ''; } function farolPill(){ return ''; } function critEtiquetasHtml(){ return ''; }
function danosBadgeHtml(){ return ''; } function extraBadgeAprovacaoHtml(){ return ''; }
function menuMaisHtml(itens){ return '<menu>' + itens.filter(Boolean).join('') + '</menu>'; }
function itemMais(rotulo, atributo, valor){ return '<i ' + atributo + '="' + valor + '">' + rotulo + '</i>'; }
function historicoDe(c){ return c.hist || []; }
function cotObsDetalheHtml(c){ return '<obs>' + c.id + '</obs>'; }
var APR = 'Aprovado p/ Head Zeladoria', AGU = 'Aguardando Decisão';
function cot(id, forn, usina, servico, per, valor, area, data, analista, head, extra){ return Object.assign({id: id, fornecedorId: forn,
  usina: usina, servico: servico, periodoId: per, valor: valor, area: area, data: data, statusAnalista: analista, statusHead: head,
  excluido: false}, extra || {}); }
state = { fornecedores: [{id: 'F1', empresa: 'Empresa Um'}, {id: 'F2', empresa: 'Empresa Dois'}, {id: 'F3', empresa: 'Empresa Tres'}],
  periodos: [
    {id: 'P1', usina: 'Usina A', servico: 'ROÇAGEM', dataInicio: '2026-11-01', dataFim: '2026-11-10', status: 'Fechado', obs: 'pedido do cliente'},
    {id: 'P2', usina: 'Usina B', servico: 'LIMPEZA DE MÓDULOS', dataInicio: '2026-11-20', dataFim: '2026-11-30', status: 'Aberto'},
    {id: 'P3', usina: 'Usina C', servico: 'ROÇAGEM', dataInicio: '2026-10-01', dataFim: '2026-10-05', status: 'Aberto'},
    {id: 'P4', usina: 'Usina D', servico: 'PODA QUÍMICA', dataInicio: '2026-12-01', dataFim: '2026-12-20', status: 'Aberto'},
    {id: 'P9', usina: 'Usina Z', servico: 'ROÇAGEM', dataInicio: '2026-12-02', dataFim: '2026-12-09', status: 'Aberto', excluido: true}],
  cotacoes: [
    cot('C2', 'F2', 'Usina A', 'ROÇAGEM', 'P1', 1500, 2, '2026-11-03', APR, 'Não Escolhido', {obs: 'observação de teste'}),
    cot('C1', 'F1', 'Usina A', 'ROÇAGEM', 'P1', 1000, 2, '2026-11-02', APR, 'Fornecedor Escolhido', {hist: [1, 2]}),
    cot('C3', 'F1', 'Usina B', 'LIMPEZA DE MÓDULOS', 'P2', 8000, 4000, '2026-11-21', APR, AGU),
    cot('C4', 'F3', 'Usina D', 'PODA QUÍMICA', 'P4', 900, 3, '2026-12-02', 'Aguardando Análise', AGU),
    cot('C5', 'F2', 'Usina E', 'ROÇAGEM', null, 700, 2, '2026-09-15', 'Reprovado', AGU),
    cot('C6', 'F3', 'Usina A', 'ROÇAGEM', 'P1', 5000, 2, '2026-11-04', APR, 'Não Escolhido', {excluido: true})] };
currentUserPapel = 'HEAD';
function linhas(h){ return (h.match(/data-rodada-toggle="[^"]*"/g) || []).map(function(x){ return x.slice(20, -1); }); }
"""
_EXTRAS_HISTORICO = ("ticket", "cotacoesComRank", "grupos", "periodosAtivos", "periodoStatusEfetivo", "zelPlural", "zelFrase",
                     "zelDiasAte", "fmtTicket", "sufixoTicket", "ehServicoPorModulo", "rodadaCabecalhoHtml",
                     "rodadaSituacaoTipo", "rodadaSituacaoHtml", "histDisputas", "histDisputaLinhaHtml", "histDetalheHtml",
                     "histOfertaHtml", "histDecisaoHtml", "renderCotacoes")


def test_todas_as_cotacoes_e_o_historico_das_disputas_em_linha(html, tmp_path):
    """Levi, 11/12/2026: "essa parte de rodadas encerradas deveria ir para a parte de todas as cotações. E aí vai ter todo
    esse histórico, do que foi escolhido, do que teve prazo encerrado, do que foi aprovado. De forma mais clara. Eu gosto
    mais do estilo em linha mesmo... eu tô achando a linha muito grossa para um histórico". Uma linha por disputa (a
    rodada, com ou sem cotação, e a cotação avulsa), da mais nova à mais antiga, com o resultado em palavras; os filtros
    do alto são os resultados, e nenhuma célula tem segunda linha."""
    saida = _rodar_no_node(html, tmp_path, _HISTORICO + r"""
var r = {};
r.todas = renderCotacoes();
ui.cotChip = 'sem'; r.sem = linhas(renderCotacoes());
ui.cotChip = 'espera'; r.espera = linhas(renderCotacoes());
ui.cotChip = 'maisbaratas'; r.chipAntigo = linhas(renderCotacoes()).length;
ui.cotChip = 'todas'; ui.cotBusca = 'empresa DOIS'; r.busca = linhas(renderCotacoes());
ui.cotBusca = 'usina b'; r.buscaUsina = linhas(renderCotacoes());
ui.cotBusca = 'nada disso'; r.vazio = renderCotacoes();
console.log(JSON.stringify(r));
""", extras=_EXTRAS_HISTORICO)
    r = json.loads(saida)
    h = r["todas"]
    assert re.findall(r'data-rodada-toggle="([^"]*)"', h) == ["per:P4", "per:P2", "per:P1", "per:P3", "av:Usina E||ROÇAGEM"]
    assert "<table" not in h and "zel-sub-cel" not in h and "zel-tabela" not in h and "font-size" not in h
    assert "data-cot-view" not in h and "Comparativo" not in h          # a linha aberta é o comparativo
    linha = dict(re.findall(r'data-rodada-toggle="([^"]*)"(.*?)</button>', h, re.S))
    assert "fecha em 13 dias" in linha["per:P4"] and "Esperando a escolha do Head" in linha["per:P2"]
    assert "Escolhido: Empresa Um" in linha["per:P1"] and "Prazo vencido, sem escolha" in linha["per:P3"]
    assert "Sem escolha" in linha["av:Usina E||ROÇAGEM"] and "avulsa" in linha["av:Usina E||ROÇAGEM"]
    assert "Limpeza de módulos" in linha["per:P2"] and "20/11 a 30/11/2026" in linha["per:P2"]
    # o valor: o do escolhido (em verde, como o nome dele), ou o menor da disputa; o passar do mouse diz qual é e o total
    assert re.search(r'class="zel-escolhido" title="Valor do escolhido · total R\$ 1\.000,00">R\$ 500,00/ha<', linha["per:P1"])
    assert re.search(r'<span title="Menor valor da disputa · total R\$ 8\.000,00">R\$ 2,00/módulo<', linha["per:P2"])
    assert linha["per:P3"].endswith('zel-rod-menor">—</span>')
    assert ">2<i> cotações</i>" in linha["per:P1"] and ">0<i> cotações</i>" in linha["per:P3"]   # a excluída não conta
    assert ">1<i> cotação</i>" in linha["per:P2"]
    for chip, n in (("todas", 5), ("escolhido", 1), ("espera", 1), ("sem", 2), ("aberta", 1)):
        assert re.search(r'data-cot-chip="%s"[^>]*>[^<]*<span[^>]*>%d</span>' % (chip, n), h), chip
    assert 'id="flt-cot-busca"' in h and 'id="btn-export-cot"' in h
    assert r["sem"] == ["per:P3", "av:Usina E||ROÇAGEM"] and r["espera"] == ["per:P2"] and r["chipAntigo"] == 5
    assert r["busca"] == ["per:P1", "av:Usina E||ROÇAGEM"] and r["buscaUsina"] == ["per:P2"]
    assert "Nenhuma disputa" in r["vazio"] and "data-rodada-toggle" not in r["vazio"]


def test_a_disputa_aberta_no_historico_mostra_cada_cotacao_numa_linha(html, tmp_path):
    """A linha aberta mostra as cotações da disputa, da mais barata à mais cara, cada uma numa linha só: quem, a barra,
    o valor por hectare ou por módulo, o total ao lado e a decisão numa palavra. As ações da rodada e as da cotação vão
    nos três pontos; a observação e o histórico de valor abrem embaixo da cotação."""
    saida = _rodar_no_node(html, tmp_path, _HISTORICO + r"""
var r = {};
ui.rodadaExpandida = 'per:P1'; ui.cotExpandida = 'C2'; r.p1 = renderCotacoes();
ui.rodadaExpandida = 'per:P3'; ui.cotExpandida = null; r.p3 = renderCotacoes();
ui.rodadaExpandida = 'per:P2'; r.p2 = renderCotacoes();
ui.rodadaExpandida = 'av:Usina E||ROÇAGEM'; r.av = renderCotacoes();
ui.rodadaExpandida = 'per:P4'; r.p4 = renderCotacoes();
console.log(JSON.stringify(r));
""", extras=_EXTRAS_HISTORICO)
    r = json.loads(saida)
    h = r["p1"]
    assert 'data-rodada-toggle="per:P1" aria-expanded="true"' in h and h.count('aria-expanded="true"') == 1
    ofertas = re.findall(r'<div class="zel-oferta( zel-oferta--barata)?" data-hist-oferta="(\w+)">(.*?)(?=<div class="zel-oferta|</div></div>)',
                         h, re.S)
    assert [(bool(b), cid) for b, cid, _ in ofertas] == [(True, "C1"), (False, "C2")]
    assert [re.search(r'zel-barra-cheia" style="width:([\d.]+)%', corpo).group(1) for _, _, corpo in ofertas] == ["66.7", "100.0"]
    for (_, cid, corpo), valor, total, decisao in zip(ofertas, ("R$ 500,00/ha", "R$ 750,00/ha"), ("R$ 1.000,00", "R$ 1.500,00"),
                                                      ("Escolhido", "Não escolhido")):
        assert valor in corpo and f'class="zel-oferta-total">{total}<' in corpo and " total" not in corpo, cid
        assert corpo.index("zel-barra") < corpo.index("zel-oferta-valor") < corpo.index("zel-oferta-total") < corpo.index(decisao), cid
        assert f'data-editar="{cid}"' in corpo and f'data-excluir-cot="{cid}"' in corpo, cid
    assert 'title="Valor ajustado 1x"' in ofertas[0][2] and "50% acima do mais barato" in ofertas[1][2]
    assert "<obs>C2</obs>" in h and "<obs>C1</obs>" not in h and "Fechar observações" in ofertas[1][2]
    assert "Por hectare" in h and "pedido do cliente" in h
    # a rodada fechada não tem mais o que fechar; a vencida, sim; a avulsa não tem rodada para editar
    assert 'data-editar-periodo="P1"' in h and 'data-excluir-periodo="P1"' in h and "data-fechar-periodo" not in h
    assert "data-fechar-periodo" not in r["p1"] and 'data-fechar-periodo="P3"' in r["p3"] and "Nenhuma cotação nesta rodada" in r["p3"] and "zel-oferta\"" not in r["p3"]
    assert "Por módulo" in r["p2"] and "Aprovada, espera o Head" in r["p2"] and "Oferta única nesta disputa" in r["p2"]
    assert "Reprovada" in r["av"] and "data-editar-periodo" not in r["av"] and 'data-editar="C5"' in r["av"]
    assert "Espera o Analista" in r["p4"]


# ── o Farol Contratual e os Contratos Anuais em linha (12/12/2026) ──
def _var(html, nome):
    """A declaração de topo `var NOME = ...;` do clone, de uma ou de várias linhas (o `_funcao` só pega função)."""
    m = re.search(r"\nvar %s = .*?;\n(?=var |function |/\*)" % re.escape(nome), html, re.S)
    assert m, nome
    return m.group(0)


def test_o_farol_e_os_contratos_sem_cartao_de_numero_nem_tabela(html):
    """A trava do pedido: nas duas telas não volta o cartão de número (`kpiTile`, `class="card`) nem a tabela; as duas
    ganham a letra que não encolhe com o zoom (`zel-fam`) e a explicação no "!" amarelo, no lugar do parágrafo solto."""
    for nome in ("renderAnaliseServicos", "farolLinhaHtml", "farolGrupoHtml", "analiseDetalheHtml", "renderContratos", "contratoCartaoHtml",
                 "contratoCabHtml", "contratoEscopoHtml", "ctrEscopoLinhaHtml", "renderCoberturaUsinas", "osDoContratoHtml", "extrasDoContratoHtml", "contratoParcelasHtml"):
        corpo = _funcao(html, nome)
        for velho in ("kpiTile(", "<table", 'class="card', "<td", "kpi-row"):
            assert velho not in corpo, (nome, velho)
    for saiu in ("function indicadoresContratoHtml(", "function analiseKpi(", "function analiseQuebraHtml(", "function diasSemHtml(",
                 "function farolPlacarHtml(", "function contratoLinhaHtml("):
        assert saiu not in html, saiu
    assert "analiseServicos: 'zel-fam zel-tela-farol'" in html and "contratos: 'zel-fam zel-tela-contratos'" in html
    explica = _var(html, "TELA_EXPLICA")
    for chave in ("analiseServicos:", "contratos:", "cobertura:"):
        assert chave in explica, chave
    assert "TELA_EXPLICA[ui.tab === 'contratos' && ui.ctrSubAba === 'cobertura' ? 'cobertura' : (ui.tab === 'financeiro' ? 'fin_' + finSubAbaAtual() : ui.tab)]" in html
    assert "zelExplicaHtml(telaExplica)" in html


def test_aviso_de_clientes_sem_zeladoria_no_topo_de_criticidade_e_farol(html):
    """Pedido do HEAD da zeladoria (28/12/2026): um aviso fixo no topo de Criticidade e Farol Contratual, lembrando
    que a Grid não é responsável pela zeladoria de 5 clientes — mas eles continuam nas listas e filtros normalmente,
    só esse lembrete a mais. Os nomes reais são ficha (Zlcliente04..08, nexus/dados/textos_reservados.py): o arquivo
    público nunca traz o nome do cliente, só quem loga vê o texto restaurado."""
    aviso = _funcao(html, "zelAvisoClientesSemZeladoriaHtml")
    assert 'class="fx-aviso fx-aviso-info"' in aviso
    for ficha in ("Zlcliente04", "Zlcliente05", "Zlcliente06", "Zlcliente07", "Zlcliente08"):
        assert ficha in aviso
    assert "zelAvisoClientesSemZeladoriaHtml()" in _funcao(html, "renderCriticidadeSubAbaHtml")
    assert "zelAvisoClientesSemZeladoriaHtml()" in _funcao(html, "renderAnaliseServicos")


# ── o Financeiro em linha (12/12/2026) ──
_FIN = """
var ui = { finSubAba: 'executivo', finSecoes: {}, finPag: {} }, head = true, ve = true, o = {};
function finVisaoVisivel(){ return ve; } function finGeralVisivel(){ return head; }
function finCenariosAtivos(){ return [{id: 'C1', nome: 'Cenário Um'}]; } function finMesNome(){ return 'dez/2026'; }
function temMetaPropriaDoMes(){ return true; }
"""
_EXTRAS_FIN = ("finAbasHtml", "finSubAbaAtual", "finNumHtml", "finSecoesHtml", "finSecaoAtual", "finPagina", "finKpisHtml",
               "finR0", "finDelta")


def _fin(html, tmp_path, fim):
    return json.loads(_rodar_no_node(html, tmp_path, _var(html, "FIN_GRUPOS") + _var(html, "FIN_PAGINA") + _FIN + fim
                                     + "\nconsole.log(JSON.stringify(o));", _EXTRAS_FIN))


def test_o_financeiro_tem_abas_em_dois_niveis(html, tmp_path):
    """Levi, 12/12/2026: "Agora rebranding da parte financeiro". Eram seis botões de nome comprido ("Acompanhamento de
    Pagamentos - Terceirizados"...) numa fila que quebrava em duas linhas. Agora quatro abas (Visão executiva,
    Terceirizados, Primarizados, Geral) e, dentro de Terceirizados e de Primarizados, Mês a mês ou Pagamentos. O
    `data-fin-sub-aba` é o de sempre: a aba do grupo leva à 1ª visão dele, ou fica na que está aberta."""
    r = _fin(html, tmp_path, """
o.exec = finAbasHtml(true);
ui.finSubAba = 'acompanhamento'; o.acomp = finAbasHtml(true);
ui.finSubAba = 'equipe'; head = false; o.equipe = finAbasHtml(true); o.semParcela = finAbasHtml(false);
ui.finSubAba = 'geral'; o.semHead = finSubAbaAtual(); ve = false; ui.finSubAba = 'executivo'; o.semVisao = finSubAbaAtual();""")
    e = r["exec"]
    assert e.startswith('<div class="zel-subabas" role="tablist">') and e.count('role="tab"') == 4
    assert 'data-fin-sub-aba="executivo" aria-current="page"' in e and e.count("aria-current") == 1
    for rotulo in (">Visão executiva<", ">Terceirizados<", ">Primarizados<", ">Geral<"):
        assert rotulo in e, rotulo
    assert 'data-fin-sub-aba="mensal"' in e and 'data-fin-sub-aba="mensalEquipe"' in e and "btn-primary" not in e
    a = r["acomp"]
    assert 'data-fin-sub-aba="acompanhamento" aria-current="page"' in a and ">Terceirizados<" in a
    assert 'class="chip" data-fin-sub-aba="mensal"' in a and 'class="chip active" data-fin-sub-aba="acompanhamento"' in a
    assert ">Mês a mês<" in a and ">Pagamentos<" in a and "Acompanhamento de Pagamentos - " not in a
    q = r["equipe"]
    assert ">Geral<" not in q and 'data-fin-sub-aba="equipe" aria-current="page"' in q
    assert 'class="chip active" data-fin-sub-aba="equipe"' in q and 'class="chip" data-fin-sub-aba="mensalEquipe"' in q
    assert ">Terceirizados<" not in r["semParcela"]
    assert r["semHead"] == "executivo" and r["semVisao"] == "mensal"


def test_os_numeros_da_visao_executiva_numa_faixa_e_uma_secao_por_vez(html, tmp_path):
    """Eram cinco cartões de número (dois apagados quando não há simulação somada) e sete blocos um embaixo do outro,
    12 mil px de altura. Agora uma faixa de pastilhas, o Simulado só com cenário somado, e a seção escolhida."""
    r = _fin(html, tmp_path, """
var i = {mes: '2026-12', meta: 1000, realizado: 150, previsto: 1500, aPagar: 900, provisao: 450, simulado: 200, previstoSimulado: 1700, cenarioId: ''};
o.sem = finKpisHtml(i); i.cenarioId = 'C1'; o.com = finKpisHtml(i); i.previsto = 800; i.cenarioId = ''; o.abaixo = finKpisHtml(i);
var secs = [['resumo', 'Resumo', null, 'a faixa e o gráfico'], ['provisoes', 'Provisões', 3, 'o que falta alinhar']];
o.padrao = finSecaoAtual('exec', secs); ui.finSecoes.exec = 'provisoes'; o.escolhida = finSecaoAtual('exec', secs);
o.chips = finSecoesHtml('exec', 'provisoes', secs); ui.finSecoes.exec = 'sumiu'; o.invalida = finSecaoAtual('exec', secs);""")
    sem = r["sem"]
    assert sem.startswith('<div class="zel-fin-kpis') and "fx-kpi" not in sem and 'class="card' not in sem and "zel-num" not in sem
    assert "R$ 1.000" in sem and "Meta de dez/2026" in sem and 'data-fin-kpi="realizado">R$ 150<' in sem and "10% do previsto" in sem
    assert re.search(r'zel-fin-kpi--critico"[^>]*><span class="zel-fin-kpi-rot">Previsto</span><b><span data-fin-kpi="previsto">R\$ 1\.500<', sem) and "vs meta" in sem
    assert "zel-fin-kpi--ok" not in sem, "o realizado não ganha cor: cor só no que pede atenção"
    assert "Simulado" not in sem and "data-fin-kpi=\"simulado\"" not in sem
    assert 'data-fin-kpi="simulado">+ R$ 200<' in r["com"] and "Cenário Um" in r["com"] and 'data-fin-kpi="prevsim">R$ 1.700<' in r["com"]
    assert "zel-fin-kpi--critico" not in r["abaixo"]
    assert r["padrao"] == "resumo" and r["escolhida"] == "provisoes" and r["invalida"] == "resumo"
    c = r["chips"]
    assert 'class="chip" data-fin-secao="resumo" data-fin-secao-de="exec"' in c
    assert 'class="chip active" data-fin-secao="provisoes" data-fin-secao-de="exec"' in c and '<span class="mono">3</span>' in c
    assert 'title="o que falta alinhar"' in c and c.count("mono") == 1


def test_as_tabelas_longas_do_financeiro_de_30_em_30(html, tmp_path):
    """As 318 parcelas e os 569 gastos vinham inteiros na tela (de 14 a 28 mil px de altura). Agora 30 por vez, com o
    Mostrar mais e o Mostrar tudo; a lista que cabe não ganha a barra."""
    r = _fin(html, tmp_path, """
var L = []; for (var k = 0; k < 75; k++) L.push(k);
var p1 = finPagina('parc', L, 'parcelas'); ui.finPag.parc = 60; var p2 = finPagina('parc', L, 'parcelas');
ui.finPag.parc = 75; var p3 = finPagina('parc', L, 'parcelas'); var curta = finPagina('outra', L.slice(0, 30), 'gastos');
o = {n1: p1.itens.length, h1: p1.html, n2: p2.itens.length, h2: p2.html, n3: p3.itens.length, h3: p3.html, nc: curta.itens.length, hc: curta.html};""")
    assert r["n1"] == 30 and "Mostrando 30 de 75 parcelas" in r["h1"]
    assert 'data-fin-mais="parc" data-fin-mais-n="60"' in r["h1"] and ">Mostrar mais 30<" in r["h1"]
    assert 'data-fin-mais="parc" data-fin-mais-n="75"' in r["h1"] and ">Mostrar tudo<" in r["h1"]
    assert r["n2"] == 60 and ">Mostrar mais 15<" in r["h2"]
    assert r["n3"] == 75 and r["h3"] == "" and r["nc"] == 30 and r["hc"] == ""


def test_o_acabamento_do_financeiro(html):
    """Levi, 12/12/2026: "eu acho o design feio e pouco profissional", e as colunas centradas, "exceto mês e versus
    meta", no cabeçalho também; a Meta da tabela "com esse card sobrando na lateral esquerda" centrada. A trava: os
    números como ficha sem moldura (não a pastilha), uma barra de controles, os avisos numa linha, a faixa e o gráfico
    sem legenda repetida nem parágrafo de explicação (vão para o "!"), e toda tabela do Financeiro centrada."""
    css = html[html.index("/* ── o Financeiro em linha (12/12/2026) ── */"):html.index("/* ── fim do Financeiro em linha ── */")]
    assert ".zel-tela-financeiro th,.zel-tela-financeiro td{text-align:center;vertical-align:middle}" in css
    assert ".zel-tela-financeiro th:first-child,.zel-tela-financeiro td:first-child{text-align:left}" in css
    assert ".zel-tela-financeiro .zel-fin-fim{text-align:right}" in css
    assert "#" not in re.sub(r"/\*.*?\*/", "", css, flags=re.S).replace("#fin-", ""), "cor só por token no bloco do Financeiro"
    tab = _funcao(html, "finTabelaHtml")
    assert tab.count('class="zel-fin-fim"') >= 2 and "fx-pill" not in tab and 'class="fx-meta-in num"' in tab
    num = _funcao(html, "finNumHtml")
    assert "zel-fin-kpi" in num and "zel-num" not in num
    for nome in ("renderFinanceiro", "renderFinanceiroAcompanhamento", "finKpisHtml"):
        assert "zel-fin-nums" not in _funcao(html, nome), nome
    barra = _funcao(html, "finBarraHtml")
    assert "zel-fin-barra" in barra and "zel-bt-ok" not in barra
    faixa = _funcao(html, "finFaixaHtml")
    assert "finLegendaGrafHtml(" not in faixa and "data-fin-leitura" in faixa
    graf = _funcao(html, "finGraficoHtml")
    assert "fx-hint" not in graf and "Mês selecionado" not in graf
    assert "A altura da barra" in re.search(r"\n  fin_executivo: (.*?)',\n  fin_mensal", html, re.S).group(1)
    # o mês dos Primarizados e do Geral: ficha sem caixa, a cor por classe (não mais o rgb escrito no botão), e a
    # barra do gráfico dos Primarizados sem vermelho quando o mês não tem previsto
    assert "CORES_FAROL_RGB" not in html and ".zel-tela-financeiro .zel-fin-mes{" in css
    for marca in ("data-gj-mam-mes-card", "data-fin-geral-mes-card"):
        botao = re.search(r"<button type=\"button\" class=\"zel-fin-mes[^>]*" + marca + r"=\"' \+ esc\(m\.key\) \+ '\">", html)
        assert botao and "style=" not in botao.group(0), marca
    assert "!(metaMes > 0) ? 'var(--mudo)'" in html


def test_o_financeiro_no_desenho_em_linha(html):
    """A trava do desenho: a tela na letra de verdade (o zoom de 75% anulado só nela), a explicação de cada visão no "!",
    sem cartão de número nem cartão de seção nas visões refeitas, as ações raras nos três pontos e o cenário fechado."""
    assert "financeiro: 'zel-fam zel-tela-financeiro'" in html
    assert re.search(r"@media \(min-width: 1000px\) \{ \.zel-tela-financeiro\{zoom:1\.3333;--k:1\} \}", html)
    for chave in ("fin_executivo", "fin_mensal", "fin_acompanhamento", "fin_equipe", "fin_mensalEquipe", "fin_geral"):
        assert f"\n  {chave}: '" in html, chave
    assert 'class="fx-kpi' not in html and "Acompanhamento de Pagamentos - Terceirizados</button>" not in html
    exe = _funcao(html, "finRenderExecutivo")
    assert "finSecoesHtml('exec'" in exe and "finSecaoAtual('exec'" in exe
    for nome in ("renderFinanceiro", "renderFinanceiroAcompanhamento"):
        f = _funcao(html, nome)
        for velho in ("kpiTile(", 'class="card', "kpi-row"):
            assert velho not in f, (nome, velho)
    for nome in ("renderFinanceiro", "renderFinanceiroAcompanhamento", "renderGastosEquipe", "renderMesAMesEquipe"):
        assert "finPagina(" in _funcao(html, nome), nome
    prov = _funcao(html, "finProvisoesHtml")
    assert "menuMaisHtml(" in prov and "flex-direction:column" not in prov
    cen = _funcao(html, "finCenariosHtml")
    assert "data-fin-cen-abrir" in cen and "menuMaisHtml(" in cen
    so_leitura = re.search(r"\nvar FIN_NAV_SO_LEITURA = '([^']*)'", html).group(1)
    for nav in ("[data-fin-secao]", "[data-fin-mais]", "[data-fin-cen-abrir]", "[data-fin-hist]"):
        assert nav in so_leitura, nav
    assert "function zelZoomDe(" in html and "zelZoomDe(d)" in _funcao(html, "zelPosicionarMenu")


# ── pagamento parcial com data própria, no "Já pago" do topo (22/12/2026) ──
def test_pagamento_parcial_conta_no_mes_em_que_foi_pago(html, tmp_path):
    """Pedido do HEAD da zeladoria: pagar 70 mil (de uma parcela de 90 mil) em dezembro conta em dezembro; pagar os 20
    mil que faltam em janeiro conta em janeiro — nunca os 90 mil de uma vez, nem 70+90 duplicado. A Situação continua
    só pela Data Prevista (não mexe aqui); "Em aberto" desconta o que já foi pago parcial."""
    extras = ("somaPagamentosParciais", "pagamentosRealizadosDaParcela", "periodoFinanceiroAtivo", "mesAnoKey", "mesAnoLabel", "r2")
    saida = _rodar_no_node(html, tmp_path, _var(html, "MESES_ABREV") + r"""
var ui = { finPeriodoModo: 'mes', finMes: 'todos' };
var semParcial = { valorParcela: 90000, dataRealizadoPagamento: null, pagamentosParciais: [] };
var soParcial = { valorParcela: 90000, dataRealizadoPagamento: null, pagamentosParciais: [{data: '2026-12-15', valor: 70000}] };
var fechada = { valorParcela: 90000, dataRealizadoPagamento: '2027-01-10', pagamentosParciais: [{data: '2026-12-15', valor: 70000}] };
var simples = { valorParcela: 500, dataRealizadoPagamento: '2026-11-20', pagamentosParciais: [] };
ui.finMes = '2026-12';
var dez = periodoFinanceiroAtivo();
ui.finMes = '2027-01';
var jan = periodoFinanceiroAtivo();
console.log(JSON.stringify({
  somaVazia: somaPagamentosParciais(semParcial), somaParcial: somaPagamentosParciais(soParcial),
  eventosSemParcial: pagamentosRealizadosDaParcela(semParcial), eventosParcial: pagamentosRealizadosDaParcela(soParcial),
  eventosFechada: pagamentosRealizadosDaParcela(fechada), eventosSimples: pagamentosRealizadosDaParcela(simples),
  dezCasaParcial: dez.matchesData('2026-12-15'), dezCasaRestante: dez.matchesData('2027-01-10'),
  janCasaRestante: jan.matchesData('2027-01-10'), janCasaParcial: jan.matchesData('2026-12-15')
}));""", extras=extras)
    r = json.loads(saida)
    assert r["somaVazia"] == 0 and r["somaParcial"] == 70000
    assert r["eventosSemParcial"] == []
    assert r["eventosParcial"] == [{"data": "2026-12-15", "valor": 70000}]
    # fechar com o restante (20 mil) na Data realizada: os 90 mil certos, não 70+90
    assert r["eventosFechada"] == [{"data": "2026-12-15", "valor": 70000}, {"data": "2027-01-10", "valor": 20000}]
    assert sum(e["valor"] for e in r["eventosFechada"]) == 90000
    # parcela simples (sem nenhum pagamento parcial, só Data realizada) continua um evento só, no valor cheio
    assert r["eventosSimples"] == [{"data": "2026-11-20", "valor": 500}]
    # dezembro pega o que foi pago em dezembro; janeiro pega o que só foi pago em janeiro
    assert r["dezCasaParcial"] is True and r["dezCasaRestante"] is False
    assert r["janCasaRestante"] is True and r["janCasaParcial"] is False


# ── Busca, Situação e parcelamento no gasto da Equipe (28/12/2026) ──
def test_gasto_da_equipe_tem_busca_situacao_e_parcelamento(html, tmp_path):
    """Pedido do HEAD da zeladoria (28/12/2026): nos Primarizados, buscar por texto livre (equipe, tipo, usina,
    serviço, descrição, valor ou situação); e um gasto `incerto` (uma conta lançada sem certeza se já foi paga, tipo
    um aluguel mensal) ganha Pago/Vence em breve/Atrasado, igual ao financeiro Terceirizado (`statusPagamento`). O
    gasto comum (sem `incerto`) continua implicitamente "Pago", sem mexer no "Provisionado" de data futura de
    sempre. `parcelasGastoEquipe` lança vários meses de uma vez (ex.: aluguel de equipamento), uma parcela incerta
    por mês, a 1ª na data escolhida e as seguintes um mês depois da outra."""
    extras = ("statusPagamento", "statusPagamentoClasse", "colaboradorById", "semAcentoLower", "mesAnoKey",
              "somarMeses", "statusGastoEquipe", "gastoEhProvisao", "marcarGastoEquipeComoPago", "buscaGastoEquipe",
              "parcelasGastoEquipe", "menuMaisHtml", "itemMais", "linhaGastoEquipeHtml", "somaPagamentosParciais", "r2")
    saida = _rodar_no_node(html, tmp_path, r"""
var _semAcentoCache = new Map();
state = { colaboradores: [{id: 'COL1', nome: 'Colaborador Um'}], fornecedores: [{id: 'EQ1', empresa: 'Equipe Um'}] };
var comum = {id: 'GJ-0001', data: '2026-12-05', formaPagamento: 'Pix', tipoGasto: 'Aluguel de equipamentos',
  fornecedorId: 'EQ1', valor: 950, descricao: 'Aluguel mensal fixo', usina: 'Usina A', servicos: []};
var incertoAberto = Object.assign({}, comum, {id: 'GJ-0002', incerto: true,
  dataPrevistoPagamento: '2026-12-09', dataRealizadoPagamento: null, data: '2026-12-09'});
var incertoAtrasado = Object.assign({}, comum, {id: 'GJ-0003', incerto: true,
  dataPrevistoPagamento: '2026-11-20', dataRealizadoPagamento: null, data: '2026-11-20'});
var incertoPago = Object.assign({}, comum, {id: 'GJ-0004', incerto: true,
  dataPrevistoPagamento: '2026-12-01', dataRealizadoPagamento: '2026-12-03', data: '2026-12-03'});
var futuro = Object.assign({}, comum, {id: 'GJ-0005', data: '2027-01-15'});
marcarGastoEquipeComoPago(incertoAberto, '2026-12-07');
var parcelas = parcelasGastoEquipe({formaPagamento: 'Pix', tipoGasto: 'Aluguel de equipamentos', fornecedorId: 'EQ1'},
  '2027-01-10', 12000, 3);
console.log(JSON.stringify({
  statusComum: statusGastoEquipe(comum), statusAberto: statusGastoEquipe(incertoAberto),
  statusAtrasado: statusGastoEquipe(incertoAtrasado), statusPago: statusGastoEquipe(incertoPago),
  provisaoComum: gastoEhProvisao(futuro), provisaoIncertoNaoConta: gastoEhProvisao(incertoAtrasado),
  marcouComoPago: { dataRealizadoPagamento: incertoAberto.dataRealizadoPagamento, data: incertoAberto.data },
  buscaEquipe: buscaGastoEquipe(comum, 'equipe um'), buscaAluguel: buscaGastoEquipe(comum, 'aluguel equipamentos'),
  buscaAtrasado: buscaGastoEquipe(incertoAtrasado, 'atrasado'), buscaNaoBate: buscaGastoEquipe(comum, 'diesel'),
  parcelas: parcelas.map(function(p){ return {data: p.data, valor: p.valor, incerto: p.incerto,
    dataPrevistoPagamento: p.dataPrevistoPagamento, dataRealizadoPagamento: p.dataRealizadoPagamento,
    numeroParcelas: p.numeroParcelas, parcela: p.parcela}; }),
  linhaComumSemSituacao: linhaGastoEquipeHtml(comum, true).indexOf('cell-muted">—</span>') !== -1,
  linhaIncertaComSituacao: linhaGastoEquipeHtml(incertoAtrasado, true).indexOf('>Atrasado<') !== -1,
  linhaIncertaBotaoPagar: linhaGastoEquipeHtml(incertoAtrasado, true).indexOf('data-marcar-pago-gasto-equipe="GJ-0003"') !== -1,
  linhaPagaSemBotao: linhaGastoEquipeHtml(incertoPago, true).indexOf('data-marcar-pago-gasto-equipe') !== -1
}));""", extras=extras)
    r = json.loads(saida)
    assert r["statusComum"] == "Pago"
    assert r["statusAberto"] == "Pago"           # já foi marcado como pago antes de computar a Situação
    assert r["statusAtrasado"] == "Atrasado" and r["statusPago"] == "Pago"
    assert r["provisaoComum"] is True and r["provisaoIncertoNaoConta"] is False
    assert r["marcouComoPago"] == {"dataRealizadoPagamento": "2026-12-07", "data": "2026-12-07"}
    assert r["buscaEquipe"] is True and r["buscaAluguel"] is True and r["buscaAtrasado"] is True
    assert r["buscaNaoBate"] is False
    assert r["parcelas"] == [
        {"data": "2027-01-10", "valor": 12000, "incerto": True, "dataPrevistoPagamento": "2027-01-10",
         "dataRealizadoPagamento": None, "numeroParcelas": 3, "parcela": 1},
        {"data": "2027-02-10", "valor": 12000, "incerto": True, "dataPrevistoPagamento": "2027-02-10",
         "dataRealizadoPagamento": None, "numeroParcelas": 3, "parcela": 2},
        {"data": "2027-03-10", "valor": 12000, "incerto": True, "dataPrevistoPagamento": "2027-03-10",
         "dataRealizadoPagamento": None, "numeroParcelas": 3, "parcela": 3},
    ]
    assert r["linhaComumSemSituacao"] is True
    assert r["linhaIncertaComSituacao"] is True
    assert r["linhaIncertaBotaoPagar"] is True
    assert r["linhaPagaSemBotao"] is False


def test_modal_do_gasto_da_equipe_tem_incerto_e_parcelamento(html):
    """O modal de "Novo gasto"/"Editar gasto" ganha o toggle "Ainda não sei se foi pago" (sempre) e, só na criação
    (parcelar vários lançamentos de uma vez não faz sentido editando UM gasto que já existe), o toggle de
    parcelamento com valor mensal e quantidade de meses."""
    modal = _funcao(html, "modalGastoEquipe")
    for alvo in ("gj-incerto", "gj-data-pago", "gj-parcelado", "gj-parc-valor", "gj-parc-qtd", "gj-valor-row"):
        assert alvo in modal, alvo
    assert "editando ? '' :" in modal and "lançar vários meses de uma vez" in modal


def test_modal_do_gasto_da_equipe_permite_mais_de_uma_usina(html):
    """Pedido do HEAD da zeladoria (29/12/2026): um gasto (ex.: locação de equipamento) pode ser compartilhado entre
    mais de uma usina, cada uma com sua própria equipe/colaborador — "+ Adicionar outra usina" só na criação (mesmo
    raciocínio de "+ Adicionar outra data"), e o container de linhas sempre existe (fica vazio até
    criarLinhaUsinaGastoEquipe preencher)."""
    modal = _funcao(html, "modalGastoEquipe")
    assert "gj-usinas-lista" in modal and "btn-add-usina-gasto-equipe" in modal
    assert "editando ? '' :" in modal
    assert "é dividido automaticamente entre elas" in modal


def test_gasto_da_equipe_divide_o_valor_entre_usinas_na_criacao_e_no_parcelamento(html, tmp_path):
    """dividirValorIgual reparte o Valor total em partes iguais sem perder centavo (a última linha absorve o resto do
    arredondamento). onSalvarGastoEquipe gera um lançamento por combinação de Data × linha de Usina/Equipe (cada
    linha com sua própria usina/fornecedor/colaborador e sua fatia do valor); parcelado faz o mesmo por mês, uma
    série de parcelas por linha."""
    extras = ("dividirValorIgual", "somarMeses", "parcelasGastoEquipe", "onSalvarGastoEquipe", "r2")

    def fake_linha(usina, fornecedor_id, colaborador_id=""):
        return (
            "{ querySelector: function(sel){ "
            "if (sel === '.gj-usina-input') return {value: " + json.dumps(usina) + "}; "
            "if (sel === '.gj-equipe-row') return {value: " + json.dumps(fornecedor_id) + "}; "
            "if (sel === '.gj-colaborador-row') return {value: " + json.dumps(colaborador_id) + "}; } }"
        )

    cenario = r"""
function persist(){}
function showToast(){}
var editingGastoEquipeId = null;
state = { gastosEquipe: [] };
var campos = {
  'gj-forma': {value: 'Pix'}, 'gj-tipo': {value: 'Aluguel de equipamentos'}, 'gj-descricao': {value: ''},
  'gj-parcelado': {checked: false}, 'gj-incerto': {checked: false}, 'gj-data-pago': {value: ''},
  'gj-valor': {value: '1000'}, 'gj-parc-valor': {value: ''}, 'gj-parc-qtd': {value: ''},
  'overlay-gasto-equipe': {classList: {remove: function(){}}},
};
var datas = ['2027-01-05', '2027-01-06'];
var linhas = [""" + fake_linha("Usina A", "EQ1") + ", " + fake_linha("Usina B", "EQ2") + r"""];
global.document = { getElementById: function(id){ return campos[id]; }, querySelectorAll: function(sel){
  if (sel === '.gj-data-input') return datas.map(function(d){ return {value: d}; });
  if (sel === '.gj-usina-row') return linhas;
  return [];
} };
onSalvarGastoEquipe();
var criados = state.gastosEquipe.map(function(g){ return {usina: g.usina, fornecedorId: g.fornecedorId, valor: g.valor, data: g.data}; });

state.gastosEquipe = [];
campos['gj-parcelado'] = {checked: true};
campos['gj-parc-valor'] = {value: '1000'};
campos['gj-parc-qtd'] = {value: '2'};
datas = ['2027-02-01'];
onSalvarGastoEquipe();
var parcelados = state.gastosEquipe.map(function(g){ return {usina: g.usina, fornecedorId: g.fornecedorId, valor: g.valor,
  data: g.data, parcela: g.parcela, numeroParcelas: g.numeroParcelas, incerto: g.incerto}; });

console.log(JSON.stringify({
  criados: criados, parcelados: parcelados,
  divideExato: dividirValorIgual(1000, 2), divideComResto: dividirValorIgual(100, 3), divideUmaLinha: dividirValorIgual(950, 1),
}));
"""
    saida = _rodar_no_node(html, tmp_path, cenario, extras=extras)
    r = json.loads(saida)
    assert r["divideExato"] == [500, 500]
    assert r["divideComResto"] == [33.33, 33.33, 33.34]
    assert sum(r["divideComResto"]) == 100
    assert r["divideUmaLinha"] == [950]
    assert r["criados"] == [
        {"usina": "Usina A", "fornecedorId": "EQ1", "valor": 500, "data": "2027-01-05"},
        {"usina": "Usina B", "fornecedorId": "EQ2", "valor": 500, "data": "2027-01-05"},
        {"usina": "Usina A", "fornecedorId": "EQ1", "valor": 500, "data": "2027-01-06"},
        {"usina": "Usina B", "fornecedorId": "EQ2", "valor": 500, "data": "2027-01-06"},
    ]
    assert r["parcelados"] == [
        {"usina": "Usina A", "fornecedorId": "EQ1", "valor": 500, "data": "2027-02-01", "parcela": 1, "numeroParcelas": 2, "incerto": True},
        {"usina": "Usina A", "fornecedorId": "EQ1", "valor": 500, "data": "2027-03-01", "parcela": 2, "numeroParcelas": 2, "incerto": True},
        {"usina": "Usina B", "fornecedorId": "EQ2", "valor": 500, "data": "2027-02-01", "parcela": 1, "numeroParcelas": 2, "incerto": True},
        {"usina": "Usina B", "fornecedorId": "EQ2", "valor": 500, "data": "2027-03-01", "parcela": 2, "numeroParcelas": 2, "incerto": True},
    ]


# ── Detalhe por cliente na Composição (22/12/2026) ──
def test_detalhe_por_cliente_usa_a_usina_nao_o_campo_cliente_digitado(html, tmp_path):
    """Pedido do HEAD da zeladoria: ver o gasto de um cliente (ex.: Cliente A) em detalhe, porque o filtro "Cliente" de sempre só
    enxerga o texto digitado em `cliente` de cada parcela — não bate quando o contrato cobre usinas de mais de um
    cliente, e nunca pega o Primarizado (gastosEquipe não tem campo cliente). Aqui o cliente vem do cadastro da(s)
    usina(s) ligada(s). Revisão de 22/12/2026 (mesmo pedido): um contrato que cobre usina de mais de um cliente
    deixou de contar o valor cheio pro cliente filtrado — agora é a fatia rateada pela potência (MWp) das usinas
    dele dentro do contrato, pra não inflar o relatório de um cliente com gasto de outro. Por usina segue a mesma
    regra: dentro do contrato, cada usina leva sua fatia por potência, nunca o valor cheio repetido."""
    extras = ("mesAnoKey", "r2", "semAcentoLower", "usinaPorNomeCalc", "usinaPorNome", "usinasAtivas",
              "usinaDoFinanceiro", "usinasCadastroDoFinanceiro", "financeiroAtivos", "gastosEquipeAtivos",
              "finProvisoesAtivas", "finClientesDoRegistro", "finPesoUsinaMwp", "finEhContratoAnual",
              "somaPagamentosParciais", "pagamentosRealizadosDaParcela", "finEventosPcm", "finClienteDetalhe")
    saida = _rodar_no_node(html, tmp_path, r"""
var _cacheRender = null, _semAcentoCache = new Map();
state = {
  usinas: [
    {id:'U1', usina:'UFV Cliente A 01', cliente:'Cliente A', capacidadeMwp:2.5, potenciaRealMwp:null, excluido:false},
    {id:'U2', usina:'UFV Cliente A 02', cliente:'Cliente A', capacidadeMwp:1.8, potenciaRealMwp:null, excluido:false},
    {id:'U3', usina:'UFV Cliente A 03', cliente:'Cliente A', capacidadeMwp:3.0, potenciaRealMwp:null, excluido:false},
    {id:'U4', usina:'UFV Outro 01', cliente:'Outro Cliente', capacidadeMwp:0.9, potenciaRealMwp:null, excluido:false},
    {id:'U5', usina:'UFV Outro 02', cliente:'Outro Cliente', capacidadeMwp:4.0, potenciaRealMwp:null, excluido:false}
  ],
  financeiro: [
    {id:'FIN-1', usinas:['UFV Cliente A 01','UFV Cliente A 02','UFV Outro 01'], fornecedor:'Fornecedor Um', valorParcela:90000,
     numeroParcelas:12, dataPrevistoPagamento:'2026-12-05', dataRealizadoPagamento:'2026-12-05', excluido:false},
    {id:'FIN-2', usinas:['UFV Cliente A 03'], fornecedor:'Fornecedor Dois', valorParcela:60000, numeroParcelas:12,
     dataPrevistoPagamento:'2026-12-05', dataRealizadoPagamento:'2026-12-05', excluido:false},
    {id:'FIN-3', usinas:['UFV Cliente A 01'], fornecedor:'Fornecedor Tres', valorParcela:4900, numeroParcelas:3,
     dataPrevistoPagamento:'2026-11-20', dataRealizadoPagamento:'2026-11-22', excluido:false},
    {id:'FIN-4', usinas:['UFV Cliente A 02'], fornecedor:'Fornecedor Quatro', valorParcela:3000, numeroParcelas:2,
     dataPrevistoPagamento:'2026-12-28', dataRealizadoPagamento:null, excluido:false},
    {id:'FIN-5', usinas:['UFV Outro 02'], fornecedor:'Fornecedor Cinco', valorParcela:24767, numeroParcelas:12,
     dataPrevistoPagamento:'2026-12-05', dataRealizadoPagamento:'2026-12-05', excluido:false}
  ],
  gastosEquipe: [
    {id:'GJ-1', usina:'UFV Cliente A 01', valor:9224, data:'2026-12-10', excluido:false},
    {id:'GJ-2', usina:'UFV Cliente A 03', valor:2194, data:'2026-11-15', excluido:false}
  ],
  finProvisoes: []
};
var d = finClienteDetalhe(['2026-11', '2026-12'], 'Cliente A', { escopo: 'G' });
console.log(JSON.stringify(d));
""", extras=extras)
    d = json.loads(saida)
    nov, dez = d["porMes"]["2026-11"], d["porMes"]["2026-12"]
    assert nov["pago"] == 7094 and nov["aPagar"] == 0 and nov["totalPago"] == 7094
    assert nov["cats"] == {"anual": 0, "spot": 4900, "propria": 2194}
    # FIN-1 (contrato compartilhado, R$ 90.000) rateia pela potência: Cliente A fica com 4,3 de 5,2 MWp (82,75%) =
    # R$ 74.423,08 — não o valor cheio. FIN-2/FIN-4 são só de Cliente A (ratio 1, sem mudança).
    assert dez["pago"] == 143647.08 and dez["aPagar"] == 3000 and dez["totalPago"] == 183991 and dez["totalAPagar"] == 3000
    assert dez["cats"] == {"anual": 134423.08, "spot": 3000, "propria": 9224}
    usinas = {u["usina"]: u for u in d["usinas"]}
    assert set(usinas) == {"UFV Cliente A 01", "UFV Cliente A 02", "UFV Cliente A 03"}   # nunca a usina de Outro Cliente
    # Por usina também é rateado pela potência dentro do contrato (não o valor cheio repetido): FIN-1 dá 43.269,23
    # pra UFV Cliente A 01 (2,5 de 5,2 MWp) e 31.153,85 pra UFV Cliente A 02 (1,8 de 5,2 MWp); juntas somam os
    # 74.423,08 do dez["pago"] acima — sem dobrar a conta.
    assert usinas["UFV Cliente A 01"]["pago"] == 57393.23 and usinas["UFV Cliente A 01"]["aPagar"] == 0
    assert usinas["UFV Cliente A 02"]["pago"] == 31153.85 and usinas["UFV Cliente A 02"]["aPagar"] == 3000
    assert usinas["UFV Cliente A 03"]["pago"] == 62194
    assert len(d["rateio"]) == 1   # só a FIN-1 cobre usina de mais de um cliente
    rat = d["rateio"][0]
    assert rat["mes"] == "2026-12" and rat["fornecedor"] == "Fornecedor Um" and rat["valor"] == 90000
    assert rat["usinasCliente"] == 2 and rat["usinasTotal"] == 3
    assert abs(rat["pct"] - 4.3 / 5.2) < 1e-9
    assert rat["parte"] == 74423.08


def test_filtro_cliente_do_resumo_usa_a_usina_nao_so_o_texto_digitado(html, tmp_path):
    """Mesmo bug do teste acima, mas na FONTE ÚNICA dos números (finMesInfo/finPassaFiltro) — usada pelo Resumo, pelos
    KPIs, por Pagamentos/Provisões/Alterações/Simulação. Filtrar por Cliente só pelo texto `cliente` digitado deixava
    o Resumo mostrar muito menos do que o gasto real: ignorava o Primarizado (sem campo cliente) e não pegava
    contratos cobrindo usina de mais de um cliente. Agora finCtx/finRegistroLanc/finRegistroItem carregam uma lista
    `clientes` tirada do cadastro da(s) usina(s), e finPassaFiltro casa se QUALQUER um bater. Revisão de 22/12/2026:
    com um cliente só no filtro, finValorRateado faz o Resumo/KPIs/gráfico também ratearem pela potência (MWp) o
    contrato que cobre usina de mais de um cliente — bate com o card "Detalhe por cliente" da Composição."""
    extras = ("mesAnoKey", "r2", "tsMs", "semAcentoLower", "usinaPorNomeCalc", "usinaPorNome", "usinasAtivas",
              "usinaDoFinanceiro", "usinasCadastroDoFinanceiro", "finNomeNorm", "finClientesDoRegistro",
              "finClientesDoItem", "finPesoUsinaMwp", "somaPagamentosParciais", "pagamentosRealizadosDaParcela",
              "finEventosPcm", "pagamentosRealizadosDoGastoEquipe", "finEventosGastoEquipe",
              "financeiroAtivos", "gastosEquipeAtivos", "finProvisoesAtivas",
              "finConciliar", "finCtx", "finValorRateado", "finChaveFornecedor", "finTextosFornecedor",
              "finNomeFornecedor", "finRegistroLanc", "finRegistroItem", "finRegistroProvisao", "finPassaFiltro",
              "finFiltrosNorm", "metaMensalZeladoria", "metaDoMes", "finOrcamentoDoMes", "finSaldoProvisao", "finMesInfo")
    saida = _rodar_no_node(html, tmp_path, r"""
var _cacheRender = null, _semAcentoCache = new Map(), _finCtxCache = null, FIN_ORCAMENTO_PADRAO = 357902;
state = {
  usinas: [
    {id:'U1', usina:'UFV Cliente A 01', cliente:'Cliente A', capacidadeMwp:2.5, potenciaRealMwp:null, excluido:false},
    {id:'U2', usina:'UFV Cliente A 02', cliente:'Cliente A', capacidadeMwp:1.8, potenciaRealMwp:null, excluido:false},
    {id:'U3', usina:'UFV Cliente A 03', cliente:'Cliente A', capacidadeMwp:3.0, potenciaRealMwp:null, excluido:false},
    {id:'U4', usina:'UFV Outro 01', cliente:'Outro Cliente', capacidadeMwp:0.9, potenciaRealMwp:null, excluido:false},
    {id:'U5', usina:'UFV Outro 02', cliente:'Outro Cliente', capacidadeMwp:4.0, potenciaRealMwp:null, excluido:false}
  ],
  financeiro: [
    {id:'FIN-1', usinas:['UFV Cliente A 01','UFV Cliente A 02','UFV Outro 01'], fornecedor:'Fornecedor Um', valorParcela:90000,
     numeroParcelas:12, dataPrevistoPagamento:'2026-12-05', dataRealizadoPagamento:'2026-12-05', excluido:false},
    {id:'FIN-2', usinas:['UFV Cliente A 03'], fornecedor:'Fornecedor Dois', valorParcela:60000, numeroParcelas:12,
     dataPrevistoPagamento:'2026-12-05', dataRealizadoPagamento:'2026-12-05', excluido:false},
    {id:'FIN-3', usinas:['UFV Cliente A 01'], fornecedor:'Fornecedor Tres', valorParcela:4900, numeroParcelas:3,
     dataPrevistoPagamento:'2026-11-20', dataRealizadoPagamento:'2026-11-22', excluido:false},
    {id:'FIN-4', usinas:['UFV Cliente A 02'], fornecedor:'Fornecedor Quatro', valorParcela:3000, numeroParcelas:2,
     dataPrevistoPagamento:'2026-12-28', dataRealizadoPagamento:null, excluido:false},
    {id:'FIN-5', usinas:['UFV Outro 02'], fornecedor:'Fornecedor Cinco', valorParcela:24767, numeroParcelas:12,
     dataPrevistoPagamento:'2026-12-05', dataRealizadoPagamento:'2026-12-05', excluido:false}
  ],
  gastosEquipe: [
    {id:'GJ-1', usina:'UFV Cliente A 01', valor:9224, data:'2026-12-10', excluido:false},
    {id:'GJ-2', usina:'UFV Cliente A 03', valor:2194, data:'2026-11-15', excluido:false}
  ],
  finProvisoes: [], finVinculos: [], finItens: [], fornecedores: [], finAlias: []
};
var nov = finMesInfo('2026-11', { filtros: { clientes: ['Cliente A'] } });
var dez = finMesInfo('2026-12', { filtros: { clientes: ['Cliente A'] } });
console.log(JSON.stringify({ nov: { realizado: nov.realizado, aPagar: nov.aPagar }, dez: { realizado: dez.realizado, aPagar: dez.aPagar } }));
""", extras=extras)
    d = json.loads(saida)
    # mesmos valores do teste do "Detalhe por cliente" acima (dez["pago"]/["aPagar"]) — a FIN-5 (só de Outro Cliente)
    # fica de fora, e a FIN-1 (compartilhada) entra rateada pela potência: R$ 74.423,08 de R$ 90.000, não o valor cheio
    assert d["nov"] == {"realizado": 7094, "aPagar": 0}
    assert d["dez"] == {"realizado": 143647.08, "aPagar": 3000}


def test_visao_executiva_conta_o_pago_pela_data_real_nao_pelo_mes_previsto(html, tmp_path):
    """Pedido do HEAD da zeladoria (28/12/2026): a Visão Executiva (Resumo, gráfico, Pagamentos do mês) contava a
    parcela inteira no mês PREVISTO, só com um pago/a-pagar de sim-ou-não — uma parcela em aberto (sem Data
    realizada) com pagamento parcial já feito (ex.: 90 mil previstos, 70 mil já pagos) aparecia 100% "a pagar",
    escondendo os 70 mil que já saíram do caixa; e uma parcela paga num mês diferente do previsto contava no mês
    errado. finEventosPcm conserta isso: cada pagamento de verdade (pagamentosRealizadosDaParcela) conta no mês em
    que aconteceu; o que falta de uma parcela ainda aberta continua a pagar no mês previsto, como sempre."""
    extras = ("mesAnoKey", "r2", "tsMs", "semAcentoLower", "usinaPorNomeCalc", "usinaPorNome", "usinasAtivas",
              "usinaDoFinanceiro", "usinasCadastroDoFinanceiro", "finNomeNorm", "finClientesDoRegistro",
              "finClientesDoItem", "finPesoUsinaMwp", "somaPagamentosParciais", "pagamentosRealizadosDaParcela",
              "finEventosPcm", "financeiroAtivos", "gastosEquipeAtivos", "finProvisoesAtivas",
              "finConciliar", "finCtx", "finValorRateado", "finChaveFornecedor", "finTextosFornecedor",
              "finNomeFornecedor", "finRegistroLanc", "finRegistroItem", "finRegistroProvisao", "finPassaFiltro",
              "finFiltrosNorm", "metaMensalZeladoria", "metaDoMes", "finOrcamentoDoMes", "finSaldoProvisao", "finMesInfo")
    saida = _rodar_no_node(html, tmp_path, r"""
var _cacheRender = null, _semAcentoCache = new Map(), _finCtxCache = null, FIN_ORCAMENTO_PADRAO = 357902;
state = {
  usinas: [],
  financeiro: [
    // aberta (sem Data realizada), mas já pagou 70 mil dos 90 mil previstos, em 09/12 — os 70 mil não podem sumir
    {id:'FIN-A', fornecedor:'Fornecedor Um', valorParcela:90000, numeroParcelas:13,
     dataPrevistoPagamento:'2026-12-09', dataRealizadoPagamento:null,
     pagamentosParciais:[{data:'2026-12-09', valor:70000}], excluido:false},
    // prevista pra novembro, mas paga de fato em dezembro — tem que contar em dezembro, não em novembro
    {id:'FIN-B', fornecedor:'Fornecedor Dois', valorParcela:5000, numeroParcelas:1,
     dataPrevistoPagamento:'2026-11-15', dataRealizadoPagamento:'2026-12-03', excluido:false},
    // aberta, sem nenhum pagamento parcial — continua 100% a pagar no mês previsto, como sempre
    {id:'FIN-C', fornecedor:'Fornecedor Tres', valorParcela:8000, numeroParcelas:1,
     dataPrevistoPagamento:'2026-12-20', dataRealizadoPagamento:null, excluido:false},
    // simples, paga no mesmo mês previsto — não muda nada
    {id:'FIN-D', fornecedor:'Fornecedor Quatro', valorParcela:100000, numeroParcelas:1,
     dataPrevistoPagamento:'2026-12-05', dataRealizadoPagamento:'2026-12-05', excluido:false}
  ],
  gastosEquipe: [], finProvisoes: [], finVinculos: [], finItens: [], fornecedores: [], finAlias: []
};
var nov = finMesInfo('2026-11', { escopo: 'T' });
var dez = finMesInfo('2026-12', { escopo: 'T' });
console.log(JSON.stringify({ nov: { realizado: nov.realizado, aPagar: nov.aPagar }, dez: { realizado: dez.realizado, aPagar: dez.aPagar } }));
""", extras=extras)
    d = json.loads(saida)
    # novembro: FIN-B tinha previsto aqui, mas foi paga em dezembro — não sobra nada em novembro
    assert d["nov"] == {"realizado": 0, "aPagar": 0}
    # dezembro: FIN-A entra com os 70 mil já pagos (realizado) + 20 mil que ainda faltam (a pagar); FIN-B entra aqui
    # (paga de fato em dezembro); FIN-C continua 100% a pagar; FIN-D continua simples, pago no mesmo mês
    assert d["dez"]["realizado"] == 70000 + 5000 + 100000
    assert d["dez"]["aPagar"] == 20000 + 8000


# ── pagamento parcial do gasto da Equipe, igual já existe no Terceirizado (29/12/2026) ──
def test_gasto_da_equipe_pagamento_parcial_cada_pedaco_com_sua_data(html, tmp_path):
    """Mesmo mecanismo do financeiro (pagamentosRealizadosDaParcela/finEventosPcm, 22 e 28/12/2026), agora para um
    gasto `incerto` da Equipe (pedido do HEAD, 29/12/2026): "valor total" aqui é `g.valor` (gastoEquipe não tem
    `valorParcela`). Um gasto comum (não incerto) continua 1 evento só, no dia de sempre — já é tratado como pago,
    não precisa de pagamento parcial."""
    extras = ("somaPagamentosParciais", "pagamentosRealizadosDoGastoEquipe", "finEventosGastoEquipe", "mesAnoKey", "r2")
    saida = _rodar_no_node(html, tmp_path, r"""
var comum = { incerto: false, valor: 3000, data: '2026-12-10' };
var semParcial = { incerto: true, valor: 4000, dataPrevistoPagamento: '2026-12-31', dataRealizadoPagamento: null, pagamentosParciais: [] };
var comParcial = { incerto: true, valor: 4000, dataPrevistoPagamento: '2026-12-31', dataRealizadoPagamento: null, pagamentosParciais: [{data: '2026-12-29', valor: 2000}] };
var fechada = { incerto: true, valor: 5000, dataPrevistoPagamento: '2026-11-15', dataRealizadoPagamento: '2026-12-03', pagamentosParciais: [] };
console.log(JSON.stringify({
  eventosComum: finEventosGastoEquipe(comum), eventosSemParcial: finEventosGastoEquipe(semParcial),
  eventosComParcial: finEventosGastoEquipe(comParcial), eventosFechada: finEventosGastoEquipe(fechada),
  somaComParcial: somaPagamentosParciais(comParcial),
}));""", extras=extras)
    r = json.loads(saida)
    assert r["eventosComum"] == [{"mes": "2026-12", "data": "2026-12-10", "valor": 3000, "pago": True}]
    assert r["eventosSemParcial"] == [{"mes": "2026-12", "data": "2026-12-31", "valor": 4000, "pago": False}]
    assert r["eventosComParcial"] == [
        {"mes": "2026-12", "data": "2026-12-29", "valor": 2000, "pago": True},
        {"mes": "2026-12", "data": "2026-12-31", "valor": 2000, "pago": False},
    ]
    assert r["eventosFechada"] == [{"mes": "2026-12", "data": "2026-12-03", "valor": 5000, "pago": True}]
    assert r["somaComParcial"] == 2000


def test_visao_executiva_do_primarizado_conta_o_parcial_pela_data_real(html, tmp_path):
    """Pedido do HEAD da zeladoria (29/12/2026), de ponta a ponta: finCtx/finMesInfo (Resumo, gráfico) e
    finPagamentosMes (Pagamentos do mês por semana) contam cada pedaço de um gasto `incerto` no dia em que de fato
    foi pago, e o que falta no dia previsto — exemplo real do pedido: gasto de R$ 4.000 (locação de equipamento),
    pagou R$ 2.000 em 29/12, os outros R$ 2.000 continuam em aberto para 31/12."""
    extras = ("mesAnoKey", "r2", "tsMs", "semAcentoLower", "usinaPorNomeCalc", "usinaPorNome", "usinasAtivas",
              "usinaDoFinanceiro", "usinasCadastroDoFinanceiro", "finNomeNorm", "finClientesDoRegistro",
              "finClientesDoItem", "finPesoUsinaMwp", "somaPagamentosParciais", "pagamentosRealizadosDaParcela",
              "finEventosPcm", "pagamentosRealizadosDoGastoEquipe", "finEventosGastoEquipe",
              "financeiroAtivos", "gastosEquipeAtivos", "finProvisoesAtivas",
              "finConciliar", "finCtx", "finValorRateado", "finChaveFornecedor", "finTextosFornecedor",
              "finNomeFornecedor", "finRegistroLanc", "finRegistroItem", "finRegistroProvisao", "finPassaFiltro",
              "finFiltrosNorm", "metaMensalZeladoria", "metaDoMes", "finOrcamentoDoMes", "finSaldoProvisao",
              "finMesInfo", "finPagamentosMes")
    saida = _rodar_no_node(html, tmp_path, r"""
var _cacheRender = null, _semAcentoCache = new Map(), _finCtxCache = null, FIN_ORCAMENTO_PADRAO = 357902;
state = {
  usinas: [], financeiro: [],
  gastosEquipe: [
    {id:'GJ-A', fornecedorId:'EQ1', tipoGasto:'Locação Equipamento', valor:4000, data:'2026-12-31',
     incerto:true, dataPrevistoPagamento:'2026-12-31', dataRealizadoPagamento:null,
     pagamentosParciais:[{data:'2026-12-29', valor:2000}], excluido:false},
    {id:'GJ-B', fornecedorId:'EQ2', tipoGasto:'Locação Equipamento', valor:5000, data:'2026-12-03',
     incerto:true, dataPrevistoPagamento:'2026-11-15', dataRealizadoPagamento:'2026-12-03', pagamentosParciais:[], excluido:false},
    {id:'GJ-C', fornecedorId:'EQ3', tipoGasto:'Roçagem', valor:3000, data:'2026-12-10', excluido:false},
    {id:'GJ-D', fornecedorId:'EQ4', tipoGasto:'Locação Equipamento', valor:1500, data:'2026-12-20',
     incerto:true, dataPrevistoPagamento:'2026-12-20', dataRealizadoPagamento:null, pagamentosParciais:[], excluido:false}
  ],
  finProvisoes: [], finVinculos: [], finItens: [], fornecedores: [], finAlias: []
};
var nov = finMesInfo('2026-11', { escopo: 'P' });
var dez = finMesInfo('2026-12', { escopo: 'P' });
var pagDez = finPagamentosMes('2026-12', { escopo: 'P' });
var porData = {};
pagDez.linhas.forEach(function(l){ porData[l.data] = { valor: l.valor, pago: l.pago }; });
console.log(JSON.stringify({
  nov: { realizado: nov.realizado, aPagar: nov.aPagar }, dez: { realizado: dez.realizado, aPagar: dez.aPagar },
  qtdLinhasDez: pagDez.linhas.length, porData: porData,
}));
""", extras=extras)
    d = json.loads(saida)
    assert d["nov"] == {"realizado": 0, "aPagar": 0}
    assert d["dez"]["realizado"] == 2000 + 5000 + 3000
    assert d["dez"]["aPagar"] == 2000 + 1500
    assert d["qtdLinhasDez"] == 5
    assert d["porData"]["2026-12-29"] == {"valor": 2000, "pago": True}
    assert d["porData"]["2026-12-31"] == {"valor": 2000, "pago": False}
    assert d["porData"]["2026-12-03"] == {"valor": 5000, "pago": True}
    assert d["porData"]["2026-12-10"] == {"valor": 3000, "pago": True}
    assert d["porData"]["2026-12-20"] == {"valor": 1500, "pago": False}


def test_modal_de_pagamentos_parciais_serve_financeiro_e_gasto_da_equipe(html, tmp_path):
    """O modal "Pagamentos parciais" já existia só para o financeiro Terceirizado; agora `editingPagParcialEscopo`
    ('financeiro' ou 'equipe') decide de qual lista vem o registro (registroPagParcial) e qual campo é o valor
    total (valorTotalPagParcial) — sem misturar as duas listas."""
    extras = ("registroPagParcial", "valorTotalPagParcial", "openPagamentosParciais", "onAdicionarPagamentoParcial",
              "onExcluirPagamentoParcial", "somaPagamentosParciais", "r2")
    saida = _rodar_no_node(html, tmp_path, r"""
function render(){}
var editingPagParcialId = null, editingPagParcialEscopo = 'financeiro';
state = {
  financeiro: [{id:'FIN-X', fornecedor:'Fornecedor Um', ufv:'Usina X', valorParcela:9000, pagamentosParciais:[]}],
  gastosEquipe: [{id:'GJ-X', fornecedorId:'EQ1', usina:'Usina Y', valor:4000, pagamentosParciais:[]}],
  log: [],
};
var campos = {};
global.document = { getElementById: function(id){ return campos[id]; } };
function setCampos(data, valor){ campos = { 'pagparc-data': {value: data}, 'pagparc-valor': {value: String(valor)} }; }

function clone(x){ return JSON.parse(JSON.stringify(x)); }

openPagamentosParciais('GJ-X', 'equipe');
setCampos('2026-12-29', '2000');
onAdicionarPagamentoParcial();
var gastoDepois = clone(state.gastosEquipe[0]);

openPagamentosParciais('FIN-X', 'financeiro');
setCampos('2026-12-20', '3000');
onAdicionarPagamentoParcial();
var financeiroDepois = clone(state.financeiro[0]);

openPagamentosParciais('GJ-X', 'equipe');
onExcluirPagamentoParcial(0);
var gastoApagado = clone(state.gastosEquipe[0]);

console.log(JSON.stringify({
  gastoDepois: { pagamentosParciais: gastoDepois.pagamentosParciais, valorPagoParcial: gastoDepois.valorPagoParcial },
  financeiroDepois: { pagamentosParciais: financeiroDepois.pagamentosParciais, valorPagoParcial: financeiroDepois.valorPagoParcial },
  gastoApagado: { pagamentosParciais: gastoApagado.pagamentosParciais, valorPagoParcial: gastoApagado.valorPagoParcial },
  valorTotalEquipe: valorTotalPagParcial(state.gastosEquipe[0]),
  logAcoes: state.log.map(function(l){ return l.acao; }),
}));""", extras=extras)
    r = json.loads(saida)
    assert r["gastoDepois"] == {"pagamentosParciais": [{"data": "2026-12-29", "valor": 2000}], "valorPagoParcial": 2000}
    assert r["financeiroDepois"] == {"pagamentosParciais": [{"data": "2026-12-20", "valor": 3000}], "valorPagoParcial": 3000}
    assert r["gastoApagado"] == {"pagamentosParciais": [], "valorPagoParcial": 0}
    assert r["valorTotalEquipe"] == 4000   # g.valor, não valorParcela — gastoEquipe não tem esse campo
    assert r["logAcoes"] == ["pagamento-parcial", "pagamento-parcial", "pagamento-parcial-excluido"]


def test_tabelas_e_linha_do_gasto_da_equipe_ganham_a_coluna_pago_parcial(html):
    """A coluna "Pago (parcial)" aparece nas duas tabelas de gastos da Equipe (Acompanhamento e Mês a mês, colspan
    sobe de 11 para 12) e o botão só existe para um gasto `incerto` — comum continua sem essa pendência."""
    assert html.count('<th title="Soma do que já foi pago, quando o pagamento é feito aos poucos">Pago (parcial)</th>') >= 2
    assert html.count('<td colspan="12"><div class="empty-note">Nenhum gasto encontrado com esses filtros.</div></td>') == 2
    linha = _funcao(html, "linhaGastoEquipeHtml")
    assert 'data-pagparc-abrir' in linha and 'data-pagparc-escopo="equipe"' in linha


# ── "Desmarcar como pago" e editar pagamento parcial do Primarizado (29/12/2026) ──
def test_desmarcar_gasto_da_equipe_como_pago(html, tmp_path):
    """Pedido do HEAD (29/12/2026): "preciso que eu consiga editar tambem, caso eu tenha marcado como pago por
    exemplo e nao foi". `desmarcarGastoEquipeComoPago` é o inverso exato de `marcarGastoEquipeComoPago` — volta
    `dataRealizadoPagamento` pra null e `data` pra `dataPrevistoPagamento`. O menu "Desmarcar como pago" só aparece
    num gasto `incerto` já marcado como pago. `dataExibidaGastoEquipe` corrige o campo Data do modal Editar: um
    `incerto` mostra a Data prevista (não a Data realizada, que `g.data` passa a guardar depois de marcado como
    pago) — sem isso, reabrir e salvar qualquer edição sobrescrevia `dataPrevistoPagamento` com a data realizada,
    e o "Desmarcar" voltaria pra data errada."""
    extras = ("statusPagamento", "statusGastoEquipe", "statusPagamentoClasse", "gastoEhProvisao",
              "marcarGastoEquipeComoPago", "desmarcarGastoEquipeComoPago", "dataExibidaGastoEquipe",
              "buscaGastoEquipe", "menuMaisHtml", "itemMais", "linhaGastoEquipeHtml", "somaPagamentosParciais",
              "colaboradorById", "semAcentoLower", "r2")
    saida = _rodar_no_node(html, tmp_path, r"""
var _semAcentoCache = new Map();
state = { colaboradores: [], fornecedores: [{id: 'EQ1', empresa: 'Equipe Um'}] };
var base = {id: 'GJ-0001', data: '2026-12-09', formaPagamento: 'Pix', tipoGasto: 'Aluguel de equipamentos',
  fornecedorId: 'EQ1', valor: 950, descricao: '', usina: 'Usina A', servicos: [], incerto: true,
  dataPrevistoPagamento: '2026-12-09', dataRealizadoPagamento: null};
var aberto = Object.assign({}, base);
marcarGastoEquipeComoPago(aberto, '2026-12-07');
var marcadoDataRealizadoPagamento = aberto.dataRealizadoPagamento, marcadoData = aberto.data;
var linhaAntesDesmarcar = linhaGastoEquipeHtml(aberto, true);
var dataExibidaPago = dataExibidaGastoEquipe(aberto);
desmarcarGastoEquipeComoPago(aberto);
var desmarcadoDataRealizadoPagamento = aberto.dataRealizadoPagamento, desmarcadoData = aberto.data;
var linhaDepoisDesmarcar = linhaGastoEquipeHtml(aberto, true);
var dataExibidaAberta = dataExibidaGastoEquipe(aberto);

var comum = Object.assign({}, base, {incerto: false, data: '2026-12-05', dataPrevistoPagamento: null, dataRealizadoPagamento: null});
var dataExibidaComum = dataExibidaGastoEquipe(comum);

console.log(JSON.stringify({
  marcado: { dataRealizadoPagamento: marcadoDataRealizadoPagamento, data: marcadoData },
  linhaAntesTemDesmarcar: linhaAntesDesmarcar.indexOf('data-desmarcar-pago-gasto-equipe="GJ-0001"') !== -1,
  dataExibidaPago: dataExibidaPago,
  desmarcado: { dataRealizadoPagamento: desmarcadoDataRealizadoPagamento, data: desmarcadoData },
  linhaDepoisSemDesmarcar: linhaDepoisDesmarcar.indexOf('data-desmarcar-pago-gasto-equipe') !== -1,
  dataExibidaAberta: dataExibidaAberta,
  dataExibidaComum: dataExibidaComum,
}));""", extras=extras)
    r = json.loads(saida)
    assert r["marcado"] == {"dataRealizadoPagamento": "2026-12-07", "data": "2026-12-07"}
    assert r["linhaAntesTemDesmarcar"] is True
    assert r["dataExibidaPago"] == "2026-12-09"   # Data prevista, não a realizada (07/12)
    assert r["desmarcado"] == {"dataRealizadoPagamento": None, "data": "2026-12-09"}
    assert r["linhaDepoisSemDesmarcar"] is False
    assert r["dataExibidaAberta"] == "2026-12-09"
    assert r["dataExibidaComum"] == "2026-12-05"   # gasto comum (não incerto): sempre g.data


def test_editar_pagamento_parcial_do_gasto_da_equipe(html, tmp_path):
    """Mesmo pedido (29/12/2026): dá para editar um pagamento parcial já lançado (não só adicionar/excluir), caso
    tenha digitado a data ou o valor errado. `editingPagParcialIndex` guarda qual linha está sendo editada;
    `onAdicionarPagamentoParcial` atualiza no lugar (em vez de concatenar) quando há um índice em edição, e
    `onCancelarEdicaoPagamentoParcial` desiste sem mudar nada."""
    extras = ("registroPagParcial", "valorTotalPagParcial", "openPagamentosParciais", "onAdicionarPagamentoParcial",
              "onEditarPagamentoParcial", "onCancelarEdicaoPagamentoParcial", "onExcluirPagamentoParcial",
              "modalPagamentosParciais", "somaPagamentosParciais", "nomeFornecedor", "r2")
    saida = _rodar_no_node(html, tmp_path, r"""
function render(){}
var editingPagParcialId = null, editingPagParcialEscopo = 'financeiro', editingPagParcialIndex = null;
state = {
  financeiro: [],
  gastosEquipe: [{id:'GJ-X', fornecedorId:'EQ1', usina:'Usina Y', valor:4000, pagamentosParciais:[]}],
  fornecedores: [{id:'EQ1', empresa: 'Equipe Um'}],
  log: [],
};
var campos = {};
global.document = { getElementById: function(id){ return campos[id]; } };
function setCampos(data, valor){ campos = { 'pagparc-data': {value: data}, 'pagparc-valor': {value: String(valor)} }; }
function clone(x){ return JSON.parse(JSON.stringify(x)); }

openPagamentosParciais('GJ-X', 'equipe');
setCampos('2026-12-10', '1000');
onAdicionarPagamentoParcial();
setCampos('2026-12-20', '1500');
onAdicionarPagamentoParcial();
var apos2Lancamentos = clone(state.gastosEquipe[0].pagamentosParciais);

onEditarPagamentoParcial(0);
var modalEditando = modalPagamentosParciais();
var indiceEmEdicaoAoAbrir = editingPagParcialIndex;

setCampos('2026-12-11', '900');
onAdicionarPagamentoParcial();
var aposEditar = clone(state.gastosEquipe[0].pagamentosParciais);
var indiceDepoisDeSalvar = editingPagParcialIndex;

onEditarPagamentoParcial(1);
onCancelarEdicaoPagamentoParcial();
var aposCancelar = clone(state.gastosEquipe[0].pagamentosParciais);
var indiceDepoisDeCancelar = editingPagParcialIndex;

console.log(JSON.stringify({
  apos2Lancamentos: apos2Lancamentos,
  modalTemEditar: modalEditando.indexOf('data-pagparc-editar="0"') !== -1,
  modalTemSalvarAlteracao: modalEditando.indexOf('Salvar alteração') !== -1,
  modalTemCancelar: modalEditando.indexOf('btn-cancelar-edicao-pagparc') !== -1,
  indiceEmEdicaoAoAbrir: indiceEmEdicaoAoAbrir,
  aposEditar: aposEditar,
  indiceDepoisDeSalvar: indiceDepoisDeSalvar,
  aposCancelar: aposCancelar,
  indiceDepoisDeCancelar: indiceDepoisDeCancelar,
  valorPagoParcial: state.gastosEquipe[0].valorPagoParcial,
  logAcoes: state.log.map(function(l){ return l.acao; }),
}));""", extras=extras)
    r = json.loads(saida)
    assert r["apos2Lancamentos"] == [{"data": "2026-12-10", "valor": 1000}, {"data": "2026-12-20", "valor": 1500}]
    assert r["modalTemEditar"] is True
    assert r["modalTemSalvarAlteracao"] is True
    assert r["modalTemCancelar"] is True
    assert r["indiceEmEdicaoAoAbrir"] == 0
    # edição no lugar: a 1ª linha muda de 1000/10-12 para 900/11-12, a 2ª continua igual — não concatena uma 3ª
    assert r["aposEditar"] == [{"data": "2026-12-11", "valor": 900}, {"data": "2026-12-20", "valor": 1500}]
    assert r["indiceDepoisDeSalvar"] is None   # volta a formulário em branco depois de salvar a edição
    assert r["aposCancelar"] == r["aposEditar"]   # cancelar não muda os dados
    assert r["indiceDepoisDeCancelar"] is None
    assert r["valorPagoParcial"] == 2400
    assert r["logAcoes"] == ["pagamento-parcial", "pagamento-parcial", "pagamento-parcial-editado"]


# ── o serviço do App (S<n>) em Em andamento (16/12/2026) ──
_APP = r"""
state = { usinas: [{id: 'u1', usina: 'Usina Um'}], fornecedores: [] };
function sv(codigo, extra){ return Object.assign({codigo: codigo, usina_id: 'u1', usina: 'Usina Um', servico: 'ROÇAGEM',
  descricao: '', empresa: 'Empresa Um', status: 'em_campo', inicio: '2026-12-08', fim: '2026-12-12', primeira_apr: null,
  ultimo_rdo: null, dias: {completos: 0, justificados: 0, vazios: 0}, tela: '/t/zeladoria/os-campo?q=' + codigo,
  revisar: '/t/zeladoria/os-campo/servico/' + codigo}, extra || {}); }
var lista = [sv('S1'), sv('S2', {primeira_apr: '2026-12-01', fim: '2026-12-05', dias: {completos: 3, justificados: 1, vazios: 2}}),
  sv('S3', {status: 'finalizado', primeira_apr: '2026-12-01', ultimo_rdo: '2026-12-04', dias: {completos: 4, justificados: 0, vazios: 0}})
].map(andamentoDoServicoApp);
"""


def test_o_servico_do_app_entra_em_andamento(html, tmp_path):
    """Levi, 16/12/2026: "se serviços aparecer para em andamento, pode colocar aí para em andamento. Tá liberado". O
    serviço do App (criado em Fornecedores › Serviços do App) ganha cartão na Lista e lugar no Kanban, com o estado pela
    1ª APR e pelo último RDO do link; nada se marca à mão nele (vem do link), e o Revisar leva à página do Nexus."""
    situacoes = re.search(r"\nvar KANBAN_SITUACOES = \[.*?\n\];", html, re.S).group(0)
    saida = _rodar_no_node(html, tmp_path, situacoes + _APP + r"""
console.log(JSON.stringify({ sit: lista.map(andamentoSituacao), cartoes: lista.map(andamentoCartaoAppHtml),
  kb: renderAndamentoKanban(lista), chave: lista.map(andamentoChave), quem: andamentoQuem(lista[0]),
  usina: lista[0].grupo.usina }));
""", extras=("zelFrase", "zelPlural", "etapaPrevisto", "andamentoPrevisto", "andamentoFaltas", "faseCurta",
             "andamentoEstado", "andamentoAtrasoHtml", "andamentoSituacao", "andamentoChave", "andamentoQuem",
             "andamentoKanbanCardHtml", "renderAndamentoKanban", "andamentoDoServicoApp", "andamentoCartaoAppHtml"))
    r = json.loads(saida)
    assert r["sit"] == ["comecar", "execucao", "fechar"] and r["usina"] == "Usina Um"
    assert r["chave"] == ["app:S1", "app:S2", "app:S3"] and r["quem"] == ["Empresa Um", "Serviço do App"]
    c1, c2, c3 = r["cartoes"]
    assert 'data-app-andamento="S1"' in c1 and "Começa em 08/12" in c1 and "Serviço do App" in c1
    assert "Empresa Um" in c1 and "Nada enviado ainda" in c1 and ">Revisar</a>" not in c1
    assert "Em execução desde 01/12" in c2 and "devia terminar em 05/12" in c2 and "Atrasado" in c2
    assert "3 dias completos" in c2 and "1 dia justificado" in c2 and "zel-falta--critico" in c2 and "2 dias sem nada" in c2
    assert "Executado em 04/12" in c3 and "Aguardando revisão" in c3 and ">Revisar</a>" in c3
    assert 'href="/t/zeladoria/os-campo/servico/S3" target="_top"' in c3 and "data-etapa" not in c3
    assert 'data-kb-ir="app:S3"' in r["kb"] and "font-size" not in "".join(r["cartoes"])


def test_a_usina_que_mudou_de_dono_herda_a_meta_no_farol(html, tmp_path):
    """25/12/2026: nove usinas mudaram de cliente e ficaram sem meta. Vale a do cliente de antes até o novo ter a dele."""
    saida = _rodar_no_node(html, tmp_path, r"""
function zcMetaUsina(u){ return u.contrato || null; }
function meta(u){ var i = analiseUsinaInfo(Object.assign({dataMobilizacao: '2026-03-10'}, u), []); return [i.minRocagens, i.minLavagens, i.lim]; }
state = {regrasCliente: [{cliente: 'Sol Norte', periodoMeses: 12, minRocagens: 1, minLavagens: 2}]};
var out = {herda: meta({cliente: 'VentoSul', clienteAnterior: 'Sol Norte'}), semAnterior: meta({cliente: 'VentoSul'}),
  contrato: meta({cliente: 'VentoSul', clienteAnterior: 'Sol Norte', contrato: {rocagens: 4, lavagens: null}})};
state.regrasCliente.push({cliente: 'VentoSul', periodoMeses: 6, minRocagens: 3, minLavagens: 3});
out.propria = meta({cliente: 'VentoSul', clienteAnterior: 'Sol Norte'});
console.log(JSON.stringify(out));
""", extras=("regraCliente", "analiseAddMeses", "analiseDiasEntre", "somarDias", "analiseAnoContrato", "analiseUsinaInfo"))
    r = json.loads(saida)
    assert r["herda"] == [1, 2, "2027-03-09"]
    assert r["semAnterior"] == [None, None, "2027-03-09"]      # sem meta, o ano de contrato corre do mesmo jeito
    assert r["contrato"][:2] == [4, None]                      # a meta do contrato do cliente novo vence a herdada
    assert r["propria"] == [3, 3, "2027-03-09"]


# ── importação do cronograma executivo (pedido do HEAD, 31/12/2026, depois de mandar o HTML da "Rota Eco Clean") ──
_IMPORT_CRONO = r"""
var _semAcentoCache = new Map();
var EXECUTOR_GENERICO = /a contratar|a definir|^lote\b|fornecedor local|diarista local|t[ée]cnico local/i;
var USINAS_TEST = {};
function usinaPorNome(nome){ return USINAS_TEST[nome] || null; }
var PLANOS_TEST = [];
function planejadosAtivos(){ return PLANOS_TEST; }
function grupos(){ return []; }
function mapaCriticidadePorUsina(){ return {}; }
function usina(id, nome, uf){ return { id: id, usina: nome, uf: uf || 'SP' }; }
function linha(over){ return Object.assign({ s: 'R', u: 'Usina A', i: '2026-12-07', f: '2027-01-06', forn: '', semExecutor: false, st: '' }, over || {}); }
"""
_IMPORT_CRONO_EXTRAS = ("chaveNomeLivre", "semAcentoLower", "contratosAtivos", "contratoFornecedorNome",
                        "contratoDoExecutorTexto", "contratoDoEscopo", "contratoOSAtivas", "planoDoObjetoServico",
                        "etapaPrevisto", "analiseDiasEntre", "rotaEquipeAtiva", "planoImportCrono")


def test_import_cronograma_contrato_anual_pelo_nome_generico(html, tmp_path):
    """Pedido do HEAD (31/12/2026): "se for fornecedor de contrato anual e aquela usina fizer parte do contrato
    anual então vai ja contar como serviço do contrato anual". Antes só os dois fornecedores fixos de sempre (os
    dois hardcoded no código) entravam pelo contrato no import — um fornecedor novo com contrato anual de verdade e
    a usina no escopo dele (caso real: "Eco Clean") virava Planejado, igual um diarista avulso. Agora qualquer
    fornecedor de contrato anual ativo casa pelo nome (contratoDoExecutorTexto), não só os dois de antes."""
    saida = _rodar_no_node(html, tmp_path, _IMPORT_CRONO + r"""
USINAS_TEST['Fernandópolis'] = usina('U1', 'Fernandópolis', 'SP');
state = { contratos: [{ id: 'C1', excluido: false, fornecedorId: 'F1', nome: 'Contrato Eco Clean',
  escopo: [{ id: 'E1', usinaId: 'U1', usinaNome: 'Fernandópolis', rocagem: true, lavagens: 0 }] }],
  contratoOS: [], fornecedores: [{ id: 'F1', empresa: 'Eco Clean' }], rotaEquipe: [] };
var linhas = [linha({ s: 'R', u: 'Fernandópolis', i: '2026-12-07', f: '2027-01-06', forn: 'Eco Clean (equipe roçagem/poda)' })];
var acoes = planoImportCrono(linhas, null);
console.log(JSON.stringify({ tipo: acoes[0].tipo, contratoId: acoes[0].contrato ? acoes[0].contrato.id : null, equipe: acoes[0].equipe }));
""", extras=_IMPORT_CRONO_EXTRAS)
    r = json.loads(saida)
    assert r["tipo"] == "os-criar"
    assert r["contratoId"] == "C1"
    assert r["equipe"] == "equipe roçagem/poda"


def test_contrato_do_escopo_poda_quimica_usa_regra_da_rocagem(html, tmp_path):
    """contratoDoEscopo (usada pra marcar "emergencial" e, antes de 31/12/2026, pelo executorDeduzido) tratava a poda
    química igual lavagem (checava `lavagens`, não `rocagem`) — um contrato só de roçagem (sem lavagem nenhuma)
    nunca "achava" a poda química do próprio escopo dele. Poda química anda junto da roçagem (mesma criticidade de
    vegetação, mesma cor no cronograma), não da lavagem."""
    saida = _rodar_no_node(html, tmp_path, r"""
state = { contratos: [{ id: 'C1', excluido: false, escopo: [{ id: 'E1', usinaId: 'U1', rocagem: true, lavagens: 0 }] }] };
console.log(JSON.stringify({
  poda: !!contratoDoEscopo('U1', 'PODA QUÍMICA'),
  rocagem: !!contratoDoEscopo('U1', 'ROÇAGEM'),
  lavagem: !!contratoDoEscopo('U1', 'LIMPEZA DE MÓDULOS')
}));
""", extras=("contratosAtivos", "contratoDoEscopo"))
    r = json.loads(saida)
    assert r["poda"] is True
    assert r["rocagem"] is True
    assert r["lavagem"] is False


def test_import_cronograma_nao_desmarca_servico_novo_em_andamento(html, tmp_path):
    """Pedido do HEAD (31/12/2026): "toda vez que eu subo poda quimica ele nao sobe no sistema por algum erro e eu
    tenho que botar manual". Causa: um serviço com "real" no arquivo (mesmo só "em andamento", não concluído) que
    não tinha nenhum par no app vinha SEMPRE desmarcado — e poda química, por ser um serviço novo no cronograma
    (sem histórico de planejados anteriores pra casar), caía nesse caso o tempo todo. Agora só desmarca sozinho
    quando o arquivo diz que o serviço já foi CONCLUÍDO (st "done"); "em andamento" sem par fica marcado — é
    serviço novo mesmo, precisa entrar."""
    saida = _rodar_no_node(html, tmp_path, _IMPORT_CRONO + r"""
USINAS_TEST['Usina A'] = usina('U1', 'Usina A', 'SP');
state = { contratos: [], contratoOS: [], fornecedores: [], rotaEquipe: [] };
var emAndamento = linha({ s: 'P', u: 'Usina A', i: '2026-12-16', f: '2027-01-09', forn: 'Diarista Beltrano', st: 'prog', ri: '2026-12-16' });
var concluido = linha({ s: 'P', u: 'Usina A', i: '2026-11-01', f: '2026-11-10', forn: 'Diarista Beltrano', st: 'done', ri: '2026-11-01', rf: '2026-11-10' });
var acoes = planoImportCrono([emAndamento, concluido], null);
console.log(JSON.stringify(acoes.map(function(a){ return { tipo: a.tipo, sel: a.sel }; })));
""", extras=_IMPORT_CRONO_EXTRAS)
    r = json.loads(saida)
    assert r[0] == {"tipo": "plan-criar", "sel": True}    # em andamento, sem par no app: fica marcado (a correção)
    assert r[1] == {"tipo": "plan-criar", "sel": False}   # já concluído no arquivo, sem par no app: continua desmarcado


def test_import_cronograma_dois_fornecedores_diferentes_nao_se_mesclam(html, tmp_path):
    """Pedido do HEAD (31/12/2026): "se claro tiver a usina com o mesmo serviço com dois fornecedores diferentes ai
    pode duplicar e eu mesmo excluo". Antes, sem achar o MESMO fornecedor, o import casava com o planejado de data
    mais parecida mesmo que já tivesse outro fornecedor específico — e mantinha o fornecedor antigo do app,
    descartando o nome novo do arquivo (ficava parecendo que "atualizou" quando na verdade são dois serviços
    diferentes). Agora só casa pela data quando o planejado existente está sem fornecedor específico (vazio ou
    genérico, tipo "a definir"/"diarista local"); um fornecedor específico diferente vira um novo item (duplica)."""
    saida = _rodar_no_node(html, tmp_path, _IMPORT_CRONO + r"""
USINAS_TEST['Usina A'] = usina('U1', 'Usina A', 'SP');
state = { contratos: [], contratoOS: [], fornecedores: [], rotaEquipe: [] };
function existente(executor){ return { id: 'PLN-001', usinaId: 'U1', usinaNome: 'Usina A', servico: 'ROÇAGEM',
  executor: executor, inicio: '2026-12-01', fim: '2026-12-05', status: 'proposto', excluido: false }; }
var linhaArq = linha({ s: 'R', u: 'Usina A', i: '2026-12-10', f: '2026-12-15', forn: 'Eco Clean' });
PLANOS_TEST = [existente('Diarista Beltrano')];
var comOutroFornecedor = planoImportCrono([linhaArq], null)[0];
PLANOS_TEST = [existente('A definir')];
var comGenerico = planoImportCrono([linhaArq], null)[0];
console.log(JSON.stringify({
  outroFornecedor: { tipo: comOutroFornecedor.tipo, planId: comOutroFornecedor.plan ? comOutroFornecedor.plan.id : null, executor: comOutroFornecedor.executor },
  generico: { tipo: comGenerico.tipo, planId: comGenerico.plan ? comGenerico.plan.id : null, executor: comGenerico.executor, trocaExecutor: comGenerico.trocaExecutor }
}));
""", extras=_IMPORT_CRONO_EXTRAS)
    r = json.loads(saida)
    # fornecedor específico diferente: NÃO mexe no PLN-001, cria um novo (duplica, pra excluir na mão)
    assert r["outroFornecedor"] == {"tipo": "plan-criar", "planId": None, "executor": "Eco Clean"}
    # fornecedor genérico ("a definir"): continua casando e trocando pelo nome do arquivo, como sempre
    assert r["generico"]["tipo"] == "plan-atualizar"
    assert r["generico"]["planId"] == "PLN-001"
    assert r["generico"]["trocaExecutor"] == "A definir"


def test_executor_do_rotulo_crono_reconhece_nomes_da_tela_planejamento(html, tmp_path):
    """Caso real (31/12/2026): um cronograma gerado olhando a tela do Planejamento vem com "Equipe Lafaete" e
    "Equipe Joel" — os nomes que só aparecem NA TELA (rotuloEquipePlanejamento, 29/12/2026), não os do cadastro
    ("Rota da Equipe" e "Joel Sudeste"). O import precisa desfazer essa troca pra reconhecer quem é quem."""
    saida = _rodar_no_node(html, tmp_path, r"""
console.log(JSON.stringify({
  lafaete: executorDoRotuloCrono('25/03–31/03 · Equipe Lafaete').forn,
  lafaeteComEquipe: executorDoRotuloCrono('25/03–31/03 · Equipe Lafaete (equipe roçagem/poda)').forn,
  joel: executorDoRotuloCrono('25/03–31/03 · Equipe Joel').forn,
  rota: executorDoRotuloCrono('25/03–31/03 · Rota da Equipe').forn,
  outro: executorDoRotuloCrono('25/03–31/03 · Eco Clean').forn
}));
""", extras=("executorDoRotuloCrono",))
    r = json.loads(saida)
    assert r["lafaete"] == "Rota da Equipe"
    assert r["lafaeteComEquipe"] == "Rota da Equipe"
    assert r["joel"] == "Joel Sudeste"
    assert r["rota"] == "Rota da Equipe"
    assert r["outro"] == "Eco Clean"


def test_import_cronograma_equipe_lafaete_atualiza_parada_existente(html, tmp_path):
    """Caso real (31/12/2026, pedido do HEAD): um cronograma novo com "Equipe Lafaete" no lugar de "Rota da
    Equipe" fazia o import não reconhecer NEM a rota nem o contrato — Inhapi, Santana do Ipanema etc., que já
    tinham parada aberta na Rota da Equipe, vinham como "criar planejado" (um serviço novo) em vez de atualizar a
    data da parada que já existia."""
    saida = _rodar_no_node(html, tmp_path, _IMPORT_CRONO + r"""
USINAS_TEST['Inhapi'] = usina('U1', 'Inhapi', 'AL');
state = { contratos: [], contratoOS: [], fornecedores: [], rotaEquipe: [
  { id: 'RJ-001', usinaId: 'U1', ordem: 1, dataInicio: '2026-12-01', dataFim: '2026-12-05', servicos: ['ROÇAGEM'], concluida: false, excluido: false, etapas: {} }
] };
var forn = executorDoRotuloCrono('25/03–31/03 · Equipe Lafaete').forn;
var linhaArq = linha({ s: 'R', u: 'Inhapi', i: '2026-12-25', f: '2026-12-31', forn: forn });
var acao = planoImportCrono([linhaArq], null)[0];
console.log(JSON.stringify({ forn: forn, tipo: acao.tipo, paradaId: acao.parada ? acao.parada.id : null }));
""", extras=_IMPORT_CRONO_EXTRAS + ("executorDoRotuloCrono",))
    r = json.loads(saida)
    assert r["forn"] == "Rota da Equipe"
    assert r["tipo"] == "rota-atualizar"
    assert r["paradaId"] == "RJ-001"


def test_import_cronograma_reconhece_equipe_lafaete_joel_em_qualquer_formato(html, tmp_path):
    """planoImportCrono desfaz "Equipe Lafaete"/"Equipe Joel" sozinho (não só via executorDoRotuloCrono, que é só
    do formato "ROWS") — vale pra qualquer formato de arquivo que escreva o executor direto no campo `forn`."""
    saida = _rodar_no_node(html, tmp_path, _IMPORT_CRONO + r"""
USINAS_TEST['Inhapi'] = usina('U1', 'Inhapi', 'AL');
state = { contratos: [], contratoOS: [], fornecedores: [], rotaEquipe: [
  { id: 'RJ-001', usinaId: 'U1', ordem: 1, dataInicio: '2026-12-01', dataFim: '2026-12-05', servicos: ['ROÇAGEM'], concluida: false, excluido: false, etapas: {} }
] };
var linhaArq = linha({ s: 'R', u: 'Inhapi', i: '2026-12-25', f: '2026-12-31', forn: 'Equipe Lafaete' });
var acao = planoImportCrono([linhaArq], null)[0];
console.log(JSON.stringify({ tipo: acao.tipo, paradaId: acao.parada ? acao.parada.id : null }));
""", extras=_IMPORT_CRONO_EXTRAS)
    r = json.loads(saida)
    assert r["tipo"] == "rota-atualizar"
    assert r["paradaId"] == "RJ-001"


def test_import_cronograma_rota_mantem_janela_propria_por_servico(html, tmp_path):
    """Caso real (31/12/2026, pedido do HEAD): Iramaia II tem roçagem (05/01-16/01) e lavagem
    (17/01-22/01) em datas DIFERENTES no arquivo do Lafaete, mas as duas casam com a MESMA parada
    (RJ-001, que já tem os dois serviços). Cada ação tem que guardar a janela do SEU PRÓPRIO serviço
    (a.ini/a.fim), não a união — a união (a.uniao) é só pra mostrar o período geral da parada."""
    saida = _rodar_no_node(html, tmp_path, _IMPORT_CRONO + r"""
USINAS_TEST['Iramaia II'] = usina('U1', 'Iramaia II', 'BA');
state = { contratos: [], contratoOS: [], fornecedores: [], rotaEquipe: [
  { id: 'RJ-001', usinaId: 'U1', ordem: 1, dataInicio: '2026-12-01', dataFim: '2026-12-05', servicos: ['ROÇAGEM', 'LIMPEZA DE MÓDULOS'], concluida: false, excluido: false, etapas: {} }
] };
var linRoc = linha({ s: 'R', u: 'Iramaia II', i: '2027-01-05', f: '2027-01-16', forn: 'Equipe Lafaete' });
var linLav = linha({ s: 'L', u: 'Iramaia II', i: '2027-01-17', f: '2027-01-22', forn: 'Equipe Lafaete' });
var acoes = planoImportCrono([linRoc, linLav], null);
console.log(JSON.stringify(acoes.map(function(a){
  return { servico: a.servico, tipo: a.tipo, paradaId: a.parada ? a.parada.id : null, ini: a.ini, fim: a.fim, uniaoIni: a.uniao.ini, uniaoFim: a.uniao.fim };
})));
""", extras=_IMPORT_CRONO_EXTRAS)
    acoes = json.loads(saida)
    assert len(acoes) == 2
    roc = next(a for a in acoes if a["servico"] == "ROÇAGEM")
    lav = next(a for a in acoes if a["servico"] == "LIMPEZA DE MÓDULOS")
    assert roc["tipo"] == "rota-atualizar" and roc["paradaId"] == "RJ-001"
    assert lav["tipo"] == "rota-atualizar" and lav["paradaId"] == "RJ-001"
    assert roc["ini"] == "2027-01-05" and roc["fim"] == "2027-01-16"
    assert lav["ini"] == "2027-01-17" and lav["fim"] == "2027-01-22"
    assert roc["uniaoIni"] == "2027-01-05" and roc["uniaoFim"] == "2027-01-22"
    assert lav["uniaoIni"] == "2027-01-05" and lav["uniaoFim"] == "2027-01-22"


_ROTA_JANELA_SERVICO = r"""
function contratoOSAtivas(){ return []; }
function grupos(){ return []; }
function itensPlanejadosLinhaDoTempo(){ return []; }
function andamentoDaRotaServico(){ return { concluido: false }; }
function equipeDaParada(){ return null; }
"""
_ROTA_JANELA_SERVICO_EXTRAS = ("objetoEtapaRota", "servicosDaRota", "rotaEquipeAtiva", "itensLinhaDoTempo",
                               "marcarConflitosCronograma", "montarPlanoReal", "segmentosPlanoReal", "analiseDiasEntre",
                               "etapasRotaParaLinha")


def test_itens_linha_do_tempo_respeita_janela_individual_da_rota(html, tmp_path):
    """Com `etapas[sv].planIni/planFim` guardado (pelo import, ou editado à mão), o Gantt do
    Planejamento mostra CADA serviço da parada no seu próprio período, em vez de esticar os dois
    pro período geral da parada (r.dataInicio/r.dataFim)."""
    saida = _rodar_no_node(html, tmp_path, _ROTA_JANELA_SERVICO + r"""
state = { usinas: [{ id: 'U1', usina: 'Iramaia II', uf: 'BA' }], rotaEquipe: [
  { id: 'RJ-001', usinaId: 'U1', ordem: 1, dataInicio: '2027-01-05', dataFim: '2027-01-22', servicos: ['ROÇAGEM', 'LIMPEZA DE MÓDULOS'], concluida: false, excluido: false, etapas: {
    'ROÇAGEM': { etapas: {}, dataExecucaoInicio: null, dataExecucaoFim: null, numeroOs: null, planIni: '2027-01-05', planFim: '2027-01-16' },
    'LIMPEZA DE MÓDULOS': { etapas: {}, dataExecucaoInicio: null, dataExecucaoFim: null, numeroOs: null, planIni: '2027-01-17', planFim: '2027-01-22' }
  } }
] };
var itens = itensLinhaDoTempo();
console.log(JSON.stringify(itens.map(function(i){ return { servico: i.servico, inicio: i.inicio, fim: i.fim }; })));
""", extras=_ROTA_JANELA_SERVICO_EXTRAS)
    itens = json.loads(saida)
    roc = next(i for i in itens if i["servico"] == "ROÇAGEM")
    lav = next(i for i in itens if i["servico"] == "LIMPEZA DE MÓDULOS")
    assert roc["inicio"] == "2027-01-05" and roc["fim"] == "2027-01-16"
    assert lav["inicio"] == "2027-01-17" and lav["fim"] == "2027-01-22"


def test_itens_linha_do_tempo_sem_override_usa_periodo_geral_da_parada(html, tmp_path):
    """Compatibilidade: uma parada antiga, sem `planIni/planFim` guardado pra nenhum serviço,
    continua mostrando os dois serviços no período geral da parada — igual sempre foi."""
    saida = _rodar_no_node(html, tmp_path, _ROTA_JANELA_SERVICO + r"""
state = { usinas: [{ id: 'U1', usina: 'Iramaia II', uf: 'BA' }], rotaEquipe: [
  { id: 'RJ-001', usinaId: 'U1', ordem: 1, dataInicio: '2027-01-05', dataFim: '2027-01-22', servicos: ['ROÇAGEM', 'LIMPEZA DE MÓDULOS'], concluida: false, excluido: false, etapas: {} }
] };
var itens = itensLinhaDoTempo();
console.log(JSON.stringify(itens.map(function(i){ return { servico: i.servico, inicio: i.inicio, fim: i.fim }; })));
""", extras=_ROTA_JANELA_SERVICO_EXTRAS)
    itens = json.loads(saida)
    roc = next(i for i in itens if i["servico"] == "ROÇAGEM")
    lav = next(i for i in itens if i["servico"] == "LIMPEZA DE MÓDULOS")
    assert roc["inicio"] == "2027-01-05" and roc["fim"] == "2027-01-22"
    assert lav["inicio"] == "2027-01-05" and lav["fim"] == "2027-01-22"


def test_etapas_rota_para_linha_preserva_janela_individual_ao_salvar(html, tmp_path):
    """`etapasRotaParaLinha` monta o objeto salvo no banco (pedido pontual, 2026-09) — sem passar
    `planIni`/`planFim` adiante aqui, a data individual editada ou importada sumiria ao salvar."""
    saida = _rodar_no_node(html, tmp_path, r"""
var salvo = etapasRotaParaLinha({ 'ROÇAGEM': { etapas: { agendamento: { feito: true } }, dataExecucaoInicio: '2027-01-05', dataExecucaoFim: null, numeroOs: 'OS1', planIni: '2027-01-05', planFim: '2027-01-16' } });
console.log(JSON.stringify(salvo));
""", extras=("etapasRotaParaLinha",))
    salvo = json.loads(saida)
    assert salvo["ROÇAGEM"]["planIni"] == "2027-01-05"
    assert salvo["ROÇAGEM"]["planFim"] == "2027-01-16"
    assert salvo["ROÇAGEM"]["numeroOs"] == "OS1"
