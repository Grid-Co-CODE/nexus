"""O vídeo wall do Mapa de equipe na bandeja do Windows (01/12/2026): o `Video wall Nexus.exe`.

Levi, 01/12/2026: "A gente podia fazer o formato .exe, instalar na máquina e a pessoa só vai ali na setinha da barra de
tarefas dela e clica para abrir". A parede é um PC com 6 saídas de vídeo (a escolha dele, "Um PC com 6 saídas"): o
Windows vê 6 monitores, e o Edge em tela cheia cobre um só. Este programa fica na bandeja, perto do relógio, e o clique
abre UMA janela sem borda por cima das 6 telas com a página do Nexus (`/t/campo/equipe?tv=1&telas=6`), que já divide a
janela em 3 x 2 exatos. Uma janela, e não uma aba por tela: uma sessão, uma releitura a cada 2 min (uma linha da LGPD,
e não seis) e o mapa inteiro de uma vez.

- A página é a do Nexus no ar: o que mudar lá muda na parede sem reinstalar nada.
- O motor é o Edge do próprio Windows (WebView2, pelo pywebview, o mesmo do `Painel GridCo.exe` do coletor). O login fica
  guardado em %LOCALAPPDATA%\\GridCo\\VideoWall: entra uma vez, e a parede volta logada.
- A janela fica do tamanho da CAIXA das telas, em pixels de verdade (o processo enxerga a escala de cada monitor, e a
  posição vai direto ao Windows, sem a conversão de escala do pywebview). As 6 telas têm de estar arrumadas em 3 x 2 nas
  configurações de vídeo; arrumadas de outro jeito, a janela abre do mesmo modo e o aviso diz o que está errado
  (`telas.py`).
- Um só aberto por vez: o segundo clique no atalho só avisa.
- "Abrir junto com o Windows" grava a entrada do usuário em HKCU\\...\\Run, que abre a parede sozinha ao ligar o PC.

Para testar contra outra base (a bancada): `--url http://localhost:5104/...`. Para provar o programa SEM abrir janela
(01/12/2026, Levi, depois de o teste abrir a janela por cima das duas telas do notebook dele: "essa não abre mais não"):
`--conferir` grava em %LOCALAPPDATA%\\GridCo\\VideoWall\\conferencia.txt as telas que o Windows vê, a janela que a
parede teria e o aviso, carrega as peças do pacote (pystray, pywebview, o ícone) e sai, sem janela e sem ícone."""
import argparse
import ctypes
import os
import sys
import threading
import winreg
from ctypes import wintypes
from pathlib import Path

try:
    from ferramentas.videowall import telas as T
except ImportError:             # no .exe o módulo vai junto, fora do pacote
    import telas as T

BASE = "https://app.gridco.com.br"
CAMINHOS = {6: "/t/campo/equipe?tv=1&telas=6", 1: "/t/campo/equipe?tv=1"}
NOME = "Vídeo wall · Nexus"
FUNDO = "#090d18"                       # o navy do Nexus, enquanto a página carrega
CHAVE_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALOR_RUN = "VideoWallNexus"
MUTEX = "Local\\GridCo.VideoWallNexus"
ERRO_JA_EXISTE = 183


def _pixels_de_verdade() -> None:
    """O processo enxerga a escala de cada monitor (per-monitor v2): os retângulos dos monitores e a posição da janela
    ficam em pixels físicos, e uma TV em 125% não encolhe a conta."""
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:           # noqa: BLE001 — Windows antigo: o melhor que ele tiver
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:       # noqa: BLE001
            ctypes.windll.user32.SetProcessDPIAware()


def monitores() -> list:
    """Os monitores que o Windows vê agora, como `telas.Tela`."""
    achados = []
    tipo = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT),
                              wintypes.LPARAM)

    def um(_h, _dc, r, _l):
        achados.append(T.Tela(r.contents.left, r.contents.top, r.contents.right, r.contents.bottom))
        return 1
    ctypes.windll.user32.EnumDisplayMonitors(None, None, tipo(um), 0)
    return achados


def _so_um_aberto() -> bool:
    ctypes.windll.kernel32.CreateMutexW(None, False, MUTEX)
    return ctypes.windll.kernel32.GetLastError() != ERRO_JA_EXISTE


def _comando() -> str:
    """Como o Windows abre este programa ao ligar: o .exe, ou o Python com este arquivo (fora do .exe)."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --abrir 6'
    return f'"{sys.executable}" "{Path(__file__).resolve()}" --abrir 6'


def abre_com_o_windows() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE_RUN) as k:
            winreg.QueryValueEx(k, VALOR_RUN)
            return True
    except OSError:
        return False


def abrir_com_o_windows(sim: bool) -> None:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE_RUN, 0, winreg.KEY_SET_VALUE) as k:
        if sim:
            winreg.SetValueEx(k, VALOR_RUN, 0, winreg.REG_SZ, _comando())
        else:
            try:
                winreg.DeleteValue(k, VALOR_RUN)
            except OSError:
                pass


def _arquivo(nome: str) -> Path:
    """Um arquivo que vai junto: ao lado deste, ou dentro do .exe."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / nome


class Parede:
    """A janela sem borda e o que o menu da bandeja faz com ela."""

    def __init__(self, webview, url_teste: str | None = None):
        self.url_teste, self.icone, self.saindo = url_teste, None, False
        self.janela = webview.create_window(NOME, html=f"<body style='background:{FUNDO}'></body>", frameless=True,
                                            hidden=True, background_color=FUNDO, easy_drag=False, zoomable=False,
                                            shadow=False)
        # o Alt+F4 na parede só a esconde: o programa segue na bandeja (sair é pelo menu)
        self.janela.events.closing += self._ao_fechar

    def _ao_fechar(self):
        if self.saindo:
            return True
        self.janela.hide()
        return False

    def abrir(self, telas: int) -> None:
        ts = monitores()
        if telas == 6:
            r, aviso = T.parede(ts)
        else:
            r, aviso = T.principal(ts), ""
        self.janela.load_url(self.url_teste or BASE + CAMINHOS[telas])
        self.janela.show()
        # a posição direto ao Windows, em pixels físicos (o move/resize do pywebview converte pela escala)
        hwnd = self.janela.native.Handle.ToInt32()
        ctypes.windll.user32.SetWindowPos(hwnd, None, r.esquerda, r.topo, r.largura, r.altura, 0x0040)
        if aviso and self.icone is not None:
            self.icone.notify(aviso, NOME)

    def recarregar(self) -> None:
        self.janela.evaluate_js("location.reload()")

    def fechar(self) -> None:
        self.janela.hide()

    def sair(self) -> None:
        self.saindo = True
        if self.icone is not None:
            self.icone.stop()
        self.janela.destroy()


def conferir(arquivo: Path) -> None:
    """O `--conferir`: o que o programa enxerga, sem janela nenhuma."""
    linhas = []
    ts = monitores()
    linhas.append(f"telas: {len(ts)}")
    linhas += [f"  {t.esquerda},{t.topo} a {t.direita},{t.baixo} ({t.largura} x {t.altura})" for t in ts]
    r, aviso = T.parede(ts)
    linhas.append(f"parede: {r.esquerda},{r.topo} a {r.direita},{r.baixo} ({r.largura} x {r.altura})")
    linhas.append(f"aviso: {aviso or 'nenhum: 6 telas em 3 x 2'}")
    linhas.append(f"pagina: {BASE + CAMINHOS[6]}")
    # o motor da janela (o WinForms pelo pythonnet e o WebView2) também, só carregado: nenhuma janela abre
    for nome in ("pystray", "webview", "webview.platforms.winforms", "PIL"):
        try:
            __import__(nome)
            linhas.append(f"{nome}: ok")
        except Exception as e:  # noqa: BLE001
            linhas.append(f"{nome}: FALHOU ({type(e).__name__}: {e})")
    linhas.append(f"icone: {'ok' if _arquivo('icone.png').exists() else 'FALTA'}")
    linhas.append(f"abre com o Windows: {'sim' if abre_com_o_windows() else 'não'}")
    arquivo.write_text("\n".join(linhas) + "\n", encoding="utf-8")


def main(argv=None) -> None:
    a = argparse.ArgumentParser(description=NOME)
    a.add_argument("--abrir", type=int, choices=(1, 6), help="abre a parede ao começar (o Windows usa o 6)")
    a.add_argument("--url", help="outra página no lugar da do Nexus (a bancada)")
    a.add_argument("--conferir", action="store_true", help="grava o que o programa enxerga e sai, sem abrir janela")
    args = a.parse_args(argv)
    _pixels_de_verdade()
    guarda = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "GridCo" / "VideoWall"
    guarda.mkdir(parents=True, exist_ok=True)
    if args.conferir:
        conferir(guarda / "conferencia.txt")
        return
    if not _so_um_aberto():
        ctypes.windll.user32.MessageBoxW(None, "O vídeo wall já está aberto: use o ícone perto do relógio.", NOME, 0x40)
        return
    import pystray
    import webview
    from PIL import Image

    p = Parede(webview, args.url)
    M = pystray.MenuItem
    menu = pystray.Menu(
        M("Abrir o vídeo wall (6 telas)", lambda: p.abrir(6), default=True),
        M("Abrir em 1 tela", lambda: p.abrir(1)),
        M("Recarregar a página", lambda: p.recarregar()),
        M("Fechar a parede", lambda: p.fechar()),
        pystray.Menu.SEPARATOR,
        M("Abrir junto com o Windows", lambda: abrir_com_o_windows(not abre_com_o_windows()),
          checked=lambda _i: abre_com_o_windows()),
        M("Sair", lambda: p.sair()))
    p.icone = pystray.Icon("videowall_nexus", Image.open(_arquivo("icone.png")), NOME, menu=menu)
    threading.Thread(target=p.icone.run, daemon=True).start()
    webview.start((lambda: p.abrir(args.abrir)) if args.abrir else None, private_mode=False,
                  storage_path=str(guarda), gui="edgechromium")


if __name__ == "__main__":
    main()
