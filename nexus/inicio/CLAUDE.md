# Início por setor (`nexus/inicio`)

A primeira página do Nexus mostra a cada pessoa o Início do setor dela (Levi, 12/12/2026: "o início vai ser baseado no
setor da pessoa [...] vamos começar pela performance"). Este pacote é a base comum: o registro de quem vê qual bloco, a
cópia que nunca faz a página esperar e o kit de desenho. A rota é a da casca (`casca.inicio`, `/`, `/?parte=<parte>`,
`/?setor=<parte>`); a página é `templates/inicio.html`, que inclui o bloco do setor e deixa o Início de antes (torres e
versão no ar) fechado embaixo.

Provar: `python -m pytest tests/test_inicio_setores_12_12.py tests/test_inicio_performance_12_12.py tests/test_tema.py
tests/test_larguras_de_quebra.py -q`.

## Como fazer o Início de um setor novo (o padrão)

Levi, 12/12/2026, com a Performance aprovada: "já começa a montar o de chamados e o de segurança [...] e o de PCM [...] eu
quero que siga esse mesmo padrão visual [...] as bases que você usou, todo o background construído, eu quero que seja
passado para os demais". Este é o background: quem for fazer o Início de outro setor (nesta ou em outra conversa) lê
este arquivo e a seção do setor Performance (`nexus/performance/CLAUDE.md`, "Início do setor Performance"), que é o
exemplo pronto.

**O que é.** A primeira tela de quem é do setor: um geralzão compacto do que pede ação AGORA. Não é relatório nem tela
nova de análise: é a porta para as telas donas.

**O desenho, de cima para baixo** (o do `templates/_inicio_performance.html`):
1. O parecer em uma frase, com os dois ou três números que mandam.
2. Duas fileiras de painéis (5 ou 6 ao todo): rótulo, UM número (24 px), a nota ao lado e um gráfico pequeno (barras por
   dia, barras deitadas por categoria ou colunas por cliente). A 1ª fileira é o "agora"; a 2ª, o mês.
3. O clique no painel abre a gaveta logo abaixo da fileira: título, uma linha de contexto, a tabela em CARTÃO (as 8
   primeiras, com "As 8 primeiras de N") e o link "Abrir <tela dona> →" já filtrado quando a tela aceita.
4. A faixa de pendências: três blocos de "quem espera quem", cada um com o link da tela dona.
5. "De onde vêm os números" fechado (fonte e hora de cada parte).
6. O Início de antes (torres e versão no ar) fechado embaixo.

**Regras do Levi que valem para todos:**
- O parecer e os KPIs na frente; o detalhe só no clique; cada coisa leva à tela dona.
- KPI no tamanho dos Chamados (24 px). KPI gigante foi recusado (Análise das usinas, 08/12).
- Número neutro; a cor só no que pede ação, e pouca (um âmbar por painel no máximo; vermelho só para o vencido/crítico).
- Tabela em cartão (fundo de superfície e borda), nunca linhas soltas no fundo da página ("esse full transparente aí de
  fundo, só separando por linhas, eu não achei muito legal").
- Sem emoji, sem movimento (nada pulsa), tema navy e claro pelos tokens do `nexus.css`. Nenhuma cor fixa no CSS
  (`tests/test_tema.py`) e só as larguras de quebra do padrão: 480, 640, 820, 900, 1100, 1180
  (`tests/test_larguras_de_quebra.py`).
- Texto em pt-BR, sem jargão de código; nome de pessoa nunca em arquivo versionado (o repositório é público).

**Regras de dado:**
- NADA de conta nova: cada número é o da tela dona, pela função que ela já usa. Se o Início e a tela dona podem
  divergir, está errado.
- A página nunca espera: lê uma cópia em memória, relida por trás (thread única, 60 s; 30 s depois de falha). Nos testes
  nada é lido sozinho: o teste chama `atualizar(app, leitor, fontes)` com as fontes dele.
- A página já vem carregada (13/12/2026): a cópia é lida ao subir e numa ronda de 15 em 15 min, das 5h30 às 20h
  (`quente.py`; seção "O Início já vem carregado"). O módulo do setor entra na ronda com `aquecer(app)`.
- Cada parte volta `{"ok": True, ...}` ou `{"ok": False, "motivo": "..."}`. A que não veio aparece como "sem leitura
  agora", nunca como zero; a leitura que falha não apaga a boa de antes.
- Nada de fonte paga nem de pedido ao Fracttal para montar o Início: só o que o Nexus já tem guardado.
- Sem livro novo no banco (o Início só lê).

**As peças.** A base é este pacote; o exemplo pronto é a Performance.
| Peça | Onde | O que o setor novo faz |
|---|---|---|
| o registro | `nexus/inicio/__init__.py` (`INICIOS`: parte, setor, módulo, liberado ao setor) | já está listado; nada a mexer |
| a cópia | `nexus/inicio/copia.py` (`Copia(nome, fontes)`: `ler(app)`, `atualizar(app, fontes)`, `aquecer(app)`, `limpar()`) | `_C = Copia("<parte>", FONTES)` |
| a ronda | `nexus/inicio/quente.py` (ao subir e de 15 em 15 min, das 5h30 às 20h) | `def aquecer(app): _C.aquecer(app)` no módulo |
| o kit de desenho (puro) | `nexus/inicio/kit.py` (`mil`, `virg`, `pl`, `dia_mes`, `curto`, `serie_do_mes`, `barras_deitadas`, `MESES`) | importa |
| as macros | `templates/_inicio_macros.html` (`serie`, `deitadas`, `sem_leitura`, `pe`, `mil`, `vazio`) | `{% from ... import ... %}` |
| o visual e o comportamento | `static/inicio-setor.css` e `.js` (classes `ip-`: `ip-fileira`, `ip-pn`, `ip-gav`, `ip-cartao`, `ip-kpis`, `#ip-dica`) | usa as MESMAS classes; só o que faltar vai num `static/inicio-<parte>.css` próprio (`CSS = "inicio-<parte>.css"` no módulo) |
| o módulo do setor | `nexus/inicio/<parte>.py`: `NOME`, `TEMPLATE`, `bloco(app)` (as fontes, a cópia e a vista) | escreve |
| o bloco | `templates/_inicio_<parte>.html`: `<section class="ip" id="ip" data-espera="0 ou 1" data-url="{{ url_for('casca.inicio', parte='<parte>') }}">` | escreve, no molde do `_inicio_performance.html` |
| os testes | `tests/test_inicio_<parte>_12_12.py`, no molde do `tests/test_inicio_performance_12_12.py` | escreve |

- **O contrato do módulo**: `bloco(app)` devolve o que o template desenha SEM esperar ninguém (lê a `Copia`). Se levantar,
  o registro mostra "não montou agora" e os outros setores seguem; módulo que não carrega some do seletor, com o erro no log.
- **`data-espera="1"`** faz o `inicio-setor.js` buscar o bloco de novo em `/?parte=<parte>` de 8 em 8 s (a 1ª leitura
  depois de o Nexus subir, e a cópia vencida que se relê por trás: `renovando` na cópia vira `espera` na vista). O
  script só troca o bloco que vem com `X-Nexus-Parte: inicio-<parte>`.
- **O recado do bloco vai ao lado do título** (12/12/2026, Levi: "essa mensagem aí segue em parágrafo, mas ele poderia
  ficar como uma notificação ali em paralelo com o nome início"): o parágrafo de leitura do topo do bloco leva
  `data-topo="lendo"` (está lendo), `"velho"` (os números são da leitura anterior) ou `"falha"` (a fonte não veio). O
  CSS o esconde no lugar (`.ini-topo~#ip [data-topo]`) e o `inicio-setor.js` (`avisar`) o copia para `#ini-aviso`, ao
  lado do `<h1>`, a cada troca do bloco. Sem movimento; a cor só no ponto (âmbar no velho, vermelho na falha). O bloco
  novo só precisa marcar o parágrafo.
- **A largura toda** (Levi: "tem muito espaço lateral [...] tem que ser responsivo para cobrir o máximo de tela
  possível"): `.ip` não tem mais o teto de 1280 px; as fileiras são frações da largura e os gráficos crescem com o
  painel. O texto corrido (o parecer, o resumo) segue com a medida dele, para a linha não ficar comprida demais.
- **O clique**: o painel é um `<button class="ip-pn" data-abre="<chave>">` e a gaveta dele é `<div id="ip-gav-<chave>"
  hidden>` dentro do mesmo `.ip-bloco`; o script cuida do resto. A dica (`#ip-dica`) lê `data-dica="linha 1|linha 2"`.
- **Quem vê**: o registro. `liberado` False = só o administrador (pelo seletor "Ver o Início como", `/?setor=<parte>`,
  lembrado na sessão; desde 13/12/2026 ele fica na linha das abas, na ponta direita, em `_inicio_abas.html`: Levi, "está
  criando uma linha a mais, está ocupando mais espaço na tela"): é como nasce o Início de um setor novo. Liberar ao time é trocar para True, depois de o Levi olhar.
  Com True, quem é do setor abre o Nexus já no Início dele, sem seletor. Nunca o cliente nem o Modo cliente.
- **O administrador** (12/12/2026, Levi: "para admin, no início, aparecesse a opção de dizer como outros setores
  enxergam"): o seletor "Ver o Início como" lista o Início dele (`comando`, "Administrador") e o de cada setor pronto; é
  por ele que o administrador vê o que cada setor vê. Sem escolha, abre o do setor dele e, se o setor dele não tem
  Início (ou ele não tem setor), o dele: o portfólio. Ver a seção "Início do administrador".
- **A Performance** nasceu antes da base e guarda a cópia dela em `performance/inicio.py` (lê a plataforma pela ponte);
  os setores novos usam a `Copia`.

**O caminho de cada setor (o que funcionou na Performance):**
1. Ler o `CLAUDE.md` da torre e listar as telas donas, o que cada uma mede e por qual função.
2. ESBOÇO com números reais em `docs/mockups/inicio-<setor>/` da Plataforma (local, não commitar), foto conferida, aba
   no Edge do Levi. Dizer o que ficou "a ligar" e as dúvidas (no máximo 5).
3. Só depois do "pode implementar": código, testes, este `.md` e o da torre, suíte, e subir fora das 06 às 18 h.

**Em que pé está (12/12/2026):** os quatro liberados aos times: Performance desde a madrugada; Segurança, Chamados e
PCM nasceram só para o administrador ("monta tudo, deixa pronto. E aí, se eu quiser mudar alguma coisa, eu mudo") e
foram liberados de manhã, depois de o Levi ver os três ("Boa, pode montar e subir todos"; perguntado se isso liberava
cada um para o time do setor: "Liberar para os times"). Os esboços com números reais estão em
`docs/mockups/inicio-<setor>/` da Plataforma (locais). As respostas dele às dúvidas dos esboços (12/12, de manhã) estão
na seção de cada setor: Chamados é só garantias; o PCM é só para o setor PCM, abre a semana que começa depois de sexta e
ganhou o filtro de semana; a Segurança ficou como estava ("faça da forma que achar melhor para eu analisar").

**À tarde (12/12/2026):** nasceu o Início do administrador (o portfólio da Visão gerencial), o seletor passou a se
chamar "Ver o Início como" e a leitura do portfólio deixou de segurar o pedido (seção "Início do administrador").

**13/12/2026:** o Início passou a vir carregado (a volta do boot e a ronda), o "Ver o Início como" foi para a linha
das abas, o recado de leitura foi para o lado do título e o bloco ocupa a largura toda (seção "O Início já vem
carregado" e os itens acima). No ar depois de o Levi ver as fotos.

**O filtro digitável de um bloco** (nasceu na semana do PCM): um `<form method="get">` para o Início com o `setor` do
bloco escondido e um campo `data-lista="<id>"` (o `lista-sugestoes.js`, a lista do Nexus; nunca `<select>` nem
`<datalist>`) marcado com `data-envia`. O `inicio-setor.js` manda o formulário quando a pessoa escolhe na lista; o que
ela digita vai com Enter. O módulo lê o pedido em `bloco(app)` (`flask.request`, quando há pedido) e troca só a parte
filtrada por cima da cópia; o `data-url` do bloco leva o mesmo parâmetro, para a busca por trás não voltar ao padrão.

## O Início já vem carregado (`quente.py`; 13/12/2026)

Levi, 12/12/2026: "sobre o início, ele já tem que vir carregado, tá? E a gente pode bolar uma forma de esquentar toda
manhã, algo do tipo. Mas está demorando muito para carregar administrador, performance, segurança, chamados, PCM".

- **O caso**: cada Início só lia a cópia quando alguém abria a página, e todo deploy esvazia as cópias (em 12/12 foram
  dois, 15:50 e 17:00, e ele abriu logo depois de cada um). Quem chegava via "Lendo..." até a leitura fria acabar.
  Medido em 12/12 no PC, banco real, processo novo, só leitura: Segurança 10,5 s (59 pedidos ao banco, 18 MB), PCM 4,9 s
  (31 pedidos), Performance 0,6 s (sem a plataforma, que o PC não alcança), Chamados 0,5 s, o portfólio 23 s.
- **A volta do boot**: ao subir, o `quente.py` lê os cinco, cada um na vez dele da fila de subida (`casca/subida.py`).
  Quem liga é o `servir.py` e o `app.py`; `NEXUS_PRE_CARGA=0` desliga junto; nos testes não roda.
- **A ronda**: depois, de 15 em 15 min (`RONDA_S`), das 5h30 às 20h (`na_janela`, UTC-3): é o "esquentar toda manhã", e
  durante o dia a cópia que a pessoa encontra tem no máximo 15 min. Ela aparece na hora e, vencida (1 ou 5 min, a
  validade de cada bloco), a leitura nova começa por trás e a página troca os números sozinha (`renovando`).
  Por que 15 min e não 1: a ronda é pedido ao banco sem ninguém olhando (medido: 3 s, 39 pedidos, 7 MB cada uma, com
  tudo lido e 4 min parado), e quem abre já dispara a releitura dele. Fora desse horário não há ronda (a plataforma
  não é acordada de madrugada para ninguém): a 1ª abertura mostra a cópia de antes e relê por trás, como sempre.
- **O portfólio do administrador** vai DENTRO da página (`comando.bloco` -> `inicial`, `gerencial_tela.copia_na_hora`):
  com a cópia na memória, a capa nasce desenhada, sem pedido e sem "Lendo o portfólio"; velha (mais de 5 min), vai
  marcada `velho` e a tela oferece a nova no rodapé; sem cópia, a página pede o portfólio como antes. A ronda o refaz
  quando venceu (`gerencial_tela.aquecer`: a mesma conta de uma thread só).
- **Medido depois** (13/12, banco real, processo novo, só leitura): antes da volta do boot as cinco páginas abrem em
  "Lendo"; a volta leva 23 s (o portfólio é quase tudo); depois dela as cinco abrem prontas em 0,004 a 0,014 s, e a do
  administrador com a cópia dentro. No servidor a conta fria do portfólio leva mais (a família dela mediu 48 a 55 s em
  29/11): é o tempo em que a página ainda diz que está lendo logo depois de um deploy.
- **Como provar**: `python -m pytest tests/test_inicio_quente_13_12.py -q` (a cópia que aquece e diz `renovando`, a
  ronda e o horário, quem liga, o portfólio dentro da página, o seletor na linha das abas, o recado ao lado do título,
  a largura). No ar: reiniciar o Nexus e abrir o Início de cada setor depois de um minuto: nenhum em "Lendo".

## Início do administrador (`comando.py`, `templates/_inicio_comando.html`; 12/12/2026)

Levi, 12/12/2026: "a gente vai fazer uma coisa para quem não tem setor nenhum, admin sem setor, que seria a parte de
comando, visão gerencial teste. Aí a gente vai colocar ali no início."

- **O que é**: a capa do portfólio da Comando › Visão gerencial (teste), no Início: os MWp sob gestão, o símbolo, o anel
  por cliente e a tabela Potência por cliente. É a MESMA tela, desenhada pelo mesmo `static/gerencial.js` (e o
  `gerencial.css`): o bloco não faz conta nenhuma (`comando.bloco` devolve os dois endereços e, desde 13/12/2026, a
  cópia do portfólio que o Nexus já tem, enxuta, para a capa nascer desenhada: seção "O Início já vem carregado"). Regra,
  fontes e a nota do contrato: `nexus/comando/CLAUDE.md`, seção "A Visão gerencial (teste)".
- **O que muda no Início**: o `data-base` (o endereço da tela) faz o clique num cliente LEVAR à Visão gerencial já
  nele (`?cliente=`), em vez de afunilar dentro do Início; o `data-dados` pede o portfólio enxuto
  (`dados.json?nivel=portfolio`, `comando/gerencial.so_o_portfolio`: 17 KB no lugar de 600 KB, sem a nota de cada
  usina em cada mês, que só o cliente e a usina abertos leem); a capa é um pouco mais baixa (560 px) e há o link "Abrir a
  Visão gerencial (teste)" no pé. `data-espera="0"`: o `inicio-setor.js` não troca este bloco (quem pede de novo é o
  próprio `gerencial.js`).
- **Fora do menu do Comando (14/12/2026)**, Levi: "Tire o visão gerencial do comando já que já temos na página
  inicial". A tela ganhou `Tela.no_inicio`: o item sai do menu (e da busca do menu) de quem vê tudo, o administrador,
  que tem o portfólio aqui; com a tela aberta (o clique num cliente, ou o link do pé) quem acende no menu é o Início, e
  o Comando não abre sozinho (`torres.tela_no_inicio`, `inicio_aceso` na casca). O setor que tem a tela marcada em
  Base › Acessos NÃO tem este Início e segue com o item: sem ele ficava com a tela e sem caminho. A tela, o endereço,
  a marca e as rotas não mudaram. Prova: `tests/test_comando_gerencial_no_inicio_14_12.py`.
- **Quem vê**: só o administrador. No registro é a 1ª linha, sem setor (`("comando", None, "nexus.inicio.comando",
  False)`): vem na frente porque é o que abre para o administrador cujo setor não tem Início. A tela tem o valor dos
  contratos; o `dados.json` confere de novo quem pede (`_so_interno`).
- **A 90% e com o símbolo**: o zoom de 90% é o do `.vg` (vale aqui e na tela) e o símbolo da Grid em verde no meio do
  anel segue o mouse na página inteira; o bloco passa o `data-simbolo`. Detalhe e o cuidado com as medidas sob o zoom no
  `nexus/comando/CLAUDE.md`.
- **Nunca espera**: o `dados.json` devolve a cópia que há e a conta nova se faz por trás; sem cópia (o Nexus acabou de
  subir) a tela diz "Montando o portfólio" e pede de novo sozinha; a pré-carga depois do deploy já faz a conta.
- **Como provar**: `python -m pytest tests/test_inicio_comando_12_12.py -q` (quem vê, o seletor, o bloco, o portfólio
  enxuto valor a valor, o pedido que não espera, a pré-carga).

Até 900 px a capa (`.ip--comando .vg-pot`) tem altura livre: com os 560 px do computador, a tabela Potência por cliente
subia por cima do texto do portfólio (25/12/2026). Até 820 px as frases do `gerencial.js` dizem "Toque", não "Passe o mouse".

## Início do setor Segurança (`seguranca.py`, `seguranca_vista.py`, `templates/_inicio_seguranca.html`)

Levi, 12/12/2026: "já começa a montar o de chamados e o de segurança [...] eu quero que siga esse mesmo padrão visual";
e, antes de descansar: "Faz o esboço. Monta tudo, deixa pronto. E aí, se eu quiser mudar alguma coisa, eu mudo." O
esboço com números reais está em `docs/mockups/inicio-seguranca/` da Plataforma (local). O bloco nasceu sem ele ver, só
para o administrador; liberado ao setor Segurança em 12/12/2026, depois de ele ver (`liberado` True no registro
`INICIOS`). O administrador abre pelo seletor "Ver o Início como" (`/?setor=seguranca`).

Provar: `python -m pytest tests/test_inicio_seguranca_12_12.py -q` (a vista pura, a página, "todo link existe no menu da
torre" e as fontes de verdade contra o banco falso do Campo, número a número com a Mesa).

**As peças.** `seguranca.py` tem as quatro fontes (`FONTES`), a cópia (`_C = Copia("seguranca", FONTES)`), `bloco(app)` e
`limpar()`; `seguranca_vista.py` é puro (agrupa e escreve; os endereços das telas donas moram nele); o CSS próprio
(`static/inicio-seguranca.css`) só alarga a gaveta das PTs. Nenhuma fonte grava, chama o Fracttal ou fonte paga: cada uma
é a leitura que a tela dona já guarda (`visao._ler`, 5 min; as decisões, 1 min). Nome de pessoa não entra no bloco: só
usina e cliente.

| Painel | O número | Função dona (a fonte) | Tela do link |
|---|---|---|---|
| PTs esperando o De acordo | todas as que esperam, em quantas usinas e quantas há mais de 7 dias; barras: PTs pedidas por dia e as que ainda esperam (30 dias) | `campo/visao.pts()` (`aguardando`, `historico`, `resumo`) · fonte `pts` | APR e PT (`/t/hseq/apr-pt`, a usina no filtro) |
| Extintores vencidos | a faixa de números da tela (Atrasado), em quantas usinas; barras: vencidos por dia | `hseq/extintores.extintores()` + `decisoes.separar` + `extintores.contar` e `por_usina`; a série é a do "O que mudou nos atrasados" (`extintores_mudou.comparar` sobre `extintores_historico.ler`) · fonte `ext` | Extintores › Atrasados (`?f=atrasado`, cliente e usina no filtro) |
| Usinas sem luvas isolantes | sem luvas, sem verificação e com luvas, pela última ronda | `hseq/epi.luvas()` + `epi.contar` · fonte `luvas` | EPI e EPC (`?modo=tabela&f=sem_luvas`; a usina vai na busca, a tela não tem filtro de usina) |
| Para agir, por cliente | os quatro de agora da Mesa (PTs paradas, vencidos, não reconhecidos, usinas sem luvas) | `torres/hseq._pendencias({})` + `_cartoes(L, "cliente")`, a mesma chamada do e-mail semanal · fonte `mesa` | Mesa da Segurança (`?ver=cliente`) |
| Vencem em até 30 dias | o filtro Perto de vencer da tela; colunas: o mês de vencimento dos que ainda não venceram (o mês de agora e os cinco seguintes) | fonte `ext` (`contar`, e o campo `vence` de cada extintor) | Extintores › Perto de vencer (`?f=perto`) |
| Sem conferência há mais de 30 dias | o filtro Sem atualização da tela; barras: há quanto tempo (31 a 60, 61 a 90, mais de 90 dias, nunca) | fonte `ext` (`contar`, e `dias_conferencia` de cada extintor) | Extintores › Sem atualização (`?f=sem_atualizacao`) |
| Pendências (faixa) | não reconhecidos, nova ronda pedida e não refeita, usinas com luvas sem verificação | fonte `mesa` (`listas["nr"]`, `["ronda"]`, `["luvas_semv"]`) | Extintores (`?f=nao_reconhecido`), Extintores, EPI e EPC (`?f=sem_verificacao`) |

**Decisões (as dúvidas do esboço, resolvidas pelo lado conservador; o Levi muda se quiser).** Perguntado em 12/12/2026
sobre a régua de prazo das PTs e sobre ver por cliente ou por Responsável UFV, ele respondeu "faça da forma que achar
melhor para eu analisar". Ficou assim: as PTs seguem todas à mostra nas quatro faixas de idade (até 1 dia, 1 a 3, 3 a 7,
mais de 7 dias), sem régua nova; o painel "Para agir" segue por cliente (o padrão dos outros Inícios), e a gaveta dele
tem o link da Mesa por Responsável UFV (a visão que a Mesa abre sem pedir, com o nome de cada responsável).
- **PTs: "esperando" no painel, "paradas" na Mesa.** O painel mostra TODAS as que esperam o De acordo, com a idade. A
  Mesa e o painel por cliente contam só as paradas há mais de 2 h (`PT_PARADA_MIN`). De madrugada toda PT que espera já
  passou de 2 h, e o painel diria o mesmo número duas vezes; a gaveta das PTs diz quantas estão paradas pela régua da
  Mesa, e o painel por cliente usa a conta DELA (o clique leva à Mesa, e o número tem de ser o que ela mostra). A
  diferença do e-mail de 07/12 (175 paradas no e-mail, 154 na conta refeita do esboço) não se reproduz aqui: o Início
  não refaz a conta, lê a da Mesa.
- **Sem conferência: dois números existem.** O painel mostra o do filtro Sem atualização da tela Extintores (a tela do
  link); a Mesa conta só os que não estão vencidos nem perto de vencer, e esse vai na frase da gaveta ("o número da
  Mesa").
- **Vencidos por dia: só de onde há foto.** A série usa a foto diária das 06:00 (e, hoje, a conta de agora). Dia sem
  foto fica SEM barra, com a dica "sem foto neste dia" (não vira zero). Antes da 1ª foto a tela dona estima pela validade
  de hoje; a estimativa NÃO entra no Início. O livro da foto é relido a cada 30 min (muda uma vez por dia), não a cada
  cópia.
- **"Conferências por dia" saiu.** No esboço o 6º painel tinha as conferências por dia, lidas do livro de conferências
  do App; no Nexus esse livro só é lido quando há nova ronda pedida (`extintores.recebidas`), e uma série por dia não
  cabe no painel estreito. Entrou "há quanto tempo sem conferência", pelo `dias_conferencia` que a tela já calcula.
- **Um âmbar por painel, e só no que a Mesa chama de "agir":** as barras do que ainda espera (PTs), o número dos
  vencidos, o das usinas sem luvas e o dos não reconhecidos. O que é "atenção" na Mesa (perto de vencer, sem conferência,
  luvas sem verificação, nova ronda) fica neutro; nas colunas do que vence, só o mês de agora leva a cor.
- **A fonte que a Mesa não leu** (`erros`: `pts`, `ext`, `epi`): o painel por cliente segue com o que veio e diz "sem
  ... agora"; a pendência daquela fonte fica "sem leitura". Com as três fora, a parte `mesa` inteira fica sem leitura.
- **As exclusões da Segurança que não abriram** (`decisoes.ler` com erro): a gaveta dos vencidos avisa, porque a conta
  sai com os extintores que a Segurança tinha tirado.

**Ficou de fora** (no esboço estavam "a ligar"): a documentação dos colaboradores (a conta mora na tela Colaboradores e
cada linha tem nome de pessoa) e os incidentes (lidos do App de Campo a cada visita, sem cópia no Nexus). Riscos da semana
e DSS são telas ainda vazias. Entram quando o Levi pedir, cada uma pela função da tela dela.

**Para a base** (`nexus/inicio`): o `kit` não tem colunas por categoria; a Segurança desenha as dela
(`seguranca_vista.colunas` e a macro `colunas` do bloco). Se outro setor precisar, sobem para o `kit.py` e para o
`_inicio_macros.html`. A dica das barras por dia é reescrita aqui (singular e plural, "sem foto neste dia"), porque a do
`kit.serie_do_mes` é fixa.

## Início do setor Chamados (12/12/2026)

Levi, 12/12/2026: "já começa a montar o de chamados [...] eu quero que siga esse mesmo padrão visual"; e, antes de
descansar: "Faz o esboço. Monta tudo, deixa pronto. E aí, se eu quiser mudar alguma coisa, eu mudo". Esboço com números
reais em `docs/mockups/inicio-chamados/` da Plataforma (local). Nasceu só para o administrador e foi liberado ao
setor Chamados em 12/12/2026, depois de o Levi ver (`liberado` True no registro); o administrador abre por `/?setor=chamados`.

**Arquivos:** `nexus/inicio/chamados.py` (as fontes e a cópia), `nexus/inicio/chamados_vista.py` (as contas, puro),
`templates/_inicio_chamados.html`, `static/inicio-chamados.css` (a barra deitada na cor de ação, a 2ª cor neutra do fluxo
e a faixa de 5 pendências) e `tests/test_inicio_chamados_12_12.py`.

**A tela dona de tudo é Chamados › Garantias** (o quadro Acompanhamento de chamados do OS Creator). O Início não tem
conta própria: remonta o MESMO quadro, pela função da tela, e conta os cartões pelos campos que o cartão já traz.

| Fonte | De onde | Função dona |
|---|---|---|
| `quadro` | a cópia "TODOS" que a tela guarda (memória e disco do servidor) + as observações da equipe | `rotas_acomp._guardado_com_idade(("acomp", "TODOS"))`, `acomp_web.montar_quadro`, `chamados_obs_store.ultima_por_os / finalizado_por_os / status_por_os`, `acomp_local.grupo` e `acomp_local.escolhido` |
| `demandas` | a aba "Do meu setor" da Caixa de entrada | `comando/demandas.contas_do_setor(SID.CHAMADOS)` |

| Painel | O número | Campo do cartão |
|---|---|---|
| Chamados de garantia abertos | Chegaram + Ticket aberto (os números do alto do quadro, `q["n"]`); o gráfico é abriram × finalizados por semana, 12 semanas | `col`, `dias`, `dias_fim` |
| Sem atualização há 5 dias ou mais | os cartões com o aviso laranja aceso | `parada` (`acomp_web.parada`, `DIAS_PARADA`), `dias_sem` só para a faixa e a ordem |
| Com quem está | o status geral; o painel mostra os três números da página do relatório de Garantias (com o fabricante, com a Grid, com o cliente, desde 16/12/2026) e quantos esperam o supervisor; a gaveta traz standby e sem status | `geral`, `status_ch` |
| Por fabricante | a marca da nota; o chamado sem ela conta nos abertos e é dito à parte. Desde 16/12/2026 a barra de cada um vem dividida por com quem está, como a da página do relatório de Garantias (`fab["linhas"][i]["partes"]`, a legenda em `fab["leg"]`; cores pelos tokens: `--info` fabricante, `--verde` Grid, `--alerta` cliente, neutros standby e sem status) | `marca`, `geral`, `dias` |
| Abertos há mais de 90 dias | os dias desde a chegada (a abertura da nota, na OS retroativa) | `dias` |
| Por cliente | o cliente da OS | `cliente`, `geral`, `parada` |
| Pendências | Esperam o ticket (a coluna Chegaram e o `mais_7` do quadro), Sem status, Sem local da falha (de tracker, `acomp_local`), Em verificação e Demandas do setor | |

**Regras:**
- **Nada vai ao Fracttal.** Quem relê a lista é a tela, com a sessão de quem a abre (ou o Atualizar dela). O bloco diz
  de quando é a leitura do quadro ("De onde vêm os números") e avisa quando ela passa de 2 h (a régua `VELHA_MAX` do
  quadro). Sem cópia nenhuma neste servidor, o aviso diz o motivo (alguém precisa abrir a tela de Garantias) e a
  página não fica perguntando: ela só busca o bloco de novo enquanto nada foi lido (o Nexus acabou de subir).
- **Depois de um reinício**, a 1ª leitura chama `ponte.ligar_garantias` (o que a 1ª visita ao /os faria) para a cópia
  em disco do quadro voltar; só quando o módulo do quadro ainda não foi importado no processo.
- **"Sem atualização" é o aviso do cartão**, não uma conta pela data: a régua do quadro é em horas e olha o histórico da
  nota da OS retroativa. Sem as observações lidas do banco o quadro não acende ninguém, e o painel vira "sem leitura
  agora" (nunca zero); as colunas de parada das tabelas dizem "sem leitura".
- **Sem nome de pessoa**: a cópia guarda o cartão enxuto (`chamados_vista.enxuto`: sem responsável, sem quem criou, sem o
  supervisor da usina, sem ticket e sem nota). "Esperam o supervisor" é só a contagem do status.
- A cópia vale 5 min (`VALIDADE_S`): o quadro só muda quando alguém o relê ou escreve nele.
- Os links: `/t/chamados/garantias` (a tela não aceita filtro pela URL), a OS em
  `/t/chamados/garantias?abrir=/os/chamados/acompanhamento/<nº>` e as demandas em `/t/comando/caixa-de-entrada?dem=setor`.

**Só garantias** (Levi, 12/12/2026, perguntado se entravam os chamados de tracker e as solicitações de clientes: "Isso,
só garantias").

**De fora, de propósito:** Solicitações de clientes (a tela ainda está vazia no Nexus), Fabricantes (cadastro de
formulário, sem número que peça ação), as inspeções que o campo ainda não fez (moram no livro `nexus_chamados_abertos`,
que o Início não lê para não pesar) e as medianas do esboço (seriam conta nova: nenhuma tela as mostra).

**Provar:** `python -m pytest tests/test_inicio_chamados_12_12.py tests/test_inicio_setores_12_12.py -q`. Na tela: entrar
como administrador, `/?setor=chamados`, e conferir os números com o alto do quadro de Garantias (Chegaram, Ticket aberto,
Finalizados) e com os filtros de Status geral dele.

## O Início do setor PCM (12/12/2026)

Levi, 12/12/2026, com o Início da Performance aprovado: "já começa a montar o de chamados e o de segurança [...] e o de
PCM [...] eu quero que siga esse mesmo padrão visual"; com o esboço pronto: "Monta tudo, deixa pronto. E aí, se eu quiser
mudar alguma coisa, eu mudo." O esboço está em `docs/mockups/inicio-pcm` do repositório da plataforma.

**Arquivos:** `nexus/inicio/pcm.py` (as fontes e a `Copia`), `nexus/inicio/pcm_vista.py` (a vista, pura),
`templates/_inicio_pcm.html`, `static/inicio-pcm.css`, `tests/test_inicio_pcm_12_12.py`.

**Quem vê:** o registro (`nexus/inicio/__init__.py`, linha `pcm`), liberado em 12/12/2026: o administrador, por
`/?setor=pcm`, e o setor PCM (`setor_ids.PCM`) e mais ninguém (Levi, 12/12/2026, perguntado se os Responsáveis
UFV também veriam: "Só o PCM por enquanto").

### Cada painel e a função dona

| No bloco | Tela dona | Função (nenhuma conta nova) |
|---|---|---|
| Programação da semana (% feita, não iniciadas, coluna por dia, gaveta por cliente) | PCM › Quadro da semana | `pcm.telas._quadro_semana(cfg, None, None)` (a semana que o Quadro abre sem pedir) + `pcm.fama_quadro.separar_da_semana` + `pcm.quadro.estado` e `dia_de` |
| Fora da programação (número, por motivo, as mais antigas) | PCM › Fora da programação | `pcm.telas.linhas_fora(cfg, _gestao_tarefas(cfg), motivos.ler(cfg))`, a chamada do `_ctx_fora` |
| Religamentos abertos; MPM do mês vencida; Handover vencido; OS que rolam de semana | PCM › Insights do PCM | `pcm.insights_pcm.montar(gestao, bd, hoje)` |
| OS paradas há mais de 25 dias (número e linhas) | PCM › Acompanhamento › Radar de Backlog (`?aba=bkl`) | o número é o `parada` dos Insights; as linhas, as mesmas duas chamadas dele: `acompanhamento.dados.abertas` e `backlog` sobre `insights_pcm._tarefas` |
| Peças abaixo do mínimo (por almoxarifado) | PCM › Almoxarifado | `pcm.almoxarifado.montar()` (`kpis` e `por_almoxarifado`) |
| Não coube na semana N | PCM › Quadro da semana (`?semana=<N>&pend=1#pendentes`) | os `pendentes` da semana seguinte já publicada; sem ela, os da semana do Quadro |
| Inventário a revisar | PCM › Almoxarifado › Inventário (`/t/pcm/pecas/inventario`) | `pcm.inventario.revisao.resumo(cfg)["n"]`, o número da aba |
| Demandas para o PCM | Comando › Caixa de entrada (`?dem=setor`) | `comando.demandas.contas_do_setor(setor_ids.PCM)` |

A vista só arruma o que veio: ordena, corta nas 8 primeiras, agrupa por cliente, motivo, tipo ou tempo em aberto para o
gráfico. A OS de uma linha abre em `/t/comando/conversa/os/<os>`, o endereço que os Insights do PCM usam.

### Decisões (o mais conservador em cada dúvida)

- **A semana** (Levi, 12/12/2026, um sábado, com o bloco ainda na semana 50 já encerrada: "depois de sexta pode mostrar
  a que começa mas é sempre bom poder filtrar outras semanas"). De segunda a sexta é a que o Quadro da semana mostra como
  atual (a ativa no App; na falta dela, a mais nova publicada). No sábado e no domingo é a que começa na segunda
  (`pcm.a_que_comeca`), quando ela já existe, publicada ou em rascunho do Nexus; se não existe, fica a do Quadro (semana
  vazia não se inventa). A semana que ainda não começou não cobra nada: o painel mostra as tarefas programadas por dia em
  coluna neutra, sem "% feita" e sem âmbar. **O filtro "Ver outra semana"** (`?semana=`) aceita o número ("49"), um dia
  da semana ("16/12"), a chave ("2026-W49") ou o rótulo da lista, que traz as publicadas e os rascunhos, as 40 mais novas
  (`pcm.lista_de_semanas`, `pcm.resolver`). Troca só a parte da semana (parecer, painel, gaveta e "Não coube"); os outros
  painéis seguem os de agora. A cópia guarda a semana sem pedir; a pedida é contada no pedido, da leitura que o Quadro já
  guarda (nada vai à rede). O que não vira semana nenhuma deixa a de agora e diz "Não achei a semana". O estado de cada tarefa é o do Quadro (`quadro.estado`, quatro estados); no painel a
  pausada soma com a em progresso em "em andamento", e a gaveta diz quantas são pausadas. As OS da FAMA saem da conta,
  como no Quadro.
- **MPM** é a conta "usinas com MPM do mês vencida" dos Insights, sem régua de "esperado até o dia". O `insights_pcm`
  não devolve o total de usinas nem o de tarefas do mês; por isso o "36 de 109 usinas · 49% do mês feito" e a coluna
  empilhada por cliente do esboço **não entraram** (seriam conta nova). O gráfico mostra as usinas com MPM vencida por
  cliente, e a gaveta as usinas na ordem dos Insights (a de menor parte feita primeiro).
- **Fora da programação** é o número da tela: as linhas que tiram a tarefa da programação, sem as finalizadas no
  Fracttal. As justificativas do App do dia que não tiram a tarefa são ditas à parte na gaveta, como o resumo da tela.
  Quem marcou e a observação não saem da fonte (nome de pessoa não vai ao bloco).
- **Almoxarifado** entra como painel (o saldo é da conta guardada de 5 minutos da tela). O saldo unitário é dito na
  gaveta e não soma no número, como na tela.
- **Inventário a revisar** é o número da aba (as contagens aprováveis), e não a régua "estado em revisáveis" do esboço.
- **O cliente** de cada linha é o da tela dona: na semana, o do Quadro (nome do cadastro); nos Insights e no Radar, o
  do nome da usina no Fracttal (`acompanhamento.dados.cliente_de`). Os dois nomes do mesmo cliente podem diferir na
  grafia.
- **Validade da cópia: 5 minutos** (`VALIDADE_S = 300`), e não o minuto do padrão: a Gestão PCM é um arquivo de ~15 MB
  e as fontes daqui já guardam por 5 minutos. A conta da Gestão PCM é guardada por versão do arquivo e por dia
  (`_MEMO`): a releitura de 30 s (quando alguma parte falha) não percorre as tarefas de novo. Medido em 12/12 sobre os
  arquivos reais: a semana 0,1 s e a Gestão PCM 1,0 s por leitura.

### O que ficou de fora, e por quê

- **OS fora do App:** `pcm.fora_do_app.ler()` pede a medição ao App de Campo pela rede quando a cópia de 10 minutos
  vence; o Início não dispara pedido. Segue na tela dela (PCM › OS fora do App).
- **MPA e MPS travadas** (Acompanhamento PCM): a conta é pesada e pede a Gerencial; segue na tela dela.
- **Total do mês da MPM** (usinas e tarefas do mês, % feito): não existe na função dona. Para entrar, o
  `insights_pcm.mpm_do_mes` teria de devolver os totais (mudança no módulo dono, com o teste dele).

### Como provar

`python -m pytest tests/test_inicio_pcm_12_12.py -q -p no:cacheprovider`: a vista com partes de mentira, a página
(`/?setor=pcm` e `/?parte=pcm`), a parte que não veio ("sem leitura agora", nunca zero), cada fonte contra a função
dona (a semana pelo `quadro.estado`; a Gestão PCM contra o `insights_pcm.montar`), nenhum nome de pessoa saindo das
fontes e cada link `/t/...` do bloco contra o menu e o mapa de rotas.

## O Início do setor Zeladoria (26/12/2026)

Levi, 26/12/2026: "faz uma visão de início focada na zeladoria, puxando ali programações, o que está mais urgente. Dá
uma olhada em tudo que está, todas as abas da zeladoria e puxa o que foi importante ali para o início deles"; com o
esboço na tela: "Pode implementar". O esboço está em `docs/mockups/inicio-zeladoria` do repositório da plataforma (dado
real, fica local).

**Arquivos:** `nexus/inicio/zeladoria.py` (as fontes e a `Copia`), `nexus/inicio/zeladoria_vista.py` (a vista, pura),
`templates/_inicio_zeladoria.html`, `static/inicio-zeladoria.css`, `tests/test_inicio_zeladoria_26_12.py`. As contas
moram em `nexus/zeladoria/contas_radar` (ver "As contas do Radar no servidor" em `nexus/torres/zeladoria/CLAUDE.md`).

**Quem vê:** o registro (`nexus/inicio/__init__.py`, linha `zeladoria`) nasceu com `liberado` False: só o administrador,
por `/?setor=zeladoria` ("Ver o Início como"). Vai ao time da Zeladoria (`setor_ids.ZELADORIA`) quando o Levi olhar no
ar e mandar liberar: o `False` vira `True`, e os testes `test_nasce_so_para_o_administrador...` e
`test_o_registro_de_verdade...` mudam junto.

### De onde vêm os números: as contas do clone, no servidor

As telas da Zeladoria são o clone do Radar, e as regras dele rodam no navegador. O Início não refaz regra nenhuma: o
pacote `nexus/zeladoria/contas_radar` é a cópia fiel das funções do clone (mesmo nome, mesmo resultado), e cada fonte
chama a função da tela dona. O estado é o que a torre já lê (`zeladoria/leitura.estado`; com a gravação ligada, o
estado vivo do gravador, copiado com a trava dele). Nenhum pedido novo ao banco, nada ao Fracttal, nenhum livro novo.

| No bloco | Tela dona | Função do Radar (nenhuma conta nova) |
|---|---|---|
| Programação da semana (serviços, em execução, parados, colunas por semana; gaveta das duas semanas e dos atrasados) | Zeladoria › Planejamento | `itensLinhaDoTempo()`, sem o `feito` |
| Serviços atrasados (por situação; gaveta com as etapas em falta) | Zeladoria › Serviços › Em andamento | `emAndamento(servicos do App)` (a lista do `renderAndamento`), `andamentoFaltas`, `andamentoEstado`, `andamentoSituacao` |
| Cotações esperando decisão (com o Analista, com o Head, há quanto tempo; gaveta por usina e serviço) | Zeladoria › Cotações | `cotacoesComRank()`, `familiaPendencias()["head"]`, `periodoStatusEfetivo` |
| Usinas em estado crítico (gaveta com os pontos e as rondas atrasadas) | Zeladoria › Criticidade | `criticidadeAtivos()`, `pontuacaoCriticidade`, `criticidadeFarolClasse`, `raLinhas()` + `raContagem` |
| Lavagem vencida, não feita (por cliente; gaveta com o placar) | Zeladoria › Farol Contratual | `analiseFiltrados()` e os indicadores `ANALISE_IND` |
| Pagamentos atrasados e os que vencem em 7 dias | Zeladoria › Financeiro | `financeiroAtivos()`, `statusPagamento` |
| Pendências: fornecedores não liberados, documentos vencidos, danos, fila de prioridades, contratos com alerta | Fornecedores, Documentação, Controle de Danos, Prioridades, Contratos Anuais | `farolCalculado`, `documentosEfetivos` + `docStatus`, `danoEncerrado` + `danoDiasEmAberto`, `statusPipelinePrioridade`, `contratoResumo` |

A vista só arruma: escolhe a semana, ordena, corta nas 8 primeiras (10 na programação), agrupa para o gráfico.

### Decisões

- **A semana da programação** é a de agora, de segunda a domingo; no sábado e no domingo, a que começa na segunda (a
  regra do Início do PCM). O `hoje` dela é o dia de Brasília. O serviço que atravessa duas semanas conta numa só na
  lista e nas duas colunas do gráfico.
- **O `hoje` das contas é o do clone**: a data em UTC (`contas_radar.agora_do_clone`), para o número do Início ser o
  que a tela mostra na mesma hora. Depois das 21h de Brasília as contas já estão no dia seguinte, como na tela.
- **Atrasado** (serviços) é o que a tela chama de atraso: o estado do andamento diz atraso, ou alguma etapa em falta
  passou da data prevista.
- **A espera da cotação** com o Head conta da análise; sem essa data, ou com ela ilegível, da cotação. A analisada hoje
  espera 0 dias, e a espera nunca é negativa (o caso está no teste: o 0 caía na data da cotação).
- **Crítica** é a usina com 10 pontos ou mais e sem a marca "serviço recente" (`criticidadeCriticas` do clone). A
  marcada fica fora do ranking, como na tela, e ganha uma barra própria.
- **Os nomes de cliente reservados** (a ficha `ZLTRECHO01` do clone, que casa o apelido do cliente com o cadastro)
  vêm do banco por `dados/textos_reservados`, como a página do clone os recebe. Sem eles o Farol e as cotações casariam
  menos usinas do que a tela: toda fonte diz que não leu, e o bloco mostra "sem leitura agora".
- **Nome de fornecedor, de equipe e de pessoa não aparece**: só a usina, o cliente e o serviço (nos pagamentos, o
  cliente da parcela). O fornecedor MEI é o nome de uma pessoa, e o dado da Zeladoria é reservado.
- **Os serviços do App** entram em "Em andamento" como na tela (`os_campo.em_andamento_sem_link`, a mesma lista da rota
  `/t/zeladoria/api/servicos-app`, sem os links, que pedem um pedido em curso). O livro do App fora do ar não tira os
  outros serviços: a gaveta diz que os do App não entraram.
- **Validade da cópia: 5 minutos**, a da leitura do Radar. As sete fontes de uma releitura usam um Radar só (`_MEMO`,
  30 s): montar o estado e casar as usinas levou 0,3 s nos dados de 26/12/2026.

### O que ficou de fora, e por quê

- **O mês contra a meta** (o cartão "Dezembro contra a meta" do esboço): o motor do mês do Financeiro (`finMesInfo`,
  umas 40 funções do clone) não foi copiado para o servidor. O número segue na Visão Geral e no Financeiro; no lugar
  entrou "Vencem em 7 dias". Para entrar, copiar o motor para o `contas_radar` com o teste cruzado dele.
- **A Segurança das OS** aparece sem número ("a ligar"): enquanto os terceiros não usam o link, o mural marca quase
  toda OS com dia vermelho, e um número desses na capa seria alarme falso.
- A Lixeira, os Usuários e a cobertura de usinas dos Fornecedores não são pendência de capa.

### Como provar

`python -m pytest tests/test_inicio_zeladoria_26_12.py tests/test_zeladoria_contas_radar_26_12.py -q -p no:cacheprovider`:
a vista com partes de mentira (a semana, os cortes, a parte que não veio), a página (`/?setor=zeladoria` e
`/?parte=zeladoria`), cada fonte contra a conta do Radar sobre dados de mentira, a trava do gravador, os nomes
reservados ausentes, nenhum nome de fornecedor ou de pessoa na página e cada link `/t/zeladoria/...` contra o menu. O
segundo arquivo roda o clone no node contra o pacote, valor a valor. Com os dados reais de 26/12/2026 a mesma comparação
deu 0 diferença em 16,5 mil valores, em 5 datas.

## A aba Usinas (`usinas.py`, `templates/inicio_usinas.html`, `static/inicio-usinas.css|js`; 14/12/2026)

Hebert Rabelo, nas Sugestões (16/11/2026): uma "aba de busca com relação aos ativos" (os trackers, a senha do
smartlogger, os projetos, o IP da NCU, quem cuida da usina). Levi, 14/12/2026: "Em início quero uma aba chamada
'Usinas'". Não é o Início de um setor: é uma aba de todos (`/?aba=usinas`), entre Visão geral e Atualizações. O cliente
não vê (o portão; e o Modo cliente do administrador leva 403).

**O desenho, aprovado em 4 rodadas de esboço** (cada frase virou regra da tela; o teste
`test_a_tela_segue_o_que_o_levi_aprovou` segura):
- "aparece primeiro uma tabela das usinas [...] aí se a pessoa clica, aí aparece a pesquisa dela": a tabela das
  usinas mobilizadas e a ficha no clique (uma aberta por vez; a busca que sobra com uma usina já a abre);
- colunas, todas no centro ("centralize todas as colunas"): Usina, Fracttal (o código; "esse código aí debaixo do nome
  não ficou legal não. Pode ter uma coluna para Fracttal"), Cliente, MWp, Inversores, Equipe, Técnicos, Supervisor de
  campo e Gestor de contrato. **Supervisor de campo = o Responsável O&M da usina** ("acho que é responsável O&M, né?");
  o supervisor da região de campo está vago nas 8 regiões e não é o que a coluna mostra;
- "esses textos que estão em cima do filtro [...] se tiver alguma mensagem para dar, bota ali em paralelo com o nome
  início [...] aqui menos é mais": o recado (e a parte que não foi lida) fica ao lado do título, e não há parágrafo
  em cima do filtro;
- "eu quero uns cardzinhos com o nome de cada cliente": os cards de cliente em cima, que marcam o mesmo filtro Cliente
  do painel (a etiqueta "Cliente:" do padrão não aparece aqui, porque repetiria o card);
- "a lista seja no estilo Nexus e seja digitável": o filtro é o `filtros-os.js` em modo local (busca na barra; Cliente
  e Usina digitáveis no painel, a Usina só com as do cliente escolhido);
- "tem que ter como filtrar por supervisor de campo, gestor de contrato ou equipe" (17/12/2026): mais três listas
  digitáveis no mesmo painel, com os nomes das colunas (`r`, `g`, `eq`) e a conta de usinas de cada um
  (`usinas._lista`); a usina sem o nome cai em "Sem supervisor/gestor/equipe", no fim da lista. O atalho do topo que
  abre esta aba numa aba nova está em `nexus/casca/CLAUDE.md`;
- "diminuir em 30% o tamanho da fonte, para a linha ficar um pouquinho mais baixa, para caber o máximo de usinas": a
  tabela em 9 px (27 usinas à vista em 1536 x 1000, eram 14). Em 21/12/2026 ("aumenta um pouquinho mais a fonte [...]
  Megawatt pico, inversores e cliente pode deixar no tamanho pequeno mesmo e equipe"; o Fracttal menor): 11 px em
  Usina, Técnicos, Supervisor de campo e Gestor de contrato; 9 px (`us-pq`) em Cliente, MWp, Inversores e Equipe; 7,5 px
  no código do Fracttal; os cabeçalhos e o miolo da ficha aberta seguem como eram;
- "ao expandir [...] as palavras parece que vão se chocar, não tem nenhuma hierarquia visual": na ficha, rótulo pequeno
  em cima e valor forte embaixo;
- "quando abrisse o card da usina, separasse em blocos [...] quem cuida, e aí destaca um pouco esse bloco [...] dando
  uma ênfase um pouquinho maior nos técnicos. Equipamentos, também [...] num bloquinho" (21/12/2026): cada assunto é um
  bloco de contorno (`.us-bloco`, só o clarão neutro de 4% por cima da tabela, nada de navy sobre navy); o Quem cuida
  se destaca com a faixa e o contorno verdes (`.us-bloco--quem`), com o Gestor de contrato e o Supervisor de campo numa
  linha e, embaixo, a equipe (abaixo). A régua verde à esquerda saiu (os blocos já prendem
  a ficha à linha). A usina que recebe acesso de mais de um nome da planilha diz de qual veio cada um (a Boa Esperança
  do Sul 1 e 2 recebe o "IA" e o "IB"). Com o livro vazio, a ficha diz que a planilha ainda não foi enviada (antes dizia
  que a planilha não tinha nada da usina: foi o que o Levi viu em 21/12/2026, com o livro do ar nunca enviado);
- "a parte de quem cuida, equipamentos e projetos e documentos fica em cima do senhas e acessos": essa é a ordem;
- "Queria uma visão parecida com essa [o cartão de equipe da intranet], mostrando se o cara foi desligado ou não"
  (21/12/2026): a equipe vira o cartão da intranet, "Equipe X · base Cidade/UF" com o "Ver a equipe" (a ficha em Base ›
  Equipes, que só abre para o administrador: para os outros o botão não aparece), cada pessoa de campo com o cargo e os dois celulares (o selo "Sem celular corporativo registrado" quando
  falta; o número é link `tel:`), o desligado POR ÚLTIMO com "Desligado" em vermelho (`--critico`, a única cor do
  bloco: pede correção no cadastro; fica fora das reticências do nome e do cargo) e, no pé, "Mesma equipe:" com as outras usinas da equipe, que abrem a ficha delas
  (o filtro que a esconde sai). O Gestor e o Supervisor desligados também vêm marcados. A coluna Técnicos da tabela só
  traz quem está ativo; a busca acha o desligado. A sigla e o Cluster saíram com esse cartão. Medido em 21/12: 87
  pessoas de campo nas equipes das mobilizadas, 1 desligada ainda na equipe (2 usinas), 28 com o corporativo e 65 com
  o pessoal;
- "como é um tabelão [...] ao passar o mouse em cima, destacasse a linha [...] É muito importante isso. E que tenha na
  mesma linha do título acesso de senhas [...] uma barra para pesquisar" (21/12/2026): a linha sob o mouse ganha o
  destaque do clarão de 8% (`--clarao-a08`; o `--superficie-2` das outras tabelas, por cima do clarão do bloco, tinha
  contraste 1,004 e não se via), e a busca fica na linha do título, FORA do `<summary>` (posta sobre
  a vaga `us-ac-vaga` que ele guarda; dentro dele, digitar abriria e fecharia o bloco). Ela filtra as duas tabelas pelo
  acesso, a origem, o endereço e o usuário (`data-busca`; a senha e a nota nunca), diz "N de M acessos", "Nenhum acesso
  com esse texto." quando nada casa, some com a tabela vazia e abre o bloco fechado (que pede as senhas como no clique).
  Cuidado: a ficha mora no `<tbody>` da tabela das usinas, então seletor de linha é `table.us-ac>tbody>tr`, nunca
  `tbody tr` solto (pegava o cabeçalho; foi o que a foto de 21/12 mostrou).

**De onde vem cada coisa** (nenhuma conta nova; `usinas.py`, três fontes numa `Copia` de 5 min, aquecida pela ronda do
`quente.py` em `ABAS`):
- `cadastro`: as mobilizadas do `campo/visao._Base` (a lista das telas de campo), com cliente, cidade, equipe, as
  pessoas de campo da equipe (`tn`, com o desligado `d` e os celulares `tc`/`tp`, decifrados da ficha: o telefone é dado
  sensível, só cifrado no banco; sem a chave, vazios), a equipe (`ei`) e a base (`eb`: a `base_equipe` da usina, e sem
  ela a base da região de campo), Gestor de contrato e Responsável O&M (`gd`/`rd` = desligado); os
  inversores, cabines e strings da estrutura do Nexus (`cadastro/estrutura_usina.resumo`), e sem ela o número da ficha;
- `fracttal`: os trackers (família ETKR com a descrição "Tracker...") e a estação (ESTM) dos ativos que o Nexus já
  guarda (`estrutura_usina.dimensao`; nenhum pedido ao Fracttal). Quando o cadastro diz outro número de trackers, a
  ficha mostra os dois, em âmbar (medido em 14/12/2026: igual em 67 usinas, diferente em 14);
- `acessos`: o índice do livro de acessos (`cadastro/acessos_usina.indice`), SEM senha. Ver `nexus/cadastro/CLAUDE.md`,
  seção "O livro de acessos das usinas". O endereço que é um site (http ou https) sai como link, mostrando o servidor.
A parte que não veio é dita ao lado do título e as outras seguem; sem o cadastro a tela diz "Lendo as usinas" e se busca
de novo (logo depois de subir), ou mostra o motivo com o "Tentar de novo".

**A senha nunca vem na página.** O JSON da página só sabe que a senha existe (`p`) e leva a referência do acesso (`r`).
O bloco Acessos e senhas abre FECHADO; aberto, faz `POST /?aba=usinas&acao=mostrar` com todas as referências dele (mesma
origem + o código do formulário da sessão), o servidor registra quem viu cada uma ANTES de responder e devolve as senhas
e as notas, sem cache; cada valor (ID ou endereço, usuário, senha, nota) tem o botão de copiar. Até 21/12/2026 era um
"Mostrar" por senha, com o "Ocultar" (Levi: "deixa recolhido. Se a pessoa quiser, ela expande e já mostra. E aí é
possível copiar [...] bota botões de copiar"). O pé "Acessos sem usina ligada" faz o mesmo ao abrir. Qualquer novo
desenho da tabela as tira da tela.

**As duas colunas do bloco** (Desta usina | Do cliente, "valem para todas as usinas dele"): o acesso do cliente inteiro
(o portal "Usinas (Todas)", o Scada N2, a OmniSmart) aparece na direita de TODAS as usinas do cliente (Levi, 21/12/2026:
"se for acesso inteiro para o cliente [...] que não esteja especificado nenhuma usina, aí já pode deixar aparecer ali").
Cada coluna tem pelo menos o que a tabela dela pede (`flex:1 1 min-content`) e o resto se divide: em 1366 px as
metades iguais faziam a do cliente (565 px no dado real) rolar para o lado e esconder a senha. Quando as duas não
cabem, a do cliente desce sozinha (22/12/2026: sem largura fixa de tela, que o padrão do CSS não aceita). Prova: medir `scrollWidth` = `clientWidth` de cada `.us-ac2>div` no Edge sem janela.

**O pé da aba** (fechado): "Acessos sem usina ligada" (o que a planilha traz e não ligou a usina mobilizada nenhuma:
nada some); e, só para o administrador, "Livro de acessos" (o envio da planilha: Conferir e Gravar) e "Quem viu senhas".

**O que falta e está dito na tela**: a pasta de projetos de cada usina ("nenhuma ligada": o Nexus ainda não guarda o
link); o número oficial de trackers (a ficha mostra o do Fracttal e avisa a diferença).

**Como provar**: `python -m pytest tests/test_inicio_usinas_14_12.py tests/test_usinas_ficha_blocos_21_12.py
tests/test_usinas_equipe_21_12.py -q` (planilha, nomes e telefones inventados). A tela com o dado real, só leitura:
montar a página com o cadastro do banco e o livro na memória e fotografar no Edge sem janela, trocando as senhas por
"exemplo-N" no arquivo da foto (foi a prova de 21/12/2026).
