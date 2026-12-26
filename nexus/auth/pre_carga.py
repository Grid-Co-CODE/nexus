"""Pré-carga das telas de quem tem setor (Levi, 12/10/2026: "para esses que tem setores, exceto sem setores e
administradores - assim que entrar já pré carrega tudo o que está disponível para aquela pessoa, pode fazer por partes
mas é interessante que fique cada vez mais leve da pessoa abrir uma informação e analisar!").

Medido em 12/10/2026 num processo novo (as 85 telas abertas duas vezes, o Fracttal bloqueado): no 1º clique, Visão do
responsável 10,8 s, Clima e risco 9,8 s, Confiabilidade 3,0 s, Rondas 2,6 s, Governança 2,4 s e Gestão PCM 1,0 s; no 2º,
todas abaixo de 0,1 s. O peso é encher as cópias do servidor (o banco, o INPE, o INMET, a NASA), e as cópias são de
todos: a tela aquecida para uma pessoa fica quente para quem vier depois.

- **Quando:** o portão (`setor_telas.portao`) chama `lembrar` a cada pedido de quem tem setor e não é administrador; no
  máximo uma vez por minuto para o mesmo conjunto de telas, as que não foram aquecidas nos últimos REAQUECER_S vão para a
  fila. O 1º pedido depois do login dispara a volta inteira, começando pela 1ª tela de cada torre (onde o cartão do
  Início leva) e seguindo na ordem do menu. Enquanto alguém do setor estiver usando, a volta se repete a cada
  REAQUECER_S (2 min): a cópia que venceu é refeita por trás em até 2 min, e não no clique. Com 4 min não bastava: a
  cópia de 5 min revista aos 4 ainda está boa, vence aos 5 e só seria refeita aos 8, no clique de alguém.
- **Como:** um trabalhador só (uma thread) abre cada tela por dentro (o `test_client` do próprio app, com uma sessão
  interna de administrador sem login do Fracttal, que não sai do processo), uma por vez e com PAUSA_S entre elas: é por
  partes, e o servidor segue livre para as pessoas. A tela aberta assim enche as mesmas cópias que a visita encheria (as
  do Campo seguem renovadas pelo `visao.manter_quente` enquanto forem usadas).
- **Fora:** as telas que leem o Fracttal ao abrir (FORA: a cota de 200 pedidos por minuto é da empresa inteira e o App de
  Campo vive dela), o OS Creator (a torre OS lê o Fracttal com o login da pessoa) e as telas da plataforma na moldura (o
  peso delas é da plataforma, que tem a própria pré-carga). Uma tela fora da FORA que leia o Fracttal durante a
  pré-carga é anotada (`campo.fracttal.marcar_pre_carga`), sai da pré-carga até o Nexus reiniciar, e o log pede para
  pô-la na FORA. E a SEM_PRE_CARGA: a tela cuja abertura grava um fato (o Mapa de equipe, que registra cada abertura
  na trilha da LGPD, 08/11/2026).
- `NEXUS_PRE_CARGA=0` desliga numa máquina. Nos testes, só liga quando o teste pede, e roda na hora (sem thread).
"""
import logging
import threading
import time
from collections import deque

from flask import current_app

from ..casca import subida
from ..casca.teto_os import segredo_da_pre_carga

log = logging.getLogger(__name__)

REAQUECER_S = 120
LEMBRAR_S = 60
PAUSA_S = 0.3
# as telas que leem o Fracttal ao abrir: medido em 12/10/2026 abrindo as 85 telas com o Fracttal bloqueado, só estas
# tentaram. Tela nova que lê o Fracttal ao abrir entra aqui (nexus/torres/CLAUDE.md).
# o Quadro da equipe da Performance (04/11/2026) lê o Fracttal ao abrir sem cópia, como o da Engenharia
# As ETMs (24/11/2026, vieram da Engenharia para a Performance) leem o Fracttal e, abertas, ficam 2 h relendo por trás
# (`etm.marcar_uso`): a pré-carga de cada setor as deixaria relendo sem ninguém olhar; a cópia em disco já as abre rápido
FORA = frozenset({"engenharia/mesa", "engenharia/confiabilidade", "engenharia/equipe", "campo/aprovacao",
                  "performance/equipe", "performance/etm"})
# as telas que a pré-carga nunca abre por OUTRO motivo que não o Fracttal: abrir a tela já é um fato que fica gravado. O
# Mapa de equipe (08/11/2026) põe cada abertura na trilha da LGPD (quem abriu a posição de quem): aquecido aqui, com a
# sessão interna de administrador, ele subiria o serviço e gravaria um "abriu_mapa" que ninguém abriu, a cada volta e a
# cada boot (`aquecer_ao_subir`). Tela nova cuja abertura grava alguma coisa entra aqui.
# A Recoleta pelas fontes (17/11/2026) é só o endereço da permissão: leva à Coletas (302), que a pré-carga já abre. A
# Validação de dados (09/12/2026) é só a porta do item do menu: leva à 1ª aba (a Coletas ou as ETMs), que ela já abre.
SEM_PRE_CARGA = frozenset({"campo/equipe", "performance/coletas/recoleta", "performance/validacao"})
CABECALHO = "X-Nexus-Pre-Carga"
# o prontuário da usina (16/11/2026, Levi: "Eu tô achando as usinas meio demoradas para abrir na primeira vez"): não é uma
# tela do menu, e as cópias dele (as de todas as usinas: o mês a mês, o COS, as tarefas, a Visão do responsável, as PT)
# só enchiam no 1º clique numa usina. Medido no PC em 16/11: a 1ª usina 51,9 s, as seguintes 0,1 s. Junto com a lista do
# Comando › Usinas, a pré-carga abre também o prontuário da 1ª usina da lista: as cópias são de todas as usinas
PRONTUARIO_JUNTO = "campo/usinas"          # a Usinas saiu do Comando para a Usinas 360° em 16/11/2026
# o portfólio da Visão gerencial (12/12/2026, Levi: "A parte de ler portfólio eu acho que está demorando muito"): a página
# é só a casca, e a conta do portfólio (23 s fria no PC) só rodava no 1º dados.json de alguém. Junto com a página, a
# pré-carga faz a conta (`?aquecer=1`): depois de cada deploy o Início do administrador e a tela já acham a cópia pronta
PORTFOLIO_JUNTO = "comando/visao-gerencial"


def ligada(cfg) -> bool:
    v = cfg.get("NEXUS_PRE_CARGA")
    if v is None:
        return not cfg.get("TESTING")
    return str(v).strip().lower() not in ("", "0", "false", "nao", "não", "desligado")


def _estado(app) -> dict:
    e = app.extensions.get("nexus_pre_carga")
    if e is None:
        e = app.extensions.setdefault("nexus_pre_carga", {
            "trava": threading.Lock(), "fila": deque(), "na_fila": set(), "aquecida_em": {}, "ultimo": {},
            "lembrado_em": {}, "fracttal": set(), "trabalhando": False, "ultima_volta": None, "aqueciveis": None})
    return e


def aqueciveis(app) -> list[str]:
    """As telas que a pré-carga abre, na ordem do menu: todas menos a FORA, a SEM_PRE_CARGA, a torre OS, as do
    técnico e as molduras da plataforma."""
    e = _estado(app)
    if e["aqueciveis"] is None:
        from ..performance import porta
        torres = sorted(app.extensions["nexus_torres"], key=lambda t: t.ordem)
        fora = FORA | SEM_PRE_CARGA | {f"{m.torre}/{m.tela}" for t in torres for m in porta.da_torre(t.id)}
        # a visão do técnico (25/12/2026) é de quem entrou: com a sessão interna de administrador ela só volta ao Início
        e["aqueciveis"] = [f"{t.id}/{s.id}" for t in torres if t.id != "os" for s in t.telas
                           if f"{t.id}/{s.id}" not in fora and not s.do_tecnico]
    return e["aqueciveis"]


def lembrar(telas) -> None:
    """Quem tem setor pediu algo: as telas dele que esfriaram vão para a fila (na ordem do menu)."""
    app = current_app._get_current_object()
    if not ligada(app.config) or not telas:
        return
    e = _estado(app)
    chave = frozenset(telas)
    agora = time.time()
    with e["trava"]:
        if agora - e["lembrado_em"].get(chave, 0.0) < LEMBRAR_S:
            return
        e["lembrado_em"][chave] = agora
        novas = [t for t in aqueciveis(app) if t in chave and t not in e["fracttal"] and t not in e["na_fila"]
                 and agora - e["aquecida_em"].get(t, 0.0) >= REAQUECER_S]
        # a 1ª tela de cada torre primeiro (o cartão do Início leva a ela), depois o resto na ordem do menu
        torres_vistas, primeiras, resto = set(), [], []
        for t in novas:
            torre = t.split("/", 1)[0]
            (resto if torre in torres_vistas else primeiras).append(t)
            torres_vistas.add(torre)
        e["fila"].extend(primeiras + resto)
        e["na_fila"].update(novas)
        acordar = bool(novas) and not e["trabalhando"]
        if acordar:
            e["trabalhando"] = True
    if not acordar:
        return
    if app.config.get("TESTING"):
        _trabalhar(app)
    else:
        threading.Thread(target=_trabalhar, args=(app,), daemon=True, name="nexus-pre-carga").start()


def aquecer_ao_subir(app, espera_s: int = 300) -> None:
    """Uma volta inteira da pré-carga depois do boot, para todo mundo (13/10/2026, Levi: "o link do servidor demorou
    muito para carregar"): cada deploy reinicia o Nexus e esfria todas as cópias, e no servidor recém-subido a 1ª janela
    da Meta levou 27 s. A volta é a de sempre (uma tela por vez, com pausa, por trás); depois, quem tem setor segue
    mantendo as dele quentes. Quem chama é o servir.py e o app.py, nunca o create_app (os testes não ligam nada).

    **5 minutos, e não 30 s:** a 1ª volta abre também as telas que pedem leitura ao Fracttal (Rondas, Visão do
    responsável, Engenharia), e as leituras da subida saem espaçadas de propósito (Aprovação 20 s, rondas 90 s, chamados
    120 s, OS de falha 150 s, Quadro 210 s). Aos 30 s a volta juntava todas e a cota da empresa (200/min) estourava: o
    "excesso de pedidos" que trava as fotos das rondas. Aos 5 min elas já rodaram e as telas acham tudo lido. Com
    `NEXUS_CAMPO_AQUECER=0` (a máquina que não lê o Fracttal ao subir) não roda, e `NEXUS_PRE_CARGA=0` desliga junto."""
    if not ligada(app.config) or str(app.config.get("NEXUS_CAMPO_AQUECER", "1")).strip() == "0":
        return

    def rodar():
        time.sleep(espera_s)
        try:
            with app.app_context():
                lembrar(aqueciveis(app))
        except Exception as ex:      # noqa: BLE001 — aquecer nunca derruba o Nexus
            log.warning("Pré-carga ao subir não rodou (%s: %s).", type(ex).__name__, ex)
    threading.Thread(target=rodar, daemon=True, name="nexus-pre-carga-boot").start()


def _biscoito(app) -> str:
    """A sessão interna: administrador, sem login do Fracttal (nenhuma tela lê o Fracttal com o login de alguém),
    assinada com a chave do próprio Nexus. Vai no cabeçalho, e não no pote do cliente, porque no servidor o cookie é
    Secure e o cliente interno fala http."""
    ser = app.session_interface.get_signing_serializer(app)
    valor = ser.dumps({"logado": True, "admin": True, "pre_carga": True})
    return f"{app.config.get('SESSION_COOKIE_NAME') or 'session'}={valor}"


def _trabalhar(app) -> None:
    from ..campo import fracttal as F
    e = _estado(app)
    # sem o pote de cookies: com ele, o cliente troca o cabeçalho Cookie pelo pote (vazio) e a sessão não chega
    cliente = app.test_client(use_cookies=False)
    cabecalhos = {"Cookie": _biscoito(app), CABECALHO: segredo_da_pre_carga(app)}
    volta = {"inicio": time.time(), "telas": 0, "s": 0.0, "mais_lenta": None, "erros": 0}
    while True:
        with e["trava"]:
            if not e["fila"]:
                e["trabalhando"] = False
                if volta["telas"]:
                    volta["fim"] = time.time()
                    e["ultima_volta"] = volta
                    log.info("Pré-carga: %s tela(s) em %.1f s (a mais lenta, %s: %.1f s); %s com erro.", volta["telas"],
                             volta["s"], volta["mais_lenta"][0], volta["mais_lenta"][1], volta["erros"])
                return
            tela = e["fila"].popleft()
            e["na_fila"].discard(tela)
        # depois da subida (16/11/2026): logo depois do boot a pré-carga espera as tarefas de aquecimento assentarem (5 min e
        # a fila de subida vazia, nexus/casca/subida.py). No reinício das 17:47 desse dia ela começou aos 17 s, chamada pelo
        # 1º pedido de quem tem setor, e abriu as telas frias junto com as tarefas do boot. Fora da janela, não espera nada
        subida.esperar_calma()
        t0 = time.time()
        F.marcar_pre_carga(True)
        try:
            r = cliente.get("/t/" + tela, headers=cabecalhos)
            status = r.status_code
            if tela == PRONTUARIO_JUNTO and status == 200:
                _prontuario_junto(cliente, cabecalhos, r.get_data(as_text=True))
            if tela == PORTFOLIO_JUNTO and status == 200:
                _portfolio_junto(cliente, cabecalhos)
        except Exception as ex:  # noqa: BLE001 — a tela que quebra aqui quebraria na visita: o log diz, a fila segue
            status = type(ex).__name__
        finally:
            leu = F.marcar_pre_carga(False)
        dt = time.time() - t0
        with e["trava"]:
            e["aquecida_em"][tela] = time.time()
            e["ultimo"][tela] = (status, round(dt, 2))
            if leu:
                e["fracttal"].add(tela)
        if leu:
            log.warning("Pré-carga: a tela %s leu o Fracttal ao abrir; saiu da pré-carga até o Nexus reiniciar. Ponha "
                        "na FORA de nexus/auth/pre_carga.py.", tela)
        if not isinstance(status, int) or status >= 400:
            volta["erros"] += 1
            log.warning("Pré-carga: a tela %s respondeu %s.", tela, status)
        volta["telas"] += 1
        volta["s"] += dt
        if not volta["mais_lenta"] or dt > volta["mais_lenta"][1]:
            volta["mais_lenta"] = (tela, dt)
        if not app.config.get("TESTING"):
            time.sleep(PAUSA_S)


def _portfolio_junto(cliente, cabecalhos) -> None:
    """Faz a conta do portfólio da Visão gerencial (`PORTFOLIO_JUNTO`): o dados.json com `aquecer=1` espera a conta e
    não devolve o corpo."""
    st = cliente.get("/t/comando/visao-gerencial/dados.json?aquecer=1", headers=cabecalhos).status_code
    if st >= 400:
        log.warning("Pré-carga: o portfólio da Visão gerencial respondeu %s.", st)


def _prontuario_junto(cliente, cabecalhos, html: str) -> None:
    """Abre o prontuário da 1ª usina da lista do Comando › Usinas (`PRONTUARIO_JUNTO`), para as cópias dele ficarem
    quentes. O diagnóstico do dia da IA não roda aqui: quem o pede é o navegador, depois da página."""
    import re
    m = re.search(r'/t/campo/usinas/(\d+)"', html or "")
    if not m:
        return
    st = cliente.get(f"/t/campo/usinas/{m.group(1)}", headers=cabecalhos).status_code
    if st >= 400:
        log.warning("Pré-carga: o prontuário da usina %s respondeu %s.", m.group(1), st)
        return
    # e o dossiê dela (29/11/2026, Levi: "Por que o Next está demorando tanto para montar o dossiê?"): depois de cada
    # deploy a 1ª pergunta à IA montava o dossiê do zero em 48 a 55 s; montado aqui, as fontes que ele lê de todas as
    # usinas (a programação do PCM, os contratos, a Engenharia) já estão prontas quando alguém perguntar
    st = cliente.get(f"/t/campo/usinas/{m.group(1)}/dossie.md?aquecer=1", headers=cabecalhos).status_code
    if st >= 400:
        log.warning("Pré-carga: o dossiê da usina %s respondeu %s.", m.group(1), st)


def resumo(app) -> dict:
    """Para a tela Acessos: ligada, trabalhando agora, a última volta e o que ficou de fora."""
    e = _estado(app)
    with e["trava"]:
        v = dict(e["ultima_volta"]) if e["ultima_volta"] else None
        return {"ligada": ligada(app.config), "trabalhando": e["trabalhando"], "na_fila": len(e["fila"]), "volta": v,
                "fracttal": sorted(e["fracttal"]), "aqueciveis": len(aqueciveis(app))}
