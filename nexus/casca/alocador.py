"""A memória que o Nexus solta volta ao sistema (Desempenho, 03/12/2026).

O caso: o Raio-X das 01:39 de 03/12/2026 mostrou o Nexus com 3.154 MB e 771 MB no swap (dias antes, ~900 MB), e as
variáveis que ele mede por dentro (`memoria_nexus`) somavam ~850 MB: o resto era memória que o Python já soltou e o
processo não devolveu. O worker da plataforma tem os três ajustes desde 02/11 e 02/12; o Nexus, nenhum:
- o alocador da glibc no lugar do pymalloc: o `servir._alocador_do_sistema` reinicia o processo pelo exec com
  `PYTHONMALLOC=malloc` antes do import pesado (a volta, sem deploy: `NEXUS_PYMALLOC=1` no ambiente do serviço);
- no máximo 2 arenas da glibc (`limita_arenas`, antes das threads): com 32 threads do waitress e as tarefas de fundo, cada
  thread abriria a sua, e a memória livre de uma arena não serve às outras;
- o `malloc_trim(0)` a cada medida de 10 min (`devolve_memoria`, no laço do `memoria_nexus`).
Só no Linux (o servidor); no PC nada muda. Nunca levanta: sem a libc, o Nexus segue como sempre.
"""
import ctypes
import ctypes.util
import sys

M_ARENA_MAX = -8            # mallopt(M_ARENA_MAX, n), da malloc.h da glibc
_LIBC: dict = {}


def _libc():
    """A glibc do processo, ou None fora do Linux (ou sem ela)."""
    if not sys.platform.startswith("linux"):
        return None
    if "libc" not in _LIBC:
        try:
            _LIBC["libc"] = ctypes.CDLL(ctypes.util.find_library("c") or "libc.so.6")
        except OSError:
            _LIBC["libc"] = None
    return _LIBC["libc"]


def limita_arenas(n: int = 2) -> bool:
    """No máximo `n` arenas de malloc; chame ANTES de subir as threads (vale para as que elas abrem)."""
    libc = _libc()
    if libc is None:
        return False
    try:
        return bool(libc.mallopt(M_ARENA_MAX, n))
    except Exception:                                   # noqa: BLE001 — sem o limite o Nexus segue como sempre
        return False


def devolve_memoria() -> None:
    """Devolve ao sistema a memória livre que o processo guarda (`malloc_trim`)."""
    libc = _libc()
    if libc is None:
        return
    try:
        libc.malloc_trim(0)
    except Exception:                                   # noqa: BLE001
        pass
