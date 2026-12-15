"""A cópia do cadastro no banco sai junto com o Aplicar da atualização do Registro mestre (15/12/2026).

O caso: Levi, 15/12/2026, aplicou a 1ª atualização pela intranet (153 usinas) e ouviu que a cópia do banco, a que as
outras telas e os outros setores leem (`cadastro_nexus`), ainda era a de 08/12: "Ué, mas esse botão que eu apertei de
aplicar a atualização do registro não foi? Faça adaptações [...] tem que dar para subir direto no registro mestre
hoje". O Aplicar gravava o Registro mestre e parava ali; a cópia do banco só saía pelo "Publicar no banco" das Ligações
(Base → Governança de dados), um segundo clique noutra tela que nada na atualização pedia. As atualizações pelo CSV de
11/12 também tinham ficado sem publicar.

Agora o Aplicar dispara a MESMA publicação do botão (`telas_ligacoes.publicar_no_banco`: as regras da perda e do aceite
valem iguais), por trás, sem segurar o clique. O que só a pessoa decide continua dela: a publicação que perderia uma
ligação do de-para ou que trocaria uma chave de usina NÃO sai sozinha; o resultado fica guardado, a tela da atualização
diz e o administrador recebe o aviso no sino (`casca._sino_admin`), com o caminho das Ligações. Só onde há o
`GRIDCO_SQL_TOKEN` (o servidor); `NEXUS_CADASTRO_PUBLICAR_AO_APLICAR=0` desliga.
"""
import json
import logging
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import ligacoes as L

log = logging.getLogger(__name__)
ARQUIVO = "cadastro_publicacao.json"
ANDANDO_MIN = 10        # a publicação leva segundos; "andando" há mais que isto é a que o reinício do Nexus cortou
AVISO_DIAS = 7          # o aviso da que não saiu vale uma semana; depois disso é história, não pendência
_BRT = timezone(timedelta(hours=-3))
_TRAVA = threading.Lock()
# o porquê curto, para o sino (a mensagem inteira fica na tela da atualização e nas Ligações)
PORQUE = {"aceite": "há ligações esperando o seu aceite", "perdas": "ela perderia ligações do de-para do banco",
          "sem_bases": "as bases das Ligações ainda não foram lidas", "banco": "o banco recusou",
          "de_para": "o de-para do banco não foi lido para comparar", "erro": "a publicação parou no meio",
          "andando": "a publicação não terminou (o Nexus reiniciou no meio)"}


def _agora() -> datetime:
    return datetime.now(_BRT)


def ligado(cfg) -> bool:
    """A publicação sai sozinha nesta máquina? Só com o token do banco, e sem a chave que desliga."""
    return (str(cfg.get("NEXUS_CADASTRO_PUBLICAR_AO_APLICAR", "1")).strip() != "0"
            and bool(cfg.get("GRIDCO_SQL_TOKEN")))


def caminho(cfg) -> Path:
    return L.pasta_dados(cfg) / ARQUIVO


def estado(cfg) -> dict | None:
    """A última publicação desta máquina: {quando, andando, ok, motivo, msg, origem}; None sem nenhuma."""
    try:
        p = caminho(cfg)
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    except Exception:            # noqa: BLE001 — arquivo cortado ou teste sem pasta: sem estado
        return None


def registrar(cfg, r: dict, origem: str, andando: bool = False) -> dict:
    """Guarda o resultado de uma publicação (a do botão e a do Aplicar). A recusa por falta do token não é publicação
    tentada (a máquina não publica): não vira pendência."""
    d = {"quando": _agora().isoformat(timespec="seconds"), "andando": andando, "ok": bool(r.get("ok")),
         "motivo": str(r.get("motivo") or ""), "msg": str(r.get("msg") or "")[:1500], "origem": origem}
    if d["motivo"] == "sem_token":
        return d
    try:
        p = caminho(cfg)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(p)
    except Exception:            # noqa: BLE001 — guardar o resultado nunca derruba a publicação
        log.exception("cadastro no banco: não guardei o resultado da publicação")
    return d


def publicar(cfg, srv, origem: str) -> dict:
    """Uma publicação inteira, com as regras do botão, uma por vez. Não lê as bases sozinha: onde as Ligações nunca
    foram lidas, a publicação não sai e o motivo fica guardado (ler as bases é a rede inteira, e é decisão da tela)."""
    from . import telas_ligacoes as TL          # aqui dentro: o telas_ligacoes importa o telas
    with _TRAVA:
        registrar(cfg, {"ok": False}, origem, andando=True)
        try:
            r = TL.publicar_no_banco(srv, cfg)
        except Exception as e:      # noqa: BLE001 — a falha vira o resultado guardado, que a tela e o sino mostram
            log.exception("cadastro no banco: a publicação depois do Aplicar")
            r = {"ok": False, "motivo": "erro", "msg": f"A publicação parou: {type(e).__name__}: {str(e)[:160]}"}
        d = registrar(cfg, r, origem)
        (log.info if d["ok"] else log.warning)("cadastro no banco (%s): %s", origem, d["msg"][:300])
        return d


def publicar_por_tras(app, srv, origem: str) -> bool:
    """Dispara a publicação sem segurar o clique; False onde ela não sai sozinha. Nos testes, na hora (sem rede: o
    teste dubla o banco)."""
    if not ligado(app.config):
        return False

    def rodar():
        with app.app_context():
            publicar(app.config, srv, origem)
    # o "andando" é gravado ANTES de a thread nascer: a tela volta do Aplicar na hora, e sem isto leria a publicação
    # anterior ("Publicado no banco em 08/12") como se fosse a desta atualização
    registrar(app.config, {"ok": False}, origem, andando=True)
    if app.config.get("TESTING"):
        rodar()
    else:
        threading.Thread(target=rodar, name="nexus-cadastro-publicar", daemon=True).start()
    return True


def para_a_tela(cfg) -> dict:
    """O estado para a tela da atualização: {"fase": "andando" | "ok" | "falhou" | "nenhuma", "hora", "msg", "aceite"}."""
    e = estado(cfg)
    if not e:
        return {"fase": "nenhuma", "hora": "", "msg": "", "aceite": False}
    try:
        quando = datetime.fromisoformat(e["quando"])
    except (KeyError, ValueError):
        return {"fase": "nenhuma", "hora": "", "msg": "", "aceite": False}
    hora = quando.astimezone(_BRT).strftime("%d/%m %H:%M")
    if e.get("andando"):
        if _agora() - quando < timedelta(minutes=ANDANDO_MIN):
            return {"fase": "andando", "hora": hora, "msg": "", "aceite": False}
        return {"fase": "falhou", "hora": hora, "msg": PORQUE["andando"], "aceite": False}
    if e.get("ok"):
        return {"fase": "ok", "hora": hora, "msg": e.get("msg") or "", "aceite": False}
    # a tela da atualização diz o porquê curto (a lista do aceite e das perdas abre nas Ligações); a recusa do banco e a
    # parada no meio levam a mensagem inteira, que é o que há para ler
    motivo = e.get("motivo") or ""
    msg = (e.get("msg") or "").rstrip(".") if motivo in ("banco", "erro") else PORQUE.get(motivo, "")
    return {"fase": "falhou", "hora": hora, "msg": msg or (e.get("msg") or "").rstrip("."), "aceite": motivo == "aceite"}


def aviso(cfg) -> dict | None:
    """O item do sino do administrador: a última publicação não saiu (e ninguém publicou depois). None com ela em dia."""
    e = estado(cfg)
    if not e or e.get("ok"):
        return None
    try:
        quando = datetime.fromisoformat(e["quando"])
    except (KeyError, ValueError):
        return None
    idade = _agora() - quando
    motivo = e.get("motivo") or ""
    if e.get("andando"):
        if idade < timedelta(minutes=ANDANDO_MIN):
            return None
        motivo = "andando"
    if idade > timedelta(days=AVISO_DIAS):
        return None
    return {"titulo": "O cadastro não foi publicado no banco",
            "detalhe": " · ".join(x for x in (PORQUE.get(motivo, ""), quando.astimezone(_BRT).strftime("%d/%m %H:%M"),
                                               "publique em Base → Governança de dados") if x),
            "link": "/t/base/governanca" + ("?trocas=1" if motivo == "aceite" else "") + "#ligacoes"}
