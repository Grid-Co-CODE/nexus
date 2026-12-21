# -*- coding: utf-8 -*-
"""De onde o motor dos furos (`furos_r01.py`) tira cada coisa no servidor, e a conta em segundo plano.

- **BDs, Info Geral e Base UFV: do banco** (db_performace, a subida da coleta), não do Excel (Levi, 16/11/2026: "Faça
  ler pelo PG mesmo, pelos dados que estão no Postgre. Que em tese, no dia a dia, para um ser igual ao outro"). Prova de
  16/11: outubro do banco = Excel nas 74.927 células; novembro difere só no que entrou no Excel depois da última subida.
  A leitura inteira leva ~30 s e é guardada até a próxima subida (o `updated_at` dos dois livros); a aba velha que o
  banco não apaga sai pela régua de `furos_r01.velhas`.
- **Paradas do COS: as mesmas linhas do "Exportar CSV" da tela Ocorrências** (as normalizadas guardadas pelo
  `nexus/cos/normalizacoes.py` mais as em andamento), montadas pela MESMA função do CSV (`csv_linhas`): é o arquivo que a
  analista baixava (`ocorrencias-2026-11*.csv`), sem baixar. O COS só está ligado no servidor; sem ele, a tela avisa e
  novembro sai sem as paradas (fica mais furo, nunca menos).
- **Outubro (e os tickets que entram em novembro): congelados do HTML R01** (`furos_conf.Congeladas`).

A conta (sem o banco, ~1 s) é refeita a cada 10 min, na virada do dia e a cada subida nova; o último resultado fica em
`furos_calculo.json` para o reinício do Nexus não deixar a tela vazia.

**A leitura do COS pela metade não troca a conta inteira** (16/12/2026, Levi, com a CPP100 na tela: "ocorrências não
pegando direito"; o Inversor 1.2 desligado de 15/12 05:42 a 16/12 07:25, OS 22432, saía "pendente" no dia 15, e a linha
do COS do mapa só com as 3 ocorrências em aberto). O Nexus tinha reiniciado 7 vezes entre 08:42 e 09:28. A memória das
normalizações (`nexus/cos/normalizacoes.py`) recomeça vazia a cada reinício e a 1ª carga vem de 4 em 4 páginas, desde
agosto: a conta pegava a 1ª parte, sem dezembro, e ficava com ela por 10 minutos, com toda parada de dezembro virando
furo sem justificativa. Agora `leitura_cos` diz se a leitura veio inteira, e o `Servico`: espera a carga terminar quando
já tem conta para mostrar (`ESPERA_COS_S`); se mesmo assim faltou, guarda a conta inteira do dia no lugar da nova; e
tenta de novo em 1 minuto, não em 10. Sem conta inteira do dia (a 1ª abertura, a virada do dia), a conta sai com o que
veio, avisando.

A 1ª conta (sem resultado nenhum ainda) é a única que faz a tela esperar (Levi, 16/11/2026, na 1ª abertura: "demora para
ler hein"). Por isso: as abas do banco são lidas de 8 em 8 ao mesmo tempo (medido do PC: 28,8 s uma a uma, 12,3 s de 8
em 8, mesmo resultado), o COS é lido junto com o banco e não depois, e abrir a Coletas já dispara a conta, antes de a
pessoa clicar na aba (`coletas_tela.coletas`).
"""
import concurrent.futures as cf
import csv
import datetime as dt
import json
import logging
import os
import re
import threading
import time
import types

from . import furos_r01 as R
from .furos_conf import Congeladas

LIVROS = (("BD_Performance", "bd_performance"), ("BD_Thopen", "bd_thopen"))
REFAZER_S = 600
TENTAR_DE_NOVO_S = 60
# Quanto a conta espera a 1ª carga do COS terminar depois de um reinício (cada leitura traz mais 4 páginas de 500; de
# agosto a dezembro são ~14 páginas, a ~3 s cada). Só com uma conta já na tela: a 1ª abertura não espera.
ESPERA_COS_S = 180
PAUSA_COS_S = 0.2
ARQ_CALCULO = "furos_calculo.json"
LEITURAS_JUNTAS = 8             # abas do banco lidas ao mesmo tempo (ver o topo)


def _int(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def _quando(txt):
    """O `updated_at` da API em Brasília, sem fuso."""
    if not txt:
        return None
    try:
        d = dt.datetime.fromisoformat(str(txt).replace("Z", "+00:00"))
    except ValueError:
        return None
    if d.tzinfo is not None:
        d = d.astimezone(dt.timezone(dt.timedelta(hours=-3))).replace(tzinfo=None)
    return d


def subida_atrasada(subida, d1):
    """A subida do banco não cobre `d1` (ontem): o fechamento das 23:30 coleta até o próprio dia (depois das 22h,
    `fechamento_noturno.py` da coleta) e a subida vem logo depois, então só a subida de depois das 22h de `d1` (ou uma
    mais nova) já traz `d1`. Antes dela, o que a equipe pôs no Excel de `d1` aparece aqui como furo."""
    return not subida or subida < dt.datetime.combine(d1, dt.time(22, 0))


def marca_do_banco(livros):
    return tuple((k, (livros.get(k) or {}).get("updated_at")) for _s, k in LIVROS)


def _reduzir(src, nome, rows):
    """Uma aba do banco reduzida ao que o motor usa: ("info"|"base", linhas) ou ("bd", planilhas, último dia) ou None."""
    rows = sorted(rows, key=lambda x: _int(x.get("row_number")) or 0)
    if not rows:
        return None
    vals = [list(r.get("values") or []) for r in rows]
    if src == "BD_Performance" and nome == "Info Geral":
        return "info", [v for r, v in zip(rows, vals) if (_int(r.get("row_number")) or 0) >= 3]
    if src == "BD_Performance" and nome == "Base UFV":
        return "base", [v for r, v in zip(rows, vals) if (_int(r.get("row_number")) or 0) >= 2]
    p, _log = R.ler_abas(src, [(nome, list(rows[0].get("headers") or []), vals)])
    return ("bd", p, R.ultima_data(vals)) if p else None


def ler_banco(banco, juntas=LEITURAS_JUNTAS):
    """Os dois BDs do banco, aba por aba (cada uma já reduzida ao que o motor usa, para não segurar o banco inteiro na
    memória), `juntas` abas ao mesmo tempo; o resultado sai na ordem do banco, igual ao de uma por vez.
    -> dict(planilhas, cad, marca, subidas, velhas)."""
    livros, abas = banco.livros(), banco.abas()
    pedidos = [(src, nome, sh) for src, chave in LIVROS for nome, sh in (abas.get(chave) or {}).items()]
    with cf.ThreadPoolExecutor(max(1, juntas), thread_name_prefix="nexus-furos-banco") as ex:
        # cada leitura já reduz a sua aba: no máximo `juntas` abas cruas na memória ao mesmo tempo
        reduzidas = list(ex.map(lambda q: _reduzir(q[0], q[1], banco.linhas(q[2]["id"])), pedidos))
    planilhas, info, base, velhas, subidas = [], [], [], {}, {}
    for src, chave in LIVROS:
        subidas[src] = _quando((livros.get(chave) or {}).get("updated_at"))
        lidas, fins = [], {}
        for (s2, nome, _sh), r in zip(pedidos, reduzidas):
            if s2 != src or r is None:
                continue
            if r[0] == "info":
                info = r[1]
            elif r[0] == "base":
                base = r[1]
            else:
                fins[nome] = r[2]
                lidas += r[1]
        v = R.velhas(fins)
        velhas[src] = sorted([n, d.date().isoformat()] for n, d in v.items())
        planilhas += [p for p in lidas if p["sheet"] not in v]
    return dict(planilhas=planilhas, cad=R.cadastro(info, base), marca=marca_do_banco(livros), subidas=subidas,
                velhas=velhas)


# ── a usina de cada aba no cadastro do Nexus (30/11/2026: as OS de coleta da usina e o Criar OS no detalhe) ──────────
# A aba do BD liga à usina pelo de-para PUBLICADO (`cadastro_nexus · de_para`, os sistemas "BD_* · aba", o mesmo que o
# `dados/geracao.usina_da_aba` usa), e a usina dá o código do ativo dela no Fracttal (o `codigo` do cadastro, ex.:
# "RNGD-CTS100" da Crateús) e o nome que o OS Creator usa (o "Fracttal · Classificação 1", "RenoGrid - Crateús 1 - CE").
# Aba que o de-para liga a 2+ usinas não liga (a mesma regra do `usina_da_aba`).
LIVRO_CADASTRO = "cadastro_nexus"
SISTEMA_ABA = {"BD_Performance": "BD_Performance · aba", "BD_Thopen": "BD_Thopen · aba"}
SISTEMA_FRACTTAL = "Fracttal · Classificação 1"


def ler_cadastro(banco):
    """{"<fonte>|<aba>": {"uid", "codigo", "fracttal", "nome"}} do banco; {} sem o livro."""
    sh = (banco.abas() or {}).get(LIVRO_CADASTRO) or {}

    def dicts(nome):
        x = sh.get(nome)
        return [dict(zip(r.get("headers") or [], r.get("values") or [])) for r in banco.linhas(x["id"])] if x else []
    de_para, usinas = dicts("de_para"), dicts("usinas")
    por_id = {_int(u.get("usina_id")): u for u in usinas if _int(u.get("usina_id"))}
    fracttal, abas = {}, {}
    for d in de_para:
        uid, sis = _int(d.get("usina_id")), str(d.get("sistema") or "")
        if not uid:
            continue
        if sis == SISTEMA_FRACTTAL:
            fracttal.setdefault(uid, str(d.get("chave_externa") or "").strip())
        for src, sistema in SISTEMA_ABA.items():
            if sis == sistema:
                abas.setdefault(f"{src}|{str(d.get('chave_externa') or '').strip()}", set()).add(uid)
    out = {}
    for k, ids in abas.items():
        if len(ids) != 1:
            continue
        uid = next(iter(ids))
        u = por_id.get(uid) or {}
        fr = fracttal.get(uid, "")
        out[k] = {"uid": uid, "codigo": str(u.get("codigo") or "").strip(), "fracttal": fr,
                  "usina_fr": usina_do_grupo(fr), "nome": str(u.get("nome") or "").strip()}
    return out


# ── a usina do COS na aba de outra, repartida em abas ou com outra numeração (21/12/2026; ver `furos_r01._sub_de`) ─
# Do cadastro publicado (`cadastro_nexus`: usinas e de_para) e da estrutura das usinas (`nexus_estrutura_usina`:
# dim_inversor, os grupos de inversores de cada usina, e dim_supervisorio). Três jeitos, nesta ordem:
#   1. a aba da usina pelo de-para ("BD_* · aba"); sem aba própria (a Nova Londrina 2), a da outra usina do mesmo grupo
#      dos Dados Gerais do BD_Thopen ("Nova Londrina" = Nova Londrina 1 + 2). Cada grupo de inversores = um prefixo
#      dessa aba. Se a aba é só dela e começa no 1, vale só quando o nome do COS não acha aba ("so_sem_aba");
#   2. sem aba nenhuma no de-para (a Ouro Branco): cada grupo de inversores no supervisório dele, e o supervisório sem o
#      "(579)" do fim é o nome da aba ("Ouro Branco 3 (774)" = a aba "Ouro Branco 3"), uma aba por grupo.
# Aba ambígua (a usina ligada a duas abas, o grupo em dois supervisórios) não entra: o COS dela segue como antes.
LIVRO_ESTRUTURA = "nexus_estrutura_usina"
SISTEMA_GRUPO = "BD_Thopen · Dados Gerais Usinas"
LIVROS_BD = ("bd_thopen", "bd_performance")


def _sup_nome(n):
    return re.sub(r"^\(\d+\)\s*|\s*\(\d+\)$", "", str(n or "")).strip()


def ler_subusinas(banco):
    """{nome ou código da usina normalizado: {"grupos", "abas", "propria", "so_sem_aba"}} (o `sub` do `furos_r01`);
    {} sem os livros."""
    todas = banco.abas() or {}
    cad, est = todas.get(LIVRO_CADASTRO) or {}, todas.get(LIVRO_ESTRUTURA) or {}
    abas_bd = {R.norm(n): n for lk in LIVROS_BD for n in (todas.get(lk) or {})}

    def dicts(sh, nome):
        x = sh.get(nome)
        return [dict(zip(r.get("headers") or [], r.get("values") or [])) for r in banco.linhas(x["id"])] if x else []

    def vivo(r):
        return str(r.get("excluido") or "").strip().lower() not in ("sim", "1", "true")
    usinas, de_para = dicts(cad, "usinas"), dicts(cad, "de_para")
    invs, sups = dicts(est, "dim_inversor"), dicts(est, "dim_supervisorio")
    sup_nome = {_int(x.get("supervisorio_id")): _sup_nome(x.get("usina_supervisorio")) for x in sups if vivo(x)}
    pref = {}                                            # usina -> {prefixo: {supervisórios}}
    for r in invs:
        m = re.match(r"\s*Inversor\s*(\d+)\.", str(r.get("nome") or ""))
        if m and vivo(r):
            pref.setdefault(_int(r.get("usina_id")), {}).setdefault(int(m.group(1)), set()).add(_int(r.get("supervisorio_id")))
    aba, donos, grupo, membros = {}, {}, {}, {}
    for d in de_para:
        uid, sis, chave = _int(d.get("usina_id")), str(d.get("sistema") or ""), str(d.get("chave_externa") or "").strip()
        if not uid or not chave:
            continue
        if sis in SISTEMA_ABA.values():
            aba.setdefault(uid, set()).add(chave)
            donos.setdefault(chave, set()).add(uid)
        elif sis == SISTEMA_GRUPO:
            grupo.setdefault(uid, set()).add(chave)
            membros.setdefault(chave, set()).add(uid)
    por_id = {_int(u.get("usina_id")): u for u in usinas if _int(u.get("usina_id"))}
    grupos = {}
    for uid in por_id:
        ps = pref.get(uid) or {1: set()}                 # usina sem a estrutura dos inversores: o nome, pelo de-para
        minhas = aba.get(uid) or set()
        if len(minhas) == 1:
            tab = next(iter(minhas))
        elif not minhas:
            tab = {t for g in grupo.get(uid, ()) for v in membros.get(g, ()) if v != uid for t in aba.get(v, ())}
            tab = next(iter(tab)) if len(tab) == 1 else None
        else:
            continue
        if tab:
            grupos[uid] = [[tab, k] for k in sorted(ps)]
        elif not minhas and len(ps) > 1:
            gs = []
            for k in sorted(ps):
                ts = {abas_bd.get(R.norm(sup_nome.get(sid))) for sid in ps[k]} - {None}
                if len(ts) != 1:
                    break
                gs.append([ts.pop(), k])
            else:
                if len({t for t, _ in gs}) == len(gs):
                    grupos[uid] = gs
    usam = {}
    for uid, gs in grupos.items():
        for t, _ in gs:
            usam.setdefault(t, set()).add(uid)
    out, sufixos = {}, {}
    for u in por_id.values():
        suf = R.norm(str(u.get("codigo") or "").split("-")[-1])
        sufixos[suf] = sufixos.get(suf, 0) + 1
    for uid, gs in grupos.items():
        abas = list(dict.fromkeys(t for t, _ in gs))
        propria = all(usam[t] == {uid} and donos.get(t, {uid}) <= {uid} for t in abas)
        s = {"grupos": gs, "abas": abas, "propria": propria,
             "so_sem_aba": propria and len(abas) == 1 and gs[0][1] == 1}
        cod = str(por_id[uid].get("codigo") or "")
        # o código sem o cliente vale quando é único: a usina que mudou de cliente ganhou código novo no COS
        # ("CGC-SAP100", a antiga "THPN-SAP100", 21/12/2026)
        suf = cod.split("-")[-1] if "-" in cod and sufixos.get(R.norm(cod.split("-")[-1])) == 1 else None
        for k in (cod, por_id[uid].get("nome"), suf):
            if k and str(k).strip():
                out.setdefault(R.norm(k), s)
    return out


def usina_do_grupo(grupo):
    """"RenoGrid - Crateús 1 - CE" -> "Crateús 1": a usina como o OS Creator a lista (o 2º nível da árvore de ativos do
    Fracttal, `ativos_central`), que é o meio do nome do grupo; sem as três partes, o grupo inteiro."""
    partes = [x.strip() for x in str(grupo or "").split(" - ")]
    return " - ".join(partes[1:-1]) if len(partes) >= 3 else str(grupo or "").strip()


def anotar_cadastro(res, liga):
    """Põe em cada usina de cada mês o `cad` dela ({} = a aba sem usina no de-para)."""
    for mv in (res.get("months") or {}).values():
        for p in mv.get("plants") or []:
            p["cad"] = liga.get(f"{p['src']}|{p['usina']}") or {}


def leitura_cos(cfg, agora):
    """As linhas do "Exportar CSV" da tela Ocorrências, de todos os meses guardados: as em andamento e as normalizadas
    (sem as desfeitas), como dicts pelas colunas do CSV. -> (linhas ou None, aviso, o que falta).

    O que falta: "" = a leitura veio inteira (ou o COS não está ligado aqui, o PC: não há o que esperar); "carregando" =
    a 1ª carga depois do reinício ainda está pela metade, e pedir de novo traz a parte seguinte; "falhou" = a carga parou
    no meio ou o COS não respondeu, e pedir de novo agora não adianta (a fonte espera 1 minuto). Com falta, a conta dos
    furos não pode trocar a conta inteira por esta (ver o topo)."""
    from ...cos import andamento as AND
    from ...cos import normalizacoes as NO
    lt = NO.ler(cfg, agora)
    if not lt.dados:
        return None, lt.erro or "o COS não respondeu", "falhou" if AND.fonte(cfg).ligada else ""
    itens = [NO._item(n, agora) for n in lt.dados.get("itens") or []]
    normalizadas = sorted([i for i in itens if i["normalizada"]], key=lambda i: i["data"] or agora, reverse=True)
    ja = {i["registro"] for i in normalizadas}
    aviso, falta = "", ""
    if lt.dados.get("carregando"):
        falta = "falhou" if lt.erro else "carregando"
        aviso = ("a 1ª leitura do COS depois do reinício do Nexus " +
                 (f"parou pela metade ({lt.erro})" if lt.erro else "ainda está pela metade"))
    try:
        from ...torres.cos import _andamento_cos
        andamento, _l, erros = _andamento_cos(cfg, agora)
        if erros:
            aviso = "; ".join(x for x in [aviso, "em andamento: " + "; ".join(erros)] if x)
    except Exception as e:                                   # noqa: BLE001 — sem as abertas, o resto segue
        andamento, aviso = [], "; ".join(x for x in [aviso, f"as em andamento não vieram ({type(e).__name__})"] if x)
    andamento = [i for i in andamento if i["registro"] not in ja]
    rows = NO.csv_linhas(types.SimpleNamespace(itens=andamento + normalizadas))
    return [dict(zip(NO.CSV_COLUNAS, r)) for r in rows], aviso, falta


def linhas_cos(cfg, agora):
    """As linhas e o aviso de `leitura_cos`, para quem não precisa saber se a leitura veio inteira."""
    return leitura_cos(cfg, agora)[:2]


def linhas_cos_csv(caminho):
    """O CSV exportado da tela Ocorrências (bancada no PC, onde o COS não está ligado)."""
    with open(caminho, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))


class Servico:
    """A conta dos furos, uma por Nexus. `fabrica_banco()` -> pg.Banco; `ler_cos(agora)` -> (linhas, aviso);
    `relogio()` -> o agora em Brasília (sem fuso)."""

    def __init__(self, pasta, fabrica_banco, ler_cos, relogio):
        self.pasta = pasta
        self._fab, self._ler_cos, self._relogio = fabrica_banco, ler_cos, relogio
        self._trava = threading.Lock()
        self._rodando = False
        self._bd = None
        self.erro = ""
        self._falhou = 0
        self._res = self._do_disco()

    def _do_disco(self):
        try:
            with open(os.path.join(self.pasta, ARQ_CALCULO), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def _precisa(self, agora):
        r = self._res
        if not r:
            return time.time() - self._falhou >= TENTAR_DE_NOVO_S     # sem conta e o banco fora: não a cada clique
        if r.get("_dia") != agora.date().isoformat():
            return True
        # faltou COS na última conta (ou a inteira ficou no lugar dela): de novo em 1 min, não em 10
        return time.time() - (r.get("_feito") or 0) >= (TENTAR_DE_NOVO_S if r.get("_cos_falta") else REFAZER_S)

    def _cos_do_pedido(self, agora):
        """A leitura do COS no formato de `leitura_cos` (o leitor que devolve só o par, a bancada do CSV, veio inteiro).
        Com uma conta já na tela e a 1ª carga do COS pela metade, pede de novo até a carga terminar, por no máximo
        `ESPERA_COS_S`: cada pedido traz a parte seguinte. Sem conta nenhuma não espera (a tela está vazia)."""
        limite = time.monotonic() + ESPERA_COS_S
        while True:
            try:
                cos, aviso, *mais = self._ler_cos(agora)
                falta = mais[0] if mais else ""
            except Exception as e:                           # noqa: BLE001
                cos, aviso, falta = None, f"não consegui ler o COS ({type(e).__name__})", "falhou"
            if falta != "carregando" or not self._res or time.monotonic() >= limite:
                return cos, aviso, falta
            time.sleep(PAUSA_COS_S)                          # a leitura que voltasse na hora não gira à toa

    def _conta_inteira_do_dia(self, agora):
        """A conta guardada, se é de hoje e foi feita com o COS inteiro: a que a leitura pela metade não pode trocar."""
        r = self._res
        cos = ((r or {}).get("fontes") or {}).get("cos") or {}
        return r if r and r.get("_dia") == agora.date().isoformat() and cos.get("ligado") and not r.get("_cos_incompleta") else None

    def resultado(self, esperar=False):
        """O último resultado (ou None) e se há conta rodando; dispara a conta quando venceu. `esperar` segura o
        pedido só enquanto não existe conta nenhuma (a 1ª leitura do banco, ~30 s)."""
        agora = self._relogio()
        with self._trava:
            if not self._rodando and self._precisa(agora):
                self._rodando = True
                th = threading.Thread(target=self._rodar, name="nexus-furos-r01", daemon=True)
                th.start()
            else:
                th = None
        if esperar and th is not None and self._res is None:      # só a 1ª conta segura o pedido; depois, a de antes
            th.join()
        return self._res, self._rodando

    def guardado(self):
        """O último resultado (ou None) e se há conta rodando, SEM disparar a conta. Para quem só resume (o Início da
        Performance, 12/12/2026): a recontagem lê muitas abas do banco e é a tela dos furos que a pede; o Início só a
        pede (pelo `resultado`) quando não há conta nenhuma ou a guardada é de outro dia."""
        return self._res, self._rodando

    def refazer(self):
        """Na importação: a conta de novo agora (as congeladas mudaram)."""
        with self._trava:
            if self._res:
                self._res["_feito"] = 0
        return self.resultado()

    def _rodar(self):
        try:
            agora = self._relogio()
            lido = {}

            def le_cos():                                    # junto com o banco, não depois (ver o topo)
                lido["cos"] = self._cos_do_pedido(agora)
            tc = threading.Thread(target=le_cos, name="nexus-furos-cos", daemon=True)
            tc.start()
            try:
                banco = self._fab()
                livros = banco.livros()
                if not self._bd or self._bd["marca"] != marca_do_banco(livros):
                    self._bd = ler_banco(banco)
            finally:
                tc.join()
            cos, aviso, falta = lido["cos"]
            inteira = self._conta_inteira_do_dia(agora) if falta else None
            if inteira:
                # o COS de agora não veio inteiro e a conta do dia tem as paradas: ela fica (ver o topo). Uma cópia, e
                # não a mesma com chave nova: a tela pode estar lendo a guardada neste instante
                nota = f"{aviso}: a tela segue com as paradas da conta de {inteira.get('gen')} e tenta de novo em 1 minuto"
                fontes = dict(inteira["fontes"], cos=dict(inteira["fontes"]["cos"], aviso=nota))
                self._res, self.erro = dict(inteira, fontes=fontes, _feito=time.time(), _cos_falta=True), ""
                return
            if falta:
                aviso += ("; a conta se refaz em 1 minuto" if cos is None else
                          ": a parada que ainda não veio aparece como furo sem justificativa, e a conta se refaz em 1 minuto")
            cong = Congeladas(self.pasta)
            sub_aviso = ""
            try:
                sub = ler_subusinas(banco)
            except Exception as e:                           # noqa: BLE001 — sem ele, o COS dessas usinas fica como antes
                logging.getLogger(__name__).warning("furos: a estrutura das usinas não veio", exc_info=True)
                sub, sub_aviso = {}, (f"A estrutura das usinas não respondeu ({type(e).__name__}): o COS da usina que vive "
                                      "na aba de outra (Nova Londrina 2, Primavera 2) não explica furo nesta conta.")
            res = R.gerar_de(self._bd["planilhas"], self._bd["cad"], cos, cong.meses(), agora.date(), agora, sub=sub)
            cad_aviso = ""
            try:
                anotar_cadastro(res, ler_cadastro(banco))
            except Exception as e:                           # noqa: BLE001 — a conta sai sem o cadastro, e diz
                # sem o cadastro nenhuma aba liga à usina: o detalhe não lista as OS de coleta, o Criar OS não acha a
                # usina e, desde a rodada 5 dos casos de ETM (07/12/2026), nenhum caso explica furo (o caso casa pelo
                # `cad.uid`). Calado, o furo que o caso explicaria parecia furo de verdade: a tela avisa
                logging.getLogger(__name__).warning("furos: o cadastro das usinas não veio", exc_info=True)
                cad_aviso = (f"O cadastro das usinas do Nexus não respondeu na conta de agora ({type(e).__name__}): "
                             "as OS de coleta não aparecem no detalhe e os casos de ETM não explicam furos até a "
                             "próxima conta.")
            info_cong = {m: {k: x.get(k) for k in ("gen", "origem", "importado_em", "quem")} | {"usinas": len(x["usinas"])}
                         for m, x in (cong.ler().get("meses") or {}).items()}
            d1 = R.d1_de(agora.date())
            subidas = {s: (d.strftime("%d/%m/%Y %H:%M") if d else None) for s, d in self._bd["subidas"].items()}
            atrasado = [s for s, d in self._bd["subidas"].items() if subida_atrasada(d, d1)]
            res["fontes"] = dict(bd=subidas, bd_atrasado=atrasado, velhas=self._bd["velhas"],
                                 cos=dict(ligado=cos is not None, linhas=len(cos or []), aviso=aviso),
                                 congelado=info_cong, cadastro=dict(aviso=" ".join(x for x in (cad_aviso, sub_aviso) if x)))
            res["_dia"], res["_feito"] = agora.date().isoformat(), time.time()
            if falta:                                        # esta não segura o lugar de ninguém, e se refaz logo
                res["_cos_incompleta"] = res["_cos_falta"] = True
            tmp = os.path.join(self.pasta, ARQ_CALCULO + ".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(res, f, ensure_ascii=False)
            os.replace(tmp, os.path.join(self.pasta, ARQ_CALCULO))
            self._res, self.erro = res, ""
        except Exception as e:                               # noqa: BLE001 — a tela mostra o último e o motivo
            self.erro = f"não consegui refazer a conta ({type(e).__name__}: {e})"
            self._falhou = time.time()
            if self._res:
                self._res["_feito"] = time.time()            # tenta de novo em 10 min, não a cada clique
        finally:
            with self._trava:
                self._rodando = False
