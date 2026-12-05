"""O livro nexus_etm_casos: os eventos do caso de ETM de cada usina (Levi, 03/12/2026)."""
from datetime import datetime, timezone

import pytest

from test_engenharia_etm import banco  # noqa: F401
from nexus.dados import catalogo, explica
from nexus.performance.etm import livro as L

QUEM = {"nome": "Pessoa A", "email": "pessoa.a@exemplo.com", "hmac": "h-a"}


def test_livro_e_fato_registrados_antes_da_gravacao():
    lv = catalogo.LIVRO_POR_NOME["nexus_etm_casos"]
    # a dim_diagnostico_caso_etm (05/12/2026): o catálogo dos diagnósticos do caso, no mesmo livro (test_..._diagnosticos)
    assert lv.abas == ("fato_caso_etm_evento", "dim_diagnostico_caso_etm") and lv.so_cresce
    f = next(f for f in catalogo.FATOS if f.livro == "nexus_etm_casos · fato_caso_etm_evento")
    assert f.tipo == "sem_medida" and f.chave == ("id",) and f.grao.startswith("1 linha = 1 evento")
    assert f.id in explica.RESUMO and f.id in explica.PARA_QUE


def test_caso_id_e_um_por_usina_para_sempre():
    assert L.caso_id_da_usina(42) == L.caso_id_da_usina(42) != L.caso_id_da_usina(43)


def test_evento_nao_leva_texto_em_claro(banco):
    from nexus.engenharia import acompanhamento as AC
    e = L.novo_evento(AC._cofre(), usina_id=42, usina_ligada_por="de-para do Fracttal", ciclo=1, evento="comentario",
                      origem="pessoa", quem=QUEM, texto="o piranômetro está sujo")
    linha = " ".join(str(v) for v in e.values())
    assert "piranômetro" not in linha and "Pessoa A" not in linha and "exemplo.com" not in linha
    assert e["pessoa_hmac"] == "h-a" and L.abrir(AC._cofre(), e)["texto"] == "o piranômetro está sujo"
    assert set(e) == set(L.CAB)


def test_data_id_no_dia_de_brasilia(banco):
    from nexus.engenharia import acompanhamento as AC
    quando = datetime(2026, 12, 4, 1, 30, tzinfo=timezone.utc)      # 22:30 de 03/12 em Brasília
    e = L.novo_evento(AC._cofre(), usina_id=42, usina_ligada_por="x", ciclo=1, evento="resolvido", origem="pessoa",
                      quem=QUEM, texto="ok", quando=quando)
    assert e["data_id"] == 20261203 and e["registrado_em"] == "2026-12-04T01:30:00Z"


def test_evento_fora_do_dominio_recusa(banco):
    from nexus.engenharia import acompanhamento as AC
    with pytest.raises(ValueError):
        L.novo_evento(AC._cofre(), usina_id=42, usina_ligada_por="x", ciclo=1, evento="aberto_por_os",
                      origem="pessoa", quem=QUEM)


def test_gravar_acrescenta_e_rele(banco):
    from nexus.engenharia import acompanhamento as AC

    def faz(antes):
        assert antes == []
        return [L.novo_evento(AC._cofre(), usina_id=42, usina_ligada_por="x", ciclo=1, evento="apontado",
                              origem="pessoa", quem=QUEM, texto="lê zero")]
    gravadas = L.gravar_com(faz)
    assert [e["evento"] for e in L.ler(forcar=True)["eventos"]] == ["apontado"] and len(gravadas) == 1
    L.gravar_com(lambda antes: [dict(antes[0], id="outro")])
    assert len(L.ler(forcar=True)["eventos"]) == 2
