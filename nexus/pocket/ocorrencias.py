"""As Ocorrências do COS no Nexus Pocket (27/12/2026): a lista enxuta (as em andamento e as normalizadas do mês) e a ficha de
uma, com o texto já pronto. Puro, sem Flask e sem rede: quem lê é a rota (nexus/torres/cos), e a conta é a de
`cos/normalizacoes.py`. Daqui só sai o que vai ao celular.
- A LISTA não leva nome de pessoa nem o texto livre do turno: só a ficha, uma por vez.
- A chave é o `registro` da Ronda COS, e não a OS: há ocorrência sem OS.
- A usina é a do Registro mestre (`usinas_de(item)` -> [usina_id]); a que não liga sai com o nome que o COS escreveu."""
import re

from ..cos import normalizacoes as NO

POR_PAGINA = 30
# "sem gerar" sai do TIPO da falha (o desligamento para o equipamento), e não de uma leitura: sem a resposta, só o tempo
GERACAO_NA_LINHA = {"sim": ("sem gerar", "critico"), "conferir": ("a conferir", "alerta")}
GERACAO_NA_FICHA = {"sim": ("Parou", "critico"), "conferir": ("A conferir", "alerta"),
                    "na_volta": ("O COS responde na volta", "")}
_NOTA_COM_HORA = re.compile(r"^(\d{2}/\d{2} \d{2}:\d{2}) · (.+)$", re.S)


def _hora(d) -> str:
    return d.strftime("%d/%m %H:%M") if d else ""


def _equip(nomes: list) -> str:
    return ", ".join(nomes[:2]) + (f" e mais {len(nomes) - 2}" if len(nomes) > 2 else "")


def _maiuscula(t: str) -> str:
    return t[:1].upper() + t[1:]


def _usina(i: dict, usinas: list, nomes: dict) -> str:
    return ", ".join(x for x in (nomes.get(u) for u in usinas) if x) or i["usina"]


def _status_da_os(i: dict, panorama_lido: bool) -> dict | None:
    """O status da OS no Fracttal: {"texto", "tom", "det"}, ou None (sem OS, ou não deu para saber)."""
    if not i["os"]:
        return None
    if i["situacao"] == "andamento":
        f = i["fracttal"]
        # sem o Panorama das OS abertas, `_fracttal_andamento` diz "Fechada" da OS que ninguém leu
        if not f["rotulo"] or (f["filtro"] == "fechada" and not panorama_lido):
            return None
        return {"texto": f["rotulo"], "tom": "" if f["tom"] == "neutro" else f["tom"], "det": f["det"]}
    if not i["aberta"]:
        return {"texto": "Fechada", "tom": "ok", "det": "finalizada ou cancelada"}
    dias = i["aberta_ha_dias"]
    det = "" if dias is None else "a usina voltou há menos de um dia" if not dias else \
        f"aberta {dias} {'dia' if dias == 1 else 'dias'} depois da volta"
    return {"texto": f"{i['status']} {i['pct']}%", "tom": "critico" if (dias or 0) >= 7 else "alerta", "det": det}


def separar(leitura, em_andamento, agora, mes: str = "") -> tuple[list, list]:
    """(as em andamento, as normalizadas do mês da volta), na ordem da tela do computador: das mais novas para as mais
    antigas. O mesmo resultado do `NO.painel` sem filtro, com três diferenças: as em andamento saem mesmo sem a leitura das
    normalizadas (o painel devolve None) e em qualquer mês, e o item só se monta para o mês pedido, e não para todos."""
    cruas = ((leitura.dados if leitura else None) or {}).get("itens") or []
    pedido = NO.mes_pedido(mes, agora)
    _k, _rot, desde, ate = next(m for m in NO.meses(agora) if m[0] == pedido)
    valem = [n for n in cruas if n.get("normalizada") is not False]          # a desfeita voltou a aberta: fora
    ja = {str(n.get("registro")) for n in valem}
    fechadas = [NO._item(n, agora) for n in valem if (d := NO._data_da(n)) and desde <= d < ate]
    fechadas.sort(key=lambda i: i["data"], reverse=True)
    return [i for i in em_andamento or () if i["registro"] not in ja], fechadas


def linha(i: dict, usinas: list, nomes: dict, panorama_lido: bool = True) -> dict:
    out = {"registro": i["registro"], "usinas": usinas, "usina": _usina(i, usinas, nomes), "falha": i["falha"],
           "equipamentos": _equip(i["equipamentos"]), "os": i["os"]}
    if i["situacao"] == "andamento":
        det, tom = GERACAO_NA_LINHA.get(i["geracao"], ("" if i["fora"] is None else "e contando", ""))
        st = _status_da_os(i, panorama_lido)
        return {**out, "tempo": i["fora_txt"], "tempo_det": det, "tom": tom,
                "quando": _maiuscula(i["etapa"]) + (f", aguarda {i['aguardando']}" if i["aguardando"] else ""),
                # a tela do inversor (Tempo real) procura aqui a ocorrência aberta dele
                "equip_todos": i["equipamentos"], "os_status": st["texto"] if st else ""}
    real = i["hora_real"]
    return {**out, "tempo": i["fora_txt"] if real else "sem hora real",
            "tempo_det": "fora" if real and i["fora"] is not None else "", "tom": "",
            "quando": f"Voltou {_hora(i['volta'])}" if i["volta"] else "Voltou, sem a hora"}


def lista(leitura, em_andamento, agora, usinas_de, nomes: dict, usina: int | None = None, mes: str = "", pagina: int = 1,
          panorama_lido: bool = True) -> dict:
    """{"andamento": {"total", "linhas"}, "normalizadas": {"total", "pagina", "paginas", "por_pagina", "linhas"}}. As
    normalizadas vêm da 1ª página até a pedida: juntar no celular a 1ª nova com as velhas deixava buraco no meio e a
    ocorrência desfeita na lista."""
    abertas, fechadas = separar(leitura, em_andamento, agora, mes)
    if usina is not None:
        abertas = [i for i in abertas if usina in usinas_de(i)]
        fechadas = [i for i in fechadas if usina in usinas_de(i)]
    paginas = max(1, -(-len(fechadas) // POR_PAGINA))
    pagina = min(max(1, pagina), paginas)
    corte = fechadas[:pagina * POR_PAGINA]
    return {"andamento": {"total": len(abertas), "linhas": [linha(i, usinas_de(i), nomes, panorama_lido) for i in abertas]},
            "normalizadas": {"total": len(fechadas), "pagina": pagina, "paginas": paginas, "por_pagina": POR_PAGINA,
                             "linhas": [linha(i, usinas_de(i), nomes) for i in corte]}}


def achar(registro: str, leitura, em_andamento, agora) -> dict | None:
    """A ocorrência pelo `registro`, em qualquer mês da memória. A normalizada vence a em andamento (a fotografia é da
    hora), e a desfeita não conta como normalizada."""
    for n in ((leitura.dados if leitura else None) or {}).get("itens") or []:
        if str(n.get("registro")) == registro and n.get("normalizada") is not False:
            return NO._item(n, agora)
    return next((i for i in em_andamento or () if i["registro"] == registro), None)


def ficha(i: dict, usinas: list, nomes: dict, panorama_lido: bool = True) -> dict:
    aberta = i["situacao"] == "andamento"
    ger = GERACAO_NA_FICHA.get(i["geracao"]) if aberta else \
        {True: ("Parou", "critico"), False: ("Não parou", "")}.get(i["geracao_parou"])
    como = "" if i["declarada_por"] in ("", "—") else i["declarada_por"]
    notas = []
    for t in i["notas"]:
        m = _NOTA_COM_HORA.match(t) if aberta else None      # só a última nota da fotografia traz a hora na frente
        notas.append({"hora": m.group(1), "texto": m.group(2)} if m else {"hora": "", "texto": t})
    return {
        "registro": i["registro"], "situacao": i["situacao"], "falha": i["falha"], "usinas": usinas,
        "usina": _usina(i, usinas, nomes), "equipamentos": i["equipamentos"],
        "tempo_rotulo": "Fora há" if aberta else "Ficou fora",
        "tempo": i["fora_txt"] if aberta or i["hora_real"] else "Sem hora real",
        "tom": GERACAO_NA_LINHA.get(i["geracao"], ("", ""))[1] if aberta else "",
        "inicio": _hora(i["inicio"]), "volta": _hora(i["volta"]),
        "volta_como": ", ".join(x for x in ("hora corrigida" if i["fim_corrigido"] else "", como) if x),
        "etapa": _maiuscula(i["etapa"]) if aberta else "", "aguardando": _maiuscula(i["aguardando"]) if aberta else "",
        "geracao": {"texto": ger[0], "tom": ger[1]} if ger else None,
        "protecoes": ", ".join(i["protecoes"]), "operador": i["operador"], "tecnico": i["tecnico"],
        "os": i["os"], "os_relacionadas": i["os_relacionadas"], "os_status": _status_da_os(i, panorama_lido),
        "status_card": i["status_card"], "acao": i["acao"], "descricao": i["descricao"], "notas": notas}
