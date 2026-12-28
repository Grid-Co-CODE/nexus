"""Ranking de pontos (13/10/2026, Levi: "Quero que traga o ranking de pontos dos técnicos para o Nexus. Cria uma seção de
Ranking de Pontos no App de Campo!"). O placar é o do ciclo do App (`_ciclo_v2`, régua PLACAR_V2), que o App publica no
livro `ranking_app_campo`; o Nexus mostra o que veio, sem recalcular. Pessoas de mentira, no banco falso do
test_campo_visao; a pessoa chega como o código (HMAC) do e-mail, e o nome sai do cadastro do App."""
import json
import re
from datetime import date
from pathlib import Path

import pytest

from nexus.campo import visao
from nexus.cadastro.ligacao_campo import codigo_da_pessoa
from nexus.dados import catalogo
from test_campo_visao import CHAVE, _aba, banco  # noqa: F401  (fixture)

PESSOAS = {"ana@exemplo.test": "Ana Maria Souza", "bruno@exemplo.test": "Bruno Lima", "carla@exemplo.test": "Carla Dias",
           "davi@exemplo.test": "Davi Rocha", "eva@exemplo.test": "Eva Prado"}
REGUA = {"Piso da nota": 70, "Teto de tarefas": 70, "Anulação máxima": 35, "Teto das rondas (pts)": 250,
         "Mínimo de tarefas": 10, "Mínimo de cumprimento (%)": 70, "Bônus programação (%)": 20,
         "Bônus preventivas (%)": 25}
SEM_DONO = "f" * 24


def _linha(mes, email, total, posicao=None, regiao="SP Norte 01", motivo="", regua="ligado", inicio="", fim="", **extra):
    linha = {"Mês": mes, "Posição": posicao, "No ciclo": "Sim" if posicao else "Não", "Motivo fora do ciclo": motivo,
             "Técnico (HMAC)": codigo_da_pessoa(CHAVE, email) if email else SEM_DONO, "Região": regiao,
             "Total (pts)": total, "Tarefas (pts)": total - 300, "Rondas (pts)": 200, "Bônus (pts)": 100,
             "Bônus programação (pts)": 60, "Bônus preventivas (pts)": 40, "Tarefas registradas": 40, "OS distintas": 30,
             "Tarefas contadas": 38, "Acima do teto": 0, "Abaixo do piso": 2, "Anuladas": 2, "Devolvidas": 1,
             "Nota média": 88, "Rondas": 9, "Rondas no teto": "Não", "Programado": 20, "Concluído": 18,
             "Cumprimento (%)": 90, "Pontualidade (%)": 75, "Sequência (dias)": 4, "Sem GPS": 1, "Régua": regua,
             "Calculado em": "2026-10-13T21:25:00Z", **REGUA, "Início do ciclo": inicio, "Fim do ciclo": fim,
             "Inventário (pts)": 0}
    linha.update(extra)
    return linha


OUTUBRO = [_linha("2026-10", "bruno@exemplo.test", 1137, 2), _linha("2026-10", "ana@exemplo.test", 1480, 1),
           _linha("2026-10", "carla@exemplo.test", 905, 3, regiao="SC Oeste 01"),
           _linha("2026-10", "davi@exemplo.test", 640, 4, regiao="SC Oeste 01"),
           _linha("2026-10", "eva@exemplo.test", 210, motivo="6 tarefas registradas — o mínimo é 10", regiao="SC Oeste 01")]
SETEMBRO = [_linha("2026-09", "carla@exemplo.test", 1500, 1, regiao="SC Oeste 01"),
            _linha("2026-09", "ana@exemplo.test", 1200, 2)]


@pytest.fixture
def ranking(banco, app):          # noqa: F811
    Path(app.config["NEXUS_CAMPO_IDENTIDADES"]).write_text(
        json.dumps({"porEmail": {e: {"nome": n} for e, n in PESSOAS.items()}}), encoding="utf-8")
    _aba(banco, "ranking_app_campo", "Ranking", OUTUBRO + SETEMBRO)
    visao.limpar()
    return banco


def _texto(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


# ── a conta: o placar como o App publicou ────────────────────────────────────────────────────────────────────────────
def test_o_placar_vem_como_o_app_publicou_na_ordem_dele(ranking):
    d = visao.ranking_pontos().dados
    assert [m["mes"] for m in d["meses"]] == ["2026-10", "2026-09"]            # o mais novo primeiro
    out = d["meses"][0]
    assert [(p["posicao"], p["tecnico"], p["total"]) for p in out["classificacao"]] == [
        (1, "Ana Souza", 1480), (2, "Bruno Lima", 1137), (3, "Carla Dias", 905), (4, "Davi Rocha", 640)]
    assert [(p["tecnico"], p["motivo"]) for p in out["fora"]] == [("Eva Prado", "6 tarefas registradas — o mínimo é 10")]
    assert out["vale"] == "ligado" and out["regua"]["piso"] == 70 and out["regua"]["ronda_teto"] == 250
    assert out["calculado_em"] == "2026-10-13T21:25:00Z" and d["sem_nome"] == 0


# ── a tela ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_tela_mostra_o_podio_a_classificacao_e_quem_esta_fora(ranking, logado):
    html = logado.get("/t/campo/ranking").get_data(as_text=True)
    t = _texto(html)
    podio = _texto(html.split('class="rk-podio"', 1)[1].split('class="cn-numeros"', 1)[0])
    assert re.search(r"1º lugar Ana Souza SP Norte 01 1\.480 pts .*2º lugar Bruno Lima .*1\.137 pts .*3º lugar Carla Dias", podio)
    assert "Davi Rocha" not in podio                                               # o pódio são três
    assert "Classificados 4 técnicos no mês" in t and "Fora do ciclo 1 " in t
    assert "Líder" not in t                       # 15/11/2026: repetia o 1º lugar do pódio (test_campo_ranking_ocorrencias_desenho_15_11)
    assert "Média do mês 1.040 pontos por técnico classificado" in t             # (1480+1137+905+640)/4
    fora = _texto(html.split("Fora do ciclo</span></h2>", 1)[1])
    assert "Eva Prado SC Oeste 01 210 40 90% 6 tarefas registradas — o mínimo é 10" in fora
    # a régua do mês, com os números que o App publicou
    regua = _texto(html.split("Como o App calcula.", 1)[1])
    for trecho in ("piso (70)", "as 70 melhores", "(até 35)", "teto de 250 pontos", "+20% com a programação",
                   "até +25% pelas preventivas", "menos de 10 tarefas", "menos de 70% do programado"):
        assert trecho in regua, trecho
    assert "calculado em 13/10 18:25" in t                                        # 21:25Z = 18:25 de Brasília
    assert "a régua deste placar está" not in t.lower()                           # ligada: sem aviso


def test_o_mes_anterior_e_a_regiao_mantem_a_posicao_do_ciclo(ranking, logado):
    t = _texto(logado.get("/t/campo/ranking?mes=2026-09").get_data(as_text=True))
    assert "1º lugar Carla Dias" in t and "2º lugar Ana Souza" in t and "Bruno Lima" not in t
    html = logado.get("/t/campo/ranking?regiao=SC+Oeste+01").get_data(as_text=True)
    t = _texto(html)
    assert "Ana Souza" not in t and "Bruno Lima" not in t
    # a posição é a do mês inteiro (a que o técnico vê no App), mesmo com a região escolhida
    assert "3º lugar no mês Carla Dias" in t and "4º lugar no mês Davi Rocha" in t
    assert '<option value="SC Oeste 01" selected>' in html
    # região que não existe no mês = todas
    assert "Ana Souza" in _texto(logado.get("/t/campo/ranking?regiao=Nenhuma").get_data(as_text=True))


def test_codigo_sem_dono_fica_sem_nome_e_nunca_aparece(ranking, logado):
    _aba(ranking, "ranking_app_campo", "Ranking", OUTUBRO + [_linha("2026-10", None, 300, 5)])
    visao.limpar()
    html = logado.get("/t/campo/ranking").get_data(as_text=True)
    assert SEM_DONO not in html and codigo_da_pessoa(CHAVE, "ana@exemplo.test") not in html
    assert "1 linha do placar veio sem nome" in _texto(html)


def test_regua_em_sombra_avisa_que_o_tecnico_ve_a_de_antes(ranking, logado):
    _aba(ranking, "ranking_app_campo", "Ranking", [_linha("2026-10", "ana@exemplo.test", 900, 1, regua="sombra")])
    visao.limpar()
    t = _texto(logado.get("/t/campo/ranking").get_data(as_text=True))
    assert "A régua deste placar está sombra no App: os técnicos ainda veem a pontuação de antes." in t


def test_sem_o_livro_a_tela_explica(banco, logado):    # noqa: F811
    visao.limpar()
    t = _texto(logado.get("/t/campo/ranking").get_data(as_text=True))
    assert "O ranking ainda não chegou do App." in t and "rk-podio" not in t


# ── o menu, o endereço e o catálogo ──────────────────────────────────────────────────────────────────────────────────
def test_o_ranking_de_pontos_e_uma_tela_do_campo_e_o_endereco_nao_cai_mais_na_central(app, logado):
    from nexus.torres.campo import TELAS_QUE_SAIRAM, TORRE
    assert TORRE.tela("ranking").nome == "Ranking de pontos" and "ranking" not in TELAS_QUE_SAIRAM
    menu = logado.get("/t/campo/rondas?aba=registros").get_data(as_text=True)
    assert 'href="/t/campo/ranking"' in menu and "Ranking de pontos" in menu
    assert logado.get("/t/campo/ranking").status_code == 200
    for saiu in ("os", "imagens"):                                                 # essas continuam levando a outra tela
        r = logado.get(f"/t/campo/{saiu}")
        assert r.status_code == 302 and r.headers["Location"].endswith("/t/campo/responsaveis")


def test_o_livro_do_ranking_esta_no_catalogo_de_dados():
    f = next(x for x in catalogo.FATOS if x.id == "ranking_pontos")
    assert f.livro == "ranking_app_campo · Ranking" and f.area == "campo" and f.tipo == "snapshot_acumulado"
    assert f.chave == ("Mês", "Técnico (HMAC)") and f.dims["pessoa"][0] == "hmac"
    assert all(catalogo.medida_valida(m) for m in f.medidas)


# ── o contrato com o App ─────────────────────────────────────────────────────────────────────────────────────────────
# As colunas que o App publica, na ordem dele (o NEXUS_COLUNAS["ranking"] do function_app.py; o pacote
# C:\GridcoBuild\app-campo-docs\_propostas\ranking-pontos-nexus, cujo teste tem a MESMA lista). A tela lê pelo nome:
# coluna escrita errada aqui virava zero na tela, sem erro. Coluna nova só no FIM, dos dois lados.
COLUNAS_DO_APP = ["Mês", "Posição", "No ciclo", "Motivo fora do ciclo", "Técnico (HMAC)", "Região", "Total (pts)",
                  "Tarefas (pts)", "Rondas (pts)", "Bônus (pts)", "Bônus programação (pts)", "Bônus preventivas (pts)",
                  "Tarefas registradas", "OS distintas", "Tarefas contadas", "Acima do teto", "Abaixo do piso",
                  "Anuladas", "Devolvidas", "Nota média", "Rondas", "Rondas no teto", "Programado", "Concluído",
                  "Cumprimento (%)", "Pontualidade (%)", "Sequência (dias)", "Sem GPS", "Régua", "Calculado em",
                  "Piso da nota", "Teto de tarefas", "Anulação máxima", "Teto das rondas (pts)", "Mínimo de tarefas",
                  "Mínimo de cumprimento (%)", "Bônus programação (%)", "Bônus preventivas (%)",
                  # a v362 do App (19/11/2026): o ciclo do dia 20 ao 19, com as datas no fim
                  "Início do ciclo", "Fim do ciclo",
                  # a v368 (22/11/2026): o inventário do almoxarifado, já somado no "Total (pts)"
                  "Inventário (pts)"]


def test_a_tela_so_le_colunas_que_o_app_publica():
    import inspect
    fonte = inspect.getsource(visao._pessoa_do_ranking) + inspect.getsource(visao.ranking_pontos)
    lidas = set(re.findall(r'(?:r\.get|n)\("([^"]+)"\)', fonte)) | {c for _k, c in visao._REGUA_RANKING}
    assert lidas and lidas <= set(COLUNAS_DO_APP), lidas - set(COLUNAS_DO_APP)
    # e o livro de mentira destes testes é o do App, na ordem dele
    assert list(_linha("2026-10", "ana@exemplo.test", 100, 1).keys()) == COLUNAS_DO_APP


# ── o pedido de 18/10/2026 ───────────────────────────────────────────────────────────────────────────────────────────
def test_a_classificacao_e_dita_pelo_mes_e_o_fora_do_ciclo_se_explica_no_mouse(ranking, logado):
    """Levi, 18/10/2026: "a classificação é mensal, estamos no mês de outubro"; "O que significa fora do ciclo? quero que
    apareça a explicação ao passar o mouse nesse nome". A tela diz o mês (o App chama o mês de ciclo); o "Fora do ciclo"
    fica com o nome do App e a explicação vem da régua que ele publicou."""
    html = logado.get("/t/campo/ranking").get_data(as_text=True)
    t = _texto(html)
    assert "Classificação de outubro de 2026" in t and 'aria-label="Pódio de outubro de 2026"' in html
    assert '<span class="gc-rotulo">Mês</span>' in html and '<span class="gc-rotulo">Ciclo</span>' not in html
    dicas = re.findall(r'<span class="rk-dica" tabindex="0" title="([^"]+)">Fora do ciclo</span>', html)
    assert len(dicas) == 2                                         # no número e no título da lista
    for d in dicas:
        assert "menos de 10 tarefas registradas" in d and "menos de 70% do programado" in d and "outubro de 2026" in d
        # a regra como o App conta (a sessão do App, 18/10/2026): as devolvidas contam nas registradas, a ronda não; o
        # cumprimento é só dos dias já vencidos, e sem nada programado ele é 0%
        assert "inclusive as devolvidas" in d and "ronda não conta" in d and "sem nada programado, conta 0%" in d
    # o mês de setembro fala de setembro
    assert "Classificação de setembro de 2026" in _texto(logado.get("/t/campo/ranking?mes=2026-09").get_data(as_text=True))


def test_o_podio_e_o_das_olimpiadas(ranking, logado):
    """"1°, 2° e 3° lugar quero estilo podium das olimpíadas": o 1º no meio e no degrau mais alto, o 2º à esquerda e o 3º à
    direita, em ouro, prata e bronze. Na página a ordem segue 1º, 2º e 3º (quem lê a tela ouve nessa ordem)."""
    html = logado.get("/t/campo/ranking").get_data(as_text=True)
    podio = html.split('class="rk-podio"', 1)[1].split('class="cn-numeros"', 1)[0]
    assert re.findall(r'class="rk-lugar rk-(\d)"', podio) == ["1", "2", "3"]
    assert podio.count('class="rk-degrau"') == 3
    css = (Path(__file__).resolve().parent.parent / "nexus" / "static" / "campo.css").read_text(encoding="utf-8")
    for pos, coluna, cor in (("1", "2", "ouro"), ("2", "1", "prata"), ("3", "3", "bronze")):
        assert f".rk-lugar.rk-{pos}{{grid-column:{coluna};grid-row:1}}" in css, pos
        assert re.search(rf"\.rk-{pos} \.rk-degrau\{{[^}}]*background:var\(--{cor}\)", css), pos
    altura = {p: int(re.search(rf"\.rk-{p} \.rk-degrau\{{[^}}]*height:(\d+)px", css).group(1)) for p in "123"}
    assert altura["1"] > altura["2"] > altura["3"]


# ── as OS devolvidas e anuladas (Levi, 18/10/2026: "Quando tiver OSs devolvidas ou anuladas quero que dê para clicar na
# linha e mostre qual foi a OS e o motivo!"), pela lista que o App publica (a sessão do App, 18/10/2026) ────────────────
def _tarefa(email, os_, situacao, nota, motivo, tarefa="Troca de fusível", mes="2026-10"):
    return {"Mês": mes, "Técnico (HMAC)": codigo_da_pessoa(CHAVE, email), "OS": os_, "Tarefa": tarefa,
            "Situação": situacao, "Nota": nota, "Pontos": 37, "Motivo": motivo, "Registrado em": "2026-10-10T17:00"}


def _detalhe(html, nome):
    """O pedaço que a linha da pessoa abre (a linha de baixo, escondida até o clique)."""
    resto = html.split(f"{nome}<span", 1)[1]
    det = resto[resto.index('<tr class="cn-detalhe"'):]
    fim = [i for i in (det.find('<tr class="cn-linha', 1), det.find("</tbody></table></div>")) if i > 0]
    return det[:min(fim)]


def test_a_linha_abre_as_os_devolvidas_e_anuladas_com_o_motivo(ranking, logado):
    _aba(ranking, "ranking_tarefas_app_campo", "Tarefas", [
        _tarefa("bruno@exemplo.test", "16001", "devolvida", 55, "Faltou a foto do antes"),
        _tarefa("bruno@exemplo.test", "16002", "abaixo do piso", 62, "Sem a observação do serviço"),
        _tarefa("bruno@exemplo.test", "16003", "anulada", 92, "anulada por 1 tarefa abaixo do piso no mês"),
        _tarefa("bruno@exemplo.test", "15001", "devolvida", 40, "Do mês passado", mes="2026-09"),
        _tarefa("ana@exemplo.test", "17001", "devolvida", 50, "Foto do quadro trocada")])
    visao.limpar()
    html = logado.get("/t/campo/ranking").get_data(as_text=True)
    bruno = _detalhe(html, "Bruno Lima")
    for trecho in ("16001", "Faltou a foto do antes", "16002", "Sem a observação do serviço", "16003",
                   "anulada por 1 tarefa abaixo do piso no mês", "Troca de fusível",
                   "10/10 14:00"):                       # a hora do App vem sem fuso, em UTC (como nos fechamentos)
        assert trecho in bruno, trecho
    assert "15001" not in bruno and "17001" not in bruno                    # outro mês, outra pessoa
    assert bruno.index("devolvida") < bruno.index("abaixo do piso") < bruno.index("anulada")
    assert re.search(r'<tr class="cn-linha rk-linha" tabindex="0" aria-expanded="false"[^>]*>\s*<td class="m">2º</td>', html)
    assert codigo_da_pessoa(CHAVE, "bruno@exemplo.test") not in html        # o código da pessoa nunca vai à tela


def test_sem_a_lista_do_app_a_linha_diz_que_ainda_nao_chegou(ranking, logado):
    html = logado.get("/t/campo/ranking").get_data(as_text=True)
    assert "A lista das OS ainda não chegou do App" in _detalhe(html, "Bruno Lima")


def test_quem_esta_fora_do_ciclo_tambem_abre_as_os_com_o_motivo(ranking, logado):
    """No livro real de 19/10/2026, 12 dos 17 técnicos de outubro com tarefa listada pelo App estavam fora do ciclo, e a
    linha deles não abria: a devolvida e a anulada de quem mais precisa de cobrança sumiam da tela."""
    _aba(ranking, "ranking_tarefas_app_campo", "Tarefas", [
        _tarefa("eva@exemplo.test", "16101", "devolvida", 48, "Devolvida no Fracttal: o motivo não passou pelo App.")])
    visao.limpar()
    fora = logado.get("/t/campo/ranking").get_data(as_text=True).split("Fora do ciclo</span></h2>", 1)[1]
    assert re.search(r'<tr class="cn-linha rk-linha" tabindex="0" aria-expanded="false"[^>]*>\s*<td class="rk-tec"[^>]*>Eva Prado',
                     fora)                                             # [^>]*: o e-mail no título da célula (03/11)
    eva = _detalhe(fora, "Eva Prado")
    assert "16101" in eva and "Devolvida no Fracttal: o motivo não passou pelo App." in eva and "10/10 14:00" in eva
    assert '<td colspan="5">' in eva                                   # a tabela do fora do ciclo tem 5 colunas


def test_a_os_da_lista_fica_verde_e_abre_o_card_do_os_creator(ranking, logado):
    """Levi, 18/10/2026 (no Ranking das equipes, e vale para a OS citada aqui também): "ao citar uma OS tem que ficar
    verde grid e deve ser possível clicar e ver o card da OS que nem quando clicamos em uma OS no OS Creator Web"."""
    _aba(ranking, "ranking_tarefas_app_campo", "Tarefas", [
        _tarefa("bruno@exemplo.test", "16001", "devolvida", 55, "Faltou a foto do antes")])
    visao.limpar()
    html = logado.get("/t/campo/ranking").get_data(as_text=True)
    assert re.search(r'<button type="button" class="cn-link cr-link-botao rk-os" data-folio="16001" '
                     r'title="Abrir o card da OS">16001</button>', _detalhe(html, "Bruno Lima"))
    # o card do OS Creator vem na página, e o clique abre pelo número da OS (o livro do App não traz o id do Fracttal)
    assert "window.NexusOsCard" in html and "NexusOsCard.abrirFolio(" in html


def test_a_lista_do_app_esta_no_catalogo_de_dados():
    f = next(x for x in catalogo.FATOS if x.id == "ranking_tarefas")
    assert f.livro == "ranking_tarefas_app_campo · Tarefas" and f.area == "campo" and f.tipo == "snapshot_acumulado"
    assert f.dims["pessoa"][0] == "hmac" and f.dims["os"][0] == "cod"
    # a chave do contrato com o App (a sessão do App, 18/10/2026)
    assert f.chave == ("Mês", "Técnico (HMAC)", "OS", "Tarefa", "Situação")


# ── 29/10/2026 (Levi): a quantidade em cima e os pontos embaixo; o "!" ao lado do título explica cada métrica ────────
def _linha_de(html, nome):
    corpo = html.split("Classificação de outubro de 2026", 1)[1]
    return next(_texto(tr) for tr in corpo.split("<tr")[1:] if nome in tr)


def test_a_quantidade_vem_em_cima_e_os_pontos_embaixo(ranking, logado):
    # "estou estranhando a quantidade de rondas (...) o cara fez 280 rondas só em outubro? fez 2000 tarefas?": eram os
    # pontos em cima. Agora em cima vem quantas tarefas e quantas rondas; embaixo, os pontos (e quantas tarefas contam)
    html = logado.get("/t/campo/ranking").get_data(as_text=True)
    ana = _linha_de(html, "Ana Souza")
    assert re.search(r"<b>\s*1\.480\s*</b>|1\.480", ana)                         # o total segue em pontos
    assert " 40 1.180 pts · 38 contam " in ana, ana                              # 40 tarefas; 1.180 pts; 38 contam
    assert " 9 200 pts " in ana, ana                                             # 9 rondas; 200 pts
    assert "38 de 40 tarefas" not in ana and "9 rondas" not in ana               # o formato de antes saiu


def test_o_ponto_de_exclamacao_ao_lado_do_titulo_explica_cada_metrica(ranking, logado):
    html = logado.get("/t/campo/ranking").get_data(as_text=True)
    cab = html.split('class="gc-titulo-explica"', 1)[1].split("</details>", 1)[0]
    assert "<h1" in cab and '<details class="gc-explica">' in cab and 'title="Como o App calcula cada coluna"' in cab
    assert '<details class="gc-explica" open' not in cab                         # fechado ao abrir a tela
    t = _texto(cab)
    for coluna in ("Total", "Tarefas", "Rondas", "Bônus", "Nota média", "Cumprimento", "Pontualidade", "Sequência",
                   "Devolvidas · anuladas", "Fora do ciclo"):
        assert " %s " % coluna in t, coluna
    # a pontualidade, que ele não entendeu: a regra do App, que não soma ponto, e a OS sem horário
    pont = t.split(" Pontualidade ", 1)[1].split(" Sequência ", 1)[0]
    for trecho in ("até 30 minutos depois do horário programado", "uma vez por OS por dia", "Não soma ponto",
                   "A OS sem horário na programação conta como fora do horário"):
        assert trecho in pont, trecho
    assert "nota menos 60 (nota 100 = 40 pontos)" in t and "teto de 250 pontos no mês" in t
    assert html.count("Como o App calcula.") == 1                                # saiu do pé da tela: está só no "!"


# ── o pedido de 03/11/2026 (Fillipe Figueiró): o 3º de outubro saiu com o nome curto de outro técnico (nomes fictícios) ─
def test_o_nome_e_o_padrao_do_cadastro_e_o_podio_traz_o_email(banco, app, logado):    # noqa: F811
    Path(app.config["NEXUS_CAMPO_IDENTIDADES"]).write_text(json.dumps({"porEmail": {
        "ana@exemplo.test": {"nome": "Ana Maria Souza"},
        "fulano.souza@exemplo.test": {"nome": "Fulano Pedro Rocha De Souza", "nomePadrao": "Fulano Souza"},
        "fulano.mendes@exemplo.test": {"nome": "Fulano Augusto Lima Tavares Mendes de Sousa",
                                        "nomePadrao": "Fulano Mendes"}}}), encoding="utf-8")
    _aba(banco, "ranking_app_campo", "Ranking", [
        _linha("2026-10", "ana@exemplo.test", 4100, 1), _linha("2026-10", "fulano.souza@exemplo.test", 3600, 2),
        _linha("2026-10", "fulano.mendes@exemplo.test", 3457, 3, regiao="SP Leste 02")])
    visao.limpar()
    tres = visao.ranking_pontos().dados["meses"][0]["classificacao"]
    # o nome padrão do cadastro manda; sem ele, o nome curto do completo, como antes (a Ana)
    assert [(p["tecnico"], p["email"]) for p in tres] == [
        ("Ana Souza", "ana@exemplo.test"), ("Fulano Souza", "fulano.souza@exemplo.test"),
        ("Fulano Mendes", "fulano.mendes@exemplo.test")]
    html = logado.get("/t/campo/ranking").get_data(as_text=True)
    podio = html.split('class="rk-podio"', 1)[1].split('class="cn-numeros"', 1)[0]
    assert '<span class="rk-email">fulano.mendes@exemplo.test</span>' in podio
    assert re.search(r"3º lugar Fulano Mendes SP Leste 02 3\.457 pts", _texto(podio))
    assert "Fulano Sousa" not in html
    # na tabela, o e-mail fica no título da célula do nome (a linha não cresce)
    assert 'class="rk-tec" title="fulano.mendes@exemplo.test">Fulano Mendes' in html


# ── o ciclo do dia 20 ao 19 (App v362; Levi, 19/11/2026) ───────────────────────────────────────────────────────────
# O "Mês" segue AAAA-MM e é o NOME do ciclo (o mês em que ele termina): 2026-11 = 20/10 a 19/11, 2026-12 = 20/11 a
# 19/12; até 2026-10, o mês do calendário. As datas vêm em "Início do ciclo" e "Fim do ciclo". O Nexus não recalcula:
# rotula com as datas do App e vira o ciclo corrente no dia 20.
NOVEMBRO = [_linha("2026-11", "ana@exemplo.test", 700, 1, inicio="2026-10-20", fim="2026-11-19"),
            _linha("2026-11", "bruno@exemplo.test", 500, 2, inicio="2026-10-20", fim="2026-11-19")]
OUTUBRO_CAL = [_linha("2026-10", "ana@exemplo.test", 1480, 1, inicio="2026-10-01", fim="2026-10-31")]
DEZEMBRO = [_linha("2026-12", "carla@exemplo.test", 90, 1, regiao="SC Oeste 01", inicio="2026-11-20", fim="2026-12-19")]


def _hoje(monkeypatch, iso):
    from nexus.torres import campo as torre
    monkeypatch.setattr(torre, "_hoje_brt", lambda: date.fromisoformat(iso))


def _livro(banco, linhas):
    _aba(banco, "ranking_app_campo", "Ranking", linhas)
    visao.limpar()


def test_o_ciclo_vem_das_colunas_do_app(ranking):
    _livro(ranking, NOVEMBRO + OUTUBRO_CAL)
    m = {x["mes"]: x for x in visao.ranking_pontos().dados["meses"]}
    assert (m["2026-11"]["inicio"], m["2026-11"]["fim"]) == ("2026-10-20", "2026-11-19")
    assert (m["2026-10"]["inicio"], m["2026-10"]["fim"]) == ("2026-10-01", "2026-10-31")


def test_o_livro_de_antes_da_v362_segue_pelo_mes(ranking):
    m = visao.ranking_pontos().dados["meses"][0]
    assert m["mes"] == "2026-10" and m["inicio"] == "" and m["fim"] == ""


def test_a_tela_rotula_o_ciclo_com_as_datas_do_app(ranking, logado, monkeypatch):
    _hoje(monkeypatch, "2026-11-19")
    _livro(ranking, NOVEMBRO + OUTUBRO_CAL)
    html = logado.get("/t/campo/ranking").get_data(as_text=True)
    t = _texto(html)
    assert "Classificação do ciclo de novembro (20/10 a 19/11)" in t
    assert 'aria-label="Pódio do ciclo de novembro (20/10 a 19/11)"' in html
    assert '<span class="gc-rotulo">Ciclo</span>' in html
    opcoes = re.findall(r'<option value="(2026-\d\d)"[^>]*>([^<]+)</option>', html)
    assert opcoes == [("2026-11", "Ciclo de novembro (20/10 a 19/11)"), ("2026-10", "Ciclo de outubro (01/10 a 31/10)")]


def test_o_ciclo_corrente_vira_no_dia_20_e_nao_no_dia_1(ranking, logado, monkeypatch):
    """Com o ciclo de dezembro já publicado, o dia 19/11 ainda é novembro e o dia 20/11 já é dezembro."""
    _livro(ranking, DEZEMBRO + NOVEMBRO)
    _hoje(monkeypatch, "2026-11-19")
    assert re.search(r'<option value="2026-11" selected>', logado.get("/t/campo/ranking").get_data(as_text=True))
    _hoje(monkeypatch, "2026-11-20")
    assert re.search(r'<option value="2026-12" selected>', logado.get("/t/campo/ranking").get_data(as_text=True))
    _hoje(monkeypatch, "2026-12-01")
    assert re.search(r'<option value="2026-12" selected>', logado.get("/t/campo/ranking").get_data(as_text=True))


def test_antes_do_app_publicar_o_ciclo_novo_fica_o_mais_novo(ranking, logado, monkeypatch):
    """No dia 20, até a publicação dos :25, o livro ainda tem novembro e outubro: fica o mais novo, não some."""
    _livro(ranking, NOVEMBRO + OUTUBRO_CAL)
    _hoje(monkeypatch, "2026-11-20")
    assert re.search(r'<option value="2026-11" selected>', logado.get("/t/campo/ranking").get_data(as_text=True))


def test_os_dias_que_contam_nos_dois_ciclos_sao_ditos(ranking, logado, monkeypatch):
    """Só nesta virada (Levi, 19/11/2026): os dias 20 a 31/10 contam em outubro e em novembro. A tela diz pelas datas
    que o App publicou, sem data escrita no código."""
    _hoje(monkeypatch, "2026-11-19")
    _livro(ranking, NOVEMBRO + OUTUBRO_CAL)
    t = _texto(logado.get("/t/campo/ranking").get_data(as_text=True))
    assert "Os dias 20/10 a 31/10 contam no ciclo de outubro e também no de novembro" in t
    t = _texto(logado.get("/t/campo/ranking?mes=2026-10").get_data(as_text=True))
    assert "contam no ciclo de outubro e também" not in t
