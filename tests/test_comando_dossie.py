"""O dossiê da usina para a IA (12/11/2026). Levi: "Monte o dossiê da usina inteira, para a gente usar com a IA
futuramente, do jeito que uma IA possa ver facilmente"; "A ideia é a pessoa ir no prontuário da usina e perguntar [...]
por que a usina está com baixa performance [...] use tudo que tem no prontuário da usina, tá? Todas as informações de
todos os setores".

O que se prova: o texto sai do contexto do prontuário (o número do dossiê é o da tela), uma seção por assunto na mesma
ordem e com a fonte, o que falta está escrito (sem dado, sem leitura, o que ficou de fora), as pessoas vão pelo papel, e
nada do desenho da tela vai junto."""
import re
from datetime import datetime, timedelta, timezone

from test_campo_responsaveis import HOJE, tela  # noqa: F401  (tela é fixture)
from test_campo_visao import banco  # noqa: F401  (banco é fixture)

from nexus.comando import dossie as DS
from nexus.comando import ofensores as OF
from nexus.comando import prontuario as PR

AGORA = datetime(2026, 11, 12, 22, 0, tzinfo=timezone(timedelta(hours=-3)))
NOMES = ("Ciclano Chefe", "Beltrano Supervisor", "Supervisora Campo", "Fulano Souza", "Técnico Silva")


def _ctx(logado):
    from flask import session

    from nexus.torres.comando.prontuario_dados import contexto
    with logado.application.test_request_context("/t/campo/usinas/1"):
        session.update(logado=True, admin=True)
        return contexto(1)


def test_uma_secao_por_assunto_na_mesma_ordem_e_com_a_fonte(tela, logado):
    d = DS.montar(_ctx(logado), AGORA)
    texto = d["texto"]
    assert texto.startswith("# Dossiê da usina Altair\n")
    assert "- Gerado em: 12/11/2026 às 22:00, horário de Brasília" in texto and f"(formato {DS.VERSAO})" in texto
    titulos = re.findall(r"^## (\d+)\. (.+)$", texto, flags=re.M)
    assert [int(n) for n, _t in titulos] == list(range(1, len(DS.SECOES) + 1)) and len(DS.SECOES) == 19
    esperados = [t for t, _f in DS.SECOES]
    esperados[esperados.index("Linha do tempo")] = "Linha do tempo dos últimos 30 dias"
    assert [t for _n, t in titulos] == esperados and d["secoes"] == [t for t, _f in DS.SECOES]
    # todos os setores do prontuário entram
    for assunto in ("Performance", "COS", "OS e manutenção", "Engenharia", "Chamados de garantia", "Rondas e zeladoria",
                    "Segurança", "Insights do Nexus", "Anotações do responsável", "Demandas entre setores e conversa",
                    "Composição da usina"):
        assert assunto in esperados
    # cada seção diz de que tela o dado veio, logo abaixo do título
    for bloco in re.split(r"^## \d+\. ", texto, flags=re.M)[1:]:
        assert bloco.split("\n")[2].startswith("Fonte: "), bloco[:80]
    assert "## Como ler" in texto and '"sem dado" quer dizer que a fonte não tem o valor: não é zero' in texto
    assert d["caracteres"] == len(texto) and d["tokens_estimados"] == round(len(texto) / 4) and d["palavras"] > 200


def test_o_numero_do_dossie_e_o_do_prontuario(tela, logado):
    ctx = _ctx(logado)
    p, texto = ctx["p"], DS.montar(ctx, AGORA)["texto"]
    html = logado.get("/t/campo/usinas/1").get_data(as_text=True)
    # o parecer e cada ponto de atenção, com a gravidade em palavras
    assert f"- Em uma frase: {p['parecer']['frase']}" in texto and "- Parecer: Pede ação agora (crítico)" in texto
    # desde 25/12/2026 o alto da tela diz a leitura calculada (meta × PR e o porquê) numa linha, e o dossiê, a mesma leitura
    # inteira: os números e a causa são os mesmos nos dois
    frase, tela_txt = OF.da_marca(texto), re.sub(r"<[^>]+>", "", html)
    assert OF.plana(p["ofensores"]["resumo"]) in tela_txt and frase == OF.plana(p["ofensores"]["frase"])
    assert "eta do mês em 85% e PR em 80,0%, até " in frase and "eta do mês em 85% e PR em 80,0%, até " in tela_txt
    assert "faltou sol" in frase and "faltou sol" in tela_txt
    # 9 pontos: eram 10 até 18/11/2026, com o "1 extintor vencido" contado duas vezes (a Visão e o Insight R07 com o
    # mesmo título; tests/test_comando_dossie_consertos_18_11.py)
    assert len(p["atencao"]) == 9 and f"O que pede atenção agora ({len(p['atencao'])})" in texto
    for i in p["atencao"]:
        assert i["titulo"] in texto
    assert "- [crítico] Meta do mês em 85%: abaixo de 90% (a Visão gerencial chama de Abaixo)" in texto
    # os medidores da Performance: o mesmo texto da tela, a gravidade e o que explica o número
    for m in p["painel"]["perf"]["medidores"]:
        assert m["txt"] in texto and m["txt"] in html
    # o mês do fixture é o do dia em que o teste roda (`MES_ID` do `test_campo_responsaveis`), e o anterior, o de antes
    # dele: escritos como o prontuário escreve (`prontuario.MESES`), não "novembro de 2026", que quebraria em 01/12
    ant = HOJE.replace(day=1) - timedelta(days=1)
    mes, ant_curto = f"{PR.MESES[HOJE.month - 1]} de {HOJE.year}", PR.MESES[ant.month - 1][:3] + f"/{ant.year % 100:02d}"
    assert f"- Meta do mês: 85% (crítico); 850,0 de 1.000,0 MWh; mês anterior, {ant_curto}: 100%" in texto
    assert "- PR: 80,0% (em dia); previsto 79,0%" in texto and "- Disponibilidade: 85,0% (atenção); 3,6 h paradas" in texto
    assert "- O mês corrente é parcial: os números cobrem 10 de 31 dias." in texto
    assert (f"| {mes} (parcial) | 85% (crítico) | 850,0 de 1.000,0 MWh | 80,0% | 79,0% | 85,0% | 3,6 h paradas "
            "| 10 de 31 dias |") in texto
    # o dia a dia da geração, que é o que responde "por que a performance está baixa"
    assert "- Dia 2: geração 5,8 MWh (meta 40,0 MWh, 14%) · POA 1,40 kWh/m²" in texto
    assert "- Dia 3: geração sem dado · POA 5,00 kWh/m²" in texto and "geração — MWh" not in texto
    # sem os números da Confiabilidade (`extras`), fica o que a Visão do responsável contou, com o aviso
    assert "- Confiabilidade dos ativos: sem leitura dos números agora. O que a Visão do responsável contou:" in texto
    assert "  - Inversor 1 (THPN-ALT100-INVR1): 4 falhas em 30 dias (crítico)" in texto
    # os outros setores
    assert ("- OS de PARADA aberta agora: OS 13002; Corretiva Emergencial; Inversor 1; THPN-ALT100-INVR1; "
            f"desde 02/{HOJE:%m} 08:00") in texto                   # a parada do fixture é do dia 2 do mês corrente
    assert "| 16034 | Tracker 1 STI | STI | Estrutura Trackers | aberto | 26 dias | — |" in texto
    assert "| Tracker 1 STI | THPN-ALT100-ETKR1 | 0 | 0 | — | — | OS 16034, STI, aberto |" in texto
    # a ronda e o extintor do fixture são de ontem e de 5 dias atrás, contados do dia em que o teste roda (o `HOJE` do
    # `test_campo_responsaveis`): com a data de 12/11/2026 escrita aqui, o teste quebrou sozinho no dia seguinte
    ontem, conferido = HOJE - timedelta(days=1), HOJE - timedelta(days=5)
    assert f"- Última ronda: há 1 dia; {ontem:%d/%m/%Y}; ronda longa pendente" in texto
    assert f"| {ontem:%d/%m} | curta | 60 min | Atenção | — | — | 500 | incompleta |" in texto  # o veredito sem repetir a palavra
    assert ("- Extintores: 2 na usina; vencidos: 1; a vencer: 0; sem conferir: 0; última conferência em "
            f"{conferido:%d/%m/%Y}") in texto
    assert "  - PT-1; OS 700; Troca de string; esperando há 1 d 6 h; a tarefa está PARADA por ela" in texto
    assert "- [crítico] 1 extintor vencido\n  - regra R07: Extintor vencido" in texto and "  - ação sugerida: Programar a recarga" in texto
    assert "- Status: OPERAÇÃO" in texto and "- Mobilizada em: 10/2025" in texto


def test_o_que_falta_esta_escrito_e_nao_vira_zero(tela, logado):
    texto = DS.montar(_ctx(logado), AGORA)["texto"]
    assert "- Agora: sem leitura do COS (a fonte não respondeu ou a usina não está na fotografia). Não quer dizer normal." in texto
    assert "- OS abertas: sem leitura (as OS do Fracttal não chegaram ao banco). Não quer dizer zero." in texto
    assert "- Leitura semanal de sujidade e vegetação (zeladoria): sem dado." in texto
    fora = texto.split("## 19. O que ficou de fora", 1)[1]
    assert "não abriram quando o dossiê foi gerado" in fora and "- o COS (a coluna Agora)" in fora
    # sem nada (a fonte inteira fora), o dossiê ainda sai inteiro, dizendo o que não tem
    vazio = DS.montar({"x": {"usina": "Usina X", "insights": None}, "cu": {}, "p": {}}, AGORA)["texto"]
    assert len(re.findall(r"^## \d+\. ", vazio, flags=re.M)) == 19      # 19/11/2026: a programação do PCM e o contrato
    for frase in ("- Código: sem dado", "- Estado agora, pelo COS: sem dado", "- Meta, PR e disponibilidade do mês: sem dado.",
                  "- OS abertas: sem leitura", "- Última ronda: sem dado", "- Extintores: sem dado.",
                  "- Luvas de alta tensão: sem dado", "- Os Insights ainda estão sendo calculados: sem leitura agora.",
                  "- Ficha da usina no cadastro: sem dado.", "- Sem leitura das observações do responsável agora.",
                  "- Ativos em acompanhamento pela Engenharia: sem leitura."):
        assert frase in vazio, frase
    # nenhuma seção em branco: depois da fonte vem sempre ao menos uma linha
    for bloco in re.split(r"^## \d+\. ", vazio, flags=re.M)[1:]:
        assert len([l for l in bloco.strip().splitlines() if l.strip()]) >= 3, bloco[:60]


def test_as_pessoas_vao_pelo_papel_e_o_nome_so_entra_quando_pedido(tela, logado):
    ctx = _ctx(logado)
    sem = DS.montar(ctx, AGORA)["texto"]
    for nome in NOMES:
        assert nome not in sem, nome
    assert "- Pessoas: citadas pelo papel, sem o nome" in sem
    assert "- Responsável O&M: definido" in sem and "- Supervisor de campo: definido" in sem
    assert "  - 07:00 [Ronda] Ronda curta (atenção): 60 min · incompleta (OS 500)" in sem        # a ronda sem o técnico
    assert "[PT] PT De acordo (em dia): Troca de string (OS 700)" in sem
    com = DS.montar(ctx, AGORA, com_pessoas=True)["texto"]
    assert "- Pessoas: citadas pelo nome" in com and "- Responsável O&M: Ciclano Chefe" in com
    assert "Ronda curta · Fulano Souza" in com and "Técnico Silva" in com
    # quem não tem responsável aparece como falta, não some
    ctx["x"]["responsavel"], ctx["cu"]["u"]["responsavel"] = "", "Sem responsável O&M"
    assert "- Responsável O&M: não definido" in DS.montar(ctx, AGORA)["texto"]


def test_nada_do_desenho_da_tela_vai_no_texto(tela, logado):
    texto = DS.montar(_ctx(logado), AGORA)["texto"]
    for desenho in ("viewbox", "largura", "cls", "ating_cls", "http", "/t/", "<", "None", "{", "}"):
        assert desenho not in texto, desenho


def test_a_pagina_e_o_texto_puro(tela, logado):
    r = logado.get("/t/campo/usinas/1/dossie")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "Dossiê para a IA" in html and "data-ds-texto" in html and "data-ds-copiar" in html
    assert "# Dossiê da usina Altair" in html and "Tokens, estimativa" in html
    assert 'href="/t/campo/usinas/1/dossie.md?baixar=1"' in html and 'href="/t/campo/usinas/1"' in html
    md = logado.get("/t/campo/usinas/1/dossie.md")
    assert md.status_code == 200 and md.mimetype == "text/markdown" and md.headers["Cache-Control"] == "no-store"
    assert md.headers["Content-Disposition"] == 'inline; filename="dossie-THPN-ALT100.md"'
    assert md.get_data(as_text=True).startswith("# Dossiê da usina Altair\n")
    baixar = logado.get("/t/campo/usinas/1/dossie.md?baixar=1")
    assert baixar.headers["Content-Disposition"] == 'attachment; filename="dossie-THPN-ALT100.md"'
    assert logado.get("/t/campo/usinas/999/dossie").status_code == 404
    assert logado.get("/t/campo/usinas/999/dossie.md").status_code == 404


def test_o_dossie_abre_na_janela_por_cima_do_prontuario(tela, logado):
    """13/11/2026, Levi: "o dossiê para IA também tem que ser daquela mesma forma [...] Pode abrir uma janelinha na
    frente, sobrepor uma tela. Não precisa ser algo que leva para um link": o atalho abre o miolo (`?parcial=1`) na
    janela do prontuário; o href fica para o botão do meio."""
    p = logado.get("/t/campo/usinas/1").get_data(as_text=True)
    assert 'data-pu-jan="/t/campo/usinas/1/dossie?parcial=1" data-pu-jan-t="Dossiê para a IA · Altair"' in p
    assert 'id="pu-jan"' in p and "data-pu-jan-corpo" in p
    r = logado.get("/t/campo/usinas/1/dossie?parcial=1")
    h = r.get_data(as_text=True)
    assert r.status_code == 200 and "<!doctype" not in h.lower() and "<html" not in h        # só o miolo, sem a casca
    assert "data-ds-texto" in h and "data-ds-copiar" in h and "# Dossiê da usina Altair" in h and "Tokens, estimativa" in h
    assert 'href="/t/campo/usinas/1/dossie.md?baixar=1"' in h and "<h1" not in h       # o título é o da janela
    js = (RAIZ / "nexus" / "static" / "comando" / "prontuario.js").read_text(encoding="utf-8")
    assert "[data-ds-copiar]" in js and "[data-pu-jan]" in js


def test_o_atalho_no_prontuario_e_so_do_administrador(tela, logado):
    assert 'href="/t/campo/usinas/1/dossie"' in logado.get("/t/campo/usinas/1").get_data(as_text=True)
    with logado.session_transaction() as s:
        s["admin"] = False
    html = logado.get("/t/campo/usinas/1").get_data(as_text=True)
    assert "/dossie" not in html
    # o endereço segue abrindo para quem abre o prontuário: é o mesmo dado
    assert logado.get("/t/campo/usinas/1/dossie").status_code == 200


RAIZ = __import__('pathlib').Path(__file__).resolve().parents[1]

EXTRAS = {
    "ativos": {"janela": 30, "criticos": 1, "atencao": 0, "monitorar": 2, "ativos": [
        {"nome": "Inversor 1", "cod": "THPN-ALT100-INVR1", "fam": "Inversor", "cls": "critico", "nivel_txt": "Crítico",
         "porque": ["4 falhas em 30 dias"], "n30": 4, "n7": 1, "mtbf": "166 h", "mttr": "5,2 h", "disp": "96,9%",
         "circuito": ""}]},
    "acompanhamentos": [
        {"cod": "THPN-ALT100-INVR1", "aberto": True, "inicio": HOJE, "fim": None, "diagnostico": "Falha de isolamento",
         "falhas30_entrada": 3, "os_folio": "18900", "responsavel": {"nome": "Engenheira Lima"},
         "comentarios": [{"quando_txt": "11/11/2026 às 10:00", "nome": "Engenheira Lima", "texto": "Megômetro abaixo do limite na string 7."}]},
        {"cod": "THPN-ALT100-ETKR1", "aberto": False, "inicio": None, "fim": HOJE, "diagnostico": "", "falhas30_entrada": None,
         "os_folio": "", "responsavel": {"nome": ""}, "comentarios": []}],
    "relatorios": [{"numero": "RCA-2026-0003", "rev_txt": "R01", "tipo_txt": "Causa raiz", "cod": "THPN-ALT100-INVR1",
                    "data_txt": "10/11/2026", "tipo_falha": "Isolamento", "rpn": 144, "autor": "Engenheira Lima"}],
    "observacoes": [
        {"quando_txt": "11/11/2026 às 18:30", "nome": "Ciclano Chefe", "do_responsavel": True,
         "texto": "Cliente avisado da parada do Inversor 1; peça chega na sexta."},
        {"quando_txt": "02/11/2026 às 09:00", "nome": "Outro Responsável", "do_responsavel": False, "texto": "Cobrindo as férias."}]}


def test_a_engenharia_e_as_anotacoes_do_responsavel_entram_no_dossie(tela, logado):
    """Levi, 12/11/2026, conferindo o dossiê: "tá indo o que a engenharia tá vendo [...] tá indo alguma anotação de
    supervisão". Não estavam no prontuário: entram pelo `extras`, que a view lê das telas donas."""
    ctx = _ctx(logado)
    texto = DS.montar(ctx, AGORA, extras=EXTRAS)["texto"]
    eng = texto.split("## 6. Engenharia", 1)[1].split("## 7. ", 1)[0]
    assert "Fonte: Engenharia › Confiabilidade, o acompanhamento dos ativos e os relatórios de FMEA e de causa raiz." in eng
    assert "- Ativos com sinal de falha nos últimos 30 dias: 1 em crítico, 0 em atenção e 2 só em monitoramento" in eng
    assert ("  - Inversor 1 (THPN-ALT100-INVR1), Inversor [crítico]: 4 falhas em 30 dias; falhas em 30 dias: 4; em 7 dias: 1; "
            "MTBF 166 h; MTTR 5,2 h; disponibilidade do ativo 96,9%") in eng
    assert "- Ativos em acompanhamento pela Engenharia: 1 em aberto e 1 já encerrados" in eng
    assert ("  - THPN-ALT100-INVR1; em análise; início da análise em " + HOJE.strftime("%d/%m/%Y") +
            "; diagnóstico: Falha de isolamento; entrou com 3 falhas em 30 dias; OS de análise 18900; 1 comentário") in eng
    assert "    - 11/11/2026 às 10:00: Megômetro abaixo do limite na string 7." in eng
    assert "  - THPN-ALT100-ETKR1; análise encerrada; fim em " + HOJE.strftime("%d/%m/%Y") + "; diagnóstico: a definir; sem comentário" in eng
    assert "  - RCA-2026-0003 R01; Causa raiz; ativo THPN-ALT100-INVR1; emitido em 10/11/2026; tipo de falha: Isolamento; RPN 144" in eng
    obs = texto.split("## 13. Anotações do responsável", 1)[1].split("## 14. ", 1)[0]
    assert "- Observações registradas: 2 (a mais nova primeiro)" in obs
    assert "  - 11/11/2026 às 18:30, o responsável da usina: Cliente avisado da parada do Inversor 1; peça chega na sexta." in obs
    assert "  - 02/11/2026 às 09:00, um responsável de outra usina, cobrindo: Cobrindo as férias." in obs
    # as pessoas seguem pelo papel; com os nomes, quem escreveu aparece
    assert "Engenheira Lima" not in texto and "Outro Responsável" not in texto
    com = DS.montar(ctx, AGORA, com_pessoas=True, extras=EXTRAS)["texto"]
    assert "com Engenheira Lima" in com and "11/11/2026 às 18:30, Ciclano Chefe: Cliente avisado" in com
    # a fonte vazia diz "nenhum"; a que não abriu diz "sem leitura" e vai para o fim (não é a mesma coisa)
    vazias = DS.montar(ctx, AGORA, extras={"ativos": {"janela": 30, "ativos": []}, "acompanhamentos": [], "relatorios": [],
                                           "observacoes": []})["texto"]
    assert "- Ativos em acompanhamento pela Engenharia: nenhum nesta usina." in vazias
    assert "- Nenhuma observação registrada pelo responsável nesta usina." in vazias
    assert "as observações do responsável" not in vazias.split("## 19. O que ficou de fora", 1)[1]
    fechadas = DS.montar(ctx, AGORA, extras={})["texto"].split("## 19. O que ficou de fora", 1)[1]
    for fonte in ("- os números da Confiabilidade (Engenharia)", "- os ativos em acompanhamento pela Engenharia",
                  "- os relatórios de falha da Engenharia", "- as observações do responsável"):
        assert fonte in fechadas, fonte


def test_a_pagina_le_a_engenharia_e_as_observacoes_das_telas_donas(tela, logado):
    """O endereço monta os `extras` com as fontes de verdade (aqui, o banco de teste): o texto diz o que cada uma
    respondeu, e a fonte que não abre não derruba o dossiê."""
    texto = logado.get("/t/campo/usinas/1/dossie.md").get_data(as_text=True)
    assert "## 6. Engenharia" in texto and "## 13. Anotações do responsável" in texto
    eng = texto.split("## 6. Engenharia", 1)[1].split("## 7. ", 1)[0]
    # a Confiabilidade do cenário de teste tem o Inversor 1 em crítico
    assert "Inversor 1 (THPN-ALT100-INVR1)" in eng
    obs = texto.split("## 13. Anotações do responsável", 1)[1].split("## 14. ", 1)[0]
    assert "Nenhuma observação registrada" in obs or "Sem leitura das observações" in obs



def test_as_luvas_vao_com_o_dia_e_a_os_e_sem_o_tecnico():
    """13/11/2026, no teste do Nexus IA (Céu Azul): o registro da ronda das luvas saía cru no texto, como dicionário,
    com o nome do técnico ("última verificação em {'dia': datetime.date(...), 'tecnico': '...'}")."""
    from datetime import date
    p = {"luvas": {"situacao": "conferidas", "ultima": {"dia": date(2026, 11, 9), "inicio": "2026-11-09T12:58:50Z",
                                                        "luvas": True, "tecnico": "Técnico Silva", "os": "19011"}}}
    sem = "\n".join(DS._seguranca({}, {}, p, False))
    assert "última verificação em 09/11/2026, OS 19011" in sem
    assert "Técnico Silva" not in sem and "{" not in sem and "datetime" not in sem
    assert "Técnico Silva" in "\n".join(DS._seguranca({}, {}, p, True))
    p["luvas"]["ultima"] = "2026-11-09"                          # o formato de antes segue valendo
    assert "última verificação em 09/11/2026" in "\n".join(DS._seguranca({}, {}, p, False))



def test_o_que_aconteceu_em_cada_parada_e_os_religamentos():
    """14/11/2026, Levi: "Quando eu perguntei por que a usina caiu, a IA não conseguiu dizer o motivo em si, só listou as
    OS. Eu quero que inclua no dossiê o que aconteceu no religamento". O relato da Ronda COS (gravado no banco com a
    normalização) e as proteções vão para cada parada; a tela COS › Religamentos, por equipamento."""
    from datetime import datetime as dt
    c = {"dia": "12/11", "hora": "09:41", "tipo": "Usina desligada", "tom": "critico", "fora": "54 min", "parou": True,
         "volta": "12/11 10:35", "os": "19375", "fora_escopo": False, "protecoes": "27C",
         "relato": "Usina desligada de 12/11 às 09:41 a 12/11 às 10:35 (54 min). Causa: falta de energia da concessionária."}
    sem = dict(c, os="18818", protecoes="", relato="")
    p = {"cos": {"total": 2, "ultimas": [c, sem], "todas": [c, sem], "por_mes": []}}
    t = "\n".join(DS._cos({"estado": ""}, p))
    assert ("- 12/11 09:41 · Usina desligada · desligamento (a geração parou) · OS 19375 · proteções que atuaram: 27C. O que "
            "aconteceu: Usina desligada de 12/11 às 09:41 a 12/11 às 10:35 (54 min). Causa: falta de energia da concessionária.") in t
    assert "OS 18818. O que aconteceu: sem dado (a Ronda COS não mandou o relato)" in t
    # desligamento é só a parada em que a geração parou (14/11/2026, Levi: "um deles foi falha de comunicação [...] você vai
    # dizer 16 desligamentos, que é verdade"): a perda de comunicação fica no histórico, sem contar como desligamento
    com = dict(c, tipo="Perda de comunicação", parou=False, os="18604")
    p = {"cos": {"total": 17, "ultimas": [com], "todas": [com], "por_mes": [{"rot": "nov/26", "n": 17, "parou": 16}]}}
    t = "\n".join(DS._cos({"estado": ""}, p))
    assert "Perda de comunicação · não é desligamento (a geração não parou) · OS 18604" in t
    assert "| nov/26 | 16 | 1 | 17 |" in t and "Desligamentos (a geração parou)" in t
    assert "a perda de comunicação sem a geração parar não é desligamento" in t
    assert DS._religamentos({}) == ["- Religamentos: sem leitura (a tela COS › Religamentos lê o Andamento da Ronda COS, "
                                    "que só o servidor tem)."]
    assert DS._religamentos({"religamentos": []}) == ["- Religamentos nos últimos 30 dias: nenhum nesta usina."]
    r = DS._religamentos({"religamentos": [{"equipamento": "Inversor 2.3", "total": 3, "repete": True, "reincidente": True,
                                            "desfechos": [("Remoto resolveu", 2), ("Remoto e depois campo", 1)],
                                            "tipos": ["INV_DESL"], "os": ["19001", "18800"], "ultima": "12/11 09:41"}]})
    assert r[1] == ("  - Inversor 2.3; 3 religamentos; reincidente; 2 remoto resolveu, 1 remoto e depois campo; falha: INV_DESL; "
                    "OS 19001, 18800; última em 12/11 09:41")


def test_o_prontuario_le_o_relato_e_as_protecoes_do_banco():
    from datetime import date
    h = PR.cos_historico([{"os": "19375", "tipo_falha": "USINA_DESL", "inicio": "2026-11-12T12:41:00Z",
                           "normalizado_em": "2026-11-12T13:35:00Z", "fora_min": 54, "geracao_parou": "1",
                           "fora_do_escopo_oem": "0", "protecoes": " 27C ", "relato_cliente": "Causa: falta de energia.",
                           "relato_continuacao": ""}], date(2026, 11, 14))
    assert h["ultimas"][0]["protecoes"] == "27C" and h["ultimas"][0]["relato"] == "Causa: falta de energia."


def test_o_nome_na_evidencia_do_insight_nao_vai_a_ia(tela, logado):
    """18/11/2026, conferindo o dossiê da Mandaguaçu a pedido do Levi ("veja como está o dossiê"): a regra R11 (usina sem
    ronda) escreve na evidência "técnico da última: <nome>", e a seção dos Insights levava o nome ao provedor da IA num
    dossiê que diz "Pessoas: citadas pelo papel, sem o nome". Sem os nomes, a evidência que cita uma pessoa sai; a que
    cita um nome conhecido do prontuário também. Com os nomes pedidos (a tela de quem pode ver), fica."""
    ctx = _ctx(logado)
    ctx["x"]["insights"] = 1
    ctx["insights"] = [{"regra": "R11", "sev": "critico", "titulo": "Sem ronda há 42 dias",
                        "evid": ["última ronda em 07/10", "técnico da última: Beltrano de Tal"],
                        "acao": "Programar a ronda da usina com o PCM e o técnico da região."},
                       {"regra": "R13", "sev": "critico", "titulo": "Chamado parado",
                        "evid": [f"falado com {NOMES[0]} em 01/11", "Sungrow · Inversor"], "acao": ""}]
    sem = DS.montar(ctx, AGORA)["texto"]
    assert "Beltrano de Tal" not in sem and "técnico da última" not in sem and NOMES[0] not in sem
    assert "  - evidência: última ronda em 07/10" in sem and "  - evidência: Sungrow · Inversor" in sem
    assert "ação sugerida: Programar a ronda da usina com o PCM e o técnico da região." in sem     # a ação não cita pessoa
    com = DS.montar(ctx, AGORA, com_pessoas=True)["texto"]
    assert "técnico da última: Beltrano de Tal" in com and f"falado com {NOMES[0]} em 01/11" in com
