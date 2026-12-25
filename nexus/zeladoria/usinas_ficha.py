"""Os dados da usina na Zeladoria vêm do Registro mestre (25/12/2026).

A Zeladoria tinha uma aba Usinas com a cópia dela do cadastro, editada à mão e por planilha. O Levi: "é uma informação
repetida no final das contas. Eu não vejo necessidade". Medido no dia, a cópia estava velha: status diferente em 46 das 258
usinas (24 em operação no Registro mestre e "A MOBILIZAR" aqui, fora do Farol Contratual), a data de mobilização vazia em 48
e o supervisor da estrutura de O&M anterior a outubro em 224. A aba saiu; a TABELA fica, porque a cotação, a OS, a rota e o
financeiro leem a usina dela, e quem a preenche é a volta do servidor (`usinas_mestre.sincronizar`), com o que este módulo
monta.
- O campo que o Registro mestre tem vazio não apaga o que a Zeladoria já sabia, MENOS as pessoas e os contatos: ali o vazio
  quer dizer "não há técnico hoje", e o nome antigo faria alguém ligar para quem já saiu.
- Pessoa que não abriu (chave errada, ficha que falta) não é pessoa vazia: a coluna fica como está.
- O que é só da Zeladoria não entra aqui: a marca de responsabilidade do cliente (feita no Farol Contratual), a observação.
"""
from __future__ import annotations

import json

from ..cadastro.calculos import nome_padrao

# {coluna da Zeladoria: campo em claro do Registro mestre}. A potência é a REAL, a que a importação da planilha já usava
DADOS = {
    "codigo": "codigo", "status": "status", "cidade": "cidade", "uf": "uf", "regiao": "regiao", "cluster": "cluster",
    "base_equipe": "base_equipe", "concessionaria": "concessionaria", "area_ha": "area_instalada",
    "capacidade_mwp": "potencia_real", "potencia_real_mwp": "potencia_real", "numero_modulos": "n_modulos",
    "fabricante_modulos": "fabricante_modulos", "numero_inversores": "n_inversores", "data_mobilizacao": "data_mobilizacao",
}
# {coluna: campo do pacote cifrado da usina}
RESERVADOS = {"maps_link": "maps", "receita_mensal": "receita_mensal", "receita_contratual": "receita_contratual"}
CONTATOS = {"contato_tecnico": "contato_tecnico", "contato_eletricista": "contato_eletricista",
            "contato_mantenedor": "contato_mantenedor"}
PESSOAS = {"responsavel_om": "responsavel_om_id", "tecnico_om": "tecnico_om_id", "eletricista_om": "eletricista_om_id",
           "mantenedor_om": "mantenedor_om_id"}
COLUNAS = (*DADOS, *RESERVADOS, *CONTATOS, *PESSOAS)


def _id(v) -> int | None:
    try:
        return int(float(str(v).strip()))
    except (TypeError, ValueError):
        return None


def _abrir(cofre, aba: str, id_, cifrado) -> dict | None:
    """O pacote cifrado de uma ficha do cadastro, ou None quando não abre. Ficha sem pacote = {}."""
    if not cifrado:
        return {}
    try:
        return json.loads(cofre.decifrar(cifrado, f"banco/{aba}/{id_}"))
    except Exception:  # noqa: BLE001 — a ficha que não abre deixa as colunas dela como estão
        return None


def nomes(cofre, pessoas) -> dict:
    """{pessoa_id: nome curto}, só das fichas que abriram."""
    out = {}
    for p in pessoas or []:
        pid = _id(p.get("pessoa_id"))
        s = _abrir(cofre, "pessoas", pid, p.get("sensivel_cifrado")) if pid else None
        nome = " ".join(str((s or {}).get("nome_padrao") or (s or {}).get("nome") or "").split())
        if nome:
            out[pid] = str(nome_padrao(nome)) if " " in nome else nome
    return out


def _valor(v, tipo: str):
    """O valor no formato da coluna, para a comparação não achar diferença onde não há (3 e 3.0; a data com a hora)."""
    if v is None or str(v).strip() == "":
        return None
    t = str(tipo or "").lower()
    if t.startswith(("numeric", "double", "real", "bigint", "integer", "smallint")):
        try:
            n = round(float(v), 6)
        except (TypeError, ValueError):
            return None
        return int(n) if n.is_integer() else n
    return str(v).strip()[:10] if t == "date" else " ".join(str(v).split())


def ficha(usina: dict, cofre, nomes_por_id: dict) -> dict:
    """{coluna da Zeladoria: valor} de uma usina do Registro mestre. Traz só o que se sabe: a coluna ausente fica como está,
    e None (só em pessoa e contato) esvazia."""
    out = {c: usina.get(m) for c, m in DADOS.items() if usina.get(m) not in (None, "")}
    segredo = _abrir(cofre, "usinas", _id(usina.get("usina_id")), usina.get("sensivel_cifrado")) if cofre else None
    if segredo is not None:
        out.update({c: segredo[m] for c, m in RESERVADOS.items() if segredo.get(m) not in (None, "")})
        out.update({c: segredo.get(m) or None for c, m in CONTATOS.items()})
    for c, m in PESSOAS.items():
        pid = _id(usina.get(m))
        if pid is None:
            out[c] = None
        elif pid in nomes_por_id:
            out[c] = nomes_por_id[pid]
    return out


def diferencas(linha: dict, nova: dict, tipos: dict) -> dict:
    """Do que a ficha traz, só o que muda na linha."""
    return {c: _valor(v, tipos.get(c)) for c, v in nova.items()
            if c in tipos and _valor(linha.get(c), tipos.get(c)) != _valor(v, tipos.get(c))}
