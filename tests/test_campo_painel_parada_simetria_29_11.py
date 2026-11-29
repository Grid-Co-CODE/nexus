"""A faixa "Parada agora" do Painel na altura dos dois números ao lado (29/11/2026, Levi: "as paradas agora, quando são
só uma linha, não está do mesmo tamanho de OS sem verificação e PTs pendentes, tem que estar [...] A gente tem que ter
mais simetria"). Medido no navegador: os números têm 58 px (o ícone de 40, 8 + 8 de folga e a borda) e a faixa fechada
tinha 44. A altura é uma medida só (`--pn-topo-alto`), dos dois lados; aberta, a faixa cresce para baixo com a lista."""
import re
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "nexus" / "static" / "campo.css").read_text(encoding="utf-8")


def test_a_faixa_fechada_tem_a_altura_dos_numeros():
    topo = re.search(r"\.pn-topo\{([^}]*)\}", CSS).group(1)
    assert "--pn-topo-alto:58px" in topo
    assert re.search(r"\.pn-topo > \.pn-kpi\{[^}]*;height:var\(--pn-topo-alto\)", CSS)       # a mesma, cravada
    # a borda da faixa (1 px em cima e embaixo) fica fora da linha que se clica
    resumo = re.search(r"\.pn-topo > details\.cr-parada > summary\{([^}]*)\}", CSS).group(1)
    assert "min-height:calc(var(--pn-topo-alto) - 2px)" in resumo and "align-items:center" in resumo
    assert "box-sizing:border-box" in resumo
    # fechada, a faixa inteira (com a borda) tem a medida; aberta, cresce com a lista
    assert re.search(r"\.pn-topo > details\.cr-parada:not\(\[open\]\)\{box-sizing:border-box;height:var\(--pn-topo-alto\)\}", CSS)
