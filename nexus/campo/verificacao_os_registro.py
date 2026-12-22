"""O registro da Verificação de OS (11/12/2026): a decisão da verificação de cada OS e as pendências com o cliente ou com
um setor da Grid. A página original guardava isso no navegador (localStorage) ou numa coleção própria; no Nexus é um
livro do banco, e o Nexus é a FONTE deste fato (nexus/dados/CLAUDE.md, "Como entra um dado novo").

Livro `nexus_verificacao_os`, registrado no catálogo antes da 1ª gravação (regra 10), com a trava de livro que só cresce:
- `fato_evento_verificacao` — **1 linha = 1 decisão** sobre 1 OS (`os_folio`): `decidiu` (aprovada, devolvida, aguardando
  o cliente) ou `desfez`. Vale o último evento da OS. Em claro: a situação, a nota (0–100) e a classe (A/B/C) da hora da
  decisão, a usina (`usina_id`, pelo de-para do Fracttal: `usina_ligada_por` = "fracttal c1") e quem decidiu (`pessoa_id`
  + `pessoa_hmac`). Cifrados: o comentário e o nome de quem decidiu.
- `fato_evento_pendencia` — **1 linha = 1 evento** (`criou`, `editou`, `status`, `excluiu`) sobre 1 pendência
  (`pendencia_id`). Cada evento leva a pendência inteira (a última linha é o estado; `excluiu` a tira da lista, o banco não
  apaga). Em claro: a OS, a usina, o tipo, o destino (Cliente ou o setor da Grid), o status, a prioridade e o dia da
  previsão (`data_id_previsao`). Cifrados: a descrição, o material, a quantidade, o contato, a observação, o "solicitado
  em", o cliente, a usina e o cluster como estavam e quem fez.

Segurança (regra 8): a API do banco tem leitura aberta; o texto livre e os nomes vão só cifrados em `dados_cifrados` (o
Cofre, a chave do cadastro), com o contexto da LINHA (`campo/verificacao-os/<aba>/<id>`): copiado para outra linha, não
abre. A tela mostra tudo a quem tem acesso (Levi, 19/11/2026).

Quem grava: a rota confere (PCM, Supervisão de Campo, Responsável UFV ou administrador; Levi, 11/12/2026: "Quem pode
aprovar, devolver, enfim. É PCM, e o supervisores de campo/UFV"). Salvar na hora, gravar por trás (o padrão das Anotações
do responsável, 02/12/2026: o `livros.publicar` leva ~20 s): o POST valida, cifra, põe na fila (memória e disco) e volta;
UM gravador junta as pendentes num `publicar` só, relendo o livro antes; erro de banco tenta de novo sem perder nada.
"""
from __future__ import annotations

import json
import logging
import os
import tempfile
import threading
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from ..dados import fatos as D
from ..dados import livros

log = logging.getLogger(__name__)

LIVRO, NOME_LIVRO = "nexus_verificacao_os", "Nexus · verificação de OS"
ABA_V, ABA_P = "fato_evento_verificacao", "fato_evento_pendencia"
CAB = {
    ABA_V: ("id", "evento_em", "data_id", "os_folio", "evento", "situacao", "nota", "classe", "usina_id",
            "usina_ligada_por", "pessoa_id", "pessoa_hmac", "dados_cifrados"),
    ABA_P: ("id", "evento_em", "data_id", "pendencia_id", "evento", "os_folio", "usina_id", "usina_ligada_por", "tipo",
            "destino", "status", "prioridade", "data_id_previsao", "pessoa_id", "pessoa_hmac", "dados_cifrados"),
}
SITUACOES = ("aprovada", "devolvida", "cliente")
EVENTOS_P = ("criou", "editou", "status", "excluiu")
TIPOS = ("Material", "Autorização", "Acesso", "Chamado", "Segurança (HSEQ)", "Documentação", "Outro")
STATUS = ("Aberta", "Solicitada", "Em andamento", "Resolvida", "Cancelada")
PRIORIDADES = ("Alta", "Média", "Baixa")
DESTINOS = ("Cliente", "Chamados", "HSEQ", "Suprimentos", "Almoxarifado", "Frota", "Engenharia", "Performance", "PCM", "COS",
            "TI / Telecom", "RH", "Financeiro")       # o SETORES_GRID da lógica original, com o Cliente na frente
TEXTO_MAX = {"descricao": 600, "item": 200, "qtd": 40, "contato": 200, "obs": 1000, "solicitado": 40, "comentario": 2000}
TTL_S = 60
ESPERAS_S = (10, 30, 120, 600)
_BRT = timezone(timedelta(hours=-3))
_TRAVA = threading.Lock()
_TRAVA_FILA = threading.Lock()
_RELENDO = threading.Lock()
_CACHE: dict = {}
_FILA: dict = {"carregada": False, "pendentes": [], "rodando": False}
_esperar = time.sleep


class Recusada(ValueError):
    """Nada foi gravado: o texto diz por quê."""


def _agora() -> datetime:
    return datetime.now(timezone.utc)


def _disparar(fn) -> None:
    threading.Thread(target=fn, daemon=True, name="nexus-verificacao-os-gravador").start()


def _cofre(cfg):
    chave = cfg.get("NEXUS_CHAVE_CADASTRO")
    if not chave:
        raise Recusada("Este Nexus não tem a chave do cadastro (NEXUS_CHAVE_CADASTRO): o texto vai cifrado, e sem ela "
                       "nada é gravado.")
    from ..cadastro.cifra import Cofre
    return Cofre(chave)


def _cofre_ou_nada(cfg):
    try:
        return _cofre(cfg)
    except Exception:           # noqa: BLE001
        return None


def contexto(aba: str, eid: str) -> str:
    return f"campo/verificacao-os/{aba}/{eid}"


def _corpo(cofre, aba: str, l: dict) -> dict:
    if cofre is None:
        return {}
    try:
        return json.loads(cofre.decifrar(D._txt(l.get("dados_cifrados")), contexto(aba, D._txt(l.get("id")))))
    except Exception:           # noqa: BLE001 — linha de outra chave ou mexida: sem o texto
        return {}


# ── a leitura ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _ler_banco() -> dict:
    from ..dados.conexao import banco
    base, sessao = banco()
    return livros.ler_conferido(base, sessao, LIVRO, (ABA_V, ABA_P))


def _reler_por_tras() -> None:
    """A cópia vencida, relida sem prender a visita. Com a trava de quem grava: a leitura começada antes de uma gravação
    não pode terminar depois e devolver a lista velha por cima da nova."""
    app = _app()
    if app is None or not _RELENDO.acquire(blocking=False):
        return

    def rodar():
        try:
            with app.app_context(), _TRAVA:
                _CACHE["g"] = {"abas": _ler_banco(), "lido_em": time.time()}
        except Exception as e:  # noqa: BLE001 — o banco fora: a cópia de antes segue valendo
            log.warning("Verificação de OS: o livro não foi relido (%s)", type(e).__name__)
        finally:
            _RELENDO.release()
    threading.Thread(target=rodar, daemon=True, name="nexus-verificacao-os-livro").start()


def _do_livro(cfg, esperar: bool = True) -> dict:
    """{aba: linhas}: nos testes, na hora; no ar, a cópia de `TTL_S`. Vencida, relê na hora ou, com `esperar=False` (a
    visita à Aprovação de OS, que nunca espera o banco), entrega a cópia e relê por trás. A decisão tomada neste Nexus não
    depende disso: ela já está na fila (`pendentes`) ou na cópia que quem grava troca pela lista gravada."""
    if cfg.get("TESTING"):
        return _ler_banco()
    g = _CACHE.get("g")
    if g is not None and not esperar:
        if time.time() - g["lido_em"] >= TTL_S:
            _reler_por_tras()
        return g["abas"]
    if g is None or time.time() - g["lido_em"] >= TTL_S:
        g = _CACHE["g"] = {"abas": _ler_banco(), "lido_em": time.time()}
    return g["abas"]


def linhas(cfg, esperar: bool = True) -> dict:
    """O livro e, depois dele, as pendentes da fila (com `_pendente`)."""
    abas = _do_livro(cfg, esperar)
    ids = {D._txt(l.get("id")) for a in abas.values() for l in a}
    out = {a: list(abas.get(a) or []) for a in (ABA_V, ABA_P)}
    for p in pendentes(cfg):
        if D._txt(p["linha"].get("id")) not in ids:
            out[p["aba"]].append(dict(p["linha"], _pendente=True))
    return out


def _dia(data_id) -> str:
    t = D._txt(data_id).split(".")[0]
    try:
        return datetime.strptime(t, "%Y%m%d").date().isoformat()
    except ValueError:
        return ""


def estado(cfg, esperar: bool = True) -> dict:
    """{"decisoes": {folio: a última}, "pendencias": [o estado de cada uma, sem as excluídas]} para a tela. Com
    `esperar=False`, da cópia da memória (ver `_do_livro`)."""
    cofre = _cofre_ou_nada(cfg)
    abas = linhas(cfg, esperar)
    dec = {}
    for l in abas[ABA_V]:
        f = D._txt(l.get("os_folio"))
        if not f:
            continue
        if D._txt(l.get("evento")) == "desfez":
            dec.pop(f, None)
            continue
        c = _corpo(cofre, ABA_V, l)
        dec[f] = {"status": D._txt(l.get("situacao")), "nota": D._id(l.get("nota")), "classe": D._txt(l.get("classe")),
                  "comentario": c.get("comentario") or "", "quem": c.get("quem") or "", "em": D._txt(l.get("evento_em")),
                  "retrato": c.get("retrato"), "gravando": bool(l.get("_pendente"))}
    pend, criado = {}, {}
    for l in abas[ABA_P]:
        pid = D._txt(l.get("pendencia_id"))
        if not pid:
            continue
        criado.setdefault(pid, D._txt(l.get("evento_em")))
        if D._txt(l.get("evento")) == "excluiu":
            pend.pop(pid, None)
            continue
        c = _corpo(cofre, ABA_P, l)
        pend[pid] = {"id": pid, "os": D._txt(l.get("os_folio")), "usina_id": D._id(l.get("usina_id")),
                     "tipo": D._txt(l.get("tipo")), "destino": D._txt(l.get("destino")) or "Cliente",
                     "status": D._txt(l.get("status")) or "Aberta", "prioridade": D._txt(l.get("prioridade")),
                     "previsao": _dia(l.get("data_id_previsao")), "criadoEm": criado[pid],
                     "atualizadoEm": D._txt(l.get("evento_em")), "gravando": bool(l.get("_pendente")),
                     **{k: c.get(k) or "" for k in ("descricao", "item", "qtd", "contato", "obs", "solicitado",
                                                    "cliente", "usina", "cluster", "quem")}}
    return {"decisoes": dec, "pendencias": list(pend.values())}


# ── a validação e a linha ──────────────────────────────────────────────────────────────────────────────────────────
def _txt(v, n: int) -> str:
    return " ".join(str(v or "").split())[:n] if n < 600 else str(v or "").strip()[:n]


def _data_id(agora: datetime) -> int:
    return int(agora.astimezone(_BRT).strftime("%Y%m%d"))


def _comum(eid: str, agora: datetime, pessoa_id, pessoa_hmac: str, usina_id) -> dict:
    return {"id": eid, "evento_em": agora.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "data_id": _data_id(agora), "usina_id": D._id(usina_id),
            "usina_ligada_por": "fracttal c1" if D._id(usina_id) else "", "pessoa_id": D._id(pessoa_id),
            "pessoa_hmac": pessoa_hmac}


def linha_decisao(cfg, *, folio, situacao, nota, classe, comentario, usina_id, agora, pessoa_id, pessoa_hmac,
                  quem, retrato=None) -> dict:
    """`retrato` (22/12/2026, `verificacao_os_nota.retrato`): o que a OS tinha na hora, para ela voltar sozinha ao quadro
    quando o técnico mexer nela. Vai cifrado com o comentário."""
    folio = D._txt(folio)
    if not folio.isdigit():
        raise Recusada("OS sem número.")
    situacao = D._txt(situacao)
    if situacao not in SITUACOES + ("",):
        raise Recusada("Situação desconhecida.")
    eid = uuid.uuid4().hex[:12]
    corpo = {"comentario": _txt(comentario, TEXTO_MAX["comentario"]), "quem": quem}
    if retrato:
        corpo["retrato"] = retrato
    try:
        nota_i = max(0, min(100, int(nota)))
    except (TypeError, ValueError):
        nota_i = None
    return {**_comum(eid, agora, pessoa_id, pessoa_hmac, usina_id), "os_folio": folio,
            "evento": "decidiu" if situacao else "desfez", "situacao": situacao, "nota": nota_i,
            "classe": classe if classe in ("A", "B", "C") else "",
            "dados_cifrados": _cofre(cfg).cifrar(json.dumps(corpo, ensure_ascii=False), contexto(ABA_V, eid))}


def _previsao_id(v) -> int | None:
    t = D._txt(v)
    try:
        d = date.fromisoformat(t)
    except ValueError:
        return None
    return int(d.strftime("%Y%m%d"))


def linha_pendencia(cfg, *, evento, form: dict, agora, pessoa_id, pessoa_hmac, quem, usina_id=None) -> dict:
    """A linha do evento da pendência. `form` é a pendência inteira como a tela tem (no `excluiu`, o id basta)."""
    if evento not in EVENTOS_P:
        raise Recusada("Evento desconhecido.")
    pid = D._txt(form.get("id")) if evento != "criou" else (D._txt(form.get("id")) or uuid.uuid4().hex[:12])
    if not pid or len(pid) > 32:
        raise Recusada("Pendência sem identificação.")
    folio = D._txt(form.get("os"))
    tipo = D._txt(form.get("tipo")) or "Outro"
    destino = D._txt(form.get("destino")) or "Cliente"
    status = D._txt(form.get("status")) or "Aberta"
    prioridade = D._txt(form.get("prioridade")) or "Média"
    if evento != "excluiu":
        if tipo not in TIPOS:
            raise Recusada("Tipo de pendência desconhecido.")
        if destino not in DESTINOS:
            raise Recusada("Destino desconhecido (Cliente ou um setor da Grid).")
        if status not in STATUS:
            raise Recusada("Status desconhecido.")
        if prioridade not in PRIORIDADES:
            raise Recusada("Prioridade desconhecida.")
        if not _txt(form.get("descricao"), 600):
            raise Recusada("Escreva a descrição da pendência.")
    eid = uuid.uuid4().hex[:12]
    corpo = {k: _txt(form.get(k), TEXTO_MAX.get(k, 200)) for k in ("descricao", "item", "qtd", "contato", "obs",
                                                                   "solicitado", "cliente", "usina", "cluster")}
    corpo["quem"] = quem
    return {**_comum(eid, agora, pessoa_id, pessoa_hmac, usina_id or form.get("usina_id")), "pendencia_id": pid,
            "evento": evento, "os_folio": folio if folio.isdigit() else "", "tipo": tipo, "destino": destino,
            "status": status, "prioridade": prioridade, "data_id_previsao": _previsao_id(form.get("previsao")),
            "dados_cifrados": _cofre(cfg).cifrar(json.dumps(corpo, ensure_ascii=False), contexto(ABA_P, eid))}


# ── a gravação ─────────────────────────────────────────────────────────────────────────────────────────────────────
def acrescentar(cfg, novas: list[tuple[str, dict]]) -> list[dict]:
    """Grava as `novas` ([(aba, linha)]) numa publicação só: relê o livro, pula o id que ele já tem (a janela enviada de
    novo) e publica as duas abas. A falha SOBE (nada foi gravado; o gravador tenta de novo)."""
    token = cfg.get("GRIDCO_SQL_TOKEN")
    if not token:
        raise RuntimeError("Este Nexus não tem a chave de gravação do banco (GRIDCO_SQL_TOKEN)")
    from ..dados.conexao import banco
    base, sessao = banco()
    with _TRAVA:
        lidas = livros.ler_conferido(base, sessao, LIVRO, (ABA_V, ABA_P))
        ids = {D._txt(l.get("id")) for a in lidas.values() for l in a}
        aceitas = {ABA_V: [], ABA_P: []}
        for aba, l in novas:
            if D._txt(l.get("id")) not in ids:
                aceitas[aba].append(l)
                ids.add(D._txt(l.get("id")))
        if any(aceitas.values()):
            vazio = (lambda v: None if v in ("", None) else v)      # noqa: E731
            tabelas, todas = {}, {}
            for aba in (ABA_V, ABA_P):
                todas[aba] = [{c: l.get(c) for c in CAB[aba]} for l in (lidas.get(aba) or []) + aceitas[aba]]
                tabelas[aba] = (list(CAB[aba]), [[vazio(l.get(c)) for c in CAB[aba]] for l in todas[aba]])
            livros.publicar(LIVRO, NOME_LIVRO, tabelas, base=base, token=token, sessao=sessao)
            _CACHE["g"] = {"abas": todas, "lido_em": time.time()}
    return [l for _a, l in novas]


def arquivo_da_fila(cfg) -> Path | None:
    from ..cadastro.ligacoes import pasta_dados
    try:
        return pasta_dados(cfg) / "campo" / "verificacao_os_fila.json"
    except RuntimeError:
        return None


def _gravar_disco(cfg) -> None:
    arq = arquivo_da_fila(cfg)
    if arq is None:
        return
    arq.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{arq.name}.", suffix=".tmp", dir=str(arq.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"pendentes": _FILA["pendentes"]}, f, ensure_ascii=False)
        for tentativa in range(5):
            try:
                os.replace(tmp, arq)
                break
            except PermissionError:
                if tentativa == 4:
                    raise
                time.sleep(0.05)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _carregar(cfg) -> None:
    if _FILA["carregada"]:
        return
    _FILA["carregada"] = True
    arq = arquivo_da_fila(cfg)
    if arq is None or not arq.exists():
        return
    try:
        d = json.loads(arq.read_text(encoding="utf-8"))
        _FILA["pendentes"] = [p for p in d.get("pendentes") or [] if isinstance(p, dict) and p.get("linha")
                              and p.get("aba") in CAB]
    except (OSError, ValueError, AttributeError):
        log.exception("Verificação de OS: a fila em disco não abriu; guardada como .ilegivel")
        try:
            os.replace(arq, arq.with_name(arq.name + ".ilegivel"))
        except OSError:
            pass


def esquecer_fila() -> None:
    with _TRAVA_FILA:
        _FILA.update(carregada=False, pendentes=[], rodando=False)


def limpar() -> None:
    _CACHE.clear()


def pendentes(cfg) -> list[dict]:
    with _TRAVA_FILA:
        _carregar(cfg)
        out = [dict(p) for p in _FILA["pendentes"]]
        acordar = bool(out) and not _FILA["rodando"]
    if acordar:
        _acordar(_app())
    return out


def _app():
    from flask import current_app, has_app_context
    return current_app._get_current_object() if has_app_context() else None


def enfileirar(cfg, aba: str, linha: dict) -> None:
    if not cfg.get("GRIDCO_SQL_TOKEN"):
        raise Recusada("Este Nexus não tem a chave de gravação do banco (GRIDCO_SQL_TOKEN): nada foi gravado.")
    with _TRAVA_FILA:
        _carregar(cfg)
        if not any(p["linha"].get("id") == linha["id"] for p in _FILA["pendentes"]):
            _FILA["pendentes"].append({"aba": aba, "linha": {c: linha.get(c) for c in CAB[aba]}})
            try:
                _gravar_disco(cfg)
            except Exception:
                _FILA["pendentes"].pop()
                raise
    _acordar(_app())


def retomar(app) -> None:
    with _TRAVA_FILA:
        _carregar(app.config)
    _acordar(app)


def _acordar(app) -> None:
    if app is None:
        return
    with _TRAVA_FILA:
        if _FILA["rodando"] or not _FILA["pendentes"]:
            return
        _FILA["rodando"] = True
    try:
        _disparar(lambda: _gravador(app))
    except Exception:           # noqa: BLE001
        log.exception("Verificação de OS: o gravador não subiu")
        with _TRAVA_FILA:
            _FILA["rodando"] = False


def _gravador(app) -> None:
    falhas, parou_certo = 0, False
    try:
        while True:
            with _TRAVA_FILA:
                lote = [dict(p) for p in _FILA["pendentes"]]
                if not lote:
                    _FILA["rodando"] = False
                    parou_certo = True
                    return
            cfg = app.config
            try:
                with app.app_context():
                    gravadas = acrescentar(cfg, [(p["aba"], p["linha"]) for p in lote])
            except Exception as e:  # noqa: BLE001 — o banco fora: a fila espera
                espera = ESPERAS_S[min(falhas, len(ESPERAS_S) - 1)]
                falhas += 1
                log.warning("Verificação de OS: %d na fila não gravaram (%s); nova tentativa em %d s", len(lote),
                            type(e).__name__, espera)
                _esperar(espera)
                continue
            falhas = 0
            feitas = {D._txt(l.get("id")) for l in gravadas}
            with _TRAVA_FILA:
                _FILA["pendentes"] = [p for p in _FILA["pendentes"] if D._txt(p["linha"].get("id")) not in feitas]
                try:
                    _gravar_disco(cfg)
                except Exception:   # noqa: BLE001
                    log.warning("Verificação de OS: a fila em disco não foi regravada", exc_info=True)
    finally:
        if not parou_certo:
            with _TRAVA_FILA:
                _FILA["rodando"] = False
