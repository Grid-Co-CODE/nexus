"""O alto do prontuário da usina, a "usina ao lado", e o robô da Nexus IA (25/12/2026, Levi: "deixar o máximo resumido,
compacto, porém organizado"; "o que eu manteria aqui? Cliente e megawatt-pico"; dos cinco esboços, "gostei dessa versão
usina ao lado [...] Faltou só a legenda dizendo que aquilo era [...] de uma IA"; "poderia ser um robozinho que fica ali suspenso ao lado
inferior direito, que nem é na parte de Comando, Contratos")."""
from __future__ import annotations

import re
from pathlib import Path

from test_campo_responsaveis import tela  # noqa: F401  (tela é fixture)
from test_campo_visao import banco  # noqa: F401  (banco é fixture)

RAIZ = Path(__file__).resolve().parents[1] / "nexus"
CSS = RAIZ / "static"


def _alto(logado, url="/t/campo/usinas/1") -> str:
    html = logado.get(url).get_data(as_text=True)
    return html.split('class="pt-cab"', 1)[1].split('class="pu-painel"', 1)[0]


def test_o_alto_so_tem_cliente_e_potencia_e_as_pessoas_na_ordem_dele(tela, logado):
    cab = _alto(logado).split("</header>", 1)[0]
    assert "<div><dt>Cliente</dt><dd>Thopen</dd></div>" in cab                   # com a potência, "Thopen, 6,7 MWp"
    assert re.findall(r"<dt>([^<]+)</dt>", cab)[:3] == ["Cliente", "Responsável O&amp;M", "Gestor do contrato"]
    assert re.findall(r"<dt>([^<]+)</dt>", cab)[3:] in (["Técnicos"], ["Técnico"])
    assert re.search(r'class="pt-estado" title="[^"]+, pelo COS"><i class="pu-ponto pu-ponto--\w+"', cab)
    assert "Supervisor de Campo" not in cab


def test_os_botoes_criar_os_mes_e_mais_nesta_ordem(tela, logado):
    cab = _alto(logado).split("</header>", 1)[0]
    acoes = cab.split('class="pt-acoes"', 1)[1]
    assert acoes.index("pt-criar") < acoes.index("pt-mes") < acoes.index("pt-mais")
    mais = acoes.split("pt-mais", 1)[1]
    # comentários, relatório e dossiê ficam guardados no Mais, e a palavra "Conversa" saiu da tela
    assert mais.index("Comentários") < mais.index("Relatório em PDF") < mais.index("Dossiê para a IA")
    assert "Conversa" not in cab and "Comentários" not in acoes.split("pt-mais", 1)[0]


def test_o_dossie_no_mais_e_so_do_administrador(tela, logado):
    with logado.session_transaction() as s:
        s["admin"] = False
    cab = _alto(logado).split("</header>", 1)[0]
    assert "Comentários" in cab and "Dossiê para a IA" not in cab


def test_o_insights_e_um_bloco_so_com_os_ofensores_ja_na_pagina(tela, logado):
    """Os ofensores vêm do servidor, com a página: não esperam a IA; cada um leva ao cartão que o explica."""
    html = logado.get("/t/campo/usinas/1").get_data(as_text=True)
    ia = html.split('class="pt-ia"', 1)[1].split("</section>", 1)[0]
    assert "data-pu-diag-corpo" in ia and "data-pu-diag-dobra" in ia and 'class="pt-of"' in ia
    alvos = re.findall(r'data-pu-abre="([a-z]+)"', ia)
    assert alvos and all(f'id="pu-{a}"' in html for a in alvos), alvos
    for rot in ("Ocorrências", "Tarefas atrasadas"):
        assert rot in ia, rot


def test_a_legenda_diz_que_e_ia_e_o_que_fazer_vem_em_colunas(tela, logado):
    """A legenda (de quem é a leitura, e de quando) fica à vista, e não no passar do mouse; as três colunas ficam sempre no
    lugar, como num Kanban, inclusive a vazia."""
    ia = logado.get("/t/campo/usinas/1").get_data(as_text=True).split('class="pt-ia"', 1)[1].split("</section>", 1)[0]
    leg = ia.split('class="pt-ia-leg"', 1)[1].split("<h2", 1)[0]
    assert "Nexus IA Insights" in leg and "data-pu-diag-hora" in leg and "Recolher" in leg
    js = (CSS / "comando/diag-ia.js").read_text(encoding="utf-8")
    assert "'Feito por IA '" in js and "', com os números do Nexus'" in js and "pt-bl-vazio" in js
    css = (CSS / "comando.css").read_text(encoding="utf-8")
    assert re.search(r"\.pt-blocos\{[^}]*repeat\(3,minmax\(0,1fr\)\)", css)


def test_o_robo_no_lugar_da_caixa_embutida(tela, logado):
    html = logado.get("/t/campo/usinas/1").get_data(as_text=True)
    assert 'data-cia-url="/t/campo/usinas/1/ia?parcial=1&amp;chat=1"' in html and "comando/robo-ia.js" in html
    assert "data-pu-ia=" not in html and html.count("data-cia-painel") == 1
    logado.application.config["ANTHROPIC_API_KEY"] = "sk-ant-teste"       # sem chave, o menu não oferece o Pensar mais
    jan = logado.get("/t/campo/usinas/1/ia?parcial=1&chat=1").get_data(as_text=True)
    assert "<html" not in jan.lower() and 'data-ia-url="/t/campo/usinas/1/ia/perguntar"' in jan
    assert 'data-ia-lendo="Lendo o dossiê da usina"' in jan and "Pergunte sobre a Altair" in jan
    assert jan.count("data-ia-sugestao") == 3 and "Pensar mais" in jan and "Nova conversa" in jan
    # sem o `chat`, a rota segue dando a caixa solta (nenhuma tela a usa desde 25/12/2026; o Painel também é o robô)
    emb = logado.get("/t/campo/usinas/1/ia?parcial=1").get_data(as_text=True)
    assert 'class="ia ia--embutida"' in emb and "data-cia-menu" not in emb


def test_os_comentarios_abrem_no_campo_de_escrever(tela, logado):
    h = logado.get("/t/comando/conversa/usina/1/janela").get_data(as_text=True)
    assert 'data-pu-cv-aba="conversa"' in h and "Conversa" not in re.sub(r"<[^>]+>", " ", h)


def test_o_mes_fechado_tem_o_mesmo_alto(tela, logado):
    html = logado.get("/t/campo/usinas/1").get_data(as_text=True)
    outro = re.search(r'class="pt-mes-op" href="(/t/campo/usinas/1\?mes=\d{4}-\d{2})"', html)
    if outro:                                       # a bancada pode não ter mês fechado: o do vigente vale assim mesmo
        m = logado.get(outro.group(1)).get_data(as_text=True)
        assert 'class="pt-topo"' in m and 'class="pt-cab"' in m and 'class="pt-ia"' in m and "data-cia " not in m
        assert "data-pm-de></span>" in m                          # "Feito por IA" só quando o diagnóstico sai


def test_o_estilo_do_robo_mora_num_lugar_so():
    """O robô de Comando › Contratos e o do prontuário são o mesmo: o estilo saiu do contratos.css para o comando.css, que
    os dois carregam. Duas cópias divergiriam na primeira mudança."""
    com, con = ((CSS / f).read_text(encoding="utf-8") for f in ("comando.css", "contratos.css"))
    for c in (".cia-chama {", ".cia-janela {", ".cia-rolo {", ".cia-balao {"):
        assert c in com and not re.search(rf"^{re.escape(c)}", con, re.M), c
    # o botão "Baixar relatório de ..." quebra a linha dentro da janela, em vez de esticar a conversa
    assert re.search(r"\.cia-rolo \.ia-rel-oferta \{[^}]*white-space: normal", com)
    contratos = (RAIZ / "torres/comando/templates/comando/contratos.html").read_text(encoding="utf-8")
    assert "filename='comando.css'" in contratos
