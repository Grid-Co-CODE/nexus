"""O livro das fichas de emergência das usinas (28/12/2026): o hospital, a UPA, os bombeiros, a polícia e o caminhão-pipa
de cada usina. Levi: "para que se caso aconteça alguma coisa, o COS saiba para onde ligar".

O administrador envia a planilha consolidada (Início › Usinas › Fichas de emergência: Conferir mostra o que entraria,
Gravar grava); o arquivo é lido na memória e descartado. `nexus_emergencia_usina · dim_emergencia_usina`: 1 linha = 1 usina.
A API do banco tem LEITURA ABERTA e a ficha traz endereço, telefone e nome de fornecedor: tudo só cifrado (Cofre, preso ao
usina_id), com a cifra estável: a ficha que não mudou sai igual e não ganha versão no banco. Em claro, o usina_id e a data.

A Segurança corrige e acrescenta em Segurança · HSEQ › Emergência (`salvar`, 28/12/2026; Levi: "um campo ali na parte de
segurança, onde a pessoa possa alterar informações, adicionar, vindo dela"). O que ela mexeu vence a planilha, bloco a bloco
(`mao`, dentro da cifra): a planilha enviada depois não desfaz o telefone que ela confirmou.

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


PARTES = ("hospital", "upa", "bombeiros", "policia")
LOCAL = ("cidade", "uf", "end", "lat", "lon")
BLOCOS = ("local", *PARTES, "pipa")       # o que a Segurança edita, cada um com a data dele em `mao`


def _ctx(uid: int) -> str:
    return f"banco/emergencia_usina/{uid}"


def _do_banco(base, sessao) -> list[dict]:
    abas = livros.abas(base, sessao, LIVRO)
    return livros._linhas(base, sessao, abas[ABA]) if ABA in abas else []


def _abrir(cofre, linhas) -> dict:
    return {_int(l["usina_id"]): json.loads(cofre.decifrar(l["conteudo_cifrado"], _ctx(_int(l["usina_id"])))) for l in linhas}


def bloco(f: dict, qual: str):
    return {c: f[c] for c in LOCAL} if qual == "local" else f[qual]


def _por(f: dict, qual: str, valor) -> None:
    f.update(valor if qual == "local" else {qual: valor})


def _com_a_mao(fichas: dict, antes: dict) -> dict:
    """As fichas da planilha com os blocos da Segurança por cima. A usina que saiu da planilha e tem bloco dela fica."""
    out = dict(fichas)
    for uid, a in antes.items():
        if a.get("mao"):
            f = dict(fichas.get(uid) or a, mao=a["mao"])
            for q in a["mao"]:
                _por(f, q, bloco(a, q))
            out[uid] = f
    return out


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
            "da_seguranca": nome(u for u, f in fichas.items() if f.get("mao")),
            "saem": nome(set(antes) - set(fichas)), "sem_ficha": nome(set(b.mobilizadas) - set(fichas)),
            "sem_hospital": nome(u for u, f in fichas.items() if not f["hospital"]["nome"] or f["hospital"]["nao_e"]),
            "sem_telefone": nome(u for u, f in fichas.items() if not f["hospital"]["tel"] and not f["upa"]["tel"])}


def conferir(conteudo: bytes, b) -> dict:
    """O que entraria, sem gravar nada."""
    fichas, fora = _lida(conteudo, b)
    antes = _abrir(_cofre(), _do_banco(*_banco()))
    return _resumo(_com_a_mao(fichas, antes), fora, antes, b)


def _livro_lido() -> tuple:
    """(base, sessao, token, linhas) para gravar. O livro que existe e veio vazio é leitura que falhou: gravar por cima
    dela apagaria as fichas."""
    base, sessao = _banco()
    token = current_app.config["GRIDCO_SQL_TOKEN"]
    linhas = _do_banco(base, sessao)
    if not linhas and livros.existe(LIVRO, base=base, token=token, sessao=sessao):
        raise Recusada("O livro das fichas não veio na leitura do banco. Tente de novo em instantes")
    return base, sessao, token, linhas


def _linha(uid: int, f: dict, quem: dict, cofre) -> list:
    agora = datetime.now(timezone.utc)
    return [uid, agora.strftime("%Y-%m-%dT%H:%M:%SZ"), int(agora.astimezone(_BRT).strftime("%Y%m%d")), quem["hmac"],
            cofre.cifrar_estavel(json.dumps(f, ensure_ascii=False, separators=(",", ":")), _ctx(uid))]


def gravar(conteudo: bytes, usuario, b) -> dict:
    """Troca o livro pelo que a planilha traz. A planilha com menos da metade das usinas do livro é recusada: o arquivo
    errado não apaga os telefones que já estão lá."""
    quem, cofre = _quem(usuario), _cofre()
    fichas, fora = _lida(conteudo, b)
    with _TRAVA:
        base, sessao, token, linhas = _livro_lido()
        antes = _abrir(cofre, linhas)
        if len(fichas) < len(antes) * PERDA_MAX:
            raise Recusada(f"A planilha tem {len(fichas)} usinas e o livro tem {len(antes)}: parece o arquivo errado ou pela "
                           "metade. Nada foi gravado")
        fichas = _com_a_mao(fichas, antes)
        res = _resumo(fichas, fora, antes, b)
        velhas = {_int(l["usina_id"]): l for l in linhas}
        novas = [[velhas[u].get(c) for c in CAB] if antes.get(u) == f else _linha(u, f, quem, cofre)
                 for u, f in sorted(fichas.items())]
        if res["novas"] or res["mudam"] or res["saem"]:
            livros.publicar(LIVRO, NOME_LIVRO, {ABA: (list(CAB), novas)}, base=base, token=token, sessao=sessao)
    return res


# ── a ficha que a Segurança edita (Segurança · HSEQ › Emergência) ────────────────────────────────────────────────────
def vazia(uid: int, b) -> dict:
    """A ficha da usina que a planilha não trouxe: a cidade do cadastro e o resto por preencher."""
    u = b.por_id[uid]
    id_bd = next((_txt(d.get("chave_externa")).upper() for d in b.de_para
                  if _txt(d.get("sistema")) == SISTEMA and _int(d.get("usina_id")) == uid), "")
    lugar = lambda: {"nome": "", "end": "", "tel": [], "km": None, "nota": ""}      # noqa: E731
    return {"id_bd": id_bd, "nome": _txt(u.get("nome")), "cidade": _txt(u.get("cidade")), "uf": _txt(u.get("uf")), "end": "",
            "lat": None, "lon": None, "hospital": dict(lugar(), nao_e=False), "upa": lugar(), "bombeiros": lugar(),
            "policia": lugar(), "pipa": []}


def uma(uid: int, b) -> tuple[dict, str]:
    """(a ficha da usina, a versão dela), lidas do banco agora: quem edita parte do que está gravado, não da cópia."""
    linha = next((l for l in _do_banco(*_banco()) if _int(l["usina_id"]) == uid), None)
    return (_abrir(_cofre(), [linha])[uid], _txt(linha["atualizado_em"])) if linha else (vazia(uid, b), "")


def salvar(uid: int, blocos: dict, versao: str, usuario, b) -> list[str]:
    """Grava os blocos que mudaram e devolve quais. A ficha que outra pessoa gravou depois de a tela abrir é recusada:
    numa ficha de emergência ninguém apaga sem ver o telefone que o outro acabou de corrigir."""
    quem, cofre = _quem(usuario), _cofre()
    with _TRAVA:
        base, sessao, token, linhas = _livro_lido()
        velha = next((l for l in linhas if _int(l["usina_id"]) == uid), None)
        if (_txt(velha["atualizado_em"]) if velha else "") != versao:
            raise Recusada("Esta ficha foi alterada depois que você a abriu. Abra a ficha de novo para ver o que mudou. Nada "
                           "foi gravado")
        f = _abrir(cofre, [velha])[uid] if velha else vazia(uid, b)
        mudou = [q for q in BLOCOS if q in blocos and blocos[q] != bloco(f, q)]
        if mudou:
            for q in mudou:
                _por(f, q, blocos[q])
            hoje = datetime.now(_BRT).strftime("%Y-%m-%d")
            f["mao"] = {**(f.get("mao") or {}), **dict.fromkeys(mudou, hoje)}
            novas = {_int(l["usina_id"]): [l.get(c) for c in CAB] for l in linhas}
            novas[uid] = _linha(uid, f, quem, cofre)
            livros.publicar(LIVRO, NOME_LIVRO, {ABA: (list(CAB), [novas[u] for u in sorted(novas)])}, base=base, token=token,
                            sessao=sessao)
    return mudou


# ── a janela ─────────────────────────────────────────────────────────────────────────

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
            x.update({k: f[k] for k in ("end", "lat", "lon", "pipa", *PARTES)}, seg=max((f.get("mao") or {"": ""}).values()))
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
