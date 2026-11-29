"""Grava no banco o prazo de religamento de cada contrato (`nexus_paradas_decisoes · dim_prazo_religamento`).

O prazo sai da leitura dos PDFs dos contratos (28/11/2026) e das decisões da gestão; o arquivo com os prazos fica FORA
do repositório (é público), na pasta de dados: `{"cliente" ou "cliente|pedaço do nome da usina": {"niveis": [[corte (0
a 1), horas], ...], "janela": [h_ini, h_fim] ou "24h", "uteis": bool, "fds": horas, "tipo", "fonte", "decisao"}}`.

    python ferramentas/prazos_religamento.py --arquivo <caminho do .json>            # ensaio: mostra e não grava
    python ferramentas/prazos_religamento.py --arquivo <caminho do .json> --gravar   # grava uma versão nova

Cada gravação é uma versão nova (o livro só cresce): vale a mais nova de cada (cliente, usina_contem). O que não mudou
desde a última versão não grava de novo.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arquivo", required=True)
    ap.add_argument("--gravar", action="store_true")
    a = ap.parse_args()
    from dotenv import load_dotenv
    load_dotenv(os.path.join(RAIZ, ".env"))
    import requests

    from nexus.cadastro.ligacoes import BASE_API
    from nexus.comando import relatorio_kpi as RK
    from nexus.dados import livros
    regras = json.load(open(a.arquivo, encoding="utf-8"))
    regras.pop("_nota", None)
    base = (os.environ.get("GRIDCO_DB_API") or BASE_API).rstrip("/")
    s = requests.Session()
    atuais = RK.regras_do_banco(livros.ler(base, s, RK.LIVRO_DEC, RK.ABA_PRAZO))
    versao = max([v.get("versao", 0) for v in atuais.values()] or [0]) + 1
    hoje = int(datetime.now(timezone(timedelta(hours=-3))).strftime("%Y%m%d"))
    mudou = {}
    for k, v in regras.items():
        novo = RK.regras_do_banco([dict(zip(RK.CAB_PRAZO, l)) for l in RK.linhas_prazo({k: v}, 0, hoje)]).get(RK.norm(k.split("|")[0])
                                                                                                   + ("|" + RK.norm(k.split("|")[1]) if "|" in k else ""))
        velho = atuais.get(RK.norm(k.split("|")[0]) + ("|" + RK.norm(k.split("|")[1]) if "|" in k else ""))
        campos = ("niveis", "fds", "janela", "uteis", "tipo", "fonte", "decisao")
        if not velho or any(velho.get(c) != (novo or {}).get(c) for c in campos):
            mudou[k] = v
    linhas = RK.linhas_prazo(mudou, versao, hoje)
    print(f"{len(regras)} contratos no arquivo; {len(mudou)} mudaram desde a versão {versao - 1}: {sorted(mudou)}")
    for l in linhas:
        print("  ", dict(zip(RK.CAB_PRAZO, l)))
    if not a.gravar or not linhas:
        print("ensaio: nada gravado" if linhas else "nada a gravar")
        return 0
    token = os.environ.get("GRIDCO_SQL_TOKEN")
    if not token:
        print("sem GRIDCO_SQL_TOKEN no .env: não grava")
        return 1
    print(RK.gravar_decisoes(base, token, s, prazos_novos=linhas))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
