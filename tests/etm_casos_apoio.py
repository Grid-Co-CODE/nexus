"""Apoio dos testes dos casos de ETM (Levi, 03/12/2026: um caso por usina, para sempre, com ciclos): a OS no formato da
cópia do Fracttal (`leitura.dados()["os"]`, o cartão do `os_equipe._cartao`), a linha do livro `nexus_etm_casos` e a
ligação falsa da OS com a usina. Dados de exemplo: nenhuma usina, cliente ou pessoa real."""
import uuid
from datetime import datetime, timedelta, timezone

from nexus.performance.etm import livro

BRT = timezone(timedelta(hours=-3))


def os_(folio, *, usina="Cliente X - Usina Alfa - MG", criada="2026-12-05T09:00", status="Em Processo", fim="",
        wid=None, titulo="Corretiva · ETM", responsavel="Pessoa A", atividade="") -> dict:
    """Uma OS da cópia do Fracttal. As horas sem fuso são de Brasília, como o brief pede; a cópia de verdade traz o fuso
    (`criada.isoformat()`) e o `fim_iso` só com o dia — os testes que importam isso passam o formato real."""
    return {"os": str(folio), "wid": wid, "status": status, "titulo": titulo, "tipo": "Corretiva", "usina": usina,
            "codigo": "ETM 01", "responsavel": responsavel, "criada_iso": criada, "fim_iso": fim,
            "atividade_iso": atividade}


def _utc(quando: str) -> datetime:
    """Com fuso (o "Z" do livro), é esse; sem fuso, é a hora de Brasília (a mesma régua do `os_`), para o teste ler
    "05/12 10:00" igual nos dois lados."""
    d = datetime.fromisoformat(quando.replace("Z", "+00:00"))
    return (d if d.tzinfo else d.replace(tzinfo=BRT)).astimezone(timezone.utc)


def ev(evento, quando, *, usina_id=1, **campos) -> dict:
    """Uma linha do livro com todas as colunas do `livro.CAB`: `registrado_em` em UTC, como o `novo_evento` grava, e as
    colunas que o teste não passa vazias."""
    d = _utc(quando)
    linha = {c: "" for c in livro.CAB}
    linha.update(id=uuid.uuid4().hex[:12], registrado_em=d.strftime("%Y-%m-%dT%H:%M:%SZ"),
                 data_id=int(d.astimezone(BRT).strftime("%Y%m%d")), caso_id=livro.caso_id_da_usina(usina_id),
                 usina_id=usina_id, evento=evento, origem="migracao" if evento == "migracao" else "pessoa")
    linha.update(campos)
    return linha


def liga(o) -> tuple:
    """A ligação falsa (o `Ligador.usina` do retrato): "Alfa" → usina 1, "Beta" → usina 2, o resto não liga."""
    if "Alfa" in o["usina"]:
        return 1, "teste"
    if "Beta" in o["usina"]:
        return 2, "teste"
    return None, None


# uma usina qualquer (a 9) com o seu `migracao`, para haver virada: 04/12 00:00 em Brasília
VIRADA = ev("migracao", "2026-12-04T03:00:00Z", usina_id=9, estado_para="res", data_id_conclusao=20261101)
