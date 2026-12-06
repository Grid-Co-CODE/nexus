"""O esquema da OS pelo link do terceiro (06/12/2026): o livro dos eventos da OS (`nexus_sso_osg`) e as colunas novas da
APR, do EPI e do diário. O banco de hoje não tem nada disso: a leitura cria a aba vazia e os tipos que faltam, e o
gravador grava na primeira mudança. Banco falso; pessoas, empresas e usinas fictícias."""
import pytest

from nexus.cadastro.cifra import Cofre
from nexus.dados import catalogo
from nexus.sso import gravacao as G
from nexus.sso import leitura
from nexus.sso import tabelas as T
from nexus.zeladoria.gravacao import Recusa
from tests.test_sso_api import CHAVE, banco, sso  # noqa: F401 — as fixtures do SSO

SISTEMA = {"email": "nexus", "status": "aprovado"}


def _evento(**mais):
    return {"os_link": "15872", "data": "2026-12-07", "evento": "justificativa", "motivo": "chuva",
            "texto": "Chuva forte desde cedo", "por": "hmac-de-teste", **mais}


def _g(app):
    with app.app_context():                                               # a 1ª carga lê o banco pelo app
        return G.do_app(app.config)


def _inserir(g, aba, linha):
    return g.aplicar([{"op": "insert", "aba": aba, "linhas": [linha], "filtros": []}], SISTEMA, g.estado["versao"],
                     interno=True)


def test_banco_sem_o_livro_osg_carrega_com_a_aba_vazia(banco):
    assert not [k for k in banco.abas if k[0] == T.LIVRO_OSG]            # o banco de hoje: o livro não existe
    est = leitura.ler_banco("http://pg.falso", banco, Cofre(CHAVE))
    assert est["abas"][T.ABA_OSG] == []
    assert est["tipos"][T.ABA_OSG]["evento"] == "text"
    assert est["tipos"][T.ABA_OSG]["data"] == "date"
    assert est["chaves"][T.ABA_OSG] == "id"


def test_colunas_novas_entram_nos_tipos(banco):
    est = leitura.ler_banco("http://pg.falso", banco, Cofre(CHAVE))
    assert est["tipos"]["apr_submissoes"]["os_link"] == "text"
    assert est["tipos"]["apr_submissoes"]["aberta_em"] == "timestamp with time zone"
    assert est["tipos"]["epi_submissoes"]["os_link"] == "text"
    assert est["tipos"]["diario_registros"]["avanco_pct"] == "integer"
    assert est["tipos"]["diario_registros"]["fotos_datas"] == "jsonb"


def test_evento_grava_e_volta_com_a_cifra_certa(sso, banco):
    g = _g(sso)
    _inserir(g, T.ABA_OSG, _evento())
    g.persistir()
    bruto = banco.linhas(T.LIVRO_OSG, T.ABA_OSG)
    assert len(bruto) == 1
    b = bruto[0]
    assert (b["os_link"], b["evento"], b["motivo"], str(b["data"])[:10]) == ("15872", "justificativa", "chuva",
                                                                             "2026-12-07")
    assert Cofre.eh_cifrado(b["texto"]) and Cofre.eh_cifrado(b["por"])
    est = leitura.ler_banco("http://pg.falso", banco, Cofre(CHAVE))
    volta = est["abas"][T.ABA_OSG][0]
    assert (volta["texto"], volta["por"]) == ("Chuva forte desde cedo", "hmac-de-teste")
    assert volta["id"] and volta["criado_em"]                                  # os padrões


@pytest.mark.parametrize("mudanca", [{"evento": "outra"}, {"motivo": "sol"}, {"os_link": None}])
def test_evento_fora_da_lista_ou_sem_obrigatoria_e_recusado(sso, mudanca):
    g = _g(sso)
    with pytest.raises(Recusa):
        _inserir(g, T.ABA_OSG, _evento(**mudanca))


def test_os_link_em_claro_e_numero_os_cifrado(sso, banco):
    g = _g(sso)
    _inserir(g, "apr_submissoes", {"id": "99999999-9999-4999-8999-999999999990", "usina": "Usina Teste",
                                   "numero_os": "15872", "os_link": "15872", "data_liberacao": "2026-12-07",
                                   "empresa_contratada": "Empresa Y", "responsavel": "Fulano",
                                   "descricao_tarefa": "Roçagem", "aberta_em": "2026-12-07T07:10:00-03:00"})
    g.persistir()
    nova = next(l for l in banco.linhas(T.LIVRO_APR, "apr_submissoes") if l.get("os_link"))
    assert nova["os_link"] == "15872"
    assert Cofre.eh_cifrado(nova["numero_os"])


def test_o_livro_osg_esta_no_catalogo_e_so_cresce():
    nomes = {lv.nome: lv for lv in catalogo.LIVROS}
    assert T.LIVRO_OSG in nomes
    assert T.ABA_OSG in nomes[T.LIVRO_OSG].abas and "atualizacao" in nomes[T.LIVRO_OSG].abas
    assert nomes[T.LIVRO_OSG].so_cresce == (T.ABA_OSG,)
