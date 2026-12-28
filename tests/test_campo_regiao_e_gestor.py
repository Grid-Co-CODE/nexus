"""As Rondas e a APR e PT por região de campo e por gestor de contrato (a estrutura de O&M de 10/2026; Levi, 08/10: "pode
adaptar, deixa as vagas preparadas"): os filtros, o CSV, o detalhe e o aviso da estrutura não publicada. Os cartões por
região e por gestor eram da Central de atenção, que saiu do menu em 22/12/2026. Banco falso (o mesmo de
test_campo_visao.py): a SP Norte 01 (Altair e Brodowski 1) é da Sudeste 03 (supervisora de campo 92) e a SC Oeste 01
(Coração 1) da Sul 01, com a vaga aberta; as usinas da SP são do gestor Beltrano Supervisor e a Coração 1 do Ciclano
Chefe; as duas PT esperando são da SP Norte 01."""
import re
import shutil
import subprocess

import pytest
from test_campo_visao import EQUIPES, REGIOES, USINAS, _MOB, _aba, banco  # noqa: F401  (banco é fixture)

from nexus.campo import visao


def _tabela(html):
    """A lista: a página leva também o nome de todas as usinas, para a busca (03/11/2026)."""
    return html.split('<section class="rd-lista"', 1)[1].split("</section>", 1)[0]


def test_linha_sem_regiao_e_sem_gestor_acha_as_linhas_em_rondas(banco, logado):
    # uma equipe de fora da estrutura de campo, numa usina sem gestor de contrato: a linha conta como "Sem região de
    # campo" e "Sem gestor de contrato" (`_do_papel`), e o filtro de Rondas acha (a Central saiu dessa régua em 19/10/2026)
    _aba(banco, "cadastro_nexus", "usinas", USINAS + [
        {"usina_id": 6, "nome": "Órfã", "codigo": "THPN-ORF100", "status": "OPERAÇÃO", "equipe_id": 30,
         "data_mobilizacao": _MOB, "uf": "MS", "cidade": "Órfã", "cliente_id": 1, "cluster": "MS Leste"}])
    _aba(banco, "cadastro_nexus", "equipes", EQUIPES + [{"equipe_id": 30, "nome": "MS Leste 01"}])
    visao.limpar()
    html = _tabela(logado.get("/t/campo/rondas?aba=sem&cob=nunca&regiao_campo=Sem+região+de+campo").get_data(as_text=True))
    assert "Órfã" in html and "Coração 1" not in html
    html = _tabela(logado.get("/t/campo/rondas?aba=sem&cob=nunca&gestor=Sem+gestor+de+contrato").get_data(as_text=True))
    assert "Órfã" in html and "Coração 1" not in html
def test_estrutura_nao_publicada_avisa_e_nao_quebra(banco, logado):
    """Até a 1ª publicação do cadastro com a aba `regioes_campo`, o banco não tem a estrutura: a tela diz, tudo fica em
    "Sem região de campo" e o filtro de gestor (que já está no banco, pela usina) continua valendo."""
    _aba(banco, "cadastro_nexus", "regioes_campo", [])
    visao.limpar()
    for url in ("/t/hseq/apr-pt", "/t/campo/rondas", "/t/campo/rondas?aba=painel"):
        html = logado.get(url).get_data(as_text=True)
        assert "Estrutura de campo ainda não publicada" in html, url
    assert "Altair" in logado.get("/t/campo/rondas?aba=registros&gestor=Beltrano+Supervisor").get_data(as_text=True)
    # com a estrutura no banco, o aviso some
    _aba(banco, "cadastro_nexus", "regioes_campo", REGIOES)
    visao.limpar()
    assert "Estrutura de campo ainda não publicada" not in logado.get("/t/hseq/apr-pt").get_data(as_text=True)


def test_rondas_filtram_por_regiao_de_campo_e_por_gestor_e_o_csv_leva_os_dois(banco, logado):
    html = logado.get("/t/campo/rondas?aba=registros").get_data(as_text=True)
    # no botão Filtros
    assert 'name="regiao_campo"' in html and 'name="gestor"' in html and 'name="supervisor"' not in html
    assert '<option value="Sudeste 03">Sudeste 03 · Supervisora Campo</option>' in html
    assert "Coração 1" in logado.get("/t/campo/rondas?aba=sem&cob=nunca&regiao_campo=Sul+01").get_data(as_text=True)
    assert "data-rd-vazio><b>Nenhuma ronda encontrada" in logado.get("/t/campo/rondas?aba=registros&regiao_campo=Sul+01").get_data(as_text=True)
    so_b = logado.get("/t/campo/rondas?aba=registros&gestor=Beltrano+Supervisor").get_data(as_text=True)
    assert "Altair" in so_b and '<option value="Beltrano Supervisor" selected>' in so_b
    assert "Coração 1" not in _tabela(logado.get("/t/campo/rondas?aba=sem&cob=nunca&gestor=Beltrano+Supervisor").get_data(as_text=True))
    # o CSV leva a região de campo, o supervisor de campo e o gestor no FIM (as colunas de antes no mesmo lugar)
    csv = logado.get("/t/campo/rondas?aba=registros&csv=1").get_data(as_text=True)
    cab = csv.splitlines()[0].lstrip("﻿").split(";")
    assert cab[:2] == ["Data", "Técnico"] and cab[-3:] == ["Região de campo", "Supervisor de campo", "Gestor de contrato"]
    assert ";Sudeste 03;Supervisora Campo;Beltrano Supervisor" in csv


def test_detalhe_da_pt_e_historico_da_usina_dizem_regiao_e_gestor(banco, logado):
    html = logado.get("/t/hseq/apr-pt?modo=tabela").get_data(as_text=True)
    assert "<dt>Região de campo</dt><dd>Sudeste 03 · Supervisor de Campo: Supervisora Campo</dd>" in html
    assert "<dt>Gestor de contrato</dt><dd>Beltrano Supervisor</dd>" in html and "· supervisor " not in html
    hist = logado.get("/t/campo/rondas/usina/1").get_data(as_text=True)
    assert ("região de campo Sudeste 03 (Supervisor de Campo: Supervisora Campo) · gestor de contrato Beltrano "
            "Supervisor") in hist


def test_ordens_imagens_e_ranking_sairam_do_menu_e_o_endereco_leva_a_visao(logado):
    """Levi, 08/10: "ordens de serviço e imagens da ronda e ranking são redundantes". O /ranking voltou em 13/10/2026 com
    OUTRA tela, o Ranking de pontos (o placar do ciclo do App; tests/test_campo_ranking_pontos.py): a comparação por
    região e equipe que saiu em 08/10 não voltou."""
    from nexus.torres import descobrir_torres
    campo = next(t for t in descobrir_torres() if t.id == "campo")
    assert not {"os", "imagens"} & {t.id for t in campo.telas}
    menu = logado.get("/t/campo/rondas?aba=registros").get_data(as_text=True)
    assert "Ordens de serviço" not in menu and "Imagens da ronda" not in menu and ">Ranking<" not in menu
    for tela in ("os", "imagens"):
        r = logado.get(f"/t/campo/{tela}")
        assert r.status_code == 302 and r.headers["Location"].endswith("/t/campo/responsaveis"), tela
    assert not hasattr(visao, "ranking")


def test_historico_de_pt_continua_so_em_tabela(banco, logado):
    html = logado.get("/t/hseq/apr-pt?aba=historico&modo=regioes").get_data(as_text=True)
    assert "<th>Situação</th>" in html and "<b>Sudeste 03</b>" not in html


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
@pytest.mark.parametrize("url", ["/t/hseq/apr-pt", "/t/hseq/apr-pt?aba=historico"])
def test_scripts_da_pt_sao_javascript_valido(banco, logado, tmp_path, url):
    html = logado.get(url).get_data(as_text=True)
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    assert scripts
    arq = tmp_path / "pagina.js"
    arq.write_text("\n;\n".join(scripts), encoding="utf-8")
    r = subprocess.run(["node", "--check", str(arq)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
