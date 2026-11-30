"""A diferença com a aba antiga confirmada como certa no Nexus (30/11/2026), em Base › Metas e equipamentos.

Levi, no "Conferir no Nexus": "se o problema for o nome antigo da chave, já deixando o equipamento do Nexus, o nome
correto, já resolve. E aí tem que ter um check [...] eu devo poder conseguir consertar esse problema pela visão de
equipamentos da base [...] aparece já o cardzinho ali só para eu salvar [...] algo intuitivo que explique o motivo e
mostre exatamente o que eu tô alterando". O que tem o que corrigir (o kWp do Registro mestre) grava no lugar dele; o que
NÃO tem (o nome antigo da chave, o nome novo do Fracttal, o nome que a Sala mostra) é uma decisão de gente: "o Nexus está
certo, a diferença com a aba antiga não se cobra mais". É esta decisão que fica aqui, e a usina sai da tabela.

O Nexus é a FONTE: livro `nexus_conferencia_cadastro`, registrado no catálogo antes da 1ª gravação (regra 10):
- `fato_diferenca_confirmada`: 1 linha = 1 confirmação de que as diferenças de 1 usina num tema (as mesmas, pela
  `diferenca_chave`) estão certas no Nexus. Só acrescenta; vale enquanto a diferença for a mesma: mudou o valor de um dos
  lados, a chave muda e a usina volta à tabela.
Nada de texto livre nem de nome (regra 8, a API do banco tem LEITURA ABERTA): o tema é o código da tela, a diferença vai
como sha1 do texto que a tela mostra e a pessoa como `pessoa_hmac`. Nada muda no cadastro, na visão nem na Sala.
"""
import hashlib
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone

from flask import current_app

from ..dados import livros
from ..engenharia import acompanhamento as AC

LIVRO, NOME_LIVRO = "nexus_conferencia_cadastro", "Nexus · as diferenças com a aba antiga confirmadas como certas no Nexus"
ABA = "fato_diferenca_confirmada"
CAB = ("id", "registrado_em", "data_id", "usina_id", "tema", "diferenca_chave", "pessoa_hmac")
TTL_S = 60
_BRT = timezone(timedelta(hours=-3))
_TRAVA = threading.Lock()
_CACHE: dict = {}
Recusada = AC.Recusada
_txt, _int = AC._txt, AC._int


def limpar() -> None:
    _CACHE.clear()


def chave(usina_id, tema: str, textos) -> str:
    """A diferença de 1 usina num tema: sha1 da usina, do tema e dos textos que a tela mostra (na ordem). Valor que muda
    num dos lados muda o texto, e a confirmação antiga deixa de valer."""
    corpo = "|".join([str(_int(usina_id) or ""), " ".join(str(tema or "").split())]
                     + [" ".join(str(t or "").split()) for t in textos or []])
    return hashlib.sha1(corpo.encode("utf-8")).hexdigest()


def _ler_banco(base: str, sessao) -> list[dict]:
    a = livros.abas(base, sessao, LIVRO)
    return livros._linhas(base, sessao, a[ABA]) if ABA in a else []


def ler(forcar: bool = False) -> dict:
    """{"linhas", "erro"}, guardado por 1 minuto. Banco fora: a última leitura boa com o erro (e, sem ela, nenhuma
    confirmação: a tabela mostra a diferença, que é o lado seguro)."""
    g = _CACHE.get("livro")
    if g and not forcar and time.time() - g["em"] < TTL_S:
        return g
    try:
        base, sessao = AC._banco()
        linhas = _ler_banco(base, sessao)
    except Exception as ex:      # noqa: BLE001 — banco fora: a tabela segue, sem esconder nada
        erro = f"{type(ex).__name__}: {str(ex)[:160]}"
        return dict(g, erro=erro) if g else {"linhas": [], "em": 0, "erro": erro}
    g = {"linhas": linhas, "em": time.time(), "erro": ""}
    _CACHE["livro"] = g
    return g


def confirmadas(linhas=None) -> set:
    """As `diferenca_chave` confirmadas (as da leitura de agora, sem passar `linhas`)."""
    if linhas is None:
        linhas = ler()["linhas"]
    return {_txt(l.get("diferenca_chave")) for l in linhas or [] if _txt(l.get("diferenca_chave"))}


def _reler() -> list[dict]:
    """O livro relido do banco agora. Com o livro no banco, a aba que não veio é leitura incompleta: gravar sobre ela
    apagaria as confirmações (a troca do livro é integral)."""
    base, sessao = AC._banco()
    lido = _ler_banco(base, sessao)
    if not lido and livros.existe(LIVRO, base=base, token=current_app.config["GRIDCO_SQL_TOKEN"], sessao=sessao):
        raise livros.GravacaoRecusada(f"{LIVRO}: as confirmações não vieram na leitura do banco; não gravo por cima "
                                      "(tente de novo em instantes)")
    return lido


def confirmar(usina_id, tema: str, diferenca_chave: str, usuario, pode: bool, quando: datetime | None = None) -> dict:
    """Grava a confirmação. Quem confirma entra com o login (o e-mail dá o `pessoa_hmac`); a senha de administrador não
    diz quem é a pessoa."""
    quem = AC._quem(usuario, pode, "confirma a diferença com a aba antiga", dono="do setor Performance")
    uid, tema, ch = _int(usina_id), " ".join(str(tema or "").split()), _txt(diferenca_chave)
    if not uid or not tema or len(ch) != 40:
        raise Recusada("Pedido sem a usina, o tema ou a diferença: recarregue a página")
    with _TRAVA:
        lido = _reler()
        if ch in confirmadas(lido):
            limpar()
            return next(l for l in lido if _txt(l.get("diferenca_chave")) == ch)
        agora = (quando or datetime.now(timezone.utc)).astimezone(timezone.utc)
        novo = {"id": uuid.uuid4().hex[:12], "registrado_em": agora.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "data_id": int(agora.astimezone(_BRT).strftime("%Y%m%d")), "usina_id": uid, "tema": tema,
                "diferenca_chave": ch, "pessoa_hmac": quem["hmac"]}
        base, sessao = AC._banco()
        livros.publicar(LIVRO, NOME_LIVRO, {ABA: (list(CAB), [[l.get(c) for c in CAB] for l in lido + [novo]])},
                        base=base, token=current_app.config["GRIDCO_SQL_TOKEN"], sessao=sessao)
        limpar()
    return novo
