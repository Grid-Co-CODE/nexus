# CLAUDE.md — torre Zeladoria (o Radar de Fornecedores dentro do Nexus)

Levi, 03/11/2026: trazer a plataforma de zeladoria inteira para o Nexus, "com a mesma lógica e caminhos do BD, só que
ao invés de Supabase virá tudo para o Nexus". Desenho: `docs/superpowers/specs/2026-11-03-zeladoria-no-nexus-design.md`.
Plano e registro: `docs/superpowers/plans/2026-11-03-zeladoria-etapas-1-e-2.md`.

## Como funciona

- **O app é um clone:** `clone/radar.html`, o Radar como estava no ar em 11/11/2026, limpo de nomes, e-mails e do
  Supabase (`clone/ORIGEM.md`). O Radar congelou nesse dia, junto com o Supabase (seção "A troca"): desde então **o clone
  é a casa da zeladoria e se edita direto**, como o OS Creator desde 31/10. A `ferramentas/zeladoria_limpar_clone.py`
  fica como registro de como ele nasceu.
- **Telas:** as abas do Radar são 15 telas no menu do Nexus (`ABAS`: id da tela → id da aba do clone). Cotações e
  Serviços juntam cinco abas em sub-abas (seção "Cotações e Serviços").
  - A tela é a moldura da porta única (`.porta`) com o clone num iframe (`/t/zeladoria/app?aba=...`).
  - A barra lateral do clone some; o menu é o do Nexus.
  - Quem vê a torre é o setor (Base → Acessos) e, desde 11/11/2026, quem está aprovado no Radar (seção "A troca").
    Dentro dela, o papel e as permissões por aba do Radar decidem, como lá.
- **A ponte** (`nexus/static/zeladoria/ponte.js`) é o `window.supabase` do clone e fala com as rotas da torre:
  - `GET /api/rf/<view>` aceita `eq`/`neq`/`order`;
  - `GET /api/rf-lote?q=<view?filtros>&q=...` (29/12/2026): as leituras que o clone faz juntas vão num pedido só. Quem junta é
    a ponte (`ler`), sem lista de tabelas: a tabela nova que entrar no `carregarEstado` já vai no lote. Cada uma volta com o
    próprio `status`; a que falha só derruba a dela, e a resposta pela metade é erro em todas, nunca tabela vazia. O lote e a
    página do clone saem em gzip (`_compactada`). O caso: a abertura fazia 42 pedidos e baixava 1,8 MB de página sem
    compactar, e com o Nexus ocupado levava de 7 a 14 s (3 s com ele folgado). Os dois andam juntos: o lote sem o gzip fica
    MAIS lento que os 38 pedidos quando o processador está disputado. Prova: `tests/test_zeladoria_abertura_29_12.py`;
  - `GET /api/eu` devolve `{"user": {"id", "email"}}`;
  - `POST /api/funcao/fracttal-fotos` traz as fotos;
  - `POST /api/funcao/fracttal-os` traz a OS pelo número (até 10 por pedido; `nexus/zeladoria/fracttal_os.py`, os campos
    da antiga função do Radar: técnico, datas, situação, área, usina, serviço);
  - `POST /api/funcao/fracttal-sync` é o botão "Sincronizar com Fracttal" (seção "O Fracttal e o cronograma");
  - `GET /api/contrato-pdf?caminho=` é o `storage.createSignedUrl` do arquivo `contratos-zeladoria` (abaixo);
  - `GET /foto/<folio>/<i>`.

  Até a troca, gravar e as `fin_*` voltam `SOMENTE_LEITURA`. Com a gravação ligada, `POST /api/gravar`,
  `POST /api/funcao/fin_*` e `GET /api/situacao` (seção "A gravação"). A sessão vencida volta `SESSAO` e recarrega o
  Nexus, nunca um Radar vazio.
- **O dado** vem de três livros (`nexus_zeladoria_app`, `_fracttal` e `_historico`), lidos e decifrados por
  `nexus/zeladoria/leitura.py`, com cache de 5 min.
  - Livro, aba ou contagem faltando: a tela diz que a cópia não foi feita (`CopiaAusente`).
  - Banco que não responde: a tela diz isso e pede para recarregar (`BancoFora`). Caso: em 03/11/2026 a API da T.I. deu
    502 em dois de cada três pedidos, e a tela caía em erro 500.
  - **Quem tem a Zeladoria pelo acesso do Nexus entra** (17/12/2026, Levi: "quem tem acesso ao setor zeladoria não
    precisa de outra autorização"; uma pessoa do time abriu a Visão Geral e parou no "Aguardando aprovação" do Radar):
    o setor (Base → Acessos) vale como aprovado, com o papel do time (`leitura.PAPEL_DO_SETOR`, Analista), e a
    própria linha do `perfis` volta aprovada na leitura, sem gravar nada. A linha aprovada continua mandando no papel
    (o HEAD é dado pelo HEAD em Usuários), e o administrador vale HEAD. A pessoa é casada pelo e-mail do login. Só quem
    chega à torre sem o acesso (não há caminho hoje) fica pendente, vendo a própria linha.
- **As fotos da ronda** vêm do Fracttal, no clique, pelo `nexus/campo/ronda_fotos.py`: o link assinado fica no
  servidor, e nada vai para o bucket do Supabase. O `storage` da ponte devolve o arquivo `rondas-fotos` vazio, e o Radar
  oferece buscar no Fracttal.
- **Os PDFs dos contratos** (06/11/2026, Levi: "Servidor do Nexus"): os 105 arquivos (442 MB) do arquivo privado
  `contratos-zeladoria` do Supabase moram no disco do servidor, `<NEXUS_DADOS>/zeladoria/contratos/<caminho>`, com o
  caminho que a tabela `zeladoria_contratual_docs` cita (`nexus/zeladoria/contratos_pdf.py`). Grande demais para o banco,
  que guarda planilhas. Quem envia: só o administrador, pela página `/t/zeladoria/contratos-pdf` (escolhe a pasta, cada
  arquivo vai para o caminho que termina igual; só PDF, até 60 MB: a única rota acima do limite geral de 25 MB do Nexus,
  porque dois contratos têm 27,5 MB e voltavam 413). Quem abre: quem está aprovado, e só o caminho que a cópia cita. O
  PDF que ainda não veio diz isso no botão. **Os 105 estão no servidor desde 06/11/2026** (baixados do Supabase, conferidos
  com o bucket, e enviados pela página; a cópia de garantia fica em `Downloads\Deploy\radar_contratos` no PC do Levi).
  PDF novo de contrato, depois da troca, entra pela mesma página.

## A cópia (até a troca)

1. **Exportar no SQL Editor do Supabase:** a consulta sai de
   `python ferramentas/copiar_zeladoria.py --sql --nomes <de_para_nomes.json>`. Ela é montada na hora porque cita as
   tabelas pelo nome do supervisor, e por isso não fica no repositório. É um SELECT só, que devolve uma célula com o JSON
   dos dados, dos tipos e das chaves; essa célula se salva como arquivo, fora do repositório. Não há papel nem senha no
   banco do Radar.
2. **Ensaiar:** `python ferramentas/copiar_zeladoria.py --arquivo <exportação.json> --nomes <de_para_nomes.json>`. Imprime
   só contagens.
3. **Gravar:** o mesmo comando com `--gravar`, sempre na mesma máquina.

O `de_para_nomes.json` (nomes de colegas → papel) fica fora do repositório, que é público. É o mesmo da limpeza do clone.
Os valores renomeados nos dados são as chaves `previsto_decidido_*` do config, as ações `*equipe` do log e a origem
`planilha_historica`.

O que vai cifrado: todo texto, menos a lista `_CLARO` de `nexus/zeladoria/tabelas.py` (ids, datas, status, usina,
cliente, lugar). Por quê: a API do banco tem leitura aberta, e fornecedor MEI tem nome de pessoa.

## A gravação (etapa 4, 03/11/2026; desligada até a troca)

Liga pelo botão da página da troca (`/t/zeladoria/troca`, só o administrador; seção "A troca"), que guarda a escolha na
pasta de dados da máquina. **O mesmo botão liga a gravação do SSO da zeladoria** (12/11/2026, `nexus/sso/gravacao.py`:
a casa dos dados da zeladoria é uma máquina só; `NEXUS_SSO_GRAVA` vence onde existir), e o SSO usa este mesmo
`Gravador`, trocando o mapa (`TABELAS`, `CTX_DIARIO`, `PREFIXO`, `CIFRADA`) e as regras do `_efeitos`: mexeu no
gravador, rode também `tests/test_sso_api.py`. A variável `NEXUS_ZELADORIA_GRAVA` vence o botão onde existir (`1` liga, `0` desliga). Uma
máquina grava; dois Nexus com estados diferentes apagariam um ao outro. Levi escolheu "Salvo em 1 s, banco logo depois": gravar e conferir o livro do app leva
~8 s (medido), e esperar isso a cada clique travaria a tela.
- **Na hora** (`nexus/zeladoria/gravacao.py`, `Gravador.aplicar`): a mudança entra no estado em memória e no diário
  `<NEXUS_DADOS>/zeladoria/diario.jsonl`, cifrado linha a linha, e o "Salvo" do app acende. Diário que não gravou = 503,
  e a mudança não entrou (o pedaço escrito sai). Ao reler, a última linha pela metade é ignorada (o acréscimo que não
  terminou, sem "Salvo"); linha ruim no meio não se adivinha, e a torre não sobe.
- **Em lote** (`persistir`, pelo laço em thread: 2 s sem mudança ou 20 s seguidos): grava no banco os livros que
  mudaram, pelo `livros.publicar`, e só então esvazia o diário até aquela versão. Banco fora: o diário segura, a
  situação mostra o erro, e o laço tenta de novo, esperando mais a cada falha (até 60 s).
- **Ao subir** (`carregar`): o diário se reaplica por cima do banco, livro a livro pela versão de cada um (a coluna
  `versao` da aba `atualizacao`). Assim, o banco que gravou o livro do app e caiu antes do histórico não perde o
  histórico.
- **Só a diferença** (`ponte.js`): o Radar salva o estado inteiro a cada mudança (o `syncTudo` faz upsert de todas as
  tabelas). A ponte guarda uma cópia PROFUNDA do que leu e manda só as colunas que mudaram, das linhas que mudaram. A
  cópia é profunda porque o Radar muda o JSON no lugar (as pendências do dano, o escopo do contrato, as etapas da rota):
  com a cópia rasa, a pendência marcada não ia ao servidor e o "Salvo" acendia (a revisão de 03/11/2026 achou; provado
  na página real depois da correção). O histórico de valores,
  que o Radar apaga e regrava, vira a diferença das linhas. Na 1ª gravação, a rota da equipe vai uma vez (o Radar
  normaliza as etapas); a prova mostrou que da 2ª em diante só vai o que mudou.
- **Conflito simples:** a mudança de outra pessoa numa linha que você não mexeu fica. Na linha que os dois mexeram, vale
  a última, e o aviso aparece no `showToast` do Radar ("Você e outra pessoa mudaram o mesmo registro"). A versão base é
  a da página aberta (de `/api/eu`).
- **Quem grava:** quem está aprovado (no `perfis` ou pelo setor, acima), como no RLS do Supabase. O `perfis` e as
  `fin_*`, só o HEAD; o administrador do Nexus sem linha vale HEAD. A linha "pendente" (`garantir_perfil`) só nasce para
  quem chega sem o acesso.
  POST de outro site, 403 (a régua `de_outro_site` de `nexus/auth/origem.py`, que morava na moldura até 08/11/2026).
- **Como o Postgres do Radar:** coluna que a tabela não tem e valor fora do tipo (texto em número, "8.5" em bigint) são
  recusados. Sem isso, a coluna sumia calada no lote, e o texto em número derrubava a leitura no boot seguinte.
- **Exclusão:** a definitiva deixa uma linha no `log` (`acao` "excluir-definitivo", `alvo` "<tabela>:<id>", quem, e em
  `obs` o que foi junto). O `ON DELETE` do banco do Radar vale aqui (`CASCATA` em `gravacao.py`): o fornecedor leva as
  cotações, os documentos e os apelidos, e solta (nulo) o fornecedor dos itens e das provisões do financeiro; o
  colaborador leva os documentos; a rodada solta as cotações; o cenário leva os itens. O clone conta com isso: ao
  excluir o fornecedor, ele tira as cotações só do estado dele.
- **O histórico só recebe linha nova:** `log`, `financeiro_historico` e `cronograma_alteracoes` aceitam só linha nova (do
  cronograma, também o `motivo`, que o app preenche depois); o `fin_provisao_historico`, só pelas funções do
  financeiro (no Supabase o insert era revogado). Excluir no histórico é recusado: a trava do catálogo recusaria o lote
  no banco para sempre.
- **Padrões que o banco do Radar dava:** id `bigint` novo = o maior + 1, contando as linhas do mesmo salvamento e sem
  reaproveitar o número que saiu (a resposta devolve os ids, e a ponte os guarda); `criado_em`, o `em` do log e
  `excluido` falso.
- **Leitura e lote sem trava longa:** a mudança troca a lista da tabela em vez de mudá-la (quem lê a antiga não a vê
  mudar), o lote cifra fora da trava, e a carga que falhou (banco fora) volta a mesma recusa por 30 s, em vez de reler
  os três livros a cada pedido.
- **Ficou de fora (baixo):** a linha excluída por uma pessoa e editada por outra, com a página velha, volta só com as
  colunas editadas (no Supabase voltava inteira).
- **As funções do financeiro** (`nexus/zeladoria/financeiro.py`): `fin_promover`, `fin_definir_fornecedor` e
  `fin_editar_provisao`, portadas do SQL do Radar (`docs/financeiro/*.sql`), com a mesma regra e a mesma mensagem. Cada
  uma vira um salvamento só (`Gravador.chamar`): tudo ou nada.
- **A cópia não passa por cima:** depois que a torre gravou (versão do banco acima de 0), `copiar_zeladoria.py --gravar`
  recusa. O `--forcar` só com o servidor parado e o diário vazio; senão o diário se reaplica por cima da cópia.

## Como provar

- `python -m pytest tests/test_zeladoria_*.py -q`, com o `.env`, para o `test_sem_nomes_no_repositorio.py` rodar junto.
  `tests/zeladoria_ponte_node.js` prova a ponte no node, nos dois modos.
- A gravação na cópia de prova: suba com `NEXUS_ZELADORIA_GRAVA=1` e `NEXUS_DADOS` numa pasta de rascunho. A cópia de
  prova recusa toda gravação fora da máquina, então o banco de verdade não é tocado, e a prova mostra também o banco
  fora do ar: o "Salvo" acende, a situação diz o erro, e o diário segura e se reaplica ao reiniciar. 1ª prova
  (03/11/2026): editar um fornecedor mandou só `id,obs` (124 bytes); reiniciar manteve a versão 3; editar provisão com o
  dado real gravou as duas linhas do histórico, e a terceira chamada, igual, voltou "nada mudou".
- A tela na cópia de prova (`ferramentas/subir_copia_de_prova.py`), em desktop e em 375 px.
- Os totais da Visão Geral, do Financeiro e do Farol Contratual iguais aos do Radar no ar, com a mesma exportação.

## A 1ª medida (03/11/2026)

- **Cópia de 06/11/2026:** a exportação das 12:16 UTC, 5.148 linhas nas 41 tabelas mais 120 últimas rondas, gravada em 20 s; as 42 abas iguais à origem. O Radar NÃO congelou: ganhou as tabelas `zeladoria_contratual` (o que o contrato de cada cliente pede: lavagens e roçagens por ano, a regra) e `zeladoria_contratual_docs` (o índice dos PDFs dos contratos), que o Radar no ar já usa e o clone ainda não mostra. A cópia parou nelas (tabela fora do mapa não entra calada); foram registradas no `tabelas.py` para o dado ficar no Nexus antes da restrição do Supabase em 10/11.
- **Cópia de 03/11/2026:** a exportação das 17:07 UTC, 4.756 linhas nas 39 tabelas mais 117 últimas rondas, gravada em 13,8 s; as 40 abas têm no Nexus as mesmas linhas da origem. A maior célula é a do retrato do cronograma (86 mil caracteres), que vai partida em 3. 86 valores com nome foram renomeados (config 2, log 7, origem dos serviços 77).
- **Tela:** na cópia de prova (porta 5172), a Visão Geral, o Financeiro e a Criticidade abriram com o dado real, sem erro no console. Em 375 px, o menu do Nexus vira o botão Menu, e o clone se ajusta.

## O visual (etapa 3, 03/11/2026)

- **Paleta: a do Nexus.** A 1ª versão tinha as três cores do Levi (preto, azul e lima); vendo a tela, ele pediu (03/11/2026) "bote aquele azul nexus para ficar no padrão nexus de planilha e cards". A rota `/app` põe no clone os blocos de token do próprio `nexus.css` (`tokens_do_nexus`, com o seletor do clone para vencer o CSS dele), e o bloco `zeladoria-paleta` aponta cada variável do Radar para um token (`--bg` = `--fundo`, `--surface` = `--superficie`, `--accent` = `--verde`); o `--info` tem o mesmo nome nos dois e vem do Nexus. Token que muda no `nexus.css` muda aqui junto. O botão é o retângulo do `gc-btn`, não a pílula do Radar.
- **Tema:** o `<html>` do clone nasce com o `data-theme` (o do Radar) e, no claro, o `data-tema="claro"` (o do Nexus), e o botão do topo troca os dois ao vivo (o aviso `nexus.tema` no navegador).
- **Fontes:** as do Nexus (Poppins, Raleway nos títulos e IBM Plex Mono).
- **Cores fixas:** a do CSS e a de aviso dos estilos do JavaScript viraram variável. A cor de DADO (o avatar de cada pessoa, a escala de dias de atraso, o calor da criticidade) e o CSS do relatório de impressão (papel branco) ficam como estavam.
- **Emojis:** saíram. O que era o botão inteiro virou palavra (Excluir, Editar, Fotos, Simular...).
- **Visão de 75% no desktop** (Levi, 05/11/2026: "a mesma visão que tenho quando o zoom está em 75%, fica tudo bem mais encaixado"): `zoom: 0.75` no `<html>` do clone a partir de 1000 px; a casca do Nexus fica como está, e o tablet e o celular ficam no tamanho de sempre.
- **Carregamento discreto:** a tela inteira com o G do Radar saiu (Levi, 05/11/2026: "tire esse carregamento feio"); no lugar, a linha "Carregando a Zeladoria…". Cada tela do menu abre o clone de novo, então ela aparece a cada troca de tela (~0,6 s na cópia local).
- **Card do fornecedor:** a coluna da grade foi de 272 para 320 px, o nome quebra a linha e os botões descem quando não cabem (o texto passava do card).
- **Celular:** a 375 px nenhuma das telas rola de lado. A tabela larga rola dentro dela, a grade fixa cai para uma coluna e a linha de botões quebra.
- **Como se faz:** tudo pela `ferramentas/zeladoria_limpar_clone.py` (a função `vestir`), que roda de novo sobre o Radar original. Prova: `tests/test_zeladoria_clone.py`.
- **Os filtros num painel suspenso** (Levi, 06/11/2026: "quero que todos os filtros sejam suspensos alá histórico de OS do
  OS Creator!"): o modelo A do Histórico de OS (`nexus/torres/oscreator/README.md`, "Os filtros do Histórico só valem no
  Aplicar"). Na barra ficam a busca (filtra enquanto se digita) e o botão Filtros com a contagem; o painel tem cada filtro
  numa lista digitável (sem acento nem caixa), o ponto verde no que mudou, o Limpar e o Aplicar; nada filtra antes do
  Aplicar; as etiquetas azuis dos aplicados ficam abaixo, o × tira um na hora, e o "Limpar tudo" é o "Limpar filtros" do
  próprio Radar. Fechar sem aplicar (Esc, clique fora) descarta. No celular, folha de baixo para cima.
  - **De fora do clone, pelo DOM** (`nexus/static/zeladoria/filtros.js` e `.css`, que a rota `/app` põe depois da ponte):
    o estado do Radar mora dentro de uma função, então a peça esconde os `<select id="flt-*">` e as listas de vários
    valores (`.msf`), monta o painel com cópias, e no Aplicar escreve nos campos escondidos e dispara o `change`, um por
    vez (o Radar refaz o `#app` a cada um; um MutationObserver remonta a barra). Filtro novo com id `flt-*` entra sozinho.
  - **Também numa tela do Nexus** (06/12/2026, o mural Segurança das OS): o formulário marcado `data-zf-app` faz o papel
    do `#app`, a caixa `data-zf-busca` recebe o botão Filtros ao lado, e `data-zf-padrao` diz o padrão de qualquer
    campo (marca, lista ou data) que já vem escolhido pelo endereço (no Radar, o 1º valor visto é o padrão). A data
    (`type="date"`) aparece na etiqueta como 20/11/2026.
  - **Ficam fora:** a busca de texto, e os campos que escolhem o que a tela mostra (`FORA`: o usuário em Permissões, o
    "Previsto adotado", o mês da simulação de repasse e, desde 12/12/2026, a ordem da tabela dos Pagamentos).
  - **O desenho é o do Histórico com as cores do Nexus** (`zf-*` espelha o `fl-*` do `os.css`): mudou o modelo de lá,
    leve aqui. Prova: `tests/test_zeladoria_filtros.py` (o que a peça supõe do clone e a cor só por token) e as telas
    na cópia de prova (abrir, digitar, aplicar, etiqueta, ×, Esc, Limpar tudo e as listas de vários valores do Financeiro).

## O Fracttal e o cronograma (etapa 5, 06/11/2026)

O Radar tinha duas funções no Supabase que não são do app: a `fracttal-sync` (lê as rondas no Fracttal a cada 2 h) e a
`cronograma-api` (o link do cronograma para o app central). As duas passam para o Nexus.
- **As rondas** (`nexus/zeladoria/rondas_fracttal.py`): a mesma regra da `fracttal-sync`. A cada 2 h relê as OS criadas
  desde o último corte menos 1 dia até amanhã (`work_orders`, 100 por página), fica com as que são ronda
  (`eh_ronda`: "ronda" na descrição, ou "inspeção" com a tarefa de zeladoria), grava só as rondas que mudaram e refaz a
  última de cada usina (a view `rf_fracttal_ultimas`: a última não cancelada, a nota da última com nível e o total). A
  linha `fracttal_sync` guarda o corte, a última volta e o último erro. Grava pelo gravador (`interno`, quem é o
  sistema), num salvamento só; as três tabelas não deixam rastro de exclusão nem aviso de "mexeram no mesmo registro".
  - **Só com a gravação ligada.** O laço sobe com o gravador (olha a cada 10 min, `fundo:nexus-zeladoria-rondas` no
    porteiro do Fracttal, porque a cota de 200 pedidos por minuto é da empresa). Até a troca, as rondas são as da cópia
    do Radar, e o botão do app diz isso no aviso dele.
  - **Em trechos, do mais antigo ao mais novo** (`ler_desde`, 23/12/2026): o corte anda a cada trecho lido inteiro (o 1º
    vai até 1 dia depois do corte, os outros são de 1 dia), e depois de 12 páginas a volta para no fim do trecho e a
    próxima, 10 min depois, continua dali. Antes ela lia o período todo com teto de 12 páginas e, sem acabar, não guardava
    nada: em 21/12 entraram 1.461 linhas num dia (uma por tarefa), o corte parou às 14h, e a releitura rodou a cada 10 min
    até 23/12, sem erro na tela. Nenhuma ronda se perdeu (69 de 69 conferidas com o Fracttal). Trecho com mais de 200
    páginas para com erro.
  - **Limite do Fracttal** ("excesso de pedidos"): a volta para, o erro fica na linha `fracttal_sync`, e o corte fica no
    fim do último trecho lido inteiro (nada se perde; a próxima volta relê). Outro erro: "O Fracttal não respondeu agora".
  - **Prova com o dado real (06/11/2026):** a regra da última de cada usina deu as 120 linhas da view do Radar, coluna a
    coluna; a chave da usina, 1.416 de 1.416; uma leitura de verdade no Fracttal trouxe 41 rondas, e as 28 que a cópia
    também tinha saíram iguais.
- **O cronograma** (`nexus/zeladoria/cronograma_api.py`, rota `GET /t/zeladoria/api/cronograma`, pública em
  `auth.ROTAS_PUBLICAS`): a mesma resposta da `cronograma-api`, campo a campo (fonte, atualizado_em, serviços, usinas
  com histórico e próximos, a situação em_execucao, confirmado ou previsto e o atrasado pelo dia de Brasília), e os
  mesmos filtros (`usina` contém, `cliente` e `uf` iguais, sem acento; `historico_desde`). Vale a chave no header
  `x-api-key`, igual à `NEXUS_ZELADORIA_CRONOGRAMA_CHAVE` (Base → Chaves das fontes → aba Nexus, ou o .env). Sem a chave,
  503 "ainda não configurada", como no Radar. Não mostra quem executa, valor, fornecedor nem documento.
  - **De onde vem:** do retrato que o próprio app publica em `cronograma_publico` (as regras do cronograma vivem no
    clone, `snapshotCronograma`). O clone publica a cada página aberta, com a hora nova: o gravador só regrava quando o
    cronograma muda (`gravacao.RETRATO`), senão cada clique no menu gravaria 86 mil caracteres.
  - **Quem lê:** em 06/11/2026 ninguém. A chave nunca foi posta no Supabase (a função respondia 503), então não há quem
    trocar de endereço. Quem for ler recebe o endereço do Nexus e a chave; perguntar ao supervisor que pediu o link quem
    é o app central. Prova com o dado real: o retrato do banco do Nexus deu 91 usinas.

## A troca (11/11/2026)

O Supabase do Radar estourou a cota de arquivos grátis (3,1 GB de 1,1 GB, pelas fotos e vídeos dos outros apps da mesma
organização) e passou a recusar todo pedido (402) até 10/12/2026: login, banco e arquivos. O site
`zeladoria.gridco.com.br` ainda abre, mas não entra. O painel do Supabase continua lendo o banco pelo SQL Editor.
- **A última cópia:** a exportação de 12/11/2026 às 02:29 UTC, pelo SQL Editor, no Chrome do Levi: 6.210 linhas nas 41
  tabelas mais 121 últimas rondas (em 06/11 eram 5.148), sem tabela nova; o cronograma tinha sido publicado às 19:40 UTC
  de 11/11, minutos antes de o Supabase parar. A exportação e o Radar original desse dia ficam fora do repositório
  (`Downloads\Deploy
adar_2026-10-28
  (`Downloads\Deploy
adar_2026-10-28
  (`Downloads\Deploy\radar_2026-10-28\radar_exportacao_2026-11-11.json` e `Downloads\Deploy\radar_2026-11-11\`).
adar_2026-11-11\`).
adar_2026-11-11\`).
- **O nome que a trava pegou:** a cópia parou num investimento do financeiro com o nome de uma pessoa ("… (anual)", 12
  parcelas), num campo que ia em claro. O `investimento` passou a cifrado (`tabelas._CLARO`); a leitura aceita o texto em
  claro da cópia antiga (só decifra o que está cifrado), então o código novo sobe ANTES da cópia nova.
- **O Radar de 11/11 no clone:** o Financeiro abre na Visão executiva, o relatório dos primarizados, o lançar no
  financeiro, a vala de drenagem e a mudança de nível na Criticidade, entre outros (1.181 linhas novas). Duas trocas novas
  na ferramenta: a lista de e-mails que mostrava o "Mês a mês - Geral" a uma pessoa virou "só o HEAD" (o e-mail não entra
  no repositório; a ferramenta para se sobrar e-mail da empresa), e a cor de reserva em `rgb()` sai como a em `#hex`.
- **A função nova do financeiro:** `fin_editar_motivo` (corrigir o motivo de uma alteração já feita; o 1º motivo fica em
  `motivo_original`; quem fez edita a dela, o HEAD qualquer uma), em `financeiro.py`, com a mesma regra e a mesma
  mensagem do banco. As outras três foram conferidas com o banco de 11/11: iguais às portadas.
- **A página da troca** (`/t/zeladoria/troca`, só o administrador, com o atalho "Ligar a gravação" na faixa da tela): a
  gravação nesta máquina, a cópia do banco (de quando é o dado) e o estado do gravador. Ligar exige a cópia inteira e
  legível, e sobe o gravador na hora (com ele, as rondas do Fracttal). Ligue no servidor, não na 5070.
- **Quem entra** (Levi, 11/11/2026: "Aprovado no Radar entra"): quem está aprovado no `perfis` da cópia vê a Zeladoria
  no Nexus sem precisar de setor (`nexus/zeladoria/acesso.py`, chamado pelo portão em `nexus/auth/setor_telas.acesso`):
  sem setor, vale como do setor Zeladoria; com outro setor, ganha as telas da Zeladoria. O HEAD aprova na tela Usuários,
  como no Radar. O portão nunca espera o banco: usa a cópia em memória e recarrega por trás (15 min sem a gravação).
  Ainda depende de a pessoa entrar no Nexus (login do Fracttal, ou a conta Microsoft quando a T.I. ligar).
- **Feita em 12/11/2026:** o código subiu (`afad133`), a cópia de 11/11 foi gravada (42 abas iguais à origem, conferidas
  lendo de volta) e a gravação foi ligada no servidor às 03:33 UTC. A 1ª volta das rondas do Fracttal rodou na hora, sem
  erro (o livro `_fracttal` foi à versão 1). Desde então o Nexus é a casa da zeladoria, e a cópia do Supabase recusa
  passar por cima.

## O relatório da Visão executiva (12/11/2026)

Pedido do HEAD da zeladoria: o Financeiro extrair os dados em detalhe para as próprias análises. O botão "Exportar
relatório" na barra da Visão executiva abre a janela (mês inicial e final, atalhos, "usar o Tipo e os filtros da tela")
e gera o Excel (Resumo, Por mês, Fornecedor x mês, por fornecedor/usina/cliente/serviço, Provisões, Conciliação,
Lançamentos, Por semana, Simulação quando há cenário somado, Alterações e motivos e a "Base" para tabela dinâmica) ou o
PDF executivo (A4 deitado, o `relCss()` de papel branco, o mesmo do relatório dos primarizados). Os números saem do
`finMesInfo`, a mesma conta da tela (`finRelDados`; `window.__radarFinRel` para provar). Quem só vê o Financeiro também
exporta: o botão e a janela estão no `FIN_NAV_SO_LEITURA`. Veio do Radar (o último commit dele antes de congelar) à mão.
- **Prova com o dado real (12/11/2026, cópia de prova):** set/2026 a ago/2027, previsto igual ao da tela; a Base e o
  por fornecedor somam o mesmo com diferença de centavos (arredondamento linha a linha); o .xlsx baixou, o PDF abriu, e a
  janela cabe em 375 px. O texto das provisões migradas tem um emoji que é DADO (o item gravado), não da interface.

## A decisão do Head e a Lixeira (07/12/2026)

Dois defeitos achados no raio X das telas (Levi: "Sim, conserta"):
- **Só o HEAD escolhe o fornecedor, em qualquer tela.** O seletor "Head da Zeladoria" do Histórico de Cotações deixava
  o Analista marcar "Fornecedor Escolhido", e os concorrentes da rodada ficavam aguardando o Head para sempre (desde
  12/11 eram 41 cotações aguardando o Head e uma escolha dele). Agora o seletor vem desligado para quem não é HEAD, e a
  escolha por ele (`onMudarStatusCotacao`) segue a Fila de Aprovação: cotação aprovada pelo Analista, farol da equipe
  livre (`farolQueTravaEscolha`, a mesma conta da fila; travado, a escolha é pela exceção da fila), nenhum outro
  escolhido na rodada (trocar é pelo "Desfazer decisão" de Serviços › Em andamento), e passa pelo `onEscolherFornecedor`,
  que marca os outros concorrentes como "Não Escolhido". Desde 10/12/2026 a Tabela de Cotações só mostra as duas
  decisões (etiquetas), e as regras valem também no servidor (seção "Cotações e Serviços").
- **Tudo o que diz "movido para a lixeira" aparece na Lixeira.** O colaborador, o gasto e a semana do planejamento da
  Equipe, a simulação da Aprovação, a parada da rota e o serviço lançado à mão no Farol Contratual iam para a lixeira e
  não apareciam nela, sem como restaurar. Entraram no `lixeiraItens`, com filtro próprio (o filtro sem item some), e a
  contagem do menu passou a ser a própria lista (somava à parte e deixava de fora usinas, financeiro, criticidade e OS
  do PCM; com as usinas excluídas, o número sobe).
- **Prova:** `tests/test_zeladoria_clone.py` roda as funções do clone no node com dado fictício (os dois testes de
  07/12/2026; tipo novo no `excluirItem` sem filtro na Lixeira reprova). Na tela, uma cópia com banco falso em memória e
  dado fictício (o banco não responde ao PC desde 06/12/2026): o Analista vê o seletor desligado; o HEAD escolhe e o
  concorrente vira "Não Escolhido", e as três recusas aparecem; a Lixeira lista os seis e o Restaurar devolve; a 375 px
  a página não rola de lado.

## Cotações e Serviços (10/12/2026)

Levi, 10/12/2026: "Juntar Rodadas, Aprovação, Histórico de Cotações e Histórico de Serviços", os números "grandes
demais", "Vegetação e Sujidade muito pequenas", a Aprovação "com margem demais", uma visão do Head por usina e os
Serviços em Andamento "confusos". As cinco telas viraram duas, com sub-abas dentro do clone (`FAMILIAS` no
`radar.html`; a sub-aba escolhe a aba do Radar e as permissões por aba continuam valendo):
- **Cotações** (`fam-cotacoes`): Rodadas recebendo cotação, Esperando o Analista, Esperando a escolha do Head e Todas
  as cotações (Levi, 10/12/2026: os nomes curtos "deixavam muito em aberto"; o nome diz o que espera quem, e a dica no
  passar do mouse diz o que se faz ali). O Head cai na dele, o Analista na fila dele; o `?sub=` do endereço abre a
  sub-aba (`SUBABAS` no `__init__`, o que não existe não passa) e acompanha o clique. A rodada sem cotação aparece.
  - **Todas as cotações é o histórico das disputas** (Levi, 11/12/2026: "essa parte de rodadas encerradas deveria ir
    para a parte de todas as cotações. E aí vai ter todo esse histórico, do que foi escolhido, do que teve prazo
    encerrado, do que foi aprovado. De forma mais clara. Eu gosto mais do estilo em linha... a linha muito grossa para
    um histórico"). A sub-aba Rodadas encerradas saiu; o endereço salvo com `?sub=fechadas` abre o histórico
    (`SUBABAS_QUE_SAIRAM` no servidor, `antigas` no `FAMILIAS`). Era uma tabela com uma linha por cotação e três células
    de duas linhas (59 a 81 px na tela); agora é uma linha por DISPUTA (`histDisputas`: cada rodada, com ou sem
    cotação, e a cotação avulsa por usina e serviço), da mais nova à mais antiga, com 32 px: Usina, Serviço, Período,
    Resultado, Cotações (o número) e Valor (o do escolhido, em verde; sem escolhido, o menor; o passar do mouse diz
    qual e o total). Nada quebra de linha: o nome comprido encurta com reticências e fica inteiro no passar do mouse.
    - **Os filtros do alto são os resultados** (`rodadaSituacaoTipo`, a mesma conta da coluna): Escolhido, Esperando
      decisão (o prazo acabou e há cotação com o Analista ou com o Head), Sem escolha (venceu ou fechou sem
      escolhido) e Recebendo cotação. A busca acha pela usina ou pelo fornecedor de qualquer cotação da disputa.
    - **A linha aberta mostra as cotações** (`histDetalheHtml`, o desenho da escolha do Head sem o botão): da mais
      barata à mais cara, cada uma numa linha (quem, a barra, o valor, o total, e a decisão numa palavra: Escolhido,
      Não escolhido, Reprovada, Aprovada, espera o Head, Espera o Analista; as duas decisões por extenso no passar do
      mouse). Só leitura. Editar, Fechar (só sem escolhido) e Excluir a rodada vão nos três pontos do cabeçalho da
      disputa, porque a linha é um `<button>`; a observação, o motivo da renegociação e o histórico de valor de cada
      cotação, nos três pontos dela. O Comparativo saiu (a linha aberta compara em barras), e o Exportar CSV continua
      com uma linha por cotação. O mesmo detalhe abre na rodada que ainda recebe cotação.
  - **Esperando o Analista:** uma linha por cotação, divisória de 1 px, o valor em Poppins 600 com algarismos alinhados; na linha,
    só Aprovar p/ Head e Reprovar; Observação, Simular, Editar valor e Excluir nos três pontos (`menuMaisHtml`, fixo na
    janela e dividido pelo zoom de 75%).
  - **Esperando a escolha do Head:** por usina, com as contagens; aberta, a usina tem uma lista por disputa (serviço e
    rodada), do mais barato ao mais caro, e em cada linha quem, a barra, o valor por hectare ou por módulo, o total e o
    Escolher (farol travado, "Escolher por exceção"). Levi, 11/12/2026: "dá para colocar aquelas barras que tinha na
    primeira versão, comparando os valores... o total do lado dos valores", não embaixo. A barra é o valor sobre o mais
    caro da disputa (`headOfertaHtml`), a mais barata em verde, e o passar do mouse diz quanto fica acima da mais
    barata; a oferta sozinha não ganha verde. Até 10/12 era uma tabela fornecedor × disputa: com a barra, duas disputas
    lado a lado pediam 1.100 px de tela para 886. A grade é uma só por usina (`zel-disputas`, linhas em `subgrid`), então
    as colunas das disputas ficam alinhadas; o cabeçalho de cada uma diz "Por hectare" ou "Por módulo" e "Total". No
    celular a linha vira bloco: quem, a barra inteira, o valor com o total ao lado e os botões. A usina pelo
    `usinaPorRotulo`, senão pelo texto.
  - **Vegetação e Sujidade** numa etiqueta do tamanho do nome da usina (5 crítico, 4 severo, 3 alerta, 1-2 mudo), na
    fila, na rodada e no Head: o nível da abertura da rodada (a data da cotação na fila), o de hoje no passar do mouse.
- **Serviços** (`fam-servicos`): Em andamento, Execução terminada e Ranking dos fornecedores.
  - **Em andamento:** só o que tem fornecedor escolhido (o resto mora em Cotações; o Kanban perdeu "Em cotação" e
    "Aguardando aprovação do Head"), num bloco por usina (o nome, Vegetação e Sujidade, o cliente e quantos serviços)
    com um cartão por serviço lado a lado (Levi, 11/12/2026: "agrupar por usina... expandir lateralmente"): o bloco nasce
    da largura de até 3 cartões e cresce até 1,5 vez isso para fechar a linha; o bloco com atraso vem primeiro. No
    cartão, o serviço é o título ("uma ênfase maior no serviço"), embaixo quem faz e a linha de apoio; depois o estado
    real ("Executado em 17/10 · faltam 4"), a barra das fases, "O que falta" e as etapas inteiras num "Ver as etapas".
    **O serviço do App** (`S<n>`, 16/12/2026, Levi: "pode colocar aí para em andamento. Tá liberado") entra na Lista
    e no Kanban, em campo ou esperando a revisão, pelo `/t/zeladoria/api/servicos-app` (só leitura,
    `os_campo.em_andamento`): começa na 1ª APR do link, termina no último RDO quando a empresa finaliza, e o cartão
    mostra os dias do mural (completos, justificados, sem nada), o código que abre Serviços do App e o Revisar. Nada
    se marca à mão nele (vem do link). A Linha do tempo ainda não o mostra.
  - **As quatro visões de Em andamento** (Lista, Kanban, Linha do tempo e OS (Kanban); a dica de cada botão diz o que
    ela mostra). **O Kanban é por situação** (Levi, 11/12/2026: "muito pequeno" e "não entendi muito bem esse Kanban"):
    as colunas eram as quatro fases pela 1ª etapa aberta, e os 132 serviços caíam todos em "Preparação", com letra de 7
    a 9 px na tela. Agora são três colunas pelo que a execução diz (`andamentoSituacao`): A começar (sem início real),
    Em execução (com início, sem fim) e Executado, falta fechar (com fim e etapas abertas); no dado real, 80, 14 e 38.
    A coluna mais cheia fica mais larga (`--f1..3`), o cabeçalho conta os atrasados, e os atrasados vêm primeiro. O
    cartão (letra de 11 a 15 px na tela, pelo `--k`) traz a usina, o serviço e quem faz, o estado e "Falta X e mais
    N"; só o atraso de data vira etiqueta (a etapa pulada já está no "Falta"). Clicar leva à Lista, com o cartão do
    serviço no meio da tela e marcado por 2,6 s (`ui.andamentoAlvo`, `zel-cartao--alvo`). A 375 px, uma coluna embaixo
    da outra.
  - **O Resumo do cronograma**, embaixo da Linha do tempo (Levi, 11/12/2026: "meio quebrado, tem uma fonte que tá menor
    que a outra"; as barras ficaram como estavam): eram duas tabelas que rolavam de lado cada uma, datas na fonte mono
    e a situação num tamanho fixo que o zoom encolhia. Agora (`resumoLinhaDoTempoHtml`, classes `tl-res-*`): colunas de
    largura fixa, uma linha por serviço, o período numa linha ("24/10 a 25/11"; em aberto, "desde 13/11"), tudo na
    letra da tabela com os algarismos alinhados, e na Situação o estado com a etiqueta Atrasado ou Atenção (as duas
    juntas descem de linha). Duas tabelas lado a lado só com mais de 8 serviços e largura para as duas. Vale também na
    Rota da equipe (Criticidade), fora da família: por isso o CSS usa `var(--k,1)`. No celular a tabela rola dentro
    dela, com `display:table` (o Radar põe toda tabela em bloco no celular, e em bloco as larguras das colunas não
    valem).
  - **As etapas que o Nexus marca sozinho** (11/12/2026; Levi: "pega da própria OS ou a pessoa tem que preencher?", e
    depois "Sim, automatiza" e "Gravar pelo servidor"; desenho em
    `docs/superpowers/specs/2026-12-11-etapas-automaticas-zeladoria-design.md`): `nexus/zeladoria/etapas_auto.py`, uma
    volta a cada 10 min no servidor (sobe com o gravador, ao lado das rondas; lê o SSO já carregado e, sem ele, pula),
    nas cotações com fornecedor escolhido e nas OS do contrato anual (a Rota e o Planejamento não têm link de terceiro).
    Documentos de segurança e Início do serviço pela 1ª APR do link da OS; Agendamento pelo 1º prazo do link (início e
    fim); OS de vistoria interna e Vistoria final interna pela OS do Radar ligada ao serviço (o vínculo, ou sem vínculo
    escrito o mesmo número) com "Vistoria inicial" ou "Vistoria final" no começo da observação (a final, concluída);
    Fim do serviço pelo último RDO do link, só com a OS do serviço fechada (concluída no Radar ou no Fracttal); aberta,
    o cartão mostra "último RDO". Contrato com o jurídico e as vistorias externas ficam à mão.
    - **Nunca passa por cima:** a etapa feita, a data real preenchida e a etapa mexida à mão ficam. O clone grava
      `manual` em toda marcação e desmarcação pela tela, e a volta não a toca mais. Só conta o que veio pelo link
      (`os_link`), com uma exceção.
    - **A APR do site antigo marca os Documentos de segurança** (14/12/2026, Levi: "As duas marcam"): a APR que o
      terceiro faz no site, com o número da OS digitado (casada pelos dígitos, `osg._da_os`; o serviço `S<n>` nunca
      casa), marca Documentos de segurança quando é anterior à 1ª do link (no mesmo dia vale a do link), com a origem
      `apr_site`. **O Início do serviço segue só pela APR do link**: é data real do serviço, e número digitado errado
      não muda a data de ninguém. O RDO e o prazo também seguem só pelo link.
    - A etapa marcada guarda `auto` (apr, apr_site, prazo, os, rdo), e o cartão diz a origem ao lado da data
      ("08/12/2026 · pela APR do link", "· pela APR do site antigo"; `ORIGEM_AUTO` no clone, que o teste confere contra
      o `etapas_auto.ORIGEM`); cada serviço marcado deixa uma linha no `log` (`etapa-automatica`). O fim marcado move o
      serviço para Execução terminada e conta no Financeiro, como o fim à mão.
    - **O ensaio com o dado real (só lendo):** em 11/12/2026, 78 serviços em andamento (11 cotações, 67 OS do
      contrato), 66 com número de OS; nenhuma APR, RDO ou prazo tinha vindo pelo link (as 217 APRs do SSO vieram do
      site), então a 1ª volta marcaria só 6 OS de vistoria interna. Em 14/12/2026, com a APR do site valendo: 20
      serviços têm APR do site, 2 já estavam marcados e 18 ganham Documentos de segurança (a usina da APR é a do serviço
      nos 18; num deles só a grafia muda), nenhum Início muda, e a 2ª volta não grava nada.
    - Ainda à mão também: concluir a OS ligada em Serviços › OS (Kanban) grava o início e o fim reais
      (`gravarRealNoServico`), com a data de conclusão do Fracttal sugerida; isso é manual e vence a volta.
  - **Execução terminada:** a execução terminou (`dataExecucaoFim` até hoje), com a etiqueta "faltam N" das etapas abertas.
    **Ranking dos fornecedores:** a faixa de até quatro números (`zel-numeros`), a evolução e o ranking.
- **Os endereços antigos** respondem 308 para a sub-aba (`TELAS_QUE_VIRARAM_SUBABA`), e a marca do setor em Base →
  Acessos vale para a tela nova (`setor_telas.RENOMEADAS`). Atalho de dentro do clone que pula para uma aba fora da
  família sai dela; para Serviços, leva a página do Nexus (`irParaTelaNexus`).
- **A decisão do Head no servidor** (`gravacao.conferir_decisao_do_head`): quem não é HEAD não muda o `status_head`
  (linha nova só "Aguardando Decisão" ou vazia), e a rodada tem um escolhido só (o grupo é a rodada, ou usina e serviço
  sem rodada; a excluída não conta). No clone: o Analista não muda a cotação decidida, nem aprova numa rodada com
  escolhido ("desfaça a decisão para reabrir"); escolher fecha a rodada e o Desfazer reabre; a exceção do farol vale
  para a cotação (fica no log `liberar-excecao`), não libera o fornecedor.
- **O visual das duas telas** (Levi, 10/12/2026, pela revisão com as Web Interface Guidelines da Vercel: "botões
  maiores que os valores, espaço mal aproveitado, contraste mal feito"). A causa era o zoom de 75% (seção "O visual"):
  o CSS de 13 px virava 9,75 px na tela, e a etiqueta do farol, 7,5 px.
  - **A letra de Cotações e Serviços não encolhe com o zoom:** o `<main>` das telas da família ganha `zel-fam`, com
    `--k: 1.3333` de 1000 px para cima, e cada tamanho se escreve como o da TELA vezes `--k`
    (`calc(13px*var(--k))`). Medido a 1440 px: valor 15 px, botão 12, etiqueta 10,5; nada abaixo de 10,5. O resto do
    Radar segue no zoom.
  - **O valor pesa mais que o botão:** na linha, o botão é contornado (`zel-bt-ok`, verde no passar do mouse;
    `zel-bt-quieto`, sem borda), o verde cheio fica só no botão principal do alto. O que é raro vai nos três pontos.
  - **Colunas alinhadas de linha a linha** pelo `subgrid` (`.zel-fila`, `.zel-rodadas`), com o cabeçalho na mesma
    grade; no celular a linha vira bloco e o cabeçalho some.
  - **Rodadas:** colunas Usina, Serviço, Período, Prazo (aberta: "fecha amanhã", em amarelo até 2 dias) ou Resultado
    (no histórico: "Escolhido: X", ou de quem é a vez, "Esperando a escolha do Head" ou "Esperando o Analista", em
    amarelo; só sem nada pendente, "Prazo vencido, sem escolha", sem cor), Cotações e o valor. A linha é um `<button>`.
  - **Tabelas** (Execução terminada, Ranking): o fornecedor com o farol embaixo, a usina com o serviço e a rodada
    embaixo, o valor por unidade em cima e o total embaixo, com algarismos alinhados; Editar valor e Excluir nos três
    pontos. Assim a tabela cabe a 1440 px sem rolar.
  - **Em andamento, o cartão neutro** (Levi, 10/12/2026: "muito vermelho", e a faixa colorida na lateral com o canto
    arredondado "já tá manjado"): sem faixa nem título vermelho. O atraso é UMA etiqueta ao lado do estado: "Atrasado"
    (a execução ou uma etapa passou da data prevista) ou "N etapas puladas" (uma seguinte já foi marcada), o porquê no
    passar do mouse. "O que falta" é texto com um ponto de cor (vermelho atrasada ou pulada, amarelo no prazo), duas à
    vista e "mais N" com o resto no passar do mouse. O número da OS fica centrado no campo.
  - **O espaço também passa pelo `--k`** (Levi, 10/12/2026: "as letras estão muito perto uma da outra"; a medida: a
    letra vencia o zoom e o espaço não, o preenchimento de 14 px do cartão virava 10,5 na tela, e o vão entre blocos,
    7,5). Em Serviços o preenchimento, os vãos e as células das tabelas (`zel-fam-servicos`, a classe da família no
    `<main>`) se escrevem como a letra, `calc(16px*var(--k))`. Entrelinha de 1,5 no texto pequeno e um leve espaço
    entre letras (0,01em; os rótulos em maiúsculas, 0,06em).
  - **A ordem do cartão segue a leitura em F** (cada linha começa pela palavra que informa; perto dentro do grupo,
    longe entre os grupos): em cima quem e onde (usina e níveis; serviço e quem faz; a linha de apoio, contrato e
    origem, numa linha só e inteira no passar do mouse), uma linha divisória, embaixo a situação (o estado com a barra
    das fases; o que falta). O serviço sai em caixa baixa ("Limpeza de módulos"): o texto todo em maiúsculas se lê
    mais devagar. Na Execução terminada a célula começa pelo que aconteceu ("Concluído 04/12/2026") e as etapas
    abertas vêm embaixo.
  - **O "Ver as etapas" com a letra do cartão** (Levi, 11/12/2026: "está num estilo diferente que os demais"): sem o
    triângulo do navegador (seta própria, "Esconder as etapas" aberto), sem a fonte mono e as pílulas do Radar; a fase
    com o rótulo de "O que falta", a etapa com um ponto (cheio verde feita, anel amarelo aberta, anel vermelho atrasada
    ou pulada, a mesma conta de "O que falta") e a data à direita, que desce de linha quando não cabe. A etapa é
    clicável pelo teclado (Enter ou espaço).
  - Foco visível (`--foco`) em tudo o que se clica, e `prefers-reduced-motion` respeitado. Contraste medido nos dois
    temas: o texto mais fraco dá 5,4:1.
- **Prova:** `tests/test_zeladoria_clone.py` (no node: um escolhido por rodada, o Analista e a decisão, a exceção por
  cotação, a sub-aba, a barra da escolha do Head e o histórico em linha, fechado e aberto),
  `tests/test_zeladoria_decisao_head.py` (o servidor) e `tests/test_zeladoria_torre.py` (as 15 telas, os 308, a marca
  que vale, a sub-aba que saiu). Na tela, a cópia de prova com o dado real só lido, no computador, a 375 px e nos
  dois temas. A 375 px, prove no navegador com a janela emulada: o Edge sem janela (`--headless`) não desce de ~500 px
  e a foto parece rolar de lado quando não rola.

## O Farol Contratual e os Contratos Anuais em linha (12/12/2026)

Levi, 12/12/2026: "faça um rebrand desse farol contratual. E dos contratos anuais eu tô vendo muito card à toa... muito
card, muita tabela". As duas telas entram no desenho de Cotações e Serviços: o `<main>` ganha `zel-fam` (a letra não
encolhe com o zoom; `zel-tela-farol`, `zel-tela-contratos`), a explicação vai para o "!" do título (`TELA_EXPLICA`, no
lugar da frase embaixo do título, do parágrafo solto e do cartão "Regras aplicadas"), e tudo o que era cartão de número
ou tabela virou a lista em linha `zel-lst` (uma grade por lista, linhas em `subgrid`, 32 px por linha, nada quebra de
linha; cada lista dá as colunas, `zel-lst--farol`, `--escopo`, `--os`, `--extras`, `--parcelas`, `--cob`).

**As bolinhas (28/12/2026).** O HEAD da zeladoria não gostou do Farol de 12/12 (o placar de números); aprovou num esboço
o desenho de hoje, com três decisões: as bolinhas recomeçam a cada ano de contrato, a roçagem contínua mostra a quantidade
que o contrato do cliente pede, e a poda química mostra só as feitas. As duas telas têm a mesma troca de visão
(`bolVistaHtml`, `ui.bolVista`), à direita dos Filtros, e as mesmas peças (`bol*` no clone):
- **Por quantidade:** uma bolinha por serviço contratado (cheia = feita), com "1 de 4, há 59 d" embaixo.
- **Por tempo do contrato:** os meses do contrato numa faixa, a parte verde é o que já passou, e a marca R, L ou P fica no dia
  de cada serviço; à direita, o que falta. No Farol os meses são 1 a 12 (cada usina tem a sua data); no contrato, o nome do mês.
- **O ano de contrato é a conta nova** (`analiseAnoContrato`, com o espelho em `nexus/zeladoria/contas_radar/_farol.py`): o ano
  corre da mobilização, de 12 em 12 meses (ou o prazo da regra do cliente), e só o serviço feito dentro dele conta. Antes a
  conta era dos últimos 6 ou 12 meses, e o filtro desse período saiu. A usina sem meta também tem o ano correndo.
- **Vermelho no Farol** = o ano fechou sem o serviço (`nao_feita_vencido`) ou o ano anterior fechou devendo (`faltou_antes`,
  com a linha "ano anterior: 0 de 1"). Usina no 2º ano com a dívida do 1º conta como "Vencida, não feita" só quando não fez
  nenhuma nos dois; quem fez parte aparece em "incompleta no ano anterior". Nos Contratos, vermelho é o contrato que acabou devendo.
- Medido em 28/12/2026 com o dado real: 196 usinas em operação (49 no 1º ano, 57 no 2º, 2 no 3º), 86 sem meta de contrato.
- **Farol Contratual.** Eram 16 cartões de número em seis faixas, dois cartões de barras, uma tabela de 15 colunas com
  três linhas por célula e dois cartões no pé (umas 17 telas de altura a 1440 px; agora 4, com o cliente sem regra fechado).
  - **O placar de números saiu em 28/12/2026.** Os recortes dele viraram dois filtros do painel: Situação
    (`flt-analise-situacao`) e Tempo sem fazer (`flt-analise-tempo`, 30, 60 e 90 dias por serviço).
  - **A lista** (`farolGruposDe`, `farolLinhaHtml`): um grupo por cliente (por Responsável O&M quando um cliente está
    filtrado), e o grupo diz a regra do contrato uma vez, com "24 de 73" usinas completas em cada serviço. O cliente sem
    regra cadastrada nasce fechado (a tela é o farol do contrato) e, com filtro ou busca, tudo abre; o que a pessoa abriu
    ou fechou fica (`ui.farolGrupos`). A ordem é a de sempre (o pior primeiro). O nome da usina vai inteiro, com as etiquetas
    da ronda e a linha menor embaixo dele.
  - **O que saiu da linha está na usina aberta** (`analiseDetalheHtml`): cidade, responsável, técnico, potência, área,
    mobilização, poda química e receitas, cada serviço registrado (o lançado à mão se edita e exclui ali), o Lançar
    serviço e a marca de responsabilidade do cliente. A coluna Prioridade saiu (a palavra da situação já diz).
- **Contratos Anuais.** Eram seis cartões para escolher o contrato, um cartão de cabeçalho, onze cartões de número e
  quatro tabelas uma embaixo da outra.
  - **Um cartão por contrato** (`contratoCartaoHtml`; desde 28/12/2026, no lugar das linhas): a barra do tempo, "mês 3 de
    12", as roçagens e lavagens feitas de quantas e os alertas (usina com roçagem contratada há 90 dias ou mais sem roçagem,
    ou Vegetação ou Sujidade em 4 ou 5 no serviço contratado). Clicar abre o contrato embaixo. Conta o serviço feito dentro
    da vigência (`servicosDoContrato`), e o clique na usina do escopo mostra um a um (`ctrEscopoDetalheHtml`).
  - **O contrato aberto** (`contratoCabHtml`): o nome, o "+ Usina no escopo" e o resto nos três pontos (Editar, Gerar ou
    Reaplicar plano no Financeiro, Relatório, Excluir); a ficha numa faixa sem moldura (Vigência, Valor global, Previsto
    até hoje, Pago, Regras), com os avisos de sempre ("renovar ou aditivo?" a 60 dias do fim, plano diferente do valor
    global).
  - **Uma seção por vez** (`ui.ctrSecao`, `contratoSecoesHtml`): Usinas do escopo, OS do contrato, Lavagens extras (só
    quando há) e Parcelas. No escopo, a pastilha de alerta só aparece quando o número não é zero, e a linha da usina
    tem o "+ OS" à vista e o resto nos três pontos (+ Lavagem extra, + Serviço já feito, Ver a ronda, Editar, Tirar do
    escopo; eram cinco botões por linha). O fundo vermelho da linha saiu: o "há N d" fica vermelho.
  - **Cobertura das usinas:** os cinco cartões de número viraram os filtros do alto (o mesmo `data-cob-kpi`, com o
    "Todas"), e o filtro de Status do painel saiu por isso.
- **No celular** a linha vira bloco, com o rótulo de cada dado (`data-rot`), e as três colunas de bolinhas ficam lado a
  lado, com o nome do serviço em cima. O "!" virou uma folha de baixo para cima em todas as telas da família: preso ao
  botão, saía da tela quando o título é comprido.
- **A altura da linha se mede sem multiplicar pelo zoom:** o `getBoundingClientRect` do clone já vem na medida da tela
  (o `zoom: 0.75` do `<html>` entra na conta). Multiplicar de novo deu os "24 px" que este guia dizia até 12/12; a
  letra, que vem do `getComputedStyle`, é a que se multiplica por 0,75.
- **Prova:** `tests/test_zeladoria_clone.py` (no node, com dado fictício: a linha do escopo com as ações nos três pontos, as seções, e a trava de que as
  duas telas não trazem `kpiTile`, `class="card` nem `<table`) e `tests/test_zeladoria_farol_bolinhas_28_12.py` (o ano de
  contrato e as bolinhas nas duas visões). Na cópia de prova com o dado real só lido
  (12/12/2026): a 1440 px, linhas de 32 px, letra de 10,5 a 16 px, sem rolar de lado e sem erro no console; a 375 px,
  sem rolar de lado; contraste de 5,0:1 para cima nos dois temas. Não foram clicados Editar, Excluir, + OS nem os
  lançamentos (mudariam o dado da cópia).

## O Financeiro em linha (12/12/2026)

Levi, 12/12/2026: "Agora rebranding da parte financeiro". O Financeiro entra no desenho de Cotações, Serviços, Farol e
Contratos: sem cartão de número, sem cartão de seção, linha fina, a explicação no "!" e uma seção por vez. As contas
não mudaram (`finMesInfo`, `financeiroPorMes`, `statusPagamento`): só o desenho. Medido a 1440 px com o dado real, a
altura das visões caiu de 12 a 30 mil px para 1 a 3 mil.
- **A letra de verdade na tela inteira:** o `<main>` ganha `zel-fam zel-tela-financeiro`, que ANULA o zoom de 75% do
  clone (`zoom: 1.3333`, com o `--k` de volta a 1). Por quê: as tabelas e os gráficos do Financeiro são em px fixo, e
  encolhidos o cabeçalho da tabela ia a 7,9 px na tela. Não se reescreveu cada tamanho com `--k`, como nas outras
  telas: o CSS `fx-*` é grande e veio do Radar. Efeito: cabe 25% menos coluna do que antes, por isso as larguras das
  tabelas foram medidas (abaixo). O menu dos três pontos usa o zoom que vale para o elemento (`zelZoomDe`: o do clone
  vezes o da tela), senão abria fora do lugar.
- **As abas em dois níveis** (`FIN_GRUPOS`, `finAbasHtml`): eram seis botões de nome comprido numa fila que quebrava.
  Agora Visão executiva, Terceirizados, Primarizados e Geral (só o HEAD); dentro de Terceirizados e de Primarizados,
  Mês a mês ou Pagamentos (o antigo "Acompanhamento de Pagamentos"). O `data-fin-sub-aba` e o `ui.finSubAba` são os de
  sempre (`executivo`, `mensal`, `acompanhamento`, `mensalEquipe`, `equipe`, `geral`); a aba do grupo leva à visão
  aberta dele, ou à 1ª.
- **A explicação de cada visão no "!"** (`TELA_EXPLICA['fin_' + a visão]`), no lugar da frase embaixo do título e do
  parágrafo solto de cada visão.
- **Os números em ficha, sem moldura** (`finNumHtml`, `zel-fin-kpi` dentro de `zel-fin-kpis`: o rótulo em cima, o
  valor grande, o detalhe embaixo, como a ficha do contrato; só o crítico, o alerta e a simulação colorem o valor):
  os cinco cartões da Visão executiva (`finKpisHtml`; o Simulado e o Previsto + simulado só aparecem com um cenário
  somado, eram dois cartões apagados), os do Mês a mês e os oito dos Pagamentos. Nas visões que ainda usam o `kpiTile`
  (Primarizados e Geral), o CSS da tela desenha o mesmo cartão como ficha. A 1ª versão era uma pastilha com o número
  colorido e o rótulo em maiúsculas, e o Levi achou a tela "feia e pouco profissional" (o acabamento, abaixo).
- **O acabamento** (Levi, 12/12/2026: "eu acho o design feio e pouco profissional... exceto mês e versus meta, o
  resto centralizado, vertical e também no cabeçalho"; e a Meta "com esse card sobrando na lateral esquerda, tá muito
  esquisito. Centraliza a meta também... só esse vs meta que deixa sem estar centralizado"):
  - **Tabela e lista centradas**, cabeçalho e célula, na horizontal e na vertical (três regras do bloco de CSS da
    tela). Ficam de fora só a 1ª coluna (à esquerda) e a que fecha a linha (`zel-fin-fim`, o "vs meta", e as ações), à
    direita. Coluna nova já nasce centrada; alinhamento escrito na célula (`style="text-align:right"`) vence a regra,
    não escreva.
  - **O que se edita na linha não tem caixa** (a meta do mês, o orçamento, o previsto da lista dos Meses): centrado,
    com um tracejado embaixo; a caixa só aparece no foco.
  - **Uma barra de controles** (`finBarraHtml`): o Tipo, o Período e a Simulação à esquerda, Exportar relatório e
    Explicar pro Financeiro à direita, os dois contornados (eram cinco fileiras em estilos diferentes, com um botão
    verde cheio). O seletor da simulação só ganha cor com um cenário escolhido.
  - **O aviso é uma linha com um ponto de cor** (`fx-aviso` dentro de `zel-fin-avisos`; vermelho o que trava, amarelo
    o que avisa), não a caixa cheia de lado a lado.
  - **As seções, o nível 2 e o "Ver por"** são texto com fundo discreto na escolhida: eram três fileiras de pastilha
    branca competindo.
  - **A faixa da meta** começa pela frase do mês (`data-fin-leitura`), com o orçamento que se edita ao lado do título;
    a legenda e os parágrafos foram para o "!" (`fin_executivo`). **No gráfico**, verde é só o que já foi pago, o
    lançado a pagar é cinza e a provisão, o amarelo riscado; os preenchimentos usam os tokens `*-cheio`, que valem nos
    dois temas.
  - **Pagamentos do mês e Composição:** a semana é uma linha (sem a tarja cheia), a ação do detalhe por fornecedor é
    um link (eram até seis botões empilhados), e a categoria da Composição tem a linha da cor dela em cima, sem caixa.
    Na provisão, o zero sai sem cor.
  - **O mês dos Primarizados e do Geral** é uma ficha com um fio em cima (`zel-fin-mes`: o mês, o valor, o detalhe),
    não a caixa com o rótulo em maiúsculas; só o valor que estourou o previsto ganha cor, e a classe diz o farol (o
    `rgb()` escrito no botão saiu). No gráfico dos Primarizados, o mês sem previsto tem a barra neutra: era vermelha
    em todo mês, porque sem previsto a conta do farol dá "acima".
- **Uma seção por vez** (`finSecoesHtml`, `finSecaoAtual`, a escolha em `ui.finSecoes[visão]`):
  - Visão executiva: Resumo (a faixa da meta, o gráfico e a tabela mês a mês), Composição, Pagamentos do mês (as
    semanas fecham e abrem, a de hoje aberta, com ‹ e › para trocar o mês), Provisões, Alterações e Simulação. O mês
    escolhido no gráfico ou na tabela vale em todas; o Tipo, o Período, a simulação somada e os filtros ficam em cima.
  - Terceirizados, Mês a mês: Meses (uma lista que junta os cartões do mês e a tabela da projeção: parcelas, a pagar,
    em aberto, o previsto que se edita na linha, contra o previsto e o farol; clicar no mês filtra as outras seções),
    Fornecedores e serviços, Retiradas (só quando há) e Parcelas.
- **A ação principal à vista, a rara nos três pontos:** na provisão, Definir fornecedor ou Lançar no financeiro, e
  Editar, Cancelar e Histórico no menu (eram até quatro botões empilhados, 71 px por linha); no cenário, Somar no
  gráfico e Promover, e Duplicar e Excluir no menu; na parcela e no gasto, Histórico, Duplicar e Excluir no menu.
- **O cenário nasce fechado** (`u.cenAberto`, `data-fin-cen-abrir`): uma linha por cenário; aberto, os itens e o
  formulário de incluir. Só o que está somado no gráfico nasce aberto. Eram 16 abertos, um embaixo do outro.
- **As tabelas longas de 30 em 30** (`finPagina`, `FIN_PAGINA`, a contagem em `ui.finPag`): as parcelas, os pagamentos
  e os gastos da equipe, com o Mostrar mais e o Mostrar tudo. Eram 318 parcelas e 569 gastos inteiros na tela.
- **A linha fina:** nos Pagamentos a célula é uma linha só (o texto inteiro no passar do mouse, dois cliques para
  editar, como sempre) e a linha tem 30 px (eram 50 a 627); nos gastos da equipe, 33 px (eram 63 a 81).
- **Um Filtros por visão:** a cidade e o estado, que valem para todas as parcelas, entram na barra de filtros da visão
  quando ela tem uma (Pagamentos e Parcelas); eram dois botões Filtros na mesma tela. A ordem da tabela dos Pagamentos
  saiu do painel (`FORA` do `filtros.js`: ordenar não é filtrar, e virava "Ordenar por: Filtros"). A Meta padrão não
  aparece nos Primarizados, onde nunca valeu.
- **Quem só vê o Financeiro** continua navegando: as seções, o Mostrar mais, o abrir do cenário e o Histórico estão
  no `FIN_NAV_SO_LEITURA`.
- **O que ficou como estava, só com a casca nova** (abas, letra, números em ficha, sem moldura, linha fina e 30 em 30):
  Primarizados (as duas visões), o Geral, a Composição e a tabela de Alterações. Redesenhar cada uma fica para quando
  o Levi pedir.
- **Prova:** `tests/test_zeladoria_clone.py` (no node, com dado fictício: as abas em dois níveis e quem vê cada uma, a
  ficha dos números com o simulado só quando há cenário, as seções, o 30 em 30, a trava do desenho e a do acabamento:
  as três regras de centrar, o "vs meta" à direita, a Meta sem caixa e nenhum `#hex` no CSS da tela). Na cópia de prova
  com o dado real só lido (12/12/2026): a 1440 px, nenhuma visão rola de lado, só a tabela dos Pagamentos rola dentro
  dela (14 colunas que se editam); as tabelas de parcelas, provisões e gastos cabem; linhas de 28 a 38 px; letra de
  10 px para cima; sem erro no console. A 375 px, nenhuma visão rola de lado (o seletor da simulação com nome comprido
  e as listas do Geral empurravam a página). No tema claro, o valor da provisão em texto passou ao amarelo do tema (o
  laranja do gráfico dava 2,6:1); depois do acabamento, o texto mais fraco dá 5,4:1 no claro e 5,7:1 no escuro. Não
  foram clicados Promover, Lançar, Editar, Excluir nem a edição das células (mudariam o dado da cópia).

## Os textos reservados do clone (19/11/2026)

O `clone/radar.html` não traz mais valor de contrato nem nome de cliente e de fornecedor: no lugar de cada um há uma
**ficha** (`Zlfornecedor01`, `zlcliente01`, `ZLVALOR03`, `ZLTRECHO01`), e o texto mora cifrado no banco do Nexus (livro
`nexus_textos_reservados`, área `zeladoria_radar`; regra e ferramenta em `nexus/dados/CLAUDE.md`, "Os textos
reservados"). Levi, 19/11/2026: "`radar.html`: o valor de contrato e as citações de clientes passam a vir do banco, por
uma rota que exige login".

- **A tela não mudou.** A rota `/t/zeladoria/app` (que exige login) lê o livro e devolve o texto no lugar de cada ficha
  (`_clone_restaurado`): a ajuda, os exemplos, as regras (a regex do fornecedor, o apelido de cliente) e o nome da forma
  de pagamento saem como sempre. Provado em 19/11: o clone restaurado pelo banco tem o mesmo sha256 do arquivo de antes.
- **A ficha vale onde o nome estava:** `temZlcliente01` é a variável, `'faturamento_zlcliente01'` é a coluna do banco
  (a página servida manda o nome de verdade), `/zlfornecedor05|zlfornecedor07/i` é a regra. Ao programar, use a ficha
  que já existe para o mesmo nome (`python -I ferramentas/textos_reservados.py listar --area zeladoria_radar --abrir`
  mostra, no seu terminal, o texto de cada uma).
- **Nome ou valor novo** (um fornecedor novo no exemplo de uma tela, um preço de contrato): não escreva no arquivo.
  Escolha uma ficha nova, publique o texto (`publicar`) e escreva a ficha. A trava
  `tests/test_zeladoria_reservados_19_11.py` acusa o valor em reais e o número de contrato no arquivo e, com o `.env`, o
  texto reservado que voltou.
- **Banco fora** antes da 1ª leitura: a página abre com as fichas à vista e o cabeçalho `X-Nexus-Textos-Reservados:
  faltam N`; a seguinte tenta de novo. Com uma leitura boa guardada, vale a última boa.
- **Ficou de fora, de propósito:** os nomes das usinas (estão em todo o Nexus) e os exemplos que não são dado (o diesel
  de R$ 2.000, a tolerância de R$ 1, os formatos de digitar valor).

## A OS pelo link do terceiro: OS em campo e Segurança das OS (06/12/2026)

Reunião "Zeladoria - Nexus" de 25/11/2026: a OS é o lugar de trabalho diário do terceiro, e um mural no Nexus troca o
SharePoint da Segurança. O link e as regras do dia moram no SSO (`nexus/sso/CLAUDE.md`, "A OS pelo link do terceiro");
aqui ficam as duas telas da Grid, do Nexus e não do clone (fora do `ABAS`; o laço das telas do `__init__` não as manda
ao clone), as duas do setor Zeladoria (`Tela.do_setor`); a Segurança ganha o mural pela marca em Base → Acessos (a torre
Segurança · HSEQ tem programador próprio e não muda).
- **Fornecedores → Serviços do App** (`os_campo.py`, `/t/zeladoria/os-campo`; até 09/12/2026 a tela "OS em campo" no
  menu; Levi: "mova a tabela à parte de Zeladoria > Fornecedores, adicione a aba serviços e contas do App de
  zeladoria"): a `Tela` tem `dentro_de="fornecedores"` (sem item no menu, Fornecedores acende), e as três abas
  (`_abas_fornecedores.html`: Cadastro, o clone; Serviços do App; Contas do App) aparecem só para quem abre os serviços
  (`ve_servicos_app`, o context processor do `__init__`); quem só tem o Fornecedores vê o cadastro sem abas. Os
  serviços de zeladoria (abaixo) e as OS abertas do Radar com número do Fracttal, numa tabela toda centrada: Serviço ou
  OS (o número em verde, sem borda, abre o cartão da OS numa gaveta: o link inteiro, o prazo e a remarcação, o Ver o
  serviço e o mural; `?card=<número>` abre direto, e o prazo recusado volta com o cartão aberto), Usina, Atividade,
  Fornecedor, Conta, Prazo para terminar e o link. No lugar dos números do alto, os filtros no painel do Histórico de OS
  (UFV, atividade, com ou sem conta, com ou sem telefone; a busca filtra as linhas na hora). Cada um com Copiar link e
  Mandar no WhatsApp (o telefone do `fornecedores` do Radar; a OS antiga casa a empresa pelo
  nome sem acento e sem caixa, a mesma regra do link do WhatsApp do Radar; o serviço, pelo `fornecedor_id`) e o prazo:
  início e fim, o da OS antiga preenchido pela data marcada no Fracttal ou pela data do Radar, o do serviço pelo que a
  zeladoria escolheu ao criar; o 1º prazo é o previsto, cada remarcação pede o motivo (evento `prazo`). **O prazo
  é a data até quando o terceiro tem para terminar** (o fim do período combinado), por isso a coluna se chama "Prazo para
  terminar" (Levi, 09/12/2026: "para que serve a coluna prazo? prazo de quê?"). A empresa sem conta ativa não entra no
  link.
- **Fornecedores → Contas do App** (`contas_terceiros.py`, `/t/zeladoria/os-campo/contas`, 07/12/2026; uma aba de
  Fornecedores desde 09/12/2026): uma linha por fornecedor do Radar, com OS aberta primeiro, nas colunas Empresa, Pessoa
  (o contato do Radar), Tipo (Terceirizado ou Primarizado, o `tipoFornecedor` do clone: sem tipo é Terceirizado), OS
  abertas, a situação (Ativa, Link enviado, Sem conta, Desativada) e o usuário; os filtros no painel (Tipo, Conta) no
  lugar dos números. Nos três pontos: o link de senha (aparece uma vez, com Copiar e WhatsApp; não vai para o endereço
  nem fica guardado), Desativar, Reativar e **Excluir a conta** (09/12/2026, para a conta de teste: pergunta antes,
  apaga a linha no SSO e a empresa volta a Sem conta; `contas.excluir`). A conta mora no SSO (`nexus/sso/CLAUDE.md`, "A
  conta da empresa").
- **A conta no card do Cadastro** (09/12/2026, Levi: "mostrar os que tem conta e os que não tem, como uma tag sendo
  possível criar a conta"): a rota `/app`, na aba de fornecedores e só para quem abre os Serviços do App, põe em
  `window.ZELADORIA.contas` a situação de cada fornecedor (`_contas_do_app`; o SSO fora do ar tira a etiqueta, nada
  quebra), e o `fornCard` do clone mostra a etiqueta (Com conta, Link enviado, Sem conta, Conta desativada) e, sem conta,
  o Criar conta, que gera o link de senha e abre a aba Contas do App com ele (formulário com `target="_top"`). No mesmo
  pedido, o nome do fornecedor, os botões, as etiquetas e os atalhos do pé do card ficaram centrados ("quero o nome do
  fornecedor e botões todos centralizados"; o texto do card segue à esquerda).
- **O serviço de zeladoria** (07/12/2026; Levi: "a zeladoria criaria um OS fora do fractal… ao ele finalizar, que
  viraria um OS… Com todo o histórico"):
  - **Novo serviço** (`servicos_tela.py`, o botão de OS em campo): usina do Radar, atividade (Roçagem, Limpeza de
    módulos, Poda química, Outro com descrição), empresa e o período combinado com o terceiro (até 180 dias, início até 7
    dias para trás). Um link fixo por serviço (`S<n>`): um só por usina, atividade e período que se cruza.
  - **O checklist** (07/12/2026, Levi: "O terceiro, pelo link"; `checklist_temas.py`): o Novo serviço escolhe o tema da
    Nova solicitação (os temas do OS Creator com checklist escrito), Automático pela atividade (o de "inspeção inicial"
    da atividade primeiro) ou Sem checklist; o "Outro" não tem. Os temas que não abrem recusam 503 com a frase, nunca
    criam calados. O terceiro responde pelo link (`nexus/sso/CLAUDE.md`, "O checklist da atividade").
  - **Revisar** (`/t/zeladoria/os-campo/servico/S<n>`): o terceiro finalizou (Aguardando revisão), e a página mostra os
    dias, o texto final dele, o checklist (inspeção inicial e fechamento, com as fotos pelo link assinado; no celular a
    linha vira bloco) e a aprovação; Devolver (com motivo, volta a Em campo) e Cancelar (com motivo).
  - **Aprovar = a OS no Fracttal** (`servico_os.py`, `/os/_nexus/servico/<S n>/padrao` e `/aprovar`, debaixo de `/os`
    porque o cookie do Fracttal só chega ali; Levi: "ela cria e já finaliza, com a data de início e fim"): criada já
    concluída, com o login do Fracttal de quem clica, o início e o fim reais (o 1º dia de APR e o último de RDO,
    editáveis), o responsável escolhido e a nota com o histórico (`servico_os.nota`; a nota só se escreve na criação, a
    OS concluída não se edita nem se cancela). O padrão (ativo, tarefa, classificações, subtarefas) vem da OS do Radar da
    mesma usina, a mesma atividade primeiro e a mais nova, cujo tipo de tarefa no Fracttal é "Zeladoria" ("O padrão
    preenchido leva em consideração as OSs com o tipo de tarefa 'Zeladoria'"). A reserva de 10 min impede a 2ª OS no
    clique duplo; o erro registra `os_erro` e libera a nova tentativa; o Fracttal que criou e o Nexus que não gravou
    respondem "não repita".
    Com checklist, as subtarefas da OS são os itens do tema já respondidos (o valor do Fracttal: Sim/Não/N/A e
    Aprovado/Alerta/Falhou pelo número da lista; `checklist.para_o_fracttal`), no lugar das do padrão. **Com foto, a OS
    nasce Em Verificação** (as datas e as respostas já vão), cada foto vai à SUBTAREFA da pergunta dela (Levi,
    07/12/2026: "se o anexo representar alguma pergunta específica, a gente deixa na subtarefa"), com o item no nome
    (`checklist.nome_na_os`; `POST /os/_nexus/servico/<S n>/fotos`, 3 por pedido, que a página repete), e depois da
    última a OS é concluída (pela trava do OS Creator, `concluir_os_checado`, desde 07/12/2026: a OS do serviço já nasce
    com o início e o fim do terceiro e passa; a que perdesse o registro não fecharia) e o status relido. Por quê: a OS concluída recusa foto na subtarefa ("ERROR WO FINISHED BY
    OTHER USER", a OS 21643), e a Em Verificação aceita e conclui com as respostas, o anexo e as datas do trabalho (a
    sonda da OS 21651). A OS já concluída (o serviço aprovado antes, ou concluída à mão) leva a foto aos anexos da OS.
    **A foto conferida sai do disco do Nexus** (Levi: "para a gente não ter o mesmo arquivo duas vezes"): só depois de
    lida de volta no Fracttal (`apagada`; a Revisão mostra "Na subtarefa da OS" no lugar da miniatura); a que não
    apareceu fica no disco, e a tela diz. A que já está lá com o mesmo nome só é marcada (o 2º clique não repete); a que
    não está no disco fica `perdida`, com o motivo na Revisão. O Fracttal que cai no meio guarda as que foram, e a
    Revisão diz que a OS está Em Verificação e oferece "Levar as fotos e concluir a OS (N)".
- **Segurança das OS** (`seguranca_os.py`): uma linha por OS aberta, os dias do período (verde APR e RDO, amarelo
  incompleto, azul justificado, vermelho dia útil sem nada, cinza fim de semana ou feriado, tracejado antes do início
  ou antes do link existir: o `osg.COBRA_DESDE`, 07/12/2026, porque a prova no Radar real deu 96 das 131 OS vermelhas
  por dias sem link; se a subida atrasar, mude a data; hoje sem nada é "Hoje", neutro, porque a conta não cobra o dia
  aberto), o resumo em três colunas centradas (Completos, Sem nada, Prazo; a frase no passar do mouse), os filtros no
  painel do Histórico (seção "O visual": `filtros.js` acha o formulário `data-zf-app`, e a busca filtra as linhas na
  hora; fornecedor, usina, serviço, só com dia sem nada; o serviço de zeladoria aparece como "Serviço N", sem o Levar à
  nota, que é da OS antiga; o Radar escreve a mesma empresa de vários jeitos, "Empresa X",
  "EMPRESA X", "EMPRESAX", e o filtro junta sem acento, caixa nem espaço) e o detalhe do dia numa gaveta (`?parcial=1`;
  sem JavaScript, a página do dia) com as fotos pelo link assinado do SSO e a hora de recebida em Brasília. As exceções:
  **Liberar a APR** de um dia anterior (até 7 dias, no detalhe do dia;
  o link aceita aquele dia uma vez, e o dia fica marcado "APR liberada pela Grid").
- **O período do mural** (Levi, 07/12/2026: "tem que ser filtrável esses dias"; `seguranca_os.periodo`): um filtro do
  painel, Últimos 7, 14 (o padrão, sem dizer) ou 30 dias, Este mês, Mês passado ou Datas escolhidas (De e Até). O "até"
  não passa de hoje, de e até trocados se desviram, e as datas cabem em 92 dias contados do "até"; o que não se entende
  vira os 14 dias. O "Com dia sem nada" do alto, o "Só com dia sem nada" e a marca "sem integração" olham o período; o
  resumo da linha (Completos, Sem nada) conta a OS inteira. No navegador (`seguranca_os.js`), escolher um período pronto
  limpa as datas e pôr uma data vira "Datas escolhidas" (o painel escreve campo a campo no mesmo instante: decide-se com
  tudo o que mudou junto).
- **O visual das duas telas** (Levi, 06/12/2026: "direto, porém explicativo", "colunas centralizadas", "deixa
  responsivo"; a revisão de design mediu cada largura):
  - As ações da linha do mural (Levar à nota, o prazo) ficam nos três pontos que aparecem ao passar o mouse (o modelo
    dos Extintores); o menu é fixo na janela porque a tabela pode rolar. O Liberar CPF saiu em 07/12/2026 com a conta da
    empresa.
  - Os números do alto são uma faixa curta (`zo-numeros`): o número e o nome numa pastilha, o detalhe no passar do mouse
    ("Esses KPIs ... são ridiculamente grandes"). Não é o `gc-numeros` das outras telas.
  - Tabela ou cartões pelo espaço da tabela, não pela janela (`@container zm-mural`, o menu lateral recolhe): de 900 px
    para cima a tabela cabe sem rolar (medido a 1198, 1280, 1440 e 1920 px de janela); abaixo, a linha vira cartão, dois
    por linha no tablet e um no celular. As larguras mínimas (OS 166, dia 36, resumo e três pontos) somam 900: coluna nova
    na tabela pede rever a conta. Com mais de 14 dias a tabela é `zm-t--longo`: o cabeçalho só com o dia, o dia com 30 px,
    e a conta de 31 dias dá 1326, então o cartão vem abaixo de 1330 px (o bloco do cartão é copiado com `.zm-t--longo`:
    mudou um, mude o outro); acima de 31 dias a tabela rola de lado, com a coluna da OS presa.
- **Sem integração** (a revisão final de 06/12/2026): quem mandou ou assinou a APR, ou fez o EPI, sem a integração de
  segurança aprovada no SSO não trava o envio (o passe é do CPF de quem entrou; os outros nomes são digitados), mas
  aparece em vermelho no detalhe do dia, e a OS ganha a marca "N sem integração" ao lado do número (no período). O nome casa com o da integração
  sem acento nem caixa, com partes a menos e sem as ligações (de, da, dos), nunca por um nome só (`osg.tem_integracao`).
- **Levar à nota** (`osg_nota.py`, `POST /os/_nexus/osg/nota`, debaixo de `/os` porque o cookie do Fracttal só chega
  ali): os dias fechados (verde ou azul) que ainda não foram, em ordem, no fim da nota da OS, com o login do Fracttal de
  quem clica (o `_acrescentar_na_nota` do comentário da Engenharia); um evento `nota` por dia, e o 2º clique não repete.
  Fora de `/t/` o portão por setor deixa passar: a rota confere sozinha quem tem o mural. Nota que não pode mudar (OS
  concluída no Fracttal): 409 com o motivo, nada marcado. A sessão do Fracttal cassada segue a ponte (`ponte.py`): apaga
  o cookie `os_sessao` e, quando o login do Nexus veio do Fracttal, encerra a sessão junto; sem isso, o login do
  Fracttal via o cookie velho, voltava ao mural e o clique pedia o login de novo (o laço).
- **Tudo grava pelo gravador do SSO** (livro `nexus_sso_osg`): onde o SSO não grava ou está carregando, as telas mostram
  as OS e dizem por que o prazo, o mural ou a liberação esperam.
- **Prova:** `python -m pytest tests/test_zeladoria_os_campo.py tests/test_zeladoria_seguranca_os.py tests/test_osg_nota.py tests/test_zeladoria_contas_terceiros.py tests/test_zeladoria_servicos.py tests/test_sso_servicos.py
  tests/test_zeladoria_servico_checklist.py tests/test_sso_servico_checklist.py tests/test_sso_checklist.py -q`
  (o `test_zeladoria_servicos.py` cria a OS num Fracttal falso: uma vez só, o ativo fora do catálogo e a nova tentativa,
  sem sessão 401, de outro site 403). **Provado no Fracttal de verdade em 07/12/2026** (OS 21561 do TESTE - PA, ativo
  `TESTE100-CHSC1`; cópia local com cofre e Radar falsos, login do Fracttal do Levi), lendo de volta: nasceu Concluída,
  tipo Zeladoria, evento 01/12 07:00 e fim 05/12 17:00, 2 de 2 subtarefas feitas, o responsável escolhido e a nota com
  o histórico (o dia justificado, o fim pelo terceiro, quem aprovou); o 2º Aprovar deu 409. O código do LOCAL (o
  `THPN-TESTE100` da usina) não está no catálogo de ativos: o Aprovar recusa com a frase "não está no catálogo", nada vai
  ao Fracttal e a nova tentativa com um ativo criou a OS (o padrão traz o ativo da OS de zeladoria da usina).
  **O checklist provado no Fracttal de verdade em 07/12/2026** (TESTE - PA; as OS ficam lá, concluídas), lendo de
  volta. OS 21653, o caminho de hoje: nasceu Em Verificação, as 9 subtarefas com o tipo e a resposta (Sim/Não "1",
  número "0", verificação "3", lista "Rompida" pelo texto, a pendência vazia aceita), as 4 fotos nas subtarefas (2, 1 e
  1, abrindo como JPEG), concluída depois da última, 9 de 9 feitas, o trabalho de 01/12 07:00 por 106 h, e as 4 fora do
  disco do Nexus. A data de conclusão da OS é a do Aprovar. Antes: a 21643, concluída na criação, recusou a foto na
  subtarefa (as fotos foram aos anexos da OS, mais um `prova-a.jpg` solto), e a sonda 21651 mostrou o caminho.
  De ponta a ponta (06/12/2026), na cópia de prova com o Radar real só lido, `NEXUS_SSO_GRAVA=1` e `NEXUS_DADOS` de
  rascunho (antes da conta da empresa): CPF fictício liberado pelo mural, o link a 375 px (APR com assinatura, EPI, RDO com foto), o mural e a
  gaveta no computador e nos dois temas, o prazo, e o Levar à nota sem sessão do Fracttal (401 com o caminho do login).
  **Levar à nota provado no Fracttal de verdade em 07/12/2026** (OS 21613 do TESTE - PA, aberta para a prova e cancelada
  depois; a OS do Radar falso ligada a ela): foram o 01/12 (APR e RDO) e o 03/12 (justificado), o 02/12 (só APR) ficou,
  a nota de abertura se manteve e o 2º clique levou 0. A leitura da OS pelo nº é REST, sem credencial no PC: na cópia
  ela foi trocada pela leitura com a sessão de quem entrou. Essa leitura recusada (a cota da empresa) dava erro 500; hoje
  é 502 com a frase "Tente de novo" e nada gravado.

## Como entregar (quem programa a Zeladoria)

O HEAD da zeladoria (quem criou o Radar) programa a Zeladoria no Nexus desde 11/11/2026, com o papel **admin** no
GitHub, por decisão do Levi ("Direto na main"): sobe direto na `main`, sem pull request, e a `main` vai para produção
sozinha em ~2 min, com o servidor reiniciando. O passo a passo no Windows (instalar, baixar, rodar a cópia de prova,
subir, desfazer) está em `GUIA_GITHUB.md`, nesta pasta. **O que ele faz sozinho e a linha que não cruza** (21/12/2026,
Levi: autonomia, sem pedir a cada mudança): `AUTONOMIA.md`, nesta pasta. Antes de subir:
1. Leia este `CLAUDE.md` e o `CLAUDE.md` da raiz (as regras do Nexus inteiro).
2. `python -m pytest tests/test_zeladoria_*.py -q` passando (com o `.env`, para a trava de nomes rodar junto), e a tela
   conferida no navegador, no computador e a 375 px.
3. O repositório é público: nada de nome de colega, e-mail, dado de cliente ou segredo em arquivo versionado (cite pelo
   papel: "o HEAD", "o supervisor da equipe"); cor só por token; sem emoji; tudo em pt-BR.
   Nome de cliente, de fornecedor e valor de contrato entram como ficha, com o texto no banco (a seção acima).
4. O clone (`clone/radar.html`) agora se edita direto. O dado mora no banco do Nexus (os três livros `nexus_zeladoria_*`,
   pelo gravador): nada de Supabase, planilha ou JSON como banco. **Tabela nova** entra na tupla do livro e em
   `tabelas.TABELAS_NOVAS` (chave e colunas): nasce vazia ao ler e a 1ª gravação a cria no banco; o catálogo a conhece
   pelo mapa de `tabelas.py` (prova: `test_tabela_nova_nasce_vazia_grava_e_volta_sem_mexer_no_banco`). Antes de
   21/12/2026, a tabela no mapa sem a aba no banco derrubava a leitura inteira ("a cópia está incompleta"). **Coluna nova** numa tabela que já existe entra em
   `tabelas.COLUNAS_NOVAS` (nome e tipo do Postgres, sempre no fim): a leitura a põe nos tipos e a 1ª gravação do livro
   a escreve na `atualizacao`; sem isso o gravador recusa ("a coluna não existe"). Não precisa de acesso ao banco: sobe
   o Python primeiro, e o `radar.html` que usa a coluna depois. Texto vai cifrado; número e data, em claro (o
   `coluna_cifrada`). Caso: em 21/12/2026, o `valor_pago_parcial` (numeric) e o `novo_prazo_financeiro` (date) do
   `financeiro_parcelas`, o pagamento parcial e o prazo renegociado, que não entram na Situação (ela segue pela
   `data_previsto_pagamento`). Prova: `test_as_colunas_novas_das_parcelas_gravam_e_voltam`.

## O cliente pelo Registro mestre (14/12/2026; `nexus/zeladoria/clientes_mestre.py`)

**O caso.** A base que veio do Radar tinha a nomenclatura dela: as usinas com o cliente como o Registro mestre escreve,
e as tabelas do contrato e do financeiro com outro nome para o mesmo cliente. Medido em 14/12/2026 no banco: em
`zeladoria_contratual` e `zeladoria_contratual_docs`, 8 dos 16 clientes fora da grafia do cadastro (3 só na caixa e no
acento; 5 com palavras a mais: o "Energia" no fim, a razão social depois de uma barra, a associação entre parênteses), e
um cliente em três grafias no `financeiro_parcelas` e no `fin_cenario_item`. O Comando › Contratos cruza por nome
(`comando.gerencial.chave_cliente`) e não achava as linhas dos 5: a meta de roçagem e de lavagem do contrato saía vazia
na aba Indicadores, sem aviso, e a aba Pontos os listava como "cliente do Radar sem contrato". O Levi: "Sempre adapte de
acordo com o registro mestre do Nexus [...] O Nexus é superior a tudo [...] adaptar de uma vez por todas".

**A regra: o cliente de toda tabela da Zeladoria é o nome do Registro mestre** (`cadastro_nexus · clientes`). Quem
garante é uma volta do servidor (`gravacao._ligar_clientes`: 90 s depois de subir e de hora em hora, só onde a gravação
está ligada), que lê os clientes do banco e reescreve a coluna `cliente` pelo resolvedor do cadastro
(`nexus/cadastro/clientes_nomes.py`; a regra dele está em `nexus/cadastro/CLAUDE.md`):
- só a coluna `cliente` muda, em toda tabela que a tem (hoje `usinas`, `zeladoria_contratual`,
  `zeladoria_contratual_docs`, `financeiro_parcelas`, `fin_cenario_item`, `regras_cliente_zeladoria`); o histórico
  (`tabelas.HISTORICO`) não é reescrito;
- o nome que não é de cliente do cadastro fica como está (o "Vários" do financeiro; o nome que cita dois clientes) e sai
  no log do servidor, para alguém acertar;
- cada troca deixa uma linha no registro (`log`, ação `cliente-do-registro-mestre`): a tabela, o nome de antes, o de
  depois e quantas linhas;
- a linha que alguém salvar com outro nome (digitada, ou a página aberta antes da troca) é acertada na volta seguinte;
- cadastro não lido (banco fora) = a volta não faz nada;
- **cliente novo entra primeiro no Registro mestre** (Base → Clientes): o nome que começa com o de um cliente que já
  existe é lido como esse cliente (o registro guarda o nome de antes, para desfazer).
A tabela de apelidos de cliente do clone (`CLIENTE_ALIAS`) ficou: com os nomes iguais ela não tem mais o que traduzir.

**Como provar.** `tests/test_zeladoria_clientes_mestre.py` (o gravador de verdade, nomes fictícios: a troca, o rastro, a
2ª volta sem gravar, o que fica, o histórico intocado, o cadastro vazio) e `tests/test_cadastro_clientes_nomes.py`. O
ensaio com o dado real, sem gravar (14/12/2026, `clientes_mestre.trocas` sobre o banco): 82 linhas em 4 tabelas (42 no
contratual, 25 nos documentos, 15 no financeiro), 62 linhas de "Vários" ficam; os 5 clientes sem ligação no Comando ›
Contratos passam a ligar (de 0 para 6, 1, 7, 2 e 1 linhas) e a 2ª volta não troca nada. **No ar**, depois de subir: a
aba Pontos dos Contratos deixa de listar cliente do Radar sem contrato, e o registro da Zeladoria mostra as trocas.

## A usina pelo Registro mestre (24/12/2026; `nexus/zeladoria/usinas_mestre.py`)

**O caso.** O Radar tem código próprio para cada usina (`USN-131`), que não é o `usina_id` do Registro mestre: quem cruzava a
zeladoria com o resto do Nexus pela usina não achava nenhuma. A volta de hora em hora (`gravacao.uma_volta_das_usinas`,
depois da do cliente, só onde a gravação está ligada) grava o ID do Registro mestre na coluna nova **`usina_mestre_id`** das
usinas e das tabelas que citam UMA usina (`usinas_mestre.LIGACOES`). O código antigo não muda e o app segue lendo por ele.
- **Para cruzar com outro setor, use `usina_mestre_id`**, nunca o `usina_id` daqui.
- **Como casa:** o mesmo código; o nome escrito igual no mesmo cliente; o motor do cadastro. Código e nome que discordam =
  sem par. O nome igual em outro cliente só casa com o código junto, inteiro ou sem a sigla do cliente ("CGU100" e
  "THPN-CGU100"). Quem ficou sem par se liga acertando o código no Registro mestre.
- **O cliente da usina também é o do Registro mestre** (25/12/2026; o Levi, sobre as 9 usinas que em dezembro foram para a
  CGC: "Vale CGC"). A volta troca o `cliente` da usina ligada, guarda o de antes em `cliente_anterior` e deixa uma linha no
  `log`. A cotação, o período e o Fracttal seguem escrevendo com o cliente antigo ("Cliente - Usina - UF"): por isso a usina se
  acha pelos DOIS nomes, aqui (`_Textos`) e no app (`usinaEDoCliente`, `usinaCompativelCliente`); comparar só com `u.cliente`
  solta a cotação e a ronda da usina que mudou. A troca é no Registro mestre.
- **A aba Usinas saiu** (25/12/2026; o Levi: "é uma informação repetida no final das contas"). A cópia estava velha: status
  diferente em 46 de 258 (24 em operação que o Farol não contava), o supervisor da estrutura anterior a outubro em 224. A
  TABELA `usinas` fica (cotação, OS, rota e financeiro leem dela) e quem a preenche é a mesma volta, com
  `nexus/zeladoria/usinas_ficha.py`: dados, contatos, receita, mapa e pessoas. **Usina nova, nome, status, supervisor e técnico
  se acertam em Base › Registro mestre** e chegam aqui em até uma hora.
  - O campo vazio no Registro mestre não apaga o daqui, menos pessoa e contato (vazio = não há técnico hoje).
  - O nome que mudou guarda o de antes em `nome_anterior`, e o app acha a usina pelos dois (`usinaPeloNomeAnterior`).
  - A usina que só o Registro mestre tem nasce aqui com a próxima `USN-000`; se há uma daqui sem par e de mesmo nome, não se
    cria a cópia (sai no log como sem par). A que sai de lá não é apagada aqui.
  - "Responsabilidade do cliente" continua só daqui, marcada no Farol Contratual, onde também se vê a ficha de cada usina. O
    endereço antigo `/t/zeladoria/usinas` leva ao Farol, e as usinas excluídas não aparecem mais na Lixeira.
- **A meta do Farol Contratual vem da regra do cliente** (`regras_cliente_zeladoria`, `zeladoria_contratual`): a usina que muda
  de dono segue com a regra do cliente de antes (`cliente_anterior`) enquanto o novo não tiver linha própria, que vence (Levi,
  25/12/2026: a meta do cliente novo é a mesma do antigo). A usina que já nasce num cliente sem linha fica sem meta.
- **As tabelas só com texto** ("USINA - CLIENTE") ligam quando ele diz uma usina e uma só: a parcela de várias usinas
  ("A + B") fica vazia de propósito, e o `cronograma_alteracoes` (histórico) não é reescrito, liga pela usina.
- A linha que trocou de usina ganha o ID certo na volta seguinte (até uma hora).
- A conferência diária das ligações (`nexus/dados/conferencia.py`) confere essa coluna, e só ela, nas tabelas daqui.

**Como provar.** `tests/test_zeladoria_usinas_mestre.py`. O ensaio com o dado real, sem gravar (24/12/2026, `usinas_mestre.ligar`
sobre o banco; refeito em 25/12 com a ficha): 258 usinas ativas e as 6 que só o Registro mestre tinha, as 264 ligadas, nenhum
ID repetido, e a 2ª volta não troca nada. Todas as OS, contratos, serviços e rotas ligam; cotações 166 de 177, parcelas 266 de
418 (as outras não têm usina ou têm várias), criticidade 77 de 144 (o resto está escrito como no Fracttal, com o "1" que a
usina daqui não leva). **No ar**: o log diz "as usinas pelo Registro mestre: N linhas", e o registro da Zeladoria (`log`) tem as
trocas de cliente e de nome, as usinas novas e a conta do que mudou.

## As contas do Radar no servidor (26/12/2026; `nexus/zeladoria/contas_radar`)

O Início do setor Zeladoria (`nexus/inicio/zeladoria.py`; a seção dele está em `nexus/inicio/CLAUDE.md`) mostra números
das telas do clone, e as regras do clone rodam no navegador. Para o servidor dizer o mesmo número, o pacote
`nexus/zeladoria/contas_radar` é a CÓPIA em Python das funções do clone que o Início usa: mesmo nome de função, mesmos
campos (os do `state` do clone, em camelCase), mesmo resultado. **O clone é o dono; o pacote é a cópia.**

- `estado.py`: `montar(rf)` faz o que o `carregarEstado` do clone faz com as linhas das views `rf_*` (só as 20 tabelas
  que as contas usam, `VIEWS`), copiando a fundo (as contas escrevem dentro de `etapas`, como no clone, e a linha que
  chega é a do estado vivo do gravador).
- `js.py`: o que o JavaScript faz diferente do Python e muda resultado (`Number`, `new Date`, `Math.round`, o NaN, a
  data que não é data, que QUEBRA como no clone).
- `_cadastro.py`, `_usinas.py`, `_servicos.py`, `_farol.py`: as funções, juntas na classe `Radar(state, hoje, apelidos)`.
  O `hoje` é o do clone, a data em UTC (`agora_do_clone`).
- Os apelidos de cliente (a ficha `ZLTRECHO01`) entram por parâmetro: vêm do banco pelos textos reservados, nunca de um
  arquivo versionado.
- Não foi copiado: o motor do mês do Financeiro (`finMesInfo`), a Lixeira, a cobertura de usinas e o "vence em breve"
  dos documentos.

**Mexeu numa função do clone que o pacote copia? Leve a mesma mudança à função de mesmo nome no pacote, no mesmo
trabalho.** Duas guardas seguram isso:

1. **As marcas** (`contas_radar/espelho.py`, `MARCAS`): a impressão digital do texto de cada função e de cada tabela
   copiada (176 em 26/12/2026). `tests/test_zeladoria_contas_radar_26_12.py` falha dizendo QUAL mudou no clone. Depois
   de levar a mudança e de o teste cruzado passar, refaça as marcas: `python -m nexus.zeladoria.contas_radar.espelho`
   (imprime o `MARCAS` novo para colar). Refazer a marca sem levar a mudança é o que a guarda existe para impedir.
2. **O teste cruzado**: o clone INTEIRO roda no node (`tests/zeladoria_radar_node.js`) e o pacote, sobre as mesmas
   tabelas de mentira (`tests/zeladoria_radar_extrato.rf_de_mentira`, por semente), e tudo se compara valor a valor
   (`diferencas`). Sem node na máquina o teste pula. No dia em que nasceu ele achou a lista padrão de tipos de
   documento copiada com 16 dos 26 tipos (o colaborador saía "Aguardando Conferência" onde a tela diz "Não Liberado");
   com os dados reais o erro não aparecia, porque a tabela de tipos do banco é a que vale.

Com os dados reais de 26/12/2026 (no rascunho, fora do repositório: o dado é reservado) a comparação deu 0 diferença em
16,5 mil valores, em 5 datas. Um limite do clone que os dados de mentira mostraram: a usina em operação com meta de
contrato e a data de mobilização que não é data ("N/A") quebra o Farol Contratual (`analiseAddMeses`); o pacote quebra
igual, e o Início diz "sem leitura agora" nessa parte.

`os_campo.em_andamento_sem_link(abas, hoje)` é a lista dos serviços do App de Serviços › Em andamento sem os dois links
da tela; `em_andamento` (a da rota `/t/zeladoria/api/servicos-app`) é ela com os links. O Início usa a primeira, fora
de um pedido.

## O que falta

- **O fornecedor da OS fora do cadastro** (16/12/2026): a OS antiga casa com a conta da empresa pelo nome sem acento,
  caixa nem espaço (`conta_da_empresa`). A volta do servidor `nexus/zeladoria/fornecedores_das_os.py` (na mesma
  hora da do cliente, `gravacao._ligar_clientes`) troca o texto da OS pelo nome do cadastro quando um só fornecedor
  casa por um nome conter o outro (pedaço de 5 letras ou mais), com uma linha no `log`. No ensaio com o dado real,
  33 das 131 OS em campo (o "SOLAR" a menos, a razão antiga entre parênteses, o MEI só com o primeiro nome). Ficam
  21, das equipes próprias escritas de vários jeitos e do "TERCEIRO": as equipes próprias não usam o link. Falta:
  90 das 131 sem telefone (só tira o botão do WhatsApp; o link se copia) e nenhuma empresa com conta ainda.
- **A usina do SSO pelo Registro mestre:** na integração, na APR, na vistoria e no diário o terceiro digita a usina, e ela vai
  cifrada: escolher de uma lista do Registro mestre e gravar o ID. As rondas (`fracttal_rondas`) já têm a usina por ID no
  `nexus_fatos · fato_ronda`.
- **O endereço antigo:** `zeladoria.gridco.com.br` ainda serve o Radar, que não entra mais. Quem cuida da hospedagem dele
  (o HEAD da zeladoria) troca a página por um redirecionamento para `app.gridco.com.br/t/zeladoria/visao-geral`.
- **Pessoa nova do time:** o administrador põe o setor Zeladoria em Base → Acessos, e ela entra direto, sem a aprovação
  do HEAD (17/12/2026).
