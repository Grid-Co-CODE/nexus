"""O Início já vem carregado: as cópias lidas ao subir e numa ronda durante o dia (13/12/2026).

Levi, 12/12/2026, com os cinco Inícios no ar: "sobre o início, ele já tem que vir carregado, tá? E a gente pode bolar uma
forma de esquentar toda manhã, algo do tipo. Mas está demorando muito para carregar administrador, performance,
segurança, chamados, PCM".

O caso: cada Início guarda a cópia dele na memória e só a lia quando alguém abria a página. Todo deploy reinicia o Nexus
e esvazia as cópias (em 12/12 foram dois, 15:50 e 17:00, e ele abriu logo depois de cada um): quem chegava via "Lendo..."
até a leitura fria acabar. Medido em 12/12 no PC, banco real, processo novo, só leitura: Segurança 10,5 s (59 pedidos ao
banco, 18 MB), PCM 4,9 s (31 pedidos), Performance 0,6 s (sem a plataforma, que o PC não alcança), Chamados 0,5 s; o
portfólio do administrador, 23 s. Com tudo lido e 5 min parado, a ronda dos quatro custa 3 s, 36 pedidos e 6,5 MB.

O que este módulo faz, por trás, sem pessoa nenhuma esperando:
- ao subir, lê todos, cada um na vez dele da fila de subida (`casca/subida.py`: uma conta de boot por vez);
- depois, uma ronda a cada RONDA_S (15 min) das 5h30 às 20h. É o "esquentar toda manhã", e durante o dia a cópia que a
  pessoa encontra tem no máximo 15 min: ela aparece na hora e, vencida (1 ou 5 min, a validade de cada bloco), a
  leitura nova começa por trás e a página troca os números sozinha (`renovando` na cópia, `data-espera` no bloco).
  Por que 15 min e não 1: a ronda é pedido ao banco sem ninguém olhando (36 pedidos e 6,5 MB cada uma), e quem abre já
  dispara a releitura dele. Fora desse horário não há ronda (a plataforma não é acordada de madrugada para ninguém): a
  1ª abertura mostra a cópia de antes e relê por trás, como sempre.

Entra todo módulo do registro (`INICIOS`) que tiver `aquecer(app)`, e as abas do Início que guardam cópia (`ABAS`). O que falha não leva os outros. Não roda nos testes
nem onde a pré-carga está desligada (`NEXUS_PRE_CARGA=0`). Quem liga é o servir.py e o app.py, nunca o `create_app`.
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timedelta, timezone

RONDA_S = 15 * 60
# as abas do Início que não são de um setor e também leem uma cópia (a aba Usinas, 14/12/2026: o cadastro, a estrutura
# e os 22 mil ativos do Fracttal, que na 1ª leitura levam 5 s)
ABAS = (("usinas", "nexus.inicio.usinas"), ("emergencia", "nexus.cadastro.emergencia"))
DE_MIN, ATE_MIN = 5 * 60 + 30, 20 * 60        # a ronda vale das 5h30 às 20h (UTC-3)
_BRT = timezone(timedelta(hours=-3))
_log = logging.getLogger(__name__)
_E = {"thread": None, "rondas": 0, "ultima": {}, "em": ""}


def na_janela(agora: datetime | None = None) -> bool:
    """A hora de agora (UTC-3) está no horário da ronda?"""
    a = agora or datetime.now(_BRT)
    return DE_MIN <= a.hour * 60 + a.minute < ATE_MIN


def aquecer_todos(app, registro=None, vez=None) -> dict:
    """Lê cada Início agora: {parte: segundos, ou o nome do erro}. `vez` é a fila de subida (só na volta do boot):
    cada um espera a vez dele e não segura as outras tarefas de subida."""
    from . import INICIOS, _modulo
    out = {}
    # com o registro de verdade, as abas do Início que guardam cópia entram no fim (14/12/2026: a aba Usinas)
    todos = list(INICIOS) + [(parte, None, caminho, True) for parte, caminho in ABAS] if registro is None else registro
    for parte, _sid, caminho, _liberado in todos:
        f = getattr(_modulo(caminho), "aquecer", None)
        if f is None:
            continue
        t0 = time.monotonic()
        try:
            if vez is None:
                f(app)
            else:
                with vez("nexus-inicio-" + parte):
                    f(app)
            out[parte] = round(time.monotonic() - t0, 2)
        except Exception as e:      # noqa: BLE001 — o Início de um setor fora não leva a ronda dos outros
            _log.exception("Início quente: a leitura de %s falhou", parte)
            out[parte] = type(e).__name__
    _E.update(rondas=_E["rondas"] + 1, ultima=out, em=datetime.now(_BRT).strftime("%d/%m %H:%M"))
    return out


def ligada(cfg) -> bool:
    from ..auth import pre_carga
    return not cfg.get("TESTING") and pre_carga.ligada(cfg)


def ligar(app, ronda_s: int = RONDA_S, dormir=time.sleep, voltas: int | None = None) -> bool:
    """Começa a thread: a volta do boot e a ronda. `dormir` e `voltas` são dos testes. True = começou."""
    if not ligada(app.config) or _E["thread"] is not None:
        return False

    def laco():
        from ..casca import subida
        aquecer_todos(app, vez=subida.vez)
        n = 0
        while voltas is None or n < voltas:
            n += 1
            dormir(ronda_s)
            if na_janela():
                aquecer_todos(app)

    t = threading.Thread(target=laco, name="nexus-inicio-quente", daemon=True)
    _E["thread"] = t
    t.start()
    return True


def estado() -> dict:
    """Quantas rondas, a hora e o tempo de cada Início na última (para a prova e o Raio-X)."""
    return {"rondas": _E["rondas"], "em": _E["em"], "ultima": dict(_E["ultima"])}


def desligar() -> None:
    """Volta ao estado de quem nunca ligou (os testes)."""
    _E.update(thread=None, rondas=0, ultima={}, em="")
