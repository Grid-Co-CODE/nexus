"""O Andamento da Ronda COS como fonte das telas Ronda padronizada e Parede de eventos (22/10/2026).

O Andamento é o sistema da Ronda COS que tira a fotografia da operação de hora em hora, manda o flash de desligou e
religou ao cliente e guarda os eventos das ocorrências (nova, atualizada, normalizada). Ele expõe uma rota de LEITURA
para o Nexus (`GET /api/nexus/<cliente>`, com a chave de máquina no cabeçalho `X-Nexus-Chave`), e este módulo só lê e
prepara o que as telas mostram. **A regra mora no Andamento**: o que é ocorrência, o problema de cada uma, a cor da
usina, o que entra nos eventos ("nada sem OS"). Reescrevê-la aqui daria duas respostas para a mesma pergunta.

Configuração (a tela Base → Chaves do Nexus, desde 22/10/2026; ou o `.env` do Nexus, ou variável de ambiente; não é
obrigatória, sem ela as telas dizem que a fonte não está ligada e o resto do Nexus segue igual):

- `NEXUS_COS_ANDAMENTO_URL`: o endereço do Andamento (a porta 3002 do servidor da Ronda COS);
- `NEXUS_COS_ANDAMENTO_CHAVE`: a chave de máquina, a MESMA do `ANDAMENTO_NEXUS_CHAVE` de lá. Nunca vai ao log nem à tela;
- `NEXUS_COS_ANDAMENTO_CLIENTES` (opcional): os clientes, separados por vírgula. Sem ela, a lista vem do Andamento.

Nos testes, sem a chave na config do app, NÃO se vai à rede (o mesmo cuidado de `nexus/pcm/fonte.py`).

A leitura não trava a tela: 5 s de teto por pedido, 30 s de cópia em memória por cliente (o Andamento lê a Ronda COS de
minuto em minuto, e as duas telas recarregam sozinhas), e na falha a última cópia boa continua na tela, dita velha.

**A TELA NÃO ESPERA A RONDA COS** (checkup do COS, 12/11/2026; o dono: "quero que seja a aba mais fluida do Nexus").
Medido: o Nexus monta qualquer tela do COS em menos de 0,2 s com os dados em mãos; o que demora é esperar o Andamento,
que oscila com a carga do servidor (a mesma leitura dos 30 dias da Thopen: 1,4 s ao meio-dia e 10,6 s às 10:19), e seis
telas leem os clientes UM POR UM (a Mesa faz 14 leituras em fila). A cópia vencia em 20 a 60 s, e quem clicava depois
esperava a leitura inteira. Agora (`_com_copia`):
- **cópia vencida há pouco é servida NA HORA**, e a leitura nova sai por trás (até COPIA_MAX_S; depois disso, espera);
- **um pedido só por leitura**: quem chega enquanto ela está no ar espera a mesma resposta (nada de dois pedidos iguais);
- **os outros clientes saem juntos**: a primeira leitura fria de um cliente chama, por trás e em paralelo, a dos outros
  (`_aquecer_irmaos`), e a fila da tela vira a espera da mais lenta, não a soma;
- **ao subir**, `aquecer(config)` enche as cópias do COS por trás (o Nexus reinicia a cada push).
Nos testes (TESTING), tudo segue síncrono e sem thread, como antes.
"""
import gzip
import hashlib
import hmac
import http.client
import io
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from ..config import ler_ambiente

# O contrato que este módulo entende (o `versao` da resposta). Outro número é recusado com aviso, em vez de mostrar
# campo errado: quem muda o contrato lá muda aqui junto.
VERSAO_DO_CONTRATO = 1
TIMEOUT_S = 5
TTL_S = 30
# A lista de clientes muda quando o Andamento ganha um cliente (raro): 5 min de cópia.
TTL_CLIENTES_S = 300
# O Brasil não tem horário de verão desde 2019: o fuso fixo é o padrão da casa (nexus/auth/acessos.py).
_BRT = timezone(timedelta(hours=-3))

URL = "NEXUS_COS_ANDAMENTO_URL"
CHAVE = "NEXUS_COS_ANDAMENTO_CHAVE"
CLIENTES = "NEXUS_COS_ANDAMENTO_CLIENTES"

_cache: dict[tuple[str, str], tuple[float, dict, float]] = {}
_cache_clientes: dict[str, tuple[float, list[str]]] = {}
_trava = threading.Lock()
# A cópia vencida que ainda se serve na hora (renovando por trás). Passou disso, a tela espera a leitura: 15 min parados
# na tela, sem aviso, seria mentir (o Andamento fora a esse ponto já aparece como erro na volta de trás).
COPIA_MAX_S = 900
_voando: dict[tuple[str, str], threading.Event] = {}      # a leitura no ar, por chave: quem chega espera ela
_voando_desde: dict[tuple[str, str], float] = {}           # quando a leitura no ar começou (ver NO_AR_MAX_S)
# A LEITURA QUE NÃO VOLTA (16/12/2026; o dono, com o Monitoramento parado em "o Andamento não respondeu (URLError)" e
# "a última leitura boa, das 10:20" por mais de 20 min, com o Andamento respondendo em 0,1 s e lendo as outras telas): uma
# leitura no ar que não terminou segurava a chave para sempre, e nenhuma leitura nova saía até o Nexus reiniciar. Toda
# leitura daqui tem prazo de no máximo 25 s; a que passa de NO_AR_MAX_S está perdida, e a próxima tela pede de novo.
NO_AR_MAX_S = 90
_falha: dict[tuple[str, str], tuple[float, str]] = {}      # a última falha da leitura de trás, para a tela avisar
_irmaos_em: dict[str, float] = {}                          # quando cada tipo chamou os outros clientes pela última vez
IRMAOS_S = 20
LEITURAS_JUNTAS = 4                                        # o servidor da Ronda COS é pequeno: no máximo 4 de uma vez


class FonteErro(RuntimeError):
    """O que deu errado, em palavras (nunca a chave). `codigo` é o status HTTP do Andamento, ou None sem resposta."""

    def __init__(self, motivo: str, codigo: int | None = None):
        super().__init__(motivo)
        self.codigo = codigo


@dataclass
class Leitura:
    cliente: str
    dados: dict | None
    lido_em: float | None = None    # epoch da leitura que está em uso
    erro: str = ""                  # preenchido quando a última tentativa falhou
    velha: bool = False             # True: a tentativa falhou e a tela mostra a última cópia boa


@dataclass
class Fonte:
    """O que a configuração diz. `ligada` é falso sem endereço ou sem chave: a tela diz que a fonte não está ligada."""
    url: str = ""
    chave: str = field(default="", repr=False)
    clientes: list[str] = field(default_factory=list)

    @property
    def ligada(self) -> bool:
        return bool(self.url and self.chave)


def _valor(config, chave: str) -> str:
    """A config do app, depois a tela Base → Chaves do Nexus (que já cai na config), depois o .env e o ambiente. Nos
    testes, o .env da máquina nunca: a tela só lê a pasta de dados que o teste deu (acessos.pasta)."""
    v = config.get(chave)
    if v:
        return str(v).strip()
    try:
        from ..auth import chaves
        v = chaves.valor(chave, config)
    except Exception:                   # noqa: BLE001 — a tela de chaves fora do ar não derruba as telas do COS
        v = None
    if v:
        return str(v).strip()
    if config.get("TESTING"):
        return ""
    return str(ler_ambiente().get(chave) or "").strip()


# O endereço da API da Ronda COS para o NAVEGADOR (12/11/2026, os inversores do Monitoramento ao vivo, lidos direto da
# API com o login da pessoa): o HTTPS do servidor dela. Vazio, o que é ao vivo pelo navegador fica desligado. Para ligar
# falta lá o CORS para o endereço do Nexus e o login pelo passe do Nexus.
API_RONDA = "NEXUS_COS_API_URL"


def api_da_ronda(config) -> str:
    return _valor(config, API_RONDA).rstrip("/")


# O SITE da Ronda COS em HTTPS (12/11/2026): o Console e a Conferência de OS dentro do Nexus, numa moldura. O Nexus é
# HTTPS e o navegador barra página HTTP dentro dele, então o site vem pelo Caddy do servidor da Ronda COS. Sem a variável,
# o endereço sai do do Andamento: o servidor dele por IP vira `https://console.<IP com hífens>.sslip.io` (o provisório
# até a TI criar o DNS). Com um nome (não IP), só pela variável.
# ⚠ O Andamento EM HTTPS (27/11/2026, auditoria de segurança): `https://andamento.<IP com hífens>.sslip.io` também dá o
# console, pelo mesmo IP. Sem isto, gravar o endereço HTTPS na tela de chaves derrubava o Console — a variável do site
# não está na tela, só no .env do servidor. Qualquer outro nome continua só pela variável.
WEB_RONDA = "NEXUS_COS_WEB_URL"


def _ip_valido(partes: list[str]) -> bool:
    return len(partes) == 4 and all(x.isdigit() and int(x) < 256 for x in partes)


def web_da_ronda(config) -> str:
    v = _valor(config, WEB_RONDA).rstrip("/")
    if v:
        return v
    host = (urllib.parse.urlsplit(fonte(config).url).hostname or "").lower()
    partes = host.split(".")
    if _ip_valido(partes):
        return f"https://console.{'-'.join(partes)}.sslip.io"
    # `<serviço>.<a-b-c-d>.sslip.io`: o IP vem do rótulo com hífens, antes do sslip.io
    if len(partes) == 4 and partes[2:] == ["sslip", "io"] and _ip_valido(partes[1].split("-")):
        return f"https://console.{partes[1]}.sslip.io"
    return ""


def fonte(config) -> Fonte:
    return Fonte(
        url=_valor(config, URL).rstrip("/"),
        chave=_valor(config, CHAVE),
        clientes=[c.strip() for c in _valor(config, CLIENTES).split(",") if c.strip()],
    )


def _corpo(r) -> bytes:
    """O corpo da resposta, descomprimido quando o Andamento o mandou em gzip (15/12/2026, `_pedir`)."""
    corpo = r.read()
    cab = getattr(r, "headers", None)          # o dublê dos testes antigos não tem cabeçalho: sem ele, sem gzip
    if cab is not None and (cab.get("Content-Encoding") or "").strip().lower() == "gzip":
        return gzip.decompress(corpo)
    return corpo


# A CONEXÃO REAPROVEITADA (16/12/2026; o dono, com o Monitoramento em "o Andamento não respondeu (URLError)" o dia todo:
# "isso começou ficar constante e ta atrasando as leituras"). Medido na produção: as conexões novas que saem do servidor do
# Nexus perdiam a resposta do aperto de mão em ~50% das vezes (outras máquinas da mesma rede, nenhuma), e o urlopen abre
# uma conexão a cada leitura. Aqui a conexão fica aberta entre as leituras (keep-alive, o Caddy de lá a segura 5 min), e a
# que não abre tenta de novo antes de virar falha. Só no `_pedir`, o caminho de toda leitura de tela; o print e o nome de
# campo seguem no urlopen.
CONECTAR_S = 4
_sessao: requests.Session | None = None
_sessao_trava = threading.Lock()


def _sessao_http() -> requests.Session:
    global _sessao
    with _sessao_trava:
        if _sessao is None:
            s = requests.Session()
            # connect: o aperto de mão que não volta, de novo (2x); read: a conexão guardada que o outro lado já fechou
            tentativas = Retry(total=3, connect=2, read=1, status=0, other=0, redirect=0,
                               allowed_methods=frozenset({"GET"}), backoff_factor=0.3, raise_on_status=False)
            adaptador = HTTPAdapter(pool_connections=4, pool_maxsize=8, max_retries=tentativas)
            s.mount("http://", adaptador)
            s.mount("https://", adaptador)
            _sessao = s
        return _sessao


class _Resposta(io.BytesIO):
    """A resposta no formato que o `_pedir` lê do urlopen. O corpo já vem descomprimido (o requests desfaz o gzip), por
    isso sem cabeçalho: o `_corpo` não descomprime de novo."""

    def __init__(self, corpo: bytes, status: int):
        super().__init__(corpo)
        self.status = status
        self.headers: dict = {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()
        return False


def _abrir(req: urllib.request.Request, timeout: float):
    """O urlopen do `_pedir`, com a conexão reaproveitada. Fala como ele: HTTPError na resposta 4xx/5xx, URLError quando
    não conecta (ou cai no meio), TimeoutError quando a resposta não vem no prazo."""
    try:
        r = _sessao_http().get(req.full_url, headers=dict(req.header_items()), timeout=(CONECTAR_S, timeout))
    except requests.exceptions.ConnectTimeout as ex:
        raise urllib.error.URLError(ex) from None
    except requests.exceptions.Timeout:
        raise TimeoutError("a resposta não veio no prazo") from None
    except requests.exceptions.RequestException as ex:
        raise urllib.error.URLError(ex) from None
    if r.status_code >= 400:
        raise urllib.error.HTTPError(req.full_url, r.status_code, r.reason or "", r.headers, io.BytesIO(r.content))
    return _Resposta(r.content, r.status_code)


# O COS MUDO (27/12/2026, a revisão do Nexus Pocket). Com o servidor do COS sem responder (a conexão nem abre, ou abre e nada volta),
# cada leitura espera o prazo dela, e uma tela faz várias em fila: um celular que abria o Pocket prendia uma linha do Nexus por
# 190 s, e 20 aberturas por minuto paravam o Nexus de todos. Depois de MUDO_FALHAS seguidas sem resposta, as leituras dos MUDO_S
# seguintes falham na hora, com o mesmo texto e a mesma cópia velha na tela. Uma falha só não cala nada (em 16/12 metade das
# conexões novas se perdia), e a recusa com número (502, 503) não conta: ela já volta rápido.
MUDO_FALHAS, MUDO_S = 2, 20.0
_mudo: dict[str, tuple[int, float]] = {}              # endereço -> (falhas seguidas, a hora da última)


def _anotar(url: str, respondeu: bool, comecou: float = 0.0) -> None:
    """`comecou`: a hora em que saiu o pedido que falhou. O que já estava no ar quando a falha anterior veio não é "seguida": num
    pico, duas leituras lentas que vencem juntas calariam todas as outras. Com o COS já calado, ela estica o silêncio."""
    with _trava:
        falhas, quando = _mudo.get(url, (0, 0.0))
        if respondeu:
            _mudo.pop(url, None)
        elif comecou >= quando or falhas >= MUDO_FALHAS:
            _mudo[url] = (falhas + 1, time.monotonic())


def _pedir(f: Fonte, caminho: str, timeout: float = TIMEOUT_S):
    """GET com a chave no cabeçalho. O erro diz o que aconteceu em palavras, nunca a chave. O `timeout` maior é só da
    primeira carga das Normalizações (nexus/cos/normalizacoes.py: 360 itens levam ~2,4 s lá)."""
    with _trava:
        falhas, quando = _mudo.get(f.url, (0, 0.0))
    comecou = time.monotonic()
    if falhas >= MUDO_FALHAS and comecou - quando < MUDO_S:
        raise FonteErro("o Andamento não respondeu")
    # O gzip (15/12/2026): a leitura ao vivo dos inversores tinha 1,78 MB de JSON, e em gzip 141 KB. O Andamento só
    # comprime quando o pedido diz que aceita; o urllib não diz sozinho, nem descomprime sozinho (`_corpo`).
    req = urllib.request.Request(f.url + caminho, headers={"X-Nexus-Chave": f.chave, "User-Agent": "Nexus-GridCo/1 (cos)",
                                                           "Accept-Encoding": "gzip"})
    try:
        with _abrir(req, timeout=timeout) as r:
            corpo = _corpo(r)
    except urllib.error.HTTPError as ex:
        _anotar(f.url, True)
        motivo = {
            401: "o Andamento recusou a chave do Nexus",
            404: "o Andamento não tem este cliente, ou a rota do Nexus está desligada lá",
            503: "o Andamento ainda não tem leitura deste cliente",
        }.get(ex.code, f"o Andamento respondeu {ex.code}")
        raise FonteErro(motivo, ex.code) from None
    except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException, EOFError, zlib.error) as ex:
        # as três últimas são a resposta cortada no meio (16/12/2026): `IncompleteRead`, o gzip pela metade (`EOFError`,
        # `zlib.error`). Não são OSError nem ValueError, e escapavam daqui sem virar FonteErro.
        _anotar(f.url, False, comecou)
        raise FonteErro(f"o Andamento não respondeu ({type(ex).__name__})") from None
    _anotar(f.url, True)
    try:
        return json.loads(corpo.decode("utf-8"))
    except ValueError:
        raise FonteErro("o Andamento respondeu algo que não é JSON") from None


def validar(d) -> dict:
    if not isinstance(d, dict):
        raise FonteErro("a resposta do Andamento não é um objeto")
    if d.get("versao") != VERSAO_DO_CONTRATO:
        raise FonteErro(f"o Andamento fala a versão {d.get('versao')!r} do contrato, e o Nexus entende a {VERSAO_DO_CONTRATO}")
    for k, tipo in (("usinas", list), ("eventos", list), ("placar", dict), ("problemas", list), ("fotografias", list)):
        if not isinstance(d.get(k), tipo):
            raise FonteErro(f"a resposta do Andamento não tem {k}")
    return d


def _por_tras(config) -> bool:
    """Ler por trás (thread) só fora dos testes: neles tudo é síncrono, determinístico e sem rede."""
    return not config.get("TESTING")


def _no_ar(chave: tuple) -> threading.Event | None:
    """A leitura no ar desta chave, ou None. Chamar com `_trava`. A que passou de NO_AR_MAX_S está perdida: sai daqui
    (quem a esperava é solto) e a próxima tela pede de novo."""
    ev = _voando.get(chave)
    if ev is not None and time.monotonic() - _voando_desde.get(chave, 0.0) > NO_AR_MAX_S:
        _voando.pop(chave, None)
        _voando_desde.pop(chave, None)
        ev.set()
        return None
    return ev


def _com_copia(config, chave: tuple, ttl: float, buscar, cliente: str = "") -> Leitura:
    """A leitura com a cópia na frente (ver a explicação do módulo). `buscar()` devolve os dados validados ou levanta
    FonteErro; ela roda sem o contexto do Flask (pode rodar numa thread)."""
    agora = time.monotonic()
    with _trava:
        em_cache = _cache.get(chave)
        voando = _no_ar(chave)
        falha = _falha.get(chave)
    if em_cache:
        idade = agora - em_cache[0]
        if idade < ttl:
            return Leitura(cliente, em_cache[1], lido_em=em_cache[2])
        if idade < COPIA_MAX_S and _por_tras(config):
            if not voando:
                _ler_por_tras(chave, buscar)
            # a falha recente da leitura de trás aparece na tela (dita velha), sem esconder a cópia
            if falha and falha[0] >= em_cache[0]:
                return Leitura(cliente, em_cache[1], lido_em=em_cache[2], erro=falha[1], velha=True)
            return Leitura(cliente, em_cache[1], lido_em=em_cache[2])
    return _ler_agora(chave, buscar, cliente, em_cache)


def _ler_agora(chave: tuple, buscar, cliente: str, em_cache) -> Leitura:
    """A leitura que a tela espera, com um pedido só por chave: quem chega com ela no ar espera a mesma resposta."""
    with _trava:
        ev = _no_ar(chave)
        dono = ev is None
        if dono:
            ev = _voando[chave] = threading.Event()
            _voando_desde[chave] = time.monotonic()
    if not dono:
        ev.wait(max(TIMEOUT_S, TIMEOUT_OCORRENCIAS_S, TIMEOUT_CURVAS_S) + 5)
        with _trava:
            c = _cache.get(chave)
            falha = _falha.get(chave)
        if c and (not em_cache or c[0] > em_cache[0]):
            return Leitura(cliente, c[1], lido_em=c[2])
        erro = falha[1] if falha else "o Andamento não respondeu a tempo"
        return Leitura(cliente, c[1], lido_em=c[2], erro=erro, velha=True) if c else Leitura(cliente, None, erro=erro)
    try:
        dados = buscar()
    except FonteErro as ex:
        with _trava:
            _falha[chave] = (time.monotonic(), str(ex))
        if em_cache:
            return Leitura(cliente, em_cache[1], lido_em=em_cache[2], erro=str(ex), velha=True)
        return Leitura(cliente, None, erro=str(ex))
    finally:
        with _trava:
            if _voando.get(chave) is ev:      # a perdida que volta tarde não solta a leitura nova da mesma chave
                _voando.pop(chave, None)
                _voando_desde.pop(chave, None)
        ev.set()
    with _trava:
        _cache[chave] = (time.monotonic(), dados, time.time())
        _falha.pop(chave, None)
    return Leitura(cliente, dados, lido_em=time.time())


def _ler_por_tras(chave: tuple, buscar) -> None:
    def ler():
        try:
            _ler_agora(chave, buscar, "", None)
        except Exception:                  # noqa: BLE001 — a leitura de trás nunca derruba nada; a tela segue com a cópia
            pass
    threading.Thread(target=ler, name="cos-copia", daemon=True).start()


def _aquecer_irmaos(config, tipo: str, ler_um, cliente: str) -> None:
    """A primeira leitura fria de um cliente chama, por trás, a dos outros clientes do mesmo tipo, LEITURAS_JUNTAS de cada
    vez: a tela que lê os 7 clientes em fila encontra os outros já no ar (e espera junto) em vez de pedir um por um."""
    if not _por_tras(config):
        return
    agora = time.monotonic()
    with _trava:
        if agora - _irmaos_em.get(tipo, -1e9) < IRMAOS_S:
            return
        _irmaos_em[tipo] = agora
    lista, _erro = clientes(config)
    outros = [c for c in lista if c != cliente]
    if not outros:
        return

    def todos():
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=LEITURAS_JUNTAS, thread_name_prefix="cos-irmaos") as ex:
            list(ex.map(lambda c: _sem_erro(ler_um, c), outros))
    threading.Thread(target=todos, name="cos-irmaos", daemon=True).start()


def _sem_erro(f, *a):
    try:
        return f(*a)
    except Exception:                      # noqa: BLE001
        return None


def _fria(chave: tuple) -> bool:
    with _trava:
        return chave not in _cache


def aquecer(config) -> None:
    """Enche, por trás, as cópias que as telas do COS leem (chamar ao subir o Nexus e na pré-carga). Os clientes saem
    LEITURAS_JUNTAS de cada vez; nada disso segura a subida nem uma tela."""
    if not _por_tras(config) or not fonte(config).ligada:
        return

    def tudo():
        from concurrent.futures import ThreadPoolExecutor
        lista, _erro = clientes(config)
        tarefas = [lambda: ler_geracao(config), lambda: ler_curvas(config), lambda: ler_os_abertas(config),
                   lambda: ler_carteiras(config)]
        for c in lista:
            tarefas += [lambda c=c: ler(config, c), lambda c=c: ler_ocorrencias(config, c, DIAS_PADRAO)]
        with ThreadPoolExecutor(max_workers=LEITURAS_JUNTAS, thread_name_prefix="cos-aquecer") as ex:
            list(ex.map(lambda t: _sem_erro(t), tarefas))
    threading.Thread(target=tudo, name="cos-aquecer", daemon=True).start()


def clientes(config) -> tuple[list[str], str]:
    """(clientes, erro). Os da configuração, ou a lista do Andamento."""
    f = fonte(config)
    if not f.ligada:
        return [], ""
    if f.clientes:
        return f.clientes, ""
    agora = time.monotonic()
    with _trava:
        em_cache = _cache_clientes.get(f.url)
        if em_cache and agora - em_cache[0] < TTL_CLIENTES_S:
            return em_cache[1], ""
    try:
        d = _pedir(f, "/api/nexus/clientes")
        lista = [str(c) for c in d.get("clientes", []) if str(c).strip()] if isinstance(d, dict) else []
    except FonteErro as ex:
        return (em_cache[1] if em_cache else []), str(ex)
    with _trava:
        _cache_clientes[f.url] = (agora, lista)
    return lista, ""


def ler(config, cliente: str) -> Leitura:
    f = fonte(config)
    if not f.ligada:
        return Leitura(cliente, None, erro="a fonte do Andamento não está ligada neste servidor")
    chave = (f.url, cliente)
    if _fria(chave):
        _aquecer_irmaos(config, "fotografia", lambda c: ler(config, c), cliente)
    return _com_copia(config, chave, TTL_S,
                      lambda: validar(_pedir(f, "/api/nexus/" + urllib.parse.quote(cliente, safe=""))), cliente)


# O que a tela Base → Chaves do Nexus aceita (nexus/auth/chaves.py chama `conferir_para_a_tela`).
ENDERECO = re.compile(r"https?://[A-Za-z0-9.\-]+(?::\d{1,5})?/?")
FORMATO_DA_CHAVE = re.compile(r"[A-Za-z0-9_\-]{16,256}")


def conferir_para_a_tela(nome: str, valor: str, config) -> str:
    """A conferência das duas chaves do Andamento antes de a tela gravar (22/10/2026). Devolve o que se viu, para o aviso
    da tela; FonteErro = nada é gravado. O texto nunca leva a chave.

    O endereço se confere falando com ele (qualquer resposta HTTP prova que há um servidor ali; a do Andamento diz se a
    chave já gravada abre). A chave se confere pedindo a lista de clientes com ela, no endereço já gravado; sem endereço
    ela é gravada sem conferir, e a gravação do endereço diz depois se ela abre."""
    atual = fonte(config)
    if nome == URL:
        if not ENDERECO.fullmatch(valor):
            raise FonteErro("isto não é um endereço como http://servidor:3002, sem caminho depois da porta")
        try:
            _pedir(Fonte(url=valor.rstrip("/"), chave=atual.chave or "sem-chave"), "/api/nexus/clientes")
            return "o Andamento respondeu, e a chave gravada abre os dados"
        except FonteErro as e:
            if e.codigo == 401:
                return ("o Andamento respondeu, mas a chave gravada não abre: cole a chave de novo" if atual.chave
                        else "o Andamento respondeu; falta gravar a chave")
            if e.codigo == 404:
                return "o Andamento respondeu, mas a rota do Nexus está desligada nele (falta a ANDAMENTO_NEXUS_CHAVE lá)"
            if e.codigo is None:
                raise FonteErro(f"não consegui falar com {valor} ({e})") from None
            raise FonteErro(f"{valor} respondeu {e.codigo}: não parece o Andamento") from None
    if nome == CHAVE:
        if not FORMATO_DA_CHAVE.fullmatch(valor):
            raise FonteErro("isto não parece a chave do Andamento (a ANDAMENTO_NEXUS_CHAVE do servidor da Ronda COS)")
        if not atual.url:
            return "gravada sem conferir: grave também o endereço do Andamento, e ele diz se a chave abre"
        try:
            d = _pedir(Fonte(url=atual.url, chave=valor), "/api/nexus/clientes")
        except FonteErro as e:
            if e.codigo == 401:
                raise FonteErro("o Andamento recusou esta chave") from None
            raise FonteErro(str(e)) from None
        n = len(d.get("clientes") or []) if isinstance(d, dict) else 0
        return f"o Andamento aceitou a chave ({n} {'cliente' if n == 1 else 'clientes'})"
    raise FonteErro("chave desconhecida")


# A tela Ocorrências (22/10/2026) lê outra rota do Andamento, com contrato próprio: o ciclo de cada ocorrência de um
# período (`GET /api/nexus/<cliente>/ocorrencias?dias=N`). Os dias que a tela oferece; o Andamento aceita de 1 a 30.
VERSAO_DAS_OCORRENCIAS = 1
DIAS_DAS_OCORRENCIAS = (1, 7, 30)
DIAS_PADRAO = 7
# O ciclo muda devagar (um envio, uma transição): 60 s de cópia por cliente e período.
TTL_OCORRENCIAS_S = 60
# ⚠ O PRAZO DA LEITURA DO CICLO É 20 s, e não os 5 s das outras rotas (11/11/2026, o dono com a tela dizendo "Thopen: o
# Andamento não respondeu (TimeoutError)"). Desde 11/11 a resposta leva o que aconteceu (descrição, notas): a Thopen de
# 30 dias passou a ~1 MB e 2,6 s no servidor parado, e a viagem pela internet mais um pico de carga passavam dos 5 s. É
# leitura de tela, com a cópia de 60 s na frente: esperar mais não segura ninguém, e a falha mostrava a cópia velha.
TIMEOUT_OCORRENCIAS_S = 20


def validar_ocorrencias(d) -> dict:
    if not isinstance(d, dict):
        raise FonteErro("a resposta do Andamento não é um objeto")
    if d.get("versao") != VERSAO_DAS_OCORRENCIAS:
        raise FonteErro(f"o Andamento fala a versão {d.get('versao')!r} das ocorrências, e o Nexus entende a "
                        f"{VERSAO_DAS_OCORRENCIAS}")
    if not isinstance(d.get("ocorrencias"), list) or not isinstance(d.get("envio_ao_cliente"), dict):
        raise FonteErro("a resposta do Andamento não tem as ocorrências")
    return d


def ler_ocorrencias(config, cliente: str, dias: int) -> Leitura:
    """O ciclo das ocorrências de um cliente nos últimos `dias` (a tela Ocorrências). Na falha, a última cópia boa
    continua, dita velha — o mesmo trato da leitura da fotografia."""
    f = fonte(config)
    if not f.ligada:
        return Leitura(cliente, None, erro="a fonte do Andamento não está ligada neste servidor")
    dias = dias if dias in DIAS_DAS_OCORRENCIAS else DIAS_PADRAO
    chave = (f.url, f"{cliente}|ocorrencias|{dias}")
    if _fria(chave):
        _aquecer_irmaos(config, f"ocorrencias|{dias}", lambda c: ler_ocorrencias(config, c, dias), cliente)
    return _com_copia(config, chave, TTL_OCORRENCIAS_S, lambda: validar_ocorrencias(_pedir(
        f, f"/api/nexus/{urllib.parse.quote(cliente, safe='')}/ocorrencias?dias={dias}", timeout=TIMEOUT_OCORRENCIAS_S)), cliente)


# A tela Acionamentos e distribuidoras (26/10/2026) lê a terceira rota, com contrato próprio: a UC de cada usina, o canal
# de cada concessionária e os chamados de 30 dias (`GET /api/nexus/<cliente>/distribuidoras`). Muda devagar: 60 s.
VERSAO_DAS_DISTRIBUIDORAS = 1
TTL_DISTRIBUIDORAS_S = 60


def validar_distribuidoras(d) -> dict:
    if not isinstance(d, dict):
        raise FonteErro("a resposta do Andamento não é um objeto")
    if d.get("versao") != VERSAO_DAS_DISTRIBUIDORAS:
        raise FonteErro(f"o Andamento fala a versão {d.get('versao')!r} das distribuidoras, e o Nexus entende a "
                        f"{VERSAO_DAS_DISTRIBUIDORAS}")
    for k in ("usinas", "canais", "chamados"):
        if not isinstance(d.get(k), list):
            raise FonteErro(f"a resposta do Andamento não tem {k}")
    return d


def ler_distribuidoras(config, cliente: str) -> Leitura:
    """As UCs, os canais e os chamados à concessionária de um cliente (a tela Acionamentos). Na falha, a última cópia
    boa continua, dita velha; o Andamento de antes da rota responde 404 e a tela diz que ele ainda não a tem."""
    f = fonte(config)
    if not f.ligada:
        return Leitura(cliente, None, erro="a fonte do Andamento não está ligada neste servidor")
    chave = (f.url, f"{cliente}|distribuidoras")
    if _fria(chave):
        _aquecer_irmaos(config, "distribuidoras", lambda c: ler_distribuidoras(config, c), cliente)
    return _com_copia(config, chave, TTL_DISTRIBUIDORAS_S, lambda: validar_distribuidoras(
        _pedir(f, f"/api/nexus/{urllib.parse.quote(cliente, safe='')}/distribuidoras")), cliente)


# O relatório dos religamentos remotos com falha (01/12/2026, o dono: "coloca uma opção de download desses relatorios
# por cliente no nexus"): a lista de um cliente num período (`GET /api/nexus/<cliente>/religamentos-remotos`) e os
# prints, um a um (`.../print/<id>`, os bytes). SEM CÓPIA: é um download, pedido de vez em quando, e tem de ser o de
# agora. Os prints vêm de quatro em quatro, como as leituras por trás (o servidor da Ronda COS é pequeno).
VERSAO_DOS_RELIGAMENTOS_REMOTOS = 1
TIMEOUT_DO_PRINT_S = 20
_ID_DO_PRINT = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)


def validar_religamentos_remotos(d) -> dict:
    if not isinstance(d, dict):
        raise FonteErro("a resposta do Andamento não é um objeto")
    if d.get("versao") != VERSAO_DOS_RELIGAMENTOS_REMOTOS:
        raise FonteErro(f"o Andamento fala a versão {d.get('versao')!r} dos religamentos remotos, e o Nexus entende a "
                        f"{VERSAO_DOS_RELIGAMENTOS_REMOTOS}")
    if not isinstance(d.get("religamentos"), list):
        raise FonteErro("a resposta do Andamento não tem religamentos")
    return d


def ler_religamentos_remotos(config, cliente: str, desde: str, ate: str) -> dict:
    """Os religamentos remotos que falharam ou não foram tentados de um cliente, de `desde` a `ate` (AAAA-MM-DD, dias
    de Brasília, inclusive). Erra com FonteErro, em palavras."""
    f = fonte(config)
    if not f.ligada:
        raise FonteErro("a fonte do Andamento não está ligada neste servidor")
    q = urllib.parse.urlencode({"desde": desde, "ate": ate})
    return validar_religamentos_remotos(_pedir(
        f, f"/api/nexus/{urllib.parse.quote(cliente, safe='')}/religamentos-remotos?{q}"))


def _pedir_bytes(f: Fonte, caminho: str, timeout: float = TIMEOUT_DO_PRINT_S) -> tuple[str, bytes] | None:
    """GET de um arquivo, com a chave no cabeçalho: (tipo, bytes), ou None quando o Andamento diz que não existe (404)."""
    req = urllib.request.Request(f.url + caminho, headers={"X-Nexus-Chave": f.chave, "User-Agent": "Nexus-GridCo/1 (cos)"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 — endereço do .env
            return (r.headers.get_content_type() or "application/octet-stream", r.read())
    except urllib.error.HTTPError as ex:
        if ex.code == 404:
            return None
        raise FonteErro("o Andamento recusou a chave do Nexus" if ex.code == 401 else f"o Andamento respondeu {ex.code}",
                        ex.code) from None
    except (urllib.error.URLError, TimeoutError, OSError) as ex:
        raise FonteErro(f"o Andamento não respondeu ({type(ex).__name__})") from None


def ler_prints_dos_religamentos(config, cliente: str, ids: list[str]) -> dict[str, bytes]:
    """Os bytes de cada print (id → bytes). O print que não existe mais (a retenção da Ronda COS apaga) fica de fora, e
    o relatório diz que ele não está mais lá; a falha da rede derruba o pedido inteiro (FonteErro)."""
    f = fonte(config)
    if not f.ligada:
        raise FonteErro("a fonte do Andamento não está ligada neste servidor")
    base = f"/api/nexus/{urllib.parse.quote(cliente, safe='')}/religamentos-remotos/print/"
    validos = [i for i in dict.fromkeys(ids) if isinstance(i, str) and _ID_DO_PRINT.match(i)]
    if not validos:
        return {}
    with ThreadPoolExecutor(max_workers=LEITURAS_JUNTAS) as ex:
        lidos = list(ex.map(lambda i: (i, _pedir_bytes(f, base + i)), validos))
    return {i: r[1] for i, r in lidos if r is not None and r[0].startswith("image/")}


# A tela OS em aberto (27/10/2026) lê a quarta rota, com contrato próprio: o Panorama da Ronda COS, de TODOS os clientes
# numa resposta só (`GET /api/nexus/os-abertas`). A varredura do Fracttal lá roda de 30 em 30 min: 60 s de cópia.
VERSAO_DAS_OS_ABERTAS = 1
TTL_OS_ABERTAS_S = 60


def validar_os_abertas(d) -> dict:
    if not isinstance(d, dict):
        raise FonteErro("a resposta do Andamento não é um objeto")
    if d.get("versao") != VERSAO_DAS_OS_ABERTAS:
        raise FonteErro(f"o Andamento fala a versão {d.get('versao')!r} das OS abertas, e o Nexus entende a "
                        f"{VERSAO_DAS_OS_ABERTAS}")
    if not isinstance(d.get("os"), list) or not isinstance(d.get("cortes"), dict):
        raise FonteErro("a resposta do Andamento não tem as OS abertas")
    return d


def ler_os_abertas(config) -> Leitura:
    """O Panorama das OS abertas que o COS abriu (a tela OS em aberto). Na falha, a última cópia boa continua, dita
    velha. O Andamento de antes da rota responde 404, e o erro diz isso, e não "não tem este cliente"."""
    f = fonte(config)
    if not f.ligada:
        return Leitura("", None, erro="a fonte do Andamento não está ligada neste servidor")

    def buscar():
        try:
            return validar_os_abertas(_pedir(f, "/api/nexus/os-abertas"))
        except FonteErro as ex:
            if ex.codigo == 404:
                raise FonteErro("o Andamento ainda não tem a rota das OS abertas, ou a rota do Nexus está desligada lá",
                                404) from None
            raise
    return _com_copia(config, (f.url, "|os-abertas"), TTL_OS_ABERTAS_S, buscar)


# A Mesa do operador e o Desempenho da equipe (05/11/2026) leem a quinta rota: a carteira de cada operador da Ronda COS (a
# aba "Operador x clientes"), com o e-mail trocado pelo HMAC-SHA256 com a chave do Nexus (`GET /api/nexus/carteiras`). A
# carteira muda quando a gestão a edita (raro): 5 min de cópia, como a lista de clientes.
VERSAO_DAS_CARTEIRAS = 1
TTL_CARTEIRAS_S = 300


def chave_da_pessoa(email: str, chave: str) -> str:
    """O HMAC do e-mail (minúsculo, sem espaço) com a chave do Nexus: a mesma conta do Andamento
    (`servico/nexus-carteiras.ts`). O e-mail não vai ao Andamento nem volta de lá."""
    return hmac.new(chave.encode("utf-8"), email.strip().lower().encode("utf-8"), hashlib.sha256).hexdigest()


def validar_carteiras(d) -> dict:
    if not isinstance(d, dict):
        raise FonteErro("a resposta do Andamento não é um objeto")
    if d.get("versao") != VERSAO_DAS_CARTEIRAS:
        raise FonteErro(f"o Andamento fala a versão {d.get('versao')!r} das carteiras, e o Nexus entende a "
                        f"{VERSAO_DAS_CARTEIRAS}")
    if not isinstance(d.get("carteiras"), list):
        raise FonteErro("a resposta do Andamento não tem as carteiras")
    return d


def ler_carteiras(config) -> Leitura:
    """As carteiras dos operadores (a Mesa e o Desempenho). Na falha, a última cópia boa continua, dita velha; o
    Andamento de antes da rota responde 404, e o erro diz isso."""
    f = fonte(config)
    if not f.ligada:
        return Leitura("", None, erro="a fonte do Andamento não está ligada neste servidor")

    def buscar():
        try:
            return validar_carteiras(_pedir(f, "/api/nexus/carteiras"))
        except FonteErro as ex:
            if ex.codigo == 404:
                raise FonteErro("o Andamento ainda não tem a rota das carteiras, ou a rota do Nexus está desligada lá",
                                404) from None
            raise
    return _com_copia(config, (f.url, "|carteiras"), TTL_CARTEIRAS_S, buscar)


# A geração ao vivo (09/11/2026, a aba Monitoramento): o kW de agora e a curva do dia das usinas com logger (SCADA Grid) e
# do SunOP. O Andamento repassa a API da Ronda COS (`GET /api/nexus/geracao` e `/geracao/curvas`), que monta o mesmo cartão
# da tela de monitoramento de lá. A montagem fria (logo depois de um deploy de lá) passou de 7 s; aquecida, ~1 s; o
# Andamento espera a API até 12 s (o agora) e 20 s (as curvas), e o Nexus espera um pouco mais que isso. A cópia daqui é
# curta (o kW muda a cada leitura) e, na falha, a última leitura boa fica na tela, dita velha.
VERSAO_DA_GERACAO = 1
TTL_GERACAO_S = 20
TTL_CURVAS_S = 60
TIMEOUT_GERACAO_S = 15
TIMEOUT_CURVAS_S = 25
PASSO_DAS_CURVAS_MIN = 15


def validar_geracao(d) -> dict:
    if not isinstance(d, dict):
        raise FonteErro("a resposta do Andamento não é um objeto")
    if d.get("versao") != VERSAO_DA_GERACAO:
        raise FonteErro(f"o Andamento fala a versão {d.get('versao')!r} da geração, e o Nexus entende a {VERSAO_DA_GERACAO}")
    if not isinstance(d.get("usinas"), list) or not isinstance(d.get("fontes"), dict):
        raise FonteErro("a resposta do Andamento não tem a geração das usinas")
    return d


def validar_curvas(d) -> dict:
    if not isinstance(d, dict):
        raise FonteErro("a resposta do Andamento não é um objeto")
    if d.get("versao") != VERSAO_DA_GERACAO:
        raise FonteErro(f"o Andamento fala a versão {d.get('versao')!r} das curvas, e o Nexus entende a {VERSAO_DA_GERACAO}")
    if not isinstance(d.get("curvas"), list) or not isinstance(d.get("passo_min"), int):
        raise FonteErro("a resposta do Andamento não tem as curvas do dia")
    return d


def _ler_geracao(config, nome: str, caminho: str, validar, ttl: int, timeout: float, esperar: bool = True) -> Leitura:
    f = fonte(config)
    if not f.ligada:
        return Leitura("", None, erro="a fonte do Andamento não está ligada neste servidor")

    def buscar():
        try:
            return validar(_pedir(f, caminho, timeout=timeout))
        except FonteErro as ex:
            if ex.codigo == 404:
                raise FonteErro("o Andamento ainda não tem a rota da geração, ou a rota do Nexus está desligada lá",
                                404) from None
            if ex.codigo == 503:
                raise FonteErro("a API da Ronda COS não respondeu ao Andamento", 503) from None
            raise
    chave = (f.url, "|" + nome)
    # sem esperar (16/12/2026, as curvas de ontem da faixa): sem cópia nenhuma, a leitura sai por trás e a tela segue sem
    # ela; a troca seguinte do corpo (30 s) já a encontra. Nos testes (sem leitura por trás) é síncrona, como o resto.
    if not esperar and _por_tras(config):
        with _trava:
            tem, voando = chave in _cache, _no_ar(chave) is not None
        if not tem:
            if not voando:
                _ler_por_tras(chave, buscar)
            return Leitura("", None)
    return _com_copia(config, chave, ttl, buscar)


def ler_geracao(config) -> Leitura:
    """O kW de agora de cada usina com logger ou do SunOP (uma linha por cartão da tela de monitoramento da Ronda COS)."""
    return _ler_geracao(config, "geracao", "/api/nexus/geracao", validar_geracao, TTL_GERACAO_S, TIMEOUT_GERACAO_S)


def ler_curvas(config, dia: str = "", esperar: bool = True) -> Leitura:
    """As curvas do dia de todas as usinas com logger e do SunOP, de PASSO_DAS_CURVAS_MIN em PASSO_DAS_CURVAS_MIN minutos (a
    média das janelas de 5 min gravadas). A Ronda COS grava a série do SunOP desde 13/11/2026; a planta ainda sem amostra
    vem sem curva (`tem_curva` falso).

    `dia` (AAAA-MM-DD, 16/12/2026) pede as de um dia que já passou: a faixa do Monitoramento compara hoje com ONTEM. O dia
    que passou não muda mais, e a mesma leitura serve uma hora (`TTL_DIA_PASSADO_S`). `esperar=False` não segura a tela
    na primeira leitura (ver `_ler_geracao`)."""
    if dia:
        return _ler_geracao(config, "curvas|" + dia, f"/api/nexus/geracao/curvas?dia={dia}&passo={PASSO_DAS_CURVAS_MIN}",
                            validar_curvas, TTL_DIA_PASSADO_S, TIMEOUT_CURVAS_S, esperar=esperar)
    return _ler_geracao(config, "curvas", f"/api/nexus/geracao/curvas?passo={PASSO_DAS_CURVAS_MIN}", validar_curvas,
                        TTL_CURVAS_S, TIMEOUT_CURVAS_S)


# ── Os inversores ao vivo (12/11/2026): a janela dos inversores do Monitoramento, de 3 em 3 s ─────────────────────────
# O navegador da pessoa logada no Nexus pede ao Nexus (`/t/cos/monitoramento/ronda-api/...`), e o Nexus lê o Andamento
# (`/api/nexus/geracao/scada` e `/scada-curva`, a chave de máquina): sem login da Ronda COS. Ao vivo de verdade, então
# NADA da cópia vencida servida na hora (`_com_copia`): a cópia vale `TTL_AO_VIVO_S` e a mesma leitura serve a todos
# (um pedido só por leitura no ar). A curva dos inversores muda de 5 em 5 min: 60 s de cópia.
TTL_AO_VIVO_S = 2.0
# 25/11/2026, os inversores do SunOP na mesma janela: a Ronda COS lê o portal uma vez por minuto (o cache de 60 s por
# planta), então 15 s de cópia aqui não atrasam nada e poupam o Andamento dos pedidos de 20 em 20 s de cada pessoa.
TTL_SUNOP_AO_VIVO_S = 15.0
TTL_CURVA_INVERSORES_S = 60.0
# 13/11/2026, o dia escolhido na janela da usina: o histórico das strings de hoje muda de 5 em 5 min (60 s de cópia,
# como a curva); o de um dia que já passou não muda mais, e a mesma leitura serve uma hora.
TTL_ENTRADAS_S = 60.0
TTL_DIA_PASSADO_S = 3600.0
FALHA_AO_VIVO_S = 5.0                  # a falha não vale o prazo da leitura: "Ontem" aberto com o COS fora ficava uma hora sem a curva
_AO_VIVO_MAX = 200                     # chaves guardadas (as curvas são uma por usina e dia): o resto sai pela idade
_ao_vivo: dict = {}
_ao_vivo_no_ar: dict = {}
_ao_vivo_desde: dict = {}              # quando a leitura no ar começou (NO_AR_MAX_S, como as cópias)
_ao_vivo_trava = threading.Lock()


def ler_ao_vivo(config, caminho: str, ttl: float) -> tuple[dict | None, str]:
    """(dados, erro) de um caminho do Andamento, com a cópia de `ttl` s e um pedido só por caminho no ar."""
    f = fonte(config)
    if not f.ligada:
        return None, "a fonte do Andamento não está ligada neste servidor"
    chave = (f.url, caminho)
    with _ao_vivo_trava:
        c = _ao_vivo.get(chave)
        if c and time.monotonic() - c[0] < (ttl if c[1] is not None else min(ttl, FALHA_AO_VIVO_S)):
            return c[1], c[2]
        no_ar = _ao_vivo_no_ar.get(chave)
        if no_ar is not None and time.monotonic() - _ao_vivo_desde.get(chave, 0.0) > NO_AR_MAX_S:
            _ao_vivo_no_ar.pop(chave, None)   # a leitura perdida (NO_AR_MAX_S): quem a esperava é solto, e esta pede de novo
            _ao_vivo_desde.pop(chave, None)
            no_ar.set()
            no_ar = None
        dono = no_ar is None
        if dono:
            no_ar = _ao_vivo_no_ar[chave] = threading.Event()
            _ao_vivo_desde[chave] = time.monotonic()
    if not dono:
        no_ar.wait(TIMEOUT_GERACAO_S + 1)
        with _ao_vivo_trava:
            c = _ao_vivo.get(chave)
        return (c[1], c[2]) if c else (None, "a leitura ao vivo não respondeu")
    # O `finally` (16/12/2026): um erro que não fosse FonteErro saía daqui sem soltar a chave, e a leitura ao vivo
    # daquele caminho nunca mais era pedida (a janela dos inversores parada até o Nexus reiniciar).
    try:
        try:
            r = (_pedir(f, caminho, timeout=TIMEOUT_GERACAO_S), "")
        except FonteErro as ex:
            r = (None, str(ex))
        except Exception as ex:               # noqa: BLE001 — qualquer outro erro vira a falha da leitura, nunca a trava
            r = (None, f"o Andamento não respondeu ({type(ex).__name__})")
        with _ao_vivo_trava:
            _ao_vivo[chave] = (time.monotonic(), *r)
            if len(_ao_vivo) > _AO_VIVO_MAX:
                for k in sorted(_ao_vivo, key=lambda k: _ao_vivo[k][0])[:len(_ao_vivo) - _AO_VIVO_MAX]:
                    _ao_vivo.pop(k, None)
    finally:
        with _ao_vivo_trava:
            if _ao_vivo_no_ar.get(chave) is no_ar:
                _ao_vivo_no_ar.pop(chave, None)
                _ao_vivo_desde.pop(chave, None)
        no_ar.set()
    return r


# O GZIP AO NAVEGADOR (15/12/2026; o dono, com a janela da Rio do Peixe I parada em "Lendo os inversores na Ronda COS…":
# "a demora pra abrir essa tela ta me incomodando muito"). A leitura ao vivo tinha 1,78 MB de JSON e ia inteira a cada
# pedido da tela, de 3 em 3 s por pessoa, refeita pelo `jsonify` a cada vez. Agora ela é comprimida UMA vez por
# leitura (a cópia de `ler_ao_vivo`): quem pede na mesma janela de cópia leva os mesmos bytes.
NIVEL_GZIP = 5
_ao_vivo_gz: dict = {}


def corpo_em_gzip(config, caminho: str, dados) -> bytes:
    """O JSON de `dados` em gzip, feito uma vez por leitura de `caminho` em `ler_ao_vivo` (a mesma chave e hora)."""
    chave = (fonte(config).url, caminho)
    with _ao_vivo_trava:
        c = _ao_vivo.get(chave)
        feito = _ao_vivo_gz.get(chave)
    marca = c[0] if c and c[1] is dados else None
    if marca is not None and feito and feito[0] == marca:
        return feito[1]
    corpo = gzip.compress(json.dumps(dados, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), compresslevel=NIVEL_GZIP)
    if marca is not None:
        with _ao_vivo_trava:
            _ao_vivo_gz[chave] = (marca, corpo)
            if len(_ao_vivo_gz) > _AO_VIVO_MAX:
                for k in [k for k in _ao_vivo_gz if k not in _ao_vivo]:
                    _ao_vivo_gz.pop(k, None)
    return corpo


# ── O nome de campo do inversor (26/11/2026): o primeiro repasse do Nexus que ESCREVE ─────────────────────────────────
# O operador renomeia o inversor e corrige o S/N no detalhe da janela do Monitoramento; quem grava é a API da Ronda COS
# (`/geracao/inversor-campo*` lá), pelo Andamento (`/api/nexus/inversor-campo*`). Diferente da leitura, a RECUSA tem corpo:
# a API diz em palavras por que não gravou ("já existe um INV3 nesta usina", 409) e a tela mostra essa frase. Por isso
# `_enviar` devolve (status, corpo) em vez de levantar `FonteErro` no 4xx.
TIMEOUT_INVERSOR_CAMPO_S = 20.0


def _enviar(f: Fonte, metodo: str, caminho: str, corpo: dict | None = None) -> tuple[int, dict]:
    dados = None if corpo is None else json.dumps(corpo).encode("utf-8")
    cab = {"X-Nexus-Chave": f.chave, "User-Agent": "Nexus-GridCo/1 (cos)", "Accept": "application/json"}
    if dados is not None:
        cab["Content-Type"] = "application/json"
    req = urllib.request.Request(f.url + caminho, data=dados, method=metodo, headers=cab)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_INVERSOR_CAMPO_S) as r:  # noqa: S310 — endereço do .env
            d = json.loads(r.read().decode("utf-8"))
            return r.status, d if isinstance(d, dict) else {"erro": "o Andamento respondeu algo que não é um objeto"}
    except urllib.error.HTTPError as ex:
        try:
            d = json.loads(ex.read().decode("utf-8"))
        except (ValueError, OSError):
            d = None
        return ex.code, d if isinstance(d, dict) else {"erro": f"o Andamento respondeu {ex.code}"}
    except (urllib.error.URLError, TimeoutError, OSError) as ex:
        return 503, {"erro": f"o Andamento não respondeu ({type(ex).__name__})"}
    except ValueError:
        return 503, {"erro": "o Andamento respondeu algo que não é JSON"}


def pedir_inversor_campo(config, metodo: str, caminho: str, corpo: dict | None = None) -> tuple[int, dict]:
    """(status, corpo) de uma rota do nome de campo, com a frase da recusa. Sem a fonte ligada, 503 com o motivo."""
    f = fonte(config)
    if not f.ligada:
        return 503, {"erro": "a fonte do Andamento não está ligada neste servidor"}
    return _enviar(f, metodo, caminho, corpo)


def esquecer_ao_vivo(config, caminho: str) -> None:
    """Tira da cópia do ao vivo um caminho: depois de gravar um nome, a leitura seguinte dos cartões já vem com ele (a
    API vence a montagem dela; sem isto, os 2 s da cópia daqui mostrariam o nome antigo)."""
    f = fonte(config)
    with _ao_vivo_trava:
        _ao_vivo.pop((f.url, caminho), None)


def limpar_cache() -> None:
    with _trava:
        _cache.clear()
        _cache_clientes.clear()
        _falha.clear()
        _irmaos_em.clear()
        _mudo.clear()
    with _ao_vivo_trava:
        _ao_vivo.clear()
        _ao_vivo_gz.clear()
        _ao_vivo_no_ar.clear()
        _ao_vivo_desde.clear()


# ----------------------------------------------------------------------------------------------------------------------
# O que as telas mostram (puro: o teste chama direto, sem rede e sem Flask)
# ----------------------------------------------------------------------------------------------------------------------

def agora() -> datetime:
    """O agora em Brasília (o teste o troca para fixar a janela da Parede)."""
    return datetime.now(_BRT)


def instante(iso: str | None) -> datetime | None:
    """O instante do Andamento ("2026-10-22T13:00:00.123456-03:00") em Brasília, ou None."""
    if not iso:
        return None
    try:
        d = datetime.fromisoformat(str(iso))
    except ValueError:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(_BRT)


# A situação do evento como o Andamento a escreve, com o tom da casa (cn-t-*). "normalizada" é a Ronda COS; "encerrada",
# as OS do Fracttal: as duas são a volta.
SITUACOES = {
    "nova": ("Nova", "critico"),
    "atualizada": ("Atualizada", "info"),
    "normalizada": ("Normalizada", "ok"),
    "encerrada": ("Encerrada", "ok"),
}

# A cor da usina no Andamento (corDoStatus) no tom da casa.
CORES = {"verm": "critico", "amar": "alerta", "verde": "ok"}

# O estado de cada envio da fotografia ao WhatsApp, em palavras (db/repositorio.ts do Andamento).
ESTADOS_DO_ENVIO = {
    "ENVIADO": ("enviada", "ok"),
    "RETIDO": ("retida até zerar as pendências", "alerta"),
    "PENDENTE": ("saindo", "info"),
    "ENVIANDO": ("saindo", "info"),
    "FALHOU": ("falhou", "critico"),
    "INCERTO": ("sem confirmação de entrega", "alerta"),
    "PAUSADO": ("envio pausado", "neutro"),
    "SEM_DESTINO": ("sem grupo de WhatsApp", "neutro"),
    "SUPRIMIDO": ("não saiu", "neutro"),
}

# As janelas da Parede de eventos: o Andamento guarda 7 dias de eventos.
JANELAS = {"8h": 8, "24h": 24, "7d": 24 * 7}
JANELA_PADRAO = "24h"


def nomes_dos_problemas(dados: dict) -> dict[str, str]:
    return {str(p.get("id")): str(p.get("nome") or p.get("id")) for p in dados.get("problemas") or []}


def eventos(leituras: list[Leitura], agora: datetime, janela: str = JANELA_PADRAO, cliente: str = "",
            problema: str = "", situacao: str = "") -> dict:
    """A Parede de eventos: os eventos de todos os clientes lidos, do mais novo para o mais velho, na janela.

    Devolve `itens` (já filtrados) e `contagem` por situação e por problema (sobre a janela e o cliente, ANTES dos filtros
    de problema e situação, para o número ao lado de cada filtro dizer quantos ele traz)."""
    horas = JANELAS.get(janela, JANELAS[JANELA_PADRAO])
    desde = agora - timedelta(hours=horas)
    base = []
    for lt in leituras:
        if not lt.dados or (cliente and lt.cliente != cliente):
            continue
        nomes = nomes_dos_problemas(lt.dados)
        anterior = instante(lt.dados.get("fotografia_anterior"))
        # o evento traz só o código curto ("VER100"); o código inteiro ("EX-VER100", o das outras rotas) vem da usina da
        # mesma fotografia, para o nome levar à ficha da usina certa (09/11/2026, nexus/cos/ficha.py)
        codigo_do_cod = {str(u.get("cod")): str(u.get("codigo")) for u in lt.dados.get("usinas") or []
                         if u.get("cod") and u.get("codigo")}
        for e in lt.dados.get("eventos") or []:
            q = instante(e.get("quando"))
            if q is None or q < desde or q > agora + timedelta(minutes=5):
                continue
            sit = str(e.get("situacao") or "")
            rot, tom = SITUACOES.get(sit, (sit.capitalize() or "Evento", "neutro"))
            retro = instante(e.get("retro"))
            base.append({
                "cliente": lt.cliente,
                "quando": q,
                "hora": q.strftime("%H:%M"),
                "dia": q.strftime("%d/%m"),
                "hoje": q.date() == agora.date(),
                "retro": retro,
                "cod": e.get("cod") or "",
                "codigo": codigo_do_cod.get(str(e.get("cod") or ""), ""),
                "nome": e.get("nome") or "",
                "os": str(e.get("os") or ""),
                "problema": str(e.get("problema") or ""),
                "problema_nome": nomes.get(str(e.get("problema") or ""), str(e.get("problema") or "")),
                "situacao": sit,
                "situacao_rotulo": rot,
                "tom": tom,
                "texto": e.get("texto") or "",
                "desde_a_anterior": bool(anterior and q > anterior),
            })
    base.sort(key=lambda x: (x["quando"], x["os"]), reverse=True)
    contagem = {"situacao": {}, "problema": {}}
    for x in base:
        contagem["situacao"][x["situacao"]] = contagem["situacao"].get(x["situacao"], 0) + 1
        contagem["problema"][x["problema"]] = contagem["problema"].get(x["problema"], 0) + 1
    itens = [x for x in base if (not problema or x["problema"] == problema) and (not situacao or x["situacao"] == situacao)]
    return {"itens": itens, "total": len(base), "contagem": contagem, "desde": desde, "janela": janela if janela in JANELAS else JANELA_PADRAO}


def fotografias_por_hora(dados: dict) -> list[dict]:
    """As fotografias das últimas 24 h, uma linha por hora cheia (da mais nova), com o estado de cada região."""
    horas: dict[str, dict] = {}
    for f in dados.get("fotografias") or []:
        h = instante(f.get("hora"))
        if h is None:
            continue
        chave = h.strftime("%Y-%m-%dT%H")
        linha = horas.setdefault(chave, {"hora": h, "rotulo": h.strftime("%d/%m %H:00"), "envios": []})
        rot, tom = ESTADOS_DO_ENVIO.get(str(f.get("estado")), (str(f.get("estado") or "").lower(), "neutro"))
        enviada = instante(f.get("enviada_em"))
        linha["envios"].append({
            "regiao": f.get("regiao_rotulo") or ("Todas as usinas" if not f.get("regiao") else str(f.get("regiao"))),
            "estado": str(f.get("estado") or ""),
            "rotulo": rot,
            "tom": tom,
            "enviada": enviada.strftime("%H:%M") if enviada else "",
        })
    for linha in horas.values():
        linha["envios"].sort(key=lambda x: x["regiao"])
        tons = {e["tom"] for e in linha["envios"]}
        linha["tom"] = "critico" if "critico" in tons else "alerta" if "alerta" in tons else "ok" if tons == {"ok"} else "neutro"
    return sorted(horas.values(), key=lambda x: x["hora"], reverse=True)


def ronda(leitura: Leitura) -> dict | None:
    """A Ronda padronizada de um cliente: o placar, os problemas, as fotografias da hora e as usinas com ocorrência aberta
    (vermelhas primeiro), com o que está aberto em cada uma. Usina sem ocorrência é verde no Andamento (corDoStatus)."""
    d = leitura.dados
    if not d:
        return None
    nomes = nomes_dos_problemas(d)
    ordem = {"verm": 0, "amar": 1}
    usinas = []
    for u in d.get("usinas") or []:
        if not u.get("ocorrencias"):
            continue
        ocorrencias = []
        for o in u.get("ocorrencias") or []:
            nota = o.get("ultima_nota") or None
            quando = instante(nota.get("quando")) if nota else None
            os_ = str(o.get("os") or "")
            ocorrencias.append({
                **o,
                # a ocorrência da Ronda COS ainda sem OS no Fracttal vem como "R-<registro>": conta no placar (é
                # ocorrência aberta), e a tela diz que a OS ainda não existe em vez de mostrar o código interno
                "os_rotulo": f"OS {os_}" if os_.isdigit() else "ainda sem OS",
                "problema_nome": nomes.get(str(o.get("problema") or ""), str(o.get("problema") or "")),
                "tom": "critico" if o.get("severidade_classe") in ("crit", "alto") else "alerta",
                "abertura_em": instante(o.get("abertura")),
                "nota": {"quando": quando.strftime("%d/%m %H:%M") if quando else str(nota.get("quando") or ""),
                         "texto": nota.get("texto") or ""} if nota else None,
            })
        usinas.append({
            **u,
            "tom": CORES.get(str(u.get("cor")), "neutro"),
            "problema_nome": nomes.get(str(u.get("problema") or ""), ""),
            "ocorrencias": ocorrencias,
        })
    usinas.sort(key=lambda u: (ordem.get(str(u.get("cor")), 2), str(u.get("nome") or "")))
    return {
        "cliente": d.get("cliente") or leitura.cliente,
        "gerado_em": instante(d.get("gerado_em")),
        "anterior": instante(d.get("fotografia_anterior")),
        "volta": d.get("volta") or "normalizada",
        "placar": d.get("placar") or {},
        "desde": d.get("desde_a_anterior") or {},
        "problemas": [p for p in d.get("problemas") or [] if p.get("vermelhas") or p.get("amarelas") or p.get("novas") or p.get("voltas")],
        "fotografias": fotografias_por_hora(d),
        "usinas": usinas,
    }
