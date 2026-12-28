"""A usina das tabelas da Zeladoria com o ID do Registro mestre (24/12/2026).

A Zeladoria nasceu noutro sistema (o Radar, no Supabase) e veio com o código dela para cada usina ("USN-131"), que não é o
`usina_id` do Registro mestre. Cruzar a zeladoria com o resto do Nexus pela usina não achava nada; o cliente já tinha sido
acertado em 14/12 (`clientes_mestre.py`).
O Levi, 24/12/2026, sobre levar a zeladoria ao Registro mestre: "Pode começar".

O que este módulo faz: uma volta do servidor (só onde a gravação está ligada, `gravacao._ligar_clientes`) que grava o
`usina_id` do Registro mestre na coluna NOVA `usina_mestre_id` das usinas e das tabelas que citam UMA usina. O código
antigo (`usina_id`, `usina`, `ufv`) não muda: o app da Zeladoria continua lendo por ele.

Como a usina casa (`casar`), da prova mais forte à mais fraca:
1. o mesmo código (o "THPN-PHS300" que os dois lados têm);
2. o mesmo nome, escrito igual, dentro do mesmo cliente (o motor não casa o "1 e 2" com ele mesmo);
3. o motor do cadastro (`cadastro/casamento.py`: nome, cidade, UF e potência, dentro do mesmo cliente);
4. o nome escrito igual e o código igual menos a sigla do cliente na frente ("CGU100" e "THPN-CGU100"), em qualquer cliente.
Código e nome apontando para usinas diferentes = sem par: ligação errada é pior que ligação faltando. O nome igual em outro
cliente também não casa sem o código.

O cliente da usina ligada é o do Registro mestre (25/12/2026, o Levi sobre as usinas que mudaram de dono: "Vale CGC"): a volta
troca a coluna `cliente` da usina e guarda o nome de antes em `cliente_anterior`, porque a cotação, o período e o Fracttal
continuam escrevendo a usina com o cliente antigo; aqui e no app (`usinaEDoCliente`) ela se acha pelos dois nomes.

O resto da ficha também (25/12/2026, a aba Usinas saiu: `usinas_ficha.py`): os dados, as pessoas e o nome vêm do Registro
mestre, e a usina que só existe lá nasce aqui na volta seguinte. O nome trocado guarda o de antes em `nome_anterior`, pelo
mesmo motivo do cliente. A usina que sai do Registro mestre não é apagada aqui: perde o ID e aparece no log.

As tabelas (`LIGACOES`): a que tem o código da Zeladoria vai por ele; a que só tem o texto ("USINA - CLIENTE") vai pelo
texto, e só quando ele diz uma usina e uma só (a parcela de "A + B + C" fica vazia). Texto que casa com duas = vazio.
O histórico (`tabelas.HISTORICO`) não é reescrito: ele liga pela usina.
- O par da usina que já estava gravado e a volta não achou de novo (alguém mudou o nome) fica, enquanto ela existir no
  cadastro.
- Sem o cadastro lido (banco fora) a volta não faz nada. Só vai ao banco a linha que mudou.
"""
from __future__ import annotations

import re
import threading
from collections import Counter
from datetime import datetime, timedelta, timezone

from ..cadastro import casamento
from . import tabelas as T
from . import usinas_ficha as F

SISTEMA = {"status": "aprovado", "papel": "HEAD", "email": "nexus:usinas-do-registro-mestre"}
COLUNA = T.COLUNA_USINA_MESTRE
ANTERIOR, NOME_ANTERIOR = T.COLUNA_CLIENTE_ANTERIOR, T.COLUNA_NOME_ANTERIOR
ACAO = "usina-pelo-registro-mestre"
_BRT = timezone(timedelta(hours=-3))
# {tabela: (a coluna com o código da Zeladoria ou None, a coluna com o texto ou None)}
LIGACOES = {
    "ordens_servico": ("usina_id", None), "contrato_os": ("usina_id", None), "servicos_zeladoria": ("usina_id", None),
    "rota_equipe": ("usina_id", None), "danos_modulos": ("usina_id", None),
    "criticidade_rondas": ("usina_id", "usina"),
    "cotacoes": (None, "usina"), "periodos": (None, "usina"), "fila_prioridade": (None, "usina"),
    "gastos_equipe": (None, "usina"), "financeiro_parcelas": (None, "ufv"),
}
_UMA_VEZ = threading.Lock()


def _norm(s) -> str:
    return re.sub(r"\s+", " ", casamento._ascii(s))


def _id(v) -> int | None:
    """O ID como a API devolve (93, 93.0, "93") num inteiro; o resto = None."""
    try:
        n = float(str(v).strip())
        return int(n) if n.is_integer() else None
    except (TypeError, ValueError):
        return None


def _excluida(u: dict) -> bool:
    return str(u.get("excluido") or "").strip().lower() in ("sim", "true", "1")


class Cadastro:
    """As usinas do Registro mestre que não estão excluídas, prontas para casar."""

    def __init__(self, usinas, clientes):
        nomes = {_id(c.get("cliente_id")): c.get("nome") or "" for c in clientes or []}
        self.ids, self._codigo, self._nome, self._do_cliente = set(), {}, {}, {}
        self.cliente, self._nome_e_codigo, self.ficha = {}, {}, {}
        for u in usinas or []:
            uid = _id(u.get("usina_id"))
            if uid is None or _excluida(u):
                continue
            cli = _norm(nomes.get(_id(u.get("cliente_id"))))
            self.ids.add(uid)
            self.ficha[uid] = u
            self.cliente[uid] = str(nomes.get(_id(u.get("cliente_id"))) or "").strip()
            sem_sigla = _norm(u.get("codigo")).split("-")[-1].strip()
            if sem_sigla:
                self._nome_e_codigo.setdefault((_norm(u.get("nome")), sem_sigla), set()).add(uid)
            if _norm(u.get("codigo")):
                self._codigo.setdefault(_norm(u["codigo"]), set()).add(uid)
            self._nome.setdefault((cli, _norm(u.get("nome"))), set()).add(uid)
            self._do_cliente.setdefault(cli, []).append(
                {"id": uid, "nome": u.get("nome") or "", "cidade": u.get("cidade") or "", "uf": u.get("uf") or "",
                 "mwp": u.get("potencia_contratual") or u.get("potencia_real")})

    def __bool__(self) -> bool:
        return bool(self.ids)

    def casar(self, u: dict) -> tuple[int, str] | None:
        """(usina_id do Registro mestre, por que casou) de uma usina da Zeladoria, ou None."""
        cli, codigo, nome = _norm(u.get("cliente")), _norm(u.get("codigo")), _norm(u.get("usina"))
        por_codigo = self._codigo.get(codigo, set()) if codigo else set()
        por_nome = self._nome.get((cli, nome), set()) if nome else set()
        if len(por_nome) != 1:
            r = casamento.casar({"nomes": [u.get("usina") or ""], "cidade": u.get("cidade"), "uf": u.get("uf"),
                                 "mwp": u.get("capacidade_mwp") or u.get("potencia_real_mwp")},
                                self._do_cliente.get(cli, []))
            por_nome, como = (set(r[0]), r[1]) if r and len(r[0]) == 1 else (set(), "")
        else:
            como = "nome"
        if len(por_codigo) == 1:
            if por_nome and por_nome != por_codigo:
                return None
            return next(iter(por_codigo)), "código"
        if por_nome:
            return next(iter(por_nome)), como
        juntos = self._nome_e_codigo.get((nome, codigo.split("-")[-1].strip()), set()) if nome and codigo else set()
        return (next(iter(juntos)), "nome e código sem a sigla") if len(juntos) == 1 else None


class _Textos:
    """O texto de uma tabela -> a usina da Zeladoria, quando ele diz uma usina e uma só: "Usina - Cliente" (o rótulo que o
    app grava), "Cliente - Usina" (o do financeiro; com " - UF" no fim, o da criticidade) ou o nome sozinho, se só uma usina
    ativa o tem. O cliente vale o de agora, o de antes e o do Registro mestre."""

    def __init__(self, usinas: list, par: dict, cliente: dict):
        self._por = {}
        for u in usinas:
            clis = {_norm(u.get("cliente")), _norm(u.get(ANTERIOR)), _norm(cliente.get(par.get(str(u.get("id")))))} - {""}
            textos = set()
            for nome in {_norm(u.get("usina")), _norm(u.get(NOME_ANTERIOR))} - {""}:
                textos |= {nome, f"ufv {nome}"} | {x for c in clis for x in (f"{nome} - {c}", f"{c} - {nome}")}
            for texto in textos:
                self._por.setdefault(texto, set()).add(str(u.get("id")))
        self._par = par

    def mestre(self, texto) -> int | None:
        t = _norm(texto)
        # a criticidade leva a classificação do Fracttal: "Cliente - Usina - UF"
        achadas = self._por.get(t) or self._por.get(re.sub(r"\s*-\s*[a-z]{2}$", "", t)) or ()
        return self._par.get(next(iter(achadas))) if len(achadas) == 1 else None


def _proximo_id(usinas: list) -> int:
    """O número da próxima "USN-000", contando as excluídas (o código não se reaproveita)."""
    return 1 + max((int(m.group(1)) for u in usinas if (m := re.fullmatch(r"USN-(\d+)", str(u.get("id") or "")))), default=0)


def ligar(abas: dict, usinas_cadastro, clientes_cadastro, chaves: dict | None = None, *, tipos: dict | None = None,
          cofre=None, pessoas=None) -> tuple[dict, dict]:
    """O ensaio, sem gravar: ({aba: [{chave, as colunas que mudam}]}, o resumo). O resumo: `usinas` (ativas), `ligadas`,
    `sem_par` [id da Zeladoria], `repetidas` [ID do Registro mestre com duas usinas ativas aqui], `clientes` e `nomes`
    [(id, usina, de, para)], `novas` [(id, usina)], `fichas` {coluna: usinas que mudaram} e `tabelas` {aba: {"linhas",
    "ligadas"}}. Com `tipos` (as colunas da tabela `usinas`) e `cofre`, a ficha inteira vem do cadastro."""
    cad = Cadastro(usinas_cadastro, clientes_cadastro)
    chaves = chaves or {}
    todas = abas.get("usinas") or []
    usinas = [u for u in todas if not _excluida(u)]
    nomes_pessoas = F.nomes(cofre, pessoas) if tipos and cofre else {}
    par, mudou, tabelas, clientes, trocas_de_nome, novas, fichas = {}, {}, {}, [], [], [], Counter()

    def contar(aba, ligada):
        t = tabelas.setdefault(aba, {"linhas": 0, "ligadas": 0})
        t["linhas"] += 1
        t["ligadas"] += ligada

    def da_ficha(linha, uid):
        if not (tipos and cofre):
            return {}
        d = F.diferencas(linha, F.ficha(cad.ficha[uid], cofre, nomes_pessoas), tipos)
        fichas.update(d.keys())
        return d

    for u in usinas:
        r, velho = cad.casar(u), _id(u.get(COLUNA))
        uid = r[0] if r else velho if velho in cad.ids else None
        par[str(u.get("id"))] = uid
        contar("usinas", uid is not None)
        muda = {} if uid == velho else {COLUNA: uid}
        if r:       # só com o par achado AGORA: o que ficou de antes pode ser de uma linha que virou outra usina
            novo, atual = cad.cliente.get(uid), str(u.get("cliente") or "").strip()
            if novo and _norm(novo) != _norm(atual):
                clientes.append((u.get("id"), u.get("usina"), atual, novo))
                muda.update({"cliente": novo, **({ANTERIOR: atual} if atual else {})})
            nome, atual = str(cad.ficha[uid].get("nome") or "").strip(), str(u.get("usina") or "").strip()
            if tipos and nome and _norm(nome) != _norm(atual):
                trocas_de_nome.append((u.get("id"), atual, atual, nome))
                muda.update({"usina": nome, **({NOME_ANTERIOR: atual} if atual else {})})
            muda.update(da_ficha(u, uid))
        if muda:
            chave = chaves.get("usinas") or "id"
            mudou.setdefault("usinas", []).append({chave: u.get(chave), **muda})
    if tipos and cofre:
        # a usina que só o Registro mestre tem. Uma daqui sem par e com o mesmo nome pode ser ela: aí não se cria a cópia
        soltas = {_norm(u.get("usina")) for u in usinas if par[str(u.get("id"))] is None}
        n = _proximo_id(todas)
        for uid in sorted(cad.ids - {v for v in par.values() if v is not None}):
            nome = str(cad.ficha[uid].get("nome") or "").strip()
            if not nome or _norm(nome) in soltas:
                continue
            linha = {"id": f"USN-{n:03d}", "usina": nome, "cliente": cad.cliente.get(uid) or None, "excluido": False,
                     COLUNA: uid}
            mudou.setdefault("usinas", []).append({**linha, **da_ficha({}, uid)})
            novas.append((linha["id"], nome))
            par[linha["id"]] = uid
            usinas = [*usinas, linha]
            contar("usinas", True)
            n += 1
    textos = _Textos(usinas, par, cad.cliente)
    for aba, (col_id, col_texto) in LIGACOES.items():
        chave = chaves.get(aba) or "id"
        for l in abas.get(aba) or []:
            codigo = str(l.get(col_id) or "") if col_id else ""
            # aqui o par antigo NÃO fica: a linha pode ter trocado de usina, e o ID velho seria o da usina errada
            novo = par.get(codigo) if codigo else textos.mestre(l.get(col_texto)) if col_texto else None
            contar(aba, novo is not None)
            if novo != _id(l.get(COLUNA)):
                mudou.setdefault(aba, []).append({chave: l.get(chave), COLUNA: novo})
    vezes = Counter(v for v in par.values() if v is not None)
    return mudou, {"usinas": len(usinas), "ligadas": sum(vezes.values()),
                   "sem_par": sorted(k for k, v in par.items() if v is None),
                   "repetidas": sorted(v for v, q in vezes.items() if q > 1), "clientes": clientes,
                   "nomes": trocas_de_nome, "novas": novas, "fichas": dict(fichas), "tabelas": tabelas}


def sincronizar(g, usinas_cadastro, clientes_cadastro, pessoas_cadastro=None) -> dict:
    """Uma volta: grava, num salvamento só, o que mudou. A trava do gravador fica presa entre ler e gravar.
    {"linhas", ...o resumo do `ligar`} ou {"linhas": 0, "sem_cadastro" | "ocupado": True}. Sem as pessoas lidas, a ficha
    fica como está (nome vazio não é "sem técnico")."""
    if not Cadastro(usinas_cadastro, clientes_cadastro):
        return {"linhas": 0, "sem_cadastro": True}
    if not _UMA_VEZ.acquire(blocking=False):
        return {"linhas": 0, "ocupado": True}
    try:
        with g._trava:
            com_ficha = {"tipos": g.estado["tipos"].get("usinas"), "cofre": g.cofre, "pessoas": pessoas_cadastro}
            mudou, resumo = ligar(g.estado["abas"], usinas_cadastro, clientes_cadastro, g.estado.get("chaves"),
                                  **(com_ficha if pessoas_cadastro else {}))
            ops = [{"op": "upsert", "view": f"rf_{aba}", "linhas": ls} for aba, ls in mudou.items()]
            # quem procurar "quem mudou esta usina" acha aqui o cliente, o nome e a usina nova; o resto, uma linha só
            rastro = ([(uid, f"{usina}: {de or 'sem cliente'} → {para}") for uid, usina, de, para in resumo["clientes"]]
                      + [(uid, f"nome: {de} → {para}") for uid, _u, de, para in resumo["nomes"]]
                      + [(uid, f"usina nova: {nome}") for uid, nome in resumo["novas"]]
                      + ([("usinas", "dados: " + ", ".join(f"{c} ({n})" for c, n in sorted(resumo["fichas"].items())))]
                         if resumo["fichas"] else []))
            if rastro and "log" in g.estado["abas"]:
                hoje = datetime.now(_BRT).date().isoformat()
                ops.append({"op": "insert", "view": "rf_log", "linhas": [
                    {"em": hoje, "quem": SISTEMA["email"], "acao": ACAO, "alvo": str(alvo), "obs": obs}
                    for alvo, obs in rastro]})
            if ops:
                g.aplicar(ops, SISTEMA, g.estado["versao"], interno=True)
            return {"linhas": sum(len(ls) for ls in mudou.values()), **resumo}
    finally:
        _UMA_VEZ.release()
