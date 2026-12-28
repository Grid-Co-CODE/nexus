"""O relatório do DSS em PDF e em Excel (Segurança · HSEQ, 14/12/2026), no modelo dos Extintores e do EPI.

O recorte é o da tela: os filtros (região, equipe, supervisor) e o mês escolhido; a curva é a dos 12 meses que terminam
nele. As contas são as de `dss.py` (a mesma tela).
- PDF: o cabeçalho da Grid com os filtros e o mês; os números do mês e a curva de aderência com a linha da meta; Por
  equipe, com a Liderança; os temas com quem apresentou e a área; quem faltou na última semana com DSS do mês.
- Excel (sem cor nem fórmula, datas como data): "Meses" (aderência, presenças, presenças possíveis, base, DSS
  realizados), "Por equipe" (equipe × mês), "Por pessoa" (uma coluna por DSS do mês: Sim, Não ou vazio antes de a pessoa
  entrar na empresa, e a aderência) e "DSS" (dia, tema, quem apresentou, área, duração, presentes da operação).
Nada de e-mail no PDF nem no Excel: só os nomes das pessoas do cadastro.
"""
import io
from datetime import date, timedelta

from openpyxl import Workbook
from reportlab.graphics.shapes import Drawing, Line, PolyLine, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from . import dss as DSS
from . import planilha as PLA
from . import relatorio as REL

TITULO = "Relatório do DSS · Diálogo Semanal de Segurança"
CASA = {"sim": "Sim", "nao": "Não", "antes": ""}


def _pct(v) -> str:
    return "sem DSS" if v is None else f"{v}%"


def _tom_pct(v) -> str:
    if v is None:
        return "neutro"
    return "ok" if v >= DSS.META_ADERENCIA else ("alerta" if v >= DSS.META_ADERENCIA - 20 else "critico")


def _resumo(c, e):
    nums = [(_pct(c["pct"]), f"aderência ({c['presencas']} de {c['possiveis']} presenças possíveis)", _tom_pct(c["pct"])),
            (str(len(c["faltaram"])), "faltaram a todos os DSS do mês", "critico" if c["faltaram"] else "ok"),
            (str(len(c["equipes_sem_dss"])), f"equipes sem DSS (de {c['n_equipes']})",
             "critico" if c["equipes_sem_dss"] else "ok"),
            (str(len(c["dss"])), f"DSS no mês ({len(c['sessoes'])} de {c['semanas']} semanas)", "neutro"),
            (_pct(c["media6"]), "média de 6 meses", _tom_pct(c["media6"]))]
    t = Table([[[Paragraph(REL._tom(REL._t(n), cor, True), e["num"]), Paragraph(REL._t(rot), e["num_rot"])]
                for n, rot, cor in nums]], colWidths=[182 * mm / 5] * 5)
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, REL.LINHA), ("INNERGRID", (0, 0), (-1, -1), 0.4, REL.LINHA),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 5),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    return t


def _curva(pontos) -> Drawing:
    """A curva de aderência dos 12 meses, com a linha da meta tracejada; o mês sem DSS corta a linha e diz "sem DSS"."""
    larg, alt = 182 * mm, 58 * mm
    g = DSS.grafico(pontos, largura=int(larg), altura=int(alt))
    d = Drawing(larg, alt)

    def y(v):        # o SVG desce; o PDF sobe
        return alt - v
    for m in g["marcas"]:
        d.add(Line(g["esq"], y(m["y"]), g["dir"], y(m["y"]), strokeColor=REL.LINHA, strokeWidth=0.4))
        d.add(String(g["esq"] - 4, y(m["y"]) - 2.5, f"{m['v']}%", fontSize=6.5, fillColor=REL.MUDO, textAnchor="end"))
    d.add(Line(g["esq"], y(g["y_meta"]), g["dir"], y(g["y_meta"]), strokeColor=REL.TOM["ok"], strokeWidth=0.8,
               strokeDashArray=[3, 2]))
    d.add(String(g["dir"], y(g["y_meta"]) + 2, f"meta {g['meta']}%", fontSize=6.5, fillColor=REL.TOM["ok"],
                 textAnchor="end"))
    for t in g["trechos"]:
        pts = [float(v) for par in t.split() for v in par.split(",")]
        d.add(PolyLine([v if i % 2 == 0 else y(v) for i, v in enumerate(pts)], strokeColor=REL.TOM["info"],
                       strokeWidth=1.4))
    for p in g["pontos"]:
        d.add(String(p["x"], 6, p["rotulo"], fontSize=6.5, fillColor=REL.MUDO, textAnchor="middle"))
        if p["y"] is None:
            d.add(String(p["x"], y(g["base"]) + 6, "sem DSS", fontSize=5.8, fillColor=REL.MUDO, textAnchor="middle"))
        else:
            d.add(String(p["x"], y(p["y"]) + 4, f"{p['pct']}%", fontSize=6.5, fillColor=REL.TINTA,
                         textAnchor="middle"))
    return d


def _tabela(cab, larguras, linhas, e):
    t = Table([[Paragraph(c, e["cab"]) for c in cab]] + linhas, colWidths=[w * mm for w in larguras], repeatRows=1)
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, REL.LINHA), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("BACKGROUND", (0, 0), (-1, 0), REL.FUNDO), ("TOPPADDING", (0, 0), (-1, -1), 3),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    return t


def _equipe(eq, e) -> list:
    nome = f"<b>{REL._t(eq['grupo'])}</b>"
    det = " · ".join(REL._t(v) for v in (eq.get("supervisor"), eq.get("regiao")) if v)
    return [Paragraph(nome + (f"<br/>{det}" if det else ""), e["base"]),
            Paragraph(REL._tom(_pct(eq["pct"]), _tom_pct(eq["pct"]), True), e["base"]),
            Paragraph(REL._t(f"{eq['participaram']} de {eq['pessoas']}"), e["base"]),
            Paragraph(REL._tom("Equipe sem DSS", "critico", True) if eq.get("sem_dss") else "", e["base"])]


def gerar_pdf(c: dict, pontos: list, *, filtros_tela: list[str], gerado_em: str, logo: str | None = None) -> bytes:
    """O PDF do mês `c` (`dss.mes`) com a curva `pontos` (`dss.curva`)."""
    e = REL._estilos()
    buf = io.BytesIO()

    def pagina(cv, doc):
        cv.saveState()
        larg, alt = A4
        cv.setFillColor(REL.NAVY)
        cv.rect(0, alt - 16 * mm, larg, 16 * mm, stroke=0, fill=1)
        cv.setFillColor(REL.VERDE)
        cv.rect(0, alt - 16.6 * mm, larg, 0.6 * mm, stroke=0, fill=1)
        if logo:
            try:
                cv.drawImage(logo, 14 * mm, alt - 12 * mm, width=34 * mm, height=6 * mm, mask="auto",
                             preserveAspectRatio=True)
            except Exception:       # noqa: BLE001 — sem o logo, segue o texto
                pass
        cv.setFillColor(colors.white)
        cv.setFont("Helvetica-Bold", 10)
        cv.drawRightString(larg - 14 * mm, alt - 9.4 * mm, "Relatório do DSS · Segurança · HSEQ")
        cv.setFillColor(REL.MUDO)
        cv.setFont("Helvetica", 7.5)
        cv.drawString(14 * mm, 9 * mm, f"Nexus · Grid Co. · gerado em {gerado_em}")
        cv.drawRightString(larg - 14 * mm, 9 * mm, f"Página {doc.page}")
        cv.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=22 * mm,
                            bottomMargin=16 * mm, title=TITULO, author="Nexus · Grid Co.")
    story = [Paragraph(TITULO, e["titulo"]),
             Paragraph(REL._t(f"Mês: {DSS.rotulo_mes(c['mes'], longo=True)} · meta: 1 DSS por semana · base: a operação "
                              "ativa do cadastro de hoje, sem quem foi admitido depois do DSS"), e["sub"]),
             Paragraph(REL._t("Filtros: " + (", ".join(filtros_tela) if filtros_tela else "nenhum (toda a operação)")),
                       e["mudo"]),
             Spacer(1, 4 * mm), _resumo(c, e), Spacer(1, 4 * mm),
             Paragraph(REL._t(f"Aderência dos últimos {len(pontos)} meses"), e["grupo"]), _curva(pontos),
             Spacer(1, 4 * mm), Paragraph("Por equipe (a pior primeiro)", e["grupo"])]
    linhas = [_equipe(eq, e) for eq in c["equipes"]]
    if c["lideranca"]:
        linhas.append(_equipe(c["lideranca"], e))
    story.append(_tabela(("EQUIPE", "ADERÊNCIA", "PARTICIPARAM", ""), (92, 28, 30, 32), linhas, e) if linhas
                 else Paragraph("Ninguém da operação com esses filtros.", e["sub"]))
    story += [Spacer(1, 4 * mm), Paragraph("Temas e quem apresentou", e["grupo"])]
    if c["dss"]:
        story.append(_tabela(("DIA", "TEMA", "QUEM APRESENTOU", "DURAÇÃO", "DA OPERAÇÃO"), (20, 70, 52, 18, 22), [[
            Paragraph(f"{d['dia']:%d/%m/%Y}", e["base"]), Paragraph(REL._t(d["tema"] or "—"), e["base"]),
            Paragraph(REL._t(d["apresentador"] or "—") + (f" · {REL._t(d['area'])}" if d["area"] else ""), e["base"]),
            Paragraph("" if d["duracao_min"] is None else f"{round(d['duracao_min'])} min", e["base"]),
            Paragraph(str(d.get("da_operacao", 0)), e["base"])] for d in c["dss"]], e))
    else:
        story.append(Paragraph("Nenhum DSS neste mês.", e["sub"]))
    if c["sessoes"]:
        ult, i = c["sessoes"][-1], len(c["sessoes"]) - 1
        faltou = [g for g in c["pessoas"] if g["casas"] and g["casas"][i] == "nao"]
        story += [Spacer(1, 4 * mm), Paragraph(REL._t(
            f"Quem faltou na última semana com DSS (de {ult['semana']:%d/%m} a "
            f"{ult['semana'] + timedelta(days=6):%d/%m}): "
            f"{len(faltou)}"), e["grupo"])]
        if faltou:
            story.append(_tabela(("NOME", "EQUIPE", "SUPERVISOR"), (80, 55, 47), [[
                Paragraph(REL._t(g["nome"]), e["base"]), Paragraph(REL._t(g["grupo"]), e["base"]),
                Paragraph(REL._t(g["supervisor"] or "—"), e["base"])] for g in faltou], e))
    story += [Spacer(1, 5 * mm), Paragraph(REL._t(
        "Como se conta. Aderência = presenças ÷ (pessoas da base × semanas com DSS), sem as casas de quem ainda não "
        "tinha sido admitido. Dois DSS na mesma semana valem como um: a pessoa que entrou em qualquer um participou da "
        "semana. Mês sem DSS fica sem número (\"sem DSS\"), nunca 0%. A base é o cadastro de hoje: o cadastro não guarda "
        f"a data de desligamento. A meta da linha do gráfico é {DSS.META_ADERENCIA}% (a definir pela Segurança)."),
        e["mudo"])]
    doc.build(story, onFirstPage=pagina, onLaterPages=pagina)
    return buf.getvalue()


def gerar_xlsx(c: dict, pontos: list, por_equipe: dict, *, filtros_tela: list[str], gerado_em: str) -> bytes:
    """O .xlsx com as quatro abas. `por_equipe`: {equipe: [aderência de cada mês de `pontos`]}."""
    topo = [f"Gerado em {gerado_em} · mês: {DSS.rotulo_mes(c['mes'], longo=True)} · meta: 1 DSS por semana",
            "Filtros: " + (" · ".join(filtros_tela) if filtros_tela else "nenhum (toda a operação)"),
            "Base: a operação ativa do cadastro de hoje, sem quem foi admitido depois do DSS"]
    wb = Workbook()
    ws = wb.active
    ws.title = "Meses"
    PLA._aba(ws, "DSS por mês", topo, (
        ("Mês", 10, None), ("Aderência (%)", 12, None), ("Presenças", 11, None), ("Presenças possíveis", 12, None),
        ("Base (pessoas)", 11, None), ("Semanas com DSS", 11, None), ("DSS realizados", 11, None)),
        [[date(int(p["mes"][:4]), int(p["mes"][5:]), 1), p["pct"] if p["pct"] is not None else "sem DSS",
          p["presencas"], p["possiveis"], p["base"], p["sessoes"], p["dss"]] for p in pontos])
    for row in ws.iter_rows(min_row=len(topo) + 4, max_col=1):
        for cel in row:
            if isinstance(cel.value, date):
                cel.number_format = "MM/YYYY"
    ws = wb.create_sheet("Por equipe")
    PLA._aba(ws, "Aderência por equipe e mês (%)", topo,
             (("Equipe", 26, None),) + tuple((DSS.rotulo_mes(p["mes"]), 9, None) for p in pontos),
             [[g] + [("sem DSS" if v is None else v) for v in vs] for g, vs in por_equipe.items()])
    ws = wb.create_sheet("Por pessoa")
    rot = [" + ".join(f"{d:%d/%m}" for d in sorted(s["dias"])) for s in c["sessoes"]]
    PLA._aba(ws, f"Presença por pessoa · {DSS.rotulo_mes(c['mes'], longo=True)}",
             topo + ["Uma coluna por semana com DSS: Sim, Não ou vazio (ainda não tinha sido admitido)"],
             (("Nome", 30, None), ("Equipe", 22, None), ("Supervisor", 22, None)) + tuple((r, 10, None) for r in rot)
             + (("Aderência no mês (%)", 12, None), ("Aderência em 6 meses (%)", 12, None)),
             [[g["nome"], g["grupo"], g["supervisor"]] + [CASA[x] for x in g["casas"]]
              + [round(100 * g["presencas"] / g["possiveis"]) if g["possiveis"] else None, g["pct6"]]
              for g in c["pessoas"]])
    ws = wb.create_sheet("DSS")
    PLA._aba(ws, f"DSS de {DSS.rotulo_mes(c['mes'], longo=True)}", topo, (
        ("Dia", 12, None), ("Início", 8, None), ("Tema", 40, None), ("Quem apresentou", 28, None), ("Área", 10, None),
        ("Duração (min)", 10, None), ("Presentes da operação", 12, None)),
        [[d["dia"], f"{d['inicio']:%H:%M}", d["tema"], d["apresentador"], d["area"],
          None if d["duracao_min"] is None else round(d["duracao_min"]), d.get("da_operacao", 0)] for d in c["dss"]])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
