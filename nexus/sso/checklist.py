"""O checklist da atividade no serviço de zeladoria (07/12/2026): regras puras, sem banco nem Fracttal.

A zeladoria pedia cada serviço pela Nova solicitação com um tema ("Vegetação — inspeção inicial (pré-roçagem)", "Poda
química — ...", "Módulos — ... (pré-lavagem)"), e o terceiro respondia no Fracttal com foto de cada avaria. O serviço
pelo link não tinha nada disso: a OS saía com as subtarefas da última OS da usina, todas "Feito". Agora o serviço guarda
uma cópia do tema (o tema mudado depois não muda o serviço em campo), o terceiro responde no link e o Aprovar leva as
respostas e as fotos à OS. Desenho: `docs/superpowers/specs/2026-12-07-checklist-servico-zeladoria-design.md`.

Dois momentos: os itens do tema são a inspeção inicial (antes do 1º RDO); os três da base do OS Creator ("Descreva a
atividade realizada", "Registro fotográfico", "Ficou alguma pendência?") são o fechamento, no Finalizar."""
from __future__ import annotations

import json
import unicodedata

# id_task_form_item_type do Fracttal (o `TIPO_ID` do OS Creator, sondado na conta) → o nome usado aqui e no link
TIPOS = {1: "texto", 2: "simnao", 3: "num", 4: "verif", 7: "lista"}
TIPO_ID = {"texto": 1, "simnao": 2, "num": 3, "verif": 4, "lista": 7}
# o valor que o Fracttal guarda nas duas listas fixas, com o rótulo da tela
OPCOES = {"simnao": {"1": "Sim", "2": "Não", "3": "N/A"}, "verif": {"1": "Aprovado", "2": "Alerta", "3": "Falhou"}}
FOTOS_MAX = 10           # por item: a OS 11624 de exemplo tinha de 1 a 6 fotos por avaria
TEXTO_MAX = 600
# a atividade do serviço → as palavras do nome do tema (sem acento). "Outro" não tem tema: segue o padrão de antes.
PALAVRAS = {"rocagem": ("rocagem", "vegetacao"), "poda_quimica": ("poda quimica",),
            "limpeza_modulos": ("lavagem", "limpeza de modulos")}
# o texto que diz que não há avaria: a resposta da OS 11624 era "Sem danos" num item que também perguntava "quantos"
_SEM_AVARIA = {"0", "nao", "n/a", "na", "nenhum", "nenhuma", "sem", "nada"}
_SEM_AVARIA_INICIO = ("sem dano", "sem avaria", "sem ocorrencia", "nao ha", "nao houve", "nao foi", "nao foram",
                      "nao possui", "nao tem", "nao apresenta", "nenhum ", "nenhuma ")


class Invalido(Exception):
    def __init__(self, frase: str, status: int = 400):
        super().__init__(frase)
        self.frase, self.status = frase, status


def _norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
    return " ".join(s.lower().replace("—", " ").split())


def _txt(v, teto: int = TEXTO_MAX) -> str:
    return " ".join(str(v or "").split())[:teto] if not isinstance(v, (dict, list)) else ""


def ler(valor) -> dict | None:
    """A coluna `checklist` como veio do banco (dict, ou o JSON em texto do livro cifrado)."""
    if isinstance(valor, dict):
        return valor
    if isinstance(valor, str) and valor.strip():
        try:
            v = json.loads(valor)
        except ValueError:
            return None
        return v if isinstance(v, dict) else None
    return None


def do_tema(chave: str, nome: str, subtarefas: list, base: list) -> dict | None:
    """A cópia do tema que o serviço guarda. `subtarefas` no formato do `solic_spec.subtarefas` (o que a Nova
    solicitação manda ao Fracttal); `base` são as descrições da base, que viram o fechamento."""
    da_base = {_norm(d) for d in base or []}
    itens = []
    for s in subtarefas or []:
        desc = _txt((s or {}).get("description"), 300)
        if not desc:
            continue
        try:
            tipo = TIPOS.get(int(s.get("id_task_form_item_type") or 1), "texto")
        except (TypeError, ValueError):
            tipo = "texto"
        opcoes = [_txt(o.get("description"), 120) for o in s.get("dropdown_options") or [] if isinstance(o, dict)]
        opcoes = [o for o in opcoes if o]
        if tipo == "lista" and not opcoes:
            tipo = "texto"                          # lista sem opção no tema: o terceiro escreve
        item = {"i": len(itens), "desc": desc, "tipo": tipo, "tipo_id": TIPO_ID[tipo],
                "foto": bool(s.get("attachments_required")), "obrig": bool(s.get("is_required")),
                "momento": "final" if _norm(desc) in da_base else "inicial"}
        if tipo == "lista":
            item["opcoes"] = opcoes
        itens.append(item)
    if not itens:
        return None
    return {"tema": str(chave), "nome": _txt(nome, 200), "itens": itens, "respostas": {}, "inicial_em": None,
            "final_em": None}


def itens(ck: dict | None, momento: str) -> list:
    return [i for i in (ck or {}).get("itens") or [] if i.get("momento") == momento]


def precisa_inicial(ck: dict | None) -> bool:
    """O RDO espera a inspeção inicial: só quando o tema tem itens dela e ela ainda não foi enviada."""
    return bool(itens(ck, "inicial")) and not (ck or {}).get("inicial_em")


def sem_avaria(texto) -> bool:
    t = _norm(texto).strip(" .!")
    return t in _SEM_AVARIA or t.startswith(_SEM_AVARIA_INICIO)


def foto_obrigatoria(item: dict, valor) -> bool:
    """A foto só com avaria ("se tiver avaria é tirar foto ali do local da avaria"), nos itens marcados com foto no
    tema. No fechamento a foto é a própria resposta (o registro fotográfico): sempre. Vazio não pede (o obrigatório
    vazio já é recusado antes)."""
    if not item.get("foto"):
        return False
    v = str(valor if valor is not None else "").strip()
    if not v:
        return False
    if item.get("momento") == "final":
        return True
    tipo = item.get("tipo")
    if tipo == "num":
        n = _numero(v)
        return n is not None and n > 0
    if tipo == "verif":
        return v in ("2", "3")
    if tipo == "texto":
        return not sem_avaria(v)
    return False                                    # Sim/Não e Lista: a foto é opcional


def _numero(v) -> float | None:
    try:
        return float(str(v).strip().replace(",", "."))
    except ValueError:
        return None


def _rotulo_curto(desc: str) -> str:
    return f"\"{desc if len(desc) <= 70 else desc[:67].rstrip() + '...'}\""


def validar(ck: dict, momento: str, respostas: dict, aceita=None) -> dict:
    """As respostas de um momento, limpas: {"<i>": {"valor", "fotos": [{name, url, path}]}}. `aceita(foto)` diz se a
    foto veio do próprio link (o caminho do disco do SSO); a que não veio é recusada."""
    respostas = respostas if isinstance(respostas, dict) else {}
    out = {}
    for it in itens(ck, momento):
        r = respostas.get(str(it["i"]))
        r = r if isinstance(r, dict) else {}
        rot = _rotulo_curto(it["desc"])
        fotos = [f for f in r.get("fotos") or [] if isinstance(f, dict) and f.get("url")]
        if len(fotos) > FOTOS_MAX:
            raise Invalido(f"{rot}: no máximo {FOTOS_MAX} fotos.")
        for f in fotos:
            if aceita and not aceita(f):
                raise Invalido(f"{rot}: uma foto não veio deste link. Anexe de novo.")
        valor = _txt(r.get("valor"))
        if not valor and fotos and it["foto"] and it["tipo"] == "texto":
            valor = f"{len(fotos)} foto(s) anexada(s)"
        tipo = it["tipo"]
        if not valor:
            if it["obrig"]:
                raise Invalido(f"Responda {rot}.")
        elif tipo == "simnao" and valor not in OPCOES["simnao"]:
            raise Invalido(f"{rot}: responda Sim, Não ou N/A.")
        elif tipo == "verif" and valor not in OPCOES["verif"]:
            raise Invalido(f"{rot}: responda Aprovado, Alerta ou Falhou.")
        elif tipo == "num" and (_numero(valor) is None or _numero(valor) < 0):
            raise Invalido(f"{rot}: responda com um número (0 se não houver).")
        elif tipo == "lista" and valor not in it.get("opcoes", []):
            raise Invalido(f"{rot}: escolha uma opção da lista.")
        if foto_obrigatoria(it, valor) and not fotos:
            raise Invalido(f"{rot}: anexe a foto." if momento == "final"
                           else f"{rot}: com avaria, anexe a foto do local da avaria.")
        out[str(it["i"])] = {"valor": valor, "fotos": [{"name": _txt(f.get("name"), 200), "url": str(f["url"]),
                                                       "path": _txt(f.get("path"), 300)} for f in fotos]}
    return out


def texto_final(ck: dict | None) -> str:
    """O "Descreva a atividade realizada" do fechamento, que vira o texto final do serviço."""
    for it in itens(ck, "final"):
        if _norm(it["desc"]).startswith("descreva"):
            return str(((ck.get("respostas") or {}).get(str(it["i"])) or {}).get("valor") or "")
    return ""


def rotulo(item: dict, valor) -> str:
    return OPCOES.get(item.get("tipo"), {}).get(str(valor), str(valor or ""))


def para_o_fracttal(ck: dict) -> tuple[list, list]:
    """(subtarefas, respostas) paralelas para o `create_work_orders_bulk`. Sem obrigação nem anexo obrigatório no
    Fracttal: a OS nasce concluída e a obrigação foi cobrada no link (as fotos vão depois, uma por pedido)."""
    subs, resp = [], []
    respostas = ck.get("respostas") or {}
    for it in ck.get("itens") or []:
        s = {"description": it["desc"], "id_task_form_item_type": it["tipo_id"], "is_required": False,
             "attachments_required": False}
        if it["tipo"] == "lista":
            s["dropdown_options"] = [{"description": o} for o in it.get("opcoes", [])]
        subs.append(s)
        resp.append(str((respostas.get(str(it["i"])) or {}).get("valor") or ""))
    return subs, resp


def fotos_pendentes(ck: dict | None) -> list:
    """[(i do item, j da foto, foto)] das fotos que ainda não estão na OS do Fracttal (a `perdida`, que não está no
    disco ou cuja subtarefa sumiu, não volta: a revisão mostra o motivo)."""
    out = []
    for it in (ck or {}).get("itens") or []:
        for j, f in enumerate(((ck.get("respostas") or {}).get(str(it["i"])) or {}).get("fotos") or []):
            if not f.get("na_os") and not f.get("perdida"):
                out.append((it["i"], j, f))
    return out


_EXT_FOTO = (".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".gif")


def nome_na_os(item: dict, j: int, foto: dict) -> str:
    """O nome da foto nos anexos da OS do Fracttal: o número e a pergunta do item ("item-03-quantos-modulos-ja-...-foto-1
    .jpg"). A OS nasce concluída, e o Fracttal recusa ligar a foto à subtarefa depois disso (a OS 21643 do TESTE - PA,
    07/12/2026: "ERROR WO FINISHED BY OTHER USER"); o anexo da OS ele aceita. O nome é sempre o mesmo para a mesma foto:
    o 2º envio reconhece a que já foi."""
    palavras, slug = "".join(c if c.isalnum() else " " for c in _norm(item.get("desc"))).split(), ""
    for p in palavras:
        if len(slug) + len(p) + 1 > 40:
            break
        slug = f"{slug}-{p}" if slug else p
    ext = "." + str(foto.get("path") or foto.get("name") or "").rsplit(".", 1)[-1].lower()
    ext = ext if ext in _EXT_FOTO else ".jpg"
    return "-".join(x for x in (f"item-{int(item['i']) + 1:02d}", slug, f"foto-{j + 1}") if x) + ext


def tema_da_atividade(temas: list, servico: str) -> dict | None:
    """O tema automático do Novo serviço: o primeiro cujo nome tem a atividade, o de "inspeção inicial" antes.
    `temas` = [{"chave", "nome"}] na ordem da Nova solicitação."""
    palavras = PALAVRAS.get(str(servico or ""))
    if not palavras:
        return None
    casam = [t for t in temas or [] if any(p in _norm(t.get("nome")) for p in palavras)]
    inicial = [t for t in casam if "inspecao inicial" in _norm(t.get("nome"))]
    return (inicial or casam or [None])[0]
