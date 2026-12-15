"""O cliente pelo Registro mestre: o nome que outra base escreve vira o cliente do cadastro (14/12/2026).

O caso: a tabela "Zeladoria Contratual por Cliente" (a base que o Radar da Zeladoria trouxe, com a nomenclatura dela)
escrevia 8 dos 16 clientes de um jeito que não é o do Registro mestre: três só na caixa e no acento, cinco com palavras a
mais (o "Energia" no fim, a razão social depois de uma barra, a associação entre parênteses). Quem cruzava por nome
(Comando › Contratos, aba Indicadores e aba Pontos) não achava a linha desses cinco, e a meta de roçagem e de lavagem do
contrato saía vazia sem aviso. O Levi, ao receber o achado: "Sempre adapte de acordo com o registro mestre do Nexus [...]
O Nexus é superior a tudo [...] adaptar de uma vez por todas para o Nexus".

A regra, uma só para todo o Nexus (é a régua das usinas, `campo/responsaveis.Nomes`: nome que serve a dois não liga):
1. o nome igual ao do cadastro, sem acento, sem caixa e sem pontuação, é o cliente;
2. senão, o nome que COMEÇA com o nome de um cliente do cadastro, palavra inteira, e não cita outro cliente dele;
3. senão, o nome curto que começa o nome de UM cliente só.
Fora disso não liga (`None`), e quem chama mostra o nome para alguém acertar: nunca por palpite. Cliente excluído do
cadastro não recebe nome, e dois clientes com o mesmo nome não ligam (o conserto é no cadastro).

Puro: nada de rede nem Flask. Quem tem o cadastro lido entrega as linhas de `cadastro_nexus · clientes`.
"""
from __future__ import annotations

import re
import unicodedata


def _plano(t) -> str:
    """O nome sem acento, sem caixa e sem pontuação, com um espaço entre as palavras."""
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


def _dentro(curto: str, longo: str) -> int:
    """A posição (em palavras) em que `curto` aparece inteiro dentro de `longo`; -1 se não aparece."""
    c, l = curto.split(), longo.split()
    for i in range(len(l) - len(c) + 1):
        if l[i:i + len(c)] == c:
            return i
    return -1


class Clientes:
    """Os clientes do Registro mestre (as linhas de `cadastro_nexus · clientes`), prontos para dar nome a quem chega."""

    def __init__(self, linhas):
        por_nome = {}
        for c in linhas or []:
            if str(c.get("excluido") or "").strip().lower() == "sim":
                continue
            nome, cid = str(c.get("nome") or "").strip(), str(c.get("cliente_id") or "").strip()
            if nome and cid and _plano(nome):
                por_nome.setdefault(_plano(nome), []).append({"cliente_id": cid, "nome": nome})
        # dois clientes com o mesmo nome no cadastro: nenhum dos dois liga (o conserto é lá)
        self._por_nome = {k: v[0] for k, v in por_nome.items() if len(v) == 1}
        self._repetidos = {k for k, v in por_nome.items() if len(v) > 1}

    def __bool__(self) -> bool:
        return bool(self._por_nome)

    def achar(self, nome) -> dict | None:
        """{"cliente_id", "nome"} do cliente do cadastro que este nome escreve, ou None."""
        p = _plano(nome)
        if not p or p in self._repetidos:
            return None
        if p in self._por_nome:
            return self._por_nome[p]
        citados = [(k, _dentro(k, p)) for k in list(self._por_nome) + list(self._repetidos)]
        citados = [(k, i) for k, i in citados if i >= 0]
        if citados:
            # começa com o nome de um cliente e não cita outro
            return self._por_nome.get(citados[0][0]) if len(citados) == 1 and citados[0][1] == 0 else None
        comeca = [k for k in list(self._por_nome) + list(self._repetidos) if _dentro(p, k) == 0]
        return self._por_nome.get(comeca[0]) if len(comeca) == 1 else None

    def oficial(self, nome) -> str | None:
        """O nome como o Registro mestre escreve, ou None quando o nome não é de um cliente dele."""
        c = self.achar(nome)
        return c["nome"] if c else None

    def id(self, nome) -> str | None:
        c = self.achar(nome)
        return c["cliente_id"] if c else None
