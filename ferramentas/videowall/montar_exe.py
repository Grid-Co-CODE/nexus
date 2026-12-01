"""Gera o `Video wall Nexus.exe` (01/12/2026): `python ferramentas/videowall/montar_exe.py` a partir da raiz do Nexus.

Um arquivo só, sem console, com o ícone da Grid; o .exe sai FORA do repositório (C:\\GridcoAuto\\videowall\\dist, ou a
pasta do `--saida`), que é público e não guarda binário. Depende de pyinstaller, pywebview, pythonnet, pystray e
Pillow (os mesmos do `Painel GridCo.exe` do coletor, mais o pystray). Para provar o .exe sem abrir janela:
`"Video wall Nexus.exe" --conferir` e ler %LOCALAPPDATA%\\GridCo\\VideoWall\\conferencia.txt."""
import argparse
import subprocess
import sys
from pathlib import Path

from PIL import Image

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
NOME = "Video wall Nexus"


def main() -> int:
    a = argparse.ArgumentParser(description=f"Gera o {NOME}.exe")
    a.add_argument("--saida", default=r"C:\GridcoAuto\videowall", help="pasta do build e do .exe (fora do repositório)")
    saida = Path(a.parse_args().saida)
    trabalho = saida / "build"
    trabalho.mkdir(parents=True, exist_ok=True)
    ico = trabalho / "icone.ico"
    Image.open(AQUI / "icone.png").save(ico, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed", "--name", NOME,
           "--icon", str(ico), "--add-data", f"{AQUI / 'icone.png'};.", "--paths", str(RAIZ),
           "--hidden-import", "ferramentas.videowall.telas", "--hidden-import", "pystray._win32",
           "--collect-submodules", "webview", "--hidden-import", "clr",
           "--distpath", str(saida / "dist"), "--workpath", str(trabalho), "--specpath", str(trabalho),
           str(AQUI / "bandeja.py")]
    r = subprocess.run(cmd, cwd=RAIZ)
    if r.returncode == 0:
        exe = saida / "dist" / f"{NOME}.exe"
        print(f"pronto: {exe} ({exe.stat().st_size / 1e6:.1f} MB)")
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
