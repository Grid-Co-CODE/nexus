"""O contador de pedidos do Nexus ao banco, a API `db_performace` da T.I. (Desempenho, 02/12/2026).

O caso: em 02/12/2026 a T.I. avisou que o tráfego do Nexus para a API do banco estava crescendo, "como se tivesse pedindo
muitas vezes a mesma coisa". O Nexus contava os pedidos ao Fracttal (`fracttal_conta`), não os do banco: de dentro dele
não dava para dizer quem pede, o quê, nem quantas vezes o mesmo. Daqui sai a conta que o Raio-X mostra na aba "Pedidos e
tarefas". Só na memória: nada vai ao banco nem ao disco, e o reinício zera.

- **Um gancho no `requests.sessions.Session.send`**, por cima do do Fracttal (cada um com a sua marca; ligar de novo não
  embrulha duas vezes). Conta só o host e o caminho da API do banco (`configurar`, com o `GRIDCO_DB_API` do servidor): o
  resto da internet passa sem contar. Sem `configurar`, não conta nada (o PC e os testes que não pedem).
- **A origem** é a do contador do Fracttal: a rota do pedido (marcada em todo pedido pelo `uso_os._antes`) ou, fora de um
  pedido, `fundo:<nome da thread sem o número>`. É lida sem criar marca: este contador nunca muda a conta do Fracttal.
- **A linha** é (origem, método, caminho SEM a consulta): a consulta pode levar filtro e nunca é guardada.
- **Repetido** é o pedido IGUAL (método, endereço inteiro com a consulta, e o corpo) a um que saiu há menos de
  JANELA_REPETIDO_S (60 s). É o número da pergunta da T.I.: quem pede a mesma coisa de novo em pouco tempo. Só a impressão
  digital (blake2b de 12 bytes) é guardada, no máximo MAX_ASSINATURAS.
- **Uma hora em baldes de 1 minuto** (o `instantaneo` soma os da última hora), cada minuto com no máximo
  MAX_LINHAS_POR_MINUTO linhas (a seguinte entra em OUTROS): a memória não cresce com o tempo.
- **Nunca levanta:** contador quebrado deixa o pedido sair do mesmo jeito, sem contar.
"""
import collections
import functools
import hashlib
import logging
import threading
import time
from urllib.parse import urlsplit

import requests

log = logging.getLogger(__name__)

JANELA_MIN = 60                  # o Raio-X mostra a última hora
JANELA_REPETIDO_S = 60           # o mesmo pedido de novo dentro deste prazo é "repetido"
MAX_LINHAS_POR_MINUTO = 400
MAX_ASSINATURAS = 20_000         # as impressões digitais dos pedidos do último minuto (~3 MB no pior caso)
OUTROS = "(outros)"
_EMBRULHO = "_nexus_banco_conta"
# pedidos, repetidos, segundos, bytes, erros
_PEDIDOS, _REPETIDOS, _SEGUNDOS, _BYTES, _ERROS = range(5)

_trava = threading.Lock()
_minutos: "collections.OrderedDict[int, dict]" = collections.OrderedDict()
_vistos: "collections.OrderedDict[bytes, float]" = collections.OrderedDict()
_alvo = {"host": "", "caminho": ""}


def _agora() -> float:
    """O relógio de parede (os testes o trocam): o minuto do balde e o prazo do repetido."""
    return time.time()


def _cronometro() -> float:
    return time.monotonic()


def configurar(base: str) -> None:
    """O endereço da API do banco (`conexao.base_de(config)`): só o que vai a este host e começa por este caminho conta."""
    partes = urlsplit(base or "")
    _alvo["host"] = (partes.hostname or "").lower()
    _alvo["caminho"] = partes.path.rstrip("/")


def _caminho_do_banco(url: str) -> str | None:
    """O caminho depois do da API (`/api/workbooks/...`), sem a consulta; None se o pedido não é ao banco."""
    if not _alvo["host"]:
        return None
    partes = urlsplit(url)
    if (partes.hostname or "").lower() != _alvo["host"]:
        return None
    caminho, base = partes.path, _alvo["caminho"]
    if base and not (caminho == base or caminho.startswith(base + "/")):
        return None
    return (caminho[len(base):] or "/")[:200]


def _origem() -> str:
    from . import fracttal_conta
    marca = fracttal_conta._marca_atual.get()
    return marca.nome if marca is not None else fracttal_conta._origem_de_fundo()


def _assinatura(request) -> bytes:
    corpo = request.body or b""
    if isinstance(corpo, str):
        corpo = corpo.encode("utf-8", "replace")
    elif not isinstance(corpo, (bytes, bytearray)):
        corpo = repr(type(corpo)).encode()          # corpo em fluxo: não se lê (pediria de novo), conta pelo endereço
    return hashlib.blake2b(f"{request.method} {request.url}".encode() + b"\0" + bytes(corpo), digest_size=12).digest()


def _balde(minuto: int) -> dict:
    """O balde do minuto (com a trava): cria e tira os que saíram da hora."""
    balde = _minutos.get(minuto)
    if balde is None:
        balde = _minutos[minuto] = {}
        while _minutos and next(iter(_minutos)) <= minuto - JANELA_MIN:
            _minutos.popitem(last=False)
    return balde


def _abrir(request) -> tuple | None:
    try:
        caminho = _caminho_do_banco(request.url)
        if caminho is None:
            return None
        agora, assinatura, chave = _agora(), _assinatura(request), (_origem(), request.method or "GET", caminho)
        minuto = int(agora // 60)
        with _trava:
            ultimo = _vistos.pop(assinatura, None)
            repetido = ultimo is not None and agora - ultimo < JANELA_REPETIDO_S
            _vistos[assinatura] = agora
            while len(_vistos) > MAX_ASSINATURAS:
                _vistos.popitem(last=False)
            balde = _balde(minuto)
            if chave not in balde and len(balde) >= MAX_LINHAS_POR_MINUTO:
                chave = (OUTROS, chave[1], OUTROS)
            linha = balde.get(chave)
            if linha is None:
                linha = balde[chave] = [0, 0, 0.0, 0, 0]
            linha[_PEDIDOS] += 1
            linha[_REPETIDOS] += repetido
        return minuto, chave, _cronometro()
    except Exception:                                   # noqa: BLE001 - o contador não derruba o pedido de ninguém
        log.debug("contador do banco: não consegui contar o pedido", exc_info=True)
        return None


def _tamanho(resposta) -> int:
    corpo = getattr(resposta, "_content", None)
    if isinstance(corpo, (bytes, bytearray)):
        return len(corpo)
    try:
        return int(resposta.headers.get("Content-Length") or 0)
    except (TypeError, ValueError):
        return 0


def _fechar(ref: tuple, resposta) -> None:
    try:
        minuto, chave, inicio = ref
        segundos = _cronometro() - inicio
        erro = resposta is None or resposta.status_code >= 400
        tamanho = 0 if resposta is None else _tamanho(resposta)
        with _trava:
            balde = _minutos.get(minuto)
            linha = balde.get(chave) if balde is not None else None
            if linha is not None:
                linha[_SEGUNDOS] += segundos
                linha[_BYTES] += tamanho
                linha[_ERROS] += erro
    except Exception:                                   # noqa: BLE001
        log.debug("contador do banco: não consegui fechar a conta do pedido", exc_info=True)


def _embrulhar(enviar):
    @functools.wraps(enviar)
    def contado(self, request, **kwargs):
        ref = _abrir(request)
        if ref is None:
            return enviar(self, request, **kwargs)
        try:
            resposta = enviar(self, request, **kwargs)
        except BaseException:
            _fechar(ref, None)
            raise
        _fechar(ref, resposta)
        return resposta

    setattr(contado, _EMBRULHO, True)
    return contado


def _ja_embrulhado(fn) -> bool:
    while fn is not None:
        if getattr(fn, _EMBRULHO, False):
            return True
        fn = getattr(fn, "__wrapped__", None)
    return False


def ligar() -> None:
    """Embrulha o `Session.send`, uma vez só (ligar de novo, mesmo com outro gancho por cima, não faz nada)."""
    with _trava:
        atual = requests.sessions.Session.send
        if not _ja_embrulhado(atual):
            requests.sessions.Session.send = _embrulhar(atual)


def instantaneo(minutos: int = JANELA_MIN, maximo: int = 25) -> dict:
    """A última hora somada: `total`, `repetidos`, `pico_minuto` (o minuto com mais pedidos), `mb`, `segundos`, as
    `linhas` (as `maximo` com mais pedidos) e as que `repetem` (as `maximo` com mais repetidos, só as que repetem)."""
    desde = int(_agora() // 60) - minutos + 1
    soma: dict = {}
    pico = 0
    with _trava:
        for minuto, balde in _minutos.items():
            if minuto < desde:
                continue
            pico = max(pico, sum(l[_PEDIDOS] for l in balde.values()))
            for chave, l in balde.items():
                s = soma.get(chave)
                if s is None:
                    s = soma[chave] = [0, 0, 0.0, 0, 0]
                for i in range(5):
                    s[i] += l[i]
    linhas = [{"origem": o, "metodo": m, "caminho": c, "pedidos": l[_PEDIDOS], "repetidos": l[_REPETIDOS],
               "segundos": round(l[_SEGUNDOS], 1), "bytes": l[_BYTES], "mb": round(l[_BYTES] / 1_048_576, 1),
               "erros": l[_ERROS]} for (o, m, c), l in soma.items()]
    linhas.sort(key=lambda x: (-x["pedidos"], x["caminho"], x["origem"]))
    repetem = sorted((x for x in linhas if x["repetidos"]), key=lambda x: (-x["repetidos"], x["caminho"], x["origem"]))
    return {"total": sum(x["pedidos"] for x in linhas), "repetidos": sum(x["repetidos"] for x in linhas),
            "pico_minuto": pico, "mb": round(sum(x["bytes"] for x in linhas) / 1_048_576, 1),
            "segundos": round(sum(x["segundos"] for x in linhas), 1), "minutos": minutos,
            "ligado": bool(_alvo["host"]), "linhas": linhas[:maximo], "repetem": repetem[:maximo]}


def limpar() -> None:
    """Zera a conta e o endereço (os testes)."""
    with _trava:
        _minutos.clear()
        _vistos.clear()
    _alvo["host"] = _alvo["caminho"] = ""
