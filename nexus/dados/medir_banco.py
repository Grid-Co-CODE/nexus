"""TEMPORÁRIO (08/12/2026): quantas versões de linha cada livro do Nexus gera no banco, lido pelo servidor, só para
administrador e só leitura (`/t/base/governanca/_medir`).

A API guarda uma versão de cada linha que muda, e a T.I. (07/12/2026) pediu que o Nexus parasse de regravar linhas sem
mudança (`bcd3259b`). A API só atende a rede interna, e o PC da Performance leva 403; o servidor do Nexus está dentro.
Para cada aba dos livros medidos, lê o histórico de algumas linhas espalhadas (a 1ª, 1/4, metade, 3/4 e a última) e
conta as versões desde `desde` (padrão: 24 h atrás) e quantas eram iguais à anterior. Para cada versão nova, quais
colunas mudaram (só o NOME da coluna, nunca o valor) e se a 1ª coluna, a chave da linha, mudou: se a chave muda, a linha
daquela posição passou a ser outra (a API compara pela posição; pergunta à T.I., 08/12/2026). A estimativa da aba é a média da
amostra vezes as linhas. Sai depois da medição de antes e depois (Levi, 08/12/2026: "MONTA").
"""
import hashlib
import json
from collections import Counter
from datetime import datetime, timedelta, timezone

import requests
from flask import abort, current_app, jsonify, request, session

from . import carga

# os livros do pedido da T.I. e os que a carga de hora em hora regrava; família por prefixo
LIVROS = ("nexus_paradas", "nexus_fatos", "nexus_zeladoria_fracttal", "nexus_zeladoria_app", "nexus_kpi_usina_mes",
          "nexus_cos_normalizacoes", "nexus_chamados_abertos", "nexus_chamados", "nexus_dimensoes",
          "nexus_equipamentos", "nexus_geracao", "nexus_os", "nexus_programacao")
PREFIXOS = ("nexus_geracao_inversor_", "nexus_equipe_pontos_")
MAX_ABAS = 60                   # teto de abas por pedido: cada uma faz até 5 leituras de histórico


def _sha(obj) -> str:
    return hashlib.sha1(json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()[:12]


def _quando(x: dict) -> str:
    return str(x.get("changed_at") or x.get("created_at") or x.get("updated_at") or "")


def _instante(t: str) -> datetime | None:
    try:
        d = datetime.fromisoformat(t.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def amostra(n_linhas: int) -> list[int]:
    """Os números de linha da amostra (a API conta a 1ª linha de dados como 2, como a planilha)."""
    if n_linhas <= 0:
        return []
    pos = {0, n_linhas // 4, n_linhas // 2, (3 * n_linhas) // 4, n_linhas - 1}
    return sorted(p + 2 for p in pos)


def _colunas(valores, cab=None) -> list:
    """[(nome da coluna, valor)] da versão: a API pode mandar dict ou lista."""
    if isinstance(valores, dict):
        return list(valores.items())
    if isinstance(valores, list):
        return [((cab[i] if cab and i < len(cab) else f"coluna_{i + 1}"), v) for i, v in enumerate(valores)]
    return []


def mudancas(antes, depois, cab=None) -> tuple[list, bool]:
    """(nomes das colunas que mudaram, a 1ª coluna mudou?) entre duas versões da mesma linha."""
    a, d = _colunas(antes, cab), _colunas(depois, cab)
    da = dict(a)
    nomes = [k for k, v in d if str(da.get(k)) != str(v)] + [k for k, _v in a if k not in dict(d)]
    chave = bool(a and d and str(a[0][1]) != str(d[0][1]))
    return nomes, chave


def historico(base, s, sid, linha: int, desde: datetime, cab=None) -> dict:
    r = s.get(f"{base}/api/sheets/{sid}/rows/{linha}/history", params={"limit": 200}, timeout=120)
    if not r.ok:
        return {"linha": linha, "erro": r.status_code}
    dados = r.json()
    v = sorted(dados if isinstance(dados, list) else dados.get("history", []) or [], key=_quando)
    shas = [_sha(x.get("values")) for x in v]
    novas = [(i, x) for i, x in enumerate(v) if (_instante(_quando(x)) or desde) >= desde]
    iguais = sum(1 for i, _x in novas if i > 0 and shas[i] == shas[i - 1])
    cols, chave = Counter(), 0
    for i, x in novas:
        if i > 0:
            nomes, mudou_chave = mudancas(v[i - 1].get("values"), x.get("values"), cab)
            cols.update(nomes)
            chave += mudou_chave
    return {"linha": linha, "versoes": len(novas), "iguais_a_anterior": iguais, "total_no_historico": len(v),
            "ultima": _quando(v[-1])[:16] if v else None, "chave_mudou": chave, "colunas_que_mudaram": dict(cols)}


def medir(base, s, livros_pedidos, desde: datetime) -> dict:
    r = s.get(f"{base}/api/sheets", timeout=60)
    r.raise_for_status()
    abas = [x for x in r.json() if x.get("workbook_key") in livros_pedidos]
    abas.sort(key=lambda x: (str(x.get("workbook_key")), str(x.get("sheet_name"))))
    out, total = {}, 0.0
    for x in abas[:MAX_ABAS]:
        n = int(x.get("row_count") or 0)
        cab = x.get("headers") or x.get("columns") or None
        cab = [c.get("name") if isinstance(c, dict) else c for c in cab] if isinstance(cab, list) else None
        am = [historico(base, s, x["id"], ln, desde, cab) for ln in amostra(n)]
        boas = [a for a in am if "erro" not in a]
        media = sum(a["versoes"] for a in boas) / len(boas) if boas else 0.0
        est = round(media * n)
        total += est
        out[f"{x['workbook_key']} · {x['sheet_name']}"] = {
            "linhas": n, "versoes_por_linha": round(media, 2), "estimativa_versoes": est,
            "iguais_a_anterior": sum(a["iguais_a_anterior"] for a in boas),
            "chave_mudou": sum(a["chave_mudou"] for a in boas),
            "colunas_que_mudaram": dict(sum((Counter(a["colunas_que_mudaram"]) for a in boas), Counter())),
            "amostra": am}
    return {"desde": desde.isoformat(timespec="minutes"), "abas_medidas": len(out),
            "abas_fora_do_teto": max(0, len(abas) - MAX_ABAS), "estimativa_total": round(total), "abas": out}


def _livros_do_banco(base, s) -> dict:
    r = s.get(f"{base}/api/workbooks", timeout=60)
    r.raise_for_status()
    return {w.get("key"): {"updated_at": w.get("updated_at"), "abas": w.get("sheet_count")} for w in r.json()}


def registrar(bp):
    @bp.route("/governanca/_medir")
    def governanca_medir():
        if not session.get("admin"):
            abort(404)
        s = current_app.extensions.get("nexus_dados_sessao") or requests.Session()
        base = carga._base(current_app.config)
        try:
            horas = max(1, min(int(request.args.get("horas", 24)), 168))
        except ValueError:
            horas = 24
        desde = datetime.now(timezone.utc) - timedelta(hours=horas)
        if request.args.get("desde"):
            desde = _instante(request.args["desde"]) or desde
        existentes = _livros_do_banco(base, s)
        pedidos = [l for l in (request.args.get("livros") or "").split(",") if l.strip()]
        if pedidos:
            alvo = {l.strip() for l in pedidos if l.strip() in existentes}
        else:
            alvo = {l for l in existentes if l in LIVROS}
            # da família por dia ou por mês, só os dois mais novos (os velhos não são regravados)
            for p in PREFIXOS:
                alvo |= set(sorted(l for l in existentes if l.startswith(p))[-2:])
        out = medir(base, s, alvo, desde)
        out["livros"] = {k: existentes[k] for k in sorted(alvo)}
        return jsonify(out)
