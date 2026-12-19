"""fracttal_http.py: a conexão do Nexus com o Fracttal, aberta uma vez e reaproveitada (19/12/2026).

Caso que criou: em 17 e 18/12/2026 o servidor do Nexus perdeu a conexão com o Fracttal por minutos seguidos ("Failed to
establish a new connection: [Errno 101] Network is unreachable", o Status do chamado e o Ticket no fornecedor sem gravar)
enquanto o PC e o App de Campo falavam com ele normal. Em 16/12 o COS já tinha medido o mesmo no servidor: as conexões NOVAS
que saem dele perdiam o aperto de mão em ~50% das vezes, e a conexão reaproveitada resolveu o Andamento (`nexus/cos/
andamento.py`). Até aqui cada pedido ao Fracttal abria uma conexão nova (o `requests.post` solto), uns 150 mil por semana,
com picos de 600 por minuto, e a que não abria segurava a tela 45 s por endereço.

Três regras, aqui e em mais nenhum lugar:
- **Uma sessão só, com a conexão guardada** (keep-alive): o pedido seguinte sai pela conexão que já está aberta, sem aperto de
  mão novo. Até `POOL` conexões por endereço; acima disso abre e descarta (nunca espera vaga).
- **A conexão que não abre em `CONECTAR_S` desiste e tenta de novo** (`TENTATIVAS_DE_CONEXAO` vezes, com uma pausa curta):
  vale para leitura E gravação, porque a conexão que não abriu não levou o pedido ao Fracttal. A resposta que não vem depois de
  conectar NÃO se repete aqui (`read=0`): a gravação pode ter chegado, e quem lê decide (o `_rpc_chamar` do OS Creator relê).
- **Sem cookie** (`_SEM_COOKIE`): a sessão é do processo, e quem fala com o Fracttal é a pessoa, pelo cabeçalho. Um cookie
  guardado aqui iria no pedido de outra pessoa.

O porteiro e o contador (`fracttal_conta`) seguem valendo: o gancho deles é o `Session.send`, por onde esta sessão passa.
Nos testes, o `conftest` troca a `sessao()` pelo próprio módulo `requests` (o `requests.post` que os testes antigos trocam
continua valendo); os testes desta conexão usam a sessão de verdade com o adaptador falso."""
from __future__ import annotations

import http.cookiejar
import threading

import requests
from requests.adapters import HTTPAdapter
from urllib3.exceptions import ConnectTimeoutError, MaxRetryError
from urllib3.util.retry import Retry

CONECTAR_S = 5                 # o aperto de mão que não volta em 5 s não volta mais: tenta de novo
TENTATIVAS_DE_CONEXAO = 2      # além da primeira
POOL = 16                      # conexões guardadas por endereço (os leitores, o fan-out do catálogo e as telas juntos)


class _SemCookie(http.cookiejar.DefaultCookiePolicy):
    def set_ok(self, cookie, request):
        return False

    def return_ok(self, cookie, request):
        return False


_SEM_COOKIE = _SemCookie()
_sessao: requests.Session | None = None
_trava = threading.Lock()


def _nova() -> requests.Session:
    s = requests.Session()
    s.cookies.set_policy(_SEM_COOKIE)
    tentativas = Retry(total=None, connect=TENTATIVAS_DE_CONEXAO, read=0, status=0, other=0, redirect=None,
                       backoff_factor=0.5, raise_on_status=False, respect_retry_after_header=False)
    adaptador = HTTPAdapter(pool_connections=4, pool_maxsize=POOL, max_retries=tentativas)
    s.mount("https://", adaptador)
    s.mount("http://", adaptador)
    return s


def sessao():
    """A sessão do processo (criada no 1º pedido)."""
    global _sessao
    with _trava:
        if _sessao is None:
            _sessao = _nova()
        return _sessao


def esquecer() -> None:
    """Fecha as conexões guardadas (os testes; e quem quiser recomeçar do zero)."""
    global _sessao
    with _trava:
        s, _sessao = _sessao, None
    if s is not None:
        s.close()


def _prazo(timeout):
    """O `timeout` de quem chama vira (conectar, responder): o de conectar é sempre `CONECTAR_S`; o de responder, o dele."""
    if isinstance(timeout, tuple):
        return timeout
    return (CONECTAR_S, timeout if timeout is not None else 30)


def request(metodo: str, url: str, **kw):
    kw["timeout"] = _prazo(kw.get("timeout"))
    return sessao().request(metodo, url, **kw)


def post(url: str, **kw):
    kw["timeout"] = _prazo(kw.get("timeout"))
    return sessao().post(url, **kw)


def get(url: str, **kw):
    kw["timeout"] = _prazo(kw.get("timeout"))
    return sessao().get(url, **kw)


def nao_conectou(e: BaseException) -> bool:
    """O pedido nem saiu: a conexão não abriu (recusada, sem rota, aperto de mão sem volta), depois das tentativas. O
    Fracttal não recebeu nada, então nada foi gravado lá."""
    if isinstance(e, requests.ConnectTimeout):
        return True
    if not isinstance(e, requests.ConnectionError):
        return False
    causa = e.args[0] if e.args else None
    if isinstance(causa, MaxRetryError):
        causa = causa.reason
    return isinstance(causa, ConnectTimeoutError)     # o NewConnectionError do urllib3 é um ConnectTimeoutError
