"""O clone do app do Radar (nexus/torres/zeladoria/clone/radar.html), limpo pelo ferramentas/zeladoria_limpar_clone.py.

Ele entra no repositório público sem o Supabase (sem endereço, sem chave, sem o carregador das CDNs) e sem e-mail de
gente; os nomes de colega o test_sem_nomes_no_repositorio.py cobre. Os dois marcadores são onde a torre, ao servir,
põe a configuração e a ponte (nexus/static/zeladoria/ponte.js)."""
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
    # 2 sozinhas + 1 na alternância, que desde 19/11/2026 traz a ficha de cada fornecedor no lugar do nome (o nome mora no
    # banco, nos textos reservados; a rota com login devolve a regra inteira: tests/test_zeladoria_reservados_19_11.py)
    assert html.count(r"/^\s*rota\b") == 3
    assert re.search(r"/\^\\s\*rota\\b\|zlfornecedor\d\d\|zlfornecedor\d\d/i", html)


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


def _rodar_no_node(html, tmp_path, cenario):
    if not shutil.which("node"):
        pytest.skip("sem node nesta máquina")
    farol = re.search(r"\nvar FAROL_BLOQUEIA_APROVACAO = [^\n]*", html).group(0)
    funcoes = ("esc", "fmtMoney", "fmtDate", "fornecedorById", "nomeFornecedor", "tipoFornecedor", "groupKeyOf",
               "usinaById", "rotuloUsina", "farolQueTravaEscolha", "onEscolherFornecedor", "onMudarStatusCotacao",
               "lixeiraItens")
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
