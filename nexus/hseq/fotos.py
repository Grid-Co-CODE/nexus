"""As fotos dos extintores no Nexus (Segurança · HSEQ, 09/10/2026).

Levi, 09/10: "Quando tiver foto (ronda de extintor feita no app) ao expandir a usina e aparecer os extintores deve ter a
opção de visualizar foto de extintor"; e a TST, sobre o relatório: "o padrão será as fotos ao lado de cada extintor".

A foto mora no App, e o Nexus não lê o Azure: é o App que ENVIA ao Nexus a foto de cada conferência (`receber`), num
POST em `/t/hseq/extintores/foto` com o código do extintor, o dia da conferência, a hora do envio (epoch) e a
assinatura HMAC-SHA256 (`assinatura`) com uma chave DERIVADA da NEXUS_PESSOA_HMAC, a chave que o App e o Nexus já têm
(nenhuma configuração nova; sem ela, a rota recusa). O Nexus confere a assinatura e a hora (15 min para cada lado), abre
a imagem, regrava em JPEG de até 1600 px e guarda a mais recente de cada extintor em `<dados>/hseq/extintores/fotos/`
(`<código>.jpg` e `<código>.json` com o dia). Foto de um dia mais velho que a guardada não substitui. A rota é pública só
para quem assina (o portão de login a deixa passar: `auth.ROTAS_PUBLICAS`). A foto não vai ao banco (a API tem leitura
aberta e foto não é tabela).

O App envia desde a v265 (14/10/2026). O PDF usa uma cópia de 600 px (`foto_pdf`, em `pdf/<código>.jpg`), feita UMA vez
por foto recebida: com as 90 primeiras fotos, o PDF de todos os extintores reduzia as 90 a cada pedido (~30 ms cada no
PC, várias vezes isso no servidor), e o custo crescia com cada conferência nova.

Até 5 fotos por conferência (30/11/2026, a Segurança: "disseram que só estão conseguindo colocar 1 foto por extintor,
podemos aumentar esse número pra 5?"; feito com o chat do App de Campo): o App manda cada foto num POST com o campo `n`
(0 a 4, a ordem na conferência) e o `total` (1 a 5, quantas fotos a conferência tem) e assina
"código|dia|ts|n|total|sha256" (a v2); sem `n` vale a v1 e a foto é a 0. O `total` apaga do mesmo dia as fotos com `n` >=
total: o técnico que refaz o extintor no mesmo dia com menos fotos (tirou 3, refez com 2) não deixa a 3ª velha. O Nexus
guarda o conjunto da conferência mais recente: a 0 em `<código>.jpg` (o nome de sempre) e as outras em `<código>~<n>.jpg`,
com o dia de cada uma no `<código>.json` (`fotos`). Foto de um dia mais novo começa um conjunto novo e apaga o anterior;
o mesmo (código, dia, n) substitui. Uma trava por extintor: as 5 chegam juntas e não se atropelam no `.json`. A tela
mostra o conjunto no visualizador (as setas passam de uma a outra); o PDF leva a primeira.

A miniatura de 160 px (`mini`, rota `?mini=1`) saiu em 08/11/2026: a tela parou de pedir miniaturas em 19/10 (a foto só
vem no clique) e ninguém mais a usava. A listagem da pasta (`disponiveis`) fica guardada 30 s.
"""
import hashlib
import hmac
import io
import json
import re
import threading
import time
from pathlib import Path

from ..cadastro.ligacoes import pasta_dados

ROTULO_CHAVE = b"nexus:hseq:fotos-extintor"     # deriva a chave das fotos da NEXUS_PESSOA_HMAC
JANELA_S = 15 * 60
LADO_MAX, QUALIDADE = 1600, 82
TAMANHO_MAX = 8 * 1024 * 1024
PDF_PX, PDF_QUALIDADE = 600, 75                # a do PDF: o quadro tem 40 mm (600 px = 380 dpi impresso)
CODIGO = re.compile(r"[A-Z0-9][A-Z0-9.\-]{2,60}")
DIA = re.compile(r"\d{4}-\d{2}-\d{2}")
DISPONIVEIS_S = 30                             # a listagem da pasta fica guardada este tempo (`receber` a renova)
MAX_FOTOS = 5                                  # por conferência (30/11/2026): n de 0 a 4
_DISP: dict = {}                               # pasta -> (quando, {código: dia}, {código: [n, ...]})
_TRAVAS: dict = {}
_TRAVA_DAS_TRAVAS = threading.Lock()


def pasta(config) -> Path | None:
    """A pasta das fotos; teste sem pasta de dados própria = None (não lê nem grava a pasta de verdade)."""
    try:
        return pasta_dados(config) / "hseq" / "extintores" / "fotos"
    except RuntimeError:
        return None


def chave(config) -> bytes | None:
    base = str(config.get("NEXUS_PESSOA_HMAC") or "").strip()
    return hmac.new(base.encode(), ROTULO_CHAVE, hashlib.sha256).digest() if base else None


def assinatura(k: bytes, codigo: str, dia: str, ts, dados: bytes, n=None, total=None) -> str:
    """HMAC-SHA256 de "código|dia|ts|sha256 da foto" (a v1) ou, com a ordem e o total da conferência, de
    "código|dia|ts|n|total|sha256 da foto" (a v2, 30/11/2026). O App calcula igual com a mesma chave derivada."""
    ordem = f"{int(n)}|{int(total)}|" if n is not None else ""
    msg = f"{codigo}|{dia}|{int(ts)}|{ordem}{hashlib.sha256(dados).hexdigest()}".encode()
    return hmac.new(k, msg, hashlib.sha256).hexdigest()


def _trava(codigo: str) -> threading.Lock:
    with _TRAVA_DAS_TRAVAS:
        return _TRAVAS.setdefault(codigo, threading.Lock())


def _arquivo(destino: Path, codigo: str, n: int) -> Path:
    """A foto `n` da conferência: a 0 no nome de sempre, as outras com `~n`."""
    return destino / (f"{codigo}.jpg" if not n else f"{codigo}~{int(n)}.jpg")


def _meta(destino: Path, codigo: str) -> dict:
    """O `<código>.json`: {"dia", "recebida_em", "fotos": {"n": dia}}. O de antes de 30/11/2026 não tem `fotos`: a foto
    única é a 0."""
    try:
        m = json.loads((destino / f"{codigo}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        m = {}
    if not isinstance(m.get("fotos"), dict):
        m["fotos"] = {"0": m.get("dia", "")} if (destino / f"{codigo}.jpg").is_file() else {}
    return m


def receber(config, codigo, dia, ts, assinatura_recebida, dados: bytes, agora=None, n=None,
            total=None) -> tuple[int, str]:
    """(status HTTP, mensagem). Confere tudo antes de gravar; nada é gravado pela metade. `n` = a ordem da foto na
    conferência (0 a 4) e `total` = quantas ela tem (1 a 5), a v2; sem `n`, a v1 (a foto 0)."""
    k = chave(config)
    destino = pasta(config)
    if not k or destino is None:
        return 503, "recebimento de fotos desligado neste Nexus (sem NEXUS_PESSOA_HMAC)"
    codigo, dia = str(codigo or "").strip().upper(), str(dia or "").strip()
    if not CODIGO.fullmatch(codigo) or not DIA.fullmatch(dia):
        return 400, "código ou dia fora do formato"
    try:
        ts = int(ts)
    except (TypeError, ValueError):
        return 400, "hora (ts) fora do formato"
    if abs((agora or time.time()) - ts) > JANELA_S:
        return 401, "hora do envio fora da janela de 15 min"
    if not dados or len(dados) > TAMANHO_MAX:
        return 400, "foto vazia ou maior que 8 MB"
    v2 = n is not None and str(n).strip() != ""
    if v2:
        try:
            n, total = int(str(n).strip()), int(str(total).strip())
        except ValueError:
            return 400, "ordem (n) ou total da foto fora do formato"
        if not 0 <= n < MAX_FOTOS:
            return 400, f"ordem da foto (n) fora de 0 a {MAX_FOTOS - 1}"
        if not 1 <= total <= MAX_FOTOS or n >= total:
            return 400, f"total fora de 1 a {MAX_FOTOS}, ou a ordem (n) não é menor que o total"
    else:
        n, total = 0, None
    # em bytes: letra fora do ASCII na assinatura daria TypeError (500) em vez de 401 (achado 8 da auditoria de 08/11/2026)
    if not hmac.compare_digest(assinatura(k, codigo, dia, ts, dados, n if v2 else None, total).encode(),
                               str(assinatura_recebida or "").encode()):
        return 401, "assinatura não confere"
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(dados))
        im = im.convert("RGB")
        im.thumbnail((LADO_MAX, LADO_MAX))
        out = io.BytesIO()
        im.save(out, "JPEG", quality=QUALIDADE, optimize=True)
    except Exception:       # noqa: BLE001 — não é imagem
        return 400, "o arquivo não é uma imagem"
    destino.mkdir(parents=True, exist_ok=True)
    with _trava(codigo):
        m = _meta(destino, codigo)
        antes = m.get("dia", "")
        if antes and antes > dia:
            return 200, f"guardada a de {antes}, mais nova que a de {dia}"
        if antes != dia:
            # outra conferência: o conjunto de antes sai inteiro (a foto 0 velha não fica no lugar da nova)
            for k_ in list(m["fotos"]):
                if k_.isdigit():
                    _arquivo(destino, codigo, int(k_)).unlink(missing_ok=True)
            m["fotos"] = {}
        elif total is not None:
            # a mesma conferência refeita com menos fotos: as que passam do total saem
            for k_ in [k_ for k_ in m["fotos"] if k_.isdigit() and int(k_) >= total]:
                _arquivo(destino, codigo, int(k_)).unlink(missing_ok=True)
                m["fotos"].pop(k_, None)
        # com o id da thread: o reenvio do App com o 1º POST ainda rodando não escreve no mesmo temporário (achado 11
        # da auditoria de 08/11/2026: o 2º `replace` dava FileNotFoundError)
        alvo = _arquivo(destino, codigo, n)
        tmp = alvo.with_name(f"{alvo.name}.{threading.get_ident()}.parcial")
        tmp.write_bytes(out.getvalue())
        tmp.replace(alvo)
        m["fotos"][str(n)] = dia
        m.update({"dia": dia, "recebida_em": int(agora or time.time())})
        (destino / f"{codigo}.json").write_text(json.dumps(m), encoding="utf-8")
    _DISP.pop(str(destino), None)                # a foto nova aparece na tela na hora
    return 200, "foto guardada"


def lista(config, codigo) -> list[int]:
    """As ordens (n) das fotos da conferência mais recente do extintor que estão no disco, em ordem."""
    p = pasta(config)
    codigo = str(codigo or "")
    if p is None or not CODIGO.fullmatch(codigo):
        return []
    m = _meta(p, codigo)
    dia = m.get("dia", "")
    return sorted(int(k_) for k_, d in m["fotos"].items()
                  if k_.isdigit() and d == dia and _arquivo(p, codigo, int(k_)).is_file())


def foto(config, codigo, n=None) -> bytes | None:
    """A foto `n` da conferência mais recente do extintor; sem `n`, a primeira do conjunto. None se não há."""
    p = pasta(config)
    codigo = str(codigo or "")
    if p is None or not CODIGO.fullmatch(codigo):
        return None
    if n is None:
        ns = lista(config, codigo)
        n = ns[0] if ns else 0
    if not isinstance(n, int) or not 0 <= n < MAX_FOTOS:
        return None
    arq = _arquivo(p, codigo, n)
    return arq.read_bytes() if arq.is_file() else None


def reduzir(dados: bytes, px: int, qualidade: int):
    """(JPEG de até `px` no lado maior, (largura, altura)), ou None se não for imagem. O JPEG que já cabe passa como veio
    (só o cabeçalho é lido); o maior é decodificado já na escala do próprio JPEG (`draft`: a de 1/2, 1/4 ou 1/8 que
    ainda cobre `px`), com 4x menos pixels que a foto de 1600 px, e só então reduzido."""
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(dados))
        if im.format == "JPEG" and im.mode in ("RGB", "L") and max(im.size) <= px:
            return dados, im.size
        im.draft("RGB", (px, px))
        im = im.convert("RGB")
        im.thumbnail((px, px))
        out = io.BytesIO()
        im.save(out, "JPEG", quality=qualidade, optimize=True)
        return out.getvalue(), im.size
    except Exception:       # noqa: BLE001 — foto ilegível sai como "sem foto"
        return None


def _copia(config, codigo, sub: str, px: int, qualidade: int) -> bytes | None:
    """A foto reduzida (`reduzir` a `px`), guardada em `<sub>/<código>.jpg` ao lado da inteira e refeita só quando a
    inteira muda (a inteira mais nova que a cópia: o App mandou outra). Sem conseguir gravar a cópia, devolve a reduzida
    do mesmo jeito. A cópia que vale não lê a foto inteira."""
    p = pasta(config)
    codigo = str(codigo or "")
    if p is None or not CODIGO.fullmatch(codigo):
        return None
    ns = lista(config, codigo)
    arq, copia = _arquivo(p, codigo, ns[0] if ns else 0), p / sub / f"{codigo}.jpg"
    try:
        if copia.stat().st_mtime_ns >= arq.stat().st_mtime_ns:
            return copia.read_bytes()
    except OSError:         # sem a cópia (ou sem a foto): segue
        pass
    dados = foto(config, codigo)
    red = reduzir(dados, px, qualidade) if dados else None
    if not red:
        return None
    tmp = copia.with_name(f"{codigo}.jpg.{threading.get_ident()}.parcial")    # dois pedidos ao mesmo tempo não se cruzam
    try:
        copia.parent.mkdir(exist_ok=True)
        tmp.write_bytes(red[0])
        tmp.replace(copia)
    except OSError:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
    return red[0]


def foto_pdf(config, codigo) -> bytes | None:
    """A foto do PDF (600 px), em `pdf/<código>.jpg`. Por que existe: ver o cabeçalho do módulo (14/10/2026)."""
    return _copia(config, codigo, "pdf", PDF_PX, PDF_QUALIDADE)


def _listar(config):
    """(dias, ordens) das fotos guardadas, da cópia de `DISPONIVEIS_S` (cada tela a pedia; `receber` a renova quando chega
    foto). Uma leitura da pasta e de cada `.json`."""
    p = pasta(config)
    if p is None or not p.is_dir():
        return {}, {}
    g = _DISP.get(str(p))
    if g and time.time() - g[0] < DISPONIVEIS_S:
        return g[1], g[2]
    no_disco: dict = {}
    for arq in p.glob("*.jpg"):
        codigo, _, n = arq.stem.partition("~")
        if not n or n.isdigit():
            no_disco.setdefault(codigo, set()).add(int(n or 0))
    dias, ordens_ = {}, {}
    for codigo, ns in no_disco.items():
        m = _meta(p, codigo)
        dia = m.get("dia", "")
        do_conjunto = sorted(n for n in ns if m["fotos"].get(str(n), dia) == dia)
        if do_conjunto:
            dias[codigo], ordens_[codigo] = dia, do_conjunto
    _DISP[str(p)] = (time.time(), dias, ordens_)
    return dias, ordens_


def disponiveis(config) -> dict:
    """{código: dia da foto} das fotos guardadas (a da conferência mais recente de cada extintor)."""
    return _listar(config)[0]


def ordens(config) -> dict:
    """{código: [n, ...]}: as fotos da conferência mais recente de cada extintor (até 5, 30/11/2026)."""
    return _listar(config)[1]
