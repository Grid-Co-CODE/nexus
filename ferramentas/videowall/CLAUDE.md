# Vídeo wall na bandeja do Windows (`Video wall Nexus.exe`, 01/12/2026)

**Para que serve.** Abrir o vídeo wall de 6 telas do Mapa de equipe com um clique, num PC com 6 saídas de vídeo. Levi,
01/12/2026: "A gente podia fazer o formato .exe, instalar na máquina e a pessoa só vai ali na setinha da barra de
tarefas dela e clica para abrir"; a parede é "Um PC com 6 saídas" (a escolha dele). O Windows vê 6 monitores, e o Edge
em tela cheia cobre um só: este programa abre UMA janela sem borda por cima das 6, com a página do Nexus
`/t/campo/equipe?tv=1&telas=6`, que já divide a janela em 3 x 2 (ver "O vídeo wall de 6 telas" em
`nexus/torres/campo/CLAUDE.md`). Uma janela e não uma aba por tela: uma sessão, uma releitura a cada 2 min (uma linha
da LGPD, e não seis) e o mapa inteiro de uma vez.

## As peças

| Arquivo | O que faz |
|---|---|
| `telas.py` | a conta (pura): a caixa das telas e o aviso quando não são 6 iguais em 3 x 2 encostadas |
| `bandeja.py` | o ícone na bandeja (pystray), a janela (pywebview, o Edge do Windows), o "Abrir junto com o Windows" e o `--conferir` |
| `montar_exe.py` | gera o `.exe` (PyInstaller, um arquivo, sem console) FORA do repositório, em `C:\GridcoAuto\videowall\dist` |
| `icone.png` | o ícone da Grid (cópia do `nexus/static/grid-icone-branco.png`) |

## As regras e o porquê

- **A página é a do Nexus no ar.** Mudou o vídeo wall no Nexus, a parede muda sem reinstalar. O .exe só muda se a janela
  mudar.
- **Pixels de verdade.** O processo é per-monitor DPI aware e a janela vai ao lugar pelo `SetWindowPos`, em pixels
  físicos: o `move/resize` do pywebview converte pela escala da janela, e com telas em 125% a janela ficava menor que a
  parede. Medido em 01/12/2026 no notebook do Levi (um monitor em 125%): a janela caiu em -1920,0 a 1920,1080, a caixa
  exata dos dois.
- **As 6 telas em 3 x 2 nas configurações de vídeo do Windows**, iguais (resolução e escala). Arrumadas de outro jeito,
  a janela abre na caixa delas e o ícone avisa o que está errado (`telas.problema_3x2`): abrir torto e dizer por quê
  ajuda mais do que não abrir.
- **O login fica guardado** em `%LOCALAPPDATA%\GridCo\VideoWall` (o WebView2 com `private_mode=False`). O login do
  Nexus é por redirecionamento à Microsoft, sem popup: funciona dentro da janela.
- **Um só aberto.** O segundo clique no atalho avisa que já está aberto (o mutex `Local\GridCo.VideoWallNexus`).
- **Alt+F4 esconde a parede**, não fecha o programa; sair é pelo menu.
- **"Abrir junto com o Windows"** grava `HKCU\Software\Microsoft\Windows\CurrentVersion\Run\VideoWallNexus` com
  `--abrir 6`: o PC liga e a parede abre sozinha.
- **NUNCA testar a janela no notebook do Levi** (01/12/2026: o teste abriu a janela por cima das duas telas dele, "essa
  não abre mais não"). A prova é o `--conferir`, que grava em `%LOCALAPPDATA%\GridCo\VideoWall\conferencia.txt` as telas
  que o Windows vê, a janela que a parede teria, o aviso e se as peças do pacote (o pystray, o pywebview, o WinForms do
  pythonnet, o ícone) carregam, e sai sem janela e sem ícone.

## Como gerar e provar

```
python ferramentas/videowall/montar_exe.py
"C:\GridcoAuto\videowall\dist\Video wall Nexus.exe" --conferir
```

Prova da conta: `tests/test_videowall_bandeja_01_12.py`. Em 01/12/2026: 36,7 MB, `--conferir` com tudo "ok".

## Instalar na parede

1. Copiar o `Video wall Nexus.exe` para o PC da parede (por exemplo, em `C:\Grid Co\`).
2. Em Configurações > Sistema > Tela: as 6 telas em "Estender estas telas", arrumadas 3 em cima e 3 embaixo, com a
   mesma resolução e a mesma escala.
3. Abrir o .exe: o ícone aparece perto do relógio (na setinha). Clique: a parede abre. Na primeira vez, entrar no Nexus.
4. No menu do ícone, marcar "Abrir junto com o Windows".
