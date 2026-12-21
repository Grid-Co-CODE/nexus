"""Início › Usinas: a busca das usinas, com quem cuida, os equipamentos e os acessos de cada uma (14/12/2026).

Hebert Rabelo, nas Sugestões (16/11/2026): uma "aba de busca com relação aos ativos", com os trackers, a senha do
smartlogger, os projetos, o IP da NCU e quem cuida da usina. Levi, 14/12/2026: "Em início quero uma aba chamada 'Usinas'";
"aparece primeiro uma tabela das usinas, com megawatt pico, usina, quantidade de inversores [...] a equipe e os
técnicos, supervisor de campo e gestor de contrato. Aí se a pessoa clica, aí aparece a pesquisa dela"; "eu quero que ao
pesquisar a usina já venha em lista, a pessoa possa filtrar por cliente e a lista seja no estilo Nexus e seja digitável".

Nenhuma conta nova: cada número é o da tela dona.
- as usinas são as MOBILIZADAS do cadastro (`campo/visao._Base`, a mesma lista das telas de campo), com o cliente, a
  cidade, a equipe, as pessoas de campo da equipe (desde 21/12/2026 com o desligado, marcado e por último, e os dois
  celulares, como o cartão de equipe da intranet), a base da equipe, o Gestor de contrato e o Responsável O&M. A coluna "Supervisor de campo" é o Responsável O&M da usina (Levi, 14/12/2026: "acho que é
  responsável O&M, né? Supervisor de campo"); o supervisor da região de campo está vago nas 8 regiões;
- os inversores, as cabines e as strings vêm da estrutura do Nexus (`cadastro/estrutura_usina`, Base › Equipamentos);
  sem ela, o número da ficha da usina no cadastro;
- os trackers e a estação vêm dos ativos do Fracttal (`estrutura_usina.dimensao`: família ETKR com a descrição
  "Tracker..."; família ESTM). Quando o cadastro diz outro número, a ficha mostra os dois (medido em 14/12/2026: igual
  em 67 usinas, diferente em 14);
- os acessos vêm do livro de acessos (`cadastro/acessos_usina`), sem senha: a página só sabe que a senha existe, e o
  "Mostrar" a pede ao servidor, que registra quem viu.

A página nunca espera (a regra do Início): lê a cópia em memória, relida por trás (`copia.Copia`) e aquecida ao subir e
na ronda (`quente.py`). A parte que não veio é dita ao lado do título, e nada vira zero por falta de leitura.
"""
from __future__ import annotations

import collections
import re

from .copia import Copia

VALIDADE_S = 300                 # o cadastro e a estrutura mudam poucas vezes por dia
APELIDOS_MAX = 10


def _txt(v) -> str:
    v = str(v).strip() if v is not None else ""
    return "" if v in ("None", "N/I", "-") else v


def _num(v):
    try:
        return int(float(v)) if v not in (None, "", "N/I") else None
    except (TypeError, ValueError):
        return None


def _mwp(u: dict):
    """A potência em MWp: a real da ficha; sem ela, a contratual. Sem nenhuma, vazio (nada de zero)."""
    for c in ("potencia_real", "potencia_contratual"):
        try:
            v = float(u.get(c))
            if v > 0:
                return round(v, 2)
        except (TypeError, ValueError):
            pass
    return None


def _telefone(v) -> str:
    """O celular como a ficha do cadastro mostra ("(11) 91234-5678"), pelos dígitos; o que não é número de telefone
    (um ramal, um texto) vai como veio."""
    from ..cadastro import tipos
    txt = " ".join(str(v or "").split())
    if not txt or tipos.marcador(txt):                 # N/A, N/I e "-" do cadastro: sem número
        return ""
    d = re.sub(r"\D", "", txt)
    if tipos._telefone_valido(d):
        return tipos.exibir("telefone", d)
    return txt


def _celulares(pessoas, ids) -> dict:
    """{pessoa_id: (corporativo, pessoal)} das pessoas pedidas, decifrados da ficha (o telefone é dado sensível, só
    cifrado no banco). Sem a chave do cadastro, vazio: a ficha mostra "Sem celular corporativo registrado"."""
    import json

    from flask import current_app

    from ..campo.visao import D
    chave = current_app.config.get("NEXUS_CHAVE_CADASTRO")
    if not chave or not ids:
        return {}
    from ..cadastro.cifra import CifraErro, Cofre
    cofre, out = Cofre(chave), {}
    for p in pessoas:
        pid = D._id(p.get("pessoa_id"))
        if pid in ids and p.get("sensivel_cifrado"):
            try:
                s = json.loads(cofre.decifrar(p["sensivel_cifrado"], f"banco/pessoas/{pid}"))
            except (CifraErro, ValueError):
                continue
            out[pid] = (_telefone(s.get("telefone_corporativo")), _telefone(s.get("telefone_pessoal")))
    return out


def _cadastro(app) -> dict:
    from ..cadastro import estrutura_usina as EU
    from ..campo import visao as V
    from ..campo.responsaveis import norm_nome
    from ..dados.conexao import banco
    b, D = V._Base(), V.D
    if not b.mobilizadas:
        return {"ok": False, "motivo": "O cadastro das usinas não foi lido agora."}
    base, sessao = banco()
    est = EU.ler(base, sessao)
    # a equipe inteira, com o desligado (21/12/2026, Levi, com o cartão de equipe da intranet: "mostrando se o cara foi
    # desligado ou não"): antes a regra do `_time` o tirava, e quem seguia na equipe depois de sair sumia sem aviso
    por_equipe = collections.defaultdict(list)
    desligado = set()
    for p in b.pessoas:
        pid = D._id(p.get("pessoa_id"))
        if pid and str(p.get("status") or "").strip().lower() == "desligado":
            desligado.add(pid)
        eid = D._id(p.get("equipe_id"))
        if (not eid or str(p.get("vinculo") or "").strip() != V.CAMPO
                or str(p.get("excluido") or "").strip().lower() == "sim"):
            continue
        por_equipe[eid].append((pid, str(p.get("cargo") or "").strip()))
    # os nomes decifrados de uma vez (técnicos, gestores e responsáveis)
    ids = {pid for lst in por_equipe.values() for pid, _c in lst}
    celulares = _celulares(b.pessoas, ids)
    for u in b.mobilizadas.values():
        ids |= {D._id(u.get("gestor_contrato_id")), D._id(u.get("responsavel_om_id"))}
    b.nomes(ids - {None})
    apelidos = collections.defaultdict(set)
    for d in b.de_para:
        ch = _txt(d.get("chave_externa"))
        if ch and not ch.isdigit():
            apelidos[D._id(d.get("usina_id"))].add(ch)
    usinas = []
    for uid, u in b.mobilizadas.items():
        onde = b.onde(uid)
        res = EU.resumo(EU.da_usina(est, uid))
        eid = D._id(u.get("equipe_id"))
        tecs = sorted(({"n": b.nome_da_pessoa(pid, "Técnico"), "c": cargo, "d": pid in desligado,
                        "tc": celulares.get(pid, ("", ""))[0], "tp": celulares.get(pid, ("", ""))[1]}
                       for pid, cargo in por_equipe.get(eid, [])), key=lambda t: (t["d"], norm_nome(t["n"])))
        nome = onde["usina"]
        usinas.append({
            "id": uid, "n": nome, "c": _txt(u.get("codigo")), "cl": onde["cliente"], "ci": onde["cidade"],
            "uf": onde["uf"], "k": onde["cluster"],
            "eq": "" if onde["equipe"].lower().startswith("sem ") else onde["equipe"],
            "g": onde["gestor"], "r": onde["responsavel"], "tn": tecs, "mw": _mwp(u),
            "gd": D._id(u.get("gestor_contrato_id")) in desligado, "rd": D._id(u.get("responsavel_om_id")) in desligado,
            "ei": eid if eid in b.nome_equipe else None,
            "eb": _txt(u.get("base_equipe")) or b.info_regiao(b.regiao_da_usina(uid)).get("base", ""),
            "inv": _num(res.get("inversores")) or _num(u.get("n_inversores")),
            "fi": _txt(u.get("fabricante_inversores")), "mi": _txt(u.get("modelo_inversores")),
            "st": _num(res.get("strings")), "trc": _num(u.get("qtd_tcu_motor")),
            "ft": _txt(u.get("fabricante_tracker")), "mt": _txt(u.get("modelo_tracker")),
            "tip": _txt(u.get("tipologia")), "mod": _num(u.get("n_modulos")),
            "cab": _num(res.get("cabines")) or _num(u.get("n_cabine")), "sk": _num(u.get("n_skid")),
            "qg": _num(u.get("n_qgbt")), "tf": _num(u.get("n_transformador")),
            "tt": _txt(u.get("tipo_transformador")), "ten": _txt(u.get("tensao_linha")),
            "net": _txt(u.get("prestador_internet")), "db": _txt(u.get("databook")),
            "ap": sorted(a for a in apelidos.get(uid, ()) if norm_nome(a) != norm_nome(nome))[:APELIDOS_MAX]})
    usinas.sort(key=lambda x: norm_nome(x["n"]))
    return {"ok": True, "usinas": usinas, "sem_estrutura": bool(est.get("erro")) and not est.get("inversores")}


def _fracttal(app) -> dict:
    """Os trackers e os itens da estação de cada usina, pelos ativos do Fracttal que o Nexus já guarda (nada de pedido
    ao Fracttal)."""
    from ..cadastro import estrutura_usina as EU
    from ..dados.conexao import banco
    base, sessao = banco()
    dim = EU.dimensao(base, sessao)
    por = dim.get("por_usina") or {}
    if not por:
        return {"ok": False, "motivo": "Os ativos do Fracttal não foram lidos agora."}
    out = {}
    for uid, ativos in por.items():
        trk = sum(1 for a in ativos if a["familia"] == "ETKR" and re.match(r"(?i)tracker", a.get("descricao") or ""))
        estm = sorted({re.sub(r"\s*\d+$", "", a.get("descricao") or "") for a in ativos if a["familia"] == "ESTM"} - {""})
        if trk or estm:
            out[uid] = {"trf": trk, "est": estm}
    return {"ok": True, "por_usina": out}


def _acessos(app) -> dict:
    from ..cadastro import acessos_usina as A
    from ..campo import visao as V
    return A.indice(V._Base())


FONTES = {"cadastro": _cadastro, "fracttal": _fracttal, "acessos": _acessos}
_C = Copia("usinas", FONTES, validade_s=VALIDADE_S)


def limpar() -> None:
    """Os testes começam sem cópia."""
    _C.limpar()


def aquecer(app) -> None:
    """A leitura feita agora, por trás (a ronda do `inicio/quente.py`: ao subir e de 15 em 15 min)."""
    _C.aquecer(app)


def renovar_acessos(app) -> None:
    """Depois de um envio da planilha: só o livro de acessos é relido, na hora."""
    from ..cadastro import acessos_usina as A
    A.limpar()
    _C.atualizar(app, {"acessos": _acessos})


# o filtro de quem cuida: o campo da linha (o mesmo da coluna) e o nome da opção da usina sem ele
VAZIO_DE = {"r": "Sem supervisor", "g": "Sem gestor", "eq": "Sem equipe"}


def nome_de(u: dict, campo: str) -> str:
    """O nome da coluna `campo` da usina; "" quando falta ("Sem ..." do cadastro também é falta)."""
    v = _txt(u.get(campo))
    return "" if v.lower().startswith("sem ") else v


def _lista(usinas: list[dict], campo: str, sem: str) -> list[tuple[str, int]]:
    """[(nome, usinas)] em ordem de nome (pt-BR, sem acento), com o "Sem ..." no fim quando há usina sem o nome. O
    cadastro escreve a falta por extenso ("Sem responsável O&M", visto na prova de 17/12/2026): vale como vazio, senão
    viraria um nome na lista (o mesmo do inicio-usinas.js)."""
    from ..campo.responsaveis import norm_nome
    conta = collections.Counter(nome_de(u, campo) or sem for u in usinas)
    nomes = sorted((k for k in conta if k != sem), key=norm_nome)
    return [(k, conta[k]) for k in nomes] + ([(sem, conta[sem])] if conta.get(sem) else [])


def pagina(app) -> dict:
    """O que o `inicio_usinas.html` desenha, sem esperar ninguém: {"lido", "usinas", "clientes", "do_cliente", "soltos",
    "livro", "avisos", "renovando"}. `lido` False = a cópia ainda não foi lida (logo depois de subir) ou o cadastro não
    veio: a tela diz e se busca de novo."""
    c = _C.ler(app)
    cad, fra, ac = (c["partes"].get(k) or {} for k in ("cadastro", "fracttal", "acessos"))
    if not cad.get("ok"):
        return {"lido": False, "motivo": cad.get("motivo") or "", "tentou": c["lido"], "renovando": c["renovando"]}
    avisos = [x for x in (cad.get("atrasado"), "" if fra.get("ok") else fra.get("motivo"),
                          "" if ac.get("ok") else ac.get("motivo")) if x]
    por_usina = ac.get("por_usina") or {}
    usinas = []
    for u in cad["usinas"]:
        f = (fra.get("por_usina") or {}).get(u["id"]) or {}
        usinas.append(dict(u, trf=f.get("trf") or 0, tr=f.get("trf") or u["trc"] or 0, est=f.get("est") or [],
                           ac=por_usina.get(u["id"]) or []))
    conta = collections.Counter(u["cl"] or "Sem cliente" for u in usinas)
    return {"lido": True, "usinas": usinas, "clientes": sorted(conta.items(), key=lambda kv: (-kv[1], kv[0])),
            # os filtros de quem cuida (17/12/2026, Levi: "tem que ter como filtrar por supervisor de campo, gestor de
            # contrato ou equipe"): os nomes das colunas da tabela, com a conta; a usina sem o nome entra em "Sem ..."
            "pessoas": {campo: _lista(usinas, campo, sem) for campo, sem in VAZIO_DE.items()},
            "pessoas_sem": VAZIO_DE,
            "do_cliente": ac.get("por_cliente") or {}, "soltos": ac.get("soltos") or [],
            "livro": {k: ac.get(k) for k in ("ok", "total", "com_senha", "pacotes", "atualizado_em", "vazio")},
            "avisos": avisos, "renovando": c["renovando"], "lido_em": c["lido_em"]}
