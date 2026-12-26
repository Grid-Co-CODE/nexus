"""A Performance no App de Campo: "Minhas usinas" dentro da Ronda (11/12/2026).

Sugestão do Fillipe (04/11), desenho v3 do App de Campo (08/12) com as respostas do Levi, e a passagem do chat do App
para o do Nexus Field em 11/12 ("manda para o Nexus Field toda a parte de performance"). A regra do Levi: "o back-end tem
que ser muito bem feito"; todo o processamento fica no Nexus, "bem leve", e o celular só desenha o pacote pronto.

ENTREGA 1 (este módulo): a lista das usinas de quem pede, a usina com os chamados, e o "Conferir geração agora".
- O NÚMERO é a parte das strings gerando agora contra as esperadas (`strings_ativas / str_esp`), a mesma régua da Sala de
  controle da plataforma, lida pela ponte só de leitura (`visao_cliente.ler_tempo_real`, uma leitura para todas as
  usinas, sem pedido às fontes). Não existe "geração esperada agora" em lugar nenhum (medido em 11/12/2026: a plataforma
  só conta strings; a meta P50 é mensal ou diária). A decisão de 11/12 é medir pelo que o técnico conserta: a nuvem não
  vira "abaixo", porque derruba todas as strings juntas e a conta delas não muda. A comparação de potência entre os
  inversores da mesma usina entra com a aba Inversores (Entrega 2).
- ABAIXO é menos de 85% (Levi, 08/12). Usina parada ou desligada também é Abaixo, com 0%.
- SEM DADO NÃO VIRA NÚMERO: sem a linha do tempo real, sem comunicação, ou com a última leitura há mais de `VELHA_MIN`,
  a usina é "Sem leitura" e fica fora da conta; nunca 0. À noite ("sem sol"), nem Abaixo nem número.
- OS CHAMADOS são os de garantia em aberto (`nexus_chamados_abertos · fato_chamado_aberto`, que o próprio Nexus regrava de
  10 em 10 min a partir do OS Creator), com a Inspeção, a administrativa e a coluna do quadro (aguardando inspeção,
  chegou, ticket aberto). É a fila que a analista de garantia toca: o "o que está aberto no nome dela" do Levi. O nome
  dela não entra aqui (o repositório é público). Cada linha confere a assinatura antes de valer, e a foto com mais de
  `CHAMADOS_VELHOS_MIN` vira "chamados não lidos agora", nunca "nenhum chamado".
- QUEM VÊ O QUÊ: o técnico, as usinas em que ele executa (`pcm.atribuicoes`, papel `executa`); a "Equipe" é a das usinas em
  que a pessoa é o Responsável O&M (`usinas.responsavel_om_id`, a mesma régua do Mapa de equipe), e o administrador do
  Nexus vê todas. Nada de pessoa no pacote: só usina, número e chamado.

O estado (o tempo real casado com as usinas, os chamados e os nomes) é montado de `VALIDADE_S` em `VALIDADE_S` e servido
da memória: nada vai ao banco a cada pedido nem a cada 5 min (o banco guarda uma versão de cada linha que muda; 05/12/2026).
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from datetime import date, datetime, timedelta, timezone

ABAIXO_PCT = 85
VELHA_MIN = 60                  # a Entrada da plataforma é refeita de 30 em 30 min (5 min quando uma fonte atrasou), e a volta da tabela da API PV pode passar disso
CHAMADOS_VELHOS_MIN = 30        # a mesma régua do App para a foto dos chamados
VALIDADE_S = 300                # o estado é remontado de 5 em 5 min
CONFERIR_MIN_S = 60             # o "Conferir" relê o tempo real no máximo uma vez por minuto (uma leitura serve a todos)
_BRT = timezone(timedelta(hours=-3))

COLUNA_ROTULO = {"aguardando_inspecao": "Aguardando inspeção", "chegaram": "Chegou", "ticket_aberto": "Ticket aberto"}
ORDEM = {"abaixo": 0, "sem_leitura": 1, "normal": 2, "sem_sol": 3}


def _agora() -> datetime:
    return datetime.now(_BRT)


def _lido(texto) -> datetime | None:
    """A `ultima_leitura` da plataforma ("AAAA-MM-DD HH:MM[:SS]", hora de Brasília) em datetime com fuso; ou None."""
    s = str(texto or "").strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(s[:19] if fmt.endswith("%S") else s[:16], fmt).replace(tzinfo=_BRT)
        except ValueError:
            continue
    return None


def _num(v) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x else None          # NaN não é número


def pct_strings(tr: dict | None) -> int | None:
    """A parte das strings gerando, em % inteiro; None sem as duas contagens (ou sem nenhuma esperada)."""
    if not tr:
        return None
    ativas, esp = _num(tr.get("strings_ativas")), _num(tr.get("str_esp"))
    if ativas is None or not esp or esp <= 0:
        return None
    return max(0, min(100, round(100 * ativas / esp)))


def situacao(tr: dict | None, agora: datetime) -> dict:
    """{chave, pct, lido ("HH:MM" ou "dd/mm HH:MM"), idade_min} de uma usina pela linha do tempo real.
    chave: "abaixo" | "normal" | "sem_leitura" | "sem_sol"."""
    if not tr:
        return {"chave": "sem_leitura", "pct": None, "lido": "", "idade_min": None}
    quando = _lido(tr.get("ultima_leitura"))
    idade = None if quando is None else max(0, int((agora - quando).total_seconds() // 60))
    lido = ""
    if quando is not None:
        lido = f"{quando:%H:%M}" if quando.date() == agora.date() else f"{quando:%d/%m %H:%M}"
    base = {"lido": lido, "idade_min": idade}
    st = str(tr.get("status") or "")
    causa = str(tr.get("causa") or "").lower()
    if st == "ok" and causa.startswith("sem sol"):
        return dict(base, chave="sem_sol", pct=None)
    if st == "sem_comm" or idade is None or idade > VELHA_MIN:
        return dict(base, chave="sem_leitura", pct=None)
    if st in ("desligada", "sem_producao"):
        return dict(base, chave="abaixo", pct=0)
    pct = pct_strings(tr)
    if pct is None:
        # sem as contagens de strings, o status da plataforma decide, sem número
        chave = "abaixo" if st in ("critico", "atencao") else ("normal" if st == "ok" else "sem_leitura")
        return dict(base, chave=chave, pct=None)
    return dict(base, chave="abaixo" if pct < ABAIXO_PCT else "normal", pct=pct)


NAO_TROUXE = "A plataforma não trouxe esta usina agora."


def motivo(tr: dict | None, sit: dict, n_chamados: int) -> str:
    """O motivo em uma linha, como o técnico lê: o que parou e o que já tem chamado."""
    partes = []
    if sit["chave"] == "sem_leitura":
        if tr and str(tr.get("status") or "") == "sem_comm":
            partes.append("O supervisório parou de mandar dado. Pode ser a comunicação da usina.")
        elif tr and sit.get("lido"):
            partes.append(f"Última leitura às {sit['lido']}.")
        else:
            partes.append(NAO_TROUXE)
    elif sit["chave"] == "sem_sol":
        partes.append("Sem sol agora.")
    else:
        inv_off, qtd = _num((tr or {}).get("inv_off")), _num((tr or {}).get("qtd_inversores"))
        if inv_off:
            partes.append(f"{int(inv_off)} de {int(qtd)} inversores parados" if qtd else f"{int(inv_off)} inversores parados")
        ativas, esp = _num((tr or {}).get("strings_ativas")), _num((tr or {}).get("str_esp"))
        if ativas is not None and esp and ativas < esp:
            falta = int(esp - ativas)
            partes.append(f"{falta} string{'s' if falta != 1 else ''} sem gerar")
        trk = _num((tr or {}).get("trk_parados"))
        if trk:
            partes.append(f"{int(trk)} tracker{'s' if trk != 1 else ''} parado{'s' if trk != 1 else ''}")
    if n_chamados:
        partes.append(f"{n_chamados} chamado{'s' if n_chamados != 1 else ''} aberto{'s' if n_chamados != 1 else ''}")
    return " · ".join(partes)


def chamados_por_usina(linhas, chave_base: str, nome_ativo, hoje: date) -> dict[int, list[dict]]:
    """{usina_id: os chamados em aberto, o mais antigo primeiro}. Só a linha com a assinatura certa vale (o livro tem
    leitura aberta na API; quem tem o token de escrita não põe chamado no celular de ninguém)."""
    from ..dados import fato_chamado_aberto as F
    from ..dados import fatos as D
    out: dict[int, list[dict]] = {}
    for r in linhas or ():
        if not chave_base or str(r.get("assinatura") or "") != F.assinatura(r, chave_base):
            continue
        uid = D._id(r.get("usina_id"))
        if not uid:
            continue
        ini = None
        try:
            di = int(float(r.get("data_id_inspecao")))
            ini = date(di // 10000, di // 100 % 100, di % 100)
        except (TypeError, ValueError):
            pass
        col = str(r.get("coluna") or "")
        out.setdefault(uid, []).append({
            "ativo": (nome_ativo(D._id(r.get("equipamento_id")), str(r.get("codigo") or "")) or "Equipamento")[:48],
            "codigo": str(r.get("codigo") or ""),
            "situacao": COLUNA_ROTULO.get(col, "Em aberto"), "coluna": col,
            "inspecao": str(r.get("inspecao_folio") or ""), "acompanhamento": str(r.get("adm_folio") or ""),
            "desde": f"{ini:%d/%m}" if ini else "", "dias": (hoje - ini).days if ini else None})
    for lst in out.values():
        lst.sort(key=lambda c: (c["dias"] is None, -(c["dias"] or 0)))
    return out


def chamados_frescos(atualizacao: list[dict] | None, agora: datetime) -> tuple[bool, str]:
    """(a foto dos chamados vale, "HH:MM" de quando foi gerada) pela aba `atualizacao`."""
    for r in atualizacao or ():
        s = str(r.get("gerado_em") or "")
        try:
            g = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            continue
        if g.tzinfo is None:
            g = g.replace(tzinfo=timezone.utc)
        g = g.astimezone(_BRT)
        return (agora - g) <= timedelta(minutes=CHAMADOS_VELHOS_MIN), f"{g:%H:%M}"
    return False, ""


def linha_da_usina(uid: int, nome: str, tr: dict | None, chamados: list | None, agora: datetime,
                   chamados_ok: bool = True) -> dict:
    """A linha da lista "Minhas usinas" (~150 bytes)."""
    sit = situacao(tr, agora)
    n = len(chamados or ()) if chamados_ok else 0
    return {"id": uid, "nome": nome, "sit": sit["chave"], "pct": sit["pct"], "lido": sit["lido"],
            "motivo": motivo(tr, sit, n), "chamados": n if chamados_ok else None}


def ordenar(linhas: list[dict]) -> list[dict]:
    """As que pedem atenção primeiro: Abaixo (a pior antes), Sem leitura, Normais, sem sol; o nome desempata."""
    return sorted(linhas, key=lambda x: (ORDEM.get(x["sit"], 9), x["pct"] if x["pct"] is not None else 101,
                                         str(x["nome"]).lower()))


def contagens(linhas: list[dict]) -> dict:
    c = {"abaixo": 0, "sem_leitura": 0, "normal": 0, "sem_sol": 0}
    for x in linhas:
        c[x["sit"]] = c.get(x["sit"], 0) + 1
    return c


def etag(corpo: dict) -> str:
    """A marca do conteúdo: igual = o celular não baixa de novo (304)."""
    return hashlib.sha256(json.dumps(corpo, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:20]


def usinas_de(pid: int | None, modo: str, atribs: dict, responsavel_de: dict, todas: set, admin: bool) -> set:
    """As usinas que a pessoa vê: "minhas" = onde executa; "equipe" = onde é o Responsável O&M (o administrador: todas)."""
    if modo == "equipe":
        if admin:
            return set(todas)
        return {uid for uid, r in responsavel_de.items() if pid and r == pid} & set(todas)
    return {k[0] for k in atribs if pid and k[1] == pid} & set(todas)


# ── o estado, montado de 5 em 5 min e servido da memória ─────────────────────────────────────────────────────────────
_ESTADO = {"t": 0.0, "dados": None, "conferido": 0.0}
_TRAVA = threading.Lock()


def montar(cfg, agora: datetime | None = None) -> dict:
    """Lê o que já existe (o cadastro, o tempo real pela ponte, os chamados e as atribuições) e casa por usina."""
    from . import responsaveis as campo_resp
    from . import visao
    from . import visao_cliente as VC
    from ..dados import fatos as D
    from ..pcm import atribuicoes as AT
    agora = agora or _agora()
    b = visao._Base()
    nomes = campo_resp.Nomes(b)
    tr = VC.ler_tempo_real(cfg)
    tr_de = VC.juntar_tempo_real(tr.get("usinas") or [], nomes)
    nome_equip = {D._id(r.get("equipamento_id")): str(r.get("descricao") or "").strip()
                  for r in visao._livro(campo_resp.LIVRO_EQUIP, campo_resp.ABA_EQUIP) if D._id(r.get("equipamento_id"))}
    ativo = lambda eid, cod: campo_resp.nome_do_ativo(nome_equip.get(eid), cod)
    ch = chamados_por_usina(visao._livro("nexus_chamados_abertos", "fato_chamado_aberto"),
                            cfg.get("NEXUS_PESSOA_HMAC") or "", ativo, agora.date())
    ch_ok, ch_lido = chamados_frescos(visao._livro("nexus_chamados_abertos", "atualizacao"), agora)
    atribs = AT.atuais(AT.ler(cfg), AT.hoje_id())
    todas = {uid for uid, u in b.mobilizadas.items()}
    return {"agora": agora, "nome": {uid: str(u.get("nome") or f"Usina {uid}") for uid, u in b.por_id.items()},
            "tr": tr_de, "tr_erro": tr.get("erro") or "", "tr_montando": bool(tr.get("montando")),
            "chamados": ch, "chamados_ok": ch_ok, "chamados_lido": ch_lido,
            "atribs": {k: v for k, v in atribs.items() if v.get("status") == "vale"},
            "responsavel": {uid: D._id(u.get("responsavel_om_id")) for uid, u in b.por_id.items()}, "todas": todas}


def estado(cfg, forcar: bool = False) -> dict:
    with _TRAVA:
        if forcar or _ESTADO["dados"] is None or time.monotonic() - _ESTADO["t"] >= VALIDADE_S:
            _ESTADO.update(t=time.monotonic(), dados=montar(cfg))
        return _ESTADO["dados"]


def conferir(cfg) -> dict:
    """O "Conferir geração agora": relê o tempo real (no máximo uma vez por minuto; uma leitura serve a todos)."""
    from . import visao_cliente as VC
    with _TRAVA:
        pode = time.monotonic() - _ESTADO["conferido"] >= CONFERIR_MIN_S
        if pode:
            _ESTADO["conferido"] = time.monotonic()
    if pode:
        VC.limpar()
        return estado(cfg, forcar=True)
    return estado(cfg)


def limpar() -> None:
    with _TRAVA:
        _ESTADO.update(t=0.0, dados=None, conferido=0.0)


def lista(est: dict, pid: int | None, modo: str, admin: bool) -> dict:
    """O pacote da lista (~3 KB): as usinas de quem pede, na ordem de atenção, com as contagens e a hora da leitura."""
    uids = usinas_de(pid, modo, est["atribs"], est["responsavel"], est["todas"], admin)
    linhas = ordenar([linha_da_usina(u, est["nome"].get(u, f"Usina {u}"), est["tr"].get(u), est["chamados"].get(u),
                                     est["agora"], est["chamados_ok"]) for u in uids])
    corpo = {"modo": modo, "leitura": f"{est['agora']:%H:%M}", "usinas": linhas, "contagens": contagens(linhas),
             "tem_equipe": admin or any(r == pid for r in est["responsavel"].values() if pid),
             "aviso": "o tempo real da plataforma não respondeu" if est["tr_erro"] else ""}
    return corpo


def detalhe(est: dict, uid: int, inicio_tarefa: str = "") -> dict:
    """O pacote de uma usina: a linha, as contagens do tempo real e os chamados (ou o aviso de que não foram lidos)."""
    tr = est["tr"].get(uid)
    linha = linha_da_usina(uid, est["nome"].get(uid, f"Usina {uid}"), tr, est["chamados"].get(uid), est["agora"],
                           est["chamados_ok"])
    inteiros = lambda k: (int(_num((tr or {}).get(k))) if _num((tr or {}).get(k)) is not None else None)
    return {"usina": linha, "leitura": f"{est['agora']:%H:%M}",
            "strings": {"ativas": inteiros("strings_ativas"), "esperadas": inteiros("str_esp")},
            "inversores": {"parados": inteiros("inv_off"), "total": inteiros("qtd_inversores")},
            "trackers": {"parados": inteiros("trk_parados"), "com_chamado": inteiros("trk_com_os")},
            "causa": str((tr or {}).get("causa") or ""),
            "chamados": est["chamados"].get(uid, []) if est["chamados_ok"] else None,
            "chamados_lido": est["chamados_lido"], "chamados_ok": est["chamados_ok"]}
