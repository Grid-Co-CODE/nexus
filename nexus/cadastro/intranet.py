"""O Registro mestre direto da intranet (14/12/2026): as listas da Operação no SharePoint, lidas pelo Microsoft Graph.

Levi, 14/12/2026, com o e-mail da intranet de 23/11 ("A leitura direta pelo SharePoint está liberada. O app 'Nexus Grid
Co.', o mesmo do login do Nexus e com a credencial que já está no servidor de vocês, tem acesso só de leitura"): "eu puxo
todo o registro mestre por um CSV que eu exporto... verifique se dá para mesmo automatizar"; depois, "pode construir, com
prévia e clique". O BD_Operações deixou de ser fonte: a base da Operação virou listas da intranet, e o CSV exportado à
mão é um retrato delas.

Por que trocar o CSV (medido em 14/12, o CSV de 23/11 contra o pacote da intranet do mesmo dia, 259 usinas): as 70
colunas do CSV saem das listas e 63 batem valor a valor; e o CSV muda de formato sem aviso: desde 10/11 não traz 8
colunas que o Nexus espera (tensão de linha, os três de transformador, nome da SPE, instalação, conta contrato, CNPJ) e
em 11/12 perdeu mais 4 (prazo, as duas receitas, CNPJ de faturamento). Como célula vazia não apaga, esses campos ficaram
com o valor antigo sem ninguém ver.

O que este módulo faz, e só isto: lê as listas (`ler`), remonta UMA linha por usina com os mesmos nomes de coluna do CSV
(`linhas`) e entrega à mesma regra do "Atualizar pelo CSV" (`importar_csv.proposta` + `aplicar`): a prévia, o clique e
cada regra de lá valem igual. Nada é gravado aqui e a intranet nunca é escrita (o app não tem essa permissão).

As regras:
- **Só as colunas que o Nexus usa** (`LISTAS`): o pedido leva `$expand=fields($select=...)`. A lista das pessoas vem,
  pela intranet, com CPF, contatos e endereço ("Peço que o Nexus use só o que precisar desses dados"): dela o Nexus pede
  o nome, o cargo e a situação, e NUNCA a lista inteira (`SO_AS_COLUNAS`); o resto nem sai da Microsoft.
- **A credencial é a do login Microsoft** (`NEXUS_MS_*`, no .env do servidor) e o site e as listas são o `ids.json` do
  pacote, colado em Base → Chaves das fontes, aba Nexus (`NEXUS_INTRANET_IDS`): identificador do SharePoint não vai para o
  repositório, que é público.
- **Tudo ou nada**: lista recusada, página que falha ou lista que não pode vir vazia derruba a leitura inteira, com o
  motivo na tela. Prévia montada com meia leitura mostraria equipe sem técnico onde só faltou a página.
- **Ligação que não resolve não vira vazio de mentira**: a usina cujo membro de equipe aponta para uma pessoa que não
  veio fica SEM a coluna "Pessoas da equipe" (célula vazia não mexe), em vez de listar a equipe com um a menos e a
  regra de lá tirar o técnico da usina.
- **O token só vai ao Graph**: a página seguinte (`@odata.nextLink`) que não comece pelo endereço do Graph para a
  leitura, e o pedido não segue redirecionamento.
- Os municípios (5.571 linhas, do IBGE) ficam 24 h na memória: não mudam, e são 6 páginas a cada clique.

O que não dá para provar fora do servidor: a resposta real do Graph (a credencial só existe lá). Por isso o pedido tem
três formas, da mais enxuta à que o leia-me da intranet usa (`_MODOS`), e a tela tem o "Testar a leitura", que diz, lista
a lista, quantas linhas vieram e por qual forma.
"""
from __future__ import annotations

import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from . import importar_csv as IC

GRAPH = "https://graph.microsoft.com/v1.0"
CHAVE_IDS = "NEXUS_INTRANET_IDS"
CREDENCIAL = ("NEXUS_MS_TENANT_ID", "NEXUS_MS_CLIENT_ID", "NEXUS_MS_CLIENT_SECRET")
FONTE = {"id": "intranet", "a": "a intranet", "na": "na intranet", "da": "da intranet"}
PAGINA = 999
PAGINAS_MAX = 40                 # 40 mil linhas: a maior lista (municípios) tem 5.571
ESPERA_S = 30
TENTATIVAS = 3                   # o Graph pede para esperar (429, 503, 504): espera o que ele disser, até 8 s
MUNICIPIOS_S = 24 * 3600
EM_PARALELO = 4

# As listas que o Nexus lê e, de cada uma, as colunas que usa (o nome interno; a ligação vem como <Coluna>LookupId).
# As outras 9 do pacote (pendências de cadastro, itens e fotos da mobilização, cargos, setores, áreas, departamentos,
# funções e regiões de campo) não têm campo no Registro mestre e não são pedidas.
LISTAS = {
    "Usinas": ("Title", "IDUsina", "Codigo", "Status", "CapacidadeMWp", "CapacidadeMW", "AreaHa", "NumeroModulos",
               "NInversores", "Tipologia", "QtdTCUMotor", "NCabine", "NSkid", "NQGBT", "Endereco", "Latitude",
               "Longitude", "ContratoAssinado", "PrazoContratualMeses", "ReceitaMensal", "DataMobilizacao",
               "CodigoInstalacaoCMMS", "CodigoEquipamentoCMMS", "AcessoComandoRemoto", "AcessoVisualizacao", "Databook",
               "Maps", "PotenciaRealMWp", "TensaoLinhaKV", "ClienteRefLookupId", "EquipeRefLookupId",
               "MunicipioRefLookupId", "ConcessionariaRefLookupId", "ModuloRefLookupId", "InversorRefLookupId",
               "TrackerRefLookupId", "SPEFaturamentoRefLookupId", "GestorContratoRefLookupId"),
    "Clientes": ("Title",),
    "Equipes": ("Title", "LiderRefLookupId"),
    "Equipe_Membros": ("EquipeRefLookupId", "ColaboradorRefLookupId", "Ativo"),
    "Colaboradores": ("Title", "Cargo", "Situacao"),
    "Modelos_Equipamento": ("Title", "FabricanteRefLookupId", "Potencia", "SemModelo"),
    "Fabricantes": ("Title",),
    "Municipios": ("Nome", "UF"),
    "Concessionarias": ("Title",),
    "SPEs": ("Title", "RazaoSocial", "CNPJ"),
    "Usina_UnidadesConsumidoras": ("Title", "UsinaRefLookupId", "Instalacao", "ContaContrato", "SPERefLookupId", "Ativa"),
    "Usina_Transformadores": ("UsinaRefLookupId", "Tipo", "Quantidade", "PotenciaKVA", "Isolamento", "Ativo"),
}
SO_AS_COLUNAS = frozenset({"Colaboradores"})     # nunca a lista inteira: lá estão CPF, contatos e endereço
# sem estas a prévia não é confiável: vazia = leitura errada, não "a intranet esvaziou"
NAO_PODE_VIR_VAZIA = ("Usinas", "Clientes", "Equipes", "Equipe_Membros", "Colaboradores", "Municipios")
# as três formas do pedido, da mais enxuta à do leia-me da intranet. A 1ª pede só o id do item e as colunas; a 2ª, o
# item inteiro (com quem criou e editou) e só as colunas; a 3ª, todas as colunas (o que sobra é descartado ao ler)
_MODOS = ("só as colunas", "só as colunas, item inteiro", "todas as colunas")

REGIAO_DA_UF = {**dict.fromkeys("MA PI CE RN PB PE AL SE BA".split(), "Nordeste"),
                **dict.fromkeys("SP RJ MG ES".split(), "Sudeste"), **dict.fromkeys("PR SC RS".split(), "Sul"),
                **dict.fromkeys("GO MT MS DF".split(), "Centro-Oeste"),
                **dict.fromkeys("AM PA AC RO RR AP TO".split(), "Norte")}

_GUID = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
_SITE = re.compile(rf"[a-z0-9-]+(?:\.[a-z0-9-]+)+,{_GUID},{_GUID}")
_LISTA = re.compile(_GUID)
_TRAVA = threading.Lock()
_TOKEN: dict = {"v": None, "ate": 0.0, "de": None}
_MUNICIPIOS: dict = {"v": None, "ate": 0.0, "de": None}
_MODO: dict = {}                 # lista -> a forma do pedido que o Graph aceitou neste processo


class LeituraErro(RuntimeError):
    """A intranet não foi lida: o texto é o da tela (nunca leva token, segredo nem e-mail)."""


class _PedidoRecusado(Exception):
    """O Graph recusou a FORMA do pedido (400): tenta a seguinte."""


# ── a configuração ──────────────────────────────────────────────────────

def conferir_ids(texto) -> dict:
    """O `ids.json` do pacote da intranet: {"site": "<host>,<guid>,<guid>", "listas": {nome: guid}}. ValueError com o
    motivo quando não é ele ou falta uma lista que o Nexus lê."""
    try:
        d = json.loads(str(texto or ""))
    except ValueError:
        raise ValueError("isto não é o ids.json do pacote da intranet (não é JSON)") from None
    if not isinstance(d, dict) or not isinstance(d.get("listas"), dict):
        raise ValueError("o ids.json precisa ter \"site\" e \"listas\"")
    site = str(d.get("site") or "").strip()
    if not _SITE.fullmatch(site):
        raise ValueError("o \"site\" do ids.json não tem o formato do SharePoint (endereço, id, id)")
    listas = {str(k): str(v).strip() for k, v in d["listas"].items()}
    ruins = sorted(k for k in LISTAS if k in listas and not _LISTA.fullmatch(listas[k]))
    if ruins:
        raise ValueError("o id destas listas não é um GUID: " + ", ".join(ruins))
    faltam = [k for k in LISTAS if k not in listas]
    if faltam:
        raise ValueError("faltam no ids.json as listas: " + ", ".join(faltam))
    return {"site": site, "listas": {k: listas[k] for k in LISTAS}}


def _ids(cfg) -> dict | None:
    from ..auth import chaves
    try:
        texto = chaves.valor(CHAVE_IDS, cfg)
    except Exception:            # noqa: BLE001 — sem a pasta de dados (teste): só o .env
        texto = cfg.get(CHAVE_IDS)
    if not str(texto or "").strip():
        return None
    return conferir_ids(texto)


def _credencial(cfg) -> tuple:
    return tuple(str(cfg.get(n) or "").strip() for n in CREDENCIAL)


def falta(cfg) -> list[str]:
    """O que falta para ler a intranet NESTA máquina, em frases para a tela; vazio = pronto."""
    out = []
    if not all(_credencial(cfg)):
        out.append("a credencial do login Microsoft do Nexus (NEXUS_MS_TENANT_ID, NEXUS_MS_CLIENT_ID e "
                   "NEXUS_MS_CLIENT_SECRET) não está nesta máquina: a leitura roda no servidor")
    try:
        if _ids(cfg) is None:
            out.append("cole o ids.json do pacote da intranet em Base → Chaves das fontes, aba Nexus (Intranet: site e listas)")
    except ValueError as e:
        out.append(f"o ids.json gravado em Base → Chaves das fontes, aba Nexus não serve: {e}")
    return out


# ── a leitura pelo Graph ────────────────────────────────────────────────

def _token(cfg) -> str:
    from ..emails.envio import EnvioErro, pedir_token
    de = _credencial(cfg)
    with _TRAVA:
        if _TOKEN["v"] and _TOKEN["de"] == de and time.time() < _TOKEN["ate"]:
            return _TOKEN["v"]
        try:
            v = pedir_token(*de)
        except EnvioErro as e:
            raise LeituraErro(f"a Microsoft não deu a licença de leitura ao app do Nexus ({e})") from None
        _TOKEN.update(v=v, ate=time.time() + 50 * 60, de=de)
        return v


def _pedir(url: str, token: str) -> tuple:
    """(status, corpo, espera pedida em segundos) de um GET. Só o endereço do Graph recebe o token."""
    import requests
    if not url.startswith(GRAPH + "/"):
        raise LeituraErro("a página seguinte que a Microsoft devolveu não é do Graph: a leitura parou")
    try:
        r = requests.get(url, headers={"Authorization": "Bearer " + token, "Accept": "application/json"},
                         timeout=ESPERA_S, allow_redirects=False)
    except Exception as ex:      # noqa: BLE001
        raise LeituraErro(f"sem resposta do Microsoft Graph ({type(ex).__name__})") from None
    try:
        j = r.json()
    except ValueError:
        j = {}
    try:
        espera = float(r.headers.get("Retry-After") or 0)
    except ValueError:
        espera = 0.0
    return r.status_code, (j if isinstance(j, dict) else {}), espera


def _motivo(status: int, j: dict) -> str:
    from ..emails.envio import sem_endereco
    e = j.get("error") if isinstance(j.get("error"), dict) else {}
    codigo, msg = str(e.get("code") or ""), str(e.get("message") or "").split("\n")[0]
    return sem_endereco(" ".join(x for x in (str(status), codigo + (":" if msg and codigo else ""), msg) if x), 200)


def _endereco(site: str, lista: str, colunas: tuple, modo: int) -> str:
    campos = "fields" if modo == 2 else "fields($select=" + ",".join(colunas) + ")"
    return (f"{GRAPH}/sites/{site}/lists/{lista}/items?" + ("$select=id&" if modo == 0 else "")
            + f"$expand={campos}&$top={PAGINA}")


def _paginas(url: str, token: str, nome: str) -> list:
    itens, paginas = [], 0
    while url:
        paginas += 1
        if paginas > PAGINAS_MAX:
            raise LeituraErro(f"a lista {nome} passou de {PAGINAS_MAX} páginas: a leitura parou")
        for tentativa in range(TENTATIVAS):
            status, j, espera = _pedir(url, token)
            if status in (429, 503, 504) and tentativa + 1 < TENTATIVAS:
                time.sleep(min(max(espera, 1.0), 8.0))
                continue
            break
        if status == 400:
            raise _PedidoRecusado(_motivo(status, j))
        if status in (401, 403):
            raise LeituraErro(f"o app do Nexus não tem leitura na lista {nome} ({_motivo(status, j)}): confirme com a "
                              "intranet a liberação desta lista")
        if status == 404:
            raise LeituraErro(f"a lista {nome} não foi achada no site ({_motivo(status, j)}): o ids.json é o do pacote?")
        if status >= 300 or not isinstance(j.get("value"), list):
            raise LeituraErro(f"a lista {nome} não veio ({_motivo(status, j)})")
        itens.extend(j["value"])
        url = j.get("@odata.nextLink") or ""
    return itens


def _item(i, colunas: tuple) -> dict:
    """O item do Graph só com o id e as colunas pedidas: o que mais tiver vindo é descartado aqui."""
    f = i.get("fields") if isinstance(i, dict) and isinstance(i.get("fields"), dict) else {}
    return {"id": _id(i.get("id") if isinstance(i, dict) else None) or _id(f.get("id")), **{c: f.get(c) for c in colunas}}


def _ler_lista(token: str, site: str, lista_id: str, nome: str) -> tuple:
    """(linhas, modo) de UMA lista. A forma do pedido que o Graph recusar (400) dá lugar à seguinte; a das pessoas nunca
    chega à de todas as colunas."""
    colunas = LISTAS[nome]
    ultimo = ""
    for modo in range(_MODO.get(nome, 0), 2 if nome in SO_AS_COLUNAS else 3):
        try:
            itens = _paginas(_endereco(site, lista_id, colunas, modo), token, nome)
        except _PedidoRecusado as e:
            ultimo = str(e)
            continue
        _MODO[nome] = modo
        return [_item(i, colunas) for i in itens], modo
    raise LeituraErro(f"a Microsoft recusou o pedido da lista {nome} ({ultimo})")


def _uma(cfg, token: str, ids: dict, nome: str) -> tuple:
    if nome == "Municipios":
        with _TRAVA:
            if _MUNICIPIOS["v"] and _MUNICIPIOS["de"] == ids["site"] and time.time() < _MUNICIPIOS["ate"]:
                return _MUNICIPIOS["v"], "guardada (24 h)"
    linhas_, modo = _ler_lista(token, ids["site"], ids["listas"][nome], nome)
    if nome == "Municipios" and linhas_:
        with _TRAVA:
            _MUNICIPIOS.update(v=linhas_, ate=time.time() + MUNICIPIOS_S, de=ids["site"])
    return linhas_, _MODOS[modo]


def testar(cfg) -> list[dict]:
    """Lista a lista: {lista, ok, linhas, modo, erro, ms}. Nunca levanta: é o que a tela mostra no "Testar a leitura"."""
    try:
        ids = _ids(cfg)
        if ids is None or not all(_credencial(cfg)):
            raise LeituraErro("; ".join(falta(cfg)))
        token = _token(cfg)
    except (LeituraErro, ValueError) as e:
        return [{"lista": n, "ok": False, "linhas": 0, "modo": "", "erro": str(e), "ms": 0} for n in LISTAS]

    def uma(nome):
        t = time.time()
        try:
            linhas_, modo = _uma(cfg, token, ids, nome)
            erro = "veio vazia" if nome in NAO_PODE_VIR_VAZIA and not linhas_ else ""
            return {"lista": nome, "ok": not erro, "linhas": len(linhas_), "modo": modo, "erro": erro,
                    "ms": int((time.time() - t) * 1000)}
        except LeituraErro as e:
            return {"lista": nome, "ok": False, "linhas": 0, "modo": "", "erro": str(e),
                    "ms": int((time.time() - t) * 1000)}
    with ThreadPoolExecutor(max_workers=EM_PARALELO) as ex:
        return list(ex.map(uma, LISTAS))


def ler(cfg) -> dict:
    """{lista: [linha]} das 12 listas, ou `LeituraErro`: tudo ou nada."""
    try:
        ids = _ids(cfg)
    except ValueError as e:
        raise LeituraErro(f"o ids.json gravado em Base → Chaves das fontes, aba Nexus não serve: {e}") from None
    if ids is None or not all(_credencial(cfg)):
        raise LeituraErro("; ".join(falta(cfg)))
    token = _token(cfg)
    with ThreadPoolExecutor(max_workers=EM_PARALELO) as ex:
        feitos = list(ex.map(lambda n: _tenta(cfg, token, ids, n), LISTAS))
    erros = [r for r in feitos if isinstance(r, LeituraErro)]
    if erros:
        raise erros[0]
    t = dict(zip(LISTAS, feitos))
    vazias = [n for n in NAO_PODE_VIR_VAZIA if not t[n]]
    if vazias:
        raise LeituraErro("a leitura veio sem linhas em " + ", ".join(vazias) + ": nada foi comparado")
    return t


def _tenta(cfg, token, ids, nome):
    try:
        return _uma(cfg, token, ids, nome)[0]
    except LeituraErro as e:
        return e


# ── das listas para as linhas do "Atualizar pelo CSV" ───────────────────

def _id(v) -> str:
    """O id da linha e o da ligação, que o Graph manda como texto ("154") e uma planilha mandaria como número."""
    if v is None or isinstance(v, bool):
        return ""
    if isinstance(v, float) and v == int(v):
        v = int(v)
    return str(v).strip()


def _txt(v) -> str:
    return "" if v is None or isinstance(v, (list, dict)) else str(v).strip()


def _num(v) -> str:
    """O número como o CSV escreve (vírgula decimal, sem milhar), com a precisão inteira da lista: 15.274 -> "15,274"."""
    if v is None or v == "" or isinstance(v, bool):
        return ""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return _txt(v)
    if f != f or abs(f) == float("inf"):
        return ""
    if f == int(f) and abs(f) < 1e15:
        return str(int(f))
    return ("%.10f" % f).rstrip("0").rstrip(".").replace(".", ",")


def _simnao(v) -> str:
    if isinstance(v, bool):
        return "Sim" if v else "Não"
    return {"sim": "Sim", "nao": "Não", "não": "Não", "true": "Sim", "false": "Não"}.get(_txt(v).lower(), "")


def _ligado(v) -> bool:
    """A linha vale (Ativo/Ativa): só o "não" explícito tira; a coluna vazia não esconde a linha."""
    return _simnao(v) != "Não"


def _data(v) -> str:
    """"2025-03-11T12:00:00Z" -> "11/03/2025", no horário de Brasília (o dia da lista é o de lá)."""
    s = _txt(v)
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}))?", s)
    if not m:
        return ""
    try:
        d = datetime(int(m[1]), int(m[2]), int(m[3]), int(m[4] or 12), int(m[5] or 0))
    except ValueError:
        return ""
    if m[4] is not None and s.rstrip().upper().endswith("Z"):
        d -= timedelta(hours=3)
    return d.strftime("%d/%m/%Y")


def _cnpj(v) -> str:
    """Com a máscara, como o CSV exportado sempre trouxe (a lista guarda só os 14 dígitos): sem ela, as 116 usinas com
    CNPJ de faturamento apareceriam na prévia como mudança, e não é."""
    d = re.sub(r"\D", "", _txt(v))
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}" if len(d) == 14 else _txt(v)


def _junta(itens, sep="\n") -> str:
    vistos = []
    for x in itens:
        if x and x not in vistos:
            vistos.append(x)
    return sep.join(vistos)


def linhas(t: dict) -> tuple[list, list]:
    """(cabeçalho, linhas) no formato do CSV do BD_Operações, uma linha por usina, das tabelas de `ler`."""
    por = {n: {l["id"]: l for l in t.get(n) or [] if l.get("id")} for n in LISTAS}

    def de(lista, ref, coluna="Title"):
        return _txt((por[lista].get(_id(ref)) or {}).get(coluna))

    filhas = {"Usina_UnidadesConsumidoras": {}, "Usina_Transformadores": {}}
    for nome, mapa in filhas.items():
        for l in t.get(nome) or []:
            if _ligado(l.get("Ativa" if nome == "Usina_UnidadesConsumidoras" else "Ativo")):
                mapa.setdefault(_id(l.get("UsinaRefLookupId")), []).append(l)
    membros = {}
    for m in t.get("Equipe_Membros") or []:
        if _simnao(m.get("Ativo")) == "Sim":
            membros.setdefault(_id(m.get("EquipeRefLookupId")), []).append(_id(m.get("ColaboradorRefLookupId")))

    def modelo(ref):
        m = por["Modelos_Equipamento"].get(_id(ref)) or {}
        return (de("Fabricantes", m.get("FabricanteRefLookupId")),
                "" if _simnao(m.get("SemModelo")) == "Sim" else _txt(m.get("Title")), _num(m.get("Potencia")))

    def pessoas_da_equipe(equipe_id) -> str:
        partes = []
        for cid in membros.get(equipe_id, []):
            p = por["Colaboradores"].get(cid)
            if p is None or not _txt(p.get("Title")):
                return ""            # a ligação não resolveu: a coluna fica vazia (não mexe), nunca com um a menos
            info = " · ".join(x for x in (_txt(p.get("Cargo")), "Desligado" if _txt(p.get("Situacao")) == "Desligado"
                                          else "") if x)
            # a vírgula separa as pessoas na regra de lá: a do nome (não há, mas a lista é digitada) viraria duas
            partes.append(_txt(p.get("Title")).replace(",", " ") + (f" ({info})" if info else ""))
        return ", ".join(sorted(partes, key=IC.chave_texto))

    saida = []
    for u in t.get("Usinas") or []:
        if not _txt(u.get("IDUsina")):
            continue
        mun = por["Municipios"].get(_id(u.get("MunicipioRefLookupId"))) or {}
        uf = _txt(mun.get("UF")).upper()
        spe = por["SPEs"].get(_id(u.get("SPEFaturamentoRefLookupId"))) or {}
        equipe_id = _id(u.get("EquipeRefLookupId"))
        equipe = por["Equipes"].get(equipe_id) or {}
        fab_mod, mod, pot_mod = modelo(u.get("ModuloRefLookupId"))
        fab_inv, inv, pot_inv = modelo(u.get("InversorRefLookupId"))
        fab_trk, trk, _ = modelo(u.get("TrackerRefLookupId"))
        trafos = filhas["Usina_Transformadores"].get(u["id"], [])
        principais = [x for x in trafos if _txt(x.get("Tipo")) == "Principal"]
        auxiliares = [x for x in trafos if _txt(x.get("Tipo")) == "Auxiliar"]
        qtd = [float(x["Quantidade"]) for x in principais if isinstance(x.get("Quantidade"), (int, float))
               and not isinstance(x.get("Quantidade"), bool)]
        ucs = sorted(filhas["Usina_UnidadesConsumidoras"].get(u["id"], []),
                     key=lambda x: (IC.chave_texto(x.get("Title")), x["id"]))
        titulares = [por["SPEs"].get(_id(x.get("SPERefLookupId"))) or {} for x in ucs]
        mensal, prazo = u.get("ReceitaMensal"), u.get("PrazoContratualMeses")
        so_numero = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)        # noqa: E731
        saida.append({
            IC.ID: _txt(u.get("IDUsina")), "Nome": _txt(u.get("Title")), "Código": _txt(u.get("Codigo")),
            "Status": _txt(u.get("Status")), "Cliente": de("Clientes", u.get("ClienteRefLookupId")),
            "Data de mobilização": _data(u.get("DataMobilizacao")),
            "Potência contratual (MWp)": _num(u.get("CapacidadeMWp")), "Potência real (MWp)": _num(u.get("PotenciaRealMWp")),
            "Capacidade (MW)": _num(u.get("CapacidadeMW")), "Área (ha)": _num(u.get("AreaHa")),
            "Tipologia": _txt(u.get("Tipologia")), "Nº de módulos": _num(u.get("NumeroModulos")),
            "Fabricante dos módulos": fab_mod, "Modelo do módulo": mod, "Potência do módulo (W)": pot_mod,
            "Fabricante dos inversores": fab_inv, "Modelo do inversor": inv, "Potência do inversor (kW)": pot_inv,
            "Nº inversores": _num(u.get("NInversores")), "Fabricante do tracker": fab_trk, "Modelo do tracker": trk,
            "Qtd. TCU e motor": _num(u.get("QtdTCUMotor")), "Tensão de linha": _num(u.get("TensaoLinhaKV")),
            "Tipo transformador": _junta((_txt(x.get("Isolamento")) for x in principais), " / "),
            "Nº transformadores": _num(sum(qtd)) if qtd else "",
            "Transformador auxiliar": _junta((
                " × ".join(x for x in (_num(a.get("Quantidade")), (_num(a.get("PotenciaKVA")) + " kVA")
                                       if _num(a.get("PotenciaKVA")) else "") if x) for a in auxiliares), "; "),
            "Concessionária": de("Concessionarias", u.get("ConcessionariaRefLookupId")),
            "Nº cabines": _num(u.get("NCabine")), "Nº skids": _num(u.get("NSkid")), "Nº QGBT": _num(u.get("NQGBT")),
            "UF": uf, "Cidade": _txt(mun.get("Nome")), "Região": REGIAO_DA_UF.get(uf, ""),
            "Link do mapa": _txt(u.get("Maps")), "Endereço": _txt(u.get("Endereco")),
            "Latitude": _num(u.get("Latitude")), "Longitude": _num(u.get("Longitude")),
            "Equipe": _txt(equipe.get("Title")), "Contrato assinado": _simnao(u.get("ContratoAssinado")),
            "CNPJ de faturamento": _cnpj(spe.get("CNPJ")),
            "Nome SPE": _junta(_txt(x.get("RazaoSocial")) or _txt(x.get("Title")) for x in titulares),
            "CNPJ": _junta(_cnpj(x.get("CNPJ")) for x in titulares),
            "Instalação": _junta(_txt(x.get("Instalacao")) for x in ucs),
            "Conta contrato": _junta(_txt(x.get("ContaContrato")) for x in ucs),
            "Supervisor de contrato": de("Colaboradores", u.get("GestorContratoRefLookupId")),
            "Prazo contratual (meses)": _num(prazo), "Receita mensal (R$)": _num(mensal),
            "Receita contratual (R$)": _num(round(mensal * prazo, 2)) if so_numero(mensal) and so_numero(prazo) else "",
            "Responsável O&M": de("Colaboradores", equipe.get("LiderRefLookupId")),
            IC.COL_PESSOAS: pessoas_da_equipe(equipe_id),
            "Código instalação (CMMS)": _txt(u.get("CodigoInstalacaoCMMS")),
            "Código equipamento (CMMS)": _txt(u.get("CodigoEquipamentoCMMS")),
            "Acesso comando remoto": _simnao(u.get("AcessoComandoRemoto")),
            "Acesso visualização": _simnao(u.get("AcessoVisualizacao")), "Databook": _simnao(u.get("Databook")),
        })
    return (list(saida[0].keys()) if saida else [IC.ID]), saida
