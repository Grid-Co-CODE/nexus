"""O Nexus por dentro: quanto cada variável dele ocupa (24/10/2026, a seção "Dentro do Nexus" do Raio-X).

Raio-X das 12:05 de 24/10, na máquina nova de 16 GB: o Nexus com 682 MB na memória e 1.917 MB no swap (2,6 GB), e a
página mostrava por dentro o worker e o web da plataforma, mas não o próprio Nexus. A mesma conta da plataforma
(`medida_memoria.py`, o mesmo arquivo nos dois repositórios desde 25/12/2026): cada variável dos módulos do Nexus (e do
clone do OS Creator, que mora dentro dele) e cada extensão do app, a cada 10 min, numa thread (`nexus-memoria`), com teto
de PRAZO_S de processador; o que não couber numa passada abre a seguinte. Só tamanhos e nomes de variável: nenhum dado sai
daqui.
"""
import os
import sys
import threading
import time
from datetime import datetime

from . import alocador, medida_memoria

CHAVE = "nexus_memoria"
PRAZO_S = 5.0                   # de processador, não de relógio: 5 s a cada 10 min é menos de 1% de um núcleo
INTERVALO_S = 600
PRIMEIRA_S = 90                 # a 1ª medida depois de subir (a pré-carga ainda está enchendo as cópias)
HISTORICO = 8                   # as últimas medidas, para o "1 h antes" do Raio-X
TETO = 12
RAIZ = os.path.normcase(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def tamanho_estimado(obj, vistos: set, prazo: float | None = None) -> float:
    """Bytes de `obj` e do que ele guarda (`medida_memoria`), sem o app do Flask nem as threads."""
    return medida_memoria.tamanho_estimado(obj, vistos, prazo=prazo, pular=_de_fora)


def _de_fora(o) -> bool:
    return _eh_app(o) or issubclass(type(o), threading.Thread)


def _eh_app(o) -> bool:
    # o app do Flask tem tudo pendurado nele: medido pelas extensões, uma a uma, e não como um bloco só
    return type(o).__name__ == "Flask" and type(o).__module__.startswith("flask")


def _medivel(v) -> bool:
    # o type() e não o isinstance: o request, a session e o g do Flask importados nos módulos são proxies (LocalProxy),
    # e fora de um pedido o isinstance neles levanta (a medida os pula pelo `except` do `medir`)
    return not issubclass(type(v), medida_memoria.PULAR)


def _status_proprio() -> dict:
    kb = {}
    try:
        with open("/proc/self/status", encoding="ascii", errors="replace") as f:
            for linha in f:
                campo, _, resto = linha.partition(":")
                if campo in ("VmRSS", "VmSwap") and resto.split():
                    kb[campo] = int(resto.split()[0])
    except OSError:
        pass
    return kb


def medir(app=None, teto: int = TETO, prazo_s: float = PRAZO_S, estado: dict | None = None) -> dict:
    """{"quando", "rss_mb", "swap_mb", "caches": [{"nome", "mb", "itens"}] (as de 1 MB ou mais, da maior para a menor),
    "soma_mb": tudo o que foi medido, "em_uso_mb": o que o alocador tem em uso (Linux), "parcial", "faltam",
    "segundos", "cpu_s"}. As extensões do app primeiro (é lá que moram as cópias guardadas por app). `estado` guarda a
    última medida de cada variável entre uma passada e outra."""
    candidatos = []
    if app is not None:
        candidatos += [(f"app.extensions[{k!r}]", v, (0,)) for k, v in list(app.extensions.items()) if k != CHAVE]
    mods = [m for m in list(sys.modules.values()) if m is not None and m.__name__ != "__main__"
            and getattr(m, "__file__", None) and os.path.normcase(os.path.abspath(m.__file__)).startswith(RAIZ)]
    for m in mods:
        if m.__name__ == __name__:
            continue
        try:
            candidatos += [(f"{m.__name__}.{nome}", v, (1,)) for nome, v in list(vars(m).items())
                           if not nome.startswith("__") and _medivel(v)]
        except RuntimeError:
            continue
    med = medida_memoria.medir_variaveis(candidatos, {} if estado is None else estado, tamanho=tamanho_estimado,
                                         cpu_s=prazo_s)
    kb = _status_proprio()
    return {"quando": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"), "pid": os.getpid(),
            "rss_mb": round(kb.get("VmRSS", 0) / 1024) if kb else None,
            "swap_mb": round(kb.get("VmSwap", 0) / 1024) if kb else None,
            **med, **medida_memoria.do_alocador(alocador._libc()), **medida_memoria.do_sistema(),
            "caches": med["caches"][:teto]}


def _anotar(app, rel: dict) -> dict:
    e = app.extensions.setdefault(CHAVE, {"historico": [], "rel": None})
    e["historico"].append({"quando": rel["quando"], "rss_mb": rel["rss_mb"], "swap_mb": rel["swap_mb"],
                           "caches": {c["nome"]: c["mb"] for c in rel["caches"]}})
    del e["historico"][:-HISTORICO]
    e["rel"] = dict(rel, historico=list(e["historico"]))
    return e["rel"]


def medir_e_anotar(app, devolvido: dict | None = None) -> dict:
    e = app.extensions.setdefault(CHAVE, {"historico": [], "rel": None})
    return _anotar(app, {**medir(app, estado=e.setdefault("estado", {})), **(devolvido or {})})


def ultimo(app):
    """A última medida (no formato do relatório da plataforma, com o histórico), ou None antes da 1ª."""
    return (app.extensions.get(CHAVE) or {}).get("rel")


def ligar(app, intervalo_s: float = INTERVALO_S, primeira_s: float = PRIMEIRA_S) -> None:
    """A medida a cada `intervalo_s`, numa thread. Quem chama é o servir.py e o app.py (os testes não ligam nada)."""
    app.extensions.setdefault(CHAVE, {"historico": [], "rel": None})

    def laco():
        time.sleep(primeira_s)
        while True:
            # a memória que o Python soltou volta ao sistema (malloc_trim, 03/12/2026) ANTES da medida, como na plataforma:
            # depois dela, o "já liberado" do Raio-X somava os 10 min que o trim ainda ia devolver (25/12/2026)
            devolvido = medida_memoria.devolver(alocador.devolve_memoria)
            try:
                medir_e_anotar(app, devolvido)
            except Exception:                           # noqa: BLE001 — medir nunca derruba o Nexus
                pass
            time.sleep(intervalo_s)
    threading.Thread(target=laco, name="nexus-memoria", daemon=True).start()
