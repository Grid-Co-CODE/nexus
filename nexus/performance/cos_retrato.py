"""O retrato do COS para a Plataforma de Performance (18/12/2026).

Levi, 18/12/2026: "Por que tantas usinas estão como sem comunicação, sendo que a gente tem elas na porra do COS também?
[...] Só resolve essa porra aí." A plataforma decidia "sem comunicação" só pela API PV (que estava lenta) e nunca lia o
COS: só a Sala de controle lia, pelo Nexus (`/t/performance/sala-de-controle/cos/usinas`), e só com a tela aberta. O
Nexus já lê o Andamento (a leitura da Ronda COS que o Monitoramento do COS mostra); daqui, de `INTERVALO_S` em
`INTERVALO_S`, ele manda à plataforma um RETRATO das usinas do COS (`POST /api/cos/retrato`), e a plataforma passa a
saber, sem abrir tela nenhuma, quais usinas o COS está lendo agora. Escolhido por não precisar de configuração nova (a
chave é um HMAC da `NEXUS_SSO_CHAVE`, a mesma nos dois servidores, como a da recoleta: `coletas/servico.chave_recoleta`)
nem aumentar a carga do Andamento.

**Nenhuma leitura nova do Andamento.** A volta chama `andamento.ler_geracao`, a MESMA cópia de `TTL_GERACAO_S` que o
Monitoramento, a Sala e o vídeo wall usam: no máximo uma leitura por volta, e nenhuma quando alguém está com o
Monitoramento aberto (a cópia está fresca). Com a cópia vencida há pouco, `ler_geracao` devolve a cópia na hora e lê por
trás; o retrato leva a cópia como ela está, sem esperar, e a idade dela vai em `copia_lida_em` (com ninguém olhando o
Monitoramento, ~`INTERVALO_S`: a leitura de trás que a volta anterior disparou). A régua de "sem comunicação" é da
plataforma; daqui sai o cartão da Ronda COS como o Monitoramento o mostra (`monitoramento._linha`), mais a chave crua da
situação e a hora da leitura.

**O contrato** (idêntico em `plataforma/cos_retrato.py` do PerformancePainel; mudou aqui, muda lá no mesmo trabalho):
- `ROTULO`, `VERSAO`; a chave do cabeçalho `X-Cos-Chave` = HMAC-SHA256(`NEXUS_SSO_CHAVE`, `ROTULO`) em hexadecimal; sem a
  `NEXUS_SSO_CHAVE` ou com menos de 32 caracteres (`porta.CHAVE_MINIMA`, a régua do passe) ela não existe.
- O corpo: `{"versao", "gerado_em", "copia_lida_em", "velha", "erro", "usinas": [linha]}`, horários de Brasília sem fuso
  ("2026-12-18T14:05:00"); a linha é a `monitoramento._linha` sem `curva`, `kw_txt`, `lido` e `tem_curva`, mais
  `situacao_chave` (a chave crua do Andamento) e `lido_em`.
- A plataforma recusa mais de `LIMITE_USINAS` usinas e mais de `LIMITE_BYTES` (413); aqui o retrato grande demais nem sai.
- Respostas: 200 `{"ok": true, "usinas": n (as aceitas), "descartadas": d}` (mais `descartada_motivo`, o da primeira, e
  `sem_hora` quando há: desde 19/12/2026 a linha ruim é descartada lá, não o retrato inteiro); o erro vem como
  `{"ok": false, "motivo": "..."}`: 401 (chave errada), 400 (o retrato inteiro fora do contrato), 413; **404 = a
  plataforma sem a chave**, inerte do lado de lá: não é erro grave, só fica anotado.

**Só manda com dado.** Sem leitura do Andamento, ou com a lista de usinas vazia, nada sai: o retrato de antes fica na
plataforma (a regra da casa, "0 nunca por cima de dado": uma leitura vazia não apaga o que a plataforma sabe). A falha
de rede ou de HTTP fica no estado (`estado()`: `ultimo_envio`, `status`, `erro`, `motivo` da plataforma, `descartadas`)
e no log (só quando o TIPO muda), e a volta seguinte tenta de novo: nada derruba o laço.

**De noite não manda** (`NOITE_DE` a `NOITE_ATE`, Brasília): nem lê o Andamento nem faz o POST. A plataforma só usa o
retrato de dia (ver `de_noite`).

**Inerte** sem a chave do Andamento (o PC: cada volta só pula), sem a `NEXUS_SSO_CHAVE`, sem a `NEXUS_PLATAFORMA_URL`
(vazia no PC), com `TESTING`, ou com `NEXUS_COS_RETRATO=0`. A URL é lida como a ponte a lê (`ponte.origem_configurada`,
a leitura do `requests`, e `porta.base_da_plataforma`): http só na própria máquina, senão a chave iria em texto puro.
Quem liga é o `servir.py` e o `app.py`, nunca o `create_app`: teste não fala com a rede.
"""
import hashlib
import hmac
import json
import logging
import threading
import time
from datetime import datetime, timedelta, timezone

from ..cos import andamento as AND
from ..cos import monitoramento as MON

ROTULO = b"nexus/cos/retrato/v1"
VERSAO = 1
CAMINHO = "/api/cos/retrato"
INTERVALO_S = 120
# a 1ª volta logo depois de subir, mas não no meio da subida (a fila de aquecimento do boot): a cópia da geração está
# vazia e a 1ª leitura do Andamento é a da própria volta (até `TIMEOUT_GERACAO_S`)
PRIMEIRA_S = 30
# (conectar, ler): o POST é pequeno (~70 KB com as ~175 usinas de hoje) e a plataforma só guarda; o teto do contrato é 20 s
TIMEOUT_S = (5, 15)
LIMITE_USINAS = 600
LIMITE_BYTES = 1_000_000
FORMATO = "%Y-%m-%dT%H:%M:%S"
# os campos do cartão que são da tela e não do retrato: o desenho da curva, o kW escrito, a hora curta e a marca da curva
FORA_DO_RETRATO = ("curva", "kw_txt", "lido", "tem_curva")
# A noite, (hora, minuto) de Brasília: das 20:00 às 04:30 a volta não lê nem manda (revisão de 19/12/2026). A
# plataforma só usa o retrato de dia: o `_macro_item` e o guarda da telemetria dela só trocam o "sem comunicação" pelo
# COS com o sol alto (`_macro_sol_baixo`: das 07 às 18 h e, com o estado no cadastro, o sol acima de 8°), e a usina que
# calou com o sol (`_calou_com_o_sol`) já sai do "sem comunicação" sem o COS; a Sala, sem retrato de até 30 min, pede ao
# Nexus como antes de 18/12. A janela fica DENTRO da noite da plataforma (das 18 às 07 h) com folga dos dois lados: o
# retrato das 04:30 já está fresco quando ela volta a julgar. São 255 voltas a menos por dia (de 720 para 465 POSTs e
# leituras do Andamento).
NOITE_DE = (20, 0)
NOITE_ATE = (4, 30)
_BRT = timezone(timedelta(hours=-3))
_LOCAIS = ("localhost", "127.0.0.1", "::1")

_TRAVA = threading.Lock()
_LACO = {"thread": None, "parar": threading.Event()}
# `motivo`: o texto que a plataforma mandou (o da recusa, ou o da 1ª linha descartada); `descartadas` e `sem_hora`: o
# que ela disse no 200 (as linhas que não guardou e as que guardou sem a hora da leitura); None quando não disse
_ESTADO = {"ligado": False, "status": "", "erro": None, "ultimo_envio": None, "ultimo_ok": None, "http": None,
           "usinas": None, "voltas": 0, "motivo": None, "descartadas": None, "sem_hora": None}
_LOGADO = {"ultimo": None}
log = logging.getLogger("nexus.performance")


# ── a chave e o endereço ──────────────────────────────────────────────────────────────────────────────────────────────
def chave(cfg) -> str:
    """O HMAC-SHA256 da `NEXUS_SSO_CHAVE` com o `ROTULO`, em hexadecimal; "" sem ela ou com ela curta (a mesma régua do
    passe da porta única: com menos de 32 caracteres a plataforma também a recusa)."""
    from .porta import CHAVE_MINIMA
    sso = str(cfg.get("NEXUS_SSO_CHAVE") or "").strip()
    if len(sso) < CHAVE_MINIMA:
        return ""
    return hmac.new(sso.encode("utf-8"), ROTULO, hashlib.sha256).hexdigest()


def url_do_retrato(cfg) -> tuple[str, str]:
    """(URL do POST, "") ou ("", motivo). A `NEXUS_PLATAFORMA_URL` passa pelas duas leituras da casa: a da moldura
    (`porta.base_da_plataforma`: http(s), com servidor, sem usuário, consulta nem âncora, http só na própria máquina) e a
    do `requests` (`ponte.origem_configurada`: a barra invertida que faria o `requests` ir a outro servidor, 04/10/2026).
    O motivo nunca traz o valor."""
    from . import ponte, porta
    texto = str(cfg.get("NEXUS_PLATAFORMA_URL") or "").strip()
    if not texto:
        return "", "sem a NEXUS_PLATAFORMA_URL (a plataforma não tem endereço nesta máquina)"
    try:
        base = porta.base_da_plataforma(texto)
        esquema, host, _porta = ponte.origem_configurada(base)
    except ValueError as e:
        return "", f"a NEXUS_PLATAFORMA_URL não serve: {e}"
    if esquema == "http" and host not in _LOCAIS:
        return "", "a NEXUS_PLATAFORMA_URL é http fora da própria máquina: a chave iria em texto puro"
    return base + CAMINHO, ""


def motivo_desligado(cfg) -> str:
    """Por que o laço não liga nesta máquina ("" = liga). Só o que não muda com o Nexus de pé (o .env): a chave do
    Andamento pode chegar depois, pela tela Base → Chaves do Nexus, e é conferida a cada volta."""
    if cfg.get("TESTING"):
        return "nos testes o laço não liga"
    if str(cfg.get("NEXUS_COS_RETRATO", "1")).strip() == "0":
        return "NEXUS_COS_RETRATO=0 nesta máquina"
    if not chave(cfg):
        return "sem a NEXUS_SSO_CHAVE (ou com menos de 32 caracteres): o retrato não tem chave"
    _url, motivo = url_do_retrato(cfg)
    return motivo


# ── o corpo ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def _brasilia(d: datetime) -> datetime:
    """O instante em Brasília, sem fuso. Sem fuso já é Brasília (o relógio da casa)."""
    return d.astimezone(_BRT).replace(tzinfo=None) if d.tzinfo else d


def _texto(d: datetime | None) -> str | None:
    return _brasilia(d).strftime(FORMATO) if d else None


def de_noite(agora: datetime) -> bool:
    """De `NOITE_DE` (inclusive) a `NOITE_ATE` (exclusive), na hora de Brasília: a volta não lê nem manda."""
    t = _brasilia(agora)
    m = t.hour * 60 + t.minute
    return m >= NOITE_DE[0] * 60 + NOITE_DE[1] or m < NOITE_ATE[0] * 60 + NOITE_ATE[1]


def linha(u: dict, agora: datetime) -> dict:
    """A usina do retrato: o cartão como o Monitoramento do COS o mostra (`monitoramento._linha`: a fonte, o cliente da
    assistida, o grupo e o tom, o alarme reduzido), sem o que é só da tela, mais a chave crua da situação (a plataforma
    decide por ela, não pelo texto) e a hora da leitura da Ronda COS em Brasília.

    A chave que o Nexus não conhece (`monitoramento.SITUACOES`) vai vazia, como o Monitoramento a trata (grupo "outras",
    com o texto que a Ronda COS mandou): a plataforma confere a chave contra a lista do contrato e descartaria a usina
    com uma situação nova da Ronda COS (até 19/12/2026, recusava o retrato INTEIRO por ela)."""
    x = MON._linha(u, None, agora)
    for campo in FORA_DO_RETRATO:
        x.pop(campo, None)
    crua = str((u.get("situacao") or {}).get("chave") or "")
    x["situacao_chave"] = crua if crua in MON.SITUACOES else ""
    x["lido_em"] = _texto(AND.instante(u.get("lido_em")))
    return x


def montar(leitura, agora: datetime) -> dict | None:
    """O corpo do POST a partir da leitura do Andamento (`andamento.Leitura` da geração); None sem dado. Puro: nada lê a
    rede nem o relógio (o `agora` vem de quem chama). O cartão sem `id` fica de fora: a plataforma liga a usina pelo id
    do logger e o descartaria (a tela do Monitoramento também não o oferece para marcar)."""
    d = leitura.dados if leitura is not None else None
    if not d:
        return None
    ag = _brasilia(agora)
    lida = datetime.fromtimestamp(leitura.lido_em, _BRT) if leitura.lido_em else None
    return {"versao": VERSAO, "gerado_em": ag.strftime(FORMATO), "copia_lida_em": _texto(lida),
            "velha": bool(leitura.velha), "erro": leitura.erro or None,
            "usinas": [linha(u, ag) for u in d.get("usinas") or [] if str(u.get("id") or "").strip()]}


# ── o envio ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def enviar(cfg, corpo: dict, sessao=None, agora: datetime | None = None) -> dict:
    """Um POST do retrato. Nunca levanta: devolve {status, http, usinas, erro} e, quando há, `tipo` (a régua do log),
    `motivo` (o texto da plataforma), `descartadas` e `sem_hora`. `status`: "ok"; "inerte_na_plataforma" (404, a
    plataforma sem a chave: só anota); "recusado" (outra resposta: 401, 400, 413, salto, corpo sem o ok); "falhou"
    (rede, tempo-limite); "grande_demais" (nem sai); "pulou" (sem chave ou sem endereço)."""
    k = chave(cfg)
    url, motivo = url_do_retrato(cfg)
    if not k or motivo:
        return {"status": "pulou", "http": None, "usinas": None, "erro": motivo or "sem a chave do retrato",
                "tipo": "sem_url" if motivo else "sem_chave"}
    n = len(corpo.get("usinas") or [])
    dados = json.dumps(corpo, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if n > LIMITE_USINAS or len(dados) > LIMITE_BYTES:
        return {"status": "grande_demais", "http": None, "usinas": n,
                "erro": f"{n} usinas, {len(dados)} bytes: a plataforma aceita até {LIMITE_USINAS} e {LIMITE_BYTES}"}
    cab = {"X-Cos-Chave": k, "Content-Type": "application/json", "Accept": "application/json",
           "User-Agent": "nexus-cos-retrato"}
    with _TRAVA:
        _ESTADO["ultimo_envio"] = _texto(agora or datetime.now(_BRT))
    try:
        if sessao is None:
            import requests
            sessao = requests
        # sem seguir salto: o `requests` levaria o X-Cos-Chave a quem a resposta apontasse (a mesma trava da ponte)
        r = sessao.post(url, data=dados, headers=cab, timeout=TIMEOUT_S, allow_redirects=False)
    except Exception as e:                      # noqa: BLE001 — rede, tempo-limite, Location ilegível: a volta segue
        return {"status": "falhou", "http": None, "usinas": n, "erro": f"{type(e).__name__}: {e}"[:300],
                "tipo": type(e).__name__}
    codigo = getattr(r, "status_code", None)
    if codigo == 404:
        return {"status": "inerte_na_plataforma", "http": 404, "usinas": n, "tipo": "http 404",
                "erro": "a plataforma respondeu 404: ela está sem a NEXUS_SSO_CHAVE (inerte do lado de lá)"}
    resposta = None
    try:
        resposta = r.json()
    except Exception:                           # noqa: BLE001 — HTML de erro, corpo vazio: não é o contrato
        pass
    if codigo == 200 and isinstance(resposta, dict) and resposta.get("ok") is True:
        res = {"status": "ok", "http": 200, "usinas": resposta.get("usinas", n), "erro": None}
        # desde 19/12/2026 a plataforma descarta a LINHA ruim e guarda as outras (antes, um `kw` em texto numa usina
        # deixava a Sala inteira sem o COS): o 200 diz quantas ficaram de fora e por quê (a primeira)
        for campo in ("descartadas", "sem_hora"):
            v = resposta.get(campo)
            if isinstance(v, int) and not isinstance(v, bool):
                res[campo] = v
        if res.get("descartadas"):
            res["tipo"] = "descartou"
            if resposta.get("descartada_motivo"):
                res["motivo"] = str(resposta["descartada_motivo"])[:200]
        return res
    # o erro da plataforma vem em `motivo` (`{"ok": false, "motivo": ...}`, a rota `/api/cos/retrato` de lá); `erro` e
    # `error` ficam de reserva, para a resposta de outro servidor no caminho
    detalhe = None
    if isinstance(resposta, dict):
        detalhe = resposta.get("motivo") or resposta.get("erro") or resposta.get("error")
    res = {"status": "recusado", "http": codigo, "usinas": n, "tipo": f"http {codigo}",
           "erro": f"a plataforma respondeu {codigo}" + (f": {str(detalhe)[:200]}" if detalhe else "")}
    if detalhe:
        res["motivo"] = str(detalhe)[:200]
    return res


# ── a volta e o laço ──────────────────────────────────────────────────────────────────────────────────────────────────
def _registrar(res: dict) -> None:
    with _TRAVA:
        _ESTADO["voltas"] += 1
        _ESTADO.update(status=res["status"], erro=res.get("erro"), http=res.get("http"), usinas=res.get("usinas"),
                       motivo=res.get("motivo"), descartadas=res.get("descartadas"), sem_hora=res.get("sem_hora"))
        if res["status"] == "ok":
            _ESTADO["ultimo_ok"] = _ESTADO["ultimo_envio"]
    # O log só quando o TIPO do resultado muda (o status e a classe da exceção ou o código HTTP), nunca pelo texto: de 2
    # em 2 min a mesma linha encheria o journal (720 por dia), e o texto da falha de rede muda a cada volta (o
    # `ConnectionError` do requests traz o endereço do objeto na memória, "...HTTPSConnection object at 0x7f..."): com
    # a plataforma fora, era uma linha por volta (revisão de 19/12/2026). O texto inteiro fica no `estado()`.
    marca = (res["status"], res.get("tipo") or "")
    if marca != _LOGADO["ultimo"]:
        _LOGADO["ultimo"] = marca
        ruim = res["status"] in ("recusado", "falhou", "grande_demais") or bool(res.get("descartadas"))
        qtas = f" ({res['usinas']} usinas)" if res.get("usinas") is not None else ""
        if res.get("descartadas"):
            detalhe = f", {res['descartadas']} descartada(s) pela plataforma" + (
                f": {res['motivo']}" if res.get("motivo") else "")
        else:
            detalhe = f": {res['erro']}" if res.get("erro") else ""
        log.log(logging.WARNING if ruim else logging.INFO, "retrato do COS para a plataforma: %s%s%s",
                res["status"], qtas, detalhe)


def volta(cfg, sessao=None, agora: datetime | None = None) -> dict:
    """Uma volta: confere o que falta, lê a cópia da geração (`ler_geracao`, no máximo uma leitura do Andamento) e manda.
    De noite (`de_noite`) não lê nem manda. Nunca levanta; o resultado fica no `estado()`."""
    agora = agora or datetime.now(_BRT)
    try:
        if not chave(cfg):
            res = {"status": "pulou", "tipo": "sem_chave",
                   "erro": "sem a NEXUS_SSO_CHAVE (ou com menos de 32 caracteres)"}
        elif motivo := url_do_retrato(cfg)[1]:
            res = {"status": "pulou", "tipo": "sem_url", "erro": motivo}
        elif de_noite(agora):
            res = {"status": "noite", "erro": "das %02d:%02d às %02d:%02d não manda: a plataforma só usa o retrato de "
                   "dia" % (*NOITE_DE, *NOITE_ATE)}
        elif not AND.fonte(cfg).ligada:
            res = {"status": "pulou", "tipo": "sem_andamento",
                   "erro": "a fonte do Andamento não está ligada nesta máquina"}
        else:
            leitura = AND.ler_geracao(cfg)
            corpo = montar(leitura, agora)
            if corpo is None:
                res = {"status": "sem_leitura", "erro": (leitura.erro if leitura else "") or "o Andamento não mandou a "
                       "geração: o retrato de antes fica na plataforma"}
            elif not corpo["usinas"]:
                res = {"status": "sem_usinas", "erro": "a leitura do Andamento veio sem usina nenhuma: o retrato de antes "
                       "fica na plataforma"}
            else:
                res = enviar(cfg, corpo, sessao=sessao, agora=agora)
    except Exception as e:                      # noqa: BLE001 — a linha que não se monta não para o laço
        res = {"status": "falhou", "erro": f"{type(e).__name__}: {e}"[:300], "tipo": type(e).__name__}
    _registrar(res)
    return res


def estado() -> dict:
    """O que o laço deste processo fez por último: `ligado`, `status`, `erro`, `ultimo_envio` (a última tentativa de POST),
    `ultimo_ok`, `http`, `usinas`, `voltas`, e o que a plataforma disse na última resposta: `motivo` (o da recusa, ou o
    da 1ª linha descartada), `descartadas` e `sem_hora` (None quando ela não disse). Horários de Brasília."""
    with _TRAVA:
        return dict(_ESTADO)


def ligar(app) -> bool:
    """O laço: a 1ª volta `PRIMEIRA_S` depois de subir, depois de `INTERVALO_S` em `INTERVALO_S` (contados do começo de
    cada volta). Um por processo (o Nexus é UM processo do waitress, com threads: `deploy/nexus.service`); quem chama é o
    `servir.py` e o `app.py`, nunca o `create_app`. Devolve se ligou; o motivo de não ligar fica no `estado()`."""
    with _TRAVA:
        if _LACO["thread"] is not None:
            return False
        motivo = motivo_desligado(app.config)
        if motivo:
            _ESTADO.update(ligado=False, status="desligado", erro=motivo)
            log.info("retrato do COS para a plataforma: desligado (%s)", motivo)
            return False

        def laco():
            import requests
            sessao = requests.Session()
            espera = PRIMEIRA_S
            while not _LACO["parar"].wait(espera):
                inicio = time.monotonic()
                try:
                    with app.app_context():
                        volta(app.config, sessao=sessao)
                except Exception:               # noqa: BLE001 — a `volta` não levanta; isto é a última guarda do laço
                    log.exception("retrato do COS para a plataforma: a volta quebrou")
                espera = max(1.0, INTERVALO_S - (time.monotonic() - inicio))

        _LACO["thread"] = threading.Thread(target=laco, name="nexus-cos-retrato", daemon=True)
        _ESTADO.update(ligado=True, status="ligado", erro=None)
        t = _LACO["thread"]
    t.start()
    return True
