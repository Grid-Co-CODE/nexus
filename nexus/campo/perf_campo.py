"""A Performance no App de Campo: "Minhas usinas" dentro da Ronda (11/12/2026).

Sugestão do Fillipe (04/11), desenho v3 do App de Campo (08/12) com as respostas do Levi, e a passagem do chat do App
para o do Nexus Field em 11/12 ("manda para o Nexus Field toda a parte de performance"). A regra do Levi: "o back-end tem
que ser muito bem feito"; todo o processamento fica no Nexus, "bem leve", e o celular só desenha o pacote pronto.

ENTREGA 1 (este módulo): a lista das usinas de quem pede, a usina com os chamados, e o "Conferir geração agora".
- A COR É A DA SALA DE CONTROLE (27/12/2026, Levi: "Pode trocar"): o `status` que a plataforma já decidiu, lido pela ponte
  só de leitura (`visao_cliente.ler_tempo_real`, uma leitura para todas as usinas, sem pedido às fontes). Vermelho:
  usina parada, inversor parado ou 5 ou mais strings abaixo do esperado; laranja: de 1 a 4 strings. O inversor que rendeu
  abaixo do padrão dele também conta, como lá. Até aqui era uma conta própria, menos de 85% das strings gerando, e ela
  escondia problema: a plataforma tira das esperadas as strings do inversor parado (um parado de dez dava 100%), 30 de
  220 strings sem gerar davam 86%, e a sobra de um inversor pagava a falta de outro.
- O QUE FALTA é o `strings_faltando` da plataforma (a soma por inversor), nunca `str_esp - strings_ativas`, e os
  inversores parados são os que a `causa` diz: o `inv_off` vem com TODOS os inversores à noite e com pouca luz. O que a
  plataforma não julga (sem sol, pouca luz, sem leitura por string) sai None, nunca 0.
- SEM DADO NÃO VIRA NÚMERO: sem a linha do tempo real, sem comunicação, ou com a última leitura há mais de `VELHA_MIN`,
  a usina é "Sem leitura" e fica fora da conta. A usina parada não: ela para de mandar porque parou.
- O CONTRATO COM O APP: `sit` só tem os quatro valores que ele conhece (abaixo, sem_leitura, normal, sem_sol); o vermelho
  e o laranja vão no `grau`. O `pct` saiu do pacote (o App só o escreve quando existe).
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
import re
import threading
import time
from datetime import date, datetime, timedelta, timezone

VELHA_MIN = 60                  # a Entrada da plataforma é refeita de 30 em 30 min (5 min quando uma fonte atrasou), e a volta da tabela da API PV pode passar disso
CHAMADOS_VELHOS_MIN = 30        # a mesma régua do App para a foto dos chamados
VALIDADE_S = 300                # o estado é remontado de 5 em 5 min
CONFERIR_MIN_S = 60             # o "Conferir" relê o tempo real no máximo uma vez por minuto (uma leitura serve a todos)
_BRT = timezone(timedelta(hours=-3))

COLUNA_ROTULO = {"aguardando_inspecao": "Aguardando inspeção", "chegaram": "Chegou", "ticket_aberto": "Ticket aberto"}
ORDEM = {"abaixo": 0, "sem_leitura": 1, "normal": 2, "sem_sol": 3}
ORDEM_GRAU = {"parada": 0, "critico": 1, "atencao": 2}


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


# o que a `causa` da plataforma diz (`_macro_causa`): "1 inversor(es) parado(s)", "Sem produção · 10/10 inversores parados",
# "Baixa irradiância · 2 inversor(es) desligado(s)", "Inversor 1.6 a 84 % do padrão de 102 % (-18 pp, ontem) · +2 inversor(es)..."
_RX_PARADOS = re.compile(r"(\d+)(?:/\d+)? inversor(?:es|\(es\)) (?:parado|desligado)")
_RX_PADRAO = re.compile(r"(?:^|· )([^·]+?) a -?\d+ % do padrão de [^·(]*\([^·,]*, ([^)]+)\)")
_RX_PADRAO_MAIS = re.compile(r"\+(\d+) inversor\(es\) abaixo do padrão")
NAO_TROUXE = "A plataforma não trouxe esta usina agora."


def _causa(tr: dict) -> str:
    return str(tr.get("causa") or "").strip()


def _diz(tr: dict, inicio: str) -> bool:
    """A causa da usina começa assim. A de várias plantas soma os inversores e perde o porquê: vale a de todas as partes."""
    partes = tr.get("partes") or []
    return (_causa(tr).lower().startswith(inicio)
            or bool(partes) and all(_causa(p).lower().startswith(inicio) for p in partes))


def _do_padrao(causa: str) -> str:
    """"Inversor 1.6 rendeu abaixo do padrão dele ontem, e mais 2" pela causa da plataforma; "" quando ela não fala disso."""
    m = _RX_PADRAO.search(causa)
    if not m:
        return ""
    quando, mais = m[2].strip(), _RX_PADRAO_MAIS.search(causa)
    return (f"{m[1].strip()} rendeu abaixo do padrão dele {quando if quando == 'ontem' else 'em ' + quando}"
            + (f", e mais {mais[1]}" if mais else ""))


def situacao(tr: dict | None, agora: datetime) -> dict:
    """{chave, grau, parados, faltam, nota, lido ("HH:MM" ou "dd/mm HH:MM"), idade_min} de uma usina pela linha do tempo real.
    chave: "abaixo" | "normal" | "sem_leitura" | "sem_sol"; grau do abaixo: "parada" | "critico" (vermelhos) | "atencao"
    (laranja). parados e faltam (inversores e strings) são None quando a plataforma não os julga agora."""
    s = {"chave": "sem_leitura", "grau": "", "parados": None, "faltam": None, "nota": NAO_TROUXE, "lido": "", "idade_min": None}
    if not tr:
        return s
    # a fonte da usina calou e o logger do COS a lê agora (`via_cos`): a hora que vale é a do COS
    cos = tr["via_cos"] if isinstance(tr.get("via_cos"), dict) else None
    quando = _lido(f"{agora:%Y-%m-%d} {cos.get('lido')}" if cos else tr.get("ultima_leitura"))
    if quando is not None:
        s["idade_min"] = max(0, int((agora - quando).total_seconds() // 60))
        s["lido"] = f"{quando:%H:%M}" if quando.date() == agora.date() else f"{quando:%d/%m %H:%M}"
    st, causa = str(tr.get("status") or ""), _causa(tr)
    if st == "ok" and _diz(tr, "sem sol"):
        return dict(s, chave="sem_sol", nota="Sem sol agora.")
    m = _RX_PARADOS.search(causa)
    ditos = int(m[1]) if m else None
    if st == "desligada":
        return dict(s, chave="abaixo", grau="parada", nota="Usina desligada")
    if st == "sem_producao":            # vale com a leitura velha também: ela para de mandar porque parou
        return dict(s, chave="abaixo", grau="parada", parados=ditos, nota="Usina parada")
    if st not in ("ok", "atencao", "critico") or s["idade_min"] is None or s["idade_min"] > VELHA_MIN:
        # a SunOp pausada (domingo, teto do dia; 27/12/2026): quem parou foi a leitura da Performance, não a usina
        nota = ("Leitura pausada hoje." + (f" Última leitura: {s['lido']}." if s["lido"] else "") if tr.get("fonte_pausada")
                else "O supervisório parou de mandar dado. Pode ser a comunicação da usina." if st == "sem_comm"
                else f"Última leitura às {s['lido']}." if s["lido"] else NAO_TROUXE)
        return dict(s, nota=nota)
    ativas, esp, off, total = (_num(tr.get(k)) for k in ("strings_ativas", "str_esp", "inv_off", "qtd_inversores"))
    por_string = not cos and bool(esp) and not _diz(tr, "sem visão por string")
    pouca_luz = _diz(tr, "baixa irradiância")
    escuro = pouca_luz or (por_string and not ativas)     # nenhuma string gerando e a usina não está parada: é a luz
    faltam = int(_num(tr.get("strings_faltando")) or 0) if por_string and not escuro else None
    if st == "ok":
        # verde com inversores fora: todos de uma vez é a luz; sem a leitura por string, os de fora aparecem sem acusar
        parados = None if escuro or off is None or (off and (por_string or off == total)) else int(off)
        nota = "Pouca luz agora" if pouca_luz else "" if por_string or escuro else "Sem leitura por string"
        return dict(s, chave="normal", parados=parados, faltam=faltam, nota=nota)
    parados = ditos if ditos is not None else None if escuro or cos else 0
    nota = _do_padrao(causa)
    if not nota and not parados and not faltam:
        nota = "O COS tem alarme de inversor parado" if cos else causa
    return dict(s, chave="abaixo", grau=st, parados=parados, faltam=faltam, nota=nota)


def _conta(n, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}"


def _strings(sit: dict) -> str:
    return _conta(sit["faltam"], "string", "strings") + " abaixo do esperado" if sit["faltam"] else ""


def motivo(tr: dict | None, sit: dict, n_chamados: int) -> str:
    """O motivo em uma linha, como o técnico lê: o que parou e o que já tem chamado."""
    partes = [sit["nota"]]
    if sit["chave"] in ("abaixo", "normal"):
        if sit["parados"]:
            total = _num(tr.get("qtd_inversores"))
            partes.append(f"{sit['parados']} de {int(total)} inversores parados" if total
                          else _conta(sit["parados"], "inversor parado", "inversores parados"))
        partes.append(_strings(sit))
        trk = int(_num(tr.get("trk_parados")) or 0)
        partes.append(_conta(trk, "tracker parado", "trackers parados") if trk else "")
    if n_chamados:
        partes.append(_conta(n_chamados, "chamado aberto", "chamados abertos"))
    return " · ".join(p for p in partes if p)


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
    """A linha da lista "Minhas usinas" (~170 bytes)."""
    sit = situacao(tr, agora)
    n = len(chamados or ()) if chamados_ok else 0
    return {"id": uid, "nome": nome, "sit": sit["chave"], "grau": sit["grau"], "parados": sit["parados"],
            "faltam": sit["faltam"], "lido": sit["lido"], "motivo": motivo(tr, sit, n), "chamados": n if chamados_ok else None}


def ordenar(linhas: list[dict]) -> list[dict]:
    """As que pedem atenção primeiro: a parada, as vermelhas e as laranjas (mais inversores e strings antes), Sem leitura,
    Normais, sem sol; o nome desempata."""
    return sorted(linhas, key=lambda x: (ORDEM.get(x["sit"], 9), ORDEM_GRAU.get(x["grau"], 9), -(x["parados"] or 0),
                                         -(x["faltam"] or 0), str(x["nome"]).lower()))


def contagens(linhas: list[dict]) -> dict:
    """Quantas em cada situação; o abaixo, também pela cor: critico (vermelho, com a parada) e atencao (laranja)."""
    c = {"abaixo": 0, "sem_leitura": 0, "normal": 0, "sem_sol": 0, "critico": 0, "atencao": 0}
    for x in linhas:
        c[x["sit"]] += 1
        if x["grau"]:
            c["atencao" if x["grau"] == "atencao" else "critico"] += 1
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
    """O pacote de uma usina: a linha, as contagens do tempo real e os chamados (ou o aviso de que não foram lidos). A `causa` é
    o que os números não dizem: o App escreve os inversores e os trackers, e ela depois."""
    tr = est["tr"].get(uid)
    sit = situacao(tr, est["agora"])
    linha = linha_da_usina(uid, est["nome"].get(uid, f"Usina {uid}"), tr, est["chamados"].get(uid), est["agora"],
                           est["chamados_ok"])
    inteiros = lambda k: (int(_num((tr or {}).get(k))) if _num((tr or {}).get(k)) is not None else None)
    ativas, esp = inteiros("strings_ativas"), inteiros("str_esp")
    julga = ativas is not None and bool(esp) and (sit["faltam"] is not None or sit["grau"] == "parada")
    sem_leitura = sit["chave"] == "sem_leitura" and str((tr or {}).get("status") or "") != "sem_comm"
    return {"usina": linha, "leitura": f"{est['agora']:%H:%M}",
            "strings": {"ativas": ativas if julga else None, "esperadas": esp if julga else None},
            "inversores": {"parados": sit["parados"], "total": inteiros("qtd_inversores")},
            "trackers": {"parados": inteiros("trk_parados"), "com_chamado": inteiros("trk_com_os")},
            "causa": "" if sem_leitura else " · ".join(p for p in (sit["nota"], _strings(sit)) if p),
            "chamados": est["chamados"].get(uid, []) if est["chamados_ok"] else None,
            "chamados_lido": est["chamados_lido"], "chamados_ok": est["chamados_ok"]}
