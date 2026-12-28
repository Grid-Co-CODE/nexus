# CLAUDE.md — Performance (regra da torre, sem Flask)

## Porta única (09/10/2026): as telas da plataforma numa moldura do Nexus

Levi: "a partir de segunda quero o Nexus como link principal; o Nexus será o centro de tudo, precisamos trazer o tempo
real de performance painel para o Nexus". Desenho "uma porta, dois motores"
(`docs/superpowers/specs/2026-10-09-performance-no-nexus-design.md`): o Nexus é a porta (menu, login, endereço); a
Plataforma de Performance (repositório PerformancePainel) continua o motor e desenha as próprias telas, com leitura e
gravação, dentro de uma moldura (iframe) do Nexus. Nada da plataforma passa pelo processo do Nexus (a ponte passava): o
navegador fala com cada sistema.

- **O mapa** (`porta.py`, `MAPA`): as 13 telas (assinatura `47413fefea0b3c63`, desde 16/12/2026, com a Análise de inversores), `torre · tela -> caminho na plataforma`. Fonte única: o Nexus é o dono;
  a plataforma tem a cópia em `plataforma/porta_nexus.py`. Os dois comparam o mesmo texto canônico
  (`texto_canonico_do_mapa`; `tests/test_porta_mapa.py` aqui e o teste da porta lá): mudou um, muda o outro e o texto dos
  dois testes. Com `PLATAFORMA_REPO=<clone do PerformancePainel>` o teste daqui abre o módulo de lá e compara o mapa, a
  regra do destino e o passe de verdade. O mesmo mapa dá o destino que o passe aceita (`destino_permitido`, a MESMA regra
  da plataforma: só caminho local do mapa, sem aspas, espaço, controle, barra invertida nem fragmento; nada de
  redirecionamento aberto), o `?p=` que o Nexus aceita e o item do menu que acende.

  | torre · tela | plataforma |
  |---|---|
  | performance · `sala-de-controle` (16/11/2026) | `/painel/sala-de-controle` |
  | performance · `analise-das-usinas` (25/11/2026) | `/painel/analise-das-usinas` |
  | performance · `gerencial` | `/gerencial` |
  | relatorios · `relatorio`, `relatorio-semanal` e `potencia-ativa` (pela Central de emissão, 13/10/2026) | `/relatorio`, `/relatorio/semanal` e `/relatorio/potencia-ativa` |
  | performance · `monitor-ronda` (o item "Rondas de Trackers") | `/ronda/monitor` |
  | performance · `comentarios` (03/11/2026) | `/painel/comentarios`: todos os comentários das usinas, com busca e filtro de usina, autor e período, responder e apagar dali |
  | cos · `acompanhamento` | `/cos` |
  | base · `chaves-fontes` (só admin) | `/tokens` |
  | base · `fontes-tempo-real` (só admin, 11/10/2026) | `/admin/tempo-real`: quais usinas de cada fonte entram no tempo real |
  | base · `de-para-equipamentos` (só admin, 11/10/2026) | `/admin/de-para`: como cada usina de cada fonte se liga ao cadastro, e o editor (ponte pelo id, nome de cada inversor) |

  Os ids que já existiam no menu não mudaram (viraram endereço). Clima e risco (hoje na Usinas 360°) e as ETMs são do Nexus e ficam fora.
  **As telas antigas saíram em 03/12/2026** (Levi: "Tempo real virou sala de controle [...] Painel NOC, diagnóstico e
  disponibilidade virou análise das usinas. E strings e trackers também foi para a sala de controle [...] E o gêmeo
  digital também"): `tempo-real`, `strings-trackers` e `gemeo` vão para a Sala de controle; `noc`, `diagnostico` e
  `disponibilidade`, para a Análise das usinas. Saíram do mapa (dos dois lados), do menu e de Base → Acessos; o endereço
  antigo `/t/performance/<id>` responde 308 para a tela nova (`telas_que_mudaram` na torre: uma rota fixa por endereço,
  porque o placeholder `/<tela_id>` vencia um `<any(...)>` e dava 404) e a marca antiga do setor vale para a nova
  (`setor_telas.RENOMEADAS`). Com elas saíram o seletor de usina do Diagnóstico, o modo TV do Painel NOC e a reserva do
  Tempo real pela ponte de 04/10 (ver abaixo). Hoje nenhuma tela do mapa tem `<x>` no caminho (`porta.concreto` e a regra
  do ponto codificado ficam, provadas com uma tela de mentira em `tests/test_porta_mapa.py`). A Sala segue abrindo
  `/painel/falhas` por dentro: a sessão da plataforma não se limita ao mapa, só a entrada do passe.
  **Abas numa tela de moldura (14/10/2026):** `registrar_molduras(..., abas={tela: {"primeira", "outras"}})` põe a tela da
  plataforma como 1ª aba e páginas do Nexus ao lado (`?aba=<id>`), com as mesmas abas no topo (`gc-subabas`). Hoje só as
  Chaves das fontes: "Fontes da Performance" (o /tokens) e "Nexus" (as Chaves do Nexus, `nexus/auth/chaves.py`).
  Em 13/10/2026 o Criador de relatório e o Relatório semanal foram para a torre Relatórios (Levi: "vai para a central de
  emissão no Nexus > Relatórios [...] Sai da parte de Performance!"), com o relatório novo Potência Ativa dos Inversores:
  abrem por dentro da Central de emissão (`Tela.dentro_de`, sem item próprio no menu; a Central acende, no servidor e no
  `porta.js` pelo campo `menu` da tabela), filtrados pelo setor como toda tela. `/t/performance/relatorio` e
  `/t/performance/relatorio-semanal` levam aos endereços novos, e a marca de setor antiga vale para o relatório novo
  (`setor_telas.RENOMEADAS`). Regra da Central em `nexus/torres/relatorios/__init__.py`.
  Em 11/10/2026 o Histórico da plataforma saiu do mapa, dos dois lados, com a rota e o template na plataforma (Levi:
  "Pode matar a seção histórico da plataforma!"); o Monitor da ronda virou "Rondas de Trackers", com o mesmo id (o
  endereço `/t/performance/monitor-ronda` e o favorito não quebram; o nome fica fora do texto canônico de propósito).
- **Comentários (03/11/2026**, Levi: "Gostaria de um sistema mais sofisticado de comentários! Ao comentar em tempo real
  não precisar digitar o nome, já puxa automático. Ter um campo na performance de Comentários"): a tela é da plataforma
  (o dado fica onde sempre esteve, o `comments_thread` do estado dela; nada novo no banco), e o autor é o `nome` do passe:
  quem entrou pelo Nexus não digita o nome em nenhum comentário, desligamento ou fechamento de ticket, e só apaga o
  próprio (o admin do Nexus, `admin` do passe, apaga qualquer um). A senha de administrador (`admin@nexus.invalid`) não
  é uma pessoa: lá a tela pede o nome, como pela senha da plataforma. Regras e provas em `plataforma/CLAUDE.md`, seção
  "Comentários". **Setores:** a tela nasce fechada para os setores (regra de Base → Acessos: tela nunca marcada fica
  fechada); o administrador vê na hora, os setores depois de o Levi marcar Performance → Comentários. A OS de Performance
  criada vira comentário automático na usina ("<Nome> criou a OS <nº> de <tipo> para o <ativo>" + a observação): o OS
  Creator daqui devolve o nº na resposta e a página o manda à plataforma (`nexus/torres/oscreator/README.md`, seção "A OS
  de Performance criada vira comentário na usina").
- **O passe** (`montar_passe`): `base64url(json) + "." + base64url(HMAC-SHA256(json))` com a `NEXUS_SSO_CHAVE` (a MESMA
  no `.env` da plataforma; com menos de 32 caracteres vale como ausente, nos dois lados). O JSON leva `v`, `email`,
  `nome`, `admin` (o `session["admin"]` do Nexus: `NEXUS_ADMINS` ou a senha de administrador), `destino`, `vence` (60 s)
  e `numero` (novo a cada abertura; a plataforma recusa o repetido). Vai por **POST** no campo `passe` de
  `/painel/nexus/entrar`, nunca na URL (leva o e-mail). Quem entrou pela senha de administrador não é uma pessoa: vai com
  `admin@nexus.invalid` (domínio que não existe); com `PLATAFORMA_ANALISTAS=*` ele entra como analista.
- **A tela** (`nexus/torres/moldura.py`, `registrar_molduras`): uma view por item do mapa, nas torres Performance, COS e
  Base; o template `performance/moldura.html` (a moldura ocupando a tela, o padrão `.conteudo--moldura`; sem a faixa "<tela> ·
  Plataforma de Performance" desde 13/10/2026, Levi: "suma esse 2° cabeçalho"; a faixa com o seletor de usina do
  Diagnóstico saiu com ele em 03/12/2026) e o `nexus/static/porta.js`. A página traz o formulário escondido (alvo = a
  moldura; o `porta.js` o envia ao carregar; sem JavaScript, o botão "Abrir") e sai com `Cache-Control: no-store` (o
  passe vale 60 s e uma vez: voltar pelo navegador gera outro). A plataforma confere, abre a sessão DELA (12 h) e responde 303 para a tela, no modo Nexus.
- **Os responsáveis para a Visão gerencial (12/10/2026**, Levi: "Quero um filtro de responsável -> Visão gerencial"): a
  tela da plataforma pede `{tipo: "nexus:pede-responsaveis"}` e o `porta.js` responde à moldura (só ela, só a mesma
  origem) `{tipo: "nexus:responsaveis", mapa}`, com o mapa que a página trouxe em `dados.responsaveis`
  (`responsaveis.do_cadastro()`: o cadastro decifrado aqui + o de-para publicado `cadastro_nexus · de_para`, 10 min de
  cache; `None` sem a NEXUS_CHAVE_CADASTRO). Chave do nome = `responsaveis.chave` (sem acento, minúsculo, pontuação vira
  espaço, romano vira número), a MESMA do `_chaveUsina` do gerencial.html da plataforma. Nome que alcança duas usinas só
  entra se elas têm os mesmos responsáveis (a "Primavera" da planilha = Primavera 1 e 2). Medido em 12/10: 140 de 161
  usinas do Gerencial casam. O nome da pessoa não sai do Nexus por outro caminho: nem banco, nem plataforma.
  Teste: `tests/test_responsaveis_gerencial.py`.
- **O endereço acompanha:** a página da plataforma, em modo Nexus, manda `postMessage({tipo: "nexus:rota", caminho})` a
  cada troca de caminho. O `porta.js` só aceita o aviso da própria moldura e da origem da plataforma; troca o endereço
  (`history.replaceState`: o item dono do caminho, com `?p=` quando não é a entrada padrão dele), acende o item no menu e
  leva o endereço novo ao "voltar" do tema. **Sem "Abrir em outra aba"** desde 11/10/2026 (Levi: "Não tem
  que ter essa opção, é só Nexus e já era!"): a faixa não oferece a tela fora da moldura. Abrir com `?p=` (F5, favorito): do
  mapa e do item, abre ali; de OUTRO item, 302 para o item dono; fora do mapa, a tela padrão do item (spec 7).
- **A sessão da plataforma vence em 12 h e a moldura a renova** (auditoria A5 da porta única, 10/10/2026). O caso: a
  sessão que o passe abre vale 12 h fixas (`SESSAO_DO_PASSE_S` da plataforma); depois, o `/api/macro` do Painel NOC (que
  saiu em 03/12/2026) dava 401 e o painel, que relê a cada 60 s, desenhava "Energia perdida 0,0 MWh", número falso. O
  protocolo combinado entre os dois lados (mude nos dois juntos):
  - a página da plataforma em modo Nexus, ao receber 401 numa chamada de dado, manda à moldura
    `postMessage({tipo: "nexus:sessao-vencida", caminho: location.pathname + location.search}, <origem do Nexus>)`;
  - o `porta.js` confere fonte e origem como no `nexus:rota`, pede um passe NOVO ao Nexus (`POST <tela>/passe` com
    `p=<caminho>`, o endereço vem em `dados.renovar`) e reabre a mesma tela pelo formulário do passe. Caminho fora do
    mapa (o `/login` dela): reabre o último que a moldura avisou. **No máximo 1 vez a cada 60 s**: se vencer de novo logo
    depois, a faixa de alerta manda clicar no item do menu (sem laço);
  - com a aba aberta, a cada 11 h (pelo relógio de parede, conferido a cada minuto e ao voltar à aba: um `setTimeout`
    atrasa com o computador dormindo) o passe novo vai por `fetch` a `/painel/nexus/entrar` (o 303 não é seguido) e a
    plataforma abre outra sessão de 12 h, sem recarregar a tela; falhou, tenta em 10 min;
  - a rota do passe novo (`moldura._passe_novo`, uma por item, só POST, dentro de `/t/*` para o Caddy da raiz mandá-la ao
    Nexus): o mesmo passe da abertura (60 s, uso único, quem está logado) para qualquer caminho do MAPA (a moldura pode ter
    ido de uma tela a outra por dentro); Chaves das fontes só para admin; 400 fora do mapa, 404 sem a chave, 403
    de outro site (`Sec-Fetch-Site` só `same-origin`; sem ele, o `Origin` deste host), `Cache-Control: no-store`. Sessão
    do Nexus encerrada: o portão responde antes (401 em JSON, ou o salto ao Entrar) e o `porta.js` leva a JANELA ao
    login (`nexusEntrarDeNovo`), que volta para a mesma tela.
- **O modo TV da moldura saiu com o Painel NOC (03/12/2026)**: o `tv=` do `registrar_molduras`, o
  `performance/moldura_tv.html`, o botão "Modo TV" do topo e os controles do `porta.js`. O `?tv=1` de um favorito antigo
  abre a tela de sempre. Fica o `moldura._prazo_da_tv` (o prazo da sessão de quem abre a TV, no relógio de Brasília), que
  o vídeo wall do Mapa de equipe usa: quem entrou pelo Fracttal tem a sessão do Nexus presa ao token dele
  (`fracttal_exp`, ~12 h a partir do LOGIN, não da abertura da TV), e nada que a TV faz a estica (login às 07:00 e TV
  às 18:30 = 30 minutos de TV; revisão de 11/10/2026). TV 24 h com o login de uma pessoa pede renovar o JWT pelo
  `/rpc/token`, regra nova que depende da decisão do Levi. Prova: `tests/test_prazo_da_tv.py`.
- **Chaves das fontes** (`/tokens`): só admin do Nexus; quem não é recebe 403 com o porquê (como as telas do Cadastro), e
  a plataforma recusa de novo pelo `admin` do passe.
- **Sem configuração:** sem a chave, com chave curta ou com a `NEXUS_PLATAFORMA_URL` inválida, cada item diz "Performance
  ainda não ligada neste servidor"; o que falta (nunca o valor) só para admin, e no menu as molduras ficam sem o verde
  (`moldura.SO_COM_A_PORTA` em `telas_com_conteudo`). Revisão
  de 10/10/2026: antes os 12 itens ficavam verdes e o aviso mostrava a variável a qualquer um, técnico inclusive. O
  resto do Nexus segue. A plataforma, sem a chave,
  responde 404 em `/painel/nexus/*`: as duas pontas ficam inertes até a T.I. pôr a MESMA chave nas duas (`DEPLOY.md`,
  seção 7e).
- **Onde está a plataforma para o navegador** (`base_da_plataforma`): a `NEXUS_PLATAFORMA_URL`, a mesma da ponte. No
  servidor ela FICA `https://app.gridco.com.br` (a mesma origem do Nexus): vazia também serviria à moldura, mas a ponte
  (a leitura do servidor: de-para, Visão do cliente, sino) perderia o endereço (revisão de 10/10/2026, DEPLOY 7e). A moldura
  **só abre na mesma origem**: a plataforma manda `frame-ancestors 'self'` e o aviso de rota vai só à origem dela. No PC
  as duas cópias ficam atrás da `ferramentas/porta_local.py`, com a URL vazia (`subir_copia_de_prova.py --plataforma
  ""`). Em outra origem NADA sai do navegador (o `porta.js` não envia o passe, e o Sair
  não faz o POST): só o aviso. E a base em loopback (`http://127.0.0.1:...`, o endereço interno) com o Nexus aberto por
  fora desliga a porta no servidor (`porta.motivo_da_origem`): sem isso o navegador de quem visita mandaria o passe, com o
  e-mail, à própria máquina. http só na máquina local.
- **O Sair** (`nexus/auth`): com a chave, `/sair` encerra a sessão do Nexus e mostra uma página que faz POST em
  `/painel/nexus/sair` (a plataforma encerra a sessão do passe; a da senha fica) e segue ao Entrar em até 4 s, responda a
  plataforma ou não; sem JavaScript, um botão. Sem a chave, o `/sair` de sempre (302).
- **O Entrar** (revisão de 10/10/2026): com a chave, a página do Entrar também faz o POST em `/painel/nexus/sair`
  (`auth._tela_entrar`; só na mesma origem). Num PC compartilhado, A não clicava em Sair, a sessão dele no Nexus vencia, B
  entrava, e a sessão do passe de A na plataforma (12 h) seguia valendo para todo acesso direto: o diário gravava A.
- **A camada da T.I. e o calço do `fetch`:** no servidor, uma camada fora do repositório põe `/nexus` em todo `fetch`
  começado por "/" (`nexus/casca/CLAUDE.md`). Por isso o `porta.js` e o Sair pedem a plataforma por URL COMPLETA
  (`new URL(..., location.href)`); os endereços da plataforma no HTML (`/painel/nexus/...`) não são
  caminhos do Nexus e a camada não os toca (`test_a_camada_do_servidor_nao_mexe_nos_enderecos_da_plataforma`).
- **Prova:** `tests/test_porta_mapa.py` (mapa e passe; com `PLATAFORMA_REPO`, contra a plataforma de verdade),
  `tests/test_porta_moldura.py` (cada tela nos dois modos, `?p=`, sem login, sem chave, só admin, Sair),
  `tests/test_porta_js.py` (no node: o item que acende, o endereço, a reabertura pela sessão vencida e a renovação de
  11 h, com o relógio da página andando em `tests/porta_pagina_falsa.js`), `tests/test_porta_renovar.py` (a rota do
  passe novo), `tests/test_performance_telas_que_mudaram_03_12.py` (os 308 das telas antigas e a marca em Acessos) e
  `tests/test_prefixo.py::test_com_a_porta_da_performance_ligada_tambem` (o rastreador com a porta ligada; os endereços
  da plataforma escritos de propósito ficam em `Rastreio.da_plataforma`). No navegador: as duas cópias de prova atrás da
  `porta_local.py` (o Nexus com `--prefixo /nexus --plataforma ""` e a plataforma na raiz, as duas com a mesma
  `NEXUS_SSO_CHAVE` pelo ambiente e `PLATAFORMA_ANALISTAS=*` na plataforma), entrando por um nome `*.localhost` para os
  cookies não se misturarem com os da 5050 e da 5070 em 127.0.0.1.
- **Provado de ponta a ponta no PC (10/10/2026)**, a cópia de prova do Nexus e a da plataforma (as duas branches da porta
  única) atrás de um proxy que imita o Caddy nos dois modos (prefixo `/nexus` cortado, o servidor de hoje, também com a
  camada de reescrita da T.I. junto; e raiz, a fase 4), Chrome sem janela a 1440 px:
  - entrar pela senha de administrador (o login do Fracttal NÃO: a cópia barra o POST ao Fracttal; quem não é admin foi
    provado com uma sessão de teste no mesmo formato); `nexus_sessao` (em `/nexus` ou `/`) e o `session` da plataforma
    vivem juntos, entrar num não derruba o outro;
  - as 13 telas abrem na moldura em `modo-nexus`, com o item aceso; os números da moldura são os MESMOS da plataforma
    direta no mesmo minuto (7 telas comparadas número a número); o endereço acompanha o clique dentro da tela (Tempo real
    -> fonte com `?p=`; "investigar" do Painel NOC -> item Diagnóstico, com o seletor marcando a usina; "Visão Gerencial"
    da Disponibilidade -> item Gerencial) e o F5 volta ao lugar; `?p=` de outro item vai ao dono, fora do mapa abre o
    padrão; o `voltar` do tema leva o `?p=`;
  - perfis: o analista grava (numa cópia de estado da plataforma), o gestor lê as 11 telas e leva 403 ao gravar, Chaves
    das fontes só admin (aqui e na plataforma), fora das listas "Sem acesso"; os passes que o Nexus gera valem 60 s e uma
    vez: repetido, adulterado, vencido, fora do mapa, na URL e de outro site são recusados sem abrir sessão;
  - o Sair encerra as duas sessões (GET `/nexus/sair` e o POST em `/painel/nexus/sair`); sem a chave, as telas avisam,
    o Tempo real cai na ponte (com a ponte configurada, mostra a plataforma) e a plataforma responde 404;
  - 100 páginas do Nexus (Início e todo o menu) e 12.744 endereços: no modo prefixo nenhum fora do `/nexus` (fora os da
    plataforma escritos de propósito), com a camada da T.I. nenhum `/nexus/nexus`, no modo raiz nenhum `/nexus`; nenhum
    erro de JavaScript; a 375 px nenhuma página do Nexus rola de lado;
  - abrir pela moldura custa ~100 ms a mais que direto (a página do Nexus, o POST do passe e o 303); o Diagnóstico pronto
    em ~5 s pelos dois caminhos (as leituras da própria tela). O gêmeo deu 503 (não está de pé no PC). Nenhuma das duas
    páginas declara ícone: o navegador pede `/favicon.ico`, que cai na plataforma (404, ou 403 para o gestor); é ruído
    de console, não erro.
- **Revisão adversarial, provada de novo no PC (10/10/2026, de madrugada)**, as mesmas cópias e o mesmo proxy, modos
  prefixo e raiz:
  - as 13 telas, o analista que grava, o gestor, o Sair e os passes (válido, repetido, adulterado, vencido, fora do
    mapa, na URL, de outro site) seguem como na véspera;
  - a página do Entrar encerra a sessão do passe na plataforma (`/api/state` 200 -> 401);
  - com um `nexus_sessao` velho em `Path=/` ao lado do de `/nexus`, o Sair apaga os dois e `/nexus/t/cos/mesa` volta ao
    Entrar;
  - OS Creator embutido (sessão de teste do clone, a cópia sem saída para fora da máquina): o item Histórico e o item
    Ativos da torre abrem a aba da tela, debaixo do `/nexus` e na raiz. Com a ponte de antes da correção, debaixo do
    `/nexus`, só o Início abria e `ehTela` dava `false`;
  - com a `NEXUS_PLATAFORMA_URL` em outra origem (`http://127.0.0.1:5052`, a plataforma direta), nenhum pedido sai
    para ela (o passe, a lista do Diagnóstico, o Sair e o Entrar), e o aviso aparece; aberto por um endereço de fora
    (cabeçalho Host), o servidor desliga a porta, diz por quê e o Tempo real cai na ponte;
  - sem a chave: só o Tempo real fica verde no menu; o técnico lê "ainda não ligada" sem o nome da variável e o Tempo
    real dele é a ponte sem a faixa; o admin vê o que falta.

## Início do setor Performance (12/12/2026): `inicio.py` e `inicio_vista.py`

O que a pessoa da Performance vê ao abrir o Nexus (quem vê e como a página se comporta: seção "Início por setor" do
`nexus/casca/CLAUDE.md`). Aqui mora o dado. **O Início não calcula nada de novo: cada número é o da tela dona, e o painel
leva a ela.**

| Painel | Fonte | Tela dona (o link) |
|---|---|---|
| Trackers parados (sem chamado nem OS) | plataforma, `trackers` | Sala de controle (na usina, aba Trackers) |
| Strings sem corrente | plataforma, `strings` | Sala de controle (na usina, aba Strings) |
| Usinas sem comunicação | plataforma, `comunicacao` (o tempo real) | Sala de controle |
| PR com expurgos abaixo da meta, por cliente | plataforma, `resultado` | Análise das usinas (na usina e no mês) |
| Dados suspeitos (PR acima de 90%, o PR acima de 110% ou abaixo de 65% da meta de PR, ou o PR anômalo) | plataforma, `suspeitos` | Validação de dados; "Investigar" abre a Análise da usina |
| Furos de coleta | Nexus: a conta guardada dos furos + `coletas/furos_resumo.py` | Validação de dados › Furos de coleta |
| Chamados de tracker há mais de 30 dias | plataforma, `chamados_trk` | Sala de controle |
| Casos de ETM esperando o analista | Nexus: `etm/retrato.retrato()` | Validação de dados › ETMs |
| Demandas para a Performance | Nexus: `comando/demandas.contas_do_setor` | Caixa de entrada, aba "Do meu setor" (`?dem=setor`) |

- **A plataforma num pedido só**: `GET /api/inicio/performance` pela ponte (`ponte.enviar`), com a chave de leitura. A
  conta e as regras dela (o PR com expurgos, a planta sem cadastro fora da conta, a régua do dado suspeito) moram na
  plataforma: `plataforma/inicio_performance.py` e a seção "Início do Nexus para a Performance" do `plataforma/CLAUDE.md`.
  Mudou o formato lá, muda o `inicio_vista.py` aqui no mesmo trabalho.
- **A régua do dado suspeito vem ESCRITA pela plataforma** (`barras`, `regua_txt` e o `rel` de cada linha: o PR medido
  sobre a meta de PR). Levi, 12/12/2026: "Esse PR é calculado com geração e IPOA real. Se tiver alguma divergência pode
  ser falha nos dados"; no esboço a régua tinha saído como a geração sobre o P50. O `inicio_vista._suspeitos` não repete
  a regra: desenha os rótulos que chegam. Enquanto a plataforma no ar for a de antes da correção (ela só sobe fora do
  período solar), o resumo vem sem `barras` e o painel escreve a régua antiga, a que ela de fato aplicou; depois de a
  plataforma subir, esse ramo de `_suspeitos` pode sair.
- **O PR que não vale (16/12/2026)**: a plataforma tira o PR anômalo (abaixo de 0 ou acima de 130%, ou com a POA acima de
  1,5× a prevista) e manda a causa (`analise_usinas.pr_anomalia` lá). Levi, 15/12: "Pode marcar esse traço e avisar por
  que o PR está anômalo [...] E isso tem que conversar com a parte inicial também. Mas não é aceitável não aparecer
  geração, esconder valores". Aqui só se desenha: o quadrado do cliente diz "PR anômalo: <causa>" (`anom` do quadrado) no
  lugar do "sem PR no mês", e a linha do suspeito mostra o traço com o PR calculado ao lado (`pr_calc`) e o texto da causa
  no título (`causa_txt`). Prova: `tests/test_inicio_performance_12_12.py -k pr_anomalo`.
- **A cópia (`inicio.copia`)**: em memória, 60 s (a plataforma guarda a resposta dela por 60 s); vencida, relê por trás,
  numa thread só, a plataforma e as três partes do Nexus. A leitura que falha não apaga a boa de antes: os números ficam
  com a hora deles e o motivo aparece. Nos testes nada é lido sozinho (nem rede, nem banco): o teste chama
  `inicio.atualizar` com o leitor e as fontes dele.
- **Cada parte diz o que não veio**: `ok: false` + `motivo` vira "sem leitura agora" no painel ou na pendência. Nada vira
  zero por falta de leitura (sem dado não se inventa).
- **Casos de ETM "esperando o analista" = sugerido + aberto + a conferir** (`ESPERAM_O_ANALISTA`, pelo `fluxo.QUEM_AGE`:
  o analista confirma ou descarta, assume, e confere as OS concluídas). O "tratando" espera o campo e não entra. Leitura
  minha do fluxo; a nota do bloco mostra as três parcelas.
- **Demandas**: as PARA o setor Performance, pelos campos em claro da cópia (nada é decifrado): abertas, vencem até
  amanhã e vencidas, pelas mesmas contas da faixa de filtros da aba (`demandas._passa`).
- **Furos de coleta**: `coletas/furos_resumo.py` é a CÓPIA em Python do miolo da regra da tela (`static/coletas-furos.js`,
  `calc`), com as opções padrão dela: a parada do COS e o caso de ETM explicam, a validação da equipe tira o dia, os dias
  com todos os inversores em furo viram a "UFV toda". Mudou a regra na tela, muda lá no mesmo trabalho. O Início usa a
  conta GUARDADA (`Servico.guardado`, que não dispara a recontagem: ela lê muitas abas do banco); só pede a conta
  (`resultado`) quando não há nenhuma ou a guardada é de outro dia. O peso é dias de usina com furo pendente ÷ dias
  verificados; por cliente, o BD_Thopen conta como o cliente Thopen.
- **Os links já na usina**: `inicio_vista.na_moldura` monta o `?p=` da moldura com o nome da usina codificado por dentro
  (o `porta.destino_permitido` não aceita espaço); o teste confere que a moldura aceita cada destino.
- **Ficou de fora**: "usinas do tempo real sem de-para" (estava no esboço com o número da auditoria de 10/12): não há
  fonte viva para ele, e número parado não entra.
- **Como provar**: `python -m pytest tests/test_inicio_performance_12_12.py -q`.

## Ponte para a Plataforma de Performance (04/10/2026): hoje só a leitura do servidor

A ponte nasceu para mostrar o Tempo real dentro do Nexus (Levi: "tudo da plataforma, só leitura"); desde a porta única
(09/10/2026) ela era só a RESERVA dele, e saiu da tela com ele em 03/12/2026: a rota `/t/performance/plataforma/<path>`, o
`performance/tempo_real.html` e o `performance/ponte_erro.html` foram apagados. **O módulo `ponte.py` fica**: é por ele que o
SERVIDOR do Nexus lê a plataforma com a chave de leitura (`montar_pedido` + `enviar`): o de-para das fontes
(`cadastro/depara_fontes.py`), a Visão do cliente (`/api/entrada/tempo-real`), a Visão do gestor (`/api/cascata`) e o sino
da Sala de controle (`/api/sala/avisos`, desde 08/12/2026; antes `/api/sala/novas`). O que só a rota usava (`pode_passar`, `fora_por_api_pv`, `vai_para_login`,
`ajustar_resposta` e `injetar`, com o visual e o guarda de leitura) segue no módulo, coberto por
`tests/test_performance_ponte.py`, e pode sair numa faxina quando ninguém mais precisar.

- `ponte.py` leva o pedido à plataforma com `X-Nexus-Leitura` (`NEXUS_PLATAFORMA_TOKEN` = `NEXUS_LEITURA_TOKEN` da
  plataforma) e `X-Forwarded-Prefix: /t/performance/plataforma` (o `PREFIXO`, que a plataforma usa nos links).
- **Só leitura em três camadas:** portão da plataforma (403 com a chave), `pode_passar` aqui, guarda no navegador.
  Os únicos POSTs: `POSTS_DE_CONSULTA` (a mesma lista do `leitura_nexus.py` da plataforma — mudou lá, muda aqui).
- **Os parâmetros que disparam trabalho saem de todo pedido** (`PARAMETROS_QUE_DISPARAM`: `force`, `forcar`, `run`, `backfill` — a mesma lista do `leitura_nexus.py` da plataforma, que recusa esses nomes com a chave): o "Atualizar" das páginas leria a SunOp na hora (cota). Pelo Nexus, lê-se o que o motor já montou.
- **A API PV fica de fora, por enquanto** (Levi, 05/10/2026: "por hora não puxa nada da API da thopen, estou tentando
  economizar requests e tenho medo que duplique as chamadas"). A API PV (`*.pvoperation.com*`) atende Thopen, SEMP, Alves
  Lima e 2C-API. O detalhe que abre a usina nela na hora (`NEGADOS_API_PV`: inversores da usina, drill/curva/CSV de
  trackers, a lista de trackers de SEMP/Alves Lima/2C, strings de uma usina, curva da estação) é 403 com `AVISO_API_PV`
  e nem sai do Nexus; o que a plataforma já tem guardado (tabela, lista de trackers da Thopen, acervo) passa. A
  plataforma faz o mesmo do lado dela (`leitura_nexus.NEGADOS_API_PV`, mesma lista) e, além disso, não fala com a API PV
  em pedido do Nexus nem monta cache por ele (`instalar_trava_api_pv`, `_swr`, Entrada) — prova com a rede cortada em
  `tests/test_nexus_sem_api_pv.py` da plataforma. Para liberar depois: tirar a rota das DUAS listas.
- **Caminho com "?" ou "#" é recusado** (`montar_pedido` levanta `ValueError`): a query escondida passaria por fora do filtro. O caminho à plataforma sempre começa com "/" (com `@host` sem barra, a chave iria para outro servidor).
- **Cabeçalhos em qualquer caixa**: `ajustar_resposta` casa por minúsculo e devolve os nomes canônicos; sem isso, um `content-type` minúsculo (Cloudflare, HTTP/2) mandaria o HTML sem o guarda.
- Não passa `Set-Cookie` nem o cookie do Nexus; tempo-limite 150 s (o drill da API PV leva até 120 s).
- **No máximo 4 pedidos ao mesmo tempo** (`_VAGAS`, espera de 2 s, depois `Ocupada` → 503 "Ponte ocupada"): cada pedido
  segura uma thread do Nexus por até 150 s, e sem teto uma plataforma lenta esgota as threads e trava a casca inteira.
  A vaga volta num `finally`; uma única `requests.Session` (`_SESSAO`) reaproveita a conexão.
- **Salto (3xx) só no mesmo servidor, até 3** (`allow_redirects=False` no pedido; `enviar` segue sozinha): o `requests`
  seguiria para qualquer host levando `X-Nexus-Leitura`. Outro esquema/host/porta → `RedirecionamentoRecusado`
  (`ForaDoAr`); salto para `/login` volta como está (`vai_para_login`: sem sessão e sem a chave valendo, a plataforma
  manda o pedido para o login dela). `NEXUS_PLATAFORMA_URL` com `http://` fora de localhost/127.0.0.1/::1 não deve ir à
  rede: a chave iria em texto puro.
  `Location` com `\`, espaço ou controle é recusada (crua, antes do `urljoin`, que engole tabulação) e a origem é
  conferida pela URL que o `requests` vai usar (`Request.prepare()`, lida pelo `urllib3.parse_url` E pelo `urlparse` do
  adaptador do requests 2.34; se os dois discordam, recusa), não pelo `urlsplit`
  (04/10/2026: `//evil.com\@plat/x` passava pelo `urlsplit` e o urllib3 conectava em evil.com, com a chave). URL
  malformada (porta inválida, colchete solto: o `urljoin` do Python 3.14 levanta `ValueError`) é
  `RedirecionamentoRecusado`, nunca `ValueError`/500. A exceção traz o `motivo` (outro servidor, redirecionamentos
  demais, endereço inválido).
  **O `requests` lê a Location sozinho no `Session.send`, mesmo com `allow_redirects=False`** (preenche `r._next`): o
  `urlparse` e o `latin1 -> utf8` dele levantam `ValueError` (`UnicodeDecodeError` incluso) DENTRO de `_SESSAO.request`,
  antes de a ponte ver a resposta; `_seguir` captura esse `ValueError` em volta do envio e recusa (502, não 500). A
  ponte relê a Location em UTF-8 como o requests (`encode("latin-1").decode("utf-8")`) antes das travas. **Teste
  de salto com sessão falsa não vê isso** (04/10/2026: os testes passavam e a rota dava 500): use
  `tests/sessao_real_sem_rede.py` (`requests.Session` real com adaptador falso montado, sem rede).
- **A `NEXUS_PLATAFORMA_URL` é lida do mesmo jeito** (`ponte.origem_configurada`): barra invertida, espaço ou controle,
  ou URL que não é http(s), é recusada (`ValueError`) sem nenhuma chamada de rede; a regra "http só em
  localhost/127.0.0.1/::1" usa esquema e host dessa leitura, não do `urlsplit`
  (04/10/2026: `http://evil.com\@localhost:5050` parecia localhost e o `requests` ia para evil.com em texto puro).
- **Falha fechada se a plataforma não cumpre a chave:** resposta 2xx sem `X-Nexus-Leitura-Ok: 1` (cabeçalho que o
  `_auth_gate` da plataforma só põe quando aceitou a chave) não vale. Plataforma sem `NEXUS_LEITURA_TOKEN` ignora a
  chave e deixa passar até gravação. Quem confere é quem lê (o `enviar` não confere): o de-para, a Visão do cliente e o
  `sala_avisos`, cada um; quem passar a ler pela ponte confere também.
- Controle de gravação que aparecer na tela (seletor novo na plataforma): acrescentar em `_VISUAL`, com o atributo REAL
  da página (`onclick`, `onchange` ou `oninput`; confira no HTML da plataforma) e só o controle, nunca um contêiner de
  dado. Mesmo sem isso, o guarda não deixa gravar.

## O retrato do COS para a plataforma (18/12/2026): `cos_retrato.py`

Levi, 18/12/2026: "Por que tantas usinas estão como sem comunicação, sendo que a gente tem elas na porra do COS também?
[...] Só resolve essa porra aí." A plataforma decidia "sem comunicação" só pela API PV (que estava lenta) e nunca lia o
COS; só a Sala de controle lia, pelo Nexus (`/t/performance/sala-de-controle/cos/usinas`), e só com a tela aberta. Agora
o Nexus manda à plataforma, sozinho, o que o COS está lendo.

- **O que faz:** um laço (`cos_retrato.ligar`, no `servir.py` e no `app.py`, logo depois do `normalizacoes_banco.ligar`)
  faz, a cada `INTERVALO_S` (120 s; a 1ª volta 30 s depois de subir), `POST <NEXUS_PLATAFORMA_URL>/api/cos/retrato` com
  o retrato das usinas do COS. A régua de "sem comunicação" é da plataforma (`plataforma/cos_retrato.py` e o
  `plataforma/CLAUDE.md` de lá); daqui sai o cartão da Ronda COS como o Monitoramento o mostra.
- **Nenhuma leitura nova do Andamento:** a volta chama `andamento.ler_geracao`, a MESMA cópia de 20 s (`TTL_GERACAO_S`)
  do Monitoramento do COS, da Sala e do vídeo wall: no máximo uma leitura por volta, e nenhuma com o Monitoramento aberto.
  A cópia vencida há pouco vem na hora e a leitura nova sai por trás: com ninguém olhando o Monitoramento, o retrato leva
  a cópia que a volta anterior pediu (~2 min), e a idade dela vai em `copia_lida_em`.
- **O contrato** (idêntico em `plataforma/cos_retrato.py`; mudou um lado, muda o outro e o teste dos dois): rótulo
  `nexus/cos/retrato/v1`, versão 1; `X-Cos-Chave` = HMAC-SHA256(`NEXUS_SSO_CHAVE`, rótulo) em hexadecimal, o mesmo padrão
  da chave da recoleta (`coletas/servico.chave_recoleta`): nada novo no `.env`, e sem a `NEXUS_SSO_CHAVE` ou com menos de
  32 caracteres ela não existe. Corpo `{versao, gerado_em, copia_lida_em, velha, erro, usinas}`, horários de Brasília
  sem fuso ("2026-12-18T14:05:00"); a linha é a `monitoramento._linha` sem `curva`, `kw_txt`, `lido` e `tem_curva`, mais
  `situacao_chave` (a chave crua do Andamento: GERANDO, PAROU, SEM_COMUNICACAO, SEM_INVERSOR, STANDBY) e `lido_em`.
  A plataforma confere cada linha; desde 19/12/2026 a linha fora do contrato é DESCARTADA lá (e a com `lido_em` no
  futuro fica sem a hora), e só o que é do retrato inteiro (forma, versão, `gerado_em` mais de 5 min no futuro) recusa
  tudo (400). Mesmo assim a chave que o Nexus não conhece (`monitoramento.SITUACOES`) vai vazia, como o Monitoramento a
  trata (grupo "outras", com o texto da Ronda COS), e o cartão sem `id` fica de fora (a plataforma liga pelo id do
  logger): assim nenhuma usina daqui se perde lá.
  Não leva o `X-Nexus-Leitura` (não é a ponte de leitura) e não segue salto (a chave iria a quem a resposta apontasse).
  Limites da plataforma: 600 usinas e 1 MB; aqui o grande demais nem sai. Respostas: 200 `{ok, usinas (as aceitas),
  descartadas}`, mais `descartada_motivo` (o da 1ª) e `sem_hora` quando há; o erro vem como `{ok: false, motivo}`
  (`motivo` é o que se lê; `erro`/`error` só de reserva, para outro servidor no caminho): 401, 400, 413 e o resto =
  `recusado`; **404 = a plataforma sem a chave** (inerte lá): `inerte_na_plataforma`, só anotado.
- **Só manda com dado:** sem leitura do Andamento, ou com a lista de usinas vazia, nada sai e a plataforma fica com o
  retrato de antes (a regra "0 nunca por cima de dado"). A volta nunca levanta: rede, HTTP e a linha que não se monta
  ficam em `estado()` (`status`, `erro`, `ultimo_envio`, `ultimo_ok`, `http`, `usinas`, `voltas`, e o que a plataforma
  disse: `motivo`, `descartadas`, `sem_hora`) e no log `nexus.performance`, só quando o TIPO do resultado muda (o status
  e a classe da exceção ou o código HTTP; o 200 com descarte é um tipo, em WARNING). Nunca pelo texto: o do
  `ConnectionError` traz o endereço do objeto na memória e muda a cada volta, e com a plataforma fora o journal levava
  uma linha de 2 em 2 min (o QI de 19/12/2026). O texto inteiro fica no `estado()`. Não há tela nem rota para isso: o
  `/saude` é público e só diz o commit.
- **De noite não manda:** das 20:00 às 04:30 de Brasília (`NOITE_DE`, `NOITE_ATE`) a volta não lê o Andamento nem faz
  o POST (`status` "noite", uma linha de log por noite): 465 POSTs por dia em vez de 720. A plataforma só usa o retrato
  de dia: o `_macro_item` e o guarda da telemetria dela só trocam o "sem comunicação" pelo COS fora do sol baixo
  (`_macro_sol_baixo`: das 07 às 18 h e o sol acima de 8° no estado), a usina que calou com o sol (`_calou_com_o_sol`)
  sai do "sem comunicação" sem o COS, e a Sala, sem retrato de até 30 min, pede ao Nexus como antes. A janela fica
  dentro da noite de lá (18 às 07 h) com folga; se a plataforma passar a usar o retrato de noite, a janela muda aqui.
- **Inerte:** com `TESTING`, `NEXUS_COS_RETRATO=0`, sem a `NEXUS_SSO_CHAVE` válida ou sem a `NEXUS_PLATAFORMA_URL` (o PC,
  onde ela é vazia) o laço nem liga, e o motivo fica no `estado()`; sem a chave do Andamento (que pode chegar depois,
  pela tela de Chaves) cada volta só pula. A URL passa pelas duas leituras da casa (`porta.base_da_plataforma` e
  `ponte.origem_configurada`): http só na própria máquina. No servidor a `NEXUS_PLATAFORMA_URL` é
  `https://app.gridco.com.br`, e o Caddy manda `/api/...` à plataforma (do Nexus são só `t`, `entrar`, `sair`, `saude`,
  `tema`, `os` e `static`: `ferramentas/porta_local.SEGMENTOS_NEXUS`).
- **Um retrato por volta, não N:** o Nexus é UM processo do waitress, com threads (`deploy/nexus.service`), e o `ligar`
  abre um laço por processo (o 2º chamado não abre outro). O `deploy/conferir_boot.py` não liga laço nenhum, e a cópia de
  prova (`ferramentas/subir_copia_de_prova.py`) não chama o `ligar`.
- **Como provar:** `python -m pytest tests/test_cos_retrato_plataforma.py -q` (com `PLATAFORMA_REPO=<clone do
  PerformancePainel>`, confere rótulo, versão, limites, rota e cabeçalho contra `plataforma/cos_retrato.py`, a mesma chave
  dos dois lados, que o corpo montado aqui passa no `validar` de lá sem descarte, que a rota de lá responde todo erro em
  `motivo` (lida pela árvore do Python, sem importar o app.py) e que a recusa e o descarte do `validar` de verdade chegam
  ao `estado()`). No ar, de dia (das 04:30 às 20:00): na plataforma, `GET /api/sala/cos/retrato` com o `gerado_em` de
  até ~2 min e as usinas do COS; se não vier, o log do Nexus diz o `status` (`journalctl -u nexus | grep "retrato do
  COS"`).

## Risco da mesma origem: saiu com a rota (03/12/2026)

Enquanto a rota da ponte servia o HTML da plataforma na origem do Nexus, com a sessão do administrador, um script injetado
numa página dela poderia usar a sessão do Nexus por fora do guarda (`#nexus-leitura` só embrulhava `fetch`); o Levi
aceitou o risco em 04/10/2026. Desde 03/12/2026 nenhum HTML da plataforma passa pelo Nexus: a moldura da porta única abre
a plataforma com a sessão dela, e a ponte só lê JSON pelo servidor. Como provar a ponte: `tests/test_performance_ponte.py`.

## ETMs em casos (03/12/2026): o pacote `etm/`

A tela Performance › ETMs (rotas, quem vê e quem age, os estados especiais, a gaveta: `nexus/torres/performance/CLAUDE.md`,
seção "ETMs › Casos") lê a regra daqui. Levi, 03/12/2026: um caso por usina, para sempre, com ciclos; desenho em
`docs/superpowers/specs/2026-12-03-performance-etm-casos-design.md`. Os cinco primeiros módulos moravam em
`nexus/engenharia/` (e dois em `nexus/performance/etm_*.py`) e vieram para cá sem mudar comportamento, porque a trava de
pasta da Engenharia (`.github/workflows/pasta-da-area.yml`) barrava toda mudança da ETM, que é da Performance. Os nomes
dos livros antigos não mudaram (`nexus_engenharia_etm` fica). Nenhum `.py` importa mais o caminho velho
(`tests/test_performance_etm_pasta_03_12.py`).

| Módulo | O que é dele |
|---|---|
| `__init__.py` | `instalar(app)`, chamado pelo `instalar` da Engenharia: liga o quente da leitura, o quente das filhas (com a fonte `retrato.pais_e_ligadas(retrato.retrato())`) e a 1ª leitura 270 s depois de subir (fora com `NEXUS_CAMPO_AQUECER=0`) |
| `leitura.py` | a cópia das OS de ETM do Fracttal (15 pedidos, cópia de 5 min, `etm.json.gz` em disco; quais OS entram e os grupos Engenharia, Chamados e Campo) |
| `marcas.py` | o livro das marcações por OS (`nexus_engenharia_etm`) e as listas fixas (`DIAGNOSTICOS`: os 4 da `dim_diagnostico_etm`, ids 1 a 4, que o catálogo dos casos mantém) |
| `diagnosticos.py` | PURO: o catálogo dos diagnósticos do caso (`dim_diagnostico_caso_etm`): os 4 fixos mais os que as pessoas adicionam; `chave` (sem acento, caixa nem espaço), `achar`, `nova` e `para_gravar` |
| `historico.py` | o histórico do app de ETM trazido uma vez (GitHub) |
| `conferencia.py` | a conferência automática antiga pelo PG, por OS: desligada por padrão (só `NEXUS_ETM_CONFERENCIA_POR_OS=1` liga; I4/R29, 04/12/2026), porque grava no livro antigo sem o caso saber; a por caso é da entrega 3 |
| `comentarios.py` | o comentário avulso da usina (`nexus_performance_etm`, 26/11/2026); desde 03/12 só lido, na linha do tempo |
| `fluxo.py` | PURO: os estados, as colunas, os nomes, quem age, o `caso_id_da_usina` e o `mover_para` (o gêmeo do `EtmCasos.moverPara` do `nexus/static/etm-casos.js`) |
| `livro.py` | o livro `nexus_etm_casos`: `novo_evento`, `ler` (cópia de 60 s, prazo de 8 s; os eventos e o catálogo dos diagnósticos), `gravar_com`, `gravar_com_catalogo`, `abrir` (decifra) e `_devolver_onde` (as colunas `onde_*` que uma instância antiga derrubou, de volta pelo espelho cifrado) |
| `casos.py` | PURO: `montar` dobra o livro e as cópias do Fracttal na ordem do relógio e devolve `{usina_id: Caso}` |
| `onde.py` | PURO (rodada 5, 07/12/2026): onde está o problema. Os canais (`CANAIS`, do `dominios.CANAIS_ETM`), as colunas 1/0 (`COLUNAS`, `colunas`, `da_linha`, `sem_colunas`), os textos ("IPOA · GHI" no `curto`, "IPOA e GHI" na `frase`, o `motivo` e o `resumo` dos furos) e as `janelas` de cada ciclo com canal apontado, que os Furos de coleta usam (`nexus/performance/coletas/furos_etm.py`) |
| `filhas.py` | a cópia das filhas das OS pai dos casos e das OS ligadas à mão |
| `retrato.py` | o retrato da hora: o livro, as duas cópias e o cadastro, juntados pelo `montar`; o que a tela, a gaveta, as ações e a página da OS leem (uma conta só, as quatro nunca discordam) |
| `acoes.py` | as ações das pessoas (`executar`, `apontar`): decidem sobre o livro relido dentro da trava |
| `vista.py` | PURO: o cartão, as colunas, os avisos do topo (`avisos`: os selos do que pede ação; o parecer e a conta saíram em 06/12/2026), os filtros, a gaveta (o problema escrito; o `fluxo`, as pai da mais antiga à mais nova; o de/para de cada OS, que segue no JSON sem aparecer) e as ações de cada pessoa; os três pontos de cada linha de OS da linha do tempo (`menu_da_os` e `pendurar_menus`, rodada 4: "Abrir a OS" em toda linha, Concluir/Criar OS filha/Desligar só na pai do ciclo corrente, numa linha só por OS: a do ciclo corrente, senão a do Histórico); o endereço de cada OS (`url_da_os`/`fora_da_etm`: a que a cópia diz não ser de ETM vai direto à página da Engenharia, sem a 2ª leitura do redirecionamento) e a data do incidente da pai no Criar OS filha (`data_do_incidente`, o `evento_local`; a filha só da pai aberta ou Concluída, `_da_filha`) |
| `linha_do_tempo.py` | a linha do tempo da gaveta no estilo A (06/12/2026): os passos do caso (menos os da virada, que não se desenham), quatro fontes lidas no clique e UMA linha por OS do Fracttal em cada bloco (`_linha_da_os`: o status atual da cópia e o fio da abertura ao fim com a duração); data de outro ano leva o ano (`_dia_txt`, a régua também do "Resolvido em" do `vista`); a pai do ciclo corrente sem linha nenhuma ganha uma no ciclo (`_linhas_que_faltam`, rodada 4: as ações dela moram nos três pontos da linha) |
| `resumo.py` | o resumo do caso pela Nexus IA grátis (rodada 4, parte B, 06/12/2026): o dossiê do caso em Python puro (`dossie`, sem nome de pessoa e com o `IA.neutro`; a demanda pelos campos separados do passo, sem o "<nome> respondeu"; os nomes conhecidos do caso apagados de todo texto, `apagador`), a `assinatura` (sem o "Hoje" e os "(há N dias)"), a leitura e a conferência da resposta (a OS, o número de 4+ algarismos ou a data que o dossiê não tem tira o tópico; na 1ª frase, recusa; os formatos exatos em `nexus/torres/performance/CLAUDE.md`), o modelo só grátis (`modelo`), o guardado por caso em `<NEXUS_DADOS>/ia/resumos_etm/` (o `.json`, o `.erro.json` com o tempo que segura o botão, a trava e o `.md` com o dossiê que foi à IA), a frase do limite (só o do dia fala das 21h), o `para_tela` (com o `incompleto` do caso pela metade) e o fio de fundo (`gerar`/`comecar`, com o código de quem clicou para o registro do mês). NÃO grava no livro dos casos |
| `virada.py` | a virada (dia 1): `planejar` (puro), `planilha` (o ensaio), `ja_rodou`, `gravar` e `conferir`; a linha de comando é `ferramentas/etm_virada.py` |
| `robo.py` | as OS automáticas (28/12/2026): acha a estação com defeito e prepara a OS (seção "OS automáticas", abaixo) |
| `analise.py` | PURO e fora dos casos (04/12/2026): a aba Análise, a planilha de análise de ETM da Engenharia. `ler` o arquivo que a pessoa traz, `analisar` (as regras da planilha, a faixa física, o parecer e o CSV); não grava nada nem vai à rede. As regras e os casos: `nexus/torres/performance/CLAUDE.md`, seção "ETMs › Análise" |

### OS automáticas (`robo.py`, 28/12/2026)

A OS só fica **pronta com duas fontes de acordo**. Medido em 27/12: 42 usinas com sensor sem leitura no BD, 22 delas sem
caso, e só 4 com o defeito confirmado ao vivo; nas outras faltava a coleta ou não havia como conferir. Abrir pelo BD só
mandaria técnico a estação boa.
- **BD:** IPOA ou GHI vazio, zero ou com o mesmo valor há 3 ou mais dias COM geração, até ontem. Usina sem geração há 10
  dias não se julga; sensor que nunca leu em 90 dias, estando o outro lendo, não se cobra (a usina não tem), nem o que a
  analista validou nos Furos de coleta como "sem sensor" ou "não mobilizada" (`sem_sensor`). Usina com
  mais de uma aba só falha se todas falham.
- **Ao vivo:** o mesmo sensor em zero na estação, pela `api/etm` da plataforma (que julga das 9h às 15h). Antes das 10h
  vale a conferência de ontem. Lê normal → "falta a coleta"; sem veredito → "sem confirmação".
- **Fora da lista:** caso em andamento, satélite vigente e a usina que acabou de ganhar OS (24 h, até a cópia das OS ver).
- IPOA fora de 92% a 150% do GHI e PR acima de 100% são **sinal para olhar**, nunca OS.
- A OS é a de campo que as pessoas já abriam (medido nas corretivas de campo): os valores estão nas constantes `OS_*`.
- A cópia mora em `<dados>/performance/etm_robo.json` (cache; nada vai ao banco): o BD vale 3 h e a estação, 15 min.

### O livro `nexus_etm_casos · fato_caso_etm_evento`

1 linha = 1 evento de 1 caso de ETM; transação sem medida, **só acrescenta** (`so_cresce` no `catalogo.LIVROS`, o fato
`caso_etm_evento` no catálogo e o "para que serve" no `explica.py`, registrados antes da 1ª gravação). Livro próprio, e
não uma aba do `nexus_performance_etm`: o `livros.publicar` troca o livro inteiro, e com duas abas o gravador do
comentário avulso (que grava só a dele) passaria a ser recusado.
- **Colunas** (`livro.CAB`): `id`, `registrado_em` (UTC), `data_id` (o **dia de Brasília** do evento, regra 7),
  `caso_id`, `usina_id`, `usina_ligada_por`, `ciclo`, `evento`, `estado_de`, `estado_para`, `modo`, `equipamento_id`,
  `etm_codigo`, `regra`, `valor_pct`, `dias_qtd`, `os_id`, `os_folio`, `diagnostico_id`, `silencio_dias_qtd`,
  `data_id_conclusao` (a última conclusão do caso que a virada pôs em Resolvido: segunda data com papel próprio),
  `origem` (`pessoa`, `migracao`; `robo` e `conferencia` nas próximas entregas), `pessoa_hmac` e `dados_cifrados`; e,
  no FIM desde 07/12/2026 (rodada 5), `onde_ipoa`, `onde_ghi`, `onde_temperatura` e `onde_chuva` (abaixo).
- **Texto só cifrado**: o comentário, o motivo, o que a pessoa viu e o nome e o e-mail de quem fez vão SÓ em
  `dados_cifrados` (o Cofre, contexto por `id`); quem fez liga pelo `pessoa_hmac`. A API do banco tem leitura aberta.
- **Listas fechadas** em `nexus/dados/dominios.py` (`EVENTOS_CASO_ETM`, `ESTADOS_CASO_ETM`, `MODOS_CONFIRMAR_ETM`,
  `REGRAS_ETM`, `ORIGENS_CASO_ETM`, `CANAIS_ETM`): o `novo_evento` recusa o valor fora.
- **Onde está o problema** (rodada 5, Levi, 07/12/2026: "o analista ali da performance, ele conseguir selecionar onde
  é que está o problema [...] no ETM a gente tem [IPOA], GHI e [Temperatura]. E chuva, a gente vai setar esses 4"): o
  evento `problema_onde` (`novo_evento(..., canais=...)`, obrigatório nele e recusado nos outros) põe os canais em
  quatro colunas 1/0 em claro (regra 3: indicador sim/não como 1/0, o precedente das falhas da ronda; os canais não são
  segredo) e vazias nos outros eventos; os quatro em 0 = limpou. A ordem do clique não fica: o texto sai sempre na
  ordem dos botões (`onde.curto`, "IPOA · GHI"). **O CUIDADO das colunas novas**: o `gravar_com` de uma instância do
  Nexus de antes da rodada 5 escreve `[e.get(c) for c in CAB]` com o CAB dela e derruba as quatro colunas na troca
  integral (a linha do `problema_onde` fica; a dobra antiga só a põe na linha do tempo, com o nome do evento). Por isso
  o `problema_onde` leva os canais também no `dados_cifrados` (`"canais": [...]`, a única coluna que o código antigo
  carrega sem saber o que é), e o `ler` e o `_reler` devolvem as colunas da linha sem nenhuma delas (`_devolver_onde`,
  só na memória): a 1ª gravação do Nexus novo as põe de volta no banco. Sem o Cofre (o espelho não abre), a linha
  fica sem as colunas e é ILEGÍVEL (`onde.sem_colunas`; revisão de 07/12/2026): a dobra não mexe no apontado do ciclo
  nem a conta como limpar (o limpar de verdade tem as quatro em 0, e 0 não é vazio), e a linha do tempo diz "apontou
  onde está o problema (canais ilegíveis aqui)". Sem dado não se inventa. Prova: `tests/test_performance_etm_casos_onde.py`
  (a instância antiga regrava, a releitura devolve; a linha ilegível).
- **Gravar**: `gravar_com(faz)` relê o livro DENTRO da trava (`_TRAVA`), chama `faz(eventos)` sobre o relido e publica o
  que havia mais as linhas novas, num `publicar` só. O livro existente cuja aba não veio é leitura incompleta
  (`GravacaoRecusada`): gravar por cima apagaria tudo. As ações usam o `gravar_com_catalogo(faz)`, o mesmo com
  `faz(eventos, diagnosticos)` devolvendo também os diagnósticos novos: o evento e o diagnóstico que ele aponta vão no
  MESMO `publicar` (o Resolver com diagnóstico novo grava o diagnóstico, o evento `diagnostico` e o `resolvido` juntos).

### O catálogo dos diagnósticos `nexus_etm_casos · dim_diagnostico_caso_etm` (05/12/2026)

O Levi, na rodada 2 da gaveta: digitar um diagnóstico que não existe oferece "Adicionar «nome» como diagnóstico", e o
novo vale para todos, em todas as gavetas. 1 linha = 1 diagnóstico (`id`, `nome`, `registrado_em`, `data_id`, `origem`,
`pessoa_hmac`), **só cresce**: nada se renomeia nem se apaga, porque o id é o que o evento `diagnostico` guarda.
- **Os 4 do app de ETM** (`marcas.DIAGNOSTICOS`, ids 1 a 4) ficam com os mesmos ids (o `nexus_engenharia_etm` e os
  eventos desde 03/12 usam esses números); são reescritos do código a cada gravação (`origem` "app_etm"), e a linha com
  um id fixo nunca troca o nome do código. Os novos ganham o maior id + 1, com `origem` "pessoa", quem criou pelo
  `pessoa_hmac` (regra 8) e quando. O nome vai em claro: é o rótulo da categoria, como na `dim_diagnostico_etm`.
- **Aba no livro dos casos, não livro à parte**: com dois livros, o evento poderia apontar um id que não chegou ao banco.
- **A releitura de quem grava é conferida** (`livro._reler`, `livros.ler_conferido` com o catálogo em `opcionais`, uma
  listagem só para as duas abas): é `LeituraIncompleta` (a rota responde 503 e nada se grava) a listagem que traz menos
  abas do que o /api/workbooks diz E a aba (eventos ou catálogo) que volta com menos linhas do que o `row_count` dela (a
  página curta; revisão da rodada 2, 05/12/2026). Sem isso, com o catálogo de 1 a 6 lido só até o 5, o diagnóstico novo
  pegaria o 6 e a troca (6 linhas por 6) passaria pela trava do crescer-só, trocando o nome que os eventos do 6 apontam;
  nos eventos, a troca com a mesma conta apagaria o que não veio. O catálogo ausente da listagem no livro de antes da
  rodada 2 (só a aba dos eventos) não é erro: é o catálogo vazio, e a aba nasce na 1ª gravação. A tela (`ler`) segue com
  a leitura simples.
- **Nome repetido** (sem diferença de maiúscula, acento ou espaço: `diagnosticos.chave`) usa o existente. A régua é a
  MESMA no servidor e na tela (`chave` do `etm-casos.js`, `novoDe` do `lista-sugestoes.js`): NFKD, sem as marcas de
  acento (categoria Mn), minúscula, sem espaço. Até a revisão da rodada 2 (05/12/2026) o Python jogava fora todo
  caractere fora do ASCII ("Falha ±" era a "Falha" no servidor) e a tela usava o NFD ("Sensor 1º" era outro na tela).
  Criar pede o `novo: true` explícito no pedido (a pessoa escolheu o "Adicionar"): o nome que não está na lista e veio
  sem ele é recusado, para o erro de digitação não virar diagnóstico para sempre. Até 60 caracteres (`NOME_MAX`).
  `diagnosticos.recusa` também recusa criar o nome de chave vazia (só marcas de acento: nunca seria achado de novo e
  cada "Adicionar" gravaria outro igual) e o `SEM_NOME` ("sem nome", o que a gaveta e a linha do tempo mostram para o
  id que o catálogo não conhece; o JSON da gaveta leva o nome vazio nesse caso).
- **O Resolver confere o diagnóstico antes do texto** (revisão da rodada 2, 05/12/2026), na ordem da janela: sem nenhum
  diagnóstico, a recusa é a `DIAG_RESOLVER` mesmo sem o comentário; a `SEM_TEXTO_RESOLVER` só com o diagnóstico resolvido.
- **Ler**: `ler()` guarda 60 s; a falha devolve a última boa com o `erro` (a tela diz e segue); cada pedido ao banco tem
  no máximo 8 s (`PRAZO_S`).
- **O problema escrito** (05/12/2026): o evento `problema` leva o texto (só cifrado) que quem age escreveu no lugar do
  título da OS; na dobra vale no caso em andamento (Sugerido a Em conferência) e o último do ciclo é o `problema_id`
  dele (não muda o estado; o que cai depois do resolvido soma `ignorados`). A `vista.problema` dá o escrito, senão o
  texto do apontado; a frase do cartão e da gaveta e a observação do Criar OS usam essa ordem.
- **O onde na dobra** (07/12/2026): o `problema_onde` vale no caso em andamento (Sugerido a Em conferência); o último do
  ciclo é o `Ciclo.onde` (a tupla dos canais na ordem dos botões; `()` = não apontado). Não muda o estado; o que cai
  depois do resolvido soma `ignorados`; o reaberto começa sem onde e vale o apontado dele. A linha ilegível (sem as
  quatro colunas e sem o espelho que abre) não mexe no `Ciclo.onde` e não é limpar. Os passos antigos não mudam.
- **O caso explica o furo de coleta** (`onde.janelas`, rodada 5): uma janela por ciclo com canal apontado, do 1º dia
  (o incidente da OS pai do ciclo, o `evento_local` da cópia do Fracttal; sem ele, a abertura da OS; com duas pai, a
  data mais antiga; sem OS, a abertura do ciclo) até o "Resolvido em" (o ciclo em andamento, até hoje), os dois dias
  inclusive, no dia de Brasília. O ciclo n>1 (o reaberto) começa no maior entre esse dia e o dia seguinte ao "Resolvido
  em" do ciclo anterior (revisão de 07/12/2026: a mesma OS religada traria o incidente do ciclo 1, e os dias resolvidos
  não são do ciclo novo). O ciclo descartado não explica nada. O lado dos furos (o que vira explicado, o anômalo
  inclusive) está em `nexus/performance/coletas/CLAUDE.md`.
- **Os passos automáticos não são gravados**: a OS nova, a 1ª filha e a conclusão das OS pai saem a cada leitura das
  cópias do Fracttal, com a hora delas. Gravá-los faria duas máquinas do Nexus duplicarem ou sobrescreverem o mesmo
  passo; por isso o `casos.montar` é puro (o mesmo livro e as mesmas cópias dão sempre os mesmos casos).
- **A 1ª gravação é a virada** (abaixo), que espera o OK do Levi.

### A dobra (`casos.montar`)

- A **virada** é o menor `registrado_em` de um `migracao`; sem ela não há caso. Os passos de antes dela vão ao ciclo 0
  (`Caso.antes`, só a linha do tempo). Os passos do Fracttal (`os_criada`, `os_concluida`, `os_cancelada`,
  `filha_criada`) e os do livro entram na ordem do relógio.
- **O automático vale no evento**: uma OS conta como concluída ou cancelada só a partir do próprio passo, nunca pelo
  status de agora (o caso movido à mão para Aberto às 10:00 não volta a Em conferência por uma OS que só concluiu às
  12:00).
- **A regra da conclusão** (`_conclusao`): no Aberto ou Em tratamento, ao menos uma OS pai Concluída e nenhuma aberta (a
  Cancelada não conta para nenhum lado) → Em conferência. Roda no passo da conclusão e também depois do `os_ligada`, do
  `os_desligada` e do `confirmado` com modo `ligar` (ligar uma OS já concluída torna "todas as pai concluídas"
  verdade). O 2º `os_ligada` da mesma OS não roda de novo (senão tiraria de Aberto o caso movido à mão).
- **A OS ligada à mão** que não está na cópia de ETM só gera a conclusão ou o cancelamento (nunca `os_criada`: não abre
  caso). **A OS que está na cópia das filhas** (filha de alguma pai) não gera `os_criada`: é filha, não problema novo, e
  contaria duas vezes (e seguraria a conclusão); vai ao caso pela pai.
- **O `os_ligada` com `origem` `migracao` não roda a regra da conclusão**: no instante da virada quem diz o estado é o
  `estado_para` do `migracao` (o Aberto da virada leva também as concluídas que esperam a Performance, e a regra rodada
  a cada `os_ligada` dependeria da ordem da gravação). O teste fixa as duas ordens.
- **À mão vale sempre** (spec 4.2; I2/R27 da revisão final, 04/12/2026): o `movido` vale sempre que o estado da dobra e
  o `para` estão os dois entre Aberto, Em tratamento e Em conferência, mesmo com o `estado_de` gravado diferente. Quem
  barra a página velha é a ESCRITA (a ação relê o livro dentro da trava: o 409); na dobra, o `estado_de` diferente só
  pode ser um fato do Fracttal que chegou à cópia depois do clique (a filha das 10:00 que só aparece na volta das
  10:25), e ele não desfaz o arrastar aceito. Pelo mesmo motivo, o `confirmado` com modo `ligar` que a dobra refeita
  acha em Aberto, Em tratamento ou Em conferência (a OS de ETM nova de antes dele chegou depois) acrescenta a OS como
  pai, como um `os_ligada`.
- **O que não vale no estado** (o 2º reaberto, o confirmado sem OS num Aberto, o movido de um caso resolvido, ligar a
  OS que já é pai) soma `ignorados` e só vai à linha do tempo.

### As cópias do Fracttal

- **As OS de ETM**: `leitura.py` (seção "ETMs › Casos" da torre).
- **As filhas** (`filhas.py`, spec 4.3): as filhas das OS pai dos casos em andamento e as OS ligadas à mão, lidas por
  trás de **30 em 30 min** (`VALIDADE_S`), só enquanto a tela é usada (as 2 h do `leitura`), declaradas de fundo
  (`fundo:nexus-etm-filhas`, o teto do porteiro para a cota de 200 por minuto da empresa). Disco em
  `<pasta de dados>/performance/etm_filhas.json.gz` (troca de uma vez; outro formato ou ilegível é ignorado); é cache
  do Fracttal, não vai ao banco. A pai encerrada com as filhas todas encerradas e a ligada encerrada não se releem.
  - **Nunca solta o que leu**: o caso que se resolve tira as pais da lista, mas a dobra refaz a história inteira a cada
    vez, e as filhas de ciclos passados não podem sumir da linha do tempo; a OS que falhou fica como estava (o `erro`
    diz quantas). A cópia cresce devagar, de propósito.
  - **A releitura parcial**: depois de gravar um Ligar outra OS ou um Confirmar com modo `ligar`, a ação pede a
    releitura só daquela OS com `carimbar=False`: a hora (`ts`) e o `erro` da cópia ficam como estavam. Carimbada por
    uma OS só, a cópia pareceria nova e o quente adiaria por 30 min todas as outras. É um pedido por clique; se a
    rodada inteira estiver no ar, a parcial cai e a rodada seguinte cobre.
  - **A fonte levanta sem o retrato pronto**: `retrato.pais_e_ligadas` levanta sem a cópia de ETM, sem o cadastro ou sem
    nenhuma leitura do livro, em vez de devolver listas vazias (o `reler([], [])` carimbaria a cópia sem ler nada e a
    tela diria as filhas lidas por 30 min). O laço engole e tenta no minuto seguinte.
- **O retrato** (`retrato.retrato()`): sem a cópia de ETM não há casos (`lido=False`), e com o cadastro fora também não
  (`usina_da_os=None`): montar sem eles devolveria cada caso ao estado da virada. Nunca levanta: `erro` diz o que faltou
  e quem lê decide (a tela, as ações e a página da OS).

### A virada (spec 9)

Toda usina com OS de ETM na história ganha o seu caso, com um `migracao` (`estado_para` = o estado da virada,
`data_id_conclusao` no Resolvido) e um `os_ligada` por OS do ciclo (com o `wid` em `os_id`), num `gravar_com` só, todos
com a mesma hora, sem pessoa e sem texto.
- **A regra** (`virada._caso`): com OS aberta no Fracttal → **Aberto** (Em tratamento se alguma aberta tem filha na
  cópia); o ciclo leva as abertas primeiro e, depois, as concluídas ainda pendentes para a Performance (sem diagnóstico
  nem finalizado, ou em acompanhamento sem o finalizado): fora do ciclo elas nunca seriam encerradas. Tudo concluído e
  alguma pendente → **Em conferência**, só com as pendentes. O resto → **Resolvido**, sem OS no ciclo, com a data da
  última conclusão; **a usina só com canceladas vai a Resolvido** com a data do último cancelamento (para sair da coluna
  dos 30 dias como as outras). A finalizada e a cancelada ficam no ciclo 0. A OS que não liga vai à aba "Sem ligação"
  do ensaio; a sem número entra na conta.
- **As marcações por `wid`**: o `os_id` que o `marcas._evento` grava é o id do Fracttal, não o nº; o `planejar` lê o
  `marcas.estado(...)` pela chave do `wid`.
- **Uma vez só**: o `gravar` relê dentro da trava e recusa se já há um `migracao` ("A virada já rodou em DD/MM"); o
  ensaio avisa na 1ª linha.
- **O ensaio vem antes**: `python ferramentas/etm_virada.py --ensaio <saida.xlsx>` relê o Fracttal (as OS de ETM e as
  filhas das abertas, no máximo 90 pedidos por minuto, `fundo:nexus-etm-virada`), planeja e grava a planilha; nada vai ao
  banco. **O `--gravar` só roda com o OK do Levi**, com o ensaio e a planilha mostrados a ele (dado novo no banco e
  livro para sempre).
- **O `--gravar` recusa com aviso** (a filha que não veio faria um Em tratamento virar Aberto; os setores que não vieram
  mudam quais OS a cópia tem): roda-se de novo. Antes de desistir, a ferramenta relê **só as pai que falharam**, mais
  duas vezes, com 1 min entre elas (`FILHAS_TENTATIVAS`, `FILHAS_ESPERA_S`; o `filhas.reler` devolve as `falhas`): na
  1ª virada de verdade, 04/12/2026 às 08:23 e às 08:26, uma pai (a 70ª de 79) voltou 429 no fim da rajada, logo depois
  da leitura das OS de ETM (a cota de 200/min é da empresa e o App de Campo usa a mesma de manhã); relida sozinha, veio
  na hora. Reler as 79 de novo (a tentativa das 08:32) enchia a cota outra vez. **Confere depois de gravar**: relê o livro, dobra pelo `montar` com as
  mesmas cópias e compara usina a usina com o plano (`virada.conferir`); cada divergência sai numa linha e a ferramenta
  termina com código 1.
- **O instante da virada é a hora da foto do Fracttal** (I1/R26 da revisão final, 04/12/2026): o `preparar` da
  ferramenta toma o `t0` ANTES de reler e o `virada.gravar(plano, quando=t0)` grava todos os eventos com ele (sem fuso,
  recusa). Com a hora da escrita, a OS criada entre a foto e a gravação caía no ciclo 0 e nunca abria caso; com o `t0`
  ela dobra depois da migração, como passo do Fracttal.
- **O roteiro da subida, nesta ordem** (I5/R30 da revisão final, 04/12/2026):
  1. **Antes do push**, no servidor, com o `.env` dele (o banco e o Fracttal de verdade): `python
     ferramentas/etm_virada.py --ensaio <saida.xlsx>`, a planilha mostrada ao Levi e, com o OK dele, `python
     ferramentas/etm_virada.py --gravar`. O código velho que ainda roda no servidor não lê o `nexus_etm_casos` (ignora o
     livro novo): gravar antes não muda nada para quem usa a tela velha, e o código novo já sobe com os casos prontos.
     Subir antes deixaria a tela dizendo "Os casos começam na virada, que ainda não rodou." até a gravação.
  2. **Push para a main** (o servidor puxa sozinho) e conferir o `/saude` (a versão nova no ar); depois abrir Performance
     › ETMs.
  3. **Se o `--gravar` recusar, NÃO subir**: rodar de novo até gravar. A conferência que termina com código 1
     (divergência entre o livro e o plano) também segura o push até cada linha estar entendida.
  4. Depois do reinício, a **cópia das filhas no servidor começa vazia** (`<pasta de dados>/performance/
     etm_filhas.json.gz` ainda não existe lá): a 1ª rodada vem no 1º uso da tela (`filhas.manter_quente`, só com a tela
     em uso) e, até ela terminar, a tela diz "As OS filhas ainda estão sendo lidas: um caso pode aparecer em Aberto em
     vez de Em tratamento.". É esperado, não falha; a virada não depende dessa cópia (o `--gravar` lê as filhas ele
     mesmo).

### Bordas conhecidas

- Um `reaberto` ou um `apontado` repetido que caia depois de um `resolvido` (duas máquinas, a mesma pessoa em duas abas)
  abre um ciclo novo: a dobra não sabe de qual clique veio. Quem evita o duplicado é a ação, que decide sobre o livro
  relido dentro da trava.
- A conclusão cujo `fim_iso` é só o dia (o `os_equipe._cartao` não traz a hora) e cai antes da hora da virada, no mesmo
  dia, vai ao ciclo 0: o caso fica em Aberto até o próximo evento. (A `atividade_iso` do mesmo dia dá a hora quando
  existe, `casos._quando_fim`.)
- O "Finalizado pela Performance" nas OS do ciclo ao resolver (spec 6.1) não está nesta entrega: o Resolver grava só o
  `resolvido` do caso.

Prova: `python -m pytest -q tests/test_performance_etm_casos_livro.py tests/test_performance_etm_casos_fluxo.py
tests/test_performance_etm_casos_mover.py tests/test_performance_etm_casos_filhas.py
tests/test_performance_etm_casos_acoes.py tests/test_performance_etm_casos_virada.py
tests/test_performance_etm_casos_vista.py tests/test_performance_etm_casos_onde.py tests/test_coletas_furos_etm.py`
(banco falso; o apoio em `tests/etm_casos_apoio.py`) e, para a tela, os da seção da torre.

## Clima e risco (06/10/2026): alertas públicos por usina, só leitura

Usinas 360° → Clima e risco (`/t/campo/clima`; até 24/11/2026 na Performance, em `/t/performance/clima`, que responde
308). O Levi trouxe o pacote `gridco_meteo` (referência, fora do
repositório) e escolheu (06/10) começar pelos **alertas**: avisos do INMET, focos de queimada do INPE e risco de fogo do
INPE, todos públicos e de uso livre. A tela cruza isso com as usinas em operação do cadastro e se atualiza sozinha
(recarrega a cada 60 s; o que vai à rede é decidido pelo cache, não pela recarga). A **página de cada usina**
(`/t/performance/clima/usina/<id>`, 07/10) acrescenta a irradiação diária da NASA POWER (ver abaixo); a tela principal nunca
chama a NASA.

**Fonte por extenso, de um lugar só (09/10/2026, Levi, olhando o bloco "Fontes" do mapa: "Quero as fontes por extenso também, não
só sigla").** O nome de cada fonte mora em `fontes.NOMES` e sai por `fontes.extenso()`: "Instituto Nacional de Meteorologia
(INMET)", "Instituto Nacional de Pesquisas Espaciais (INPE)", "Prediction Of Worldwide Energy Resources, projeto da NASA (NASA
POWER)" e "Instituto Brasileiro de Geografia e Estatística (IBGE)". A lista, a página da usina, o mapa (fontes, legendas, dicas,
rodapé) e o modo TV escrevem por ele: no Python, `visao.NOME_LONGO` e `visao.ROTULO_DA_FONTE` (a linha de cada fonte começa pelo
nome por extenso, "... (INMET) · avisos: lido às ..."); nos templates da torre, `fonte_nome.<fonte>` (context processor de
`clima_tela.py`) e, no mapa, `v.nomes`. O qualificador dos números da faixa também ("avisos do ... (INMET): parcial"). A sigla
sozinha só fica em mensagem de erro e no log (a linha da fonte que a mostra já começa pelo nome). `tests/test_clima_nomes.py` falha
se o nome por extenso aparecer escrito à mão em outro arquivo do `nexus/` e confere, nas telas, que a primeira sigla vem com o nome.
A citação que a NASA pede ("NASA LaRC POWER") continua no rodapé da página da usina.

**A tela (leitura rápida, aprovada pelo Levi em 07/10/2026; didática desde 09/10/2026), na ordem:** cabeçalho (filtro de
cliente, "atualizada às HH:MM"); **faixa de 4 números** (Agir agora, Atenção, Sem alerta, Cobertura), cada nível com "O que
fazer" quando tem usina (com zero ou com "—" não diz nada); **Agir agora**, um cartão por usina
(pílula, frase principal, "Quando:", "O que pode acontecer" e "O que conferir" do motivo principal, os outros motivos e o
"Também"); **Por estado**, uma grade de 27 quadrados (cada quadrado é um estado, não é um mapa; o número é de usinas com alerta
no estado e a cor, a do pior nível); **De onde vêm os dados** (de quando é cada um); **Atenção**, a tabela usina x "Por quê" x
avisos x fogo a até 5 km x os quatro dias do risco de fogo (as 20 primeiras; "Ver todas (N)" é `?todas=1`); **Entenda os
alertas**, desde 05/11/2026 na exclamação amarela do título (`explica`, `_explica.html`; era a seção do pé, com o link "Como ler esta tela") (os três níveis da tela com o que fazer, os níveis do INMET, foco, risco de fogo com a escala, os eventos que estão
valendo agora e, recolhidos, os outros que o INMET publica). A grade de estados e a tabela rolam DENTRO da caixa em 375 px,
nunca a página. Cada cartão e cada linha levam à página da usina.

**Didática (09/10/2026, Levi: "estou achando um pouco limitado e pouco entendível para um leigo, deixe mais didático").** A tela
dizia o QUE havia ("Tempestade · vermelho", "1,00") e não o que quer dizer nem o que conferir, e repetia o mesmo aviso (três
"Baixa Umidade" numa usina). Regras:
- **Os textos moram em `clima/explica.py`, uma vez só** (a lista, a página da usina e o mapa leem dali): o que é cada evento, o
  que pode acontecer NA USINA e o que conferir (nunca ordem de serviço nem procedimento de segurança, que são do HSEQ e do
  supervisor); evento que o INMET publicar e não estiver lá cai no texto genérico e continua aparecendo. Todo evento de
  `alertas.EVENTOS_QUE_ESTRAGAM_USINA` tem texto próprio (teste).
- **Nível pela palavra do INMET, nunca pela cor** (Perigo Potencial, Perigo, Grande Perigo, com o que cada um quer dizer); a
  cor fica no desenho.
- **Avisos iguais juntos:** `visao.agrupar_avisos` (mesmo evento e mesmo nível: a janela vai do primeiro início ao último fim,
  com quantos são) e `visao.por_evento` (o mesmo evento em níveis diferentes vira um: o nível mais alto, a janela de todos e
  quando vale cada nível no balão). O cartão tem UM motivo por evento que manda agir; os outros níveis vão para o "Também".
- **Motivo resumido** (`visao.motivo_curto`): fogo perto, os eventos (os que mandam agir antes) e o risco de fogo alto, cortado
  nos dois primeiros com "e mais N". É a coluna "Por quê" da Atenção e o motivo da tabela do mapa. Desde 27/10/2026 (Levi, na
  tabela do mapa: "quero mais resumido e direto, sabemos que é perigo potencial"), o aviso de Perigo Potencial vai só com o nome
  do evento ("Baixa umidade"); Perigo e Grande Perigo seguem escritos ("Vendaval (Grande Perigo)"); o que vai começar diz quando,
  com a hora curta ("Onda de calor a partir de 08/10 15h").
- **Risco de fogo em palavra** (Mínimo, Baixo, Médio, Alto, Crítico) na célula; o número do INPE e o dia ficam no balão. Os dias
  com o nome que se fala (`visao.dias_amigaveis`: "hoje", "amanhã", "sáb 11/10"; "ontem" com o arquivo de ontem); os rótulos
  internos "D+1" seguem em `rotulos_dos_dias` para as regras de frescor.
- Célula da Atenção que leu e não achou diz com palavra ("nenhum", "não"); sem leitura continua "sem leitura".

| Fonte | O que traz | Cache | Endereço (troca por `NEXUS_CLIMA_*_URL`) |
|---|---|---|---|
| INMET avisos | JSON `{hoje, futuro}`; cada aviso com evento, severidade, início, fim e polígono (texto de JSON) | 30 min | `apiprevmet3.inmet.gov.br/avisos/ativos` (não documentado oficialmente) |
| INPE focos | CSV de 10 em 10 min (`lat,lon,satelite,data`, hora em UTC); vale a última hora = os 6 últimos arquivos | 10 min | `dataserver-coids.inpe.br/queimadas/queimadas/focos/csv/10min/` |
| INPE risco de fogo | GeoTIFF por dia, `RF.PREV.T0..T3.tif` (hoje e D+1 a D+3), 0 a 1, pixel de ~1 km | 6 h se o T0 é o de hoje (sai ~06:30); **15 min enquanto não é** (pela data do arquivo, em Brasília: lido às 05:00, o arquivo de ontem não fica até as 11:01) | `dataserver-coids.inpe.br/.../riscofogo_meteorologia/previsto/risco_fogo/RF.PREV.T{d}.tif` |
| NASA POWER (só a página da usina) | JSON `properties.parameter.ALLSKY_SFC_SW_DWN` = {AAAAMMDD: kWh/m²/dia} (GHI), `-999` = não publicado | **12 h por usina** (um cache por usina; uma busca por vez em cada) | `power.larc.nasa.gov/api/temporal/daily/point?...` (`NEXUS_CLIMA_POWER_URL` leva `{lat}`, `{lon}`, `{inicio}`, `{fim}`) |
| NASA FIRMS (10/10/2026) | 4 CSV de focos ativos da América do Sul (VIIRS S-NPP, NOAA-20, NOAA-21; MODIS Aqua/Terra), as últimas passagens (24 a 40 h), com FRP e confiança; colunas lidas pelo NOME | **30 min**; a releitura pergunta com HEAD e só baixa o arquivo cujo ETag mudou | `firms.modaps.eosdis.nasa.gov/data/active_fire/...` (`NEXUS_CLIMA_FIRMS_URL` = a base; `fontes.FIRMS_ARQUIVOS` vão depois dela) |
| SARAH-3 (ETMs › Satélite, 02/12/2026; não é do Clima) | JSON horário `hourly.shortwave_radiation` em W/m², média da hora ANTERIOR (a das 00:00 é do dia anterior), `timezone=auto`; ~2 dias de atraso; o dia só vale com dado até as 20h locais | 6 h por usina e período | `satellite-api.open-meteo.com/v1/archive?models=eumetsat_sarah3` (o `customer-` com `apikey`; `NEXUS_SATELITE_OPENMETEO_URL`) |
| INPE GL (ETMs › Satélite, 02/12/2026; não é do Clima) | binário diário 1800 × 1800 int16 little-endian, 1ª linha ao norte (lat 21,96), lon -100 a -28, passo 0,04°; × 0,0024 = kWh/m²; 0 = sem dado; 404 = dia não publicado | memória e disco (o que não muda mais) | `ftp.cptec.inpe.br/goes/goes19/rad_solar/irradiancia_glb_media_diaria_bin/AAAA/MM/S11167031_AAAAMMDD0000.bin` (Range de 2 bytes, responde 206; `NEXUS_SATELITE_INPE_URL`) |

O código (sem Flask) está em `nexus/performance/clima/`: `geometria` (ponto em polígono e haversine), `geotiff` (leitor do
COG), `fontes` (os quatro clientes), `alertas` (as regras e os níveis), `leitura` (cache por fonte; o da NASA, por usina),
`irradiacao` (a série de 30 dias, o mês até agora e a geometria do gráfico), `usinas` (cadastro), `explica` (o que cada alerta
quer dizer, em linguagem de quem não é da meteorologia), `visao` (o que a tela e a página da usina escrevem). As rotas são de
`nexus/torres/performance/clima_tela.py`; o CSS, `nexus/static/clima.css`. Provas da didática: `tests/test_clima_explica.py`.

**Regras que custaram caro**
- **O Pillow não abre o GeoTIFF do INPE.** É um COG de 64 bits (BitsPerSample 64, LZW, tiles de 256, 8699 x 8899): o plugin
  TIFF do Pillow só tem modo para float de 32 bits (`UnidentifiedImageError`, "unknown pixel mode", medido com o 12.2), e
  rasterio e shapely estão vetados (sem dependência nova). `geotiff.py` lê só o cabeçalho e a tile de cada usina, por `Range`,
  e decodifica o LZW (bytes idênticos aos do Pillow nas 1190 tiles do T0). **Desde 16/11/2026 o LZW de cada tile vai
  primeiro ao libtiff do Pillow, em C** (`geotiff._lzw_rapido`: o fluxo da tile embrulhado num TIFF mínimo de 8 bits, uma
  faixa só), e o decodificador de Python (`_lzw_python`) fica de reserva (o Pillow sem o libtiff, o fluxo curto ou com
  código inválido) e é quem diz o erro. Medido nas 172 tiles reais que o Clima lê frio: bytes idênticos, 0,43 s contra
  5,0 s; o Clima frio gastava 4,8 dos 6,2 s de processador da tela no LZW, e esfria a cada deploy e a cada 6 h. Aceita **só o formato medido**
  (little-endian, tiles, LZW sem predictor, float64, EPSG:4326, PixelIsArea, escala + tiepoint no canto); o que mudar vira
  `GeoTiffErro` dizendo o que achou, e a tela diz que o formato do INPE mudou. Custo medido (160 usinas, 4 dias em paralelo):
  ~7 s e ~4,6 MB na leitura fria, uma vez a cada 6 h (ou quando o conjunto de usinas muda).
- **O arquivo do INPE troca todo dia, às ~06:30, e o leitor sabe disso:** o cabeçalho (os offsets das tiles) é de um arquivo, e
  as tiles saem por `Range` com `If-Range` = o Last-Modified da 1ª resposta. Se o arquivo mudar no meio, o servidor manda o
  novo inteiro (200) e o leitor levanta `GeoTiffErro` ("foi trocado no meio da leitura"), em vez de decodificar a tile de um
  arquivo pelos offsets de outro (lixo ou, pior, um número plausível de outro dia). Conferido ao vivo: o servidor do INPE
  responde 206 ao `If-Range` com o Last-Modified exato. Sem Last-Modified a leitura funciona, e a fonte fica em atenção.
- **Pixel sem dado (-999):** o INPE não calcula onde não há vegetação (cidades, água e, às vezes, a própria usina: 1 de 40
  coordenadas de referência). Vale o MAIOR valor do quadrado de 5 x 5 pixels (~2 km), com a nota "entorno"; se nem o
  entorno tem dado, "sem dado (sem vegetação no entorno)" (não é alerta, e a tela lista essas usinas). Valor NEGATIVO que
  não é o nodata (-999) também é "sem dado", só naquele ponto (`GeoTiff.piso`): vale o entorno, e o dia não cai. Uma usina
  fora da grade do INPE nos quatro dias entra na mesma lista, com o motivo "fora da grade do INPE".
- **Faixas do risco de fogo** (as do `config.ALERTA` do pacote): mínimo < 0,15 ≤ baixo < 0,4 ≤ médio < 0,7 ≤ alto ≤ 0,95 <
  crítico; o valor é arredondado a 9 casas antes de comparar (o 0,70 em double pode chegar 0,6999999999999). Valor ACIMA de 1
  derruba o dia: uma escala trocada (0 a 100) acenderia o "crítico" em toda usina.
- **A borda do polígono conta como dentro** (o `contains` do shapely a exclui): um aviso que encosta na usina vale.
- **Os quatro níveis da usina, regra em `alertas.py`** (três em 07/10/2026; o quarto, Acompanhar, em 10/10/2026). Os casos que os
  criaram: em 06/10, na seca, 145 das 154 usinas apareciam "com alerta" e só 3 pediam ação; em 10/10 (Levi, olhando o mapa: "está
  tudo vermelho ou amarelo, tudo está em risco, quando tudo está em risco nada está em risco") a Atenção ainda pegava 151 das 154:
  53 por baixa umidade com risco de fogo, 48 por tempestade só em Perigo Potencial, 31 só pelo risco. Era a REGIÃO, não a usina.
  **Agir agora** (vermelho) = foco a até 5 km na última hora (é evento, não previsão); OU aviso do INMET "Grande Perigo" de
  qualquer evento; OU aviso "Perigo" de tempestade, chuvas intensas, acumulado de chuva, vendaval, ventos costeiros ou granizo
  (comparados sem acento, sem caixa e pelo nome inteiro). **Atenção** (amarelo) = o fogo PERTO: fogo visto pela NASA a até 5 km
  nas últimas 24 h; OU risco de fogo crítico HOJE ou AMANHÃ (pelo rótulo do dia: com o arquivo de ontem, "Hoje" e "D+1") com fogo
  a até 10 km (da NASA nas últimas 24 h, ou do INPE na última hora, "agora"). **Acompanhar** (azul, `--cl-regiao` = `--info`) = a
  condição da região, nada perto da usina: qualquer outro aviso, em vigor ou futuro (Perigo Potencial de qualquer evento; Perigo
  de evento fora da lista, como baixa umidade e onda de calor, que nunca some), OU risco de fogo alto ou crítico em algum dos
  quatro dias sem fogo perto. **Sem alerta** = nada disso, com as fontes lidas. Com o dado de 10/10: 3 agir, 27 atenção, 124
  acompanhar (o fogo a até 10 km com risco crítico pega 18 das 27; a 25 km seriam 62, o que voltaria a pintar tudo). De que fontes
  cada número depende (`visao.FONTES_DO_NIVEL`): agir = avisos e focos; atenção = focos, risco e NASA (não os avisos); acompanhar
  = avisos e risco; sem alerta = as quatro. A grade por estado conta só os alertas (agir e atenção): a condição da região não
  pinta o estado. Na lista, o Acompanhar é uma seção própria: o resumo do que pesa (`visao.resumo_da_regiao`, uma pílula por
  evento e nível e a do risco de fogo, com quantas usinas) e a tabela inteira recolhida em "Ver as N usinas" (a mesma macro
  `matriz` da Atenção, com as linhas `cl-lin--regiao`). Aviso futuro conta (a tela diz quando começa). Dentro de cada nível, a
  ordem é a gravidade que já existia (3 = Grande Perigo, foco, risco crítico ou fogo forte; 2 = Perigo, risco alto, fogo da NASA ou
  fogo a 10 km com risco crítico; 1 = Perigo Potencial) e, no empate: tem foco, mais tipos de alerta, fogo mais perto, aviso mais
  grave, nome. Risco médio não é alerta. Com o arquivo de ontem do INPE (lido
  antes das ~06:30) o dia "Ontem" ainda conta como um dos quatro (a fonte já está em atenção e o rótulo diz o dia certo).
- **A tela não pode parecer "tudo bem" quando a fonte não foi lida inteira** (revisão de 06/10/2026). Fonte fora: a última
  leitura boa é servida com o erro e a hora ("INMET fora agora; última leitura boa às HH:MM"), nunca como fresca; sem leitura
  boa, o número é "—" (nunca 0). "Sem alerta" só é contado com as três fontes lidas (senão "—" e "não dá para dizer"); "Agir
  agora" vive de avisos e focos, "Atenção" de avisos e risco de fogo, e cada um só vira "—" quando NENHUMA das suas fontes foi
  lida. Seção vazia sem ter lido o que ela usa NÃO diz "nenhuma usina para agir agora": diz "Sem leitura de X: não dá para
  dizer que não há alerta" (só das fontes que ELA usa: o risco de fogo velho não tira o "agir agora"). A nota separa "Lendo
  agora: X" (a fonte ainda está sendo lida pela primeira vez; a tela volta em 10 s, não em 60) de "Os números da faixa e as
  listas não incluem: X" (a fonte está fora). Fonte lida só em parte (aviso sem polígono, arquivo de focos que falhou,
  linhas ilegíveis, dia do risco sem leitura), velha ou com o dado atrasado (focos parados há mais de 30 min, previsão de
  outro dia, sem Last-Modified) fica em atenção, nunca "ok": os números da faixa que dependem dela repetem o qualificador
  ("INMET: parcial", "focos: arquivos até 14:10", "INMET: dado de HH:MM") e, quando o número é 0, ficam âmbar em vez de
  verdes; na matriz, a célula de uma fonte sem leitura diz "sem leitura" (o "—" é "li e não há"). Uma
  fonte que "lê" mas não entende nada é erro, não "0": focos com todas as linhas ilegíveis, ou INMET com avisos e nenhum
  localizável, caem na última leitura boa com o erro. Depois de uma falha, 60 s sem insistir; uma busca por vez (quem chega
  no meio recebe a última boa, sem esperar a rede); cada falha vai ao log (WARNING `clima: <fonte> fora: <motivo curto>`,
  uma linha por falha, sem dado de usina), e uma busca interrompida (Ctrl+C) solta a trava.
- **Irradiação diária: NASA POWER (07/10/2026).** Escolhida pela medida contra as ETMs de 40 usinas (maio a setembro/2026, 2.642
  dias válidos): erro mediano de 7,4% no dia e de 3,9% no mês, 84% dos meses dentro de 10%; melhor que o satélite cru do
  Open-Meteo (5,7% no mês), grátis, sem chave e de uso livre (citar "NASA LaRC POWER"). A grade é de cerca de 50 km: vale para
  o total do mês e para achar ETM fora, não para analisar uma hora; revalidar de outubro a março (a medida é de seca).
  Formato conferido ao vivo: `properties.parameter.ALLSKY_SFC_SW_DWN` com chaves AAAAMMDD, a unidade em
  `parameters.ALLSKY_SFC_SW_DWN.units` ("kW-hr/m^2/day") e `header.fill_value` -999. **A NASA atrasa uns 5 dias** (em 07/10, o último
  dia era 02/10) e o que não saiu vem -999, que aqui é `None`, NUNCA zero; também vem um -999 ISOLADO no meio da série (visto em
  07/09), que é buraco: parte a linha do gráfico e a soma do mês diz quantos dias faltaram. Um fim no futuro ela corta em hoje;
  data ou latitude inválida volta HTTP 422. Formato diferente (não JSON, sem a série, data fora de AAAAMMDD, valor que não é
  número, fora de 0 a 15 kWh/m²/dia, unidade que não é kWh/m²/dia, outro valor de preenchimento) é erro explícito, nunca número lido do jeito
  errado. A coordenada vai no pedido com 2 casas (~1 km: a posição exata da usina não precisa chegar a um servidor de fora) e
  nunca aparece na página nem no log. Só a página da usina chama (um pedido por usina, 12 h de cache, os 40 dias que terminam
  hoje), com última leitura boa servida com a hora e 60 s sem insistir depois de falha, como as outras fontes.
- **A página da usina:** cabeçalho (nome, cliente, UF, nível), os alertas dela (por que agir, avisos com a vigência, foco, risco dos
  quatro dias), a irradiação (gráfico SVG feito no servidor com a conta do desenho aprovado, mês até agora com "até que dia a
  NASA publicou" e quantos dias faltaram no meio, tabela dia a dia recolhida) e as fontes com a hora de cada uma. O que a NASA
  ainda não publicou é uma FAIXA no fim do gráfico, nunca uma queda a zero. Usina que não existe: 404; sem coordenada ou com
  coordenada fora do Brasil: 200 dizendo o que falta, sem ir a fonte nenhuma. NASA fora ou com formato diferente: a página
  responde e os alertas seguem.
- **Comparação com a ETM: próxima etapa (investigado em 07/10/2026, só leitura da API de dados).** O GHI medido da usina EXISTE:
  a coluna `GHI (kWh/m²)` é a mesma nas abas por usina de `bd_thopen` (108 abas) e `bd_performance` (63), gravada pelo
  coletor com o GHI integrado no dia da estação (`docs/api-pv-operation.md`: `day_meteo` hoje, `custom_query meteo` nos dias
  passados), em kWh/m² por dia. A coluna e a unidade são certas (a coluna do IPOA, ao contrário, muda de nome: `IPOA (kWh/m²)`,
  `... DEF`, `... ETM`). O que NÃO é certo é a **ligação usina do cadastro x aba**: no `bd_performance`, nenhuma das 136 chaves
  ligadas do de-para (o código com prefixo do cliente, no formato `XXXX-ABC100`) é o nome de uma aba, e o nome da usina na Base UFV
  só é o de uma aba em 17 de 122; no `bd_thopen`, 79 das 89 chaves ligadas são o nome exato de uma aba e 10 não (o nome com
  número no de-para e a aba sem ele, ou o contrário), e 5 usinas têm duas chaves. Sem a ligação a tela NÃO compara: um "conferir a
  ETM" na usina errada seria pior do que nenhum. Para fechar: guardar no de-para (ou numa decisão da tela Ligações) a aba do GHI
  de cada usina; o resto é barato (a coluna, a unidade e o limite de 10% já estão decididos). Dado a ter em conta: o dia de hoje
  é parcial, e a leitura vazia, zero ou acima de 12 kWh/m² não vale.
- **Hoje, D+1, D+2 e D+3 pela data do calendário:** a data do arquivo (Last-Modified, em Brasília) mais k. Com o arquivo de
  ontem (lido antes das ~06:30), o T0 é "Ontem" e o T1 é "Hoje": chamar de "Hoje" a previsão de ontem seria mentir sobre o dia.
- **Usinas e coordenadas** vêm do cadastro (`nexus/cadastro/`): em operação, latitude e longitude cifradas e abertas só no
  processo do Nexus. A coordenada **nunca** vai à tela, ao log nem ao `repr` da usina (a única saída dela é o pedido à NASA, com 2
  casas). Usina em operação sem coordenada
  utilizável, ou com coordenada fora do Brasil (0 e 0, sinal ou latitude e longitude trocadas), aparece numa linha própria:
  nunca some. O risco de fogo é lido para TODAS as usinas com coordenada (o cache vale pelo conjunto de pontos); o filtro
  por cliente é só da tela.
- **O texto do aviso é de terceiros:** só entra escapado, e a cor do aviso nem é lida. Aviso sem polígono utilizável é
  contado e dito na fonte (atenção), não some. O mesmo aviso nas duas listas (`hoje` e `futuro`) conta uma vez; a chave é
  (id, polígono, início, fim), porque o mesmo id com polígono ou vigência diferente é OUTRO aviso. Início e fim vêm em horário
  de Brasília (UTC-3, sem horário de verão desde 2019) e sem fuso no texto; uma data sem hora no FIM vale até 23:59:59 daquele
  dia, e não até 00:00.
- **Focos:** a hora vem da coluna `data` (UTC), não do nome do arquivo (satélite polar chega atrasado); sem arquivo novo há
  mais de 30 min, a fonte fica em atenção, assim como arquivo que falhou ou linha ilegível (contadas e ditas). Um foco é um
  pixel com fogo detectado, não um incêndio confirmado.
- **Nenhum teste vai à rede:** `leitura.usar_sessao` e `leitura.usar_relogio` injetam a sessão falsa e o relógio; com
  `TESTING` e sem sessão injetada a fonte diz "sem fonte nos testes". O COG dos testes é montado no próprio teste
  (`tests/clima_cog.py`: contêiner à mão, LZW comprimido pelo Pillow), sem binário no repositório; a NASA é
  `tests/clima_power.py` (a série inventada, no formato real medido) e a tela e a página da usina dividem o mundo inventado de
  `tests/clima_mundo.py`. Teste sem `NEXUS_ARMAZEM_LOCAL` se recusa a abrir o cadastro de verdade.

**Fase 1 só lê, e nada é gravado no banco.** Histórico de aviso, foco ou risco seria fato novo da governança de dados
(`nexus/dados/CLAUDE.md`: entra primeiro no catálogo, com grão e dimensões): é outra fase.

**Fase 2 (fora desta entrega) e por quê:** a irradiação DIÁRIA por usina entrou em 07/10 pela NASA POWER (grátis, sem licença
a decidir); continuam fora a previsão de vento, chuva e convecção, os testes T1 a T5 de confiabilidade do POA e do GHI e a
substituição de ETM do `gridco_meteo`, que dependem do Open-Meteo, cuja API grátis é só para uso não comercial. Antes de ligar
isso, decidir a licença: plano pago, ou servidor interno do Open-Meteo (ERA5 e previsão, uso comercial livre) mais o CAMS/SoDa
para a radiação de satélite. Cada troca de fonte pede recalibrar os parâmetros. A comparação com a ETM de cada usina também é
próxima etapa (ver "Comparação com a ETM", acima).

**Fogo das últimas 24 h: NASA FIRMS (10/10/2026).** Levi trouxe um roteiro de outra conversa ("Integrar NASA FIRMS ao
monitoramento de incêndio das usinas") e pediu: "veja se é viável para o que fazemos agora, se sim melhore e inclua coisas no
mapa". Viável, de graça e SEM chave: os arquivos públicos de focos ativos da América do Sul, um por satélite. O roteiro foi
adaptado ao que esta tela é (só leitura, cache por fonte, os três níveis aprovados):
- **Por que vale:** o foco do INPE conta só na última hora (os arquivos de 10 min): um fogo visto às 13h30 some da tela às 14h30,
  queimando ou não, e o satélite polar só volta umas 12 h depois. O FIRMS guarda as últimas passagens com a FORÇA (FRP, MW) e a
  CONFIANÇA de cada foco, que o INPE não publica. Para os satélites polares os focos são os MESMOS do INPE (o FIRMS não detecta
  mais; ele qualifica).
- **A regra (alertas.py):** fogo da NASA a até 5 km nas últimas 24 h é **Atenção** (nunca "Agir agora" sozinho: agir continua sendo
  o foco da última hora do INPE). Dentro da Atenção, o fogo forte (20 MW ou mais) ou a até 2 km com confiança nominal ou alta pesa 3
  na ordem, o resto 2. Fraco < 5 MW <= médio < 20 MW <= forte (na seca de 10/10/2026: mediana de 6 MW, 90% abaixo de 25 MW).
- **A confirmação:** o foco do INPE que manda agir ganha, na prova, "confirmado pela NASA (VIIRS NOAA-20, confiança alta, força 35 MW
  (forte))" quando há foco da NASA a até 1 km e 1 h dele; sem ele, "ainda sem confirmação dos satélites da NASA (eles passam perto das
  13h30 e da 01h30)". O mesmo fogo confirmado não se repete no "Também".
- **A própria usina:** foco (do INPE ou da NASA) a até 400 m do ponto da usina leva "pode ser a própria usina (reflexo do sol nos
  módulos ou telhado quente); confira antes de acionar" (o FAQ do FIRMS cita telhado metálico e reflexo solar). NÃO tira o nível: fogo
  dentro da usina também existe. O roteiro mandava excluir; aqui marca.
- **Honestidade:** a NASA é a quarta fonte do painel e entra no "Sem alerta" (a faixa diz "nas quatro fontes lidas"). Sem a leitura
  dela a usina NÃO fica cinza (o agir e o resto da atenção não dependem dela): o verde vira "sem alerta nas fontes lidas", a faixa
  qualifica ("sem leitura de fogo das últimas 24 h da ... (NASA FIRMS)") e a célula "Fogo a até 5 km" diz "não na última hora". A
  escolha é de propósito: até a T.I. liberar `firms.modaps.eosdis.nasa.gov`, o servidor não lê a NASA, e o mapa inteiro cinza
  esconderia o que as outras três fontes sabem. Sem foco novo há 18 h (as passagens são às ~13h30 e ~01h30, o dado chega em até
  3 h), a fonte fica em atenção ("passagens até ..."); satélite que não veio é "parcial".
- **O formato (medido em 10/10/2026):** VIIRS `latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,satellite,confidence,
  version,bright_ti5,frp,daynight` (satélite N, N20, N21; confiança low/nominal/high); MODIS com `brightness`/`bright_t31` no meio
  (satélite A/T; confiança 0 a 100: < 30 baixa, < 80 nominal). A hora é UTC (`acq_date` + `acq_time` HHMM). As colunas são achadas
  pelo nome; faltou uma das lidas, `FonteErro`. Só a caixa do Brasil fica na memória (~100 mil focos em 40 h na seca, ~20 MB); a
  janela de 24 h é de quem usa (`alertas.focos_nasa_24h`), e o índice das 24 h sai uma vez por leitura e por 5 min
  (`visao.indice_nasa`). **O servidor da NASA IGNORA o If-None-Match e o If-Modified-Since** (200 com o arquivo inteiro, conferido
  ao vivo): a releitura faz um HEAD por arquivo e só baixa o que mudou (4 HEADs em 0,25 s; a leitura fria, 4 arquivos em paralelo,
  ~9 MB em ~3 s).
- **O mapa:** os focos da NASA a até 25 km de alguma usina (o que interessa e o peso: 25 km pegam uns poucos milhares dos ~50 mil
  do Brasil), um ponto por detecção, o tamanho pela força (3 caminhos `mp-na-fraco/medio/forte`), numa cor própria (`--cl-nasa`,
  rosa-avermelhado: não é o laranja da última hora nem o vermelho do agir), ATRÁS dos focos do INPE e dos anéis. O botão "Focos"
  liga e desliga as duas camadas. A legenda tem a seção "Fogo nas últimas 24 h" com a contagem (a até 25 km e a até 5 km) e o que é
  a força; a dica da usina tem a linha da NASA; a tabela, o motivo ("Fogo a 3,0 km há 6 h").
- **Fora desta entrega, e por quê:** o histórico por usina (VIIRS desde 2012, MODIS desde 2000, para planejar roçagem e aceiro antes
  do pico) precisa da API por área com MAP_KEY (grátis, pedida com o e-mail de quem for dono) ou do download em lote, e de guardar no
  banco: é fato novo da governança de dados (catálogo antes). A máscara de fontes de calor fixas (olaria, indústria) precisa desse
  histórico. O vento contra a usina depende da decisão de licença do Open-Meteo (ver "Fase 2"). O relatório diário das 7h é outra
  entrega.
- **Ao vivo (10/10/2026, 00:45, seca, 154 usinas):** 48.632 focos da NASA no Brasil nas últimas 24 h; 9 usinas com fogo a até 5 km
  (4 forte, 5 médio), todas já em Atenção por outro motivo (baixa umidade e risco de fogo): a faixa ficou a mesma (3 agir, 151
  atenção), e o fogo virou o primeiro motivo delas.
- Prova: `tests/test_clima_firms.py` (o leitor, o HEAD, a regra, a confirmação, a própria usina, a honestidade, a camada e as telas).

**Servidor da T.I.:** precisa de saída para `apiprevmet3.inmet.gov.br`, `dataserver-coids.inpe.br`, `power.larc.nasa.gov` e, desde
10/10/2026, `firms.modaps.eosdis.nasa.gov` (`DEPLOY.md`, seções 0 e 7c); sem elas a tela abre e mostra as fontes como "fora agora".

Como provar: `python -m pytest -q tests/test_clima_*.py tests/test_torre_performance_clima*.py`. Ao vivo (06/10/2026, 40
coordenadas de referência, só leitura): 25 usinas dentro de algum aviso, 1 com foco a 1,9 km, 18 com risco alto ou crítico;
1,6 s e 0,7 MB por dia de risco. Mudou o leitor do GeoTIFF? Confira as tiles contra o Pillow (monte um mini-TIFF de uma faixa
com `int32` no lugar de `double`: os bytes são os mesmos) antes de confiar.

## Mapa de risco (07/10/2026): o Clima e risco num mapa do Brasil, só leitura (A TELA SAIU EM 24/11/2026)

**A tela saiu em 24/11/2026** (Levi: "Mapa de risco pode tirar. Já está tudo lá na parte de mapa de equipe"): `/t/performance/clima/mapa` leva ao Mapa de equipe com as usinas e o clima (`/t/campo/equipe?ver=usinas&clima=1`), e a tela, o modo TV, os `_mapa_*.html` e o `clima-mapa.js/.css` foram apagados. O que segue valendo abaixo é o **modelo** (`clima/mapa.py`: a projeção, as camadas, os níveis, a URL da usina, agora `/t/campo/clima/usina/<id>`), que o Mapa de equipe lê; o resto (o template, o JS, o modo TV) é histórico.

Aba Performance → Mapa de risco (`/t/performance/clima/mapa`, filha da lista; o cabeçalho tem "Ver a lista" e "Modo TV", e o da lista tem "Ver no mapa"). Pedido do Levi
(07/10), como tela à parte: a lista segue sendo a leitura detalhada, o mapa mostra ONDE. **Não é outra conta:**
lê as MESMAS três fontes pelo MESMO cache (visitar a lista e o mapa não faz pedido a mais à rede) e o nível de cada usina vem da
mesma regra (`alertas.nivel_da_usina`: Agir agora = vermelho, Atenção = amarelo, Sem alerta = verde).

Código: `clima/mapa.py` (sem Flask: contorno, projeção, recorte, caminho, o estado da tela e `montar`), `clima/calor.py` (as
camadas de calor, 09/10), `torres/performance/mapa_tela.py` (rota; `?tv=1` troca o template), os templates
`performance/mapa.html` (com a casca) e `mapa_tv.html` (sem), que dividem os pedaços `_mapa_barra.html`, `_mapa_legenda.html`,
`_mapa_svg.html` e `_mapa_tabela.html`, `static/clima-mapa.css` (soma-se ao `clima.css`, que traz os tokens `--cl-*`, o
cabeçalho, o painel das fontes e o rodapé) e `static/clima-mapa.js` (a interação, 09/10). Provas: `tests/test_clima_mapa.py`
(contorno, projeção, vista, caminho), `test_clima_mapa_camadas.py` e `test_clima_mapa_calor.py` (o modelo), `test_clima_calor.py`
(a leitura da área no COG, as classes, a densidade, a máscara, as faixas e as rampas de cor), `test_torre_performance_mapa.py` e
`test_torre_performance_mapa_tv.py` (a tela, o modo TV e a cadeia de verdade, por sessão falsa), `test_clima_mapa_js.py` (as contas
do JavaScript, no node) e o mundo inventado de `tests/clima_mapa_mundo.py`. O id da `Tela` é `clima/mapa`, **com barra**, para o endereço ser esse (o
placeholder `/<tela_id>` não casa com barra, e a view própria responde); por isso a vitrine estática exporta
`t/performance/clima/mapa/index.html`, um nível abaixo, e o teste da vitrine conta `t/**/index.html`.

**O clima no Mapa de equipe da Usinas 360° (08/11/2026; refeito em 11/11/2026).** De 08/11 a 10/11 o botão Usinas de
`/t/campo/equipe?ver=usinas` trazia ESTA tela inteira para dentro daquela página. Em 11/11/2026 o Levi mudou o pedido ("esse
botão usinas poderia mostrar só as usinas no mapa" e 'um botão "incluir clima" ... os avisos tem que ser por usina'): lá o
Usinas mostra só as usinas, e o **Incluir clima** desenha o clima POR USINA no mapa de lá. O que o Mapa de equipe usa daqui é o
**`mapa.montar(..., vista_propria=<Vista>)`**: o mesmo modelo (as mesmas fontes, o mesmo cache, a mesma regra de nível), com a
usina, a área do aviso e o foco nas unidades do recorte de quem pede; sem a `vista_propria`, vale a região do endereço, como
sempre. Ele lê `tabela`, `contagem`, `camada_avisos`, `camada_focos`, `fontes`, `faltando`, `lendo` e `rotulo_sem`: mudou um
desses, confira `torres/campo/equipe_tela.py` (`_clima`) no mesmo trabalho. O `mapa.Endereco`, o `mapa_tela.modelo(args,
endereco)` e o `_mapa_corpo.html` (feitos em 08/11 para a tela inteira morar em outra rota) seguem valendo só para esta tela:
ninguém de fora os usa hoje. Provas: `tests/test_clima_mapa_camadas.py` (o `montar` na vista de quem pede) e
`tests/test_equipe_tela.py` (o Incluir clima).

**O contorno: fonte e licença.** IBGE, Malhas territoriais, API de malhas v3, divisão por UF, resolução mínima:
`https://servicodados.ibge.gov.br/api/v3/malhas/paises/BR?formato=application/vnd.geo+json&qualidade=minima&intrarregiao=UF`
(só leitura, sem chave). Baixado UMA vez em 07/10/2026 e guardado como veio em `nexus/static/clima/ibge-ufs-minima.geojson`
(98.502 bytes, 27 UFs, ~5.500 vértices com 4 casas, sha256 `07c671aa…e7c0f`), abaixo dos 300 KB do pedido, então sem
simplificar. **Nada é buscado no IBGE em tempo de execução.** Dado público do IBGE, de uso livre com citação da fonte: o rodapé
diz "Dados: IBGE, INMET e INPE, Programa Queimadas", com cada nome por extenso (`fontes.extenso`), e cita as Malhas
territoriais. *Atenção: o texto oficial da licença não foi conferido (o único acesso à rede foi o download); antes de redistribuir
o arquivo fora deste repositório, confirme os termos em `https://www.ibge.gov.br/acesso-informacao/dados-abertos.html`.* O IBGE
manda só `codarea` (código da UF), sem sigla
nem nome: a tabela `mapa.UFS` é a da divisão política. **Refazer o arquivo** (o IBGE publica uma malha por ano): o mesmo `curl`
no mesmo caminho e `python -m pytest -q tests/test_clima_mapa.py`, que confere as 27 UFs, o tamanho, anéis fechados, só o
continente e o rótulo de cada estado dentro dele. O teste do continente existe porque `qualidade=minima` não traz Trindade nem
Fernando de Noronha: uma malha com ilhas alargaria o recorte do Brasil em ~15% de oceano, e quem trocou decide.

**Regras do desenho**
- **SVG do servidor, sem biblioteca de mapa, sem mapa de terceiros, sem CDN novo.** O viewBox tem SEMPRE 1000 de largura e a
  altura sai da geografia: o CSS decide raios em unidades do SVG e traços em pixels de tela (`vector-effect:non-scaling-stroke`), e
  o contorno fica fino em qualquer largura. O SVG ocupa 100% da largura (`height:auto`, `max-height:84vh` no desktop); abaixo de
  820 px entram o `--mp-k` e o fim do `max-height`. O `clima-mapa.js` (09/10) só ENFEITA: sem ele, o mapa é o do servidor, os
  controles são links e a página se recarrega (o `<meta refresh>` foi para dentro de `<noscript>`).
- **A tela enxuta (27/10/2026)**: Levi: "o foco da tela é o mapa, mas até chega no mapa é quase metade da tela só de texto e
  filtros, talvez seria legal os filtros laterais" e "poderia ficar escondido toda essa legenda, imagino os status na parte de
  cima ... caso tenha um disclaimer eu clico para ver que nem é no extintores". O cabeçalho é uma linha (título + "!"); a
  pergunta da tela, o que cada nível quer dizer e o como ler de cada camada moram no "!" (`_mapa_ajuda.html`, desde 05/11/2026 o `explica`
  de `_explica.html`, o padrão do Nexus; o CSS `.mp-aviso-dl` e afins só estilizam o conteúdo; texto FIXO e fora de qualquer `data-parte`, senão
  a releitura fecharia a caixa aberta). Os níveis viraram uma faixa em cima do mapa (`_mapa_status.html`, `data-parte="status"`):
  cor, palavra e número, e o clique é o mesmo filtro `ocultar` da legenda de antes. Os filtros (região, camada de fundo, mostrar,
  cliente, busca) e a chave de cores estão num cartão só, à esquerda (`.mp-lado`; o `_mapa_barra.html` com `lado`). A chave é a
  CURTA (`_mapa_chave.html`, `data-parte="chave"`; Levi, sobre a legenda que tinha ido para a lateral: "ainda tem mt informação
  aqui"): as cores de cada camada numa linha, com o nome curto da fonte (o por extenso fica no balão do título, no "!", no rodapé e
  em Fontes), o número e a hora da leitura numa linha, os eventos dos avisos como botões; fonte fora ou lendo continua dita, com o
  nome por extenso. O porquê do cinza ("Sem leitura completa: sem leitura de X") ficou à vista nas notas acima do mapa. A 1680 x 945
  com o menu aberto, o mapa começa em 206 px (antes, abaixo de três linhas de filtro e de uma frase) e cabe inteiro na primeira tela;
  a lateral e a tabela têm a altura do mapa e rolam por dentro (`contain:size`). **O modo TV segue com a legenda inteira**
  (`_mapa_legenda.html`) e a faixa de controles dele (`_mapa_barra.html` sem `lado`).
- **Mais visual e dinâmico (27/10/2026)**: Levi: "melhor a cor dessa densidade de focos de queimada esse risco de fogo não faz
  tanto sentido pq deixa o mapa todo vermelho e demora muito para carregar, deixe mais visual e dinâmico o mapa inteiro".
  (1) **O Risco de fogo saiu das camadas** (`FUNDOS` e `GIRO` em `mapa.py`): na seca pintava o país inteiro e pedia ~8 MB do INPE
  e ~7 s de CPU na 1ª visita do dia. O endereço antigo (`?fundo=risco`) cai nos avisos e o arquivo grande nem é pedido; o risco
  continua na cor de cada usina (o pixel dela). O desenho em quadrados (`calor.py`, `leitura.risco_grade`) ficou pronto: voltar é
  pôr "risco" em `FUNDOS` e `GIRO`. (2) **A densidade de focos com cor de fogo** (`--calor-densidade-*`, era azul-petróleo): da brasa
  ao brilho no escuro, do creme ao marrom no claro, um matiz só e luminosidade monótona (o validador do skill em ordinal; o 1º passo
  encosta na terra de propósito, 1,4:1, a régua de mapa de calor do `test_clima_calor`), e **em mancha contínua**: os quadrados
  passam por um desfoque de ~1 quadrado (`<filter id="mp-suave">`) antes do recorte pelo contorno, então a costa segue nítida; os
  focos e o fogo da NASA ficam em tinta neutra por cima dela. (3) **O movimento**: o zoom ANDA até o lugar nos botões, no teclado,
  no clique no estado e na busca (`irPara` no `clima-mapa.js`, 320 ms, sai rápido e assenta); a roda e o arrasto seguem na hora e
  param o que estiver andando; a usina cresce ao passar o mouse (`--mp-real`, registrado com `@property` para a transição não
  arrastar o zoom); a usina em "Agir agora" pulsa (`.mp-pulso`); a camada de fundo nova entra suave só quando a pessoa a escolhe (a
  releitura no ritmo dos caches não pisca). No Windows com os efeitos de animação desligados (o do Levi), o movimento funcional
  encurta (140 ms) e o pulso vira um anel parado.
- **Filtros e chave à esquerda, mapa no meio, tabela à direita** (Levi, 09/10/2026, a tabela: "jogue essa visão do anexo para a
  esquerda do mapa e na direita uma tabela com o nome das usinas, os riscos e uma forma resumida do motivo do risco"; até 27/10 a
  coluna da esquerda era a legenda inteira e os filtros ficavam numa faixa acima). Container query no `.mp`
  (conta a largura da tela, não a da janela): o padrão é uma coluna com o mapa primeiro; a partir de 760 px, a lateral e o mapa
  lado a lado e a tabela embaixo; a partir de 1120 px, as três lado a lado, e a lateral e a tabela rolam por dentro na altura do
  mapa (o `contain:size` impede as 154 linhas e a chave de cores de esticarem a página). A página do mapa vai até 1720 px (a lista fica nos 1280 do `.cl`),
  e a tabela tem até 400 px; com 1300 px de tela útil ou mais, até 520 px, e o motivo cabe numa linha (Levi, 09/10: "aumente o
  tamanho de usinas em risco um pouco para a direita"). Só com folga: a 1440 px com o menu aberto, 520 px deixavam o mapa com
  uns 390 px; com o limite, ele fica com uns 520. A tabela (`m["tabela"]`) tem uma linha por usina do recorte, na
  ordem Agir agora, Atenção, Sem leitura completa, Sem alerta e, dentro do nível, da mais grave para a menos (depois o nome); o
  risco vai na cor, na bolinha e na palavra; o motivo é o `visao.motivo_curto` da lista ("Nada previsto" com as três fontes
  lidas, "Sem leitura de X" sem elas); o nome leva à página da usina.
- **Projeção equiretangular com a correção de cos(latitude média).** Cada recorte (Brasil e as cinco regiões, `?regiao=norte|
  nordeste|centro-oeste|sudeste|sul`; vazio ou desconhecido cai no Brasil) usa a latitude do MEIO dele e refaz o viewBox: com o
  cosseno do país inteiro (14 graus) o Sul (28) ficaria 10% largo demais. O seletor são links (`<a href="?regiao=...">`), então
  funciona sem JS. O recorte é uma MOLDURA, não uma lista por UF: uma usina de São Paulo aparece no recorte do Centro-Oeste se a
  moldura a pega, e a legenda diz quantas ficaram de fora.
- **O caminho SVG vai em deslocamentos** medidos do ponto JÁ arredondado (uma casa), sem deriva, com os vértices que arredondam
  para o mesmo ponto fora: o Brasil inteiro pesa 42 mil caracteres (a metade do absoluto). A página do Brasil, com 154 usinas,
  5 mil focos e 60 avisos (dado inventado do tamanho do real, 07/10): 36 ms no servidor, 200 KB (49 KB comprimido); uma região,
  de 11 a 22 ms. A primeira visita depois do boot soma ~25 ms (lê o JSON e escreve os caminhos, que ficam guardados por vista).
- **O fogo das últimas 24 h da NASA (10/10/2026)** entra entre as siglas e os focos do INPE (ver "Fogo das últimas 24 h: NASA FIRMS").
- **Camadas, de trás para frente:** estados (com a sigla, que some no celular na visão do Brasil) → a camada de calor (quando é
  ela o fundo) e as divisas por cima dela → avisos do INMET → siglas → focos do INPE → anéis → usinas → o aro da usina escolhida. O aviso é um grupo por nível, e a transparência é do GRUPO: polígonos do mesmo nível não se somam onde se
  cruzam (cem avisos de baixa umidade virariam uma mancha opaca). O aviso que AINDA VAI COMEÇAR vai só no contorno tracejado: a
  usina em Atenção por aviso futuro precisa ter o motivo visível. O vencido não desenha. Os focos são pontos de ponta redonda
  (`M x y h.01` num `<path>` só: 5 mil focos pesam 70 KB, como `<circle>` seriam 190 KB; foco em cima de foco, no desenho, vira um
  ponto, e a contagem da legenda continua a da fonte). **O anel vai no FOCO, não na usina:** nos focos a até 5 km de ALGUMA
  usina do cadastro (`IndiceFocos.no_raio`, que o `perto` também usa).
- **Usina:** `<a href="/t/performance/clima/usina/<id>">` (id escapado, `quote(safe="")`) com `<title>` de quatro linhas (nome,
  cliente, nível, motivo; no máximo 3 motivos, os que mandam agir primeiro, para o "e mais N" nunca esconder a causa). Desenhada
  por nível, o que pede ação por cima e maior (cor, tamanho e palavra: nunca só a cor), com um círculo transparente de 2,2 raios
  que aumenta a área de toque. No celular o `--mp-k` (1,5) escala pontos, alvos e anéis.
- **Honestidade, a mesma da lista.** Fonte sem leitura (fora ou lendo): a camada some e a legenda diz por quê ("sem leitura
  boa" ou "lendo agora"); a usina que ficaria "Sem alerta" fica CINZA ("Sem leitura completa", e a linha "Sem alerta" da legenda
  some): sem ler os avisos, não dá para dizer que não há aviso. Fonte lida só em parte, velha ou atrasada: a camada fica, o verde
  vira "Sem alerta nas fontes lidas" e a legenda traz o qualificador ("parcial", "dado de HH:MM", "N avisos sem polígono utilizável
  não aparecem"). O painel de frescor é o MESMO CÓDIGO da lista (`visao._fonte_inmet/_fonte_focos/_fonte_risco`), e há teste que
  compara os dois. O risco de fogo entra na cor da usina (Atenção, se alto ou crítico em algum dos 4 dias) e, desde 09/10, também é
  uma camada de fundo (abaixo); a leitura da camada diz a hora dela na própria legenda, não no painel.
- **Contorno que não abre** (arquivo ausente ou quebrado: `estados()` levanta `ValueError` ou `OSError`): a tela NÃO dá 500. O
  mapa sai sem as divisas e sem o recorte por região (a vista do Brasil vem de `LIMITES_BRASIL`, números fixos que um teste
  confere contra o arquivo), com a nota "O contorno dos estados não abriu...", e o motivo vai ao log (`clima: o contorno dos
  estados do IBGE não abriu`). As usinas, os avisos e os focos continuam, como em qualquer camada que perde a fonte.
- **Coordenada:** a POSIÇÃO é permitida (atrás do login, como o cadastro); o NÚMERO de latitude ou longitude nunca vira texto (nem
  no `<title>`, nem em atributo com nome de coordenada). O teste olha número de 3 casas ou mais NO TEXTO, e a fixture usa
  coordenadas com 5 casas para o vazamento do número inteiro ser achado.
- **Escape:** nome de usina e de cliente e evento do INMET só entram por `{{ }}` (autoescape do Jinja), nunca por `|safe`;
  o `<title>` do polígono e o da usina têm teste com `<script>` e aspas.

**Dependência que o mapa tem da tela principal (conferir ao mexer em `visao.py`):** `visao._fonte_inmet/_fonte_focos/
_fonte_risco/_arquivo_t0/_validade` (privadas) e `visao.rotulos_dos_dias/celula_de_risco/numero/hora/agora` (públicas). Se uma
for renomeada ou mudar de forma, quem quebra é `tests/test_clima_mapa_camadas.py` (e o `test_o_painel_das_fontes_e_o_mesmo_da_tela_
principal` diz se os dois painéis divergiram). O CSS usa os tokens `--cl-*` do `clima.css` e os do `nexus.css`: renomear um deles
quebra `test_o_css_do_mapa_so_usa_cores_que_o_clima_css_ou_o_nexus_css_definem`.

**Dois temas (08/10/2026):** `clima.css` e `clima-mapa.css` não têm cor fixa; os `--cl-*` apontam para o semáforo do
`nexus.css` (no escuro, os mesmos valores de antes), e o mar, a terra, a borda e a sigla do estado são `--mapa-*`. No claro,
o Perigo Potencial do mapa usa o âmbar de área (`--alerta-cheio`): o `--cl-atencao` do claro é o âmbar escuro de texto, e a 24%
virava mancha marrom. A regra geral (cor só por token) está em `nexus/casca/CLAUDE.md`, seção Tema.

**Interação, camadas e modo TV (09/10/2026).** Levi: "Quero o mapa mais interativo", "Além de tempestade conseguimos uma outra
visão tipo um mapa de calor no mapa? quanto mais versatilidade melhor!" e "Quero visão de tela cheia para colocar no video wall".
Celular ficou fora (Levi, 09/10: "não precisa de no celular, por hora"): nada foi feito só para ele, e o que já funcionava continua
(o toque na usina abre a página, a página rola, sem rolagem lateral).
- **O estado mora no endereço** (`mapa.estado_da_tela`, validado: o desconhecido cai no padrão): `fundo` (avisos, o padrão; risco;
  densidade; nenhum), `ver` (usinas, focos, siglas; ausente = todos), `dia` (0 a 3, o dia do risco; ausente = o "Hoje" do arquivo),
  `cliente` (o mesmo filtro da lista), `ocultar` (níveis escondidos), `sem_eventos` (eventos do INMET escondidos), `regiao`, `tv` e
  `girar`. Cada controle é um link com o resto do estado (`mapa.parametros`; o estado padrão é o endereço puro, e os links de
  região são os de antes). Com JavaScript, o clique muda o desenho na hora e relê a página no endereço novo.
- **A camada de FUNDO é uma por vez:** duas camadas de área juntas (o vermelho do aviso e o do calor) viram uma mancha só. Por cima,
  usinas, focos e siglas ligam e desligam à vontade. Os níveis (legenda) e os eventos dos avisos também escondem e mostram, no mapa
  e na tabela (`:has()` no CSS).
- **Risco de fogo do INPE em quadrados** (FORA das camadas desde 27/10/2026, ver "Mais visual e dinâmico"; o que segue é como o
  desenho funciona, para o dia em que voltar) (`calor.py`, `fontes.inpe_risco_grade`, `GeoTiff.somar_em_blocos`): o MESMO arquivo do risco
  por usina, lido na área do Brasil (só as tiles que encostam no contorno: 148 de 289 em 09/10/2026, 8,1 MB), em blocos de 0,08 grau
  (8 pixels); no Brasil inteiro, 2 x 2 (0,16 grau, ~18 km). A cor é a MÉDIA dos pixels com dado (soma e contagem, nunca média de
  médias), nas cinco classes da régua das usinas (`alertas.classe_risco_fogo`); quadrado com menos de 1/4 dos pixels com dado fica
  SEM COR (cidade, água: o INPE não calcula), e a legenda diz quanto da área ficou assim. A usina usa o pixel dela, então a cor do
  ponto pode ser outra que a do quadrado (a legenda diz). Lido AO FUNDO (`leitura.risco_grade`, um cache por dia, TTL do risco): a
  primeira visita diz "lendo" e o mapa volta em 10 s. Medido em 09/10/2026 no arquivo real: 10,5 s e 7,1 s de CPU (o LZW em Python)
  numa thread, uma vez por arquivo; ao vencer, relê só o cabeçalho (64 KB) e, com o mesmo Last-Modified, não baixa tile nenhuma.
  Só é lido quando alguém liga a camada (ou o modo TV gira por ela); os quatro dias são arquivos à parte, lidos só se escolhidos.
- **Densidade de focos** (`calor.densidade`): os MESMOS focos da camada de pontos, num núcleo quártico (50 km no Brasil inteiro, 25 km
  numa região: com 25 km no Brasil cada foco virava um pontinho de 2 pixels), em focos por 1.000 km², em cinco classes fixas (0,5,
  2, 5 e 20). Sem foco no raio, zero e sem cor ("nenhum foco a até X km"). A legenda diz quanto um foco sozinho dá no centro.
- **O desenho do calor** é vetorial: uma classe é UM `<path>` de faixas horizontais (`M x y h w`, as seguintes da linha por `m dx 0 h
  w`, medidas do ponto já arredondado), com o traço da altura do quadrado mais 0,3 (`calor.SOBREPOR`: sem isso ficava uma fresta
  escura entre linhas, vista em 09/10), recortado pelo contorno (`<clipPath>` com `<use>` de cada estado); a máscara do Brasil
  (varredura por linha, dilatada em 1 quadrado) tira do desenho o que é mar ou vizinho. O desenho de cada leitura e recorte fica
  guardado (`mapa._guardado`): 0,14 s no Brasil inteiro com o arquivo real, uma vez. As rampas de cor (`--calor-risco-1..5`,
  `--calor-densidade-1..5`, nos dois temas) passaram no validador do skill de dataviz em modo ordinal (um matiz, luminosidade
  monótona, passo >= 0,06; o primeiro passo encosta na terra de propósito, mas distinto dela); `test_clima_calor.py` repete a conta.
  Sobre o risco, o foco vai em cinza (o laranja sumia no laranja).
- **A interação** (`clima-mapa.js`): roda do mouse aproxima em volta do ponto, arrastar move, botões + / − / enquadrar / voltar, setas,
  + − 0 e Backspace no teclado (o mapa recebe foco); clique no estado aproxima (a caixa dele, em unidades do desenho, vem no JSON da
  página); a dica (usina: nome, nível, motivo e o que pesou, com a fonte por extenso; aviso, quadrado de calor, foco e estado também);
  clique na usina marca a linha da tabela e o segundo clique abre a página (ctrl/cmd abre em outra aba; no celular o toque abre, como
  antes); clique na linha (fora do link) marca a usina no mapa e a traz para a vista; o foco do teclado faz o mesmo; a busca leva até
  a usina. O zoom só troca o viewBox; os pontos e as siglas não crescem com ele (`--mp-zp`, `--mp-zt`), e num mapa estreito (a 1440 px
  ele tem ~390 px, com a tabela de 520) o ponto cresce até 1,8x (`--mp-k`). A dica não fica presa no mapa (cobria metade dele).
- **A releitura sem recarregar, no ritmo dos caches:** cada `Leitura` diz quando vence (`vence_em`), e `visao.proxima_leitura_s` dá o
  `data-proxima-s` da página (o vencimento do primeiro cache usado, mais 5 s; 10 s enquanto uma fonte é lida pela primeira vez; nunca
  mais que 30 min). O JavaScript relê a MESMA URL com `redirect: "manual"` e troca só os pedaços `data-parte`, sem perder o zoom nem a
  usina escolhida. Redirecionamento (o portão mandou para o Entrar) ou página sem o mapa = "a sessão terminou"; erro ou sem resposta =
  "o Nexus não respondeu": a faixa diz desde quando é o dado e um véu (`--veu`) cobre o mapa, até a próxima leitura boa. A resposta vai
  com `Cache-Control: no-store`.
- **Tela cheia** (Fullscreen API): o palco (controles, legenda, mapa, tabela) ocupa a tela; o botão só aparece onde o navegador deixa.
- **Modo TV** (`?tv=1`, `mapa_tv.html`): sem a casca (sem menu e sem topo; guarda anti-moldura e tema como na casca), sem rolagem,
  a letra segue a altura da tela (`html.mp-tv-html{font-size:2.2vh}`: ~24 px em 1920 x 1080, ~48 px em 3840 x 2160), relógio, o
  título da camada com a fonte por extenso, os três números (Agir agora, Atenção, Sem alerta), a tabela com as linhas que cabem e "e
  mais N", e as fontes com "lido às" no rodapé. `girar=N` (10 a 600 s) alterna avisos, risco e densidade sozinho, sem pedir nada ao
  servidor (as três vêm na página). Os controles aparecem ao mexer o mouse ou apertar uma tecla e somem em 6 s; o cursor some junto.
  O login vale igual (a mesma rota; sem sessão vai para o Entrar e volta), e cada releitura renova o cookie de 12 h do Nexus; quem
  entrou pelo Fracttal cai mesmo assim no fim do token dele, ~12 h depois do LOGIN (o limite do modo TV do Painel NOC, que mostra o
  prazo; o Mapa ainda não mostra). Foi o modelo do modo TV do Painel NOC (11/10/2026), que saiu em 03/12/2026.

**O que o mapa não faz, de propósito:** mostrar a coordenada; ilhas oceânicas (o contorno mínimo não as tem: uma usina ali cai em
"fora deste recorte"); pinça no celular (fora do escopo de 09/10); a NASA POWER no mapa (um pedido por usina, 12 h: só na página da
usina); quadrado de calor mais fino ao aproximar (o zoom do navegador amplia o desenho do recorte; uma região do servidor tem
quadrados de 0,08 grau).

Como provar: `python -m pytest -q tests/test_clima_mapa.py tests/test_clima_mapa_camadas.py tests/test_clima_mapa_calor.py
tests/test_clima_calor.py tests/test_clima_nomes.py tests/test_clima_mapa_js.py tests/test_torre_performance_mapa.py
tests/test_torre_performance_mapa_tv.py` (sem rede; os do JavaScript precisam do node). Na tela, com as fontes inventadas (o
"mundo falso" da conferência, porta 5077): `/t/performance/clima/mapa` a 1440 px nos dois temas (zoom pela roda, dica, clique na
usina e na linha, clique no estado, risco de fogo com a dica do quadrado, densidade, busca, teclado, filtro de nível, tela cheia) e
`?tv=1` a 1920 x 1080 e 3840 x 2160 (sem rolagem, `?girar=15`, a sessão que cai), medindo os erros de JavaScript e a rolagem
lateral. Abrir o mapa, medido em 09/10 com as mesmas fontes inventadas: servidor 24,7 -> 30,5 ms (HTML 201 -> 252 KB, 34 -> 42 KB
com gzip); no navegador, DOMContentLoaded 578 -> 590 ms e load 742 -> 759 ms (o mapa fica pronto para a interação no próprio
DOMContentLoaded).
