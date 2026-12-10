"""Tela Base > Equipamentos das usinas (13/10/2026): a usina do Registro mestre ligada, à mão, às chaves do supervisório
(a "Usina Supervisório"), e os equipamentos dela nas colunas da aba Equipamentos (cabines, inversores, strings,
potência). As regras e o livro do banco moram em `estrutura_usina.py`.

**Sem Fracttal na tela** (Levi, 13/10/2026: "já temos a ligação com o Fractall pelo registro mestre que é o código da UFV,
só precisamos ligar o que aparece no repositório do que vai aparecer lá na plataforma de tempo real, então tem que
funcionar mais como uma tabela que nem era na TEquipamentos do BD_Performance"; ligar ao OS Creator fica para depois).
Saíram o passo do nome do Fracttal e o ativo do Fracttal de cada cabine e inversor; as rotas `/fracttal` e `/ativos` e os
campos `equipamento_id`/`codigo_fracttal` do livro ficam (o que já foi gravado não se perde). O nome do Fracttal da
visão no formato da aba ("Usina Fractall") continua vindo das Ligações, sem passo na tela.

Levi, 13/10/2026: "Não quero que faça as conexões automaticamente, quero poder ver e fazer de forma versátil, pq se só
você fizer vai ficar fácil de entender para você, quando eu for fazer não vou entender nada". Por isso nada liga sozinho:
a tela ordena as opções (as parecidas primeiro, com o porquê escrito) e quem escolhe é a pessoa; o "Trazer da aba"
preenche um rascunho, e só o Salvar grava.

O administrador e, desde 25/11/2026, o setor Performance (`pode_abrir`; a tela virou "Metas e equipamentos"). Os POST são da própria página (`_de_outro_site`, a régua da
moldura e da aba Pessoas e setores (Base → Acessos)); o Salvar da estrutura vai por fetch com JSON e devolve o estado novo (os IDs novos),
sem recarregar (a lista de inversores de uma usina grande passa de 40 linhas: recarregar perdia a rolagem).
"""
import difflib
import json
import logging
import os
import re
import threading
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from urllib.parse import urlencode

from flask import current_app, jsonify, make_response, redirect, render_template, request, session, url_for

from ..dados import fatos as D
from ..dados.livros import GravacaoRecusada
from . import banco as B
from . import estrutura_usina as E
from . import ligacoes as L
from . import conferencia_resolvida as CR
from . import depara_fontes as DF
from .telas import SemCadastro, _quem, servico
from ..dados.conexao import banco as _banco
from ..auth.sessao import email_da_sessao as _meu_email
from ..auth.origem import de_outro_site as _de_outro_site

log = logging.getLogger(__name__)

TITULO = "Equipamentos das usinas"
_BRT = timezone(timedelta(hours=-3))
FILTROS = (("", "Todas"), ("sem_chave", "Sem chave"), ("sem_inversores", "Sem inversores"),
           ("potencia", "kWp não fecha"), ("depara", "De-para pendente"))
SEM_CLIENTE = "-"            # o valor do filtro de cliente para as usinas sem cliente no Registro mestre
_CHAVE_AVISO = "equipamentos_aviso"


def _hora(ts) -> str:
    return datetime.fromtimestamp(ts, _BRT).strftime("%d/%m às %H:%M") if ts else ""


# ── a virada para o Nexus como fonte única (24/11/2026; `estrutura_usina.valer_prontas`) ────────────────────────────
# Levi: "A ideia é usarmos só o do Nexus"; "OK" para a virada das usinas prontas. Não há rotina que rode sozinha quando o
# Nexus sobe, então a conferência roda em fundo ao abrir esta tela (no máximo a cada 10 minutos, uma por vez) e a cada
# Salvar (só a usina salva, na hora). A última rodada fica aqui para o bloco do alto ("vale na Sala pelo Nexus: N de M")
# dizer o que falta em cada usina que segue com a aba.
VIRADA_A_CADA_S = 600
_VIRADA = {"rodando": False, "em": 0.0, "fim": 0.0, "pendentes": {}, "marcadas": 0, "erro": ""}
_VIRADA_TRAVA = threading.Lock()


def _virar(cfg, base, sessao, info, aba_chaves, quem_email=""):
    try:
        r = E.valer_prontas(cfg, base, sessao, info=info, aba_chaves=aba_chaves, quem_email=quem_email)
        _VIRADA.update(pendentes=r["pendentes"], marcadas=len(r["marcadas"]), erro="")
        log.info("Equipamentos: virada para o Nexus: %s usina(s) passaram a valer, %s seguem com a aba.",
                 len(r["marcadas"]), len(r["pendentes"]))
    except Exception as ex:      # noqa: BLE001 — a tela segue; a próxima abertura tenta de novo
        _VIRADA["erro"] = f"{type(ex).__name__}: {str(ex)[:160]}"
        log.error("Equipamentos: a virada para o Nexus falhou (%s).", _VIRADA["erro"])
    finally:
        _VIRADA.update(rodando=False, fim=time.time())


VIRADA_AO_SUBIR_S = 120


def _virar_ao_subir(app) -> None:
    """A conferência de todas as usinas uns 2 minutos depois de o Nexus subir (cada publicação reinicia o processo): a
    virada não depende de alguém abrir a tela. Nos testes, desligada (só com NEXUS_EQUIP_VIRADA)."""
    def rodar():
        time.sleep(VIRADA_AO_SUBIR_S)
        try:
            with app.app_context():
                cfg = app.config
                # conferido na hora de rodar: o teste liga o TESTING depois do create_app
                if not cfg.get("GRIDCO_SQL_TOKEN") or not cfg.get("NEXUS_EQUIP_VIRADA", not cfg.get("TESTING")):
                    return
                from .telas import servico
                srv = servico()
                info = _info_usinas(srv, cfg, _usinas(srv))
                base, sessao = _banco()
                aba = E.aba_equipamentos(base, sessao)
                if aba.get("erro"):
                    log.warning("Equipamentos: a virada ao subir ficou para a abertura da tela (aba: %s).", aba["erro"])
                    return
                try:
                    if _migrar_uma_vez(cfg, base, sessao, info, aba["chaves"]) is not None:
                        aba = E.aba_equipamentos(base, sessao)
                    _juntar_uma_vez(cfg, base, sessao, info)
                except Exception as ex:  # noqa: BLE001 — a virada segue; a migração tenta na próxima subida
                    log.error("Equipamentos: a migração da aba falhou (%s: %s).", type(ex).__name__, ex)
                with _VIRADA_TRAVA:
                    if _VIRADA["rodando"]:
                        return
                    _VIRADA.update(rodando=True, em=time.time())
                _virar(dict(cfg), base, sessao, info, aba["chaves"])
        except Exception as ex:  # noqa: BLE001 — a abertura da tela tenta de novo
            log.error("Equipamentos: a virada ao subir falhou (%s: %s).", type(ex).__name__, ex)
    if os.environ.get("PYTEST_CURRENT_TEST") or not app.config.get("NEXUS_EQUIP_VIRADA", not app.config.get("TESTING")):
        return
    threading.Thread(target=rodar, daemon=True, name="nexus-equipamentos-virada-boot").start()


def _migrar_uma_vez(cfg, base, sessao, info, aba_chaves) -> dict | None:
    """A migração única da aba para o Nexus (`estrutura_usina.migrar_da_aba`, 27/11/2026), antes da virada da subida.
    Roda uma vez por pasta de dados: a marca guarda o que ela fez (a prova), e com ela a migração não roda de novo (o
    Nexus é a fonte; rodando a cada subida, devolveria o que alguém apagou nele)."""
    marca = L.pasta_dados(cfg) / E.MIGRACAO_MARCA
    if marca.exists():
        return None
    r = E.migrar_da_aba(dict(cfg), base, sessao, aba_chaves=aba_chaves, info=info)
    marca.parent.mkdir(parents=True, exist_ok=True)
    marca.write_text(json.dumps({"em": datetime.now(_BRT).isoformat(timespec="seconds"),
                                 **{k: v for k, v in r.items() if k != "visao_linhas"}}, ensure_ascii=False, indent=1),
                     encoding="utf-8")
    log.info("Equipamentos: %s.", r.get("log"))
    return r


SOLTOS_MARCA = "soltos_27_11.json"


def _juntar_uma_vez(cfg, base, sessao, info) -> dict | None:
    """O conserto único da migração (`estrutura_usina.juntar_soltos`, 27/11/2026: a Rio do Peixe com os 20 inversores sem
    chave e os 20 que a migração criou). Uma vez por pasta de dados, com a marca guardando o que fez."""
    marca = L.pasta_dados(cfg) / SOLTOS_MARCA
    if marca.exists():
        return None
    r = E.juntar_soltos(dict(cfg), base, sessao, info=info)
    marca.parent.mkdir(parents=True, exist_ok=True)
    marca.write_text(json.dumps({"em": datetime.now(_BRT).isoformat(timespec="seconds"), "juntados": r["juntados"]},
                                ensure_ascii=False), encoding="utf-8")
    log.info("Equipamentos: %s.", r.get("log"))
    return r


def _virar_em_fundo(cfg, base, sessao, info, aba_chaves, quem_email="") -> None:
    with _VIRADA_TRAVA:
        if _VIRADA["rodando"] or time.time() - _VIRADA["em"] < VIRADA_A_CADA_S:
            return
        _VIRADA.update(rodando=True, em=time.time())
    threading.Thread(target=_virar, args=(dict(cfg), base, sessao, info, aba_chaves, quem_email), daemon=True,
                     name="nexus-equipamentos-virada").start()


def _parecido(a, b) -> float:
    return difflib.SequenceMatcher(None, E.norm(a), E.norm(b)).ratio()


def _usinas(srv) -> list[dict]:
    """As usinas do Registro mestre (as da seção Ligações) com a potência que a conferência usa: a REAL (a instalada, em
    MWp) e, sem ela, a contratual. Medido em 13/10/2026: a aba Equipamentos bate com a real (Araputanga 1: real 3,469 MWp,
    contratual 3,25; a UFV da aba, 3.469,2 kWp), e 68 das 258 usinas ainda não têm a real."""
    real = {}
    for u in srv.registros("usinas"):
        v = u.valor("potencia_real")
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
            real[B._id(u.id)] = float(v)
    out = []
    for x in L._usinas(srv):
        r, c = real.get(x["id"]), x.get("mwp")
        kr, kc = (round(r * 1000, 3) if r else None), (round(c * 1000, 3) if c and c > 0 else None)
        out.append(dict(x, kwp_real=kr, kwp_contratual=kc, kwp=kr or kc,
                        kwp_de="real" if kr else ("contratual" if kc else "")))
    return out


def _info_usinas(srv, cfg, usinas: list | None = None) -> dict:
    """{usina_id: {nome, codigo, cliente, kwp, kwp_de, fracttal}}: o que a visão no formato da aba e o de-para do tempo
    real levam de cada usina, do Registro mestre (o nome, o código, o cliente e a potência da conferência, com a origem
    dela: o de-para grava a linhagem do kWp) e das Ligações (o nome do Fracttal ligado: `_fracttal_da_usina`)."""
    _nomes, fr_da_usina, _dono, _lido = _fracttal(cfg)
    return {u["id"]: {"nome": u["nome"], "codigo": u["codigo"], "cliente": u["cliente"], "kwp": u["kwp"],
                      "kwp_de": u["kwp_de"], "fracttal": _fracttal_da_usina(fr_da_usina.get(u["id"]))}
            for u in (usinas if usinas is not None else _usinas(srv))}


def _fracttal_da_usina(ligados) -> str:
    """O nome do Fracttal que a visão leva: o 1º ligado que é uma Classificação 1 de verdade. O "(sem Classificação 1)
    BWK100" é o que as Ligações escrevem para o ativo SEM Classificação 1 (o código no lugar do nome), e a Brodowski
    (27/11/2026) tinha ele em 1º, com o "Thopen - Brodowski 1 - SP" em 3º: a visão levava o código à Sala, a usina
    saía do índice do Fracttal, e a diferença com a aba a segurava (também a Indaiatuba, a Marabá 100 e a Nobres). Sem
    nenhum de verdade, o 1º (como antes)."""
    ligados = [x.get("chave", "") for x in ligados or [] if x.get("chave")]
    return next((x for x in ligados if not x.startswith("(sem Classificação 1)")), ligados[0] if ligados else "")


def _leituras(forcar: bool = False) -> tuple:
    """(estrutura gravada, aba Equipamentos agrupada, pode gravar?). Banco fora (ou teste sem banco): as duas vazias com o
    erro, e nada se grava sem saber o que já está lá."""
    try:
        base, sessao = _banco()
    except Exception as ex:      # noqa: BLE001
        erro = f"{type(ex).__name__}: {str(ex)[:160]}"
        return ({"supervisorios": [], "cabines": [], "inversores": [], "lido_em": None, "erro": erro},
                {"chaves": {}, "lido_em": None, "erro": erro})
    if forcar:
        E._CACHE.pop("aba", None)
    return E.ler(base, sessao, forcar=forcar), E.aba_equipamentos(base, sessao)


def _fracttal(cfg) -> tuple:
    """(nomes do Fracttal, {usina_id: [{chave, como}]}, {nome: [usina_id]}, lido?) do de_para calculado da seção Ligações
    (`de_para_atual.json`, sem rede)."""
    atual = L.ler(cfg)
    da_usina, dono = defaultdict(list), defaultdict(list)
    for linha in (atual or {}).get("linhas") or []:
        if len(linha) >= 3 and linha[1] == L.FRACTTAL and linha[0]:
            da_usina[linha[0]].append({"chave": linha[2], "como": linha[3] if len(linha) > 3 else ""})
            dono[linha[2]].append(linha[0])
    nomes = [it["chave"] for it in ((atual or {}).get("fontes") or {}).get(L.FRACTTAL, []) if it.get("chave")]
    return nomes, da_usina, dono, atual is not None


def editor_dados(d: dict) -> dict:
    """O estado da usina como o JavaScript da tela edita: a cabine ganha a referência `c<id>` (a nova, `n<...>`), e o
    inversor aponta a cabine por ela e a chave pelo `supervisorio_id`."""
    return {"selo": E.selo(d),
            "chaves": [{"supervisorio_id": s["supervisorio_id"], "chave": s["usina_supervisorio"],
                        "usina_exibicao": s["usina_exibicao"], "principal": s["principal"],
                        "full_om": s["full_om"], "string_box": s["string_box"], "substitui_aba": s["substitui_aba"]}
                       for s in d["supervisorios"]],
            "cabines": [{"id": c["cabine_id"], "k": f"c{c['cabine_id']}", "nome": c["nome"],
                         "potencia_kwp": c["potencia_kwp"], "equipamento_id": c["equipamento_id"],
                         "codigo_fracttal": c["codigo_fracttal"]} for c in d["cabines"]],
            "inversores": [{"id": i["inversor_id"], "nome": i["nome"], "chave": i["supervisorio_id"],
                            "cabine": f"c{i['cabine_id']}" if i["cabine_id"] else None,
                            "equipamento_supervisorio": i["equipamento_supervisorio"], "potencia_kwp": i["potencia_kwp"],
                            "strings_esperadas_qtd": i["strings_esperadas_qtd"], "equipamento_id": i["equipamento_id"],
                            "codigo_fracttal": i["codigo_fracttal"]} for i in d["inversores"]]}


def _painel(u: dict, est: dict, aba: dict, fr_nomes, fr_dono, nome_usina: dict, info: dict) -> dict:
    """O que a usina aberta mostra: os 2 passos (as chaves do supervisório e os equipamentos) e as chaves da aba,
    ordenadas pelo parecido com a usina, sem nada escolhido."""
    d = E.da_usina(est, u["id"])
    # as chaves do supervisório: as da aba Equipamentos, as que têm motivo primeiro (o motivo vai escrito)
    dono_chave = {s["usina_supervisorio"]: s["usina_id"] for s in est["supervisorios"] if not s["excluido"]}
    minhas = {s["usina_supervisorio"] for s in d["supervisorios"]}
    sugeridas, todas = [], []
    for chave, g in aba["chaves"].items():
        if chave in minhas:
            continue
        dono = dono_chave.get(chave)
        porque = []          # sem o "mesmo nome do Fracttal na aba" (13/10/2026: a tela não fala de Fracttal)
        nota = max(_parecido(g["usina"], u["nome"]), _parecido(chave, u["nome"]))
        if nota >= 0.75:
            porque.append("nome parecido")
        item = {"chave": chave, "usina_aba": g["usina"], "fracttal": g["fracttal"], "porque": ", ".join(porque),
                "dono": nome_usina.get(dono, f"usina {dono}") if dono else "", "inversores": len(g["inversores"]),
                "cabines": len(g["cabines"]), "ufv_kwp": g["ufv_kwp"], "nota": nota}
        todas.append(item)
        if porque and not dono:
            sugeridas.append(item)
    sugeridas.sort(key=lambda x: (-x["nota"], E.norm(x["chave"])))
    todas.sort(key=lambda x: E.norm(x["chave"]))
    usa = defaultdict(int)
    for i in d["inversores"]:
        usa[i["supervisorio_id"]] += 1
    chaves = [dict(s, inversores=usa.get(s["supervisorio_id"], 0), na_aba=aba["chaves"].get(s["usina_supervisorio"]))
              for s in d["supervisorios"]]
    ref_aba = {s["usina_supervisorio"]: aba["chaves"][s["usina_supervisorio"]] for s in d["supervisorios"]
               if s["usina_supervisorio"] in aba["chaves"]}
    # a tabela de referência (sem mexer no que está guardado da aba: são os mesmos objetos da cópia de 10 minutos)
    ref_tab = [{"chave": ch, "usina": g["usina"], "fracttal": g["fracttal"], "ufv_kwp": g["ufv_kwp"], "cabines": g["cabines"],
                "inversores": len(g["inversores"]), "strings": sum(i["strings"] or 0 for i in g["inversores"]),
                "sem_strings": sum(1 for i in g["inversores"] if i["strings"] is None), "full_om": g["full_om"]}
               for ch, g in ref_aba.items()]
    return {"usina": u, "sugeridas": sugeridas[:10],
            "todas": todas, "chaves": chaves, "ref_aba": ref_aba, "ref_tab": ref_tab,
            "editor": dict(editor_dados(d), usina_id=u["id"], kwp_usina=u["kwp"], kwp_de=u["kwp_de"], aba=ref_aba,
                           nome_registro=u["nome"],
                           comparacao=E.comparar_usina(d, info.get(u["id"]), aba["chaves"]) if not aba.get("erro") else {},
                           ativos_url=url_for("torre_base.equipamentos_ativos", usina=u["id"]),
                           salvar_url=url_for("torre_base.equipamentos_salvar"),
                           passe_url=url_for("torre_base.equipamentos_fontes_passe"))}


def opcoes_chave(sugeridas: list, todas: list) -> list[dict]:
    """As opções do campo "Ligar uma chave" (08/12/2026, Levi, com o print do <select> nativo: "falei que tudo o que
    tivesse lista fosse digitável [...] aparece todo bugado e nem dá para digitar"): [{rotulo, chave, dono}], as com motivo
    primeiro e depois todas as da aba (A–Z). O rótulo começa pela chave (é por ela que se digita); a já ligada a outra
    usina vem com o dono escrito e o Ligar recusa na página (cadastro-equipamentos.js), como o <select> a desabilitava."""
    out, vistas = [], set()
    for x in sugeridas:
        out.append({"rotulo": f"{x['chave']} · {x['porque']} ({x['inversores']} inv.)", "chave": x["chave"], "dono": ""})
        vistas.add(x["chave"])
    for x in todas:
        if x["chave"] in vistas:
            continue
        aba = f" · {x['usina_aba']}" if x.get("usina_aba") and x["usina_aba"] != x["chave"] else ""
        dono = f" · já ligada a {x['dono']}" if x.get("dono") else ""
        out.append({"rotulo": f"{x['chave']}{aba} ({x['inversores']} inv.){dono}", "chave": x["chave"],
                    "dono": x.get("dono") or ""})
    return out


def faltas_da_usina(x: dict, painel: dict, virada: dict, dp_erro: str = "") -> list[dict]:
    """O que falta na usina aberta, em frases (08/12/2026, Levi: "gostaria que destacasse o que falta na tela, além dessas
    barras do lado do nome"): [{texto, onde, tom}], `onde` = a âncora da seção que resolve (a faixa do alto leva até ela e
    a seção ganha a cor). As três luzes da lista viram frase, mais o Fracttal e os temas do "Conferir no Nexus" desta
    usina que pedem alguém (o "Nome antigo da chave" não pede ninguém: fica fora)."""
    r, uid, out = x["resumo"], x["id"], []
    fontes = painel.get("fontes") or []
    if not dp_erro and not fontes:
        fora = painel.get("fora_tr") or []
        out.append({"texto": "Nenhuma fonte de dados chega a esta usina" + (
            f": “{fora[0]['nome']}” está na {fora[0]['fonte']}, mas fora do tempo real da plataforma" if fora else ""),
            "onde": "fontes", "tom": "critico"})
    for f in fontes:
        if f.get("luz") in ("alerta", "critico"):
            al = (f.get("alertas") or [{}])[0]
            al = al.get("texto") if isinstance(al, dict) else str(al or "")
            out.append({"texto": f"{f.get('fonte_nome') or f.get('fonte') or 'Fonte'}: {al or 'de-para incompleto'}",
                        "onde": "fontes", "tom": f["luz"]})
    if not x.get("fracttal"):
        out.append({"texto": "Nenhum ativo do Fracttal ligado: as OS não chegam a esta usina", "onde": "passo-fracttal",
                    "tom": "critico"})
    if not r["chaves"]:
        out.append({"texto": "Sem chave do supervisório", "onde": "passo-chave", "tom": "critico"})
    if not r["inversores"]:
        out.append({"texto": "Nenhum inversor na estrutura", "onde": "passo-estrutura",
                    "tom": "critico" if r["chaves"] else "alerta"})
    elif x.get("pot") in ("perto", "nao_fecha"):
        reg, soma = x.get("kwp"), r.get("kwp_inversores")
        conta = f" ({E._kw(soma)} nos inversores, {E._kw(reg)} no Registro mestre)" if reg and soma else ""
        out.append({"texto": f"O kWp dos inversores não fecha com o Registro mestre{conta}", "onde": "passo-estrutura",
                    "tom": "critico" if x["pot"] == "nao_fecha" else "alerta"})
    for t in (virada or {}).get("temas") or []:
        if t.get("quem") != NINGUEM and any(u.get("id") == uid for u in t.get("usinas") or []):
            out.append({"texto": f"Conferir no Nexus: {t['nome']} (quem corrige: {t['quem']})", "onde": "eq-virada",
                        "tom": "alerta"})
    return out


def _luz_equip(x: dict) -> str:
    """A luz do meio da lista: os equipamentos (o kWp dos inversores fecha com o Registro mestre?)."""
    r = x["resumo"]
    if not r["inversores"]:
        return "alerta" if r["chaves"] else "neutro"
    return {"fecha": "ok", "perto": "alerta", "nao_fecha": "critico"}.get(x["pot"], "neutro")


def contexto(srv, cfg, args) -> dict:
    reler = args.get("reler") == "1"
    est, aba = _leituras(forcar=reler)
    # o De-para das fontes (13/11/2026): o diagnóstico da plataforma pela ponte, guardado 2 min (depara_fontes.py)
    dp = DF.resumo(DF.ler_lista(cfg, forcar=reler), est)
    fr_nomes, fr_da_usina, fr_dono, fr_lido = _fracttal(cfg)
    usinas = _usinas(srv)
    nome_usina = {u["id"]: u["titulo"] for u in usinas}
    lista = []
    for u in usinas:
        r = E.resumo(E.da_usina(est, u["id"]))
        x = dict(u, fracttal=fr_da_usina.get(u["id"], []), resumo=r,
                 pot=E.conferir_potencia(u["kwp"], r["kwp_inversores"] if r["inversores"] else r["kwp_cabines"]))
        x["luzes"] = ["ok" if r["chaves"] else "critico", _luz_equip(x), dp["luzes"].get(u["id"]) or "neutro"]
        lista.append(x)
    lista.sort(key=lambda x: E.norm(x["titulo"]))
    q = str(args.get("q") or "").strip()[:120]
    # os filtros no padrão do Histórico de OS, na lateral (17/11/2026, Levi: "Esses filtros devem ficar padrão histórico
    # de OS do OS Creator, mesmas funcionalidades e padrões, só que lateral!"): listas de marcar (a=1&a=2), que valem no
    # Aplicar. Dentro de uma lista, qualquer um dos marcados (ou); entre as listas, todas (e)
    def _lista(nome):
        v = args.getlist(nome) if hasattr(args, "getlist") else ([args.get(nome)] if args.get(nome) else [])
        return [str(x) for x in v if x]
    filtros = [f for f in _lista("filtro") if f in dict(FILTROS) and f]
    # o cliente (13/10/2026, Levi: "tem que dar para filtrar o cliente!"): o do Registro mestre de cada usina, com
    # quantas usinas ele tem; SEM_CLIENTE = as usinas sem cliente na ficha. Só vale um cliente que está na lista
    por_cliente = Counter(x["cliente"] or "" for x in lista)
    clientes = sorted(((c or SEM_CLIENTE, c or "Sem cliente", n) for c, n in por_cliente.items()),
                      key=lambda c: (c[0] == SEM_CLIENTE, E.norm(c[1])))
    validos = {c[0] for c in clientes}
    cli_escolhidos = [c for c in _lista("cliente") if c in validos]

    def na_busca(x):
        if cli_escolhidos and (x["cliente"] or SEM_CLIENTE) not in cli_escolhidos:
            return False
        return not q or E.norm(q) in E.norm(f"{x['titulo']} {x['codigo']} {x['cidade'] or ''}")

    def no_filtro(x, f):
        r = x["resumo"]
        return {"": True, "sem_chave": not r["chaves"], "sem_inversores": not r["inversores"],
                "potencia": x["pot"] in ("perto", "nao_fecha"), "depara": x["luzes"][2] in ("alerta", "critico")}[f]

    def passa(x):
        return na_busca(x) and (not filtros or any(no_filtro(x, f) for f in filtros))
    buscadas = [x for x in lista if na_busca(x)]
    chips = [(v, rot, sum(1 for x in buscadas if no_filtro(x, v))) for v, rot in FILTROS if v]
    # o filtro vale na própria página (28/11/2026, Levi: "Por qual motivo toda vez que filtro atualiza a página
    # novamente? é literalmente só filtrar"): a lista vai inteira, cada usina com as situações em que entra (`sit`); a
    # que não passa no filtro do endereço vai escondida, e o cadastro-equipamentos-filtro.js filtra sem recarregar
    for x in lista:
        x["sit"] = [v for v, _ in FILTROS if v and no_filtro(x, v)]
        x["passa"] = passa(x)
    sel = D._id(args.get("usina"))
    aberta = next((x for x in lista if x["id"] == sel), None)
    info = _info_usinas(srv, cfg, usinas)
    painel = _painel(aberta, est, aba, fr_nomes, fr_dono, nome_usina, info) if aberta else None
    if painel:
        painel["fontes"] = dp["por_usina"].get(aberta["id"], [])
        painel["fontes_livres"] = fontes_livres(dp["sem_usina"], aberta["nome"])
        painel["fora_tr"] = fora_do_tempo_real(dp.get("fora"), painel["chaves"], aberta["nome"])
    aviso = session.pop(_CHAVE_AVISO, None)
    pode_gravar = bool(cfg.get("GRIDCO_SQL_TOKEN")) and not est.get("erro")
    # a virada (24/11/2026): abrir a tela confere em fundo as usinas que já podem valer pelo Nexus (nos testes, só com
    # NEXUS_EQUIP_VIRADA: a gravação em fundo não pode correr solta entre um teste e outro)
    if pode_gravar and not aba.get("erro") and cfg.get("NEXUS_EQUIP_VIRADA", not cfg.get("TESTING")):
        base, sessao = _banco()
        _virar_em_fundo(cfg, base, sessao, info, aba["chaves"], _meu_email())
    virada = _virada(est, aba, nome_usina, {u["id"]: u for u in usinas}, dp, CR.confirmadas())
    if painel:
        painel["opcoes_chave"] = opcoes_chave(painel["sugeridas"], painel["todas"])
        painel["faltas"] = faltas_da_usina(aberta, painel, virada, dp.get("erro") or "")
        painel["falta_em"] = {}
        for f in painel["faltas"]:                        # a seção leva a pior cor do que falta nela
            if painel["falta_em"].get(f["onde"]) != "critico":
                painel["falta_em"][f["onde"]] = f["tom"]
    # o que a "Ligar pela aba Equipamentos" ligaria agora, e o que fica de fora com o motivo (13/10/2026)
    auto = E.proposta_pela_aba(aba["chaves"], L.ler(cfg), est, {u["id"] for u in usinas}) if not aba.get("erro") else \
        {"ligar": {}, "fora": [], "ja_ligadas": 0}
    auto = dict(auto, n_chaves=sum(len(v) for v in auto["ligar"].values()), n_usinas=len(auto["ligar"]))
    return {"lista": lista, "n_visiveis": sum(1 for x in lista if x["passa"]), "total": len(lista), "q": q,
            "filtros_escolhidos": filtros,
            "filtros": FILTROS, "chips": chips, "dp": dp, "nome_usina": nome_usina,
            "clientes_escolhidos": cli_escolhidos, "clientes": clientes,
            "painel": painel, "aviso": aviso, "erro_livro": est.get("erro") or "", "livro_velho": est.get("velha", False),
            "gravacao": E.estado_da_gravacao(),
            "erro_aba": aba.get("erro") or "", "aba_lida_em": _hora(aba.get("lido_em")), "fr_lido": fr_lido,
            "sem_token": not cfg.get("GRIDCO_SQL_TOKEN"), "pode_gravar": pode_gravar,
            "fr_nomes": sorted(fr_nomes, key=E.norm) if aberta else [],
            "n_chave": sum(1 for x in lista if x["resumo"]["chaves"]),
            "n_inversores": sum(1 for x in lista if x["resumo"]["inversores"]),
            "n_strings": sum(x["resumo"]["strings"] for x in lista),
            "n_chaves_aba": len(aba["chaves"]),
            "n_no_lugar": sum(1 for s in est["supervisorios"] if s["substitui_aba"] and not s["excluido"]),
            "n_visao": len(est.get("visao") or []),
            "n_chaves_ligadas": sum(1 for c in aba["chaves"] if any(
                s["usina_supervisorio"] == c and not s["excluido"] for s in est["supervisorios"])),
            "auto": auto, "virada": virada,
            "volta": {k: v for k, v in (("q", q), ("filtro", filtros), ("cliente", cli_escolhidos)) if v}}


def _motivo_curto(texto: str) -> str:
    """O "porque" do aviso do `_marcar`, sem o resto ("A chave “X” não vale no lugar da aba porque: <isto>. A estrutura
    ficou gravada...")."""
    t = texto.split("porque: ", 1)[-1]
    return t.split(". A estrutura ficou", 1)[0].rstrip(".")


# ── o que falta, por tema (28/11/2026) ───────────────────────────────────────────────────────────────────────────────
# Levi, no bloco "Usina que segue com a aba": "Separe em Nome | Usinas | O QUE FALTA: quero resumido e direto para saber
# exatamente o que fazer" e "categorize por temas para resolvermos tudo de uma vez". Os motivos são as frases do
# `segura_a_usina` e do `fora_da_regra` (estrutura_usina.py); cada tema diz UMA ação, e cada usina o número dela. A frase
# "da mesma usina, não vale(m)..." é a consequência (a usina vale inteira ou nada): com outro motivo na mesma usina, sai.
_RX_KWP = re.compile(r"o kWp da usina é ([\d.,]+) kWp na aba e ([\d.,]+) kWp no Registro mestre \(([+\-−]?\d+)%\)")
_RX_KWP_INV = re.compile(r"o kWp dos inversores soma ([\d.,]+) kWp na aba e ([\d.,]+) kWp no Nexus \(([+\-−]?\d+)%\)")
_RX_CHAVE = re.compile(r"tem a usina também na\(s\) chave\(s\) (.+?), que o Nexus não tem")
# "Rótulo: “a” na aba, “b” no Nexus" e "Rótulo: 20 na aba, 18 no Nexus" (`comparar_chave`); o tema é o rótulo sem os
# números ("Strings do inversor 1.1" → "Strings do inversor"), para as chaves e os inversores do mesmo campo irem juntos
_RX_CAMPO = re.compile(r"^([^:“”]{3,60}): “?(.*?)”? na aba, “?(.*?)”? no Nexus\.?$")
_RX_SO = re.compile(r"^(.{1,120}?) está (na aba e não no Nexus|no Nexus e não na aba)\.?$")
_INTEIRA = "da mesma usina, não vale(m) no lugar da aba"
# Cada lado com o NOME do lugar onde o dado mora, e quem corrige (30/11/2026, Levi, nesta tabela: "Aba o quê? Que caralho
# de aba? [...] Que caralho é Nexus? Nexus é registro mestre? [...] eu tenho que saber quem é que eu vou cobrar. Se eu vou
# cobrar a pessoa do fractal, se eu vou cobrar a pessoa do registro mestre"). Os quatro lugares, como a legenda da tela os
# explica: o Registro mestre (a ficha da usina), os Equipamentos do Nexus (esta tela), o Fracttal e a aba antiga (a aba
# Equipamentos do BD_Performance, que a plataforma deixou de ler em 29/11/2026, `ac774ec`). O lado do Nexus vem primeiro.
F_REG, F_EQ, F_FR, F_ABA = "Registro mestre", "Equipamentos do Nexus", "Fracttal", "Aba antiga"
NINGUEM = "Ninguém: não há o que corrigir"
# (id, nome, quem corrige, o que fazer)
TEMAS = (("kwp", "kWp da usina", F_REG,
          "O kWp da ficha da usina não bate com a soma dos inversores cadastrados. Acertar o kWp no Registro mestre, ou "
          "os inversores, se o errado forem eles. Enquanto não baterem (até 5% de diferença), a Sala usa a soma dos "
          "inversores."),
         ("kwp_inv", "kWp dos inversores", F_REG,
          "O Registro mestre está sem o kWp da usina, e a soma dos inversores cadastrados não bate com a da aba antiga. "
          "Preencher o kWp no Registro mestre e conferir os inversores da usina."),
         ("chave", "Nome antigo da chave", NINGUEM,
          "Nada a fazer. É o nome que a chave tinha na aba antiga; a Sala já lê a usina pelas chaves do Nexus. Não ligue "
          "o nome antigo à usina: se a Sala voltar a ler a aba, contaria a usina em dobro."),
         ("Nome no Fracttal", "Nome no Fracttal", F_FR,
          "A Sala e as OS usam o nome que está no Fracttal; a aba antiga tinha outro. Onde a UF do Fracttal não bate com "
          "a do Registro mestre, corrigir no Fracttal. Nas outras, é o nome novo do Fracttal: nada a fazer."),
         ("Nome de exibição", "Nome que a Sala mostra", F_EQ,
          "A Sala mostra o nome de exibição das chaves do Nexus; a aba antiga tinha outro. Se o do Nexus estiver certo, "
          "nada a fazer; se não, mudar o nome de exibição na usina, em Chaves do supervisório."),
         ("outro", "Outras diferenças", F_EQ,
          "Abrir a usina e acertar o que o aviso do Salvar diz."))
_TEMAS_EXTRA = {
    "Só na aba": ("Só na aba antiga", F_EQ,
                  "A aba antiga tinha esta cabine ou inversor, e o Nexus não tem. Se ainda existe, cadastrar na usina; se "
                  "saiu, nada a fazer."),
    "Só no Nexus": ("Só no Nexus", F_EQ,
                    "O Nexus tem esta cabine ou inversor, e a aba antiga não tinha. Se não existe, tirar da usina; se "
                    "existe, nada a fazer."),
    "kwp_aba": ("kWp só diferente da aba antiga", NINGUEM,
                "Nada a fazer: o Registro mestre bate com a soma dos inversores cadastrados; a diferença era só com a aba "
                "antiga."),
}
_RX_UF = re.compile(r"-\s*([A-Za-z]{2})\s*$")


# O lembrete de quem já pegou a pendência (28/11/2026, Levi: "Diamantino e Linhares 1 passa que conserto, só deixa um
# disclaimer para eu não esquecer"). Aparece ao lado da usina enquanto ela estiver no "o que falta"; resolvida, some sozinho.
LEMBRETES = {79: "Levi vai acertar o kWp no Registro mestre (28/11)",
             96: "Levi vai acertar o kWp no Registro mestre (28/11)"}


def _kw_num(t: str):
    try:
        return float(t.replace(".", "").replace(",", "."))
    except ValueError:
        return None


def _linha(pares, rotulo: str = "", nota: str = "") -> dict:
    """Uma diferença da usina: [{fonte, valor}] (o lado do Nexus primeiro), o rótulo (o campo, quando o tema junta vários)
    e a nota; `texto` é a mesma coisa numa frase (os testes e o leitor de tela)."""
    pares = [{"fonte": f, "valor": v} for f, v in pares]
    texto = " · ".join(f"{p['fonte']}: {p['valor']}" for p in pares)
    if nota:
        texto = f"{texto} · {nota}" if texto else nota
    return {"rotulo": rotulo, "pares": pares, "nota": nota, "texto": (f"{rotulo}: " if rotulo else "") + texto}


def _soma_inversores(est: dict | None, uid: int):
    """(kWp somado dos inversores da usina no Nexus, quantos), ou (None, 0) sem a estrutura."""
    if not est:
        return None, 0
    invs = E.da_usina(est, uid)["inversores"]
    # 2 casas: a soma de float dava "5.619,996 kWp" onde a aba e o Registro escrevem 5.620
    return (round(sum(E._num(i.get("potencia_kwp")) or 0 for i in invs), 2) if invs else None), len(invs)


def _chaves_do_nexus(est: dict | None, uid: int) -> list[str]:
    return [s["usina_supervisorio"] for s in E.da_usina(est, uid)["supervisorios"]] if est else []


def _uf_do_fracttal(nome: str) -> str:
    """"Axis - Ponto Belo 1 - BA" → "BA" (o Fracttal escreve a UF no fim do nome do ativo da usina)."""
    m = _RX_UF.search(nome or "")
    return m.group(1).upper() if m else ""


def temas_da_virada(pendentes: list[dict], est: dict | None = None, ficha: dict | None = None,
                    confirmadas: set | None = None) -> list[dict]:
    """[{id, nome, quem, o_que_fazer, usinas: [{id, titulo, linhas: [_linha], detalhe, lembrete}]}] na ordem de TEMAS, só
    os que têm usina. `est` (a estrutura do Nexus) dá a soma dos inversores e as chaves de cada usina; `ficha` ({id:
    usina do Registro mestre}) a cidade e a UF, para o nome do Fracttal. No kWp, o par de usinas trocadas entre si no
    Registro mestre (o da aba de uma é o do Registro da outra, a menos de 1%) ganha o aviso: é a Araçoiaba da Serra IA e IB
    de 24/11/2026. O lado da aba no kWp é o mesmo da soma dos inversores no Nexus nas 13 usinas de 30/11/2026 (medido):
    a diferença é Registro × inversores, e é ela que se mostra. A usina cuja diferença no tema já foi confirmada como
    certa no Nexus (`confirmadas`, as `diferenca_chave` do `conferencia_resolvida`) sai do tema; a que sobra leva a chave."""
    ficha, confirmadas = ficha or {}, confirmadas or set()
    grupos: dict[str, list] = {t[0]: [] for t in TEMAS}
    campos_extra: dict[str, str] = {}
    for u in pendentes:
        uid = u["id"]
        motivos = [m for m in u.get("motivos") or [] if m]
        if any(_INTEIRA not in m for m in motivos):
            motivos = [m for m in motivos if _INTEIRA not in m]
        # duas diferenças da mesma chave numa frase só ("Nome no Fracttal: ... no Nexus; Potência da usina (kWp): ...
        # no Nexus"): uma por vez. Juntas, o nome do Fracttal engolia a potência (07/12/2026, a Lyon I, a Monte Aprazível e
        # as outras usinas novas do Registro saíram com "...TO” no Nexus; Potência da usina (kWp): 7205.0 na aba, —”)
        partes = []
        for m in motivos:
            pp = [x.strip() for x in m.split("; ")]
            partes += pp if len(pp) > 1 and all(_RX_CAMPO.match(x) or _RX_SO.match(x) for x in pp) else [m]
        motivos = partes
        for m in motivos:
            if (r := _RX_KWP.search(m)):
                soma, n = _soma_inversores(est, uid)
                reg = _kw_num(r.group(2))
                if soma and reg and abs(reg - soma) / soma <= E.KWP_USINA_TOLERANCIA:
                    # o Registro bate com os inversores do Nexus: a diferença era só com a aba antiga
                    grupos.setdefault("kwp_aba", [])
                    campos_extra["kwp_aba"] = "kwp_aba"
                    grupos["kwp_aba"].append({"id": uid, "titulo": u["titulo"], "linha": _linha(
                        [(F_REG, f"{r.group(2)} kWp"), (F_EQ, E._kw(soma)), (F_ABA, f"{r.group(1)} kWp")])})
                    continue
                if soma:
                    d = round((reg - soma) / soma * 100) if reg else 0
                    pares = [(F_REG, f"{r.group(2)} kWp"),
                             (F_EQ, f"{E._kw(soma)} em {n} inversor{'es' if n != 1 else ''}")]
                    nota = f"o Registro está {abs(d)}% {'abaixo' if d < 0 else 'acima'} da soma"
                else:                                    # sem a estrutura: o outro lado é o da aba antiga
                    d = int(r.group(3).replace("−", "-"))
                    pares = [(F_REG, f"{r.group(2)} kWp"), (F_ABA, f"{r.group(1)} kWp")]
                    nota = f"o Registro está {abs(d)}% {'abaixo' if d < 0 else 'acima'} da aba antiga"
                grupos["kwp"].append({"id": uid, "titulo": u["titulo"], "aba": _kw_num(r.group(1)), "registro": reg,
                                      "pares": pares, "nota": nota, "dados": {"registro_kwp": reg, "soma_kwp": soma,
                                                                             "n_inv": n}})
            elif (r := _RX_KWP_INV.search(m)):
                soma, n = _soma_inversores(est, uid)
                grupos["kwp_inv"].append({"id": uid, "titulo": u["titulo"], "linha": dict(_linha(
                    [(F_EQ, f"{r.group(2)} kWp"), (F_ABA, f"{r.group(1)} kWp")], nota="Registro mestre sem kWp"),
                    dados={"registro_kwp": None, "soma_kwp": soma or _kw_num(r.group(2)), "n_inv": n})})
            elif (r := _RX_CHAVE.search(m)):
                nx = _chaves_do_nexus(est, uid)
                grupos["chave"].append({"id": uid, "titulo": u["titulo"], "linha": _linha(
                    [(F_EQ, ", ".join(f"“{k}”" for k in nx))] * bool(nx) + [(F_ABA, r.group(1))])})
            elif (r := _RX_CAMPO.match(m)):
                rotulo = r.group(1).strip()
                # o nome do Fracttal fica ACEITO (07/12/2026, Levi: "esses problemas de nome no fractal não tem o que fazer,
                # só façamos as ligações e aceitemos"): a Sala e as OS já usam o do Fracttal; quem quiser trocar o ativo
                # ligado à usina troca em Fontes de dados (o bloco Fracttal)
                if rotulo == "Nome no Fracttal":
                    continue
                campo = re.sub(r"\s+", " ", re.sub(r"\s*\d+(?:[.,]\d+)*", "", rotulo)).strip() or rotulo
                if campo not in grupos:
                    grupos[campo], campos_extra[campo] = [], campo
                aspas = "“" in m
                a, n = (f"“{r.group(2)}”", f"“{r.group(3)}”") if aspas else (r.group(2), r.group(3))
                rot = rotulo if rotulo != campo else ""
                if campo == "Nome no Fracttal":
                    f_ = ficha.get(uid) or {}
                    uf_reg, uf_fr = str(f_.get("uf") or "").strip().upper(), _uf_do_fracttal(r.group(3))
                    onde = "/".join(x for x in (str(f_.get("cidade") or "").strip(), uf_reg) if x)
                    nota = (f"a UF do Fracttal ({uf_fr}) não é a do Registro mestre ({uf_reg}): corrigir no Fracttal"
                            if uf_reg and uf_fr and uf_reg != uf_fr else "")
                    linha = _linha([(F_FR, n), (F_ABA, a)] + [(F_REG, onde)] * bool(onde), rot, nota)
                else:
                    linha = _linha([(F_EQ, n), (F_ABA, a)], rot)
                grupos[campo].append({"id": uid, "titulo": u["titulo"], "linha": linha})
            elif (r := _RX_SO.match(m)):
                campo = "Só na aba" if r.group(2).startswith("na aba") else "Só no Nexus"
                if campo not in grupos:
                    grupos[campo], campos_extra[campo] = [], campo
                grupos[campo].append({"id": uid, "titulo": u["titulo"],
                                      "linha": _linha([(F_ABA if campo == "Só na aba" else F_EQ, r.group(1))])})
            else:
                grupos["outro"].append({"id": uid, "titulo": u["titulo"], "linha": _linha([], nota=m[:220])})
    # o par trocado no Registro mestre
    kw = grupos["kwp"]
    for a in kw:
        for b in kw:
            if a is not b and a["aba"] and b["registro"] and b["aba"] and a["registro"] \
                    and abs(a["aba"] - b["registro"]) / a["aba"] < 0.01 and abs(b["aba"] - a["registro"]) / b["aba"] < 0.01:
                a["nota"] += f"; parece trocado com {b['titulo']} no Registro mestre"
    for x in kw:
        x["linha"] = dict(_linha(x["pares"], nota=x["nota"]), dados=x["dados"])
    ordem = [t[0] for t in TEMAS[:-1]] + sorted(campos_extra) + ["outro"]
    nomes = {t[0]: (t[1], t[2], t[3]) for t in TEMAS}
    out = []
    for k in ordem:
        us = grupos.get(k) or []
        if not us:
            continue
        # a mesma usina duas vezes no tema (duas chaves com a mesma diferença): uma linha, os detalhes juntos
        juntas: dict = {}
        for x in us:
            j = juntas.setdefault(x["id"], {"id": x["id"], "titulo": x["titulo"], "linhas": []})
            if x["linha"]["texto"] not in [y["texto"] for y in j["linhas"]]:
                j["linhas"].append(x["linha"])
        nome, quem, fazer = nomes.get(k) or _TEMAS_EXTRA.get(k) or (
            k, F_EQ, "A Sala usa o do Nexus. Se estiver errado, acertar na usina, aqui embaixo; se estiver certo, nada a "
                     "fazer.")
        usinas = sorted(({"id": j["id"], "titulo": j["titulo"], "linhas": j["linhas"],
                          "detalhe": "; ".join(y["texto"] for y in j["linhas"]), "lembrete": LEMBRETES.get(j["id"], ""),
                          "diferenca_chave": CR.chave(j["id"], k, [y["texto"] for y in j["linhas"]])}
                         for j in juntas.values()), key=lambda x: E.norm(x["titulo"]))
        usinas = [x for x in usinas if x["diferenca_chave"] not in confirmadas]
        if not usinas:
            continue
        # no Fracttal, quem corrige é o Fracttal só se alguma UF não bate; senão é o nome novo dele e não há o que corrigir
        if k == "Nome no Fracttal" and not any(y["nota"] for x in usinas for y in x["linhas"]):
            quem = NINGUEM
        out.append({"id": k, "nome": nome, "quem": quem, "o_que_fazer": fazer, "usinas": usinas})
    return out


# ── o Resolver de cada usina da tabela (30/11/2026) ──────────────────────────────────────────────────────────────────
# Levi: "eu devo poder conseguir consertar esse problema pela visão de equipamentos da base. E aí ter um check de que se
# eu estou escrevendo certo [...] aparece já o cardzinho ali só para eu salvar [...] algo intuitivo que explique o motivo
# e mostre exatamente o que eu tô alterando"; "só admin grava o kWp". Cada usina de cada tema ganha: o motivo, o check
# (ok / erro / neutro: o que dá para conferir sozinho) e o card do que muda. Os tipos: "kwp" (grava a Potência real no
# Registro mestre, só administrador; o check é o valor contra a soma dos inversores), "confirmar" (não há o que corrigir no
# Nexus: grava a confirmação e a usina sai da lista; nada muda no cadastro nem na Sala), "fora" (o conserto é fora do
# Nexus, como a UF no Fracttal: sem botão) e "abrir" (abrir a usina e acertar no editor).
def _kwp_txt(v) -> str:
    """6629.56 → "6.629,56" (o kWp como a ficha e a tela escrevem)."""
    return E._kw(v).replace(" kWp", "") if v is not None else ""


def _mwp_txt(kwp) -> str:
    """6629.56 kWp → "6,62956" (a Potência real do Registro mestre é em MWp)."""
    if kwp is None:
        return "vazio"
    s = f"{kwp / 1000:.6f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


def _fica_e_deixa(linhas: list[dict]) -> list[dict]:
    """O card da confirmação: o que fica (o lado do Nexus, com o lugar) e o que deixa de ser cobrado (o da aba antiga)."""
    out = []
    for l in linhas:
        nx = next((p for p in l["pares"] if p["fonte"] != F_ABA), None)
        ab = next((p for p in l["pares"] if p["fonte"] == F_ABA), None)
        if nx:
            out.append({"rotulo": "Fica", "valor": nx["valor"], "onde": nx["fonte"], "campo": l.get("rotulo") or ""})
        if ab:
            out.append({"rotulo": "Deixa de ser cobrado", "valor": ab["valor"], "onde": F_ABA,
                        "campo": l.get("rotulo") or ""})
    return out


def _resolver(tema: str, u: dict, ficha: dict, dp: dict | None) -> dict:
    """O Resolver da usina `u` do tema: {tipo, motivo, check: {estado, texto}, muda, motivo_card, botao, ...}."""
    linhas = u["linhas"]
    if tema in ("kwp", "kwp_inv"):
        d = linhas[0].get("dados") or {}
        soma, reg, n = d.get("soma_kwp"), d.get("registro_kwp"), d.get("n_inv") or 0
        if not soma:
            return {"tipo": "abrir", "motivo": "Sem a soma dos inversores no Nexus para conferir.",
                    "check": {"estado": "neutro", "texto": "Abra a usina e confira os inversores."}}
        antes = f"{_kwp_txt(reg)} kWp" if reg else "sem kWp"
        return {"tipo": "kwp", "registro_kwp": reg, "soma_kwp": soma, "n_inv": n, "sugerido": _kwp_txt(soma),
                "motivo": f"O Registro mestre diz {antes}; os {n} inversores cadastrados no Nexus somam "
                          f"{_kwp_txt(soma)} kWp. Escreva o kWp certo da usina.",
                "check": {"estado": "ok", "texto": f"Bate com a soma dos {n} inversores."},
                "lugar": f"Registro mestre › {u['titulo']} › Potência real", "antes_mwp": _mwp_txt(reg),
                "motivo_card": f"bater com a soma dos {n} inversores ({_kwp_txt(soma)} kWp). A Sala passa a usar este "
                               "valor.",
                "botao": "Salvar"}
    base = {"tipo": "confirmar", "muda": _fica_e_deixa(linhas), "botao": "Confirmar",
            "motivo_card": "nada muda no cadastro nem na Sala; a usina sai desta lista."}
    if tema == "chave":
        antigas = {E.norm(k) for l in linhas for p in l["pares"] if p["fonte"] == F_ABA
                   for k in re.findall(r"“([^”]+)”", p["valor"])}
        dp = dp or {}
        ainda = [x for x in dp.get("sem_usina") or [] if E.norm(x.get("usina")) in antigas]
        chegam = (dp.get("por_usina") or {}).get(u["id"]) or []
        if ainda:
            x = ainda[0]
            ck = {"estado": "erro", "texto": f"A fonte {x.get('fonte_nome')} ainda manda “{x.get('usina')}”, que não chega "
                                             "em usina nenhuma: abra a usina e ligue a fonte em Fontes de dados antes de "
                                             "confirmar."}
        elif chegam:
            vistas = list(dict.fromkeys(f"{x.get('fonte_nome')} › “{x.get('chave') or x.get('usina')}”" for x in chegam))
            ck = {"estado": "ok", "texto": "A fonte já chega pela chave do Nexus: " + ", ".join(vistas[:3]) + "."}
        elif dp.get("erro"):
            ck = {"estado": "neutro", "texto": "Sem a leitura das fontes da plataforma agora: confirme pelo que você sabe."}
        else:
            ck = {"estado": "erro", "texto": "Nenhuma fonte chega nesta usina pelas chaves do Nexus: abra a usina e ligue "
                                             "a fonte em Fontes de dados antes de confirmar."}
        return dict(base, motivo="A aba antiga chamava a chave por outro nome (o que a fonte mandava antes). Se a fonte "
                                 "já chega pela chave do Nexus, ele está certo.", check=ck)
    if tema == "Nome no Fracttal":
        f_ = ficha.get(u["id"]) or {}
        uf_reg = str(f_.get("uf") or "").strip().upper()
        fr = next((p["valor"] for l in linhas for p in l["pares"] if p["fonte"] == F_FR), "")
        uf_fr = _uf_do_fracttal(fr.strip("“”"))
        if any(l.get("nota") for l in linhas):
            return {"tipo": "fora", "motivo": "O nome do ativo da usina no Fracttal não bate com a UF do Registro mestre.",
                    "check": {"estado": "erro", "texto": f"A UF do Fracttal ({uf_fr}) não é a do Registro mestre "
                                                         f"({uf_reg}): corrigir no Fracttal. Depois de corrigido lá, volte "
                                                         "aqui e confirme."}}
        ck = ({"estado": "ok", "texto": f"A UF do Fracttal ({uf_fr}) bate com a do Registro mestre ({uf_reg})."}
              if uf_reg and uf_fr else
              {"estado": "neutro", "texto": "Sem a UF para conferir: confira o nome pelo que você sabe."})
        return dict(base, motivo="O Fracttal mudou o nome do ativo da usina; a aba antiga ficou com o de antes. A Sala "
                                 "e as OS já usam o do Fracttal.", check=ck)
    if tema == "kwp_aba":
        return dict(base, motivo="O Registro mestre bate com a soma dos inversores; só a aba antiga diferia.",
                    check={"estado": "ok", "texto": "Registro mestre e inversores batem (até 5%)."})
    if tema == "Nome de exibição":
        nx = next((p["valor"] for l in linhas for p in l["pares"] if p["fonte"] == F_EQ), "")
        return dict(base, motivo="A Sala mostra o nome de exibição das chaves do Nexus; a aba antiga tinha outro.",
                    check={"estado": "neutro", "texto": f"Confirme que {nx} é o nome que a Sala deve mostrar."})
    if tema == "outro":
        return {"tipo": "abrir", "motivo": "Diferença que a conferência não sabe classificar.",
                "check": {"estado": "neutro", "texto": "Abra a usina e acerte o que o aviso do Salvar diz."}}
    return dict(base, motivo="O Nexus e a aba antiga diferem neste ponto; a Sala usa o do Nexus.",
                check={"estado": "neutro", "texto": "Confirme que o Nexus está certo; se não, abra a usina e acerte."})


def _virada(est: dict, aba: dict, nome_usina: dict, ficha: dict | None = None, dp: dict | None = None,
            confirmadas: set | None = None) -> dict:
    """O bloco do alto: as usinas em que o Nexus difere da aba antiga, por tema (da última conferência), as que ainda não
    foram conferidas e as chaves da aba antiga que o Nexus nem tem. Desde 29/11/2026 a plataforma lê o cadastro só do Nexus
    (a visão total, `ac774ec`): a aba é a reserva dela, e a diferença aqui é o que conferir no Nexus, não o que a Sala lê."""
    chaves = None if aba.get("erro") else aba["chaves"]
    vale = E.vale_pelo_nexus(est, chaves)
    pend = _VIRADA["pendentes"]
    ligadas = {s["usina_supervisorio"] for s in est["supervisorios"] if not s["excluido"]}
    fora = sorted(c for c, g in (chaves or {}).items() if g["inversores"] and c not in ligadas)
    pendentes = sorted(({"id": uid, "titulo": nome_usina.get(uid, f"usina {uid}"),
                         "motivos": list(dict.fromkeys(_motivo_curto(t) for t in pend.get(uid) or []))}
                        for uid, v in vale.items() if not v), key=lambda x: E.norm(x["titulo"]))
    temas = temas_da_virada(pendentes, est, ficha, confirmadas)
    for t in temas:
        for x in t["usinas"]:
            x["resolver"] = _resolver(t["id"], x, ficha or {}, dp)
    # a chave da aba que o Nexus não tem e que é o nome antigo de uma usina (no tema, ou já confirmada) não se repete embaixo
    no_tema = {k for p in pendentes for m in p["motivos"] if (r := _RX_CHAVE.search(m))
               for k in re.findall(r"“([^”]+)”", r.group(1))}
    return {"vale": sum(1 for v in vale.values() if v), "com_chave": len(vale), "pendentes": pendentes,
            "temas": temas, "n_com_diferenca": len({x["id"] for t in temas for x in t["usinas"]}),
            # sem motivo: a usina do Registro que a conferência ainda não olhou, e a que tem chave no Nexus mas não está na
            # lista do Registro mestre (o `valer_prontas` só confere as do Registro; 30/11/2026, as usinas 259 a 264)
            "sem_conferencia": [p["titulo"] for p in pendentes
                                if not p["motivos"] and not _VIRADA["rodando"] and p["id"] in nome_usina],
            "fora_do_registro": [p["titulo"] for p in pendentes if not p["motivos"] and p["id"] not in nome_usina],
            "fora_do_nexus": [c for c in fora if c not in no_tema], "rodando": _VIRADA["rodando"],
            "conferida_em": _hora(_VIRADA["fim"]), "erro": _VIRADA["erro"]}


def fontes_livres(sem_usina: list, nome_usina: str) -> list:
    """As linhas das fontes que não chegam em usina nenhuma do Nexus (a chave delas não está ligada), para ligar na usina
    aberta (17/11/2026, Levi, no Rio do Peixe I e II com a SCADA Grid Apolo: "Diz que nenhuma fonte chega na usina sendo
    que temos SCADA Grid Apolo! [...] vai ter uma parte onde eu escolho qual a fonte de dados e ele tenta lincar [...] caso
    não consiga eu mesmo linko"). A mais parecida com o nome da usina primeiro; com nota de 0,6 ou mais, ela já vem
    escolhida (`sugerida`). Ligar = a chave que a fonte usa vira chave desta usina (o mesmo Ligar das chaves)."""
    out = []
    for x in sem_usina or []:
        chave = E.texto(x.get("usina"))
        if not chave:
            continue
        out.append({"fonte": x.get("fonte_nome") or x.get("fonte") or "", "chave": chave, "luz": x.get("luz") or "ok",
                    "nota": round(_parecido(chave, nome_usina), 3)})
    out.sort(key=lambda f: (-f["nota"], E.norm(f["fonte"]), E.norm(f["chave"])))
    if out and out[0]["nota"] >= 0.6:
        out[0]["sugerida"] = True
    return out


def fora_do_tempo_real(fora: list, chaves: list, nome_usina: str) -> list:
    """As usinas que uma fonte tem e a plataforma deixa FORA do tempo real, quando são esta (08/12/2026, Levi, na Sapopema:
    "apareceu 'Nenhuma fonte de dados chega a esta usina' [...] porquê está aparecendo só três opções de fonte?"). A chave
    "Sapopema (39)" estava ligada e a API PV tem a usina, mas a foto da migração de 11/10 a excluiu do tempo real: o de-para
    só lista o que está no tempo real, e o "Ligar uma fonte" só as linhas dele sem usina no Nexus. Casa pelo nome igual a
    uma chave ou ao nome de exibição dela; sem isso, pelo nome parecido com a usina (nota de 0,75 ou mais)."""
    nomes = {E.norm(c.get(k)) for c in chaves or [] for k in ("usina_supervisorio", "usina_exibicao") if c.get(k)}
    out = []
    for f in fora or []:
        nome = E.texto(f.get("nome")) or E.texto(f.get("chave"))
        if not nome:
            continue
        if E.norm(nome) in nomes or _parecido(nome, nome_usina) >= 0.75:
            quando = str(f.get("decidida_em") or "")[:10]
            out.append({"fonte": f.get("fonte_nome") or f.get("fonte") or "", "nome": nome,
                        "situacao": "nova" if f.get("situacao") == "nova" else "excluida",
                        "desde": f"{quando[8:10]}/{quando[5:7]}/{quando[:4]}" if len(quando) == 10 else ""})
    return out


def _volta(usina=None, ancora: str = "") -> str:
    """A mesma tela, com a busca e os filtros de antes (só os conhecidos, nunca um endereço vindo do formulário)."""
    q = {}
    busca = (request.form.get("q") or "").strip()[:120]
    if busca:
        q["q"] = busca
    filtros = [f for f in request.form.getlist("filtro") if f in dict(FILTROS) and f]
    if filtros:
        q["filtro"] = filtros
    clientes = [c.strip()[:120] for c in request.form.getlist("cliente") if c.strip()][:50]
    if clientes:                                    # vai como parâmetro do endereço (url_for codifica); a tela confere
        q["cliente"] = clientes
    if usina:
        q["usina"] = usina
    return url_for("torre_base.equipamentos", **q) + (f"#{ancora}" if ancora else "")


def _responder(ok: bool, texto: str, status: int = 200, usina=None, ancora: str = ""):
    """Formulário: 303 de volta à usina, com o aviso guardado na sessão. Fetch com JSON: o aviso em JSON."""
    if "application/json" in (request.headers.get("Accept") or ""):
        r = jsonify(ok=ok, aviso=texto if ok else "", erro="" if ok else texto)
        r.status_code = status
        return r
    session[_CHAVE_AVISO] = {"tom": "ok" if ok else "critico", "texto": texto}
    return redirect(_volta(usina, ancora), code=303)


def _ligar_fracttal(srv):
    cfg, f = current_app.config, request.form
    uid = D._id(f.get("usina"))
    if _de_outro_site():
        return _responder(False, "Pedido de outro site: nada foi gravado.", 403, uid)
    acao, chave = f.get("acao"), " ".join(str(f.get("chave") or "").split())
    if uid not in {u["id"] for u in L._usinas(srv)}:
        return _responder(False, "Usina fora do Registro mestre: nada foi gravado.", 400)
    if acao not in ("ligar", "desligar") or not chave:
        return _responder(False, "Escolha o nome do Fracttal: nada foi gravado.", 400, uid, "passo-fracttal")
    nomes, _da_usina, _dono, lido = _fracttal(cfg)
    if not lido:
        return _responder(False, "As bases ainda não foram lidas: em Governança de dados > Ligações, use \"Ler as bases "
                                 "de novo\". Nada foi gravado.", 409, uid, "passo-fracttal")
    if chave not in nomes:
        return _responder(False, f"“{chave}” não está na lista do Fracttal lida pelas Ligações: nada foi gravado.", 400,
                          uid, "passo-fracttal")
    try:
        L.decidir(cfg, acao, L.FRACTTAL, chave=chave, usina_id=uid, quem=_quem())
    except L.DecisaoInvalida as ex:
        return _responder(False, str(ex), 400, uid, "passo-fracttal")
    L.reaplicar(cfg, srv)
    feito = "ligado a esta usina" if acao == "ligar" else "desligado desta usina"
    extra = _refazer_visao(srv, cfg)
    return _responder(True, f"“{chave}” {feito}. Vale já no Nexus; no banco, depois do Publicar no banco (Governança de "
                            f"dados > Ligações entre bases).{extra}", usina=uid, ancora="passo-fracttal")


def _refazer_visao(srv, cfg) -> str:
    """Refaz a visão no formato da aba (o nome no Fracttal ou a potência mudaram fora da estrutura). Grava só se mudou;
    falha aqui não desfaz o que já foi decidido, só avisa."""
    try:
        est = E.ler(*_banco(), forcar=True)
    except Exception as ex:      # noqa: BLE001 — sem banco: não há visão a refazer daqui
        log.error("Equipamentos: a estrutura não foi lida para refazer a visão (%s).", type(ex).__name__)
        return ""
    if not any(s["substitui_aba"] and not s["excluido"] for s in est["supervisorios"]) and not est.get("visao"):
        return ""
    try:
        r = E.republicar_visao(cfg, *_banco(), _info_usinas(srv, cfg), quem_email=_meu_email())
    except E.Recusada as ex:
        return f" A visão no formato da aba não foi refeita: {ex}"
    except Exception as ex:      # noqa: BLE001
        log.error("Equipamentos: a visão não foi refeita (%s: %s).", type(ex).__name__, ex)
        return f" A visão no formato da aba não foi refeita ({type(ex).__name__}): tente de novo pelo botão da tela."
    return f" A visão no formato da aba foi refeita ({r['visao_linhas']} linhas)." if r.get("visao_mudou") else ""


def _visao(srv):
    """POST do botão "Refazer a visão": o Registro mestre (nome, cliente, potência) mudou e nenhuma estrutura foi salva."""
    uid = D._id(request.form.get("usina"))
    if _de_outro_site():
        return _responder(False, "Pedido de outro site: nada foi gravado.", 403, uid)
    try:
        texto = _refazer_visao(srv, current_app.config).strip() or "A visão no formato da aba já estava em dia."
    except Exception as ex:      # noqa: BLE001 — banco fora
        return _responder(False, f"Não consegui ler a estrutura no banco ({type(ex).__name__}).", 503, uid)
    return _responder(not texto.startswith("A visão no formato da aba não"), texto, usina=uid)


def _chave(srv):
    cfg, f = current_app.config, request.form
    uid = D._id(f.get("usina"))
    if _de_outro_site():
        return _responder(False, "Pedido de outro site: nada foi gravado.", 403, uid)
    if uid not in {u["id"] for u in L._usinas(srv)}:
        return _responder(False, "Usina fora do Registro mestre: nada foi gravado.", 400)
    acao = f.get("acao")
    try:
        base, sessao = _banco()
        info = _info_usinas(srv, cfg)
        if acao == "ligar":
            chave = f.get("chave_nova") or f.get("chave") or ""
            grupo = E.aba_equipamentos(base, sessao)["chaves"].get(E.texto(chave))
            r = E.ligar_supervisorio(uid, chave, cfg, base, sessao, quem_email=_meu_email(),
                                     exibicao_aba=(grupo or {}).get("usina", ""), info=info)
            na_aba = grupo is not None
            texto = (f"Chave “{E.texto(chave)}” {'ligada' if r['novo'] else 'já estava ligada'} a esta usina."
                     + ("" if na_aba else " Ela não está na aba Equipamentos: confira se é o nome exato que o "
                                          "supervisório usa."))
        elif acao == "desligar":
            r = E.desligar_supervisorio(D._id(f.get("supervisorio_id")), uid, cfg, base, sessao,
                                        quem_email=_meu_email(), info=info)
            texto = (f"Chave “{r['chave']}” desligada."
                     + (f" {r['inversores_sem_chave']} inversor(es) ficaram sem chave e sem o nome no supervisório "
                        "(o da fonte desligada): escolha a chave e o inversor da fonte nova para eles na estrutura e "
                        "salve." if r["inversores_sem_chave"] else "")
                     + (f" A chave da usina (UFV e cabines) passou a ser “{r['nova_principal']}”."
                        if r["nova_principal"] else ""))
        else:
            return _responder(False, "Ação desconhecida: nada foi gravado.", 400, uid)
        if r.get("por_tras"):
            texto += " " + E.TEXTO_POR_TRAS
    except E.Recusada as ex:
        return _responder(False, str(ex), 409, uid, "passo-chave")
    except Exception as ex:      # noqa: BLE001 — a gravação ou a conferência falhou: a tela diz, nada some calado
        log.error("Equipamentos: a chave não foi gravada (%s: %s).", type(ex).__name__, ex)
        return _responder(False, f"A gravação no banco falhou ({type(ex).__name__}). Recarregue: se a chave não mudou, "
                                 "tente de novo.", 500, uid, "passo-chave")
    return _responder(True, texto, usina=uid, ancora="passo-chave")


def _ligar_aba(srv):
    """POST do "Ligar pela aba Equipamentos" (13/10/2026): a proposta de agora (relida, nunca a da página) e uma gravação
    só. O que ficou de fora segue listado na tela, com o motivo."""
    cfg = current_app.config
    if _de_outro_site():
        return _responder(False, "Pedido de outro site: nada foi gravado.", 403)
    try:
        base, sessao = _banco()
        aba = E.aba_equipamentos(base, sessao)
        if aba.get("erro"):
            return _responder(False, f"Não consegui ler a aba Equipamentos ({aba['erro']}): nada foi gravado.", 503)
        est = E.ler(base, sessao, forcar=True)
        if est.get("erro"):
            return _responder(False, "Não consegui ler a estrutura no banco: nada foi gravado.", 503)
        usinas = _usinas(srv)
        proposta = E.proposta_pela_aba(aba["chaves"], L.ler(cfg), est, {u["id"] for u in usinas})
        if not proposta["ligar"]:
            return _responder(True, "Nada novo para ligar pela aba: as chaves que ligam sozinhas já estão ligadas.")
        r = E.ligar_pela_aba(proposta, aba["chaves"], cfg, base, sessao, quem_email=_meu_email(),
                             info=_info_usinas(srv, cfg, usinas))
    except E.Recusada as ex:
        return _responder(False, str(ex), 409)
    except Exception as ex:      # noqa: BLE001 — a gravação ou a conferência falhou: a tela diz, nada some calado
        log.error("Equipamentos: a ligação pela aba não foi gravada (%s: %s).", type(ex).__name__, ex)
        return _responder(False, f"A gravação no banco falhou ({type(ex).__name__}). Recarregue e veja o que ficou "
                                 "ligado antes de tentar de novo.", 500)
    strings = f"{r['strings']:,}".replace(",", ".")
    texto = (f"Ligado pela aba Equipamentos: {r['chaves']} chave(s) em {r['usinas']} usina(s), com {r['cabines']} "
             f"cabine(s), {r['inversores']} inversor(es) e {strings} strings esperadas, a potência e os nomes no "
             "supervisório da aba.")
    if r["puladas"]:
        texto += (f" {len(r['puladas'])} usina(s) já tinham estrutura gravada à mão e ficaram como estavam (use o "
                  "\"Trazer da aba\" nelas).")
    if r["avisos"]:
        texto += f" Avisos: {'; '.join(r['avisos'][:5])}."
    if proposta["fora"]:
        texto += f" {len(proposta['fora'])} chave(s) da aba não ligam sozinhas: a lista e o motivo estão na tela."
    return _responder(True, texto)


def _salvar(srv):
    cfg = current_app.config
    if _de_outro_site():
        return jsonify(ok=False, erro="Pedido de outro site: nada foi gravado."), 403
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict):
        return jsonify(ok=False, erro="Pedido sem os dados da estrutura: nada foi gravado."), 400
    uid = D._id(dados.get("usina_id"))
    if uid not in {u["id"] for u in L._usinas(srv)}:
        return jsonify(ok=False, erro="Usina fora do Registro mestre: nada foi gravado."), 400
    try:
        base, sessao = _banco()
        info = _info_usinas(srv, cfg)
        r = E.salvar_usina(uid, dados, str(dados.get("selo") or ""), cfg, base, sessao, quem_email=_meu_email(),
                           info=info)
    except E.Recusada as ex:
        return jsonify(ok=False, erro=str(ex)), 409
    except Exception as ex:      # noqa: BLE001
        log.error("Equipamentos: a estrutura da usina %s não foi gravada (%s: %s).", uid, type(ex).__name__, ex)
        return jsonify(ok=False, erro=f"A gravação no banco falhou ({type(ex).__name__}). Recarregue a página: se a "
                                      "estrutura não mudou, tente de novo."), 500
    n = r["mudancas"]
    if not n:
        aviso = "Nada mudou: a estrutura já estava assim."
    elif r.get("por_tras"):
        aviso = f"Salvo: {n} mudança{'s' if n > 1 else ''}. {E.TEXTO_POR_TRAS}"
    else:
        aviso = f"Salvo: {n} mudança{'s' if n > 1 else ''} gravada{'s' if n > 1 else ''} no banco."
    aba = E.aba_equipamentos(base, sessao)
    chaves_aba = None if aba.get("erro") else aba["chaves"]
    # o Salvar passa a valer na Sala sozinho quando a usina pode (24/11/2026, o Nexus como fonte única: sem a marca
    # "No lugar da aba" à mão, que ficava escondida e deixou a Petrolina 2 com 13 strings na Sala depois do Salvar)
    pendentes = []
    try:
        v = E.valer_prontas(cfg, base, sessao, info=info, aba_chaves=chaves_aba, usinas={uid}, quem_email=_meu_email())
        pendentes = list(dict.fromkeys(_motivo_curto(t) for t in v["pendentes"].get(uid) or []))
    except Exception as ex:      # noqa: BLE001 — o que foi salvo fica; a próxima abertura da tela confere de novo
        log.error("Equipamentos: a usina %s foi salva, mas a conferência para valer pelo Nexus falhou (%s: %s).",
                  uid, type(ex).__name__, ex)
    est = E.ler(base, sessao)
    usina = E.da_usina(est, uid)
    # desde 29/11/2026 a plataforma e o gêmeo leem o cadastro só do Nexus (a visão total, de toda usina com chave): o que
    # se salva aqui vale na Sala de qualquer jeito. O "ainda vale pela aba" deixou de ser verdade (07/12/2026, o Levi o
    # viu na Boa Esperança do Sul); a diferença com a aba antiga é só para conferir, no "Conferir no Nexus"
    if usina["supervisorios"]:
        aviso += (" Vale na Sala de controle, no tempo real e no gêmeo: a plataforma pega "
                  + ("assim que o banco gravar." if r.get("por_tras") else "no próximo minuto."))
        if pendentes:
            aviso += " Difere da aba antiga em: " + "; ".join(pendentes[:3]) + " (confira em Conferir no Nexus)."
    cmp = E.comparar_usina(usina, info.get(uid), chaves_aba) if chaves_aba is not None else {}
    fora = E.fora_da_aba(usina, cmp)
    return jsonify(ok=True, aviso=aviso, resumo=E.resumo(usina), editor=editor_dados(usina), comparacao=cmp,
                   fora_da_aba=fora, pendentes=pendentes)


def _ativos():
    uid = D._id(request.args.get("usina"))
    if not uid:
        return jsonify(ativos=[], erro="Usina não informada.")
    try:
        base, sessao = _banco()
    except Exception as ex:      # noqa: BLE001
        return jsonify(ativos=[], erro=f"{type(ex).__name__}: {str(ex)[:160]}")
    return jsonify(E.ativos_da_usina(base, sessao, uid))


# ── o de-para do tempo real (20/10/2026) ─────────────────────────────────────────────────────────────────────────────
# O "Modo de-para" do tempo real e a Base · De-para de equipamentos (telas da plataforma de Performance, abertas dentro do
# Nexus pela porta única, na MESMA origem) leem e gravam a estrutura por aqui. O livro é do Nexus: a troca integral sob
# a trava deste processo não aceita um segundo escritor, então a plataforma manda só o remendo e o Nexus calcula o kWp
# com o Registro mestre DESTA máquina (o mesmo que a tela Equipamentos mostra). Quem abre a tela (`pode_abrir`), só da mesma
# origem (`_de_outro_site`, inclusive o GET: é a rota que o fetch da página chama), JSON nos dois sentidos. O formato é o
# contrato com a plataforma: `nexus/cadastro/CLAUDE.md`, seção "De-para do tempo real".
def _recusa_json(motivo: str, status: int, usina_id=None, usina_supervisorio: str = ""):
    """`{ok: false, motivo}`; a recusa que é de UMA usina leva também `usina_id` e `usina_supervisorio` da culpada
    (20/10/2026): o pedido leva até 50 chaves de várias usinas, e a tela tira só a culpada do lote e reenvia o resto."""
    corpo = {"ok": False, "motivo": motivo}
    if usina_id is not None or usina_supervisorio:
        corpo.update(usina_id=usina_id, usina_supervisorio=usina_supervisorio or "")
    r = jsonify(**corpo)
    r.status_code = status
    return r


def _depara_estado(srv):
    """`GET /t/base/equipamentos/depara/estado?chaves=A|B` (ou `?usinas=93,108`): a usina inteira de cada chave, com o
    selo, o kWp do Registro mestre e de onde veio, as chaves, as cabines e os inversores. O livro como o banco tem agora
    (nunca a cópia de 1 minuto): o selo que sai daqui é o que o salvar confere, e a cópia de antes de uma gravação de
    outra máquina daria 409 em seguida. Conferido pela marca do livro (`E.ler_conferido`, 11/11/2026): as linhas só são
    relidas quando ele mudou."""
    if _de_outro_site():
        return _recusa_json("Pedido de outro site.", 403)
    chaves = [E.texto(c) for c in str(request.args.get("chaves") or "").split("|") if E.texto(c)]
    pedidas = [x.strip() for x in str(request.args.get("usinas") or "").split(",") if x.strip()]
    if not chaves and not pedidas:
        return _recusa_json("Diga as chaves do supervisório (?chaves=A|B) ou as usinas (?usinas=93,108).", 400)
    if len(chaves) > E.MAX_ESTADO or len(pedidas) > E.MAX_ESTADO:
        return _recusa_json(f"No máximo {E.MAX_ESTADO} chaves e {E.MAX_ESTADO} usinas por pedido.", 400)
    try:
        base, sessao = _banco()
        est = E.ler_conferido(base, sessao)
    except Exception as ex:      # noqa: BLE001 — sem banco
        return _recusa_json(f"Não consegui ler a estrutura no banco ({type(ex).__name__}).", 503)
    if est.get("erro"):
        return _recusa_json("Não consegui ler a estrutura no banco: sem ela o selo não vale. Tente de novo.", 503)
    info = _info_usinas(srv, current_app.config)
    uids, sem = E.usinas_das_chaves(est, chaves, set(info))
    fora, ordem = [], []
    for x in pedidas:
        uid = D._id(x)
        if uid not in info:
            fora.append(x)
        elif uid not in ordem:
            ordem.append(uid)
    ordem += [u for u in uids if u not in ordem]
    # `gravando` (2ª revisão final, 21/10/2026): há gravação do livro em curso neste processo. Depois do estouro de 180 s
    # ou do 502/504 do proxy o pedido abandonado continua aqui, e o estado de agora ainda é o de antes: a tela espera o
    # `gravando` cair antes de concluir "está como antes" (sem isso ela guardava o selo velho e o 2º Salvar levava 409)
    return jsonify(ok=True, usinas=[E.estado_da_usina(est, uid, info[uid]) for uid in ordem], chaves_sem_usina=sem,
                   usinas_fora_do_registro=fora, gravando=E.gravando())


def _irmas_da_aba(aba_chaves: dict | None, cfg, info: dict) -> dict | None:
    """{usina_id: [chaves da aba]}: a que usina cada chave da aba pertence pela regra do "Ligar pela aba" (a Usina
    Fractall dela no de-para do Fracttal das Ligações, sem chutar), como se o livro estivesse vazio. O salvar recusa a
    usina que tem na aba uma chave assim fora do Nexus e fora do pedido (2ª revisão final, 21/10/2026: a Coração 2 salva
    sozinha dividia o Registro só pelas strings dela). Sem a aba ou sem as Ligações, None (não confere)."""
    if aba_chaves is None:
        return None
    try:
        return E.proposta_pela_aba(aba_chaves, L.ler(cfg), {"supervisorios": [], "cabines": [], "inversores": []},
                                   set(info))["ligar"]
    except Exception as ex:      # noqa: BLE001 — as Ligações ilegíveis não seguram o de-para; o log diz
        log.warning("Equipamentos: as Ligações não foram lidas para o de-para (%s: %s).", type(ex).__name__, ex)
        return None


def _pede_codigo(itens) -> bool:
    return any(isinstance(i, dict) and (i.get("codigo_fracttal") or i.get("cabine_codigo_fracttal"))
               for it in itens if isinstance(it, dict) and isinstance(it.get("inversores"), list)
               for i in it["inversores"])


def _depara_salvar(srv):
    """`POST /t/base/equipamentos/depara/salvar` (JSON `{itens: [...]}`): o remendo do modo de-para
    (`estrutura_usina.salvar_depara`). Recusa com `{ok: false, motivo}` e o HTTP da recusa (o selo velho, 409), mais
    `usina_id`/`usina_supervisorio` quando a recusa é de uma usina só. Os `avisos` vão como `{usina_id,
    usina_supervisorio, tipo, texto}` (`estrutura_usina.TIPOS_AVISO`) e a `marcacao` diz, chave a chave, se passou a
    valer no lugar da aba e, se não, por quê."""
    cfg = current_app.config
    if _de_outro_site():
        return _recusa_json("Pedido de outro site: nada foi gravado.", 403)
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict) or not isinstance(dados.get("itens"), list):
        return _recusa_json("Pedido sem os itens do de-para: nada foi gravado.", 400)
    try:
        with E.em_curso():                # o estado diz `gravando` enquanto este pedido roda (a tela espera)
            base, sessao = _banco()
            info = _info_usinas(srv, cfg)
            dim = E.dimensao(base, sessao)
            if _pede_codigo(dados["itens"]) and dim.get("erro") and not dim["por_codigo"]:
                return _recusa_json("Não consegui ler a dimensão de equipamento do Nexus: sem ela o código do Fracttal "
                                    "não se confere. Nada foi gravado.", 503)
            # a aba que não se leu (sem nenhuma cópia) vai como None, não como vazia: o salvar não marca a chave da UFV
            # e das cabines sem comparar e diz por quê; vazia diria "a chave não está na aba", que é outra coisa
            aba = E.aba_equipamentos(base, sessao)
            aba_chaves = aba.get("chaves") if aba.get("chaves") or not aba.get("erro") else None
            r = E.salvar_depara(dados["itens"], cfg, base, sessao, info=info, por_codigo=dim["por_codigo"],
                                aba_chaves=aba_chaves, quem_email=_meu_email(),
                                irmas_da_aba=_irmas_da_aba(aba_chaves, cfg, info))
    except E.Recusada as ex:
        return _recusa_json(str(ex), ex.status, ex.usina_id, ex.usina_supervisorio)
    except GravacaoRecusada as ex:
        return _recusa_json(f"O banco recusou a gravação ({ex}): nada foi gravado.", 409)
    except Exception as ex:      # noqa: BLE001 — a gravação ou a conferência falhou: a tela diz, nada some calado
        log.error("Equipamentos: o de-para do tempo real não foi gravado (%s: %s).", type(ex).__name__, ex)
        return _recusa_json(f"A gravação no banco falhou ({type(ex).__name__}). Leia o estado de novo: se nada mudou, "
                            "tente outra vez.", 500)
    return jsonify(ok=True, usinas=r["usinas"], kwp={str(k): v for k, v in r["kwp"].items()},
                   visao_mudou=r["visao_mudou"], erros=[], avisos=r["avisos"], mudancas=r["mudancas"],
                   cabines_excluidas=r["cabines_excluidas"], marcacao=r["marcacao"])


# ── o De-para das fontes na aba De-para (13/11/2026) ─────────────────────────────────────────────────────────────────
# Levi: "o equipamentos das usinas tem que ser junto do de para de equipamentos, pois um complementa o outro". Os cartões
# da usina aberta (uma fonte por cartão, o que ela manda de um lado e o cadastro do outro) vêm por fetch, depois da página:
# a usina da plataforma pode levar segundos (a tabela do ciclo dela), e a lista não espera por isso. Só leitura pela ponte
# (depara_fontes.py). Decidir um par é no próprio cartão desde 10/12/2026 (o "Ligar a…" escolhe um inversor da tabela e o
# Salvar da estrutura grava); a janela da plataforma (`_janela_depara`) ficou sem botão que a abra.
def _fontes_json(srv):
    if _de_outro_site():
        return _recusa_json("Pedido de outro site.", 403)
    uid = D._id(request.args.get("usina"))
    if uid not in {u["id"] for u in L._usinas(srv)}:
        return _recusa_json("Usina fora do Registro mestre.", 400)
    cfg, forcar = current_app.config, request.args.get("forcar") == "1"
    est, _aba = _leituras()
    if est.get("erro"):
        return _recusa_json("Não consegui ler a estrutura no banco: sem ela as fontes não se ligam à usina.", 503)
    lista = DF.ler_lista(cfg, forcar=forcar)
    if lista.get("erro"):
        r = jsonify(ok=False, motivo=f"O de-para da plataforma não foi lido: {lista['erro']}.", cartoes=[])
        r.status_code = 502
        return r
    por, _sem = DF.por_usina(lista, est)
    cartoes = DF.cartoes(cfg, por.get(uid, []), E.da_usina(est, uid), forcar=forcar)
    r = jsonify(ok=True, cartoes=cartoes, lido_em=_hora(lista.get("lido_em")))
    r.headers["Cache-Control"] = "no-store"
    return r


def _janela_depara():
    """`GET /t/base/equipamentos/fontes/janela?editar=<fonte>|<id>`: a tela De-para da PLATAFORMA (`/admin/de-para`, o
    editor da usina aberto direto, `?janela=1` sem a moldura dela) numa página do Nexus que cabe numa janela por cima de
    Equipamentos. Sem o base.html: a casca do Nexus não se deixa emoldurar (base.html), e esta página existe só para isso.
    O passe é o da porta única (60 s, uma vez, quem está logado); a plataforma confere de novo."""
    from ..performance import porta
    from ..torres.moldura import _passe, estado_da_porta
    editar = str(request.args.get("editar") or "")
    # a usina aberta no Nexus (07/12/2026, Levi: "Você clica em ligar a e aparece uma janela pequena onde não tem nem o
    # nome da UFV filtrado"): a plataforma põe o nome na busca da lista e escolhe a usina quando o nome bate
    usina = " ".join(str(request.args.get("usina") or "").split())[:120]
    fonte, _, id_ = editar.partition("|")
    estado = estado_da_porta()
    ctx = {"recusa": "", "passe": None, "plataforma": estado["plataforma"]}
    if not estado["ligada"]:
        ctx["recusa"] = f"A tela da plataforma não abre neste servidor: {estado['motivo']}."
    elif not fonte or not id_ or len(editar) > 200:
        ctx["recusa"] = "Diga a fonte e a usina da fonte."
    else:
        q = {"janela": "1", "editar": editar}
        if usina:
            q["usina"] = usina
        destino = porta.destino_permitido("/admin/de-para?" + urlencode(q))
        if not destino:
            ctx["recusa"] = "Esse endereço não é uma tela da plataforma."
        else:
            ctx["passe"] = _passe(destino)
    resp = make_response(render_template("cadastro/depara_janela.html", **ctx), 200 if ctx["passe"] else 400)
    resp.headers["Cache-Control"] = "no-store"      # o passe leva o e-mail e vale uma vez
    return resp


def _passe_ligar():
    """`POST /t/base/equipamentos/fontes/passe`: o passe para a tabela dos inversores gravar a ligação na plataforma
    (17/11/2026, Levi, na Rio do Peixe I e II: "esse ligar aí só aparece que não está ligado no tempo real e não deixa a
    pessoa fazer uma ligação real"). Até aqui escolher na coluna "Na fonte" só punha o nome no Equipamento Supervisório do
    Nexus, e o tempo real não via: a plataforma liga o inversor da fonte ao do cadastro pelo livro dela (`nexus_depara`,
    o id da fonte → o nome do cadastro), e lia a aba, não o Nexus, para a chave. A ligação de verdade é a mesma do editor
    De-para da plataforma (`/api/admin/de-para/decidir`), feita pelo navegador de quem está na tela: o passe da porta
    única (60 s, uma vez, quem está logado) abre a sessão da plataforma, como a janela "Ligar a…", e o fetch grava. A
    ponte (a chave de leitura) continua só de leitura. O JSON diz os dois endereços, na base da plataforma."""
    from ..performance import porta
    from ..torres.moldura import _passe, estado_da_porta
    if _de_outro_site():
        return _recusa_json("Pedido de outro site.", 403)
    estado = estado_da_porta()
    if not estado["ligada"]:
        return _recusa_json(f"A plataforma não abre neste servidor: {estado['motivo']}. A ligação se faz pelo "
                            "\"Abrir na plataforma\" do cartão da fonte.", 409)
    destino = porta.destino_permitido("/admin/de-para")
    if not destino:
        return _recusa_json("O De-para de equipamentos não é uma tela da plataforma neste Nexus.", 409)
    base = estado["plataforma"]
    # o "Desconsiderar" do inversor da fonte (10/12/2026, o INVERSOR04 substituído da Segredo 1.3): a mesma rota do
    # Modo de-para da plataforma, gravada no estado dela, pela mesma sessão do passe
    r = jsonify(ok=True, passe=_passe(destino), entrar=f"{base}/painel/nexus/entrar",
                decidir=f"{base}/api/admin/de-para/decidir", desconsiderar=f"{base}/api/admin/de-para/desconsiderar")
    r.headers["Cache-Control"] = "no-store"         # o passe leva o e-mail e vale uma vez
    return r


TELA = "base/equipamentos"


def pode_abrir() -> bool:
    """Quem abre (e grava) Metas e equipamentos: o administrador e, desde 25/11/2026, quem tem a tela liberada no setor
    (`setor_telas.acesso`): o dono é o setor Performance (`Tela.do_setor`), e Base → Acessos pode marcá-la para outro.
    Levi, 25/11/2026: "Expõe as 43 usinas de fora para o time de Performance" e "a pessoa clica, ela vai poder ver as
    metas das usinas, vai poder ver os equipamentos das usinas e vai poder fazer o de para ali". Até ali, só administrador
    (o `_tela` do cadastro). O portão por setor desligado não abre para quem não é administrador (sem setor, sem tela)."""
    if session.get("admin"):
        return True
    from ..auth import setor_telas as ST
    ac = ST.acesso()
    return bool(ac.get("setor")) and TELA in (ac.get("telas") or set())


def _tela_aberta(titulo):
    """O `_tela` do cadastro (cadastro ligado; sem a chave, a tela diz o que falta) com o portão de `pode_abrir`."""
    from functools import wraps

    def deco(fn):
        @wraps(fn)
        def envolta(*a, **k):
            if not pode_abrir():
                return render_template("cadastro/sem_permissao.html", titulo=titulo,
                                       email=(session.get("usuario") or {}).get("email", "")), 403
            try:
                srv = servico()
            except SemCadastro as e:
                return render_template("cadastro/sem_chave.html", titulo=titulo, motivo=str(e))
            return fn(srv, *a, **k)
        return envolta
    return deco


def _kwp_digitado(v):
    """"6.629,56" / "6629,56" / "6629.56" → 6629.56; "1.200" e "6.629" → 1200 e 6629 (o ponto de milhar do pt-BR: o
    teste pegou "1.200" lido como 1,2 kWp); vazio, zero ou letra → None."""
    s = str(v or "").strip().replace(" ", "")
    if not s:
        return None
    if "," in s or re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
        s = s.replace(".", "").replace(",", ".")
    try:
        x = float(s)
    except ValueError:
        return None
    return x if x > 0 else None


def _resolver_post(srv):
    """POST do Resolver (JSON): {usina, tema, chave, acao: "kwp"|"confirmar", kwp?}. A tabela é refeita aqui, com o que o
    banco tem agora: a diferença que mudou (ou já foi resolvida) desde que a tela abriu não grava (a chave não acha)."""
    if _de_outro_site():
        return jsonify(ok=False, erro="Pedido de outro site: nada foi gravado."), 403
    d = request.get_json(silent=True) or {}
    uid, tema, ch, acao = D._id(d.get("usina")), str(d.get("tema") or ""), str(d.get("chave") or ""), d.get("acao")
    cfg = current_app.config
    est, aba = _leituras(forcar=True)
    if est.get("erro"):
        return jsonify(ok=False, erro="Sem a leitura da estrutura no banco: nada foi gravado. Tente de novo."), 503
    usinas = _usinas(srv)
    nome_usina = {u["id"]: u["titulo"] for u in usinas}
    dp = DF.resumo(DF.ler_lista(cfg), est)
    v = _virada(est, aba, nome_usina, {u["id"]: u for u in usinas}, dp, CR.confirmadas(CR.ler(forcar=True)["linhas"]))
    x = next((x for t in v["temas"] if t["id"] == tema for x in t["usinas"]
              if x["id"] == uid and x["diferenca_chave"] == ch), None)
    if not x:
        return jsonify(ok=False, erro="Esta diferença mudou ou já foi resolvida desde que a tela abriu: recarregue a "
                                      "página."), 409
    r = x["resolver"]
    if acao == "confirmar":
        if r.get("tipo") != "confirmar" or r["check"]["estado"] == "erro":
            return jsonify(ok=False, erro=r["check"]["texto"] if r.get("check") else "Esta diferença não se confirma "
                                                                                     "daqui."), 409
        try:
            CR.confirmar(uid, tema, ch, session.get("usuario"), pode_abrir())
        except CR.Recusada as ex:
            return jsonify(ok=False, erro=str(ex)), 403
        except Exception as ex:  # noqa: BLE001
            log.error("Equipamentos: a confirmação da usina %s não foi gravada (%s: %s).", uid, type(ex).__name__, ex)
            return jsonify(ok=False, erro=f"A gravação no banco falhou ({type(ex).__name__}): tente de novo."), 500
        return jsonify(ok=True, aviso=f"Confirmado: {x['titulo']} sai desta lista. Nada mudou no cadastro nem na Sala.")
    if acao != "kwp" or r.get("tipo") != "kwp":
        return jsonify(ok=False, erro="Ação desconhecida: nada foi gravado."), 400
    # o kWp grava no Registro mestre: só o administrador (Levi, 30/11/2026: "só admin grava o kWp")
    if not session.get("admin"):
        return jsonify(ok=False, erro="Só o administrador grava o kWp no Registro mestre."), 403
    kwp = _kwp_digitado(d.get("kwp"))
    if kwp is None:
        return jsonify(ok=False, erro="Escreva o kWp da usina (um número maior que zero)."), 400
    soma = r["soma_kwp"]
    if abs(kwp - soma) / soma > E.KWP_USINA_TOLERANCIA:
        return jsonify(ok=False, erro=f"{_kwp_txt(kwp)} kWp fica {abs(kwp - soma) / soma * 100:.0f}% longe da soma dos "
                                      f"{r['n_inv']} inversores ({_kwp_txt(soma)} kWp): se este é o certo, corrija os "
                                      "inversores primeiro."), 409
    reg = srv.registro("usinas", str(uid))
    if reg is None:
        return jsonify(ok=False, erro="A usina não está no Registro mestre: nada foi gravado."), 409
    res = srv.salvar("usinas", str(uid), {"potencia_real": _mwp_txt(kwp)}, reg.versao, quem=_quem())
    if not res.ok:
        erro = "; ".join(str(e) for e in (res.erros or {}).values()) or "a ficha não foi gravada"
        return jsonify(ok=False, erro=f"O Registro mestre não gravou: {erro}"), 409
    aviso = (f"Salvo no Registro mestre: {x['titulo']}, Potência real de {r['antes_mwp']} para {_mwp_txt(kwp)} MWp.")
    # a conferência da usina, na hora (como o Salvar da Base): com o kWp batendo, ela passa a valer pelo Nexus e a visão
    # é refeita com o kWp novo; a plataforma pega no próximo minuto
    try:
        base, sessao = _banco()
        chaves_aba = None if aba.get("erro") else aba["chaves"]
        vv = E.valer_prontas(cfg, base, sessao, info=_info_usinas(srv, cfg), aba_chaves=chaves_aba, usinas={uid},
                             quem_email=_meu_email())
        if uid in vv["pendentes"]:
            _VIRADA["pendentes"][uid] = vv["pendentes"][uid]
            aviso += " A usina segue na lista: " + "; ".join(dict.fromkeys(_motivo_curto(t) for t in vv["pendentes"][uid]))[:300] + "."
        else:
            _VIRADA["pendentes"].pop(uid, None)
            aviso += " A usina sai da lista, e a Sala pega o kWp novo no próximo minuto."
    except Exception as ex:      # noqa: BLE001 — o Registro já foi salvo; a próxima abertura da tela confere de novo
        log.error("Equipamentos: o kWp da usina %s foi salvo, mas a conferência falhou (%s: %s).", uid,
                  type(ex).__name__, ex)
        aviso += " A conferência da usina não rodou agora; a próxima abertura da tela refaz."
    return jsonify(ok=True, aviso=aviso)


def registrar_equipamentos(bp) -> None:
    """Pendura a tela na torre Base (`/t/base/equipamentos`), vencendo o placeholder, e as ações dela."""
    bp.record_once(lambda estado: _virar_ao_subir(estado.app))
    @bp.route("/equipamentos")
    @_tela_aberta(TITULO)
    def equipamentos(srv):
        return render_template("cadastro/equipamentos.html", **contexto(srv, current_app.config, request.args))

    @bp.route("/equipamentos/resolver", methods=["POST"])
    @_tela_aberta(TITULO)
    def equipamentos_resolver(srv):
        return _resolver_post(srv)

    @bp.route("/equipamentos/fracttal", methods=["POST"])
    @_tela_aberta(TITULO)
    def equipamentos_fracttal(srv):
        return _ligar_fracttal(srv)

    @bp.route("/equipamentos/chave", methods=["POST"])
    @_tela_aberta(TITULO)
    def equipamentos_chave(srv):
        return _chave(srv)

    @bp.route("/equipamentos/visao", methods=["POST"])
    @_tela_aberta(TITULO)
    def equipamentos_visao(srv):
        return _visao(srv)

    @bp.route("/equipamentos/ligar-aba", methods=["POST"])
    @_tela_aberta(TITULO)
    def equipamentos_ligar_aba(srv):
        return _ligar_aba(srv)

    @bp.route("/equipamentos/salvar", methods=["POST"])
    @_tela_aberta(TITULO)
    def equipamentos_salvar(srv):
        return _salvar(srv)

    @bp.route("/equipamentos/ativos")
    @_tela_aberta(TITULO)
    def equipamentos_ativos(srv):  # noqa: ARG001 — o decorador garante o acesso e o cadastro
        return _ativos()

    @bp.route("/equipamentos/depara/estado")
    @_tela_aberta(TITULO)
    def equipamentos_depara_estado(srv):
        return _depara_estado(srv)

    @bp.route("/equipamentos/depara/salvar", methods=["POST"])
    @_tela_aberta(TITULO)
    def equipamentos_depara_salvar(srv):
        return _depara_salvar(srv)

    @bp.route("/equipamentos/fontes")
    @_tela_aberta(TITULO)
    def equipamentos_fontes(srv):
        return _fontes_json(srv)

    @bp.route("/equipamentos/fontes/janela")
    @_tela_aberta(TITULO)
    def equipamentos_fontes_janela(srv):  # noqa: ARG001 — o decorador garante o acesso
        return _janela_depara()

    @bp.route("/equipamentos/fontes/passe", methods=["POST"])
    @_tela_aberta(TITULO)
    def equipamentos_fontes_passe(srv):  # noqa: ARG001 — o decorador garante o acesso
        return _passe_ligar()
