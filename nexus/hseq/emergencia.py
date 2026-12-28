"""As fichas de emergência na mão da Segurança (28/12/2026; Segurança · HSEQ › Emergência).

Levi: "seria interessante criar um campo ali na parte de segurança, onde a pessoa possa alterar informações, adicionar, vindo
dela". Aqui, sem Flask: o que falta em cada ficha (`pendencias`) e a leitura do formulário (`do_formulario`), que recusa o que
faria o COS ligar errado: telefone incompleto, coordenada fora do Brasil (o sinal de menos esquecido) e telefone de hospital
sem o nome dele. Quem guarda é o `nexus/cadastro/emergencia.py` (o livro, a cifra e a janela).
"""
from __future__ import annotations

import re

from ..cadastro.acessos_usina import Recusada
from ..cadastro.emergencia import PARTES

UFS = ("AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT", "PA", "PB", "PE", "PI", "PR", "RJ", "RN", "RO",
       "RR", "RS", "SC", "SE", "SP", "TO")
ROTULO = {"local": "Localização da usina", "hospital": "Hospital", "upa": "UPA ou pronto atendimento", "bombeiros": "Bombeiros",
          "policia": "Polícia", "pipa": "Caminhão-pipa"}
# o que pede ação da Segurança, do mais grave ao menos. UPA, bombeiros e caminhão-pipa não entram: muita cidade não tem, e a
# janela já mostra o 192 e o 193 no lugar
PENDENCIAS = {"sem_ficha": ("Sem ficha", "critico"), "sem_hospital": ("Sem hospital", "critico"),
              "posto": ("Posto no lugar do hospital", "alerta"), "sem_telefone": ("Hospital sem telefone", "alerta"),
              "sem_local": ("Sem endereço", "alerta")}
TEXTO_MAX = 300
_FONE = re.compile(r"0800\d{6,7}|[1-9]\d(?:9\d{8}|[2-8]\d{7})")


def pendencias(f: dict) -> list[str]:
    """As chaves de PENDENCIAS de uma ficha da janela (`emergencia.fichas`)."""
    h = f.get("hospital")
    if not h:
        return ["sem_ficha"]
    out = ["sem_hospital"] if not h["nome"] else [k for k, v in (("posto", h["nao_e"]), ("sem_telefone", not h["tel"])) if v]
    return out + ([] if f["end"] and f["lat"] is not None else ["sem_local"])


def fone(t: str) -> str:
    return f"0800 {t[4:-4]} {t[-4:]}" if t.startswith("0800") else f"({t[:2]}) {t[2:-4]}-{t[-4:]}"


def _t(v) -> str:
    v = re.sub(r"\s+", " ", v or "").strip()
    if len(v) > TEXTO_MAX:
        raise Recusada(f"Há um texto com mais de {TEXTO_MAX} letras: resuma antes de salvar")
    return v


def _fones(texto: str, onde: str) -> list[str]:
    """Os telefones do campo, separados por vírgula, barra ou linha, só dígitos com o DDD."""
    out = []
    for p in re.split(r"[,;/\n]+|\se\s", texto or ""):
        d = re.sub(r"\D", "", p)
        if not p.strip():
            continue
        if d.startswith("55") and len(d) in (12, 13):
            d = d[2:]
        elif d.startswith("0") and not d.startswith("0800"):
            d = d[1:]
        if not _FONE.fullmatch(d) or re.search(r"[^\W\d_]", p):
            raise Recusada(f'{onde}: não reconheci o telefone "{p.strip()[:40]}". Escreva o DDD e o número, como (17) 3000-0000, e '
                           "separe um do outro com vírgula. Ramal e nome de contato vão na observação")
        if d not in out:
            out.append(d)
    return out


def _km(texto: str, onde: str):
    s = (texto or "").replace("km", "").strip().replace(",", ".")
    if not s:
        return None
    try:
        v = round(float(s), 1)
    except ValueError:
        v = -1.0
    if not 0 <= v <= 999:
        raise Recusada(f"{onde}: a distância é um número em km, como 6,7")
    return v


def _coordenada(texto: str) -> tuple:
    """(lat, lon) do par copiado do Google Maps. Fora do Brasil é quase sempre o sinal de menos que faltou."""
    if not (texto or "").strip():
        return None, None
    n = [float(x.replace(",", ".")) for x in re.findall(r"-?\d{1,3}[.,]\d+", texto)]
    if len(n) != 2:
        raise Recusada("Coordenadas: escreva a latitude e a longitude, como -20.500000, -49.050000")
    if not (-34 <= n[0] <= 5.5 and -74 <= n[1] <= -32):
        raise Recusada("Coordenadas: esse ponto fica fora do Brasil. Confira o sinal de menos e a ordem (latitude, depois longitude)")
    return round(n[0], 6), round(n[1], 6)


def valores(f: dict) -> dict:
    """A ficha do jeito que o formulário mostra. `do_formulario(valores(f), f)` devolve a própria ficha: abrir e salvar sem
    mexer não muda nada."""
    out = {"cidade": f["cidade"], "uf": f["uf"], "end": f["end"],
           "coord": f"{f['lat']}, {f['lon']}" if f["lat"] is not None and f["lon"] is not None else ""}
    for q in PARTES:
        p = f[q]
        out.update({f"{q}_nome": p["nome"], f"{q}_end": p["end"], f"{q}_tel": ", ".join(map(fone, p["tel"])), f"{q}_nota": p["nota"],
                    f"{q}_km": "" if p["km"] is None else f"{p['km']:g}".replace(".", ",")})
    out["hospital_nao_e"] = "1" if f["hospital"]["nao_e"] else ""
    out["pipa"] = [(p["nome"], ", ".join(map(fone, p["tel"]))) for p in f["pipa"]]
    return out


def do_formulario(v: dict, antes: dict) -> dict:
    """{bloco: valor} do formulário (`v`, no formato de `valores`), para o `emergencia.salvar`. `antes` é a ficha aberta: o
    lugar que virou outro com a distância de antes no campo ficaria com a distância do anterior, e ela sai."""
    lat, lon = _coordenada(v.get("coord"))
    uf = _t(v.get("uf")).upper()
    if uf and uf not in UFS:
        raise Recusada("Escolha a UF da usina")
    out = {"local": {"cidade": _t(v.get("cidade")), "uf": uf, "end": _t(v.get("end")), "lat": lat, "lon": lon}}
    for q in PARTES:
        p = {"nome": _t(v.get(f"{q}_nome")), "end": _t(v.get(f"{q}_end")), "tel": _fones(v.get(f"{q}_tel"), ROTULO[q]),
             "km": _km(v.get(f"{q}_km"), ROTULO[q]), "nota": _t(v.get(f"{q}_nota"))}
        if q in ("hospital", "upa") and p["tel"] and not p["nome"]:
            raise Recusada(f"{ROTULO[q]}: informe o nome do lugar. Um telefone sem nome não diz ao COS para onde ele está ligando")
        if not p["nome"] or (p["km"] == antes[q]["km"] and _outro(p, antes[q])):
            p["km"] = None
        if q == "hospital":
            p["nao_e"] = bool(p["nome"] and v.get("hospital_nao_e"))
        out[q] = p
    pipa = []
    for nome, tel in v.get("pipa") or []:
        nome, tel = _t(nome), _fones(tel, ROTULO["pipa"])
        if nome and not tel:
            raise Recusada(f"{ROTULO['pipa']}: falta o telefone de {nome}")
        if tel:
            pipa.append({"nome": nome, "tel": tel})
    out["pipa"] = pipa
    return out


def _outro(p: dict, a: dict) -> bool:
    from ..campo.responsaveis import norm_nome
    if not a["nome"] or norm_nome(p["nome"]) == norm_nome(a["nome"]):
        return False
    return not p["end"] or norm_nome(p["end"]) != norm_nome(a["end"])      # o nome corrigido no mesmo endereço é o mesmo lugar
