"""Ligar peças do catálogo a um almoxarifado (01/12/2026, PCM → Almoxarifado → Ligar peças).

Por quê: os almoxarifados novos nascem vazios no Fracttal (os da Apolo, Iramaia II, Gravatá II, Rio do Peixe I e II e Ibipeba,
em 01/12/2026), e o inventário do App só lista a peça LIGADA ao almoxarifado: sem nenhuma, o técnico vê "Almoxarifado vazio" e a
baixa da peça na OS não acha nada. Ligar só se fazia na tela do Fracttal; o Levi perguntou se o PCM podia fazer pelo Nexus e
respondeu "Pode fazer".

O caminho (`ligar`, um clique para até `MAX_POR_VEZ` peças):
1. relê o almoxarifado no Fracttal (a lista, com o ativo e o modo, e as peças já ligadas) e valida;
2. liga cada peça que falta, uma por uma, pela MESMA porta que a Transferência usa no destino (`estoque.ligar`: saldo, mínimo e
   máximo em 0; só o acordado vai ao Fracttal, a decisão de 26/10/2026). A peça que já está ligada não vai de novo;
3. relê o almoxarifado e só dá por ligada a peça que a releitura mostra;
4. anota no livro do inventário (`peca_ligada`, e `peca_ligada_falha` com o motivo), que a Auditoria mostra.

As regras, com o caso que as criou:
- **A peça é do catálogo do App** (a varredura diária do Fracttal, `nomes_do_app`): o Nexus não liga um ID que não conhece.
- **O almoxarifado ativo, no modo 0 e sem a vez presa por uma gravação de contagem** (`transferencia._livre`, a mesma regra).
- **O "não" do Fracttal para na hora**: o que ficou ligado antes fica, e a tela diz o que foi e o que não foi. A resposta que não
  veio também para: a peça pode ter sido ligada, e a releitura do próximo pedido mostra (a ligação repetida o Fracttal recusa).
- **Só no servidor** (`requisicoes.so_no_servidor`, o mesmo portão da Transferência e da gravação da contagem).
- **Nome de gente** só na tela do PCM; o livro guarda a pessoa como código (`quem.colunas`).
"""
from __future__ import annotations

import logging

from ...dados import almoxarifado as A
from . import estoque as E
from .erros import Conflito
from .requisicoes import Falhou, _certo, _motivo, _status, so_no_servidor
from .transferencia import _anotar, _cols, _livre, nomes_do_app

log = logging.getLogger(__name__)
MAX_POR_VEZ = 30                         # cada peça é um pedido ao Fracttal (a cota de 200 por minuto é da empresa inteira)
TIPOS = ("peca_ligada", "peca_ligada_falha")

__all__ = ["Falhou", "MAX_POR_VEZ", "ligar", "nomes_do_app", "pecas_para_ligar"]


def _id_almox(v) -> str:
    t = A._id(v)
    if not t.isdigit():
        raise ValueError("Escolha o almoxarifado: recarregue a página se a lista sumiu. Nada foi enviado.")
    return t


def pecas_para_ligar(estoque, itens: dict, almox) -> list[dict]:
    """As peças do catálogo do App (`itens`, {id: {codigo, nome}}) que ainda NÃO estão ligadas ao almoxarifado, lido no Fracttal
    na hora (`estoque.ler`), em ordem de código: `[{"id", "codigo", "nome"}]`."""
    ligadas = set(estoque.ler(_id_almox(almox)))
    out = [{"id": str(i), "codigo": A._txt(p.get("codigo")) or str(i), "nome": A._txt(p.get("nome"))}
           for i, p in (itens or {}).items() if str(i).isdigit() and str(i) not in ligadas]
    return sorted(out, key=lambda x: (x["codigo"], x["id"]))


def _escolhidas(itens, catalogo: dict) -> list[str]:
    ids = []
    for v in itens or []:
        t = A._id(v)
        if t.isdigit() and t not in ids:
            ids.append(t)
    if not ids:
        raise ValueError("Escolha ao menos uma peça. Nada foi enviado.")
    if len(ids) > MAX_POR_VEZ:
        raise ValueError(f"No máximo {MAX_POR_VEZ} peças por vez (cada uma é um pedido ao Fracttal). Nada foi enviado.")
    fora = [i for i in ids if i not in catalogo]
    if fora:
        raise ValueError(f"Peça fora do catálogo do App ({', '.join(fora[:3])}): recarregue a página. Nada foi enviado.")
    return ids


def _plural(n: int, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}"


def ligar(cfg, estoque, ctx: dict, almox, itens, *, quem_: dict) -> dict:
    """Liga as peças escolhidas ao almoxarifado (os passos do módulo). `{"ok", "confirmada", "mensagem", "ligadas",
    "ja_estavam"}`. Recusa antes de gravar (`Conflito` ou `ValueError`); `Falhou` (com o status da ponte) a peça que o
    Fracttal não ligou ou cuja resposta não veio, com o que ficou feito antes dela."""
    so_no_servidor(cfg)
    aid = _id_almox(almox)
    a = ctx["almoxes"].get(aid)
    if a is None:
        raise Conflito(f"O almoxarifado {aid} não está na lista do Fracttal: recarregue a página. Nada foi enviado.")
    _livre(cfg, a, "destino")
    catalogo = {str(k): v for k, v in (ctx.get("itens") or {}).items()}
    ids = _escolhidas(itens, catalogo)
    ja = set(estoque.ler(aid))
    ja_estavam = [i for i in ids if i in ja]
    base = _cols(ctx, quem_, aid)
    eventos, feitas = [], []

    def ev(tipo, i, **mais):
        eventos.append({"tipo": tipo, **base, "id_item": i, "codigo": (catalogo[i].get("codigo") or "")[:60] or None,
                        "de_qtd": None, "para_qtd": 0, "dados": {"almoxarifado": a["nome"], **mais}})

    for i in (x for x in ids if x not in ja):
        try:
            estoque.ligar(aid, i)
        except Exception as ex:      # noqa: BLE001 — o "não" do Fracttal, a pausa, o login ou a resposta que não veio
            relidas = set(estoque.ler(aid)) if feitas else set()
            for f in feitas:
                if f in relidas:
                    ev("peca_ligada", f)
            if not isinstance(ex, (E.Limite, E.SemLogin)):
                ev("peca_ligada_falha", i, motivo=_motivo(ex))
            aviso = _anotar(cfg, eventos) if eventos else ""
            codigo = catalogo[i].get("codigo") or i
            feito = f"{_plural(len(feitas), 'peça ligada', 'peças ligadas')} antes. " if feitas else "Nenhuma peça ligada. "
            incerto = "" if _certo(ex) else " A resposta não veio, e ela pode ter sido ligada: recarregue a lista."
            raise Falhou(f"{feito}O Fracttal não ligou {codigo} a {a['nome']} ({_motivo(ex)}).{incerto}{aviso}",
                         _status(ex), ex) from ex
        feitas.append(i)
    relidas = set(estoque.ler(aid))
    confirmadas = [i for i in feitas if i in relidas]
    for i in confirmadas:
        ev("peca_ligada", i)
    aviso = _anotar(cfg, eventos) if eventos else ""
    partes = [f"{_plural(len(confirmadas), 'peça ligada', 'peças ligadas')} a {a['nome']}, com saldo, mínimo e máximo 0."]
    if ja_estavam:
        partes.append(f"{_plural(len(ja_estavam), 'já estava ligada', 'já estavam ligadas')}.")
    nao_vistas = [i for i in feitas if i not in relidas]
    if nao_vistas:
        partes.append(f"{_plural(len(nao_vistas), 'não apareceu', 'não apareceram')} na releitura do Fracttal: confira lá.")
    log.info("ligar peças: %s ligadas ao almoxarifado %s", len(confirmadas), aid)
    return {"ok": True, "confirmada": not nao_vistas, "mensagem": " ".join(partes) + aviso, "ligadas": confirmadas,
            "ja_estavam": ja_estavam}


HISTORICO_N = 30


def historico(cfg, nomes: dict | None = None, n: int = HISTORICO_N) -> dict:
    """As últimas ligações pelo Nexus (`{"linhas", "erro"}`), do livro do inventário, da mais nova à mais velha: quando, o
    almoxarifado (o nome da varredura; sem ele, o ID), a peça e a situação. Não fala com o Fracttal. O livro que não se lê vira
    o erro, nunca "nenhuma"."""
    from ...dados import fato_inventario as F
    from .revisao import _hora
    try:
        eventos = F.ler(cfg)[F.ABA_EVENTO]
    except F.Recusada as ex:
        return {"linhas": [], "erro": str(ex)}
    nomes = nomes or {}
    itens, almox = nomes.get("itens", {}), nomes.get("almox", {})
    linhas = []
    for e in reversed(eventos):
        t = A._txt(e.get("tipo"))
        if t not in TIPOS:
            continue
        aid, item = A._id(e.get("id_almoxarifado")), A._id(e.get("id_item"))
        linhas.append({"quando_txt": _hora(e.get("quando")), "almox": almox.get(aid) or f"Almoxarifado {aid}",
                       "peca": A._txt(e.get("codigo")) or (itens.get(item) or {}).get("codigo") or item,
                       "peca_nome": (itens.get(item) or {}).get("nome", ""), "ok": t == "peca_ligada",
                       "situacao": "Ligada" if t == "peca_ligada" else "Não ligada"})
        if len(linhas) >= n:
            break
    return {"linhas": linhas, "erro": ""}


def registrar(bp) -> None:
    from flask import current_app, render_template, session

    @bp.route("/pecas/ligar", endpoint="ligar_pecas")
    def ligar_pecas_tela():
        """A aba Ligar peças do Almoxarifado: a casca do formulário (a lista dos almoxarifados, as peças do catálogo que faltam
        e o Ligar vêm da ponte do login do Fracttal, por `fetch`) e as Últimas ligações, do livro."""
        from .. import telas
        from . import quem
        return render_template("pcm/ligar_pecas.html", pode=telas.pode_programar(),
                               com_pessoa=bool(quem.do_pedido().get("email")), max_por_vez=MAX_POR_VEZ,
                               historico=historico(current_app.config, nomes_do_app()),
                               aviso=session.pop("pcm_ligar_aviso", None))
