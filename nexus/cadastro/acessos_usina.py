"""O livro de acessos das usinas: o que a planilha de senhas do COS guarda, cifrado e compacto (14/12/2026).

Hebert Rabelo sugeriu em 16/11/2026 uma "aba de busca com relação aos ativos" (os trackers, a senha do smartlogger, os
projetos, o IP da NCU, quem cuida). Levi, 14/12/2026, com o esboço da aba Início › Usinas na mão: "ainda não tá aparecendo
as senhas [...] AnyDesk, essas coisas. É importante a gente ter isso" e, ao aprovar: "se for armazenar essa planilha
senhas em algum lugar, deixe no formato compactado para não ocupar tanto espaço. A última vez que o Claude fez isso, ele
botou em formato Excel e estava pesando pra caramba. Pode até criar um book de senhas, pode até usar como base de dados,
e aí eu vou subir na planilha senhas para atualizando".

O Nexus é a FONTE de leitura; quem escreve segue sendo o COS, na planilha dele, e o administrador a envia pela aba
(Conferir mostra o que entraria, Gravar grava). O arquivo é lido na memória e descartado: o que fica é o conteúdo.

Dois livros, registrados no catálogo antes da 1ª gravação (regra 10):
- `nexus_acessos_usina · dim_pacote_acesso`: 1 linha = 1 aba da planilha (um cliente ou uma frente), com TODOS os acessos
  dela num texto só: JSON enxuto, comprimido (zlib) e cifrado (Cofre, a chave do cadastro, preso ao `pacote_id`). Medido
  em 14/12/2026: 369 acessos em 16 linhas, 16 KB no banco, contra 84 KB do arquivo .xlsx. Por aba, e não o livro numa
  linha só (12 KB): a cifra é estável (`cifrar_estavel`), então a aba que não mudou sai igual e a API não guarda uma
  versão nova dela; só a aba mexida ganha versão. Em claro só o que não é segredo nem texto livre (regra 8, a API do
  banco tem LEITURA ABERTA): o código do pacote, a data, o `cliente_id`, as contagens e o código de quem enviou.
- `nexus_senhas_vistas · fato_senha_vista`: 1 linha = 1 senha mostrada a 1 pessoa. Só cresce. A linha vai a um jornal
  cifrado no disco ANTES de a senha aparecer (o disco que falha = a senha não aparece) e de lá ao banco, por trás, em
  lote (o banco só troca o livro inteiro; uma gravação por clique travaria a tela). Quem viu e o que viu vão cifrados.

A ligação com a usina é pelo NOME que a planilha escreve, na hora de ler (`Nomes`, a regra do cadastro): corrigiu o nome
no cadastro ou no de-para, o acesso liga sozinho, sem novo envio. "Guatambu 1, 2, 3 e 4" liga às quatro. O acesso do
bloco de portais que não é de uma usina vale para o cliente da aba; o do bloco por usina que não ligou não some: fica na
lista "sem usina ligada", no pé da aba.
"""
from __future__ import annotations

import base64
import collections
import hashlib
import json
import re
import threading
import time
import unicodedata
import uuid
import zlib
from datetime import datetime, timedelta, timezone

from flask import current_app

from ..dados import livros
from ..dados.conexao import banco as _banco
from . import acessos_planilha as PL

LIVRO, NOME_LIVRO = "nexus_acessos_usina", "Nexus · o livro de acessos das usinas (a planilha de senhas do COS), cifrado"
ABA = "dim_pacote_acesso"
CAB = ("pacote_id", "atualizado_em", "data_id", "cliente_id", "acessos", "com_senha", "pessoa_hmac", "conteudo_cifrado")
LIVRO_VISTAS, NOME_VISTAS = "nexus_senhas_vistas", "Nexus · quem viu cada senha do livro de acessos das usinas"
ABA_VISTAS = "fato_senha_vista"
CAB_VISTAS = ("id", "instante", "data_id", "pessoa_hmac", "usina_id", "cliente_id", "pacote_id", "dados_cifrados")
TTL_S = 60
FORMATO = "z1:"                 # zlib + base85 do JSON enxuto; outro formato ganha outro prefixo
ESPERA_LOTE_S = 60              # as senhas vistas esperam um minuto e vão juntas ao banco
PERDA_MAX = 0.5                 # a planilha com menos da metade dos acessos do livro não grava por cima
PARTES_MAX = 12                 # "Usina 1 a 12": mais que isso não é lista de usinas
_BRT = timezone(timedelta(hours=-3))
_UTC = "%Y-%m-%dT%H:%M:%SZ"
_TRAVA, _TRAVA_VISTAS = threading.Lock(), threading.Lock()
_CACHE: dict = {}
_LOTE = {"em_curso": False}
_CAMPOS = ("bloco", "nome", "acesso", "endereco", "usuario", "senha", "nota")
Recusada = PL.Recusada


def limpar() -> None:
    _CACHE.clear()
    _LOTE["em_curso"] = False


def _txt(v) -> str:
    return "" if v is None else str(v).strip()


def _int(v) -> int | None:
    try:
        return int(float(v)) if _txt(v) else None
    except (TypeError, ValueError):
        return None


def _norm(s) -> str:
    """Para casar o nome da aba com o do cliente: sem acento, sem caixa, a pontuação vira espaço."""
    t = unicodedata.normalize("NFD", _txt(s)).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


def _cofre():
    chave = current_app.config.get("NEXUS_CHAVE_CADASTRO")
    if not chave:
        raise Recusada("Este Nexus não tem a chave do cadastro (NEXUS_CHAVE_CADASTRO): sem ela o livro de acessos não "
                       "abre nem grava")
    from .cifra import Cofre
    return Cofre(chave)


# ── o pacote: uma aba inteira num texto só ────────────────────────────────────────────
def pacote_id(aba: str) -> str:
    return hashlib.sha1(_norm(aba).encode("utf-8")).hexdigest()[:12]


def _ctx(pid: str) -> str:
    return f"banco/acessos_usina/{pid}"


def empacotar(cofre, pid: str, aba: str, titulo: str, itens: list[dict]) -> str:
    """Os acessos de uma aba: JSON enxuto (listas, sem o nome do campo a cada linha), zlib, base85 e a cifra estável. A
    linha da planilha fica de fora: uma linha inserida no alto da aba mudaria o texto de todos sem mudar acesso nenhum."""
    corpo = json.dumps({"a": aba, "t": titulo, "i": [[x.get(c) or "" for c in _CAMPOS] for x in itens]},
                       ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    texto = FORMATO + base64.b85encode(zlib.compress(corpo, 9)).decode("ascii")
    return cofre.cifrar_estavel(texto, _ctx(pid))


def desempacotar(cofre, linha: dict) -> dict:
    """{"aba", "titulo", "itens": [dict]} da linha do livro. Cifra que não confere sobe `CifraErro`."""
    texto = cofre.decifrar(linha["conteudo_cifrado"], _ctx(_txt(linha.get("pacote_id"))))
    if not texto.startswith(FORMATO):
        raise Recusada("O livro de acessos está num formato que este Nexus não lê")
    d = json.loads(zlib.decompress(base64.b85decode(texto[len(FORMATO):])).decode("utf-8"))
    return {"aba": d.get("a") or "", "titulo": d.get("t") or "",
            "itens": [dict(zip(_CAMPOS, i)) for i in d.get("i") or []]}


def _marca(item: dict) -> str:
    """A impressão do acesso (sem a senha): o "Mostrar" de uma página aberta antes de um envio não devolve a senha de
    outro acesso que foi parar no mesmo lugar da lista."""
    corpo = "\x00".join(_txt(item.get(c)) for c in ("bloco", "nome", "acesso", "endereco", "usuario"))
    return hashlib.sha1(corpo.encode("utf-8")).hexdigest()[:8]


# ── ler ─────────────────────────────────────────────────────────────────────────────
def _ler_banco(base: str, sessao, livro: str, aba: str) -> list[dict]:
    a = livros.abas(base, sessao, livro)
    return livros._linhas(base, sessao, a[aba]) if aba in a else []


def ler(forcar: bool = False) -> dict:
    """{"linhas", "em", "erro"} do livro (as linhas cifradas), guardado por 1 minuto. Banco fora: a última leitura boa
    com o erro."""
    g = _CACHE.get("livro")
    if g and not forcar and time.time() - g["em"] < TTL_S:
        return g
    try:
        base, sessao = _banco()
        linhas = _ler_banco(base, sessao, LIVRO, ABA)
    except Exception as ex:      # noqa: BLE001 — banco fora: a aba diz que não leu
        erro = f"{type(ex).__name__}: {str(ex)[:160]}"
        return dict(g, erro=erro) if g else {"linhas": [], "em": 0, "erro": erro}
    g = {"linhas": linhas, "em": time.time(), "erro": ""}
    _CACHE["livro"] = g
    return g


def _abertos(cofre, linhas: list[dict]) -> list[dict]:
    """Cada pacote decifrado, na memória só enquanto a conta dura (a senha não fica guardada em claro no processo)."""
    out = []
    for l in linhas:
        d = desempacotar(cofre, l)
        out.append(dict(d, pacote_id=_txt(l.get("pacote_id")), cliente_id=_int(l.get("cliente_id")),
                        atualizado_em=_txt(l.get("atualizado_em"))))
    return out


_ROMANO = {"I": 1, "V": 5, "X": 10}
_PARADA = {"de", "do", "da", "dos", "das", "e"}


def _numero(t: str) -> int:
    if t.isdigit():
        return int(t)
    v = 0
    for a, b in zip(t, t[1:] + " "):
        v += -_ROMANO[a] if b != " " and _ROMANO[a] < _ROMANO[b] else _ROMANO[a]
    return v


def _lista(nome: str) -> tuple[str, list[int]]:
    """("Guatambu", [1, 2, 3, 4]) de "Guatambu 1,2,3 e 4" ou de "Guatambu 1 a 4" (o cadastro também escreve assim);
    ("Tucano", [1]) de "Tucano 1"; (o nome, []) quando não há número no fim."""
    nome = _txt(nome)
    m = re.match(r"^(.*?\D)\s*((?:\d+|[IVX]+)(?:\s*(?:,|/|&|\be\b|\ba\b|-|–)\s*(?:\d+|[IVX]+))+)\s*$", nome)
    if not m:
        um = re.match(r"^(.*?[^\dIVX\s].*?)\s+(\d+|[IVX]+)$", nome) or re.match(r"^(.*?\D)(\d+)$", nome)
        return (um.group(1).strip(" ,-–"), [_numero(um.group(2))]) if um else (nome, [])
    nums, faixa = [], False
    for t in re.findall(r"\d+|[IVX]+|,|/|&|\be\b|\ba\b|-|–", m.group(2)):
        if t in ("a", "-", "–"):
            faixa = True
        elif t in (",", "/", "&", "e"):
            faixa = False
        else:
            n = _numero(t)
            if faixa and nums and 0 < n - nums[-1] <= PARTES_MAX:
                nums.extend(range(nums[-1] + 1, n + 1))
            else:
                nums.append(n)
            faixa = False
    return m.group(1).strip(" ,-–"), nums[:PARTES_MAX]


def _partes(nome: str) -> list[str]:
    """"Guatambu 1,2,3 e 4" -> ["Guatambu 1", ..., "Guatambu 4"]. Sem lista no fim do nome, nada."""
    base, nums = _lista(nome)
    return [f"{base} {n}" for n in nums] if base and len(nums) > 1 else []


def _sem_resto(nome: str) -> str:
    """O nome sem o que vem entre parênteses e sem o que vem depois de " - " ("Macaíba - CFTV" é a Macaíba)."""
    return re.sub(r"\s+[-–]\s.*$", "", re.sub(r"\([^)]*\)", " ", _txt(nome))).strip()


def _chave(nome: str) -> tuple[str, frozenset]:
    """(o nome sem número, sem "de/do/da"; os números do fim): "Córrego do Sapucaia 1 e 2" e "Córrego de Sapucaia" têm
    a mesma base."""
    base, nums = _lista(_sem_resto(nome))
    return " ".join(w for w in _norm(base).split() if w not in _PARADA), frozenset(nums)


def ligar(nomes, validas, nome: str, do_cliente: dict | None = None) -> list[int]:
    """As usinas (entre as `validas`, as mobilizadas) de um nome da planilha:
    1. o nome inteiro pela regra do cadastro (`Nomes.usina`: o de-para e o nome do cadastro), e sem o resto (" - ...");
    2. a lista no fim do nome, parte a parte ("Nova Londrina 1 e 2" liga às duas);
    3. entre as usinas do CLIENTE da aba (`do_cliente` = {usina_id: nome}): a de mesma base cujo número bate, ou sem
       número num dos lados ("Tucano" são a Tucano 1 e a 2; "Guatambu 1,2,3 e 4" é a "Guatambu 1 a 4" do cadastro;
       "Junco 1" é a "Junco"); sem nenhuma, a ÚNICA cujo nome começa pela base ("Ipixuna" é a "Ipixuna do Pará 1").
    Nome que não liga = lista vazia (nada de chutar): o acesso fica à vista no pé da aba."""
    nome = _txt(nome)
    if not nome:
        return []
    for tentativa in (nome, _sem_resto(nome)):
        uid = nomes.usina(tentativa)[0]
        if uid in validas:
            return [uid]
    out = []
    for parte in _partes(_sem_resto(nome)):
        uid = nomes.usina(parte)[0]
        if uid in validas and uid not in out:
            out.append(uid)
    if out or not do_cliente:
        return out
    base, nums = _chave(nome)
    if not base:
        return []
    chaves = {uid: _chave(n) for uid, n in do_cliente.items() if uid in validas}

    def bate(nu):
        return not nums or not nu or bool(nums & nu)
    iguais = [uid for uid, (bu, nu) in chaves.items() if bu == base and bate(nu)]
    if iguais:
        return iguais if len(iguais) <= PARTES_MAX else []
    comecam = [uid for uid, (bu, nu) in chaves.items() if bu.startswith(base + " ") and bate(nu)]
    return comecam if len(comecam) == 1 else []


def _cliente_da_aba(nome_cliente: dict, aba: str, titulo: str) -> int | None:
    """O cliente do cadastro cujo nome está no nome da aba ou no título dela ("O&M - THOPEN"); sem isso, o cliente cujo
    nome começa pelo nome da aba. Dois que servem = nenhum (o acesso fica sem cliente, à vista no pé da aba)."""
    a, t = f" {_norm(aba)} ", f" {_norm(titulo)} "
    dentro = [(len(_norm(n)), cid) for cid, n in nome_cliente.items() if cid and _norm(n)
              and (f" {_norm(n)} " in a or f" {_norm(n)} " in t)]
    if dentro:
        maior = max(x[0] for x in dentro)
        achados = {cid for tam, cid in dentro if tam == maior}
        return next(iter(achados)) if len(achados) == 1 else None
    comeca = {cid for cid, n in nome_cliente.items() if cid and a.strip() and f" {_norm(n)} ".startswith(a)}
    return next(iter(comeca)) if len(comeca) == 1 else None


def _publico(pid: str, n: int, item: dict) -> dict:
    """O acesso como a página recebe: SEM a senha e SEM a nota (só se existem); `r` é o que o "Mostrar" manda de volta."""
    return {"s": item["acesso"], "e": item["endereco"], "u": item["usuario"], "o": item["nome"],
            "p": bool(item["senha"] or item["nota"]), "r": f"{pid}.{n}.{_marca(item)}"}


def _distribuir(pacotes: list[dict], b) -> dict:
    """Cada acesso no lugar dele: da usina (o nome liga), do cliente (bloco de portais numa aba de cliente) ou solto.
    O acesso do cliente aparece na ficha das usinas dele: o do cliente SEM usina mobilizada não teria ficha onde aparecer
    e fica solto, à vista (prova de 14/12/2026 com a planilha real: os 5 portais da Sal Energia sumiam da tela)."""
    from ..campo.responsaveis import Nomes
    nomes, validas = Nomes(b), b.mobilizadas
    do_cliente = collections.defaultdict(dict)
    for uid, u in validas.items():
        do_cliente[_int(u.get("cliente_id"))][uid] = _txt(u.get("nome"))
    por_usina, por_cliente, soltos = collections.defaultdict(list), collections.defaultdict(list), []
    for p in pacotes:
        cliente = b.nome_cliente.get(p["cliente_id"], "") if p["cliente_id"] else ""
        vistos = {}
        for n, item in enumerate(p["itens"]):
            pub = _publico(p["pacote_id"], n, item)
            if item["bloco"] == PL.SOLTO:
                uids = []
            else:
                if item["nome"] not in vistos:
                    vistos[item["nome"]] = ligar(nomes, validas, item["nome"], do_cliente.get(p["cliente_id"]))
                uids = vistos[item["nome"]]
            if uids:
                for uid in uids:
                    por_usina[uid].append(pub)
            elif item["bloco"] == PL.PORTAL and cliente and do_cliente.get(p["cliente_id"]):
                por_cliente[cliente].append(pub)
            else:
                soltos.append(dict(pub, a=p["aba"]))
    return {"por_usina": dict(por_usina), "por_cliente": dict(por_cliente), "soltos": soltos}


def indice(b) -> dict:
    """O que a aba Usinas desenha, sem segredo nenhum: {"ok", "por_usina": {usina_id: [acesso]}, "por_cliente": {nome do
    cliente: [acesso]}, "soltos", "total", "com_senha", "pacotes", "atualizado_em", "vazio"}. Sem a chave ou com o banco
    fora, `ok` False com o motivo."""
    try:
        cofre = _cofre()
    except Recusada as ex:
        return {"ok": False, "motivo": str(ex)}
    g = ler()
    if g["erro"] and not g["linhas"]:
        return {"ok": False, "motivo": "O livro de acessos não foi lido agora."}
    from .cifra import CifraErro
    try:
        pacotes = _abertos(cofre, g["linhas"])
    except (CifraErro, ValueError, KeyError) as ex:
        current_app.logger.error("livro de acessos: pacote ilegível (%s)", type(ex).__name__)
        return {"ok": False, "motivo": "O livro de acessos não abriu com a chave deste Nexus."}
    d = _distribuir(pacotes, b)
    itens = [i for p in pacotes for i in p["itens"]]
    ultimo = max((p["atualizado_em"] for p in pacotes), default="")
    return {"ok": True, **d, "total": len(itens), "com_senha": sum(1 for i in itens if i["senha"]),
            "pacotes": len(pacotes), "vazio": not pacotes, "atualizado_em": _dia(ultimo),
            "atrasado": "A leitura de agora falhou." if g["erro"] else ""}


def _dia(instante: str) -> str:
    try:
        return datetime.strptime(instante, _UTC).replace(tzinfo=timezone.utc).astimezone(_BRT).strftime("%d/%m/%Y")
    except ValueError:
        return ""


def revelar(ref: str) -> dict:
    """A senha e a nota de UM acesso, pelo `r` que a página recebeu: {"senha", "nota", "acesso", "nome", "pacote_id",
    "cliente_id"}. O livro que mudou desde que a página abriu recusa (a pessoa recarrega)."""
    m = re.fullmatch(r"([0-9a-f]{12})\.(\d{1,5})\.([0-9a-f]{8})", _txt(ref))
    if not m:
        raise Recusada("Pedido sem o acesso: recarregue a página")
    pid, n, marca = m.group(1), int(m.group(2)), m.group(3)
    linha = next((l for l in ler()["linhas"] if _txt(l.get("pacote_id")) == pid), None)
    if linha is None:
        raise Recusada("O livro de acessos mudou desde que a página abriu: recarregue a página")
    from .cifra import CifraErro
    try:
        itens = desempacotar(_cofre(), linha)["itens"]
    except (CifraErro, ValueError, KeyError):
        raise Recusada("O livro de acessos não abriu com a chave deste Nexus") from None
    if n >= len(itens) or _marca(itens[n]) != marca:
        raise Recusada("O livro de acessos mudou desde que a página abriu: recarregue a página")
    i = itens[n]
    return {"senha": i["senha"], "nota": i["nota"], "acesso": i["acesso"], "nome": i["nome"], "pacote_id": pid,
            "cliente_id": _int(linha.get("cliente_id"))}


# ── o envio da planilha ────────────────────────────────────────────────────────────�
def _montar(lido: dict, b, cofre, quem_hmac: str, agora: datetime, antes: list[dict]) -> list[dict]:
    """As linhas do livro a partir da planilha lida. A aba cujo texto cifrado não mudou leva a linha de ANTES inteira (a
    data e quem enviou de quando ela mudou): a API não ganha versão nova do que ficou igual."""
    de_antes = {_txt(l.get("pacote_id")): l for l in antes}
    por_aba = collections.defaultdict(list)
    for a in lido["acessos"]:
        por_aba[a["aba"]].append(a)
    linhas = []
    for info in lido["abas"]:
        itens = por_aba[info["aba"]]
        pid = pacote_id(info["aba"])
        cifra = empacotar(cofre, pid, info["aba"], info["titulo"], itens)
        cid = _cliente_da_aba(b.nome_cliente, info["aba"], info["titulo"])
        velha = de_antes.get(pid)
        if velha and velha.get("conteudo_cifrado") == cifra and _int(velha.get("cliente_id")) == cid:
            linhas.append({c: velha.get(c) for c in CAB})
            continue
        linhas.append({"pacote_id": pid, "atualizado_em": agora.strftime(_UTC),
                       "data_id": int(agora.astimezone(_BRT).strftime("%Y%m%d")), "cliente_id": cid,
                       "acessos": len(itens), "com_senha": sum(1 for i in itens if i["senha"]),
                       "pessoa_hmac": quem_hmac, "conteudo_cifrado": cifra})
    return linhas


def _resumo(lido: dict, linhas: list[dict], antes: list[dict], b, cofre) -> dict:
    """O que a conferência mostra: contagens e nomes da planilha, NUNCA senha, usuário nem endereço."""
    de_antes = {_txt(l.get("pacote_id")): l for l in antes}
    novos = {l["pacote_id"] for l in linhas}
    d = _distribuir(_abertos(cofre, linhas), b)
    por_pid = {pacote_id(i["aba"]): i for i in lido["abas"]}
    abas = []
    for l in linhas:
        velha = de_antes.get(l["pacote_id"])
        abas.append({"aba": por_pid[l["pacote_id"]]["aba"], "acessos": l["acessos"], "com_senha": l["com_senha"],
                     "cliente": b.nome_cliente.get(l["cliente_id"], "") if l["cliente_id"] else "",
                     "situacao": "nova" if velha is None else
                     "igual" if velha.get("conteudo_cifrado") == l["conteudo_cifrado"] else "muda"})
    return {"abas": abas, "fora": lido["fora"], "total": len(lido["acessos"]),
            "com_senha": sum(1 for a in lido["acessos"] if a["senha"]),
            "total_antes": sum(_int(l.get("acessos")) or 0 for l in antes),
            "somem": len([p for p in de_antes if p not in novos]),
            "usinas_com_acesso": len(d["por_usina"]), "do_cliente": sum(len(v) for v in d["por_cliente"].values()),
            "soltos": sorted({(s["a"], s["o"]) for s in d["soltos"]}),
            "mudam": sum(1 for a in abas if a["situacao"] != "igual")}


def conferir(conteudo: bytes, b) -> dict:
    """O que entraria, sem gravar nada."""
    cofre = _cofre()
    lido = PL.ler_arquivo(conteudo)
    antes = ler(forcar=True)["linhas"]
    linhas = _montar(lido, b, cofre, "", datetime.now(timezone.utc), antes)
    return _resumo(lido, linhas, antes, b, cofre)


def _quem(usuario) -> dict:
    email = _txt((usuario or {}).get("email")).lower()
    if not email:
        raise Recusada("Entre com o seu login (Microsoft ou Fracttal) para gravar: a senha de administrador não diz quem "
                       "é a pessoa")
    from .ligacao_campo import codigo_da_pessoa
    cod = codigo_da_pessoa(current_app.config.get("NEXUS_PESSOA_HMAC"), email)
    if not cod:
        raise Recusada("Este Nexus não tem a chave do código da pessoa (NEXUS_PESSOA_HMAC)")
    if not current_app.config.get("GRIDCO_SQL_TOKEN"):
        raise Recusada("Este Nexus não tem a chave de gravação do banco (GRIDCO_SQL_TOKEN)")
    return {"email": email, "hmac": cod}


def gravar(conteudo: bytes, usuario, b, quando: datetime | None = None) -> dict:
    """Troca o livro pelo que a planilha traz e devolve o mesmo resumo da conferência, com `gravadas` (as abas que
    mudaram; a mesma planilha duas vezes não grava nada). A planilha com menos da metade dos acessos do livro é recusada:
    arquivo errado ou pela metade não apaga as senhas que já estão lá."""
    quem = _quem(usuario)
    cofre = _cofre()
    lido = PL.ler_arquivo(conteudo)
    with _TRAVA:
        base, sessao = _banco()
        token = current_app.config["GRIDCO_SQL_TOKEN"]
        antes = _ler_banco(base, sessao, LIVRO, ABA)
        if not antes and livros.existe(LIVRO, base=base, token=token, sessao=sessao):
            raise livros.GravacaoRecusada(f"{LIVRO}: o livro não veio na leitura do banco; não gravo por cima (tente de "
                                          "novo em instantes)")
        linhas = _montar(lido, b, cofre, quem["hmac"], (quando or datetime.now(timezone.utc)), antes)
        res = _resumo(lido, linhas, antes, b, cofre)
        if res["total"] < res["total_antes"] * PERDA_MAX:
            raise Recusada(f"A planilha tem {res['total']} acessos e o livro tem {res['total_antes']}: parece o arquivo "
                           "errado ou pela metade. Nada foi gravado")
        res["gravadas"] = res["mudam"] + res["somem"]
        if res["gravadas"]:
            livros.publicar(LIVRO, NOME_LIVRO, {ABA: (list(CAB), [[l.get(c) for c in CAB] for l in linhas])},
                            base=base, token=token, sessao=sessao)
        limpar()
    return res


# ── quem viu cada senha ──────────────────────────────────────────────────────────────
def _fila(app):
    f = app.extensions.get("nexus_acessos_fila")
    if f is None:
        from ..campo.equipe.jornal import Fila
        from .ligacoes import pasta_dados
        f = Fila(pasta_dados(app.config) / "acessos" / "fila_senhas_vistas.jsonl", _cofre(), "acessos/fila/vistas")
        app.extensions["nexus_acessos_fila"] = f
    return f


def registrar_vista(app, usuario, usina_id, item: dict, quando: datetime | None = None) -> None:
    """A linha de quem viu, no jornal em disco, ANTES de a senha sair do servidor. O disco que falha sobe `OSError`, e a
    rota não entrega a senha. A senha de administrador não diz quem é a pessoa: a linha vai sem o código, com isso
    escrito no que vai cifrado."""
    from .ligacao_campo import codigo_da_pessoa
    email = _txt((usuario or {}).get("email")).lower()
    agora = (quando or datetime.now(timezone.utc)).astimezone(timezone.utc)
    vid = "V" + uuid.uuid4().hex[:11]
    dados = {"nome": " ".join(_txt((usuario or {}).get("nome")).split()) or email or "Senha de administrador",
             "email": email, "acesso": item.get("acesso") or "", "rotulo": item.get("nome") or ""}
    linha = {"id": vid, "instante": agora.strftime(_UTC), "data_id": int(agora.astimezone(_BRT).strftime("%Y%m%d")),
             "pessoa_hmac": codigo_da_pessoa(app.config.get("NEXUS_PESSOA_HMAC"), email) or "",
             "usina_id": _int(usina_id), "cliente_id": item.get("cliente_id"), "pacote_id": item.get("pacote_id") or "",
             "dados_cifrados": _cofre().cifrar(json.dumps(dados, ensure_ascii=False, separators=(",", ":")),
                                               f"banco/senhas_vistas/{vid}")}
    _fila(app).acrescentar([[linha[c] for c in CAB_VISTAS]])


def descarregar(app) -> int:
    """Leva ao banco as linhas do jornal: relê o livro, junta as que ele não tem (pelo id) e publica; deu certo, o jornal
    é aparado; falhou, elas voltam à fila. Devolve quantas foram."""
    with _TRAVA_VISTAS:
        fila = _fila(app)
        novas = fila.retirar()
        if not novas:
            return 0
        try:
            base, sessao = _banco()
            token = app.config["GRIDCO_SQL_TOKEN"]
            no_banco = _ler_banco(base, sessao, LIVRO_VISTAS, ABA_VISTAS)
            if not no_banco and livros.existe(LIVRO_VISTAS, base=base, token=token, sessao=sessao):
                raise livros.GravacaoRecusada(f"{LIVRO_VISTAS}: o livro não veio na leitura do banco")
            tem = {_txt(r.get("id")) for r in no_banco}
            faltam = [l for l in novas if _txt(l[0]) not in tem]
            if faltam:
                livros.publicar(LIVRO_VISTAS, NOME_VISTAS,
                                {ABA_VISTAS: (list(CAB_VISTAS), [[r.get(c) for c in CAB_VISTAS] for r in no_banco] + faltam)},
                                base=base, token=token, sessao=sessao)
        except Exception:
            fila.devolver(novas)
            raise
        fila.confirmar(novas)
        _CACHE.pop("vistas", None)
        return len(novas)


def agendar(app) -> bool:
    """Com linha esperando no jornal, começa (uma por vez) a thread que espera o lote e descarrega. Nunca nos testes.
    True = começou."""
    if app.config.get("TESTING") or _LOTE["em_curso"]:
        return False
    try:
        if not _fila(app).pendentes():
            return False
    except Exception:            # noqa: BLE001 — sem a chave ou sem o disco não há o que levar
        return False
    _LOTE["em_curso"] = True

    def lote():
        try:
            time.sleep(ESPERA_LOTE_S)
            with app.app_context():
                descarregar(app)
        except Exception as ex:  # noqa: BLE001 — banco fora: as linhas seguem no jornal para a próxima
            app.logger.warning("senhas vistas: o lote não foi ao banco (%s)", type(ex).__name__)
        finally:
            _LOTE["em_curso"] = False
    threading.Thread(target=lote, name="nexus-senhas-vistas", daemon=True).start()
    return True


def vistas(app, b, limite: int = 40) -> dict:
    """As últimas senhas mostradas, para o administrador: {"linhas": [{"quando", "quem", "usina", "acesso"}], "erro"}.
    Junta o que ainda está no jornal com o que o banco tem (guardado por 1 minuto)."""
    cofre = _cofre()
    g = _CACHE.get("vistas")
    erro = ""
    if not g or time.time() - g["em"] > TTL_S:
        try:
            base, sessao = _banco()
            g = {"linhas": _ler_banco(base, sessao, LIVRO_VISTAS, ABA_VISTAS), "em": time.time()}
            _CACHE["vistas"] = g
        except Exception as ex:  # noqa: BLE001 — banco fora: mostra o que o jornal tem
            erro = type(ex).__name__
            g = g or {"linhas": [], "em": 0}
    todas = {_txt(l.get("id")): l for l in g["linhas"]}
    for l in _fila(app).pendentes():
        todas.setdefault(_txt(l[0]), dict(zip(CAB_VISTAS, l)))
    from .cifra import CifraErro
    out = []
    for l in sorted(todas.values(), key=lambda x: _txt(x.get("instante")), reverse=True)[:limite]:
        try:
            d = json.loads(cofre.decifrar(l["dados_cifrados"], f"banco/senhas_vistas/{_txt(l.get('id'))}"))
        except (CifraErro, ValueError, KeyError, TypeError):
            d = {}
        try:
            quando = datetime.strptime(_txt(l.get("instante")), _UTC).replace(tzinfo=timezone.utc).astimezone(_BRT)
        except ValueError:
            quando = None
        u = b.por_id.get(_int(l.get("usina_id"))) or {}
        out.append({"quando": quando.strftime("%d/%m/%Y %H:%M") if quando else "", "quem": d.get("nome") or "",
                    "usina": _txt(u.get("nome")) or d.get("rotulo") or "", "acesso": d.get("acesso") or ""})
    return {"linhas": out, "total": len(todas), "erro": erro}
