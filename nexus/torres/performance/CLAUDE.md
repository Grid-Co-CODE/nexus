# CLAUDE.md — torre Performance

> **Pedidos para implementar depois** (14/12/2026: a aba Ofensores, com colar de planilha e alarmes de inversores, e a
> visão de relatório como o gerador): `nexus/contratos/MODIFICACOES.md`.

| Tela | Estado | De onde vem |
|---|---|---|
| Análise das usinas, Sala de controle, Visão gerencial, Rondas de Trackers, Comentários (desde 03/11/2026; o Criador de relatório e o Relatório semanal foram para Relatórios → Central de emissão em 13/10/2026; os endereços antigos levam para lá) | a tela da Plataforma de Performance numa moldura (porta única, 09/10/2026): o passe abre a sessão da plataforma e ela desenha a tela, com leitura e gravação. Sem a `NEXUS_SSO_CHAVE`, "Performance ainda não ligada neste servidor". Sem a faixa "<tela> · Plataforma de Performance" (13/10/2026, "suma esse 2° cabeçalho"). **Saíram em 03/12/2026** (o dono: "Tempo real virou sala de controle [...] Painel NOC, diagnóstico e disponibilidade virou análise das usinas"; Strings e trackers e o Gêmeo digital também foram para a Sala): Tempo real, Strings e trackers e Gêmeo digital → Sala de controle; Painel NOC, Diagnóstico e Disponibilidade → Análise das usinas. O endereço antigo `/t/performance/<id>` responde 308 para a tela nova (`telas_que_mudaram` no `__init__.py`, uma rota fixa por endereço: o placeholder `/<tela_id>` vencia um `<any(...)>`) e a marca antiga em Base → Acessos vale para a nova (`setor_telas.RENOMEADAS`). Com elas saíram o seletor de usina do Diagnóstico, o modo TV do Painel NOC (`moldura_tv.html`; o `?tv=1` antigo abre a tela de sempre) e a reserva do Tempo real pela ponte de 04/10 (a rota `/t/performance/plataforma/...`, o `tempo_real.html` e o `ponte_erro.html`) | as views saem de `registrar_molduras` (`nexus/torres/moldura.py`), o mapa e o passe de `nexus/performance/porta.py`, os templates `performance/moldura.html` e `_porta.html` e o `nexus/static/porta.js`: leia a seção "Porta única" de `nexus/performance/CLAUDE.md`. Prova dos 308: `tests/test_performance_telas_que_mudaram_03_12.py` |
| Clima e risco | foi para a Usinas 360° em 24/11/2026 (`/t/campo/clima`, `torres/campo/clima_tela.py`; Levi: "clima e risco vai para usinas 360"); `/t/performance/clima/...` responde 308 (`mapa_tela.py`) | `nexus/performance/clima/` (a regra fica aqui) |
| Quadro da equipe (04/11/2026) | o Quadro da equipe da Engenharia clonado para a Performance (Levi: "clone o quadro de equipe da engenharia para o time de performance com as pessoas da performance"; "tira do BASE > ACESSOS > PESSOAS E SETORES"): supercards por pessoa, a faixa de números e o kanban das OS do Fracttal, o mesmo template. A mesma leitura que não some do quadro da Engenharia (10/11/2026: cada pessoa à parte, a última leitura no disco em `quadro_equipe_performance.json.gz`). **A equipe é o setor Performance** de Base → Acessos → Pessoas e setores (a última decisão de cada pessoa, livro `nexus_setores`), pelo id do Fracttal guardado na decisão (sem casar nome; homônimo fora); pessoa do setor que o Fracttal não tem sai em "Não achei no Fracttal: id N". **O clique abre a página da OS da Engenharia** (09/11/2026, Levi: "quando clico na parte de performance não abre a tela personalizada"; até então era o card do OS Creator), `/t/engenharia/equipe/os/<nº>?de=performance`: a página é do chat da Engenharia e não é copiada, para herdar o que ela ganhar (o editar o início e o fim da atividade, o anexo). O `?de=performance` diz de onde a pessoa veio; a volta para este quadro e a passagem do setor Performance pelo portão da página são da Engenharia. **Os Parâmetros** (09/11/2026, Levi: "no estilo de filtros do OS Creator, suspenso porém ao salvar o parâmetro deixa filtrado fixo mesmo que carregue ou reinicie"): depois da busca, o painel suspenso do modelo A do Histórico com Responsável e Etiqueta (listas com busca) e o Salvar; o salvo fica no localStorage do navegador (`kb_parametros_<area>`, um por quadro), some o supercard de quem ficou fora e aparece como etiqueta com × embaixo da barra. A faixa de números do topo segue sendo a da equipe toda. Vale nos dois quadros (o template é um só). **O pulso** da OS aberta parada há mais de 7 dias conta só o Fracttal (a mexida nas tarefas e a criação): a Performance não tem livro de OS. Do setor Performance (`do_setor`): quem é dele vê sem marcar em Acessos. Estado próprio (a cópia de 5 min, o "pronto antes de abrir" de 2 h e a leitura 330 s depois de subir, no `instalar` da Engenharia), separado do quadro da Engenharia | `nexus/performance/quadro_equipe.py` (a leitura, reusa `nexus/engenharia/os_equipe.py`), a rota `equipe()` no `__init__.py` daqui (os supercards e a faixa são os da torre Engenharia), o template `engenharia/equipe.html` com `area="performance"`. Prova: `python -m pytest -q tests/test_performance_quadro_equipe.py` (a rota calcula o pulso com `datetime.now`; o teste para esse relógio em AGORA, senão quebra quando as OS do teste passam dos 7 dias, como em 09/11/2026) |
| Mapa de risco | saiu em 24/11/2026 (Levi: "Mapa de risco pode tirar. Já está tudo lá na parte de mapa de equipe"): `/t/performance/clima/mapa` leva ao Mapa de equipe com as usinas e o clima (`/t/campo/equipe?ver=usinas&clima=1`); a tela, o modo TV, os `_mapa_*.html` e o `clima-mapa.js/.css` foram apagados | o modelo `nexus/performance/clima/mapa.py` segue (o Mapa de equipe o usa) |
| ETMs (24/11/2026; em casos desde 03/12/2026; aba da Validação de dados desde 09/12/2026) | os casos das estações meteorológicas: um por usina, para sempre, com ciclos, no Quadro do PCM (Sugerido, Aberto, Em tratamento, Em conferência, Resolvido) e na Lista, com a gaveta do caso; a aba Satélite; e a aba Análise, a planilha de análise de ETM da Engenharia (seções "ETMs › Satélite", "ETMs › Análise" e "ETMs › Casos", abaixo) | o livro `nexus_etm_casos`, a cópia do Fracttal (as OS de ETM e as filhas, em disco) e, na linha do tempo, o `nexus_engenharia_etm` (as marcações de antes), o `nexus_engenharia_os` e o `nexus_performance_etm` (os comentários) |

| Coletas (aba da Validação de dados desde 09/12/2026) | desde 11/11/2026: o Conversor Grid Co. do backoffice (o .exe) dentro do Nexus: Arquivos, Resultado e Furos de coleta. O BD vem do banco com o mapa de fórmulas que a coleta sobe (livro `bd_formulas`); sem ele, o BD em Excel solto junto. A saída é a planilha para colar, nada vai ao BD. Desde 16/11/2026 tem a sub-aba **Furos de coleta** (`/coletas/furos-de-coleta`): o relatório R01 da analista calculado pelo Nexus (banco + COS), com a validação de todos no servidor | `coletas_tela.py` e `furos_tela.py` (rotas), `performance/coletas_furos.html` com `static/coletas-furos.js` (a aba dos furos), `performance/coletas.html` (a casca com o "!") e `performance/coletas_app.html` (GERADO da tela do .exe por `ferramentas/portar_tela_conversor.py`), `nexus/static/coletas/furos.js` (gerado): leia `nexus/performance/coletas/CLAUDE.md` |

**A Sala de controle no Nexus Pocket (27/12/2026).** `/t/performance/sala-de-controle/pocket` (`sala_tela.py`, conta em
`nexus/pocket/tempo.py`) devolve a lista do Tempo real já ligada ao Registro mestre, com a cor da Sala, pela leitura que a Visão do
cliente já guarda (`visao_cliente.ler_tempo_real`); `?conferir=1` relê a plataforma, no máximo uma vez por minuto para todos. A
usina aberta, as curvas e a Análise o celular pede direto à plataforma, com o passe da moldura. A régua do inversor e do tracker
é copiada da `sala_controle.html`: mudou lá, muda em `static/pocket/tempo-contas.js`. O resto em `nexus/pocket/CLAUDE.md`.

**A ordem do menu** (22/12/2026, a lista do dono: "Refaz a ordem no nexus"): Sala de controle, Análise das usinas, Análise
de inversores, Visão gerencial, Validação de dados, Limitações de potência, Rondas de Trackers, Comentários e Quadro da
equipe. Mora na `_ORDEM_DO_MENU` de `__init__.py` (o mesmo jeito da torre COS), separada do mapa da porta única, cuja ordem
entra na assinatura e não se mexe. Tela nova sem lugar na lista cai no fim. Prova: `tests/test_performance_ordem_do_menu_22_12.py`.

A regra mora em `nexus/performance/`; aqui ficam as rotas e os templates. As molduras seguem o padrão do OS Creator (`.conteudo--moldura`), com as classes `.porta-*` no `nexus.css` (as `.ponte-*` saíram com a reserva do Tempo real em 03/12/2026). Os ids das telas que já existiam não mudaram (viraram endereço e favorito); Acompanhamento COS (torre COS) e Chaves das fontes (torre Base, só admin) usam a mesma moldura. A moldura em si (o passe, o iframe e o `porta.js`) fica em `_porta.html` desde 14/10/2026, porque também entra na coluna da direita da Central de emissão (`relatorios/moldura.html`); e `registrar_molduras(..., abas=...)` põe abas acima dela, a da plataforma e páginas do Nexus ao lado (Chaves das fontes → Fontes da Performance | Nexus).

O Vincular OS (20/10/2026, nasceu em Strings e trackers, que foi para a Sala de controle em 03/12/2026) grava no banco do Nexus: a OS ligada a cada falha de string ou tracker vai ao livro `nexus_falhas · fato_decisao_vinculo_os`, gravado e lido pela própria plataforma. O Nexus só o cataloga: grão, colunas e regras em `nexus/dados/CLAUDE.md` ("Vínculo de OS às falhas").

**Análise das usinas** (25/11/2026; o dono: "aquela nova visão que vai substituir painel NOC, histórico de PR,
disponibilidade, vai trazer os expurgos" e "a gente vai chamar de análise das usinas"): tela da Plataforma de Performance
na moldura (`/painel/analise-das-usinas`), a segunda do menu da Performance, depois da Sala de controle (a ordem de 22/12/2026, acima). O mapa da porta única ganhou a linha nos dois
lados no mesmo trabalho (`nexus/performance/porta.py` e `plataforma/porta_nexus.py`). O desenho, as regras e as entregas
estão no repositório da plataforma, em `docs/analise-das-usinas.md`. Com o OK dele (03/12/2026), o Painel NOC, o
Diagnóstico e a Disponibilidade saíram e levam a ela; o mapa ficou com 12 telas (assinatura `a367b456b4b85a40`).

**Análise das usinas: quem responde pela usina** (16/12/2026; o dono, com a Gabriela: "inclui filtro de supervisor de campo
[...] precisa ter isso"): `GET /t/performance/analise-das-usinas/responsaveis` (`analise_tela.py`) devolve, por usina_id,
a região de campo, o Supervisor de Campo ("Vaga" sem ninguém), o Coordenador e o Gestor de contrato, da mesma cópia de 5
min das telas de campo (`visao._ler`, `visao._Base().onde`). Os nomes vão cifrados para o banco: só daqui a tela da
plataforma os lê, pela mesma origem, e junta pelo `uid` que a plataforma acha no Registro mestre. Abre para quem tem a
tela "Análise das usinas" (o caminho fica debaixo dela). Prova: `tests/test_performance_analise_responsaveis_16_12.py`.

**Análise de inversores** (16/12/2026; o dono: "a Gabriela fez essa visão aí [...] coloque como análise de inversores logo
abaixo de análise das usinas, e aí eu vou olhar como está no Nexus"): o painel de desvio de inversores da Gabriela, tela da
plataforma na moldura (`/painel/analise-de-inversores`), logo abaixo da Análise das usinas no menu, `do_setor` da
Performance (quem é do setor vê sem marcar). O mapa foi para 13 telas (assinatura `47413fefea0b3c63`) nos dois lados. As
regras e as fontes estão na plataforma, em `docs/analise-de-inversores.md`.

**Sala de controle** (16/11/2026; o dono: "uma visão parecida com essa para performance", a partir do Control room de um
portal de fora): mais uma tela da Plataforma de Performance na moldura (`/painel/sala-de-controle`), a PRIMEIRA
do menu desde 22/12/2026; desde 03/12/2026 o Tempo real, Strings e trackers e o Gêmeo digital levam a ela. A fonte do tempo real na lateral, o que falta acompanhar na frente, e a usina com as strings, os trackers e a
estação. Nesta 1ª entrega ela só lê. A tela, as regras do dono e as próximas entregas estão na plataforma:
`docs/sala-de-controle.md` e `plataforma/CLAUDE.md` (seção "Sala de controle da Performance"). Quem a vê: marcar em
Base → Acessos, como as outras (quem tinha o Tempo real, Strings e trackers ou o Gêmeo marcado ganhou a Sala).

**A Sala de controle lê o "abaixo dos demais" daqui** (16/11/2026, entrega 3 dela): `GET /t/performance/sala-de-controle/abaixo?mes=`
(`sala_tela.py`) devolve o mesmo resultado do mural da Coletas (`servico.furos_mural`, só com os BDs do banco), para a
tela da plataforma mostrar sem refazer a conta. Abre para quem tem a tela "Sala de controle" (o caminho fica debaixo
dela), sem depender de ter a Coletas; o resultado fica no mesmo cofre do mural. Prova: `tests/test_coletas.py`
(`test_a_sala_de_controle_le_o_abaixo_dos_demais_daqui`).

**Os avisos do TEMPO REAL no sino do topo e no pop-up do canto** (08/12/2026; Levi: "Ficou muita notificação [...] a minha
ideia é mais ter ali o tempo real [...] conforme fosse vendo [...] só ia aparecendo as novas" e "no canto inferior direito um
pop-up dizendo qual foi a ocorrência de tempo real que deu, tal tracker parou"; escolhas: só **tracker parou** e **string sem
corrente**, a volta só no sino; o pop-up sumia em 10 s e desde 17/12 só fecha na mão, abaixo). Substitui o "novo por usina" abaixo, que acumulava tudo desde o 1º
acesso à Sala (84 usinas e 724 ocorrências para uma pessoa só em 08/12). Quem decide o que é aviso é a plataforma
(`/api/sala/avisos`, regra no `plataforma/CLAUDE.md`, seção da Sala: o que COMEÇOU hoje, um aviso por usina a cada
publicação de 30 min). Aqui, `nexus/performance/sala_avisos.py`:
- **A cópia** é uma só para o servidor (não por pessoa): lida por trás a cada 60 s pela ponte de leitura (confere o
  `X-Nexus-Leitura-Ok`), com o `?desde=` do último; o `seq` que volta para trás (o arquivo de lá recomeçou) troca a cópia
  inteira. Guarda 600. Falha: tenta de novo em 5 min; o sino nunca espera a plataforma.
- **A leitura do momento (22/12/2026**, Levi: "melhorar a identificação [...] sem gerar informações precipitadas"; "faz tudo"):
  a plataforma confere se o tracker ainda está parado antes de avisar e diz quando ele volta. O aviso pode trazer três
  campos, e só vira frase o que vier inteiro: `volta` ("Tracker 12 voltou a andar às 10:35"; a hora da linha passa a ser a
  da volta), `frota` ("Frota parada: 45 de 60 trackers", um aviso só por usina e dia) e `rec` ("Recorrente: parou em 8
  dias do mês"). A plataforma sobe com a régua antiga valendo e a nova na sombra: até a troca lá, nada muda aqui.
- **O visto de cada pessoa** é um número (até qual `seq` ela viu), em `<dados>/performance/sala_avisos_lidos.json`
  (arquivo, não o banco: sem versão de linha a cada clique; o Nexus é um processo só, a cópia em memória mais a gravação
  atômica bastam). A 1ª vez da pessoa começa no mais novo (subir não despeja o dia). Só anda para frente.
- **O sino** (`casca._perf_do_sino` → `do_sino`): os 8 mais novos não vistos, o tracker em amarelo, a string em vermelho, a
  volta em verde (`check-circle`); "E mais N" leva à Sala. Abrir o sino marca visto até o `data-tr-seq` da página
  (`POST /t/performance/sala-de-controle/avisos/visto`, `sala-avisos.js`) e o número desce na hora. Quem recebe sempre
  tem o sino, mesmo vazio, para o pop-up poder subir o número.
- **Quem recebe: só o setor Performance (17/12/2026).** Levi: "essas notificações da performance estão aparecendo para
  todo mundo. Tem que aparecer só pro setor de performance". Antes bastava ter a tela da Sala (outros setores têm) e todo
  administrador recebia. `sala_avisos.recebe(setor_telas.acesso())`: o setor da pessoa em Base > Acessos é o Performance
  (`SID.PERFORMANCE`; o administrador também tem o setor no `acesso()`); sem setor, não recebe. Vale no sino
  (`casca._perf_do_sino`), no pop-up e no visto (as duas rotas respondem vazio a quem não recebe). Teste:
  `test_so_o_setor_performance_recebe_o_sino_e_o_popup`.
- **O pop-up** (`GET /t/performance/sala-de-controle/avisos?desde=`, `do_popup`, e `static/sala-avisos.js`): a cada 60 s, só
  na aba à vista, os "parou" depois do último que este navegador mostrou (o último fica no `localStorage`: a outra aba não
  repete). **Não some com o tempo (17/12/2026**, Levi: "eu não quero que elas sumam [...] pode dar um X, mas elas não sumam
  com o tempo, para ter tempo de analisar um a um"; antes sumia em 10 s e o 4º aviso derrubava o mais antigo): só o X
  fecha. Na tela, os 3 mais antigos dos abertos; o resto espera em "+N avisos na fila" e entra quando um fecha. Os abertos
  ficam no `localStorage` (`nexus.sala.avisos.abertos`, até 200; acima disso os mais antigos ficam só no sino): trocar de
  página não os perde, e o X numa aba fecha nas outras. **"Ler tudo" (22/12/2026**, Levi: "um botão discreto de 'ler tudo'
  para tirar todas as notificações da tela quando for mais que uma"): embaixo da pilha, só com 2 ou mais abertos, fecha os
  da tela E os da fila, em todas as abas. Vale o mesmo que o X em cada um: não marca visto no sino. "Abrir na Sala" abre na usina e nos equipamentos
  (`sala_novas.link`) e o aviso fica até o X. O que chegou depois da página aberta não está na lista do sino: o
  número sobe e, ao abrir, a 1ª linha diz quantos são e recarrega (achado na bancada de 09/12: o sino aberto seguia com 5
  sem nada que explicasse). Cartão montado com `textContent` (nada de HTML vindo de fora).
- **A usina que a FONTE deixou de listar** (15/12/2026, tipo `fonte`). Caso: em 11/12 a API PV deixou de listar 17
  plantas da Thopen (Segredo, Pharmas, Cipó-Guaçu, Sarandi...), elas saíram da Sala em silêncio e só se percebeu 4
  dias depois. A plataforma mantém a usina na tela como sem comunicação e solta UM aviso por fonte, com as usinas que
  saíram desde o último (`Avisos.da_fonte`: `{"tipo": "fonte", "usina", "fonte", "usinas"}`). Aqui: `TIPOS` aceita o tipo,
  `_limpo` guarda `fonte` e `usinas`, e o sino mostra, com o ícone `plugs` e em amarelo, **uma usina** = o nome dela +
  "<fonte> deixou de listar esta usina" (abre a Sala nela) ou **várias** = o título é a fonte + "Deixou de listar N
  usinas" + os nomes (abre a Sala). **Não vai ao pop-up** (o Levi escolheu ali só tracker e string). Ordem de subida:
  o Nexus antes da plataforma (o tipo que o Nexus não conhece é descartado e a cópia anda para frente sem ele).
  Prova: `tests/test_sala_aviso_fonte_15_12.py`.
- **O alarme de TEMPERATURA** (17/12/2026, tipo `temperatura`). Levi: "Caso chegue a 50 graus, manda um alarme [...]
  Manda notificação avisando", do inversor e do módulo; um aviso por usina por dia (a regra mora na plataforma,
  `Avisos.da_temperatura`: `{"tipo": "temperatura", "usina", "temp": {inv, c, n, mod}, "inv"}`). Aqui: `TIPOS` aceita,
  `_limpo` guarda só número em `temp`, a frase é "<inversor> a NN °C" (+ " · N inversores em 50 °C ou mais") e/ou
  "Módulo a NN °C", **em vermelho**, com o ícone `thermometer`. **Vai ao sino e ao pop-up** (`NO_POPUP_TIPOS`: foi
  pedido como notificação). O link abre a Sala no inversor citado (aba Strings, onde está a coluna Temp.); só o módulo,
  na aba ETM (`sala_novas.link` aceita `aba` explícita). O Nexus sobe antes da plataforma. Prova:
  `tests/test_sala_aviso_temperatura_17_12.py`. **Só da Alves Lima desde 17/12/2026 à tarde** (Levi, uma hora depois
  de subir, com 23 avisos de outras usinas: "esse alarme de temperatura eu quero só para Alves Lima, tá? Pode tirar de
  todas as outras usinas"): o recorte é da plataforma (`TEMP_AVISO_FONTES`), que também tirou do arquivo dela os já
  soltos. A cópia daqui (`_COPIA`) só junta os novos: os já recebidos somem no reinício seguinte do Nexus.
Prova: `tests/test_sala_avisos_tempo_real_08_12.py` e a bancada no Edge sem janela (cartões, "+2 no sino", o visto e a linha
dos que chegaram depois).

**O novo da Sala de controle no sino do topo (16/11/2026 a 08/12/2026; substituído pelos avisos acima, o `sala_novas.link`
segue em uso):** `nexus/performance/sala_novas.py` pergunta à plataforma, pela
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

## Validação de dados (09/12/2026): a Coletas e as ETMs num item só

Levi, 09/12/2026: "eu quero unir ETMs e coletas e montar um chamado validação de dados". Um item no menu da Performance
(`Tela("validacao")`, no lugar das ETMs), com uma barra de seis abas: **Conversor · Furos de coleta | Casos de ETM ·
OS automáticas (28/12/2026) · Satélite · Análise de ETM** (`templates/performance/_validacao_abas.html`, a lista em `validacao_tela.ABAS`). As páginas
têm o mesmo título ("Validação de dados", com o "!" da aba aberta).

- **As marcas não mudaram.** "coletas" e "etm" seguem telas de Base → Acessos, com os mesmos endereços (`/t/performance/
  coletas...`, `/t/performance/etm...`) e as mesmas marcas; viraram `dentro_de="validacao"` (sem item próprio). Quem tem
  uma vê o item e SÓ as abas dela (`abas_validacao()`); o item leva à 1ª aba que a pessoa abre (`/t/performance/validacao`).
  Ninguém ganhou nem perdeu aba.
- **De dentro da de dentro:** o Recoleta é `dentro_de="coletas"`, que é de dentro da Validação. Por isso o
  `setor_telas.com_as_de_fora`, o `moldura.url_no_menu` e o `montar_menu` (`filhas` e `prefixos`) sobem até a de fora de
  todas; o item acende também nas sub-rotas (`/t/performance/etm/satelite`).
- **As tabelas se copiam e se baixam** (Levi, no mesmo pedido: "quero que essas tabelas sejam exportáveis para Excel [...]
  Ou que dê para selecionar e já copiar para colar logo, que nem é na parte de coletas"): `static/tabela-copiavel.js` (o
  componente está no DESIGN.md) nas tabelas da Satélite, da Análise e da Lista dos Casos; o Excel é montado no servidor
  (`POST /t/performance/validacao/planilha`, `nexus/performance/tabela_xlsx.py`, openpyxl; nada fica no servidor).
- **O mesmo cabeçalho nas cinco abas** (10/12/2026, a rodada de QA visual com o agente crítico: a barra de abas mudava
  de altura e de largura de uma aba para a outra): `p.gc-eyebrow`, `h1.titulo-pagina` "Validação de dados" com o "!" e a
  barra, nesta ordem, FORA dos invólucros de largura das abas (`.sat`, `.ea`); sem a `.lead` (cada aba explica no "!"). O
  Conversor faz o recuo no `.coletas-titulo`/`.coletas-abas` (a moldura não tem recuo). O Furos de coleta exporta como as
  outras (Copiar tabela e Excel, as mesmas colunas do CSV de antes). Os gráficos usam os tokens `--serie-ghi/poa/poari/
  satelite` do `nexus.css`. Entre a barra e o conteúdo, 16 px nas cinco (a `.val-abas` dá a margem; o 1º bloco de cada
  aba não tem margem de cima); Satélite e Análise sem largura máxima (vão até o fim da barra). No cartão dos Casos, o
  "Sem OS" fica na linha do cliente quando o selo não o diz (na 1ª linha ele cortava o nome a 1280 px).
- Prova: `tests/test_validacao_de_dados_09_12.py`.

## ETMs › OS automáticas (28/12/2026): o Nexus prepara, o analista abre com um clique

Levi, 28/12/2026: "uma parte focada em ETM para gerar OSs automáticas" e, na pergunta de como elas abrem, "Com um clique"
(não sozinhas). A tela é o `etm_robo_tela.py` + `etm_robo.html`; a regra, `nexus/performance/etm/robo.py` (ver o
`nexus/performance/CLAUDE.md`); a criação, `POST /os/_nexus/etm/robo/abrir` (`nexus/torres/oscreator/etm_robo.py`), em
`/os` porque o cookie do Fracttal só chega lá: a OS sai no nome de quem clicou.
- **Uma usina por pedido.** O navegador chama uma a uma e mostra a barra de 0 a 100%; uma recusa não para as outras. Sem o
  login do Fracttal, a rota responde 401 com o endereço de entrar.
- **Nunca duas OS para a mesma usina.** A rota confere a lista de novo na hora e marca a usina antes de pedir ao Fracttal.
  Recusa (nada gravado) solta a marca; conexão que cai DEPOIS de o pedido sair segura a usina 24 h e manda conferir.
- **Quem abre** é quem mexe nas ETMs (`_quem_pode_etm`); os outros setores leem a lista, sem caixa nem botão.
- **O responsável** é o Responsável O&M da usina no Registro mestre, ligado ao Fracttal pela ficha (`fracttal_pessoal`), só
  conta ativa. Sem responsável, ou com duas contas, a OS não abre e a linha diz o motivo.
- **A usina que some da lista** pode ter a validação "não tem o sensor" nos Furos de coleta (`sem_sensor`): ela vale mais que
  o defeito achado no BD. Se o sensor existe, a correção é lá, na validação.
- **Logo depois de um reinício a plataforma não responde** (28/12/2026, 15h12): a conferência espera 30 s e tenta de novo.
- Prova: `tests/test_performance_etm_robo_28_12.py`.

## ETMs › Satélite (02/12/2026): quais usinas recebem irradiação de satélite no BD

Levi, 02/12/2026: "na parte de performance ETM, quero conseguir ter o controle das usinas que vão receber esses dados de
estação". Página própria (`etm_satelite_tela.py`, `templates/performance/etm_satelite.html`, `static/etm_satelite.css`), com
as abas das ETMs (Casos | Satélite | Análise; as outras quatro saíram em 03/12/2026; a Análise entrou em 04/12). A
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
- **A página (rodada de 09/12/2026, com três prints do Levi):** em cima a consulta (Ver o satélite de uma usina); embaixo,
  recolhida, a lista "Usinas que recebem satélite" com o Pôr uma usina; os textos de explicação (para que serve, a regra,
  os modos, a lista inicial) foram todos para o "!" ao lado do título; as tabelas centralizadas, cabeçalho e células; o
  Pôr e o Mudar com as listas do Nexus (o menu da lista abre DENTRO da janela modal: `lista-sugestoes.js`). O **Histórico
  das decisões saiu da tela** ("fodase esse histórico sinceramente. eu pedi pra guardar?"); o livro segue guardando cada
  decisão, que é como o coletor sabe o que vale em cada dia.
- **Último dia no BD**: `estado.json`, por trás, lê a aba de cada usina no banco (cópia de 10 min): no modo `colunas`, o
  último dia com a coluna de satélite; no `ipoa`, o último com IPOA DEF (o banco não guarda o amarelo).
- Prova: `tests/test_performance_etm_satelite_02_12.py`.

### Ver o satélite de uma usina (02/12/2026)

Levi, 02/12/2026: "todas as usinas que tiverem latitude, longitude, seja possível ver o dado de ETM desse dia, se tiver
[...] a gente vai colocar lá o período, escolher a usina e já vai puxar automaticamente". Perguntado: o **servidor busca na
hora** (a chave em Base › Chaves) e o histórico começa em **01/10/2026**. Seção da mesma página, para todos que a veem (só
leitura); a conta em `nexus/performance/satelite_consulta.py`, a rota `consulta.json` no `etm_satelite_tela.py`.

- **Quais usinas**: as em operação com coordenada no Brasil, a mesma lista do Clima e risco (`clima.usinas.do_app`). A
  página recebe só id, nome e cliente; a coordenada fica no servidor (teste `_sem_coordenada`). Filtro digitável (a lista
  do Nexus, `lista-sugestoes.js`; o datalist do navegador saiu em 09/12/2026), De e Até sem valor inicial. Desde 09/12/2026
  busca **no Pesquisar** (ou Enter), com a barra de carregamento e os segundos; antes buscava sozinha com os três campos.
- **GOES-19 e LSA SAF no JSON da consulta (17/12/2026).** Levi, com o link do Open-Meteo que veio da Thopen: "das
  medidas da ETM com o SARAH-3, GOES-19 e LSA. Comparativo com o POA, GHI e o veredito do que tem menos diferença". Dos 7
  satélites do Open-Meteo só três cobrem o Brasil (`MODELOS_OM` em `satelite_consulta.py`: `eumetsat_sarah3`,
  `noaa_goes19`, `eumetsat_lsa_saf_msg`; identificadores conferidos na API em 17/12, a documentação deles não lista). A
  consulta busca os dois novos pelo mesmo `open_meteo` do SARAH-3 (mesma conta do dia, coordenada com 2 casas) e devolve
  `goes` e `lsa` em cada linha, em `fontes` e no `resumo`. **Na tela desde 17/12/2026** (Levi: "quero também conseguir ver
  pelo satélite GOES e o satélite LSA [...] tem que ter como opção também para visualizar"): um número para cada, duas
  colunas na tabela Dia a dia (depois do INPE) e duas linhas no gráfico, que começam desligadas (seis linhas embolam) e
  entram pelo clique na legenda. A legenda virou botões que ligam e desligam qualquer série (vale até recarregar). Cores
  nos tokens `--serie-goes` (verde-água) e `--serie-lsa` (cinza claro), nos dois temas do `nexus.css`. A régua do
  preenchimento segue SARAH-3 e INPE. Nos testes só buscam com
  `NEXUS_SATELITE_EXTRAS_TESTE`.
- **O POA medido também se lê em "IPOA (kWh/m²) ETM" (17/12/2026).** As abas do BD_Performance guardam o medido nessa
  coluna (e o "IPOA (kWh/m²) DEF", que pode ser satélite, ao lado); a consulta lia só "IPOA (kWh/m²)" e as 10 usinas da
  Athon saíam sem IPOA. Levi: "lê o IPOA para consultar [...] só para fim de consulta mesmo": vale para a consulta (e para
  quem a lê); a régua do preenchimento não mudou.
- **Quem lê o `consulta.json` de fora (17/12/2026)**: o **Simular PR** do Dia a dia da Análise das usinas (plataforma,
  `plataforma/templates/analise_usinas.html`, `lerSim`), do navegador, com a sessão do Nexus. Ele usa `linhas[].dia`,
  `etm_ghi`, `sarah`, `inpe`, `fontes` e `usina.nome`: mudar o nome de um desses campos aqui quebra a tela de lá.
- **As três fontes, em paralelo, cada uma falha por si** (a tela diz qual e mostra as outras): SARAH-3 (Open-Meteo, horário
  → dia, só o dia publicado inteiro, ~2 dias de atraso), INPE (o binário diário GOES-19, 2 bytes do pixel por dia, cópia em
  disco em `NEXUS_DADOS/satelite/inpe_pixels.json`, só do que não muda mais) e a ETM (IPOA e GHI CRUS das abas que o de-para
  publicado liga à usina; nunca o IPOA DEF, que pode ser satélite). O formato medido de cada uma está no docstring do módulo.
- **Dia preenchido pelo satélite**: na usina da lista no modo `ipoa`, o IPOA igual ao SARAH-3 ou ao INPE a partir do
  "desde" sai como "satélite", nunca como ETM.
- **Na frente**: a média por dia de cada fonte (com quantos dias ela tem) e o SARAH-3 contra o GHI da ETM nos dias com os
  dois; o gráfico (um eixo, kWh/m²/dia); o dia a dia fechado. As cores (Levi, 09/12/2026): POA (o IPOA da ETM) linha
  sólida laranja (`--serie-poa`), GHI da ETM linha sólida azul (`--serie-ghi`), SARAH-3 tracejado vermelho
  (`--serie-satelite`) e, desde 10/12/2026, INPE tracejado **amarelo pastel** (`--serie-inpe`; Levi: "o satélite do
  SARAH-3 e do INPE estão com a mesma cor e tracejado diferente. Bota um amarelo meio pastel no INPE"). **A ordem**
  (10/12/2026, "pôr sempre na frente do GHI"): ETM IPOA, ETM GHI, SARAH-3, INPE, nos números, na legenda e na tabela (o GHI
  da ETM fica ao lado dos satélites, que são GHI também).
- **A última pesquisa fica na aba do navegador** (10/12/2026, Levi: "quando eu trocar de aba e voltar para satélite, fique
  no último carregamento que eu fiz [...] Pode ficar no cache do meu computador"): a resposta e os campos vão para o
  `sessionStorage` (`nexus-satelite-ultima-pesquisa`); voltar à aba (ou o F5) mostra o guardado sem pedir nada ao
  servidor, com "Última pesquisa, das HH:MM, guardada neste navegador: o Pesquisar busca de novo". Fechar a aba do
  navegador apaga; o navegador que recusa o armazenamento abre vazio, como antes. Prova:
  `tests/test_performance_validacao_ajustes_10_12.py`.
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
planilha de 33 MB com fórmulas. Terceira aba das ETMs (Casos | Satélite | Análise), quem tem a tela "etm" vê e usa.

- **A Curva do dia (10/12/2026):** sem dia pedido, abre no 1º dia com problema (buraco ou leitura fora da faixa), com
  o buraco hachurado e a leitura fora da faixa marcada na borda com o valor lido (`curva.buracos`, `curva.fora`,
  `curva.por_problema`); sem problema, o último dia. O item do parecer que fala de um número da frente leva `kpi`, e o
  número ganha a cor do nível. As abas do detalhe são um segmentado (a barra com sublinhado é a da Validação).
  **Qualquer dia do filtro** (10/12/2026, Levi, com 11/10 a 10/11: "quando eu vou em curva do dia só aparece o dia 10 do
  11"): o servidor sempre mandou todos os dias (`curva.dias`); era a lista digitável que abria filtrada pelo dia que já
  estava no campo. O `lista-sugestoes.js` abre a lista inteira, com a opção do campo marcada, quando o valor é uma opção
  (vale para todas as telas; DESIGN.md). Junto, as setas do dia anterior e do seguinte ("Nº de N dias no filtro") e o
  **clique numa barra do Por dia abre a Curva daquele dia** ("ao clicar nas barras já direcionar para a curva do dia").
  **As 24 horas** (10/12/2026, Levi, com o print do 23/11: "eu quero ele com um espaço para 24 horas [...] onde não estiver,
  não vai ter linha [...] para entender onde é que tá esses furos de dados"): o eixo vai sempre de 00h a 24h; o buraco que
  vem da noite anterior também é hachurado no começo do dia (`_curva`: o pedaço de 0 até a 1ª leitura quando a leitura de
  antes é do dia anterior e passou de um passo; o buraco segue contado no dia de antes, como na planilha); o passar do
  mouse longe de toda leitura diz a hora e "sem leitura". **A barra de carregamento** ao lado do dia (a `.sat-carga` da
  Satélite, que anda também com o movimento reduzido do Windows) liga a cada pedido e desliga na resposta ou na falha.
- **O POA na frente do GHI** (10/12/2026, Levi: "pôr sempre na frente do GHI [...] tanto nos gráficos quanto na tabela"):
  nos campos das colunas, nos números, na legenda, nas barras, nas tabelas e no CSV (`EXIBE`/`EXIBE_SERIES` no
  `analise.py`; o `SENS` do JS com o `j` da posição no ponto da curva, que segue [segundo, GHI, POA, POARI]).
- **As tabelas na moldura do Nexus** (10/12/2026, "essa tabela de baixo [...] deixa ela mais estilizada pro estilo Nexus,
  ela tá muito crua"): a caixa da `.cn-tab` (fio, canto, superfície, cabeçalho na superfície-2, hover) nas tabelas `sat-*`
  da Satélite e da Análise (`etm_satelite.css`); a tabela curta abraçada pela caixa (`:has(>.ea-tabela-curta)`). Prova:
  `tests/test_performance_validacao_ajustes_10_12.py`.
- **Os formatos (09/12/2026, Levi: "Na parte de análise pega todos os formatos de UFV? até os que estão na parte de
  coletas de performance? [...] inclua no portifólio"):** lê todo arquivo de ETM que o Conversor (aba Conversor) lê: o
  datalogger e o supervisório da Apolo, o datalogger e o supervisório da Polaris, o logging SR05, o 8057 da PE II (o POA é
  o `GHI_2.Inclinado`; as colunas `.Total` são acumulado e não entram), o EMI da Huawei (`#Time` com o `#` no cabeçalho,
  da mais nova para a mais velha; o POA é o "Total irradi."), em .csv, .txt, **.xlsx, .xls, .zip e .tar.gz** (as partes
  do mesmo cabeçalho viram um arquivo só; cabeçalhos diferentes pedem um por vez). O sensor que vem **só acumulado e zera
  à meia-noite** (o supervisório da Apolo, cujo "Wh/m²" é J/m²) ganha a coluna "<sensor> calculado" (a diferença entre
  leituras do mesmo dia, a unidade pelo total do dia), com o aviso. O **relatório de um valor por dia** (a "Irradiação
  diária" da Sal, o Relatório da instalação do portal) não é série: a tela diz que ele vai ao BD pelo Conversor. Prova:
  `tests/test_performance_etm_analise_formatos_09_12.py`.
- **Onde:** a leitura e as contas em `nexus/performance/etm/analise.py` (puro: sem Flask, sem rede, sem livro); as duas
  rotas em `etm_analise_tela.py`; o template `templates/performance/etm_analise.html`; o JS `nexus/static/etm-analise.js`
  (só desenha e reenvia); o CSS próprio `nexus/static/etm_analise.css` (o resto é o da Satélite, as classes `sat-*`, e a
  barra `gc-subabas` do `nexus.css` nas abas do detalhe).
- **A organização da tela (Levi, 05/12/2026; a 1ª versão era uma coluna de onze seções do mesmo peso, tudo aberto: "só
  cuspiu um monte de informação e a pessoa que se vire para entender. Esse não é o objetivo"; a referência é o mockup
  aprovado da aba Casos, `docs/mockups/etm-casos.html`).** De cima para baixo, uma superfície só:
  1. **A entrada** (usina, arquivo ou colar). Depois de analisar ela **se recolhe numa linha** (`#ea-arq`: o arquivo ou
     "Texto colado", a usina, "N leituras de DD/MM a DD/MM", com o ano só quando a série vira o ano, e embaixo, discreto,
     como foi lido: o separador e o decimal em palavras, sem o nome da codificação) com **Trocar o arquivo**, que abre a
     entrada de novo (e o "Voltar ao resultado"). Arquivo novo apaga o resultado anterior.
  2. **Uma faixa de ajustes** (`#ea-barra`, entre dois fios): as Colunas (GHI, POA, POARI) com o passo da série só para
     ler, o Filtro (de/até, horas, Aplicar, Tirar o filtro) e o **Baixar o resultado**. Enter em qualquer campo aplica.
     Logo embaixo, a contagem do filtro e **os avisos curtos** juntos: a data ambígua (com a troca Dia/mês | Mês/dia na
     mesma linha), as colunas que faltam, a linha que não deu para ler (a lista abre no "Ver quais"), a ordem e os
     horários repetidos; o que pede atenção primeiro.
  3. **Na frente:** o parecer (frases curtas com a palavra e a cor da severidade) e a faixa baixa de números, na ordem:
     leituras no filtro, passo, buracos (e o maior), congeladas, POA abaixo do GHI, fora da faixa física e o **kWh/m²
     médio por dia** do POA e do GHI (`quadro.somado[s].media`, a média dos dias com valor, feita no servidor).
  4. **O detalhe em abas** (`role="tablist"`, setas, Home e End; uma aberta por vez, a 1ª é **Por dia**): Por dia (o
     gráfico de barras e a tabela dos acumulados), Curva do dia, Buracos (com a nota da noite) e Resumo (as contas de
     cada coluna e "Quem é maior" lado a lado, e o que ficou fora das contas). O gráfico de aba escondida não tem
     largura: ele é desenhado quando a aba abre e de novo quando a janela muda. A troca de coluna, filtro ou dia deixa
     a aba onde a pessoa estava; o arquivo novo volta à 1ª. Sem rolagem lateral da página: tabela larga rola dentro dela.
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
  o quadro pronto; nada vai à rede; o JS da curva, o do arquivo que mudou e o quadro sem conta no node; e os da
  organização de 05/12/2026: a média por dia no quadro, a ordem da página (entrada, faixa, avisos, parecer, números,
  abas) com as quatro abas e o que mora em cada uma, e no node as abas pelo teclado, a linha da entrada recolhida, os
  avisos curtos e os números da frente). **Bancada local:**
  `bancada_etm_analise.py` no scratchpad da conversa (fora do repositório; `/__bancada` entra como administrador e
  `/__amostra.csv` dá 2 dias inventados de 1 min com buraco de 2 h 15 min, POA congelado, `-654059,3` e POA abaixo do
  GHI no fim da tarde).

## ETMs › Casos (03/12/2026; a tela veio da Engenharia em 24/11/2026)

Levi, 24/11/2026: "a parte de ETM agora vem para performance. Então, toda a parte de engenharia ETMs, eu quero que você
traga para dentro da performance". Em 03/12/2026 a tela virou **casos**: um caso por usina, para sempre, com ciclos
(Levi: "É interessante também que o Kanban seja no estilo da programação semanal do PCM, tá? Bora tentar manter esse
padrão, bora sair do padrão não"). Desenho em `docs/superpowers/specs/2026-12-03-performance-etm-casos-design.md`, o
mockup aprovado em `docs/mockups/etm-casos.html` e o plano da entrega 1 em
`docs/superpowers/plans/2026-12-03-performance-etm-casos-entrega-1.md`. **Entrega 1** (esta): os casos nascem da virada,
das OS novas do Fracttal e das pessoas. **Sem robô** (a régua, o Sugerido sozinho, o Não é falha e o Descartado são da
entrega 2), a conferência por caso é da 3 e o Exportar da 4.

Aqui ficam as rotas (`etm_tela.py`) e o template (`templates/performance/etm.html`); o JS da gaveta, das janelas e do
arrastar é `nexus/static/etm-casos.js` e o CSS da ETM, `nexus/static/etm.css`. A regra mora em `nexus/performance/etm/`
(leia a seção "ETMs em casos" de `nexus/performance/CLAUDE.md`: o livro, as cópias, a dobra, a virada). O endereço antigo
`/t/engenharia/etm/...` responde 308 para cá (`torre_engenharia.etm_mudou`), e a marca de "engenharia/etm" em Base →
Acessos vale para "performance/etm" (`setor_telas.RENOMEADAS`). As abas no topo: **Casos** | **Satélite** | **Análise** (`gc-subabas`;
a Satélite e a Análise são as seções de cima). **Planner, Histórico, Estações em Aberto e Fechamentos saíram** em 03/12/2026: a história
de cada usina mora no caso, e o que está fechado aparece na Lista. O favorito antigo (`#planner`, `#historico`,
`#abertas`, `#fechamentos`) abre em Casos (`hashVelho` no JS).

### O caso e o fluxo

- **Um caso por usina, para sempre** (`usina_id` do cadastro): `caso_id = uuid5(NAMESPACE_URL, "nexus/etm-caso/<usina_id>")`
  (`fluxo.caso_id_da_usina`), o mesmo em toda máquina. Quando a ETM volta a falhar, o mesmo caso abre um **ciclo** novo;
  o anterior fica embaixo na linha do tempo ("Voltou em DD/MM"), e o cartão diz "Voltou N×". O que veio antes da virada
  é o **ciclo 0** (o bloco "Histórico no Fracttal" da linha do tempo), só lido das fontes.
- **A ETM do ciclo**: na usina com uma ETM no Fracttal, ela entra sozinha; com duas ou mais, a gaveta pede a escolha
  (a ação `etm`, campo digitável); sem ETM no Fracttal, o caso segue com "ETM sem cadastro no Fracttal" e sem abrir OS.
- **A OS liga à usina** pelo ligador geral dos fatos (`fatos.Ligador.usina`, o mesmo das OS da Engenharia). A OS que não
  liga não vira caso: entra na conta "sem ligação" do "!" da tela.
- **Os estados** (`fluxo.NOME`): Sugerido (`sug`), Aberto (`abe`), Em tratamento (`tra`), Em conferência (`con`),
  Resolvido (`res`) e Descartado (`des`, que não é coluna). A lista completa das transições é a tabela da spec 4.2; o que
  não está nela é proibido. O que vale nesta entrega:
  - **automáticas**, que saem da cópia do Fracttal e nunca são gravadas: a OS de ETM nova da usina sem caso em andamento
    abre (ou reabre, ciclo novo) o caso em Aberto; a 1ª filha ou o 1º diagnóstico do ciclo leva Aberto a Em tratamento;
    todas as OS pai do ciclo concluídas no Fracttal (e há pelo menos uma) levam a Em conferência. **O automático vale no
    evento, não fica empurrando**: o caso posto à mão numa coluna fica lá até o próximo evento;
  - **das pessoas**: Apontar problema (abre o Sugerido, ou vai à linha do tempo do caso em andamento); Confirmar
    (Sugerido → Aberto: abrindo a OS pai, ligando uma que existe ou sem OS agora); Resolver (de Aberto, Em tratamento ou
    Em conferência, com o diagnóstico e o comentário obrigatórios, 05/12/2026); Reabrir (Resolvido → Aberto, ciclo novo, comentário opcional); e
    **mover à mão** entre Aberto, Em tratamento e Em conferência, direto, sem janela;
  - o caso sem OS (Confirmar sem OS) fica em Aberto até ganhar OS, diagnóstico ou ser resolvido à mão.
- **Soltar o cartão numa coluna** é sempre uma linha da tabela, nunca uma transição nova (`fluxo.mover_para(de, para)`,
  pura): Sugerido → Aberto abre a janela Confirmar; para o Resolvido abre a janela Resolver; Resolvido → Aberto reabre na
  hora; entre os três do meio move na hora. O resto avisa e não muda ("Primeiro confirme o problema: solte o cartão no
  Aberto."; o Sugerido é a entrada do robô e de quem aponta; o resolvido volta pelo Aberto; o descartado não está no
  quadro). A MESMA regra está em `etm-casos.js` (`EtmCasos.moverPara`, para avisar sem ir ao servidor), e o servidor
  refaz a conta ao gravar; mudou num, muda no outro no mesmo trabalho: o teste compara os dois nas 25 combinações
  (`tests/test_performance_etm_casos_mover.py`).

### O Quadro, a Lista e os filtros (o padrão do Quadro da semana do PCM)

- **Nada copiado do PCM**: a tela carrega o `pcm.css` e o `nexus/static/pcm-quadro-filtros.js` de verdade (`q-rolo`,
  `q-quadro`, `q-col`, `q-cartao`, `qf-*`, `q-det`, `q-fatos`); o `etm.css` só tem o que é da ETM. Mudou o Quadro do
  PCM, muda aqui junto; o teste da tela confere os ids que o script espera.
- **A chave `padrao` no script do PCM** (03/12/2026): o `#qf_dados` pode trazer `padrao` (`{campo: [valores]}`), o que
  vale na cascata para um campo sem marca. A Lista manda `{"estado": todos menos o Descartado}`: o Estado sem marca
  esconde o descartado, que só aparece marcando a opção dele. Opcional e compatível (as páginas do PCM não a mandam);
  **quem mexer no `pcm-quadro-filtros.js` preserva a chave**. O servidor conta igual (`etm_tela._contas`).
- **O topo: só o que pede ação, na linha do título** (Levi, 06/12/2026: "Essa página inicial quase metade é de mera
  formalidade [...] Ali tem 57 casos abertos e logo abaixo tem 64 casos. [...] alguém perguntou isso? [...] bota em
  paralelo com o título 'ETMs' só as informações diretas"). À direita do "ETMs" e do "!", selos curtos na cor da
  severidade (`vista.avisos`, `.e-selos`; quebram para baixo do título na tela estreita): "N sugestões esperam o
  analista" (azul, só com N > 0; o clique filtra pelo Sugerido, `?estado=Sugerido`, na visão atual), "N voltaram
  depois de resolvidos" (âmbar, só com N > 0; só texto: a URL não tem filtro para isso) e "Mais antigo: <usina>, N
  dias" (vermelho a partir de 30 dias, a regra do cartão, `quando_mal`; o clique abre o caso, `data-abrir-caso`).
  O selo e a fila dos selos não passam da largura: o texto vai num `e-selo-t` que corta com reticências e o `title` do
  selo leva o texto inteiro (revisão da rodada 3: o `.q-st` não quebra linha, e a 375 px um nome como "UFV Aparecida do
  Taboado II" fazia a página rolar para o lado; no `inline-flex` o texto solto não ganha reticências, daí o span).
  As contas são as do parecer de antes, sobre os casos em andamento de toda a tela (não o filtrado). **Nenhuma
  contagem total de casos ou de usinas**: a frase do parecer e a conta embaixo da barra ("N de M casos · N
  sugeridos") saíram; nenhum script lia o `#conta`. Sem faixa de números: o número de cada passo vai no topo da coluna.
- **A barra** (o modelo A do Histórico de OS, como no Quadro): a busca (usina, cliente, OS, responsável, texto; sem
  acento nem caixa), o Filtros com a contagem, o segmentado **Quadro | Lista** e **Apontar problema**. Embaixo, as
  etiquetas do aplicado (o × tira só aquele e mantém a busca; "Limpar tudo" tira os filtros E a busca, como no Quadro
  da semana do PCM). Os campos
  (`vista.CAMPOS_PAINEL`): Cliente (`cli`), Usina, Estado, Origem (Pessoa, Fracttal, Virada), Regra do robô (sem robô
  nesta entrega, o único valor é "Sem regra do robô"; a linha de regra do cartão é outra coisa, `vista._REGRA`: Apontado,
  OS do Fracttal ou Antes dos casos, pela origem do ciclo), Responsável (`resp`: o do Fracttal na OS pai mais recente do
  ciclo) e Aberto em (`mes`). Na URL, repetidos (`cli=X&cli=Y`), mais `q` e `visao=lista`. O painel conta o que a visão
  pode mostrar: no Quadro, só o que está nas colunas (a 1ª versão contava todos e o painel dizia 6 com 5 cartões).
- **O Quadro**: as cinco colunas (`fluxo.COLUNAS`), cada uma com o nome, "N casos", "N entraram hoje" e a barra de
  carga (a mais cheia em amarelo). O subtítulo de quem age ("o analista confirma ou descarta", "OS filhas e
  diagnóstico"...) saiu de TODAS (Levi, 06/12/2026: "Pode tirar a informação das OSs filhas"; tirar só a do Em
  tratamento desalinharia as colunas, e o "!" explica cada uma); o `fluxo.QUEM_AGE` segue só no menu do Mover para. O
  Resolvido mostra os últimos 30 dias
  (`vista.DIAS_RESOLVIDO`); no pé do Sugerido, "N descartados em 30 dias · ver na lista". O aberto há mais tempo em cima (no
  Resolvido, o mais novo); 4 cartões por vez e a coluna rola.
- **O cartão** (o do Quadro, 112 px, sem botão): na 1ª linha, **"<usina> · OS N"** (ou "<usina> · Sem OS"; Levi,
  06/12/2026: "Gostaria que desse mais ênfase na UFV. Onde tem OS X bota assim 'UFV - OS X'"), a usina em destaque
  (700, 11 px) e o "· OS N" no tom do número (a OS pai mais recente); o nome longo corta com reticências na usina, o
  "OS N" e o selo do sinal nunca encolhem, e o `title` leva o texto inteiro. No celular (até 480 px) a coluna do quadro
  da ETM tem 272 px, não os 196 do PCM: com 196, a 375 px a usina virava "Usin…" (bancada, 06/12/2026). O sinal em palavra à direita (sem robô:
  Apontado, Em OS, Sem OS, Normal), a regra e "Voltou N×", o cliente sozinho na 3ª linha (sem cliente a linha some, e
  o cartão leva `e-sem-cli`: o `pcm.css` fixa a altura de cada linha, e sem isso a frase cairia na linha de 13 px; sobra
  um vão embaixo, aceito), a frase (o problema escrito, senão o texto de quem
  apontou, senão o título da OS pai: `vista._frase`), a ETM, "N OS", o responsável e há quanto tempo o caso está aberto (`aberto_em` do ciclo; no migrado, a OS
  mais antiga dele), vermelho a partir de 30 dias (`vista.DIAS_VERMELHO`); no Resolvido, "em dd/mm" do resolvido (de outro ano, "dd/mm/aaaa", como o "Resolvido em" da
  frase e da gaveta: a régua `_dia_txt` da linha do tempo; Levi, 06/12/2026), e no
  Descartado, a idade do descarte. **A idade nunca corta**: no pé, ela (e o "em dd/mm") fica fora do `e-c-dados`, o
  grupo que encolhe e corta por dentro; ali UM código de ETM e o "N OS" ficam inteiros e só o nome do responsável (e
  o que não é um código: o aviso "ETM sem cadastro no Fracttal" e a lista de duas ETMs, `etm_encolhe` do
  `vista.cartao`) encolhe com reticências, com o texto inteiro no `title` (bancada a 1440 px, 06/12/2026: com "Técnico
  de campo 1" a idade saía "53 di…"; na revisão da rodada 3, "X-ESTM1, X-ESTM2" cortava o "N OS" no meio; prova no
  `etm.css` e em `test_o_pe_do_cartao_nunca_corta_a_idade`). Não é o tempo na coluna (I3/R28 da revisão final, 04/12/2026): contado da coluna,
  todo caso migrado dizia "hoje" no dia da virada e nada ficava vermelho. O "N entraram hoje" segue o dia em que o caso
  entrou na coluna (`mudou_em`), e o selo "Mais antigo" do topo conta da abertura, como o cartão. **Só o setor Performance arrasta** (para os outros o cartão não é
  arrastável); o clique abre a gaveta.
- **A Lista** (`?visao=lista`): todos os casos numa tabela, os resolvidos antigos inclusive, na ordem do fluxo; o
  descartado só com o filtro Estado (a chave `padrao`, acima). A OS fica sozinha na coluna dela (a usina tem coluna
  própria: o "<usina> · OS N" é só do cartão).

### A gaveta e as janelas

- **A gaveta** é a `q-det` do Quadro: `GET /t/performance/etm/caso/<id>` devolve o JSON (`vista.gaveta`): as etiquetas,
  os `q-fatos` (Estado, ETM, OS, Responsável, Aberto há / Resolvido em; o conteúdo no meio da célula, na horizontal e
  na vertical, `e-fatos`, Levi 05/12/2026), as ações que ESTA pessoa pode NESTE estado, o problema, o "Resumo" (o
  resumo do caso pela IA grátis, abaixo), o "Fluxo da OS" e a linha do tempo por ciclo; a caixa do comentário fica presa
  no pé (rodada 4, abaixo).
- **O problema editável** (decisão do Levi, 05/12/2026: "O problema" mostrava o título da OS, "Teste dos sensores...",
  que não é o problema): quem age no caso em andamento (Sugerido, Aberto, Em tratamento, Em conferência; a ação
  `problema`) tem o lápis (`ph-pencil-simple`) ao lado do título; ele abre um campo de uma linha (até 120 caracteres,
  `acoes.PROBLEMA_MAX`) com Cancelar e Salvar, Enter salva e Esc cancela sem fechar a gaveta. Os dois botões vão num
  grupo que não se parte (`.e-problema-acoes`), à direita, com a ajuda à esquerda; sem caber (375 px), a ajuda fica em
  cima e o grupo desce inteiro (o Salvar caía sozinho para a linha de baixo, 05/12/2026). Grava o evento `problema`
  (o texto só cifrado). O escrito vale no lugar do derivado na gaveta, no cartão do Quadro, na Lista e na observação do
  Criar OS (`vista.problema`: o escrito, senão o texto de quem apontou; o título da OS só entra na frase quando não há
  nenhum dos dois). O campo começa no problema escrito ou apontado, nunca no título da OS. O título é "O que foi
  apontado" só quando o que aparece é o texto de quem apontou; senão, "O problema". O mesmo texto de agora é recusado
  ("O problema do caso já é esse.").
- **Onde está o problema** (rodada 5, Levi, 07/12/2026: "na parte de problema, vai ter o título do problema e onde está
  o problema [...] Justamente para linkar com a parte de coleta de dados"; os 4 canais confirmados por ele: IPOA, GHI,
  Temperatura e Chuva). Logo embaixo do texto do problema (`EtmCasos.htmlOnde`, dentro do `htmlProblema`), "Onde está"
  e quatro botões-chip (`.gc-chip.e-chip`, `aria-pressed`, nada de `<select>`), na ordem do `dominios.CANAIS_ETM`; mais
  de um pode (a estação toda fora marca os quatro). O marcado no verde Grid e com o visto do Phosphor (`ph-check`; a cor
  sozinha não basta). O clique só troca o botão; o Cancelar e o Salvar aparecem quando a escolha fica diferente da salva
  (cada Salvar é um evento no livro, que só cresce: marcar dois canais não pode virar dois passos na linha do tempo).
  Sem nada marcado: "não apontado" em tom baixo. Pode quem edita o problema (a ação `onde`, que o `vista.acoes_da_pessoa`
  dá junto com a `problema`; o `POST` confere de novo); os demais leem "Onde está: IPOA · GHI" (ou "Onde está: não
  apontado", em tom baixo). Grava o evento `problema_onde` com os canais em quatro colunas 1/0 (`onde_*`) e um espelho
  cifrado (regras do dado em `nexus/performance/CLAUDE.md` e na linha 78 do `nexus/dados/CLAUDE.md`). A mesma escolha
  de agora é recusada ("O apontado do caso já é esse."). O texto sai sempre na ordem dos botões, "IPOA · GHI" (o livro
  guarda 1/0 por canal, não a ordem do clique). Aparece na linha do tempo ("<quem> apontou o problema em IPOA e GHI",
  os canais em negrito; o limpar é "tirou a marcação de onde está o problema"; a linha sem as colunas e sem o espelho
  que abre, sem o Cofre, é "apontou onde está o problema (canais ilegíveis aqui)"), na coluna **Onde** da Lista (o
  travessão em tom baixo quando não há), no dossiê do Resumo (a linha "- Onde está o problema: ...", só quando há:
  sem ela o dossiê fica o de antes e o resumo guardado não "muda" à toa) e nos Furos de coleta (abaixo). **No cartão do
  Quadro não entrou**: o cartão tem altura fixa (112 px, as cinco linhas cheias) e não há linha livre. A única com
  sobra seria a 2ª (a regra): na bancada de 07/12/2026, a 1440 px, ela tem 189 px úteis e já leva a regra (até 83 px,
  "Antes dos casos") e o "Voltou N×" (52 px); os quatro canais medem 140 px ("IPOA · GHI · Temperatura · Chuva") e não
  cabem sem cortar a regra. A exportação da Lista ainda não existe (entrega 4): quando vier, leva o `onde` do
  `vista.cartao` (o texto curto já está lá).
- **O caso explica o furo de coleta** (rodada 5): o caso com canal apontado faz o furo do MESMO canal na MESMA usina
  contar como explicado em Coletas › Furos de coleta (o anômalo inclusive: Levi, 07/12/2026, "Explica também"), da
  data do incidente da OS pai do ciclo até o "Resolvido em" (o ciclo aberto, até hoje; o reaberto, só depois do
  "Resolvido em" do anterior). Toda gravação aceita de uma ação do caso limpa o que os Furos guardam (`furos_tela.
  limpar_etm`, chamado no `POST /t/performance/etm/caso/<id>`): na mesma máquina os Furos mostram na hora; em outra, em
  até ~2 min. A regra e o desenho do lado dos furos estão em `nexus/performance/coletas/CLAUDE.md`.
- **O Fluxo da OS** (rodada 4, Levi, 06/12/2026; era a lista "OS do caso", com rótulo pai/filha, de/para, botões e
  menu em cada OS): o título "Fluxo da OS · N" (N = as OS do Fluxo: as pai do ciclo e as filhas delas) é um botão que recolhe e abre a lista
  (`aria-expanded`, aberto por padrão; recolhido fica lembrado no `localStorage` `etm-casos-fluxo`). Os cartões ficam
  na vertical, um nível de superfície (só a borda), da pai mais antiga para a mais nova (`vista.gaveta` → `fluxo`: pela
  `criada`, a sem data no fim, e o nº no empate), ligados por um traço com seta; as filhas de cada pai embaixo dela,
  presas por uma linha. O cartão tem só o "OS N" (mono), o selo do status (`EtmCasos.tomDaOs`) e o título numa linha
  com reticências (o `title` tem "OS N · título · status" inteiros). Sem rótulo, sem de/para, sem botão e sem menu: o
  cartão inteiro é o link da página da OS (e abre o Raio X ao lado, abaixo). O de/para (`vista._de_para`) segue no
  JSON, mas a gaveta não o mostra mais. Sem OS no ciclo: "Nenhuma OS no ciclo.". O botão "Raio X da OS" do cabeçalho
  do Fluxo só aparece com o painel fechado, numa tela larga e com uma OS para mostrar.
- **O menu de três pontos mora na linha da OS da linha do tempo** (rodada 4; antes ficava em cada OS da lista):
  `vista.pendurar_menus` põe em cada linha `tipo` "os" o `menu` e o `url_os`, pela regra do `vista.menu_da_os`:
  **"Abrir a OS"** em TODA linha, para todos que veem a gaveta (a página da OS de ETM, na mesma aba; na tela larga
  abre o Raio X ao lado). As outras, SÓ na linha de uma OS pai do ciclo corrente (as `g.oss`) que esteja no bloco do
  ciclo corrente ou no "Histórico no Fracttal": **"Concluir no Fracttal"** (a pai aberta com `wid`, quem age; o
  formulário abre logo abaixo da linha que chamou, `data-conc-lugar`), **"Criar OS filha"** (quem age, nos estados
  Aberto, Em tratamento e Em conferência, com a OS aberta OU Concluída, nunca a Cancelada nem a sem status lido:
  `vista._da_filha`) e **"Desligar do caso"** (quem pode desligar). A OS de um ciclo anterior e a de fora (que não é
  pai do ciclo) levam só o "Abrir a OS". **Decisão desta rodada**: a regra olha a OS, não só o bloco, porque o caso
  da virada tem a pai do ciclo SÓ no Histórico (na bancada, o Alfa com a 18401): só pelo bloco ela perderia as ações.
  **Uma linha só por OS leva as ações** (revisão de 07/12/2026): a pai com linha no ciclo corrente E no Histórico
  ganhava o menu completo nas duas, com dois lugares do Concluir de mesmo nº (o Concluir aberto no Histórico pulava para
  a linha do ciclo na releitura). As ações vão na 1ª linha do ciclo corrente; a do Histórico só as leva se a OS não
  tiver linha no ciclo (o caso migrado); toda outra linha da mesma OS fica com o "Abrir a OS".
  A pai do ciclo sem linha nenhuma (a ligada à mão ainda aberta, a concluída antes do 1º passo) ganha uma no ciclo
  (`linha_do_tempo._linhas_que_faltam`), na hora em que foi ligada. O botão aparece ao passar o mouse e no foco do
  teclado, e sempre na tela de toque (`@media (hover:none)`); é o padrão disclosure (botão com `aria-label` e
  `aria-expanded`; abrir põe o foco no 1º item), fecha com Esc (o foco volta ao botão e a gaveta fica aberta) e com o
  clique fora. Sem lugar embaixo, abre para cima (`ladoDaListaDaOs`, `.e-os-lista--cima`): a última linha
  fica rente ao pé do comentário, e na bancada a lista da 18401 da Alfa sumia atrás dele com só o "Abrir a OS" à vista.
- **O Raio X da OS ao lado da gaveta** (rodada 4, Levi, 06/12/2026: "No kanban de ETM quando clico em uma OS. Além de
  abrir essa barra lateral, abrisse no lado esquerdo o raio-x da OS. E aí eu posso fechar ou não"): o clique no cartão
  de um caso com OS abre a gaveta e, à esquerda dela, o painel com a página da OS (`/t/performance/etm/os/<nº>?embutido=1`,
  a pai corrente do cartão, `dados.casos[id].os`, o `os_topo` sem o "OS "); o caso "Sem OS" abre só a gaveta. O painel
  (`#e-raiox`) é filho da `<dialog>` da gaveta, `position:fixed` da borda esquerda até a gaveta (`right:min(580px,100vw)`):
  fora da dialog modal ele ficaria inerte. A barra fina diz "Raio X da OS · OS N", com "Abrir em tela cheia" (a página
  da OS na mesma aba) e o X (`aria-label` "Fechar o Raio X da OS"). Fechar o painel deixa a gaveta; fechar a gaveta (X,
  Esc, clique fora, e o Esc dentro do painel, por mensagem) fecha os dois. Quem fechou o painel não o vê abrir sozinho
  de novo (`localStorage` `etm-casos-raiox` = "fechado"); o botão "Raio X da OS" do Fluxo reabre e devolve o abrir
  sozinho. O clique numa OS do Fluxo ou no "Abrir a OS" do menu troca o painel (e o abre se estava fechado). **Só na
  tela larga** (`innerWidth` ≥ 1024, `RAIOX_MIN`; abaixo cada link navega como link): a 1024 o painel fica com 444 px
  e a página da OS dentro dele com 433 px (a borda da moldura e a barra de rolagem), sem rolagem lateral (medido na
  bancada em 07/12/2026). A moldura nasce só ao abrir (nada pré-carregado) e trocar de OS tira a anterior (o navegador
  para de baixar; o servidor termina a leitura que já começou). A ação da gaveta que recarrega a página reabre o painel
  na mesma OS (`sessionStorage` `etm-casos-raiox-volta`, `{caso, os, url}`): a volta só vale se a página reabrir o MESMO
  caso, e sai sempre ao carregar (revisão de 07/12/2026: gravada só com o nº, a de uma volta sem caso ficava esperando
  e abria noutro). O `url` é o endereço que o painel mostrava (a OS fora da ETM volta direto na página da Engenharia,
  sem a 2ª leitura; 2ª revisão de 07/12/2026), e só vale se for um caminho deste site (`caminhoDaqui`: começa com "/",
  sem barra invertida, espaço nem caractere de controle, e o `new URL` dele tem a origem da página; o "/\outro.site" e o
  "/<tab>/outro.site" o navegador leria como outro site); senão a volta abre o caminho padrão da OS. O modo
  embutido da página da OS está em `nexus/torres/engenharia/CLAUDE.md`.
  - **O painel acompanha a navegação dentro dele** (revisão de 07/12/2026): os links da cadeia e das filhas da página
    embutida trocam a página lá dentro, e a barra ("Raio X da OS · OS N"), o "Abrir em tela cheia" e a marca do Fluxo
    ficavam na OS antiga; o clique de volta nela não fazia nada. No `load` da moldura (mesma origem) a página lê o
    caminho dela (`EtmCasos.osDoCaminho`) e acerta tudo; a OS que "já está no painel" é a da moldura de verdade.
  - **O endereço de cada OS** (`vista.url_da_os`, revisão de 07/12/2026): a OS que a cópia já diz não ser de ETM (fora
    da cópia de ETM, numa das outras, com todo ativo conferido fora da lista das ETMs: `vista.fora_da_etm`) vai direto à
    página da Engenharia (`/t/engenharia/equipe/os/N`) no cartão do Fluxo, no "Abrir a OS" e no painel (com
    `embutido=1`). Antes, a página das ETMs lia a OS no Fracttal e redirecionava, e a Engenharia lia de novo. A que a
    cópia não sabe (sem a lista das ETMs, sem a OS) segue pelo caminho de sempre. A OS do cartão do Quadro (a pai
    corrente, que abre o painel) segue pela página das ETMs.
  - **O foco** (revisão de 07/12/2026): fechar o painel pelo X manda o foco ao botão "Raio X da OS" do Fluxo (senão ao
    X da gaveta); o "Abrir a OS" dos três pontos some com o menu, e o foco vai à barra do painel (o título,
    `tabindex="-1"`).
- **Nada passa da largura** (Levi, 05/12/2026: o Mover para fazia rolagem para os lados): o menu do Mover abre para o
  lado em que cabe (`EtmCasos.ladoDoMenu`: à direita do botão quando cabe, senão à esquerda, e sem lugar nos dois lados
  preso à esquerda com a largura que sobra); a barra de ações quebra linha. Conferido no Edge sem janela a 1440 e a 375
  px (rodada 4): 0 px de rolagem lateral na gaveta e na página, com o Fluxo, o menu aberto e o Concluir na linha.
  `?caso=<id>` na tela abre a gaveta ao carregar (é o
  link "Abrir o caso" da página da OS). `?linha=0` devolve sem a linha do tempo: o arrastar que abre a janela do
  Confirmar ou do Resolver só precisa do caso e não paga as quatro fontes. A gaveta não lê o Fracttal.
- **As ações** (`POST` no mesmo endereço, JSON `{"acao", ...}`, `acoes.executar`): `confirmar` (modo `abrir`, `ligar`
  ou `sem`), `ligar_os` (Ligar outra OS, pelo nº), `desligar_os` (desfaz um engano), `etm` (a ETM do ciclo), `diagnostico`
  (do ciclo: `diagnostico_id` da lista ou `{"nome", "novo": true}` para criar), `comentar`, `resolver`, `reabrir`, `mover`
  e `problema` (o texto do problema, 05/12/2026). Cada ação decide sobre o
  estado FRESCO (o livro relido dentro da trava): a que não vale mais recusa sem gravar (o 2º Reabrir de um duplo clique
  acha o caso já em Aberto). O arrastar que partiu de uma coluna que o caso já deixou é 409 ("a página vai recarregar");
  o 409 com `janela` abre o Confirmar ou o Resolver. O 409 na escrita é a ÚNICA defesa contra a página velha: aceito, o
  mover (e o Confirmar ligando a OS) vale na dobra mesmo que um fato do Fracttal chegue depois (à mão vale sempre, spec
  4.2; I2/R27 da revisão final, regra em `nexus/performance/CLAUDE.md`, "A dobra"). A OS do Ligar é conferida no Fracttal antes da trava (um pedido do
  clique; a que já está numa cópia não gasta pedido).
- **As janelas** (`etm.html`, uma `<dialog>` cada): Confirmar, Resolver, Apontar problema, o campo único (Ligar outra OS,
  a ETM, Diagnóstico, Reabrir) e Nova demanda. O Concluir no Fracttal deixou de ser janela na rodada 4: é um bloco
  (`#j-concluir`, `role="group"`) que se muda para baixo da linha que o chamou, com Cancelar (e o Esc) para fechar; a
  linha do tempo redesenhada com ele aberto o devolve ao mesmo lugar. O Mover para fica na gaveta, para quem não arrasta
  (teclado, celular). **Abrir a OS pai** e **Criar OS filha** levam ao Criar OS do OS Creator pelo `/os/_nexus/ir`
  (`vista.criar_os_url`: a ETM marcada, o `observacao` com o caso e o texto de quem apontou, e a OS pai na filha); a OS
  nova cai no caso na próxima leitura do Fracttal. **A filha leva a data do incidente da pai** (rodada 4): o `data`
  (`AAAA-MM-DDTHH:MM`) sai do `evento_local` da pai na cópia (`vista.data_do_incidente`); sem ele (ou fora do formato)
  o link não leva `data` e o Tradicional abre com a hora de agora, como antes. Prova ponta a ponta:
  `test_o_criar_os_filha_do_caso_abre_com_a_data_do_incidente_da_pai`.
- **O diagnóstico** (Levi, 05/12/2026): o catálogo `nexus_etm_casos · dim_diagnostico_caso_etm` (os 4 do app de ETM e
  os que as pessoas adicionam; regra em `nexus/performance/CLAUDE.md`). O campo é digitável e, com o `data-novo` do
  `lista-sugestoes.js`, oferece "Adicionar «nome» como diagnóstico" para o nome que não está na lista; quem pode é quem
  age no caso. O nome igual sem acento, caixa ou espaço usa o existente (no JS, `EtmCasos.pedidoDoDiagnostico`; o
  servidor confere de novo, com a MESMA régua: `EtmCasos.chaveDoDiagnostico` = `diagnosticos.chave`, NFKD sem as marcas
  de acento; o `novoDe` do `lista-sugestoes.js` também, e não oferece criar o texto de chave vazia).
- **O Resolver pede um diagnóstico e um comentário** (decisão do Levi, 05/12/2026): a janela tem o campo de diagnóstico
  (preenchido com o do caso, `EtmCasos.diagnosticoDaJanela`: só se o catálogo da gaveta conhece o id; o desconhecido
  vem vazio, e não "sem nome", que ofereceria "Adicionar «sem nome»", revisão de 05/12/2026) e o comentário, os dois
  obrigatórios; sem diagnóstico, "Escolha o diagnóstico: o Resolver pede um diagnóstico e um comentário."
  (`acoes.DIAG_RESOLVER`, a mesma frase no `EtmCasos.dadosDoResolver`; o servidor também a diz antes da do texto). O
  diagnóstico novo ou trocado na janela grava o `diagnostico` e o `resolvido` no MESMO `gravar_com_catalogo`. Soltar o
  cartão no Resolvido abre a mesma janela, e o POST direto sem diagnóstico (caso sem um) é recusado pelo servidor.
- **O comentário fica preso no pé da gaveta** (rodada 4, Levi, 06/12/2026): só o campo e o botão Comentar; só o conteúdo
  de cima rola (`.q-det-corpo` com `flex:1; min-height:0`, o pé `.e-com-pe` fora dele). O campo começa com uma linha e
  cresce até umas 4 (104 px) e daí rola. A ajuda "O comentário entra no topo da linha do tempo." ficou só para o leitor
  de tela (`aria-describedby`). Quem não comenta (o administrador da senha) não vê o pé. No celular, com o teclado
  aberto, a gaveta encolhe ao `visualViewport` (o pé fica em cima do teclado). **Só o comentário, sempre no caso** (a ação
  `comentar`, o livro dos casos), com o placeholder "O que você viu ou fez no caso" (Levi, 06/12/2026: "o 'Comentar em'
  não importa [...] Deixe só comentário mesmo"; o campo mostrava "O caso (sem OS)" preenchido e parecia a opção
  única). O "Comentar em" e o `comentar_em` do JSON saíram. A rota que comenta numa OS
  (`/os/_nexus/engenharia/os/<id>/comentar`: nota no Fracttal + `nexus_engenharia_os`) segue no servidor para a página
  da OS; a gaveta não a oferece. Os comentários de OS de antes seguem na linha do tempo ("comentou na OS N").
- **O Resumo do caso** (rodada 4, parte B; Levi, 06/12/2026: "eu quero também que tenha como rodar um resumo [...] Tem
  como usar o Nometron [Nemotron], de forma gratuita, para rodar esses resumos de ETM?"; com o plano, "Pode começar"). A
  regra e o dossiê estão em `nexus/performance/etm/resumo.py` (tabela em `nexus/performance/CLAUDE.md`); a Nexus IA e a
  cota em `nexus/comando/CLAUDE.md`.
  - **Onde:** o bloco "Resumo" logo abaixo do problema (`EtmCasos.htmlResumo`, o `resumo` do JSON da gaveta, de
    `resumo.para_tela`). Sem resumo: o botão "Resumir o caso" (`ph-sparkle`) e a linha "A IA lê o caso (o problema, as OS
    e a linha do tempo) e escreve um resumo curto."; quem não pode pedir lê "Ainda não há resumo deste caso.". Com resumo:
    a 1ª frase, os tópicos e, em tom baixo, "Resumo de DD/MM HH:MM · <quem respondeu>". O caso que mudou depois do resumo
    (a assinatura do dossiê é outra) ganha "O caso mudou depois deste resumo" e o botão "Refazer o resumo". Um nível de
    superfície, no tom dos passos da linha do tempo, os tópicos com o recuo da casa.
  - **O caso pela metade** (revisão da parte B, 07/12/2026): com uma fonte da linha do tempo fora (`erros`) ou um texto
    que não abriu (`ilegiveis`), o `POST` NÃO começa o resumo (sem dado não se inventa) e a gaveta mostra "Parte do caso
    não abriu agora; o resumo espera tudo abrir." no lugar do botão (`incompleto`, `resumo.FRASE_INCOMPLETO`). O guardado
    continua na tela, sem o "O caso mudou" (a linha menor mudaria a assinatura sem o caso ter mudado), e o `sha` não vai
    à página. Antes, os ilegíveis ficavam fora da conta e o caso "mudava" quando um comentário não abria.
  - **Só no clique.** Abrir a gaveta nunca chama a IA (a cota grátis é de 50 pedidos por dia na conta inteira): o `GET`
    da gaveta só calcula a assinatura de agora e lê o guardado. O `POST /etm/caso/<id>/resumo` começa o resumo num fio de
    fundo e responde na hora; a gaveta mostra "Resumindo o caso (leva até 1 minuto)…" e pergunta de novo
    (`GET /etm/caso/<id>/resumo?sha=`, que só lê) a cada 4 s, por até 150 s (a troca entre as grátis pode passar por mais
    de um modelo); fechar a gaveta para a pergunta, e reabrir volta a perguntar. Passado o prazo com o servidor ainda
    resumindo (ou com a rede fora), a gaveta diz "O resumo está demorando mais que o normal." e oferece o "Ver de novo"
    (`data-resumo-ver`), que pergunta UMA vez (revisão da parte B: o `andamento` era testado antes do `demorou`, e a
    tela ficava para sempre em "Resumindo...").
  - **Um por caso e por versão do caso:** o mesmo caso sem mudança devolve o guardado sem chamar a IA, para qualquer
    pessoa. Dois cliques ou duas pessoas fazem um pedido só (a trava exclusiva por caso; a de um pedido morto vence em
    6 min). O erro (limite, provedor fora, resposta vazia, a OS inventada na 1ª frase) segura o botão com a frase para a
    pessoa, e o botão parado diz a hora em que volta ("Dá para pedir de novo às HH:MM", o `volta_as`); o resumo de antes
    continua na tela. **A frase do limite não promete hora que o botão não cumpre** (revisão da parte B: todo 402/429
    dizia "a cota do dia volta às 21h", inclusive o limite do minuto, e o botão voltava em 10 min): só o limite do DIA
    (`IA.tipo_do_limite`, pelo texto do provedor, "free-models-per-day") diz "A IA grátis bateu a cota do dia. O botão
    volta às 21h, quando a cota renova." e segura o botão até a meia-noite UTC (21h de Brasília); o do minuto e o
    429 que não diz qual dizem "A IA grátis está no limite agora; tente de novo em alguns minutos."; o 402 de crédito
    (sem dia nem minuto) diz "A IA grátis recusou por falta de crédito na conta; tente mais tarde." (não volta sozinho em
    minutos: a frase não promete hora); todos seguram 10 min, como o resto dos erros. Sem chave de IA grátis nenhuma: "O resumo por IA não está disponível neste servidor.", sem botão.
  - **Onde fica o guardado:** `<NEXUS_DADOS>/ia/resumos_etm/<caso_id>.json` (e o `.erro.json`, a trava `.andamento` e o
    `.md`). Sem `NEXUS_DADOS`, cai na pasta padrão dos dados (`cadastro.ligacoes.DADOS_PADRAO`), igual ao diagnóstico do
    dia (decisão da revisão da parte B, 07/12/2026: o servidor sempre tem `NEXUS_DADOS`); só o teste sem pasta própria
    (`TESTING` sem `NEXUS_DADOS`) não grava, e aí o resumo não fica disponível.
  - **O que a IA leu, por caso** (Levi, 07/12/2026: "é só fazer os dados gerarem um arquivo .MD que a IA vai ler por
    caso"): a cada resumo pedido, o dossiê que vai à IA, como saiu (já sem nomes), é gravado em
    `<NEXUS_DADOS>/ia/resumos_etm/<caso_id>.md`, ao lado do `.json` (o último pedido fica; o resumo que não chamou a IA,
    o mesmo caso sem mudança, não regrava). O disco que falha no `.md` vai ao log, e o resumo segue.
  - **Quem:** pede quem entrou com o login dele, ou o administrador (`_pode_pedir_resumo`); quem não pode pedir lê o
    guardado. O `POST` confere o caso e a pessoa, e recusa o pedido de outro site. O registro do mês da Nexus IA grava
    quem clicou pelo mesmo código que o chat (`_quem_pediu_resumo`: o HMAC do e-mail, `comando._meu_hmac`;
    "administrador" para quem entrou pela senha sem pessoa), nunca o nome nem o e-mail (antes gravava "resumo-etm", e o
    painel de uso não dizia quem pediu).
  - **O dossiê** é o que a gaveta mostra, sem nome de pessoa (o responsável não vai; o autor de cada passo vira "uma
    pessoa", o Robô e a Conferência ficam) e com todo texto escrito por alguém pela blindagem (`IA.neutro`). A demanda
    vai pelos campos separados (`demandas_das` → `linha_do_tempo._de_fora`, o `demanda` do passo): "uma pessoa mandou uma
    demanda a outra pessoa: <título> · tema: X · situação: Y · último passo em DD/MM HH:MM: uma pessoa <rótulo>:
    "<texto>"" (revisão da parte B, 07/12/2026: o `ultimo` da tela, "<nome> respondeu: ...", ia inteiro ao provedor
    grátis). **E os nomes conhecidos do caso somem de todo texto** (`resumo.apagador`): o `quem` dos passos, quem pediu,
    quem recebeu e quem deu o último passo de cada demanda, o Responsável, quem pediu e o responsável de cada OS e quem
    escreveu no livro da usina (o autor do problema inclusive; o 5º item do `_gaveta_do_caso`) viram "uma pessoa": o nome
    inteiro, o 1º nome seguido de outro nome da pessoa e o 1º nome sozinho com 3 letras ou mais, sem acento e sem caixa.
    Fica de fora só a linha da usina e a da ETM. O 1º nome que também é palavra comum some junto (a regra é sem nome);
    o papel na 1ª palavra de uma conta genérica do Fracttal ("Técnico de campo 1", "Equipe Sul": `resumo._PAPEL`) só
    sai com o nome inteiro, e a palavra sozinha fica (na bancada, "O técnico vai à usina" virava "O uma pessoa vai").
  - **A conferência da resposta** (`resumo.conferir`): o tópico que cita o que o dossiê não tem sai; na 1ª frase, o
    resumo inteiro é recusado e guardado como erro. O que é conferido, exatamente (revisão da parte B): a OS citada
    ("OS" em MAIÚSCULA, com ou sem "nº"/"n°"/"no"/"n."/"número"/"#", com 3 a 7 algarismos ou com o ponto de milhar, "OS
    19.999" = 19999, e as listas com vírgula, "e" ou "/"); o número solto com 4 algarismos ou mais (a OS sem o "OS", o
    ano); e a data, em "3/12", "03/12/2026", "2026-12-03", "03-12-2026" e por extenso ("25 de novembro", "1º de dezembro
    de 2026"), com dia de 1 a 31 e mês de 1 a 12. A escolha contra o falso positivo "os 120 W/m²": o "OS" só em
    maiúscula, e o número solto só com 4 algarismos ou mais (o de até 3 não é conferido). A OS e o número valem se o
    dossiê tem o número; a data sem o ano vale se o dossiê tem o dia e o mês, e a com o ano, a data inteira. A hora
    ("10:00") não é data. O resumo NÃO entra no livro dos casos.
- **A Nova demanda** (25/11/2026, Levi: "alguém da performance poder passar para outra pessoa da performance"): a da
  Caixa de entrada, aberta da gaveta; `GET /etm/usina/demanda` dá a chave do formulário, as pessoas do setor Performance
  (menos quem pede), os temas da Performance sem os da área Chamados ("Verificação de ativo" já escolhido,
  `etm_tela.TEMA_DA_ETM`), a usina do Nexus e as OS que dá para vincular (as abertas de ETM que o `fato_tarefa_os` tem).
  O Enviar vai a `demandas/nova?etm=1` e volta para cá com o aviso (`demandas_tela._no_chamado("etm", ...)`).
- **O Apontar problema** (`POST /t/performance/etm/apontar`, `{"usina_id", "texto"}`, `acoes.apontar`): a usina pelo
  campo digitável do cadastro (`_usinas_do_apontar`); sem caso em andamento abre o Sugerido, com caso vai à linha do
  tempo dele; devolve o `caso_id` e a página abre a gaveta.

### Quem pode o quê (spec 8.1)

O analista e o analista de ETM são **todo o setor Performance** (Levi, 03/12/2026: "Todo o setor Performance"): os mesmos
botões. Quem age é o `_quem_pode_etm` (o setor Performance e o administrador): Confirmar, Ligar e Desligar OS, a ETM,
Diagnóstico (e adicionar um diagnóstico novo), Resolver, Reabrir, mover (arrastar ou Mover para), escrever o problema,
Abrir a OS pai, Criar OS filha e Concluir no Fracttal.
Todos os outros com a tela (Performance › ETMs marcada em Base › Acessos) **leem, comentam no caso, apontam e pedem**; o
cartão não arrasta e o POST das outras ações responde 403 ("Só o setor Performance mexe no caso.") antes de qualquer
leitura. Comentar, apontar e pedir exigem a pessoa do login: o administrador da senha age nos casos, mas não comenta nem
aponta. A gaveta só tira da tela o botão que seria recusado; o servidor confere de novo.

### Os estados especiais e os erros

- **Onde o quadro não sai** (`etm_tela._sem_quadro`, nesta ordem): (1) o livro dos casos nunca respondeu → "Os casos não
  puderam ser lidos agora: <motivo>. A tela tenta de novo na próxima visita." (sem o livro e sem a cópia, a virada
  pareceria não ter rodado); (2) a cópia do Fracttal ainda vazia → "Lendo as OS de ETM no Fracttal: os casos aparecem
  quando a 1ª leitura terminar." (a página recarrega em 8 s só enquanto a 1ª leitura está em curso, nunca com o Fracttal
  recusando: auditoria de 08/11/2026); (3) sem virada → "Os casos começam na virada, que ainda não rodou."; (4) o
  cadastro fora (com a cópia lida) → o aviso (1): sem ele nenhuma OS liga à usina, e o quadro vazio diria "nenhum caso".
  A falha, (1) e (4), sai na **cor do crítico** (severidade se comunica por cor); o "lendo" e o "sem virada" não são
  falha. A gaveta (`GET /etm/caso/<id>`) responde 503 com o mesmo aviso.
- **O quadro sai com uma linha discreta em cima** (`_linhas`): a releitura recusada pelo Fracttal ("mostrando a cópia
  guardada"), os setores que não vieram, o `erro` do retrato e, sem a cópia das filhas, "As OS filhas ainda estão sendo
  lidas: um caso pode aparecer em Aberto em vez de Em tratamento."; com a cópia, a última releitura dela que não veio
  inteira (`Retrato.filhas_erro`, o `filhas.dados()["erro"]`: "A releitura das OS filhas e das ligadas à mão não veio
  inteira (...)", R31 da revisão final de 04/12/2026; antes ficava só no dado). O ícone da linha vai na cor do alerta.
- **O "!" (Entenda esta tela)** conta as OS de ETM que não ligaram ao cadastro ("Sem ligação", `contas["sem_ligacao"]`)
  e, quando há, os passos sem hora legível que ficaram fora da dobra ("Sem hora", `contas["sem_hora"]`; M3 da revisão
  final: sem hora não há ordem, e a tela não dizia).
- **Antes da virada** todas as ações e o Apontar recusam com "Os casos começam na virada, que ainda não rodou." (sem
  `migracao` não há caso); com a cópia do Fracttal ainda vazia, "A leitura do Fracttal ainda não terminou: tente em 1
  minuto.".
- **O POST que não gravou** (`_nao_gravou`): **503** "O livro dos casos não respondeu agora (<tipo>); tente de novo em
  instantes." SÓ quando é o banco ou a rede (`livros.GravacaoErro`, `LeituraIncompleta`, `ConnectionError`,
  `TimeoutError`, `requests.RequestException`): nada foi gravado e tentar de novo resolve. **Qualquer outra exceção é 500
  com um texto neutro** ("Não deu para fazer isso agora por um erro do Nexus; a equipe foi avisada pelo registro.") e o
  traceback no registro: um KeyError numa regra chegava como "o livro não respondeu", e a pessoa tentaria para sempre
  (revisão da tarefa 11). 400 é a recusa da regra (`Recusada`, com o porquê); 403 o pedido de outro site ou de fora do
  setor.

### A linha do tempo

`performance/etm/linha_do_tempo.py`: a mais nova primeiro, separada por ciclo, o ciclo 0 no fim. Junta, sem copiar, os
passos do caso (o livro e os do Fracttal, já dobrados pelo `casos.montar`) e quatro fontes lidas no clique
(`LT.fontes`), **cada uma na sua thread com prazo de 8 s** (`PRAZO_S`): `comentarios_os` (os comentários das OS do caso,
`nexus_engenharia_os`), `marcas` (as marcações de antes dos casos, `nexus_engenharia_etm`), `avulsos` (os comentários
avulsos da usina de 26/11, `nexus_performance_etm`) e `demandas` (as da Caixa que citam a usina ou uma OS do caso,
`etm_tela.demandas_das`). A fonte que falha ou passa do prazo não derruba as outras: a gaveta diz qual faltou
(`erros`), e conta o texto cuja cifra não abriu (`ilegiveis`). O "Finalizado pela Performance: " de um comentário (o
`COMENTARIO_FIM`, que a conferência automática antiga gravava e grava onde ligada) vira "Finalizada pela Performance" na linha. Até 03/12/2026
isso era o "Chat da usina".
**O ano só quando é outro** (`_dia_txt`, a régua ÚNICA das datas da linha do tempo): o passo ("DD/MM HH:MM"), o
cabeçalho do ciclo ("aberto em DD/MM", "DD/MM a DD/MM", "resolvido em DD/MM, antes dos casos"), as pontas do fio da OS e
o "Voltou em DD/MM" levam "/AAAA" quando a data é de outro ano que o de hoje; a mesma régua vale para o "Resolvido em"
do cartão, da Lista e da gaveta (`vista._dd_mm`). Levi, 06/12/2026: a Timon 100 abriu em 19/12/2025 e o cabeçalho dizia
"CICLO 1 · ABERTO EM 19/12", que parecia uma data no futuro (o passo do mesmo dia já dizia "19/12/2025").
**O estilo A, "Uma linha por OS"** (Levi, 06/12/2026: "faz do jeito A", entre quatro estilos de um mockup; o caso real
foi a gaveta da Timon 100, com 10 linhas para 5 OS, a criada e a concluída de cada uma longe uma da outra, e bolinhas
coloridas que não diziam nada sem o mouse). **Sem trilho e sem bolinhas**: cada bloco é uma lista simples (`<ol
class="e-tl">`), um nível de superfície, uma linha fina entre os passos.
- **O cabeçalho** é "**Ciclo N**" com a data em tom baixo ao lado (`nome` e `sub` do bloco: "aberto em DD/MM", "DD/MM a
  DD/MM", "resolvido em DD/MM, antes dos casos"); o ciclo 0 é o **"Histórico no Fracttal"**, com "antes do caso · N OS"
  (as linhas de OS do bloco). Era "Antes dos casos". O ciclo passado tem o nome mais apagado.
- **O passo de uma pessoa** (e o das fontes): a data na frente, numa coluna mono de 84 px (80 a 480 px; a de outro ano
  quebra a hora para baixo), e "**<quem>** <o que fez>" com o texto embaixo. O "o que fez" começa pelo verbo: "comentou
  no caso", "moveu o caso de **Aberto** para **Em tratamento**", "definiu o diagnóstico **<nome>**", "mudou o problema
  para" (o texto embaixo; sem texto aberto, "mudou o problema"), "marcou a OS N: <marca>", "mandou uma demanda para
  <quem>: <título>", "sugeriu o caso" (o Robô), "reprovou o caso" (a Conferência). Os nomes em negrito vêm do servidor
  (`destaques`); a página só os acha no texto já escapado, do FIM para o começo (`EtmCasos.realce`; revisão da rodada
  3: um diagnóstico criado com o nome "diagnóstico" ficava em negrito no "definiu o diagnóstico").
- **A OS do Fracttal é UMA linha por bloco** (`tipo` "os", `linha_do_tempo._linha_da_os`): os passos do Fracttal dela no
  bloco (criada, concluída, cancelada, filha criada) viram um, na hora do PRIMEIRO deles ali. À esquerda o nº ("OS
  11169", mono, como no Fluxo da OS), o título, e no canto o **selo do status ATUAL** (o `status` da cópia, pelo
  `oss` do retrato, o mesmo do Fluxo da OS: `EtmCasos.tomDaOs`, Concluída verde, Cancelada e sem leitura cinza,
  o resto azul) e, à direita dele, os três pontos (acima). A filha leva "OS filha da N" embaixo. Embaixo do título, **o fio**: a abertura numa ponta, o fim na
  outra e a duração no meio ("13/08 14:17 ├─ 2 h ─┤ 16:21"; o fim de outro dia leva o dia, o de outro ano o ano). A OS
  aberta vai tracejada na cor do status até "hoje", com a idade no meio ("51 dias"); a cancelada vai até o cancelamento,
  em cinza. A duração: minutos abaixo de 1 h ("2 min"; "menos de 1 min"), horas arredondadas abaixo de 1 dia ("3 h";
  de 23h30 em diante já é "1 dia", nunca "24 h") e dias de calendário a partir daí ("7 dias", a conta do "Aberto há").
  O `title` do fio é a frase inteira, com o ano. O `agora` sem fuso é a hora de Brasília (revisão da rodada 3).
- **De onde vêm as pontas**: a abertura é a `criada_iso` da cópia (o bloco que só tem a conclusão, porque a OS abriu no
  ciclo anterior, mostra o fio inteiro), senão o passo de criada do bloco; o fim é o do `casos._quando_fim` SEM o último
  recurso dele (`_fim_da_os`): o `fim_iso` é só o DIA, e a `atividade_iso` do mesmo dia dá a hora; o `fim_iso` com a
  atividade de outro dia é só o dia ("11/08", a duração em dias); sem `fim_iso` nem `atividade_iso` o fim fica sem hora
  (a dobra põe a conclusão na hora da criada para ter ordem, mas no fio seria um "0 min" inventado). **Sem hora de um
  lado, só o outro**: "criada em DD/MM HH:MM" ou "concluída em DD/MM HH:MM", sem traço; sem status na cópia, nada de
  "hoje". Sem dado não se inventa.
- A 480 px, na OS, o nº e o selo ficam na mesma linha e o título, a filha e o fio com a largura toda; nenhuma rolagem
  lateral (conferido a 375 px).
- **A virada não aparece** (Levi, 05/12/2026: "Que porra é essa virada aí? [...] não tem porque tá aí."): os passos com
  origem "migracao" (o `migracao` e os `os_ligada` dela) não são desenhados (`_da_virada`); seguem no livro e na dobra,
  e o ciclo que só tinha a virada diz "Nada neste ciclo.".
- O `_antes_enxuto` (04/12/2026, a gaveta da Marialva: três OS de teste criadas e canceladas ocupavam seis linhas, e o
  Levi escolheu juntar, não esconder) saiu: o agrupamento por OS cobre isso em todo bloco, não só no ciclo 0.

### O Concluir no Fracttal

Nos três pontos da linha da OS pai aberta no Fracttal do ciclo corrente (com `wid`, só para quem age); o formulário
abre logo abaixo dessa linha (rodada 4). A rota é
`nexus/torres/oscreator/etm_concluir.py` (`/os/_nexus/etm/os/<wid>/concluir`, no blueprint da ponte), com as funções do
card do OS Creator (`registrar_execucao`, `concluir_os_checado`): lê as tarefas na sessão do Fracttal da pessoa e pede a
data fim de cada uma (o início: o da tarefa; sem ele, o 1º comentário da OS no Nexus; sem comentário, a criação da OS;
editável); confere tudo antes de escrever (quem pode, o checklist obrigatório respondido, fim depois do início, não no
futuro, início não antes da criação), fecha as tarefas uma a uma, relê e só conclui sem nenhuma tarefa sem fim; a
recusa no meio para tudo e diz qual. **Desde 03/12/2026 ele só conclui**: não marca mais o finalizado; concluída a OS, o
caso anda pela regra (Em conferência quando todas as OS pai do ciclo estão concluídas). Concluída, a cópia é relida na
hora: a de ETM pelo `leitura.reler_os`; a pai ligada à mão (que não está na cópia de ETM) pela releitura parcial das
filhas, só ela e sem carimbar a hora da cópia (`filhas.pedir_releitura(app, [], [nº], carimbar=False)`; M1 da revisão
final, 04/12/2026: sem isso o caso seguia Em tratamento até a volta dos 30 min). A nota do registro de execução no
Fracttal é "Concluída pela Performance no Nexus (caso de ETM)". O **comentário é opcional e fica
só no `nexus_engenharia_os`** (a resposta diz "a OS foi concluída no Fracttal: o comentário fica no Nexus"; escrever a
nota antes de concluir custaria mais 2 pedidos por clique e deixaria nota numa OS cuja conclusão pode falhar): o campo
não vê esse comentário no Fracttal (pergunta em aberto para o Levi). Aparece na linha do tempo do caso.

### A leitura, a cópia e o que segue das ETMs de antes

- **A leitura** (`nexus/performance/etm/leitura.py`, medida em 26/10/2026, só leitura): `items?field_1=Estação
  Meteorológica` dá as ETMs (172) e `work_orders?items_log_description=Estação Meteorológica` as OS delas (1213): 15
  pedidos. Fica a OS cujo código é de ETM, uma por número, no cartão do Quadro (`os_equipe._cartao`). No teto de páginas
  a leitura é recusada (um filtro ignorado viraria o Fracttal inteiro). Cópia de 5 min, relida por trás enquanto a tela é
  usada (2 h depois da última visita) e 270 s depois de subir (`leitura.manter_quente`, no `instalar` do pacote).
- **A cópia em disco** (24/11/2026, Levi: "toda vez que sai e volta, lê o fractal tudo de novo e dá uma recusa"): o
  servidor reinicia a cada push, e a 1ª pessoa depois de cada reinício esperava as 15 páginas. Agora
  `<pasta de dados>/performance/etm.json.gz` depois de cada leitura boa (troca de uma vez), lida na subida sem pedido ao
  Fracttal; com cópia a tela nunca espera o Fracttal, e a recusa vira a linha discreta. Arquivo ilegível ou de outro
  formato é ignorado. As filhas têm a cópia delas (`etm_filhas.json.gz`, 30 min).
- **A volta da OS relê só ela**: depois de trocar o responsável, a página da OS volta com `?releia=<nº>`
  (`leitura.reler_os`, um pedido); a recusa deixa a cópia como estava e a tela diz. `?atualizar=1` relê tudo por trás.
- **Quais OS entram:** a regra do app sem nome no código. Corretivas e Administrativas de ETM, mais as de responsável ou
  solicitante da Engenharia ou de Chamados (o solicitante é texto livre: casa pelo nome do Fracttal das pessoas dos
  setores, `fracttal_pessoal`). Os grupos **Engenharia, Chamados e Campo** são o setor de quem está com a OS, pelo id do
  Fracttal, em Base → Acessos → Pessoas e setores (`leitura.GRUPO_DO_SETOR`); o grupo Chamados é o setor Performance desde
  13/11/2026. Sem o banco dos setores, a Engenharia vem da lista do Quadro da equipe (pelo nome) e a tela diz.
- **A OS de ETM:** `/t/performance/etm/os/<nº>`, a mesma página da OS do Quadro (`torres/engenharia._pagina_da_os`) com o
  painel **"Caso desta OS"** no lugar de Status e prioridade (03/12/2026, Levi: o diagnóstico e o estado são do caso da
  usina): o estado do caso, o diagnóstico do ciclo e o link "Abrir o caso" (`/t/performance/etm?caso=<id>`). A OS de
  antes da virada (só no ciclo 0) diz "Esta OS é de antes dos casos e não entra em nenhum. O caso da usina está em <estado>."
  e o link do caso da usina, sem o diagnóstico (M5 da revisão final, 04/12/2026: antes caía no caso da usina como se
  fosse dele). Sem caso diz "Esta OS ainda não está num caso"; com o retrato fora (a cópia do Fracttal, o livro dos
  casos ou o cadastro) diz "O caso não respondeu agora (...). Recarregue em instantes para ver o caso; o restante da
  página não depende dele.", na cor do crítico, e a página segue (`_caso_da_os`, nunca levanta). As marcações de antes
  dos casos seguem na linha do tempo da página e contam na Última atualização; também o "Checklist da OS" e os números
  Em aberto e Última atualização. A volta e a troca de responsável voltam para ETMs; a OS que não é de ETM abre a página
  comum.
- **A conferência automática pelos dados diários do PG** (25/11/2026, `nexus/performance/etm/conferencia.py`; Levi:
  "Bata com os dados que a gente tem, os dados diários, no PG [...] E aí a gente vai ter a visão só das ETMs com problema
  mesmo"). **DESLIGADA por padrão desde 04/12/2026** (I4/R29 da revisão final; spec 6.1): ela grava "finalizado" por OS
  no livro antigo, que o caso não lê, então rodava sem o caso saber. Liga só onde `NEXUS_ETM_CONFERENCIA_POR_OS=1` (o
  .env da máquina; outro nome que a `NEXUS_ETM_CONFERENCIA` da spec, que fica para a conferência por caso da entrega 3,
  com o teto de 150% do IPOA); sem ela, nem a visita à tela (`pedir`) nem a subida (`ligar`) rodam ou gravam. Ligada,
  a regra é a de antes, por OS: a OS concluída no
  Fracttal e ainda aberta para a Performance (sem o finalizado nem o diagnóstico no `nexus_engenharia_etm`); os 5 dias
  mais recentes com PR publicado (`nexus_performance · fato_desempenho_usina_dia`), IPOA do sensor e GHI acima de zero
  depois da conclusão; passa com o PR médio entre 50% e 100% e o IPOA somado de pelo menos 92% do GHI. Passou: grava o
  finalizado (`origem` "conferencia") e o comentário dos números, que aparecem na linha do tempo do caso; **não move o
  caso**, e o selo de reprovou ou sem dado não aparece mais em tela nesta entrega. De meia em meia hora, por trás (fora
  dos testes); o resultado em `<pasta de dados>/performance/etm_conferencia.json`.
  Achado do ensaio de 25/11: a Canarana 2 passa com o IPOA a 656% do GHI (é o motivo do teto da entrega 3).
- **O livro das marcações:** `nexus_engenharia_etm` (`nexus/performance/etm/marcas.py`; regra no `nexus/dados/CLAUDE.md`),
  um evento por marcação. Desde 03/12/2026 a tela não marca mais nada (o painel da página da OS, o Finalizar em lote e
  as rotas saíram); quem ainda grava nele é o histórico do app e, onde ligada, a conferência automática antiga. Lido pela virada (o estado de
  cada OS no dia 1) e pela linha do tempo.
- **O histórico do app, uma vez:** o painel "Trazer o histórico do app de ETM" (só o administrador, no pé da tela) lê o
  repositório privado do app no GitHub (`NEXUS_ETM_GITHUB_TOKEN` e `NEXUS_ETM_GITHUB_REPO` no .env: o nome do repositório
  traz o de uma pessoa), mostra a prévia e grava por trás (`nexus/performance/etm/historico.py`; a ponte
  `/os/_nexus/engenharia/etm/historico`, porque a nota vai na sessão do Fracttal de quem importa). Trazer de novo não
  repete nada (o id no livro e a linha que já está na nota).
- **Segurança:** o Nexus não usa nenhuma credencial do app de ETM: lê o Fracttal com a dele e o GitHub com o token do
  .env.

### As rotas

Existem: `GET /t/performance/etm` (o Quadro ou a Lista), `GET` e `POST /t/performance/etm/caso/<id>`, `GET` e `POST
/t/performance/etm/caso/<id>/resumo` (o Resumo do caso: o `GET` só lê, o `POST` é o clique), `POST
/t/performance/etm/apontar`, `GET /t/performance/etm/os/<nº>`, `GET /t/performance/etm/usina/demanda`, as da Satélite
e as da Análise (`GET /t/performance/etm/analise` e `POST .../analise/processar`; seções de cima) e, na ponte, `/os/_nexus/etm/os/<wid>/concluir` e `/os/_nexus/engenharia/etm/historico`. **Saíram em
03/12/2026**: `POST /etm/finalizar` (o Finalizar em lote, e com ele o `marcas.finalizar_lote` ficou sem quem chame),
`GET /etm/usina/comentarios` (o Chat da usina, hoje a linha do tempo), `POST /etm/usina/comentar` (o comentário avulso
novo vai ao caso; os de antes seguem na linha do tempo) e `POST /etm/os/<nº>/marcar` (com o `texto_do_fim`, o
`comentar_fim` e o selo `_conf`).

### Como provar

`python -m pytest -q tests/test_performance_etm_casos_livro.py tests/test_performance_etm_casos_fluxo.py
tests/test_performance_etm_casos_mover.py tests/test_performance_etm_casos_filhas.py
tests/test_performance_etm_casos_acoes.py tests/test_performance_etm_casos_virada.py
tests/test_performance_etm_casos_vista.py tests/test_performance_etm_casos_tela.py
tests/test_performance_etm_casos_gaveta.py tests/test_performance_etm_casos_pagina_os.py
tests/test_performance_etm_casos_rodada4.py tests/test_performance_etm_casos_resumo.py
tests/test_performance_etm_casos_diagnosticos.py tests/test_performance_etm_casos_problema.py tests/test_performance_etm.py
tests/test_performance_etm_comentario_avulso_26_11.py tests/test_performance_etm_conferencia_25_11.py
tests/test_performance_etm_pasta_03_12.py tests/test_oscreator_tradicional_observacao_etm.py
tests/test_engenharia_etm.py tests/test_engenharia_etm_historico.py tests/test_engenharia_etm_chamados_13_11.py`
(Fracttal, banco e GitHub falsos; o apoio comum em `tests/etm_casos_apoio.py`). O JS (a regra de soltar, a gaveta e a
linha do tempo) roda no node nos testes da tela, da gaveta e do mover. **Bancada local** com OS inventadas e o banco de
mentira: `bancada_etm_casos.py` no scratchpad da conversa (fora do repositório; a virada gravada no livro falso, um caso
em cada coluna, um que voltou, um sem OS, um descartado e um resolvido antigo só na Lista; `/__bancada` entra como alguém
do setor Performance e `/__bancada_fora` como alguém de fora). **A bancada é descartável**: o scratchpad some com a
conversa (ou com uma limpeza), e nada do repositório depende dela. Para refazer, num script fora do repositório (nunca com
o `.env` de verdade): o app de teste do `tests/conftest.py` (`create_app` com `TESTING`); o banco de mentira como no
fixture `banco` do `tests/test_engenharia_etm.py` (`pg_falso.ApiPGFalsa` em `app.extensions["nexus_dados_sessao"]`, uma
`NEXUS_CHAVE_CADASTRO` gerada por `gerar_chave()`); as cópias do Fracttal e o cadastro dublados como no `_dublar` do
`tests/test_performance_etm_casos_acoes.py` (`leitura.dados`, `filhas.dados`, `retrato._base`) e o `setor_telas.acesso`
como no fixture `tela` do `tests/test_performance_etm_casos_tela.py`; as OS feitas com o `os_` e o livro semeado com o
`ev` do `tests/etm_casos_apoio.py` (`livro.gravar_com(lambda antes: [ev("migracao", ...), ...])`, como o `_semear` da
tela, que tem um caso em cada coluna); e duas rotas que põem o usuário na sessão (Performance e de fora) e redirecionam
para `/t/performance/etm`. Sobe na porta que estiver livre, só em localhost.
