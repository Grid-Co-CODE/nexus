"""O Nexus devolve a memória ao sistema (Desempenho, 03/12/2026).

O caso: o Raio-X das 01:39 de 03/12/2026 mostrou o Nexus com 3.154 MB e 771 MB no swap (dias antes, ~900 MB), e as
variáveis que ele mede por dentro somavam ~850 MB: o resto era memória que o Python solta e não devolve. O Nexus não
tinha nenhum dos três ajustes que o worker da plataforma já tinha (auditoria do worker de 02/11/2026, achado 8; a válvula
de 02/12): o alocador da glibc no lugar do pymalloc (`PYTHONMALLOC=malloc`, que guarda os objetos pequenos em blocos de
1 MiB que só voltam ao sistema 100% vazios), o limite de arenas da glibc e o `malloc_trim` periódico. A libc aqui é de
mentira."""
import pathlib
import sys

import pytest

import servir
from nexus.casca import alocador, memoria_nexus


def _exec():
    feitas = []
    return feitas, lambda exe, argv: feitas.append((exe, list(argv)))


def test_no_linux_o_nexus_se_reinicia_com_o_malloc_da_glibc():
    env, (feitas, executar) = {}, _exec()
    assert servir._alocador_do_sistema(environ=env, plataforma="linux", executar=executar) is True
    assert env["PYTHONMALLOC"] == "malloc" and len(feitas) == 1 and feitas[0][0] == sys.executable


@pytest.mark.parametrize("env, plataforma", [({"PYTHONMALLOC": "malloc"}, "linux"), ({}, "win32"),
                                             ({"NEXUS_PYMALLOC": "1"}, "linux")])
def test_ja_reiniciado_fora_do_linux_e_com_a_volta_nada_muda(env, plataforma):
    feitas, executar = _exec()
    antes = dict(env)
    assert servir._alocador_do_sistema(environ=env, plataforma=plataforma, executar=executar) is False
    assert feitas == [] and env == antes


def test_o_exec_vem_antes_do_import_pesado_e_so_quando_e_o_programa():
    """No meio do arquivo, o exec carregaria o Nexus inteiro duas vezes; e num import (os testes) nada acontece."""
    src = pathlib.Path(servir.__file__).read_text(encoding="utf-8")
    chamada = src.index("    _alocador_do_sistema()")
    assert chamada < src.index("from nexus import create_app")
    assert 'if __name__ == "__main__":' in src[chamada - 60:chamada]


class _Libc:
    def __init__(self):
        self.chamadas = []

    def mallopt(self, opcao, valor):
        self.chamadas.append(("mallopt", opcao, valor))
        return 1

    def malloc_trim(self, pad):
        self.chamadas.append(("malloc_trim", pad))
        return 1


def test_limita_as_arenas_e_devolve_a_memoria(monkeypatch):
    libc = _Libc()
    monkeypatch.setattr(alocador, "_libc", lambda: libc)
    assert alocador.limita_arenas() is True
    alocador.devolve_memoria()
    assert libc.chamadas == [("mallopt", alocador.M_ARENA_MAX, 2), ("malloc_trim", 0)]


def test_sem_a_libc_nada_quebra(monkeypatch):
    monkeypatch.setattr(alocador, "_libc", lambda: None)
    assert alocador.limita_arenas() is False
    alocador.devolve_memoria()


def test_a_libc_que_falha_nao_derruba(monkeypatch):
    class _Quebrada:
        def mallopt(self, *a):
            raise OSError("x")

        def malloc_trim(self, *a):
            raise OSError("x")
    monkeypatch.setattr(alocador, "_libc", lambda: _Quebrada())
    assert alocador.limita_arenas() is False
    alocador.devolve_memoria()


def test_fora_do_linux_nao_ha_libc(monkeypatch):
    monkeypatch.setattr(alocador.sys, "platform", "win32")
    monkeypatch.setattr(alocador.ctypes, "CDLL", lambda nome: _Libc())     # mesmo com uma libc à mão, fora do Linux não
    alocador._LIBC.clear()
    assert alocador._libc() is None
    monkeypatch.setattr(alocador.sys, "platform", "linux")
    assert isinstance(alocador._libc(), _Libc)
    alocador._LIBC.clear()


class _Para(BaseException):
    pass


def test_o_laco_da_memoria_devolve_antes_de_medir(monkeypatch):
    # até 25/12/2026 media antes, e o "já liberado" do Raio-X somava os 10 min que o trim ainda ia devolver
    ordem, voltas = [], {"n": 0}

    def dormir(_s):
        voltas["n"] += 1
        if voltas["n"] > 1:              # a 1ª espera é a do boot; a 2ª fecha a 1ª volta
            raise _Para()
    monkeypatch.setattr(memoria_nexus.time, "sleep", dormir)
    monkeypatch.setattr(memoria_nexus, "medir_e_anotar", lambda app, devolvido=None: ordem.append("medir"))
    monkeypatch.setattr(alocador, "devolve_memoria", lambda: ordem.append("devolver"))
    monkeypatch.setattr(memoria_nexus.threading, "Thread", lambda target, **k: type("T", (), {"start": lambda s: target()})())

    class _App:
        extensions = {}
    with pytest.raises(_Para):
        memoria_nexus.ligar(_App())
    assert ordem == ["devolver", "medir"]


def test_a_medida_que_quebra_ainda_devolve(monkeypatch):
    ordem, voltas = [], {"n": 0}

    def dormir(_s):
        voltas["n"] += 1
        if voltas["n"] > 1:              # a 1ª espera é a do boot; a 2ª fecha a 1ª volta
            raise _Para()

    def quebra(app):
        raise RuntimeError("medida")
    monkeypatch.setattr(memoria_nexus.time, "sleep", dormir)
    monkeypatch.setattr(memoria_nexus, "medir_e_anotar", quebra)
    monkeypatch.setattr(alocador, "devolve_memoria", lambda: ordem.append("devolver"))
    monkeypatch.setattr(memoria_nexus.threading, "Thread", lambda target, **k: type("T", (), {"start": lambda s: target()})())

    class _App:
        extensions = {}
    with pytest.raises(_Para):
        memoria_nexus.ligar(_App())
    assert ordem == ["devolver"]


def test_o_servir_limita_as_arenas_antes_das_threads():
    src = pathlib.Path(servir.__file__).read_text(encoding="utf-8")
    assert src.index("alocador.limita_arenas()") < src.index("instalar_campo(app)")
