"""As regras da OS da zeladoria pelo link do terceiro (06/12/2026; reunião "Zeladoria - Nexus" de 25/11/2026; desenho em
`docs/superpowers/specs/2026-12-06-osg-zeladoria-design.md`).

Módulo puro: recebe as linhas já lidas (Radar, SSO, eventos) e o relógio, e devolve a decisão. Quem lê o banco e grava é
`osg_rotas.py` (o link) e as telas da torre Zeladoria. As regras da reunião:
- APR no dia, antes de tudo; retroativa não faz sentido, a não ser liberada pela Grid (o celular sem bateria);
- RDO ao fechar o dia, com data até 7 dias para trás, só depois da APR daquele dia;
- o dia sem atividade é justificado; o fechamento da OS não trava;
- dia útil é de segunda a sexta, menos os feriados nacionais (o sábado sem nada fica cinza, não vermelho).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import io
import json
import re
import unicodedata
from datetime import date, datetime, timedelta, timezone

from ..contratos.calendario import feriados

BRT = timezone(timedelta(hours=-3))
JANELA_DIAS = 7                   # o RDO e a justificativa: até 7 dias para trás (a reunião: "pode ter data retroativa")
TETO_APR = timedelta(hours=36)    # a APR aberta sem sinal na usina e enviada depois (decisão do desenho)
FOLGA_RELOGIO = timedelta(minutes=5)
TEXTO_MAX = 300                   # o que vai à nota da OS, por trecho
# O 1º dia útil do link da OS (o lançamento). Dia vazio antes dele não cobra ninguém: a prova de 06/12/2026 no Radar real
# deu 96 das 131 OS abertas vermelhas por dias em que o link ainda não existia. Se a subida atrasar, mude a data.
COBRA_DESDE = date(2026, 12, 7)
# O período da OS vai no máximo até hoje e no máximo PERIODO_MAX_DIAS para trás (revisão final de 06/12/2026): uma APR do
# site com data 1900 ou 9999 (POST anônimo, ou 2027 digitado no lugar de 2026) montava dezenas de milhares de dias por OS
# a cada abertura do mural, e 9999 dava OverflowError. A APR não se apaga (só cresce): o limite fica na conta.
PERIODO_MAX_DIAS = 400

MOTIVOS = {"chuva": "Chuva", "folga": "Folga", "imprevisto": "Acidente ou imprevisto no trajeto",
           "aguardando_grid": "Aguardando liberação da Grid Co.", "outro": "Outro"}


# ── o link ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def so_digitos(v) -> str:
    return re.sub(r"\D", "", str(v or ""))


_SERVICO = re.compile(r"^[Ss](\d{1,9})$")


def chave_os(v) -> str:
    """A chave de um trabalho no link e nos registros: o nº da OS do Fracttal só com dígitos, ou "S<n>" do serviço da
    zeladoria (07/12/2026, Levi: "a zeladoria criaria um OS fora do fractal ... ao ele finalizar, que viraria um OS"). O
    serviço tem a letra para nunca casar com uma OS de mesmo número nem com o número que o site digita."""
    t = str(v or "").strip()
    m = _SERVICO.match(t)
    return f"S{int(m.group(1))}" if m else so_digitos(t)


def eh_servico(v) -> bool:
    return chave_os(v).startswith("S")


def selo(chave: str, numero: str) -> str:
    """O selo do link da OS: nada guardado; outro número com o mesmo selo não abre."""
    d = hmac.new(str(chave).encode(), ("osg:" + str(numero)).encode(), hashlib.sha256).digest()
    return base64.b32encode(d).decode().lower()[:10]


def selo_confere(chave: str, numero: str, s: str) -> bool:
    if not chave_os(numero) or chave_os(numero) != str(numero):
        return False
    return hmac.compare_digest(selo(chave, numero), str(s or "").strip().lower())


def _data(v) -> date | None:
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return (v.astimezone(BRT) if v.tzinfo else v).date()
    if isinstance(v, date):
        return v
    s = str(v).strip()
    if len(s) > 10 and ("T" in s or " " in s):
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
            return (d.astimezone(BRT) if d.tzinfo else d).date()
        except ValueError:
            pass
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        return None


def _instante(v) -> datetime | None:
    if not v:
        return None
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=BRT)
    try:
        d = datetime.fromisoformat(str(v).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=BRT)


def _json(v):
    if isinstance(v, str):
        try:
            return json.loads(v)
        except ValueError:
            return None
    return v


def os_do_radar(abas_radar: dict, numero: str) -> dict | None:
    """A OS do Radar (`ordens_servico`) pelo nº do Fracttal; a excluída não existe para o link."""
    n = so_digitos(numero)
    if not n:
        return None
    return next((o for o in oss_do_radar(abas_radar) if o["numero"] == n), None)


def oss_do_radar(abas_radar: dict) -> list[dict]:
    """Todas as OS do Radar com número do Fracttal, menos as excluídas (a tela OS em campo e o mural)."""
    out = []
    for r in (abas_radar or {}).get("ordens_servico") or []:
        n = so_digitos(r.get("numero"))
        if r.get("excluido") or not n:
            continue
        f = _json(r.get("fracttal")) or {}
        status = str(r.get("status") or "aberta")
        out.append({"numero": n, "id": r.get("id"), "usina": str(r.get("usina_texto") or ""),
                    "usina_id": r.get("usina_id"), "servico": str(r.get("servico") or ""),
                    "empresa": str(r.get("fornecedor_texto") or ""), "data": _data(r.get("data")),
                    "data_fracttal": _data(f.get("data_marcada") if isinstance(f, dict) else None),
                    "concluida_em": _data(r.get("concluida_em")), "status": status,
                    "aberta": status not in ("concluida", "cancelada"), "tipo": "os", "rotulo": f"OS {n}",
                    "fornecedor_id": None})
    for o in out:
        o["na_tela"] = o["aberta"]
    return out


def trabalho(abas_radar: dict, abas_sso: dict | None, numero) -> dict | None:
    """A OS do Radar ou o serviço da zeladoria (`servicos.py`) pela chave do link, no mesmo formato. `aberta`: recebe
    envios do terceiro; `na_tela`: aparece nas telas da zeladoria (o serviço finalizado espera a revisão)."""
    if eh_servico(numero):
        from . import servicos
        return servicos.do_codigo(abas_sso, chave_os(numero))
    return os_do_radar(abas_radar, numero)


def trabalhos(abas_radar: dict, abas_sso: dict | None) -> list[dict]:
    """Os serviços da zeladoria (os novos, sem OS antes) e as OS do Radar (as antigas, com número do Fracttal)."""
    from . import servicos
    return servicos.todos(abas_sso) + oss_do_radar(abas_radar)


def _sem_acento(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(c) != "Mn").lower()


def chave_empresa(t) -> str:
    """O nome da empresa para casar o Radar com o Radar e com o que o terceiro digitou: sem acento, caixa, espaço nem
    pontuação ("EMPRESA Y" é "Empresa Y", "Empresa-Y" também). A OS do Radar guarda o fornecedor como texto
    (`fornecedor_texto`), não pelo id: é por aqui que a conta da empresa acha as OS dela."""
    return "".join(c for c in _sem_acento(t) if c.isalnum())


def servico_epi(texto: str) -> str | None:
    """O serviço do Radar é texto livre; o EPI só tem três listas (a mesma casa do App de Campo)."""
    t = _sem_acento(texto)
    if "rocag" in t or "supress" in t:
        return "rocagem"
    if "poda" in t:
        return "poda_quimica"
    if "limpeza" in t or "lavagem" in t:
        return "limpeza_modulos"
    return None


_LIGACOES = frozenset({"da", "de", "do", "das", "dos", "e"})


def _partes_do_nome(t) -> frozenset:
    return frozenset(x for x in _sem_acento(t).split() if x not in _LIGACOES)


def nomes_aprovados(abas_sso: dict) -> list[frozenset]:
    """As partes do nome de cada presença aprovada (a integração de segurança feita e aprovada)."""
    return [_partes_do_nome(p.get("nome_completo")) for p in (abas_sso or {}).get("iv_presencas") or []
            if p.get("status_aprovacao") == "aprovado" and p.get("nome_completo")]


def tem_integracao(nome, aprovados: list) -> bool:
    """O nome escrito na APR ou no EPI casa com uma presença aprovada: todas as partes dele (pelo menos duas) estão no
    nome aprovado, sem acento, caixa nem "da/de/do" ("Fúlano Ciclano" casa com "Fúlano de Ciclano Beltrano"). Na APR pelo link,
    desde 07/12/2026, quem não casa não assina ("Pro cara fazer a APR ele tem que fazer a integração"); no EPI e no
    que vem pelo site, não trava, e o nome aparece em vermelho no mural."""
    partes = _partes_do_nome(nome)
    return len(partes) >= 2 and any(partes <= a for a in aprovados)


# ── o que se aceita ─────────────────────────────────────────────────────────────────────────────────────────────────
def apr_recusa(data_apr: date, aberta_em: datetime | None, agora: datetime, liberadas: set, *,
               o_que: str = "A APR") -> str | None:
    """None aceita. A APR é do dia do aparelho em que foi aberta; o servidor aceita até 36 h depois (a usina sem sinal) e
    nunca data futura. O dia anterior só com a liberação da Grid (uma vez; quem chama tira a já usada). O EPI usa a mesma
    regra do dia (`o_que`), sem a liberação."""
    e_apr = o_que == "A APR"
    agora = _instante(agora)
    aberta = _instante(aberta_em)
    if aberta is None:
        return f"{o_que} veio sem a hora em que foi aberto. Abra o formulário de novo pelo link."
    if aberta > agora + FOLGA_RELOGIO:
        return "A hora do celular está adiante da hora certa. Acerte a hora do celular e envie de novo."
    if data_apr > agora.astimezone(BRT).date():
        return f"{o_que} não pode ter data futura."
    if data_apr in (liberadas or set()):
        return None
    if aberta.astimezone(BRT).date() != data_apr:
        if not e_apr:
            return f"{o_que} é do dia em que é feito: abra o formulário de novo, no dia."
        return ("A APR é do dia em que é feita: não dá para fazer a APR de outro dia. Se o celular ficou sem bateria, "
                "peça à Grid Co. a liberação deste dia.")
    if agora - aberta > TETO_APR:
        if not e_apr:
            return f"{o_que} foi aberto há mais de 36 horas e não foi enviado: abra o formulário de novo."
        return "Esta APR foi aberta há mais de 36 horas e não foi enviada. Peça à Grid Co. a liberação deste dia."
    return None


def _janela(data: date, hoje: date, o_que: str) -> str | None:
    if data > hoje:
        return f"{o_que} não pode ter data futura."
    if (hoje - data).days > JANELA_DIAS:
        return f"{o_que} pode ser de até {JANELA_DIAS} dias atrás."
    return None


def rdo_recusa(data: date, hoje: date, dias_apr: set, dias_rdo: set) -> str | None:
    r = _janela(data, hoje, "O RDO")
    if r:
        return r
    if data in (dias_rdo or set()):
        return "Este dia já tem RDO."
    if data not in (dias_apr or set()):
        return "O RDO de um dia só abre depois da APR daquele dia."
    return None


def justificativa_recusa(data: date, hoje: date, dias_apr: set, dias_justificados: set) -> str | None:
    r = _janela(data, hoje, "A justificativa")
    if r:
        return r
    if data in (dias_justificados or set()):
        return "Este dia já foi justificado."
    if data in (dias_apr or set()):
        return "Este dia tem APR: houve trabalho. Preencha o RDO do dia."
    return None


def registros(abas_sso: dict, numero: str) -> dict:
    """As linhas de uma OS nas abas do SSO (pelo `os_link` e, sem ele, pelo número digitado no site) e os dias que as
    regras pedem. `liberadas`: as liberações de APR de dia anterior ainda não usadas (vale uma vez)."""
    from .tabelas import ABA_OSG
    n = chave_os(numero)
    abas = abas_sso or {}

    def da(aba):
        return [l for l in abas.get(aba) or [] if _da_os(l, n)[0]]
    apr, rdo, epi = da("apr_submissoes"), da("diario_registros"), da("epi_submissoes")
    eventos = [e for e in abas.get(ABA_OSG) or [] if n and chave_os(e.get("os_link")) == n]
    dias_apr = {d for d in (_data(l.get("data_liberacao")) for l in apr) if d}
    return {"apr": apr, "rdo": rdo, "epi": epi, "eventos": eventos, "dias_apr": dias_apr,
            "dias_rdo": {d for d in (_data(l.get("data")) for l in rdo) if d},
            "dias_justificados": {d for d in (_data(e.get("data")) for e in eventos if e.get("evento") == "justificativa")
                                  if d},
            "liberadas": {d for d in (_data(e.get("data")) for e in eventos if e.get("evento") == "excecao_apr")
                          if d} - dias_apr}


# ── os dias da OS ───────────────────────────────────────────────────────────────────────────────────────────────────
def _da_os(linha: dict, n: str) -> tuple[bool, bool]:
    """(é desta OS, veio pelo site). O link grava `os_link`; o site, só o número digitado (casado pelos dígitos), que é
    sempre de OS: o serviço não casa com ele."""
    if chave_os(linha.get("os_link")):
        return chave_os(linha.get("os_link")) == n, False
    return bool(n) and not n.startswith("S") and so_digitos(linha.get("numero_os")) == n, True


def _util(d: date) -> bool:
    return d.weekday() < 5 and d not in feriados(d.year)


def dias(os_: dict, aprs: list, rdos: list, epis: list, eventos: list, hoje: date) -> list[dict]:
    """Um item por dia do período da OS: do mais cedo entre a data do Radar, a do Fracttal e o 1º registro, até a
    conclusão (ou hoje). O registro fora do período o alarga, mas nunca depois de hoje nem mais de PERIODO_MAX_DIAS
    para trás (a data absurda não estica a grade)."""
    n = chave_os(os_.get("numero"))
    por_dia: dict = {}

    def item(d):
        return por_dia.setdefault(d, {"apr": 0, "rdo": 0, "epi": 0, "assinaturas": 0, "fotos_qtd": 0, "motivo": None,
                                      "texto": None, "liberada": False, "depois": False, "pelo_site": False,
                                      "foto_outro_dia": False, "avanco": None, "avanco_pct": None,
                                      "pendencias": None})

    for a in aprs or []:
        ok, site = _da_os(a, n)
        d = _data(a.get("data_liberacao"))
        if not ok or not d:
            continue
        x = item(d)
        x["apr"] += 1
        x["assinaturas"] += len(_json(a.get("assinaturas")) or _json(a.get("assinaturas_urls")) or [])
        x["pelo_site"] |= site
        recebida = _data(a.get("criado_em"))
        x["depois"] |= bool(recebida and recebida != d)
    for r in rdos or []:
        ok, site = _da_os(r, n)
        d = _data(r.get("data"))
        if not ok or not d:
            continue
        x = item(d)
        x["rdo"] += 1
        x["pelo_site"] |= site
        x["fotos_qtd"] += len(_json(r.get("fotos")) or []) + len(_json(r.get("videos")) or [])
        x["foto_outro_dia"] |= any(_data(f) not in (None, d) for f in (_json(r.get("fotos_datas")) or []))
        for k in ("avanco", "avanco_pct", "pendencias"):
            if r.get(k) not in (None, ""):
                x[k] = r.get(k)
    for e in epis or []:
        ok, _ = _da_os(e, n)
        d = _data(e.get("data"))
        if ok and d:
            item(d)["epi"] += 1
    for e in eventos or []:
        d = _data(e.get("data"))
        if not d or chave_os(e.get("os_link")) != n:
            continue
        if e.get("evento") == "justificativa":
            x = item(d)
            x["motivo"], x["texto"] = e.get("motivo"), e.get("texto")
        elif e.get("evento") == "excecao_apr":
            item(d)["liberada"] = True

    cands = [d for d in (os_.get("data"), os_.get("data_fracttal")) if d] + list(por_dia)
    fim = min(max([os_.get("concluida_em") or hoje] + list(por_dia)), hoje)          # nunca depois de hoje
    limite = fim - timedelta(days=PERIODO_MAX_DIAS)
    na_janela = [d for d in cands if d >= limite]        # a data de antes da janela não serve nem de início
    inicio = min(na_janela) if na_janela else max(min(cands) if cands else hoje, limite)
    out = []
    d = inicio
    while d <= fim:
        x = dict(por_dia.get(d) or item(d))
        util = _util(d)
        if x["apr"] and x["rdo"]:
            estado = "verde"
        elif x["apr"] or x["rdo"]:
            estado = "amarelo"                    # incompleto: só a APR, ou o RDO do site sem APR
        elif x["motivo"]:
            estado = "azul"
        elif d < COBRA_DESDE:
            estado = "antes"                      # vazio antes do link existir: não é falta de ninguém
        elif util:
            estado = "vermelho"
        else:
            estado = "cinza"
        out.append({"data": d, "util": util, "estado": estado, "hoje": d == hoje, **x})
        d += timedelta(days=1)
    return out


def contagens(dias_: list, eventos: list) -> dict:
    """Os números da OS. `eventos` são os da OS; o prazo previsto é o 1º evento de prazo, o atual o último."""
    prazos = sorted((e for e in eventos or [] if e.get("evento") == "prazo" and _data(e.get("prazo_fim"))),
                    key=lambda e: str(e.get("criado_em") or ""))
    return {"desde_inicio": sum(1 for x in dias_ if x["estado"] != "antes"),
            "completos": sum(1 for x in dias_ if x["estado"] == "verde"),
            "justificados": sum(1 for x in dias_ if x["estado"] == "azul"),
            "vazios": sum(1 for x in dias_ if x["estado"] == "vermelho" and not x.get("hoje")),
            "prazo_previsto": _data(prazos[0].get("prazo_fim")) if prazos else None,
            "prazo_atual": _data(prazos[-1].get("prazo_fim")) if prazos else None,
            "remarcacoes": max(0, len(prazos) - 1)}


def _curto(t) -> str:
    t = " ".join(str(t or "").split())
    return t if len(t) <= TEXTO_MAX else t[:TEXTO_MAX - 1] + "…"


def dias_para_a_nota(dias_: list, eventos: list) -> list[dict]:
    """Os dias fechados (APR e RDO, ou justificado) que ainda não foram à nota da OS, em ordem de data. O dia só com a
    APR espera o RDO (até 7 dias); o dia sem nada não vai (a nota é do que aconteceu)."""
    levados = {_data(e.get("data")) for e in eventos or [] if e.get("evento") == "nota"}
    return [d for d in sorted(dias_, key=lambda x: x["data"])
            if d["estado"] in ("verde", "azul") and d["data"] not in levados]


def linha_da_nota(dia: dict) -> str:
    """A linha do dia para a nota da OS no Fracttal. Sem nome de pessoa (o `responsavel` da APR não entra)."""
    cab = f"[{dia['data']:%d/%m/%Y}] "
    if dia.get("apr") or dia.get("rdo"):
        partes = []
        if dia.get("apr"):
            n = dia.get("assinaturas") or 0
            partes.append(f"APR ok ({n} assinatura{'s' if n != 1 else ''})")
        else:
            partes.append("APR falta")
        if dia.get("rdo"):
            seg = []
            av = " ".join(p for p in (f"{dia['avanco_pct']}%" if dia.get("avanco_pct") not in (None, "") else "",
                                      _curto(dia.get("avanco"))) if p)
            if av:
                seg.append("avanço " + av)
            if dia.get("pendencias"):
                seg.append("pendências: " + _curto(dia["pendencias"]))
            partes.append("RDO: " + ("; ".join(seg) if seg else "enviado"))
        if dia.get("fotos_qtd"):
            partes.append(f"Fotos: {dia['fotos_qtd']}")
        if dia.get("liberada"):
            partes.append("APR liberada pela Grid")
        return cab + " · ".join(partes)
    if dia.get("motivo"):
        texto = _curto(dia.get("texto"))
        return cab + "Sem atividade: " + MOTIVOS.get(dia["motivo"], str(dia["motivo"])) + (f" ({texto})" if texto else "")
    return cab + "Sem registro"


# ── a data da foto ──────────────────────────────────────────────────────────────────────────────────────────────────
def data_da_foto(conteudo: bytes) -> date | None:
    """A data em que a foto foi tirada (EXIF). Foto de outro dia não é recusada: o mural marca (a reunião: "tem uns que
    estão misturando; é olhar com ele")."""
    try:
        from PIL import Image
        with Image.open(io.BytesIO(conteudo)) as img:
            exif = img.getexif()
            v = exif.get_ifd(0x8769).get(36867) or exif.get(306)
        if not v:
            return None
        return datetime.strptime(str(v).strip()[:19], "%Y:%m:%d %H:%M:%S").date()
    except Exception:  # noqa: BLE001 — foto sem EXIF ou estragada: sem data, nunca erro
        return None
