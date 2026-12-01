"""O vídeo wall na bandeja do Windows (01/12/2026; `ferramentas/videowall/`).

Levi, 01/12/2026: o .exe na bandeja ("a pessoa só vai ali na setinha da barra de tarefas dela e clica para abrir"), num
PC com 6 saídas de vídeo. A conta de onde a janela fica é pura (`telas.py`): a caixa das 6 telas, e o aviso quando elas
não estão em 3 x 2. O `bandeja.py` usa Windows (winreg, ctypes), então aqui só o texto dele é conferido."""
from pathlib import Path

from ferramentas.videowall import telas as T

RAIZ = Path(__file__).resolve().parents[1]


def _grade(lar=1920, alt=1080, x0=0, y0=0):
    return [T.Tela(x0 + i * lar, y0 + j * alt, x0 + (i + 1) * lar, y0 + (j + 1) * alt) for j in range(2) for i in range(3)]


def test_seis_telas_em_3x2_viram_uma_janela_da_caixa():
    r, aviso = T.parede(_grade())
    assert (r.esquerda, r.topo, r.largura, r.altura) == (0, 0, 5760, 2160) and aviso == ""
    # a tela principal no meio de baixo (o Windows põe o 0,0 onde quiser): a caixa começa no negativo
    r, aviso = T.parede(_grade(x0=-1920, y0=-1080))
    assert (r.esquerda, r.topo, r.largura, r.altura) == (-1920, -1080, 5760, 2160) and aviso == ""
    # em ordem qualquer (o Windows não lista em ordem) e em 4K
    ts = _grade(3840, 2160)
    r, aviso = T.parede(list(reversed(ts)))
    assert (r.largura, r.altura) == (11520, 4320) and aviso == ""


def test_o_aviso_quando_a_arrumacao_nao_e_3x2():
    _r, aviso = T.parede(_grade()[:5])
    assert "vendo 5 telas" in aviso and "espera 6" in aviso
    em_linha = [T.Tela(i * 1920, 0, (i + 1) * 1920, 1080) for i in range(6)]
    r, aviso = T.parede(em_linha)
    assert "3 em cima e 3 embaixo" in aviso and r.largura == 11520        # abre do mesmo modo, e diz por quê
    diferente = _grade()
    diferente[5] = T.Tela(3840, 1080, 3840 + 1536, 1080 + 864)               # uma TV em 125%
    assert "mesma resolução" in T.parede(diferente)[1]
    afastada = _grade()
    afastada[2] = T.Tela(3850, 0, 5770, 1080)                                 # um vão entre as telas
    assert "encostadas" in T.parede(afastada)[1]


def test_a_tela_principal_para_uma_tela():
    ts = [T.Tela(-1920, 0, -384, 864), T.Tela(0, 0, 1920, 1080)]               # os dois monitores deste PC, em 01/12
    assert T.principal(ts) == T.Tela(0, 0, 1920, 1080)


def test_a_bandeja_abre_a_pagina_das_6_telas_e_guarda_o_login():
    fonte = (RAIZ / "ferramentas" / "videowall" / "bandeja.py").read_text(encoding="utf-8")
    assert '"/t/campo/equipe?tv=1&telas=6"' in fonte and 'BASE = "https://app.gridco.com.br"' in fonte
    assert "frameless=True" in fonte and "private_mode=False" in fonte and "storage_path=" in fonte
    assert "SetProcessDpiAwarenessContext" in fonte and "SetWindowPos" in fonte
    assert (RAIZ / "ferramentas" / "videowall" / "icone.png").exists()
