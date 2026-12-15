"""Carga ÚNICA do histórico da programação ORIGINAL e das atividades fora do plano (15/12/2026).

O pedido: uma ferramenta de acompanhamento do PCM, feita por uma pessoa da Grid, que só lê o banco, quer o plano
ORIGINAL de cada semana separado do atualizado, desde a W21, e as atividades extras. O `banco_dados.json` guarda só as 4
semanas mais recentes; as anteriores só existem no git do repositório do PCM (~7.200 versões desde 28/05/2026, uma a
cada ~30 min). Esta ferramenta varre as versões UMA vez e escolhe, para cada semana:
- a ORIGINAL: a última versão em que a semana ainda não era a ativa do App e de antes da segunda-feira 00:00 (Brasília)
  (`programacao_original.py` diz por quê: na virada o robô acrescenta as reprogramadas da semana anterior). A semana que
  só apareceu no arquivo já ativa ou começada fica com a 1ª versão em que apareceu (a publicada atrasada), e a
  `versao_regra` de cada linha diz qual das duas regras valeu. Das semanas que existem nos dois formatos do arquivo
  (W23 e W24), vale o formato que tem a versão de antes da virada. A semana ainda não congelada entra provisória
  (`fechada` = 0) com a versão mais nova; a carga de hora em hora a segue até a virada;
- as EXTRAS (`foraDoPlano`): a MESMA versão que a carga única do `fato_programacao` escolheu para a semana
  (`carregar_programacao_historica.Escolha`: a última que só perdeu blocos depois de fechada), para o plano e as extras
  da semana saírem da mesma foto (a tarefa nunca está nos dois). As semanas do arquivo atual saem dele, como na carga.
Monta com o MESMO código da carga de hora em hora (`programacao_original.fato_original` e `fato_fora_do_plano`, os mesmos
IDs do cadastro) e imprime, por semana, quantos blocos da original continuam no plano atualizado (o mesmo
`programacao_id` no `fato_programacao`), quantos saíram ou mudaram e quantos entraram depois.

- o BACKLOG (`pendentes`): a mesma versão da original (o que não coube no plano publicado).
Uso (só lê o git e o banco; com --gravar, grava SÓ os três livros novos; o Fracttal não é tocado):
    python ferramentas/carregar_programacao_original.py              ensaio: monta e mede, não grava
    python ferramentas/carregar_programacao_original.py --gravar     grava e confere relendo por GET
    --so pendentes    grava só os livros pedidos (original, fora, pendentes)
    --repo PASTA / --sem-atualizar   como em carregar_programacao_historica.py
Imprime só contagens e IDs: nenhum nome de pessoa.
"""
import argparse
import json
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import carregar_programacao_historica as H

from nexus.dados import programacao as P
from nexus.dados import programacao_original as O


class Original:
    """A versão da original de UMA semana (num formato): a última antes da virada e a 1ª em que apareceu."""

    def __init__(self, week: str):
        self.week = week
        self.antes = self.primeira = self.ultima = None

    def ver(self, i: int, ts: int, ativa):
        self.primeira = i if self.primeira is None else self.primeira
        self.ultima = i
        if not O.congelada(self.week, datetime.fromtimestamp(ts, H._BRT), ativa):
            self.antes = i


def varrer(repo: Path, vs: list, progresso=None) -> tuple[dict, dict]:
    """({(week, formato): Escolha}, {(week, formato): Original}) numa passada só pelas versões."""
    bl = H.Blobs(repo)
    escolhas, originais = {}, {}
    try:
        for i, v in enumerate(vs):
            try:
                dados = json.loads(bl.ler(v["blob"]))
            except ValueError:
                continue
            ano = datetime.fromtimestamp(v["ts"], H._BRT).year
            v["gerado"] = (dados or {}).get("geradoEm") or (dados or {}).get("gerado_em")
            ativa = str((dados or {}).get("semana_ativa") or "").upper() or None
            for s in (dados or {}).get("semanas") or []:
                if not isinstance(s, dict):
                    continue
                s2 = H.formato_atual(s, ano)
                if s2 is None or P.segunda_da_semana(s2["week"]) is None:
                    continue
                k = (s2["week"].upper(), "atual" if s2 is s else "antigo")
                escolhas.setdefault(k, H.Escolha(*k)).ver(i, v["ts"], P.ids_dos_blocos(s2))
                originais.setdefault(k, Original(k[0])).ver(i, v["ts"], ativa)
            if progresso and i % 500 == 0:
                progresso(i, len(vs))
    finally:
        bl.fechar()
    return escolhas, originais


def _por_semana(d: dict) -> dict:
    """{week: valor}: o formato atual quando a semana existe nele; o antigo só para a que nunca chegou a ele."""
    out = {}
    for (week, formato), e in sorted(d.items()):
        if formato == "atual" or week not in out:
            out[week] = (formato, e)
    return out


def _originais_por_semana(d: dict) -> dict:
    """{week: (formato, Original)}: o formato que tem a versão de antes da virada (o atual quando os dois têm); sem
    nenhum, o que apareceu primeiro. Caso: a W23 tem versão de antes da virada só no formato antigo (29/05); no atual
    ela só apareceu em 19/06, depois de acabar."""
    out = {}
    for (week, formato), o in d.items():
        chave = (o.antes is not None, formato == "atual", -o.primeira)
        if week not in out or chave > out[week][0]:
            out[week] = (chave, (formato, o))
    return {w: v for w, (_c, v) in out.items()}


def montar(config, sessao, repo: Path, *, atualizar: bool = True, agora: datetime | None = None, log=print) -> dict:
    if H._git(repo, "rev-parse", "--is-shallow-repository").strip() != "false":
        raise SystemExit(f"{repo} é um clone raso: faltariam as semanas antigas (use um clone completo)")
    if atualizar:
        H._git(repo, "fetch", "--quiet", "origin", f"+refs/heads/{H.RAMO}:refs/heads/{H.RAMO}")
    t0 = time.time()
    agora = agora or datetime.now(H._BRT)
    ctx = H._contexto(config, sessao)
    if ctx["dados_pcm"] is None:
        raise SystemExit("sem o banco_dados.json atual (GitHub fora do ar?): nada montado")
    vs = H.versoes(repo)
    log(f"{len(vs)} versões de {H.ARQUIVO} no git ({H._quando(vs[0]['ts'])} a {H._quando(vs[-1]['ts'])})")
    esc, ori = varrer(repo, vs, lambda i, n: log(f"  varrendo {i}/{n} ({round(time.time() - t0)} s)"))
    esc, ori = _por_semana(esc), _originais_por_semana(ori)
    lig, pessoas, equip = ctx["lig"], ctx["pessoas"], ctx["equip"]
    atuais = sorted({str(s.get("week")).upper() for s in ctx["dados_pcm"].get("semanas") or [] if s.get("week")})
    original, fora, pendentes, outros, por_semana = [], [], [], {}, {}
    for week in sorted(ori, key=P.segunda_da_semana):
        formato, o = ori[week]
        ativa_agora = str(ctx["dados_pcm"].get("semana_ativa") or "").upper() or None
        comecou = O.congelada(week, agora, ativa_agora)
        if not comecou:
            i, regra = o.ultima, O.REGRA_ANTES
        elif o.antes is not None:
            i, regra = o.antes, O.REGRA_ANTES
        else:
            i, regra = o.primeira, O.REGRA_ATRASADA
        v = vs[i]
        dados = H.semana_da_versao(repo, v, week, formato)
        linhas, _r = O.fato_original(dados, lig, pessoas, equip, versao_em=H._quando(v["ts"]), regra=regra,
                                     fechada=comecou, lido_em=H._quando(v["ts"])) if dados else ([], {})
        original += linhas
        # o backlog sai da MESMA versão da original: o que não coube no plano publicado
        pl, rp = O.fato_pendentes(dados, lig, equip, versao_em=H._quando(v["ts"]), regra=regra, fechada=comecou,
                                  lido_em=H._quando(v["ts"])) if dados else ([], {})
        pendentes += pl
        for k, n in (rp.get("motivo_outro") or {}).items():
            outros[k] = outros.get(k, 0) + n
        info = {"original_versao": v["commit"][:9], "original_em": H._quando(v["ts"]), "regra": regra,
                "fechada": comecou, "formato": formato, "blocos_original": len(linhas), "pendentes": len(pl)}
        if week in atuais:
            fl, _rf = O.fato_fora_do_plano({"semanas": [s for s in ctx["dados_pcm"]["semanas"]
                                                        if str(s.get("week")).upper() == week]},
                                           lig, pessoas, equip, ctx["lido_em"])
            info["extras_de"] = "arquivo atual"
        else:
            e = esc[week][1]
            ve = vs[e.escolhida]
            de = H.semana_da_versao(repo, ve, week, esc[week][0])
            fl, _rf = O.fato_fora_do_plano(de, lig, pessoas, equip, H._quando(ve["ts"])) if de else ([], {})
            info["extras_de"] = f"{ve['commit'][:9]} ({H._quando(ve['ts'])}, a versão do fato_programacao)"
        fora += fl
        info["extras"] = len(fl)
        por_semana[week] = info
    _comparar(ctx, original, por_semana)
    return {"ctx": ctx, "original": original, "fora": fora, "pendentes": pendentes, "pendente_motivo_outro": outros,
            "por_semana": por_semana, "atuais": atuais,
            "agora": agora, "tempo_s": round(time.time() - t0, 1)}


def _comparar(ctx, original: list, por_semana: dict) -> None:
    """Por semana: os blocos da original que continuam no fato_programacao do banco (o mesmo programacao_id), os que
    saíram ou mudaram de dia ou hora e os que entraram depois. Sem o fato do banco, não compara."""
    try:
        atual = ctx["le"].ler(P.LIVRO, P.ABA)
    except Exception:       # noqa: BLE001 — a comparação é relatório; sem ela, só falta a medida
        return
    i_id, i_s = O.CAB_ORIGINAL.index("programacao_id"), O.CAB_ORIGINAL.index("data_id_semana")
    ids_atual: dict = {}
    for d in atual:
        ids_atual.setdefault(P.semana_iso(d.get("data_id_semana")), set()).add(d.get("programacao_id"))
    ids_orig: dict = {}
    for l in original:
        ids_orig.setdefault(P.semana_iso(l[i_s]), set()).add(l[i_id])
    for week, info in por_semana.items():
        a, o = ids_atual.get(week), ids_orig.get(week) or set()
        if a is None:
            info["no_fato_programacao"] = "semana fora do fato"
            continue
        info.update(mantidos=len(o & a), sairam_ou_mudaram=len(o - a), entraram_depois=len(a - o))


def _publicar_e_conferir(config, sessao, livro, nome, aba, cab, chave, linhas, como, com_fechadas, log) -> dict:
    from nexus.dados import carga, livros
    base, le = carga._base(config), carga._Leitor(carga._base(config), sessao)
    no_banco = []
    if le.abas(livro):
        no_banco = livros.ler(base, sessao, livro, aba)
        if not no_banco:
            raise SystemExit(f"{livro}: o livro existe e o fato veio vazio: nada gravado (o fato não encolhe)")
    # a semana que esta carga traz vence a do banco (a carga de hora em hora pode ter gravado antes, sem o git); a que
    # só o banco tem fica
    i_s = cab.index("data_id_semana")
    minhas = {O._semana_de(l, cab) for l in linhas}
    fica = [O._tipada(d, cab) for d in no_banco]
    fica = [l for l in fica if O._semana_de(l, cab) not in minhas]
    tudo = O.manter_lido_em(fica + [list(l) for l in linhas], no_banco, cab, chave)
    ids = [l[cab.index(chave)] for l in tudo]
    if len(ids) != len(set(ids)):
        raise SystemExit(f"{livro}: {len(ids) - len(set(ids))} ids repetidos: nada gravado")
    tab = {aba: (cab, tudo), "atualizacao": O.tabela_atualizacao(tudo, cab, datetime.now(H._BRT).isoformat(
        timespec="seconds"), carga._maquina(), "", como, com_fechadas)}
    enviado = Counter(P.semana_iso(l[i_s]) for l in tudo)
    log(f"{livro}: gravando {len(tudo)} linhas em {len(enviado)} semanas ({len(no_banco)} já no banco)")
    gravado = livros.publicar(livro, nome, tab, base=base, token=config["GRIDCO_SQL_TOKEN"], sessao=sessao)
    relido = livros.ler(base, sessao, livro, aba)
    no_banco_agora = Counter(P.semana_iso(d.get("data_id_semana")) for d in relido)
    sha_env = O.sha_linhas(tudo, cab)
    sha_rel = O.sha_linhas([O._tipada(d, cab) for d in relido], cab)
    conf = {"gravado": gravado, "linhas": len(relido),
            "semanas_diferentes": sorted(w for w in enviado.keys() | no_banco_agora.keys()
                                         if enviado.get(w) != no_banco_agora.get(w)),
            "sha_igual": sha_env == sha_rel, "ids_unicos": len({d.get(chave) for d in relido}) == len(relido)}
    if conf["semanas_diferentes"] or not conf["sha_igual"] or not conf["ids_unicos"]:
        raise SystemExit(f"CONFERÊNCIA FALHOU depois de gravar {livro}: " + json.dumps(conf, default=str))
    return conf


def gravar(config, sessao, r: dict, log=print, so: tuple = ("original", "fora", "pendentes")) -> dict:
    """Grava os livros de `so` e confere cada um relendo por GET. `--so pendentes` grava só o backlog (o caso de
    15/12/2026: a original e as extras já estavam gravadas e conferidas quando o backlog entrou)."""
    vazias = [w for w, i in r["por_semana"].items() if not i["blocos_original"]]
    if vazias and "original" in so:
        raise SystemExit(f"semanas sem bloco na original {vazias}: nada gravado")
    livros_ = {
        "original": (O.LIVRO_ORIGINAL, O.NOME_LIVRO_ORIGINAL, O.ABA_ORIGINAL, O.CAB_ORIGINAL, "programacao_id",
                     r["original"], O.COMO_LER_ORIGINAL, True),
        "fora": (O.LIVRO_FORA, O.NOME_LIVRO_FORA, O.ABA_FORA, O.CAB_FORA, "fora_id", r["fora"], O.COMO_LER_FORA,
                 False),
        "pendentes": (O.LIVRO_PENDENTE, O.NOME_LIVRO_PENDENTE, O.ABA_PENDENTE, O.CAB_PENDENTE, "pendente_id",
                      r["pendentes"], O.COMO_LER_PENDENTE, True)}
    return {livros_[k][0]: _publicar_e_conferir(config, sessao, *livros_[k], log) for k in so}


def relatorio(r: dict) -> dict:
    return {"semanas": len(r["por_semana"]), "original_linhas": len(r["original"]), "extras_linhas": len(r["fora"]),
            "pendentes_linhas": len(r["pendentes"]), "pendente_motivo_outro": r["pendente_motivo_outro"],
            "semanas_do_arquivo": r["atuais"], "por_semana": r["por_semana"], "tempo_s": r["tempo_s"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, default=H.REPO_PADRAO)
    ap.add_argument("--gravar", action="store_true", help="grava os dois livros e confere (sem: só ensaio)")
    ap.add_argument("--sem-atualizar", action="store_true", help="não roda o git fetch antes")
    ap.add_argument("--so", nargs="+", choices=("original", "fora", "pendentes"),
                    default=["original", "fora", "pendentes"], help="os livros a gravar (padrão: os três)")
    a = ap.parse_args()
    import requests

    from nexus import create_app
    app = create_app()
    s = requests.Session()
    log = lambda *x: print(*x, file=sys.stderr, flush=True)
    with app.app_context():
        r = montar(app.config, s, a.repo, atualizar=not a.sem_atualizar, log=log)
        rel = relatorio(r)
        if a.gravar:
            if not app.config.get("GRIDCO_SQL_TOKEN"):
                raise SystemExit("sem GRIDCO_SQL_TOKEN: nada gravado")
            rel["conferencia"] = gravar(app.config, s, r, log, tuple(a.so))
        else:
            rel["ensaio"] = "montado com o dado real; nada gravado"
    print(json.dumps(rel, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
