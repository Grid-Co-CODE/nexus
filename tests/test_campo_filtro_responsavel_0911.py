"""O Responsável UFV que entrou abre as Rondas (e a Central de atenção, até ela sair do
menu em 22/12/2026) nas usinas dele (Levi, 09/11/2026, pelo Scrum master:
"Se o usuário do nexus for algum responsável por usina sempre que ele for acessar essas telas serão filtradas no nome
dele"), como a Visão do responsável, a Aprovação e as Ocorrências já faziam. O filtro continua trocável ("*" = todos) e
quem não é responsável de usina abre em todas. Nomes inventados."""
import re

from test_campo_responsaveis import _responsavel, banco, tela  # noqa: F401  (fixtures)

BELTRANO = "Beltrano Supervisor"


def _escolhido(html: str, nome: str) -> bool:
    """O responsável está escolhido no filtro da tela (a opção marcada)."""
    return re.search(rf'<option value="{re.escape(nome)}"\s+selected>', html) is not None


def test_as_rondas_abrem_no_responsavel_que_entrou(tela, cliente):
    c = _responsavel(cliente)
    assert _escolhido(c.get("/t/campo/rondas?aba=registros").get_data(as_text=True), BELTRANO)
    assert not _escolhido(c.get("/t/campo/rondas?aba=registros&responsavel=*").get_data(as_text=True), BELTRANO)


def test_quem_nao_e_responsavel_abre_em_todas(tela, logado):
    """O administrador (sem ficha de responsável de usina) e o coordenador abrem as Rondas em todas."""
    assert not _escolhido(logado.get("/t/campo/rondas?aba=registros").get_data(as_text=True), BELTRANO)
