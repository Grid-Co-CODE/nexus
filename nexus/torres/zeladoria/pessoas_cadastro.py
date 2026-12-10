"""Usinas da Zeladoria × cadastro central: Supervisor de contrato, Responsável O&M e Técnico, com telefone — só para
MOSTRAR ao lado do que a aba Usinas já tem (08/12/2026, pedido do HEAD da zeladoria: ele quer essa informação sempre
em dia, sem copiar a planilha à mão de novo a cada troca de pessoa).

Nada daqui GRAVA em lugar nenhum (nem na Zeladoria, nem no cadastro): é uma leitura à parte, somada à resposta da
tela. A usina da Zeladoria é achada no cadastro pelo mesmo motor que liga o BD_Thopen sem código
(`nexus/cadastro/casamento.py`: nome, cidade, UF e potência, dentro do mesmo cliente) — sem certeza, fica sem par,
como lá: "ligação errada é pior que ligação faltando". O cadastro central é lido pelo caminho batido de outras torres
(`campo.visao`, cinco minutos de cópia), e a pessoa (nome e telefone) é decifrada na hora, só para a resposta.
"""
import json
import logging

from ...cadastro import casamento
from ...cadastro.cifra import CifraErro, Cofre
from ...campo import visao
from ...dados import fatos as D

log = logging.getLogger(__name__)

DO_BANCO = tuple(("cadastro_nexus", a) for a in ("usinas", "equipes", "de_para", "pessoas", "clientes", "regioes_campo"))


class SemCadastro(Exception):
    """O cadastro do banco não foi lido (banco fora do ar, sem a chave de cifra, ou teste sem banco)."""


def _ler_base():
    visao.carregar(DO_BANCO)
    return visao._Base()


def _mwp(u: dict):
    return u.get("potencia_contratual") or u.get("potencia_real")


def _candidatos_por_cliente(base) -> dict:
    """{cliente (sem acento/caixa): [{"id","nome","cidade","uf","mwp"}]} das usinas não excluídas do cadastro."""
    out: dict = {}
    for uid, u in base.por_id.items():
        if str(u.get("excluido") or "").strip().lower() == "sim":
            continue
        cli = casamento._ascii(base.nome_cliente.get(D._id(u.get("cliente_id"))) or "")
        out.setdefault(cli, []).append({"id": uid, "nome": u.get("nome") or "", "cidade": u.get("cidade") or "",
                                        "uf": u.get("uf") or "", "mwp": _mwp(u)})
    return out


def _pessoas(base, ids: set, cfg) -> dict:
    """{pessoa_id: {"nome", "telefone"}} decifrado na hora, só das pessoas pedidas. Sem a chave do cadastro, vazio."""
    chave = cfg.get("NEXUS_CHAVE_CADASTRO")
    if not chave or not ids:
        return {}
    cofre = Cofre(chave)
    por_id = {D._id(p.get("pessoa_id")): p for p in base.pessoas}
    out = {}
    for pid in ids:
        p = por_id.get(pid)
        if not p or not p.get("sensivel_cifrado"):
            continue
        try:
            s = json.loads(cofre.decifrar(p["sensivel_cifrado"], f"banco/pessoas/{pid}"))
        except (CifraErro, ValueError):
            continue
        nome = visao.nome_curto(s.get("nome_padrao") or s.get("nome") or "")
        if not nome:
            continue
        telefone = s.get("telefone_corporativo") or s.get("telefone_pessoal") or ""
        out[pid] = {"nome": nome, "telefone": telefone}
    return out


def buscar(cfg, usinas_zeladoria: list) -> dict:
    """{usina_id da Zeladoria (texto): {"casado", "casouPor", "supervisorContrato", "supervisorCampo", "tecnico"}}.
    `usinas_zeladoria` é a tabela `usinas` da Zeladoria (as linhas de `leitura.estado`, colunas em snake_case). Usina
    sem par confiável no cadastro volta com "casado": false e os três campos None — nunca um palpite."""
    try:
        base = _ler_base()
    except Exception as ex:  # noqa: BLE001 — banco fora do ar: a tela mostra sem essa parte, nada quebra
        raise SemCadastro(type(ex).__name__) from ex
    candidatos = _candidatos_por_cliente(base)
    casamentos: dict = {}
    ids_pessoa: set = set()
    for u in usinas_zeladoria:
        if u.get("excluido"):
            continue
        uid = str(u.get("id"))
        cli = casamento._ascii(u.get("cliente") or "")
        item = {"nomes": [u.get("usina") or ""], "cidade": u.get("cidade"), "uf": u.get("uf"),
                "mwp": u.get("capacidade_mwp") or u.get("potencia_real_mwp")}
        r = casamento.casar(item, candidatos.get(cli, []))
        if not r or len(r[0]) != 1:
            casamentos[uid] = None
            continue
        cad_usina = base.por_id.get(r[0][0]) or {}
        pids = {"supervisorContrato": D._id(cad_usina.get("gestor_contrato_id")),
                "supervisorCampo": D._id(cad_usina.get("responsavel_om_id")),
                "tecnico": D._id(cad_usina.get("tecnico_om_id"))}
        ids_pessoa |= {p for p in pids.values() if p}
        casamentos[uid] = {"casou_por": r[1], "pids": pids}
    pessoas = _pessoas(base, ids_pessoa, cfg)

    def pessoa_de(pids, chave):
        pid = pids.get(chave)
        return pessoas.get(pid) if pid else None
    out = {}
    for u in usinas_zeladoria:
        if u.get("excluido"):
            continue
        uid = str(u.get("id"))
        c = casamentos.get(uid)
        if not c:
            out[uid] = {"casado": False, "casouPor": None, "supervisorContrato": None, "supervisorCampo": None,
                       "tecnico": None}
            continue
        out[uid] = {"casado": True, "casouPor": c["casou_por"],
                    "supervisorContrato": pessoa_de(c["pids"], "supervisorContrato"),
                    "supervisorCampo": pessoa_de(c["pids"], "supervisorCampo"),
                    "tecnico": pessoa_de(c["pids"], "tecnico")}
    return out
