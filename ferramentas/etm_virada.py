"""A virada dos casos de ETM pela linha de comando (o molde é o `carregar_dados.py`: abre o app com o `.env` do
servidor). Imprime só contagens. A regra: seção 9 de docs/superpowers/specs/2026-12-03-performance-etm-casos-design.md.

    python ferramentas/etm_virada.py --ensaio <saida.xlsx>   relê o Fracttal (as OS de ETM e as filhas das abertas),
                                                             planeja e grava a planilha do ensaio; NADA vai ao banco
    python ferramentas/etm_virada.py --gravar                planeja de novo, com o Fracttal relido agora, e grava a
                                                             virada no livro `nexus_etm_casos` (uma vez só)

PARADA OBRIGATÓRIA: o ensaio vai ao Levi, com a planilha anexada, e o `--gravar` só roda com o OK dele (é dado novo no
banco, e o livro é para sempre: regra 10 do `nexus/dados/CLAUDE.md`). A 2ª virada é recusada pelo próprio `gravar`, e o
ensaio já avisa na 1ª linha ("A virada já rodou em DD/MM; o --gravar vai recusar").

Conferir antes e depois de gravar (regra do projeto): depois de gravar, o `--gravar` relê o livro, dobra pelo
`casos.montar` com as mesmas cópias e compara usina a usina com o plano; cada divergência sai numa linha, e a ferramenta
termina com erro (código 1).

A virada leva a hora da FOTO do Fracttal (tomada antes de reler), não a da escrita: a OS criada ou concluída entre a
foto e a escrita dobra depois da migração, em vez de cair no ciclo 0 para sempre (I1/R26 da revisão final, 04/12/2026).

O `--gravar` não grava com aviso: a filha que não veio (o Fracttal recusou) faria um Em tratamento virar Aberto, e os
setores que não vieram mudam quais OS a cópia de ETM tem. O plano errado ficaria para sempre no livro; o ensaio mostra o
aviso, e roda-se de novo.

O Fracttal (cota de 200 pedidos por minuto para a empresa toda): ~15 páginas das OS de ETM e um pedido por OS aberta que
liga a uma usina (as filhas). O porteiro é ligado neste processo e a leitura vai declarada de fundo
(`fundo:nexus-etm-virada`): no máximo 90 por minuto daqui, como os laços do servidor.
"""
import argparse
import json
import sys
import time
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

FUNDO = "fundo:nexus-etm-virada"

# 04/12/2026, a 1ª virada de verdade (08:23 e 08:26): nas duas, uma OS pai em 79 voltou 429 do Fracttal ao pedir as
# filhas, logo depois da leitura das OS de ETM (a cota de 200 pedidos/min é da empresa inteira e, de manhã, o App de
# Campo usa a mesma); relida sozinha, veio na hora. Era a 70ª de 79: o 429 vem no fim da rajada, e reler as 79 de novo
# (a 3ª tentativa, às 08:32) encheu a cota outra vez. A ferramenta espera e relê SÓ as que falharam antes de desistir; se
# ainda faltar alguma, o aviso fica e o --gravar recusa, como antes (a filha que não veio faria Em tratamento virar Aberto).
FILHAS_TENTATIVAS = 3
FILHAS_ESPERA_S = 60
_esperar = time.sleep           # trocado nos testes, para a suíte não esperar de verdade


def preparar(app) -> dict:
    """`{"plano", "nome_da_usina", "usina_da_os", "avisos", "ja_rodou", "t0"}` com o Fracttal relido agora. Levanta
    `RuntimeError` quando falta uma fonte inteira (as OS de ETM, o livro das marcações, o cadastro): sem ela o plano
    mentiria. `t0` (com fuso, UTC) é a hora da foto do Fracttal, tomada ANTES de reler: é ela que a virada grava
    (I1/R26 da revisão final, 04/12/2026; ver `virada.gravar`)."""
    from datetime import datetime, timezone

    from nexus.casca import fracttal_conta
    from nexus.performance.etm import filhas, leitura, livro, marcas, retrato, virada
    from nexus.performance.etm.casos import CANCELADA, CONCLUIDA, _inteiro

    t0 = time.time()
    # direto no `_reler`, e não no `pedir_releitura`: com a cópia do disco, ele leria por trás e o plano sairia da velha
    fracttal_conta.de_fundo(FUNDO, leitura._reler)(app)
    d = leitura.dados()
    if d["erro"] or not d["lido"] or d["lido"] < t0:
        raise RuntimeError(f"a leitura das OS de ETM no Fracttal falhou: {d['erro'] or 'sem leitura nova'}")
    lm = marcas.ler(forcar=True)
    if not lm.get("lido_em"):
        raise RuntimeError(f"o livro das marcações não respondeu: {lm.get('erro')}")
    try:
        b = retrato._base()
    except Exception as e:      # noqa: BLE001 — sem o cadastro nenhuma OS liga: não há plano
        raise RuntimeError(f"o cadastro do Nexus não respondeu: {type(e).__name__}: {str(e)[:160]}") from e
    ligacao: dict = {}

    def usina_da_os(o: dict) -> tuple:
        # a mesma regra e o mesmo ligador do retrato (`retrato.retrato`), uma vez por par usina × código
        chave = (str(o.get("usina") or ""), str(o.get("codigo") or ""))
        if chave not in ligacao:
            ligacao[chave] = b.lig.usina(chave[0], chave[1])
        return ligacao[chave]

    def nome_da_usina(uid) -> str:
        try:
            return b.onde(uid).get("usina") or f"Usina {uid}"
        except Exception:       # noqa: BLE001 — a usina que o cadastro não descreve sai pelo número
            return f"Usina {uid}"

    avisos = []
    lv = livro.ler(forcar=True)
    if not lv.get("lido_em") or lv.get("erro"):
        avisos.append(f"o livro dos casos não respondeu ({lv.get('erro')}): não dá para saber se a virada já rodou")
    ja = virada.ja_rodou(lv.get("eventos") or [])
    if d.get("erro_setores"):
        avisos.append(f"os setores não vieram ({d['erro_setores']}): a cópia de ETM pode ter OS a menos")
    abertas = [o for o in d["os"] if str(o.get("status") or "") not in (CONCLUIDA, CANCELADA)
               and _inteiro(usina_da_os(o)[0]) is not None]
    sem_wid = [str(o.get("os")) for o in abertas if not _inteiro(o.get("wid"))]
    if sem_wid:
        avisos.append(f"OS aberta sem o id do Fracttal (as filhas não se leem): {', '.join(sem_wid)}")
    pais = [{"wid": _inteiro(o.get("wid")), "os": str(o.get("os")), "status": o.get("status") or ""}
            for o in abertas if _inteiro(o.get("wid"))]
    fd = fracttal_conta.de_fundo(FUNDO, filhas.reler)(pais, [], True)
    for _ in range(FILHAS_TENTATIVAS - 1):
        de_novo = [p for p in pais if str(p["wid"]) in set(fd.get("falhas") or [])]
        if not fd.get("erro") or not de_novo:
            break
        _esperar(FILHAS_ESPERA_S)
        fd = fracttal_conta.de_fundo(FUNDO, filhas.reler)(de_novo, [], True)
    if fd.get("erro"):
        avisos.append(f"filhas: {fd['erro']}")
    plano = virada.planejar(d["os"], marcas.estado(lm["eventos"]), fd["filhas"], usina_da_os)
    return {"plano": plano, "nome_da_usina": nome_da_usina, "usina_da_os": usina_da_os, "avisos": avisos,
            "ja_rodou": f"{ja}; o --gravar vai recusar" if ja else "", "t0": datetime.fromtimestamp(t0, timezone.utc)}


def conferir_depois(plano: dict, usina_da_os: Callable, nome_da_usina: Callable[[int], str]) -> list[str]:
    """O livro relido agora (sem a cópia de 60 s), dobrado com as mesmas cópias do Fracttal do plano, contra o plano."""
    from nexus.performance.etm import casos, filhas, leitura, livro, virada
    lv = livro.ler(forcar=True)
    if not lv.get("lido_em") or lv.get("erro"):
        return [f"não consegui reler o livro dos casos depois de gravar ({lv.get('erro')}): confira antes de seguir"]
    fd = filhas.dados()
    feitos, _contas = casos.montar(lv["eventos"], leitura.dados()["os"], fd["filhas"], fd["ligadas"], usina_da_os)
    return virada.conferir(plano, feitos, nome_da_usina)


def rodar(app, *, ensaio: str | None = None, gravar: bool = False) -> dict:
    """O ensaio (a planilha em `ensaio`) e/ou a gravação, conferida depois (`divergencias`). Devolve as contas."""
    from nexus.performance.etm import virada
    with app.app_context():
        p = preparar(app)
        plano, avisos = p["plano"], p["avisos"]
        rel = {"ja_rodou": p["ja_rodou"], "contas": plano["contas"], "casos": len(plano["casos"]),
               "sem_ligacao": len(plano["sem_ligacao"]), "avisos": avisos}
        if ensaio:
            Path(ensaio).write_bytes(virada.planilha(plano, p["nome_da_usina"]))
            rel.update(planilha=str(Path(ensaio).resolve()), ensaio="planejado com o dado real; nada gravado no banco")
        if gravar:
            if avisos:
                raise RuntimeError(f"não gravo a virada com aviso ({'; '.join(avisos)}): rode o --ensaio de novo")
            # a hora da foto do Fracttal, não a da escrita: o que mudou no meio dobra depois da migração (I1/R26)
            rel["gravados"] = virada.gravar(plano, quando=p["t0"])
            rel["divergencias"] = conferir_depois(plano, p["usina_da_os"], p["nome_da_usina"])
    return rel


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    modo = ap.add_mutually_exclusive_group(required=True)
    modo.add_argument("--ensaio", metavar="SAIDA.xlsx", help="planeja com o dado real e grava só a planilha")
    modo.add_argument("--gravar", action="store_true", help="grava a virada no banco (só com o OK do Levi no ensaio)")
    args = ap.parse_args(argv)

    from nexus import create_app
    from nexus.casca import fracttal_conta
    fracttal_conta.ligar()          # o porteiro neste processo (o servidor liga no `servir.py`; aqui, à mão)
    rel = rodar(create_app(), ensaio=args.ensaio, gravar=args.gravar)
    if rel["ja_rodou"]:
        print(rel["ja_rodou"])          # antes de tudo: quem lê o ensaio vê na 1ª linha que o --gravar não vai rodar
    print(json.dumps(rel, ensure_ascii=False, indent=1, default=str))
    for d in rel.get("divergencias") or []:
        print(f"DIVERGE: {d}")
    if rel.get("divergencias"):
        sys.exit(1)


if __name__ == "__main__":
    main()
