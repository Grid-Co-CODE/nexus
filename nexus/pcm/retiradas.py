"""As OS retiradas na criação da semana e o "Voltar à programação" (17/12/2026; o PCM, pelo Levi: "ter algum campo de OSs
que foram retiradas na criação da semana. Ele marca que não vai ter a OS X, mas o supervisor quer incluir na programação,
porém o PCM não consegue voltar para a programação. Trazer como reprogramada as OS que não entraram na programação ou por
que entraram na listagem das observações ou por que o robô não leu").

**De onde vem.** As observações da semana no Nexus (`insumos.observacoes`, as Observações do Gerar a semana), as mesmas que
o Publicar no App manda ao repositório do PCM: `OS; não` tira a OS inteira; `OS; ...; sem: tarefa, tarefa` tira só
aquelas tarefas. A linha que o motor não entende (`observacoes.ler_linha` com `problema`, as mesmas mensagens do motor)
vai à parte, como "o robô não leu". Na W51 eram 55 OS inteiras e 5 com `sem:`. Cada OS é cruzada com as tarefas do
Fracttal (a Gestão PCM): usina, tipo, quantas ainda abertas. A OS que já está na semana (a do "não" que voltou pelo
Fracttal, com a data programada dentro da semana) aparece como "já voltou".

**Voltar** (`linhas_de_volta`): a linha que o Quadro grava, pela mesma fila e confirmação (`quadro.linhas_da_fila` com
`voltam`). A OS inteira vira `OS; dia; ; turno`; as tarefas do `sem:` viram `OS; dia; ; turno; só: tarefas` (em mais de
uma linha quando passam de 300 caracteres, o teto do `quadro.problemas_das_linhas`). Na semana em curso o robô do PCM
traz do Fracttal a OS que a planilha não tem (STEP A2a do `atualizacao_semanal.py`, 17/12/2026) e ela entra como
Reprogramada; na semana que o Nexus gera, a linha nova substitui o `não` nas observações (`quadro.mesclar`).
"""
from collections import Counter

from . import observacoes as O

TETO_LINHA = 300
FECHADAS = ("finaliz", "conclu", "cancel")


def _nome(palavra: str) -> str:
    """ "[Grid Co.] - MPA - Inversor @ STB100-INVR1.11" -> "[Grid Co.] - MPA - Inversor · STB100-INVR1.11"."""
    nome, arroba, cod = str(palavra or "").rpartition("@")
    return f"{nome.strip()} · {cod.strip()}" if arroba and nome.strip() else str(palavra or "").strip()


def _aberta(estado) -> bool:
    e = str(estado or "").lower()
    return not any(x in e for x in FECHADAS)


def da_semana(texto: str, sem: dict | None, tarefas_fracttal: list | None) -> dict:
    """{"itens": [...], "nao_lidas": [...]} das observações da semana. Cada item: os, como ("inteira" ou "tarefas"),
    tarefas (as palavras do `sem:`), nomes (para a tela), linha (o número), bruta, porque, na_semana, usina, tipo,
    abertas, total, pode_voltar. A ordem: as que ainda podem voltar primeiro, pela OS."""
    na_semana = {str(r.get("os_id") or "").strip() for r in (sem or {}).get("rows") or []}
    na_semana |= {str(r.get("os_id") or "").strip() for r in (sem or {}).get("pendentes") or []}
    do_fracttal: dict[str, list] = {}
    for t in tarefas_fracttal or []:
        if isinstance(t, dict) and str(t.get("os") or "").strip():
            do_fracttal.setdefault(str(t["os"]).strip(), []).append(t)
    itens, vistos, nao_lidas = [], set(), []
    for n, regra in enumerate(O.ler(texto or ""), start=1):
        if regra.get("problema"):
            nao_lidas.append({"linha": n, "bruta": str(regra.get("bruta") or "").strip(), "problema": regra["problema"]})
            continue
        if regra.get("tipo") == "fora":
            como, palavras = "inteira", []
        elif regra.get("tipo") == "fixar" and regra.get("sem"):
            como, palavras = "tarefas", list(regra["sem"])
        else:
            continue
        os_s = str(regra["os"])
        if (os_s, como) in vistos:
            continue
        vistos.add((os_s, como))
        ts = do_fracttal.get(os_s, [])
        abertas = sum(1 for t in ts if _aberta(t.get("estado")))
        tipo = Counter(str(t.get("tipo") or "").strip() for t in ts if t.get("tipo")).most_common(1)
        usina = next((str(t.get("usina") or "").strip() for t in ts if t.get("usina")), "")
        voltou = como == "inteira" and os_s in na_semana
        # curto na tela; a linha inteira das observações vai no passar do mouse
        porque = '"não" nas observações' if como == "inteira" else '"sem:" nas observações'
        itens.append({"os": os_s, "como": como, "tarefas": palavras, "nomes": [_nome(p) for p in palavras],
                      "linha": n, "bruta": str(regra.get("bruta") or "").strip(), "porque": porque,
                      "na_semana": voltou, "usina": usina, "tipo": tipo[0][0] if tipo else "",
                      "abertas": abertas, "total": len(ts),
                      # sem o Fracttal (a Gestão PCM fora do ar) não dá para dizer que acabou: deixa voltar
                      "pode_voltar": not voltou and (abertas > 0 or not ts)})
    itens.sort(key=lambda i: (not i["pode_voltar"], int(i["os"]) if i["os"].isdigit() else 0))
    return {"itens": itens, "nao_lidas": nao_lidas}


def por_os(retiradas: dict) -> dict[str, dict]:
    """{OS: o item que pode voltar} (a OS com "não" e com "sem:" ao mesmo tempo: vale o da OS inteira)."""
    out: dict[str, dict] = {}
    for it in retiradas.get("itens") or []:
        if it["pode_voltar"] and (it["os"] not in out or it["como"] == "inteira"):
            out[it["os"]] = it
    return out


def linhas_de_volta(item: dict, dia: str, turno: str = "") -> list[str]:
    """As linhas de observação que trazem a retirada de volta no dia (e no turno)."""
    cab = f"{item['os']}; {dia}"
    if item["como"] == "inteira" or not item.get("tarefas"):
        return [f"{cab}; ; {turno}" if turno else cab]
    base = f"{cab}; ; {turno}; só: "
    linhas, atual = [], []
    for p in item["tarefas"]:
        if atual and len(base + ", ".join(atual + [p])) > TETO_LINHA:
            linhas.append(base + ", ".join(atual))
            atual = []
        atual.append(p)
    if atual:
        linhas.append(base + ", ".join(atual))
    return linhas
