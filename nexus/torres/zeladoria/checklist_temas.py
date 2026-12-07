"""Os temas da Nova solicitação (o OS Creator) como checklist do serviço de zeladoria (07/12/2026).

A zeladoria pedia cada serviço pela Nova solicitação com o tema da atividade ("Vegetação — inspeção inicial
(pré-roçagem)" e os outros); a lista é a mesma do OS Creator, editada pelo PCM na aba Temas e guardada no banco
(`temas_store`). Aqui só se lê: o serviço guarda uma cópia (`nexus/sso/checklist.py`). Só entram os temas que têm
checklist escrito (`solic_spec.existe`): os sem checklist dariam só os três itens da base."""
from __future__ import annotations

import logging

from ...sso import checklist as K

log = logging.getLogger(__name__)


def _spec(app):
    from ..oscreator import ponte as P
    P.clone(app)                                  # põe o `solic_spec` e o `temas_store` do clone no sys.path
    import solic_spec as sp
    import temas_store as ts
    ts.garantir()                                 # relê os temas do banco (o TTL do OS Creator); nunca levanta
    return sp


def temas(app) -> list[dict]:
    """[{"chave", "nome"}] na ordem da Nova solicitação. Levanta se o OS Creator não abrir."""
    sp = _spec(app)
    return [{"chave": k, "nome": n} for k, n in sp.temas() if sp.existe(k)]


def temas_da_tela(app) -> list[dict]:
    """Para o formulário do Novo serviço: a página abre mesmo sem os temas (o criar diz o erro)."""
    try:
        return temas(app)
    except Exception:                             # noqa: BLE001 — a lista some; o Criar recusa com a frase
        log.exception("Zeladoria: os temas da Nova solicitação não abriram")
        return []


def checklist(app, chave: str) -> dict | None:
    """A cópia do tema para o serviço (`checklist.do_tema`), ou None se o tema não existe (mais)."""
    sp = _spec(app)
    nome = dict(sp.temas()).get(chave)
    if not nome or not sp.existe(chave):
        return None
    return K.do_tema(chave, nome, sp.subtarefas(chave), [b["desc"] for b in sp.BASE])


def escolher(app, escolha: str, servico: str) -> dict | None:
    """O checklist do Novo serviço: "" é o automático pela atividade, "-" é sem checklist, o resto é a chave do tema.
    Levanta `checklist.Invalido` com a frase para a tela."""
    escolha = str(escolha or "").strip()
    if escolha == "-":
        return None
    try:
        lista = temas(app)
    except Exception:                             # noqa: BLE001
        log.exception("Zeladoria: os temas da Nova solicitação não abriram")
        raise K.Invalido("Os temas do checklist não abriram agora. Tente de novo, ou escolha Sem checklist.", 503) \
            from None
    if escolha:
        if escolha not in {t["chave"] for t in lista}:
            raise K.Invalido("Escolha o checklist na lista.")
        chave = escolha
    else:
        chave = (K.tema_da_atividade(lista, servico) or {}).get("chave")
    return checklist(app, chave) if chave else None
