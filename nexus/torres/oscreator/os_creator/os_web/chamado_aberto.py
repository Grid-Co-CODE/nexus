"""O chamado em aberto de um ativo, para a Inspeção de chamados não abrir outro (25/11/2026).

A fonte é a mesma foto que o App de Campo lê desde a v333 (a ronda de trackers) e a v361 (a OS que não pergunta "ficou
resolvido em campo?" no ativo com chamado aberto): o livro `nexus_chamados_abertos · fato_chamado_aberto`, que o servidor
regrava de 10 em 10 minutos a partir da lista central de OS (`nexus/torres/oscreator/chamados_abertos.py`). Uma fonte só
para as duas pontas: o App e a web dizem a mesma coisa sobre o mesmo ativo.

O caso: uma corretiva de tracker ganhou duas cadeias de chamado (inspeção e administrativa) com 4 dias entre elas, porque
o "Abrir chamado" da web não olhava se o ativo já tinha uma.

A ESTRUTURA INTEIRA (29/12/2026, aprovado pelo Levi): nela o chamado em aberto é aviso, e não trava (`estrutura_inteira`). O
caso: a corretiva da NCU 2 de uma estrutura de trackers não abria chamado porque a estrutura já tinha um, de três TCUs de dois
meses antes. A estrutura é UM código para NCU, RSU, TCU e motor da usina toda, e a trava só olha o código. A pessoa vê os
chamados abertos (`detalhes`: do que é, com quem está) e confirma que é outra falha. É a MESMA regra do App de Campo
(`_ativo_estrutura_inteira`, v440): mudou num, muda no outro.

Sem a leitura (banco fora, livro que não abre): None, e a criação segue como antes. É a regra do App na OS ("não li" não
cala a pergunta); a do App na ronda, mais dura (503 e fila), é de quem não tem uma pessoa olhando a tela.
"""
from __future__ import annotations

import datetime as dt
import logging
import re
import threading
import time

import ativos_central

log = logging.getLogger(__name__)

TTL_S = 60            # a foto muda de 10 em 10 min; 1 min de memória poupa o banco quando a equipe cria várias seguidas
_MEMO = {"t": 0.0, "por": None}
_RX_ESTRUTURA = re.compile(r"ETKR\d+$")       # o tracker individual tem ponto depois do número (ETKR1.10, ETKR1.1.101)
_RX_INSPECAO = re.compile(r"Inspeção:\s*(\d+)")     # a cadeia da nota da administrativa
_TRAVA = threading.Lock()


def canon(code) -> str:
    """O código do ativo como o Nexus liga (o `_cod_canon` do App): sem espaço e em maiúsculas."""
    return re.sub(r"\s+", "", str(code or "")).upper()


def _num(v) -> str:
    """O nº da OS como texto: a API devolve tipado (20475.0) e vazio vira ''."""
    s = str(v if v is not None else "").strip()
    return s.split(".")[0] if re.fullmatch(r"\d+\.0+", s) else s


def _ler() -> dict:
    """{código canônico: {inspecao, adm, coluna}} da foto do banco."""
    from nexus.dados import fato_chamado_aberto as F
    from nexus.dados import livros
    from nexus.dados.conexao import banco
    base, sessao = banco()
    por = {}
    for linha in livros.ler(base, sessao, F.LIVRO, F.ABA):
        c = canon(linha.get("codigo"))
        if c:
            por[c] = {"inspecao": _num(linha.get("inspecao_folio")), "adm": _num(linha.get("adm_folio")),
                      "coluna": str(linha.get("coluna") or "")}
    return por


def do_ativo(code) -> dict | None:
    """O chamado em aberto do ativo ({inspecao, adm, coluna}) ou None (sem chamado, ou sem a leitura). O chamado aberto antes
    de o Fracttal pôr o cliente no código do ativo está com o código antigo: vale do mesmo jeito (25/12/2026)."""
    c = canon(code)
    if not c:
        return None
    with _TRAVA:
        if _MEMO["por"] is None or time.time() - _MEMO["t"] >= TTL_S:
            try:
                _MEMO.update(por=_ler(), t=time.time())
            except Exception as e:      # noqa: BLE001 — sem a foto, cria como antes (o recado fica no log)
                log.warning("chamado aberto: não li a foto do Nexus (%s): %s", type(e).__name__, str(e)[:160])
                return None
        por = _MEMO["por"]
        return por.get(c) or next((por[x] for x in ativos_central.codigos_da_os(c) if x in por), None)


def estrutura_inteira(ativo) -> bool:
    """O ativo é a estrutura inteira (de trackers ou fixa), e não um tracker: o código sem ponto E a descrição "Estrutura"."""
    a = ativo or {}
    return bool(_RX_ESTRUTURA.search(canon(a.get("code")))
                and str(a.get("description") or "").strip().lower().startswith("estrutura"))


def detalhes(code, ab) -> list:
    """Os chamados em aberto do ativo, do mais novo ao mais velho: [{folio, titulo, com, desde}]. Sai da lista central de OS (sem
    pedido ao Fracttal); a Inspeção que já tem a administrativa dela aberta é o mesmo chamado e não repete. `ab` = o de
    `do_ativo`: sem ele, lista vazia; sem a lista central, só o nº dele."""
    if not ab:
        return []
    achou, maes = {}, set()
    try:
        import os_central
        from nexus.dados import fato_chamado_aberto as F
        por = os_central.atual().por_codigo_ativo
        for r in (r for c in {str(code).strip(), *ativos_central.codigos_da_os(canon(code))} for r in por.get(c) or ()):
            adm = F.eh_acompanhamento(r)
            if r.status_id not in (F.EM_PROCESSO, F.EM_VERIFICACAO) or not (adm or F.eh_inspecao(r)):
                continue
            if adm:
                maes |= set(_RX_INSPECAO.findall(str(r.note or "")))
            achou[_num(r.folio)] = {"folio": _num(r.folio), "titulo": str(r.descricao or "").strip()[:200],
                                    "com": str(r.atribuido_a or "").strip(), "desde": _dia(r.data)}
    except Exception as e:              # noqa: BLE001 — sem o detalhe, o aviso sai com o nº
        log.warning("chamado aberto: não li a lista central (%s): %s", type(e).__name__, str(e)[:160])
        achou = {}
    out = [d for f, d in achou.items() if f not in maes]
    if not out:
        out = [{"folio": str(ab.get("adm") or ab.get("inspecao") or ""), "titulo": "", "com": "", "desde": ""}]
    return sorted(out, key=lambda d: int(d["folio"]) if d["folio"].isdigit() else 0, reverse=True)


def _dia(iso) -> str:
    """O dia em Brasília, "23/10/2026" (a lista central guarda a criação em UTC)."""
    try:
        d = dt.datetime.fromisoformat(str(iso)[:19]).replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return ""
    return d.astimezone(dt.timezone(dt.timedelta(hours=-3))).strftime("%d/%m/%Y")


def esquecer() -> None:
    """Zera a memória (os testes)."""
    with _TRAVA:
        _MEMO.update(t=0.0, por=None)
