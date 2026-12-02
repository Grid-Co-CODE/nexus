"""As usinas que recebem irradiação de SATÉLITE no BD no lugar da ETM (02/12/2026): o controle da Performance › ETMs.

Levi, 02/12/2026: "bora usar esse SARAH-3 [...] Sempre"; "o que tiver mais crível a gente considera"; "na parte de
performance ETM, quero conseguir ter o controle das usinas que vão receber esses dados de estação". Quem GRAVA o BD é o
coletor (`coleta API PV`, fechamento noturno): ele lê a lista vigente deste livro pela API aberta e preenche, nas usinas
dela, o GHI do SARAH-3 e do INPE. Este módulo só decide QUEM recebe e COMO; não busca satélite nem grava o BD.

Os dois modos (o que foi feito à mão no BD_Performance em 02/12/2026, regra 20 do CLAUDE.md do coletor):
- `colunas`: a usina sem estação ganha as colunas "Satélite GHI SARAH-3 (kWh/m²)" e "Satélite GHI INPE (kWh/m²)" à direita
  do GHI, e o IPOA DEF escolhe: com medição, a medição; sem ela, o SARAH-3, trocado pelo INPE quando o PR do SARAH sai de
  60-100% e o do INPE fica dentro (Marialva, Castelo do Piauí e Demerval Lobão).
- `ipoa`: a usina cuja estação parou recebe o satélite escolhido pela mesma regra no IPOA VAZIO, em amarelo (as 7 usinas
  SolarEdge, cuja ETM parou na fonte em 05/11/2026).
Decisões do Levi para esta tela (02/12/2026): o kWp do PR é o do cadastro do Nexus (a potência real); os limiares 60-100%
são fixos (mudar é pedido, não campo); tirar a usina para o satélite a partir de amanhã e o que já foi gravado FICA; quem
mexe é o setor Performance e o administrador (o mesmo `_quem_pode_etm` das ETMs).

O dado (livro `nexus_etm_satelite`, registrado em `nexus/dados/catalogo.py`):
- `fato_decisao_satelite`: 1 linha = 1 decisão de pôr, tirar ou mudar o modo de 1 usina (pela aba do BD). Só acrescenta;
  vale a última de cada (`bd`, `aba`).
- `usinas_satelite`: a VISÃO pronta para o coletor, refeita a cada gravação: 1 linha por usina que recebe hoje.
Enquanto o livro não existe, vale a `SEMENTE` (as 10 usinas de 02/12/2026), a mesma lista fixa que o coletor usa como
reserva; a 1ª gravação leva a semente junto, para o histórico começar nela.
"""
import json
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from ..dados import livros

LIVRO, NOME_LIVRO = "nexus_etm_satelite", "Nexus · usinas com satélite no lugar da ETM (Performance)"
ABA, VISAO = "fato_decisao_satelite", "usinas_satelite"
CAB = ("decidida_em", "data_id", "usina_id", "usina", "bd", "aba", "modo", "ativo", "desde", "kwp", "origem",
       "decidida_por_hmac")
CAB_VISAO = ("bd", "aba", "modo", "desde", "kwp", "usina_id", "usina", "atualizado_em")
BDS = {"bd_performance": "BD_Performance", "bd_thopen": "BD_Thopen"}
MODOS = {"colunas": "Colunas de satélite + IPOA DEF", "ipoa": "Satélite no IPOA vazio (amarelo)"}
ORIGENS = ("tela", "semente")
PR_MIN, PR_MAX = 0.60, 1.00
REGRA = ("SARAH-3 por padrão; INPE quando o PR do SARAH-3 fica abaixo de 60% ou acima de 100% e o do INPE fica entre 60% "
         "e 100%. PR = geração ÷ (kWp do cadastro do Nexus × GHI do satélite).")
TTL_S = 60
_BRT = timezone(timedelta(hours=-3))
_TRAVA = threading.Lock()
_CACHE: dict = {}

# As 10 usinas de 02/12/2026 (Levi, neste dia: Marialva, Castelo do Piauí e Demerval Lobão com as colunas; as 7 usinas
# SolarEdge no IPOA). O kWp é a potência real do cadastro do Nexus lida nesse dia. É a mesma lista fixa que o
# coletor usa de reserva.
_SEMENTE_EM = "2026-12-02T14:58:09Z"      # a hora em que o BD trocado subiu (11:58 de Brasília)
SEMENTE = (
    (83, "Marialva 1", "bd_performance", "Marialva", "colunas", "2026-08-01", 2600),
    (70, "Castelo do Piauí", "bd_performance", "Castelo do Piauí", "colunas", "2026-08-01", 6801),
    (71, "Demerval Lobão 1", "bd_performance", "Demerval Lobão", "colunas", "2026-08-01", 5410),
    (14, "Crateús 1", "bd_performance", "Crateus", "ipoa", "2026-11-06", 6765),
    (47, "Colíder 1", "bd_performance", "Colider 1", "ipoa", "2026-11-06", 3382.5),
    (48, "Colíder 2", "bd_performance", "Colider 2", "ipoa", "2026-11-06", 3382.5),
    (49, "Nobres 1", "bd_performance", "Nobres", "ipoa", "2026-11-06", 3382.5),
    (50, "Nova Xavantina 1", "bd_performance", "Xavantina 1", "ipoa", "2026-11-06", 3382.5),
    (51, "Nova Xavantina 2", "bd_performance", "Xavantina 2", "ipoa", "2026-11-06", 3382.5),
    (116, "Elias Fausto 1", "bd_performance", "Elias Fausto", "ipoa", "2026-11-06", 3377.42),
)


class Recusada(ValueError):
    """Nada foi gravado: o texto diz por quê, para a tela mostrar."""


def _txt(v) -> str:
    return "" if v is None else " ".join(str(v).split())


def _agora() -> datetime:
    return datetime.now(timezone.utc)


def _iso(d: datetime) -> str:
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def hoje() -> date:
    return _agora().astimezone(_BRT).date()


def _num(v) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f else None


def linhas_da_semente() -> list[dict]:
    """A semente como linhas do fato (origem `semente`, sem quem decidiu: veio do pedido do Levi no chat)."""
    data_id = int(datetime.strptime(_SEMENTE_EM, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                  .astimezone(_BRT).strftime("%Y%m%d"))
    return [{"decidida_em": _SEMENTE_EM, "data_id": data_id, "usina_id": uid, "usina": nome, "bd": bd, "aba": aba,
             "modo": modo, "ativo": "sim", "desde": desde, "kwp": kwp, "origem": "semente", "decidida_por_hmac": ""}
            for uid, nome, bd, aba, modo, desde, kwp in SEMENTE]


# ── o livro: o banco, ou um arquivo na cópia de prova ─────────────────────────────────────────────────────
def _arquivo_local(cfg) -> Path | None:
    p = cfg.get("NEXUS_ETM_SATELITE_ARQUIVO")
    return Path(p) if p else None


def _banco(cfg):
    from ..dados.conexao import base_de
    import requests
    return base_de(cfg), requests.Session()


def _ler_cru(cfg) -> list[dict] | None:
    """As decisões gravadas, lidas agora; None = o livro ainda não existe (vale a semente). Erro de leitura sobe ("não
    li" nunca vira "vazio"). Teste sem o arquivo nunca vai à rede (o livro não existe)."""
    loc = _arquivo_local(cfg)
    if loc is not None:
        try:
            d = json.loads(loc.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        return [dict(x) for x in d.get(ABA) or []]
    if cfg.get("TESTING"):
        return None
    base, sessao = _banco(cfg)
    a = livros.abas_conferidas(base, sessao, LIVRO, (ABA,))
    return list(livros._linhas(base, sessao, a[ABA])) if ABA in a else None


def _gravar_cru(cfg, decisoes: list[dict]) -> None:
    """Troca o livro inteiro (o fato e a visão) e confere (`livros.publicar` relê e compara a contagem)."""
    vazio = (lambda v: None if v in ("", None) else v)      # noqa: E731
    corpo = [[vazio(x.get(c)) for c in CAB] for x in decisoes]
    agora = _iso(_agora())
    vis = [[vazio(v.get(c)) if c != "atualizado_em" else agora for c in CAB_VISAO] for v in vigentes(decisoes)]
    loc = _arquivo_local(cfg)
    if loc is not None:
        loc.parent.mkdir(parents=True, exist_ok=True)
        tmp = loc.with_suffix(".tmp")
        tmp.write_text(json.dumps({ABA: [dict(zip(CAB, l)) for l in corpo],
                                   VISAO: [dict(zip(CAB_VISAO, l)) for l in vis]}, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        tmp.replace(loc)
        return
    token = cfg.get("GRIDCO_SQL_TOKEN")
    if not token:
        raise Recusada("Este Nexus não tem a chave de gravação do banco (GRIDCO_SQL_TOKEN): nada foi gravado.")
    base, sessao = _banco(cfg)
    livros.publicar(LIVRO, NOME_LIVRO, {ABA: (list(CAB), corpo), VISAO: (list(CAB_VISAO), vis)},
                    base=base, token=token, sessao=sessao)


def ler(cfg, forcar: bool = False) -> dict:
    """{"decisoes", "existe", "erro", "lido_em"}, guardado por 1 minuto. Sem o livro, as decisões são a semente
    (`existe` False). Leitura que falha devolve a última boa com o erro; sem nenhuma, nenhuma decisão com o erro (a tela
    mostra e não deixa gravar sem saber o que há no banco)."""
    chave = str(_arquivo_local(cfg) or "banco")
    g = _CACHE.get(chave)
    if g and not forcar and time.time() - g["lido_em"] < TTL_S:
        return g
    try:
        cru = _ler_cru(cfg)
    except Exception as ex:      # noqa: BLE001 — banco fora, rede: a tela diz e não deixa gravar
        erro = f"{type(ex).__name__}: {str(ex)[:160]}"
        if g:
            return dict(g, erro=erro, velha=True)
        return {"decisoes": [], "existe": None, "erro": erro, "lido_em": None}
    g = {"decisoes": linhas_da_semente() if cru is None else cru, "existe": cru is not None, "erro": "",
         "lido_em": time.time()}
    _CACHE[chave] = g
    return g


def limpar() -> None:
    _CACHE.clear()


# ── a conta ───────────────────────────────────────────────────────────────────
def _chave(x: dict) -> tuple[str, str]:
    return _txt(x.get("bd")), _txt(x.get("aba"))


def ultimas(decisoes: list[dict]) -> dict:
    """{(bd, aba): a última decisão}, pela hora gravada (a ordem do livro desempata)."""
    out = {}
    for _i, x in sorted(enumerate(decisoes), key=lambda t: (_txt(t[1].get("decidida_em")), t[0])):
        out[_chave(x)] = x
    return out


def vigentes(decisoes: list[dict]) -> list[dict]:
    """As usinas que recebem satélite agora (a última decisão de cada aba diz `ativo` sim), pela ordem do BD e da aba."""
    out = []
    for (bd, aba), x in ultimas(decisoes).items():
        if _txt(x.get("ativo")).lower() != "sim":
            continue
        out.append({"bd": bd, "aba": aba, "modo": _txt(x.get("modo")), "desde": _txt(x.get("desde")),
                    "kwp": _num(x.get("kwp")), "usina_id": int(_num(x.get("usina_id")) or 0) or None,
                    "usina": _txt(x.get("usina")), "decidida_em": _txt(x.get("decidida_em")),
                    "origem": _txt(x.get("origem"))})
    return sorted(out, key=lambda v: (v["bd"], v["modo"], v["aba"].lower()))


def historico(decisoes: list[dict], limite: int = 40) -> list[dict]:
    """As decisões da mais nova à mais antiga, para a tela: {quando, usina, bd, aba, acao, modo, desde, origem}."""
    out, antes = [], {}
    ordem = sorted(enumerate(decisoes), key=lambda t: (_txt(t[1].get("decidida_em")), t[0]))
    for _i, x in ordem:
        k = _chave(x)
        ant = antes.get(k)
        ativo = _txt(x.get("ativo")).lower() == "sim"
        if not ativo:
            acao = "tirou"
        elif ant is None or _txt(ant.get("ativo")).lower() != "sim":
            acao = "pôs"
        else:
            acao = "mudou"
        out.append({"quando": _txt(x.get("decidida_em")), "usina": _txt(x.get("usina")), "bd": k[0], "aba": k[1],
                    "acao": acao, "modo": _txt(x.get("modo")), "desde": _txt(x.get("desde")),
                    "origem": _txt(x.get("origem"))})
        antes[k] = x
    return list(reversed(out))[:limite]


# ── gravar ─────────────────────────────────────────────────────────────────────
def _validar(bd: str, aba: str, modo: str, desde: str, ativo: bool, usina_id, kwp) -> str:
    if bd not in BDS:
        raise Recusada(f"BD que o Nexus não conhece: {bd[:30]}.")
    if not aba or len(aba) > 80:
        raise Recusada("Diga a aba da usina no BD (o nome da aba, como está na planilha).")
    if not ativo:
        return ""
    if modo not in MODOS:
        raise Recusada(f"Modo que o Nexus não conhece: {modo[:20]}.")
    if not usina_id:
        raise Recusada("Escolha a usina da lista (do cadastro do Nexus).")
    if not kwp or kwp <= 0:
        raise Recusada("Esta usina não tem potência no cadastro do Nexus (potência real ou contratual): o PR que "
                       "escolhe o satélite precisa dela. Preencha o cadastro e tente de novo.")
    try:
        d = date.fromisoformat(desde)
    except (TypeError, ValueError):
        raise Recusada("Data de início fora do formato (dia/mês/ano pelo calendário da tela).") from None
    return d.isoformat()


def decidir(cfg, *, bd: str, aba: str, ativo: bool, usuario: dict | None, modo: str = "", desde: str = "",
            usina_id=None, usina: str = "", kwp=None) -> dict:
    """Pôr, mudar ou tirar 1 usina (pela aba do BD). {"gravou", "texto"}; Recusada com o motivo quando não vale.
    Tirar não apaga nada do BD: o coletor só deixa de preencher a partir do dia seguinte."""
    from ..pcm.motivos import _quem
    bd, aba, modo = _txt(bd), _txt(aba), _txt(modo)
    kwp = _num(kwp)
    desde = _validar(bd, aba, modo, _txt(desde), ativo, usina_id, kwp)
    quem_hmac = _quem(cfg, usuario)[0]
    with _TRAVA:
        try:
            cru = _ler_cru(cfg)
        except Exception as ex:  # noqa: BLE001
            raise Recusada(f"Não consegui ler a lista do satélite no banco ({type(ex).__name__}): nada foi gravado, "
                           "para não apagar o que já está lá.") from ex
        base = linhas_da_semente() if cru is None else cru
        ult = ultimas(base).get((bd, aba))
        if not ativo:
            if ult is None or _txt(ult.get("ativo")).lower() != "sim":
                raise Recusada("Esta usina já não recebe satélite (alguém mudou agora): atualize a página.")
            nova = dict(ult, ativo="nao", origem="tela")
        else:
            if (ult is not None and _txt(ult.get("ativo")).lower() == "sim" and _txt(ult.get("modo")) == modo
                    and _txt(ult.get("desde")) == desde and _num(ult.get("kwp")) == kwp
                    and int(_num(ult.get("usina_id")) or 0) == int(usina_id)):
                return {"gravou": False, "texto": "Nada mudou."}
            nova = {"usina_id": int(usina_id), "usina": _txt(usina), "bd": bd, "aba": aba, "modo": modo,
                    "ativo": "sim", "desde": desde, "kwp": kwp, "origem": "tela"}
        agora = _agora()
        nova.update({"decidida_em": _iso(agora), "data_id": int(agora.astimezone(_BRT).strftime("%Y%m%d")),
                     "decidida_por_hmac": quem_hmac})
        todas = base + [nova]
        _gravar_cru(cfg, todas)
        _CACHE[str(_arquivo_local(cfg) or "banco")] = {"decisoes": todas, "existe": True, "erro": "",
                                                       "lido_em": time.time()}
    if not ativo:
        return {"gravou": True, "texto": f"{usina or aba} deixa de receber satélite a partir de amanhã. O que já foi "
                                         "gravado no BD fica."}
    acao = "passa a receber" if ult is None or _txt(ult.get("ativo")).lower() != "sim" else "segue recebendo"
    return {"gravou": True, "texto": f"{usina or aba} {acao} satélite ({MODOS[modo].lower()}), desde "
                                     f"{date.fromisoformat(desde).strftime('%d/%m/%Y')}."}


# ── o que já chegou ao BD (só leitura, pela API aberta) ───────────────────────────────────────────────────
_ESTADO: dict = {}
ESTADO_TTL_S = 600


def ultimo_dia(cfg, bd: str, aba: str, modo: str) -> dict:
    """{"dia", "erro"}: o último dia em que a aba do BD (no banco) tem a irradiação que este controle cuida. Modo
    `colunas`: a coluna do SARAH-3 ou a do INPE com número; modo `ipoa`: o IPOA DEF com número (a medição ou o satélite:
    o banco não guarda a cor amarela). Guardado 10 minutos por aba."""
    chave = (bd, aba, modo)
    g = _ESTADO.get(chave)
    if g and time.time() - g["em"] < ESTADO_TTL_S:
        return g["v"]
    try:
        base, sessao = _banco(cfg)
        folhas = [s for s in sessao.get(f"{base}/api/sheets", timeout=60).json()
                  if s.get("workbook_key") == bd and s.get("sheet_name") == aba]
        if not folhas:
            v = {"dia": None, "erro": "a aba não está no banco"}
        else:
            linhas, off = [], 0
            while True:
                r = sessao.get(f"{base}/api/sheets/{folhas[0]['id']}/rows", params={"limit": 1000, "offset": off},
                               timeout=120)
                r.raise_for_status()
                rows = r.json().get("rows") or []
                linhas += rows
                if len(rows) < 1000:
                    break
                off += 1000
            dia = None
            for x in linhas:
                h, vals = x.get("headers") or [], x.get("values") or []
                d = dict(zip(h, vals))
                if modo == "colunas":
                    tem = any((_num(d.get(c)) or 0) > 0 for c in d if str(c).startswith("Satélite GHI"))
                else:
                    tem = any((_num(d.get(c)) or 0) > 0 for c in d if "IPOA" in str(c) and "DEF" in str(c))
                ds = _txt(d.get("Data"))[:10]
                if tem and ds and (dia is None or ds > dia):
                    dia = ds
            v = {"dia": dia, "erro": ""}
    except Exception as ex:      # noqa: BLE001 — banco fora: a tela diz que não leu
        v = {"dia": None, "erro": f"{type(ex).__name__}"}
    _ESTADO[chave] = {"em": time.time(), "v": v}
    return v
