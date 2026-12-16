"""Gera as imagens do e-mail escuro do Nexus (16/12/2026): fundos lisos, os botões em pílula e os números dos passos.

Por que imagem: o modo escuro do Outlook web e do novo Outlook repinta background-color e clareia texto escuro, e o
Outlook clássico (motor do Word) não arredonda canto, então pílula e círculo viram quadrado (o 1º teste do informativo
do Pedir com IA, visto no Outlook de uma colega). Imagem nenhum dos dois toca. Os cantos levam pintado o fundo de onde
a peça senta, para não depender de transparência.

    python ferramentas/imagens_email.py nexus/static/email
"""
import sys
from PIL import Image, ImageDraw, ImageFont

SAIDA = sys.argv[1]
FUNDOS = {"fundo-pagina": "#090d18", "fundo-cartao": "#161d30", "fundo-topo": "#0f1526"}
LIMA, ESCURO = "#98c838", "#14161f"
NEGRITO = "C:/Windows/Fonts/segoeuib.ttf"
X = 2   # imagem em 2x para tela de alta densidade
S = 4   # desenha em 4x da imagem e reduz, para a borda sair lisa
K = X * S

for nome, cor in FUNDOS.items():
    Image.new("RGB", (8, 8), cor).save(f"{SAIDA}/{nome}.png", optimize=True)

# a estrela do botão de verdade (o mesmo desenho do svg do solic.html, viewBox 24)
ESTRELA = [
    [(12, 2.5), (13.8, 7.9), (19.2, 9.7), (13.8, 11.5), (12, 16.9), (10.2, 11.5), (4.8, 9.7), (10.2, 7.9)],
    [(18.5, 14.5), (19.3, 16.7), (21.5, 17.5), (19.3, 18.3), (18.5, 20.5), (17.7, 18.3), (15.5, 17.5), (17.7, 16.7)],
]


def _salvar(img, nome, larg, alt):
    img.resize((larg * X, alt * X), Image.LANCZOS).save(f"{SAIDA}/{nome}.png", optimize=True)
    print(nome, larg, "x", alt)


def pilula(nome, texto, fonte_px, alt_px, pad_esq, pad_dir, fundo, estrela_px=0, vao_px=0, contorno=False):
    """Pílula cheia (verde, texto escuro) ou em contorno (borda e texto verdes sobre o fundo)."""
    fonte = ImageFont.truetype(NEGRITO, int(fonte_px * K))
    larg_txt = fonte.getlength(texto) / K
    larg = round(pad_esq + (estrela_px + vao_px if estrela_px else 0) + larg_txt + pad_dir)
    img = Image.new("RGB", (larg * K, alt_px * K), fundo)
    d = ImageDraw.Draw(img)
    caixa = [0, 0, larg * K - 1, alt_px * K - 1]
    if contorno:
        d.rounded_rectangle(caixa, radius=alt_px * K // 2, fill=fundo, outline=LIMA, width=K)
    else:
        d.rounded_rectangle(caixa, radius=alt_px * K // 2, fill=LIMA)
    tinta = LIMA if contorno else ESCURO
    x = pad_esq * K
    if estrela_px:
        esc = estrela_px * K / 24
        topo = (alt_px * K - estrela_px * K) / 2
        for poligono in ESTRELA:
            d.polygon([(x + px * esc, topo + py * esc) for px, py in poligono], fill=tinta)
        x += (estrela_px + vao_px) * K
    d.text((x, alt_px * K / 2), texto, font=fonte, fill=tinta, anchor="lm")
    _salvar(img, nome, larg, alt_px)


def circulo(nome, texto, lado_px, fonte_px, fundo):
    """O número do passo: círculo verde cheio com o número escuro no meio."""
    fonte = ImageFont.truetype(NEGRITO, int(fonte_px * K))
    img = Image.new("RGB", (lado_px * K, lado_px * K), fundo)
    d = ImageDraw.Draw(img)
    d.ellipse([0, 0, lado_px * K - 1, lado_px * K - 1], fill=LIMA)
    d.text((lado_px * K / 2, lado_px * K / 2), texto, font=fonte, fill=ESCURO, anchor="mm")
    _salvar(img, nome, lado_px, lado_px)


# como o botão do alto da Nova solicitação: 9px 17px 9px 13px, estrela de 16, vão de 7, texto 14 em negrito
pilula("botao-pedir-com-ia", "Pedir com IA", 14, 38, 13, 17, FUNDOS["fundo-topo"], estrela_px=16, vao_px=7)
pilula("botao-experimentar-agora", "Experimentar agora", 15, 46, 30, 30, FUNDOS["fundo-cartao"])
pilula("botao-mandar-sugestao", "Mandar sugestão", 13, 34, 18, 18, FUNDOS["fundo-topo"], contorno=True)
for n in ("1", "2", "3"):
    circulo(f"passo-{n}", n, 28, 14, FUNDOS["fundo-cartao"])
