"""Quem é técnico de campo no Nexus (a visão do técnico, 25/12/2026), pronto na memória para o portão.

Levi: o técnico entra no Nexus pelo computador e vê só as usinas dele. Técnico = quem tem ao menos uma usina no papel
`executa` valendo hoje (`pcm/atribuicoes.py`, a tela PCM › Técnicos por usina, a mesma lista que o App de Campo segue).
A ligação login -> pessoa é SÓ pelo e-mail exato de UMA ficha do cadastro, como na Visão do gestor (`gestores.py`) e no
registro do aparelho: nome igual não abre as usinas de outra pessoa.

O portão roda a cada clique. A lista vale 5 min e, vencida, segue valendo enquanto a nova vem por trás. Só a 1ª leitura
espera, e só quem não tem setor chega aqui (`setor_telas.acesso`): sem a espera, o técnico que abrisse o Nexus logo depois
de um deploy leria "Sem setor". A leitura vai sempre por trás e a espera tem prazo (`ESPERA_S`, contado do começo dela):
com o banco lento, vários técnicos entrando juntos não prendem as threads que atendem o resto do Nexus."""
from __future__ import annotations

import json
import logging
import threading
import time

from . import visao

_log = logging.getLogger("nexus.campo.tecnicos")
TTL_S = 300                 # o PCM tirou a usina: a pessoa deixa de ver em até isso
RECARGA_S = 30              # a leitura que falhou não se repete a cada clique
ESPERA_S = 8                # o mesmo prazo das outras leituras do portão (`setor_telas.PRAZO_S`)
_VAZIO = {"por_email": {}, "por_id": {}, "usinas": {}, "codigo": {}, "equipe": {}}
_ESTADO = {"em": 0.0, "tentou_em": 0.0, **_VAZIO}
_TRAVA = threading.Lock()   # uma montagem por vez
_ACABOU = threading.Event() # a montagem em curso terminou, bem ou mal: solta quem espera a 1ª


class SemLeitura(RuntimeError):
    """O cadastro ou as atribuições nunca foram lidos: "não sei quem é" não é "não é técnico"."""


def limpar() -> None:
    _ESTADO.update(em=0.0, tentou_em=0.0, **_VAZIO)


def _montar(cfg) -> dict:
    """{"por_email": {e-mail: pessoa_id}, "por_id": {pessoa_id: nome}, "usinas": {pessoa_id: {usina_id}},
    "codigo": {pessoa_id: o código dela nos livros do App}, "equipe": {pessoa_id: a equipe da ficha}}. O e-mail repetido em duas
    fichas não é de ninguém, também quando a outra ficha não é de técnico: senão ela abriria a visão dele."""
    from ..cadastro.cifra import CifraErro, Cofre
    from ..cadastro.ligacao_campo import codigo_da_pessoa
    from ..dados import fatos as D
    from ..pcm import atribuicoes as AT
    est = AT.ler(cfg)
    if est.get("erro") and not est.get("lido_em"):
        raise SemLeitura(est["erro"])
    usinas: dict[int, set] = {}
    for (uid, pid, _papel), x in AT.atuais(est, AT.hoje_id()).items():
        if x.get("status") == "vale":
            usinas.setdefault(pid, set()).add(uid)
    fichas = visao._livro("cadastro_nexus", "pessoas")
    if not fichas:
        raise SemLeitura("o cadastro de pessoas veio vazio")
    cofre, por_id, emails, equipe = Cofre(cfg.get("NEXUS_CHAVE_CADASTRO")), {}, {}, {}
    for p in fichas:
        pid = D._id(p.get("pessoa_id"))
        if (not p.get("sensivel_cifrado") or str(p.get("excluido") or "").strip().lower() == "sim"
                or str(p.get("status") or "").strip().lower() == "desligado"):
            continue
        try:
            s = json.loads(cofre.decifrar(p["sensivel_cifrado"], f"banco/pessoas/{pid}"))
        except (CifraErro, ValueError):
            continue
        email = str(s.get("email") or "").strip().lower()
        if email:
            emails.setdefault(email, set()).add(pid)
        if pid in usinas:
            por_id[pid] = visao.nome_curto(s.get("nome_padrao") or s.get("nome")) or f"Pessoa {pid}"
            equipe[pid] = D._id(p.get("equipe_id"))
    por_email = {e: next(iter(ps)) for e, ps in emails.items() if len(ps) == 1 and ps <= por_id.keys()}
    return {"por_email": por_email, "por_id": por_id, "equipe": equipe,
            "usinas": {pid: us for pid, us in usinas.items() if pid in por_id},
            "codigo": {pid: codigo_da_pessoa(cfg.get("NEXUS_PESSOA_HMAC"), e) or "" for e, pid in por_email.items()}}


def _atualizar(app) -> None:
    try:
        with app.app_context():
            novo = _montar(app.config)
        _ESTADO.update(novo, em=time.time())
    except Exception as e:      # noqa: BLE001 — vale a lista velha; sem nenhuma, o chamador diz que é leitura
        _log.warning("técnicos: não consegui montar a lista (%s)", type(e).__name__)


def _por_tras(app) -> None:
    """Começa a montagem numa thread, se não há outra em curso e a última não acabou de falhar."""
    if time.time() - _ESTADO["tentou_em"] < RECARGA_S or not _TRAVA.acquire(blocking=False):
        return
    _ACABOU.clear()
    _ESTADO["tentou_em"] = time.time()

    def rodar():
        try:
            _atualizar(app)
        finally:
            _ESTADO["tentou_em"] = time.time()      # a falha demorada também conta os 30 s a partir do fim
            _TRAVA.release()
            _ACABOU.set()
    try:
        threading.Thread(target=rodar, daemon=True, name="nexus-tecnicos").start()
    except Exception:           # noqa: BLE001 — a thread que não partiu não pode deixar a trava presa
        _TRAVA.release()
        _ACABOU.set()


def _pronto(app) -> dict:
    app = getattr(app, "_get_current_object", lambda: app)()
    if _ESTADO["em"] and time.time() - _ESTADO["em"] < TTL_S:
        return _ESTADO
    if app.config.get("TESTING"):
        _atualizar(app)
    else:
        _por_tras(app)
        if not _ESTADO["em"] and _TRAVA.locked():
            _ACABOU.wait(max(0.0, _ESTADO["tentou_em"] + ESPERA_S - time.time()))
    if not _ESTADO["em"]:
        raise SemLeitura("não consegui ler os técnicos no banco")
    return _ESTADO


def tecnico_do_login(app, email: str | None) -> dict | None:
    """{"pessoa_id", "nome"} de quem entrou com este e-mail e executa em alguma usina; senão None."""
    e = str(email or "").strip().lower()
    if not e:
        return None
    est = _pronto(app)
    pid = est["por_email"].get(e)
    return {"pessoa_id": pid, "nome": est["por_id"][pid]} if pid else None


def lista(app) -> list[dict]:
    """[{"id", "nome", "usinas"}] em ordem de nome: a escolha do Modo técnico do administrador."""
    est = _pronto(app)
    return sorted(({"id": pid, "nome": n, "usinas": len(est["usinas"].get(pid) or ())} for pid, n in est["por_id"].items()),
                  key=lambda x: x["nome"].lower())


def usinas(app, pid) -> set[int]:
    """Os usina_id em que a pessoa executa hoje. Quem não está na lista não tem nenhuma: fecha, nunca abre tudo."""
    return set(_pronto(app)["usinas"].get(pid) or ()) if pid else set()


def codigo(app, pid) -> str:
    """O código da pessoa nos livros do App (o HMAC do e-mail): é por ele que se acham os pontos, a APR e a PT dela.
    "" sem a chave ou sem e-mail na ficha."""
    return str(_pronto(app)["codigo"].get(pid) or "") if pid else ""


def da_equipe(app, pid) -> dict:
    """{"equipe_id", "pessoas": {pessoa_id: nome}, "usinas": {usina_id}}: a equipe da pessoa, a da ficha do cadastro, e as
    usinas em que alguém dela executa (29/12/2026, Levi: "costuma ser de 1 a 3 pessoas, cheque as fontes"; medido nesse dia nos
    102 técnicos: 55 sozinhos, 44 em dupla e 3 num trio). Sem equipe na ficha, a pessoa sozinha."""
    est = _pronto(app)
    if pid not in est["por_id"]:
        return {"equipe_id": None, "pessoas": {}, "usinas": set()}
    eq = est["equipe"].get(pid)
    pessoas = {p: n for p, n in est["por_id"].items() if p == pid or (eq and est["equipe"].get(p) == eq)}
    return {"equipe_id": eq, "pessoas": pessoas, "usinas": set().union(*(est["usinas"].get(p) or () for p in pessoas))}
