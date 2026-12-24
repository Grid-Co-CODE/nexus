"""O padrão de toda tela nova (Levi, 23/12/2026: "eu queria muito que fosse uma regra. Se for criar qualquer coisa, a gente
tem esse padrão aqui. O padrão de KPI é o mesmo que está em chamados e garantias. O padrão de filtros é o mesmo que está
no OS Creator histórico de OS. E assim por diante"). A regra por extenso: DESIGN.md, seção 5.

As telas de antes seguem com os cartões grandes até alguém mexer nelas: as duas listas abaixo só encolhem."""
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
NEXUS = RAIZ / "nexus"

# os números grandes do alto (`cn-numeros`, `gc-numeros`), de antes de 23/12/2026
NUMEROS_ANTIGOS = {
    "sso/templates/sso/admin.html", "templates/emails_automaticos.html", "templates/inicio.html",
    "templates/pcm/fora.html", "templates/pcm/gerar.html", "templates/pcm/gestao.html", "templates/pcm/publicar.html",
    "torres/campo/templates/campo/ranking.html", "torres/campo/templates/campo/rondas_usina.html",
    "torres/comando/templates/comando/caixa.html", "torres/comando/templates/comando/contestacoes.html",
    "torres/comando/templates/comando/insights.html", "torres/comando/templates/comando/tempo_de_resposta.html",
    "torres/cos/templates/cos/acionamentos.html", "torres/cos/templates/cos/desempenho.html",
    "torres/cos/templates/cos/mesa.html", "torres/cos/templates/cos/normalizacoes.html",
    "torres/cos/templates/cos/ocorrencias.html", "torres/cos/templates/cos/os_abertas.html",
    "torres/cos/templates/cos/religamentos.html", "torres/cos/templates/cos/ronda.html",
    "torres/cos/templates/cos/turno.html", "torres/cos/templates/cos/usina.html",
    "torres/hseq/templates/hseq/colaboradores.html", "torres/hseq/templates/hseq/colaboradores_planilha.html",
    "torres/hseq/templates/hseq/epi.html", "torres/hseq/templates/hseq/extintores.html"}


def _templates():
    for p in sorted(NEXUS.rglob("*.html")):
        # o comentário do Jinja pode citar o nome antigo
        yield p.relative_to(NEXUS).as_posix(), re.sub(r"\{#.*?#\}", "", p.read_text(encoding="utf-8"), flags=re.S)


def _com(padrao):
    return {nome for nome, texto in _templates() if re.search(padrao, texto)}


def test_tela_nova_nao_usa_os_numeros_grandes():
    usam = _com(r"\b(?:cn|gc)-numeros\b")
    novas = usam - NUMEROS_ANTIGOS
    assert not novas, f"números do alto fora do padrão (use o _kpis.html; DESIGN.md, seção 5): {sorted(novas)}"
    # quem passou para o padrão sai da lista, para não voltar atrás
    assert not NUMEROS_ANTIGOS - usam, f"já no padrão, tire da lista: {sorted(NUMEROS_ANTIGOS - usam)}"


def test_a_faixa_de_numeros_mora_no_nexus_css():
    """Toda página carrega o nexus.css: a tela nova usa a faixa sem levar o CSS de outra torre."""
    css = (NEXUS / "static" / "nexus.css").read_text(encoding="utf-8")
    for regra in (".kb-kpis{", ".kb-kpi-v{", ".kb-kpi--ir[aria-current]::after", ".pl-pe{", ".pl-fora{"):
        assert regra in css, regra
    assert ".kb-kpis{" not in (NEXUS / "static" / "engenharia.css").read_text(encoding="utf-8")


def test_a_macro_dos_numeros(app):
    from flask import render_template_string
    with app.test_request_context("/"):
        h = render_template_string('''{% from "_kpis.html" import faixa, kpi %}{% call faixa("Os números", 3) %}
            {{ kpi("Feitas", 0, "24 hoje", tom="critico") }}{{ kpi("Cobertura", none, "sem dado", unidade="%") }}
            {{ kpi("Rápidas", 17, "abaixo de 10 min", href="?dur=curta", ativo=True, tom="critico") }}{% endcall %}''')
    assert '<nav class="kb-kpis kb-kpis--3" aria-label="Os números">' in h
    assert 'kb-kpi-v">0<' in h                                       # o zero não pede ação: sem a cor
    assert 'kb-kpi-v">–<' in h                                       # sem dado não se inventa número, nem a unidade
    assert '<a class="kb-kpi kb-kpi--ir" href="?dur=curta" data-troca aria-current="page">' in h
    assert 'kb-kpi-v kb-kpi-v--critico">17<' in h


def test_o_numero_que_abre_ou_ordena_e_um_botao(app):
    """Sem endereço próprio (as paradas na janela, a tabela na ordem daquele número): o botão chega pelo teclado e o leitor
    de tela o anuncia como botão. A Visão do responsável, 23/12/2026."""
    from flask import render_template_string
    with app.test_request_context("/"):
        h = render_template_string('''{% from "_kpis.html" import kpi %}{{ kpi("Paradas agora", 21, "nota", acao="paradas") }}''')
    assert '<button class="kb-kpi kb-kpi--ir" type="button" data-acao="paradas">' in h and h.rstrip().endswith("</button>")
