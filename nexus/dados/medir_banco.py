"""TEMPORÁRIO (06/12/2026): a medição do banco lida pelo servidor do Nexus, só para administrador e só leitura.

O banco da API encheu o disco em 05/12 pelo histórico de linhas (cada troca de livro grava uma versão de cada linha,
mesmo igual). Desde a noite de 06/12 a API só atende a rede interna, e o PC da Performance ficou sem ler; o servidor do
Nexus está dentro dela (Levi: "leia pelo nexus"). Serve para conferir se o `gemeo_digital` parou de regravar a cada
15 min e para achar o que muda toda hora no `nexus_equipamentos`. Sai junto com o conserto do `nexus_equipamentos`.
"""
import hashlib
import json
from datetime import datetime, timezone

import requests
from flask import abort, current_app, jsonify, request, session

from . import carga

LIVROS = ("gemeo_digital", "nexus_equipamentos", "thopen_pvop_disp", "thopen_pvop_periodo", "nexus_fatos",
          "plataforma_series", "nexus_chamados")
COM_HISTORICO = ("gemeo_digital", "nexus_equipamentos")
EQUIP = "nexus_equipamentos"
ABAS_EQUIP = ("dim_equipamento", "equipamento_apelido", "qualidade", "atualizacao")


def _sha(obj) -> str:
    return hashlib.sha1(json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()[:12]


def _abas(base, s) -> dict:
    r = s.get(f"{base}/api/sheets", timeout=60)
    r.raise_for_status()
    return {(x.get("workbook_key"), x.get("sheet_name")): x for x in r.json()}


def _linhas(base, s, sid) -> list:
    linhas, off = [], 0
    while True:
        r = s.get(f"{base}/api/sheets/{sid}/rows", params={"offset": off, "limit": 1000}, timeout=120)
        r.raise_for_status()
        rows = r.json().get("rows", [])
        linhas += [x.get("values") for x in rows]
        if len(rows) < 1000:
            return linhas
        off += 1000


def _historico(base, s, sid, linha: int = 2) -> dict:
    r = s.get(f"{base}/api/sheets/{sid}/rows/{linha}/history", params={"limit": 200}, timeout=120)
    if not r.ok:
        return {"erro": r.status_code}
    v = r.json() if isinstance(r.json(), list) else []
    v = sorted(v, key=lambda x: str(x.get("changed_at") or x.get("created_at") or ""))
    em = [str(x.get("changed_at") or x.get("created_at") or "")[:16] for x in v]
    shas = [_sha(x.get("values")) for x in v]
    return {"versoes": len(v), "ultimas": em[-30:], "iguais_a_anterior": [a == b for a, b in zip(shas, shas[1:])][-29:]}


def registrar(bp):
    @bp.route("/governanca/_medir")
    def governanca_medir():
        if not session.get("admin"):
            abort(404)
        s = current_app.extensions.get("nexus_dados_sessao") or requests.Session()
        base = carga._base(current_app.config)
        modo = request.args.get("modo", "livros")
        abas = _abas(base, s)
        if modo == "livros":
            r = s.get(f"{base}/api/workbooks", timeout=60)
            r.raise_for_status()
            livros = {w.get("key"): {"updated_at": w.get("updated_at"), "abas": w.get("sheet_count")}
                      for w in r.json() if w.get("key") in LIVROS}
            hist = {f"{wk} · {aba}": dict(linhas=meta.get("row_count"), **_historico(base, s, meta["id"]))
                    for (wk, aba), meta in sorted(abas.items()) if wk in COM_HISTORICO}
            return jsonify(agora=datetime.now(timezone.utc).isoformat(), livros=livros, historico=hist)
        aba = request.args.get("aba", "")
        if aba not in ABAS_EQUIP or (EQUIP, aba) not in abas:
            abort(404)
        linhas = _linhas(base, s, abas[(EQUIP, aba)]["id"])
        if modo == "blocos":
            tam = max(50, min(int(request.args.get("tam", 500)), 5000))
            return jsonify(n=len(linhas), tam=tam, blocos=[_sha(linhas[i:i + tam]) for i in range(0, len(linhas), tam)])
        if modo == "linhas":
            ini = max(0, int(request.args.get("ini", 0)))
            fim = min(len(linhas), ini + 1000, int(request.args.get("fim", ini + 100)))
            return jsonify(n=len(linhas), ini=ini, linhas=linhas[ini:fim])
        abort(404)
