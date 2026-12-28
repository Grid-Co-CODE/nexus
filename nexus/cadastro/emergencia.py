"""O livro das fichas de emergência das usinas (28/12/2026): o hospital, a UPA, os bombeiros, a polícia e o caminhão-pipa
de cada usina. Levi: "para que se caso aconteça alguma coisa, o COS saiba para onde ligar".

O administrador envia a planilha consolidada (Início › Usinas › Fichas de emergência: Conferir mostra o que entraria,
Gravar grava); o arquivo é lido na memória e descartado. `nexus_emergencia_usina · dim_emergencia_usina`: 1 linha = 1 usina.
A API do banco tem LEITURA ABERTA e a ficha traz endereço, telefone e nome de fornecedor: tudo só cifrado (Cofre, preso ao
usina_id), com a cifra estável: a ficha que não mudou sai igual e não ganha versão no banco. Em claro, o usina_id e a data.

Quem lê: a janela Emergência (`_emergencia.html`), por `fichas(app)`, que responde da memória. O nome e o cliente são os do
Registro mestre; a cidade, o endereço e a coordenada são os da ficha, com que a pesquisa achou os lugares e mediu as
distâncias.
"""
from __future__ import annotations

import io
import json
import threading
from datetime import datetime, timedelta, timezone

from flask import current_app

from ..dados import livros
from ..dados.conexao import banco as _banco
from ..inicio.copia import Copia
from . import emergencia_planilha as PL
from .acessos_usina import PERDA_MAX, Recusada, _cofre, _int, _quem, _txt

LIVRO, NOME_LIVRO = "nexus_emergencia_usina", "Nexus · a ficha de emergência de cada usina, cifrada"
ABA = "dim_emergencia_usina"
CAB = ("usina_id", "atualizado_em", "data_id", "pessoa_hmac", "conteudo_cifrado")
SISTEMA = "BD_Operações"          # o de-para que guarda o ID do BD (UFV-000) de cada usina
_BRT = timezone(timedelta(hours=-3))
_TRAVA = threading.Lock()


def _ctx(uid: int) -> str:
    return f"banco/emergencia_usina/{uid}"


def _do_banco(base, sessao) -> list[dict]:
    abas = livros.abas(base, sessao, LIVRO)
    return livros._linhas(base, sessao, abas[ABA]) if ABA in abas else []


def _abrir(cofre, linhas) -> dict:
    return {_int(l["usina_id"]): json.loads(cofre.decifrar(l["conteudo_cifrado"], _ctx(_int(l["usina_id"])))) for l in linhas}


# ── a planilha ───────────────────────────────────────────────────────────────────────
def _lida(conteudo: bytes, b) -> tuple[dict, list]:
    """({usina_id: ficha}, [as da planilha que o cadastro não tem])."""
    try:
        lidas = PL.ler(io.BytesIO(conteudo))
    except PL.PlanilhaInvalida as ex:
        raise Recusada(str(ex)) from None
    except Exception as ex:      # noqa: BLE001 — .xls antigo, .docx com outro nome, arquivo cortado
        raise Recusada(f"Não consegui abrir o arquivo como planilha .xlsx ({type(ex).__name__})") from None
    if not lidas:
        raise Recusada("A planilha não tem nenhuma usina")
    por_id = {_txt(d.get("chave_externa")).upper(): _int(d.get("usina_id")) for d in b.de_para if _txt(d.get("sistema")) == SISTEMA}
    fichas, fora = {}, []
    for f in lidas:
        uid = por_id.get(f["id_bd"].upper())
        if uid in b.por_id:
            fichas[uid] = f
        else:
            fora.append(f"{f['id_bd']} {f['nome']}")
    return fichas, fora


def _resumo(fichas: dict, fora: list, antes: dict, b) -> dict:
    nome = lambda ids: sorted(_txt(b.por_id[i].get("nome")) for i in ids if i in b.por_id)      # noqa: E731
    return {"total": len(fichas), "fora": fora,
            "novas": sum(1 for u in fichas if u not in antes), "mudam": sum(1 for u, f in fichas.items() if u in antes and antes[u] != f),
            "saem": nome(set(antes) - set(fichas)), "sem_ficha": nome(set(b.mobilizadas) - set(fichas)),
            "sem_hospital": nome(u for u, f in fichas.items() if not f["hospital"]["nome"] or f["hospital"]["nao_e"]),
            "sem_telefone": nome(u for u, f in fichas.items() if not f["hospital"]["tel"] and not f["upa"]["tel"])}


def conferir(conteudo: bytes, b) -> dict:
    """O que entraria, sem gravar nada."""
    fichas, fora = _lida(conteudo, b)
    return _resumo(fichas, fora, _abrir(_cofre(), _do_banco(*_banco())), b)


def gravar(conteudo: bytes, usuario, b) -> dict:
    """Troca o livro pelo que a planilha traz. A planilha com menos da metade das usinas do livro é recusada: o arquivo
    errado não apaga os telefones que já estão lá."""
    quem, cofre = _quem(usuario), _cofre()
    fichas, fora = _lida(conteudo, b)
    agora = datetime.now(timezone.utc)
    with _TRAVA:
        base, sessao = _banco()
        token = current_app.config["GRIDCO_SQL_TOKEN"]
        linhas = _do_banco(base, sessao)
        if not linhas and livros.existe(LIVRO, base=base, token=token, sessao=sessao):
            raise Recusada("O livro das fichas não veio na leitura do banco. Tente de novo em instantes")
        antes = _abrir(cofre, linhas)
        if len(fichas) < len(antes) * PERDA_MAX:
            raise Recusada(f"A planilha tem {len(fichas)} usinas e o livro tem {len(antes)}: parece o arquivo errado ou pela "
                           "metade. Nada foi gravado")
        res = _resumo(fichas, fora, antes, b)
        velhas = {_int(l["usina_id"]): l for l in linhas}
        novas = [[velhas[u].get(c) for c in CAB] if antes.get(u) == f else
                 [u, agora.strftime("%Y-%m-%dT%H:%M:%SZ"), int(agora.astimezone(_BRT).strftime("%Y%m%d")), quem["hmac"],
                  cofre.cifrar_estavel(json.dumps(f, ensure_ascii=False, separators=(",", ":")), _ctx(u))]
                 for u, f in sorted(fichas.items())]
        if res["novas"] or res["mudam"] or res["saem"]:
            livros.publicar(LIVRO, NOME_LIVRO, {ABA: (list(CAB), novas)}, base=base, token=token, sessao=sessao)
    return res


# ── a janela ─────────────────────────────────────────────────────────────────────────
_PARTES = ("hospital", "upa", "bombeiros", "policia")


def _fichas(app) -> dict:
    from ..campo.responsaveis import norm_nome
    from ..campo.visao import _Base
    b = _Base()
    if not b.mobilizadas:
        return {"ok": False, "motivo": "O cadastro das usinas não foi lido agora."}
    linhas = _do_banco(*_banco())
    fichas = _abrir(_cofre(), linhas)
    out = []
    for uid in set(fichas) | set(b.mobilizadas):
        u, f = b.por_id.get(uid), fichas.get(uid)
        if not u:
            continue
        x = {"id": uid, "n": _txt(u.get("nome")), "c": _txt(u.get("codigo")), "cl": b.nome_cliente.get(_int(u.get("cliente_id")), ""),
             "ci": _txt((f or u).get("cidade")), "uf": _txt((f or u).get("uf"))}
        if f:
            x.update({k: f[k] for k in ("end", "lat", "lon", "pipa", *_PARTES)})
        out.append(x)
    out.sort(key=lambda x: norm_nome(x["n"]))
    return {"ok": True, "fichas": out, "total": len(fichas), "em": max((_txt(l.get("atualizado_em")) for l in linhas), default="")}


# telefone de hospital não muda de hora em hora: dez minutos, e o Gravar relê na hora
_C = Copia("emergencia", {"fichas": _fichas}, validade_s=600)


def limpar() -> None:
    _C.limpar()


def aquecer(app) -> None:
    """A leitura feita por trás (a ronda do `inicio/quente.py`: ao subir e de 15 em 15 min)."""
    _C.aquecer(app)


def renovar(app) -> None:
    """Depois de gravar: relê na hora."""
    _C.atualizar(app)


def fichas(app) -> dict:
    """{"ok", "fichas", "total", "em"} da memória. Na 1ª vez, logo depois de subir, lê agora: na emergência, esperar a
    leitura é melhor do que responder que não há nada."""
    p = _C.ler(app, em_fundo=False)
    if not p["partes"].get("fichas", {}).get("ok"):
        _C.atualizar(app)
    return _C.ler(app)["partes"].get("fichas") or {"ok": False}
