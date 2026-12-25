"""O Painel do responsável (Levi, 28/10/2026: "quero uma tela feita mesmo para o responsável que não seja um tabelão (...)
uma tela inicial claro"; e, ao ver a 1ª versão: "não podemos deixar nada de fora"): os quadros sobre o que a Visão do
responsável já calcula, completos, e a tela com o banco falso. A 2ª rodada (no mesmo dia, ao ver no ar): os chamados por
usina com o ativo sem a marca e o status do chamado, a tela do chamado por cima, o número das Rondas, o texto das PT, o
Ranking do mês e o 6º quadro, os extintores vencidos."""
import re
from datetime import date

from test_campo_responsaveis import _responsavel, banco, tela  # noqa: F401  (fixtures)

from nexus.campo import painel_responsavel as P
from nexus.campo import responsaveis as R


def _u(uid, nome, ating=None, pr=None, pr_meta=None, ronda=None, chamados=(), pts=(), equipe="SP Norte 01", ext=None):
    lista_ch = [{"os": 100 + i, "situacao": s, "dias": d, "equip": "Inversor 1 Sungrow SG125HV", "ativo": "Inversor 1",
                 "status": st, "fabricante": "Sungrow", "componente": ""}
                for i, (s, d, st) in enumerate(chamados)]
    return {"usina_id": uid, "usina": nome, "cliente": "Thopen", "equipe": equipe,
            "meta": {"atingimento": ating, "pr": pr, "pr_meta": pr_meta} if ating is not None else None,
            "disp": {"disp": 99.5}, "ronda": ronda or {},
            "chamados": {"abertos": sum(1 for s, _, _ in chamados if s == "aberto"),
                         "verificacao": sum(1 for s, _, _ in chamados if s == "verificacao"), "lista": lista_ch},
            "pt": {**R._pt_vazia(), "aguardando": len(pts), "paradas": sum(1 for x in pts if x["parada"]),
                   "lista": list(pts)}, "perf": {"nivel": "ok"}, "acomp": {"nivel": "ok"},
            "extintores": ext or {}, "nivel": "ok"}


USINAS = [
    _u(1, "Altair", 85.0, ronda={"tipo": "sem_ronda", "dias": 9, "ultima": "2026-10-19", "os": "500"},
       chamados=[("aberto", 26, "Testes em campo"), ("verificacao", 3, ""), ("aberto", 40, "")],
       pts=[{"numero": "PT-1", "codigo": "A", "idade_min": 30, "parada": False, "hoje": True}],
       ext={"total": 4, "vencidos": 1, "a_vencer": 2, "lista": [{"ext": "EXT-02", "onde": "Cabine", "txt":
            "recarga venceu em 12/10", "ordem": 0}, {"ext": "EXT-03", "onde": "", "txt": "recarga vence em 9 dias",
                                                     "ordem": 1}]}),
    _u(2, "Brodowski 1", 95.0, pr=70.0, pr_meta=80.0, ronda={"dias": 2, "ultima": "2026-10-26", "os": "501"},
       chamados=[("aberto", 300, "Aguardando retorno do Fabricante")],
       pts=[{"numero": "PT-2", "codigo": "B", "idade_min": 400, "parada": True, "hoje": True},
            {"numero": "PT-3", "codigo": "C", "idade_min": 3000, "parada": True, "hoje": False}],
       ext={"total": 6, "vencidos": 3, "a_vencer": 0, "lista": [{"ext": "EXT-01", "onde": "", "txt":
            "teste hidrostático venceu em 01/10", "ordem": 0}]}),
    _u(3, "Coração 1", 101.0, ronda={"tipo": "nunca", "dias": 999}, ext={"total": 2, "vencidos": 0, "a_vencer": 1}),
    _u(4, "Sem Meta", None, ronda={"tipo": "longa_pendente", "dias": 1, "ultima": "2026-10-27"}),
    _u(5, "Dourados", 70.0, ronda={"dias": 5, "ultima": "2026-10-23"}),
]


def test_performance_traz_todas_as_usinas_da_pior_para_a_melhor():
    p = P.performance(USINAS)
    assert [x["usina"] for x in p["linhas"]] == ["Dourados", "Altair", "Brodowski 1", "Coração 1", "Sem Meta"]
    assert [x["situacao"] for x in p["linhas"]] == ["critico", "critico", "alerta", "ok", "sem_meta"]
    assert (p["usinas"], p["com_meta"], p["abaixo"], p["criticas"], p["na_meta"], p["sem_meta"]) == (5, 4, 3, 2, 1, 1)
    assert p["linhas"][2]["pr_abaixo"] and not p["linhas"][0]["pr_abaixo"]
    # o PR e a disponibilidade com a cor que a Visão já dá na linha (`linha_performance`); sem ela, neutro
    assert (p["linhas"][0]["pr_cls"], p["linhas"][0]["disp_cls"]) == ("neutro", "neutro")
    com_valores = dict(USINAS[1], perf={"nivel": "ok", "valores": {"pr": {"cls": "alerta"}, "disp": {"cls": "ok"}}})
    linha = P.performance([com_valores])["linhas"][0]
    assert (linha["pr_cls"], linha["disp_cls"]) == ("alerta", "ok")
    # a última sujidade e vegetação (29/10/2026: "em performance mostre última sujidade e vegetação de todas as
    # usinas"), na régua das Rondas: o 5 crítico, o 4 atenção, abaixo sem alerta; sem leitura, neutro
    com_limpeza = dict(USINAS[1], limpeza={"sujidade": 5, "vegetacao": 2, "data": "2026-10-15"})
    linha = P.performance([com_limpeza])["linhas"][0]
    assert (linha["sujidade"], linha["sujidade_cls"], linha["vegetacao"], linha["vegetacao_cls"]) == (5, "critico", 2, "ok")
    assert linha["limpeza_data"] == "2026-10-15" and P._cls_nivel("vegetacao", 4) == "alerta"
    assert (p["linhas"][0]["sujidade"], p["linhas"][0]["sujidade_cls"]) == (None, "neutro")


def test_chamados_por_usina_o_mais_antigo_primeiro_com_o_ativo_e_o_status():
    """Levi, 28/10/2026: "pode só botar o nome da UFV uma vez e dizer qual os ativos daquela UFV"; sem a marca; com o
    status do chamado; os concluídos e os em verificação fora da lista."""
    c = P.chamados(USINAS)
    assert (c["abertos"], c["verificacao"], c["usinas"], c["mais_antigo"]) == (3, 1, 2, 300)
    assert [g["usina"] for g in c["grupos"]] == ["Brodowski 1", "Altair"]           # a do chamado mais antigo primeiro
    altair = c["grupos"][1]
    assert [x["dias"] for x in altair["itens"]] == [40, 26] and altair["mais_antigo"] == 40
    assert altair["itens"][1] == {"os": 100, "ativo": "Inversor 1", "status": "Testes em campo", "dias": 26}
    assert altair["itens"][0]["status"] == ""                                         # sem status: a tela diz
    assert all(x["dias"] != 3 for g in c["grupos"] for x in g["itens"])               # o em verificação não entra


def test_pts_completas_na_ordem_de_quem_cobra():
    p = P.pts(USINAS)
    # a parada de hoje (técnico parado agora), depois a parada de outro dia, depois a que espera há menos de 2 h
    assert [x["numero"] for x in p["linhas"]] == ["PT-2", "PT-3", "PT-1"]
    assert (p["aguardando"], p["paradas"], p["agora"]) == (3, 2, 1)


def test_rondas_traz_todas_as_usinas_e_o_numero_soma_as_que_nunca_tiveram():
    r = P.rondas(USINAS)
    assert [x["usina"] for x in r["linhas"]] == ["Coração 1", "Altair", "Sem Meta", "Dourados", "Brodowski 1"]
    assert [x["situacao"] for x in r["linhas"]] == ["nunca", "sem_ronda", "longa_pendente", "em_dia", "em_dia"]
    assert (r["usinas"], r["em_dia"], r["sem_ronda"], r["nunca"], r["longa"], r["em_dia_pct"]) == (5, 2, 1, 1, 1, 40)
    # Levi, 28/10/2026: "o número do KPI deve falar quantas usinas estão sem ronda a 7 dias ou mais"; "Somar as que
    # nunca tiveram"
    assert r["sem_7"] == 2
    assert r["linhas"][0]["dias"] is None and r["linhas"][1]["os"] == "500"


def test_extintores_so_as_usinas_com_vencido_a_com_mais_primeiro():
    e = P.extintores(USINAS)
    assert [x["usina"] for x in e["linhas"]] == ["Brodowski 1", "Altair"]            # Coração 1 só tem a vencer
    assert (e["usinas"], e["vencidos"], e["com_extintor"], e["a_vencer"]) == (2, 4, 3, 3)
    assert e["linhas"][1]["pior"] == "recarga venceu em 12/10" and e["linhas"][1]["pior_ext"] == "EXT-02"


def test_pendencias_de_os_com_a_os_e_o_motivo_todas_e_a_mais_antiga_primeiro():
    """Levi, 09/11/2026 (pelo Scrum master): "Em Visão do responsável > Painel deve ter um acompanhamento de pendências de
    OSs com OSs e motivos!". As listas INTEIRAS do bloco Manutenção (`todas_atrasadas`, `todas_paradas`; a linha da Visão
    geral corta em 5): a atrasada com os dias e o tipo, a pausada com o motivo do PCM, desde quando e quem."""
    def _m(atr=(), par=()):
        return {"todas_atrasadas": [{"os": o, "wid": 9000 + o, "dias": d, "tipo": t} for o, d, t in atr],
                "lista_atrasadas": [], "todas_paradas": [{"os": o, "wid": None, "motivo": mo, "desde": de, "quem": q}
                                                         for o, mo, de, q in par], "lista_paradas": []}
    us = [dict(USINAS[0], manutencao=_m(atr=[(701, 14, "preventiva"), (702, 40, None)],
                                        par=[(701, "Aguardando cliente", date(2026, 11, 1), "")])),
          dict(USINAS[1], manutencao=_m(par=[(703, "Aguardando peça", date(2026, 10, 1), "PCM"),
                                             (703, "Aguardando clima", date(2026, 10, 20), "PCM"),
                                             (704, "", None, "")])),
          dict(USINAS[2], manutencao=_m(atr=[(705 + i, 11, "corretiva") for i in range(7)])),
          dict(USINAS[3], manutencao={})]
    p = P.pendencias_os(us, date(2026, 11, 9))
    # as contas são de OS: a 701 da Altair, atrasada numa tarefa e pausada noutra, conta uma vez no total e uma em cada
    # lado (na bancada de 09/11/2026 os lados contavam tarefas e somavam mais que o total)
    assert (p["os"], p["atrasadas"], p["pausadas"]) == (11, 9, 3)
    # a usina da pendência mais antiga primeiro: a pausada desde 01/10 (39 d) vem antes da atrasada de 40 d? não: 40 > 39
    assert [g["usina"] for g in p["grupos"]] == ["Altair", "Brodowski 1", USINAS[2]["usina"]]
    alt = p["grupos"][0]["itens"]
    assert [(x["os"], x["situacao"], x["dias"]) for x in alt] == [(702, "Atrasada", 40), (701, "Atrasada", 14),
                                                                  (701, "Pausada", 8)]
    assert alt[1]["motivo"] == "programada há 14 dias e não feita · preventiva" and alt[1]["wid"] == 9701
    bro = p["grupos"][1]["itens"]
    assert bro[0]["motivo"] == "Aguardando peça · por PCM" and bro[0]["dias"] == 39 and bro[0]["situacao"] == "Pausada"
    assert (bro[1]["os"], bro[1]["motivo"], bro[1]["dias"]) == (703, "Aguardando clima · por PCM", 20)
    assert bro[2]["motivo"] == "pausada sem motivo escrito" and bro[2]["dias"] is None
    assert len(p["grupos"][2]["itens"]) == 7                                       # nada fica de fora (a linha corta em 5)
    assert P.pendencias_os([], date(2026, 11, 9)) == {"os": 0, "atrasadas": 0, "pausadas": 0, "grupos": []}


def test_montar_e_o_cabecalho():
    p = P.montar("Ciclano Chefe", USINAS, date(2026, 10, 28))
    assert (p["nome"], p["usinas"], p["clientes"], p["equipes"]) == ("Ciclano Chefe", 5, ["Thopen"], ["SP Norte 01"])
    # o Ranking das equipes saiu do Painel em 09/11/2026 ("Pode remover o ranking das equipes de 'Visão do Responsável'");
    # as Pendências de OS entraram no lugar dele
    assert all(k in p for k in ("perf", "chamados", "pts", "pendencias", "rondas", "extintores")) and "ranking" not in p


def test_o_nome_do_ativo_sem_a_marca():
    """Levi, 28/10/2026: "Não precisa mostrar a marca do ativo"."""
    assert R.nome_do_ativo("Inversor 1.7 Sungrow SG125HV") == "Inversor 1.7"
    assert R.nome_do_ativo("Tracker 5.100 STI STI-H250 Bi-linha") == "Tracker 5.100"
    assert R.nome_do_ativo("Tracker 24.300 Trina Solar Vanguard 1P") == "Tracker 24.300"
    assert R.nome_do_ativo("RSU 1") == "RSU 1"
    assert R.nome_do_ativo("Disjuntor do Inversor 1") == "Disjuntor do Inversor 1"
    assert R.nome_do_ativo("SKID 1 Sítio Serrote s/n - Setor C Zona Rural") == "SKID 1"
    # a estrutura inteira de trackers vem com o endereço da usina depois (com e sem número de rodovia)
    assert R.nome_do_ativo("Estrutura Trackers  Aparecida do Taboado  Mato Grosso do Sul Brasil") == "Estrutura de Trackers"
    assert R.nome_do_ativo("Estrutura Trackers BR 226 S/N Zona Rural") == "Estrutura de Trackers"
    assert R.nome_do_ativo("Estrutura de Trackers") == "Estrutura de Trackers"
    # o ativo que é a própria usina; o tipo sem número, com o endereço depois
    assert R.nome_do_ativo("Thopen - Usina Teste 1 - DF BR 070 km 5") == "Usina inteira"
    assert R.nome_do_ativo("Estação Meteorológica Rodovia BR 365 KM 2") == "Estação Meteorológica"
    assert R.nome_do_ativo("Preventiva Grupo de Inversores") == "Preventiva Grupo de Inversores"
    assert R.nome_do_ativo("", "THPN-FZL100-ETKR14.101") == "THPN-FZL100-ETKR14.101"
    assert R.nome_do_ativo(None, None) == "equipamento"


# ── a tela, com o banco falso ───────────────────────────────────────────────────────────────────────────────────────
def test_a_tela_do_painel_do_responsavel(tela, logado):
    html = logado.get("/t/campo/responsaveis?responsavel=Ciclano+Chefe").get_data(as_text=True)
    assert 'class="pn"' in html and "Visão em tabela</a>" in html and '<h1 class="cn-titulo">Ciclano Chefe</h1>' in html
    assert '<div class="campo-nativa pn-pagina">' in html                     # a página 20% menor (29/10/2026)
    for t in ("Usinas ordenadas pela performance", "Chamados abertos", "PTs pendentes", "Pendências de OS",
              "Acompanhamento de rondas", "Extintores vencidos"):
        assert t in html
    # todas as usinas do responsável na Performance e nas Rondas (Altair e Brodowski 1), nunca a do outro
    for qual in ("pn-perf-t", "pn-rd-t"):
        i = html.index(f'id="{qual}"')
        sec = html[i:html.index("</section>", i)]
        assert "Altair" in sec and "Brodowski 1" in sec and "Coração 1" not in sec
    secoes = re.findall(r'<section class="pn-q.*?</section>', html, re.S)
    assert len(secoes) == 5 and not any(">e mais " in x for x in secoes)         # nada fica de fora
    # 29/10/2026: as PT no número do cabeçalho, que abre a lista na janela ("um KPI que quando o supervisor clicasse
    # ele veria quais são as PTs"); a Performance com duas colunas de largura
    assert 'data-pn-pts' in html and 'id="pn-pts-lista"' in html and 'id="pn-pt-t"' not in html
    # o botão com o ícone, o rótulo, o número e a seta (29/10/2026: "que botão escroto é esse? melhore o design")
    assert re.search(r'data-pn-pts.*?class="pn-kpi-ico".*?PTs pendentes</small><span><b>\d+</b> esperando o De acordo'
                     r'.*?pn-kpi-seta', html, re.S)
    # à esquerda da faixa "Parada agora", na mesma linha ("faça caber ao lado esquerdo de parado agora")
    topo = html[html.index('<div class="pn-topo">'):html.index('<div class="pn">')]
    assert "data-pn-pts" in topo and html.index("data-pn-pts") < html.index('<div class="pn">')
    assert 'class="pn-q pn-q--largo" aria-labelledby="pn-perf-t"' in html and "PR × previsto" in html
    # os números da Performance numa linha só, no card largo ("dá para fazer o texto caber melhor")
    i = html.index('id="pn-perf-t"')
    perf = html[i:html.index("</section>", i)]
    assert 'class="pn-num pn-num--linha"' in perf and "meta do grupo no mês</span>" in perf and "na meta</span>" in perf
    assert "<span>Disponibilidade</span><span>Sujidade</span><span>Vegetação</span>" in perf     # depois da disp.
    # as Rondas no mesmo formato ("faça algo parecido com a parte de rondas"), os números na linha de baixo
    i = html.index('id="pn-rd-t"')
    rondas = html[i:html.index("</section>", i)]
    assert 'class="pn-num pn-num--linha"' in rondas and 'class="pn-quebra"' in rondas and " em dia</span>" in rondas
    # sem a barra das rondas e sem o aviso do ranking; os números diretos ("só a quantidade de chamados em aberto",
    # "a quantidade de equipes", "6 extintores vencidos e 2 a vencer")
    assert 'class="pn-seg"' not in html and 'class="pn-nota"' not in html
    i = html.index('id="pn-ch-t"')
    assert re.search(r'</b>\s*<span>chamados? em aberto</span>', html[i:html.index("</section>", i)])
    # as Pendências de OS no lugar do Ranking das equipes (09/11/2026): o número das OS e as atrasadas e pausadas
    i = html.index('id="pn-os-t"')
    assert re.search(r'<b class="cn-t-\w+">\d+</b>\s*<span>OS pendentes? · \d+ com atraso e \d+ com pausa</span>',
                     html[i:html.index("</section>", i)])
    assert "Ranking das" not in html and 'id="pn-rk-t"' not in html
    i = html.index('id="pn-ex-t"')
    assert re.search(r'</b>\s*<span>extintor(es)? vencidos?( e \d+ a vencer)?</span>', html[i:html.index("</section>", i)])
    # o outro nível: o dia a dia da meta (no Insights da usina clicada desde 29/11/2026), a PT por cima, a equipe e a
    # Visão geral com o filtro do quadro
    assert "'/t/campo/responsaveis/usina/' + id + '/meta'" in html and "/t/campo/responsaveis/pt/PT-1" in html
    assert "/t/campo/responsaveis/equipe/" not in html and "filtro=perf.abaixo_meta" in html
    assert "filtro=acomp.chamados" in html and "filtro=acomp.rondas" in html and "modo=ranking" not in html
    assert "filtro=manut.atrasadas" in html
    assert "filtro=acomp.ext" in html
    # o chamado abre a tela dele de Garantias por cima (a moldura da ponte), sem sair do Painel
    assert 'id="cr-chamado"' in html and "nexusRota('/os/_nexus/chamado/')" in html
    # o "← Acompanhamento" da tela do chamado abre o quadro no supervisor do Painel (28/10/2026): o filtro guardado
    # na aba, que o quadro do OS Creator relê
    assert 'data-ufv="Ciclano Chefe"' in html and "sessionStorage.setItem('acomp.filtros'" in html
    i = html.index('id="pn-ch-t"')
    ch = html[i:html.index("</section>", i)]
    assert 'data-cr-chamado="' in ch and 'class="pn-grupo"' in ch
    # as listas rolam por dentro do quadro (a barra de rolagem do Nexus); a das PT, na janela, vai inteira
    assert html.count('class="pn-lista') == 6 and 'class="pn-lista pn-lista--jan"' in html


def test_o_link_do_email_da_seguranca_abre_o_painel_pelo_numero_da_pessoa(tela, logado):
    """O e-mail semanal da Segurança leva o número da pessoa (`r`), nunca o nome (03/11/2026, Levi: "O link do Nexus que
    vai para o e-mail tem que ser o nexus > campo app > painel (filtrado no responsável)")."""
    html = logado.get("/t/campo/responsaveis?r=91&modo=painel").get_data(as_text=True)
    assert 'class="pn"' in html and '<h1 class="cn-titulo">Ciclano Chefe</h1>' in html
    # o número de quem não é responsável não filtra nada: os cartões de todos
    assert 'class="rs-t cn-ordenavel"' in logado.get("/t/campo/responsaveis?r=999").get_data(as_text=True)


def test_todos_sem_responsavel_segue_nos_cartoes_e_o_painel_de_todos_abre(tela, logado):
    html = logado.get("/t/campo/responsaveis").get_data(as_text=True)
    assert 'class="rs-t cn-ordenavel"' in html and 'class="pn"' not in html              # quem não é responsável: a tabela
    html = logado.get("/t/campo/responsaveis?modo=painel&responsavel=*").get_data(as_text=True)
    assert 'class="pn"' in html and "Todos os responsáveis</h1>" in html


def test_o_responsavel_logado_entra_no_painel_dele(tela, cliente):
    html = _responsavel(cliente).get("/t/campo/responsaveis").get_data(as_text=True)
    assert '<h1 class="cn-titulo">Beltrano Supervisor</h1>' in html and 'class="pn"' in html
    assert ">Por responsável</a>" not in html and 'class="rs-t cn-ordenavel"' not in html
    # com "Todos" ele fica na Visão geral de todas, como antes
    html = cliente.get("/t/campo/responsaveis?responsavel=*").get_data(as_text=True)
    assert 'class="cr-gr"' in html and 'class="pn"' not in html


def test_a_janela_dos_extintores_da_usina(tela, logado):
    h = logado.get("/t/campo/responsaveis/usina/1/extintores").get_data(as_text=True)
    assert "Extintores vencidos" in h and ("<th>Extintor</th>" in h or "Nenhum extintor desta usina" in h)
    assert logado.get("/t/campo/responsaveis/usina/1/qualquer").status_code == 404
    # 28/10/2026: a última ronda de extintores ao lado do nome e o relatório da Segurança (PDF e Excel) da usina
    assert 'class="cr-jan-ronda"' in h and ("última ronda de extintores em" in h
                                             or "nenhuma ronda de extintores registrada" in h)
    if 'class="cr-jan-acoes"' in h:
        assert "/t/hseq/extintores/relatorio.pdf?usina=" in h and "/t/hseq/extintores/relatorio.xlsx?usina=" in h


def test_o_relatorio_dos_extintores_da_janela_e_o_da_seguranca(tela, logado):
    """O link da janela leva o PDF e o Excel da usina, os mesmos do Segurança · HSEQ (Levi, 28/10/2026: "que nem
    acontece na parte de segurança")."""
    h = logado.get("/t/campo/responsaveis/usina/1/extintores").get_data(as_text=True)
    for href in re.findall(r'href="(/t/hseq/extintores/relatorio\.(?:pdf|xlsx)\?[^"]+)"', h):
        r = logado.get(href.replace("&amp;", "&"))
        assert r.status_code in (200, 302), href


def test_o_css_da_rolagem_e_da_altura_do_quadro():
    from pathlib import Path
    css = (Path(__file__).resolve().parent.parent / "nexus" / "static" / "campo.css").read_text(encoding="utf-8")
    lista = re.search(r"\.pn-lista\{([^}]*)\}", css).group(1)
    assert "overflow-y:auto" in lista and "scrollbar-color:var(--rolagem)" in lista
    # 6 linhas por vez (Levi, 28/10/2026: "Limite de 6 em 6 com um scroll"), cada uma com a altura fixa
    # a linha do ranking (`.pn-rk-it`) saiu com o quadro dele em 09/11/2026: a altura fica só na `.pn-it`
    assert "max-height:calc(6 * var(--pn-linha)" in lista and re.search(r"\.pn-it\{[^}]*height:var\(--pn-linha\)", css)
    assert ".pn-lista::-webkit-scrollbar-thumb{background:var(--rolagem)" in css
    # o nome da usina preso no alto dos chamados; a janela do chamado só com display quando aberta
    assert re.search(r"\.pn-grupo-cab\{[^}]*position:sticky", css)
    assert ".cr-modal--chamado[open]{display:flex" in css and not re.search(r"\.cr-modal--chamado\{[^}]*display:", css)
    # 29/10/2026: "Padronize o tamanho do card para todas as modalidades": a mesma altura em todos os quadros, a lista
    # que encolhe e rola, e a Performance com duas colunas de largura
    assert re.search(r"\.pn-q\{[^}]*height:var\(--pn-card\)", css) and re.search(r"\.pn\{[^}]*--pn-card:\d+px", css)
    assert ".pn-q--largo{grid-column:span 2}" in css and "min-height:0" in lista
    # a página do Painel 20% menor ("reduza a fonte de toda a página em 20%"), sem mexer nas janelas por cima
    assert ".pn-pagina > :not(dialog):not(template){zoom:.8}" in css


def test_nenhuma_regua_nova():
    """Cada quadro usa a régua da tela dona: a meta é a da Visão gerencial (97/90), a ronda a da Central."""
    assert P.R is R and R.META_NA_META == 97 and R.META_ATENCAO == 90


def test_o_nexus_ia_insights_de_cada_usina_no_painel(tela, logado):
    """29/11/2026, Levi: "Quero trazer esse Nexus IA Insights de Usinas > Prontuário usinas para Usinas 360° · Visão do
    responsável [...] vai aparecer entre a linha dos filtros e a linha dos KPIS de PTs pendentes". Na 1ª versão (um
    bloco por usina): "ficou muita poluição [...] Deixa uma linha assim, escrita Nexus IA Insights. Clique na usina [...]
    E aí o cara vai lá, clica e carrega o insight"; na 2ª (o campo para digitar a usina): "eu não quero essa barra de
    pesquisar [...] ele vai clicar na usina e usinas abaixo da performance, que não é usinas abaixo da performance, né?
    É todas as usinas [...] renomear [...] para usinas ordenadas pela performance". Uma linha, sem campo: o clique na
    usina do quadro da Performance carrega o Insights dela embaixo da linha (o mesmo pedaço do prontuário, vazio até lá:
    25/12/2026, "tem que aparecer no mesmo estilo também"); o dia a dia da meta,
    que era o clique da linha, vira um botão ao lado do Ver prontuário. O Painel de todos não traz a linha."""
    html = logado.get("/t/campo/responsaveis?responsavel=Ciclano+Chefe").get_data(as_text=True)
    i, f = html.index('<section class="pn-ia"'), html.index('<div class="pn-topo">')
    assert html.index("campo-filtros.js") < i < f                       # entre os filtros e os KPIs
    sec = html[i:f]
    assert "Nexus IA Insights" in sec and "Clique na usina em Usinas ordenadas pela performance" in sec
    assert "<input" not in sec and "datalist" not in sec and "data-pu-diag=\"" not in sec
    perf = html[html.index('id="pn-perf-t"'):]
    perf = perf[:perf.index("</section>")]
    assert ">Usinas ordenadas pela performance</h2>" in perf
    assert re.findall(r'data-pn-ia-usina="(\d+)"', perf) == ["1", "2"]     # Altair (85%) antes de Brodowski 1 (95%)
    # o dia a dia da meta saiu das linhas (29/11/2026, Levi: "A parte do dia a dia não deve ficar aparecendo nas usinas
    # ordenadas pela performance"): fica no Insights da usina clicada
    assert "Dia a dia da meta" not in perf and "/meta\"" not in perf
    assert 'data-pn-ia-meta' in sec and "'/t/campo/responsaveis/usina/' + id + '/meta'" in html
    assert '<template id="pn-ia-modelo">' in sec and "comando/diag-ia.js" in html and "comando.css" in html
    assert 'class="pt-ia"' in sec and "data-pu-diag-corpo" in sec and "data-pu-diag-calc" not in sec and "pt-of" not in sec
    # o molde é o alto do prontuário (comando/_topo.html), sem a usina: a coluna dela só tem o nome, que o clique põe
    assert 'class="pt-topo"' in sec and "pt-gente" not in sec and "pt-criar" not in sec
    todos = logado.get("/t/campo/responsaveis?modo=painel&responsavel=*").get_data(as_text=True)
    assert 'class="pn-ia"' not in todos and "data-pn-ia-usina" not in todos


def test_o_insights_e_um_codigo_so_no_prontuario_e_no_painel():
    """O desenho do diagnóstico mora num arquivo só (`static/comando/diag-ia.js`), que o prontuário e o Painel usam: o
    mesmo resultado nas duas telas. No Painel, o que se faz abre o prontuário da usina noutra aba, já no lugar: o cartão
    (#pu-<cartão>), o card da OS (?os=) e a janela do Fazer/Solicitar e dos extintores (?jan=)."""
    from pathlib import Path
    st = Path(__file__).resolve().parents[1] / "nexus" / "static" / "comando"
    diag = (st / "diag-ia.js").read_text(encoding="utf-8")
    pront = (st / "prontuario.js").read_text(encoding="utf-8")
    assert "window.NexusDiag" in diag and "function desenharDiag(" in diag and "function desenharDiag(" not in pront
    assert "NexusDiag.ligar(" in pront
    for trecho in ("'?os=' + encodeURIComponent(", "'?jan=' + encodeURIComponent(", "target=\"_blank\""):
        assert trecho in diag, trecho
    # o prontuário abre o que o Painel pediu: o card da OS e a janela, só da própria usina
    assert "p.get('os')" in pront and "p.get('jan')" in pront and "/t/comando/conversa/usina/' + uid + '/janela" in pront


def test_a_usina_escolhida_carrega_o_insights_de_hoje():
    """A usina escolhida no Painel pede o diagnóstico de hoje como o prontuário (a rota sem o `?ler=1`): é um clique de
    quem quer ver, uma usina por vez, como abrir o prontuário dela."""
    from pathlib import Path
    tpl = (Path(__file__).resolve().parents[1] / "nexus" / "torres" / "campo" / "templates" / "campo" / "responsaveis.html").read_text(encoding="utf-8")
    assert "'/t/campo/usinas/' + id + '/ia/diagnostico'" in tpl and "ler=1" not in tpl
    assert "NexusDiag.ligar(el, {fora: true, cardOs: true})" in tpl


def test_a_conversa_com_a_ia_e_o_dossie_no_painel(tela, logado):
    """29/11/2026, Levi: "Eu senti falta do chat, de eu conseguir perguntar para IA coisas específicas ali da usina. E
    também conseguir baixar o dossiê [...] pode deixar esse dossiê ao lado esquerdo de exportar relatório". Desde
    25/12/2026 a conversa é o robô do canto, o mesmo do prontuário ("até o pergunte para IA também tem que estar do mesmo
    jeito"): nasce escondido, sem usina, e o clique na usina diz de qual ele fala. O "Baixar dossiê" fica à esquerda do
    "Exportar relatório", apagado até a usina ser escolhida (baixa o dossiê dela)."""
    html = logado.get("/t/campo/responsaveis?responsavel=Ciclano+Chefe").get_data(as_text=True)
    assert html.count("comando/ia.js") == 1 and html.count("comando/robo-ia.js") == 1 and html.count("data-cia-painel") == 1
    robo = html[html.index('<div class="cia cia--usina"'):]
    assert robo[:robo.index(">")].endswith("data-cia hidden") and "data-cia-url" not in robo[:robo.index("</section>")]
    assert "NexusRobo.usina(nexusRota('/t/campo/usinas/' + id + '/ia') + '?parcial=1&chat=1', nome)" in html
    i_dos, i_rel = html.index("data-pn-dossie"), html.index("data-pn-rel")
    assert i_dos < i_rel                                                  # à esquerda do Exportar relatório
    bt = html[html.rindex("<", 0, i_dos):html.index(">", i_dos)]
    assert 'aria-disabled="true"' in bt and "Clique numa usina para baixar o dossiê dela" in bt
    assert "'/dossie.md') + '?baixar=1'" in html
    todos = logado.get("/t/campo/responsaveis?modo=painel&responsavel=*").get_data(as_text=True)
    assert "data-pn-dossie" not in todos and "comando/ia.js" not in todos and "data-cia" not in todos


def test_a_frase_e_os_ofensores_da_usina_clicada_sao_os_do_prontuario(tela, logado):
    """25/12/2026, Levi: "Essa visão aí do prontuário de insights ofensores tem que aparecer também ali na visão do
    responsável [...] quando a pessoa clica na usina, tem que aparecer no mesmo estilo também". O Painel pede o pedaço
    pronto (`/ia/insights`), que é o do prontuário, com a mesma conta: igual, letra por letra."""
    import re as _re
    r = logado.get("/t/campo/usinas/1/ia/insights")
    ped = r.get_data(as_text=True)
    assert r.status_code == 200 and "<html" not in ped.lower() and r.headers["Cache-Control"] == "no-store"
    pront = logado.get("/t/campo/usinas/1").get_data(as_text=True)
    def bloco(h):
        return _re.sub(r"\s+", " ", h[h.index('<section class="pt-ia"'):h.index("</section>", h.index('<section class="pt-ia"'))])
    assert bloco(ped) == bloco(pront) and 'class="pt-of"' in ped
    # e a coluna da usina também: o estado e quem atende; os botões do Painel são outros (o Dia a dia da meta)
    def coluna(h):
        return _re.sub(r"\s+", " ", h[h.index('<p class="pt-estado"'):h.index("</dl>", h.index('<dl class="pt-gente"'))])
    assert coluna(ped) == coluna(pront) and "data-pn-ia-meta" in ped and "pt-criar" not in ped
    assert logado.get("/t/campo/usinas/999999/ia/insights").status_code == 404


def test_o_clique_na_usina_ja_aquece_o_dossie_e_o_cartao_diz_o_tempo_todo():
    """(Desde 25/12/2026 quem monta o dossiê no clique é o pedido da frase e dos ofensores, `/ia/insights`.)
    29/11/2026, Levi, perguntando "quais equipamentos mais dão problema" da Saturnino 1 no Painel: "Tá dizendo aí que a
    IA demorou 4 segundos para responder, só que na verdade demorou uns 40". Os 4 s eram só da IA; o resto foi o Nexus
    montar o dossiê da usina com as fontes frias (medido: 4,3 s a 23,8 s frio, 0,6 s quente). O clique na usina já pede o
    dossiê por trás (as fontes ficam quentes enquanto ele lê o Insights), e o cartão da resposta diz o tempo inteiro, do
    clique em Perguntar até a resposta, com o da IA entre parênteses."""
    from pathlib import Path
    raiz = Path(__file__).resolve().parents[1]
    tpl = (raiz / "nexus" / "torres" / "campo" / "templates" / "campo" / "responsaveis.html").read_text(encoding="utf-8")
    assert "fetch(nexusRota('/t/campo/usinas/' + id + '/ia/insights')," in tpl and "NexusDiag.completar(el, h)" in tpl
    rota = (raiz / "nexus" / "torres" / "comando" / "__init__.py").read_text(encoding="utf-8")
    corpo = rota[rota.index("def usina_ia_insights("):]
    assert "_dossie(usina_id)" in corpo[:corpo.index("@bp_usinas.route")]
    js = (raiz / "nexus" / "static" / "comando" / "ia.js").read_text(encoding="utf-8")
    assert "r.total_ms = total" in js and "' s no total ('" in js and "' s da IA)'" in js
