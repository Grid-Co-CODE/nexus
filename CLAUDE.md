# CLAUDE.md — Nexus

Casca única da operação O&M da Grid Co. (specs de produto R00 a R13 do Fillipe Figueiró, no SharePoint
`Gridco/4. O&M/6.Gerencial/10. Nexus`). Responsável: Levi Maia. Repositório **PÚBLICO** desde 30/09
(`Grid-Co-CODE/nexus`): nenhum dado pessoal (CPF, telefone, e-mail, endereço), dado de cliente ou de contrato,
print nem segredo em commit. Dado real mora em `dados/` e no armazém local, ambos fora do git.

## Visão: os setores ligados pela base de dados (Levi, 05/10/2026)

"Quero que veja o Nexus como um projeto onde todos os setores se interligam pela base de dados da API; a ideia é unir
informações para conseguirmos fazer previsões e diagnósticos de forma que faça sentido. Sempre vamos focar em
confiabilidade e governança dos dados, não podemos fazer nada nas coxas."
- Todo setor grava e lê pela API de dados (PostgreSQL da T.I., `db_performace`), ligado por ID: o `cadastro_nexus` é a
  chave comum (usina_id, pessoa_id, ...). Nada de JSON como banco, planilha no OneDrive nem Azure. Exceção consciente
  (11/10/2026): quem é administrador pela tela Base → Acessos mora num JSON da pasta de dados, porque é configuração de
  acesso desta instalação, não dado de negócio (`nexus/casca/CLAUDE.md`, seção "Acessos").
- Confiabilidade antes de tela: conferir antes e depois de gravar; número pela metade não vai para a tela (a torre
  Campo · App só sai da moldura com a coleta completa).
- Governança: dado pessoal e sensível vai cifrado (cofre do cadastro); coluna nova em claro na API é revisada antes
  (o endereço da usina foi em claro na 1ª carga do Campo · App, 04/10, e saiu no mesmo dia).

## PRIORIDADE 0: governança e controle de dados (Levi, 05/10/2026)

"Prioridade 0 para a governança e controle de dados"; "precisamos construir e manter uma base sólida para futuras
análises correlacionadas". O modelo é o de **Kimball** (fato com IDs, dimensão única, grão escrito), e mora em
`nexus/dados/` — **leia `nexus/dados/CLAUDE.md` antes de pôr qualquer dado novo no banco** (chamados, engenharia, PCM,
segurança, mais inversores). Em uma linha: fonte nova entra primeiro no catálogo (`nexus/dados/catalogo.py`, ou no da área que tem o seu: a Segurança em
`nexus/hseq/catalogo.py`) com o grão
e as dimensões declarados; o fato vai ao banco com `data_id`, `usina_id`, `pessoa_id`…, nunca com nome em claro nem ID
chutado; a qualidade da ligação é medida e aparece em Base → Governança de dados. **Toda tabela do banco tem dono no
catálogo** (Levi, 09/10/2026: "verifique se aparece a cada tabela nova que aparece!"): o radar da Governança compara o
banco com o catálogo e a tabela nova aparece sozinha, contada no alto do organograma, até virar fato, entrar no `LIVROS`
ou ser declarada em `CONHECIDAS`.

## REGRA: um `.md` por área, sempre em dia (Levi, 03/10/2026)

Toda alteração em qualquer área atualiza o `CLAUDE.md` da pasta dela **no mesmo trabalho**; área sem `CLAUDE.md`
ganha um. É ele que o Claude lê antes de mexer: lendo o `.md` da pasta, não precisa varrer o código (economiza token).
- Escreva o que o código não diz sozinho: para que serve, de onde vem o dado, a regra e o caso real que a criou,
  como provar que funciona. Nada de repetir o código nem de diário de sessão.
- Regra que mudou: **corrija** a linha velha, não acrescente outra ao lado. Curto e atual vale mais que completo.
- Área nova: acrescente na tabela abaixo.

| Área | `.md` |
|---|---|
| Casca, login (Fracttal; a conta Microsoft da Grid, pronta em 14/10/2026 e desligada no servidor até a T.I. pôr as `NEXUS_MS_*`), quem é administrador (Base → Acessos; desde 05/11/2026 também os administradores do App de Campo, numa aba de lá, gravados no banco), menu (com os números do que espera a pessoa), tema (escuro e claro), a Personalização de cada pessoa (a barra de ícones, desde 23/12/2026, e os seis estilos visuais, desde 27/12/2026), servidor local, o endereço (raiz desde a fase 4; o prefixo `/nexus` é a volta), o cookie `nexus_sessao`, as Chaves do Nexus e o Raio-X | `nexus/casca/CLAUDE.md` |
| Torres (como criar tela; a tabela de cada torre, inclusive Chamados, Pessoas e Comando, que ainda são atalho ou placeholder) | `nexus/torres/CLAUDE.md` |
| Base (Registro mestre, Equipamentos das usinas, Chaves das fontes, E-mails automáticos do App de Campo desde 24/11/2026: ver, ligar, desligar, modo teste e destinatários, com o contrato do livro `nexus_email_controle`; Acessos na casca, com a aba Pessoas e setores, a antiga Integração Fracttal; Governança nos dados) | `nexus/cadastro/CLAUDE.md` |
| E-mails do Nexus (desde 25/11/2026 o próprio Nexus manda e-mail, com a credencial do App de Campo: a fila, o registro, quem recebe pelo papel no Registro mestre, os e-mails criados na tela com prévia e agenda, e a porta para o App entregar o evento; uma máquina só envia, o servidor) | `nexus/emails/CLAUDE.md` |
| Relatórios (Central de emissão: os quatro do PCM, o executivo do PCM e os da Performance; o setor de cada relatório) | `nexus/pcm/relatorios/CLAUDE.md`, `nexus/pcm/relatorio_exec/CLAUDE.md` e `nexus/torres/CLAUDE.md` |
| Contratos (Comando › Contratos: o contrato editável com histórico, os Pontos de atenção e de divergência e a visão por setor, desde 19/11/2026; os Indicadores do ano contratual e o Quem cuida de quê, a visão reduzida por setor, desde 26/11/2026; o PR e a disponibilidade pela conta do relatório de performance, com o SLA de religamento de cada contrato, e a tela Em análise das paradas fora do prazo, desde 28/11/2026; o contrato em Markdown e a Nexus IA dos contratos, o robô "Pergunte sobre o contrato" do administrador e do Supervisor de Contrato, só com o Claude, desde 30/11/2026, e, desde 01/12/2026, a citação que abre o PDF do contrato à esquerda na página, com o trecho marcado; desde 03/12/2026, os Indicadores de jan a out/2026 pelos relatórios emitidos aos clientes, com os ajustes validados pela gestão (o pacote R00, fora do repositório); Contestações do cliente, vindas do Dashboard Thopen; desde 10/12/2026, o roteiro de quem chega aos Contratos: o acesso, rodar no PC, o mapa, de onde vem cada número e como entregar; desde 14/12/2026, o cliente dos Contratos com o nome do Registro mestre, sem mudar os ids; desde 15/12/2026, as regras de PR e disponibilidade da analista de contratos: o padrão é expurgar, só a parada marcada "É da Grid" conta, e a decisão e os comentários na gaveta do PR, com o que falta em `MODIFICACOES.md`) | `nexus/contratos/CLAUDE.md`, `nexus/contratos/ROTEIRO.md` e `nexus/contratos/MODIFICACOES.md` |
| Comando (desde 03/11/2026: o motor de insights com as regras que cruzam as fontes, a Caixa de entrada por setor, o Assumir e o Concluir no banco e o sino no topo; as fases seguintes, conversa e pedidos entre setores, no PRD do Taskmaster em `.taskmaster/`) | `nexus/comando/CLAUDE.md` |
| A Nova demanda em cada tela (desde 28/11/2026: o que cada botão de Nova demanda traz pronto, setor, pessoa, tema, usina e OS, e as regras de OS que valem em todas) | `nexus/comando/NOVA_DEMANDA.md` |
| COS | `nexus/torres/cos/CLAUDE.md` |
| Usinas 360° (era Campo · App até 05/11/2026; o id e o /t/campo ficaram): a usina por inteiro, do responsável e, a seguir, do cliente; desde 21/12/2026, o Almoxarifado, a auditoria do mês e as peças das usinas de cada supervisor de contrato e de campo, só leitura | `nexus/torres/campo/CLAUDE.md` |
| Visão do técnico (desde 25/12/2026: o técnico de campo no computador, só com as usinas dele: Início, Caixa de entrada com as demandas do supervisor, Programação dele e da equipe, Minhas OS, Minhas usinas com mapa, Rondas, APR e PT sem autorizar, Meus pontos com o assistente em Haiku; 1ª etapa, só leitura; nasce fechada, no setor Técnicos de campo de Base → Acessos; o Modo técnico do administrador) | `nexus/torres/tecnico/CLAUDE.md` |
| OS Creator embutido | `nexus/torres/oscreator/README.md` |
| Nexus Pocket, o Nexus de celular (27/12/2026; nasceu em 23/12 como OS Creator Pocket, e o endereço `/t/os/pocket` ficou): a abertura animada, as cinco opções (Ocorrências, Rondas, Analisar usinas, Tempo real e OS Creator), cada uma de quem já tem a tela dela no computador, e a usina escolhida ou falada, que vale para todas | `nexus/pocket/CLAUDE.md` |
| Performance (porta única: as telas da Plataforma de Performance numa moldura, com o passe `NEXUS_SSO_CHAVE` e o mapa das telas; desde 03/12/2026 o Tempo real, Strings e trackers e o Gêmeo digital levam à Sala de controle e o Painel NOC, o Diagnóstico e a Disponibilidade à Análise das usinas, sem o modo TV nem a reserva do Tempo real pela ponte; Clima e risco, alertas públicos por usina em quatro níveis: Agir agora, Atenção, Acompanhar e Sem alerta; Mapa de risco com camadas de calor e modo TV; Coletas, desde 11/11/2026: o Conversor Grid Co. do backoffice com o BD do banco e o mapa de fórmulas da coleta; ETMs, vindas da Engenharia em 24/11/2026 e em casos desde 03/12/2026: um caso por usina, para sempre, com ciclos, no Quadro do PCM e na Lista, com a gaveta do caso, o livro `nexus_etm_casos` e a virada, e a aba Satélite) | `nexus/performance/CLAUDE.md`, `nexus/torres/performance/CLAUDE.md` e `nexus/performance/coletas/CLAUDE.md` |
| PCM (programação semanal: gerar e, desde 09/10/2026, Publicar no App; desde 27/11/2026, o Gerar no PC, o motor no computador de uma pessoa do PCM pelo aplicativo Nexus PCM, e a vigia da memória da geração no servidor; Quadro da semana com a reprogramação de tarefas, desde 19/10/2026 o arquivo da semana em curso editável e, desde 02/01/2027, a visão Por cluster (dias e turnos de cada cluster, com a ordem das atividades), também na Minha equipe e no Quadro do cliente; Gestão PCM, o Plano & Fila das manutenções e, desde 04/11/2026, a aba inteira do painel: os filtros de cima numa barra recolhível, as árvores por cliente, o Só atrasadas e a confiabilidade com a conta da Engenharia; Acompanhamento PCM, desde 14/10/2026: MPA, MPS, Radar de Backlog, Mapa e One Page; Insights do PCM, desde 25/11/2026: o que pede ação agora, em cinco frases, com as regras da planilha de controle semanal do PCM; Técnicos por usina, desde 17/10/2026: quem vê e pode rondar cada usina no App, editado pelo PCM; Almoxarifado, desde 25/10/2026: o saldo de cada peça em cada almoxarifado do Fracttal, pela varredura diária do App, e o histórico no banco; o inventário do almoxarifado, desde 26/10/2026: o técnico conta no App, o PCM revisa e grava o contado no Fracttal pela ponte `/os/_nexus/inventario`, com o Mínimo e máximo, a Curadoria e a Auditoria; as Requisições, desde 12/11/2026: o Aceitar da requisição de material pelo Nexus, a de Rank A pelo PCM e as de B e C sozinhas; Usinas e almoxarifados, desde 12/11/2026: o PCM marca a usina sem almoxarifado, que compartilha o de outra ou com o próprio, e o App de Campo segue; Transferir, desde 12/11/2026: a peça guardada de um almoxarifado a outro do mesmo cliente, no Fracttal, pela ponte; Ligar peças, desde 01/12/2026: a peça do catálogo ligada a um almoxarifado no Fracttal, com 0; desde 21/12/2026, a navegação do Almoxarifado em quatro grupos com a Minha fila, o filtro de cliente e usina, a Reposição por peça, o Andamento do inventário, a conta única da auditoria do mês, e o Nº de série) | `nexus/pcm/CLAUDE.md`, `nexus/pcm/LOGICA.md` (a lógica da programação e da confiabilidade, numa leitura), `nexus/pcm/motor/README.md` e `nexus/pcm/acompanhamento/CLAUDE.md` |
| Engenharia (Mesa do engenheiro, a primeira tela desde 18/10/2026: o que me encaminharam, o que está comigo e os críticos sem dono; Confiabilidade dos ativos, pelas OS de falha do Fracttal, com o acompanhamento dos ativos com sinal desde 18/10/2026: pegar, encaminhar, diagnóstico, comentários e os encerrados; Quadro da equipe, com a página da OS desde 24/10/2026 (o Raio X da OS desde 11/11/2026, que a Performance também abre): status e prioridade da engenharia, comentários na nota da OS, Solicitar OS com a OS pai e o pulso das paradas, e, desde 06/11/2026, as Ações da OS (anexo, verificação, concluir, cancelar) e as tarefas uma a uma (check, subtarefas, cronômetro e anexo por ativo); a página da OS de ETM, com o painel "Caso desta OS" desde 03/12/2026 (a tela ETMs e a regra delas foram para a Performance); FMEA e causa raiz, desde 29/10/2026: as folhas do painel do PCM, emitidas pela gaveta da Confiabilidade, com o número, as revisões e o Imprimir / PDF) | `nexus/torres/engenharia/CLAUDE.md` |
| Segurança · HSEQ (Mesa da Segurança, desde 24/10/2026, por responsável ou por cliente, com a visão geral: filtros de cliente, UFV e Responsável UFV, a planilha de todas as pendências e o e-mail semanal, que o App de Campo manda; Emergência, desde 28/12/2026: a Segurança corrige e acrescenta o hospital, os telefones e a localização de cada usina, que a janela Emergência mostra ao COS em toda tela; Extintores: por cliente, com o responsável e os técnicos de cada usina, por responsável, o relatório de cada cliente e usina em PDF e Excel, o Status por situação com o filtro, e a Segurança excluindo e editando extintores (o histórico de Excluídos) e pedindo nova ronda da usina; EPI e EPC: as luvas isolantes pela ronda diária, por responsável; APR e PT: as Permissões de trabalho que vieram do Campo, com a PT e a APR, só em tabela desde 23/11/2026, com os filtros de cliente, usina e responsável no padrão do Histórico de OS, o histórico inteiro de 20 em 20 com o relatório do mês e do cliente em PDF e a aba Sem APR ou PT; o De acordo com a assinatura desenhada e a PT esperando no sino de quem assina, desde 26/11/2026; Incidentes, desde 24/11/2026: os relatos de segurança do App de Campo, o botão vermelho, lidos no servidor do App sem gravar no banco) | `nexus/torres/hseq/CLAUDE.md` |
| Zeladoria (desde 03/11/2026: o Radar de Fornecedores do Supabase dentro do Nexus, como clone numa moldura; em 11/11/2026 o Supabase parou, o Radar congelou e o clone virou a casa da zeladoria, editado direto; a gravação pelo Nexus, com as funções do financeiro em Python e as rondas lidas do Fracttal, liga pelo botão da página da troca, só administrador; quem está aprovado no Radar entra sem setor; o link do cronograma para o app central, com a chave `NEXUS_ZELADORIA_CRONOGRAMA_CHAVE`; desde 06/12/2026, a OS pelo link do terceiro: OS em campo (desde 09/12/2026 a aba Serviços do App de Fornecedores, ao lado das Contas do App), com o link de cada OS e o prazo, e o mural Segurança das OS, com a liberação de APR e o Levar à nota do Fracttal; desde 07/12/2026, as Contas das empresas (o link de senha) e o serviço de zeladoria: a zeladoria cria fora do Fracttal, o terceiro finaliza, a zeladoria revisa e aprova, e o Nexus cria a OS do Fracttal já concluída; desde 10/12/2026, Rodadas, Aprovação e os dois Históricos juntos em Cotações e Serviços, com sub-abas, e a decisão do Head conferida no servidor; desde 11/12/2026, Em andamento por usina e as etapas que o Nexus marca sozinho pelo link do terceiro e pela OS; desde 12/12/2026, o Farol Contratual, os Contratos Anuais e o Financeiro em linha, com uma seção por vez, e, desde 28/12/2026, os dois primeiros com uma bolinha por serviço contratado, contada pelo ano de contrato, ou os meses do contrato; desde 14/12/2026, o cliente de toda tabela da Zeladoria com o nome do Registro mestre) | `nexus/torres/zeladoria/CLAUDE.md` |
| Autonomia de quem programa a Zeladoria (desde 21/12/2026: o que faz e sobe sozinho, coluna e tabela nova sem acesso ao banco, o acesso dos terceiros pelo SSO, e a linha que não cruza sem o Levi: o acesso do Nexus e arquivo de outra área) | `nexus/torres/zeladoria/AUTONOMIA.md` |
| SSO da zeladoria (a Integração de Segurança dos fornecedores: integração por vídeo, APR, EPI, vistoria, diário e cronograma; desde 12/11/2026 o banco dele está no Nexus, em sete livros cifrados, copiado do Supabase parado, e o site, que fica fora do Nexus, no Cloudflare do HEAD da zeladoria, grava e lê pela API do Nexus em `/t/sso`: formulários sem login que só enviam, a Gestão pelo login do Nexus, os arquivos no disco do servidor; desde 06/12/2026, o link da OS de zeladoria para o terceiro, `/t/sso/os/<número>/<selo>`: a APR do dia, o EPI, o RDO e o dia justificado, no oitavo livro `nexus_sso_osg`; desde 07/12/2026, a conta da empresa terceira (usuário e senha, no lugar do CPF; a APR só com a integração aprovada) e o serviço de zeladoria (`S<n>`), no nono livro `nexus_sso_terceiros`) | `nexus/sso/CLAUDE.md` |
| Cadastro (BD_Operações) | `nexus/cadastro/CLAUDE.md` |
| **Camada de dados: fatos, dimensões, qualidade (PRIORIDADE 0)** | `nexus/dados/CLAUDE.md` |
| **Design: o visual (as regras, as cores de cada tema, a tipografia, como uma tela se monta, os componentes e como provar)** | `DESIGN.md` |
| **Desempenho (Nexus lento: como ler o Raio-X, as regras de prova, o que já foi corrigido e a fila do chat de desempenho)** | `DESEMPENHO.md` |
| Desembaraçar o código (quebrar arquivo gigante, unificar repetida, import entre áreas, faxina: mudar o lugar sem mudar o comportamento, com a foto de antes e depois) | `.claude/skills/untangle-codebase/SKILL.md` |
| Servidor da T.I. | `DEPLOY.md` |

Desenho da fase atual: `docs/superpowers/specs/2026-09-29-casca-nexus-design.md`; a porta única da Performance (o Nexus
como porta, a plataforma como motor): `docs/superpowers/specs/2026-10-09-performance-no-nexus-design.md`.

## Antes de começar: o estado de verdade (14/10/2026)

O trabalho não acontece só nesta pasta. As sessões trabalham em worktrees (`C:/GridcoAuto/wt/*`,
`C:/GridcoAuto/setores/<setor>/nexus`) e sobem direto à `main`; a pasta aberta pode estar dias atrás. Caso que criou a
regra: em 14/10/2026 esta pasta estava 26 commits atrás do GitHub, e o Clima de 10 a 13/10 existia só no disco dela.
- **Antes de dizer o que existe ou o que falta:** `git fetch`, e olhe `git log origin/main` (não o `main` local),
  `git worktree list` e `git branch --no-merged origin/main` (o que está em andamento noutro ramo).
- **Trabalho solto na pasta:** compare cada arquivo com o `origin/main` antes de commitar; o que outra sessão já subiu
  vence o solto, e o solto que não existe em lugar nenhum é o que precisa de commit.
- **O que está no ar:** `curl -s https://app.gridco.com.br/saude` dá o commit. Produção segue o `origin/main` sozinha: o
  timer `deploy/nexus-atualizar.timer` roda o `deploy/atualizar.sh` a cada 2 min (busca, confere o boot fora da pasta do
  serviço, anda e reinicia; `DEPLOY.md`, seção 8). Push na `main` = produção reiniciada em ~2 min, **menos no horário
  útil (segunda a sexta, 7h às 19h): aí sai no máximo um reinício por hora** (16/11/2026). O push que chega antes de a
  hora fechar espera, e o `/saude` diz qual commit espera e a que horas sobe (`"espera"`); não é deploy quebrado.
- **No Git Bash do Windows o `git` não lê `<(...)`** (substituição de processo): o `git diff --no-index <(...) arquivo`
  sai vazio, e vazio parece "igual". Compare com `cmp`, arquivo temporário ou Python.

## Rodar

```
copie .env.example para .env e preencha
python app.py                 -> http://localhost:5070
python -m pytest -q
```

Sem o `.env` completo o app não sobe, e diz qual variável falta.

**A Performance no PC (10/10/2026).** Com `NEXUS_PLATAFORMA_LOCAL=http://127.0.0.1:5050` e a `NEXUS_PLATAFORMA_URL`
vazia no `.env`, a 5070 junta o Nexus e a plataforma local num endereço só (a mesma divisão do Caddy com o Nexus na raiz,
`app.juntar_com_a_plataforma`), e as telas da Performance abrem em `localhost:5070`. Precisa da MESMA `NEXUS_SSO_CHAVE`
no `.env` do Nexus e no `tokens.txt` da plataforma, e a 5050 no código da porta única. Sem a variável, a 5070 é só o Nexus,
e a moldura diz "configurada em outra origem" (o caso que motivou: o Levi abriu o Tempo real e viu esse aviso).

**Para provar uma mudança, não reinicie a 5070** (é o Nexus que o Levi usa): suba a worktree noutra porta com
`python ferramentas/subir_copia_de_prova.py --porta 5170 --plataforma http://127.0.0.1:5150` (sem carga no banco, sem ler
o Fracttal ao subir; nada sai para SunOp/API PV nem grava fora da máquina; entra-se pela senha de administrador). O que
depende da MESMA origem do servidor (moldura da plataforma, cookies, `postMessage`) se prova com as duas cópias atrás de
`python ferramentas/porta_local.py` (o papel do Caddy: `--modo raiz` é o servidor de hoje, a fase 4; o padrão,
`--modo prefixo`, com a cópia subida com `--prefixo /nexus`, prova a volta, e `--reescrita-do-servidor` imita a camada
que o servidor teve até a fase 4, ver `nexus/casca/CLAUDE.md`; para a moldura da Performance, com
`--plataforma ""` e a mesma `NEXUS_SSO_CHAVE` pelo ambiente nas duas cópias, entrando por um nome `*.localhost` para os
cookies não se misturarem com os da 5050 e da 5070). A cópia da plataforma é a `plataforma/subir_copia_de_prova.py` do
PerformancePainel.

## Como o código está organizado

**Leia o `.md` da área em que for mexer** (tabela acima).

- `nexus/torres/<torre>/__init__.py` — uma pasta por torre. Declara `TORRE` e `bp`; é descoberta sozinha.
  **Para construir uma tela**, crie uma view no `bp` da torre com a mesma rota da tela
  (`@bp.route("/mesa")`); ela vence o placeholder. Templates da torre em `nexus/torres/<torre>/templates/<torre>/`.
- `nexus/torres/oscreator/` — além da torre, traz o **OS Creator Web** (nasceu como cópia do `oem`; desde 31/10/2026 o
  Nexus é a casa dele e o oem, o app de mesa, está congelado) e a ponte `/os/*` (`ponte.py`), fora de `/t/<torre>` porque o
  cookie do login do Fracttal só chega em `/os` (a ponte do inventário do PCM, `nexus/pcm/inventario/ponte_os.py`, mora em
  `/os/_nexus/inventario` pelo mesmo motivo). Leia o `README.md` de lá antes de mexer. Não há mais sincronia com o oem:
  nada se leva para lá, e não se escreve em `C:\GridcoBuild\oem`.
- `nexus/auth/` — o portão de login. Toda rota exige sessão, exceto as de `ROTAS_PUBLICAS` (as dos terceiros do SSO da
  zeladoria moram em `nexus/sso/publicas.py`, que o portão lê, desde 21/12/2026).
  Rota pública nova entra ali, conscientemente; o teste `test_toda_rota_nao_publica_exige_login` pega o esquecimento.
- `nexus/casca/` — Início, troca de tema, `/saude`, contexto dos templates (menu, setor, tema). A cadeira saiu em
  12/10/2026: o que cada pessoa vê é o setor dela (`nexus/auth/setor_telas.py`, Base → Acessos; `nexus/casca/CLAUDE.md`).
- `nexus/static/nexus.css` — tokens do Design System Grid Co. nos dois temas (escuro, o padrão, e claro).

## Regras

- **Endereço do Nexus nunca a partir da raiz** (09/10/2026): ele pode rodar debaixo de um prefixo (`NEXUS_PREFIXO`). No
  servidor foi `/nexus` até a fase 4; hoje está na raiz de `app.gridco.com.br`, e o prefixo é a volta. Template
  `{{ raiz }}/...`, `url_for` ou `|na_raiz`; Python `na_raiz()`; JavaScript `nexusRota()` (`nexus/casca/CLAUDE.md`).
- **Origem de dado:** nada de Excel nem OneDrive. Dado vem da API `db_performace` (PostgreSQL da T.I.).
  A API é compartilhada por vários sistemas: nada que identifique pessoa vai para ela em claro
  (cifrado ou como HMAC).
- **Sempre pt-BR**, inclusive comentários. **Sem emoji na interface**; severidade por cor e palavra.
- **Explicação de tela no "!" amarelo ao lado do título** (05/11/2026, "padrão nexus!"): "Entenda esta tela", "De onde
  vem", "Como se conta", "Como ler", "Como vale", "O que é" e legendas vão no `_explica.html`, nunca soltos na tela
  (`DESIGN.md`).
- Tema escuro **navy** (`#090d18` / `#161d30`) + verde Grid, o padrão, que não muda. Nunca lilás (o `#191528` do mockup não
  entra). O claro (08/10/2026) é escolha da pessoa, pelo botão do topo. **Cor só por token**, nos dois temas do
  `nexus.css`: nada de `#hex` ou `rgba()` em regra de CSS nem em template (`nexus/casca/CLAUDE.md`, seção Tema).
- Comentário de código explica **por quê**, de preferência com o caso real que motivou a regra.
- **Nome de colega não entra em arquivo versionado** (o repositório é público; nome de técnico ou supervisor ao lado de
  nota, ronda ou pendência é dado pessoal ligado a desempenho): cite pelo papel ("um técnico", "o supervisor da equipe
  X", "o programador do PCM"); fixture de teste com nome fictício. `tests/test_sem_nomes_no_repositorio.py` monta a
  lista de nomes só na memória (cadastro, App, livro de rondas) e falha com `caminho:linha`. **Ele só roda com o
  `.env`** (sem ele, pula): numa worktree, copie o `.env` antes da suíte (em 18/10/2026 três arquivos com nome passaram
  assim, pelas worktrees sem `.env`). O histórico do git
  anterior a 08/10/2026 ainda tem nomes (não se reescreve).
- **Valor de contrato, citação de cliente ou de fornecedor e e-mail de terceiro não entram em arquivo versionado**
  (19/11/2026, depois da varredura do histórico). E não se censura: o texto vai cifrado para o banco do Nexus e a tela de
  quem está logado mostra tudo (Levi: "Tem que estar no banco do Nexus e aí quem tiver um acesso do Nexus vai ter a
  informação completa"). O arquivo guarda a ficha; o livro `nexus_textos_reservados` guarda o texto. Regra, ferramenta e
  prova: `nexus/dados/CLAUDE.md`, "Os textos reservados".
- **Segredos** só no `.env` (gitignorado). Nunca imprima `NEXUS_SENHA_ADMIN` nem `NEXUS_SECRET_KEY`,
  nunca desligue o portão de login. Para validar tela atrás da senha, faça login por sessão lendo o `.env`.
- Commit só quando pedido. Há deploy automático: push na `main` vai para produção em ~2 min, com restart. **No horário
  útil, no máximo um reinício por hora** (Levi, 16/11/2026; cada reinício esfria as telas de todos por 15 a 20 min):
  junte o que der num push só. `[agora]` na mensagem do commit sobe na hora; use só para o que não pode esperar
  (produção quebrada), senão a regra não vale nada.
- **Quem sobe o quê:** os administradores (Levi) commitam direto na `main`. Quem programa o COS e a Engenharia (esta
  desde 27/10/2026) entra por pull request, e a conferência `pasta-da-area` só aprova o que mexe na área de quem abriu o
  pedido ("Como entregar" no `CLAUDE.md` de `nexus/torres/cos/` e `nexus/torres/engenharia/`). Quem obriga é a regra da
  `main` no GitHub (ruleset "main: pull request e pasta de cada área"). As áreas (as pastas) estão no
  `.github/workflows/pasta-da-area.yml`; quem é de cada uma, nas variáveis do repositório `LOGINS_COS`,
  `LOGINS_ENGENHARIA`, `LOGINS_HSEQ` e `LOGINS_CONTRATOS` (o login traz o nome: fora do código público). Quem programa a
  Engenharia tem o papel **write**; o admin passa por cima da regra, com a conferência vermelha e tudo. Desde dezembro de
  2026 o GitHub bloqueia o `pull_request_target` em repositório público e a conferência falha em 0 s (startup_failure):
  o pedido de quem tem **write** só entra pelo admin. O programador do COS ficou admin por decisão do Levi (27/10/2026):
  para ele a conferência só avisa. O HEAD da zeladoria também (11/11/2026, Levi: "Direto na main"): programa a Zeladoria
  e sobe direto na `main` ("Como entregar" no `CLAUDE.md` de `nexus/torres/zeladoria/`). Quem programa a Segurança ·
  HSEQ sobe direto na `main` desde 16/12/2026 (Levi: "Ela pode dar o push na main"), com o papel **maintain**, que a
  regra da `main` deixa passar e que não mexe nas configurações do repositório; o que pode e o que não pode (visual novo
  com o dado que existe, sim; estrutura de dados nova, alterada ou descontinuada, não) está no "Como entregar" do
  `nexus/torres/hseq/CLAUDE.md`. Quem analisa os Contratos (10/12/2026, Levi: o mesmo acesso do programador do COS) é
  admin e entra por pull request na área dos Contratos (`LOGINS_CONTRATOS`), com a conferência só avisando
  (`nexus/contratos/ROTEIRO.md`, seção 5).
- Antes de dar algo por pronto: testes passando e a tela conferida no navegador (desktop e 375 px).
- Teste com data fixa (`AGORA = datetime(...)`) que passa por código que lê `datetime.now` **congela esse relógio no
  teste** (monkeypatch do `datetime` do módulo, só o `now` parado em AGORA). Com o relógio real ele vira bomba-relógio:
  `test_o_pulso_conta_so_o_fracttal` quebrou sozinho em 09/11/2026, quando a OS "nova" do teste (02/11) passou dos 7 dias
  do pulso. Para provar, simule hoje + 30 dias.
