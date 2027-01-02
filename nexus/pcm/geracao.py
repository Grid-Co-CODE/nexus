"""Etapa 2: gerar a semana no Nexus, em SOMBRA.

O motor é o do PCM (programacao_v7.py e os dois leitores do Fracttal), copiado sem mudança em motor/. O Nexus:
1. confere o que o motor precisa: credencial, insumos e o próprio motor;
2. monta uma pasta por rodada, FORA do OneDrive, e escreve nela os insumos que moram no Nexus (insumos.py:
   prioridades, confiabilidade, feriados e observações), no formato que o motor lê, e a AUXILIAR, que sai
   do cadastro do Nexus (auxiliar.py). Da pasta do PCM só vêm as durações aprendidas. Na sombra, o Nexus importa os arquivos da pasta do PCM antes, para as duas
   gerações partirem do mesmo ponto;
3. escreve o histórico das programações a partir do BANCO (`historico_banco.py`, desde 08/10/2026), só com as semanas
   de antes da gerada: na 2ª geração da mesma semana o motor marcava tudo como reprogramado (415 tarefas na semana 40),
   e assim tanto faz rodar antes ou depois do PCM. Banco fora do ar: a reserva guardada no Nexus, voltada para antes
   da semana (`preparar_historico`);
4. roda o motor num SUBPROCESSO, com ambiente próprio. O FRACTTAL_BASE_URL do motor tem /api/ e o do OS Creator, que
   roda dentro do Nexus, não; no mesmo processo um quebraria o outro. As variáveis NEXUS_* não vão para o motor;
5. compara a planilha que saiu com a oficial da mesma semana, se ela já existir.
Nada é publicado: a semana do campo continua sendo a oficial do PCM.

`gerar_com_foto` (ferramentas/gerar_semana_foto.py) faz o mesmo SEM ler o Fracttal: o motor recebe a foto que ele mesmo
gravou na pasta do PCM e roda sem credencial. É a prova de mudança no motor ou nos insumos: ler o Fracttal horas depois
muda a semana (S41: 157 tarefas a mais e 280 horários) e não prova nada.

Credencial (decisão do Levi, 30/09: "pode usar do OS Creator, mesma lógica porém sem a parte de login"): o
client_credentials do Fracttal que o OS Creator lê do .env da pasta dele. A leitura pela API não precisa do login de
pessoa (o RPC); o motor do PCM usa o mesmo método.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import openpyxl
from dotenv import dotenv_values

from . import auxiliar as A
from . import comparar
from . import fama_motor as FM
from . import fonte
from . import historico_banco as HB
from . import insumos as I
from . import motivos as M
from . import observacoes as O

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
MOTOR = AQUI / "motor" / "programacao_v7.py"
ENV_OS_CREATOR = RAIZ / "nexus" / "torres" / "oscreator" / "os_creator" / ".env"
# Fora do OneDrive e fora do AppData, como o ensaio do cadastro (o Claude desktop virtualiza o AppData).
TRABALHO_PADRAO = Path(r"C:\GridcoAuto\nexus\pcm") if os.name == "nt" else RAIZ / "dados" / "pcm"
# A pasta do PCM sincronizada nesta máquina: é de lá que o PCM gera. Na sombra, os insumos vêm dela.
ORIGEM_PADRAO = (Path.home() / "OneDrive - GRID CO" / "Área de Trabalho" / "Grid Co_ - 4. O&M" / "11.Pré-Operação"
                 / "6. PCM" / "09. Programação Semanal")
# O que ainda vem da pasta do PCM. Prioridades, Confiabilidade, Histórico, Feriados e Observações moram no Nexus
# desde 30/09/2026 (insumos.py) e são escritos na rodada a partir de lá. A AUXILIAR sai do cadastro desde 02/10.
INSUMOS = (  # (arquivo, obrigatório)
    ("duracoes_aprendidas.json", False),      # modo sombra no motor: só preenche uma coluna
)
URL_API = "https://app.fracttal.com/api/"
# 1 pedido por segundo. Fora do GitHub o motor anda a 0,15 s, rápido demais para os 200/min que robôs e App de Campo
# dividem na EMPRESA inteira desde 24/09. Cada leitor do motor tem a SUA variável: o gerar_bd_via_api lê a
# FRACTTAL_INTERVALO_S e o fonte_bd_api (a leitura da semana, 5 páginas em paralelo) a PROG_API_INTERVALO_S, que sem
# valor fica em 0,42 s (~143/min). Até 16/10/2026 só ia a primeira: a W43 de prova das 15:14 levou HTTP 429 em 9 s, no
# horário de campo, com a cota da empresa já quase cheia. O teste confere toda variável *_INTERVALO_S dos leitores.
INTERVALO_S = "1.0"
TEMPO_MAX_S = 60 * 60
SEMANA_RE = re.compile(r"^\d{4}-W\d{2}$")
RODADA_RE = re.compile(r"^\d{8}-\d{6}-\d{4}-W\d{2}$")
_BRT = timezone(timedelta(hours=-3))
# A foto do Fracttal: os caches que o motor (fonte_bd_api) grava na pasta de trabalho ao ler o Fracttal. Com o
# .cache_semanal_api.pkl "fresco" o motor nem abre conexão: devolve o DataFrame da foto, e as coordenadas saem do
# _usinas_coordenadas_cache.json. Os outros vão junto para a rodada ser a mesma pasta que o PCM tinha.
FOTO = (".cache_semanal_api.pkl", ".cache_hist_api.pkl", ".cache_bd_api.pkl", "_ativos_classificacao_cache.json",
        "_usinas_coordenadas_cache.json")
FOTO_OBRIGATORIA = ".cache_semanal_api.pkl"
# "Fresco" para sempre (~100 anos): o TTL do motor é pela idade do arquivo, e a foto tem horas ou dias
TTL_FOTO = {"PROG_API_TTL_MIN": "52560000", "PROG_HIST_TTL_H": "876000", "GESTAO_ATIVOS_TTL_H": "876000"}
# Sem credencial e com o Fracttal num endereço que recusa conexão: se o motor tentar ler, ele FALHA, nunca lê. As vazias
# também barram um .env perdido: o carregar_env do motor usa setdefault, e variável que já existe (mesmo vazia) vence.
SEM_FRACTTAL = {"FRACTTAL_CLIENT_ID": "", "FRACTTAL_CLIENT_SECRET": "", "FRACTTAL_JWT_TOKEN": "",
                "FRACTTAL_BASE_URL": "http://127.0.0.1:9/sem-fracttal/"}

_trava = threading.Lock()
_rodando: dict[str, tuple[str, threading.Thread]] = {}


class Ocupado(RuntimeError):
    pass


class NaoPronto(RuntimeError):
    pass


@dataclass
class Credencial:
    ok: bool
    onde: str
    client_id: str = field(default="", repr=False)
    client_secret: str = field(default="", repr=False)


def _cfg(config, chave, padrao=None):
    return config.get(chave) or os.environ.get(chave) or padrao


def pasta_trabalho(config) -> Path:
    return Path(_cfg(config, "NEXUS_PCM_TRABALHO", TRABALHO_PADRAO))


def pasta_origem(config) -> Path | None:
    if config.get("TESTING") and not config.get("NEXUS_PCM_ORIGEM"):
        return None
    return Path(_cfg(config, "NEXUS_PCM_ORIGEM", ORIGEM_PADRAO))


def caminho_motor(config) -> Path:
    return Path(_cfg(config, "NEXUS_PCM_MOTOR", MOTOR))


def credencial(config) -> Credencial:
    """Onde está o client_credentials do Fracttal, sem nunca expor o valor. Ordem: ambiente do processo (servidor),
    .env do Nexus, .env do OS Creator dentro do Nexus, e um .env apontado por NEXUS_FRACTTAL_ENV."""
    if config.get("TESTING"):
        fontes = [("teste", config.get("NEXUS_PCM_FRACTTAL_TESTE") or {})]
    else:
        fontes = [("ambiente", os.environ), ("o .env do Nexus", dotenv_values(RAIZ / ".env"))]
        if ENV_OS_CREATOR.exists():
            fontes.append(("o .env do OS Creator", dotenv_values(ENV_OS_CREATOR)))
        extra = _cfg(config, "NEXUS_FRACTTAL_ENV")
        if extra and Path(extra).exists():
            fontes.append((f"o .env de {Path(extra).parent.name}", dotenv_values(extra)))
    for onde, vals in fontes:
        cid = (vals.get("FRACTTAL_CLIENT_ID") or "").strip()
        seg = (vals.get("FRACTTAL_CLIENT_SECRET") or "").strip()
        if cid and seg:
            return Credencial(True, onde, cid, seg)
    return Credencial(False, "")


def horario_de_campo(agora: datetime | None = None) -> bool:
    """Seg a sex, das 06h às 18h: o motor lê o Fracttal inteiro e divide a cota com o App de Campo."""
    a = (agora or datetime.now(_BRT)).astimezone(_BRT)
    return a.weekday() < 5 and 6 <= a.hour < 18


def semana_padrao(hoje: date | None = None) -> str:
    """A da próxima segunda-feira, como o motor faz sem --semana."""
    h = hoje or datetime.now(_BRT).date()
    seg = h + timedelta(days=(7 - h.weekday()) or 7)
    iso = seg.isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:12]


def _quando(ts: float) -> str:
    return datetime.fromtimestamp(ts, _BRT).strftime("%d/%m %H:%M")


def conferir(config, semana: str | None = None) -> dict:
    itens = []
    m = caminho_motor(config)
    itens.append({"nome": "Motor do PCM", "ok": m.exists(), "obrigatorio": True,
                  "detalhe": "cópia idêntica do programacao_v7.py em nexus/pcm/motor" if m.exists() else "motor não encontrado"})
    c = credencial(config)
    itens.append({"nome": "Credencial do Fracttal", "ok": c.ok, "obrigatorio": True,
                  "detalhe": f"encontrada em {c.onde}" if c.ok else
                  "falta: copie o .env do OS Creator para nexus/torres/oscreator/os_creator/.env"})
    origem = pasta_origem(config)
    tem_origem = bool(origem and origem.is_dir())
    # Opcional desde 02/10: a AUXILIAR sai do cadastro e os insumos moram no Nexus. A pasta só traz a oficial (para
    # comparar) e as durações (sombra). Obrigatória, ela travava a geração no servidor, onde o OneDrive não existe.
    itens.append({"nome": "Pasta do PCM", "ok": True, "obrigatorio": False,
                  "detalhe": "a mesma de onde o PCM gera: serve para comparar com a oficial" if tem_origem else
                  "não está nesta máquina: gera mesmo assim, sem comparar com a oficial"})
    for nome, obrig in INSUMOS:
        p = origem / nome if origem else None
        existe = bool(p and p.exists())
        itens.append({"nome": nome, "ok": existe or not obrig, "obrigatorio": obrig,
                      "detalhe": ("na pasta do PCM, atualizado em " + _quando(p.stat().st_mtime)) if existe else
                      ("falta" if obrig else "opcional, ausente")})
    itens.append(A.estado(config))
    itens += I.estado(pasta_trabalho(config), origem if tem_origem else None, semana or semana_padrao())
    return {"pronto": all(i["ok"] for i in itens), "itens": itens}


def preparar_historico(src, dst, semana: str) -> None:
    """O histórico como era ANTES da semana: tira a semana de cada tarefa e refaz a contagem."""
    wb = openpyxl.load_workbook(src, read_only=True, data_only=True)
    ws = wb.worksheets[0]
    it = ws.iter_rows(values_only=True)
    cab = list(next(it))
    ix = {c: i for i, c in enumerate(cab)}
    novas = []
    for r in it:
        if not r or not r[ix["task_key"]]:
            continue
        r = list(r)
        semanas = sorted(s for s in str(r[ix["weeks"]] or "").split(",") if s.strip() and s.strip() != semana)
        if not semanas:
            continue
        r[ix["weeks"]] = ",".join(semanas)
        r[ix["count"]] = len(semanas)
        r[ix["first_week"]] = semanas[0]
        r[ix["last_week"]] = semanas[-1]
        novas.append(r)
    wb.close()
    out = openpyxl.Workbook()
    wo = out.active
    wo.append(cab)
    for r in novas:
        wo.append(r)
    out.save(dst)


def _ambiente(cred: Credencial, pasta: Path, saida: Path) -> dict:
    fora = ("PCM_PROG_DIR", "PCM_OUTPUT", "PCM_WEEK_FORCE")
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("NEXUS_", "FRACTTAL_")) and k not in fora}
    env.update({"FRACTTAL_CLIENT_ID": cred.client_id, "FRACTTAL_CLIENT_SECRET": cred.client_secret,
                "FRACTTAL_BASE_URL": URL_API, "FRACTTAL_INTERVALO_S": INTERVALO_S, "PROG_API_INTERVALO_S": INTERVALO_S,
                "PCM_PROG_DIR": str(pasta), "PCM_OUTPUT": str(saida),
                "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"})
    # No Linux o TZ põe o motor no horário de Brasília. No Windows o C runtime não entende "America/Sao_Paulo" e o
    # relógio do motor saía 4 h adiantado (S41 de teste, 02/10/2026: rodou às 17:28 e o log dizia 21:28): depois das
    # 20h o "hoje" do motor viraria o dia seguinte e a idade das tarefas andaria um dia. Lá o relógio do PC já é BRT.
    if os.name != "nt":
        env["TZ"] = "America/Sao_Paulo"
    else:
        env.pop("TZ", None)
    return env


def _gravar(pasta: Path, st: dict) -> None:
    tmp = pasta / "status.json.tmp"
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(pasta / "status.json")


def _oficial(origem: Path | None, semana: str) -> Path | None:
    if not origem:
        return None
    p = origem / f"Programação Semana {int(semana.split('W')[1]):02d}.xlsx"
    return p if p.exists() else None


def leitor_do_repositorio(config):
    """Lê um arquivo da raiz do repositório do PCM (público: sem token). Nos testes, só o falso da config."""
    if config.get("TESTING"):
        return config.get("NEXUS_PCM_REPO_TESTE")
    repo, ramo = fonte.repositorio(config)

    def ler(nome: str) -> bytes | None:
        import requests
        from urllib.parse import quote
        r = requests.get(f"https://raw.githubusercontent.com/{repo}/{ramo}/{quote(nome)}", timeout=60)
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.content
    return ler


def _historico(config, pasta: Path, semana: str, trabalho: Path, origem: Path | None, modo: str = "banco") -> dict:
    """Escreve o Historico_Programacoes.xlsx da rodada e devolve o carimbo. `modo` "banco" (o padrão desde 08/10/2026):
    o fato_programacao do banco, com o plano publicado da semana que o banco ainda não fechou; se o banco não responder,
    a reserva guardada no Nexus. `modo` "nexus": a reserva direto (o histórico de antes de 08/10, para comparar)."""
    destino = pasta / HB.NOME
    reserva = I.carregar(trabalho).get("historico")
    erro = None
    if modo == "banco":
        try:
            rel = HB.materializar(config, destino, semana, reserva=reserva, origem=origem,
                                  ler_repo=leitor_do_repositorio(config))
        except HB.HistoricoErro as ex:
            erro = str(ex)
        else:
            # o relatório por semana (de onde veio cada uma, quantas chaves) fica na rodada para conferir depois
            (pasta / "historico_banco.json").write_text(json.dumps(rel, ensure_ascii=False, indent=1), encoding="utf-8")
            return {"nome": I.NOMES["historico"], "sha": _sha(destino), "atualizado": (rel.get("banco_ate") or "")[:16],
                    "detalhe": rel["detalhe"], "aviso": bool(rel["avisos"])}
    if not reserva:
        raise NaoPronto("histórico: " + (f"o banco não respondeu ({erro}) e " if erro else "") + "não há reserva no Nexus")
    preparar_historico(pasta / "historico_do_nexus.xlsx", destino, semana)
    m = reserva.get("meta") or {}
    return {"nome": I.NOMES["historico"], "sha": _sha(destino), "atualizado": (m.get("importado_em") or "")[:16],
            "detalhe": "reserva do Nexus, voltada para antes da semana" + (f": o banco não respondeu ({erro})" if erro
                                                                           else " (pedida na rodada)"),
            "aviso": bool(erro)}


def _preparar(config, semana: str, pasta: Path, trabalho: Path, origem: Path | None, historico: str = "banco") -> list:
    """Escreve na pasta da rodada tudo o que o motor lê, menos o Fracttal. Devolve o carimbo de cada insumo (de onde
    veio e de quando é o dado)."""
    insumos = []
    for nome, _obrig in INSUMOS:
        p = origem / nome if origem else None
        if not (p and p.exists()):
            continue
        shutil.copy2(p, pasta / nome)
        insumos.append({"nome": nome, "sha": _sha(p), "atualizado": _quando(p.stat().st_mtime),
                        "detalhe": "da pasta do PCM"})
    # os outros saem do Nexus, no formato que o motor lê
    try:
        aux = A.escrever(A.servico(config), pasta / A.NOME)
        insumos.append({"nome": "Cadastro de usinas (AUXILIAR)", "sha": _sha(pasta / A.NOME),
                        "atualizado": datetime.now(_BRT).isoformat(timespec="minutes"),
                        "detalhe": f"do cadastro do Nexus: {aux['usinas']} usinas, "
                                   f"{aux['sem_responsavel']} sem responsável O&M"})
        insumos += I.materializar(trabalho, pasta, semana)
        # o que fica fora da programação (16/10/2026): as tarefas com motivo de espera e os nomes do backoffice, no
        # Fora_da_programacao.json que o motor lê da rodada (o mesmo arquivo que o robô do PCM lê do repositório)
        insumos.append(M.materializar(config, pasta, trabalho))
    except A.SemCadastro as ex:
        raise NaoPronto(f"cadastro de usinas: {ex}") from ex
    except I.InsumoErro as ex:
        raise NaoPronto(str(ex)) from ex
    except M.Recusada as ex:
        raise NaoPronto(str(ex)) from ex
    insumos.append(_historico(config, pasta, semana, trabalho, origem, historico))
    return insumos


def _fama(config, ler_o_fracttal: bool) -> dict | None:
    """As OS da FAMA para a rodada (`fama_motor.py`), com `NEXUS_FAMA_PROGRAMA=1`. Sem a variável, None, e a rodada é a de
    sempre: nem a leitura do Fracttal antes do motor nem o adaptador rodam.

    A FAMA que não abre (a leitura parada há mais de 26 h, o banco fora) deixa a rodada sem ela, a de sempre, com o motivo
    em `{"fora": ...}` (vai ao status e à tela): desde 13/11/2026 a FAMA entra por padrão, e até ali o erro barrava a
    rodada inteira, o que agora travaria a semana do PCM por causa da FAMA. A semana de sempre não tira preventiva do
    Fracttal nem põe OS da FAMA velha: é o lado seguro."""
    if not FM.ligado(config):
        return None
    try:
        return FM.entrada(config, ler_o_fracttal)
    except FM.FamaErro as ex:
        return {"fora": str(ex)[:300]}


# ── a limpeza das rodadas antigas (27/11/2026) ─────────────────────────────────────────────────────────────────────────
# O caso: a rodada da W49 pelo PC esbarrou em "OSError: [Errno 122] Disk quota exceeded" no servidor. Cada rodada do servidor
# guarda na pasta dela os caches que o motor grava ao ler o Fracttal (as 48 mil OS, em .pkl e .xlsx de dezenas de MB) e
# nada os apagava: rodada atrás de rodada, desde outubro. Das rodadas antigas sai só o que é cache (o .pkl e o arquivo grande);
# ficam a planilha (`saida/sombra.xlsx`, a do Publicar no App e do "Baixar a planilha"), o status, o log e a oficial.
GUARDAR_INTEIRAS = 2                # as N rodadas mais novas ficam inteiras (a de agora e a anterior, para comparar)
GRANDE_MB = 2.0
NUNCA_APAGAR = {"status.json", "log_motor.txt", "oficial.xlsx", "sombra.xlsx", "fama.json"}
TMP_DA_RODADA = "_tmp"              # o temporário dos processos da rodada (`rodar_vigiado`), que sai com eles


def limpar_rodadas(config) -> dict:
    """Apaga os caches das rodadas antigas (fora as `GUARDAR_INTEIRAS` mais novas e as que ainda rodam). → o que saiu."""
    base = pasta_trabalho(config) / "geracoes"
    out = {"rodadas": 0, "arquivos": 0, "mb": 0.0}
    if not base.is_dir():
        return out
    rodadas = sorted((p for p in base.iterdir() if p.is_dir() and RODADA_RE.match(p.name)), reverse=True)
    for p in rodadas:
        # a pasta sem status (a rodada que morreu antes de gravá-lo) com mais de 1 h: não é rodada, sai inteira
        try:
            if not (p / "status.json").exists() and time.time() - p.stat().st_mtime > 3600:
                shutil.rmtree(p, ignore_errors=True)
                out["vazias"] = out.get("vazias", 0) + 1
        except OSError:
            continue
    rodadas = [p for p in rodadas if p.exists()]
    for p in rodadas:
        # o temporário do motor que o reinício matou no meio (`rodar_vigiado` não chegou ao `finally`)
        if (p / TMP_DA_RODADA).is_dir() and not ativa(config, p.name):
            shutil.rmtree(p / TMP_DA_RODADA, ignore_errors=True)
    for p in rodadas[GUARDAR_INTEIRAS:]:
        st = ler_status(config, p.name) or {}
        if st.get("estado") in ("rodando", "no_pc") and ativa(config, p.name):
            continue
        mexeu = False
        for f in p.rglob("*"):
            try:
                if not f.is_file() or f.name in NUNCA_APAGAR:
                    continue
                tam = f.stat().st_size
                if f.suffix == ".pkl" or tam > GRANDE_MB * 2**20:
                    f.unlink()
                    out["arquivos"] += 1
                    out["mb"] += tam / 2**20
                    mexeu = True
            except OSError:
                continue
        out["rodadas"] += int(mexeu)
    out["mb"] = round(out["mb"], 1)
    return out


def iniciar(config, semana: str) -> dict:
    if not SEMANA_RE.match(semana or ""):
        raise ValueError("semana inválida")
    conf = conferir(config, semana)
    if not conf["pronto"]:
        raise NaoPronto("falta: " + ", ".join(i["nome"] for i in conf["itens"] if not i["ok"]))
    trabalho = pasta_trabalho(config)
    chave = str(trabalho.resolve())
    limpeza = limpar_rodadas(config)
    with _trava:
        ativo = _rodando.get(chave)
        if ativo and ativo[1].is_alive():
            raise Ocupado(ativo[0])
        rid = datetime.now(_BRT).strftime("%Y%m%d-%H%M%S") + "-" + semana
        pasta = trabalho / "geracoes" / rid
        (pasta / "saida").mkdir(parents=True, exist_ok=False)
        origem = pasta_origem(config)
        try:
            insumos = _preparar(config, semana, pasta, trabalho, origem)
            fama = _fama(config, ler_o_fracttal=True)
        except Exception:        # NaoPronto e qualquer outra (o disco cheio): a pasta sem status não fica para trás
            shutil.rmtree(pasta, ignore_errors=True)
            raise
        cred = credencial(config)
        st = {"id": rid, "semana": semana, "estado": "rodando", "inicio": datetime.now(_BRT).isoformat(timespec="seconds"),
              "credencial": cred.onde, "insumos": insumos, "motor": str(caminho_motor(config)), "limpeza": limpeza}
        _gravar(pasta, st)
        saida = pasta / "saida" / "sombra.xlsx"
        t = threading.Thread(target=_executar, name=f"pcm-{rid}", daemon=True,
                             args=(pasta, st, _ambiente(cred, pasta, saida), caminho_motor(config), origem, saida, fama))
        _rodando[chave] = (rid, t)
        t.start()
    return st


# ── a vigia da memória (27/11/2026) ───────────────────────────────────────────────────────────────────────────────────
# O caso: a W49 morreu quatro vezes no servidor (26/11 e 27/11), sempre na leitura das 48 mil OS, sem deploy nenhum. O motor
# roda dentro do teto de memória do serviço do Nexus (3 GB, com o Nexus em 2,5 GB), e quando a soma passa, o Linux derruba o
# serviço INTEIRO (todo mundo perde o Nexus e a rodada vira "interrompida"). A vigia lê o uso do grupo do processo (cgroup
# v2: memory.current e memory.max) enquanto o motor roda, anota no log e, a `MARGEM_MB` do teto, para SÓ o motor: o Nexus
# fica de pé e a tela diz para gerar no PC (`geracao_pc.py`). Fora do Linux ou sem teto, só roda.
MARGEM_MB = 256
VIGIA_S = 5.0
ANOTA_S = 60.0


class MemoriaCheia(RuntimeError):
    """O Nexus parou o motor perto do teto de memória do serviço."""


def _memoria() -> tuple[int, int] | None:
    """(o uso, o teto) do grupo do processo, em MB; None sem cgroup v2 com teto (Windows, servidor sem teto)."""
    try:
        grupo = Path("/proc/self/cgroup").read_text()
    except OSError:
        return None
    v2 = next((l[3:].strip() for l in grupo.splitlines() if l.startswith("0::")), None)
    if v2 is None:
        return None
    for base in (Path("/sys/fs/cgroup" + v2.rstrip("/")), Path("/sys/fs/cgroup")):
        try:
            teto = (base / "memory.max").read_text().strip()
            uso = int((base / "memory.current").read_text().strip())
        except (OSError, ValueError):
            continue
        if teto == "max":
            return None
        return uso // 2**20, int(teto) // 2**20
    return None


def rodar_vigiado(cmd: list, cwd: str, env: dict, log, timeout: int) -> int:
    """O `subprocess.run` do motor com a vigia da memória; devolve o código. `MemoriaCheia` se parou pelo teto e
    `subprocess.TimeoutExpired` no tempo, como o `run`.

    O temporário do processo (29/11/2026) vai a `TMP_DA_RODADA`, na pasta da rodada, e sai quando ele acaba, termine ou
    seja morto: o motor morto pelo tempo, pela vigia ou pelo reinício deixava o `openpyxl.*` da planilha no /tmp, e 6 GB
    deles estouraram a cota de disco do servidor (`nexus/xlsx_sem_temporario.py`)."""
    tmp = Path(cwd) / TMP_DA_RODADA
    tmp.mkdir(exist_ok=True)
    env = dict(env, TMPDIR=str(tmp), TEMP=str(tmp), TMP=str(tmp))
    try:
        return _vigiar(subprocess.Popen(cmd, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT), cmd, log, timeout)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _vigiar(p, cmd: list, log, timeout: int) -> int:
    t0 = time.monotonic()
    anotou = 0.0
    while True:
        try:
            return p.wait(timeout=VIGIA_S)
        except subprocess.TimeoutExpired:
            pass
        agora = time.monotonic()
        if agora - t0 > timeout:
            p.kill()
            p.wait()
            raise subprocess.TimeoutExpired(cmd, timeout)
        m = _memoria()
        if m is None:
            continue
        uso, teto = m
        if agora - anotou >= ANOTA_S:
            log.write(f"[memória] o serviço do Nexus usa {uso} MB de {teto} MB\n".encode("utf-8"))
            log.flush()
            anotou = agora
        if uso >= teto - MARGEM_MB:
            p.kill()
            p.wait()
            log.write(f"[memória] o Nexus parou o motor com {uso} MB de {teto} MB, antes de o servidor cair\n"
                      .encode("utf-8"))
            log.flush()
            raise MemoriaCheia(f"{uso} de {teto} MB")


def _executar(pasta: Path, st: dict, env: dict, motor: Path, origem: Path, saida: Path, fama: dict | None = None) -> None:
    """Roda o motor e confere a planilha. `fama` (só com NEXUS_FAMA_PROGRAMA=1, `_fama`): antes do motor, as OS da FAMA
    no cache do Fracttal da rodada; depois, a planilha volta a dizer FAMA-<id>. Sem ela, a rodada de sempre."""
    t0 = time.monotonic()
    log = pasta / "log_motor.txt"
    try:
        with open(log, "wb") as f:
            if fama is not None and "fora" in fama:
                # a FAMA que não abriu (`_fama`): a rodada de sempre, e o motivo no status, no log e na tela
                st["fama"] = {"fora": fama["fora"]}
                f.write(f"[FAMA] as OS da FAMA ficaram fora desta rodada: {fama['fora']}\n".encode("utf-8"))
                f.flush()
                fama = None
            tentou = fama is not None
            if tentou:
                # o erro DENTRO do adaptador (a leitura do Fracttal antes do motor, o cache que não abre) também deixa a
                # FAMA fora e a rodada sai a de sempre (revisão de 13/11/2026): com a FAMA ligada por padrão, ele não
                # pode travar a semana do PCM. O env fica o de antes (sem o TTL longo): o motor lê o Fracttal sozinho
                try:
                    env = FM.antes_do_motor(pasta, st, env, motor, fama, f, TEMPO_MAX_S, rodar=rodar_vigiado)
                except MemoriaCheia:
                    raise                    # sem memória, o motor também não passaria: a rodada para aqui
                except Exception as ex:      # noqa: BLE001 — a FamaErro diz o motivo; outro erro, só o nome dele
                    motivo = str(ex)[:300] if isinstance(ex, FM.FamaErro) else f"o adaptador falhou ({type(ex).__name__})"
                    st["fama"] = {"fora": motivo}
                    f.write(f"[FAMA] as OS da FAMA ficaram fora desta rodada: {motivo}\n".encode("utf-8"))
                    f.flush()
            codigo = rodar_vigiado([sys.executable, str(motor), "--semana", st["semana"]], str(pasta), env, f,
                                   TEMPO_MAX_S)
        st["codigo"] = codigo
        concluir(pasta, st, saida, origem, codigo, depois_da_fama=tentou)
    except MemoriaCheia as ex:
        st["estado"] = "falhou"
        st["memoria"] = True
        st["erro"] = (f"Faltou memória no servidor ({ex}): o Nexus parou o motor antes de o servidor cair. Gere no PC pelo "
                      f"aplicativo Nexus PCM (abaixo, em Gerar no PC).")
    except subprocess.TimeoutExpired:
        st["estado"] = "falhou"
        st["erro"] = f"o motor passou de {TEMPO_MAX_S // 60} min e foi parado"
    except Exception as ex:      # noqa: BLE001 — qualquer falha fica no status, nunca derruba o Nexus
        st["estado"] = "falhou"
        st["erro"] = f"{type(ex).__name__}: {str(ex)[:300]}"
    st["fim"] = datetime.now(_BRT).isoformat(timespec="seconds")
    st["duracao_s"] = int(time.monotonic() - t0)
    _gravar(pasta, st)


def concluir(pasta: Path, st: dict, saida: Path, origem: Path | None, codigo: int, depois_da_fama: bool = False) -> None:
    """O fim da rodada depois do motor, o MESMO para a rodada do servidor e a do PC (27/11/2026): a FAMA de volta na
    planilha, o "sem:", o resumo, a conferência e a comparação com a oficial. Não grava o status (quem chama grava)."""
    if codigo == 0 and saida.exists():
        if depois_da_fama:
            # mesmo com o erro no meio do adaptador: o "OSs ID" substituto que tenha chegado à planilha volta a dizer
            # FAMA-<id> (o `publicar` o reconhece e o tira da semana que vai ao App)
            st.setdefault("fama", {})["planilha"] = FM.depois_do_motor(saida)
        # as tarefas tiradas da semana uma a uma (o "sem:"): falhar aqui derruba a rodada, porque publicar a semana
        # com a tarefa que o PCM tirou seria pior que não ter a semana
        st["sem"] = aplicar_sem(pasta / I.OBSERVACOES, saida)
        # a ordem do dia pedida na visão Por cluster do Quadro (01/01/2027): falhar aqui não derruba a rodada, porque a
        # semana com as horas do motor é boa; a tela diz que a ordem não entrou
        try:
            pedida = I.ler_ordem(pasta)
            if pedida:
                from . import quadro_cluster      # aqui dentro: ele lê o quadro, que lê este módulo
                st["ordem"] = quadro_cluster.aplicar_ordem(pedida, saida)
        except Exception as ex:      # noqa: BLE001
            st["ordem_erro"] = f"{type(ex).__name__}: {str(ex)[:200]}"
        st["estado"] = "ok"
        st["resumo"] = comparar.resumo(saida)
        # o que olhar antes de publicar (blocos fora da semana, horas estouradas por equipe e dia e por OS...)
        try:
            st["conferencia"] = comparar.conferir(saida, st["semana"])
        except Exception as ex:      # noqa: BLE001 — a conferência não derruba a rodada; a publicação a exige
            st["conferencia_erro"] = f"{type(ex).__name__}: {str(ex)[:200]}"
        oficial = _oficial(origem, st["semana"])
        if oficial:
            shutil.copy2(oficial, pasta / "oficial.xlsx")
            st["oficial"] = {"arquivo": oficial.name, "atualizado": _quando(oficial.stat().st_mtime)}
            st["comparacao"] = comparar.comparar(pasta / "oficial.xlsx", saida)
    else:
        st["estado"] = "falhou"
        st["erro"] = _cauda(pasta / "log_motor.txt", 12) or f"o motor terminou com código {codigo} sem planilha"


def casa_tarefa(palavra, tarefa, codigo="") -> bool:
    """A palavra do "sem:" casa com a linha? A regra do `_casa_tarefa` do robô e do motor do PCM (19/10/2026): "nome"
    = o nome da tarefa contém a palavra, sem diferenciar maiúscula; "nome @ CÓDIGO" = a subtarefa, o nome contém e o
    código do ativo é esse."""
    k = str(palavra or "").strip().lower()
    t = str(tarefa or "").lower()
    if "@" in k:
        nome, _, cod = k.rpartition("@")
        nome, cod = nome.strip(), cod.strip()
        return bool(cod) and cod == str(codigo or "").strip().lower() and (not nome or nome in t)
    return bool(k) and k in t


def aplicar_sem(obs: Path, planilha: Path) -> dict:
    """O "sem:" das observações na planilha que o motor gerou, como o robô do PCM o aplica na semana em curso
    (`atualizacao_semanal`, STEP A3): em toda aba com "OSs ID" e "Tarefa" (as das equipes e a _Pendentes), apaga a
    linha da OS cuja tarefa contém uma das palavras, sem diferenciar maiúscula. É o "Tirar da semana" de UMA tarefa do
    Quadro (15/10/2026). O motor só aplica o "sem:" nas OS de plano (Handover e MPx, o modo A: lá a tarefa nem é
    programada e aqui não sobra nada); na OS comum (modo B) ele programa a tarefa mesmo assim, e é aqui que ela sai, com
    o horário dela vazio na agenda. A subtarefa ("nome @ CÓDIGO", 19/10/2026) sai só no ativo dela, como no robô
    (`_casa_tarefa`). Devolve {linhas apagadas, OS}; sem nada a apagar, a planilha nem é regravada."""
    try:
        texto = Path(obs).read_text(encoding="utf-8")
    except OSError:
        return {"linhas": 0, "os": []}
    tirar: dict[int, list[str]] = {}
    for r in O.ler(texto):
        if r.get("tipo") == "fixar" and r.get("sem"):      # como o motor e o robô: vale mesmo com o dia errado
            tirar.setdefault(int(r["os"]), []).extend(p.lower() for p in r["sem"])
    if not tirar:
        return {"linhas": 0, "os": []}
    wb = openpyxl.load_workbook(planilha)
    n, oss = 0, set()
    for ws in wb.worksheets:
        if ws.max_row < 2:
            continue
        cab = [c.value for c in ws[1]]
        if "OSs ID" not in cab or "Tarefa" not in cab:
            continue
        col_os, col_t = cab.index("OSs ID") + 1, cab.index("Tarefa") + 1
        col_c = next((cab.index(h) + 1 for h in ("Código Equipamento", "Código") if h in cab), None)
        for lin in range(ws.max_row, 1, -1):              # de baixo para cima: apagar não desloca o que falta ler
            try:
                os_ = int(ws.cell(row=lin, column=col_os).value)
            except (TypeError, ValueError):
                continue
            palavras = tirar.get(os_)
            cod = ws.cell(row=lin, column=col_c).value if col_c else ""
            if palavras and any(casa_tarefa(p, ws.cell(row=lin, column=col_t).value, cod) for p in palavras):
                ws.delete_rows(lin, 1)
                n += 1
                oss.add(str(os_))
    if n:
        wb.save(planilha)
    wb.close()
    return {"linhas": n, "os": sorted(oss)}


def _ambiente_foto(pasta: Path, saida: Path) -> dict:
    """O ambiente da rodada normal, sem credencial do Fracttal, com o endereço dele numa porta fechada e a foto
    "fresca" para sempre: o motor lê a foto e, se tentar o Fracttal, falha (nunca lê)."""
    env = _ambiente(Credencial(False, ""), pasta, saida)
    env.update(SEM_FRACTTAL)
    env.update(TTL_FOTO)
    return env


def gerar_com_foto(config, semana: str, foto: Path | None = None, historico: str = "banco", rotulo: str = "") -> dict:
    """Gera a semana com a FOTO do Fracttal e espera terminar. Os insumos são os da geração da tela (`_preparar`: os do
    Nexus, a AUXILIAR do cadastro, o histórico de antes da semana); o Fracttal é a foto que o motor do PCM gravou na
    pasta dele (`FOTO`), copiada para a rodada (a pasta do PCM só é lida).

    É o método da prova da S41 (02/10/2026): com a mesma foto da geração oficial, agenda e pendentes saíram idênticos.
    Não gasta cota do Fracttal e pode rodar no horário de campo. A rodada leva o sufixo "-foto" e não entra na lista da
    tela (`RODADA_RE`): é prova, não geração. `historico`: "banco" (o da geração) ou "nexus" (a reserva, o histórico de
    antes de 08/10), para comparar os dois com a mesma foto."""
    if not SEMANA_RE.match(semana or ""):
        raise ValueError("semana inválida")
    if historico not in ("banco", "nexus"):
        raise ValueError("histórico: 'banco' ou 'nexus'")
    origem = pasta_origem(config)
    foto = Path(foto) if foto else origem
    if not (foto and (foto / FOTO_OBRIGATORIA).exists()):
        raise NaoPronto(f"não há foto do Fracttal ({FOTO_OBRIGATORIA}) em {foto}")
    trabalho = pasta_trabalho(config)
    sufixo = re.sub(r"[^a-z0-9]+", "-", (rotulo or "").lower()).strip("-")
    rid = datetime.now(_BRT).strftime("%Y%m%d-%H%M%S") + f"-{semana}-foto" + (f"-{sufixo}" if sufixo else "")
    pasta = trabalho / "geracoes" / rid
    (pasta / "saida").mkdir(parents=True, exist_ok=False)
    try:
        insumos = _preparar(config, semana, pasta, trabalho, origem, historico)
        fama = _fama(config, ler_o_fracttal=False)
    except NaoPronto:
        shutil.rmtree(pasta, ignore_errors=True)
        raise
    copiados = {}
    for nome in FOTO:
        p = foto / nome
        if p.exists():
            shutil.copy2(p, pasta / nome)       # copy2: a idade do arquivo vai junto (o TTL do motor é por ela)
            copiados[nome] = {"sha": _sha(pasta / nome), "de": _quando(p.stat().st_mtime)}
    st = {"id": rid, "semana": semana, "estado": "rodando", "inicio": datetime.now(_BRT).isoformat(timespec="seconds"),
          "credencial": f"nenhuma: foto do Fracttal de {copiados[FOTO_OBRIGATORIA]['de']}", "insumos": insumos,
          "motor": str(caminho_motor(config)), "historico": historico,
          "foto": {"pasta": str(foto), "arquivos": copiados}}
    _gravar(pasta, st)
    saida = pasta / "saida" / "sombra.xlsx"
    _executar(pasta, st, _ambiente_foto(pasta, saida), caminho_motor(config), origem, saida, fama)
    # a prova de que o Fracttal não foi lido: o motor regrava o cache quando lê, e aqui ele saiu como entrou (com a FAMA
    # ligada, como ele entrou no motor: a foto com as OS da FAMA)
    if (st.get("fama") or {}).get("cache_sha"):
        copiados[FOTO_OBRIGATORIA]["sha"] = st["fama"]["cache_sha"]
    st["foto"]["intacta"] = all(_sha(pasta / n) == c["sha"] for n, c in copiados.items())
    _gravar(pasta, st)
    return st


def _cauda(p: Path, n: int) -> str:
    try:
        linhas = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    return "\n".join(linhas[-n:]).strip()


def _pasta_rodada(config, rid: str) -> Path | None:
    if not RODADA_RE.match(rid or ""):
        return None
    p = pasta_trabalho(config) / "geracoes" / rid
    return p if (p / "status.json").exists() else None


def planilha(config, rid: str) -> Path | None:
    """A `saida/sombra.xlsx` da rodada (a que o Publicar no App manda como "Programação Semana NN.xlsx"), ou None:
    rodada que não existe, id fora do formato (nada de caminho montado de fora) ou rodada sem a planilha."""
    p = _pasta_rodada(config, rid)
    f = p / "saida" / "sombra.xlsx" if p else None
    return f if f and f.is_file() else None


def ler_status(config, rid: str) -> dict | None:
    p = _pasta_rodada(config, rid)
    if not p:
        return None
    try:
        return json.loads((p / "status.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def log(config, rid: str, ultimas: int | None = None) -> str:
    p = _pasta_rodada(config, rid)
    if not p:
        return ""
    if ultimas:
        return _cauda(p / "log_motor.txt", ultimas)
    try:
        return (p / "log_motor.txt").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def ativa(config, rid: str) -> bool:
    """A rodada está de fato rodando neste processo? Um status "rodando" de um Nexus que reiniciou no meio não está."""
    ativo = _rodando.get(str(pasta_trabalho(config).resolve()))
    return bool(ativo and ativo[0] == rid and ativo[1].is_alive())


def aguardar(config, rid: str, timeout: float) -> dict | None:
    ativo = _rodando.get(str(pasta_trabalho(config).resolve()))
    if ativo and ativo[0] == rid:
        ativo[1].join(timeout)
    return ler_status(config, rid)


def ultimas(config, n: int | None = 8) -> list[dict]:
    """As `n` rodadas mais novas QUE TÊM status (None = todas, o "Mostrar tudo" de 27/11/2026). A pasta sem status (a
    rodada que morreu antes de gravá-lo: as tentativas de 27/11 na cota de disco cheia) não conta: antes ela entrava nas 8
    e a lista encolhia para 4."""
    base = pasta_trabalho(config) / "geracoes"
    if not base.is_dir():
        return []
    out = []
    for p in sorted((x for x in base.iterdir() if RODADA_RE.match(x.name)), reverse=True):
        st = ler_status(config, p.name)
        if st:
            out.append(st)
            if n is not None and len(out) >= n:
                break
    return out
