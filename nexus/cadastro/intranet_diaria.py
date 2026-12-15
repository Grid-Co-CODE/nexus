"""A análise diária da intranet (15/12/2026): toda manhã o Nexus lê as listas da Operação, compara com o Registro mestre
e deixa a prévia pronta para o administrador aprovar ou não.

O pedido: Levi, 15/12/2026, depois de aplicar a 1ª atualização pela intranet: "todo dia ao entrar no Nexus de manhã, tem
que ter rodado essa análise do intranet para eu analisar e ver se aprova ou não. Aí aparece só para mim, mas tem que ter
diariamente". Até então a comparação só rodava no clique em "Ver o que muda".

Como funciona:
- **O laço** (`ligar`, chamado pelo servir.py): a cada 10 min, das 06:00 de Brasília em diante, roda UMA vez por dia
  (`devido`). O Nexus reinicia a cada deploy, então o "já rodou hoje" mora num arquivo da pasta de dados
  (`intranet_diaria.json`), não na memória. A leitura que falha (a intranet ou a rede fora) tenta de novo nas voltas
  seguintes, até `TENTATIVAS`; depois disso o administrador é avisado de que a análise do dia não rodou.
- **O que fica guardado:** o resumo (só contagens e nomes de coluna) em claro, para o sino montar o aviso sem conta
  nenhuma, e, num arquivo ao lado, a prévia inteira CIFRADA com a chave do cadastro (ela leva CNPJ, coordenada e
  ficha de pessoa): a tela abre na hora, sem ler a intranet de novo.
- **Só para o administrador:** o aviso sai no sino do administrador (`casca._sino_admin`), e a tela da atualização já é
  só dele (`telas._tela`). Sem nada a aprovar, não há aviso.
- **"Aprova ou não":** aprovar é o Aplicar de sempre. NÃO aprovar (`recusar`: o botão "Não aprovar" da prévia, e a
  coluna que fica desmarcada num Aplicar) guarda cada diferença recusada (usina ou pessoa, coluna e a marca do valor
  da intranet): ela deixa de ser proposta e de avisar ENQUANTO a intranet não mudar aquele valor. "Voltar a propor"
  (`limpar_recusas`) esquece as recusas. O caso que pediu a regra: a intranet tem a Potência real da UFV-046 (Linhares 1 da Thopen) com o valor da
  Linhares 1 da Axis; o Nexus está certo, e sem a memória da recusa o sino acenderia todo dia pela mesma linha. A marca é
  um HMAC com a chave do cadastro: o valor recusado (que pode ser sensível) não fica escrito no arquivo.
- **Usina nova na intranet:** a atualização não cria usina, mas o aviso conta as que apareceram desde a última decisão
  (`novas_vistas`), para a usina nova não passar calada.

`NEXUS_INTRANET_DIARIA=0` desliga. Sem a credencial ou sem o ids.json (`intranet.falta`) a volta não roda (o laço
confere a cada volta: o ids colado depois de o Nexus subir não pede reinício).
"""
import hashlib
import hmac
import json
import logging
import random
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import importar_csv, intranet
from . import ligacoes as L

log = logging.getLogger(__name__)
HORA = 6                     # 06:00 de Brasília: antes de quem entra de manhã
TENTATIVAS = 6               # a leitura que falha tenta de novo a cada volta (10 min): uma hora, e então avisa
PRIMEIRA_S, INTERVALO_S = 180, 600
# o estado (pequeno: o sino lê a cada página do administrador) fica separado da prévia cifrada (grande)
ARQUIVO, ARQUIVO_PREVIA, ARQUIVO_RECUSAS = "intranet_diaria.json", "intranet_diaria_previa.txt", "intranet_recusadas.json"
CONTEXTO = "intranet/diaria"
_BRT = timezone(timedelta(hours=-3))
_LACO = {"thread": None, "parar": threading.Event(), "ultimo": None}


def _agora() -> datetime:
    return datetime.now(_BRT)


def chave_ligada(cfg) -> bool:
    return str(cfg.get("NEXUS_INTRANET_DIARIA", "1")).strip() != "0"


def ligado(cfg) -> bool:
    """A análise roda nesta máquina agora? A chave ligada, e a credencial e o ids.json no lugar (`intranet.falta`)."""
    return chave_ligada(cfg) and not intranet.falta(cfg)


def _ler(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except Exception:            # noqa: BLE001 — arquivo cortado: como se não houvesse
        return {}


def _gravar(p: Path, d: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


def caminho(cfg) -> Path:
    return L.pasta_dados(cfg) / ARQUIVO


def caminho_previa(cfg) -> Path:
    return L.pasta_dados(cfg) / ARQUIVO_PREVIA


def caminho_recusas(cfg) -> Path:
    return L.pasta_dados(cfg) / ARQUIVO_RECUSAS


# ── o que o administrador recusou ───────────────────────────────────────────────────────────────────────────────────

def marca(cfg, id_bd: str, campo: str, depois) -> str:
    """A marca de uma diferença (usina, coluna, valor da intranet), sem guardar o valor."""
    chave = hashlib.sha256(b"nexus/intranet/recusa/v1|" + str(cfg.get("NEXUS_CHAVE_CADASTRO") or "").encode()).digest()
    return hmac.new(chave, f"{id_bd}|{campo}|{depois}".encode(), hashlib.sha256).hexdigest()[:32]


def recusas(cfg) -> dict:
    try:
        d = _ler(caminho_recusas(cfg))
    except Exception:            # noqa: BLE001 — teste sem pasta de dados: sem recusa nenhuma
        d = {}
    return {"itens": dict(d.get("itens") or {}), "novas_vistas": list(d.get("novas_vistas") or [])}


def recusa_de(cfg, guardadas: dict | None = None):
    """A pergunta que a `importar_csv.proposta` faz a cada diferença: o administrador já recusou ESTE valor?"""
    itens = (guardadas if guardadas is not None else recusas(cfg))["itens"]
    if not itens:
        return None
    return lambda id_bd, campo, depois: (itens.get(f"{id_bd}|{campo}") or {}).get("marca") == marca(cfg, id_bd, campo, depois)


def recusar(cfg, prop: dict, quem: str) -> int:
    """NÃO aprovar a prévia: cada diferença mostrada fica recusada até a intranet mudar o valor, e as usinas novas da
    intranet ficam vistas. Devolve quantas diferenças entraram."""
    d = recusas(cfg)
    quando, n = _agora().isoformat(timespec="seconds"), 0
    for pc in prop.get("por_campo") or []:
        for ln in pc["linhas"]:
            d["itens"][f"{ln['id_bd']}|{pc['campo']}"] = {"marca": marca(cfg, ln["id_bd"], pc["campo"], ln["depois"]),
                                                          "quando": quando, "quem": quem}
            n += 1
    for m in prop.get("pessoas") or []:
        quem_e, campo, depois = importar_csv.marca_pessoa(m)
        d["itens"][f"{quem_e}|{campo}"] = {"marca": marca(cfg, quem_e, campo, depois), "quando": quando, "quem": quem}
        n += 1
    d["novas_vistas"] = sorted(set(d["novas_vistas"]) | {x["id_bd"] for x in prop.get("sem_par") or []})
    _gravar(caminho_recusas(cfg), d)
    return n


def limpar_recusas(cfg) -> int:
    """Voltar a propor: esquece as recusas (as usinas novas vistas ficam). Devolve quantas eram."""
    d = recusas(cfg)
    n = len(d["itens"])
    if n:
        d["itens"] = {}
        _gravar(caminho_recusas(cfg), d)
    return n


# ── a análise do dia ────────────────────────────────────────────────────────────────────────────────────────────────

def resumir(prop: dict, vistas) -> dict:
    """O que o sino precisa, só em contagens e nomes de coluna: nenhum valor do cadastro."""
    vistas = set(vistas or ())
    return {"usinas": prop["total"], "casadas": prop["total"] - len(prop["sem_par"]), "mudam": len(prop["mudancas"]),
            "colunas": [{"campo": pc["campo"], "rotulo": pc["rotulo"], "n": len(pc["linhas"])} for pc in prop["por_campo"]],
            "pessoas": len(prop.get("pessoas") or []),
            "novas": sum(1 for x in prop["sem_par"] if x["id_bd"] not in vistas),
            "recusadas": sum((prop.get("recusados") or {}).values())}


def analisar(cfg, srv, fracttal=None) -> dict:
    """A prévia da intranet, com as recusas guardadas fora dela: a mesma conta do "Ver o que muda" da tela."""
    cab, linhas = intranet.linhas(intranet.ler(cfg))
    return importar_csv.proposta(linhas, srv, cab, fracttal or [], intranet.FONTE, recusa=recusa_de(cfg))


def rodar(cfg, srv, fracttal=None) -> dict:
    """A análise do dia, guardada: nunca levanta (a falha fica no arquivo, com a tentativa contada)."""
    agora = _agora()
    hoje, p = agora.date().isoformat(), caminho(cfg)
    ant = _ler(p)
    tent = (int(ant.get("tentativas") or 0) + 1) if ant.get("dia") == hoje and ant.get("erro") else 1
    d = {"dia": hoje, "lido_em": agora.isoformat(timespec="seconds"), "tentativas": tent, "erro": "", "resumo": None,
         "decidida": None}
    try:
        prop = analisar(cfg, srv, fracttal)
        prop["arquivo"] = f"Intranet, análise de {agora.strftime('%d/%m')} às {agora.strftime('%H:%M')}"
        prop["diaria"] = hoje
        cifrada = srv.cofre.cifrar(json.dumps(prop, ensure_ascii=False), CONTEXTO)
        tmp = caminho_previa(cfg).with_suffix(".tmp")
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(cifrada, encoding="utf-8")
        tmp.replace(caminho_previa(cfg))
        d["resumo"] = resumir(prop, recusas(cfg)["novas_vistas"])
    except intranet.LeituraErro as e:       # a intranet ou a rede fora: a volta seguinte tenta de novo
        d["erro"] = str(e)[:200]          # o texto da LeituraErro é o da tela: nunca leva endereço, token nem e-mail
        log.warning("análise diária da intranet: tentativa %d não leu: %s", tent, d["erro"])
    except Exception as e:       # noqa: BLE001 — o inesperado vai inteiro ao log; à tela e ao arquivo, só o tipo
        d["erro"] = f"falha inesperada ({type(e).__name__}): veja o log do Nexus"
        log.exception("análise diária da intranet: tentativa %d", tent)
    _gravar(p, d)
    return d


def guardada(cfg) -> dict | None:
    """A análise de HOJE (sem abrir a prévia); None sem ela."""
    try:
        d = _ler(caminho(cfg))
    except Exception:            # noqa: BLE001 — teste sem pasta de dados
        return None
    return d if d.get("dia") == _agora().date().isoformat() else None


def previa(cfg, srv) -> dict | None:
    """A prévia de hoje, aberta; None sem ela (não rodou, falhou, ou a chave do cadastro mudou)."""
    g = guardada(cfg)
    if not g or g.get("erro") or not g.get("resumo"):
        return None
    try:
        prop = json.loads(srv.cofre.decifrar(caminho_previa(cfg).read_text(encoding="utf-8"), CONTEXTO))
        return prop if prop.get("diaria") == g["dia"] else None      # a prévia de outro dia não é a de hoje
    except Exception:            # noqa: BLE001
        log.exception("análise diária da intranet: a prévia guardada não abriu")
        return None


def decidir(cfg, como: str) -> None:
    """O administrador aprovou (aplicou) ou não aprovou a prévia de hoje: o aviso do sino sai."""
    g = guardada(cfg)
    if g and not g.get("decidida"):
        g["decidida"] = {"quando": _agora().isoformat(timespec="seconds"), "como": como}
        _gravar(caminho(cfg), g)


def devido(cfg, agora: datetime | None = None) -> bool:
    """Roda agora? Das 06:00 em diante, uma vez por dia; a que falhou, de novo, até o teto de tentativas."""
    agora = agora or _agora()
    if agora.hour < HORA:
        return False
    try:
        g = _ler(caminho(cfg))
    except Exception:            # noqa: BLE001 — sem pasta de dados não há onde guardar: não roda
        return False
    if g.get("dia") != agora.date().isoformat():
        return True
    return bool(g.get("erro")) and int(g.get("tentativas") or 0) < TENTATIVAS


def _plural(n: int, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}"


def para_a_tela(cfg) -> dict | None:
    """A linha da análise de hoje na tela da atualização: {hora, texto, abrir}; None sem análise hoje."""
    g = guardada(cfg)
    if not g:
        return None
    hora = str(g.get("lido_em") or "")[11:16]
    if g.get("erro"):
        return {"hora": hora, "texto": f"a análise de hoje não leu a intranet ({g['erro'][:120]})", "abrir": False}
    r = g.get("resumo") or {}
    partes = [x for x in (_plural(r.get("mudam", 0), "usina muda", "usinas mudam") if r.get("mudam") else "",
                          _plural(r.get("pessoas", 0), "ficha de pessoa", "fichas de pessoas") if r.get("pessoas") else "",
                          _plural(r.get("novas", 0), "usina nova na intranet", "usinas novas na intranet")
                          if r.get("novas") else "") if x]
    feito = {"aplicada": "aprovada", "recusada": "não aprovada"}.get((g.get("decidida") or {}).get("como"), "")
    texto = ", ".join(partes) if partes else "nada a mudar"
    return {"hora": hora, "texto": texto + (f" ({feito})" if feito and partes else ""),
            "abrir": bool(partes) and bool(r.get("mudam") or r.get("pessoas")) and not g.get("decidida")}


def aviso(cfg) -> dict | None:
    """O item do sino do administrador: a análise de hoje tem o que aprovar (ou não rodou). None com tudo em dia."""
    g = guardada(cfg)
    if not g:
        return None
    if g.get("erro"):
        if int(g.get("tentativas") or 0) < TENTATIVAS:
            return None                         # ainda tentando: não avisa pela 1ª falha
        return {"titulo": "A análise da intranet de hoje não rodou", "detalhe": g["erro"][:110],
                "link": "/t/base/registro-mestre/atualizar"}
    r = g.get("resumo") or {}
    if g.get("decidida") or not (r.get("mudam") or r.get("pessoas") or r.get("novas")):
        return None
    partes = [x for x in (_plural(r["mudam"], "usina muda", "usinas mudam") if r.get("mudam") else "",
                          _plural(r["pessoas"], "ficha de pessoa", "fichas de pessoas") if r.get("pessoas") else "",
                          _plural(r["novas"], "usina nova", "usinas novas") if r.get("novas") else "") if x]
    cols = [c["rotulo"] for c in sorted(r.get("colunas") or [], key=lambda c: -c["n"])]
    # a hora na frente (a linha do sino corta o que passa da largura; em 15/12 a lista das colunas escondia a hora)
    onde = ", ".join(cols[:2]) + (f" e mais {len(cols) - 2}" if len(cols) > 2 else "")
    return {"titulo": "Intranet: " + ", ".join(partes),
            "detalhe": " · ".join(x for x in (f"análise das {str(g.get('lido_em') or '')[11:16]}", onde) if x),
            "link": "/t/base/registro-mestre/atualizar/hoje"}


def uma_volta(app) -> dict | None:
    """Uma volta do laço, dentro do contexto do app: roda a análise se for devida."""
    cfg = app.config
    # a credencial e o ids.json são vistos a cada volta: o ids colado em Base → Chaves das fontes depois de o Nexus subir
    # passa a valer na volta seguinte, sem reinício
    if not ligado(cfg) or not devido(cfg):
        return None
    from .telas import _pessoal_fracttal, servico      # aqui dentro: o telas importa este módulo
    return rodar(cfg, servico(), _pessoal_fracttal())


def ligar(app):
    """O laço de 10 em 10 min. Quem chama é o servir.py (o servidor), nunca o create_app nem o app.py: teste não fala
    com a rede."""
    if _LACO["thread"] is not None or not chave_ligada(app.config):
        return

    def laco():
        espera = PRIMEIRA_S + random.randint(0, 60)
        while not _LACO["parar"].wait(espera):
            espera = INTERVALO_S
            with app.app_context():
                try:
                    d = uma_volta(app)
                    if d is not None:
                        _LACO["ultimo"] = {k: d.get(k) for k in ("dia", "lido_em", "tentativas", "erro", "resumo")}
                        log.info("análise diária da intranet: %s", json.dumps(_LACO["ultimo"], ensure_ascii=False)[:500])
                except Exception as e:      # noqa: BLE001 — o laço não morre por uma volta
                    _LACO["ultimo"] = {"erro": f"{type(e).__name__}: {e}"[:300]}
                    log.exception("análise diária da intranet")

    from ..casca import fracttal_conta              # a ficha nova pede o pessoal do Fracttal: o laço declara o fundo
    _LACO["thread"] = threading.Thread(target=fracttal_conta.de_fundo("fundo:nexus-intranet-diaria", laco),
                                       name="nexus-intranet-diaria", daemon=True)
    _LACO["thread"].start()
