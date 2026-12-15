"""A programação ORIGINAL publicada de cada semana e as atividades fora do plano, como dois fatos (15/12/2026). PURO: não
lê rede, não lê arquivo, não grava. Quem lê a fonte é a carga de hora em hora (`carga._programacao_original` e
`carga._fora_do_plano`) e, para as semanas que já saíram do arquivo, a carga única do histórico
(`ferramentas/carregar_programacao_original.py`, que lê as versões do `banco_dados.json` no git do PCM).

O pedido: uma ferramenta de acompanhamento do PCM, feita por uma pessoa da Grid, que só LÊ o banco de hora em hora, quer
comparar o plano ORIGINAL de cada semana com as atividades extras, as reprogramações e a execução ao longo da semana,
desde a W21. O `fato_programacao` não serve para isso: é foto periódica, e a semana reprogramada troca as próprias
linhas (o plano de antes some); e as linhas `foraDoPlano` ficam fora dele por decisão de grão (`programacao.py`).

**fato_programacao_original** (livro `nexus_programacao_original`). Grão: o MESMO do `fato_programacao`, 1 linha = 1
bloco de agenda de uma tarefa planejada na semana, com o MESMO `programacao_id` (semana × OS × código × tarefa × dia ×
hora): o bloco que está nos dois não mudou; o que está só na original saiu ou mudou de dia ou hora (a reprogramação); o
que está só no `fato_programacao` entrou depois. Tipo: foto periódica (uma por semana, a do plano publicado, que fecha na segunda e não muda mais).
- **A regra da original:** a última versão do arquivo do PCM em que a semana ainda NÃO é a ativa do App
  (`semana_ativa` do arquivo) e que é de antes da segunda-feira 00:00 (Brasília). O Publicar (do Nexus ou do PC do PCM)
  manda a planilha, o robô do PCM regrava o `banco_dados.json`, e a semana republicada antes de virar a ativa troca a
  anterior: vale a última. No domingo à noite o robô faz da semana a ativa e, a partir daí, aplica os ajustes da semana
  em curso: as tarefas da semana anterior que não acabaram entram reprogramadas (medido no git em 15/12/2026: +498
  blocos na W38 na virada de 13/09 às 21:21, 407 com "reprog" = Sim; +58 na W45; +295 na W51 uma hora depois da virada),
  e depois o `Observacoes_Semana_Atual.txt` e o Quadro. Nada disso é o plano publicado. A semana que o arquivo só trouxe
  já ativa ou começada (publicada atrasada; as do formato antigo, W21 e W22, e a W25) fica com a 1ª versão em que
  apareceu, e a `versao_regra` diz isso.
- **De hora em hora:** enquanto a semana não é a ativa nem começou, ela entra PROVISÓRIA (`fechada` = 0) e cada leitura
  nova a troca; na 1ª leitura em que ela é a ativa (ou já começou), FECHA (`fechada` = 1) sem trocar as linhas, e não
  muda mais (`mesclar_original`). A semana que chega já congelada e não estava no banco entra fechada, com a regra da
  atrasada. A leitura é de hora em hora: a versão das :40 antes da virada, e não a do minuto exato (a carga única do
  histórico usa a versão exata do git).
- O status da tarefa não entra: na hora da publicação ele não diz nada (a execução está no `fato_programacao`).
- Usina, equipe e responsável são os do arquivo NAQUELA versão (o robô do PCM os reescreve pelo cadastro de cada rodada).

**fato_fora_do_plano** (livro `nexus_programacao_fora_do_plano`). Grão: 1 linha = 1 tarefa FINALIZADA no Fracttal fora do
plano da semana, como o robô do PCM a acrescenta: no dia em que acabou e com a duração real (semana × OS × código ×
tarefa × dia × hora). É execução, não agenda (por isso fora do `fato_programacao`). Tipo: snapshot periódico semanal, pela
mescla por semana como o `fato_programacao`: a semana que está no arquivo troca a do banco; a que saiu fica. A semana do
arquivo sem nenhuma extra não apaga as que o banco tem (o arquivo degradado de 26/10/2026, quando o Fracttal devolveu 0).

As chaves dos dois são as do `fato_programacao`: `os`, `codigo_ativo`, `tarefa_chave` (sha1 do texto normalizado; o texto
não entra), `data_id_*` (a dimensão de data), `usina_id`, `equipe_id`, `pessoa_id_*` (só o nome que é de UMA pessoa do
cadastro; nunca um ID chutado). Nenhum nome em claro.
"""
import hashlib
import re
from collections import Counter
from datetime import date, datetime

from . import programacao as P
from .fatos import os_do_fato

LIVRO_ORIGINAL = "nexus_programacao_original"
NOME_LIVRO_ORIGINAL = "Nexus · programação ORIGINAL publicada de cada semana (1 linha = 1 bloco de agenda)"
ABA_ORIGINAL = "fato_programacao_original"
FATO_ORIGINAL, TIPO_ORIGINAL = "programacao_original", "snapshot_periodico"
GRAO_ORIGINAL = ("1 linha = 1 bloco de agenda do plano publicado da semana (a última versão antes da segunda-feira); "
                 "o mesmo programacao_id do fato_programacao")
CHAVE_ORIGINAL = ("programacao_id",)
FONTES_ORIGINAL = (("pcm · banco_dados.json", "semanas[].rows sem foraDoPlano, a versão de antes da segunda-feira"),)

LIVRO_FORA = "nexus_programacao_fora_do_plano"
NOME_LIVRO_FORA = "Nexus · atividades fora do plano da semana (1 linha = 1 tarefa finalizada fora da programação)"
ABA_FORA = "fato_fora_do_plano"
FATO_FORA, TIPO_FORA = "fora_do_plano", "snapshot_periodico"
GRAO_FORA = ("1 linha = 1 tarefa finalizada no Fracttal fora do plano da semana (semana × OS × código × tarefa × dia × "
             "hora), no dia em que acabou e com a duração real")
CHAVE_FORA = ("fora_id",)
FONTES_FORA = (("pcm · banco_dados.json", "semanas[].rows com foraDoPlano"),)

# as colunas do plano: as do fato_programacao, sem as da execução (status, fim da execução), e a versão escolhida
_DO_PLANO = [c for c in P.CAB_PROGRAMACAO if c not in ("data_id_fim_execucao", "status_execucao", "status_os",
                                                        "lido_em")]
CAB_ORIGINAL = _DO_PLANO + ["versao_em", "versao_regra", "fechada", "lido_em"]
CAB_FORA = ["fora_id", "data_id_semana", "data_id_execucao", "data_id_criacao_os", "data_id_fim_execucao", "usina_id",
            "usina_ligada_por", "equipe_id", "pessoa_id_tecnico", "pessoa_id_responsavel", "equipamento_id",
            "equipamento_ligado_por", "codigo_ativo", "os", "tarefa_chave", "tipo_tarefa", "duracao_min",
            "deslocamento_min", "tempo_total_min", "hora_inicio", "hora_fim", "nova_os", "status_execucao",
            "status_os", "semana_gerada_em", "lido_em"]
# `sha_fonte` = o sha das linhas que o arquivo trouxe nesta leitura e `fechadas` = as semanas já fechadas no banco
# ("2026-W50,2026-W51"): com os dois iguais, a carga nem relê o fato do banco
CAB_ATUALIZACAO = ["gerado_em", "maquina", "duracao_s", "linhas", "semanas", "sha_linhas", "sha_fonte", "fechadas", "como_ler"]
MEDIDAS_ORIGINAL = (("duracao_min", "min", "aditiva"), ("deslocamento_min", "min", "aditiva"),
                    ("vezes_programada_qtd", "qtd", "nao"), ("criticidade_pts", "pts", "nao"),
                    *((c, "1/0", "aditiva") for c in ("primeiro_bloco", "reprogramada", "termo", "paralelo",
                                                       "nova_os", "rolada", "fechada")))
MEDIDAS_FORA = (("duracao_min", "min", "aditiva"), ("deslocamento_min", "min", "aditiva"),
                ("tempo_total_min", "min", "aditiva"), ("nova_os", "1/0", "aditiva"))

REGRA_ANTES = "a última versão antes de a semana virar a ativa do App"
REGRA_ATRASADA = "publicada já ativa ou começada: a 1ª versão em que apareceu"
_INTEIRAS = {"fechada", "data_id_execucao", "tempo_total_min", "folga_pct", "em_andamento_dias_qtd", "mpm_fim_do_mes"}


def _semana_de(l: list, cab: list):
    return P._no_tipo("data_id_semana", l[cab.index("data_id_semana")])


def segunda(week) -> date | None:
    return P._segunda(week)


def ja_comecou(week, agora: datetime) -> bool:
    """A semana começa na segunda-feira 00:00 de Brasília (`agora` com fuso ou já em Brasília)."""
    seg = segunda(week)
    if seg is None:
        return False
    a = agora.astimezone(P._BRT) if agora.tzinfo else agora
    return a.date() >= seg


def congelada(week, agora: datetime, ativa=None) -> bool:
    """A original da semana não muda mais: a semana já começou ou já é (ou passou de) a ativa do App no arquivo."""
    if ja_comecou(week, agora):
        return True
    s, a = segunda(week), segunda(ativa)
    return bool(s and a and s <= a)


def fato_original(dados: dict | None, lig, pessoa_por_nome: dict | None, equip, *, versao_em: str, regra: str,
                  fechada: bool, lido_em) -> tuple[list, dict]:
    """(linhas no formato de CAB_ORIGINAL, relatório) das semanas de `dados` (uma versão do banco_dados.json): o
    `fato_programacao` dessa versão, só com as colunas do plano, mais a versão, a regra e se a semana já fechou."""
    linhas, rel = P.fato_programacao(dados, lig, pessoa_por_nome, equip, lido_em)
    idx = [P.CAB_PROGRAMACAO.index(c) for c in _DO_PLANO]
    lido = P._txt(lido_em) or None
    out = [[l[i] for i in idx] + [versao_em, regra, 1 if fechada else 0, lido] for l in linhas]
    return out, rel


def fato_fora_do_plano(dados: dict | None, lig, pessoa_por_nome: dict | None, equip, lido_em) -> tuple[list, dict]:
    """(linhas no formato de CAB_FORA, relatório só com contagens) das linhas `foraDoPlano` de todas as semanas."""
    lido = P._txt(lido_em) or None
    out, vistos, por_semana, repetidos = [], Counter(), Counter(), 0
    sem_u, como, sem_dia = Counter(), Counter(), 0
    for s in (dados or {}).get("semanas") or []:
        if not isinstance(s, dict) or not s.get("week"):
            continue
        week = P._txt(s.get("week")).upper()
        seg = P.segunda_da_semana(week)
        gerada = P._txt(s.get("geradaEm")) or None
        for r in s.get("rows") or []:
            if not isinstance(r, dict) or not r.get("foraDoPlano"):
                continue
            codigo, os_ = P._codigo(r.get("codigo")), P._os(r.get("os_id"))
            dia = P.data_do_bloco(s, r.get("dia"))
            sem_dia += dia is None
            uid, por = lig.usina(r.get("usina"), codigo)
            eq_id, eq_como = P._equipamento(equip, codigo)
            base = "fora|" + P._base_do_bloco(week, r)
            vistos[base] += 1
            if vistos[base] > 1:
                repetidos += 1
                base += f"|{vistos[base]}"
            if uid is None:
                sem_u[P._txt(r.get("usina"))] += 1
            como[por] += 1
            por_semana[week] += 1
            seg_total = P._num(r.get("tempo_total_s"))
            out.append([
                hashlib.sha1(base.encode("utf-8")).hexdigest()[:16], seg, dia,
                P._dia_de_brasilia(r.get("dataCriacao")), P._dia_de_brasilia(r.get("dataFinal")), uid, por,
                lig.equipe(r.get("cluster")), P._pessoa(pessoa_por_nome, r.get("resp_os")),
                P._pessoa(pessoa_por_nome, r.get("responsavel")), eq_id, eq_como, codigo, os_do_fato(os_),
                P.tarefa_chave(r.get("tarefa")), P._txt(r.get("tipo")) or None, P._minutos(r.get("duracao")),
                P._minutos(r.get("desloc")),
                round(seg_total / 60) if isinstance(seg_total, (int, float)) and seg_total >= 0 else None,
                P._hora(r.get("h_ini")), P._hora(r.get("h_fim")), P._nova_os(r),
                P._dominio(r.get("status") or r.get("status_bd"), P.STATUS_EXECUCAO),
                P._dominio(r.get("statusPai"), P.STATUS_OS), gerada, lido])
    rel = {"linhas": len(out), "por_semana": dict(sorted(por_semana.items())), "repetidos": repetidos,
           "sem_usina": sum(sem_u.values()), "usinas_sem_ligacao": len(sem_u), "sem_dia": sem_dia,
           "usina_ligada_por": dict(como)}
    return out, rel


def _tipada(l, cab: list) -> list:
    """A linha lida do banco (dicionário, números às vezes como texto) no formato da lista, com os tipos do fato."""
    if isinstance(l, (list, tuple)):
        return list(l)
    out = []
    for c in cab:
        v = l.get(c)
        if c in _INTEIRAS:
            out.append(P._qtd(v) if c != "data_id_execucao" else P._id(v))
        else:
            out.append(P._no_tipo(c, v))
    return out


def mesclar_original(no_banco: list, da_fonte: list, agora: datetime, ativa=None, cab: list | None = None) -> list:
    """O que vale no banco depois desta leitura, semana a semana:
    - semana FECHADA no banco: fica como está (a original não muda mais);
    - semana do arquivo que não está congelada (`congelada`: nem começou nem é a ativa do App): a versão de agora,
      provisória (troca a provisória do banco);
    - semana do arquivo congelada: com a provisória no banco, ela FECHA com as linhas dela (a última leitura antes da
      virada); sem nada no banco, entra a de agora, fechada, com a regra da publicada atrasada;
    - semana só do banco: fica.
    `da_fonte` = as linhas de `fato_original` (ou de `fato_pendentes`, com `cab` = CAB_PENDENTE) da versão de agora
    (provisórias: `fechada` = 0)."""
    cab = cab or CAB_ORIGINAL
    i_f, i_r = cab.index("fechada"), cab.index("versao_regra")
    banco = [_tipada(l, cab) for l in no_banco or []]
    por_sem_banco: dict = {}
    for l in banco:
        por_sem_banco.setdefault(_semana_de(l, cab), []).append(l)
    por_sem_fonte: dict = {}
    for l in da_fonte or []:
        por_sem_fonte.setdefault(_semana_de(l, cab), []).append(list(l))
    out = []
    for sem in sorted(set(por_sem_banco) | set(por_sem_fonte), key=lambda x: x or 0):
        b, f = por_sem_banco.get(sem) or [], por_sem_fonte.get(sem) or []
        if b and all(l[i_f] == 1 for l in b):
            out += b
            continue
        if not f:
            out += b
            continue
        comecou = sem is not None and congelada(P.semana_iso(sem) or "", agora, ativa)
        if not comecou:
            out += [l[:i_f] + [0] + l[i_f + 1:] for l in f]
        elif b:
            out += [l[:i_f] + [1] + l[i_f + 1:] for l in b]
        else:
            out += [l[:i_r] + [REGRA_ATRASADA, 1] + l[i_f + 1:] for l in f]
    return out


def mesclar_fora(no_banco: list, da_fonte: list, semanas_do_arquivo: set) -> list:
    """A semana do arquivo troca a do banco; a que saiu do arquivo fica. A semana do arquivo SEM extra nenhuma não apaga
    as do banco (o arquivo degradado). `semanas_do_arquivo` = os data_id_semana que o arquivo trouxe."""
    cab = CAB_FORA
    banco = [_tipada(l, cab) for l in no_banco or []]
    com_extra = {_semana_de(l, cab) for l in da_fonte or []}
    trocam = {s for s in semanas_do_arquivo if s in com_extra}
    return [l for l in banco if _semana_de(l, cab) not in trocam] + [list(l) for l in da_fonte or []]


def sha_linhas(linhas: list, cab: list) -> str:
    """O sha das linhas sem o `lido_em` (que muda a cada leitura sem nada mudar), em ordem estável."""
    i = cab.index("lido_em")
    corpo = sorted("\x1f".join("" if v is None else str(v) for j, v in enumerate(l) if j != i) for l in linhas)
    return hashlib.sha256("\x1e".join(corpo).encode("utf-8")).hexdigest()[:16]


def manter_lido_em(linhas: list, no_banco: list, cab: list, chave: str) -> list:
    """A linha que não mudou guarda o `lido_em` que já está no banco: a API guarda uma versão de cada linha que muda (o
    banco cheio de 05/12/2026), e trocar só o `lido_em` de todas as linhas a cada hora encheria o histórico à toa."""
    i_k, i_l = cab.index(chave), cab.index("lido_em")
    antes = {}
    for l in no_banco or []:
        t = _tipada(l, cab)
        antes[t[i_k]] = t
    out = []
    for l in linhas:
        a = antes.get(l[i_k])
        if a is not None and [v for j, v in enumerate(a) if j != i_l] == [v for j, v in enumerate(l) if j != i_l]:
            l = l[:i_l] + [a[i_l]] + l[i_l + 1:]
        out.append(l)
    return out


def semanas(linhas: list, cab: list) -> list:
    return sorted({P.semana_iso(_semana_de(l, cab)) for l in linhas if _semana_de(l, cab)})


def fechadas(linhas: list, cab: list | None = None) -> list:
    """As semanas (ISO) com todas as linhas fechadas."""
    cab = cab or CAB_ORIGINAL
    i_f = cab.index("fechada")
    por = {}
    for l in linhas:
        por.setdefault(_semana_de(l, cab), []).append(l[i_f] == 1)
    return sorted(P.semana_iso(s) for s, v in por.items() if s and all(v))


def nada_a_fazer(da_fonte: list, agora: datetime, ant: dict, ativa=None, cab: list | None = None) -> bool:
    """A leitura de agora não muda a original: as linhas do arquivo são as da última gravação e toda semana do arquivo
    congelada está fechada no banco. Sem isto, a carga releria o fato inteiro do banco toda hora."""
    cab = cab or CAB_ORIGINAL
    if not ant or str(ant.get("sha_fonte") or "") != sha_linhas(da_fonte, cab):
        return False
    ja = set(filter(None, str(ant.get("fechadas") or "").split(",")))
    comecadas = {P.semana_iso(s) for s in {_semana_de(l, cab) for l in da_fonte}
                 if s and congelada(P.semana_iso(s) or "", agora, ativa)}
    return comecadas <= ja


def tabela_atualizacao(linhas: list, cab: list, iso: str, maquina: str, sha_fonte: str, como_ler: str,
                       com_fechadas: bool) -> tuple:
    return (CAB_ATUALIZACAO, [[iso, maquina, None, len(linhas), len(semanas(linhas, cab)), sha_linhas(linhas, cab),
                               sha_fonte, ",".join(fechadas(linhas, cab)) if com_fechadas else None, como_ler]])


COMO_LER_ORIGINAL = ("1 linha = 1 bloco do plano publicado; o mesmo programacao_id do fato_programacao; fechada = 1: "
                     "a semana começou e a original não muda mais")
COMO_LER_FORA = "1 linha = 1 tarefa finalizada fora do plano da semana; mescla por semana"


# ── o backlog da semana: as tarefas que não couberam (os `pendentes` do arquivo do PCM) ──────────────────────────
# 15/12/2026, a mesma ferramenta de acompanhamento pediu o backlog completo com as tarefas que não couberam. O motor do
# PCM põe em `semanas[].pendentes` a tarefa que ele não conseguiu pôr na agenda e o porquê (o `motivo`, texto do
# motor). Desde a W32; o código do ativo só desde outubro; sem datas (a criação e a programada da OS estão no
# `nexus_os · fato_tarefa_os`, pela OS e pelo código). Segue a regra da original: a lista do plano publicado, congelada
# na virada da semana para a ativa do App.
LIVRO_PENDENTE = "nexus_programacao_pendentes"
NOME_LIVRO_PENDENTE = "Nexus · tarefas que não couberam na programação publicada da semana (o backlog do motor)"
ABA_PENDENTE = "fato_pendente_programacao"
FATO_PENDENTE, TIPO_PENDENTE = "pendente_programacao", "snapshot_periodico"
GRAO_PENDENTE = ("1 linha = 1 tarefa que o motor do PCM não pôs na agenda publicada da semana (semana × OS × código × "
                 "tarefa), com o motivo")
CHAVE_PENDENTE = ("pendente_id",)
FONTES_PENDENTE = (("pcm · banco_dados.json", "semanas[].pendentes, a versão de antes da virada"),)
CAB_PENDENTE = ["pendente_id", "data_id_semana", "usina_id", "usina_ligada_por", "equipe_id", "equipamento_id",
                "equipamento_ligado_por", "codigo_ativo", "os", "tarefa_chave", "tipo_tarefa", "duracao_min",
                "nao_coube_codigo", "nao_coube_dias", "folga_pct", "em_andamento_dias_qtd", "mpm_fim_do_mes",
                "versao_em", "versao_regra", "fechada", "lido_em"]
MEDIDAS_PENDENTE = (("duracao_min", "min", "aditiva"), ("folga_pct", "%", "nao"),
                    ("em_andamento_dias_qtd", "qtd", "nao"), ("mpm_fim_do_mes", "1/0", "aditiva"),
                    ("fechada", "1/0", "aditiva"))
COMO_LER_PENDENTE = ("1 linha = 1 tarefa que não coube na agenda publicada da semana; nao_coube_codigo = o porquê; "
                     "fechada = 1: a semana virou a ativa do App e a lista não muda mais")
# o motivo do motor, na ordem em que se testa (o texto medido no arquivo em 15/12/2026)
_MOTIVOS = (
    ("sem_folga_nos_dias_da_usina", r"Sem folga \((\d+)% do dia\) nos dias em que a usina pode ser atendida \(([^)]*)\)"),
    ("sem_folga_na_semana", r"Sem folga \((\d+)% do dia\) nos dias da semana"),
    ("dia_fixo_sem_folga", r"Dia fixo pelo PCM \(([^)]*)\) sem folga \((\d+)% do dia\)"),
    ("sem_capacidade_no_dia_da_usina", r"Sem capacidade no\(s\) dia\(s\) atribuído\(s\) à usina"),
    ("mpa_sem_capacidade_noturna", r"MPA excede a capacidade noturna"),
    ("usina_sem_dia_na_semana", r'Usina ".*" não recebeu dia na semana'),
    ("dia_fixado_sem_capacidade", r"Pin: OS \S+ não coube no dia"),
    ("observacao_dia_cheio", r"Observação \(([^)]*)\): dia cheio"),
    # o motor de agosto a outubro de 2026 escrevia assim (o "Modo A"): a OS não coube nos dias em que a usina é atendida
    ("nao_coube_nos_dias_da_usina", r"Modo A: OS \S+ não coube nos dias \[([^\]]*)\]"),
)
NAO_COUBE_CODIGOS = tuple(c for c, _r in _MOTIVOS) + ("outro",)


def motivo_do_motor(texto) -> dict:
    """O motivo do motor em colunas: o código (`NAO_COUBE_CODIGOS`; "outro" = texto que o motor passou a escrever e esta
    lista não conhece, contado no relatório da carga para entrar aqui), os dias permitidos, a folga do dia, há quantos
    dias a OS está em andamento ("[+43d em andamento]") e se é a MPM do fim do mês. O texto NÃO vai ao fato (regra da
    casa: coluna de motivo em texto não entra; o domínio fechado, sim); `motivo_texto` fica só no relatório."""
    t = P._txt(texto)
    m = re.match(r"\[\+(\d+)d em andamento\]\s*", t)
    andamento = int(m.group(1)) if m else None
    t = t[m.end():] if m else t
    mpm = 1 if t.startswith("MPM do fim do mês:") else 0
    corpo = t.split(":", 1)[1].strip() if mpm else t
    out = {"nao_coube_codigo": "outro", "nao_coube_dias": None, "folga_pct": None, "em_andamento_dias_qtd": andamento,
           "mpm_fim_do_mes": mpm, "motivo_texto": re.sub(r'Usina "[^"]*"', "A usina", t) or None}
    for codigo, rx in _MOTIVOS:
        r = re.match(rx, corpo)
        if not r:
            continue
        out["nao_coube_codigo"] = codigo
        for g in r.groups():
            if g and g.isdigit():
                out["folga_pct"] = int(g)
            elif g:
                out["nao_coube_dias"] = ",".join(d.strip(" '\"") for d in g.split(",") if d.strip(" '\""))
        break
    return out


def fato_pendentes(dados: dict | None, lig, equip, *, versao_em: str, regra: str, fechada: bool,
                   lido_em) -> tuple[list, dict]:
    """(linhas no formato de CAB_PENDENTE, relatório só com contagens) dos `pendentes` de cada semana de `dados`."""
    lido = P._txt(lido_em) or None
    out, vistos, repetidos, sem_u, outros = [], Counter(), 0, 0, Counter()
    for s in (dados or {}).get("semanas") or []:
        if not isinstance(s, dict) or not s.get("week"):
            continue
        week = P._txt(s.get("week")).upper()
        seg = P.segunda_da_semana(week)
        for r in s.get("pendentes") or []:
            if not isinstance(r, dict):
                continue
            codigo, os_ = P._codigo(r.get("codigo")), P._os(r.get("os_id"))
            tch = P.tarefa_chave(r.get("tarefa"))
            uid, por = lig.usina(r.get("usina"), codigo)
            eq_id, eq_como = P._equipamento(equip, codigo)
            base = f"pend|{week}|{os_ or ''}|{codigo or ''}|{tch or ''}"
            vistos[base] += 1
            if vistos[base] > 1:
                repetidos += 1
                base += f"|{vistos[base]}"
            mot = motivo_do_motor(r.get("motivo"))
            if mot["nao_coube_codigo"] == "outro":
                outros[re.sub(r"\d+", "N", mot["motivo_texto"] or "")[:80]] += 1
            sem_u += uid is None
            out.append([
                hashlib.sha1(base.encode("utf-8")).hexdigest()[:16], seg, uid, por, lig.equipe(r.get("cluster")),
                eq_id, eq_como, codigo, os_do_fato(os_), tch, P._txt(r.get("tipo")) or None,
                P._minutos(r.get("duracao")), mot["nao_coube_codigo"], mot["nao_coube_dias"], mot["folga_pct"],
                mot["em_andamento_dias_qtd"], mot["mpm_fim_do_mes"], versao_em, regra,
                1 if fechada else 0, lido])
    return out, {"linhas": len(out), "repetidos": repetidos, "sem_usina": sem_u,
                 "motivo_outro": dict(outros.most_common(10))}
