"""As fichas de emergência das usinas, lidas da planilha consolidada (28/12/2026): o hospital, a UPA, os bombeiros, a
polícia e o caminhão-pipa de cada usina, para o COS saber para onde ligar.

Lida pelo cabeçalho, nunca pela posição. A usina liga pelo ID do BD (`UFV ID` = `usinas.id_bd`), nunca pelo nome.
O que a planilha diz que não achou ("mais próximo não identificado", "endereço não identificado") vira vazio, com a
observação de quem pesquisou à vista: na hora do aperto, a frase no lugar do nome parecia um lugar.
"""
from __future__ import annotations

import re

COLUNAS = {
    "UFV ID": "id_bd", "UFV Nome": "nome", "Cidade": "cidade", "UF": "uf", "Endereço UFV": "endereco",
    "Latitude": "lat", "Longitude": "lon",
    "Hospital - Nome": "h_nome", "Hospital - Endereço": "h_end", "Hospital - Telefone": "h_tel",
    "Hospital - Dist. (km, linha reta)": "h_km", "Hospital - Observação": "h_obs",
    "UPA - Nome": "u_nome", "UPA - Endereço": "u_end", "UPA - Telefone": "u_tel", "UPA - Dist. (km, linha reta)": "u_km",
    "Bombeiros - Nome": "b_nome", "Bombeiros - Endereço": "b_end", "Bombeiros - Telefone mostrado": "b_tel",
    "Bombeiros - Observação": "b_obs", "Bombeiros - Dist. (km, linha reta)": "b_km",
    "Polícia - Nome": "p_nome", "Polícia - Endereço": "p_end", "Polícia - Dist. (km, linha reta)": "p_km",
    "Caminhão-pipa - Contato": "pipa",
}
_TEL = re.compile(r"(?:\+55\s*)?\(?(\d{2})\)?[\s-]+(9?\d{4})-?(\d{4})\b")
_AUSENTE = re.compile(r"n[ãa]o (identificad|encontrad|h[áa] )|nenhum (resultado|contato)", re.I)
# o que atende, mas não é hospital: o COS precisa ver a diferença antes de mandar alguém para lá
_NAO_E_HOSPITAL = re.compile(r"n[ãa]o é hospital|^(ubs|usf|psf|posto|unidade sanit|unidade b[áa]sica|health center|"
                             r"centro de especialidades)", re.I)


class PlanilhaInvalida(ValueError):
    pass


def _t(v) -> str:
    v = re.sub(r"\s+", " ", str(v)).strip() if v is not None else ""
    return "" if v.upper() in ("N/I", "NONE", "-") else v


def _num(v):
    try:
        return round(float(str(v).replace(",", ".")), 6)
    except (TypeError, ValueError):
        return None


def telefones(texto: str) -> list[str]:
    """Os telefones do texto, só dígitos com o DDD; o 190, o 192 e o 193 não entram (são os números grandes do alto)."""
    vistos = []
    for d, a, b in _TEL.findall(texto or ""):
        if d + a + b not in vistos:
            vistos.append(d + a + b)
    return vistos


def _lugar(nome: str, endereco: str, tel: str, km, obs: str = "") -> dict:
    nota = ""
    if (m := re.search(r"\(([^()]*)\)\s*$", nome)) and _AUSENTE.search(nome):
        nota, nome = m.group(1), nome[:m.start()].strip()
    falta = bool(_AUSENTE.search(nome))
    nota = " · ".join(x for x in (nota, obs) if x)
    return {"nome": "" if falta else nome, "end": "" if _AUSENTE.search(endereco) else endereco,
            "tel": telefones(tel), "km": None if falta else km, "nota": nota[:1].upper() + nota[1:]}


def _pipa(texto: str) -> list[dict]:
    """Um contato por barra: "Fulano (cidade) +55 .. / Beltrano +55 ..". O número solto fica sem nome."""
    out = []
    for pedaco in re.split(r"\s+/\s+", texto):
        tel = telefones(pedaco)
        nome = re.sub(r"[\s\-·]+$", "", _TEL.sub("", pedaco).strip())
        if tel and out and not nome and not out[-1]["nome"]:
            out[-1]["tel"] += tel          # dois números soltos: um contato só, com os dois
        elif tel:
            out.append({"nome": nome, "tel": tel})
    return out


def _atende(lugar: dict) -> dict:
    """O hospital ou a UPA que não foi achado não fica com o telefone à vista: era o da prefeitura ou o de um posto, e no
    cartão grande passava por hospital. O número vai para a observação e o cartão mostra o 192."""
    if not lugar["nome"] and lugar["tel"]:
        fones = ", ".join(f"({t[:2]}) {t[2:-4]}-{t[-4:]}" for t in lugar["tel"])
        lugar.update(tel=[], nota=" · ".join(x for x in (lugar["nota"], f"telefone da planilha: {fones}") if x))
    return lugar


def _ficha(x: dict) -> dict:
    hosp = _atende(_lugar(x["h_nome"], x["h_end"], x["h_tel"], _num(x["h_km"]), x["h_obs"]))
    hosp["nao_e"] = bool(hosp["nome"] and _NAO_E_HOSPITAL.search(x["h_nome"]))
    hosp["nome"] = re.sub(r"\s*\([^()]*não é hospital[^()]*\)", "", hosp["nome"])      # a etiqueta da tela já diz
    alternativo = "sem unidade local" in x["b_obs"].lower()
    bomb = _lugar(x["b_nome"], x["b_end"], x["b_tel"] + " " + x["b_obs"], _num(x["b_km"]))
    if alternativo and bomb["tel"] and not bomb["nome"]:
        bomb["nota"] = "Contato alternativo: não há unidade local confirmada"
    return {"id_bd": x["id_bd"], "nome": x["nome"], "cidade": x["cidade"], "uf": x["uf"], "end": x["endereco"],
            "lat": _num(x["lat"]), "lon": _num(x["lon"]), "hospital": hosp,
            "upa": _atende(_lugar(x["u_nome"], x["u_end"], x["u_tel"], _num(x["u_km"]))), "bombeiros": bomb,
            "policia": _lugar(x["p_nome"], x["p_end"], "", _num(x["p_km"])), "pipa": _pipa(x["pipa"])}


def ler(arquivo) -> list[dict]:
    import openpyxl
    livro = openpyxl.load_workbook(arquivo, read_only=True, data_only=True)
    try:
        for aba in livro.worksheets:
            linhas = aba.iter_rows(values_only=True)
            cab = [_t(c) for c in next(linhas, ())]
            if "UFV ID" not in cab:
                continue
            if falta := [c for c in COLUNAS if c not in cab]:
                raise PlanilhaInvalida("Faltam colunas na planilha: " + ", ".join(falta) + ".")
            onde = {campo: cab.index(col) for col, campo in COLUNAS.items()}
            fichas, vistos = [], set()
            for r in linhas:
                x = {campo: _t(r[i]) if i < len(r) else "" for campo, i in onde.items()}
                if not x["id_bd"]:
                    continue
                if x["id_bd"] in vistos:
                    raise PlanilhaInvalida(f"A usina {x['id_bd']} aparece duas vezes na planilha.")
                vistos.add(x["id_bd"])
                fichas.append(_ficha(x))
            return fichas
        raise PlanilhaInvalida("Nenhuma aba com a coluna UFV ID.")
    finally:
        livro.close()
