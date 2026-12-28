# -*- coding: utf-8 -*-
"""As OS automáticas de ETM (28/12/2026). Levi: "adicione na parte de performance uma parte focada em ETM para gerar OSs
automáticas"; e, na pergunta de como elas abrem: "Com um clique". O Nexus detecta e prepara; o analista confere a lista e
clica em Abrir. Este módulo só lê e decide: quem cria a OS é a rota em `/os/_nexus/etm/robo/abrir`, na sessão do Fracttal
de quem clicou (`nexus/torres/oscreator/etm_robo.py`).

A regra que abre OS exige DUAS FONTES (`classificar`):
1. o BD (`bd_thopen` e `bd_performance`, até ontem): o sensor sem leitura, ou com o mesmo valor, há 3 ou mais dias com
   geração (`julgar`);
2. a estação ao vivo, pela ponte com a plataforma: o mesmo sensor em zero das 9h às 15h de hoje (`do_sensor`).
Medido em 28/12/2026, o caso que criou a segunda fonte: das 22 usinas sem caso com o sensor vazio no BD, só 4 estavam
mesmo em zero; 3 liam normal (faltava a coleta, e a OS mandaria um técnico à toa) e 15 não tinham como confirmar.

O que não passa nas duas aparece com o motivo e sem OS. Os sinais (o IPOA fora da faixa do GHI, o PR acima de 100%) são
só para olhar: nunca abrem OS. A usina com caso em andamento, a que recebe satélite e a que o Nexus acabou de abrir saem
da lista.

O resultado das leituras fica em `<dados>/performance/etm_robo.json` (cópia, não dado de negócio: a OS mora no Fracttal e
o caso, no livro `nexus_etm_casos`): a tela mostra o que já foi lido na hora e a conferência nova corre por trás.
"""
import json
import logging
import os
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

from .casos import ANDAMENTO
from .conferencia import (COL_GHI, COL_IPOA, LIVRO_PR, ABA_PR, _br, _dia, _num, abas_da_usina, pr_por_usina)

log = logging.getLogger("nexus.performance.etm.robo")
BRT = timezone(timedelta(hours=-3))

DIAS_MIN = 3               # dias seguidos, com geração, sem leitura ou com o valor repetido
SEM_GERACAO_DIAS = 10      # a usina parada há mais que isso não é julgada (sem geração o sensor não se confere)
HISTORICO_GHI = 90         # o GHI só é cobrado de quem já leu GHI nesse prazo (há estação sem o sensor)
IPOA_MIN, IPOA_MAX, PR_MAX = 92.0, 150.0, 100.0      # os sinais (5 dias): IPOA em % do GHI e PR médio
JANELA_SINAL = 5
HORA_VIVO = 10             # a plataforma julga o zero pelas 9h às 15h: antes das 10h não há o que confirmar
VALE_BD_S, VALE_VIVO_S = 3 * 3600, 15 * 60
VALE_ABERTA_S = 24 * 3600  # a OS recém-aberta segura a usina fora da lista até o caso aparecer
SENSORES = {"ipoa": ("IPOA", "poa"), "ghi": ("GHI", "ghi")}      # chave no BD -> (nome, chave na estação ao vivo)
FONTES = {"pv": "/api/etm/analise", **{f: f"/api/{f}/etm/analise" for f in (
    "pg", "sunop", "axis", "semp", "alveslima", "2capi", "greenyellow", "salenergia", "apolo")}}
SISTEMA_PLANT = "Plataforma · plant_id"
ESPERA_FRIA_S = 30
LEITURAS_BD, LEITURAS_VIVO = 3, 2      # ao mesmo tempo: a memória do servidor e as 4 vagas da ponte são de todos

# a OS que nasce daqui é a de campo de hoje (medido nas 21286, 20972 e 20887: o mesmo título, tipo, prioridade e tempo)
OS_TITULO = "[Estação Meteorológica] - Testes na Estação Solarimétrica"
OS_TIPO, OS_ETIQUETA = "Corretiva", "PERFORMANCE"
OS_CLASSIF = ("Programada", "Automação e Controle")
OS_PRIORIDADE = ("Alto", 2)
OS_DURACAO_S = 90 * 60
OS_SUBTAREFAS = ("Descreva a atividade realizada", "Ficou alguma pendência? Se sim, descreva")
MARCA_DA_NOTA = "Detectado pelo Nexus (OS automáticas de ETM)"      # é por ela que se acham as OS daqui no Fracttal


# ── 1. o BD ────────────────────────────────────────────────────────
def dias_da_aba(linhas: list[dict], ate: date) -> tuple[dict, set]:
    """({dia: {"g", "ipoa", "ghi"}}, os sensores que a aba tem). A geração do dia é a maior entre a energia produzida, o
    multimedidor e a soma dos inversores: basta uma delas para o sensor ser cobrado."""
    if not linhas:
        return {}, set()
    cols = list(linhas[0])
    col = {"ipoa": next((c for c in COL_IPOA if c in cols), None), "ghi": next((c for c in COL_GHI if c in cols), None)}
    inversores = [c for c in cols if str(c).strip().lower().startswith("inversor")]
    out = {}
    for x in linhas:
        d = _dia(x.get("Data"))
        if not d or d > ate:
            continue
        g = max(_num(x.get("Energia Produzida (kWh)")) or 0, _num(x.get("Multimedidor")) or 0,
                sum(_num(x.get(c)) or 0 for c in inversores))
        out[d] = {"g": g, **{k: _num(x.get(c)) if c else None for k, c in col.items()}}
    return out, {k for k, c in col.items() if c}


def julgar(dias: dict, tem: set, ate: date) -> dict | None:
    """O que a aba diz de cada sensor: {"falhas": {sensor: {"regra", "dias", "ultima", "valor"}}, "lendo": [...],
    "sinais": [...]}, ou None (sem geração recente). `ultima` = o último dia com leitura (vazio: nunca leu)."""
    com_g = [d for d in sorted(dias) if dias[d]["g"] > 0]
    if not com_g or (ate - com_g[-1]).days > SEM_GERACAO_DIAS:
        return None
    r: dict = {"falhas": {}, "lendo": [], "sinais": []}
    for s in SENSORES:
        if s not in tem:
            continue
        lidos = [d for d in com_g if (dias[d][s] or 0) > 0]
        if s == "ghi" and not any((ate - d).days <= HISTORICO_GHI for d in lidos):
            continue
        sem = len([d for d in com_g if not lidos or d > lidos[-1]])
        if sem:
            if sem >= DIAS_MIN:
                r["falhas"][s] = {"regra": "sem_leitura", "dias": sem, "ultima": lidos[-1].isoformat() if lidos else ""}
            continue
        n = 1
        while n < len(com_g) and dias[com_g[-n - 1]][s] == dias[com_g[-1]][s]:
            n += 1
        if n >= DIAS_MIN:
            r["falhas"][s] = {"regra": "travado", "dias": n, "ultima": com_g[-n].isoformat(), "valor": dias[com_g[-1]][s]}
        else:
            r["lendo"].append(s)
    ok = [d for d in com_g if (dias[d]["ipoa"] or 0) > 0 and (dias[d]["ghi"] or 0) > 0
          and (ate - d).days <= 30][-JANELA_SINAL:]
    if len(ok) == JANELA_SINAL:
        z = sum(dias[d]["ipoa"] for d in ok) / sum(dias[d]["ghi"] for d in ok) * 100
        if not IPOA_MIN <= z <= IPOA_MAX:
            r["sinais"].append(f"IPOA em {_br(z, 0)}% do GHI")
    return r


def juntar_abas(julgadas: list[dict | None]) -> dict | None:
    """A usina com mais de uma aba (as partes, ou a mesma usina nos dois livros): o sensor só falha se falha em todas as
    que o têm; se uma delas lê, `misto` (a parte que não lê pode ser só a coleta). Vale a falha mais curta."""
    js = [j for j in julgadas if j]
    if not js:
        return None
    out: dict = {"falhas": {}, "misto": [], "sinais": sorted({t for j in js for t in j["sinais"]})}
    for s in SENSORES:
        f = [j["falhas"][s] for j in js if s in j["falhas"]]
        if f and any(s in j["lendo"] for j in js):
            out["misto"].append(s)
        elif f:
            out["falhas"][s] = min(f, key=lambda x: x["dias"])
    return out


# ── 2. a estação ao vivo 
def do_sensor(estacoes: list[dict], sensor: str) -> tuple[str, str]:
    """("zerado" | "ok" | "", o texto) do sensor nas estações da usina. Contam só as que mandam o sensor; com umas em
    zero e outras lendo não há veredito."""
    if not estacoes or all(e["sem_dados"] for e in estacoes):
        return "", "Sem comunicação ao vivo"
    st = [e["st"].get(SENSORES[sensor][1]) for e in estacoes if not e["sem_dados"]]
    manda = [x for x in st if x in ("ok", "zerado")]
    if not manda:
        return "", f"{SENSORES[sensor][0]} não chega ao vivo"
    zero = manda.count("zerado")
    if zero == len(manda):
        return "zerado", "Em zero"
    return ("ok", "Lendo normal") if not zero else ("", f"{zero} de {len(manda)} estações em zero")


# ── 3. o cruzamento 
def _desde(f: dict) -> str:
    u = _dia(f.get("ultima"))
    if f["regra"] == "travado":
        return f"mesmo valor ({_br(f['valor'], 2)} kWh/m²) há {f['dias']} dias"
    return f"sem leitura há {f['dias']} dias, última em {u:%d/%m/%Y}" if u else "nunca teve leitura no BD"


def classificar(bd: dict, vivo: dict | None, em_caso: set, satelite: set, abertas: dict | None = None) -> dict:
    """{"prontas", "coleta", "sem_confirmacao", "sinais", "com_caso", "satelite"}. Uma usina entra numa lista só: pronta
    se ao menos um sensor passa nas duas fontes (a OS leva só os confirmados); coleta se todos leem ao vivo; o resto fica
    sem confirmação. `vivo` None = a estação ainda não foi conferida. Os sinais contam à parte, só de quem não tem falha."""
    out: dict = {k: [] for k in ("prontas", "coleta", "sem_confirmacao", "sinais", "com_caso", "satelite")}
    for uid, j in bd.items():
        uid = int(uid)
        falhas = j["falhas"]
        if not falhas and not j["misto"]:
            if j["sinais"] and uid not in em_caso and uid not in satelite:
                out["sinais"].append({"usina_id": uid, "motivo": "; ".join(j["sinais"])})
            continue
        if uid in em_caso or uid in (abertas or {}):
            out["com_caso"].append({"usina_id": uid})
            continue
        if uid in satelite:
            out["satelite"].append({"usina_id": uid})
            continue
        linhas = []
        for s, f in falhas.items():
            v, texto = ("", "Estação ainda não conferida") if vivo is None else do_sensor(vivo.get(str(uid)) or [], s)
            linhas.append(dict(f, sensor=SENSORES[s][0], vivo=v, vivo_texto=texto, desde=_desde(f)))
        linhas += [{"sensor": SENSORES[s][0], "vivo": "", "dias": 0, "desde": "uma aba do BD lê e a outra não",
                    "vivo_texto": "Uma aba do BD lê e a outra não"} for s in j["misto"]]
        certos = [x for x in linhas if x["vivo"] == "zerado"]
        if certos:
            out["prontas"].append({"usina_id": uid, "sensores": certos})
        elif all(x["vivo"] == "ok" for x in linhas):
            out["coleta"].append({"usina_id": uid, "sensores": linhas})
        else:
            out["sem_confirmacao"].append({"usina_id": uid, "sensores": linhas})
    return out


def nota_da_os(sensores: list[dict], ate: str, vivo_em: str) -> str:
    """A observação da OS: o que foi visto e de onde veio, sem depender da tela para entender."""
    v, a = datetime.fromisoformat(vivo_em).astimezone(BRT), _dia(ate)
    linhas = [f"{x['sensor']}: {x['desde']}. Estação ao vivo em zero." for x in sensores]
    return "\n".join(linhas + ["Verificar o sensor, o cabo, a alimentação e o registrador da estação.",
                               f"{MARCA_DA_NOTA}: BD até {a:%d/%m/%Y}, estação conferida em {v:%d/%m/%Y às %H:%M}."])


# ── as leituras 
def sem_sensor(conf: dict, ate: date) -> dict:
    """{(livro, aba): os sensores que a analista disse, nos Furos de coleta, que a usina não tem}: a OS mandaria um técnico
    a um sensor que não existe. Vale a validação do mês de `ate` ou do anterior (a do mês novo ela ainda não fez)."""
    meses = {f"{ate:%Y-%m}", f"{ate.replace(day=1) - timedelta(days=1):%Y-%m}"}
    motivo = {"sem_ipoa": {"ipoa"}, "sem_ghi": {"ghi"}, "nao_mob": {"ipoa", "ghi"}}
    out = defaultdict(set)
    for k, e in conf.items():
        fonte, aba, item = k.split("|", 2)
        item, _a, mes = item.partition("@")
        vale = mes in meses if mes else e.get("v") == "*" or meses & set(str(e.get("v") or "").split(","))
        if vale and item.lower() in motivo.get(e.get("r"), ()):
            out[fonte.lower(), aba].add(item.lower())
    return out


def _validacoes(cfg) -> dict:
    from ...cadastro.ligacoes import pasta_dados
    from ..coletas.furos_conf import Confirmacoes, Ilegivel
    try:
        return Confirmacoes(os.path.join(pasta_dados(cfg), "coletas", "furos")).ler()[0]
    except (Ilegivel, OSError, ValueError):
        log.exception("OS automáticas de ETM: as validações dos Furos de coleta não abriram")
        return {}


def _ler_bd(cfg, b, ate: date, andou) -> dict:
    """{usina_id: o julgamento} de toda usina com aba. Cada aba vira o resumo dela assim que chega (são ~190 abas com
    anos de linhas: guardá-las todas pesaria no servidor)."""
    from ...campo.responsaveis import Nomes
    from ...dados import livros
    from ...dados.conexao import banco_de
    base, sessao = banco_de(cfg)
    abas = abas_da_usina(b.de_para)
    ids = {livro: livros.abas(base, sessao, livro) for livro in {lv for v in abas.values() for lv, _a in v}}
    sem = sem_sensor(_validacoes(cfg), ate)
    tarefas = [(uid, ids[lv][aba], sem.get((lv, aba), set())) for uid, v in abas.items() for lv, aba in v if aba in ids[lv]]
    feito = [0]

    def uma(t):
        dias, tem = dias_da_aba(livros._linhas(base, sessao, t[1]), ate)
        tem -= t[2]
        feito[0] += 1
        andou(feito[0] / max(1, len(tarefas)))
        return t[0], julgar(dias, tem, ate) if tem else None
    por = defaultdict(list)
    with ThreadPoolExecutor(LEITURAS_BD) as ex:
        for uid, j in ex.map(uma, tarefas):
            por[uid].append(j)
    out = {uid: j for uid, v in por.items() if (j := juntar_abas(v))}
    nomes = Nomes(b)
    a = livros.abas(base, sessao, LIVRO_PR)
    prs = pr_por_usina(livros._linhas(base, sessao, a[ABA_PR]) if ABA_PR in a else [], lambda n: nomes.usina(n)[0],
                       ate - timedelta(days=30), ate)
    for uid, m in prs.items():
        ult = [m[d] for d in sorted(m)[-JANELA_SINAL:]]
        if uid in out and len(ult) == JANELA_SINAL and sum(ult) / JANELA_SINAL > PR_MAX:
            out[uid]["sinais"].append(f"PR médio de {_br(sum(ult) / JANELA_SINAL)}%")
    return {str(u): j for u, j in out.items() if j["falhas"] or j["misto"] or j["sinais"]}


def _ler_vivo(cfg, b, andou) -> tuple[dict, list[str]]:
    """({usina_id: [{"sem_dados", "st"}]}, as fontes que não responderam). A estação liga à usina por ID: o `plant_id` do
    de-para e, sem ele, a chave do supervisório da base de equipamentos. A que não liga fica de fora (nunca pelo nome
    parecido): em 28/12/2026 eram 3 de ~200."""
    from ...cadastro import depara_fontes as DF
    from ...cadastro import estrutura_usina as E
    from ...dados import fatos as D
    from ...dados.conexao import banco_de
    base, sessao = banco_de(cfg)
    por_plant = {str(x.get("chave_externa")).strip(): D._id(x.get("usina_id")) for x in b.de_para
                 if str(x.get("sistema") or "").strip() == SISTEMA_PLANT}
    dono = DF._dono_das_chaves(E.ler(base, sessao))
    feito = [0]

    def uma(kv):
        _s, j, erro = DF._get(cfg, kv[1])
        if j is not None and not erro and j.get("aquecendo") and not j.get("rows"):
            time.sleep(8)                  # a plataforma está montando a resposta: uma segunda chance
            _s, j, erro = DF._get(cfg, kv[1])
        feito[0] += 1
        andou(feito[0] / len(FONTES))
        return kv[0], None if erro or not isinstance(j, dict) or not isinstance(j.get("rows"), list) else j["rows"]
    est, fora = defaultdict(list), []
    with ThreadPoolExecutor(LEITURAS_VIVO) as ex:
        for f, linhas in ex.map(uma, FONTES.items()):
            if linhas is None:
                fora.append(f)
            for x in linhas or []:
                uid = por_plant.get(str(x.get("plant_id"))) or D._id((dono.get(E.norm(x.get("usina"))) or [None])[0])
                if uid:
                    sen = x.get("sensores") or {}
                    est[str(uid)].append({"sem_dados": bool(x.get("sem_dados") or x.get("falhou") or not sen),
                                          "st": {k: (sen.get(k) or {}).get("status") for k in ("poa", "ghi")}})
    return dict(est), fora


# ── a cópia e a conferência por trás 
_VAZIO = {"bd": None, "bd_em": "", "ate": "", "vivo": None, "vivo_em": "", "fora": [], "abertas": {}}
_EST: dict = {"d": None, "rodando": False, "pct": 0, "erro": "", "erro_em": 0.0}
_TRAVA = threading.Lock()


def _agora() -> datetime:
    return datetime.now(BRT)


def _arquivo(cfg) -> str:
    from ...cadastro.ligacoes import pasta_dados
    p = os.path.join(pasta_dados(cfg), "performance")
    os.makedirs(p, exist_ok=True)
    return os.path.join(p, "etm_robo.json")


def ler(cfg) -> dict:
    if _EST["d"] is None:
        d = dict(_VAZIO, abertas={})
        try:
            with open(_arquivo(cfg), encoding="utf-8") as f:
                d.update(json.load(f))
        except FileNotFoundError:
            pass
        except (OSError, ValueError, TypeError, RuntimeError):
            log.warning("OS automáticas de ETM: a cópia guardada não abriu; a próxima conferência refaz")
        _EST["d"] = d
    return _EST["d"]


def _guardar(cfg, **novo) -> None:
    with _TRAVA:
        d = dict(ler(cfg), **novo)
        _EST["d"] = d
        caminho = _arquivo(cfg)
        with open(caminho + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(caminho + ".tmp", caminho)


def _idade(iso: str, agora: datetime) -> float:
    try:
        return (agora - datetime.fromisoformat(iso)).total_seconds()
    except (TypeError, ValueError):
        return float("inf")


def vivo_valido(d: dict, agora: datetime) -> dict | None:
    """A conferência ao vivo que ainda vale: a de hoje ou, antes das 10h, a de ontem (o zero só se vê com sol)."""
    try:
        dia = datetime.fromisoformat(d["vivo_em"]).astimezone(BRT).date()
    except (KeyError, TypeError, ValueError):
        return None
    return d["vivo"] if (agora.date() - dia).days <= (1 if agora.hour < HORA_VIVO else 0) else None


def abertas(d: dict, agora: datetime) -> dict:
    """{usina_id: a OS} das que o Nexus abriu (ou está abrindo) nas últimas 24 h."""
    return {int(u): v for u, v in (d.get("abertas") or {}).items() if _idade(v.get("em"), agora) < VALE_ABERTA_S}


def marcar_aberta(cfg, usina_id: int, folio: str | None) -> bool:
    """`folio` "" = começando (False se outro clique já começou ou abriu), o número = aberta, None = não abriu (solta)."""
    with _TRAVA:
        a = {str(u): v for u, v in abertas(ler(cfg), _agora()).items()}
        if folio == "" and str(usina_id) in a:
            return False
        if folio is None:
            a.pop(str(usina_id), None)
        else:
            a[str(usina_id)] = {"folio": folio, "em": _agora().isoformat(timespec="seconds")}
    _guardar(cfg, abertas=a)
    return True


def rodar(app, forcar: bool = False) -> None:
    from ...campo import visao
    with app.app_context():
        cfg, agora = app.config, _agora()
        d, b = ler(cfg), visao._Base()
        ate = agora.date() - timedelta(days=1)
        if forcar or d["ate"] != ate.isoformat() or _idade(d["bd_em"], agora) > VALE_BD_S:
            bd = _ler_bd(cfg, b, ate, lambda f: _EST.update(pct=int(f * 80)))
            _guardar(cfg, bd=bd, ate=ate.isoformat(), bd_em=_agora().isoformat(timespec="seconds"))
        _EST["pct"] = 80
        if agora.hour >= HORA_VIVO:
            vivo, fora = _ler_vivo(cfg, b, lambda f: _EST.update(pct=80 + int(f * 10)))
            if len(fora) == len(FONTES):       # a plataforma fria, logo depois de um reinício (28/12/2026, 15h12)
                time.sleep(ESPERA_FRIA_S)
                vivo, fora = _ler_vivo(cfg, b, lambda f: _EST.update(pct=90 + int(f * 10)))
            if len(fora) == len(FONTES):
                raise RuntimeError("a plataforma não respondeu a leitura das estações")
            _guardar(cfg, vivo=vivo, fora=fora, vivo_em=_agora().isoformat(timespec="seconds"))


def pedir(app, forcar: bool = False) -> None:
    """A conferência por trás, uma por vez, quando a última venceu. A que falhou espera 1 minuto."""
    agora = _agora()
    d = ler(app.config)
    velho = (d["ate"] != (agora.date() - timedelta(days=1)).isoformat() or _idade(d["bd_em"], agora) > VALE_BD_S
             or (agora.hour >= HORA_VIVO and _idade(d["vivo_em"], agora) > VALE_VIVO_S))
    with _TRAVA:
        if _EST["rodando"] or not (forcar or velho) or (not forcar and time.time() - _EST["erro_em"] < 60):
            return
        _EST.update(rodando=True, pct=0, erro="")

    def ir():
        try:
            rodar(app, forcar)
        except Exception as e:      # noqa: BLE001 — a tela diz e a próxima visita tenta de novo
            _EST.update(erro=str(e) if type(e) is RuntimeError else f"{type(e).__name__}: {str(e)[:160]}", erro_em=time.time())
            log.exception("OS automáticas de ETM: a conferência falhou")
        finally:
            _EST["rodando"] = False
    threading.Thread(target=ir, daemon=True, name="nexus-etm-robo").start()


def andamento() -> dict:
    return {"rodando": _EST["rodando"], "pct": _EST["pct"], "erro": _EST["erro"]}


def limpar() -> None:
    _EST.update(d=None, rodando=False, pct=0, erro="", erro_em=0.0)


def quadro(cfg, r, satelite: set) -> dict:
    """O que a tela mostra e a rota de abrir confere: as listas de `classificar` com o nome da usina, em ordem de tempo
    parado. `r` = o retrato dos casos (quem já tem caso e as ETMs de cada usina)."""
    d, agora = ler(cfg), _agora()
    if d["bd"] is None:
        return {"lido": False, "listas": classificar({}, None, set(), set())}
    vivo = vivo_valido(d, agora)
    em_caso = {uid for uid, c in r.casos.items() if c.estado in ANDAMENTO}
    listas = classificar(d["bd"], vivo, em_caso, satelite, abertas(d, agora))
    for v in listas.values():
        for x in v:
            x.update(r.usina(x["usina_id"]), etms=r.etms_da_usina.get(x["usina_id"]) or [])
        v.sort(key=lambda x: (-max((s["dias"] for s in x.get("sensores") or []), default=0), x["usina"].lower()))
    for x in listas["prontas"]:
        x["nota"] = nota_da_os(x["sensores"], d["ate"], d["vivo_em"])
    return {"lido": True, "listas": listas, "ate": _dia(d["ate"]), "vivo_em": d["vivo_em"] if vivo is not None else "",
            "fora": len(d["fora"]) if vivo is not None else 0, "cedo": agora.hour < HORA_VIVO}
