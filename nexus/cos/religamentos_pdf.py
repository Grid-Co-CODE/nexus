"""O relatório dos religamentos remotos que falharam ou não foram tentados, por cliente (01/12/2026, o dono: "coloca uma
opção de download desses relatorios por cliente no nexus").

Desde 13/11/2026 a abertura da ocorrência na Ronda COS registra se houve tentativa de religamento remoto, quantas, o
resultado (ou por que não houve) e até três prints da falha. O Andamento manda as que NÃO religaram — a tentativa sem
sucesso e a sem tentativa — e os prints, um a um (nexus/cos/andamento.py, `ler_religamentos_remotos` e
`ler_prints_dos_religamentos`). Aqui só se monta o PDF, no padrão dos relatórios do Nexus; nada é gravado.

Sem nome de pessoa: o Andamento não manda quem registrou nem quem anexou o print. Os rótulos (resultado, motivo, tipo de
falha, situação) vêm do Andamento, que os copia da Ronda COS: o relatório diz o que a plataforma diz."""
from __future__ import annotations

import io
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image as PILImage
from reportlab import rl_config
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (CondPageBreak, Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

from . import andamento as AND

rl_config.useA85 = 0        # binário, sem ASCII85 (o arquivo menor; ver o relatório dos extintores)

TITULO = "Religamentos remotos que falharam ou não foram tentados"
# O período do download: os últimos 30 dias por padrão; até seis meses, o mesmo teto da rota do Andamento.
DIAS_PADRAO = 30
DIAS_MAX = 186
# O campo da abertura nasceu em 13/11/2026: antes disso não há o que contar.
DESDE_O_CAMPO = date(2026, 11, 13)

NAVY, VERDE = colors.HexColor("#090d18"), colors.HexColor("#b5d334")
LINHA, FUNDO, MUDO, TINTA = (colors.HexColor("#d8dce4"), colors.HexColor("#f3f5f8"), colors.HexColor("#5b6475"),
                             colors.HexColor("#111827"))
LOGO = Path(__file__).resolve().parents[1] / "static" / "grid-h-branco.png"
LARGURA = 180 * mm

E = {
    "titulo": ParagraphStyle("titulo", fontName="Helvetica-Bold", fontSize=16, leading=20, textColor=TINTA),
    "sub": ParagraphStyle("sub", fontName="Helvetica", fontSize=9.5, leading=12.5, textColor=MUDO),
    "secao": ParagraphStyle("secao", fontName="Helvetica-Bold", fontSize=12, leading=15, textColor=colors.white),
    "grupo": ParagraphStyle("grupo", fontName="Helvetica-Bold", fontSize=10.5, leading=13, textColor=TINTA,
                            spaceBefore=6, spaceAfter=2),
    "cab": ParagraphStyle("cab", fontName="Helvetica-Bold", fontSize=9.5, leading=12, textColor=TINTA),
    "txt": ParagraphStyle("txt", fontName="Helvetica", fontSize=8.5, leading=11, textColor=TINTA),
    "cel": ParagraphStyle("cel", fontName="Helvetica", fontSize=8.5, leading=10.5, textColor=TINTA),
    "celb": ParagraphStyle("celb", fontName="Helvetica-Bold", fontSize=8.5, leading=10.5, textColor=colors.white),
    "leg": ParagraphStyle("leg", fontName="Helvetica-Oblique", fontSize=7.5, leading=9, textColor=MUDO),
    "vazio": ParagraphStyle("vazio", fontName="Helvetica", fontSize=10, leading=13, textColor=MUDO),
}


def periodo_pedido(desde: str | None, ate: str | None, hoje: date) -> tuple[date, date] | None:
    """(desde, até) do pedido, em dias de Brasília, inclusive. Sem eles, os últimos DIAS_PADRAO dias até hoje. Data
    inválida, período invertido ou mais longo que DIAS_MAX: None (a rota responde 400)."""
    try:
        b = date.fromisoformat(ate) if ate else hoje
        a = date.fromisoformat(desde) if desde else b - timedelta(days=DIAS_PADRAO - 1)
    except ValueError:
        return None
    if b < a or (b - a).days + 1 > DIAS_MAX:
        return None
    return a, b


def nome_do_arquivo(cliente: str, desde: date, ate: date) -> str:
    nome = "".join(ch if ch.isalnum() else "-" for ch in cliente).strip("-").lower() or "cliente"
    return f"religamentos-remotos-{nome}-{desde:%Y%m%d}-{ate:%Y%m%d}.pdf"


def _t(v) -> str:
    return escape(str(v or ""))


def _quando(iso: str | None, ano: bool = True) -> str:
    d = AND.instante(iso)
    return d.strftime("%d/%m/%Y %H:%M" if ano else "%d/%m %H:%M") if d else "—"


def _equipamentos(r: dict) -> str:
    eq = [e for e in (r.get("equipamentos") or []) if e]
    if not eq:
        return "Usina"
    return eq[0] if len(eq) == 1 else ", ".join(eq[:-1]) + " e " + eq[-1]


def _tentativas(n: int) -> str:
    return "4 ou mais" if n >= 4 else str(n)


def _foto(dados: bytes, larg: float, alt: float) -> Image | None:
    """O print reduzido (JPEG de no máximo 1100 px) no tamanho que cabe. Imagem que não abre: None."""
    try:
        with PILImage.open(io.BytesIO(dados)) as im:
            im = im.convert("RGB")
            im.thumbnail((1100, 1100))
            w, h = im.size
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=82)
    except Exception:       # noqa: BLE001 — o print corrompido vira a frase, não derruba o relatório
        return None
    esc = min(larg / w, alt / h)
    buf.seek(0)
    return Image(buf, width=w * esc, height=h * esc)


def _faixa(texto: str) -> Table:
    t = Table([[Paragraph(_t(texto), E["secao"])]], colWidths=[LARGURA])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), NAVY), ("LINEBEFORE", (0, 0), (0, -1), 4, VERDE),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8)]))
    return t


def _tabela(linhas: list[list], larguras: list[float]) -> Table:
    corpo = [[Paragraph(_t(c), E["celb"] if i == 0 else E["cel"]) for c in linha] for i, linha in enumerate(linhas)]
    t = Table(corpo, colWidths=larguras, repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), NAVY), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, FUNDO]),
                           ("GRID", (0, 0), (-1, -1), 0.25, LINHA), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    return t


def _legenda(p: dict) -> Paragraph:
    return Paragraph(_t(f"Print anexado em {_quando(p.get('criado_em'), ano=False)}"), E["leg"])


def _bloco(n: int, r: dict, prints: dict[str, bytes], antes: tuple = ()) -> list:
    """Uma ocorrência: o cabeçalho, o que aconteceu com o religamento, a situação e os prints. `antes` (o título do
    grupo, na primeira do grupo) vai junto, para o título não ficar sozinho no pé da página."""
    cab = f"{n}. {_quando(r.get('inicio'), ano=False)} · {r.get('usina') or r.get('usina_codigo') or '—'} — {_equipamentos(r)}"
    if r.get("os"):
        cab += f" · OS {r['os']}"
    if r.get("tentativas"):
        oque = (f"Tentativas: {_t(_tentativas(int(r['tentativas'])))} · Resultado: "
                f"<b>{_t(r.get('resultado_rotulo') or r.get('resultado') or '—')}</b>")
    else:
        oque = f"Sem tentativa · Por quê: <b>{_t(r.get('motivo_rotulo') or r.get('motivo') or '—')}</b>"
    if r.get("detalhe"):
        oque += f" — {_t(r['detalhe'])}"
    situacao = r.get("estado_rotulo") or r.get("estado") or "—"
    if r.get("fim") and r.get("estado") in ("NORMALIZADO", "ENCERRADO"):
        situacao += f" em {_quando(r['fim'], ano=False)}"
    linha2 = f"{_t(r.get('tipo_falha_rotulo') or 'Ocorrência')} · Situação: {_t(situacao)}"
    topo = [Paragraph(_t(cab), E["cab"]), Paragraph(oque, E["txt"]), Paragraph(linha2, E["txt"])]

    lista = r.get("prints") or []
    fotos = [(p, _foto(prints[p["id"]], 170 * mm if len(lista) == 1 else 86 * mm, 95 * mm if len(lista) == 1 else 62 * mm))
             if p.get("id") in prints else (p, None) for p in lista]
    faltam = sum(1 for _, f in fotos if f is None)
    fotos = [(p, f) for p, f in fotos if f is not None]
    nota = []
    if not lista:
        nota = [Paragraph("Sem print anexado.", E["leg"])]
    elif faltam:
        nota = [Paragraph(_t(f"{faltam} print{'s' if faltam > 1 else ''} não {'estão' if faltam > 1 else 'está'} "
                             "mais no servidor."), E["leg"])]
    corpo: list = []
    if len(fotos) == 1:
        p, f = fotos[0]
        corpo = [Spacer(1, 3), f, _legenda(p)]
    elif fotos:
        linhas = []
        for i in range(0, len(fotos), 2):
            par = fotos[i:i + 2]
            linhas.append([Table([[f], [_legenda(p)]], colWidths=[88 * mm]) for p, f in par] + ([""] if len(par) == 1 else []))
        t = Table(linhas, colWidths=[90 * mm, 90 * mm])
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
        corpo = [Spacer(1, 3), t]
    separador = Table([[""]], colWidths=[LARGURA], rowHeights=[0.5])
    separador.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, -1), 0.4, LINHA)]))
    return [KeepTogether(list(antes) + topo + corpo + nota), Spacer(1, 8), separador]


def montar(dados: dict, prints: dict[str, bytes], gerado_em: datetime) -> bytes:
    """O PDF do cliente: o resumo, as tentativas que não religaram (por resultado) e as ocorrências sem tentativa (por
    motivo), cada uma com os prints. Período sem nenhuma: o PDF diz isso, numa página."""
    cliente = str(dados.get("cliente") or "")
    rs = sorted(dados.get("religamentos") or [], key=lambda r: (r.get("inicio") or "", r.get("registro") or ""))
    try:
        desde, ate = date.fromisoformat(dados.get("desde")), date.fromisoformat(dados.get("ate"))
        periodo = f"{desde:%d/%m/%Y} a {ate:%d/%m/%Y}"
    except (TypeError, ValueError):
        periodo = "—"
    tentou = [r for r in rs if r.get("tentativas")]
    nao = [r for r in rs if not r.get("tentativas")]
    n_prints = sum(len(r.get("prints") or []) for r in rs)

    h: list = [
        Paragraph(_t(f"{TITULO} — {cliente}"), E["titulo"]),
        Paragraph(_t(f"Ocorrências abertas de {periodo}. A abertura da ocorrência registra o religamento remoto desde "
                     f"13/11/2026. Gerado em {gerado_em:%d/%m/%Y %H:%M}."), E["sub"]),
        Spacer(1, 8),
    ]
    if not rs:
        h.append(Paragraph("Nenhuma ocorrência no período com religamento remoto que falhou ou não foi tentado.", E["vazio"]))
    else:
        h.append(Paragraph(f"<b>{len(rs)}</b> ocorrência{'s' if len(rs) != 1 else ''}: <b>{len(tentou)}</b> com tentativa "
                           f"que não religou e <b>{len(nao)}</b> em que não houve tentativa. <b>{n_prints}</b> "
                           f"print{'s' if n_prints != 1 else ''} anexado{'s' if n_prints != 1 else ''}.", E["txt"]))
        h.append(Spacer(1, 8))
    rot_res = {r.get("resultado"): r.get("resultado_rotulo") or r.get("resultado") or "—" for r in tentou}
    rot_mot = {r.get("motivo"): r.get("motivo_rotulo") or r.get("motivo") or "—" for r in nao}
    c_res, c_mot = Counter(r.get("resultado") for r in tentou), Counter(r.get("motivo") for r in nao)
    pr_res, pr_mot = defaultdict(int), defaultdict(int)
    for r in tentou:
        pr_res[r.get("resultado")] += len(r.get("prints") or [])
    for r in nao:
        pr_mot[r.get("motivo")] += len(r.get("prints") or [])
    if tentou:
        h += [_tabela([["Tentou e não religou", "Ocorrências", "Prints"]]
                      + [[rot_res[k], v, pr_res[k]] for k, v in c_res.most_common()], [110 * mm, 35 * mm, 35 * mm]),
              Spacer(1, 8)]
    if nao:
        h += [_tabela([["Não houve tentativa — por quê", "Ocorrências", "Prints"]]
                      + [[rot_mot[k], v, pr_mot[k]] for k, v in c_mot.most_common()], [110 * mm, 35 * mm, 35 * mm]),
              Spacer(1, 8)]

    n = 0
    for numero, (titulo, grupo, chave, rotulos, contagem) in enumerate(
            [x for x in ((f"Tentativas que não religaram ({len(tentou)})", tentou, "resultado", rot_res, c_res),
                         (f"Não houve tentativa ({len(nao)})", nao, "motivo", rot_mot, c_mot)) if x[1]], start=1):
        h += [CondPageBreak(60 * mm), Spacer(1, 6), _faixa(f"{numero}. {titulo}"), Spacer(1, 4)]
        for k, _ in contagem.most_common():
            deste = [r for r in grupo if r.get(chave) == k]
            titulo_do_grupo = Paragraph(_t(f"{rotulos[k]} ({len(deste)})"), E["grupo"])
            for i, r in enumerate(deste):
                n += 1
                h += _bloco(n, r, prints, (titulo_do_grupo,) if i == 0 else ())

    buf = io.BytesIO()

    def pagina(c, doc):
        c.saveState()
        larg, alt = A4
        c.setFillColor(NAVY)
        c.rect(0, alt - 16 * mm, larg, 16 * mm, stroke=0, fill=1)
        c.setFillColor(VERDE)
        c.rect(0, alt - 16.6 * mm, larg, 0.6 * mm, stroke=0, fill=1)
        if LOGO.exists():
            try:
                c.drawImage(str(LOGO), 14 * mm, alt - 12 * mm, width=34 * mm, height=6 * mm, mask="auto",
                            preserveAspectRatio=True)
            except Exception:       # noqa: BLE001 — sem o logo, segue o texto
                pass
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 10)
        c.drawRightString(larg - 14 * mm, alt - 9.4 * mm, f"Religamentos remotos · {cliente}")
        c.setFillColor(MUDO)
        c.setFont("Helvetica", 7.5)
        c.drawString(15 * mm, 10 * mm, f"Grid Co. · {TITULO} · {periodo}")
        c.drawRightString(195 * mm, 10 * mm, f"Página {doc.page}")
        c.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=24 * mm,
                            bottomMargin=16 * mm, title=f"{TITULO} — {cliente}", author="Grid Co.")
    doc.build(h, onFirstPage=pagina, onLaterPages=pagina)
    return buf.getvalue()
