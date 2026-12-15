"""Os nomes da equipe para quem lê o banco sem a chave geral do cadastro (15/12/2026).

O pedido: uma pessoa da Grid monta uma ferramenta de acompanhamento do PCM que só LÊ o db_performace, de hora em hora.
Para mostrar o responsável e filtrar a própria equipe, ela precisa do nome ao lado do `pessoa_id` dos fatos. A chave do
cadastro (NEXUS_CHAVE_CADASTRO) abriria tudo da pessoa: CPF, telefone, endereço. Ela pediu "uma visão restrita somente
com os identificadores e nomes operacionais necessários, sem precisar utilizar a chave geral"; Levi: "Resolva o passo 2 e
3 para ele".

Como funciona. O livro `nexus_nomes_equipe · dim_pessoa_nome` tem 1 linha por pessoa do cadastro (a excluída não entra).
Em claro vai só o `pessoa_id`, o mesmo dos fatos. O nome operacional é o "Nome padrão" do cadastro (o primeiro e o último
nome; sem ele, o nome) e vai cifrado com uma chave SÓ dele, a NEXUS_CHAVE_NOMES_EQUIPE (32 bytes em base64, colada na tela
Base → Chaves das fontes, aba Nexus). Quem tem essa chave abre o nome e nada mais: a chave do cadastro não abre esta
cifra, e esta não abre a do cadastro. A cifra é a AES-256-GCM numa chave HKDF-SHA256 da chave dos nomes (`INFO_CIFRA`),
presa à linha (`nomes_equipe/<pessoa_id>`, o dado associado): copiada para outra linha, não abre.

O nonce é estável (HMAC, chave própria, do contexto e do nome), como o `Cofre.cifrar_estavel`: o mesmo nome dá a mesma
cifra, então o livro só muda quando um nome muda. A API do banco guarda uma versão de cada linha que muda; com o nonce
sorteado, cada gravação recifraria todas as linhas (o banco cheio de 05/12/2026). A carga de hora em hora (`carga.ligar`)
monta o livro pelo cadastro do banco, decifrado só na memória, e grava só quando as linhas mudaram. Sem uma das duas
chaves, ou com o cadastro vazio, não grava e diz por quê.

Como ler, para quem recebeu a chave: a cifra é `cf1:` + base64url sem o `=` de (nonce de 12 bytes + cifra com a tag);
a chave da AES-GCM é HKDF-SHA256(chave dos nomes, sal vazio, info `INFO_CIFRA`, 32 bytes) e o dado associado é
`nomes_equipe/<pessoa_id>` (`decifrar`).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
from datetime import datetime, timedelta, timezone

from ..cadastro.calculos import ERRO
from ..cadastro.calculos import nome_padrao as _nome_padrao
from ..cadastro.cifra import PREFIXO, CifraErro, Cofre, _b64d, _b64e, aead_derivada, decifrar_com

log = logging.getLogger(__name__)

LIVRO, NOME_LIVRO, ABA = ("nexus_nomes_equipe",
                          "Nexus · nomes da equipe (1 linha = 1 pessoa; o nome com chave própria, só ele)",
                          "dim_pessoa_nome")
CAB = ("pessoa_id", "nome_cifrado")
CHAVE = "NEXUS_CHAVE_NOMES_EQUIPE"
INFO_CIFRA = b"nexus-nomes-equipe/cifra/v1"
INFO_NONCE = b"nexus-nomes-equipe/nonce-estavel/v1"
CADASTRO, CADASTRO_PESSOAS = "cadastro_nexus", "pessoas"
_BRT = timezone(timedelta(hours=-3))


def contexto(pessoa_id) -> str:
    return f"nomes_equipe/{int(pessoa_id)}"


def _segredo(chave_nomes: str) -> bytes:
    try:
        bruto = _b64d(chave_nomes or "")
    except (ValueError, TypeError):
        raise CifraErro(f"{CHAVE} não é base64 válido") from None
    if len(bruto) != 32:
        raise CifraErro(f"{CHAVE} precisa ter 32 bytes")
    return bruto


def cifrar(nome: str, pessoa_id, chave_nomes: str) -> str:
    """A cifra do nome, presa à linha, com o nonce estável: o mesmo nome na mesma linha dá a mesma cifra."""
    segredo = _segredo(chave_nomes)
    ctx = contexto(pessoa_id)
    chave_nonce = hmac.new(segredo, INFO_NONCE, hashlib.sha256).digest()
    nonce = hmac.new(chave_nonce, ctx.encode("utf-8") + b"\x00" + nome.encode("utf-8"), hashlib.sha256).digest()[:12]
    aead = aead_derivada(segredo, INFO_CIFRA)
    return PREFIXO + _b64e(nonce + aead.encrypt(nonce, nome.encode("utf-8"), ctx.encode("utf-8")))


def decifrar(valor, pessoa_id, chave_nomes: str) -> str:
    """O nome da linha `pessoa_id`. Cifra de outra linha, de outra chave ou mexida: `CifraErro`."""
    return decifrar_com(aead_derivada(_segredo(chave_nomes), INFO_CIFRA), valor, contexto(pessoa_id))


def _txt(v) -> str:
    return "" if v is None else str(v).strip()


def _pid(v) -> int | None:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def nome_operacional(segredo: dict) -> str:
    """O "Nome padrão" do cadastro (o primeiro e o último nome); sem ele, o padrão calculado do nome; sem isso, o nome."""
    erro = _txt(ERRO)                                   # o "#N/A" da fórmula da planilha, que o cadastro imita
    np_ = _txt(segredo.get("nome_padrao"))
    if np_ and np_ != erro:
        return np_
    nome = _txt(segredo.get("nome"))
    calc = _txt(_nome_padrao(nome)) if nome else ""
    return calc if calc and calc != erro else nome


def nomes_do_cadastro(pessoas: list[dict], chave_cadastro: str) -> tuple[dict, int]:
    """({pessoa_id: nome operacional}, quantas não abriram) das linhas da aba `cadastro_nexus · pessoas`, decifradas só
    na memória. A excluída e a sem a parte cifrada ficam fora, como na ligação dos fatos (`ligacao_campo.mapas_de`)."""
    cofre = Cofre(chave_cadastro)
    nomes, falhas = {}, 0
    for p in pessoas:
        if _txt(p.get("excluido")).lower() == "sim" or not p.get("sensivel_cifrado"):
            continue
        pid = _pid(p.get("pessoa_id"))
        if pid is None:
            continue
        try:
            segredo = json.loads(cofre.decifrar(p["sensivel_cifrado"], f"banco/pessoas/{pid}"))
        except (CifraErro, ValueError):
            falhas += 1
            continue
        nome = nome_operacional(segredo if isinstance(segredo, dict) else {})
        if nome:
            nomes[pid] = nome
    return nomes, falhas


def montar(nomes: dict, chave_nomes: str) -> list[list]:
    """As linhas do livro, na ordem do `pessoa_id`."""
    return [[pid, cifrar(nome, pid, chave_nomes)] for pid, nome in sorted(nomes.items())]


def _iguais(linhas: list[list], no_banco: list[dict]) -> bool:
    """As linhas novas são as que o banco já tem (mesmas pessoas, mesmas cifras)?"""
    antes = {(_pid(r.get("pessoa_id")), _txt(r.get("nome_cifrado"))) for r in no_banco}
    return antes == {(pid, cifra) for pid, cifra in linhas}


def _chave_nomes(config) -> str | None:
    """A chave dos nomes em uso: a da tela (Base → Chaves das fontes) e, sem ela, a do .env."""
    try:
        from ..auth import chaves
        return chaves.valor(CHAVE, config)
    except Exception:                                   # noqa: BLE001 — sem a pasta das chaves (testes): a do .env
        return _txt(config.get(CHAVE)) or None


def gerar(config, sessao=None, *, gravar: bool = True) -> dict:
    """Monta o livro pelo cadastro do banco e grava se mudou. Nunca grava o livro vazio nem com o cadastro que não abriu."""
    from . import livros
    from .conexao import base_de
    t0 = time.time()
    chave_cad, chave_nomes = _txt(config.get("NEXUS_CHAVE_CADASTRO")), _chave_nomes(config)
    if not chave_nomes:
        return {"pulou": f"sem a {CHAVE} (Base → Chaves das fontes, aba Nexus)"}
    if not chave_cad:
        return {"pulou": "sem a NEXUS_CHAVE_CADASTRO: não há como ler os nomes do cadastro"}
    import requests
    s = sessao or requests.Session()
    base = base_de(config)
    pessoas = livros.ler(base, s, CADASTRO, CADASTRO_PESSOAS)
    if not pessoas:
        return {"pulou": "o cadastro de pessoas veio vazio do banco: não grava"}
    nomes, falhas = nomes_do_cadastro(pessoas, chave_cad)
    if not nomes:
        return {"pulou": f"nenhum nome abriu no cadastro ({falhas} falharam): não grava"}
    linhas = montar(nomes, chave_nomes)
    rel = {"pessoas": len(linhas), "nao_abriram": falhas}
    if _iguais(linhas, livros.ler(base, s, LIVRO, ABA)):
        return {**rel, "pulou": "nada mudou"}
    if gravar:
        rel["gravado"] = livros.publicar(LIVRO, NOME_LIVRO, {ABA: (list(CAB), linhas)}, base=base,
                                         token=config["GRIDCO_SQL_TOKEN"], sessao=s)
    rel["duracao_s"] = round(time.time() - t0, 1)
    rel["em"] = datetime.now(_BRT).strftime("%d/%m/%Y %H:%M")
    return rel
