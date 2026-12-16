"""Gera as imagens do e-mail escuro do Nexus (16/12/2026): fundos lisos e os dois botões verdes com texto escuro.
O modo escuro do Outlook repinta background-color e clareia texto escuro; imagem ele não toca."""
import sys
from PIL import Image, ImageDraw, ImageFont

SAIDA = sys.argv[1]
FUNDOS = {"fundo-pagina": "#090d18", "fundo-cartao": "#161d30", "fundo-topo": "#0f1526"}
LIMA, ESCURO = "#98c838", "#14161f"
NEGRITO = "C:/Windows/Fonts/segoeuib.ttf"
X = 2   # imagem em 2x para tela de alta densidade
S = 4   # desenha em 4x da imagem e reduz, para a borda sair lisa

for nome, cor in FUNDOS.items():
    Image.new("RGB", (8, 8), cor).save(f"{SAIDA}/{nome}.png", optimize=True)

# a estrela do botão de verdade (o mesmo desenho do svg do solic.html, viewBox 24)
ESTRELA = [
    [(12, 2.5), (13.8, 7.9), (19.2, 9.7), (13.8, 11.5), (12, 16.9), (10.2, 11.5), (4.8, 9.7), (10.2, 7.9)],
    [(18.5, 14.5), (19.3, 16.7), (21.5, 17.5), (19.3, 18.3), (18.5, 20.5), (17.7, 18.3), (15.5, 17.5), (17.7, 16.7)],
]


def pilula(nome, texto, fonte_px, alt_px, pad_esq, pad_dir, fundo, estrela_px=0, vao_px=0):
    k = X * S
    fonte = ImageFont.truetype(NEGRITO, int(fonte_px * k))
    larg_txt = fonte.getlength(texto) / k
    larg = round(pad_esq + (estrela_px + vao_px if estrela_px else 0) + larg_txt + pad_dir)
    img = Image.new("RGB", (larg * k, alt_px * k), fundo)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, larg * k - 1, alt_px * k - 1], radius=alt_px * k // 2, fill=LIMA)
    x = pad_esq * k
    if estrela_px:
        esc = estrela_px * k / 24
        topo = (alt_px * k - estrela_px * k) / 2
        for poligono in ESTRELA:
            d.polygon([(x + px * esc, topo + py * esc) for px, py in poligono], fill=ESCURO)
        x += (estrela_px + vao_px) * k
    d.text((x, alt_px * k / 2), texto, font=fonte, fill=ESCURO, anchor="lm")
    img = img.resize((larg * X, alt_px * X), Image.LANCZOS)
    img.save(f"{SAIDA}/{nome}.png", optimize=True)
    print(nome, larg, "x", alt_px)


# como o botão do alto da Nova solicitação: 9px 17px 9px 13px, estrela de 16, vão de 7, texto 14 em negrito
pilula("botao-pedir-com-ia", "Pedir com IA", 14, 38, 13, 17, FUNDOS["fundo-topo"], estrela_px=16, vao_px=7)
pilula("botao-experimentar-agora", "Experimentar agora", 15, 46, 30, 30, FUNDOS["fundo-cartao"])
