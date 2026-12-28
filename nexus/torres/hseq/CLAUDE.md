# CLAUDE.md — Segurança · HSEQ

Torre do menu "Segurança · HSEQ". Telas vivas: a **Mesa da Segurança** (a primeira, 24/10/2026), **Extintores** (com o
relatório de cada cliente e usina em PDF e Excel, a foto diária dos fora do em dia e as tratativas, desde 24/11/2026, e o que mudou nos atrasados, desde 25/11/2026), **EPI e EPC** (com o mesmo relatório, desde 23/11/2026), **APR e PT** (09/10/2026), **Colaboradores** (05/11/2026, as pessoas do cadastro e a documentação de segurança de cada uma) **Incidentes** (24/11/2026, os relatos de segurança do App de Campo) e **DSS** (14/12/2026, a aderência ao Diálogo Semanal
de Segurança pelo relatório de presença do Teams). Riscos da semana
ainda é placeholder (a view com a mesma rota vence a genérica). As contas moram em `nexus/hseq/`; a view e o
template, aqui.

**O desenho da Segurança (24/10/2026, escolhido pelo Levi numa amostra com dado real).** Os filtros em squircle; os
cartões de responsável, a caixa dos não reconhecidos e o aviso do fim da tela em bevel (`corner-shape` em `hseq.css`; o
navegador que ainda não o desenha mostra o arredondado de sempre); o resto como no Campo. O aviso (`_legenda.html`, macros `legenda` e `termo`; desde 05/11/2026 EPI e EPC e a Mesa o têm na exclamação amarela do
título, o `explica` de `_explica.html`, e não mais no fim da tela) é a caixa com a borda amarela da dos não reconhecidos: o título, cada termo
com a cor dele e o que quer dizer, e o pé ("Esses avisos no final da tela pode ficar como bevel mas com uma borda
parecida com o aviso de extintores não reconhecidos"). Até ali era o parágrafo corrido do `cn-nota`. Em Extintores
o aviso ("Como cada extintor entra") fica numa exclamação amarela ao lado do título, que abre a caixa por cima da tela
(macro `aviso`; Levi, 24/10/2026: "deve ficar compactado em um símbolo de exclamação amarelo, quando a pessoa clica
aparece o comunicado"); clicar fora ou Esc fecha; no celular a caixa vem presa à tela.

## Como entregar (direto na `main` desde 16/12/2026)

Levi, 16/12/2026: "Ela pode dar o push na main ali"; "ela tem que ter liberdade também de criar, respeitando a estrutura
de dados e não editando nada, só usando o que tem"; "O que não pode fazer é alterar a estrutura de dados, ficar criando
novas estruturas de dados, [...] descontinuando alguma coisa. Agora, se for só para adicionar um visual, usando o que
tem, beleza." Até 16/12 o trabalho entrava por pull request com a conferência `pasta-da-area`, que parou em dezembro (o
GitHub bloqueou o `pull_request_target` em repositório público).

**Como subir.** Quem programa a Segurança tem o papel **maintain** no repositório, que a regra da `main` deixa passar
(e que não mexe nas configurações do repositório): commite e faça push direto na `main`. Antes: `git fetch` e
`git rebase origin/main`, `python -m pytest -q` com o `.env` na pasta (o teste dos nomes só roda com ele), a tela no
navegador no desktop e em 375 px, e este `.md` atualizado no mesmo commit. Push na `main` é produção em ~2 min; de
segunda a sexta, das 7h às 19h, sai no máximo um reinício por hora: junte o trabalho num push só (`[agora]` na mensagem
só para produção quebrada). Nunca force push (a regra recusa).

**Pode, sem pedir:** tela, aba, gráfico, filtro, tabela, indicador e relatório (PDF, Excel) na área da Segurança, lendo
o que o Nexus já tem pelas funções que já existem (o cadastro, `nexus.campo.visao`, `nexus.dados`, os livros do banco),
sem mudar essas funções; e gravar o que a Segurança já grava, nos livros e colunas que já existem, do jeito de hoje.

**Não pode (fale com o Levi antes):**
- estrutura de dados nova: livro, aba ou coluna nova no banco, fato ou dimensão nova no catálogo
  (`nexus/hseq/catalogo.py` ou o central), arquivo de dados novo guardado no servidor;
- alterar a que existe: o nome ou o tipo de uma coluna, o grão, a chave, o que vai cifrado;
- descontinuar: apagar ou parar de gravar livro, coluna, rota, tela ou função que alguém usa;
- mexer fora da área: o App de Campo (`nexus/campo/`), os dados (`nexus/dados/`), o cadastro, o PCM, a casca, o login, o
  menu, outras torres, `app.py`, `nexus/config.py`, `requirements.txt` e `.github/`.

O visual precisa de um dado que o Nexus não tem? Pare e peça ao Levi: ele decide onde e como o dado entra. A regra de
05/11/2026 ("Dado novo no banco, sem esperar ninguém", o livro novo pelo catálogo da Segurança) acabou em 16/12;
`tests/test_hseq_catalogo.py` continua segurando que o catálogo da Segurança só tem fato da área `hseq`.

**Área da Segurança:** `nexus/torres/hseq/` (rotas, templates e este `.md`), `nexus/hseq/` (a regra sem Flask; o
`catalogo.py` só com o Levi), `nexus/static/hseq*` (o estilo), `tests/test_hseq*.py` e o desenho e o plano em
`docs/superpowers/specs/` e `docs/superpowers/plans/` com "hseq" ou "seguranca" no nome. O repositório é público: nenhum
nome de colega, e-mail, CPF, telefone, print ou dado de cliente em arquivo versionado (teste com nome fictício), e
segredo só no `.env`.

## Mesa da Segurança (24/10/2026)

Levi: "Criação de mesa da segurança, como PTs atrasadas, extintores vencidos, usinas sem luvas"; e, no mesmo dia, "quero
duas visões: Por responsável e cliente (...) não queria em formato de lista mas em agrupamentos para o TST saber onde
atacar!". A primeira tela da torre, do setor Segurança (`Tela.do_setor`: quem é dele a vê sem marcar em Base → Acessos).
Rota `/t/hseq/mesa` (`mesa()`), template `mesa.html`; as contas em `_pendencias()` e `_cartoes()` na torre.
- **A faixa** (`kb-kpis`) com os quatro números de agora: **PTs paradas** (esperando o De acordo há mais de 2 h, a régua
  do Campo), **Extintores vencidos** (e em quantas usinas), **Não reconhecidos** (já sem os excluídos) e **Usinas sem
  luvas**. Embaixo, a linha **Atenção** (Levi, na visão geral: "Os quatro + os de atenção"): extintor perto de vencer,
  sem atualização (só o que não está vencido nem perto de vencer, para não contar duas vezes), usina sem verificar as
  luvas e nova ronda pedida que a equipe ainda não refez.
- **Agrupar por Responsável UFV** (o padrão) ou **Cliente** (`?ver=cliente`): um cartão por grupo (bevel), com o total do
  que pede ação agora, os quatro números e, no pé, os de atenção que ele tem; o que tem mais primeiro, o "Sem
  responsável O&M / Sem cliente" por último. Nenhum caso aparece um por um na tela.
- **A visão geral** (a TST, 24/10/2026: "Adicionar uma opção de visão geral (um resumo com todas as pendências, sendo
  possível filtrar por cliente, por UFV e por supervisor) e ter a opção de baixar"): os filtros **Cliente, UFV e
  Responsável UFV** (`FILTROS_MESA`; o supervisor é o Responsável UFV, o mesmo dos cartões), em cascata como os de
  Extintores (`_opcoes_ext`, com as listas tiradas das pendências), valem na faixa, na linha de atenção, nos cartões e
  na planilha. **Baixar planilha** (`/t/hseq/mesa/pendencias.xlsx`, `planilha.gerar_pendencias`): a aba Resumo (uma
  linha por responsável ou cliente, os oito números) e uma aba por pendência, caso a caso (`ABAS_PENDENCIAS`), com os
  filtros e a fonte que não foi lida no topo. Medido no banco real em 24/10: 42 KB.
- Cada número leva à tela de origem filtrada pelo grupo e pelos filtros do alto (`_links`; Levi, 26/10/2026: "o certo
  é cada opção levar a um caminho filtrado. Então PTs parados vai levar para APR e PT > Esperando o de acordo > Tabela >
  Filtra o responsável"): as PTs paradas, à tabela de APR e PT com "Parada há mais de 2 h" e o cliente, a usina e o
  responsável; os extintores, à tabela de Extintores no Status (Atrasados, Não reconhecidos, Perto de vencer, Sem
  atualização); as luvas, à tabela de EPI com "Sem luvas" ou "Sem verificação" (a UFV vai na busca dele, que não tem o
  filtro de usina); a nova ronda pedida, a Extintores do grupo.
- Só lê; a fonte que falha diz e o número dela vira "—", sem derrubar as outras. Não lê o Fracttal.
Prova: `tests/test_hseq_mesa.py` (os grupos, os filtros em cascata, os de atenção e a planilha).

**O e-mail semanal das pendências** (24/10/2026; `nexus/hseq/email_semanal.py`, livro
`nexus_hseq_email · fato_email_pendencias`, no catálogo antes da 1ª gravação). A TST: "Receber report semanal das pendências por email, pra mim e pro
supervisor responsável"; Levi escolheu mandar pelo App de Campo, que já manda e-mail. Da segunda depois das 07:00 de
Brasília até o fim da semana (a API fora a segunda inteira não perde a semana; auditoria de 08/11/2026) o Nexus monta o e-mail de cada destinatário com as mesmas contas da Mesa (`_pendencias(fl)`) e publica uma
linha por destinatário, uma vez por semana (o livro é lido antes de montar, pelas abas conferidas, para o laço de 10 min não refazer os e-mails); o App lê, manda e diz o que mandou.
- **Quem recebe:** a TST (as pessoas do setor Segurança em Base → Acessos → Pessoas e setores, pelo código do e-mail) com todas
  as usinas, e cada Responsável UFV com pendência, só com as usinas dele e **a TST em cópia** (03/11/2026, Levi:
  "sempre mandar para responsável e deixar a [TST] em cópia"; quem copia é o App, com os destinatários das linhas
  `papel=tst` da mesma semana: o livro e a assinatura não mudam, o rodapé e a prévia dizem), pelo código do usuário do Fracttal ligado a ele
  ou, sem ele, do e-mail da ficha (`destinatarios`). Sem código, não recebe: a prévia lista quem ficou de fora (medido
  no banco real em 24/10: 1 da TST e 5 responsáveis recebem, 2 responsáveis sem código; em 03/11 eram os mesmos dois:
  a ficha sem e-mail e, no Fracttal, outro sobrenome, que o critério do login não liga. Resolvido no mesmo dia com o
  e-mail da conta do Fracttal na ficha, nos dois donos do cadastro (o PC, publicado no banco, e o servidor): 7
  responsáveis recebem, nenhum de fora. Caso igual se resolve assim, nunca pelo nome).
- **O que vai no livro** (a API é compartilhada, regra 8): o código (HMAC) e o número da pessoa, nunca nome nem e-mail.
  O assunto e o corpo (texto e HTML) levam os quatro de agora, os de atenção, as usinas com mais pendências (até 25) e
  dois botões, sempre pelo número da pessoa (`?r=`): o responsável abre o **Painel dele no Usinas 360°** (ex-Campo · App) (03/11/2026,
  Levi: "tem que ser o nexus > campo app > painel (filtrado no responsável)"; o Campo traduz o `r`), a TST, a Mesa; e
  a planilha da Mesa filtrada, com o selo XLSX. Cada linha assinada (HMAC, rótulo `nexus:hseq:email`).
- **O visual** (03/11/2026, Levi: "Deixe a estrutura um pouco mais bonita e o link para o arquivo em excel deixe mais
  bonito e formatado"): HTML de e-mail (tabelas e estilo na linha, coluna de até 600 px, botões em célula com fundo,
  que o Outlook respeita), com o cabeçalho navy e a linha verde, os dois números da semana, as listas com o zero
  apagado e a tabela por usina. As cores ficam em hex no `COR` do módulo, como as do PDF: o leitor de e-mail não lê as
  variáveis do `nexus.css`. Conferido a 600 e a 375 px.
- **O App** (contrato fechado com a sessão do App de Campo em 24/10/2026): acha o e-mail pelo código (o cadastro e as
  atribuições que ele conhece; a TST sem código casa no e-mail do aviso das luvas), manda pelo Microsoft Graph com fila
  e reenvio, saindo de naoresponda@ (a T.I. liberou o Graph em 29/10; até ali o tenant barrava com "AppOnly
  AccessPolicy"), e confirma no livro `email_app_campo · Envios` (no catálogo: Semana, Destinatário (HMAC), Papel,
  Enviado em, Via, Tentativas, Erro e Situação; o que não sai até a segunda seguinte vence).
- **O teste** (30/10/2026, Levi: "faça testes mandando pra mim!"): o App tem uma trava de teste (o servidor dele a partir
  da v313; o /health diz `hseqEmail.modo`) que manda toda linha só para o Levi, com "[Teste · TST]" ou "[Teste ·
  responsável]" no assunto, e nada grava no Envios. A W44 foi publicada à mão: 6 linhas, 6 códigos casados, 6 e-mails
  entregues, 0 erro. Ela fica no livro até sair das 4 últimas semanas (abaixo) e vence sozinha. **A trava só sai a partir de segunda 02/11**, com o
  OK do Levi: antes disso a W44 seria a semana corrente e iria aos destinatários reais.
- **O livro guarda só as 4 últimas semanas** (08/11/2026; Levi: "tem alguma utilidade esse livro? se não pode apagar"). Ele é a
  caixa de saída: o App lê a semana, manda e confirma nele, e a linha que não sai vence na segunda seguinte. Por isso o
  livro fica, mas NÃO só cresce (a exceção declarada no `catalogo.py`): o `publicar` grava a semana corrente e as 3
  anteriores (`SEMANAS_GUARDADAS = 4`) mais as linhas novas; a corrente nunca sai.
- **Ligar:** ligado no servidor por padrão desde 30/10 (o Levi não tem acesso ao `.env` de lá);
  `NEXUS_HSEQ_EMAIL_AUTO=0` desliga, e não liga onde `NEXUS_CAMPO_AQUECER=0` (o PC e a cópia de prova). Quem chama o
  laço é o `servir.py`, nunca o `app.py`. A **prévia** (`/t/hseq/mesa/email`, o botão "Prévia do e-mail semanal" da Mesa, só para quem decide
  na Segurança) mostra quem recebe nesta semana e o e-mail de cada um, com os nomes, que o livro não leva.
Prova: `tests/test_hseq_email.py` (quem recebe, o e-mail sem nome de pessoa e assinado, o link `?r=`, a prévia e quem a
vê, a publicação uma vez por semana, onde ela liga, o catálogo).

## Extintores

Levi, 09/10/2026: "Gostaria de adicionar no Nexus algo que inseri no app: Extintores. Ficará no módulo de segurança.
Nele será possível ver a tabela dos extintores com uma visão do que está atrasado, perto de atrasar e sem atualização a
mais de 30 dias. Preciso da visão por supervisor."

**De onde vem.** A ronda de extintores do App de Campo (v247, 08/10/2026) substituiu o Microsoft Forms da TST. O
cadastro inicial é a planilha de controle da TST (773 extintores em 81 usinas; 7 usinas sem par no Fracttal ficaram
fora, 58 extintores) e fica **fora do Fracttal** (código próprio `<cb>-INFC1-PPCI-EXTnn`). O App publica no banco o
livro `extintores_app_campo`, de hora em hora com os outros livros dele (timer `nexus_workbooks_sync`, aos :25). Nada
de Azure. **Carga única em 09/10/2026, 22:54** (Levi: "traga para o banco do nexus agora"): o livro foi criado pelo
Nexus, do próprio cadastro do App (`ferramentas/carregar_extintores_cadastro.py <extintores_cadastro.json> --gravar`:
773 linhas, conferidas valor a valor depois de gravar, 0 diferença; o status da TST calculado no dia da carga). Até o
App publicar, a conferência de todos é a do Forms da TST; quando o App publicar (v257, sync-xlsx com replace), a
gravação dele substitui esta e traz as conferências feitas no App. Sem o livro, a tela diz que os extintores ainda não
chegaram.

**O contrato** (`nexus/hseq/extintores.py`, `COLUNAS`; coluna nova só no FIM). Aba `Extintores`, 1 linha = 1 extintor
com a última conferência: `Código`, `Usina` (nome do Fracttal), `Código da usina`, `Tipo de ativo`, `Ativo` (código do
Fracttal de onde ele fica), `Local`, `Posição`, `Classe`, `Peso (kg)`, `Validade da recarga` e `Validade do
hidrostático` (`MM/AAAA`, só o ano, `Sem data`, `Sem selo`), `Última conferência` (`AAAA-MM-DD`, dia de Brasília),
`Origem da conferência` (`App` ou `Forms da TST`), `Conferido por (HMAC)`, `Carga`, `Itens NÃO` (as chaves do App
separadas por `; `), `Fotos`, `Tem informação adicional` (sim/não: a observação do técnico **não** vai, a API tem
leitura aberta), `Status` e `Motivo` (os do App na hora da publicação) e `Origem do cadastro`. O histórico (1 linha =
1 extintor × mês) vai num livro próprio, `extintores_conferencias_app_campo` · `Conferências` (o App sobe uma aba por
livro: o sync-xlsx com replace troca o livro inteiro): registrado no catálogo, a tela ainda não usa. Os dois fatos
(`extintor`, `conferencia_extintor`) estão em `nexus/dados/catalogo.py`, estado origem. Sem uma das colunas da conta (`ESSENCIAIS`)
a tela diz qual falta e não mostra número.

**As contas** (nossas, no dia de Brasília; o status que o App manda não entra):
- **Atrasado**: a recarga (2º nível) ou o teste hidrostático (3º nível) venceu. A etiqueta vale até o último dia do mês;
  só o ano, até 31/12.
- **Perto de vencer**: não está atrasado e uma das duas vence em até 30 dias.
- **Sem validade**: a recarga sem data e nada vencido nem a vencer em 30 dias (nunca vira "em dia").
- **Em dia**: o resto. As quatro são exclusivas e somam o total.
- **Sem atualização**: última conferência há mais de 30 dias, ou nunca. Soma-se às outras: a faixa não fecha o total.
- **Status da TST** (crítico, atenção, ok, ok sem validade): a regra da aba Legenda da planilha da TST, a MESMA do App
  (`_ext_status`), com a carga e os 9 itens. Sem conferência nenhuma, não há status.

**A tela** (o desenho de 18/10/2026; o de antes, por usina e dia com cartões por região de campo e gestor, saiu). De
cima para baixo: a faixa de números (cada um filtra a tabela), a caixa dos não reconhecidos, os **filtros** e, logo abaixo
deles, a Tabela (o padrão) ou os cartões **Por responsável**.
- **Filtros** (Levi, 18/10: "Quero os filtros que estão antes de extintores não reconhecidos, acima da tabela"; "De
  filtros quero apenas cliente, usina, responsável UFV, equipe e o campo para digitar!"; `FILTROS_EXT` na torre):
  Cliente, Usina, Responsável UFV, Equipe, a busca e, desde 24/10/2026, o **Status** (`f`, o mesmo da faixa:
  Atrasados, Perto de vencer, Sem validade, Em dia, Sem atualização e Não reconhecidos; Levi: "Adicione também um
  filtro de status (...) Insira não reconhecidos no status também!"). Com "Não reconhecidos", a tabela fica só com as
  usinas que têm não reconhecido e, nelas, só eles (`_lista` na torre: o não reconhecido não tem situação). Os cinco
  primeiros: **em cascata** como a tela Técnicos por usina do PCM (cada lista traz o que existe com os outros filtros;
  a escolhida fica mesmo sem resultado), com o "Sem cliente / Sem responsável O&M / Sem equipe" no fim
  (`extintores.valor_do_filtro`). O Responsável UFV é o Responsável O&M da ficha da usina (o setor "Responsáveis
  UFV"). Saíram a região do Brasil, a região de campo e o gestor, e com eles o filtro que vinha do login (o Supervisor
  de Campo abria na região dele): **ninguém abre filtrado**. Valem na faixa, na caixa, na tabela, nos cartões e no
  "Baixar". O cliente vale também no EPI, que segue com os filtros do Campo.
- **Agrupar por Cliente** (o padrão; Levi, 18/10: "Quero agrupado por Cliente, abrindo o cliente terá as usinas desse
  cliente. É importante ter a coluna do responsável desse usina e o ou os técnicos da usina!";
  `extintores.por_cliente`) e **por Extintor** (`ver=extintor`: o mais grave primeiro; no filtro "sem atualização", a
  conferência mais antiga primeiro). **As colunas desde 24/11/2026** (o mockup aprovado pela Segurança; antes eram
  Situação, Última conferência, Responsável, Técnicos e Recarga mais próxima, as três do meio só com o cliente aberto):
  a **bolinha** da situação mais grave (sem título; a palavra no `aria-label`; a mesma régua e a mesma cor da Situação),
  **Cliente e usina** (no cliente, a seta e "N usinas" embaixo; na usina, recuada, "Responsável UFV · Equipe" embaixo
  em letra pequena e os técnicos no `title` dessa linha), **Qtd. de extintores**, **Última inspeção** (a data e "hoje",
  "ontem" ou "há N dias" embaixo, azul passados os 30 dias do "sem atualização"; na USINA a conferência mais recente dos
  extintores dela, no CLIENTE a MAIS ANTIGA entre as usinas dele, para não esconder usina parada, e a usina nunca
  conferida é a mais antiga), **Status** (centrado), **Evolução** (as tratativas, abaixo) e os três pontos. A recarga
  de cada extintor segue na tabela dele, que não mudou. O Status (24/10/2026, no lugar do "Status da TST": "vai
  quebrar o texto a cada assuntos (...) A ideia é ficar algo bem mais visual") é uma linha por situação com a cor dela,
  só as que não são zero ("116 atrasados", "40 perto de vencer", "77 sem validade", "335 em dia", "13 não
  reconhecidos"). No celular (até 640 px) cada linha do cliente e da usina vira um cartão, com o rótulo de cada
  campo, como na ficha do colaborador. A linha do cliente abre as usinas dele **na mesma tabela**
  (UMA linha por usina, `por_usina`: a última conferência é a mais recente dos extintores dela), e a usina abre os
  extintores numa tabela menor, cada um com a conferência dele. Ordem: o mais grave primeiro, depois a recarga mais
  próxima; "Sem cliente" por último. Com o filtro de cliente o cliente já abre; com o de usina, a usina também.
- **Os técnicos** vêm da tela Técnicos por usina do PCM (`extintores.tecnicos_por_usina`, livro `nexus_pcm_atribuicoes`:
  quem vê e ronda a usina no App, um embaixo do outro; o apoio agendado para depois de hoje ainda não conta). Lista que
  não foi lida: a tela avisa, e a usina não ganha técnico nem "sem técnico" (desde 24/11/2026 eles vão no `title`
  da linha do responsável). Medido em 18/10: 174 usinas com técnico,
  68 com dois.
- **A página é leve: o resumo vem nela, os extintores só ao abrir a usina e a foto só no clique** (19/10/2026). O
  Raio-X do servidor às 17:15 pegou a tela 21 s montando a página (o servidor é um notebook que também roda o banco, e
  enquanto isso o resto do Nexus fica lento): a visão por cliente levava TODOS os extintores, escondidos (897 KB, 1.105
  linhas), e abrir uma usina pedia todas as miniaturas juntas. Levi: "primeiro mostra a informação e só quando a pessoa
  clica que começa a carregar as imagens". Agora a página leva só as linhas de cliente e de usina, com todos os campos
  de antes; a linha da usina busca os extintores dela na 1ª vez que abre (rota `extintores_usina`, o pedaço
  `_extintores_usina.html`, os mesmos filtros da tela e o da faixa, a usina com o cliente) e os guarda na página
  ("Carregando os N extintores...", e na falha o "Tentar de novo"); com o filtro de usina (o clique num não
  reconhecido) eles já vêm na página. Nenhuma lista leva `<img>` de extintor: no lugar da miniatura, o botão "Foto" com o
  dia da foto, e a caixa das Rondas pede a imagem no clique. **Até 5 fotos por conferência** (30/11/2026, a Segurança:
  "só estão conseguindo colocar 1 foto por extintor, podemos aumentar esse número pra 5?"; feito com o chat do App de
  Campo): o App manda cada foto com o `n` (0 a 4), o `total` da conferência (1 a 5) e a assinatura v2
  ("código|dia|ts|n|total|sha256"; sem `n`, a v1 e a foto 0; o `total` tira do mesmo dia as fotos com `n` >= total, o
  técnico que refaz o extintor com menos fotos),
  o Nexus guarda o conjunto da conferência mais recente (`<código>.jpg` e `<código>~<n>.jpg`, o dia de cada uma no
  `.json`; a conferência nova apaga o conjunto anterior; uma trava por extintor) e o botão vira "Fotos (N)": as outras
  vão escondidas ao lado (`ext-foto-mais`) e o visualizador passa por elas com as setas. Cada foto tem o seu endereço
  (`/t/hseq/extintores/foto/<código>/<n>.jpg`); o PDF leva a primeira. Prova: `tests/test_hseq_extintores_cinco_fotos.py`. As linhas do extintor moram em `_extintores_linha.html`
  (a tela e o pedaço usam as mesmas). Cada linha de cliente e de usina vai numa linha só do HTML (o recuo pesava ~20 KB).
  Medido no banco real (só leitura, no PC): de 897 KB e 1.105 linhas para 199 KB e 207; quente, de 0,16 s para 0,05 s;
  o pedaço de uma usina, 1 a 10 KB em 0,01 s. Os testes do orçamento: nenhuma `<img>` de foto nas listas, a página sem
  linha de extintor, com 810 extintores abaixo de 200 KB, o pedaço só com a usina dele e a linha da usina com os campos.
- **Cabe a 1440 px** com as usinas e os extintores abertos (medido no banco real, 18/10: a caixa tem 1.168 px). O cliente
  abrindo uma tabela dentro da linha e a usina outra dentro dela pedia 1.212 px; com as listas "N atrasados · ..." numa
  parte só, 1.391. Por isso: cliente e usinas na mesma tabela, as listas quebram entre os itens (`ext-lista`) e o nome da
  usina, do cliente e do responsável quebram entre as palavras (cada técnico numa linha). A 375 px a tabela rola dentro
  da caixa e a página não passa da largura.
- **Por responsável** (`modo=responsaveis`; o filtro da faixa volta à tabela): um cartão por Responsável O&M da usina,
  como a Central de atenção, com os mesmos números dos cartões de antes; o clique leva à tabela filtrada por ele.
- A usina vai **sem a região ao lado** (Levi, 11/10: "Em usina pode tirar a região do lado, fica estranho!"). 300 linhas
  na visão por extintor. O CSS é o `campo.css` e o `hseq.css` (a tabela, os filtros e a caixa).
- **Os três pontos da linha** (Levi, 24/10/2026: "ao invés da coluna relatório, pode substituir para três pontos ao
  passar o mouse na linha, aí clicando nos três pontos tem duas opções: Exportar PDF, Exportar planilha"): a última
  coluna, sem nome ("tira esse nome ações de uma coluna que não existe"), tem o botão que aparece ao passar o mouse (no
  celular, sempre). O menu é UM só, no fim da tabela: o clique o leva para a linha e põe nele os endereços dela
  (`data-args`, os filtros da linha; `nexusRota`); com um menu por linha a página passava dos 200 KB do orçamento. Na
  usina, para a Segurança, o menu tem também **Pedir nova ronda** (`data-ronda`), ver abaixo.
- **O relatório é só unitário, de cada cliente e de cada usina, em PDF e em Excel** (nos três pontos). Levi, 18/10: "O
  relatório quero a opção de ser unitário (...), pode tirar esse RELATÓRIO EM PDF que tira em massa!" (o formulário do
  PDF de todos saiu da tela); a TST, 19/10: "tem como eu baixar um relatório dos extintores por cliente?" e "e excel
  tbm? pq às vezes o cliente pede". A linha do cliente leva `cliente`, a da usina leva `cliente` e `usina` (o nome da
  usina sozinho não basta, ver abaixo), sempre com os filtros da tela e o da faixa; o cliente ou a usina inteira, todos
  os dias, como anexo (`extintores-<cliente ou usina>-<hoje>.pdf|.xlsx`). O PDF e o Excel saem do MESMO recorte
  (`_do_relatorio` na torre). A rota do PDF ainda aceita `dia` (o link de antes) e, sem `usina` nem `cliente`, gera o de
  todos. **Excel** (`nexus/hseq/planilha.py`, rota `/t/hseq/extintores/relatorio.xlsx`): aba "Extintores", uma linha por
  extintor na ordem da tabela (cliente, usina, responsável, técnicos, o extintor, as validades como a etiqueta diz e o
  dia em que vencem como data, a situação, a conferência como data, quem conferiu pelo nome, a carga, os itens com NÃO,
  o status da TST e o motivo), com o título, quando foi gerado e os filtros em cima, o cabeçalho congelado e o filtro do
  Excel; aba "Não reconhecidos" quando o recorte os leva (a regra do PDF). Sem cor nem fórmula: o texto que começa com "=" vai como texto (Local, Posição e Classe são digitados; auditoria de 08/11/2026). Medido em 19/10 no banco
  real (só leitura): os 11 clientes com o Excel igual à tela, extintor por extintor contado; o da Thopen (550
  extintores) em 0,5 s, o PDF dela em 3,4 s.
- **A usina se separa pelo ID do cadastro, não pelo nome** (`extintores.chave_usina`): o cadastro tem duas "Linhares 1"
  (ES), uma da Axis e outra da Thopen, e pelo nome as duas se juntavam (achado em 19/10/2026 conferindo o Excel com a
  tela: 13 extintores da Thopen estavam na Axis). Vale nos grupos, na contagem de usinas da faixa e nos cartões; os
  links da usina levam também o cliente.

**Na tabela, as partes de cada célula ficam lado a lado** (Levi, 09/10/2026, sobre a 1ª versão, que punha o detalhe
sempre na linha de baixo: "se tem espaço para botar paralelo então deixe paralelo"). A parte é inteira e só desce de
linha quando a coluna não comporta. Medido em 09/10 com os 773: a 1920 px, 0 de 2.100 células quebram (41 px por
linha); a 1440 px, a tabela cabe na largura e as partes descem onde falta espaço. Para caber a 1920: o código do ativo
fica no title do Local, a validade distante não ganha frase, o status da TST não repete a validade (só a carga e os
itens com NÃO; o motivo inteiro no title, com teto de 240 px) e a origem do Forms, "Forms". As partes são `inline-block`, não flex: com `flex-wrap` o Chrome mede a coluna como se cada parte fosse uma
linha e quebrava 718 células a 1920 px.

**Números de 09/10/2026** (cópia de conferência com o cadastro da TST no lugar do livro): 773 extintores em 81 usinas,
**260 atrasados** (37 usinas), 29 perto de vencer, 121 sem validade, 363 em dia, **698 sem atualização** (a última
conferência do Forms é de março a agosto). 149 extintores (22 usinas) caem em "Sem região de campo": usinas de equipes
que não estão em nenhuma região da estrutura de O&M (o conserto é no cadastro, como na Central). Todas as 81 usinas
ligaram ao cadastro do Nexus; todas as regiões estavam com supervisor e coordenador em vaga.

**Como provar.**
- `python -m pytest -q tests/test_hseq_extintores.py`: as regras num dia fixo (inclusive a virada do mês e os limites
  de 30 dias) e a tela com o banco falso do Campo (livro ausente, faixa, cartões por responsável, a tabela por cliente
  com o responsável e os técnicos e a que abre sozinha, a ordem, os cinco filtros em cascata acima da tabela, ninguém
  abre filtrado pelo login, os técnicos não lidos, coluna faltando, o Baixar de cada usina e o não reconhecido que leva
  à usina).
- Regra igual à do App (fora do repositório: o cadastro tem nome de usina e o repositório é público): extrair
  `_ext_status` e `_ext_validade_fim` do `function_app.py` pelo AST e rodar as duas no `extintores_cadastro.json`. Em
  09/10: 424.377 comparações (773 × 549 dias, 01/08/2026 a 31/01/2028), 0 diferença; o status gravado no cadastro,
  773 de 773.

**Relatório em PDF** (`nexus/hseq/relatorio.py`, rota `/t/hseq/extintores/relatorio.pdf`; Levi, 09/10, com as
observações da TST: "TODOS OS EXTINTORES, CRÍTICOS, ATENÇÃO, OK · DETALHES DO EXTINTOR · o padrão será as fotos ao lado
de cada extintor, mas será possível puxar relatório só dos críticos"). Desde 18/10/2026 a tela só pede o de cada usina
(o "Baixar"; o de todos saiu da tela, ver "A tela"). Dentro do PDF, o agrupamento é por usina e dia, com os filtros da
tela; o filtro do relatório é o status da TST (`status=todos|criticos|atencao|ok`; o OK leva o "OK sem
validade"; nunca conferido só entra em "todos"). Com fotos (o padrão): cada extintor num quadro, a foto ao lado dos
detalhes; `fotos=0`: uma tabela por usina e dia. A FOTO é a cópia de 600 px em
`<dados>/hseq/extintores/fotos/pdf/<código>.jpg` (`fotos.foto_pdf`), feita UMA vez por foto recebida e refeita quando o
App manda outra (a inteira fica mais nova que a cópia); extintor sem foto sai com "Sem foto no Nexus". O PDF vai em
binário (`rl_config.useA85 = 0`): o ASCII85 padrão do reportlab, em Python puro (sem o acelerador em C), custava ~20 ms
por foto e +25% no arquivo. Por quê (14/10, com as 90 primeiras fotos da v265 do App): o PDF de todos reduzia as 90
fotos de 1600 px a cada pedido — 64,7 s no servidor, crescendo a cada conferência. Medido no PC com os 778 e 90 fotos
diferentes: todos, de 6,9 s e 3,5 MB para 4,6 s e 2,7 MB (o 1º pedido depois de foto nova, 5,5 s: faz as cópias); só os
críticos, de 2,0 s para 1,6 s; ~4,0 s do PDF de todos é a montagem das 108 páginas, com ou sem foto. Biblioteca:
reportlab (BSD, no `requirements.txt`). Sem o livro do App, a rota volta para a tela.

**Fotos** (`nexus/hseq/fotos.py`; Levi, 09/10: "quando tiver foto (ronda de extintor feita no app) ao expandir a usina e
aparecer os extintores deve ter a opção de visualizar foto"). A foto mora no App e o Nexus não lê o Azure: **o App envia**
a foto de cada conferência num `POST /t/hseq/extintores/foto` (multipart: `codigo`, `dia` AAAA-MM-DD, `ts` epoch,
`assinatura`, arquivo `foto`). Assinatura = HMAC-SHA256 hex de `"código|dia|ts|sha256 hex da foto"` com a chave
`HMAC-SHA256(NEXUS_PESSOA_HMAC, "nexus:hseq:fotos-extintor")`: a chave que o App e o Nexus já têm, nenhuma configuração
nova (sem ela a rota responde 503). O Nexus confere a assinatura e a hora (15 min), abre a imagem, regrava em JPEG de
até 1600 px e guarda a mais recente de cada extintor em `<dados>/hseq/extintores/fotos/<código>.jpg` (+ `.json` com o
dia); foto de dia mais velho não substitui. É rota sem login (`auth.ROTAS_PUBLICAS`), e só por POST. Na tabela
(a usina aberta e a visão por extintor), o extintor com foto ganha o botão "Foto" com o dia dela (até 19/10/2026, uma
miniatura: ver "A página é leve"); o clique abre a caixa das fotos da ronda e só então pede a imagem (setas andam entre
as fotos da usina). O PDF põe a mesma foto ao lado do extintor. No servidor (19/10): a listagem da pasta
(`fotos.disponiveis`) fica guardada 30 s e o `receber` a renova. O temporário da foto e do texto leva o id da thread (o reenvio do App com o 1º POST ainda rodando dava FileNotFoundError), e a assinatura se compara em bytes (letra fora do ASCII é 401, não 500); auditoria de 08/11/2026. A miniatura (rota `?mini=1`,
`fotos.mini`, cópia `mini/`) saiu em 08/11/2026: a tela não a pedia desde 19/10.

**O App envia desde a v265 (14/10/2026).** Até ali a foto ficava só no App: o técnico fotografava, e o PDF de 13/10 saía
sem foto (Levi, 14/10: "o Nexus precisa receber a foto!"). Um timer do App, a cada 10 min (minutos 4, 14, 24...), manda
as conferências com foto que o Nexus ainda não aceitou, da mais velha para a mais nova; a conferência refeita com outra
foto vai de novo. A 1ª volta (03:54Z) mandou as 90 pendentes desde a v257, todas "200 foto guardada". Conferido no
Nexus de produção: 90 extintores com miniatura, em 16 usinas, e o PDF da Aquiraz 2 (CRS200-INFC1-PPCI-EXT01) de 13/10
com a foto ao lado. Prova de uma foto: `GET /t/hseq/extintores/foto/<código>.jpg` (com login) e o botão "Foto" na
Tabela (os cartões Por responsável não têm foto).

**Não reconhecido em campo** (Levi, 14/10/2026). Na Axis Linhares 1 - ES a equipe fez a ronda e só achou 4 dos 17
extintores do cadastro, e o App não tinha como dizer isso ("pode ter um botão no app de campo de 'Não reconhecido' para
o extintor e aí apareceria para a pessoa da Segurança"). O contrato com o App, duas colunas no FIM do livro
`Extintores`: `Não reconhecido em` (AAAA-MM-DD de Brasília, a marca que vale) e `Não reconhecido por (HMAC)` (a pessoa,
como o `Conferido por`); vazias quando não há marca ou quando uma conferência depois dela a desfez (o App limpa;
`extintores.nao_reconhecido` é a defesa: conferência depois da marca ganha, no mesmo dia vale a marca). O que o Nexus
faz:
- o não reconhecido sai de TODAS as contas: situações, sem atualização, cartões, Visão do responsável e o PDF por
  status (pode não existir);
- a tela o lista numa caixa âmbar logo abaixo da faixa (a marca mais nova primeiro, com quem marcou e a conferência de
  antes), e a faixa ganha o número "Não reconhecidos", que leva a ela; a caixa recolhe pelo título (Levi, 24/10/2026:
  "ser possível encolher essa informação para ter o foco na tabela"), aberta na 1ª vez, e cada navegador lembra a
  última escolha (`localStorage`, `nexus.hseq.naorec`); a linha (e o nome da usina, pelo teclado) leva à
  tabela filtrada naquela usina, com o cliente e a usina abertos (Levi, 18/10/2026: "ao clicar na linha já encaminhe
  para a tabela filtrando aquela usina");
- o PDF de todos põe uma seção à parte no fim e o número na casa que sobrava do resumo; o "Baixar" de uma usina leva
  os daquela usina (com o `dia` do link de antes, os marcados naquele dia); o de só críticos/atenção/OK e o da faixa,
  não;
- livro sem as duas colunas (o App antes da versão que as publica): ninguém é não reconhecido.
Prova: `tests/test_hseq_extintores.py` (os testes do não reconhecido).

**A Segurança decide na usina** (24/10/2026; `nexus/hseq/decisoes.py`, o livro `nexus_hseq_extintores`, registrado no
catálogo antes da 1ª gravação; lido pelas abas conferidas, porque a listagem que omite o livro por um instante é "não li", não "sem decisões": o extintor excluído voltava como vencido por 1 minuto, auditoria de 08/11/2026). Levi: a pessoa da Segurança pode aceitar o não reconhecido "e aí o extintor vai sumir ou
solicitar que o técnico faça uma nova ronda"; "ao ir para a usina a TST resolve"; e, na 2ª rodada, "pedir uma nova
ronda é uma nova ronda do zero então será por usina, por extintor é só o botão de aceitar, quando a TST aceita o
extintor é excluído e vai para um histórico de extintores excluídos com o motivo 'Não reconhecido em campo'".
- **Onde:** na usina, na tabela geral. Os não reconhecidos dela vêm em cima dos outros extintores (fundo âmbar, situação
  "Não reconhecido"), fora das contas; a linha da usina diz "N não reconhecidos", e a usina em que a equipe não achou
  nenhum extintor também aparece. A caixa âmbar do alto só aponta para a usina.
- **Excluir** (`fato_exclusao_extintor`), por extintor, de dois jeitos: o **Aceitar** do não reconhecido (pergunta
  antes; motivo "Não reconhecido em campo", responde à marca daquele dia) e o **botão direito** na linha de qualquer
  extintor (Levi: "o técnico pode ir na linha do extintor, clicar com o botão direito e poder excluir o extintor"; a
  caixa pede o motivo, Retirado da usina, Duplicado no cadastro ou Outro, este com a observação, que vai só cifrada).
  O excluído sai das contas, da faixa, da tabela, da Mesa, do PDF e do Excel (`decisoes.separar`) e vai para
  **Excluídos** (`modo=excluidos`, o mais novo primeiro, com o motivo e quem). **Volta** se a equipe o conferir numa
  ronda de um dia depois da exclusão (existe), e o histórico diz "voltou: conferido em dd/mm".
- **Pedir nova ronda** (`fato_pedido_ronda`), da usina inteira, do zero, nos três pontos da linha da usina. A linha
  mostra "nova ronda pedida em dd/mm · N de M refeitos" e o item do menu diz que já foi pedida. A ronda é do zero e
  vale pela hora (combinado com o App de Campo em 24/10/2026, v296, que aplica a MESMA regra e mostra a ronda pendente
  à equipe): o pedido sai quando TODOS os extintores atuais da usina, sem os excluídos, chegam conferidos depois dele
  (a "Recebida em", UTC, do livro `extintores_conferencias_app_campo · Conferências`, lido só quando há pedido:
  `extintores.recebidas`) ou marcados como não reconhecidos depois dele; pedido às 10h e ronda às 14h do mesmo dia é
  atendido. Usina que já tem pedido pendente recusa o 2º (ele zeraria o que a equipe já refez). A marca de não reconhecido conta pela hora a partir da v296 do App (o "Não reconhecido em" passa a vir com a hora UTC
  em que o servidor a recebeu); antes, só com o dia, ela conta do dia seguinte ao pedido em diante; usina sem extintor segue
  pendente. Grava também o nome da usina que o App usa (`usina_app`).
- Saiu a "Editar quantidade de extintores" (Levi: "como cada extintor tem um cadastro unitário então o certo seria" a
  exclusão por extintor).
- **A informação adicional da última ronda no clique da linha** (26/10/2026, Levi: "caso na última ronda tenha
  informações adicionais quero ao clicar na linha que apareça as informações, caso não tenha que venha uma
  notificação"; `nexus/hseq/info_extintor.py`). O livro do App só diz "Tem informação adicional" (sim/não): o texto é
  livre (pode ter nome) e a API tem leitura aberta. Por isso ele vem como a foto: o App envia num `POST
  /t/hseq/extintores/info` (`codigo`, `dia`, `ts`, `texto`, `assinatura` = HMAC-SHA256 hex de "código|dia|ts|sha256 hex
  do texto" com `HMAC-SHA256(NEXUS_PESSOA_HMAC, "nexus:hseq:info-extintor")`; 15 min de janela), e o Nexus guarda o da
  conferência mais recente CIFRADO (Cofre) em `<dados>/hseq/extintores/info/<código>.json`, nunca no banco; texto vazio
  apaga. Toda linha de extintor leva `data-info` (o sim/não do livro) e a marca "com informação adicional"; o clique
  abre a caixa com o texto (`/t/hseq/extintores/info/<código>`, com login) ou, sem informação, o aviso "Extintor X sem
  informações adicionais na última ronda". Com o sim e sem o texto (o App ainda não envia), a caixa diz que ele ainda
  não chegou. Contrato mandado à sessão do App de Campo.
- **Editar o extintor** (`fato_edicao_extintor`; a TST, 24/10/2026: "Eu consigo editar o cadastro de extintores?"), no
  mesmo botão direito ("Editar extintor"): a caixa vem com o que a tela mostra (local, posição, classe, peso e as duas
  validades; o código não muda, nem se cadastra extintor novo, que entra pelo App) e grava só o que mudou
  (o JS desabilita o campo igual ao que a caixa abriu, para a página velha não desfazer a edição de outra pessoa; `decisoes.editar`, `campos` = JSON {coluna do livro do App: valor novo}). As validades no formato da etiqueta
  (recarga MM/AAAA ou Sem data; hidrostático AAAA, MM/AAAA ou Sem selo), o peso em kg (vazio não mexe: há extintor
  sem peso no cadastro). Local, posição e classe vêm numa lista com tudo o que já foi registrado no cadastro (Levi,
  26/10/2026: "todas as classe possíveis e posições possíveis e locais possíveis registrados até o momento"; a lista
  vem do Nexus ao abrir a caixa, `/t/hseq/extintores/opcoes`, para não pesar a página), com "Outro (escrever)" para o
  que ainda não existe; até ali eram campos com sugestão do navegador, que abria a lista fora do lugar. A tela mostra o
  editado na hora, com a situação refeita (`extintores.editado`, por cima da
  linha do livro guardada em `_bruto`) e a marca "editado dd/mm", em todas as contas (a Mesa, o PDF e o Excel
  também, porque a edição entra no `decisoes.separar`), até uma conferência num dia depois da edição; aí vale o que o
  App publicar.
- **Quem:** o administrador e quem é do setor Segurança (`decisoes.pode_decidir`), sempre com um login de pessoa (a
  senha de administrador vê os botões e é recusada: o histórico guarda quem fez). Os outros veem a situação sem botões
  nem botão direito. Gravar: POST com a trava `_de_outro_site`, 303 de volta à usina com o aviso (`?ok=`/`?erro=`, que
  não seguem nos links).
- **O App lê o livro desde a v296 (24/10/2026)**, a cada 5 min: aplica as exclusões e os pedidos de ronda (as mesmas
  regras daqui). A edição entra no App quando ele ler o `fato_edicao_extintor` (o contrato foi mandado à sessão do App
  de Campo); até lá, ela vale só no Nexus. O contrato: as linhas do `fato_exclusao_extintor` (código, motivo,
  `marca_dia`), do `fato_pedido_ronda` (`usina_id`, `usina_app`) e do `fato_edicao_extintor` (código, `campos`), cada
  uma assinada com HMAC (rótulo `nexus:hseq:extintores`, a chave derivada da NEXUS_PESSOA_HMAC, como as atribuições do
  PCM; os textos assinados em `decisoes.assinatura`): o App aplica só a linha assinada.
Prova: `tests/test_hseq_decisoes.py` (as regras da volta e da ronda pendente, quem pode, a assinatura, o Aceitar e o
histórico, o botão direito com o motivo, a ronda da usina, a edição e a régua dela, a senha de administrador, o filtro
de Status, o catálogo).

**As tratativas** (24/11/2026, a entrega 2 do mockup aprovado pela Segurança; `nexus/hseq/tratativas.py`, livro
`nexus_hseq_extintores_tratativas`, no `catalogo.py` antes da 1ª gravação). O que a Segurança fez com o cliente ou a
usina que tem extintor vencido: Cliente notificado por e-mail, Recarga agendada, OS de recarga aberta, Troca realizada,
Aguardando cliente ou Outro (este pede a observação).
- **Num livro só delas**, não numa aba do `nexus_hseq_extintores` como pedia o mockup (a Segurança, 25/11/2026): o App de
  Campo lê o livro das decisões a cada 5 min, e o código dele não está aqui para confirmar que ignora uma aba nova.
- **Para quem vale:** o cliente inteiro grava o `cliente_id` do cadastro (`usinas.cliente_id`, que a linha do extintor
  passou a levar, `extintores.linha`), numa linha só e nunca o nome; a usina grava o `usina_id` e o `cliente_id` dela.
  O grupo "Sem cliente" só registra por usina.
- **Qual aparece na linha** (`_evolucao` na torre): no cliente, a mais nova entre as do cliente inteiro e as das usinas
  dele; na usina, a mais nova que vale para ela, contando as do cliente inteiro. A mais nova é pelo dia da tratativa e,
  no mesmo dia, pela hora em que foi gravada. A linha diz o tipo (com um ícone desenhado: o mockup usava emoji, que o
  Nexus não usa), o dia, "N tratativas · última por <quem>" e os links Ver histórico e Registrar; sem nenhuma,
  "Nenhuma tratativa" em vermelho.
- **A caixa** (uma só na página, `#hs-trat`): os tipos em chips, a data em dd/mm/aaaa (hoje por padrão, recusada no
  futuro, no navegador e no servidor, pelo relógio da tela), "Vale para" (o cliente inteiro com as N usinas, ou uma
  delas, montado das linhas da tabela) e a observação (até 300 letras); embaixo, o histórico do mais novo para o mais
  velho, que vem do Nexus ao abrir (`extintores_tratativas`; a página leva só a última de cada linha).
- **Quem registra:** quem decide nos extintores (o administrador e o setor Segurança, `decisoes.pode_decidir`), com
  login de pessoa, e o pedido de outro site é 403. Os outros veem a Evolução e o histórico, sem o Registrar. Quem
  registrou e a observação vão só cifrados (o Cofre), a linha vai assinada (rótulo `nexus:hseq:tratativas`).
Prova: `tests/test_hseq_tratativas.py` (o cliente pelo ID e nada em claro, o que não grava, quem pode, a mais nova de
cada linha, o histórico, quem só vê, a caixa, o catálogo) e os de Extintores com a tabela nova. Conferido no navegador
em 25/11/2026 com os dados dos testes (fictícios): a 1440 px a tabela tem 1.178 px, e a 375 px a página não passa da
largura.

**O que mudou nos atrasados** (25/11/2026, a entrega 3 do mockup aprovado pela Segurança: "São pendências novas, ou as
antigas mais as novas?"; `nexus/hseq/extintores_mudou.py`, rota `/t/hseq/extintores/mudou`, pedaço
`_extintores_mudou.html`). Uma seção fechada embaixo da tabela (visão Tabela), com dois cartões:
- **O que mudou:** a data de início (dd/mm/aaaa, 7 dias atrás por padrão, até 90; o fim é hoje) e os filtros da tela.
  Os atrasados no início → os de hoje; **antigos** (estavam e continuam), **novos** (estão hoje e não estavam: venceram
  no período), **resolvidos** (estavam e não estão mais), e as listas dos novos e dos antigos com o código, a usina e a
  validade que venceu.
- **Atrasados por dia:** barras empilhadas em SVG feito no servidor, os antigos embaixo e os novos em cima, cores pelas
  classes do `hseq.css` (o novo é o `--critico` com transparência: não há token de vermelho claro).
- **De onde vem cada dia:** hoje, a tela de agora; o dia com foto, a foto diária (`extintores_historico.estado_em`); o
  dia sem foto depois da 1ª foto é lacuna (sem barra, só o contorno; o início que cai nela usa a última foto antes, e a
  seção diz); antes da 1ª foto (24/11/2026), **estimado** pela validade de hoje (atrasado na data X se a recarga ou o
  hidrostático venceu antes de X), escrito no número e com asterisco e tracejado na barra, e os resolvidos "—" (a
  estimativa não vê o extintor recarregado depois). O "!" da tela explica antigos, novos, resolvidos e o estimado.
- **Os filtros nos dias de foto:** o código da foto liga ao extintor de hoje; o que saiu da tela (excluído) liga pela
  usina dele.
- **Página leve:** a página da tabela não lê a foto; a seção busca o pedaço só ao abrir (e na troca da data). Medido no
  banco real em 25/11/2026: a foto lida em 0,35 s, a conta em 15 ms (7 dias) a 45 ms (90 dias), com a tela já quente.
Prova: `tests/test_hseq_extintores_mudou.py` (antigos, novos e resolvidos pela foto, a lacuna, o início sem foto, o
estimado, os filtros nos dias de foto, os 90 dias, a escala das barras, a seção que só lê ao abrir, os números da tela).

**O CSS fecha cada bloco** (`tests/test_hseq_css.py`, 25/11/2026). Ao juntar a `main` no pedido 44, o conflito no fim do
`hseq.css` perdeu a chave que fechava o `@media (max-width:640px)` dos cartões do celular: a tela Incidentes e o resto
que vinha depois só valiam até 640 px. O teste conta as chaves de cada `hseq*.css`.

**A foto diária dos extintores** (24/11/2026, a entrega 1 do mockup de Extintores aprovado pela Segurança: "hoje o Nexus
só guarda a última conferência de cada extintor, então não dá para saber o que estava vencido num dia passado";
`nexus/hseq/extintores_historico.py`, livro `nexus_hseq_extintores_historico`, no `catalogo.py` antes da 1ª gravação).
Ainda sem tela: a entrega 3 ("O que mudou nos atrasados") lê daqui.
- **O que entra:** os extintores que NÃO estão em dia (atrasado, perto de vencer, sem validade, sem atualização), pela
  MESMA conta da tela, com as exclusões e as edições da Segurança (`decisoes.separar`) e sem os não reconhecidos. Só o
  `usina_id`, o código, a situação, o que venceu (recarga ou hidrostático) e o sem atualização: nada de pessoa nem de
  cliente.
- **Só as mudanças, com a foto completa no 1º dia de cada mês** (a escolha da Segurança, 24/11/2026). Medido no banco
  real no mesmo dia: 516 extintores fora do em dia; a foto inteira todo dia daria ~188 mil linhas e 4,4 MB por ano, e o
  `livros.publicar` regrava e relê o livro inteiro a cada gravação. Com as mudanças: ~4 por dia só pelo tempo (a
  validade que vence, a conferência que passa dos 30 dias; até 162 num dia de virada de mês) mais as conferências
  (~550 por mês em out e nov), 14 a 25 mil linhas por ano com as 12 completas. `fato_extintor_dia` leva `tipo`
  (`completa` ou `mudanca`); a mudança que tira o extintor da lista diz `em_dia` (ficou em dia) ou `fora` (saiu da
  tela: excluído, não reconhecido, fora do livro do App). A situação de um dia = a completa mais perto antes dele + as
  mudanças até ele (`estado_em`). No dia da completa, o estado montado pelas mudanças se compara com a foto: se não
  bate, o log diz quantos divergiram (só o número) e vale a completa.
- **Dia sem foto é lacuna:** o `fato_foto_dia` tem uma linha por dia gravado (`dias_gravados`); o dia que não está lá
  (a API fora o dia inteiro) a tela mostra como lacuna, sem inventar.
- **Quando:** a 1ª volta do laço depois das 06:00 de Brasília grava o dia, uma vez (o dia que já está no `fato_foto_dia`
  não volta); leitura que falha (o livro do App, as decisões, a conta guardada de outro dia) não grava, e a volta
  seguinte tenta de novo. O laço (`ligar`, a cada 10 min, `fracttal_conta.de_fundo`) é chamado no início do
  `email_semanal.ligar`, ANTES do retorno antecipado dele: o servir.py, que é do Levi, só chama esse. Chave própria:
  `NEXUS_HSEQ_EXT_FOTO_AUTO=0` desliga; não liga onde `NEXUS_CAMPO_AQUECER=0` (o PC). Nos testes, o livro é o arquivo de
  `NEXUS_HSEQ_EXTINTORES_HISTORICO_ARQUIVO`.
Prova: `tests/test_hseq_extintores_historico.py` (uma vez por dia e só depois das 06:00, só os fora do em dia e nada
pessoal, as exclusões, a leitura que falha, as mudanças e o dia reconstruído, a completa do dia 1 com a conferência, quem
liga e a chave, o catálogo; 3 mutações pegas).

**Pendências.** O App gravar a edição no cadastro dele (`fato_edicao_extintor`). A cobrança mensal por usina (ronda de extintor feita ou não no mês) e o painel da TST (confirmação dos
extintores novos) são do App; entram aqui quando houver o livro e o pedido.

## EPI e EPC

Levi, 09/10/2026: "Gostaria que criasse um campo de EPI / EPC começando apenas por EPI, puxando as luvas das rondas
diárias". A tela (`/t/hseq/epi`, contas em `nexus/hseq/epi.py`) tem a aba **EPI · luvas isolantes**; a aba **EPC** fica
apagada até haver de onde ler.

**Por responsável** (24/10/2026, Levi: "tirar visão de região de campo e gestor de contrato, tem que ser por
responsável da usina, aí mostra as usinas"): um cartão por Responsável O&M da ficha da usina (`epi.por_responsavel`),
com os números e as usinas dele, as sem luvas primeiro (em vermelho), depois as sem verificação (em azul); o cartão leva
à tabela filtrada por ele. Filtros: região do Brasil, cliente, responsável UFV e a busca; saíram a região de campo e o
gestor de contrato, e com eles o filtro que vinha do login. Na tabela, a usina diz o responsável.

**De onde vem.** A ronda diária pergunta "As luvas isolantes estão disponíveis?" (item `infra_luvas` do App, v207,
29/09/2026: Sim ou Não, foto sempre, sem "Não se aplica"; o Não já vira ponto na Central do App e e-mail à TST). Desde a
v249 o App manda o checklist no `rondas_app_campo` (coluna "Checklist da ronda", "rótulo: valor; ..."), e a resposta sai
do texto (`epi.resposta`). A ronda (dia, usina, OS, quem fez) é a do fato único de ronda (`visao._rondas_ligadas`),
juntada ao livro cru pelo `Início`, como no Campo. A resposta ainda NÃO está no `fato_ronda`: se o App mudar o rótulo da
pergunta, nenhuma casa e a tela avisa. As fotos são as dos anexos da OS da ronda no Fracttal (o botão Fotos, o mesmo das
Rondas; a das luvas fica em Infraestrutura); ronda sem OS não tem foto no Nexus.

**As contas** (por usina mobilizada, como a Central): **sem luvas** = a última ronda respondeu Não ("desde" = o 1º Não da
sequência até ela; vale mesmo antiga, porque é o último dado); **sem verificação** = nenhuma resposta há 7 dias ou mais
(a régua da ronda pendente), ou nunca; **com luvas** = a última respondeu Sim há menos de 7 dias. Na linha, as 8 últimas
respostas (quadradinho verde = Sim, vermelho = Não) e quantos Não.

**Números de 09/10/2026** (banco real): 240 respostas de 28/09 a 09/10 (188 Sim, 52 Não); 128 usinas mobilizadas, **18
sem luvas**, 34 sem verificação, 76 com luvas.

**O relatório do cliente e da usina, em PDF e em Excel** (23/11/2026, a Segurança: "crie a opção de baixar relatório
por cliente, no mesmo modelo e opções dos Extintores"; `nexus/hseq/relatorio_epi.py`, rotas `/t/hseq/epi/relatorio.pdf`
e `.xlsx`). A tabela é uma linha por usina, sem o agrupamento por cliente dos Extintores; por isso os **três pontos da
linha da usina** (a última coluna, o mesmo botão e o mesmo menu único dos Extintores) dão quatro opções: PDF e planilha
do cliente dela, PDF e planilha da usina (a escolha da Segurança). A usina sem cliente no cadastro só tem as da usina (o
cliente vazio filtraria todas). O recorte é o da tela (`_epi_filtrado`, o mesmo da tabela, mais o `f` da faixa) com o
`cliente` da linha ou, no da usina, o `usina_id` (sem ID no cadastro, o nome; `_args_relatorio_epi` monta os endereços).
PDF: o resumo com os quatro números e a tabela (situação, usina com cliente e responsável, a última resposta com o
"desde", a última verificação com quem fez e a OS, as 8 últimas respostas), o cabeçalho e as cores do relatório dos
extintores. Excel: aba "Usinas" (uma linha por usina, na ordem da tela) e aba "Respostas" (as 8 últimas de cada
usina), a data como data, sem cor nem fórmula. Sempre como anexo
(`epi-luvas-<cliente ou usina>-<hoje>`).

**A foto das luvas no relatório** (23/11/2026, a Segurança: "como eu faço para que as últimas imagens sejam anexadas no
relatório?"; `relatorio_epi.fotos_das_luvas`). O PDF ganha a coluna "Foto da última ronda": a foto que o App anexa na
OS da última ronda da usina, com a descrição "As luvas isolantes estão disponíveis? — <resposta>", em miniatura de
240 px (34 mm no PDF). A planilha ganha a coluna "Foto das luvas" (Sim, Não anexada, ronda sem OS, nunca verificada,
não lida), sem baixar a imagem. O Nexus lê os anexos pela credencial da empresa, pelo `nexus.campo.ronda_fotos` do botão
Fotos (a lista guardada 20 min, a miniatura em memória e em disco), sem o login de quem baixa: até 23/11 este `.md`
dizia o contrário, e o relatório saía sem foto. **O custo:** um pedido à API por usina com OS na última ronda (4 por
segundo saem do Nexus, a cota de 200 por minuto é da empresa); o relatório de um cliente com 80 usinas leva uns 20 s
na 1ª vez e sai da memória nos 20 min seguintes. O Fracttal que recusa (429) ou falha deixa a usina "foto não lida" e
o relatório sai assim mesmo; ronda sem OS não tem foto no Fracttal.

**Como provar.** `python -m pytest -q tests/test_hseq_epi.py` (a resposta pelo texto, a situação por usina, o Sim antigo,
os cartões por responsável com as usinas, os filtros, a tabela com o botão de fotos, o aviso quando a pergunta some, e os
três pontos com o relatório do cliente e da usina, com o filtro da faixa, e a foto das luvas: só a OS da última ronda vai
ao Fracttal, a imagem no PDF, e a foto não anexada e o Fracttal recusando sem derrubar o relatório).

## A versão do cliente de Extintores (10/11/2026) e as luvas nas Rondas dele (22/12/2026)

O setor Clientes (o cliente logado, ou o administrador no Modo cliente) abre `/t/hseq/extintores` na versão dele
(`do_cliente=True`; `_extintores_do_cliente` no `__init__`, com a leitura em `extintores_do_cliente()`, a mesma do cartão do
Início dele, template `extintores_cliente.html`, com o Excel e o PDF de
cada usina por `?formato=xlsx|pdf&usina=<id>` desde 22/12/2026; desde 16/12/2026 a linha de cada usina dos Extintores é uma grade alinhada
a um cabeçalho, usina, quantidade, situação e última conferência, `.cli-us-cab` no `campo.css`: Levi, "está tudo muito
junto"). A tela EPI e EPC saiu do cliente em 22/12/2026: ele lê as luvas nas Rondas, pelo `por_ronda` de `epi.luvas`
({(usina, início da ronda): sim ou não}). A conta é de `nexus/campo/versao_cliente.py` (`extintores`),
fora da área da Segurança, com as regras na seção "O cliente olhando a tela" de `nexus/torres/campo/CLAUDE.md`: só as
usinas do cliente, a situação de agora e o mês do topo (conferências e validades que vencem), sem quem conferiu, técnico, responsável, a informação do técnico, fotos, relatórios,
não reconhecidos, edições nem botões. As sub-rotas (a usina, a foto, a informação, os relatórios) continuam da Grid: o
portão do cliente só abre o endereço exato. Mudou a linha de `extintores.linha` ou de `epi.luvas`? A versão do cliente
muda junto (`tests/test_clientes_versoes_entrega2.py`).

## Colaboradores (05/11/2026; a documentação desde 06/11/2026; no menu logo depois da Mesa desde 13/11/2026)

Pedido da Segurança: acompanhar os colaboradores pela base que o Nexus já usa, sem uma segunda lista, "após o
colaborador ser demitido eu ainda preciso ter a visibilidade dele", e "editar/incluir esses itens da planilha" (a
"Atualização de Ativos": ASO, NRs, integrações, anuências, documentos). A tela (`/t/hseq/colaboradores`, do setor
Segurança porque mostra nomes) **lê** as pessoas do cadastro (`nexus/hseq/colaboradores.py`, o livro
`cadastro_nexus · pessoas`; incluir, corrigir ou desligar alguém é em Pessoas → Colaboradores Operação) e **grava** a
documentação de cada uma (`nexus/hseq/documentacao.py`).

**As pessoas.** Uma linha por ficha não excluída: nome (decifrado; sem a `NEXUS_CHAVE_CADASTRO`, "Pessoa N"), vínculo,
cargo, equipe e região de campo, status. **Desligado** = status Desligado; fica no filtro Desligados. Sem status conta
como ativo (a régua do Campo). Do cofre sai só o nome.

**A documentação** (livro `nexus_hseq_documentacao · fato_documentacao`, registrado em `nexus/hseq/catalogo.py`): 1 linha
= 1 registro da situação de 1 item de 1 pessoa (`pessoa_id`), só acrescenta, vale o último de cada pessoa e item. Em
claro só o `pessoa_id`, o item, a origem (tela ou planilha), o dia e o código de quem registrou; a situação, a data e o
nome de quem registrou vão cifrados (o ASO é dado de saúde). As regras da Segurança (05/11/2026): OK = Válido; FALTA =
Falta; ASSINATURA e SOLICITADO (ASSINATURA) = Pendente assinatura; data sempre dd/mm/aaaa ("10/24/2026" não entra); nas
NRs a data é a de realização e a validade sai da norma (NR-10, NR-10 SEP e NR-35: 2 anos); no ASO e na CNH a data é a
validade; NR-06, NR-12, NR-24, direção defensiva e integrações sem prazo até a Segurança definir (`ITENS`). "Vence em
breve" = até 30 dias. "Em andamento" e "Aguardando a finalização dos Cursos" = Em andamento (13/11/2026, a 1ª
conferência com a planilha real: o curso ainda não terminou; pendência em amarelo). Ainda a confirmar pela Segurança:
"SOLICITADO" sozinho (Solicitado), "Não possui ASO no servidor" (Falta) e "Falta enviar para assinatura" (Pendente
assinatura).

**A planilha pela tela.** Conferir lê o .xlsx na memória e mostra, sem gravar: as abas lidas, quantos mudariam, os nomes
que não casam com o cadastro, os que casaram só pelo primeiro e último nome (para conferir) e os valores que o Nexus
não reconhece. Gravar pede o arquivo de novo e grava só o que muda (a mesma planilha duas vezes não grava nada). O nome
casa com o nome completo da ficha, sem o "- PJ" do fim; senão, com o primeiro e o último nome quando são de uma ficha só
E a planilha traz ao menos 3 nomes (13/11/2026, com nome inventado: "Fulano Souza" casava com "Fulano de Souza", e
com dois nomes comuns não dá para saber); nunca chuta. As linhas de legenda da planilha (com "=" ou terminadas em ":") não são pessoa: a
conferência só as conta. A
coluna CPF (o número), e-mail, telefone, obs e os exames da aba de saúde não entram; o documento CPF é a CPF2 (nos
demitidos, a "Coluna1"). Pessoa em duas abas: vale a data mais nova. A aba de terceiros (com a coluna EMPRESA) fica
fora: eles não estão no cadastro (decisão do Levi). A aba do time administrativo (com "ADM" no nome) também fica fora:
este painel é da operação (a Segurança, 13/11/2026: "precisamos ter um controle à parte para o time ADM"); o time ADM
não está no cadastro de Colaboradores Operação, e o controle dele depende do Levi pôr essas pessoas no cadastro.

**A tela.** A lista (18/11/2026, a Segurança: "NOME | CARGO | EQUIPE | PENDÊNCIAS"): a faixa de situação (Ativos,
Desligados, Todos), os filtros (vínculo, cargo, região de campo, documentação: com pendência, em dia, sem registro; a
ordem: nome ou mais pendências primeiro) e quatro colunas. O status é a bolinha ao lado do nome, com a palavra no title e
no aria-label: "VERMELHO - possui pendências, não tem status definido; VERDE - não possui pendências"; sem nada
registrado também é vermelho (não dá para dizer que está em dia) e o desligado é cinza. A coluna Pendências,
centralizada, descreve cada uma em poucas palavras ("ASO vencido", "Ficha de EPI pendente assinar", "NR-35 vence em
12 d"; `documentacao.CURTO`), da mais grave para a menos, em vermelho (vencido, faltando) ou amarelo (o que espera); até
4 por pessoa (`MAX_PENDENCIAS_NA_LISTA`), o resto em "+N na ficha", para a linha não crescer: na planilha real há quem
tenha 8 a 10 itens faltando. O nome abre a ficha (`/t/hseq/colaboradores/<pessoa_id>`): cada item com a situação, a data, a validade
e quando foi registrado; quem é da Segurança registra em cada linha, sempre com login de pessoa.

**Como provar.** `python -m pytest -q tests/test_hseq_colaboradores.py tests/test_hseq_documentacao.py` (a leitura do
cadastro, o valor da planilha virando situação, a validade pela norma, o casamento pelo cadastro sem chutar, nada
pessoal nem a situação em claro no livro, a mesma planilha que não grava duas vezes, a ficha, quem pode registrar).

No celular (25/12/2026) cada pessoa é um cartão (`cn-tab--cartao`, `campo.css`): só o nome cabia na tela, e as
pendências, que são o assunto dela, ficavam fora à direita sem sinal.

## APR e PT

Levi, 09/10/2026: "quero que esse visual e caminho vá para APR e PT de Segurança · HSEQ ... precisamos ter a visão
também de APR". A tela das Permissões de trabalho do Campo · App veio para cá (`/t/hseq/apr-pt`; o `/t/campo/pt` leva
para cá com os filtros). O código continua em `nexus/torres/campo` (`pagina_pt`, a aprovação `/t/campo/pt/<número>`,
os PDFs) e em `nexus/campo` (`visao.pts`, `pt_fracttal`, `decisao_pt`): a regra das contas é a de
`nexus/torres/campo/CLAUDE.md`.
- **Debaixo do `/nexus`** (porta única, 10/10/2026): o detalhe da PT esperando pede a assinatura, o `decidir` e o
  `quem` com o prefixo (`{{ raiz }}` e `nexusRota`), e a volta depois da decisão sai do `na_raiz` (o `volta` do
  formulário vem sem o prefixo; `nexus/torres/campo/CLAUDE.md`, "Debaixo do /nexus"). Os redirecionamentos da torre
  (Extintores, relatório) também passam pelo `na_raiz`: regra das torres em `nexus/torres/CLAUDE.md`.
- **Título:** "APR e PT", o mesmo do menu (23/11/2026: o longo estourava a caixa do "!").
- **Só a tabela, enxuta, e os números no "!"** (23/11/2026, Levi: "esses KPIs aí são inúteis. Essa informação lateral
  aí ... pode estar tudo dentro da exclamação. E eu acho que a tabela dá para dar uma enxugada"; "Esse APR do dia tal aí
  tá matando"; "tire a visão por responsável e deixe só a tabela"). Saíram os cartões de números, o frescor ao lado e o
  Por responsável; o "!" diz quantas esperam, quantas paradas, quando foi lido, de onde vem e quem pode dar o De acordo.
  A tabela das que esperam tem 7 colunas: Espera (o chip e o "desde"), OS (a tarefa embaixo só quando não é a APR do
  dia), Usina (o equipamento embaixo), Responsável UFV (a equipe embaixo), Técnico, APR (quantas NÃO, ou "ok") e o
  Assinar com o PDF da APR; no celular cada linha vira um cartão (`pt-enxuta`, `static/campo.css`). Os endereços de
  antes (`modo=responsaveis`, `regiao`, `regiao_campo`, `gestor`) caem na tabela e não filtram.
- **Os filtros, no padrão do Histórico de OS do OS Creator** (23/11/2026, Levi: "quero os filtros no estilo de filtro do
  histórico de OS do OS creator! mesma funcionalidade de lógica!"): o `static/filtros-os.js` monta o botão Filtros, o
  painel com as listas digitáveis de marcar, o Aplicar, as etiquetas com o × e o Limpar tudo, sobre as
  `<select multiple>` de `FILTROS_PT` (Cliente, Usina, Responsável UFV). Cada filtro aceita vários valores
  (`?usina=A&usina=B` soma as PT das duas), em cascata, cada opção com quantas PT tem com os outros filtros
  ("Thopen (12)"; a marcada fica, mesmo com 0), nas três abas. O link de um valor só (a Mesa da Segurança manda
  `?responsavel=`) continua valendo. A busca fica fora do painel (o número da OS acha a PT: a TST procurou a da OS 16866
  no Fracttal, onde só vai o PDF da APR).
- **A usina certa** (23/11/2026, Levi: "Que porra de usina é transformador 1?"; "Tá vindo com o nome do cliente e o
  estado também"): a PT que o App não liga a uma usina do cadastro ganha a da OS (`nexus_os · fato_tarefa_os`, o
  `usina_id` e o site do Fracttal, `visao._usina_pela_os`), e o texto cru perde o cliente e a UF
  (`visao.nome_da_usina_crua`: "Thopen · Thopen - Pharmas - PR" vira "Pharmas"). Medido em 23/11: 4 das 22 esperando
  sem usina; 2 resolvidas pela OS, as 2 de uma usina que ainda não está ligada em Base → Ligações.
- **A aba Sem APR ou PT** (a TST, 24/10/2026: "preciso de uma visibilidade de atividades realizadas sem APR e sem PT";
  os dois botões com espaço dos filtros e da tabela, `pt-sem-seg`, 26/10: "esses botões muito colados";
  `nexus/hseq/apr.py`; sem o `fato_tarefa_os` a aba diz "Não li a aba Sem APR ou PT" em vez de sair vazia, que parecia "nenhuma OS sem APR", auditoria de 08/11/2026): do livro `apr_app_campo · APR` que o App publica desde a v298 do servidor (no catálogo antes da
  1ª gravação, fato `apr`; contrato com a sessão do App de Campo), duas listas de 20 em 20 com os mesmos filtros:
  **APR que pedia PT e ficou sem** ("Precisa de PT" = sim e PT vazia; vazio = ainda não medido, não entra) e **OS
  fechada sem APR** (a tarefa do `fato_fechamento` de OS criada desde 10/10/2026 sem APR nenhuma da OS até o dia do
  serviço; por OS e dia, com a "OS criada em", do `fato_tarefa_os`; Levi, 26/10: "quero uma coluna de data de criação
  da OS"). A régua é a do App (o diagnóstico da sessão do App de Campo em 26/10): a APR vale para a ATIVIDADE (regra de
  15/10: "se para AQUELA atividade já tiver APR feita tá tranquilo"), então a tarefa pausada e retomada dias depois não
  pede outra; o dia do serviço é a "Hora do celular" do livro cru, não o "Registrado em" (4 OS feitas em 21 e 23/10
  chegaram em 26/10, com o celular offline); a OS criada antes de 10/10 fica fora (a 14334 tinha a APR por tarefa de
  06/10, de antes do registro). A régua começou contando pelo dia (138 casos em 25/10, 52 em 26/10, quase todos
  retomadas e envios atrasados); com a do App, 6 em 26/10, entre eles a 16995, iniciada e pausada no Fracttal, fora do
  App, que escapou da APR do dia (o buraco real: o conserto no App é decisão do Levi). A régua não olha o técnico. Sem o livro, a aba diz que ele ainda não chegou.
  Caso que motivou: a OS 16866 tinha PT (PT-16866-2010-1457, da APR do dia); a TST a procurou no Fracttal.
- **O relatório em PDF do Histórico** (26/11/2026, Levi: "tem que ter um botão de extrair relatório, e aí a pessoa vai
  selecionar um mês e o cliente [...] só PT, só APR, os dois"; "um formato em PDF [...] parecido com o dos extintores"):
  o "Extrair relatório" da aba Histórico abre a escolha do mês (os com PT, o de agora sempre), do cliente (ou todos) e do
  que entra (APR e PT, só PT, só APR), e baixa `/t/hseq/apr-pt/relatorio.pdf` (`hseq/relatorio_apr_pt.py`, a rota
  `apr_pt_relatorio`). O desenho é o dos Extintores e do EPI: a faixa navy com o filete verde, o título, os filtros, os
  quatro números e a tabela. As PTs são as que NASCERAM no mês, de qualquer situação (De acordo, Não autorizada,
  aguardando, vencida), com a decisão, quem decidiu e a espera; as APRs são as do livro do App feitas no mês, ligadas à
  usina do cadastro como na aba Sem APR ou PT, com o tipo, as atividades críticas e a PT ligada (ou "pedia PT e ficou
  sem"). O cliente é o da usina no cadastro. Medido em 26/11: novembro da Thopen, 418 PTs e 1.052 APRs, 67 páginas
  em 5 s. Prova: `tests/test_hseq_apr_pt_relatorio.py`.
- **O histórico inteiro, de 20 em 20** ("Em histórico quero todo o período mostrando de 20 em 20 para não pesar tanto";
  saiu o período 7/30/90 dias): `POR_PAGINA_PT`, `?pag=`, com "1–20 de N" e as páginas em volta da atual; leva a coluna
  Responsável depois da Usina. Medido no banco real em 24/10: 598 decididas, 74 KB a página; com 13 colunas a tabela
  passa ~130 px da caixa a 1440 px e rola dentro dela (com 12 já passava 18).
- **Colunas PT e APR no Histórico** no lugar do "PDF", cada uma com o Baixar dela: a PT é o PDF que o App anexa no De acordo
  ("Permissão de Trabalho <número>"; PT negada não tem); a APR é o PDF que o App anexa desde a v251 ("APR OS 15223
  09-10-2026 07h42", + " v2" no Novo risco da APR do dia), e na OS com mais de uma APR vale a de horário mais perto da
  criação da PT (`pt_fracttal.apr_pdf`, rota `/t/campo/pt/<número>/apr.pdf`). Na aba Esperando a PT ainda não tem PDF
  (sai no De acordo); a APR já tem, no "PDF da APR" ao lado do Assinar.
- **A APR do dia** (11/10/2026, Levi: "Por qual motivo algumas tarefas aparece como 'APR do dia'?"): a PT da APR por OS
  e dia chega do App sem tarefa nem ativo; a tela mostra as tarefas da OS no dia e os equipamentos, pelas tarefas do
  Fracttal (regra e fonte em `nexus/torres/campo/CLAUDE.md`, "A PT da APR do dia").
- **O detalhe da PT esperando** (a linha abre; "estou achando o atual muito cru"): o cabeçalho da PT (número, OS,
  tarefa, equipamento, técnico, equipe, usina, aberta), as atividades críticas, as respostas NÃO e o que falta, a
  região de campo e o gestor, **quem assina**, as duas assinaturas lado a lado (a do técnico na APR, do Fracttal pelo
  login de quem olha, carregada ao abrir; desde 26/10/2026 a da APR feita no App sai do PDF dela, sem login; a da
  aprovação, esperando) e a decisão ali mesmo (De acordo / Não autorizo
  com o motivo, Ver PT, Baixar APR), que volta para a lista com os filtros dela. Era o mesmo pedaço da Central de atenção (que saiu do menu em 22/12/2026)
  > Permissões de trabalho (`campo/_pt_esperando.html`); a Central pede dele o Por responsável (o modo
  `responsaveis`) e a tabela; esta tela, desde 23/11/2026, só a tabela. Desde 26/11/2026 o De acordo do detalhe leva ao
  card de assinar, que pede a assinatura desenhada (regra em `nexus/torres/campo/CLAUDE.md`, "O card de assinar a PT");
  o Não autorizo segue no detalhe.
- **Quem pode dar o De acordo** (Levi, 09/10): o Supervisor de Campo da região da usina (com a vaga aberta, o
  Coordenador de Campo), o gestor de contrato da usina, quem é do COS e um administrador do Nexus
  (`decisao_pt.aprovadores` / `pode_decidir`, conferido no servidor; quem não pode recebe a recusa dizendo quem pode).
  **Um supervisor assina a PT de outro** desde 03/12/2026 (Levi: "um supervisor pode assinar a PT de outro, pode
  liberar isso"): quem tem papel de supervisor em alguma usina (Responsável UFV, Supervisor ou Coordenador de Campo,
  gestor de contrato; `decisao_pt.e_supervisor`) decide a PT de qualquer usina. As listas que avisam (o sino, a lista do
  celular e as outras PTs do card) seguem só com as usinas da pessoa (`so_as_minhas`), senão cada supervisor veria
  todas as PTs esperando.
  **Quem pediu a PT nunca a decide**, nem sendo administrador (o App descarta essa decisão: regra e caso em
  `nexus/torres/campo/CLAUDE.md`). **Quem é do COS** é o vínculo "COS" no cadastro de pessoas (Pessoas > Colaborador):
  é o "campo onde fazemos essa relação". O responsável e o técnico da usina se trocam na ficha da usina (Base > Registro
  mestre).
- **A decisão é por linha** (decisão 4 do Levi, 11/10/2026): cada linha da lista é uma PT × equipamento, e o De acordo
  ou o Não autorizo dela vale para aquele equipamento (o formulário manda o código do ativo; no banco, `codigo_ativo`
  em `nexus_pt_decisoes · fato_decisao_pt`). A assinatura do técnico é pedida pela linha (`?ativo=`): o "entre com o
  seu login do Fracttal" que sai dela volta para a mesma linha. Regra e contrato com o App em
  `nexus/torres/campo/CLAUDE.md` ("Aprovação de PT no Nexus") e em `nexus/dados/CLAUDE.md` ("O Nexus como fonte").
- **O App ainda não lê a decisão do Nexus** (`nexus_pt_decisoes · fato_decisao_pt`): até a v257 entrar no ar, quem
  libera o técnico é o De acordo dado pelo App, e a tela diz isso no detalhe. A v257 (pronta; o deploy é do Levi) NÃO
  confere quem pode decidir: confia no `pode_decidir` do Nexus, a única trava de quem pode.
- **O que o detalhe ainda não tem** (o painel do App mostra): riscos marcados, a atividade escrita, EPI e equipamentos
  com e sem, envolvidos, foto da equipe, aptidão e clima e o checklist item a item. Esses dados moram no App; entram
  quando o App mandar no livro de PT (sem nome em claro: a API tem leitura aberta).

**Como provar.** `python -m pytest -q tests/test_hseq_apr_pt.py` (a tela no HSEQ com o título e as colunas, o detalhe
com a assinatura e a decisão que volta, quem pode e quem não pode, o PDF da APR mais perto da PT, o vínculo COS) e os
testes de PT do Campo (`test_campo_visao.py`, `test_campo_regiao_e_gestor.py`), que agora abrem `/t/hseq/apr-pt`.

## DSS (14/12/2026)

O pedido da Segurança, com o mockup: "Todas as equipes fizeram o DSS?", com a aderência no mês, por equipe e por pessoa,
os temas e quem apresentou, a curva de 12 meses e o relatório. Rota `/t/hseq/dss` (do setor Segurança, `do_setor`),
contas em `nexus/hseq/dss.py`, relatório em `nexus/hseq/relatorio_dss.py`, templates `dss.html`, `_dss_curva.html` e
`dss_carregar.html`.
- **De onde vem:** o relatório de presença do Teams (.csv), que a Segurança ou um administrador carrega na tela (login
  de pessoa: `_pode` e `decisoes._quem`). UTF-16, tabulação, três seções; só a "2. Participantes" conta. Datas
  americanas ("12/14/26, 7:34:18 AM", na hora de Brasília), duração em texto ("28m 52s", "36m", "1h 2m"). O arquivo é
  lido na memória: a conferência guarda o relatório 30 min no processo (o token, só de quem carregou), nunca em disco.
  No real de 14/12/2026: 65 linhas, 17 sem e-mail, 10 "(Não verificado)", 1 robô.
- **Conferir e Gravar** (como a planilha da Colaboradores): Conferir mostra quem casou e como, quem não casou e os robôs,
  sem gravar; o Gravar pede o tema (no DSS novo), quem apresentou (sugerido pelo papel "Apresentador" do Teams; quem é
  de fora do cadastro vai pelo nome, cifrado) e a área (SSO, RH, Liderança), e grava só o que é novo.
- **O casamento**, nesta ordem e sem chutar: o e-mail (ou o UPN) pelo código HMAC contra o e-mail da ficha; o nome sem
  o "(Não verificado)", com a régua da Colaboradores (`documentacao.casar`, sobre o nome e o nome padrão); a associação
  gravada. O que sobra fica em "Não casaram", com a escolha da pessoa (o Associar grava o nome só como HMAC). Robô = sem
  e-mail e "notes", "bot" ou "read.ai" no nome: fora da conta.
- **O livro `nexus_hseq_dss`** (no `catalogo.py`), só acrescenta: `fato_dss` (1 DSS, chave `dss_id` = sha256 do início e
  do título: o mesmo relatório duas vezes não duplica; o tema, o título e os nomes cifrados), `fato_presenca_dss` (1
  pessoa do cadastro × 1 DSS, com os minutos e a função) e `fato_apelido_teams` (o HMAC do nome → `pessoa_id`; vale a
  última). Carregar de novo grava só as presenças que faltam (quem foi associado depois entra). Nos testes, o arquivo de
  `NEXUS_HSEQ_DSS_ARQUIVO`.
- **As contas:** a base é a operação ativa do cadastro (sem os desligados). O cadastro guarda a data de admissão mas
  NÃO a de desligamento: a base de um mês passado é o cadastro de hoje, sem quem foi admitido depois do DSS (quadrado
  cinza, fora da conta); a curva diz "base: cadastro de hoje". A meta é 1 DSS por semana (segunda a domingo, pelo dia do
  DSS); dois DSS na mesma semana valem como uma sessão. **Aderência do mês = presenças ÷ (pessoas × sessões)**, nunca "ao
  menos um no mês". Mês sem DSS é lacuna ("sem DSS"), nunca 0%. Equipe = a da ficha, com a região de campo e o
  Supervisor de Campo dela; vínculo de supervisor, coordenador ou gestor de contrato vai na linha **Liderança**; "Sem
  equipe" é só a ficha da operação sem equipe. "Equipe sem DSS" = ninguém da equipe entrou em nenhum DSS do mês.
- **A meta da linha do gráfico** é `dss.META_ADERENCIA` (90, "a definir" pela Segurança): mudou, muda lá.
- **A tela:** os filtros Mês (o período), Região, Equipe e Supervisor; a faixa (aderência, faltaram a todos, equipes sem
  DSS, DSS no mês contra as semanas, média de 6 meses); Por equipe (a pior primeiro, com a Liderança no fim); Temas e quem
  apresentou; Por pessoa (um quadrado por semana com DSS, a pior pela aderência de 6 meses primeiro); a curva de 12 meses
  em SVG feito no servidor, só quando a seção abre (`/t/hseq/dss/curva`, com o "Comparar equipes": até 6, as piores).
  As regras no "!" do título.
- **O relatório** (Relatório (PDF) e (Excel), com os filtros e o mês): PDF com os números, a curva com a meta, Por equipe
  com a Liderança, os temas e quem faltou na última semana com DSS; Excel com Meses, Por equipe, Por pessoa (Sim, Não ou
  vazio antes da admissão) e DSS. Sem e-mail em nenhum dos dois.
- **Quem vê:** o setor Segurança e o administrador. Supervisão, coordenação e heads veem pela marca da tela DSS em Base →
  Acessos para o setor deles (é do administrador); carregar e associar seguem só da Segurança.
Prova: `tests/test_hseq_dss.py` (a leitura do .csv, os conversores, o casamento pelos três caminhos sem chutar, o robô,
gravar duas vezes sem duplicar, nada em claro no livro, a conta de 4 DSS, a semana com dois DSS e a admissão, a lacuna,
a base com a Liderança, a tela do carregar ao gravar, quem não é da Segurança, a curva, o PDF e o Excel com o filtro e o
mês vazio, o catálogo).

## Incidentes (24/11/2026)

Levi, no chat do App de Campo (23/11/2026): "a pessoa vai lá no início, consegue relatar [...] entrará na parte de
segurança do Nexus". O App ganhou o botão vermelho com a sirene no topo (v376, 23/11) e o "Relatar segurança" no Perfil
(v377): o técnico relata **acidente, incidente, incêndio, condição insegura ou EPI e EPC**, com quando, a usina (o nome
do local no Fracttal), o que aconteceu, as pessoas envolvidas (só a função e a quantidade, sem nome), até 3 fotos e a
ação imediata. Acidente e incêndio avisam a TST por e-mail na hora, pelo App.
- **O App é a fonte; o Nexus só lê e não grava nada** (`nexus/hseq/relatos_seguranca.py`): o texto livre pode citar
  nomes e a API do banco tem leitura aberta (regra 8 de `nexus/dados/CLAUDE.md`), o mesmo caminho dos relatos nas
  Sugestões (`nexus/casca/relatos_app.py`). Por isso não há fato nem livro no catálogo: a lista fica numa cópia de 1
  minuto, na memória; as fotos passam pelo Nexus na hora (`/t/hseq/incidentes/<id>/foto/<n>`), sem ficar guardadas.
- **O contrato v1** (do App, 23/11/2026; o texto inteiro no topo de `relatos_seguranca.py`): `GET
  .../api/app/nexus/seguranca/relatos` e `.../relatos/<id>/foto/<n>`, com o cabeçalho `X-Nexus-Chave`. A chave e o
  endereço são os das Sugestões (`NEXUS_APP_RELATOS_CHAVE`, em Base → Chaves do Nexus; o endereço troca o `/relatos` do
  fim por `/seguranca/relatos`). Sem a chave o Nexus nem chama o App e a tela diz o que falta. O App que não responde,
  recusa a chave ou muda a versão do contrato vira aviso no alto (a lista é a da última leitura boa), nunca erro.
- **A tela**: só a tabela, do mais novo para o mais antigo (Quando, Tipo, Usina com o cliente, Responsável UFV, Pessoas
  envolvidas, Relatado por, Aviso à TST); a linha abre o relato (o que aconteceu, a ação imediata, as fotos em
  miniatura que abrem inteiras, o registro e a versão do App); no celular, cartões. Os números e as regras ficam no "!".
  Os filtros são os da APR e PT (o padrão do Histórico de OS, `static/filtros-os.js`): Tipo (na ordem da gravidade),
  Cliente, Usina e Responsável UFV, de vários valores, em cascata, com a conta; mais a busca.
- **A usina** sai do nome do local que o App escreve, pelo de-para "Fracttal · Classificação 1" do cadastro
  (`visao.usinas_do_fracttal`, o mesmo da APR e PT), com o cliente e o Responsável UFV da ficha. O local sem ligação
  fica com o nome do App sem o cliente e a UF (`visao.nome_da_usina_crua`), "sem responsável", e vai listado no "!"
  para ligar em Base → Ligações.
- **O e-mail do autor não aparece** (a tela mostra o nome e o papel), nem a chave, nem o endereço do App.
- **Ainda não há andamento** (em análise, tratado, encerrado): se a Segurança quiser devolver ao técnico, é propor a
  rota de resposta ao chat do App, como o `responder` das Sugestões.

**Como provar.** `python -m pytest -q tests/test_hseq_incidentes.py` (sem a chave nada é chamado; a lista com a usina do
cadastro e sem o e-mail nem a chave; os filtros de vários valores; o App fora, noutra versão ou recusando a chave vira
aviso; o relato sem id ou sem texto fica fora; a foto só passa quando é imagem). Na tela, sem a chave no PC: uma cópia de
prova com um App falso local no contrato v1 (relatos fictícios), como a de 24/11/2026.
