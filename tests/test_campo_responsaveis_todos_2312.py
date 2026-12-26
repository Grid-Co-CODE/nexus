"""A tabela de todos os responsáveis (Levi, 23/12/2026). Sobre a de antes: "tá feião [...] o amarelo ele tá meio opaco [...]
um cinza do nada [...] um monte de número"; no esboço que ele aprovou: "uma coluna de total de pendências", as usinas
perto dos nomes e "um destaque maior entre as áreas, performance, acompanhamento e manutenção"; por fim, sem os ícones das
áreas e com a ponta "um pouquinho mais quadrada". As usinas daqui são inventadas (a fixture da Visão do responsável)."""
import re
import subprocess
from pathlib import Path

from nexus.campo import responsaveis as R
from nexus.campo import visao
from test_campo_responsaveis import banco, manut, tela  # noqa: F401  (fixtures)

RAIZ = Path(__file__).resolve().parents[1] / "nexus"
URL = "/t/campo/responsaveis"
AREAS = ["Performance", "Acompanhamento", "Manutenção", "Total"]


def _tabela(html):
    i = html.index('<table class="rs-t ')
    return html[i:html.index("</table>", i)]


def _linhas(html):
    corpo = _tabela(html).split("<tbody>")[1]
    return {re.search(r'class="rs-nome"[^>]*>([^<]*)<', tr).group(1): tr for tr in corpo.split("<tr")[1:]}


def _numeros(tr):
    return {m[0]: m[1] for m in re.findall(r'data-rot="([^"]*)" data-ordem="([^"]*)"', tr)}


def test_as_areas_em_blocos_sem_icone_e_com_o_total_no_fim(manut, logado):  # noqa: F811
    t = _tabela(logado.get(URL).get_data(as_text=True))
    areas, colunas = re.findall(r"<tr class=\"rs-[gh]\".*?</tr>", t, re.S)
    assert re.findall(r'<th[^>]*scope="colgroup"[^>]*>([^<]*)</th>', areas) == AREAS and "<i " not in areas
    assert re.findall(r'<th scope="col"[^>]*>([^<]*)</th>', colunas) == [
        "Responsável", "Usinas", "Meta do mês", "Abaixo da meta", "Paradas agora", "Rondas pendentes", "PT paradas",
        "Extintores vencidos", "Tarefas atrasadas", "Pendências"]
    # o espaço entre os blocos é uma célula em toda linha: a ordenação casa a coluna pela posição
    celulas = lambda tr: len(re.findall(r"<t[hd][ >]", tr))  # noqa: E731
    corpo = t.split("<tbody>")[1].split("<tr")[1:]
    assert corpo and {celulas(tr) for tr in corpo} == {celulas(colunas)} == {15}
    assert sum(int(x or 1) for x in re.findall(r'<t[hd](?: colspan="(\d+)")?[ >]', areas)) == 15 == len(re.findall(r"<col[ >]", t))
    # o que ele achou feio saiu: a barra da triagem, a legenda das cores e o aviso do pé
    html = logado.get(URL).get_data(as_text=True)
    assert "cr-qbar" not in html and "cr-quadro-leg" not in html and 'class="cr-parada"' not in html


def test_cada_numero_e_o_da_conta_e_o_total_e_a_soma_do_que_esta_a_vista(manut, logado):  # noqa: F811
    linhas = _linhas(logado.get(URL).get_data(as_text=True))
    contas = {c["responsavel"]: c for c in R.por_responsavel(
        R.com_manutencao(R.visao_responsaveis().dados["usinas"], R.limite_do_pedido(None)))}
    assert set(linhas) == set(contas) and len(linhas) >= 2
    for nome, tr in linhas.items():
        c, v = contas[nome], _numeros(tr)
        assert v == {"Abaixo da meta": str(c["abaixo_meta"]), "Paradas agora": str(c["paradas_abertas"]),
                     "Rondas pendentes": str(c["rondas"]), "PT paradas": str(c["paradas"]),
                     "Extintores vencidos": str(c["ext_vencidos"]), "Tarefas atrasadas": str(c["atrasadas"]),
                     "Total de pendências": str(c["pendencias"])}, nome
        # quem soma de cabeça chega no mesmo número; "abaixo da meta" é resultado, não pendência
        assert sum(int(n) for r, n in v.items() if r not in ("Abaixo da meta", "Total de pendências")) == c["pendencias"]
    assert contas["Ciclano Chefe"]["pendencias"] > 0


def test_o_numero_leva_as_usinas_dele_e_a_linha_ao_painel(manut, logado):  # noqa: F811
    tr = _linhas(logado.get(URL + "?cliente=&q=").get_data(as_text=True))["Ciclano Chefe"]
    assert re.search(r'class="rs-nome" href="[^"]*responsavel=Ciclano\+Chefe"', tr)
    links = re.findall(r'class="rs-num" href="([^"]*)"', tr)
    assert links and all("modo=geral" in x and "responsavel=Ciclano+Chefe" in x for x in links)
    filtros = {re.search(r"filtro=([\w.]+)", x).group(1) for x in links}
    assert filtros <= set(R.FILTROS_GERAL) and "perf.abaixo_meta" in filtros
    # o que o número diz é o que a lista dele mostra
    geral = logado.get(URL + next(x for x in links if "perf.abaixo_meta" in x).replace("&amp;", "&")).get_data(as_text=True)
    assert "Altair" in geral


def test_da_pior_meta_para_a_melhor_e_sem_responsavel_por_ultimo():
    def u(nome, resp, prod, atr=0):
        return {"usina": nome, "responsavel": resp, "meta": {"prod_kwh": prod, "meta_kwh": 100} if prod else {},
                "pt": {"aguardando": 0, "paradas": 0, "paradas_hoje": 0}, "manutencao": {"atrasadas": atr}}
    us = [u("1", "Bom", 110), u("2", None, 10), u("3", "Sem meta", None, 9), u("4", "Ruim", 60), u("5", "Médio", 95),
          u("6", "Sem meta B", None, 1)]
    assert [c["responsavel"] for c in R.por_responsavel(us)] == [
        "Ruim", "Médio", "Bom", "Sem meta", "Sem meta B", visao.SEM_RESPONSAVEL]


def test_os_numeros_do_alto_e_as_paradas_na_janela(manut, logado):  # noqa: F811
    html = logado.get(URL).get_data(as_text=True)
    nav = html[html.index('<nav class="kb-kpis kb-kpis--5"'):]
    nav = nav[:nav.index("</nav>")]
    assert re.findall(r'<button class="kb-kpi kb-kpi--ir" type="button" data-acao="(\w+)"', nav) == [
        "paradas", "meta", "rondas", "pts", "atrasadas"]
    assert re.search(r'data-acao="meta" aria-current="page"', nav)                 # a tabela já abre pela pior meta
    assert 'kb-kpi-v--critico">1<' in nav and "a mais antiga há" in nav
    lista = html[html.index("<template data-rs-lista>"):]
    lista = lista[:lista.index("</template>")]
    assert lista.count("<li ") == 1 and "Altair" in lista and "OS 13002" in lista and 'data-r="Ciclano Chefe"' in lista


def test_o_cliente_e_a_busca_refazem_a_conta_e_o_responsavel_abre_o_painel(manut, logado):  # noqa: F811
    todos = _linhas(logado.get(URL).get_data(as_text=True))
    so = _linhas(logado.get(URL + "?q=altair").get_data(as_text=True))
    assert set(so) == {"Ciclano Chefe"} < set(todos)
    assert '<td class="us fim" data-ordem="1">1</td>' in so["Ciclano Chefe"]
    vazio = logado.get(URL + "?q=nada-disso").get_data(as_text=True)
    assert "Nenhum responsável encontrado" in vazio and '<table class="rs-t' not in vazio
    assert vazio.count("data-rs-parte") == logado.get(URL).get_data(as_text=True).count("data-rs-parte") == 2
    # a tabela de uma equipe só (o endereço guardado da Central de atenção) diz de quem é, e a busca não a perde
    eq = logado.get(URL + "?equipe=Equipe+X").get_data(as_text=True)
    assert 'class="cn-filtro-ativo"' in eq and 'name="equipe" value="Equipe X"' in eq and 'name="equipe"' not in vazio
    # os filtros são os do padrão, e escolher um responsável no filtro abre o Painel dele
    form = re.search(r'<form class="rd-filtros"[^>]*>', vazio).group(0)
    assert 'data-fo="local"' in form and 'autocomplete="off"' in form
    assert 'class="pn"' in logado.get(URL + "?responsavel=Ciclano+Chefe").get_data(as_text=True)


def test_o_estilo_cada_area_com_a_cor_dela_e_ponta_quase_reta():
    css = (RAIZ / "static" / "campo.css").read_text(encoding="utf-8")
    raiz = re.search(r"\.rs,\.cr-gr\{([^}]*)\}", css).group(1)
    cores = re.findall(r"--rs-(?:perf|acomp|manut):var\((--[\w-]+)\)", raiz)
    # três cores diferentes, e nenhuma do semáforo (a cor de situação fica só no número que pede ação)
    assert len(set(cores)) == 3 and not {"--critico", "--alerta", "--ok"} & set(cores)
    assert "--rs-ponta:var(--raio-tag)" in raiz
    assert "cr-qbar" not in css and "cr-quadro" not in css


def test_ordenar_com_dois_andares_de_cabecalho_e_a_linha_que_fica_no_fim(tmp_path):
    """A conta do _ordenar.html de verdade, no node, com a tabela no formato desta tela."""
    html = (RAIZ / "torres/campo/templates/campo/_ordenar.html").read_text(encoding="utf-8")
    script = re.search(r"<script>(.*?)</script>", html, re.S).group(1)
    prova = tmp_path / "ordem.js"
    prova.write_text("""
function El(attrs, texto) { this.a = attrs || {}; this.textContent = texto || ''; this.className = this.a.class || ''; this.cells = []; this.f = []; }
El.prototype = {hasAttribute(n) { return n in this.a; }, getAttribute(n) { return n in this.a ? this.a[n] : null; },
  setAttribute(n, v) { this.a[n] = v; }, removeAttribute(n) { delete this.a[n]; }, appendChild(x) { this.f.push(x); return x; },
  addEventListener() {}, get dataset() { return {primeiro: this.a['data-primeiro']}; }};
const areas = new El(), cols = new El({'data-colunas': ''});
areas.cells = [new El(), new El()];
cols.cells = [new El({}, 'Nome'), new El({'data-sem-ordem': ''}), new El({}, 'Pendências')];
const linha = (n, v, fim) => { const tr = new El(fim ? {'data-ordem-fim': ''} : {}); tr.nome = n;
  tr.cells = [new El({}, n), new El(), new El({'data-ordem': v}, v)]; return tr; };
const corpo = {rows: [linha('A', '5'), linha('Sem', '99', true), linha('B', '40'), linha('C', '')],
  appendChild(tr) { this.rows = this.rows.filter(x => x !== tr).concat(tr); }};
const tab = {tHead: {rows: [areas, cols], querySelector: s => s === 'tr[data-colunas]' ? cols : null}, tBodies: [corpo], dispatchEvent() {}};
global.window = global; global.CustomEvent = function () {};
global.document = {querySelectorAll: () => [tab], createElement: () => new El()};
""" + script + """
const ver = () => corpo.rows.map(t => t.nome).join('');
const th = cols.cells[2];
th._ordenar(true); const desc = ver();
th._ordenar(false); const asc = ver();
console.log(desc, asc, cols.cells[1]._ordenar === undefined, areas.cells[0]._ordenar === undefined);
""", encoding="utf-8")
    r = subprocess.run(["node", str(prova)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    assert r.stdout.split() == ["BACSem", "ABCSem", "true", "true"]
