"""O fornecedor das OS da Zeladoria com o nome do cadastro de Fornecedores (16/12/2026).

A OS do Radar guarda a empresa como texto (`fornecedor_texto`), digitado ou colado da lista do PCM, e a conta da empresa
no link do terceiro acha as OS dela por esse texto (`sso.contas.conta_da_empresa`, sem acento, caixa nem espaço). Medido
em 16/12/2026, com o dado real: 32 das 131 OS em campo com o nome curto ou com apelido ("EMPRESA" no lugar de "EMPRESA
SOLAR", "SIGLA (EMPRESA)") e, por isso, fora do link da empresa. O Levi: "dá para resolver essa merda não?".

O que este módulo faz: uma volta do servidor (só onde a gravação está ligada, `gravacao._ligar_clientes`, na mesma volta
do cliente) que troca o `fornecedor_texto` pelo nome do cadastro quando UM só fornecedor casa por um nome conter o outro.
- O nome que já casa fica; a OS excluída não é tocada.
- Casa com dois fornecedores, ou o pedaço tem menos de `MINIMO` letras ("SUL"): fica como está, e a volta devolve a
  lista (`sem_par`) para o log. O fornecedor na lixeira não conta.
- Só a coluna `fornecedor_texto` muda. Cada troca deixa uma linha no registro (`log`).
"""
from __future__ import annotations

import threading
from collections import Counter
from datetime import date, datetime, timedelta, timezone

from ..sso.osg import chave_empresa

SISTEMA = {"status": "aprovado", "papel": "HEAD", "email": "nexus:fornecedor-do-cadastro"}
ACAO = "fornecedor-do-cadastro"
ABA = "ordens_servico"
COLUNA = "fornecedor_texto"
MINIMO = 5                  # o pedaço que casa por estar contido: "SUL" ou "SOL" casariam com qualquer coisa
_BRT = timezone(timedelta(hours=-3))
_UMA_VEZ = threading.Lock()


def _par(chave: str, cadastro: dict) -> str | None:
    """O nome do cadastro do único fornecedor que contém o texto da OS ou está contido nele."""
    if chave in cadastro:
        return cadastro[chave]
    achados = {nome for k, nome in cadastro.items()
               if min(len(k), len(chave)) >= MINIMO and (k in chave or chave in k)}
    return achados.pop() if len(achados) == 1 else None


def trocas(abas: dict, chave_linha: str = "id") -> tuple[list, list, dict]:
    """O ensaio, sem gravar: ([{id, fornecedor_texto novo}], [(de, para, OS)], {texto sem par: OS})."""
    cadastro = {}
    for f in abas.get("fornecedores") or []:
        k = chave_empresa(f.get("empresa"))
        if k and not f.get("excluido"):
            cadastro.setdefault(k, str(f["empresa"]).strip())
    linhas, resumo, sem = [], Counter(), Counter()
    for o in abas.get(ABA) or []:
        atual = o.get(COLUNA)
        k = chave_empresa(atual)
        if o.get("excluido") or not k:
            continue
        nome = _par(k, cadastro)
        if nome is None:
            sem[atual] += 1
        elif nome != atual and chave_empresa(nome) != k:
            linhas.append({chave_linha: o.get(chave_linha), COLUNA: nome})
            resumo[(atual, nome)] += 1
    return linhas, [(de, para, n) for (de, para), n in sorted(resumo.items())], dict(sem)


def sincronizar(g, hoje: date | None = None) -> dict:
    """Uma volta, num salvamento só. A trava do gravador fica presa entre ler e gravar.
    {"linhas", "trocas", "sem_par", "ocupado"?}."""
    if not _UMA_VEZ.acquire(blocking=False):
        return {"ocupado": True, "linhas": 0, "trocas": [], "sem_par": {}}
    try:
        hoje = hoje or datetime.now(_BRT).date()
        with g._trava:
            linhas, lista, sem = trocas(g.estado["abas"], (g.estado.get("chaves") or {}).get(ABA) or "id")
            ops = [{"op": "upsert", "view": f"rf_{ABA}", "linhas": linhas}] if linhas else []
            if lista and "log" in g.estado["abas"]:
                ops.append({"op": "insert", "view": "rf_log", "linhas": [
                    {"em": hoje.isoformat(), "quem": SISTEMA["email"], "acao": ACAO, "alvo": ABA,
                     "obs": f"{de} → {para} ({n} OS)"} for de, para, n in lista]})
            if ops:
                g.aplicar(ops, SISTEMA, g.estado["versao"], interno=True)
            return {"linhas": sum(n for *_x, n in lista), "trocas": lista, "sem_par": sem}
    finally:
        _UMA_VEZ.release()
