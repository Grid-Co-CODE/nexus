"""Quem é gestor de contrato (Visão do gestor, 30/11/2026), pronto na memória para o portão.

Levi, 30/11/2026: "só vai aparecer para administradores e gestores de contrato". Não há setor de gestor de contrato: a
pessoa é gestora quando o `gestor_contrato_id` de alguma usina MOBILIZADA do cadastro é ela. A ligação login -> pessoa é
SÓ pelo e-mail exato da ficha (revisão de 30/11/2026: acesso por nome não vale; o `visao.pessoa_do_login`, que cai no nome,
serve ao filtro do Fracttal, não a isto).

O `setor_telas.acesso` roda a cada pedido de todo mundo, então isto nunca espera o banco nem decifra a tabela de pessoas
no pedido (medido: 7,5 ms por pedido, lendo e decifrando 400 fichas, antes; ver o relatório da tarefa): uma lista pronta
{e-mail: (pessoa_id, nome)} só dos gestores, montada dos livros do cadastro (a mesma cópia de 2 min da `visao`) e guardada
por 10 min. Fria, responde "não" e a monta por trás (como a Zeladoria, `zeladoria/acesso.py`); vencida, vale a velha
enquanto a nova vem. Quem pode esperar (a rota da própria tela, que não é o portão) pede `esperar=True`. Nos testes
(`TESTING`) monta na hora."""
from __future__ import annotations

import json
import logging
import threading
import time

from . import visao

_log = logging.getLogger("nexus.campo.gestores")
TTL_S = 600                 # 10 min: gestor novo no cadastro entra em até isso (o administrador ainda vê tudo)
RECARGA_S = 30              # a montagem por trás não se repete mais que uma vez a cada 30 s (falha ou não)
_ESTADO = {"em": 0.0, "pedido_em": 0.0, "por_email": {}, "montando": False}
_TRAVA = threading.Lock()


def esquecer() -> None:
    with _TRAVA:
        _ESTADO.update(em=0.0, pedido_em=0.0, por_email={}, montando=False)


def _montar(app) -> dict:
    """{e-mail minúsculo: (pessoa_id, nome)} dos gestores de contrato de usina mobilizada. Só decifra a ficha de quem é
    gestor (uma dúzia), nunca a tabela inteira. Ficha sem e-mail não entra: sem e-mail não há acesso."""
    from ..cadastro.cifra import CifraErro, Cofre
    from ..dados import fatos as D
    chave = app.config.get("NEXUS_CHAVE_CADASTRO")
    if not chave:
        return {}
    hoje = visao._agora().date().isoformat()
    gestores = {D._id(u.get("gestor_contrato_id")) for u in visao._livro("cadastro_nexus", "usinas")
                if visao._mobilizada(u, hoje)} - {None, 0}
    cofre, saida = Cofre(chave), {}
    for p in visao._livro("cadastro_nexus", "pessoas"):
        pid = D._id(p.get("pessoa_id"))
        if pid not in gestores or not p.get("sensivel_cifrado") or str(p.get("excluido") or "").strip().lower() == "sim":
            continue
        try:
            s = json.loads(cofre.decifrar(p["sensivel_cifrado"], f"banco/pessoas/{pid}"))
        except (CifraErro, ValueError):
            continue
        email = str(s.get("email") or "").strip().lower()
        if email:
            saida[email] = (pid, visao.nome_curto(s.get("nome_padrao") or s.get("nome")))
    return saida


def _atualizar(app) -> None:
    try:
        with app.app_context():
            novo = _montar(app)
        with _TRAVA:
            _ESTADO.update(em=time.time(), por_email=novo)
    except Exception as e:      # noqa: BLE001 — sem ler o cadastro vale a lista velha (ou vazia: ninguém ganha acesso)
        _log.warning("gestores: não consegui montar a lista de gestores (%s)", type(e).__name__)
    finally:
        with _TRAVA:
            _ESTADO["montando"] = False


def _pronto(app, esperar: bool) -> dict:
    agora = time.time()
    with _TRAVA:
        if agora - _ESTADO["em"] < TTL_S:
            return _ESTADO["por_email"]
        sincrono = esperar or bool(app.config.get("TESTING"))
        if _ESTADO["montando"] or (not sincrono and agora - _ESTADO["pedido_em"] < RECARGA_S):
            return _ESTADO["por_email"]
        _ESTADO.update(montando=True, pedido_em=agora)
    if sincrono:
        _atualizar(app)
    else:
        try:
            threading.Thread(target=_atualizar, args=(app,), daemon=True, name="nexus-gestores").start()
        except Exception as e:      # noqa: BLE001 — revisão final, 01/12/2026: sem isto `montando` ficava True para sempre
            with _TRAVA:
                _ESTADO["montando"] = False
            _log.warning("gestores: a montagem por trás não partiu (%s)", type(e).__name__)
    return _ESTADO["por_email"]


def gestor_do_login(app, email: str | None, esperar: bool = False) -> dict | None:
    """{"pessoa_id", "nome"} se o e-mail é exatamente o da ficha de um gestor de contrato de usina mobilizada; senão None.
    Sem e-mail, nunca. `esperar=False` (o portão): lista fria = None e a montagem vai por trás."""
    e = str(email or "").strip().lower()
    if not e:
        return None
    app = getattr(app, "_get_current_object", lambda: app)()      # o thread de fundo não tem o contexto do pedido
    achado = _pronto(app, esperar).get(e)
    return {"pessoa_id": achado[0], "nome": achado[1]} if achado else None
