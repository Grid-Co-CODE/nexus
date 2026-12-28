"""Quem prende a memória já liberada do worker, no Raio-X (27/12/2026)."""
import pytest

from nexus.casca import raio_x as R

PRESAS = {"quando": "2026-12-27T07:32:00", "total_mb": 3000, "tocadas_mb": 2100, "parcial": False, "cpu_s": 20.0,
          "variaveis": [
              {"nome": "app._a", "objetos": 10, "dado_mb": 200.0, "paginas_mb": 210.0, "so_dela_mb": 205.0, "ao_menos": False},
              {"nome": "app._b", "objetos": 9000, "dado_mb": 70.0, "paginas_mb": 700.0, "so_dela_mb": 640.4, "ao_menos": False},
              {"nome": "app._c", "objetos": 5, "dado_mb": 9.0, "paginas_mb": 9.0, "so_dela_mb": 2.0, "ao_menos": False}],
          "fora": {"objetos": 800, "dado_mb": 50.0, "paginas_mb": 400.0, "so_dela_mb": 300.0,
                   "quem": [{"nome": "_falhas_recalcular: trk", "mb": 41.6}]}}


def _rel(**k):
    return {"quando": "2026-12-27T07:40:00", "rss_mb": 3000, "swap_mb": 0, "parcial": False, "historico": [], "soma_mb": 900,
            "variaveis": 9, "caches": [{"nome": "app._x", "mb": 150.4, "itens": 7}], **k}


def test_a_que_mais_prende_vem_primeiro_e_nada_fica_negativo():
    p = R._resumir(_rel(presas=PRESAS))["presas"]
    assert [(v["nome"], v["prende_mb"]) for v in p["linhas"]] == [
        ("app._b", 570.4), ("Funções em execução", 250.0), ("app._a", 5.0), ("app._c", 0)]
    assert p["sem_dono_mb"] == 900 and p["quando"] == "07:32"
    assert (p["de_uma_mb"], p["divididas_mb"], p["cpu_s"]) == (1147, 953, 20)     # 205 + 640,4 + 2 + 300 de 2.100


@pytest.mark.parametrize("presas", [None, {}, {"variaveis": []}, "x"])
def test_o_relatorio_sem_a_medida_abre_como_antes(presas):
    assert R._resumir(_rel(presas=presas))["presas"] is None and R._resumir(_rel())["presas"] is None


def test_a_tela_mostra_quem_prende(app, logado, monkeypatch):
    monkeypatch.setattr(R, "_processador", lambda janela_s=1.0: {"pct": 10, "nucleos": 4, "carga": None})
    monkeypatch.setattr(R, "_memoria_por_programa", lambda prazo_s=R.PRAZO_MEMORIA_S: None)
    monkeypatch.setattr(R, "_web_plataforma", lambda *a, **k: None)

    def abre(rel):
        monkeypatch.setattr(R, "_worker_plataforma", lambda *a, **k: R._resumir(rel))
        return " ".join(logado.get("/t/base/raio-x").get_data(as_text=True).split())
    h = abre(_rel(presas=PRESAS))
    assert "Quem prende a memória já liberada" in h and "900 MB estão sem dono" in h and "570 MB" in h and "9.000" in h
    assert "_falhas_recalcular: trk (42 MB)." in h
    assert "Medida incompleta: parou no limite" in abre(_rel(presas=dict(PRESAS, parcial=True)))
    assert "Quem prende" not in abre(_rel())


ALOCADOR = {"residente_mb": 2800.0, "com_dono_mb": 1500.0, "sem_dono_mb": 900.0, "vazias_mb": 400.0, "dado_sem_dono_mb": 310.0,
            "grupos": [{"nome": "sem tipo, até 1 KB", "pedacos": 410000, "dado_mb": 210.0, "prende_mb": 777.0},
                       {"nome": "str", "pedacos": 90000, "dado_mb": 12.0, "prende_mb": 31.0}], "perdidos_mb": 0.2, "parcial": False,
            "cpu_s": 7.4}


def test_as_partes_do_alocador_somam_o_que_o_worker_ocupa():
    a = R._resumir(_rel(presas=dict(PRESAS, alocador=ALOCADOR)))["presas"]["alocador"]
    assert sum(p["mb"] for p in a["partes"]) == 3000 and a["partes"][-1]["mb"] == 200


def test_as_partes_nunca_passam_do_que_o_worker_ocupa():
    errado = dict(ALOCADOR, residente_mb=6900.0, vazias_mb=4500.0)      # como veio do servidor em 27/12, às 22:59
    a = R._resumir(_rel(presas=dict(PRESAS, alocador=errado)))["presas"]["alocador"]
    assert [p["mb"] for p in a["partes"]] == [1500.0, 900.0, 600.0]


def test_a_tela_mostra_para_onde_vai_a_memoria(app, logado, monkeypatch):
    monkeypatch.setattr(R, "_processador", lambda janela_s=1.0: {"pct": 10, "nucleos": 4, "carga": None})
    monkeypatch.setattr(R, "_memoria_por_programa", lambda prazo_s=R.PRAZO_MEMORIA_S: None)
    monkeypatch.setattr(R, "_web_plataforma", lambda *a, **k: None)

    def abre(alocador):
        monkeypatch.setattr(R, "_worker_plataforma", lambda *a, **k: R._resumir(_rel(presas=dict(PRESAS, alocador=alocador))))
        return " ".join(logado.get("/t/base/raio-x").get_data(as_text=True).split())
    h = abre(ALOCADOR)
    assert "Para onde vai a memória" in h and "777 MB" in h and "410.000" in h and "ficaram de fora" not in h
    assert "1147 MB são de uma variável só e 953 MB são divididas entre várias" in h and "usou 27 s de processador" in h
    assert "12 MB mudaram durante a leitura" in abre(dict(ALOCADOR, perdidos_mb=12.0))
    assert "Leitura incompleta" in abre(dict(ALOCADOR, parcial=True))
    for antes in (None, {}, "x"):
        assert "Para onde vai a memória" not in abre(antes)
