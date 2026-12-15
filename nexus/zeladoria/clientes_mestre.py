"""O cliente das tabelas da Zeladoria com o nome do Registro mestre (14/12/2026).

A Zeladoria chegou ao Nexus com a base do Radar e a nomenclatura dela: o mesmo cliente escrito de um jeito nas usinas
(o do Registro mestre) e de outro nas tabelas do contrato e do financeiro. Medido em 14/12/2026, com o dado real: 8 dos
16 clientes de `zeladoria_contratual` e de `zeladoria_contratual_docs` fora da grafia do cadastro (5 deles sem ligar a
nada no Comando › Contratos), e um cliente em três grafias no financeiro. O Levi: "adaptar de uma vez por todas para o
Nexus".

O que este módulo faz: uma volta do servidor (só onde a gravação está ligada, `gravacao._ligar_clientes`) que reescreve a
coluna `cliente` de cada tabela da Zeladoria com o nome que o Registro mestre dá (`cadastro/clientes_nomes.Clientes`). A
linha nova que alguém digitar com outro nome é acertada na volta seguinte: a base não volta a ter nomenclatura própria.
- Só a coluna `cliente` muda; o resto da linha fica.
- O nome que não é de cliente do cadastro (o "Vários" do financeiro, o nome que cita dois clientes) fica como está, e a
  volta devolve a lista (`sem_registro`) para o log.
- O histórico (`tabelas.HISTORICO`) não é reescrito: só cresce.
- Cada troca deixa uma linha no registro (`log`): a tabela, o nome de antes, o de depois e quantas linhas.
- Sem o cadastro lido (banco fora) a volta não faz nada: cadastro vazio não é "nenhum cliente existe".
"""
from __future__ import annotations

import threading
from collections import Counter
from datetime import date, datetime, timedelta, timezone

from ..cadastro.clientes_nomes import Clientes
from . import tabelas as T

SISTEMA = {"status": "aprovado", "papel": "HEAD", "email": "nexus:clientes-do-registro-mestre"}
ACAO = "cliente-do-registro-mestre"
COLUNA = "cliente"
_BRT = timezone(timedelta(hours=-3))
_UMA_VEZ = threading.Lock()


def trocas(abas: dict, tipos: dict, linhas_clientes, chaves: dict | None = None) -> tuple[dict, list, dict]:
    """O ensaio, sem gravar: ({aba: [{chave, cliente novo}]}, [(aba, de, para, linhas)], {nome sem cadastro: linhas}).
    A tabela cuja chave é o próprio cliente fica de fora: trocar o nome ali criaria outra linha."""
    clientes = Clientes(linhas_clientes)
    por_aba, resumo, sem = {}, Counter(), Counter()
    nomes = {}
    for aba in sorted(abas):
        chave = (chaves or {}).get(aba) or "id"
        if aba in T.HISTORICO or COLUNA not in (tipos.get(aba) or {}) or chave == COLUNA:
            continue
        for l in abas.get(aba) or []:
            atual = l.get(COLUNA)
            if not isinstance(atual, str) or not atual.strip():
                continue
            if atual not in nomes:
                nomes[atual] = clientes.oficial(atual)
            oficial = nomes[atual]
            if oficial is None:
                sem[atual] += 1
            elif oficial != atual:
                por_aba.setdefault(aba, []).append({chave: l.get(chave), COLUNA: oficial})
                resumo[(aba, atual, oficial)] += 1
    return por_aba, [(a, de, para, n) for (a, de, para), n in sorted(resumo.items())], dict(sem)


def sincronizar(g, linhas_clientes, hoje: date | None = None) -> dict:
    """Uma volta: acerta, num salvamento só, o cliente de todas as tabelas. A trava do gravador fica presa entre ler e
    gravar. {"linhas", "trocas", "sem_registro", "sem_cadastro"?, "ocupado"?}."""
    if not Clientes(linhas_clientes):
        return {"linhas": 0, "trocas": [], "sem_registro": {}, "sem_cadastro": True}
    if not _UMA_VEZ.acquire(blocking=False):
        return {"ocupado": True, "linhas": 0, "trocas": [], "sem_registro": {}}
    try:
        hoje = hoje or datetime.now(_BRT).date()
        with g._trava:
            por_aba, lista, sem = trocas(g.estado["abas"], g.estado["tipos"], linhas_clientes,
                                         g.estado.get("chaves"))
            ops = [{"op": "upsert", "view": f"rf_{aba}", "linhas": ls} for aba, ls in por_aba.items()]
            if lista and "log" in g.estado["abas"]:
                ops.append({"op": "insert", "view": "rf_log", "linhas": [
                    {"em": hoje.isoformat(), "quem": SISTEMA["email"], "acao": ACAO, "alvo": aba,
                     "obs": f"{de} → {para} ({n} linha{'s' if n != 1 else ''})"} for aba, de, para, n in lista]})
            if ops:
                g.aplicar(ops, SISTEMA, g.estado["versao"], interno=True)
            return {"linhas": sum(n for *_x, n in lista), "trocas": lista, "sem_registro": sem}
    finally:
        _UMA_VEZ.release()
