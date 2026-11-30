# -*- coding: utf-8 -*-
"""As OS de coleta de cada usina no detalhe dos Furos de coleta (30/11/2026; Levi: "Eu também gostaria de ver se tem
algum OS de coleta em aberto ou que foi feito esse mês [...] criada ou finalizada naquele mês que a gente está
observando").

De onde vem: a lista central de OS do OS Creator (`os_central.atual()`), a que o servidor lê do Fracttal com a chave da
empresa (as novas a cada 3 min, as abertas de hora em hora; README do OS Creator, "A lista central de OS"). Aqui nada vai
ao Fracttal. No PC a lista não existe: a tela diz que a lista só existe no servidor.

O que é OS de coleta: as do card "Geração e ETM" do OS Creator (Performance), que têm título fixo com "Coleta e análise
de dados" ("[ETM] - ...", "[Usina] - ... de geração", "[Inversor x.y] - <o plano de coleta>"), e qualquer OS na estação
meteorológica da usina (a OS de ETM aberta por outro caminho também é "OS de ETM"). A cancelada não entra.

Qual usina: o ativo da OS tem o código da usina no começo ("RNGD-CTS100-ESTM1" é da usina "RNGD-CTS100", o `codigo` do
cadastro do Nexus, ligado à aba do BD pelo de-para; `furos_fonte.ler_cadastro`).

Qual mês: aberta agora (Em Processo ou Em Verificação), de qualquer data; ou criada no mês; ou concluída no mês. As datas
da lista são do Fracttal em UTC: o mês é o de Brasília.
"""
import datetime as dt
import re
import unicodedata

ABERTAS = (1, 2)              # Em Processo, Em Verificação (os_registro.STATUS)
CONCLUIDA, CANCELADA = 3, 4
_BRT = dt.timedelta(hours=-3)


def _norm(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()).strip()


def _brt(iso):
    """A data ISO do Fracttal (UTC, sem fuso) em Brasília; None sem data."""
    if not iso:
        return None
    try:
        d = dt.datetime.fromisoformat(str(iso)[:19])
    except ValueError:
        return None
    return d + _BRT if len(str(iso)) > 10 else d


def tipo_da_os(r):
    """"ETM", "Usina", "Inversor" ou "" (não é OS de coleta)."""
    t, a = _norm(getattr(r, "descricao", "")), _norm(getattr(r, "ativo", ""))
    codigos = " ".join(str(c) for c in getattr(r, "codigos", ()) or ()).upper()
    etm = t.startswith("[etm]") or "estacao meteorologica" in a or "-ESTM" in codigos
    coleta = "coleta" in t and "dados" in t
    if etm:
        return "ETM"
    if not coleta:
        return ""
    return "Usina" if t.startswith("[usina]") else "Inversor" if t.startswith("[inversor") else "Coleta"


def _usina_do_codigo(codigo, codigos_usina):
    c = str(codigo or "").strip().upper()
    while c:
        if c in codigos_usina:
            return c
        if "-" not in c:
            return None
        c = c.rsplit("-", 1)[0]
    return None


def os_de_coleta(lista, codigos, mes):
    """`lista` = a lista central (com `por_codigo_ativo`); `codigos` = {chave da usina na tela: código no cadastro};
    `mes` = "AAAA-MM". -> {chave: [OS, ...]} (só as usinas com alguma), cada OS um dict para a tela."""
    por_cod = {}
    for k, c in (codigos or {}).items():
        if c:
            por_cod.setdefault(str(c).strip().upper(), []).append(k)
    out, vistas = {}, {}
    for codigo, regs in (getattr(lista, "por_codigo_ativo", None) or {}).items():
        u = _usina_do_codigo(codigo, por_cod)
        if not u:
            continue
        for r in regs:
            if r.status_id == CANCELADA or str(r.folio) in vistas.setdefault(u, set()):
                continue
            tipo = tipo_da_os(r)
            if not tipo:
                continue
            criada, fim = _brt(r.data), _brt(r.data_fim)
            aberta = r.status_id in ABERTAS
            no_mes_c = bool(criada and criada.strftime("%Y-%m") == mes)
            no_mes_f = bool(r.status_id == CONCLUIDA and fim and fim.strftime("%Y-%m") == mes)
            if not (aberta or no_mes_c or no_mes_f):
                continue
            vistas[u].add(str(r.folio))
            item = {"folio": str(r.folio), "wid": r.id, "titulo": str(r.descricao or "").strip(), "tipo": tipo,
                    "status": r.status, "aberta": aberta, "criada": criada.strftime("%d/%m/%Y") if criada else "",
                    "fim": fim.strftime("%d/%m/%Y") if fim and r.status_id == CONCLUIDA else "",
                    "criada_no_mes": no_mes_c, "concluida_no_mes": no_mes_f,
                    "tecnico": " ".join(str(getattr(r, "atribuido_a", "") or "").split()),
                    "_ordem": (0 if aberta else 1, -(criada.timestamp() if criada else 0))}
            for k in por_cod[u]:
                out.setdefault(k, []).append(item)
    for lst in out.values():
        lst.sort(key=lambda x: x["_ordem"])
    return {k: [{a: b for a, b in x.items() if a != "_ordem"} for x in v] for k, v in out.items()}
