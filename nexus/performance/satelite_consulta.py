"""Consulta de satélite por usina e período (02/12/2026): Performance › ETMs › Satélite.

Levi, 02/12/2026: "quero que seja possível também visualizar dados de satélite de usinas específicas. Então, todas as
usinas que tiverem latitude, longitude, seja possível ver o dado de ETM desse dia, se tiver [...] a gente vai colocar lá
o período, escolher a usina e já vai puxar automaticamente". E, perguntado: o SERVIDOR busca na hora (a chave em Base ›
Chaves) e o histórico começa em 01/10/2026.

As três colunas de um dia, todas em kWh/m²:
- **SARAH-3** (EUMETSAT CM SAF, pelo Open-Meteo): horário, média da hora ANTERIOR (W/m²); o dia é a soma ÷ 1000. Só vale o
  dia publicado INTEIRO (o último dado da série é das 20h locais daquele dia ou depois: em 02/12/2026 às 11:36 o último era
  30/11 18:00). Hora que falta entre duas vizinhas = a média delas; buraco no meio do dia (8h-16h) sem vizinha = dia vazio.
  Sem a chave do plano comercial (`NEXUS_SATELITE_OPENMETEO_CHAVE`, Base › Chaves) vai pelo endereço grátis, que é só para
  uso não comercial (decisão de licença do Levi pendente desde 06/10/2026).
- **GOES-19 e LSA SAF** (17/12/2026, também pelo Open-Meteo, mesma conta do dia do SARAH-3): o Levi, com o link do
  Open-Meteo que veio da Thopen: "das medidas da ETM com o SARAH-3, GOES-19 e LSA. Comparativo com o POA, GHI e
  o veredito do que tem menos diferença". Dos 7 satélites do Open-Meteo só três cobrem o Brasil (`MODELOS_OM`): o
  SARAH-3 (Meteosat, fecha o dia 1 a 2 dias depois), o GOES-19 da NOAA (2 km, a cada 10 min, sobre as Américas; é o
  mesmo satélite do INPE, por outro processamento) e o LSA SAF da EUMETSAT (Meteosat, só em terra, 2 h de atraso). Os dois
  novos saem só no JSON da consulta (`goes`, `lsa`), para a comparação; a tabela da tela e a régua do preenchimento
  seguem com SARAH-3 e INPE até ele decidir.
- **INPE** (DSA/CPTEC, GOES-19, modelo GL): o binário diário `irradiancia_glb_media_diaria_bin` (medido em 02/12/2026):
  grade 1800 × 1800 de inteiros de 16 bits little-endian, a 1ª linha ao NORTE (lat 21,96) e a última ao sul (lat -50), a
  1ª coluna em lon -100, passo 0,04°. O valor é W/m² × 10 médio de 24 h (× 0,0024 = kWh/m²; bate com o NetCDF do mesmo dia
  em 100% dos pixels e com a ETM a 1% na mediana); 0 = sem dado. Pede-se SÓ os 2 bytes do pixel (Range: o servidor do INPE
  responde 206), e não os 6,2 MB do dia. Dia que o INPE não publicou = 404 (01/08, 13/08, 22/09, 21/10 e 22/10/2026).
- **ETM** (a medição da usina): o IPOA e o GHI das abas do BD que o de-para publicado (`cadastro_nexus · de_para`) liga à
  usina, lidos no banco. Na usina da lista do satélite no modo `ipoa` (a estação parada), o dia em que o IPOA é igual ao
  satélite foi PREENCHIDO pelo satélite: sai como "satélite", nunca como ETM.

A coordenada só sai do servidor no pedido ao satélite (2 casas no Open-Meteo, ~1 km; o pixel no INPE) e nunca vai à página
nem ao log, como no Clima e risco. Nada é gravado no banco: as leituras ficam em cópia na memória (e o INPE, que não muda
depois de publicado, também em disco, na pasta de dados).
"""
import json
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

INICIO = date(2026, 10, 1)                 # Levi, 02/12/2026: o histórico começa em 01/10/2026
OM_GRATIS = "https://satellite-api.open-meteo.com/v1/archive"
OM_PAGO = "https://customer-satellite-api.open-meteo.com/v1/archive"
INPE_BIN = ("https://ftp.cptec.inpe.br/goes/goes19/rad_solar/irradiancia_glb_media_diaria_bin/"
            "{a:04d}/{m:02d}/S11167031_{a:04d}{m:02d}{d:02d}0000.bin")
ESCALA_INPE = 0.0024
N, PASSO, LAT_SUL, LAT_NORTE, LON_OESTE = 1800, 0.04, -50.0, 21.96, -100.0
TAMANHO_INPE = N * N * 2
HORA_FECHA = 20                            # o dia do SARAH-3 vale publicado até as 20h locais
TTL_SARAH_S = 6 * 3600
# 5 s para conectar: sem a saída liberada no servidor (pedido à T.I.), a tela diz "fora" logo, sem esperar minutos
CONECTA_S = 5
_TRAVA = threading.Lock()
_SARAH: dict = {}
_INPE: dict = {}
_INPE_DISCO: dict = {"carregado": False}
log = logging.getLogger(__name__)


class ForaDoAr(RuntimeError):
    """A fonte não respondeu (sem saída do servidor, recusa, formato diferente): a tela diz qual e segue com as outras."""


def _sessao():
    import requests
    s = requests.Session()
    s.headers["User-Agent"] = "Nexus-GridCo/1.0 (consulta de satelite)"
    return s


def _num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f else None


# ── SARAH-3 ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def _chave_om(cfg) -> str:
    try:
        from ..auth import chaves
        return (chaves.valor("NEXUS_SATELITE_OPENMETEO_CHAVE", cfg) or "").strip()
    except Exception:      # noqa: BLE001 — sem a tela de chaves (teste), vale o .env
        return str(cfg.get("NEXUS_SATELITE_OPENMETEO_CHAVE") or "").strip()


def dia_de_horas(horas: list[tuple[int, float | None]]) -> float | None:
    """kWh/m² de um dia a partir de [(hora local, W/m² médio da hora anterior)]. Hora que falta entre duas que existem =
    a média delas; na borda (5h-7h, 17h-20h), metade da vizinha; buraco no meio do dia (8h-16h) sem vizinha = None."""
    v = dict(horas)
    if all(v.get(h) is None for h in range(9, 16)):
        return None
    tot = 0.0
    for h in range(5, 21):
        x = v.get(h)
        if x is None:
            a, b = v.get(h - 1), v.get(h + 1)
            if a is not None and b is not None:
                x = (a + b) / 2
            elif a is None and b is None and 8 <= h <= 16:
                return None
            else:
                x = (a or b or 0) / 2
        tot += max(0.0, x)
    return round(tot / 1000, 2)


# os satélites do Open-Meteo que cobrem o Brasil: a chave da consulta → (o `models` do pedido, o nome na mensagem). Os
# identificadores foram conferidos em 17/12/2026 com um ponto público de Brasília (a página de documentação deles não
# lista os valores): os três respondem no mesmo endereço e na mesma unidade.
MODELOS_OM = {"sarah": ("eumetsat_sarah3", "SARAH-3"), "goes": ("noaa_goes19", "GOES-19"),
              "lsa": ("eumetsat_lsa_saf_msg", "LSA SAF")}


def sarah(cfg, lat: float, lon: float, ini: date, fim: date, sessao=None) -> dict:
    """{"dias": {AAAA-MM-DD: kWh/m² | None}, "ultimo": "AAAA-MM-DDTHH:MM" | None}. ForaDoAr quando a fonte não responde."""
    return open_meteo(cfg, lat, lon, ini, fim, "sarah", sessao=sessao)


def open_meteo(cfg, lat: float, lon: float, ini: date, fim: date, fonte: str = "sarah", sessao=None) -> dict:
    """Um satélite do Open-Meteo (`fonte` em `MODELOS_OM`) no mesmo formato do SARAH-3: {"dias", "ultimo"}. A conta do dia
    é a mesma para os três (média da hora anterior em W/m², o dia só vale publicado inteiro)."""
    modelo, nome = MODELOS_OM[fonte]
    k = (round(lat, 2), round(lon, 2), ini.isoformat(), fim.isoformat())
    if fonte != "sarah":
        k = (fonte,) + k
    g = _SARAH.get(k)
    if g and time.time() - g["em"] < TTL_SARAH_S:
        return g["v"]
    chave = _chave_om(cfg)
    url = (cfg.get("NEXUS_SATELITE_OPENMETEO_URL") or (OM_PAGO if chave else OM_GRATIS))
    p = {"latitude": round(lat, 2), "longitude": round(lon, 2), "start_date": ini.isoformat(),
         "end_date": min(fim + timedelta(days=1), date.today()).isoformat(), "hourly": "shortwave_radiation",
         "models": modelo, "timezone": "auto"}
    if chave:
        p["apikey"] = chave
    s = sessao or _sessao()
    try:
        r = s.get(url, params=p, timeout=(CONECTA_S, 60))
    except Exception as e:      # noqa: BLE001 — sem saída do servidor, rede
        raise ForaDoAr(f"{nome} (Open-Meteo) sem resposta ({type(e).__name__})") from None
    if r.status_code != 200:
        raise ForaDoAr(f"{nome} (Open-Meteo) recusou: HTTP {r.status_code}")
    try:
        h = r.json()["hourly"]
        tempos, vals = h["time"], h["shortwave_radiation"]
        unid = (r.json().get("hourly_units") or {}).get("shortwave_radiation", "W/m²")
    except Exception:      # noqa: BLE001
        raise ForaDoAr(f"{nome} (Open-Meteo) mudou o formato da resposta") from None
    if unid not in ("W/m²", "W/m2"):
        raise ForaDoAr(f"{nome} (Open-Meteo) mandou outra unidade: {unid}")
    validos = [t for t, x in zip(tempos, vals) if x is not None]
    ultimo = max(validos) if validos else None
    por_dia: dict = {}
    for t, x in zip(tempos, vals):
        hora = int(t[11:13])
        # a hora 00:00 é a média de 23h-24h do dia ANTERIOR
        dia = (datetime.fromisoformat(t) - timedelta(minutes=1)).date().isoformat()
        por_dia.setdefault(dia, []).append((24 if hora == 0 else hora, _num(x)))
    dias = {}
    d = ini
    while d <= fim:
        ds = d.isoformat()
        fechado = bool(ultimo) and ultimo >= f"{ds}T{HORA_FECHA:02d}:00"
        dias[ds] = dia_de_horas(por_dia.get(ds, [])) if fechado else None
        d += timedelta(days=1)
    v = {"dias": dias, "ultimo": ultimo}
    _SARAH[k] = {"em": time.time(), "v": v}
    return v


# ── INPE ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def pixel(lat: float, lon: float) -> tuple[int, int] | None:
    """(linha, coluna) do binário do INPE, a 1ª linha ao norte. Fora da grade = None."""
    i = round((lat - LAT_SUL) / PASSO)
    j = round((lon - LON_OESTE) / PASSO)
    if not (0 <= i < N and 0 <= j < N):
        return None
    return N - 1 - i, j


def _disco(cfg) -> Path | None:
    base = cfg.get("NEXUS_DADOS")
    return Path(base) / "satelite" / "inpe_pixels.json" if base else None


def _carregar_disco(cfg) -> None:
    if _INPE_DISCO["carregado"]:
        return
    _INPE_DISCO["carregado"] = True
    p = _disco(cfg)
    if p and p.exists():
        try:
            for k, v in json.loads(p.read_text(encoding="utf-8")).items():
                _INPE[k] = v
        except Exception:      # noqa: BLE001 — cópia ilegível: lê de novo do INPE
            log.warning("satélite: a cópia do INPE em disco não abriu; relendo")


def _gravar_disco(cfg) -> None:
    p = _disco(cfg)
    if not p:
        return
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        # só o que não muda: o valor publicado e o 404 de dia velho (o de ontem ainda pode sair)
        fixos = {k: v for k, v in _INPE.items() if v.get("fixo")}
        tmp.write_text(json.dumps(fixos), encoding="utf-8")
        tmp.replace(p)
    except Exception:      # noqa: BLE001
        log.warning("satélite: não consegui guardar a cópia do INPE em disco")


def _um_dia_inpe(cfg, d: date, linha: int, col: int, sessao) -> dict:
    """{"v": kWh/m² | None, "motivo": "", "fixo": bool} de um dia, pelos 2 bytes do pixel."""
    url = (cfg.get("NEXUS_SATELITE_INPE_URL") or INPE_BIN).format(a=d.year, m=d.month, d=d.day)
    off = (linha * N + col) * 2
    try:
        r = sessao.get(url, headers={"Range": f"bytes={off}-{off + 1}"}, timeout=(CONECTA_S, 30))
    except Exception as e:      # noqa: BLE001
        raise ForaDoAr(f"INPE sem resposta ({type(e).__name__})") from None
    velho = (date.today() - d).days > 3
    if r.status_code == 404:
        return {"v": None, "motivo": "não publicado pelo INPE", "fixo": velho}
    if r.status_code == 200 and len(r.content) == TAMANHO_INPE:      # servidor que ignora o Range: o arquivo inteiro
        b = r.content[off:off + 2]
    elif r.status_code == 206 and len(r.content) == 2:
        b = r.content
    else:
        raise ForaDoAr(f"INPE respondeu fora do formato (HTTP {r.status_code}, {len(r.content)} bytes)")
    bruto = int.from_bytes(b, "little", signed=True)
    if bruto <= 0:
        return {"v": None, "motivo": "sem dado no pixel", "fixo": True}
    return {"v": round(bruto * ESCALA_INPE, 2), "motivo": "", "fixo": True}


def inpe(cfg, lat: float, lon: float, ini: date, fim: date, sessao=None) -> dict:
    """{AAAA-MM-DD: {"v", "motivo"}} do período (o dia de hoje nunca: o INPE publica às ~03h do dia seguinte)."""
    px = pixel(lat, lon)
    if px is None:
        raise ForaDoAr("a usina está fora da grade do INPE")
    _carregar_disco(cfg)
    dias = []
    d = ini
    while d <= min(fim, date.today() - timedelta(days=1)):
        dias.append(d)
        d += timedelta(days=1)
    falta = [x for x in dias if f"{x.isoformat()}|{px[0]}|{px[1]}" not in _INPE]
    if falta:
        s = sessao or _sessao()
        # o 1º dia sozinho: se o INPE não responde, para aqui (e não 8 pedidos de cada vez esperando o tempo limite)
        res = [(falta[0], _um_dia_inpe(cfg, falta[0], px[0], px[1], s))]
        if len(falta) > 1:
            with ThreadPoolExecutor(max_workers=8) as ex:
                res += list(ex.map(lambda x: (x, _um_dia_inpe(cfg, x, px[0], px[1], s)), falta[1:]))
        with _TRAVA:
            for x, v in res:
                _INPE[f"{x.isoformat()}|{px[0]}|{px[1]}"] = v
            _gravar_disco(cfg)
    return {x.isoformat(): {k: v for k, v in _INPE[f"{x.isoformat()}|{px[0]}|{px[1]}"].items() if k != "fixo"}
            for x in dias}


# ── ETM (a medição da usina, no banco) ─────────────────────────────────────────────────────────────────────────────────
def abas_da_usina(de_para: list[dict], usina_id: int) -> list[tuple[str, str]]:
    """[(bd, aba)] que o de-para publicado liga a esta usina (e só a ela)."""
    from ..dados.geracao import SISTEMA_ABA
    por_sistema = {v: k for k, v in SISTEMA_ABA.items()}
    out = []
    for d in de_para or ():
        bd = por_sistema.get(" ".join(str(d.get("sistema") or "").split()))
        try:
            uid = int(float(d.get("usina_id")))
        except (TypeError, ValueError):
            continue
        aba = " ".join(str(d.get("chave_externa") or "").split())
        if bd and aba and uid == usina_id and (bd, aba) not in out:
            # aba ligada a 2+ usinas não vale (o geracao.usina_da_aba também a recusa)
            outras = {int(float(x.get("usina_id"))) for x in de_para if " ".join(str(x.get("chave_externa") or "").split()) == aba
                      and por_sistema.get(" ".join(str(x.get("sistema") or "").split())) == bd
                      and _num(x.get("usina_id"))}
            if outras == {usina_id}:
                out.append((bd, aba))
    return out


def etm(base: str, sessao, de_para: list[dict], usina_id: int, ini: date, fim: date) -> dict:
    """{"abas": [(bd, aba)], "dias": {AAAA-MM-DD: {"ipoa", "ghi"}}}: a medição das abas da usina (a 1ª aba com o dado
    vence; IPOA e GHI crus, nunca o IPOA DEF, que pode ser satélite)."""
    abas = abas_da_usina(de_para, usina_id)
    if not abas:
        return {"abas": [], "dias": {}}
    folhas = {(s.get("workbook_key"), s.get("sheet_name")): s["id"] for s in sessao.get(f"{base}/api/sheets", timeout=60).json()}
    dias: dict = {}
    for bd, aba in abas:
        sid = folhas.get((bd, aba))
        if not sid:
            continue
        off = 0
        while True:
            r = sessao.get(f"{base}/api/sheets/{sid}/rows", params={"limit": 1000, "offset": off}, timeout=120)
            r.raise_for_status()
            rows = r.json().get("rows") or []
            for x in rows:
                v = dict(zip(x.get("headers") or [], x.get("values") or []))
                ds = str(v.get("Data") or "")[:10]
                if not ds or not (ini.isoformat() <= ds <= fim.isoformat()):
                    continue
                # as abas do BD_Performance guardam o POA medido em "IPOA (kWh/m²) ETM" (17/12/2026: as 10 usinas da
                # Athon saíam sem IPOA na consulta). É o medido, como o "IPOA (kWh/m²)" das outras pastas; o DEF segue fora.
                ip = _num(v.get("IPOA (kWh/m²)")) or _num(v.get("IPOA (kWh/m²) ETM"))
                gh = _num(v.get("GHI (kWh/m²)"))
                m = dias.setdefault(ds, {"ipoa": None, "ghi": None})
                if m["ipoa"] is None and ip and ip > 0:
                    m["ipoa"] = round(ip, 2)
                if m["ghi"] is None and gh and gh > 0:
                    m["ghi"] = round(gh, 2)
            if len(rows) < 1000:
                break
            off += 1000
    return {"abas": abas, "dias": dias}


# ── a consulta inteira ────────────────────────────────────────────────────────────────────────────────────────────────
def periodo(ini_txt: str, fim_txt: str, hoje: date | None = None) -> tuple[date, date]:
    """O período pedido, conferido: de 01/10/2026 (o início do histórico) até ontem. ValueError com o motivo."""
    hoje = hoje or date.today()
    try:
        ini, fim = date.fromisoformat(str(ini_txt)), date.fromisoformat(str(fim_txt))
    except ValueError:
        raise ValueError("Escolha o período pelo calendário (de e até).") from None
    if ini > fim:
        raise ValueError("O início do período vem depois do fim.")
    if ini < INICIO:
        raise ValueError(f"O histórico de satélite começa em {INICIO.strftime('%d/%m/%Y')}.")
    if fim >= hoje:
        raise ValueError("O fim do período tem de ser até ontem: o satélite do dia só sai depois que o dia acaba.")
    return ini, fim


def montar(dias_sarah: dict, dias_inpe: dict, medida: dict, preenchido_desde: str | None, ini: date, fim: date,
           extras: dict | None = None) -> list[dict]:
    """As linhas da tabela, uma por dia: SARAH-3, INPE, a ETM (GHI e IPOA) e a diferença do SARAH-3 para o GHI da ETM.
    `preenchido_desde`: na usina com a estação parada (modo `ipoa` da lista), o IPOA igual ao satélite a partir dessa data
    foi preenchido pelo satélite e sai como tal. `extras`: {chave: {dia: kWh/m²}} dos outros satélites (GOES-19, LSA SAF),
    que entram como colunas a mais e não mexem na régua do preenchimento."""
    out = []
    d = ini
    while d <= fim:
        ds = d.isoformat()
        s = dias_sarah.get(ds)
        i = (dias_inpe.get(ds) or {}).get("v")
        m = medida.get(ds) or {}
        ip, gh = m.get("ipoa"), m.get("ghi")
        preenchido = bool(preenchido_desde and ds >= preenchido_desde and ip is not None and ip in (s, i))
        if preenchido:
            ip = None
        out.append({"dia": ds, "sarah": s, "inpe": i, "inpe_motivo": (dias_inpe.get(ds) or {}).get("motivo", ""),
                    "etm_ghi": gh, "etm_ipoa": ip, "preenchido_por_satelite": preenchido,
                    "dif_sarah_ghi": round(s / gh - 1, 4) if s and gh else None})
        for chave, dias in (extras or {}).items():
            out[-1][chave] = dias.get(ds)
        d += timedelta(days=1)
    return out


def resumo(linhas: list[dict]) -> dict:
    """Quantos dias cada fonte tem, o total do período e, nos dias com os dois, o SARAH-3 contra o GHI da ETM."""
    def soma(k):
        v = [x.get(k) for x in linhas if x.get(k) is not None]
        return {"dias": len(v), "total": round(sum(v), 1) if v else None}
    par = [(x["sarah"], x["etm_ghi"]) for x in linhas if x["sarah"] and x["etm_ghi"]]
    out = {"sarah": soma("sarah"), "inpe": soma("inpe"), "etm_ghi": soma("etm_ghi"), "etm_ipoa": soma("etm_ipoa"),
            "dias": len(linhas), "preenchidos": sum(1 for x in linhas if x["preenchido_por_satelite"]),
            "sarah_x_etm": round(sum(a for a, _ in par) / sum(b for _, b in par) - 1, 4) if par else None,
            "dias_sarah_x_etm": len(par)}
    # GOES-19 e LSA SAF (17/12/2026), só quando a consulta os trouxe (as linhas têm a chave)
    for k in ("goes", "lsa"):
        if linhas and k in linhas[0]:
            out[k] = soma(k)
    return out
