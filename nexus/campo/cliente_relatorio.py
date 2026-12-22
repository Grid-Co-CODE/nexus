"""O Excel e o PDF que o cliente baixa do Almoxarifado e dos Extintores (22/12/2026, Levi: "ao expandir a tabela quero a
opção de baixar excel ou baixar PDF, quero ambos no estilo grid. Extintores também!") e, no mesmo dia, o Excel das
Ocorrências, com os filtros da tela e a disponibilidade de cada usina por dia numa segunda aba.

Um arquivo por almoxarifado (ou por usina, nos extintores), com o que a tela mostra naquela usina: o dado é o das funções
de `versao_cliente`, já recortado, e aqui só se escreve. O que a tela não mostra ao cliente (custo, técnico, quem conferiu)
não chega até aqui.

- **Estilo Grid:** a faixa navy com o logo e a linha verde no alto, o cabeçalho cinza e a cor só na situação, no PDF (o
  padrão do `painel_relatorio`) e no Excel.
- **Excel:** número é número, data é data, vazio é vazio; texto nunca vira fórmula, porque o nome da peça e o local do
  extintor são digitados.
"""
import io
import re
import unicodedata
from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.drawing.image import Image as ImagemXl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.platypus import CondPageBreak, Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from . import painel_relatorio as PR
from .gestor_relatorio import _limpo

MIME_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
LOGO = Path(__file__).resolve().parents[1] / "static" / "grid-h-branco.png"
LOGO_PROPORCAO = 1355 / 240
NAVY, VERDE, FUNDO, LINHA, TINTA, MUDO = "090D18", "B5D334", "F3F5F8", "D8DCE4", "1B2230", "5B6475"
TOM = {"critico": "C8102E", "alerta": "B26A00", "ok": "1F7A3F"}


class Pct(float):
    """Uma fração que o Excel mostra em %."""


def _data(v):
    if isinstance(v, date) or not v:
        return v or None
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return str(v)


def _n(v) -> int:
    return len(v or [])


def _plural(n: int, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}"


# ── o que cada relatório leva: o título, a linha de baixo e as tabelas ───────────────────────────────────────────────
# coluna = (rótulo, largura no Excel em caracteres, fração da largura no PDF); valor = o dado, ou (o dado, o tom dele)
def _almoxarifado(a: dict, mes_nome: str, saldo_de: str = "") -> dict:
    tabelas = [{"aba": "Peças", "titulo": f"Peças ({_n(a['pecas'])})",
                "colunas": [("Código", 18, .15), ("Peça", 52, .43), ("Unidade", 12, .09), ("Saldo", 11, .09),
                            ("Mínimo", 11, .09), ("Situação", 22, .15)],
                "linhas": [[p["codigo"], p["nome"], p["unidade"], p["saldo"], p["minimo"] or None,
                            (p["situacao"], p["tom"])] for p in a["pecas"]]}]
    if a["saidas"]:
        tabelas.append({"aba": "Saídas", "titulo": f"Saídas em {mes_nome} ({_n(a['saidas'])})",
                        "colunas": [("Saiu em", 13, .12), ("OS", 12, .11), ("Código", 18, .17), ("Peça", 52, .47),
                                    ("Quantidade", 13, .13)],
                        "linhas": [[_data(s["dia"]), str(s["os"] or "") or None, s["codigo"], s["nome"], s["quantidade"]]
                                   for s in a["saidas"]]})
    resumo = [_plural(_n(a["pecas"]), "peça", "peças"), f"{a['abaixo']} abaixo do mínimo", f"{a['no_limite']} no limite",
              f"{_plural(_n(a['saidas']), 'saída', 'saídas')} em {mes_nome}"]
    return {"nome": "Almoxarifado", "usina": a["usina"] or a["nome"], "resumo": resumo,
            "de": f"saldo de {saldo_de}" if saldo_de else "", "tabelas": tabelas}


def _extintores(u: dict, mes_nome: str) -> dict:
    colunas = [("Extintor", 14, .09), ("Local", 34, .19), ("Classe", 12, .07), ("Peso (kg)", 11, .07),
               ("Recarga até", 14, .09), ("Hidrostático até", 16, .11), ("Última conferência", 18, .11), ("Validade", 18, .11),
               ("Resultado da conferência", 30, .16)]
    linhas = [[i["ext"], " · ".join(x for x in (i["local"], i["posicao"]) if x), i["classe"], i["peso"], i["recarga"],
               i["hidrostatico"], _data(i["conferencia"]), (i["situacao"], i["tom"]),
               (i["status"], i["status_tom"]) if i["status"] else None] for i in u["itens"]]
    resumo = [_plural(u["n"], "extintor", "extintores"), _plural(u["atrasados"], "vencido", "vencidos"),
              f"{u['perto']} perto de vencer"]
    if u["sem_validade"]:
        resumo.append(f"{u['sem_validade']} sem validade")
    return {"nome": "Extintores", "usina": u["usina"], "resumo": resumo, "de": "",
            "tabelas": [{"aba": "Extintores", "titulo": f"Extintores ({u['n']})", "colunas": colunas, "linhas": linhas}]}


def _ocorrencias(o: dict, mes_nome: str) -> dict:
    """As ocorrências que passaram nos filtros da tela e, quando a conta existe, a disponibilidade por dia das usinas do
    filtro (`disponibilidade_cliente.do_mes`)."""
    from . import disponibilidade_cliente as DC
    from .versao_cliente import resumo_das_ocorrencias

    def hora(x):
        return x.replace(tzinfo=None, second=0, microsecond=0) if x else None
    ls, d = o["linhas"], o["disp"]
    n = resumo_das_ocorrencias(ls)
    resumo = [_plural(_n(ls), "ocorrência", "ocorrências"), f"{n['andamento']} em andamento", f"{n['normalizadas']} normalizadas"]
    tabelas = [{"aba": "Ocorrências", "titulo": f"Ocorrências ({_n(ls)})", "esquerda": ("Usina",),
                "colunas": [("OS", 11, .08), ("Situação", 16, .1), ("Usina", 30, .16), ("Falha", 30, .14),
                            ("Equipamentos", 36, .14), ("Início", 18, .09), ("Normalização", 18, .09),
                            ("Indisponível (h)", 16, .07), ("Proteções", 20, .07), ("Geração parou", 15, .06)],
                "linhas": [[x["os"] or None, "Em andamento" if x["andamento"] else "Normalizada", x["usina"], x["falha"],
                            x["equip_todos"], hora(x["inicio"]), hora(x["volta"]),
                            round(x["fora"] / 60, 2) if x["hora_real"] and x["fora"] is not None else None, x["protecoes"],
                            x["geracao"] or None] for x in ls]}]
    dela = {u: v for u, v in ((d or {}).get("usinas") or {}).items() if not o["usinas"] or u in o["usinas"]}
    if dela and d["dias"]:
        def celula(v):
            return Pct(v / 100), DC.tom(v)
        dias, mes = DC.media(d, set(dela))
        linhas = [[o["nomes"].get(u) or "", celula(x["mes"]), *(celula(v) for v in x["dias"])]
                  for u, x in sorted(dela.items(), key=lambda i: o["nomes"].get(i[0]) or "")]
        if len(dela) > 1:
            linhas.insert(0, ["Todas, pela potência", celula(mes), *(celula(v) for v in dias)])
        tabelas.append({"aba": "Disponibilidade", "titulo": "Disponibilidade", "esquerda": ("Usina",), "linhas": linhas,
                        "colunas": [("Usina", 30, .2), ("Mês", 10, .06), *((f"{x[8:10]}/{x[5:7]}", 9, .02) for x in d["dias"])]})
        resumo.append(f"disponibilidade {mes:.1f}%".replace(".", ","))
    return {"nome": "Ocorrências", "usina": mes_nome[:1].upper() + mes_nome[1:], "resumo": resumo, "de": "",
            "tabelas": tabelas, "arquivo": o["cliente"]}


def _sub(d: dict, cliente: str, gerado_em: str) -> str:
    return " · ".join(x for x in (cliente, d["de"], f"gerado em {gerado_em}") if x)


# ── o Excel ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def _faixa_xl(ws, d: dict, sub: str, n_col: int) -> None:
    navy, verde = PatternFill("solid", fgColor=NAVY), Side(style="thick", color=VERDE)
    textos = ((d["nome"], Font(name="Calibri", size=10, bold=True, color=VERDE), 20),
              (d["usina"], Font(name="Calibri", size=18, bold=True, color="FFFFFF"), 28),
              (sub, Font(name="Calibri", size=10, color="C9D1E3"), 20))
    for lin, (txt, fonte, altura) in enumerate(textos, 1):
        ws.row_dimensions[lin].height = altura
        for col in range(1, n_col + 1):
            c = ws.cell(lin, col)
            c.fill = navy
            if lin == 3:
                c.border = Border(bottom=verde)
        c = ws.cell(lin, 1, _limpo(txt))
        c.data_type, c.font, c.alignment = "s", fonte, Alignment(vertical="center", indent=1)
    if LOGO.exists():
        im = ImagemXl(str(LOGO))
        im.height, im.width = 24, round(24 * LOGO_PROPORCAO)
        ws.add_image(im, f"{get_column_letter(min(max(n_col - 1, 1), 11))}2")       # a aba dos dias tem 33 colunas


def _xlsx(d: dict, cliente: str, gerado_em: str) -> bytes:
    wb = Workbook()
    wb.properties.title, wb.properties.creator = f"{d['nome']} · {_limpo(d['usina'])}", "Nexus · Grid Co."
    fina = Border(bottom=Side(style="thin", color=LINHA))
    for k, t in enumerate(d["tabelas"]):
        ws = wb.active if k == 0 else wb.create_sheet()
        ws.title = t["aba"]
        ws.sheet_view.showGridLines = False
        n_col = len(t["colunas"])
        # a tabela que diz quais colunas ficam à esquerda tem todas as outras no centro (22/12/2026, Levi: "Todas as
        # colunas centralizadas, exceto a coluna usinas das ocorrências")
        lados = ["left" if c[0] in t["esquerda"] else "center" for c in t["colunas"]] if "esquerda" in t else None
        _faixa_xl(ws, d, _sub(d, cliente, gerado_em), n_col)
        ws.row_dimensions[4].height = 24
        c = ws.cell(4, 1, " · ".join(d["resumo"]))
        c.font, c.alignment = Font(name="Calibri", size=10, color=MUDO), Alignment(vertical="center", indent=1)
        for col, (rot, larg, _f) in enumerate(t["colunas"], 1):
            c = ws.cell(5, col, rot)
            c.font, c.fill, c.border = (Font(name="Calibri", size=10, bold=True, color=MUDO), PatternFill("solid", fgColor=FUNDO),
                                        fina)
            c.alignment = (Alignment(vertical="center", wrap_text=True, horizontal=lados[col - 1], indent=lados[col - 1] == "left")
                           if lados else Alignment(vertical="center", wrap_text=True, indent=1))
            ws.column_dimensions[get_column_letter(col)].width = larg
        ws.row_dimensions[5].height = 22
        for lin, valores in enumerate(t["linhas"], 6):
            for col, v in enumerate(valores, 1):
                v, tom = v if isinstance(v, tuple) else (v, "")
                c = ws.cell(lin, col, None if v == "" else _limpo(v))
                if isinstance(v, str) and v:
                    c.data_type = "s"           # "=1+1" num nome digitado abriria como fórmula
                elif isinstance(v, Pct):
                    c.number_format = "0.0%"
                elif isinstance(v, date):
                    c.number_format = "DD/MM/YYYY HH:MM" if isinstance(v, datetime) else "DD/MM/YYYY"
                c.font = Font(name="Calibri", size=11, bold=bool(tom), color=TOM.get(tom, TINTA))
                c.border = fina
                lado = lados[col - 1] if lados else "left" if isinstance(v, (str, date)) else None
                c.alignment = Alignment(vertical="center", wrap_text=isinstance(v, str), indent=0 if lado == "center" else 1,
                                        horizontal=lado)
        ultima = 5 + len(t["linhas"])
        ws.freeze_panes = "A6"
        ws.auto_filter.ref = f"A5:{get_column_letter(n_col)}{max(ultima, 5)}"
        ws.page_setup.orientation, ws.page_setup.paperSize = "landscape", ws.PAPERSIZE_A4
        ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.print_title_rows = "5:5"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ── o PDF ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _txt(v) -> str:
    if v is None or v == "":
        return "—"
    if isinstance(v, date):
        return f"{v:%d/%m/%Y}"
    if isinstance(v, float):
        return f"{v:g}".replace(".", ",")
    # a letra do PDF só tem o cp1252: o "₂" da classe "BC CO₂" saía como um quadrado preto e vai como "2"
    return "".join(c if c.encode("cp1252", "ignore") else unicodedata.normalize("NFKC", c) for c in str(v))


def _pdf(d: dict, cliente: str, gerado_em: str) -> bytes:
    e, buf, pagina = PR._estilos(), io.BytesIO(), landscape(A4)
    largura = pagina[0] - 24 * mm
    doc = SimpleDocTemplate(buf, pagesize=pagina, leftMargin=12 * mm, rightMargin=12 * mm, topMargin=11 * mm,
                            bottomMargin=13 * mm, title=f"{d['nome']} · {d['usina']}", author="Nexus · Grid Co.")
    alt = 6 * mm
    logo = Image(str(LOGO), width=alt * LOGO_PROPORCAO, height=alt) if LOGO.exists() else ""
    faixa = Table([[[Paragraph(PR._t(d["nome"]), e["eyebrow"]), Paragraph(PR._t(d["usina"]), e["titulo"]),
                     Paragraph(PR._t(_sub(d, cliente, gerado_em)), e["faixa_sub"])], logo]],
                  colWidths=[largura - 50 * mm, 50 * mm])
    faixa.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), PR.NAVY), ("LEFTPADDING", (0, 0), (-1, -1), 10),
                               ("RIGHTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 8),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 9), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                               ("ALIGN", (1, 0), (1, 0), "RIGHT"), ("LINEBELOW", (0, 0), (-1, -1), 2.2, PR.VERDE)]))
    h = [faixa, Spacer(1, 5), PR._p(PR._t(" · ".join(d["resumo"])), e, "mudo")]
    for t in d["tabelas"]:
        linhas = []
        for valores in t["linhas"]:
            linhas.append([PR._p(PR._tom(PR._t(_txt(v[0])), v[1], True), e) if isinstance(v, tuple) else _txt(v)
                           for v in valores])
        h += [CondPageBreak(40 * mm), PR._p(PR._t(t["titulo"]), e, "secao"),
              PR._tabela(e, [c[0] for c in t["colunas"]], linhas, [c[2] * largura for c in t["colunas"]])]

    def rodape(c, dc):
        c.saveState()
        c.setFont("Helvetica", 7.4)
        c.setFillColor(PR.MUDO)
        c.drawString(12 * mm, 7 * mm, "Grid Co. · Nexus")
        c.drawRightString(pagina[0] - 12 * mm, 7 * mm, f"Página {dc.page}")
        c.restoreState()
    doc.build(h, onFirstPage=rodape, onLaterPages=rodape)
    return buf.getvalue()


# ── o que as telas chamam ────────────────────────────────────────────────────────────────────────────────────────────
def almoxarifado_xlsx(a: dict, *, cliente: str, mes_nome: str, gerado_em: str, saldo_de: str = "") -> bytes:
    return _xlsx(_almoxarifado(a, mes_nome, saldo_de), cliente, gerado_em)


def nome_do_arquivo(que: str, usina: str, dia: date, ext: str) -> str:
    s = unicodedata.normalize("NFKD", usina or "").encode("ascii", "ignore").decode().lower()
    return "-".join(x for x in (que, re.sub(r"[^a-z0-9]+", "-", s).strip("-"), f"{dia:%Y-%m-%d}") if x) + f".{ext}"


def resposta(que: str, alvo: dict | None, formato: str, *, mes_nome: str, saldo_de: str = ""):
    """O arquivo para baixar, ou 404: a usina (ou o almoxarifado) que não é do cliente e o formato que não existe."""
    from flask import Response, abort, session

    from . import visao
    if not alvo or formato not in ("xlsx", "pdf"):
        abort(404)
    agora: datetime = visao._agora()
    d = (_almoxarifado(alvo, mes_nome, saldo_de) if que == "almoxarifado" else _ocorrencias(alvo, mes_nome)
         if que == "ocorrencias" else _extintores(alvo, mes_nome))
    # o nome do cliente: o do Modo cliente ou o da conta dele
    cliente = str((session.get("modo_cliente") or session.get("usuario") or {}).get("nome") or "")
    corpo = (_xlsx if formato == "xlsx" else _pdf)(d, cliente, agora.strftime("%d/%m/%Y %H:%M"))
    nome = nome_do_arquivo(que, d.get("arquivo") or d["usina"], agora.date(), formato)
    return Response(corpo, mimetype=MIME_XLSX if formato == "xlsx" else "application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{nome}"', "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff"})
