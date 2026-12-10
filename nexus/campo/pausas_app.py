"""As tarefas pausadas no Fracttal, com o motivo (10/12/2026). Pura: nada de rede, banco nem Flask.

O caso: um supervisor, 10/12/2026, com a tela de Pausadas do técnico ao lado do card da OS no Nexus: "to com
essa OS pausada pelo operador, mas na visão do supervisor consta como em execução [...] assim como outras OS" (a 15919,
pausada desde 09/10 aguardando a peça, e a 18307, aguardando equipe). O Nexus contava a OS só com tarefas pausadas como
"em execução" (`manutencao._COMECOU`).

A pausa do App É a do Fracttal (Levi, 10/12: "se está pausada pelo técnico, tem que pausar também no Fracttal"; conferido:
o App, o Fracttal web e o OS Creator Web chamam o mesmo `wo_tasks_execution_pause`, com o motivo do catálogo e a nota). O
Fracttal não tem OS "pausada" (só Em Processo, Em Verificação, Concluída e Cancelada): a pausa mora no cronômetro da
TAREFA, com o motivo e a nota no trecho PAUSED da execução. Quem lê é o App de Campo e publica o livro
`pausas_app_campo · Pausadas`, de hora em hora com os outros (aos :25), troca integral, vazio não sobe. 1 linha = 1 tarefa
PAUSED no Fracttal em OS em processo. Desde a v416 do servidor, o motivo, o "Pausada em" e a origem vêm do registro da
pausa NO FRACTTAL (o mesmo que o cliente vê), e a auditoria do App fica de reserva para a tarefa que ele ainda não leu (a
1ª carga leva algumas horas: ~40 leituras por passada, pelo limite do Fracttal). As colunas se leem pelo NOME (a nova
entra no fim). `Origem` "app": pausada pelo técnico no App; "auto": a pausa automática do App (6 h sem registro do técnico
nem avanço no Fracttal); "fracttal": pausada (ou repausada) por fora, no Fracttal web ou no OS Creator Web. O motivo é texto livre
do técnico, com nomes, e a API do banco lê sem senha: vem CIFRADO, pelo contrato da v342 com outra info (HKDF-SHA256 da
NEXUS_PESSOA_HMAC com `INFO`, AES-256-GCM com o dado associado "campo/pausa/<id da tarefa>": o motivo de uma tarefa não
abre em outra; o valor no formato do Cofre). Sem a chave ou com a cifra que não confere, a linha fica sem o motivo.
"""
from datetime import datetime, timedelta, timezone

LIVRO, ABA = "pausas_app_campo", "Pausadas"
INFO = b"nexus-app-campo/motivo-pausa/v1"
C_ID, C_OS, C_CODIGO, C_TAREFA = "ID da tarefa", "OS", "Código", "Tarefa"
C_DESDE, C_CATEGORIA, C_MOTIVO, C_ORIGEM, C_GERADO = "Pausada em", "Categoria", "Motivo (cifrado)", "Origem", "Gerado em"
SEM_MOTIVO = "pausada sem motivo registrado"
ORIGENS = ("app", "auto", "fracttal")
# quem pausou, para o título do aviso ("Pausada pelo técnico desde ..."); a origem desconhecida vale como "fracttal"
POR = {"app": "pelo técnico", "auto": "automaticamente pelo App", "fracttal": "no Fracttal"}
_BRT = timezone(timedelta(hours=-3))


def _txt(v) -> str:
    return "" if v is None else str(v).strip()


def _os(v) -> int | None:
    try:
        n = int(float(_txt(v)))
    except ValueError:
        return None
    return n if n > 0 else None


def quando(iso) -> datetime | None:
    """O instante do App (ISO em UTC; sem fuso, UTC) no horário de Brasília."""
    s = _txt(iso).replace("Z", "+00:00")
    if not s:
        return None
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(_BRT)


def aead(chave: str | None):
    """A cifra do motivo, da NEXUS_PESSOA_HMAC (sem espaço nas pontas, como no App); None sem ela."""
    chave = _txt(chave)
    if not chave:
        return None
    from ..cadastro.cifra import aead_derivada
    return aead_derivada(chave.encode("utf-8"), INFO)


def decifrar(cifra, valor, id_tarefa) -> str:
    """O motivo aberto; "" sem a cifra, sem o valor ou quando não confere (de outra tarefa, de outra chave ou mexido)."""
    if cifra is None or not _txt(valor):
        return ""
    from ..cadastro.cifra import CifraErro, decifrar_com
    try:
        return " ".join(decifrar_com(cifra, _txt(valor), f"campo/pausa/{_txt(id_tarefa)}").split())
    except CifraErro:
        return ""


def por_os(linhas, chave: str | None) -> dict[int, list[dict]]:
    """{nº da OS: as tarefas pausadas dela}, cada uma {id, codigo, tarefa, desde (datetime em Brasília ou None),
    categoria, motivo ("" sem ele), origem ("app" | "auto" | "fracttal")}, da pausa mais antiga para a mais nova (sem data por
    último). A linha sem a OS ou sem o id da tarefa não entra; a tarefa repetida entra uma vez."""
    cifra = aead(chave)
    out: dict[int, list[dict]] = {}
    vistos = set()
    for r in linhas or ():
        os_, tid = _os(r.get(C_OS)), _txt(r.get(C_ID))
        if not os_ or not tid or tid in vistos:
            continue
        vistos.add(tid)
        out.setdefault(os_, []).append({
            "id": tid, "codigo": _txt(r.get(C_CODIGO)), "tarefa": _txt(r.get(C_TAREFA)),
            "desde": quando(r.get(C_DESDE)), "categoria": _txt(r.get(C_CATEGORIA)) or None,
            "motivo": decifrar(cifra, r.get(C_MOTIVO), tid),
            "origem": _txt(r.get(C_ORIGEM)) if _txt(r.get(C_ORIGEM)) in ORIGENS else "fracttal",
            "gerado": quando(r.get(C_GERADO))})
    fim = datetime.max.replace(tzinfo=_BRT)
    for lst in out.values():
        lst.sort(key=lambda t: (t["desde"] or fim, t["id"]))
    return out


def resumo(tarefas: list[dict] | None) -> dict:
    """A pausa da OS numa linha: o motivo e o "desde" da pausa mais antiga que tem motivo (a que parou a OS; é a mesma que
    o App mostra primeiro na aba Pausadas do técnico), a categoria dela e quantas tarefas estão pausadas. Sem o livro ou
    sem motivo: `motivo` = SEM_MOTIVO e o "desde" da mais antiga com data, se houver."""
    ts = list(tarefas or ())
    com = [t for t in ts if t.get("motivo")]
    base = com[0] if com else next((t for t in ts if t.get("desde")), None)
    return {"motivo": (base or {}).get("motivo") or SEM_MOTIVO, "desde": (base or {}).get("desde"),
            "categoria": (base or {}).get("categoria"), "pelo_app": bool(com) and (base or {}).get("origem") == "app",
            "por": POR.get((base or {}).get("origem") or "", POR["app"]), "tarefas": len(ts),
            "tarefa": (base or (ts[0] if ts else {})).get("tarefa") or "",
            # quando o App leu o Fracttal (o livro sobe de hora em hora): a tela diz, porque a retomada de agora só chega
            # na próxima volta
            "conferido": max((t["gerado"] for t in ts if t.get("gerado")), default=None)}
