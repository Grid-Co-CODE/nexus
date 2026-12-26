"""Contas do Radar sobre as usinas: o casamento do texto com o cadastro e a criticidade das rondas.

Cotação, período, ronda e OS guardam a usina como TEXTO, escrito de jeitos diferentes por pessoas diferentes; o clone
acha a usina do cadastro por uma escada de tentativas e só devolve quando sobra UMA ("ligação errada é pior que
ligação faltando"). Cada método tem o NOME e a regra da função irmã do clone (ver `__init__.py`).
"""
from __future__ import annotations

import math
import re
from functools import lru_cache

from .js import analiseDiasEntre, mathMax, ordem_pt, semAcentoLower

ROMANOS = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6}
_PARENTESES = re.compile(r"\([^)]*\)")
_TRAVESSAO = re.compile("[\u2013\u2014]")
_ESPACOS = re.compile(r"\s+")
_SUFIXO = re.compile(r"\s((?:[0-9]+|[ivx]+)(?:\s*(?:,|e|a|/|&|-)\s*(?:[0-9]+|[ivx]+))*)\Z")
_FAIXA = re.compile(r"\A([0-9]+|[ivx]+)\s*a\s*([0-9]+|[ivx]+)\Z")
_SEPARA = re.compile(r"\s*(?:,|e|/|&|-)\s*")
_PREPOSICAO = re.compile(r"\s(de|do|da|dos|das)\s")
_SO_ALGARISMOS = re.compile(r"\A[0-9]+\Z")
_HIFEN_COM_ESPACOS = re.compile(r"\s+-\s+")
_HIFEN_SOLTO = re.compile(r"\s+-\s*|\s*-\s+")
_UF_NO_FIM = re.compile(r"\s*-\s*[a-z]{2}\Z")
_NUMERO_NO_FIM = re.compile(r"\s+[0-9]+\Z")
_TEM_NUMERO_NO_FIM = re.compile(r"\s[0-9]+\Z")
_HIFEN = re.compile(r"\s*-\s*")


def _num(t):
    n = int(t) if _SO_ALGARISMOS.match(t) else ROMANOS.get(t)
    if n and n >= 100 and n % 100 == 0:
        n = n // 100
    return n


@lru_cache(maxsize=20000)
def chaveNomeUsina(nome) -> tuple:
    """(base, números): o nome sem parênteses, sem "de/do/da" e sem o sufixo numérico, e os números do sufixo ("1",
    "1 e 2", "1,2 e 3", "1 a 3", "1/2", romanos; "100/200" vale "1/2")."""
    s = _ESPACOS.sub(" ", _TRAVESSAO.sub("-", _PARENTESES.sub(" ", semAcentoLower(nome)))).strip()
    nums = []
    m = _SUFIXO.search(s)
    if m:
        spec = m.group(1)
        s = s[:len(s) - len(m.group(0))].strip()
        faixa = _FAIXA.match(spec)
        if faixa:
            a, b = _num(faixa.group(1)), _num(faixa.group(2))
            if a and b:
                i = a
                while i <= b and i - a < 20:
                    nums.append(i)
                    i += 1
        else:
            for t in _SEPARA.split(spec):
                n = _num(t)
                if n:
                    nums.append(n)
    s = _ESPACOS.sub(" ", _PREPOSICAO.sub(" ", " " + s + " ")).strip()
    return s, tuple(nums)


def distancia1(a: str, b: str) -> bool:
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    i = j = dif = 0
    while i < len(a) and j < len(b):
        if a[i] == b[j]:
            i += 1
            j += 1
            continue
        dif += 1
        if dif > 1:
            return False
        if len(a) > len(b):
            i += 1
        elif len(b) > len(a):
            j += 1
        else:
            i += 1
            j += 1
    return dif + (len(a) - i) + (len(b) - j) <= 1


def numsCompativeis(r, u) -> bool:
    if not r or not u:
        return True
    if len(r) == 1 and r[0] == 12 and len(u) == 2 and u[0] == 1 and u[1] == 2:
        return True
    return all(n in u for n in r) or all(n in r for n in u)


def rotuloUsina(u) -> str:
    return f"{u.get('usina')} - {u['cliente']}" if u.get("cliente") else u.get("usina")


def pontuacaoCriticidade(c):
    return (c.get("sujidade") or 0) + (c.get("vegetacao") or 0) + math.floor((c.get("diasSemRonda") or 0) / 7)


def criticidadeFarolClasse(score) -> str:
    if score >= 10:
        return "tint-critical"
    return "tint-warn" if score >= 6 else "tint-good"


def chaveUsinaFracttal(s) -> str:
    return _ESPACOS.sub(" ", _HIFEN.sub(" - ", semAcentoLower(s))).strip()


class Usinas:
    state: dict
    CLIENTE_ALIAS: dict
    _memo: dict

    def usinasAtivas(self) -> list:
        if "usinasAtivas" not in self._memo:
            self._memo["usinasAtivas"] = sorted((u for u in (self.state.get("usinas") or []) if not u.get("excluido")),
                                                key=lambda u: ordem_pt(u.get("usina") or ""))
        return self._memo["usinasAtivas"]

    def usinasEmOperacao(self) -> list:
        return [u for u in self.usinasAtivas() if u.get("status") == "OPERAÇÃO"]

    def usinaById(self, id):
        if "usinaPorId" not in self._memo:
            ix = {}
            for u in self.state.get("usinas") or []:
                ix.setdefault(u["id"], u)
            self._memo["usinaPorId"] = ix
        return self._memo["usinaPorId"].get(id) if id is not None else None

    def clienteNorm(self, s) -> str:
        c = semAcentoLower(s)
        return self.CLIENTE_ALIAS.get(c) or c

    def clientesCompativeis(self, a, b) -> bool:
        a, b = self.clienteNorm(a), self.clienteNorm(b)
        return bool(a) and bool(b) and (a == b or a.startswith(b) or b.startswith(a))

    def usinaEDoCliente(self, u, cliente) -> bool:
        c = semAcentoLower(cliente)
        return semAcentoLower(u.get("cliente")) == c or (bool(u.get("clienteAnterior"))
                                                           and semAcentoLower(u["clienteAnterior"]) == c)

    def usinaCompativelCliente(self, u, cliente) -> bool:
        return self.clientesCompativeis(u.get("cliente"), cliente) or self.clientesCompativeis(u.get("clienteAnterior"),
                                                                                              cliente)

    def usinaPorNome(self, nome):
        if not nome:
            return None
        memo = self._memo.setdefault("usinaPorNome", {})
        if nome not in memo:
            memo[nome] = self.usinaPorNomeCalc(nome) or self.usinaPeloNomeAnterior(nome)
        return memo[nome]

    def usinaPeloNomeAnterior(self, texto):
        alvo = semAcentoLower(texto)
        semUf = _UF_NO_FIM.sub("", alvo, count=1)
        achadas = []
        for u in self.usinasAtivas():
            if not u.get("nomeAnterior"):
                continue
            n = semAcentoLower(u["nomeAnterior"])
            formas = [n]
            for c in (u.get("cliente"), u.get("clienteAnterior")):
                if c:
                    c = semAcentoLower(c)
                    formas += [n + " - " + c, c + " - " + n]
            if alvo in formas or semUf in formas:
                achadas.append(u)
        return achadas[0] if len(achadas) == 1 else None

    def usinaPorNomeCalc(self, nome):
        if not nome:
            return None
        ativas, alvo = self.usinasAtivas(), semAcentoLower(nome)
        achadas = [u for u in ativas if semAcentoLower(u.get("usina")) == alvo]
        if len(achadas) == 1:
            return achadas[0]
        porRotulo = [u for u in ativas if semAcentoLower(rotuloUsina(u)) == alvo]
        if len(porRotulo) == 1:
            return porRotulo[0]
        if len(achadas) > 1:
            return None
        partes = [x.strip() for x in _HIFEN_COM_ESPACOS.split(str(nome)) if x.strip()]
        if len(partes) >= 2:
            cli, nm = partes[-1], " - ".join(partes[:-1])
            porCliente = [u for u in ativas if self.usinaCompativelCliente(u, cli)
                          and semAcentoLower(u.get("usina")) == semAcentoLower(nm)]
            if len(porCliente) == 1:
                return porCliente[0]
            if any(self.usinaCompativelCliente(u, cli) for u in ativas):
                sc = self.casarUsinaSolto(cli, nm, ativas)
                if sc:
                    return sc
        return None if len(partes) >= 3 else self.casarUsinaSolto(None, nome, ativas)

    def casarUsinaSolto(self, cliente, nome, ativas):
        memo = self._memo.setdefault("casarUsinaSolto", {})
        k = (cliente, nome, len(ativas))
        if k in memo:
            return memo[k]
        base, nums = chaveNomeUsina(nome)
        doCliente = [(u, chaveNomeUsina(u.get("usina"))) for u in ativas
                     if cliente is None or self.usinaCompativelCliente(u, cliente)]

        def contido(x):
            c = x[1][0] if len(x[1][0]) < len(base) else base
            longo = base if c == x[1][0] else x[1][0]
            return len(c) >= 6 and (longo[-(len(c) + 1):] == " " + c or longo.startswith(c + " "))

        tentativas = (lambda x: x[1][0] == base,
                      lambda x: len(base) >= 8 and len(x[1][0]) >= 8 and distancia1(x[1][0], base),
                      contido)
        achada = None
        for tentativa in tentativas:
            cands = [x for x in doCliente if tentativa(x) and numsCompativeis(nums, x[1][1])]
            if len(cands) > 1:
                exatos = [x for x in cands if x[1][1] == nums]
                if len(exatos) == 1:
                    cands = exatos
            if len(cands) > 1 and nums:
                cont = [x for x in cands if x[1][1] and all(n in x[1][1] for n in nums)]
                if len(cont) == 1:
                    cands = cont
            if len(cands) == 1:
                achada = cands[0][0]
                break
            if len(cands) > 1:
                break   # ambíguo: não chuta
        memo[k] = achada
        return achada

    def usinaDaCriticidade(self, c):
        if c.get("usinaId"):
            vinculada = self.usinaById(c["usinaId"])
            if vinculada and not vinculada.get("excluido"):
                return vinculada
        if not c.get("usina"):
            return None
        ativas = self.usinasAtivas()
        partes = [p.strip() for p in _HIFEN_SOLTO.split(str(c["usina"])) if p.strip()]
        if len(partes) >= 3:
            cliente, nome = partes[0], " - ".join(partes[1:-1])
            porClienteNome = [u for u in ativas if self.usinaEDoCliente(u, cliente)
                              and semAcentoLower(u.get("usina")) == semAcentoLower(nome)]
            if len(porClienteNome) == 1:
                return porClienteNome[0]
            nomeSemNumero = _NUMERO_NO_FIM.sub("", nome, count=1).strip()
            semNumero = [u for u in ativas if self.usinaEDoCliente(u, cliente)
                         and not _TEM_NUMERO_NO_FIM.search((u.get("usina") or "").strip())
                         and semAcentoLower(u.get("usina")) == semAcentoLower(nomeSemNumero)]
            if len(semNumero) == 1:
                return semNumero[0]
            solta = self.casarUsinaSolto(cliente, nome, ativas)
            if solta:
                return solta
        return self.usinaPorNome(c["usina"])

    # ── criticidade: a planilha de rondas com a última ronda do Fracttal por cima ──
    def criticidadeAtivos(self) -> list:
        return self.criticidadeEfetiva()

    def criticidadeCriticas(self) -> list:
        return [c for c in self.criticidadeAtivos() if not c.get("servicoRecente")
                and criticidadeFarolClasse(pontuacaoCriticidade(c)) == "tint-critical"]

    def mapaCriticidadePorUsina(self) -> dict:
        def pior(c):
            return max(-1 if c.get("vegetacao") is None else c["vegetacao"],
                       -1 if c.get("sujidade") is None else c["sujidade"])
        m = {}
        for cr in self.criticidadeAtivos():
            u = self.usinaDaCriticidade(cr)
            if u and (u["id"] not in m or pior(cr) >= pior(m[u["id"]])):
                m[u["id"]] = cr
        return m

    def fracttalIndices(self) -> dict:
        porChave, porUsina = {}, {}
        for f in self.state.get("fracttalUltimas") or []:
            porChave[f.get("usina_chave")] = f
            u = self.usinaDaCriticidade({"usina": f.get("usina_texto"), "usinaId": None})
            if u and (u["id"] not in porUsina or f.get("data") > porUsina[u["id"]].get("data")):
                porUsina[u["id"]] = f
        return {"porChave": porChave, "porUsina": porUsina}

    def mesclarFracttal(self, c, f) -> dict:
        dias, rondas = c.get("diasSemRonda"), c.get("rondas")
        nunca = dias is not None and dias >= 999
        planilhaMaisNova = bool(c.get("ultimaRondaData")) and rondas != 0 and not nunca \
            and c["ultimaRondaData"] > f.get("data")
        if planilhaMaisNova:
            return {**c, "fracttal": f}
        return {**c, "ultimaRondaData": f.get("data"),
                "diasSemRonda": mathMax(0, analiseDiasEntre(f.get("data"), self.hoje())),
                "sujidade": f["sujidade"] if f.get("sujidade") is not None else c.get("sujidade"),
                "vegetacao": f["vegetacao"] if f.get("vegetacao") is not None else c.get("vegetacao"),
                "rondas": max(0 if (rondas == 0 or nunca) else (rondas or 0), f.get("total_rondas") or 0),
                "fonteFracttal": True, "fracttal": f}

    def criticidadeEfetiva(self) -> list:
        if "criticidadeEfetiva" in self._memo:
            return self._memo["criticidadeEfetiva"]
        base = [c for c in (self.state.get("criticidade") or []) if not c.get("excluido")]
        ultimas = self.state.get("fracttalUltimas") or []
        if not ultimas:
            self._memo["criticidadeEfetiva"] = base
            return base
        ix, usadas, out = self.fracttalIndices(), set(), []
        for c in base:
            f = ix["porChave"].get(chaveUsinaFracttal(c.get("usina")))
            if not f:
                u = self.usinaDaCriticidade(c)
                if u:
                    f = ix["porUsina"].get(u["id"])
            if not f:
                out.append(c)
                continue
            usadas.add(f.get("usina_chave"))
            out.append(self.mesclarFracttal(c, f))
        for f in ultimas:
            if f.get("usina_chave") in usadas:
                continue
            out.append({"id": "FRT:" + str(f.get("usina_chave")), "usina": f.get("usina_texto"), "regiao": "",
                        "sinais": "", "diasSemRonda": mathMax(0, analiseDiasEntre(f.get("data"), self.hoje())),
                        "sujidade": f.get("sujidade"), "vegetacao": f.get("vegetacao"), "piranometroSujo": None,
                        "praga": None, "rondas": f.get("total_rondas") or 1, "servicoRecente": False,
                        "servicoRecenteObs": None, "ultimaRondaData": f.get("data"), "excluido": False,
                        "usinaId": None, "virtual": True, "fonteFracttal": True, "fracttal": f})
        self._memo["criticidadeEfetiva"] = out
        return out
