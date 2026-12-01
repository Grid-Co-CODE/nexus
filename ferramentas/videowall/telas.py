"""A conta da parede do vídeo wall (01/12/2026): onde a janela sem borda fica, pelos monitores que o Windows enxerga.

Levi, 01/12/2026: o vídeo wall de 6 telas (3 em cima, 3 embaixo) fica num PC com 6 saídas de vídeo ("Um PC com 6
saídas"), e a pessoa só clica no ícone da bandeja para abrir. O Windows vê 6 monitores; o Edge em tela cheia cobre um
só. A janela do `bandeja.py` cobre a caixa das 6 (`parede`), e a página do Nexus (`?tv=1&telas=6`) divide essa caixa
em 3 x 2 exatos: por isso as 6 telas têm de ser iguais e estar arrumadas em 3 x 2 nas configurações de vídeo do
Windows. Arrumadas de outro jeito, a janela abre do mesmo modo e o aviso diz o que está errado.

Puro (sem Windows): o `bandeja.py` lê os monitores e passa os retângulos; o teste prova a conta."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Tela:
    """Um monitor, em pixels da área de trabalho do Windows: esquerda e topo inclusos, direita e baixo exclusos."""
    esquerda: int
    topo: int
    direita: int
    baixo: int

    @property
    def largura(self) -> int:
        return self.direita - self.esquerda

    @property
    def altura(self) -> int:
        return self.baixo - self.topo


def caixa(telas) -> Tela:
    """O retângulo que cobre todas as telas."""
    telas = list(telas)
    if not telas:
        raise ValueError("nenhuma tela")
    return Tela(min(t.esquerda for t in telas), min(t.topo for t in telas),
                max(t.direita for t in telas), max(t.baixo for t in telas))


def problema_3x2(telas) -> str:
    """"" quando as telas são 6 iguais, arrumadas em 3 colunas e 2 linhas encostadas; senão, o que está errado, nas
    palavras de quem vai mexer nas configurações de vídeo."""
    telas = list(telas)
    if len(telas) != 6:
        return (f"O Windows está vendo {len(telas)} tela{'s' if len(telas) != 1 else ''}, e o vídeo wall espera 6. "
                "Confira se as 6 estão ligadas e em \"Estender estas telas\".")
    if len({(t.largura, t.altura) for t in telas}) != 1:
        return ("As 6 telas não têm a mesma resolução. Deixe todas iguais (por exemplo, 1920 x 1080) e com a mesma "
                "escala em Configurações > Sistema > Tela.")
    lar, alt = telas[0].largura, telas[0].altura
    c = caixa(telas)
    esperadas = {(c.esquerda + i * lar, c.topo + j * alt) for i in range(3) for j in range(2)}
    if {(t.esquerda, t.topo) for t in telas} != esperadas:
        return ("As 6 telas não estão arrumadas em 3 em cima e 3 embaixo, encostadas. Arrume a posição delas em "
                "Configurações > Sistema > Tela, como estão na parede.")
    return ""


def parede(telas) -> tuple:
    """(o retângulo da janela, o aviso). A janela cobre a caixa de todas as telas mesmo quando a arrumação não é 3 x 2:
    abrir torto e dizer por quê ajuda mais do que não abrir."""
    return caixa(telas), problema_3x2(telas)


def principal(telas) -> Tela:
    """A tela principal do Windows (a que tem o canto 0,0): onde o vídeo wall de 1 tela abre."""
    telas = list(telas)
    for t in telas:
        if t.esquerda <= 0 < t.direita and t.topo <= 0 < t.baixo:
            return t
    return telas[0]
