"""A versão no ar e as atualizações, no Início (13/10/2026).

Levi, à tarde: "Quero que no início do Nexus diga quando foi o último commit para eu acompanhar se está realmente subindo
automático para o server". À noite, o cartão ficou só com isso ("tire as informações de github, preso em 24hrs e essas
observações abaixo do commit") e ganhou a aba de baixo ("Inclua no início uma sub aba de atualizações mostrando as
últimas atualizações dos commits e o que mudou! Ao clicar em versão no ar já leva para lá!"):

- o cartão "Versão no ar": a hora do commit em execução, o commit curto (o mesmo do /saude) e desde quando ESTE processo
  está no ar (o deploy reinicia o Nexus: é a hora em que a versão entrou). Clicar leva às Atualizações;
- a aba **Atualizações** (`/?aba=atualizacoes`): só as NOVIDADES, as CORREÇÕES e o DESEMPENHO (`feat`, `fix` e `perf`;
  19/10/2026, Levi: "deixe só novidade e correção"), de UM mês por vez, o atual no padrão (12/11/2026, Levi: "sempre
  filtrado no mês atual, que dê para filtrar em outros meses também"; até ali, os últimos 60 dias), do mais novo, por
  dia, com a área e o que mudou (o título e, aberto, o resto da mensagem em tópicos, sem a prova nem a coautoria:
  `blocos`). O corte do mês é na hora do pedido (`da_aba`): o processo pode ficar dias no ar. O "no ar" marca o commit
  em execução, que pode nem estar na lista (uma documentação). Sem horários (14/10/2026, Levi: "Esconda os horários!"):
  o dia agrupa. Ao lado, um cartão por pessoa com os commits dela no mês (`pessoas`), que filtra a lista no clique.
  Desde 01/12/2026 o mês anterior e o seguinte ficam À VISTA, com quantas atualizações têm (`vizinhos`): no dia 1 o
  mês atual vinha quase vazio e a troca de mês morava dentro do botão Filtros (Levi, com a tela de dezembro: "cadê meus
  commits antigos???"; novembro tinha 746).

Tudo sai do git da própria pasta (no servidor, a /opt/nexus, do usuário do serviço), lido uma vez por processo: cada
deploy reinicia o Nexus, e a lista nova vem junto. Sem git (a vitrine estática, uma pasta copiada), o cartão diz "—" e a
aba diz que não há histórico. A conferência com o GitHub que existiu à tarde saiu junto com o semáforo.

Desde 09/12/2026 a lista junta o git da PLATAFORMA de Performance (Levi, na aba: "está mostrando mesmo todos os commits
de ontem, que só está aparecendo 6, sendo que eu fiz várias coisas de performance e não está aparecendo"; os 6 eram
exatamente os do Nexus em 08/12, e os 7 da Performance do mesmo dia moram no repositório da plataforma). A plataforma
entrega o git log dela em `/api/atualizacoes`, pela ponte de leitura (`historico_da_plataforma`, cache de 10 min; a
falha volta em 1 min), e cada commit leva o sistema ("Nexus" ou "Performance") na etiqueta. Sem a ponte, ou com a
plataforma fora, a aba mostra o do Nexus e DIZ que o da Performance não veio.
"""
import os
import re
import unicodedata
import subprocess
import threading
import time
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

_BRT = timezone(timedelta(hours=-3))
# importado pelo create_app: é a hora em que este processo subiu (cada deploy reinicia o Nexus)
NO_AR_DESDE = datetime.now(_BRT)
# o git lê no máximo LIMITE_HISTORICO commits (o repositório tinha 1.209 em 12/11/2026, 43 dias depois do primeiro)
# a aba mostra UM mês por vez desde 12/11/2026 (Levi: "sempre filtrado no mês atual, que dê para filtrar em outros meses
# também"; até ali, os últimos 60 dias): o histórico carrega o que há para trás, até HISTORICO_DIAS
HISTORICO_DIAS = 400
MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro",
         "dezembro")
TIPOS_NA_ABA = ("feat", "fix", "perf")     # o desempenho desde 24/10/2026 (o Levi não viu a correção da lentidão)
LIMITE_HISTORICO = 20000
_PASTA = os.path.dirname(os.path.abspath(__file__))
# o tipo do commit ("feat(base): ...") como a pessoa entende
TIPOS = {"feat": "Novidade", "fix": "Correção", "perf": "Desempenho", "docs": "Documentação", "chore": "Manutenção",
         "test": "Teste", "refactor": "Ajuste interno", "style": "Visual", "revert": "Desfeito"}
_TITULO = re.compile(r"^(?P<tipo>[a-z]+)(?:\((?P<area>[^)]*)\))?!?:\s*(?P<texto>.+)$")
_TRAILER = ("co-authored-by:", "signed-off-by:")
# o parágrafo da prova (os testes que provam a mudança) é para quem revisa o código, não para quem lê a aba (14/10/2026,
# Levi: "Não precisa desse Prova!")
_PROVA = re.compile(r"^provas?\b", re.I)
_MARCADOR = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")


def blocos(corpo: str) -> list[dict]:
    """O corpo do commit pronto para ler (14/10/2026, Levi: "Esse 'O que mudou em detalhe' está muito feio e bagunçado,
    poderia pontuar mais bonito"): [{"tipo": "pedido" | "lista" | "paragrafo", "texto" | "itens"}]. O texto do commit é
    quebrado a cada ~120 colunas: as linhas de um parágrafo ou de um item viram uma só. O 1º parágrafo que cita o pedido
    ("Levi, 14/10/2026: ...") é o pedido; "- " abre um item da lista (a linha seguinte sem marcador continua o item); o
    parágrafo da prova e as linhas de coautoria saem."""
    out = []
    for bloco in re.split(r"\n\s*\n", str(corpo or "").strip()):
        linhas = [x for x in bloco.splitlines() if x.strip() and not x.strip().lower().startswith(_TRAILER)]
        if not linhas or _PROVA.match(linhas[0].strip()):
            continue
        if _MARCADOR.match(linhas[0]):
            itens = []
            for x in linhas:
                if _MARCADOR.match(x):
                    itens.append(_MARCADOR.sub("", x, count=1).strip())
                elif itens:
                    itens[-1] += " " + x.strip()
            out.append({"tipo": "lista", "itens": itens})
            continue
        texto = " ".join(x.strip() for x in linhas)
        pedido = not out and re.match(r"^Levi\b", texto)
        out.append({"tipo": "pedido" if pedido else "paragrafo", "texto": texto})
    return out


def _git(*args, timeout: float = 5) -> str:
    # GIT_TERMINAL_PROMPT=0: sem acesso, o git falha em vez de esperar uma senha que ninguém vai digitar
    r = subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", timeout=timeout, cwd=_PASTA,
                       env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout or "o git falhou").strip()[:160])
    return r.stdout


def _data(iso) -> datetime | None:
    try:
        d = datetime.fromisoformat(str(iso).strip().replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(_BRT)


@lru_cache(maxsize=1)
def local() -> dict:
    """O commit em execução: {sha, em, assunto}. Sem git (ou fora de um clone), sha vazio e em None."""
    try:
        sha, em, assunto = (_git("log", "-1", "--format=%H%x1f%cI%x1f%s").strip().split("\x1f") + ["", "", ""])[:3]
    except (OSError, subprocess.SubprocessError, RuntimeError):
        return {"sha": "", "em": None, "assunto": ""}
    return {"sha": sha, "em": _data(em), "assunto": assunto}


def pessoa_de(nome) -> str:
    """A chave de quem fez o commit, pelo 1º nome do autor do git, sem acento nem caixa: "Fulano-1234" e "Fulano de Tal"
    (a mesma pessoa em duas contas do git, com e-mails diferentes) são "fulano". Duas pessoas com o mesmo 1º nome
    cairiam juntas: quando acontecer, a regra muda aqui."""
    t = unicodedata.normalize("NFKD", str(nome or "")).encode("ascii", "ignore").decode().lower().strip()
    m = re.match(r"[a-z]+", t)
    return m.group(0) if m else ""


def _item(sha: str, em: str, titulo: str, corpo: str, autor: str = "", pais: str = "") -> dict:
    m = _TITULO.match(titulo.strip())
    tipo, area, texto = (m.group("tipo"), (m.group("area") or "").strip(), m.group("texto")) if m else ("", "", titulo)
    # "Equipamentos das usinas liga pela aba - cada chave vai ..." = a manchete e o resto
    manchete, _, resto = texto.partition(" - ")
    linhas = [x for x in corpo.splitlines() if not x.strip().lower().startswith(_TRAILER)]
    return {"sha": sha, "curto": sha[:7], "em": _data(em), "tipo": TIPOS.get(tipo, ""), "tipo_id": tipo if tipo in TIPOS else "",
            "area": area, "manchete": manchete.strip(), "resto": resto.strip(), "corpo": "\n".join(linhas).strip(),
            "detalhe": blocos(corpo), "autor": autor.strip(), "pessoa": pessoa_de(autor),
            "merge": len(pais.split()) > 1}


@lru_cache(maxsize=1)
def historico() -> tuple:
    """Os commits desta pasta dos últimos HISTORICO_DIAS dias, do mais novo: ({sha, curto, em, tipo, area, manchete,
    resto, corpo, autor, pessoa, merge}, ...). Vazio sem git. Uma leitura por processo (o deploy reinicia)."""
    try:
        # o autor e os pais vão no FIM do registro: quem lê só os 4 primeiros campos segue valendo
        saida = _git("log", f"--since={HISTORICO_DIAS}.days.ago", "-n", str(LIMITE_HISTORICO),
                     "--format=%H%x1f%cI%x1f%s%x1f%b%x1f%an%x1f%P%x1e", timeout=20)
    except (OSError, subprocess.SubprocessError, RuntimeError):
        return ()
    out = []
    for bloco in saida.split("\x1e"):
        partes = bloco.strip("\r\n").split("\x1f")
        if len(partes) >= 3 and partes[0].strip():
            out.append(_item(partes[0].strip(), partes[1], partes[2], partes[3] if len(partes) > 3 else "",
                             partes[4] if len(partes) > 4 else "", partes[5] if len(partes) > 5 else ""))
    return tuple(out)


# ── A plataforma de Performance na mesma lista (09/12/2026) ───────────────────────────────────────────────────────────
SISTEMA_NEXUS = "Nexus"
SISTEMA_PLATAFORMA = "Performance"
PLATAFORMA_TTL_S = 600          # a plataforma também só muda de lista quando sobe; 10 min poupam a ponte
PLATAFORMA_FALHA_TTL_S = 60     # a falha (ponte ocupada, plataforma reiniciando) tenta de novo logo
PLATAFORMA_TEMPO_S = 8          # a aba não fica presa esperando a plataforma: a ponte espera até 150 s noutros pedidos
_PLAT: dict = {"ts": 0.0, "ok": False, "itens": (), "erro": ""}
_PLAT_TRAVA = threading.Lock()


def limpar_plataforma() -> None:
    with _PLAT_TRAVA:
        _PLAT.update(ts=0.0, ok=False, itens=(), erro="")


def _ler_plataforma(cfg) -> tuple[tuple, str]:
    """(itens no formato de `_item`, com `sistema` = "Performance"; erro). Só vale a resposta com `X-Nexus-Leitura-Ok`
    (falha fechada, como a ponte e o de-para)."""
    from ..performance import ponte
    url, token = cfg.get("NEXUS_PLATAFORMA_URL"), cfg.get("NEXUS_PLATAFORMA_TOKEN")
    if not url or not token:
        return (), "a ponte com a plataforma não está ligada neste servidor"
    try:
        pedido = ponte.montar_pedido(url, token, "GET", "/api/atualizacoes", [], None, None)
        pedido["timeout"] = PLATAFORMA_TEMPO_S
        r = ponte.enviar(**pedido)
    except ponte.Ocupada:
        return (), "a ponte com a plataforma está ocupada"
    except Exception as ex:      # noqa: BLE001 — rede, tempo-limite: a aba diz, nada se inventa
        return (), f"a plataforma não respondeu ({type(ex).__name__})"
    if {str(k).lower(): v for k, v in r.headers.items()}.get("x-nexus-leitura-ok") != "1" or r.status_code != 200:
        return (), f"a plataforma não confirmou a leitura ({r.status_code})"
    try:
        j = r.json()
    except ValueError:
        return (), "resposta inesperada da plataforma"
    out = []
    for c in (j.get("commits") or []) if isinstance(j, dict) else []:
        if isinstance(c, dict) and str(c.get("sha") or "").strip():
            x = _item(str(c["sha"]).strip(), str(c.get("em") or ""), str(c.get("assunto") or ""),
                      str(c.get("corpo") or ""), str(c.get("autor") or ""), str(c.get("pais") or ""))
            x["sistema"] = SISTEMA_PLATAFORMA
            out.append(x)
    if not out:
        return (), str((j.get("erro") if isinstance(j, dict) else "") or "a plataforma não mandou commits")
    return tuple(out), ""


def historico_da_plataforma(cfg) -> tuple[tuple, str]:
    """(commits da plataforma, erro), com cache: 10 min depois de uma leitura boa, 1 min depois de uma falha. A falha
    que vem depois de uma leitura boa mantém a lista de antes (são commits de verdade, só não os mais novos) e diz o erro."""
    agora = time.monotonic()
    with _PLAT_TRAVA:
        ttl = PLATAFORMA_TTL_S if _PLAT["ok"] else PLATAFORMA_FALHA_TTL_S
        if _PLAT["ts"] and agora - _PLAT["ts"] < ttl:
            return _PLAT["itens"], _PLAT["erro"]
    itens, erro = _ler_plataforma(cfg)
    with _PLAT_TRAVA:
        if itens:
            _PLAT.update(ts=agora, ok=True, itens=itens, erro="")
        else:
            _PLAT.update(ts=agora, ok=False, erro=erro)
        return _PLAT["itens"], _PLAT["erro"]


def historico_com_a_plataforma(cfg) -> tuple[list, str]:
    """(o histórico do Nexus e o da plataforma numa lista só, do mais novo, cada um com o `sistema`; o erro da
    plataforma, "" quando veio). Os itens do `historico()` (em cache por processo) são copiados, nunca alterados."""
    plat, erro = historico_da_plataforma(cfg)
    todos = [dict(x, sistema=SISTEMA_NEXUS) for x in historico()] + list(plat)
    piso = datetime.min.replace(tzinfo=_BRT)
    todos.sort(key=lambda x: x.get("em") or piso, reverse=True)
    return todos, erro


def mes_de(d: datetime | None) -> str:
    return f"{d.year}-{d.month:02d}" if d else ""


def nome_do_mes(chave: str) -> str:
    """ "2026-11" -> "novembro de 2026"."""
    try:
        ano, mes = chave.split("-")
        return f"{MESES[int(mes) - 1]} de {ano}"
    except (ValueError, IndexError):
        return chave


def meses(itens, agora: datetime | None = None) -> list[tuple[str, str]]:
    """Os meses do filtro, do mais novo: os que têm commit no histórico e o mês atual (mesmo sem commit)."""
    chaves = {mes_de(x["em"]) for x in itens if x.get("em")} | {mes_de(agora or datetime.now(_BRT))}
    return [(k, nome_do_mes(k)) for k in sorted(chaves - {""}, reverse=True)]


def mes_pedido(valor, itens, agora: datetime | None = None) -> str:
    """O mês da aba: o pedido, se está na lista; senão o ATUAL (12/11/2026, Levi: "sempre filtrado no mês atual")."""
    atual = mes_de(agora or datetime.now(_BRT))
    return valor if valor in {k for k, _ in meses(itens, agora)} else atual


def da_aba(itens, mes: str, pessoas=()) -> list:
    """O que a aba Atualizações mostra: só novidade, correção e desempenho (19/10/2026, Levi: "deixe só novidade e
    correção"), do mês escolhido (12/11/2026: um mês por vez, o atual no padrão) e, com `pessoas` (as chaves de
    `pessoa_de`), só as delas."""
    quem = set(pessoas or ())
    return [x for x in itens if x["tipo_id"] in TIPOS_NA_ABA and x.get("em") is not None and mes_de(x["em"]) == mes
            and (not quem or x.get("pessoa") in quem)]


def vizinhos(itens, mes: str, agora: datetime | None = None) -> dict:
    """O mês anterior e o seguinte ao da aba, À VISTA no alto e no fim da lista (01/12/2026, Levi, com a tela de dezembro
    no dia 1: "cadê meus commits antigos???"): {"anterior": {mes, nome, n} | None, "seguinte": ...}, onde `n` conta o que
    a lista daquele mês mostra (`da_aba`, sem filtro de pessoa). Os meses são os do filtro (`meses`): o seguinte do mês
    passado é o atual, mesmo sem commit; o anterior do mais antigo, nenhum."""
    chaves = [k for k, _ in meses(itens, agora)]
    if mes not in chaves:
        return {"anterior": None, "seguinte": None}
    i = chaves.index(mes)

    def um(k):
        return {"mes": k, "nome": nome_do_mes(k), "n": len(da_aba(itens, k))} if k else None
    return {"anterior": um(chaves[i + 1] if i + 1 < len(chaves) else None), "seguinte": um(chaves[i - 1] if i else None)}


def pessoas(itens, mes: str) -> list[dict]:
    """Os cartões ao lado da aba (12/11/2026, Levi: "os cards de quantos commits as pessoas que estão mexendo no Nexus
    fizeram"): por pessoa, os commits do mês (todos os tipos, SEM os merges: juntar o trabalho de outro não é commit
    dela) e quantos deles são novidade, correção e desempenho (os que a lista mostra). Do que mais fez para o que menos.
    O nome é o do git: entre os nomes da mesma pessoa, o que parece nome de gente (com espaço, sem número)."""
    por: dict[str, dict] = {}
    for x in itens:
        k = x.get("pessoa") or ""
        if not k or x.get("merge") or not x.get("em") or mes_de(x["em"]) != mes:
            continue
        p = por.setdefault(k, {"chave": k, "nomes": {}, "commits": 0, **{t: 0 for t in TIPOS_NA_ABA}})
        p["commits"] += 1
        p["nomes"][x["autor"]] = p["nomes"].get(x["autor"], 0) + 1
        if x["tipo_id"] in TIPOS_NA_ABA:
            p[x["tipo_id"]] += 1
    out = []
    for p in por.values():
        de_gente = [n for n in p["nomes"] if " " in n and not any(c.isdigit() for c in n)]
        nome = max(de_gente, key=lambda n: p["nomes"][n]) if de_gente else p["chave"].capitalize()
        out.append({k: v for k, v in dict(p, nome=nome).items() if k != "nomes"})
    out.sort(key=lambda p: (-p["commits"], p["nome"]))
    return out


def _hora(d: datetime | None, agora: datetime) -> str:
    if d is None:
        return ""
    return d.strftime("%H:%M") if d.date() == agora.date() else d.strftime("%d/%m %H:%M")


# O commit que espera a vez de subir (16/11/2026, Levi: "1 reinício por hora"): no horário útil o `deploy/atualizar.sh`
# reinicia o Nexus no máximo uma vez por hora, e o push que chega antes disso espera. Ele grava em `.git/nexus-espera` o
# commit e até quando (`commit=`, `ate=` em epoch), e apaga na rodada que instala. Sem isto, quem empurrou e não viu o
# commit no /saude acharia que o deploy quebrou. Fora do servidor o arquivo não existe.
ARQ_ESPERA = None           # None = `pasta_do_git() / "nexus-espera"`; os testes põem um arquivo deles
ESPERA_VENCIDA_S = 600      # o reinício sai em até 2 min depois da hora (o timer); passou de 10, o aviso é velho


@lru_cache(maxsize=1)
def pasta_do_git() -> Path:
    """A pasta do git deste clone como o GIT a diz (`rev-parse --absolute-git-dir`), e não `<raiz>/.git` de cabeça. É
    nela que o `deploy/atualizar.sh` grava o que o Nexus mostra (`nexus-espera`, `nexus-teto`), pelo `git rev-parse
    --git-dir` dele. Num clone comum as duas são a mesma pasta; numa worktree, ou num clone com a pasta do git à parte, o
    `.git` da raiz é um ARQUIVO, e quem procurasse dentro dele não acharia nada, calado. O caso (16/11/2026): o Raio-X do
    servidor mostrava o teto de memória sem o "o deploy conferiu em ...", que sai do `nexus-teto`: o arquivo que o
    script grava a cada rodada não era achado. Sem git (a vitrine, a pasta copiada), `<raiz>/.git`."""
    try:
        p = _git("rev-parse", "--absolute-git-dir").strip()
        if p:
            return Path(p)
    except (OSError, subprocess.SubprocessError, RuntimeError):
        pass
    return Path(__file__).resolve().parents[2] / ".git"


def espera_do_deploy() -> dict | None:
    """{"curto", "sobe_as" (HH:MM de Brasília)} do commit que espera o próximo reinício; None sem espera, com o arquivo
    ilegível ou com a hora vencida há mais de 10 min (o timer parado não deixa o aviso para sempre). A chave é `curto`, e
    não `commit`: o `deploy/atualizar.sh` acha o commit no ar pelo `"commit"` do /saude, e um segundo o confundiria."""
    try:
        arq = ARQ_ESPERA or pasta_do_git() / "nexus-espera"
        d = dict(x.split("=", 1) for x in arq.read_text(encoding="utf-8").splitlines() if "=" in x)
        commit, ate = d["commit"].strip(), int(d["ate"])
    except (OSError, KeyError, ValueError):
        return None
    if not commit or time.time() - ate > ESPERA_VENCIDA_S:
        return None
    return {"curto": commit[:12], "sobe_as": datetime.fromtimestamp(ate, _BRT).strftime("%H:%M")}


def cartao(app) -> dict:  # noqa: ARG001 — o app fica na assinatura: é quem chama, e a casca passa sempre
    """O que o cartão do Início mostra: a hora do commit, o commit curto, desde quando o processo está no ar e, havendo,
    o commit que espera a vez de subir (`espera_do_deploy`)."""
    from . import _commit
    agora = datetime.now(_BRT)
    curto = _commit()
    lo = local()
    do_mesmo = bool(lo["sha"]) and (curto == "local" or lo["sha"].startswith(curto))
    em = lo["em"] if do_mesmo else None
    return {"curto": curto, "em_txt": em.strftime("%d/%m %H:%M") if em else "—",
            "no_ar_desde_txt": _hora(NO_AR_DESDE, agora), "espera": espera_do_deploy()}


def contagem(itens) -> list[tuple[str, str, int]]:
    """Quantos de cada tipo, na ordem da aba e só os que têm item: [("feat", "Novidade", 3), ...]. Vai no cabeçalho do
    dia, que fica recolhido antes de hoje (29/10/2026, Levi: "contando a quantidade de correção, novidade e
    desempenho")."""
    out = []
    for t in TIPOS_NA_ABA:
        n = sum(1 for x in itens if x.get("tipo_id") == t)
        if n:
            out.append((t, TIPOS[t], n))
    return out


def dias(itens) -> list[tuple[str, list]]:
    """Os commits por dia (o mais novo primeiro), com o rótulo do dia: "Hoje", "Ontem" ou "dd/mm"."""
    hoje = datetime.now(_BRT).date()
    grupos: dict = {}
    for x in itens:
        d = x["em"].date() if x["em"] else None
        if d is None:
            rot = "Sem data"
        elif d == hoje:
            rot = "Hoje"
        elif d == hoje - timedelta(days=1):
            rot = "Ontem"
        else:
            rot = d.strftime("%d/%m/%Y")
        grupos.setdefault(rot, []).append(x)
    return list(grupos.items())
