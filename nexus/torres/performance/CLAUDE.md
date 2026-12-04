# CLAUDE.md — torre Performance

| Tela | Estado | De onde vem |
|---|---|---|
| Análise das usinas, Sala de controle, Visão gerencial, Rondas de Trackers, Comentários (desde 03/11/2026; o Criador de relatório e o Relatório semanal foram para Relatórios → Central de emissão em 13/10/2026; os endereços antigos levam para lá) | a tela da Plataforma de Performance numa moldura (porta única, 09/10/2026): o passe abre a sessão da plataforma e ela desenha a tela, com leitura e gravação. Sem a `NEXUS_SSO_CHAVE`, "Performance ainda não ligada neste servidor". Sem a faixa "<tela> · Plataforma de Performance" (13/10/2026, "suma esse 2° cabeçalho"). **Saíram em 03/12/2026** (o dono: "Tempo real virou sala de controle [...] Painel NOC, diagnóstico e disponibilidade virou análise das usinas"; Strings e trackers e o Gêmeo digital também foram para a Sala): Tempo real, Strings e trackers e Gêmeo digital → Sala de controle; Painel NOC, Diagnóstico e Disponibilidade → Análise das usinas. O endereço antigo `/t/performance/<id>` responde 308 para a tela nova (`telas_que_mudaram` no `__init__.py`, uma rota fixa por endereço: o placeholder `/<tela_id>` vencia um `<any(...)>`) e a marca antiga em Base → Acessos vale para a nova (`setor_telas.RENOMEADAS`). Com elas saíram o seletor de usina do Diagnóstico, o modo TV do Painel NOC (`moldura_tv.html`; o `?tv=1` antigo abre a tela de sempre) e a reserva do Tempo real pela ponte de 04/10 (a rota `/t/performance/plataforma/...`, o `tempo_real.html` e o `ponte_erro.html`) | as views saem de `registrar_molduras` (`nexus/torres/moldura.py`), o mapa e o passe de `nexus/performance/porta.py`, os templates `performance/moldura.html` e `_porta.html` e o `nexus/static/porta.js`: leia a seção "Porta única" de `nexus/performance/CLAUDE.md`. Prova dos 308: `tests/test_performance_telas_que_mudaram_03_12.py` |
| Clima e risco | foi para a Usinas 360° em 24/11/2026 (`/t/campo/clima`, `torres/campo/clima_tela.py`; Levi: "clima e risco vai para usinas 360"); `/t/performance/clima/...` responde 308 (`mapa_tela.py`) | `nexus/performance/clima/` (a regra fica aqui) |
| Quadro da equipe (04/11/2026) | o Quadro da equipe da Engenharia clonado para a Performance (Levi: "clone o quadro de equipe da engenharia para o time de performance com as pessoas da performance"; "tira do BASE > ACESSOS > PESSOAS E SETORES"): supercards por pessoa, a faixa de números e o kanban das OS do Fracttal, o mesmo template. A mesma leitura que não some do quadro da Engenharia (10/11/2026: cada pessoa à parte, a última leitura no disco em `quadro_equipe_performance.json.gz`). **A equipe é o setor Performance** de Base → Acessos → Pessoas e setores (a última decisão de cada pessoa, livro `nexus_setores`), pelo id do Fracttal guardado na decisão (sem casar nome; homônimo fora); pessoa do setor que o Fracttal não tem sai em "Não achei no Fracttal: id N". **O clique abre a página da OS da Engenharia** (09/11/2026, Levi: "quando clico na parte de performance não abre a tela personalizada"; até então era o card do OS Creator), `/t/engenharia/equipe/os/<nº>?de=performance`: a página é do chat da Engenharia e não é copiada, para herdar o que ela ganhar (o editar o início e o fim da atividade, o anexo). O `?de=performance` diz de onde a pessoa veio; a volta para este quadro e a passagem do setor Performance pelo portão da página são da Engenharia. **Os Parâmetros** (09/11/2026, Levi: "no estilo de filtros do OS Creator, suspenso porém ao salvar o parâmetro deixa filtrado fixo mesmo que carregue ou reinicie"): depois da busca, o painel suspenso do modelo A do Histórico com Responsável e Etiqueta (listas com busca) e o Salvar; o salvo fica no localStorage do navegador (`kb_parametros_<area>`, um por quadro), some o supercard de quem ficou fora e aparece como etiqueta com × embaixo da barra. A faixa de números do topo segue sendo a da equipe toda. Vale nos dois quadros (o template é um só). **O pulso** da OS aberta parada há mais de 7 dias conta só o Fracttal (a mexida nas tarefas e a criação): a Performance não tem livro de OS. Do setor Performance (`do_setor`): quem é dele vê sem marcar em Acessos. Estado próprio (a cópia de 5 min, o "pronto antes de abrir" de 2 h e a leitura 330 s depois de subir, no `instalar` da Engenharia), separado do quadro da Engenharia | `nexus/performance/quadro_equipe.py` (a leitura, reusa `nexus/engenharia/os_equipe.py`), a rota `equipe()` no `__init__.py` daqui (os supercards e a faixa são os da torre Engenharia), o template `engenharia/equipe.html` com `area="performance"`. Prova: `python -m pytest -q tests/test_performance_quadro_equipe.py` (a rota calcula o pulso com `datetime.now`; o teste para esse relógio em AGORA, senão quebra quando as OS do teste passam dos 7 dias, como em 09/11/2026) |
| Mapa de risco | saiu em 24/11/2026 (Levi: "Mapa de risco pode tirar. Já está tudo lá na parte de mapa de equipe"): `/t/performance/clima/mapa` leva ao Mapa de equipe com as usinas e o clima (`/t/campo/equipe?ver=usinas&clima=1`); a tela, o modo TV, os `_mapa_*.html` e o `clima-mapa.js/.css` foram apagados | o modelo `nexus/performance/clima/mapa.py` segue (o Mapa de equipe o usa) |
| ETMs (24/11/2026) | as OS das estações meteorológicas, que vieram da Engenharia: Estações em Aberto, Planner, Histórico e Fechamentos, com a cópia em disco e o chat da usina com caixa de comentar (seção "ETMs", abaixo); e as abas Satélite e Análise, a planilha de análise de ETM da Engenharia (seções "ETMs › Satélite" e "ETMs › Análise") | Fracttal (cópia em disco), o livro `nexus_engenharia_etm` e o `nexus_performance_etm` (o comentário avulso da usina, 26/11) |

| Coletas | desde 11/11/2026: o Conversor Grid Co. do backoffice (o .exe) dentro do Nexus: Arquivos, Resultado e Furos de coleta. O BD vem do banco com o mapa de fórmulas que a coleta sobe (livro `bd_formulas`); sem ele, o BD em Excel solto junto. A saída é a planilha para colar, nada vai ao BD. Desde 16/11/2026 tem a sub-aba **Furos de coleta** (`/coletas/furos-de-coleta`): o relatório R01 da analista calculado pelo Nexus (banco + COS), com a validação de todos no servidor | `coletas_tela.py` e `furos_tela.py` (rotas), `performance/coletas_furos.html` com `static/coletas-furos.js` (a aba dos furos), `performance/coletas.html` (a casca com o "!") e `performance/coletas_app.html` (GERADO da tela do .exe por `ferramentas/portar_tela_conversor.py`), `nexus/static/coletas/furos.js` (gerado): leia `nexus/performance/coletas/CLAUDE.md` |

A regra mora em `nexus/performance/`; aqui ficam as rotas e os templates. As molduras seguem o padrão do OS Creator (`.conteudo--moldura`), com as classes `.porta-*` no `nexus.css` (as `.ponte-*` saíram com a reserva do Tempo real em 03/12/2026). Os ids das telas que já existiam não mudaram (viraram endereço e favorito); Acompanhamento COS (torre COS) e Chaves das fontes (torre Base, só admin) usam a mesma moldura. A moldura em si (o passe, o iframe e o `porta.js`) fica em `_porta.html` desde 14/10/2026, porque também entra na coluna da direita da Central de emissão (`relatorios/moldura.html`); e `registrar_molduras(..., abas=...)` põe abas acima dela, a da plataforma e páginas do Nexus ao lado (Chaves das fontes → Fontes da Performance | Nexus).

O Vincular OS (20/10/2026, nasceu em Strings e trackers, que foi para a Sala de controle em 03/12/2026) grava no banco do Nexus: a OS ligada a cada falha de string ou tracker vai ao livro `nexus_falhas · fato_decisao_vinculo_os`, gravado e lido pela própria plataforma. O Nexus só o cataloga: grão, colunas e regras em `nexus/dados/CLAUDE.md` ("Vínculo de OS às falhas").

**Análise das usinas** (25/11/2026; o dono: "aquela nova visão que vai substituir painel NOC, histórico de PR,
disponibilidade, vai trazer os expurgos" e "a gente vai chamar de análise das usinas"): tela da Plataforma de Performance
na moldura (`/painel/analise-das-usinas`), a PRIMEIRA do menu da Performance. O mapa da porta única ganhou a linha nos dois
lados no mesmo trabalho (`nexus/performance/porta.py` e `plataforma/porta_nexus.py`). O desenho, as regras e as entregas
estão no repositório da plataforma, em `docs/analise-das-usinas.md`. Com o OK dele (03/12/2026), o Painel NOC, o
Diagnóstico e a Disponibilidade saíram e levam a ela; o mapa ficou com 12 telas (assinatura `a367b456b4b85a40`).

**Sala de controle** (16/11/2026; o dono: "uma visão parecida com essa para performance", a partir do Control room de um
portal de fora): mais uma tela da Plataforma de Performance na moldura (`/painel/sala-de-controle`), logo depois da Análise
das usinas no menu; desde 03/12/2026 o Tempo real, Strings e trackers e o Gêmeo digital levam a ela. A fonte do tempo real na lateral, o que falta acompanhar na frente, e a usina com as strings, os trackers e a
estação. Nesta 1ª entrega ela só lê. A tela, as regras do dono e as próximas entregas estão na plataforma:
`docs/sala-de-controle.md` e `plataforma/CLAUDE.md` (seção "Sala de controle da Performance"). Quem a vê: marcar em
Base → Acessos, como as outras (quem tinha o Tempo real, Strings e trackers ou o Gêmeo marcado ganhou a Sala).

**A Sala de controle lê o "abaixo dos demais" daqui** (16/11/2026, entrega 3 dela): `GET /t/performance/sala-de-controle/abaixo?mes=`
(`sala_tela.py`) devolve o mesmo resultado do mural da Coletas (`servico.furos_mural`, só com os BDs do banco), para a
tela da plataforma mostrar sem refazer a conta. Abre para quem tem a tela "Sala de controle" (o caminho fica debaixo
dela), sem depender de ter a Coletas; o resultado fica no mesmo cofre do mural. Prova: `tests/test_coletas.py`
(`test_a_sala_de_controle_le_o_abaixo_dos_demais_daqui`).

**O novo da Sala de controle no sino do topo** (16/11/2026): `nexus/performance/sala_novas.py` pergunta à plataforma, pela
ponte de leitura, o novo de quem está na sessão (`/api/sala/novas?pessoa=<e-mail>`; a regra é de lá) e o `casca._perf_do_sino`
o põe no sino, por USINA ("3 strings em 2 inversores · 5 trackers"), só para quem tem a tela. O sino nunca espera a
plataforma: vale a cópia de 2 min por pessoa, lida por trás; a falha é tentada de novo depois de 5 min. O número do sino
soma as USINAS, não as strings. Some quando a pessoa abre o inversor (ou os trackers) na Sala. Prova:
`tests/test_sala_novas_sino.py`.
O clique abre a Sala NA usina e nos equipamentos citados (22/11/2026, Levi: "tem que abrir exatamente na usina e nos
equipamentos citados, se não, não serve"): a plataforma manda QUAIS inversores (`inv`) e trackers (`trk`) e o
`sala_novas.link` monta `/t/performance/sala-de-controle?p=/painel/sala-de-controle?usina=&aba=&inv=&trk=`. O destino da
porta vale até 2048 letras: a lista que não cabe sai do link (os trackers primeiro, depois os inversores) e a Sala aponta
o novo da usina pela mesma regra. Quem lê o link é a Sala (`irParaNovo` no `sala_controle.html` da plataforma).

**A Sala de controle lê o que o Monitoramento do COS lê** (16/11/2026; Levi: "A lista de usinas do Monitoramento do COS
[...] puxe a lista"): `GET /t/performance/sala-de-controle/cos/usinas` (as usinas do Monitoramento, pelo
`andamento.ler_geracao` e o `cos.monitoramento._linha`) e `/cos/inversores` (os cartões do SCADA da Ronda COS enxutos, pelo
`andamento.ler_ao_vivo`, 30 s de cópia), em `sala_tela.py`. É a chave do Andamento deste servidor que lê; a tela da
plataforma só pede ao Nexus. Abre para quem tem a tela da Sala, sem depender de ter o Monitoramento do COS. Prova:
`tests/test_cos_monitoramento.py` (os três últimos testes). **E as strings do dia** (16/11, noite; "a leitura das
strings e inversores na API COS > MONITORAMENTO é super rápida [...] aplique"): `/cos/entradas?inv=<logger>:<modbus>&dia=`
devolve o EntradasDoDia da Ronda COS sem mexer, pela mesma `ler_ao_vivo` e as mesmas cópias da janela dos inversores
(60 s hoje, que vai sem o dia; 1 h o dia que passou). A Sala usa na curva de strings das usinas da API PV com logger. Desde 17/11 o `/cos/inversores` manda também `ss`
(o índice e a corrente de agora de cada string): a Sala confere por ele a ligação do inversor antes de usar a curva.

**A janela de criar OS da Sala de controle** (19/11/2026; Levi: "quando tiver deslogado do Fractal, aparecer só um pop-up
só um cardzinho no meio para logar, porque ele redireciona para uma aba do OS Creator que eu não consigo voltar para a sala
de comando"; "dobre o tamanho também do card do OS Creator quando abre"; "quando eu selecionasse um item e ele fosse
reconhecido no Fractal, ele também já aparecesse ali no topo do OS Creator"). A Sala abre `/os/performance/criar?...&janela=1
&origem=sala-de-controle...` num iframe dela (frames: a casca do Nexus > a Sala, página da plataforma > a janela). O que o
Nexus faz para ela:
- **O login que cai na janela não leva a pessoa embora.** São duas portas: (a) o Nexus aberto pelo **Fracttal** cuja sessão
  caiu: a ponte `encerrar` → `/entrar` dentro da janela, e o `entrar.html` chama `window.parent.gcSalaEntrar(motivo)` quando
  o pai não é o topo, é da mesma origem e tem a função (senão, troca a janela de cima como sempre); a Sala mostra o cartão
  e abre o Entrar numa janela à parte com `next=/t/_janela/entrou`, que avisa a Sala (`{gc: "nexus-entrou"}`, só para a
  mesma origem) e fecha (`casca.janela_entrou`, no `setor_telas.LIVRES`). (b) O Nexus aberto pela **Microsoft** (ou pela
  senha de administrador) sem o login do Fracttal do OS Creator: o `exige_sessao` manda ao `/os/login`, e o login saía da
  moldura pelo `__osTopo` da ponte, que sobe até a página de baixo da casca, a própria Sala. Agora o `_tela_login` diz
  `em_janela` quando o `next` traz `janela=1` e `origem=sala-de-controle...`, e o login fica na janela, maior (`os-sala`);
  depois de entrar, o `next` volta à criação na mesma janela. **Atenção para a Sala:** no caso (b) o `/os/_nexus/sessao`
  responde `{"ok": true}` (só confere quem entrou pelo Fracttal); quem diz se o OS Creator tem o login do Fracttal é o
  `/os/_nexus/quem` (e-mail vazio = não tem).
- **Maior para ler:** `html.os-sala{zoom:1.5}` (os.css do OS Creator), posto pelo `<head>` do `base.html` só com `janela=1`
  e `origem=sala-de-controle`; a janela do Tempo real e a do prontuário (também `janela=1`) seguem como estavam.
- **Os reconhecidos no topo:** o `perf.js` (`comSugeridosNoTopo`, `avisoDoTopo`) põe os ativos do link que o Fracttal
  reconheceu no topo da tabela (na ordem em que vieram, uma vez: marcar e desmarcar não reordena) e o aviso
  `#sug_topo` no alto da tela; o que não foi achado vai no mesmo aviso, em cor de alerta. No plano de tracker, "Não achei
  ... no de-para de trackers desta usina com o Fracttal" (serve à usina sem de-para e ao id errado numa usina com de-para;
  antes dizia "Não há de-para" mesmo quando só aquele id não batia, 19/11/2026): a lista já é só de estruturas de tracker (o
  `perf_alvos.get_performance_alvos` do plano de tracker devolve o generalizado, os conjuntos e os individuais, nada mais).
  A usina do link que não se acha (`avisoUsinaFalta`, 19/11/2026) também vai no aviso: conferido em produção, a Sala
  mandava "PEII" e o Fracttal tem "Axis - Petrolina 2 - PE"; o perf.js só casa por igual ou contém, nada era escolhido e o
  aviso ficava escondido. A Sala passou a mandar o nome do Fracttal (a "Usina Fractall" do cadastro, o mesmo de-para do
  Criar OS do Tempo real: `/api/os-creator/fractall-usinas` da plataforma).
- Prova: `tests/test_sala_janela_19_11.py` (o Entrar e o recorte dos sugeridos rodados no node).

## Limitações de potência (19/11/2026; `nexus/campo/limitacoes.py`, `limitacoes_tela.py`, `performance/limitacoes.html`)

Levi, 19/11/2026: "crie [...] um campo onde as pessoas consigam colocar limitações de potência dos inversores. E aí vai
ser usado também para o cálculo dos expurgos. Aí aquela limitação de potência pode ser de todos os inversores ou só de
alguns, de acordo com os inversores do fractal". Nasceu na Usinas 360° e, na mesma noite, veio para cá: "limitação de
potência quero na parte de performance e quero algo bem feito e construído!". É o 1º pedaço dos expurgos de contrato (os
outros: o cálculo na nota do contrato e o cruzamento com a planilha de tickets).

- **A tela** (`/t/performance/limitacoes`, logo depois da Visão gerencial; `do_setor=PERFORMANCE`). De cima para baixo:
  o parecer numa frase (`limitacoes.resumo`: quantas em andamento, em quantas usinas, inversores, kW retidos, o que vai
  para o expurgo e o que está sem a potência); cinco cartões (em andamento, usinas, inversores, potência retida agora,
  sem potência informada, este em âmbar quando > 0); o painel "Registrar uma limitação" FECHADO (abre pelo botão do alto,
  pela usina escolhida, por `?editar=` ou quando a gravação foi recusada); as usinas em andamento, a de mais kW retidos
  primeiro, cada uma com o MAPA dos inversores do Fracttal (`mapa_da_usina`: o aceso está limitado agora, com o %) e a
  tabela das limitações; as encerradas num `<details>` fechado no fim.
- **O formulário**: escolhida a usina (GET `?usina=`), os inversores do Fracttal viram quadrinhos clicáveis (família
  INVR da dimensão de equipamento, `estrutura_usina.ativos_da_usina`, a mesma régua de código que a disponibilidade usa);
  o que já tem limitação em andamento vem tracejado com "já limitado desde dd/mm (pct%)". "Todos os inversores" apaga a
  escolha um a um. A conta da potência retida aparece enquanto se digita (`static/limitacoes.js`, só prévia; a que vale
  é a do servidor). Responsabilidade em três botões: "Não · expurgo", "Parcial", "Sim · da Grid". O "!" ao lado do
  título explica cada campo.
- **Os campos** são os da aba "Inv. com lim. de potência" da planilha de tickets (90 linhas, parada desde 09/2026), para o
  time trocar a planilha pelo Nexus: inversores, potência nominal de cada um (kW), limite em % da nominal liberado, causa,
  responsabilidade da Grid Co. (sim, não, parcial: é ela que decide o expurgo), clipagem (a "Gravidade" da planilha),
  início, fim (vazio = segue limitado) e os comentários para o cliente e geral.
- **O livro** `nexus_limitacao_inversor · fato_versao_limitacao` (no catálogo antes da 1ª gravação; só cresce): 1 linha =
  1 versão (registrou, alterou, encerrou, excluiu); vale a última de cada `limitacao_id`. A causa, os comentários e o nome
  de quem registrou vão cifrados (regra 8). O mesmo envio duas vezes não duplica (`novo_id`).
- **Quem registra**: quem entrou com o login (Fracttal ou Microsoft); a senha de administrador não diz quem é, e o
  formulário fica desligado com o aviso.
- **Sem a potência nominal** a limitação é guardada, mas não entra no cálculo do expurgo (a lista mostra "sem a
  potência", o cartão conta); nada de potência inventada. A potência AC nominal por inversor não existe no Nexus (só o
  kWp DC da Base › Equipamentos, e ligado ao código do Fracttal em poucos inversores).
- **Para o expurgo**: `limitacoes.no_periodo(usina_id, inicio, fim)` devolve as que tocam o período, com `kw_limitados`
  (nominal × inversores × (1 − limite)).
- Sem banco, a tela abre e diz o que faltou. Prova: `tests/test_campo_limitacoes_19_11.py` (banco de mentira). Bancada
  local com dado de mentira: `limitacoes_bancada.py` no scratchpad da conversa (porta 5107).

## Metas das usinas: foi para a Base (25/11/2026)

Nasceu aqui às 01:40 de 25/11/2026 e foi para a Base no mesmo dia (Levi: "metas das usinas tem que estar na parte de
base [...] Na performance a gente vai focar na performance em si"). `/t/performance/metas...` responde 308 para
`/t/base/metas...` (`metas_mudou`, no fim do `__init__`). A seção mora em `nexus/cadastro/CLAUDE.md`.

## ETMs › Satélite (02/12/2026): quais usinas recebem irradiação de satélite no BD

Levi, 02/12/2026: "na parte de performance ETM, quero conseguir ter o controle das usinas que vão receber esses dados de
estação". Página própria (`etm_satelite_tela.py`, `templates/performance/etm_satelite.html`, `static/etm_satelite.css`), com
a mesma barra de abas das ETMs (o link "Satélite" na `etm.html` não tem `data-aba`: o JS das outras quatro não o toma). A
regra e o livro em `nexus/performance/satelite_controle.py`. **Quem grava o BD é o coletor** (fechamento noturno, pedido
mandado ao chat Coleta de Dados em 02/12): ele lê a aba `usinas_satelite` do livro `nexus_etm_satelite` pela API aberta e
preenche o GHI do SARAH-3 e do INPE; a tela só decide quem recebe e como.

- **Os dois modos** (o que foi feito à mão no BD_Performance em 02/12, regra 20 do CLAUDE.md do coletor): `colunas` (as
  colunas "Satélite GHI SARAH-3/INPE (kWh/m²)" à direita do GHI e o IPOA DEF que usa o satélite só no dia sem medição:
  Marialva, Castelo do Piauí, Demerval Lobão) e `ipoa` (o satélite escolhido no IPOA VAZIO, em amarelo: as 7 usinas
  SolarEdge, cuja ETM parou na fonte em 05/11). O nome das colunas NÃO começa com "GHI": o coletor, a plataforma e o furos_r01
  acham a medição por "começa com GHI", e a coluna viraria furo/OS.
- **A regra** (fixa; mudar é pedido, não campo): SARAH-3; INPE quando o PR do SARAH sai de 60-100% e o do INPE fica dentro.
  O kWp é o do cadastro do Nexus (potência real, ou a contratual), lido NO SERVIDOR na hora de pôr a usina; a página não
  manda kWp (teste `test_por_pela_tela_usa_o_kwp_do_cadastro_e_nao_o_da_pagina`). Decisões do Levi em 02/12: kWp do cadastro,
  limiares fixos, tirar não apaga o gravado, quem mexe = Performance + administrador (`_quem_pode_etm`).
- **Sem o livro vale a SEMENTE** (as 10 usinas de 02/12, a mesma lista fixa do coletor); a 1ª decisão grava a semente junto
  (origem `semente`), para o histórico começar nela. A tela diz "Lista inicial de 02/12/2026, ainda não gravada".
- **Último dia no BD**: `estado.json`, por trás, lê a aba de cada usina no banco (cópia de 10 min): no modo `colunas`, o
  último dia com a coluna de satélite; no `ipoa`, o último com IPOA DEF (o banco não guarda o amarelo).
- Prova: `tests/test_performance_etm_satelite_02_12.py`.

### Ver o satélite de uma usina (02/12/2026)

Levi, 02/12/2026: "todas as usinas que tiverem latitude, longitude, seja possível ver o dado de ETM desse dia, se tiver
[...] a gente vai colocar lá o período, escolher a usina e já vai puxar automaticamente". Perguntado: o **servidor busca na
hora** (a chave em Base › Chaves) e o histórico começa em **01/10/2026**. Seção da mesma página, para todos que a veem (só
leitura); a conta em `nexus/performance/satelite_consulta.py`, a rota `consulta.json` no `etm_satelite_tela.py`.

- **Quais usinas**: as em operação com coordenada no Brasil, a mesma lista do Clima e risco (`clima.usinas.do_app`). A
  página recebe só id, nome e cliente; a coordenada fica no servidor (teste `_sem_coordenada`). Filtro digitável (datalist),
  De e Até sem valor inicial; busca sozinha quando os três estão preenchidos.
- **As três fontes, em paralelo, cada uma falha por si** (a tela diz qual e mostra as outras): SARAH-3 (Open-Meteo, horário
  → dia, só o dia publicado inteiro, ~2 dias de atraso), INPE (o binário diário GOES-19, 2 bytes do pixel por dia, cópia em
  disco em `NEXUS_DADOS/satelite/inpe_pixels.json`, só do que não muda mais) e a ETM (IPOA e GHI CRUS das abas que o de-para
  publicado liga à usina; nunca o IPOA DEF, que pode ser satélite). O formato medido de cada uma está no docstring do módulo.
- **Dia preenchido pelo satélite**: na usina da lista no modo `ipoa`, o IPOA igual ao SARAH-3 ou ao INPE a partir do
  "desde" sai como "satélite", nunca como ETM.
- **Na frente**: a média por dia de cada fonte (com quantos dias ela tem) e o SARAH-3 contra o GHI da ETM nos dias com os
  dois; o gráfico (um eixo, kWh/m²/dia; a ETM com a cor do Clima e risco, `--serie-etm`); o dia a dia fechado.
- **Saída do servidor**: `satellite-api.open-meteo.com` (ou o `customer-` com a chave) e `ftp.cptec.inpe.br` (DEPLOY.md,
  seção 0) já estavam abertas: no ar em 02/12/2026, a Marialva 1 em nov/2026 veio com 30 de 30 dias nas duas fontes, iguais
  valor a valor às colunas de satélite gravadas no BD (diferença 0,000). Servidor novo sem elas: as duas saem "fora: sem
  resposta" e a ETM aparece sozinha.
- Prova: `tests/test_performance_satelite_consulta_02_12.py` (nada vai à rede).

## ETMs › Análise (04/12/2026): a planilha de análise de ETM da Engenharia

Sugestão de um engenheiro da Engenharia (16/11/2026, "Planilha de Análise de ETMs", a planilha padrão da Engenharia que
ele passou para HTML) e Levi, 04/12/2026: "Inclua essa sugestão [...] identifica o objetivo [...], desenha, sobe". **Para
que serve:** a pessoa sobe ou cola a série de uma ETM e a tela diz sozinha se a estação mede direito (buracos, valores
congelados, negativos, fora da faixa, POA abaixo do GHI) e quanto ela somou por dia. Antes isso era colar colunas numa
planilha de 33 MB com fórmulas. Aba das ETMs depois da Satélite, na mesma barra (`cn-abas etm-abas`; o link não tem
`data-aba`, como o da Satélite: o JS das quatro abas do app não o toma); quem tem a tela "etm" vê e usa.

- **Onde:** a leitura e as contas em `nexus/performance/etm_analise.py` (puro: sem Flask, sem rede, sem livro); as duas
  rotas em `etm_analise_tela.py` (`GET /t/performance/etm/analise` e `POST /t/performance/etm/analise/processar`); o
  template `templates/performance/etm_analise.html`; o JS `nexus/static/etm-analise.js` (só desenha e reenvia); o CSS
  próprio `nexus/static/etm_analise.css` (o resto é o da Satélite, as classes `sat-*`, e a barra de abas do `campo.css`).
- **De onde vem o dado: o arquivo que a pessoa traz.** NADA é gravado (nem banco, nem livro, nem Fracttal, nem fonte
  paga). O navegador lê o arquivo (ou o texto colado) **uma vez**, guarda **comprimido em gzip** (`CompressionStream`)
  e reenvia esse comprimido com as escolhas (colunas, filtro, dia da curva, dia/mês) a cada mudança; o servidor abre,
  lê e conta de novo e devolve tudo. Assim as contas existem **só em Python** (o JS não faz conta nenhuma que vire
  número: as porcentagens e os somados do quadro vêm prontos em `quadro`, com o mesmo arredondamento do parecer) e nada
  fica no servidor. O gzip veio da revisão de 04/12/2026 (o logger de 12 MB subia 12 MB a cada clique); o texto colado
  vai como `arquivo` com `colado=1` e volta a ser texto no servidor. Sem `CompressionStream`, vai o arquivo como é (lido
  para a memória do mesmo jeito: a troca seguinte não relê o disco) e o colado no campo `texto`. O arquivo que mudou ou
  sumiu do disco depois de escolhido diz "O arquivo mudou no disco: escolha de novo.". Tetos: a página recusa o arquivo
  acima de 24 MB antes de comprimir; o servidor abre o gzip até **25 MB** (`ABERTO_MAX`, o mesmo do pedido sem
  compressão: a compressão poupa a rede, não aumenta o que o servidor lê) e recusa o que passa sem abrir o resto (bomba
  de zip; `zlib.decompressobj` com `max_length`); o gzip cortado diz que veio quebrado. O que vai para a página tem teto
  (curva de 2.880 pontos, 300 buracos, 20 linhas ignoradas); o CSV leva tudo.
- **A leitura:** UTF-16 com BOM (o "Texto Unicode" do Excel), UTF-8 (com BOM) e, se não for, latin-1 (o export do
  SCADA); o .csv.gz também abre. Separador `;`, `,` ou tabulação (colar do
  Excel), escolhido pela consistência das primeiras linhas; aspas; decimal com vírgula ou ponto (com os dois, o último é
  o decimal). Data `DD/MM/AAAA`, `MM/DD/AAAA`, `AAAA/MM/DD` ou `AAAA-MM-DD`; hora com segundos, milissegundos
  (`13:34:59,549`) ou AM/PM (`4:07:08 AM`); ou data e hora numa coluna, também o ISO com fuso (`Z`, `-03:00`,
  `+0000`), que **vale como escrito**: o fuso sai e a hora não é convertida (a planilha usa o relógio do arquivo, e
  converter mudaria o dia das leituras do fim da noite e a janela do filtro). Dia > 12 no 1º campo = DD/MM, no 2º = MM/DD;
  **toda data ≤ 12 é ambígua**: lê DD/MM, diz isso em amarelo e deixa trocar. O formato **longo do SCADA** (`Nome do data
  point,Tempo,Valor,...`, um sensor por linha) vira largo pelo nome do ponto. **Os pontos do mesmo instante nem sempre
  têm o mesmo segundo** (o horizontal às :40 e o inclinado às :43): juntar pelo horário exato deixava cada linha com um
  sensor só e a Diferença, a Razão e o Maior vazios (revisão de 04/12/2026). A referência é o ponto com mais horários
  (no empate, o 1º do arquivo); cada leitura vai para o horário dele mais perto, na grade do passo dele (a até meio
  passo; mais longe, o horário da grade que cai ali). Arredondar para o minuto não serve (:29 e :31, :59 e :01 cairiam
  em minutos diferentes). Se, mesmo assim, mais da metade dos horários com as colunas escolhidas tiver um sensor só (o
  inclinado de 5 em 5 min e o horizontal de 1 em 1), o parecer avisa em atenção. Linha que não
  deu para ler (data que não existe, como 32/11) fica fora, com o número e o motivo; arquivo que não deu para ler
  nenhuma linha volta 400 com "Linha N: motivo", nunca um zero. Horário repetido fica a primeira leitura; fora de ordem
  é ordenado; os dois são contados e ditos (no SCADA, o mesmo ponto duas vezes no mesmo horário também). As colunas que
  a tela oferece são as que têm número em **qualquer** leitura do arquivo (o sensor que só começa a gravar depois das
  primeiras 500 leituras também aparece).
- **As colunas:** a tela propõe GHI, POA e POARI pelo nome e deixa trocar (campos digitáveis; "sem" tira a coluna e as
  contas dela somem). GHI = "GHI"/"Horizontal"; POA = "POA"/"Inclinada", sem "RI"/"REAR"; POARI = "POARI", "POA-RI",
  "POA_RI" ou "REAR"; nunca "ACUM", "MAX" ou "MIN" (o acumulado do datalogger não é irradiância); entre as que servem, a com "MED" ganha.
  O arquivo que só tem "Rad. GHI." e o POA acumulado propõe o GHI, deixa o POA "sem" e diz "O arquivo não tem POA
  instantâneo".
- **As regras da planilha, fiéis:** zero conta como vazio (`IF(x=0,"",x)`); Diferença = POA − GHI e Razão = POA ÷ GHI só
  com os dois; Maior = POA (Razão > 1, o esperado), GHI (0 a 1), IGUAL, NEGATIVO (Razão ≤ 0). **Congelado** = o valor
  igual ao da leitura seguinte, com os dois presentes. **GAP** = a próxima leitura não está a um passo; o passo é a moda
  das diferenças (1 min nos loggers, 5 min em outras fontes; a planilha supõe 1 min), com folga de max(1 s, 2% do passo)
  por causa dos milissegundos. As fórmulas são **por linha** e o filtro só esconde, como na planilha: o congelado e o GAP
  olham a leitura seguinte mesmo escondida, e o resumo, a frequência, os buracos e o dia a dia contam só as visíveis.
  Acumulado do dia = soma × passo em minutos ÷ 60.000 (kWh/m²); dia sem valor do sensor fica vazio, não zero.
  Congelamentos da Diferença = os do POA − os do GHI; da Razão = POA ÷ GHI. Moda empatada = a que aparece primeiro.
- **A faixa física (decisão nossa, a planilha não tem):** leitura fora de −50 a 1.600 W/m² sai das contas e aparece numa
  conta própria, com o primeiro e o último horário, no filtro e no arquivo inteiro (o quadro e o CSV mostram os dois; o
  sensor caído fora da janela escolhida também importa) (o datalogger grava `-654059,3` quando o sensor cai: caso real de
  Guatambu em 31/10/2026; sem a faixa, a média do dia vira lixo). Os negativos de −50 a 0 contam normalmente e o parecer
  diz quantos ("Para saber"): a análise quer vê-los.
- **O parecer (decisão nossa, dita no "!" da tela; as constantes no topo do módulo):** fora da faixa = crítico; POA
  abaixo do GHI em 25% das leituras com os dois = crítico, em 10% = atenção; congelado em 5% das leituras de um sensor =
  crítico (abaixo, atenção); buraco de 1 h ou mais = crítico. A porcentagem sai com uma casa, como o quadro e o CSV.
- **A noite:** arquivo sem as leituras da noite conta o salto da noite como buraco (o maior, de ~10 h), como a planilha;
  a janela de horas do filtro (06:00 a 18:00) tira. Não é erro: é a regra fiel.
- **Baixar o resultado:** o CSV (`;`, decimal com vírgula, UTF-8 com BOM para o Excel) com o resumo, a frequência, os
  buracos e o dia a dia, feito no servidor; texto digitado que começa com `=`, `+`, `-` ou `@` sai com `'` na frente
  (senão o Excel faria conta).
- **Por que não lê do banco (ainda):** o PG só tem a ETM de 5 em 5 minutos (`raw_weather_station`), sem POARI, e a rota
  da plataforma `/api/pg/etm/chart` zera os negativos e corta acima de 1.600 (`_etm_clamp`), o que esconderia
  justamente o que a análise procura (o negativo, o fora da faixa, o congelado de 1 min). **Ler do banco é a próxima
  etapa**, com uma rota nova sem o corte.
- **Prova:** `python -m pytest -q tests/test_performance_etm_analise.py` (fixtures sintéticas de cada formato real:
  DD/MM com vírgula, MM/DD com AM/PM e sem POA instantâneo, RECORD com milissegundos e MED/MAX/MIN, data ambígua, SCADA
  longo em latin-1, colado do Excel com tabulação; e os da revisão: gzip igual ao puro, a bomba recusada, o gzip
  cortado, o SCADA com segundos diferentes e o aviso de um sensor só, a coluna que começa tarde, UTF-16, ISO com fuso,
  o quadro pronto; nada vai à rede; o JS da curva, o do arquivo que mudou e o quadro sem conta no node). **Bancada local:**
  `bancada_etm_analise.py` no scratchpad da conversa (fora do repositório; `/__bancada` entra como administrador e
  `/__amostra.csv` dá 2 dias inventados de 1 min com buraco de 2 h 15 min, POA congelado, `-654059,3` e POA abaixo do
  GHI no fim da tarde).

## ETMs (24/11/2026, vieram da Engenharia; a tela é de 26/10/2026)

Levi, 24/11/2026: "a parte de ETM agora vem para performance. Então, toda a parte de engenharia ETMs, eu quero que você
traga para dentro da performance". A tela mora em `etm_tela.py` e `templates/performance/etm.html`; a regra segue em
`nexus/performance/etm/leitura.py` (a leitura do Fracttal), `etm/marcas.py` (o livro `nexus_engenharia_etm`, nome que não muda) e
`etm_historico.py`; a página da OS de ETM é a da Engenharia (`torres/engenharia._pagina_da_os`, uma só para o Quadro, o
Garantias e as ETMs). O endereço antigo `/t/engenharia/etm/...` responde 308 para cá, e a marca de "engenharia/etm" em Base
→ Acessos vale para "performance/etm" (`setor_telas.RENOMEADAS`). O que mudou na vinda:

- **Quem age** (as marcações, o Finalizar em lote): o setor Performance e o administrador (`torres/engenharia._quem_pode_etm`;
  até 24/11 eram a Engenharia e o administrador). A Engenharia com a tela marcada lê. Os textos de dono dizem Performance
  ("Abertas para a Performance", "Finalizar pela Performance", "Marcações da Performance"); o grupo **Engenharia / Chamados /
  Campo** do filtro Tipo de trabalho não mudou: é o setor de quem está com a OS no Fracttal.
- **A cópia em disco** (Levi: "Não está salvando na tela as ETMs que carregaram. Então, toda vez que sai e volta, lê o
  fractal tudo de novo e dá uma recusa de leitura do fractal. Tem que ver como é que o OS Creator está fazendo com a parte de
  histórico"). Causa: a cópia era só da memória e o servidor reinicia a cada push (~10 por dia útil); a 1ª pessoa depois de
  cada reinício esperava as 15 páginas na hora, no meio das leituras de subida dos outros, e o Fracttal recusava. Agora, no
  molde do OS Creator (`os_central`/`os_disco`) e das OS de falha: `<pasta de dados>/performance/etm.json.gz` depois de cada
  leitura boa (troca de uma vez), lida na subida sem pedido ao Fracttal, com a idade de verdade; com cópia, a tela nunca
  espera o Fracttal (relê por trás) e a recusa vai para o canto da hora ("releitura das HH:MM recusada pelo Fracttal; mostrando a cópia guardada"), sem esconder a tela. A cópia de outro dia mostra a data. Arquivo ilegível ou de outro formato é ignorado.
- **A volta da OS relê só ela**: depois de trocar o responsável, a página da OS volta com `?releia=<nº>` (`etm.reler_os`: um
  pedido, `work_orders?wo_folio=`), em vez do `?atualizar=1` que relia as 15 páginas na hora. A recusa dessa OS deixa a
  cópia como estava e a tela diz. O `?atualizar=1` (o histórico do app trazido) relê tudo por trás.
- **Abre nas Estações em Aberto** (Levi: "Eu queria que sempre começasse com estações em aberto"): a aba é a primeira e a
  vista nova começa nela. Quem VOLTA (da página de uma OS de ETM, o voltar do navegador, o F5, a volta que relê) cai onde
  estava; quem ENTRA pelo menu ou por um link começa do zero (`voltou()` no JS).
- **Comentar nas ETMs da usina** (Levi: "a gente consiga também até comentar nas ETMs daquela usina"): o quadro da usina nas
  Estações em Aberto tem o **Chat da usina** (a gaveta do Histórico), e a gaveta tem a caixa **Comentar na OS**: a lista das
  OS da usina (as abertas para a Performance primeiro, sem as canceladas), o texto e o Comentar, pelo MESMO caminho da
  página da OS (`/os/_nexus/engenharia/os/<wid>/comentar`: a nota da OS na sessão do Fracttal da pessoa e o livro
  `nexus_engenharia_os`; OS fechada fica só no Nexus, e a resposta diz). Quem não comenta na página da OS
  (`_quem_pode_na_os`) lê o chat sem a caixa. O `de` do login do Fracttal pode ser `/t/performance/etm`
  (`oscreator/ponte._PAGINA_DA_OS`).
- **O comentário avulso da usina, sem OS (26/11/2026; `nexus/performance/etm/comentarios.py`).** Levi: "deve ser possível
  uma pessoa adicionar um comentário. Daí tem daquela usina, ele já vai para o usuário e o comentário. Não precisa ser OS
  alguma, mas é bom ter esse comentário avulso [...] Para a gente ter um acompanhamento". A caixa virou **Comentar em**, e
  a 1ª opção (a escolhida ao abrir) é **A usina (sem OS)**: `POST /t/performance/etm/usina/comentar` {usina, texto} grava
  no livro `nexus_performance_etm · fato_comentario_etm_usina` (1 linha = 1 comentário avulso; a usina pela `usina_chave`,
  sha1 do nome da tela, e pelo `usina_id` das OS de ETM dela; quem e o texto só cifrados) e não vai a nota nenhuma do
  Fracttal. A gaveta mostra na linha do tempo com a etiqueta "Comentário da usina", sem o nº da OS, e a usina sem OS
  também comenta. Comenta quem comenta nas OS (`_quem_pode_na_os`). O livro fora não tira os comentários das OS da
  gaveta, só avisa (`erro_avulsos`). Prova: `tests/test_performance_etm_comentario_avulso_26_11.py`.
- **A 2ª rodada (25/11/2026, no print das Estações em Aberto)**, o que vale hoje no lugar do que diz abaixo:
  - **os filtros** no modelo do Histórico de OS do OS Creator (Levi: "padronizar ali com os filtros do histórico de OS do OS
    Creator [...] o filtro que você expande"): a barra com a busca, o botão Filtros (com quantos estão aplicados) e as
    etiquetas dos aplicados (o × tira aquele); o painel suspenso com os seletores e o período, o Aplicar fecha e o × (ou o
    Esc) desfaz o que mudou desde que abriu. A coluna da esquerda, o "Mostrando N OS" e os textos de ajuda saíram (Levi:
    "essa porcaria só pesa os olhos"; "ninguém vai ler"), o rodapé do Planner também;
  - **as Estações em Aberto em duas visões** (Levi: "a visão das várias OSs [...] e a visão em si das ATMs"): **ETMs**, os
    cartões enxutos (o nome numa linha que só quebra entre palavras, o cliente e as OS na 2ª, o tempo em aberto embaixo;
    antes o selo ao lado espremia o nome letra a letra) com as em acompanhamento abaixo; **OS**, o quadro das OS abertas
    para a Performance. A visão fica guardada (`vista.abModo`);
  - **a gaveta da usina** (Levi: "quando eu clico no quadrado da ATM, ele filtra direto e eu não consigo voltar"): o clique
    no cartão abre a gaveta; fechar (×, Esc, o véu) volta aos cartões. Nela: o cabeçalho (ETMs, OS, abertas, a mais antiga),
    **Nova demanda**, **Finalizar pela Performance** e **Todas as OS** (o Histórico da usina), a caixa **Comentar na OS** e a
    **linha do tempo** em ordem cronológica, a mais nova primeiro: a OS aberta, a finalizada no Fracttal, a encerrada pela
    Performance e os comentários (o `iso` do comentário vem do `/etm/usina/comentarios`). O Chat da usina do Histórico abre
    a mesma gaveta; quem volta (da OS, da demanda, o F5) com ela aberta a vê abrir de novo;
  - **a Nova demanda** (Levi: "alguém da performance poder passar para outra pessoa da performance"): a da Caixa de
    entrada, como a do chamado de Garantias; `/etm/usina/demanda` dá a chave do formulário, as pessoas do setor Performance
    (menos quem pede), os temas da Performance sem os da área Chamados ("Verificação de ativo" já escolhido,
    `etm_tela.TEMA_DA_ETM`), a usina do Nexus e as OS que dá para vincular (as abertas de ETM que o retrato das OS,
    `fato_tarefa_os`, tem: a Caixa recusa OS fora da usina). As listas são as digitáveis do Nexus (`lista-sugestoes.js`). O
    Enviar vai à rota de sempre com `?etm=1` e volta para cá com o aviso (`demandas_tela._no_chamado("etm", ...)`).
- **As demandas na linha do tempo** (25/11/2026, Levi: "Quando eu criar uma nova demanda, vai aparecer também na linha do
  tempo? Tem que aparecer [...] Na linha do tempo da OS"): `etm_tela.demandas_das` pega as demandas da Caixa de entrada que
  citam uma OS de ETM da usina (o `oss` da demanda: a da abertura e as das mensagens) ou a usina do Nexus (pelo retrato das
  OS). Na gaveta (vêm junto do `/etm/usina/comentarios`): quem pediu → para quem, o tema, a situação, o último passo e o
  link para a Caixa. Na página da OS de ETM (`_pagina_da_os`): as que citam aquela OS, na linha do tempo dela. O banco das
  demandas fora não derruba nenhuma das duas: a gaveta diz.
- **O Finalizar pede o comentário** (25/11/2026, Levi: "deve ser obrigatório, eu coloco um comentário [...] na linha do
  tempo [...] vai ter lá, finalizado por tal pessoa, e aí o comentário [...] caso aquela ETM venha dar falha de novo [...]
  vai aparecer a linha do tempo inteira dela"): na gaveta (o lote) e na página da OS (o `<details>` do Finalizar), sem o
  texto nada se marca (`etm_tela.texto_do_fim`, conferido depois de quem pode). Marcado o finalizado, o texto vai para o
  livro dos comentários de cada OS (`nexus_engenharia_os`) começando por `COMENTARIO_FIM` ("Finalizado pela Performance: "),
  só no Nexus (a OS fechada no Fracttal não aceita nota). A linha do tempo da gaveta mostra "Finalizada pela Performance
  por <pessoa>" com o texto, uma vez para as OS finalizadas juntas; a finalização de antes, sem comentário, diz quem pelas
  marcações (`eng_por`). A linha do tempo não se perde: a gaveta lê TODAS as OS de ETM da usina na cópia do Fracttal (as
  fechadas também), os comentários e as demandas, que não se apagam; quando a ETM falha de novo e a usina volta às
  Estações em Aberto, o clique traz a história inteira (e pelo Histórico, mesmo sem OS aberta).
- **O Finalizar não conclui a OS no Fracttal** (Levi, 25/11/2026: "finalizar 2 OS, eu estou concluindo 2 OS?"): é a
  marcação da Performance (a OS sai das abertas para ela); o status e a data fim no Fracttal não mudam. O lote da gaveta só
  pega as que já estão concluídas lá, e a caixa lista cada uma com o status e a data fim do Fracttal; a página da OS diz o
  mesmo. Concluir no Fracttal daqui (com a data fim da atividade, para não sujar o dado do PCM) é outra decisão, em aberto.
- **O status de cada OS na linha do tempo** ("OS 123 — Concluída", na cor do status), e "Criada no Fracttal" / "Concluída
  no Fracttal" no lugar de "Aberta" / "Finalizada" (Levi: "tem OS que tem no início ele finalizada, aberta").
- **Concluir no Fracttal as abertas lá** (25/11/2026, Levi: "para essas que a gente for finalizar pela performance e não
  tiver o S concluído ainda, a gente pode fazer esse trabalho de concluir [...] a data fim de tarefa de um por um [...] não
  pode concluir sem terminar a tarefa"): o Finalizar da gaveta mostra também as OS abertas no Fracttal, cada uma com o
  Concluir no Fracttal, que lê as tarefas na sessão do Fracttal da pessoa e pede a data fim de cada uma (o início: o da
  tarefa; sem ele, o 1º comentário da OS no Nexus; sem comentário, a criação da OS; editável). A rota é
  `nexus/torres/oscreator/etm_concluir.py` (`/os/_nexus/etm/os/<id>/concluir`, no blueprint da ponte), com as funções do
  card do OS Creator (`registrar_execucao`, `concluir_os_checado`); confere tudo antes de escrever (quem pode, o
  comentário, o checklist obrigatório respondido, fim depois do início, não no futuro, início não antes da criação), fecha
  as tarefas uma a uma, relê e só conclui sem nenhuma tarefa sem fim; a recusa no meio para tudo e diz qual (a OS não é
  concluída). Concluída lá, finaliza pela Performance com o comentário. Prova: `tests/test_performance_etm.py` (o `api`
  dublado: as travas, a ordem e a parada no meio).
- **A conferência automática pelos dados diários do PG** (25/11/2026, `nexus/performance/etm/conferencia.py`; Levi: "Bata
  com os dados que a gente tem, os dados diários, no PG [...] se o PR não está abaixo de 50 ou [...] acima de 100. E se o
  IPOA não está abaixo do GHI. Aí se passar [...] dá como finalizado pela performance. E aí a gente vai ter a visão só das
  ETMs com problema mesmo"; nas escolhas: 5 dias, a regra no período, o IPOA "até 8%" abaixo do GHI, a sem dado fica):
  - **quem**: a OS concluída no Fracttal (coluna Finalizadas) e ainda aberta para a Performance (sem o finalizado nem o
    diagnóstico);
  - **os dias**: os 5 mais recentes com PR publicado, IPOA e GHI acima de zero, depois do dia da conclusão e antes de hoje
    (até 30 dias para trás). O PR é o PR diário que a plataforma publica (`nexus_performance · fato_desempenho_usina_dia`,
    o do Painel NOC), ligado à usina pelo nome (`campo.responsaveis.Nomes`); o IPOA e o GHI são os das abas da usina no
    `bd_thopen` e no `bd_performance` (o de-para `BD_Thopen · aba` / `BD_Performance · aba`), o IPOA do SENSOR ("IPOA
    (kWh/m²) ETM"; sem ela, "IPOA (kWh/m²)"), nunca o "DEF", que é o escolhido para a conta e pode não ser o da ETM;
  - **passa** com o PR médio dos 5 dias entre 50% e 100% e o IPOA somado de pelo menos 92% do GHI somado. Passou: vira
    "Finalizado pela Performance" sozinho (o livro `nexus_engenharia_etm`, `origem` = "conferencia", quem = "Nexus
    (conferência automática)") com o comentário dos números na linha do tempo ("Finalizado pela Performance: conferência
    automática [...] PR médio 76,9% e IPOA 114% do GHI em 5 dias (18/11 a 22/11)"). No Fracttal nada muda;
  - **fica nas Estações em Aberto**, com o selo no cartão da usina (o pior das OS dela) e no da OS: **reprovou** (vermelho,
    "Dados: PR médio 31,0% (abaixo de 50%)"), **sem dado no PG** (amarelo; o título diz o que falta: sem PR publicado, sem
    IPOA, sem GHI, a usina sem aba ou que não liga) e **aguardando N de 5 dias** (cinza: concluída há menos de 5 dias mais
    2 de atraso da coleta). A OS ainda aberta no Fracttal segue como sempre, sem selo;
  - **quando**: de meia em meia hora, por trás (o laço da subida, depois de 3 min; e a visita da tela, se a última tem mais
    de meia hora); o resultado fica em `<pasta de dados>/performance/etm_conferencia.json` e a subida o lê. Fora dos testes
    (`NEXUS_ETM_CONFERENCIA` liga num teste);
  - **ensaio com os dados reais** (25/11/2026, as 139 usinas com aba no BD, como se a OS tivesse sido concluída há 30 dias):
    62 passariam, 16 reprovam (Indaiatuba com o IPOA a 65% do GHI, Caxambu 1 com PR de 19%) e 61 ficam sem dado (30 delas
    por não terem GHI no BD; 24 sem PR publicado: Faro, Elis, as do Ceará). Achado: a Canarana 2 passa com o IPOA a 656% do
    GHI (o GHI dela está quebrado); a regra não tem teto para o IPOA acima do GHI;
  - prova: `tests/test_performance_etm_conferencia_25_11.py`.
- **O seletor Por ETM | Por OS** (Levi: "por que que esse botão de ETMs e OS, ele é tão pequeno e feio"): o segmentado do
  Nexus do tamanho dos botões da tela (34 px), com o ícone e a conta de cada visão; `.etm-ab-modo` no `engenharia.css`.
- **Prova:** `tests/test_performance_etm.py` (a cópia, a OS relida, os endereços antigos, o menu, a gaveta, a Nova demanda
  e o JS no node) e os de antes, `tests/test_engenharia_etm*.py`. Bancada local: scratchpad `bancada_etm.py` (OS inventadas).
- **A regra mora em `nexus/performance/etm/` (03/12/2026):** `leitura`, `marcas`, `historico`, `conferencia` e `comentarios`
  saíram da pasta da Engenharia (que tem a trava de PR do programador da área) sem mudar comportamento; o `instalar` do
  pacote liga o quente e a 1ª leitura da subida, chamado pelo `instalar` da Engenharia.

### Como a tela era (26/10/2026), no que segue valendo

Levi, com o zip do app de ETM da Engenharia (desktop, FastAPI, um .exe por máquina): "Quero que inclua essa visão de
ETMs no Nexus, engenharia, aba própria. Deixe o design alá Nexus!". No quiz: o histórico do app vem uma vez, e nas OS
em aberto os comentários vão também para a nota da OS; entrega por partes; o comentário da ETM vai para a nota da OS,
como no Quadro da equipe. Desenho em `docs/superpowers/specs/2026-10-26-engenharia-etm-design.md`; plano em
`docs/superpowers/plans/2026-10-26-engenharia-etm.md`.

- **A tela:** `/t/performance/etm` (`etm()`, `performance/etm.html`, do setor Performance), as abas do app no desenho do Nexus
  (Levi, 26/10/2026: "o deploy que te mandei tinham abas só disso!"): **Estações em Aberto**, **Planner**,
  **Histórico** e **Fechamentos**, com a faixa de números em cima. A aba, a usina aberta e os filtros ficam no `sessionStorage` da aba do
  navegador: a volta da OS (`?atualizar=1`) cai no mesmo lugar; o endereço leva a aba (`#historico`, `#abertas`).
- **O Planner:** à esquerda a coluna de filtros do Acompanhamento PCM (Levi, 26/10/2026: "o estilo de lista dos filtros
  está todo bugado e torto, deixe no nível do nexus!" e "tem um espaço livre do lado esquerdo que está sendo mau
  utilizado"): a pesquisa geral, os seletores Cliente, Usina, Tipo de trabalho, Status da OS, Criado por e Responsável
  (a busca, as caixas de marcar com a conta de cada opção com os outros filtros, Selecionar todos e Limpar; o painel
  abre dentro da coluna, que rola sozinha), o período e "Redefinir filtros"; à direita o quadro, com as colunas Não
  iniciadas, Em andamento, Finalizadas e Canceladas (a coluna do quadro levada à do app: a verificação ainda está em
  andamento) e, na coluna Em andamento, os filtros Em andamento e Em verificação (09/11/2026, Levi: "ao invés de 'OS
  em campo', 'Stand By' e 'Validação Final' quero filtros do que está em andamento e o que está em verificação"; a
  `fase` de cada OS: "verificacao" a que está na coluna Em verificação do Quadro da equipe; as etiquetas seguem nos
  cartões). **O clique filtra** (Levi: "não precisa desse botão
  "aplicar" clicou já filtrou!"): a caixa marcada vale na hora e o painel fica aberto, na mesma busca e rolagem; nada
  ou tudo marcado é Todos. O Solicitante saiu ("tire o filtro do solicitante!"; segue na pesquisa geral). A **usina vai
  curta** ("o nome da usina está vindo completo, o ideal seria sem a informação do nome do cliente e estado!",
  `etm.usina_curta`: do "Cliente - Usina - UF" fica o meio; se não sobra nada, o nome inteiro); o filtro guarda o nome
  inteiro, porque duas usinas de clientes diferentes podem ter o mesmo nome curto (aí a opção leva o cliente). O
  **Status da OS** (o do Fracttal: Em Processo, Em Verificação, Concluída, Cancelada) entrou no lugar do "mostrar
  canceladas": sem marcar, as canceladas ficam de fora. Abaixo de 1100 px a coluna sobe para cima do quadro, com os
  seletores em duas colunas. Faixa: Abertas no Fracttal, Abertas para a Performance (a regra das "Estações em Aberto" do
  app: a OS só sai com o diagnóstico ou o finalizado, não quando o Fracttal fecha), Em acompanhamento e Finalizadas em
  30 dias. Sem ler o livro das marcações, a tela diz e as duas contas dele ficam "—".
- **O Histórico** (a visão histórica do app): os clientes, as usinas de cada um (pelas ETMs, com quantas ETMs e OS; a
  usina sem OS também aparece, como no app) e a lista das OS da usina, a mais nova primeiro, com o status do Fracttal,
  as marcações e quantos comentários cada uma tem (contados pelas linhas do `nexus_engenharia_os`, sem abrir a cifra),
  o período, as canceladas e o **Chat da usina** (os comentários da Engenharia em todas as OS dela, numa gaveta, lidos no
  clique pelo `/etm/usina/comentarios`: a cifra abre só para as OS da usina; o comentário cuja cifra não abre, de outra
  chave do cofre, é contado e a gaveta diz). A busca acha a usina em todos os clientes, sem acento nem caixa. Sem a
  coluna de filtros: a navegação é a do app.
- **As Estações em Aberto** (a visão atual do app): as usinas com OS aberta para a Engenharia (a mesma regra da faixa),
  com quantas OS e há quanto tempo (a OS mais antiga; alerta a partir de 7 dias), e as **Estações em Acompanhamento**
  (as usinas com OS marcada Em acompanhamento). A coluna de filtros vale aqui também, menos o Status da OS (a regra é a
  da aba). O clique abre o quadro da usina, com **Finalizar pela Performance** em lote (só quem é da Performance ou
  administrador): as OS da coluna Finalizadas que a pessoa vê, conferidas no servidor (`/etm/finalizar`) na última
  leitura do Fracttal (da usina e finalizadas nele) e no livro (sem diagnóstico nem o finalizado), numa gravação só
  (`etm_marcas.finalizar_lote`); a resposta diz as que já estavam encerradas e as que não estão mais finalizadas. O
  pedido torto (sem a usina, a lista que não é lista, mais de 500 OS) volta 400; enquanto o pedido está no ar o botão
  fica desligado, e a resposta só aparece na usina do pedido. E **Ver histórico desta usina**, que abre a usina no
  Histórico. As duas rotas (`/etm/finalizar` e `/etm/usina/comentarios`) respondem 503 "lendo" com a cópia ainda
  vazia, logo depois de subir: "nenhum comentário" ou "não está mais finalizada" seria mentira. A página só se recarrega sozinha (8 s) enquanto a 1ª leitura está em curso; com o Fracttal recusando ela mostra o erro e para (auditoria de 08/11/2026: a aba esquecida recarregava de 8 em 8 s, cada vez com uma leitura). Sem o livro das marcações, a aba diz e não lista nada
  (não dá para saber o que está aberto para a Engenharia).
- **A leitura** (`nexus/performance/etm/leitura.py`, medida em 26/10/2026, só leitura): `items?field_1=Estação Meteorológica` dá
  as 172 ETMs (a descrição confere) e `work_orders?items_log_description=Estação Meteorológica` as 1213 OS delas: 15
  pedidos, contra os 172 do app (um por ETM). Fica a OS cujo código é de ETM, uma por número, no cartão do Quadro
  (`os_equipe._cartao`). A usina de cada ETM (`groups_1_description` do ativo) dá as usinas do Histórico; a da OS
  usa o mesmo nome limpo ("Usina não identificada" sem o grupo), senão o espaço dobrado separava uma usina em duas. No teto de páginas a leitura é recusada (um filtro ignorado viraria o Fracttal inteiro). Cópia
  de 5 min, relida por trás enquanto a tela é usada e 270 s depois de subir (`etm.manter_quente`, no `instalar`).
- **Engenharia, Chamados e Campo** (Levi, 26/10/2026: "Engenharia e Chamados vai pelas pessoas dos setores, Campo é o
  restante!"): o setor de quem está com a OS, pelo id do Fracttal, nos setores de Base → Acessos → Pessoas e setores
  (`nexus_setores`, a última decisão de cada pessoa; pelo setor_id, `etm.GRUPO_DO_SETOR`). O grupo **Chamados é o setor
  Performance** desde 13/11/2026 (Levi: "o setor vira performance mas continua na aba chamados"; em 05/11 o setor
  Chamados foi excluído e as pessoas dele foram para a Performance, e o grupo, achado pelo nome, ficou vazio). Cada
  cartão tem o selo (azul, verde, neutro), os três filtram e a faixa conta as abertas de cada um. Sem o banco dos
  setores, a Engenharia vem da lista do Quadro da equipe (pelo nome), Chamados não se separa e a tela diz. Medido em
  26/10/2026: 7 pessoas na Engenharia e 2 em Chamados, 260 OS na tela (54, 1 e 205).
- **Quais OS entram:** a regra do app sem nome no código. Corretivas e Administrativas de ETM, mais as de responsável ou
  solicitante da Engenharia ou de Chamados (o solicitante é texto livre: casa pelo nome do Fracttal das pessoas dos
  setores, `fracttal_pessoal`).
- **A OS de ETM:** `/t/performance/etm/os/<nº>`, a mesma página da OS do Quadro (`_pagina_da_os`, uma só para as duas
  telas) com o painel **"Caso desta OS"** no lugar de Status e prioridade (03/12/2026, Levi: o diagnóstico e o estado são
  do caso da usina): o estado do caso, o diagnóstico do ciclo e o link "Abrir o caso" (`/t/performance/etm?caso=<id>`,
  que abre a gaveta). Sem caso diz "Esta OS ainda não está num caso"; com o retrato fora (a cópia do Fracttal, o livro dos
  casos ou o cadastro) diz "O caso não respondeu agora", na cor do crítico, e a página segue (`_caso_da_os`, nunca
  levanta). A rota `POST /etm/os/<nº>/marcar` saiu, e com ela o `texto_do_fim`, o `comentar_fim` e o selo `_conf`; as
  marcações de antes dos casos seguem na linha do tempo e contam na Última atualização. Também o "Checklist da OS" (as
  subtarefas e as respostas, na ordem do Fracttal) e os números Em aberto e Última atualização. A volta e a troca de
  responsável voltam para ETMs; a OS que não é de ETM abre a página comum.
- **O livro das marcações:** `nexus_engenharia_etm` (`nexus/engenharia/etm_marcas.py`; regra no `nexus/dados/CLAUDE.md`),
  um evento por marcação, as listas do app nas três dim. Os comentários são os da OS da Engenharia
  (`nexus_engenharia_os`), que vão para a nota da OS com as mesmas travas do Quadro.
- **O histórico do app, uma vez:** o painel "Trazer o histórico do app de ETM" (só o administrador, no pé da tela) lê o
  repositório privado do app no GitHub (`NEXUS_ETM_GITHUB_TOKEN` e `NEXUS_ETM_GITHUB_REPO` no .env: o nome do
  repositório traz o de uma pessoa), mostra a prévia e grava por trás (`nexus/engenharia/etm_historico.py`; a ponte
  `/os/_nexus/engenharia/etm/historico`, porque a nota vai na sessão do Fracttal de quem importa). Os comentários
  ("**Autor:**\ntexto" no app) entram com o autor e a data de lá (`origem` "app_etm" e o id do comentário); as labels
  viram as marcações atuais, com a data em que foram postas. Nas OS em aberto, os comentários vão para a nota da OS numa
  escrita por OS, do mais antigo ao mais novo; a nota que falha deixa os comentários daquela OS para a próxima. Trazer
  de novo não repete nada (o id no livro e a linha que já está na nota).
- **Segurança:** o Nexus não usa nenhuma credencial do app de ETM: lê o Fracttal com a dele e o GitHub com o token do
  .env.
- **Os Fechamentos** (Levi, 26/10/2026: "Pode fazer a aba Fechamentos por semana, como no app."): quantas OS fecharam
  em cada semana (de segunda a domingo, a conta em UTC para o fuso não mudar o dia), da mais nova para a mais velha,
  com a barra do tamanho de cada semana perto da maior; a semana abre no clique e mostra os cartões, com o dia do
  fechamento. Duas visões, como no app: **no Fracttal** (as finalizadas, pelo dia do fim) e **pela Performance** (o dia
  em que ela encerrou a OS: o diagnóstico ou o finalizado, o que veio por último, de qualquer status no Fracttal;
  `etm_marcas.encerrada_em`, e desligado o finalizado vale o diagnóstico). A coluna de filtros vale aqui, menos o
  Status da OS, e o período passa a ser o da data do fechamento. Sem o livro das marcações, a visão pela Engenharia diz
  e não lista nada.
- **Prova:** `tests/test_engenharia_etm.py` e `tests/test_engenharia_etm_historico.py` (Fracttal, banco e GitHub falsos).
