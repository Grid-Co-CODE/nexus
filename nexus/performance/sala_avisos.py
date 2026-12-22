"""Os avisos do TEMPO REAL da Sala de controle no sino do topo e no pop-up do canto (08/12/2026).

Levi, 08/12/2026: "Ficou muita notificação [...] a minha ideia é mais ter ali o tempo real [...] as ocorrências do tempo real
[...] conforme fosse vendo [...] só ia aparecendo as novas. E eu queria que aparecesse no canto inferior direito um pop-up
dizendo qual foi a ocorrência de tempo real que deu, tal tracker parou [...] focada para o setor de performance." No esboço
ele escolheu só TRACKER PARADO e STRING SEM CORRENTE ("Só tracker e string") e a volta só no sino; o pop-up sumia em 10 s e, desde 17/12/2026, só fecha na mão (sala-avisos.js).

A regra do que é aviso mora na plataforma (`sala_controle.Avisos`: o que COMEÇOU hoje no pacote de falhas, um aviso por usina
a cada publicação, de 30 em 30 min); aqui o Nexus guarda uma cópia, lida por trás pela ponte (`/api/sala/avisos?desde=`), e
ATÉ ONDE CADA PESSOA VIU (`performance/sala_avisos_lidos.json` na pasta de dados). O "até onde viu" é estado da pessoa, não
dado da Performance: fica fora dos livros do banco (cada abertura do sino viraria uma versão de livro). Quem aparece pela 1ª
vez começa do aviso mais novo: ninguém recebe os 3 dias guardados de uma vez. Substitui o "Nova na Sala de controle"
(`sala_novas`), que em 08/12 somava 84 usinas e 724 ocorrências desde 16/11 para uma pessoa só.

O sino nunca espera a plataforma: `copia` devolve o que houver e, vencida, dispara a leitura por trás (uma de cada vez). A
falha vira "sem novidade" e é tentada de novo depois de `ESPERA_FALHA_S`.

A USINA QUE A FONTE DEIXOU DE LISTAR (15/12/2026, tipo "fonte"). Em 11/12 a API PV deixou de listar 17 plantas da Thopen
e elas saíram da Sala sem aviso; só se percebeu 4 dias depois. A plataforma passou a soltar UM aviso por fonte
(`Avisos.da_fonte`: {"tipo": "fonte", "usina" (a 1ª), "fonte", "usinas"}), e aqui ele entra no SINO (uma usina: o nome
dela e "<fonte> deixou de listar esta usina", abrindo a Sala nela; várias: o título é a fonte, "Deixou de listar N
usinas" e os nomes). No pop-up do canto não entra: o Levi escolheu ali só tracker e string.

O ALARME DE TEMPERATURA (17/12/2026, tipo "temperatura"). Levi: "quero que fique mostrando o sensor de temperatura em
tempo real. Caso chegue a 50 graus, manda um alarme [...] Manda notificação avisando", do inversor e do módulo. A plataforma
solta UM aviso por usina por dia, na 1ª vez que um inversor ou o módulo da estação passa de 50 °C (`Avisos.da_temperatura`:
{"tipo": "temperatura", "usina", "temp": {"inv", "c", "n", "mod"}, "inv"}), e aqui ele vai ao sino E ao pop-up (foi pedido
como notificação), em vermelho, abrindo a Sala no inversor citado (só o módulo: na aba ETM). Desde a tarde de 17/12 o
alarme é SÓ DA ALVES LIMA ("Pode tirar de todas as outras usinas"): o recorte é da plataforma (`TEMP_AVISO_FONTES`).

A LEITURA DO MOMENTO (22/12/2026). Levi: "como podemos melhorar a identificação de strings sem corrente e trackers parados
sem gerar informações precipitadas?"; "faz tudo". A plataforma confere se o tracker ainda está parado antes de avisar e
diz quando ele volta. O aviso pode trazer três campos a mais, e só vira frase o que vier: `volta` [a 1ª, a última hora em
que voltaram a andar], `frota` [parados, trackers da frota] (metade ou mais parada no dia: um aviso só da usina) e `rec`
{"n", "dias"} (quantos do aviso pararam em 5 ou mais dias do mês).
"""
import json
import os
import re
import threading
import time
from datetime import datetime
from pathlib import Path

from .sala_novas import _lista, link as _link_sala

VALIDADE_S = 60
ESPERA_FALHA_S = 300
GUARDA = 600                    # avisos na cópia (a plataforma guarda 3 dias: 150 a 450)
NO_SINO = 8
NO_POPUP = 20
LISTA_CURTA = 5                 # nomes que cabem numa linha; o resto vira "e mais N"
TIPOS = ("parou", "voltou", "fonte", "temperatura")   # "fonte" (15/12/2026): só no sino; "temperatura" (17/12/2026)
NO_POPUP_TIPOS = ("parou", "temperatura")
_RX_HORA = re.compile(r"\d{2}:\d{2}")

_COPIA = {"t": 0.0, "seq": None, "avisos": [], "falhou": False}
_EM_CURSO = [False]
_TRAVA = threading.Lock()
_LIDOS = {"arq": None, "d": None}
_TRAVA_LIDOS = threading.Lock()


def limpar() -> None:
    with _TRAVA:
        _COPIA.update(t=0.0, seq=None, avisos=[], falhou=False)
        _EM_CURSO[0] = False
    with _TRAVA_LIDOS:
        _LIDOS.update(arq=None, d=None)


# ── a cópia dos avisos da plataforma ────────────────────────────────────────────────────────────────────────────
def _limpo(a) -> dict | None:
    """Um aviso da plataforma só com o que o sino e o pop-up usam, em texto (o resto sai)."""
    if not isinstance(a, dict) or a.get("tipo") not in TIPOS or not a.get("usina"):
        return None
    try:
        aid = int(a.get("id"))
    except (TypeError, ValueError):
        return None
    strings = [{"inversor": str(x.get("inversor") or "")[:80], "strings": _lista(x.get("strings"))}
               for x in a.get("strings") or [] if isinstance(x, dict)]
    limpo = {"id": aid, "tipo": a["tipo"], "usina": str(a["usina"])[:120], "em": str(a.get("em") or "")[:16],
             "inicio": str(a.get("inicio") or "")[:16], "trackers": _lista(a.get("trackers")),
             "strings": [x for x in strings if x["strings"]], "inv": _lista(a.get("inv")), "trk": _lista(a.get("trk"))}
    if a["tipo"] == "fonte":
        limpo.update(fonte=str(a.get("fonte") or "")[:80], usinas=_lista(a.get("usinas")) or [limpo["usina"][:80]])
    if a["tipo"] == "temperatura":
        t = a.get("temp") if isinstance(a.get("temp"), dict) else {}
        limpo["temp"] = {"inv": str(t.get("inv") or "")[:80], "c": _graus(t.get("c")), "n": _inteiro(t.get("n")),
                         "mod": _graus(t.get("mod"))}
    v, f, r = a.get("volta"), a.get("frota"), a.get("rec")          # 22/12/2026: só entra o que veio inteiro
    if isinstance(v, list) and len(v) == 2 and all(_RX_HORA.fullmatch(str(h)) for h in v):
        limpo["volta"] = [str(h) for h in v]
    if isinstance(f, list) and len(f) == 2 and _inteiro(f[0]) and _inteiro(f[1]):
        limpo["frota"] = [_inteiro(f[0]), _inteiro(f[1])]
    if isinstance(r, dict) and _inteiro(r.get("n")) and _inteiro(r.get("dias")):
        limpo["rec"] = {"n": _inteiro(r["n"]), "dias": _inteiro(r["dias"])}
    return limpo


def _graus(v):
    """°C de um aviso de temperatura, ou None (o que não é número sai)."""
    return round(float(v), 1) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _inteiro(v) -> int:
    return int(v) if isinstance(v, int) and not isinstance(v, bool) and v > 0 else 0


def ler(cfg, desde=None) -> dict | None:
    """Pergunta à plataforma, pela ponte, os avisos depois de `desde`. → {"seq", "avisos"} ou None (ponte desligada,
    plataforma fora, resposta sem a marca da leitura)."""
    from . import ponte
    url, token = cfg.get("NEXUS_PLATAFORMA_URL"), cfg.get("NEXUS_PLATAFORMA_TOKEN")
    if not url or not token:
        return None
    q = [("desde", str(int(desde)))] if desde is not None else []
    r = ponte.enviar(**ponte.montar_pedido(url, token, "GET", "/api/sala/avisos", q, None, None))
    ok = {str(k).lower(): v for k, v in r.headers.items()}.get("x-nexus-leitura-ok") == "1"
    if r.status_code != 200 or not ok:
        return None
    d = r.json()
    if not isinstance(d, dict) or not d.get("ok"):
        return None
    return {"seq": int(d.get("seq") or 0), "avisos": [x for x in (_limpo(a) for a in d.get("avisos") or []) if x]}


def _atualizar(cfg, leitor) -> None:
    with _TRAVA:
        desde = _COPIA["seq"]
    d, falhou = None, False
    try:
        d = leitor(cfg, desde)
        falhou = d is None
    except Exception:            # noqa: BLE001 — a plataforma fora não é erro do sino
        falhou = True
    with _TRAVA:
        if not falhou:
            if desde is not None and d["seq"] < desde:
                avisos = d["avisos"]             # a plataforma recomeçou a conta (arquivo novo): vale o que ela tem
            else:
                ids = {a["id"] for a in _COPIA["avisos"]}
                avisos = _COPIA["avisos"] + [a for a in d["avisos"] if a["id"] not in ids]
            _COPIA.update(seq=d["seq"], avisos=avisos[-GUARDA:])
        _COPIA.update(t=time.monotonic(), falhou=falhou)
        _EM_CURSO[0] = False


def copia(cfg, leitor=None, em_fundo=True) -> dict | None:
    """{"seq", "avisos"} SEM esperar a plataforma: a cópia que houver; vencida, a leitura começa por trás. None = nunca
    leu (logo depois de subir). `em_fundo=False` (os testes) lê na hora."""
    leitor = leitor or ler
    agora = time.monotonic()
    with _TRAVA:
        prazo = ESPERA_FALHA_S if _COPIA["falhou"] else VALIDADE_S
        dispara = (_COPIA["seq"] is None or agora - _COPIA["t"] > prazo) and not _EM_CURSO[0]
        if dispara:
            _EM_CURSO[0] = True
    if dispara:
        if em_fundo:
            threading.Thread(target=_atualizar, args=(dict(cfg), leitor), daemon=True).start()
        else:
            _atualizar(cfg, leitor)
    with _TRAVA:
        if _COPIA["seq"] is None:
            return None
        return {"seq": _COPIA["seq"], "avisos": list(_COPIA["avisos"])}


# ── até onde cada pessoa viu ───────────────────────────────────────────────────────────────────────────────────
def _pessoa(email) -> str:
    e = str(email or "").strip().lower()
    return e if "@" in e and not e.endswith(".invalid") and len(e) <= 254 else ""


def _arquivo(cfg) -> Path | None:
    from ..cadastro.ligacoes import pasta_dados
    try:
        return pasta_dados(cfg) / "performance" / "sala_avisos_lidos.json"
    except RuntimeError:                       # teste sem pasta própria: não grava
        return None


def _lidos(cfg) -> tuple:
    """(arquivo, {e-mail: {"ate", "em"}}), da memória (um processo só: o waitress) ou do disco na 1ª vez."""
    arq = _arquivo(cfg)
    if _LIDOS["d"] is None or _LIDOS["arq"] != arq:
        d = {}
        if arq is not None:
            try:
                d = json.loads(arq.read_text(encoding="utf-8"))
            except FileNotFoundError:
                d = {}
            except (OSError, ValueError):
                d = {}                          # arquivo estragado: recomeça do mais novo para todos (nada se perde)
        _LIDOS.update(arq=arq, d=d if isinstance(d, dict) else {})
    return arq, _LIDOS["d"]


def _gravar(arq, d) -> None:
    if arq is None:
        return
    arq.parent.mkdir(parents=True, exist_ok=True)
    tmp = arq.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, arq)


def visto_ate(cfg, email, seq: int) -> int:
    """Até que aviso a pessoa já viu. A 1ª vez começa do mais novo (e grava); passou do `seq` (a plataforma recomeçou a
    conta), volta para ele."""
    p = _pessoa(email)
    with _TRAVA_LIDOS:
        arq, d = _lidos(cfg)
        v = d.get(p)
        if not isinstance(v, dict):
            d[p] = {"ate": seq, "em": datetime.now().strftime("%Y-%m-%d %H:%M")}
            try:
                _gravar(arq, d)
            except OSError:
                pass                            # sem disco, vale na memória até reiniciar
            return seq
        return min(int(v.get("ate") or 0), seq)


def marcar(cfg, email, ate) -> int | None:
    """O sino abriu: a pessoa viu até `ate` (nunca volta para trás, nem passa do mais novo da cópia). → o novo "até"."""
    p = _pessoa(email)
    c = copia(cfg)
    if not p or c is None:
        return None
    ate = min(int(ate), c["seq"])
    with _TRAVA_LIDOS:
        arq, d = _lidos(cfg)
        velho = int((d.get(p) or {}).get("ate") or 0) if isinstance(d.get(p), dict) else 0
        if ate > velho or p not in d:
            d[p] = {"ate": max(ate, velho), "em": datetime.now().strftime("%Y-%m-%d %H:%M")}
            _gravar(arq, d)
        return int(d[p]["ate"])


# ── as frases ──────────────────────────────────────────────────────────────────────────────────────────────────
def _curta(nomes, teto=LISTA_CURTA) -> str:
    nomes = list(nomes)
    if len(nomes) <= teto:
        return ", ".join(nomes[:-1]) + (" e " if len(nomes) > 1 else "") + nomes[-1] if nomes else ""
    return ", ".join(nomes[:teto]) + f" e mais {len(nomes) - teto}"


def partes(a) -> tuple[list, str]:
    """([(o que aconteceu, tom)], quais): a 2ª e a 3ª linha do aviso. Tracker em amarelo e string em vermelho (as cores
    da Sala para tracker e para "sem corrente"); a volta em verde. A fonte que deixou de listar a usina sai em amarelo:
    pede que alguém olhe a fonte, e a usina segue na Sala como sem comunicação."""
    if a["tipo"] == "fonte":
        us = a.get("usinas") or [a["usina"]]
        if len(us) == 1:
            return [((a.get("fonte") or "A fonte") + " deixou de listar esta usina", "alerta")], ""
        return [(f"Deixou de listar {len(us)} usinas", "alerta")], _curta(us)
    if a["tipo"] == "temperatura":              # em vermelho: é o alarme que o Levi pediu, a 50 °C
        t, out = a.get("temp") or {}, []
        if t.get("c") is not None:
            quem = t.get("inv") or "Inversor"
            out.append((f"{quem} a {t['c']:.0f} °C" + (f" · {t['n']} inversores em 50 °C ou mais" if t.get("n", 0) > 1 else ""),
                        "critico"))
        if t.get("mod") is not None:
            out.append((f"Módulo a {t['mod']:.0f} °C", "critico"))
        return out or [("Temperatura em 50 °C ou mais", "critico")], ""
    voltou = a["tipo"] == "voltou"
    out, quais = [], []
    t = a["trackers"]
    if t:
        n, v, f = len(t), a.get("volta"), a.get("frota")
        if voltou:
            hora = "" if not v else f" a andar às {v[1]}" if v[0] == v[1] else f" a andar entre {v[0]} e {v[1]}"
            out.append(((f"{t[0]} voltou" if n == 1 else f"{n} trackers voltaram") + hora, "ok"))
        elif f:
            out.append((f"Frota parada: {f[0]} de {f[1]} trackers", "alerta"))
        else:
            out.append((f"{t[0]} parou" if n == 1 else f"{n} trackers pararam", "alerta"))
        if n > 1 and not f:
            quais.append(_curta(t))
    ss = a["strings"]
    ns = sum(len(x["strings"]) for x in ss)
    if ns:
        um = ss[0]["strings"][0] if ns == 1 else ""
        if len(ss) == 1:
            onde = " · " + ss[0]["inversor"] if ss[0]["inversor"] else ""
            if voltou:
                out.append(((f"String {um} voltou" if ns == 1 else f"{ns} strings voltaram") + onde, "ok"))
            else:
                out.append(((f"String {um} sem corrente" if ns == 1 else f"{ns} strings sem corrente") + onde, "critico"))
            if ns > 1:
                quais.append("Strings " + _curta(ss[0]["strings"]))
        else:
            em = f" em {len(ss)} inversores"
            out.append(((f"{ns} strings voltaram" if voltou else f"{ns} strings sem corrente") + em, "ok" if voltou else "critico"))
            quais.append("; ".join(f"{x['inversor']}: {_curta(x['strings'], 3)}" for x in ss[:3])
                         + (f"; e mais {len(ss) - 3} inversores" if len(ss) > 3 else ""))
    r = a.get("rec")
    if r and not voltou:
        quais.append(f"Recorrente: parou em {r['dias']} dias do mês" if r["n"] == len(t) + ns
                     else f"{r['n']} recorrente{'s' if r['n'] > 1 else ''}, até {r['dias']} dias com parada no mês")
    return out, " · ".join(quais)


def _hora(a, hoje) -> str:
    if a["tipo"] == "voltou" and a.get("volta") and a["em"][:10] == hoje:
        return a["volta"][1]                    # a hora em que voltou, não a em que parou
    ini = a["inicio"] or a["em"]
    return ini[11:16] if ini[:10] == hoje else (f"{ini[8:10]}/{ini[5:7]} {ini[11:16]}" if len(ini) >= 16 else ini)


def item(a, hoje=None) -> dict:
    """O aviso pronto para o sino e o pop-up: {id, tipo, usina, hora, partes, quais, link}."""
    hoje = hoje or datetime.now().strftime("%Y-%m-%d")
    p, q = partes(a)
    if a["tipo"] == "fonte":                    # várias usinas: o título é a fonte e o link, a Sala; uma: a Sala nela
        us = a.get("usinas") or [a["usina"]]
        varias = len(us) > 1
        return {"id": a["id"], "tipo": "fonte", "usina": (a.get("fonte") or us[0]) if varias else us[0],
                "hora": _hora(a, hoje), "partes": p, "quais": q, "link": _link_sala({} if varias else {"usina": us[0]})}
    ns = sum(len(x["strings"]) for x in a["strings"])
    if a["tipo"] == "temperatura":              # o inversor citado na aba Strings; só o módulo, a aba ETM
        return {"id": a["id"], "tipo": a["tipo"], "usina": a["usina"], "hora": _hora(a, hoje), "partes": p, "quais": q,
                "link": _link_sala({"usina": a["usina"], "inv": a["inv"], "aba": "str" if a["inv"] else "etm"})}
    return {"id": a["id"], "tipo": a["tipo"], "usina": a["usina"], "hora": _hora(a, hoje), "partes": p, "quais": q,
            "link": _link_sala({"usina": a["usina"], "strings": ns, "inv": a["inv"], "trk": a["trk"]})}


# ── o que o sino e o pop-up pedem ──────────────────────────────────────────────────────────────────────────────
def recebe(acesso) -> bool:
    """O sino e o pop-up do tempo real são do setor Performance (17/12/2026, Levi: "essas notificações da performance
    estão aparecendo para todo mundo. Tem que aparecer [...] só para quem for do setor de performance"). Antes bastava ter
    a tela da Sala de controle, que outros setores também têm, e o administrador de qualquer setor recebia. Vale o setor da
    pessoa em Base > Acessos (`setor_telas.acesso()["setor"]`, que o administrador também tem); sem setor, não recebe."""
    from ..cadastro import setor_ids as SID
    return ((acesso or {}).get("setor") or {}).get("id") == SID.PERFORMANCE


def do_sino(cfg, email, leitor=None, em_fundo=True) -> dict | None:
    """Os avisos que a pessoa ainda não viu, do mais novo ao mais antigo: {"n", "itens" (até NO_SINO), "seq"}. None = sem
    pessoa ou sem cópia."""
    if not _pessoa(email):
        return None
    c = copia(cfg, leitor, em_fundo)
    if c is None:
        return None
    visto = visto_ate(cfg, email, c["seq"])
    novos = [a for a in c["avisos"] if a["id"] > visto]
    return {"n": len(novos), "itens": [item(a) for a in reversed(novos)][:NO_SINO], "seq": c["seq"]}


def do_popup(cfg, email, desde=None, leitor=None, em_fundo=True) -> dict | None:
    """O pop-up: os avisos de PAROU e de TEMPERATURA (17/12/2026) depois de `desde` (o último que este navegador já
    mostrou) que a pessoa ainda não viu no sino; a volta fica só no sino (escolha do Levi). {"seq", "n_sino", "avisos"}
    (do mais antigo ao mais novo)."""
    if not _pessoa(email):
        return None
    c = copia(cfg, leitor, em_fundo)
    if c is None:
        return None
    visto = visto_ate(cfg, email, c["seq"])
    corte = max(visto, desde if desde is not None else c["seq"])
    novos = [a for a in c["avisos"] if a["id"] > visto]
    return {"seq": c["seq"], "n_sino": len(novos),
            "avisos": [item(a) for a in novos if a["id"] > corte and a["tipo"] in NO_POPUP_TIPOS][-NO_POPUP:]}
