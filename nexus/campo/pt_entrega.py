"""A decisão da PT entregue ao App pelo Nexus (08/12/2026).

Até aqui o App ia buscar a decisão: um timer de 2 em 2 min lia `nexus_pt_decisoes · fato_decisao_pt` pela API do banco
(v257). Desde 04/12/2026 o banco só responde aos IPs liberados, e o App (Azure Functions, plano Linux de consumo) sai por
IPs que nem estão na lista de saída que o Azure publica (20.226.118.71 e 20.226.14.137 em 08/12, fora dos 18
`possibleOutboundIpAddresses`): toda passada levava 403, com token ou sem. A PT assinada no Nexus ficava "aguardando" no
App, o técnico esperando a liberação e a PT na lista do responsável (um Responsável UFV mandou o print em 07/12: "as PT
estão assinadas e não saem da lista"). Liberar IP não resolve; o Nexus chamar o App funciona (é o caminho da assinatura).

Então o Nexus entrega. Contrato v1 (proposto ao App em 08/12/2026), a mesma porta da assinatura (`X-Nexus-Chave`):
`POST <base>/app/nexus/pt/decisoes` com `{"versao": 1, "linhas": [...]}` → 200 `{"ok": true, "resumo": {...}}`. As linhas
são as do livro (as colunas `decisao_pt.CAB`, com a `assinatura` HMAC), TODAS as decididas nos últimos `JANELA_DIAS`, na
ordem do livro: o App aplica com o mesmo `_nexus_pt_aplicar` do timer, e a regra dele de que vale a 1ª decisão de cada
PT × ativo enxerga o mesmo que enxergaria lendo o livro. A decisão com mais de 7 dias o App recusa (regra 4); 8 dias é a
folga de um dia, a mesma janela das PT que o App sobe.

Quando: logo depois de gravar cada decisão no banco, pelo gravador por trás da `decisao_pt` (15/12/2026; o banco é a
fonte; a entrega não desfaz nada se falhar) e, de
`INTERVALO_S` em `INTERVALO_S`, enquanto alguma decisão da janela tiver a linha da PT ainda "aguardando" no livro do App
(o reenvio e o atraso das PTs paradas). Ausente, a chave `NEXUS_PT_DECISAO_APP` vale ligada; "0" desliga numa máquina.
O App sem a rota responde 404: fica no log e a volta seguinte tenta de novo."""
from __future__ import annotations

import json
import logging
import random
import threading
import urllib.request
from datetime import datetime, timedelta, timezone

from ..dados import fatos as D

log = logging.getLogger("nexus.campo")

VERSAO = 1
JANELA_DIAS = 8
INTERVALO_S = 600
PRIMEIRA_S = 120
# a entrega vai por trás: espera o App lento (09/12/2026, no pico da manhã a rota levou até 12 s) em vez de desistir e
# mandar tudo de novo na volta seguinte, o que só aumentaria a fila de lá
ENTREGA_TIMEOUT_S = 60
_BRT = timezone(timedelta(hours=-3))
_LACO = {"thread": None, "parar": threading.Event(), "ultimo": None, "quando": None}
ULTIMA: dict = {}        # a última entrega deste processo (só números e o motivo do erro)


def ligado(cfg) -> bool:
    """A chave da tela (Base → Chaves do Nexus) ou do .env; ausente = ligada. E a chave do App (a das Sugestões)."""
    from ..auth import chaves
    from ..casca import relatos_app as R
    return (chaves.valor("NEXUS_PT_DECISAO_APP", cfg) or "").strip() != "0" and R.ligado()


def _quando(v) -> datetime | None:
    t = D._txt(v)
    try:
        q = datetime.fromisoformat(t.replace("Z", "+00:00"))
    except ValueError:
        return None
    return q if q.tzinfo else q.replace(tzinfo=timezone.utc)


def _celula(v):
    """O valor que vai no JSON: o que o banco devolveu, ou o texto dele (o App lê toda célula como texto)."""
    return v if v is None or isinstance(v, (str, int, float, bool)) else str(v)


def recentes(linhas, agora: datetime | None = None) -> list[dict]:
    """As decisões do livro decididas nos últimos JANELA_DIAS, na ordem do livro e só com as colunas do contrato. A
    linha sem hora legível fica fora (o App também a descartaria, regra 0)."""
    from .decisao_pt import CAB
    corte = (agora or datetime.now(timezone.utc)) - timedelta(days=JANELA_DIAS)
    out = []
    for d in linhas or []:
        q = _quando(d.get("decidida_em"))
        if q is not None and q >= corte:
            out.append({c: _celula(d.get(c)) for c in CAB})
    return out


def pendentes(linhas, aguardando) -> list[dict]:
    """As decisões (de `linhas`) cuja linha da PT segue "aguardando" no livro do App e que o App não recusou: são as
    que o técnico ainda espera. A recusada não volta (o App já disse não; o card libera uma decisão nova)."""
    from .decisao_pt import _da_linha, recusada_pelo_app
    out = []
    for p in aguardando or []:
        if p.get("situacao") != "aguardando":
            continue
        num, cod = D._txt(p.get("numero")), D._txt(p.get("codigo"))
        ja = [d for d in linhas or [] if _da_linha(d, num, cod)]
        if ja and not recusada_pelo_app(p, ja):
            out.append(ja[0])
    return out


def _base() -> str:
    from ..casca import relatos_app as R
    base = R._url()
    return base[: -len("/relatos")] if base.endswith("/relatos") else base


def entregar(cfg, linhas=None, motivo: str = "") -> dict:
    """Manda ao App as decisões da janela (o contrato no topo). Nunca levanta: devolve o resumo e guarda em ULTIMA."""
    from ..casca import relatos_app as R
    if not ligado(cfg):
        return {"ok": False, "desligado": True}
    if linhas is None:
        from .decisao_pt import decisoes
        linhas = decisoes()
    rec = recentes(linhas)
    r: dict = {"linhas": len(rec), "motivo": motivo}
    if not rec:
        r["ok"] = True
    else:
        req = urllib.request.Request(
            f"{_base()}/pt/decisoes", method="POST",
            data=json.dumps({"versao": VERSAO, "linhas": rec}, ensure_ascii=False).encode("utf-8"),
            headers={"X-Nexus-Chave": R._conf(R.NOME_CHAVE), "Accept": "application/json",
                     "Content-Type": "application/json; charset=utf-8", "User-Agent": "Nexus-GridCo/1 (pt-decisoes)"})
        try:
            d = R._chamar(req, timeout=ENTREGA_TIMEOUT_S)
        except R.FonteErro as ex:
            r.update(ok=False, erro=str(ex)[:200])
        else:
            r.update(ok=isinstance(d, dict) and d.get("ok") is True,
                     resumo=(d.get("resumo") if isinstance(d, dict) else None))
    r["quando"] = datetime.now(_BRT).isoformat(timespec="seconds")
    ULTIMA.clear()
    ULTIMA.update(r)
    (log.info if r.get("ok") else log.warning)("pt ao App: %s", json.dumps(r, ensure_ascii=False)[:600])
    return r


def entregar_por_tras(app, linhas, motivo: str) -> None:
    """A entrega logo depois de gravar, sem segurar o gravador da `decisao_pt` (a próxima leva grava enquanto o App
    responde, ~2,7 s no ar). Nos testes, na hora: sem rede, e o teste confere o que saiu."""
    def rodar():
        with app.app_context():
            try:
                entregar(app.config, linhas, motivo)
            except Exception:        # noqa: BLE001 — a decisão já está no banco; a volta de 10 min tenta de novo
                log.exception("pt ao App: a entrega logo depois da gravação")
    if app.config.get("TESTING"):
        rodar()
    else:
        threading.Thread(target=rodar, name="nexus-pt-entrega", daemon=True).start()


def uma_volta(cfg) -> dict:
    """Uma volta do laço: entrega só quando há decisão da janela com a linha da PT ainda esperando no App."""
    from . import visao
    from .decisao_pt import decisoes
    if not ligado(cfg):
        return {"desligado": True}
    linhas = decisoes()
    pend = pendentes(recentes(linhas), visao.pts().dados.get("aguardando") or [])
    if not pend:
        return {"ok": True, "pendentes": 0}
    return dict(entregar(cfg, linhas, motivo=f"{len(pend)} linha(s) de PT esperando"), pendentes=len(pend))


def ligar(app):
    """O laço de 10 em 10 min. Quem chama é o `campo.instalar` (app.py e servir.py), nunca o create_app: teste não fala
    com a rede."""
    if _LACO["thread"] is not None:
        return

    def laco():
        espera = PRIMEIRA_S + random.randint(0, 60)
        while not _LACO["parar"].wait(espera):
            espera = INTERVALO_S
            with app.app_context():
                try:
                    _LACO["ultimo"] = uma_volta(app.config)
                except Exception as e:      # noqa: BLE001 — o laço não morre por uma volta
                    _LACO["ultimo"] = {"erro": f"{type(e).__name__}: {e}"[:300]}
                    log.exception("pt ao App: a volta de 10 min")
                _LACO["quando"] = datetime.now(_BRT).isoformat(timespec="minutes")

    _LACO["thread"] = threading.Thread(target=laco, name="nexus-pt-entrega-laco", daemon=True)
    _LACO["thread"].start()
