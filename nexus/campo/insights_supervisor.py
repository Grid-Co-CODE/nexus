"""Os Insights das usinas do supervisor (11/12/2026): o que o Nexus IA Insights do dia pede em TODAS as usinas dele, numa
lista só, para o lembrete ao entrar, o check e a visão no Início e na Visão geral.

Levi, 11/12/2026: "bora testar uns pop-ups de lembrete para os supervisores. Assim que eles entram, já aparece na tela
coisas que eles poderiam fazer. E outra, poderia ter um check para os supervisores, para eles estarem vendo tudo isso.
Sei lá, no início, todas as usinas deles tem tem que fazer, pode fazer, pendente em outros. Esses mais urgentes, a gente
poderia botar para aparecer para eles".

Nenhuma regra nova e nenhuma chamada à IA: o dado é o diagnóstico do dia JÁ GUARDADO de cada usina
(`comando/diagnostico.py`, feito de madrugada pelo `diagnostico_noite.py` ou na 1ª abertura do prontuário), lido como a
tela do prontuário o mostra (`para_tela`: sem a conferência de dado da Performance, 09/12/2026). Sem o de hoje, vale o
último que deu certo de até `MAX_DIAS_ANTERIOR` dias, com a data dele (`anterior`); sem nenhum, a usina aparece como "sem
diagnóstico hoje", nunca inventada.

`juntar` e `urgentes` são a conta pura; `guardados` é a única leitura (os arquivos do dia, no disco do Nexus)."""
from __future__ import annotations

import hashlib

from ..comando import diagnostico as DG

# a ordem do mais urgente (o brief do Levi, 11/12/2026): o que ele TEM que fazer, depois o que espera outro, depois o que
# ele pode fazer para melhorar
URGENCIA = ("tem_que_fazer", "pendente", "pode_fazer")
# as colunas da tela, na ordem do Insights do prontuário (comando/diag-ia.js, `LISTAS_DIAG`)
COLUNAS = (("tem_que_fazer", "Tem que fazer"), ("pode_fazer", "Pode fazer"), ("pendente", "Pendente com outros"))
# os mais urgentes no lembrete: um pop-up que se lê de uma vez (o resto fica na visão do Início)
TETO_LEMBRETE = 8
# a Visão geral com "Todos" mostra o bloco só até este número de usinas; acima, pede o responsável (o brief: "só se couber
# sem pesar"): a página leva só os 8 mais urgentes de cada coluna, mas a conta lê e junta todas as usinas (medido em
# 11/12/2026: 34 usinas cheias, ~370 itens, 16,7 ms para juntar e 8 ms para ler; as ~130 de todos seriam umas quatro
# vezes isso, estimado e não medido), e o "mais urgente" de 130 usinas de supervisores diferentes não guia ninguém
TETO_USINAS_TODOS = 30


def id_do_item(usina_id, texto, dia: str) -> str:
    """O id estável do check: a usina, o texto e o dia do diagnóstico. O mesmo item no mesmo diagnóstico tem o mesmo id em
    qualquer tela e em qualquer abertura; o diagnóstico de outro dia é outro item."""
    base = f"{int(usina_id)}|{' '.join(str(texto or '').split())}|{dia}"
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:12]


def _data(dia: str) -> str:
    return f"{dia[8:10]}/{dia[5:7]}" if len(dia or "") >= 10 else ""


def juntar(usinas: list[dict], registros: dict, hoje: str) -> dict:
    """Os itens das usinas do supervisor, do mais urgente ao menos.

    `usinas`: [{"usina_id", "usina"}], na ordem da tela que pede (o desempate entre usinas); `registros`: {usina_id: o
    registro guardado do diagnóstico (o de hoje ou o anterior) ou None}; `hoje`: AAAA-MM-DD.

    Devolve {"itens" (todos, na ordem do mais urgente), "colunas" (as três da tela, cada uma com "itens" e "n"),
    "sem_diagnostico", "de_antes" (a usina com o diagnóstico de outro dia, com a data), "sem_lista" (o diagnóstico que
    veio só em texto), "usinas", "completo" (todas com o de hoje)}. A ordem: todos os "Tem que fazer" na ordem em que a
    IA os pôs, o 1º de cada usina primeiro, depois o 2º...; depois os "Pendente com outros"; depois os "Pode fazer"."""
    por_usina, sem, antes, so_texto = [], [], [], []
    for u in usinas:
        uid, nome = int(u["usina_id"]), str(u.get("usina") or "")
        d = registros.get(uid)
        tela = DG.para_tela(d) if d and d.get("ok") else None
        if not tela or tela.get("estado") not in ("pronto", "texto"):
            sem.append({"usina_id": uid, "usina": nome})
            continue
        dia = str(d.get("dia") or "")
        if dia != hoje:
            antes.append({"usina_id": uid, "usina": nome, "data": _data(dia)})
        diag = tela.get("diag")
        if not diag:
            so_texto.append({"usina_id": uid, "usina": nome})
            continue
        por_usina.append((uid, nome, dia, diag))
    itens = []
    for lista in URGENCIA:
        maior = max((len(diag.get(lista) or []) for *_r, diag in por_usina), default=0)
        for pos in range(maior):
            for uid, nome, dia, diag in por_usina:
                xs = diag.get(lista) or []
                if pos >= len(xs):
                    continue
                x = xs[pos]
                itens.append({"id": id_do_item(uid, x.get("texto"), dia), "usina_id": uid, "usina": nome, "lista": lista,
                              "texto": x.get("texto") or "", "os": x.get("os") or "", "os_tipo": x.get("os_tipo") or "",
                              "destino": x.get("destino"), "ver": x.get("ver") or "", "pedido": x.get("pedido") or "",
                              "ja_pedido": bool(x.get("ja_pedido")), "dia": dia, "data": _data(dia),
                              "de_hoje": dia == hoje, "situacao": diag.get("situacao") or ""})
    colunas = []
    for lista, titulo in COLUNAS:
        xs = [x for x in itens if x["lista"] == lista]
        colunas.append({"lista": lista, "titulo": titulo, "itens": xs, "n": len(xs)})
    return {"itens": itens, "colunas": colunas, "sem_diagnostico": sem, "de_antes": antes, "sem_lista": so_texto,
            "usinas": len(usinas), "completo": not sem and not antes, "dia": hoje}


def urgentes(itens: list[dict], vistos=(), teto: int | None = None) -> dict:
    """Os mais urgentes para o lembrete: os "Tem que fazer" que a pessoa ainda não marcou hoje (`vistos`, os ids), na
    ordem do mais urgente, até o teto. {"itens", "restam" (os não marcados que ficaram de fora), "total" (os não
    marcados)}."""
    teto = TETO_LEMBRETE if teto is None else teto
    vistos = set(vistos or ())
    falta = [x for x in itens if x["lista"] == "tem_que_fazer" and x["id"] not in vistos]
    return {"itens": falta[:teto], "restam": max(0, len(falta) - teto), "total": len(falta)}


def guardados(cfg, usina_ids, dia: str) -> dict:
    """{usina_id: o registro do diagnóstico}: o de hoje que deu certo; sem ele (ou com o erro dos últimos 20 minutos), o
    último que deu certo de até `MAX_DIAS_ANTERIOR` dias; senão None. Só lê o disco: nunca pega a trava nem manda fazer
    (o "só ler" do Painel, 29/11/2026: "Para não ficar gastando token à toa")."""
    out = {}
    for uid in usina_ids:
        d = DG.guardado(cfg, uid, dia)
        if not (d and d.get("ok")):
            d = DG.anterior(cfg, uid, dia)
        out[int(uid)] = d
    return out
