# DESIGN.md — o visual do Nexus

O lugar único para consultar antes de desenhar ou mexer numa tela (Levi, 29/10/2026: "tem que ter um .MD só para design
para ser consultado"). A verdade das cores é o `nexus/static/nexus.css` (os dois blocos de tokens no topo dele); este
arquivo diz quais usar, para quê e as regras que os testes cobram. Regra mudou: corrija aqui e no `nexus.css` juntos.

## 1. As regras (valem para toda tela)

- **Tema escuro navy é o padrão e não muda.** O claro (08/10/2026) é escolha da pessoa, pelo botão do topo. Toda tela
  funciona nos dois.
- **Nunca lilás.** O navy arroxeado do mockup (`#191528`) não entra como fundo.
- **Cor só por token.** Nada de `#hex` ou `rgba()` em regra de CSS, nem em `style=`, `<style>` ou `fill=` de template.
  Cor nova = token novo nos DOIS blocos do `nexus.css`, com o valor do escuro e o do claro. `tests/test_tema.py` cobra.
- **Sem emoji na interface.** Severidade é cor e palavra juntas ("Agir agora" em vermelho, nunca só a bolinha).
- **Tudo em pt-BR**, inclusive comentários, `title` e `aria-label`.
- **Sem animação decorativa**; `prefers-reduced-motion` desliga toda transição. A exceção é a abertura do Nexus Pocket, pedida pelo Levi.
- **No claro nada esmaece por opacidade** (linha concluída, cartão cancelado): vira `--superficie-2` com texto `--mudo`,
  porque a opacidade derrubava o contraste a 2,4–3,5:1 no branco.
- **Verde Grid é superfície, não texto, no claro:** o `#a9db21` dá 1,6:1 no branco. Texto verde é sempre `--verde-texto`.
- **Explicação mora no "!" amarelo ao lado do título** (05/11/2026, Levi: "Disclaimers de 'entenda o que aconteceu'
  'o que é' precisa estar em um símbolo de exclamação amarelo no estilo segurança > extintores ... padrão nexus!"):
  "Entenda esta tela", "De onde vem", "Como se conta", "Como funciona", "Como ler", "Como vale", "O que é" e a
  legenda de termos nunca ficam soltos na tela, nem no pé dela. Componente na seção 6; `tests/test_explica_padrao.py`
  cobra, em `<b>` ou em `<strong>` (o "Como vale." em `<strong>` passava até a revisão de 05/11/2026).
- **Contraste AA (4,5:1)** em todo texto do claro, sobre o branco, o `#f5f6f8`, o `#eceef2` e o fundo "-suave".

## 2. Cores

As principais. A lista completa (transparências por alfa, séries de gráfico, mapa, papel de impressão) está no
`nexus.css`, comentada.

| Token | Escuro | Claro | Para quê |
|---|---|---|---|
| `--fundo` | `#090d18` | `#fcfcfc` | fundo da página |
| `--superficie` | `#161d30` | `#ffffff` | cartão, bloco, tabela |
| `--superficie-2` | `#1c2640` | `#f5f6f8` | seção, cabeçalho de tabela, linha em hover |
| `--superficie-3` | `#243154` | `#eceef2` | hover forte, cartão em foco |
| `--barra` | `#0d1526` | `#eef2f7` | barras e trilhos |
| `--tinta` | `#e9eef6` | `#1f2937` | texto principal |
| `--tinta-2` | `#c3cad7` | `#475569` | texto secundário, corpo de parágrafo |
| `--mudo` | `#96a0b4` | `#5a6475` | rótulo, legenda, o que é menos importante |
| `--linha` / `--linha-forte` | branco 9% / 16% | navy 10% / 18% | bordas e divisórias |
| `--verde` | `#a3d900` | `#a9db21` | botão primário, aba ativa, barra: SUPERFÍCIE |
| `--verde-texto` | `#c4e755` | `#566610` | texto verde (o eyebrow, um link de destaque) |
| `--sobre-verde` | `#191528` | `#0d1526` | texto em cima do verde |
| `--foco` | `#a3d900` | `#566610` | contorno do foco do teclado |

O topo é navy com o logo branco nos dois temas (o bloco do escuro vale de novo dentro do `.topo`).

**O semáforo.** O token simples é para TEXTO (a palavra, a bolinha do `gc-status`). O `-suave` é o fundo da etiqueta.
O `-cheio` é para ÁREA: barra, borda grossa de destaque, preenchimento com texto escuro por cima (`--sobre-cheio`).

| Nível | Texto escuro / claro | Área (`-cheio`) escuro / claro | Palavra de exemplo |
|---|---|---|---|
| ok | `#4ade80` / `#166b36` | `#4ade80` / `#3dbb68` | Operando, Em dia |
| alerta | `#ffd83d` / `#7a5200` | `#ffd83d` / `#f0b429` | Atenção |
| severo | `#ff9f43` / `#a33d00` | `#ff8f3c` / `#f59342` | Severo |
| crítico | `#ff5b6e` / `#b42230` | `#ff5b6e` / `#ef5d6e` | Agir agora |
| info | `#7fb8ff` / `#0a5fc4` | `#7fb8ff` / `#5c9cf5` | Em análise, Desempenho |
| sem comunicação | `#b39dff` / `#7442d1` | — | Sem comunicação |

**Fica igual nos dois temas, de propósito:** a foto ampliada é sempre escura (`--foto-*`); a assinatura e a folha de
impressão são sempre papel branco (`--papel-*`); a cor de DADO (a da pessoa no Quadro da equipe, a da etiqueta do
Fracttal) é a mesma nos dois, com texto escuro por cima. A página da Plataforma no Tempo real fica no escuro dela.

**A torre Zeladoria usa a paleta do Nexus** (Levi, 03/11/2026, depois de ver a 1ª versão em preto, azul e lima: "bote aquele azul nexus para ficar no padrão nexus de planilha e cards"). O clone do Radar não carrega o `nexus.css` (as regras dele brigariam com as do clone): a torre põe na página só os blocos de token do `nexus.css` (`tokens_do_nexus`, tirados do arquivo ao servir), e o bloco `zeladoria-paleta` aponta cada variável do clone para um token (`--bg` = `--fundo`, `--surface` = `--superficie`, `--accent` = `--verde`...). O botão do clone é o retângulo do `gc-btn`. O tema é o do Nexus: o `<html>` do clone leva `data-theme` (o do Radar) e `data-tema="claro"` (o do Nexus). Detalhe em `nexus/torres/zeladoria/CLAUDE.md`.

**Gráficos e mapa:** as séries (`--serie-*`) e as rampas de calor do Mapa de risco (`--calor-*`, um matiz por rampa,
luminosidade monótona) já têm token nos dois temas. Série nova passa pelo validador do dataviz antes de virar token.
A irradiação tem as suas (10/12/2026): `--serie-ghi` (azul), `--serie-poa` (laranja), `--serie-poari` (bronze) e
`--serie-satelite` (vermelho; o SARAH-3 e o INPE se distinguem pelo traço), as mesmas na Satélite e na Análise de ETM.
Série não usa token de severidade (`--critico`, `--severo-cheio`...): a cor de severidade é só para severidade.

## 3. Tipografia

| Uso | Fonte | Medida |
|---|---|---|
| Título da página (`.titulo-pagina`) | Raleway 800 (`--font-display`) | 30px / 36px |
| Interface e texto (`body`) | Poppins (`--font-sans`) | 14px / 1.5 |
| Parágrafo de abertura (`.lead`) | Poppins | 15px / 1.6, até 760px de largura |
| Eyebrow (`.gc-eyebrow`, a torre acima do título) | Poppins 500, MAIÚSCULA, verde-texto | 12px, espaçamento 2px |
| Título de seção (`.ui-kicker`) | Poppins 700, MAIÚSCULA, mudo | 10px, espaçamento .14em |
| Rótulo de campo e de número (`.gc-rotulo`, `.kb-kpi-rot`) | Poppins 700, MAIÚSCULA, mudo | 11px |
| Número grande (`.gc-numeros .v`) | Poppins 600 | 27px / 32px |
| Código, commit, carimbo (`.gc-dado`, `code`) | IBM Plex Mono (`--font-mono`) | 13px |

A tabela é a do estilo Grid, o padrão; os outros cinco trocam as duas famílias no `static/temas.css`, sem mudar a medida.
Número em coluna ou em cartão leva `.gc-num` (algarismos de largura igual). As fontes vêm do Google Fonts (Poppins
400–700, Raleway 700–800, IBM Plex Mono 400–500), carregadas no `base.html`.

## 4. Medidas e tela pequena

- Raios: `--raio-tag` 6px (etiqueta), `--raio-controle` 8px (botão, campo), `--raio-md` 10px (cartão, caixa).
- Topo: `--topo` 60px; 56px no celular. O que gruda embaixo dele usa `var(--topo)`, nunca o número.
- **Menu recolhido (trilho de ícones):** passar o mouse num ícone abre ao lado a caixa com o nome da área e as telas
  dela (`.menu-voo`, o verde da tela pronta e a tela aberta, como no menu aberto); o clique no ícone leva à 1ª tela.
- **Número no menu (23/12/2026):** `.menu-conta`, vermelho, só para o que espera a pessoa. Na área fechada, à direita do
  nome; aberta, ao lado da tela, na coluna do ícone; no trilho, no canto do símbolo. A regra em `nexus/casca/CLAUDE.md`.
- **Barra de ícones e estilos visuais (23 e 27/12/2026):** opções de cada pessoa na Personalização. São seis estilos (Grid, o
  padrão, Fria, Quente, Dark, Cyberpunk e Indie), cada um com letra, forma, cartão e fundo próprios; o semáforo é o mesmo em
  todos. A tela nova sai certa nos seis com três cuidados: cor, letra e raio só por `var(--token)`; o cartão que fica direto
  na página é `.bloco`, `.kb-kpis` ou `.cn-tab`, ou tem a classe dele nas duas listas do fim do `nexus.css` ("O cartão e o
  fundo do tema"); e nada depende da largura exata da Poppins. Texto sobre cor cheia usa o par `--*-cheio` com
  `--sobre-cheio`: com `--alerta`, o número some no claro. Regra em `nexus/casca/CLAUDE.md`.
- **Busca do menu (14/11/2026):** o campo no alto do menu, na altura de um item (`.menu-busca`); o achado em destaque
  é o texto mais forte com o sublinhado verde, sem fundo (`mark.menu-achado`); a pergunta que trouxe a tela vai embaixo
  do nome em letra menor (`.menu-pergunta`). No trilho sobra a lupa. Regra em `nexus/casca/CLAUDE.md`.
- **Até 820px:** o menu sai da lateral e abre pelo botão "Menu" (um checkbox, sem JavaScript), por cima da tela; some o
  nome de quem entrou.
- **O celular (25/12/2026, Levi: "deixar mais responsivo [...] para a visão do celular ficaria melhor"):** o topo é uma linha
  só (o símbolo, "Nexus", o avatar e o Menu). O que vale para toda tela está no fim do `nexus.css` ("O Nexus no celular") e
  chega sozinho a quem usa as classes comuns; não refaça na folha da área:
  - `.gc-subabas` corre para o lado numa linha, com a aba aberta à vista; em `.gc-titulo-explica` o "!" segue a última palavra do título,
    e com a caixa aberta o toque fora só a fecha (acionava o link que estivesse embaixo do dedo);
  - `.gc-btn` com 40px de altura e `.gc-campo` com 44; letra de 16px nos campos (menor, o iPhone dá zoom na página ao tocar);
  - `.cn-filtros` em duas colunas: ponha o rótulo e o campo no mesmo `<label class="ext-filtro">` (soltos, saem um por linha);
  - `.conteudo--moldura` sem margem, com a altura em `100dvh` (com `100vh` a barra do navegador esconde o fim da tela).
  - tabela em que só a 1ª coluna cabe: `cn-tab cn-tab--cartao` faz de cada linha um cartão, e o `data-rot` da célula é o
    rótulo que o cabeçalho escondido deixou de dizer (Colaboradores, Acionamentos).
  A tela que usa `zoom` para diminuir a letra no computador volta a `zoom:1` aqui. O que se toca numa tabela tem 36px.
- **O Nexus Pocket (27/12/2026)** é a versão de celular à parte, com o desenho dela: linhas finas de ponta a ponta, sem cartão fora
  do início, e os tokens `--np-*` do `nexus.css` nos dois temas. O movimento dela sai do JavaScript (`element.animate`), e não do
  CSS, que o navegador zera quando as animações do Windows estão desligadas (é o caso do PC do Levi). A regra em `nexus/pocket/CLAUDE.md`.
- **De 821 a 1180px:** o menu estreita (196px) e o setor do topo encolhe.
- **Até 1180px:** o botão de tema mostra só o ícone.
- **A prova é a 375px:** nenhuma rolagem lateral da página (tabela larga rola dentro da própria caixa).
- **As larguras de quebra (`@media`) são seis:** 480 (celular pequeno), 640 (celular), 820 (o menu vira botão), 900
  (tablet), 1100 (desktop estreito) e 1180 (o menu estreito). O par de cada uma vale (`max-width:639px` com
  `min-width:640px`). Em 08/11/2026 havia mais de 15 larguras diferentes, e o responsivo de uma tela não batia com o da
  vizinha; as antigas estão em `tests/test_larguras_de_quebra.py` e só diminuem (sai a da tela conferida a 375px e no
  desktop com a largura padrão mais perto). CSS novo com outra largura não passa no teste.

## 5. Como uma tela se monta

**A regra de toda tela nova (Levi, 23/12/2026):** "eu queria muito que fosse uma regra. Se for criar qualquer coisa, a gente
tem esse padrão aqui. O padrão de KPI é o mesmo que está em chamados e garantias. O padrão de filtros é o mesmo que está
no OS Creator histórico de OS. E assim por diante." E por quê: "Aqui o sistema ele não é para itens, não. São para as
pessoas de campo que querem facilidade, querem uma solução fácil e rápida." Exemplo vivo: Usinas 360° → Rondas.

| O quê | Como | Com o quê |
|---|---|---|
| Números do alto | faixa baixa, até cinco, cada um filtra a lista | `_kpis.html` (`faixa`, `kpi`) |
| Filtros | uma busca e o botão **Filtros**; uma etiqueta por filtro aplicado | `data-fo` + `filtros-os.js` |
| Lista | cabe na tela; setas e números de página; quantas linhas tem a página, no canto direito de baixo | `data-paginas` + `paginas-lista.js` |

**A exceção é o PCM**, que prefere os filtros soltos na tela ("Exceto quando eu quero um filtro mais solto, que é no caso
das telas ali do PCM, que eles preferem solto"); os números e as páginas são os mesmos. Os números grandes de antes
(`.cn-numeros`, `.gc-numeros`) não entram em tela nova: `tests/test_padrao_de_tela_2312.py` barra, e a lista das telas
antigas só encolhe (mexeu numa delas, passe para o padrão).

De cima para baixo, no `{% block conteudo %}`:

1. `p.gc-eyebrow`: a torre (ou o setor).
2. `h1.titulo-pagina`: o nome da tela, com o "!" das explicações ao lado (`div.gc-titulo-explica`, seção 6).
3. `nav.gc-subabas` (se houver abas): a ativa leva `aria-current="page"` e ganha o sublinhado verde.
4. A faixa dos números (`_kpis.html`).
5. A busca e os Filtros, sem texto em cima deles (o recado vai no "!" do título).
6. A lista (ou os cartões). `h2.ui-kicker` antes de cada seção, quando há mais de uma.
7. `p.aviso` para o que a pessoa precisa saber AGORA (sem dado, setor sem tela, leitura que falhou); `.mudo` para a nota
   que muda com o dado. Como a tela funciona e de onde vem o dado não ficam aqui: vão para o "!" do título.

Dado que veio pela metade não vai para a tela: a tela diz o que falta (`CLAUDE.md` raiz, "Confiabilidade antes de
tela"). Como criar a tela de uma torre (a rota, o template, o menu): `nexus/torres/CLAUDE.md`.

## 6. Componentes

- **Botão** `.gc-btn` + uma variante: `--primario` (verde, a ação principal), `--contorno` (a ação
  secundária), `--fantasma` (ação discreta, como no topo). O desabilitado é global (`.gc-btn:disabled`, 10/12/2026):
  apagado e sem clique. Texto só para o leitor de tela: `.sr-only` (global no `nexus.css`). O `--ui` que aparece nos templates não tem regra no CSS: não
  muda nada.
- **Etiqueta de situação** `.gc-status` + `--ok`, `--alerta`, `--critico`, `--info` ou `--neutro`: bolinha e palavra
  na cor do nível, sobre o `-suave`. Sempre com a palavra.
- **Lista de sugestões de um campo** `input[data-lista]` + `nexus/static/lista-sugestoes.js` (`.ls-menu`, 12/11/2026): no lugar do
  `<datalist>` do navegador. Colada embaixo do campo, filtra sem acento e sem caixa, setas, Enter, Esc; opções num
  `<script type="application/json">` cujo id vai no `data-lista`. Fixa na tela e reposicionada ao rolar (o overflow de
  tabela não a corta).
- **O "!" das explicações** (`nexus/templates/_explica.html`, o padrão de toda tela desde 05/11/2026; nasceu em
  Segurança → Extintores): o círculo amarelo com "!" ao lado do título; o clique abre a caixa por cima da tela, com a
  borda bevel amarela, e clicar fora ou o Esc fecha (`base.html`). No celular a caixa fica presa à tela, com 16px de
  cada lado. Uma tela tem UM "!": explicações diferentes viram parágrafos dele, na ordem em que se lê. Uso:
  `{% from "_explica.html" import explica %}`, o h1 dentro de `<div class="gc-titulo-explica">` e, logo depois dele,
  `{% call explica('Entenda esta tela') %}<p><b>De onde vem.</b> ...</p>{% endcall %}`. Legenda de termos coloridos:
  `explica(titulo, pe, termos=True)` com `termo('Atrasado', 'critico')` e `<dd>`. O que NÃO vai para o "!": erro,
  dado faltando, aviso que muda com o dado e a instrução de uma ação (esses ficam onde a pessoa age).
- **Os números do alto** (o molde de Chamados → Garantias; a regra de toda tela nova desde 23/12/2026): `{% from "_kpis.html"
  import faixa, kpi %}`, com o estilo `.kb-kpis` no `nexus.css`. Até cinco numa faixa baixa (70 px), o rótulo em cima, o
  número e a nota curta na mesma linha. O que filtra é um link (`href`); o escolhido leva o traço verde (`ativo`) e o
  clique de novo tira. Cor (`tom`) só no número que pede ação, e nunca no zero. Sem dado é "–". A lista filtrada na
  própria página (o Almoxarifado) usa a macro irmã, de `pcm/_almox_filtro.html`. O número que abre uma janela ou
  ordena a tabela, sem endereço próprio, é um botão (`acao`; a Visão do responsável).
- **Tabela com áreas** (a Visão do responsável, 23/12/2026; Levi: "bota um destaque maior entre as áreas"): cada área é um
  bloco separado por um vão, com a faixa e o fundo da cor dela só no cabeçalho, sem ícone e com a ponta de 6 px. A cor da
  área nunca é a do semáforo.
- **Lista em páginas** (`nexus/static/paginas-lista.js`, `.pl-*` no `nexus.css`; 23/12/2026, Levi: "Você tem que dar um scroll
  gigante para ir para a próxima página [...] O certo seria uma seta"; "Faz por página, página 1, 2, 3. E aí tem o contador
  ali do lado inferior direito. Quantas linhas tem cada página"): `<table data-paginas>` dentro de um
  `data-paginas-caixa`. A página tem as linhas que cabem na janela (no mínimo 6; 10 no celular, com os botões presos
  embaixo), ou as que o `data-paginas="25"` disser. As setas e os números ficam no meio e não mudam de lugar enquanto se
  clica; a conta, à direita. Nada de "1 a 13 de 423" nem "próximas 123". A linha tem de ser UMA (`table-layout: fixed`, o
  texto que sobra no mouse). As linhas vêm todas no HTML: passando de ~1.500, a página vem do servidor, com o mesmo pé.
  O OS Creator serve uma cópia do script (`os_web/static/paginas-lista.js`, um teste compara): mudou aqui, copie para lá.
- **Tabela de lista** (22/12/2026, Levi): cabeçalho e dados no centro da coluna, a tabela encostada na moldura do cartão e a mesma
  margem dos dois lados (14 px, a mesma entre os blocos). Exemplo vivo: PCM → Almoxarifado (`.inv-card` + `.alm-t.inv-t`).
- **Tabela que se copia e se baixa** (`nexus/static/tabela-copiavel.js`, 09/12/2026; o jeito do Conversor da Coletas): na
  `<table data-copiavel="celulas">`, segurar e arrastar marca o retângulo e, ao soltar, ele vai para a área de
  transferência (TAB entre colunas, o número como a tela mostra, com vírgula: o Excel pt-BR cola número); o clique copia a
  célula; Esc tira a marca. Em cima à direita, a barra `.tc-barra` com **Copiar tabela** (a tabela inteira com o cabeçalho)
  e **Excel** (o .xlsx montado no servidor, número como número e data como data, tudo centralizado): macro `barra(id)`
  de `performance/_tc_barra.html`. `data-copiavel="barra"` = só os botões (a linha que abre algo no clique); a coluna com
  `data-tc-fora` (as ações) não entra; o nome do arquivo vem do `data-tc-nome` da tabela.
  A tabela de dados mora numa caixa: o fio `--linha`, o canto `--raio-md`, a `--superficie` e o cabeçalho numa faixa da
  `--superficie-2`, com a linha em hover (a `.cn-tab` do Campo; a `.sat-tabela-rola` da Validação de dados desde 10/12/2026).
- **Janela modal com lista:** o menu do `lista-sugestoes.js` vai para dentro do `<dialog>` aberto (a janela fica numa
  camada por cima da página e a lista presa ao `<body>` abria atrás dela; 09/12/2026).
  A lista abre no foco só quando o foco é da pessoa (o Tab, ou o toque no campo ou no rótulo dele); o foco posto por
  código ao abrir a janela não abre a lista (ela cobria os campos de baixo e os botões). Digitar abre sempre.
  O campo que já traz uma opção inteira da lista (o dia que a tela pôs, a coluna proposta) abre com a lista **toda**,
  a dele marcada; digitar filtra (10/12/2026: na Curva do dia da Análise de ETM a lista abria só com o dia do campo).
- **Chip** `.gc-chip`: filtro ou escolha que liga e desliga (redondo, com borda).
- **Campo** `.gc-campo`, com `.gc-rotulo` acima e `.gc-ajuda` abaixo (`.gc-ajuda--erro` quando errado).
- **Cartão de torre** `.card-torre`: o ícone em verde-texto, o nome e a contagem à direita. Sem tela pronta, ele não é
  link e diz "Em construção".
- **Bloco que recolhe:** `<details>`/`<summary>` sem JavaScript, com a seta desenhada no CSS (duas bordas giradas) e o
  marcador do navegador escondido. Exemplos: o dia das Atualizações (`.atu-dia`, a seta à esquerda e o total na ponta
  direita) e a Sugestão (`.sug-dobra`).
- **O pedido de dados** `nexusPedir(caminho, opcoes)` (`nexus/templates/_pedir_js.html`, no `<head>` do `base.html`,
  08/11/2026): o endereço pelo `nexusRota`, a sessão encerrada leva ao login, o "entre pelo Fracttal" volta como
  `e.login`, e o erro do servidor vira a frase dele (`e.message`). Tela nova pede por ele; as antigas mudam aos poucos
  (eram 61 `fetch` em 32 templates, e 13 tratavam a sessão vencida cada um do seu jeito).
- **JavaScript da tela em arquivo:** o JS grande vai em `nexus/static/<area>-<tela>.js` (`<script src>` no mesmo ponto
  da página), com o dado do servidor num `<script type="application/json">`; dentro do HTML só o pouco que precisa de
  Jinja. Exemplos: `pcm-quadro.js`, `cadastro-equipamentos.js`.
- **Ícones:** Phosphor regular, `<i class="ph ph-<nome>">` (a folha vem do unpkg no `base.html`). No topo, o ícone do
  tema é desenhado no CSS, sem `<svg>`: as telas com gráfico procuram o primeiro `<svg>` da página.

## 7. Como provar uma mudança de visual

- `python -m pytest -q tests/test_tema.py`: os dois blocos com os mesmos tokens, o escuro congelado
  (`ESCURO_DE_SEMPRE`), nenhuma cor fixa nos `.css` e templates, todo `var()` existe e o contraste AA do claro.
- A tela no navegador, **nos dois temas, no desktop e a 375px**: sem rolagem lateral, sem erro de JavaScript, todo
  texto legível. Numa cópia de prova, nunca na 5070 (`CLAUDE.md` raiz, "Para provar uma mudança").

Mais detalhe: o tema e como ele chega (cookie, botão, OS Creator) em `nexus/casca/CLAUDE.md`, seção "Tema escuro
(padrão) e claro"; o desenho original da casca em `docs/superpowers/specs/2026-09-29-casca-nexus-design.md`, seção 9.
