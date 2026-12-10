"""A OS pausada pelo técnico, com o motivo do App (10/12/2026). um supervisor, com a tela de Pausadas do técnico
ao lado do card da OS no Nexus: "to com essa OS pausada pelo operador, mas na visão do supervisor consta como em execução
[...] assim como outras OS". O Nexus contava a OS só com tarefas pausadas como "em execução", e o porquê da pausa morava só
no App (o Fracttal não guarda a nota da pausa). O App (v415) publica `pausas_app_campo · Pausadas`, com o motivo cifrado.

- `pausas_app`: o contrato da cifra com o App (a mesma conta, escrita aqui à parte), a tarefa que não abre com o dado de
  outra, a pausa mais antiga com motivo como a da OS, e o livro sem motivo;
- `manutencao`: a OS com tarefa pausada e nenhuma em progresso é PAUSADA (não em execução), com o motivo; a marca do PCM
  continua nas Paradas; as quatro situações somam as abertas;
- as telas: a Visão do responsável (linha e bloco), o prontuário (barra e grupo), a Minha equipe, o painel do responsável
  e o card da OS (o aviso, só com a pausa).
OS, códigos, pessoas e motivos de mentira: o repositório é público."""
import base64
import os
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from nexus.campo import manutencao as M
from nexus.campo import pausas_app as PA
from nexus.dados import fatos as D

CHAVE = "chave-hmac-de-teste"
HOJE = date(2026, 12, 10)
BRT = timezone(timedelta(hours=-3))
FUSIVEL = D.tarefa_chave("troca de fusivel")


def _cifra_do_app(id_tarefa, motivo, chave=CHAVE, info=b"nexus-app-campo/motivo-pausa/v1"):
    """O que o App faz (`_nx_pausa_cifrar` da v415), escrito à parte: HKDF-SHA256 da NEXUS_PESSOA_HMAC, AES-256-GCM com o
    dado associado da tarefa, "cf1:" + base64url sem "="."""
    a = AESGCM(HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=info).derive(chave.encode("utf-8")))
    nonce = os.urandom(12)
    ct = a.encrypt(nonce, motivo.encode("utf-8"), f"campo/pausa/{id_tarefa}".encode("utf-8"))
    return "cf1:" + base64.urlsafe_b64encode(nonce + ct).decode("ascii").rstrip("=")


def _linha(tid, os_, desde=None, motivo=None, origem="app", codigo="TST-UFV100-INVR1", categoria="aguardando",
           gerado="2026-12-10T15:25:00.000Z", cifra=None):
    return {"ID da tarefa": str(tid), "OS": str(os_), "Código": codigo, "Tarefa": "Troca da câmera",
            "Usina": "Usina Fictícia", "Pausada em": desde, "Categoria": categoria if motivo else None,
            "Motivo (cifrado)": cifra if cifra is not None else (_cifra_do_app(tid, motivo) if motivo else None),
            "Pessoa (HMAC)": "abc123", "Origem": origem, "Gerado em": gerado}


def _t(tid, os_, usina=1, prog=20261001, estado="nao_iniciada", status="em_processo", codigo="TST-UFV100-INVR1"):
    return {"fracttal_tarefa_id": tid, "os": os_, "fracttal_os_id": 50000 + int(os_), "tarefa_chave": FUSIVEL,
            "codigo_ativo": codigo, "usina_id": usina, "data_id_programada": prog, "data_id_fim": None,
            "tipo_tarefa": "corretiva", "status_os": status, "estado_tarefa": estado, "do_backoffice": 0}


# ═══ o livro do App ═══

def test_o_motivo_abre_pelo_contrato_do_app():
    pausas = PA.por_os([_linha(11, 900, "2026-10-09T20:02:24.562Z", "Aguardando chegada de peças · suporte errado")],
                       CHAVE)
    t = pausas[900][0]
    assert t["motivo"] == "Aguardando chegada de peças · suporte errado"
    assert t["desde"] == datetime(2026, 10, 9, 17, 2, 24, 562000, tzinfo=BRT)       # UTC → Brasília
    assert (t["origem"], t["categoria"], t["codigo"]) == ("app", "aguardando", "TST-UFV100-INVR1")


def test_o_motivo_de_uma_tarefa_nao_abre_em_outra_nem_sem_a_chave():
    outra = _cifra_do_app(12, "Aguardando peça")                       # cifrado para a tarefa 12, posto na 11
    assert PA.por_os([_linha(11, 900, motivo="x", cifra=outra)], CHAVE)[900][0]["motivo"] == ""
    assert PA.por_os([_linha(11, 900, motivo="Aguardando peça")], "")[900][0]["motivo"] == ""
    assert PA.por_os([_linha(11, 900, motivo="Aguardando peça")], "outra-chave")[900][0]["motivo"] == ""
    rec = _cifra_do_app(11, "Aguardando peça", info=b"nexus-app-campo/motivo-recontagem/v1")
    assert PA.por_os([_linha(11, 900, motivo="x", cifra=rec)], CHAVE)[900][0]["motivo"] == ""


def test_a_pausa_da_os_e_a_mais_antiga_com_motivo():
    """O App mostra primeiro a pausa mais antiga (aba Pausadas do técnico); a OS de 7 tarefas pausadas diz a dela."""
    lst = PA.por_os([_linha(21, 901, "2026-11-10T12:27:36Z", "Aguardando equipe · segunda"),
                     _linha(22, 901, "2026-11-10T11:26:42Z", "Aguardando equipe · primeira"),
                     _linha(23, 901, None, None, origem="fracttal"),
                     _linha(21, 901, "2026-11-10T12:27:36Z", "repetida")], CHAVE)[901]
    assert [t["id"] for t in lst] == ["22", "21", "23"]                 # a repetida entra uma vez; sem data por último
    r = PA.resumo(lst)
    assert (r["motivo"], r["tarefas"], r["pelo_app"]) == ("Aguardando equipe · primeira", 3, True)
    assert r["desde"] == datetime(2026, 11, 10, 8, 26, 42, tzinfo=BRT)
    assert r["conferido"] == datetime(2026, 12, 10, 12, 25, tzinfo=BRT)


def test_a_pausa_sem_motivo_no_app_diz_isso():
    r = PA.resumo(PA.por_os([_linha(31, 902, origem="fracttal")], CHAVE)[902])
    assert (r["motivo"], r["desde"], r["pelo_app"]) == (PA.SEM_MOTIVO, None, False)
    assert PA.resumo(None)["motivo"] == PA.SEM_MOTIVO                   # a OS pausada que o livro ainda não tem


def test_a_origem_diz_quem_pausou():
    """v416 do App (10/12/2026, Levi: "se está pausada pelo técnico, tem que pausar também no Fracttal"): o motivo vem do
    registro da pausa NO FRACTTAL. Origem app (o técnico no App), auto (a pausa automática do App) ou fracttal (o
    Fracttal web, o OS Creator Web); o título do aviso diz quem. Origem que não se conhece vale como fracttal."""
    lst = PA.por_os([_linha(41, 903, "2026-12-08T20:30:00.000Z", "Pausa automática — 6h sem registro", origem="auto"),
                     _linha(42, 904, "2026-10-03T04:13:15.522Z", "clima chuva", origem="fracttal"),
                     _linha(43, 905, "2026-10-09T20:02:24.470Z", "Aguardando peça", origem="app"),
                     _linha(44, 906, "2026-10-09T20:02:24.470Z", "x", origem="??")], CHAVE)
    assert [lst[o][0]["origem"] for o in (903, 904, 905, 906)] == ["auto", "fracttal", "app", "fracttal"]
    assert [PA.resumo(lst[o])["por"] for o in (903, 904, 905)] == ["automaticamente pelo App", "no Fracttal",
                                                                    "pelo técnico"]
    assert [PA.resumo(lst[o])["pelo_app"] for o in (903, 904, 905)] == [False, False, True]
    assert PA.resumo(lst[904])["motivo"] == "clima chuva"                  # pausada fora do App, com o motivo de lá
    assert PA.SEM_MOTIVO == "pausada sem motivo registrado"


# ═══ a conta da Visão ═══

def _usina(tarefas, pausas=None, marcas=()):
    return M.tarefas_por_usina(tarefas, list(marcas), set(), HOJE, pausas)[1]


def test_a_os_so_com_tarefa_pausada_e_pausada_e_nao_em_execucao():
    """A 15919 (uma tarefa, pausada) e a 18307 (41 feitas, 7 pausadas, 1 não iniciada) eram "em execução"."""
    pausas = PA.por_os([_linha(1, 700, "2026-10-09T20:02:24Z", "Aguardando chegada de peças")], CHAVE)
    r = _usina([_t(1, 700, estado="pausada"),
                _t(2, 701, estado="finalizada"), _t(3, 701, estado="pausada"), _t(4, 701),
                _t(5, 702, estado="pausada"), _t(6, 702, estado="em_progresso"),     # alguém trabalhando: em execução
                _t(7, 703, estado="finalizada"), _t(8, 703)],                         # feita e não iniciada: em execução
               pausas)
    assert (r["os_abertas"], r["pausadas_os"], r["em_execucao"], r["nao_iniciadas"]) == (4, 2, 2, 0)
    assert r["nao_iniciadas"] + r["em_execucao"] + r["pausadas_os"] + r["em_verificacao"] == r["os_abertas"]
    assert [x["os"] for x in r["os_em_execucao"]] == [702, 703]
    assert [x["os"] for x in r["os_pausadas"]] == [700, 701]               # a mais antiga primeiro; sem data por último
    p = r["os_pausadas"][0]
    assert (p["motivo"], p["wid"]) == ("Aguardando chegada de peças", 50700)
    assert p["desde"].date() == date(2026, 10, 9)
    assert r["os_pausadas"][1]["motivo"] == PA.SEM_MOTIVO                  # a 701 não está no livro do App


def test_sem_o_livro_a_os_pausada_segue_pausada():
    r = _usina([_t(1, 700, estado="pausada")], None)
    assert (r["pausadas_os"], r["em_execucao"], r["os_pausadas"][0]["motivo"]) == (1, 0, PA.SEM_MOTIVO)


def test_a_tarefa_pausada_com_motivo_do_pcm_continua_nas_paradas():
    marca = {"os": "700", "codigo": "TST-UFV100-INVR1", "tarefa": "troca de fusivel", "usina": "Usina Fictícia",
             "motivo": "Aguardando material", "tira": True, "origem_motivo": "nexus", "desde": "2026-12-01T13:00:00Z",
             "quem_motivo": "Fulana Fictícia"}
    marcas = M.marcas_paradas({"m0": marca}, lambda m: 1)
    r = _usina([_t(1, 700, estado="pausada")], None, marcas)
    assert (r["paradas"], r["pausadas_os"], r["os_abertas"]) == (1, 0, 0)


# ═══ as telas ═══

def _man():
    pausas = PA.por_os([_linha(1, 700, "2026-10-09T20:02:24Z", "Aguardando chegada de peças · o suporte não serve")],
                       CHAVE)
    return M.tarefas_por_usina([_t(1, 700, estado="pausada"), _t(2, 702, estado="em_progresso")], [], set(), HOJE,
                               pausas)[1]


def test_o_prontuario_mostra_a_pausada_com_o_motivo_e_na_barra():
    from nexus.comando import prontuario as P
    gr = {g["chave"]: g for g in P.os_grupos(_man())}
    assert gr["pausadas_tecnico"]["rot"] == "Pausadas pelo técnico" and gr["pausadas_tecnico"]["tom"] == "alerta"
    assert gr["pausadas_tecnico"]["itens"][0]["txt"] == "Aguardando chegada de peças · o suporte não serve · desde 09/10"
    assert [i["os"] for i in gr["execucao"]["itens"]] == [702]           # a pausada saiu de "Em execução"
    assert ("pausadas_os", "pausadas pelo técnico", "pa") in P._ESTADOS_OS
    css = (Path(P.__file__).resolve().parents[1] / "static" / "comando.css").read_text(encoding="utf-8")
    assert ".pu-pilha-p--pa{" in css


def test_a_visao_do_responsavel_tem_a_linha_e_o_bloco():
    from nexus.campo import responsaveis as R
    src = Path(R.__file__).read_text(encoding="utf-8")
    assert '"pausada pelo técnico" if m.get("pausadas_os") == 1' in src
    assert '"rot": "Pausadas pelo técnico"' in src
    assert "PA.por_os(visao._livro(PA.LIVRO, PA.ABA), cfg.get(\"NEXUS_PESSOA_HMAC\"))" in src


def test_a_minha_equipe_lista_a_pausada_fora_do_quadro():
    from nexus.campo import minha_equipe as ME
    us = [{"usina_id": 1, "usina": "Usina Fictícia", "manutencao": _man()}]
    lst = ME.pausadas([], us, HOJE)
    assert [(x["os"], x["motivo"], x["dias"], x["origem"]) for x in lst] == [
        ("700", "Aguardando chegada de peças · o suporte não serve", 62, "pausa_app")]
    assert lst[0]["tarefa"] == "Troca da câmera"
    # a marca do PCM na mesma OS vence (o motivo e o "Voltar para a programação" são dela)
    us[0]["manutencao"]["todas_paradas"] = [{"os": 700, "motivo": "Aguardando material", "desde": date(2026, 12, 1),
                                             "quem": "Fulana Fictícia", "item": "i1"}]
    x = ME.pausadas([], us, HOJE)[0]
    assert (x["motivo"], x["origem"], x["itens"]) == ("Aguardando material · por Fulana Fictícia", "parada", ["i1"])


def test_o_painel_do_responsavel_conta_a_pausada_uma_vez():
    from nexus.campo import painel_responsavel as PR
    us = [{"usina_id": 1, "usina": "Usina Fictícia", "manutencao": _man()}]
    r = PR.pendencias_os(us, HOJE)
    # a tarefa programada há mais de 10 dias também é atrasada pela régua do PCM (a OS com as duas entra nas duas)
    itens = [i for i in r["grupos"][0]["itens"] if i["situacao"] == "Pausada"]
    assert [(i["os"], i["dias"]) for i in itens] == [(700, 62)]
    assert itens[0]["motivo"].endswith("· pelo técnico") and r["pausadas"] == 1


def test_o_card_da_os_diz_que_esta_pausada():
    """O aviso no card (o que o supervisor abriu), só com a pausa; o template continua lendo sem ela."""
    from jinja2 import Environment
    web = Path(M.__file__).resolve().parents[1] / "torres" / "oscreator" / "os_creator" / "os_web"
    html = (web / "templates" / "os_detalhe_conteudo.html").read_text(encoding="utf-8")
    Environment().parse(html)                                            # o template inteiro segue válido
    bloco = re.search(r"\{% if pausa is defined and pausa %\}.*?</div>\{% endif %\}", html, re.S)
    assert bloco, "o aviso da pausa sumiu do card"
    t = Environment().from_string(bloco.group(0))
    r = {**PA.resumo(PA.por_os([_linha(1, 700, "2026-10-09T20:02:24Z", "Aguardando chegada de peças"),
                                _linha(2, 700, None, None, origem="fracttal")], CHAVE)[700])}
    out = t.render(pausa=r)
    assert "Pausada pelo técnico desde 09/10/2026 17:02" in out and "Aguardando chegada de peças" in out
    auto = PA.resumo(PA.por_os([_linha(5, 701, "2026-12-08T20:30:00Z", "Pausa automática", origem="auto")], CHAVE)[701])
    assert "Pausada automaticamente pelo App desde 08/12/2026 17:30" in t.render(pausa=auto)
    assert "2 tarefas pausadas nesta OS" in out and "conferido no App às 12:25" in out
    assert t.render(pausa=None).strip() == "" and t.render().strip() == ""
    rotas = (web / "rotas.py").read_text(encoding="utf-8")
    assert "pausa_da_os.da_os(det.get(\"folio\"))" in rotas and "pausa=pausa)" in rotas


def test_o_card_le_o_livro_uma_vez_e_sem_ele_segue(monkeypatch):
    import sys
    from nexus.torres.oscreator import ponte
    if ponte.RAIZ_CLONE not in sys.path:
        sys.path.append(ponte.RAIZ_CLONE)
    from os_web import pausa_da_os as PD
    PD.esquecer()
    lidas = []
    pausas = PA.por_os([_linha(1, 700, "2026-10-09T20:02:24Z", "Aguardando peça")], CHAVE)
    monkeypatch.setattr(PD, "_ler", lambda: (lidas.append(1), pausas)[1])
    assert PD.da_os("700")["motivo"] == "Aguardando peça" and PD.da_os(700.0)["tarefas"] == 1
    assert PD.da_os("701") is None and PD.da_os("") is None and len(lidas) == 1
    PD.esquecer()

    def falha():
        raise RuntimeError("banco fora")
    monkeypatch.setattr(PD, "_ler", falha)
    assert PD.da_os("700") is None                                       # sem o livro, o card é o de sempre
    PD.esquecer()


def test_o_livro_esta_no_catalogo():
    from nexus.dados import catalogo
    f = next((f for f in catalogo.FATOS if f.id == "pausa_tarefa_app"), None) if hasattr(catalogo, "FATOS") else None
    src = Path(catalogo.__file__).read_text(encoding="utf-8")
    assert f is not None or 'Fato("pausa_tarefa_app"' in src
    assert '"pausas_app_campo · Pausadas"' in src
