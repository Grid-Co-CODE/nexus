"""O Histórico de solicitações pelo caminho do Histórico de OS (Levi, 25/11/2026: "faz na parte do histórico ter o mesmo
caminho. E aí vai ter acesso ao histórico de solicitação, que eu acho que tá meio escondido para os supervisores"; as
colunas: "quem criou [...] qual foi o ativo, qual é a descrição, quando foi que foi solicitado, qual foi a OS gerada, quando
a OS foi criada"). O Fracttal e a lista central de OS são falsos; nomes e números inventados."""
import re
from types import SimpleNamespace

from test_oscreator_solic_pcm import NEGA, WEB, _dados, cli, lancador, rs  # noqa: F401  (cli é fixture)


def test_o_historico_de_os_leva_as_solicitacoes_e_volta():
    h = (WEB / "templates" / "historico.html").read_text(encoding="utf-8")
    seg = h.split('<div class="fl-seg" role="group" aria-label="Visão">', 1)[1].split("</div>", 1)[0]
    assert '<a href="/os/solicitacao/historico"' in seg and ">Solicitações</a>" in seg
    # o Início: o atalho no cartão do Histórico de OS
    card = next(c for c in lancador.CONSULTA if c["chave"] == "hist")
    assert {"rotulo": "Solicitações", "href": "/os/solicitacao/historico"} in card["portas"]


def test_a_pagina_das_solicitacoes_tem_a_barra_de_volta_e_as_colunas(cli, monkeypatch):
    import os_central
    criada = SimpleNamespace(data="2026-10-13T14:30:00")                     # em UTC, como o Fracttal grava
    monkeypatch.setattr(os_central, "atual", lambda: SimpleNamespace(por_id={14002: criada}, por_folio={}))
    # aberta a todos (a Área do Solicitante): quem não é do PCM também entra
    h = cli.get("/os/solicitacao/historico", environ_overrides={rs.AREA_PCM: NEGA}).get_data(as_text=True)
    barra = h.split('<div class="fl-seg spc-hist-visoes"', 1)[1].split("</div>", 1)[0]
    assert re.findall(r">([^<>]+)</a>", barra) == ["Histórico Geral", "Atribuídas a mim", "Visão COS", "Solicitações"]
    assert '<a class="on" href="/os/solicitacao/historico" aria-current="page">Solicitações</a>' in barra
    assert 'href="/os/historico?modo=criadas"' in barra
    cab = re.findall(r"<th[^>]*>([^<]+)</th>", h.split('id="hs_tab" data-paginas>', 1)[1].split("</thead>", 1)[0])
    assert cab == ["Nº", "Criado por", "Cliente", "Usina", "Ativo", "Descrição", "Solicitada em", "Status", "OS gerada",
                   "OS criada em"]
    linhas = {l["id"]: l for l in _dados(h, "hs_dados")["linhas"]}
    # a OS 777 (id 14002) da lista central: criada às 11:30 de Brasília; sem OS, sem a data
    assert linhas[5002]["os_folio"] == 777 and linhas[5002]["os_criada"] == "13/10/2026 11:30"
    assert linhas[5001]["os_criada"] == ""
    assert {l["id"]: l["os_criada"] for l in cli.get("/os/api/solic/historico").get_json()["linhas"]}[5002] == "13/10/2026 11:30"
    js = (WEB / "static" / "solic_hist.js").read_text(encoding="utf-8")
    assert "d.os_criada" in js and 'colspan="10"' in js and "'OS criada em'" in js and "esc(d.criado_por || '—')" in js


def test_sem_a_lista_central_a_coluna_fica_vazia_e_a_pagina_abre(cli, monkeypatch):
    import os_central

    def fora():
        raise RuntimeError("a lista central não respondeu")
    monkeypatch.setattr(os_central, "atual", fora)
    h = cli.get("/os/solicitacao/historico")
    assert h.status_code == 200
    assert all(l["os_criada"] == "" for l in _dados(h.get_data(as_text=True), "hs_dados")["linhas"])


def test_o_ativo_e_a_usina_vem_resumidos_e_as_colunas_centralizadas(cli):
    """Levi, 25/11/2026: "Não precisa do ativo por extenso [...] Quando for o inversor, vai ser inversor X. Quando for track,
    vai ser track X. Não precisa do fabricante. E quando for usina, vai ser o nome da usina. Sem estado, sem endereço"; "Quero
    todas as colunas centralizadas, exceto usina. E descrição"."""
    from os_web import solic_web as sw
    assert sw.ativo_resumido("Inversor 1.1 Marca Teste { TST-INV11 }") == "Inversor 1.1"
    assert sw.ativo_resumido("Tracker 08.106 Fabricante Teste Bi-motor { TST-TRK }") == "Tracker 08.106"
    assert sw.ativo_resumido("Estrutura Trackers 1") == "Tracker 1"
    # o ativo que é a própria usina: o nome dela, sem o cliente, o estado e o endereço
    assert sw.ativo_resumido("Cliente X - Usina Teste 1 - SP, Rua de Teste, 100 { TST-USI }") == "Usina Teste 1"
    # o formato do ar (lido em 25/11/2026): o endereço colado na UF, sem vírgula, às vezes com espaço dobrado no nome
    assert sw.ativo_resumido("Cliente X - Usina Teste 2 - RN RN-000, Zona Rural Cidade Teste { TST-USI2 }") == "Usina Teste 2"
    assert sw.ativo_resumido("Cliente X - Usina  Teste 3 - PA  Cidade Teste  Estado Teste") == "Usina Teste 3"
    assert sw.ativo_resumido("Cliente X - Usina Teste 4 e 5 - AL FZ. Teste, S/N") == "Usina Teste 4 e 5"
    assert sw.ativo_resumido("Estrutura Trackers Zona Rural, s/n Cidade Teste") == "Tracker"
    assert sw.ativo_resumido("Estrutura Trackers Bairro Teste, Cidade Teste - UF, 00000-000") == "Tracker"
    assert sw.ativo_resumido("Tracker 10.100 Fabricante Teste - 2x(1Px56)") == "Tracker 10.100"
    assert sw.ativo_resumido("Disjuntor do Transformador (P.E.) 27") == "Disjuntor do Transformador (P.E.) 27"
    assert sw.ativo_resumido("") == "—" and sw.ativo_resumido(None) == "—"                 # sem ativo: o traço
    linhas = {l["id"]: l for l in cli.get("/os/api/solic/historico").get_json()["linhas"]}
    assert linhas[5001]["ativo_resumo"] == "Inversor 1.1" and linhas[5002]["ativo_resumo"] == "Tracker 1"
    assert linhas[5001]["usina_curta"] == "Usina Teste 1"
    assert linhas[5001]["ativo"].startswith("Inversor 1.1 Marca Teste")          # o nome inteiro segue no título e na busca
    js = (WEB / "static" / "solic_hist.js").read_text(encoding="utf-8")
    assert "esc(d.ativo_resumo || d.ativo || '—')" in js and "esc(d.usina_curta || d.usina)" in js
    assert 'class="k-usina"' in js and 'title="\' + esc(d.ativo) + \'"' in js
    css = (WEB / "static" / "solic_pcm.css").read_text(encoding="utf-8")
    assert "text-align:center" in re.search(r"\n\.lp-t td\{[^}]*\}", (WEB / "static" / "os.css").read_text(encoding="utf-8")).group(0)
    assert ".lp-t--solic td.k-usina,.lp-t--solic td.k-descricao{text-align:left}" in css
