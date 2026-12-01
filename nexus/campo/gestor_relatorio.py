"""O relatório da Visão do gestor em PDF e Excel (Usinas 360°, 30/11/2026).

Levi, 30/11/2026: o "Gerar relatório" da Visão do gestor leva o que a tela mostra, com os filtros dela. O dado é o da
página: `gestor_tela._pagina` monta tudo uma vez (as mesmas contas, as mesmas fontes guardadas e os mesmos avisos) e
estas funções só escrevem. Nada é lido nem recalculado aqui, e nenhuma fonte nova entra (sem Fracttal, SunOp, PV
Operation ou plataforma no pedido).

- **Sem dado não se inventa:** a fonte que falhou escreve o aviso da página na seção dela e nenhum número ("—").
- **PDF:** o padrão do relatório do Painel do responsável (`painel_relatorio`: reportlab, Helvetica, a faixa navy com
  a linha verde, as tabelas com o cabeçalho cinza). Primeiro os filtros e o resumo, depois o raio-x, os chamados, as
  semanas e os contratos. Helvetica não tem "≥" nem seta: o `painel_relatorio._t` troca.
- **Excel:** duas abas, "Raio-x" e "Chamados", com as colunas da tela; número é número, vazio é vazio (nunca zero no
  lugar do que não foi lido). Os filtros ficam na descrição da pasta, para o cabeçalho continuar na linha 1.
"""
import io
import re

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.platypus import CondPageBreak, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from . import painel_relatorio as PR

ALERTAS = {"ofensor": "Ofensor não mapeado", "campo": "Campo não executando"}
# o que o Excel recusa: os caracteres de controle (menos tab, quebra de linha e retorno)
_CONTROLE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def filtros_escritos(d: dict) -> list[str]:
    """Os filtros aplicados, como a tela os mostra ("Todos" quando vazio): gestor, cliente, equipe e busca."""
    f = d["filtro"]
    return [f"Gestor de contrato: {f['gestor'] or 'Todos'}", f"Cliente: {f['cliente'] or 'Todos'}",
            f"Equipe: {f['equipe'] or 'Todas'}", f"Busca: {f['q'] or 'nenhuma'}"]


def _pr(l: dict, pct) -> str:
    if l["pr"] is None:
        return "— (sem PR)"
    if not l["pr_meta"]:
        return f"{pct(l['pr'])} (sem previsto)"
    return f"{pct(l['pr'])} de {pct(l['pr_meta'])}"


def _alertas(l: dict, d: dict) -> str:
    """Os alertas da linha, os dois quando os dois valem; sem PR/previsto (e com o PR lido), "sem dado" como a tela."""
    if l["alertas"]:
        return " + ".join(ALERTAS[a] for a in l["alertas"])
    return "sem dado" if l["sem_dado"] and not d["sem_pr"] else ""


def _dias(v) -> str:
    return "—" if v is None else f"{v} d"


def _semana(s: dict) -> str:
    return f"{s['rot']} · {s['de']} a {s['ate']}"


def gerar_pdf(d: dict, *, gerado_em: str) -> bytes:
    """O PDF de uma página montada (`gestor_tela._pagina`): filtros, resumo, raio-x, chamados, semanas e contratos."""
    e = PR._estilos()
    n, pct = d["n"], d["pct"]
    buf = io.BytesIO()
    pagina = landscape(A4)
    largura = pagina[0] - 24 * mm
    cab = d["cab"]
    doc = SimpleDocTemplate(buf, pagesize=pagina, leftMargin=12 * mm, rightMargin=12 * mm, topMargin=11 * mm,
                            bottomMargin=11 * mm, title=f"Visão do gestor · {cab['nome']}", author="Nexus · Grid Co.")
    h = []
    sub = (f"{cab['usinas']} usina{'s' if cab['usinas'] != 1 else ''} · {cab['clientes']} cliente"
           f"{'s' if cab['clientes'] != 1 else ''} · {cab['equipes']} equipe{'s' if cab['equipes'] != 1 else ''} · "
           f"gerado em {gerado_em}")
    faixa = Table([[[Paragraph("VISÃO DO GESTOR", e["eyebrow"]), Paragraph(PR._t(cab["nome"]), e["titulo"]),
                     Paragraph(PR._t(sub), e["faixa_sub"])]]], colWidths=[largura])
    faixa.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), PR.NAVY), ("LEFTPADDING", (0, 0), (-1, -1), 10),
                               ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                               ("LINEBELOW", (0, 0), (-1, -1), 2.2, PR.VERDE)]))
    h += [faixa, Spacer(1, 4), PR._p(PR._t("Filtros da tela: " + " · ".join(filtros_escritos(d))), e, "mudo")]

    def secao(titulo: str, *corpo) -> None:
        # o título nunca fica sozinho no pé da página (a regra do relatório do Painel)
        h.extend([CondPageBreak(40 * mm), PR._p(PR._t(titulo), e, "secao"), *corpo])

    def aviso(txt: str) -> Paragraph:
        return PR._p(PR._tom(PR._t(txt), "alerta", True), e)

    # 1. o resumo: os três números do alto (sem o dado, o travessão: nunca zero)
    k = d["kpis"]
    cartoes = [
        ("Ofensor não mapeado", PR._tom(PR._t(n(k["ofensor"])), "neutro" if k["ofensor"] is None else (
            "critico" if k["ofensor"] else "ok"), True), "usinas com PR baixo e sem OS que mapeie a perda"),
        ("Campo não executando", PR._tom(PR._t(n(k["campo"])), "neutro" if k["campo"] is None else (
            "alerta" if k["campo"] else "ok"), True), f"usinas com PR baixo e {d['atrasadas_campo']}+ OS atrasadas"),
        ("OS em aberto", f"<b>{PR._t(n(k['os']))} · {PR._t(n(k['atrasadas']))}</b> <font size=\"8\">atrasadas</font>",
         "as OS abertas e as atrasadas das usinas do filtro")]
    caixas = [[Paragraph(PR._t(r), e["rot"]), Paragraph(num, e["num"]), Paragraph(PR._t(t), e["mudo"])]
              for r, num, t in cartoes]
    resumo = Table([caixas], colWidths=[largura / 3] * 3)
    resumo.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 6),
                                ("BOTTOMPADDING", (0, 0), (-1, -1), 6), ("LEFTPADDING", (0, 0), (-1, -1), 7)]
                               + [x for i in range(3) for x in (("BOX", (i, 0), (i, 0), 0.5, PR.LINHA),
                                                                ("BACKGROUND", (i, 0), (i, 0), PR.FUNDO))]))
    secao("Resumo", resumo)

    # 2. o raio-x por usina
    rx = d["rx"]
    corpo = [aviso(a) for a in d["rx_avisos"]]
    if d["sem_usinas"]:
        pass            # o aviso das usinas já está em rx_avisos: nenhuma linha, nenhum "nenhuma usina"
    elif not rx["linhas"]:
        corpo.append(PR._p("Nenhuma usina com esses filtros.", e))
    else:
        L = []
        for l in rx["linhas"]:
            cor = "neutro" if l["pr"] is None or not l["pr_meta"] else ("critico" if l["pr_baixo"] else "ok")
            atras = "—" if d["sem_os"] else n(l["atrasadas"])
            L.append([l["usina"] + (f" ({l['cliente']})" if l["cliente"] else ""),
                      PR._p(PR._tom(PR._t(_pr(l, pct)), cor, True), e),
                      "—" if d["sem_os"] else n(l["os_abertas"]),
                      PR._p(PR._tom(PR._t(atras), "alerta", True) if not d["sem_os"]
                            and l["atrasadas"] >= d["atrasadas_campo"] else PR._t(atras), e),
                      "—" if l["sujidade"] is None else l["sujidade"],
                      "—" if l["vegetacao"] is None else l["vegetacao"], _alertas(l, d) or "—"])
        corpo.append(PR._tabela(e, ["Usina", "PR × previsto", "OS abertas", "Atrasadas", "Sujidade", "Vegetação",
                                    "Alertas"], L, [w * largura for w in (.25, .17, .08, .08, .08, .09, .25)]))
    secao(f"Raio-x por usina ({len(rx['linhas'])})" if rx["linhas"] else "Raio-x por usina", *corpo)

    # 3. os chamados em aberto
    ch = d["ch"]
    if d["ch_aviso"]:
        corpo = [aviso(d["ch_aviso"])]
    else:
        corpo = []
        if d["obs_aviso"]:
            corpo.append(aviso(f"Não consegui ler as observações do OS Creator agora ({d['obs_aviso']}): a coluna "
                               "Atualizado fica sem dado."))
        if d["obs_velha"]:
            corpo.append(aviso(f"Observações do OS Creator: {d['obs_velha']}."))
        if ch is None or not ch["grupos"]:
            corpo.append(PR._p("Nenhum chamado em aberto nas usinas do filtro.", e))
        else:
            L = [[g["usina"], f"OS {i['os']}", i["equipamento"], i["status"] or "Sem status", _dias(i["aberto_ha"]),
                  PR._p(PR._tom(PR._t(_dias(i["atualizado_ha"])), i["atualizado_cor"], True) if i["atualizado_cor"]
                        else PR._t(_dias(i["atualizado_ha"])), e)] for g in ch["grupos"] for i in g["itens"]]
            corpo.append(PR._tabela(e, ["Usina", "OS", "Equipamento", "Status", "Aberto há", "Atualizado"], L,
                                    [w * largura for w in (.22, .1, .26, .22, .1, .1)]))
    secao("Chamados em aberto" + (f" ({ch['n']})" if ch and not d["ch_aviso"] else ""), *corpo)

    # 4. as tarefas por semana (a Gestão PCM, a cópia da memória: nunca espera o download)
    if d["sem_estado"] == "carregando":
        corpo = [PR._p("a Gestão PCM ainda não foi lida neste servidor: sem as tarefas por semana agora.", e)]
    elif d["sem_aviso"]:
        corpo = [aviso(d["sem_aviso"])]
    elif d["sem"] and d["sem"]["semanas"]:
        L = [[_semana(s), n(s["programadas"]), n(s["criadas"]), n(s["executadas"])] for s in d["sem"]["semanas"]]
        corpo = [PR._tabela(e, ["Semana", "Programadas", "Criadas", "Executadas"], L,
                            [w * largura for w in (.4, .2, .2, .2)])]
        if d["sem"]["sem_usina"]:
            corpo.append(PR._p(PR._t(f"{n(d['sem']['sem_usina'])} tarefa(s) destas semanas não ligam a nenhuma usina do "
                                     "cadastro e ficam fora de todos os filtros."), e, "mudo"))
    else:
        corpo = [aviso("Sem dado das tarefas por semana agora.")]
    secao("OS por semana (tarefas programadas, criadas e executadas)", *corpo)

    # 5. os contratos dos clientes das usinas do filtro
    ct = d["ct"]
    if d["ct_aviso"]:
        corpo = [aviso(d["ct_aviso"])]
    elif ct is None:
        corpo = [aviso("Sem dado dos contratos agora.")]
    else:
        corpo = [aviso(f"Contratos: {d['ct_velha']}.")] if d["ct_velha"] else []
        corpo.append(PR._p(PR._t(f"{n(ct['atrasados'])} entregáveis atrasados · {n(ct['a_vencer_7'])} a vencer em 7 dias · "
                                 f"{n(ct['adicionais_sem_nf'])} adicionais sem NF · {n(ct['aniversarios_60'])} aniversários "
                                 "em 60 dias"), e))
        for c in ct["cartoes"]:
            info = [f"{c['n_usinas']} usina{'s' if c['n_usinas'] != 1 else ''}" if c["n_usinas"] is not None else "",
                    f"vigência até {c['vigencia_ate']}" if c["vigencia_ate"] else "",
                    f"aniversário em {c['aniversario_em']} dia{'s' if c['aniversario_em'] != 1 else ''}"
                    if c["aniversario_em"] is not None and 0 <= c["aniversario_em"] <= 60 else ""]
            bloco = [Spacer(1, 3), PR._p("<b>" + PR._t(c["cliente"]) + "</b>"
                                         + (" · " + PR._t(" · ".join(x for x in info if x)) if any(info) else ""), e)]
            if c["sem_contrato_lido"]:
                bloco.append(PR._p("Sem contrato lido no Comando › Contratos para este cliente.", e, "mudo"))
            elif c["itens"]:
                L = [[i["o_que"], i["quando"], PR._p(PR._tom(PR._t(i["situacao"]), i["cor"] if i["cor"] in PR.TOM
                                                           else "neutro", True), e)] for i in c["itens"]]
                bloco.append(PR._tabela(e, ["Entregável / BM", "Prazo", "Situação"], L,
                                        [w * largura for w in (.45, .3, .25)]))
            else:
                bloco.append(PR._p("Nenhum entregável nem medição do mês no Calendário.", e, "mudo"))
            # o cartão curto não parte entre duas páginas; o longo (a tabela repete o cabeçalho) corre solto
            corpo.extend(bloco if len(c["itens"]) >= 8 else [KeepTogether(bloco)])
        if not ct["cartoes"]:
            corpo.append(PR._p("Nenhum cliente nas usinas do filtro.", e))
    secao("Contratos", *corpo)
    h.append(PR._p(PR._t("Os números são os da tela, na hora em que o relatório foi gerado."), e, "mudo"))
    doc.build(h)
    return buf.getvalue()


def _limpo(v):
    """O texto sem os caracteres de controle que o Excel recusa; o que não é texto segue como está."""
    return _CONTROLE.sub("", v) if isinstance(v, str) else v


def gerar_xlsx(d: dict, *, gerado_em: str) -> bytes:
    """O Excel: "Raio-x" e "Chamados" com as colunas da tela. Número é número; o que a fonte não leu fica vazio."""
    wb = Workbook()
    rx, ch = wb.active, wb.create_sheet("Chamados")
    rx.title = "Raio-x"
    cab_fundo = PatternFill("solid", fgColor="F3F5F8")

    def folha(ws, cabecalho, linhas, larguras):
        ws.append(cabecalho)
        for c in ws[1]:
            c.font, c.fill = Font(bold=True), cab_fundo
            c.alignment = Alignment(vertical="top", wrap_text=True)
        for l in linhas:
            ws.append([_limpo(v) for v in l])
            # texto de gente (Fracttal, cadastro) NUNCA vira fórmula: "=...", "+...", "-..." e "@..." ficam como texto
            for c in ws[ws.max_row]:
                if isinstance(c.value, str):
                    c.data_type = "s"
        ws.freeze_panes = "A2"
        for i, w in enumerate(larguras, 1):
            ws.column_dimensions[get_column_letter(i)].width = w

    rx_l = []
    for l in d["rx"]["linhas"]:
        rx_l.append([l["usina"], l["cliente"], l["equipe"], l["pr"], l["pr_meta"],
                     None if d["sem_os"] else l["os_abertas"], None if d["sem_os"] else l["atrasadas"],
                     l["sujidade"], l["vegetacao"], _alertas(l, d)])
    # revisão final, 01/12/2026: a fonte que falhou (ou o livro ainda vazio) deixava a aba só com o cabeçalho e o aviso
    # escondido nas propriedades da pasta: planilha vazia parece "nada a reportar". Agora o aviso é uma linha da aba
    prefixos = ("Não consegui ler as usinas", "Não consegui ler o PR", "Não consegui ler as OS", "A meta do mês",
                "As OS do Fracttal")
    rx_fora = [a for a in d["rx_avisos"] if a.startswith(prefixos)]
    if rx_fora:
        rx_l.append([f"Sem dado: {' '.join(rx_fora)}"])
    folha(rx, ["Usina", "Cliente", "Equipe", "PR", "PR previsto", "OS abertas", "Atrasadas", "Sujidade", "Vegetação",
               "Alertas"], rx_l, (28, 22, 14, 9, 12, 11, 11, 10, 11, 44))
    ch_l = []
    c = d["ch"]
    for g in (c["grupos"] if c and not d["ch_aviso"] else []):
        for i in g["itens"]:
            os_ = i["os"]
            # só dígito ASCII de até 15 casas vira número (exato no Excel); "²", 16+ dígitos e o resto seguem texto
            os_ = int(os_) if re.fullmatch(r"[0-9]{1,15}", str(os_)) else _limpo(str(os_))
            ch_l.append([g["usina"], g["cliente"], os_, i["equipamento"], i["status"] or "Sem status", i["aberto_ha"],
                         i["atualizado_ha"]])
    if d["ch_aviso"]:
        ch_l.append([f"Sem dado: {d['ch_aviso']}"])
    elif d.get("obs_aviso") and ch_l:
        # as observações do OS Creator não vieram: a coluna Atualizado está vazia e a planilha tem de dizer por quê
        ch_l.append([f"Sem dado: a coluna Atualizado não foi lida ({d['obs_aviso']})"])
    folha(ch, ["Usina", "Cliente", "OS", "Equipamento", "Status", "Aberto há (dias)", "Atualizado há (dias)"], ch_l,
          (28, 22, 11, 28, 22, 16, 20))
    # os filtros e os avisos das fontes ficam na descrição da pasta (o cabeçalho de cada aba segue na linha 1)
    avisos = [a for a in (list(d["rx_avisos"]) + [d["ch_aviso"]]) if a]
    wb.properties.title = _limpo(f"Visão do gestor · {d['cab']['nome']}")
    wb.properties.creator = "Nexus · Grid Co."
    wb.properties.description = _limpo(" · ".join(filtros_escritos(d)) + f" · gerado em {gerado_em}"
                                       + (" · Avisos: " + " ".join(avisos) if avisos else ""))
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
