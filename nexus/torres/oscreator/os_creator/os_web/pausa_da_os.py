"""A pausa da OS no card (10/12/2026), do livro do App (`nexus/campo/pausas_app.py`).

O caso: um supervisor abriu o card da OS 15919 e viu "Em Processo", 0% feito, nenhum sinal de que o técnico a
pausou em 09/10 esperando a peça ("to com essa OS pausada pelo operador, mas na visão do supervisor consta como em
execução"). O status do Fracttal está certo (a OS segue Em Processo: a pausa é da TAREFA, e o Fracttal não guarda o
porquê); o card passa a dizer que está pausada, desde quando e por quê, da mesma fonte da Visão do responsável e da Minha
equipe. Uma leitura do banco a cada 2 min serve todos os cards (nenhum pedido ao Fracttal). Sem o livro ou sem a OS nele,
o card é o de sempre.
"""
import logging
import os
import threading
import time

log = logging.getLogger(__name__)
TTL_S = 120
_TRAVA = threading.Lock()
_MEMO = {"t": 0.0, "por": None}


def _ler() -> dict:
    from nexus.campo import pausas_app as PA
    from nexus.dados import livros
    from nexus.dados.conexao import banco
    base, sessao = banco()
    try:
        from flask import current_app
        chave = current_app.config.get("NEXUS_PESSOA_HMAC") or os.environ.get("NEXUS_PESSOA_HMAC")
    except RuntimeError:            # fora de um pedido
        chave = os.environ.get("NEXUS_PESSOA_HMAC")
    return PA.por_os(livros.ler(base, sessao, PA.LIVRO, PA.ABA), chave)


def da_os(folio) -> dict | None:
    """A pausa da OS (`pausas_app.resumo` + `lista`, as tarefas pausadas) ou None (não está pausada, ou sem a leitura)."""
    try:
        n = int(float(str(folio or "").strip()))
    except ValueError:
        return None
    with _TRAVA:
        if _MEMO["por"] is None or time.time() - _MEMO["t"] >= TTL_S:
            try:
                _MEMO.update(por=_ler(), t=time.time())
            except Exception as e:      # noqa: BLE001 — sem o livro, o card é o de sempre (o recado fica no log)
                log.warning("pausa da OS: não li o livro do App (%s): %s", type(e).__name__, str(e)[:160])
                _MEMO.update(por={}, t=time.time() - TTL_S + 30)    # tenta de novo em 30 s, não a cada card
                return None
        lst = _MEMO["por"].get(n)
    if not lst:
        return None
    from nexus.campo import pausas_app as PA
    return {**PA.resumo(lst), "lista": lst}


def esquecer() -> None:
    """Zera a memória (os testes)."""
    with _TRAVA:
        _MEMO.update(t=0.0, por=None)
