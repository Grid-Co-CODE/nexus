"""Mapa de equipe: a ciência do termo de LGPD do Nexus Field, guardada também no Nexus (17/12/2026, a versão 6 do termo).

O jurídico pediu (o pedido #978 do Jurídico na Intranet; o parecer fica fora do repositório público) que a ciência do
técnico fique guardada no Nexus, com a versão e a data e hora, e não só no celular. Desde a casca 1.3.0 os `ajustes` de
cada lote levam `termoEm`, o instante (ms UTC) da ciência da versão que vai em `termo` (null sem ciência).

Grão: **1 linha = 1 ciência de 1 versão do termo, de 1 pessoa, em 1 aparelho** (uma linha quando o par versão + instante
muda). O id é o hash da pessoa, do aparelho, da versão e do instante: o mesmo par repetido em todo lote, ou de novo depois
de um reinício, nunca vira outra linha (a publicação pula o id que o banco já tem). A linha vai ao jornal cifrado em disco
(`jornal.Fila`, como o registro de acessos) e o gravador em lote a leva ao livro `nexus_equipe_ciencias` a cada 5 min.
O disco que falha vai ao log e não derruba o lote: a casca repete a ciência em todo lote, e a próxima vez grava.
"""
import hashlib
import logging
from datetime import datetime, timedelta, timezone

from nexus.campo.equipe import CAB_CIENCIAS
from nexus.campo.equipe.jornal import Fila

log = logging.getLogger(__name__)

_BRT = timezone(timedelta(hours=-3))
_UTC = "%Y-%m-%dT%H:%M:%SZ"


def ciencia_id(pessoa_id, aparelho: str, termo: str, termo_em_ms: int) -> str:
    """Letra + 11 hexadecimais (o tipo vem da coluna), do hash da pessoa, do aparelho, da versão e do instante."""
    h = hashlib.sha256(f"{pessoa_id}|{aparelho}|{termo}|{termo_em_ms}".encode()).hexdigest()
    return "T" + h[:11]


class Ciencias:
    def __init__(self, fila: Fila | None = None):
        self._fila = fila if fila is not None else Fila()
        # o que já está no jornal: o mesmo par em todo lote não vai ao disco de novo
        self._vistos = {str(l[0]) for l in self._fila.pendentes()}

    def anotar(self, pessoa_id: int, aparelho: str, termo, termo_em_ms, agora: datetime) -> None:
        """A ciência que o lote trouxe (`termo` e `termoEm` já conferidos; sem os dois, nada)."""
        if not termo or termo_em_ms is None:
            return
        cid = ciencia_id(pessoa_id, aparelho, termo, termo_em_ms)
        if cid in self._vistos:
            return
        em = datetime.fromtimestamp(termo_em_ms / 1000, tz=timezone.utc)
        d = {"ciencia_id": cid, "instante": agora.astimezone(timezone.utc).strftime(_UTC),
             "data_id": int(em.astimezone(_BRT).strftime("%Y%m%d")), "pessoa_id": pessoa_id, "aparelho": aparelho,
             "termo": str(termo), "ciencia_em": em.strftime(_UTC)}
        try:
            self._fila.acrescentar([[d[c] for c in CAB_CIENCIAS]])
        except OSError as e:
            log.warning("equipe: a ciência do termo não foi para o jornal (%s); o próximo lote tenta de novo",
                        type(e).__name__)
            return
        self._vistos.add(cid)

    def novos(self) -> list[list]:
        return self._fila.retirar()

    def devolver(self, linhas: list[list]) -> None:
        self._fila.devolver(linhas)

    def confirmar(self, linhas: list[list]) -> None:
        self._fila.confirmar(linhas)
