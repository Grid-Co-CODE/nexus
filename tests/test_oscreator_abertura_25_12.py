"""A abertura do OS Creator (25/12/2026, Levi: "não está aparecendo a barra de carregamento desse início. E ele só expande as
outras abas disponíveis clicáveis só depois que carrega o início [...] Ele já é para expandir e aí já vai carregando o início
ali por fora") e o Nexus Pocket só no menu do celular ("ele deve ficar visível só na visão do celular").

O que se vê (o menu abrindo no clique, a barra que segue de uma página à outra) se prova no navegador; aqui, as contas da barra
no node, onde o script entra e que o abas.js que a ponte entrega pega a barra da página."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from nexus.torres import descobrir_torres, montar_menu

RAIZ = Path(__file__).resolve().parents[1] / "nexus"
JS = RAIZ / "static" / "os-abertura.js"


def _node(expr: str):
    if not shutil.which("node"):
        pytest.skip("sem node")
    r = subprocess.run(["node", "-e", f"const A=require({json.dumps(str(JS))});console.log(JSON.stringify({expr}))"],
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_a_barra_anda_sempre_para_a_frente_e_nao_chega_a_100_sozinha():
    v = _node("[0,1500,3000,6000,60000,600000].map(ms=>A.quanto(ms,3000))")
    assert v[:3] == [0, 45, 90] and v == sorted(v) and v[-1] <= 99         # os 100% são da tela pronta
    assert _node("A.quanto(-50,3000)") == 0                                # o relógio do computador que voltou um pouco
    assert _node("[A.media(null,2000),A.media(1000,2000)]") == [2000, 1400]


@pytest.mark.parametrize("caminho, torre, tela", [
    ("/t/os/inicio", "/t/os/", "inicio"), ("/t/os/historico", "/t/os/", "historico"), ("/nexus/t/os/pcm", "/nexus/t/os/", "pcm"),
    ("/t/os/pocket", "/t/os/", ""), ("/t/pcm/quadro", "/t/os/", ""), ("/os/historico", "/t/os/", ""),
    ("/t/os/inicio", "/nexus/t/os/", ""), ("/", "/t/os/", "")])
def test_so_as_telas_do_os_creator_mostram_a_barra(caminho, torre, tela):
    assert _node(f"A.telaDo({json.dumps(caminho)},{json.dumps(torre)})") == tela


def test_toda_tela_do_nexus_leva_o_script_e_a_do_os_creator_comeca_a_barra(logado):
    fora = logado.get("/t/engenharia/fmea").get_data(as_text=True)
    assert fora.count("os-abertura.js") == 1 and "NexusAbertura.chegar" not in fora
    inicio = logado.get("/t/os/inicio").get_data(as_text=True)
    assert inicio.count("os-abertura.js") == 1                             # uma vez só, logo depois da moldura e sem `defer`
    assert inicio.index('class="os-moldura"') < inicio.index("os-abertura.js") < inicio.index("NexusAbertura.chegar(")
    assert '"o OS Creator", "/os/"' in inicio
    assert '"Hist\\u00f3rico de OS", "/os/historico"' in logado.get("/t/os/historico").get_data(as_text=True)


def test_a_tela_que_abre_na_casca_segue_com_a_barra_da_pagina(logado):
    js = (RAIZ / "torres/oscreator/os_creator/os_web/static/abas.js").read_text(encoding="utf-8")
    assert "window.parent.NexusAbertura.entregar()" in js
    assert "OsCarga.barra(casa, OsCarga.chave(a.url), de)" in js            # o 3º argumento: a barra que já andava
    assert "entregar: function" in JS.read_text(encoding="utf-8")


def test_o_pocket_so_no_menu_do_celular(logado):
    # desde 27/12/2026 ele é o Nexus de celular: um item à parte, embaixo do Início, fora da área do OS Creator
    assert "pocket" not in {s["id"] for t in montar_menu(descobrir_torres(), None) if t["id"] == "os" for s in t["telas"]}
    menu = logado.get("/t/os/inicio").get_data(as_text=True).split('<nav class="menu"', 1)[1].split("</nav>", 1)[0]
    assert menu.count("/t/os/pocket") == 1
    assert menu.index('href="/"') < menu.index('class="item-inicio item-pocket" href="/t/os/pocket"') < menu.index('data-torre="')
    assert "@media (min-width:821px){.item-inicio.item-pocket{display:none!important}}" in (RAIZ / "static/nexus.css").read_text(encoding="utf-8")
