# -*- coding: utf-8 -*-
"""O caso de ETM que explica o furo de coleta (Levi, 07/12/2026, rodada 5: "caso a pessoa aponte que o problema está no
GHI, a partir da data do evento, da OS aberta naquele período, a parte do furo da coleta no GHI vai ser
desconsiderado").

PURO (nada de Flask, banco ou disco). Recebe os meses da conta dos furos (`furos_r01`, o resultado guardado) e as janelas
dos casos (`performance/etm/onde.janelas`) e devolve, à parte, o que cada caso explica:

    {"AAAA-MM": {"<fonte>|<aba>": {"eqs": {"GHI": {"<índice do dia>": [i, ...]}},
                                   "casos": [{"caso", "url", "os", "de", "ate", "aberto", "motivos", "resumo"}]}}}

no mesmo formato da cobertura da parada do COS (`cv`: o índice do dia → as paradas), para a tela aplicar do mesmo jeito.
"Desconsiderado" = o furo continua aparecendo, no grupo e na cor do que já está explicado, com o motivo e o link do caso.
Nada é apagado nem gravado nos furos: é leitura cruzada na hora, como o COS; a conta guardada não muda.

A usina casa pelo `usina_id` do cadastro: o caso o tem pela ligação da OS de ETM com a usina (`fatos.Ligador.usina`, no
retrato), e a aba do banco pelo de-para publicado (`furos_fonte.ler_cadastro`, o `cad.uid`). Nunca pelo nome: "Alfa" e
"Alfa 2" são duas usinas, e a aba que não está no de-para (ou está em duas usinas) não liga a nenhuma.
"""
from datetime import date

from ..etm import onde as ON

# o estado da célula que o caso explica: o que a parada do COS explica (§6.4 do R01: o vazio, a linha ausente, o zerado,
# a usina parada e o IPOA só estimado) e também o anômalo (Levi, 07/12/2026, na revisão da rodada 5: "Explica também";
# o sensor com defeito dá buraco e dá valor absurdo, e o caso já diz que o problema está ali). A parada do COS segue sem
# explicar o anômalo (a usina parada não faz o sensor medir errado). O coletado (o) nunca muda
EXPLICA = "vxzpda"
# o `tipo` do equipamento na conta dos furos → o canal da ETM. Hoje a conta tem só "ipoa" e "ghi"; a Temperatura e a
# Chuva ficam prontas para o dia em que a tela tiver furo desses canais (não se cria furo novo aqui)
CANAL_DO_TIPO = {c: c for c in ON.CANAIS}


def _uid(v):
    try:
        return int(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def cruzar(meses: dict, janelas: list[dict], url_do_caso) -> dict:
    """O que cada caso explica em cada usina de cada mês (o formato no topo). `url_do_caso(caso_id)`: o endereço do caso
    na tela das ETMs (quem chama passa pelo `na_raiz`). Só entra a usina em que o caso explica ao menos uma célula."""
    por_uid: dict = {}
    for j in janelas or []:
        por_uid.setdefault(_uid(j.get("usina_id")), []).append(j)
    por_uid.pop(None, None)
    out: dict = {}
    for mes, mv in (meses or {}).items():
        ano, mm = (int(x) for x in mes.split("-"))
        for p in mv.get("plants") or []:
            js = por_uid.get(_uid((p.get("cad") or {}).get("uid")))
            if not js:
                continue
            dias = [date(ano, mm, d) for d in p.get("days") or []]
            eqs, casos, idx, achados = {}, [], {}, {}
            for e in p.get("eqs") or []:
                canal = CANAL_DO_TIPO.get(str(e.get("tipo") or ""))
                if not canal:
                    continue
                st = str(e.get("st") or "")
                for k, dia in enumerate(dias):
                    if k >= len(st) or st[k] not in EXPLICA:
                        continue
                    for n, j in enumerate(js):
                        if canal not in j["canais"] or not j["de"] <= dia <= j["ate"]:
                            continue
                        if n not in idx:
                            idx[n] = len(casos)
                            casos.append({"caso": j["caso_id"], "url": url_do_caso(j["caso_id"]), "os": j["os"],
                                          "de": j["de"].strftime("%d/%m"),
                                          "ate": "em aberto" if j["aberto"] else j["ate"].strftime("%d/%m"),
                                          "aberto": bool(j["aberto"]), "motivos": {}})
                        i = idx[n]
                        casos[i]["motivos"][e["nome"]] = ON.motivo(canal, j["os"])
                        achados.setdefault(i, set()).add(canal)
                        lista = eqs.setdefault(e["nome"], {}).setdefault(str(k), [])
                        if i not in lista:
                            lista.append(i)
            for i, c in enumerate(casos):
                c["resumo"] = ON.resumo(achados.get(i, ()), c["os"])
            if casos:
                out.setdefault(mes, {})[f"{p['src']}|{p['usina']}"] = {"eqs": eqs, "casos": casos}
    return out
