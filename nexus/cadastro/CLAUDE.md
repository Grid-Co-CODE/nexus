# CLAUDE.md — cadastro (o BD_Operações fora da planilha)

O registro mestre do Nexus: usinas, clientes, pessoas, equipes, regiões de campo e listas, com os mesmos dados do
BD_Operações (a região de campo vem da estrutura de O&M de 10/2026), mas editáveis numa tela. As telas ficam nas torres
Base (Registro mestre, Clientes, Equipes, Equipamentos das usinas, Metas das usinas, Qualidade do cadastro) e Pessoas
(Colaboradores Operação). A tela Importar do Excel saiu em 14/10/2026 (Levi: "Tire 'Importar do Excel' do módulo base"):
`/t/base/importar` leva ao Registro mestre, sem importar nada; a importação segue por comando (abaixo). Desde 15/10/2026 o
BD_Operações novo exporta CSV, e o Registro mestre tem **Atualizar pelo CSV** (`importar_csv.py`, seção própria abaixo). Desde 14/12/2026 a
mesma tela lê **direto da intranet** (`intranet.py`, seção própria abaixo); o CSV ficou de reserva.

**A tela Listas saiu em 11/10/2026** (Levi: "pode tirar listas pois a governança faz mais sentido"): `/t/base/listas`
responde um redirecionamento para Base → Governança de dados (quem tinha o endereço salvo não cai num 404; o POST de uma
tela velha aberta também só redireciona, sem gravar). **As listas continuam no cadastro** (o `armazem` guarda,
`srv.listas()` lê): as caixas de seleção das fichas, a importação do BD_Operações (que traz as listas das abas Auxiliar
e Parametros e mantém o que o Nexus incluiu) e a estrutura de campo (`estrutura_campo.aplicar` inclui os vínculos novos
por `srv.adicionar_valor`) usam. Valor fora da lista na ficha recusa dizendo que a lista vem do BD_Operações; a
pendência "Valores parecidos na mesma lista" aparece na Qualidade sem link (não há tela para abrir).


**Qualidade do cadastro: as Últimas alterações vêm RECOLHIDAS** (28/11/2026, Levi: "últimas alterações quero sempre recolhido, se
eu quiser expandir eu clico"): um `<details>` fechado com a contagem; o clique abre a tabela.
## Os módulos

| Arquivo | O que faz |
|---|---|
| `esquema.py` | **cada campo declarado uma vez**: tipo, seção, coluna do BD, se é sensível, se aparece na lista |
| `tipos.py` | validação e normalização por tipo (CPF, telefone, data, coordenada, moeda...) |
| `calculos.py` | as fórmulas do BD_Operações portadas (conferidas célula a célula contra o Excel) |
| `cifra.py` | AES-256-GCM no dado sensível, amarrado ao contexto (entidade, registro, campo), e selo HMAC da linha |
| `armazem.py` | onde o dado mora; hoje `ArmazemLocal` |
| `servico.py` | ler, salvar e versionar registros; quem chama não fala com o armazém direto |
| `banco.py` | publica o cadastro no PostgreSQL com ID e ligação por ID (`ferramentas/publicar_cadastro.py`) |
| `casamento.py` | casa o nome de uma base sem código (BD_Thopen) com a usina do cadastro |
| `clientes_nomes.py` | o nome de cliente que outra base escreve → o cliente do Registro mestre (14/12/2026, seção própria abaixo) |
| `ligacoes.py` + `telas_ligacoes.py` | seção Ligações entre bases, no fim de Base → Governança de dados (até 11/10/2026 era a tela Base → Ligações): lê as bases, mostra os buracos, grava as decisões |
| `ligacao_fama.py` | os projetos da FAMA nas Ligações (sistema `FAMA · Projetos`, 11/11/2026): as chaves da `dim_projeto_fama`, o normalizador próprio da FAMA e a proposta pelo nome, que nunca liga sozinha |
| `importar.py` | importa o `BD_Operacoes.xlsx` (por comando desde 14/10/2026: a tela saiu) e monta a prévia do que muda antes de gravar |
| `importar_csv.py` | Base → Registro mestre → Atualizar pelo CSV: o CSV do BD_Operações novo, usina a usina pela ficha, com prévia por coluna (15/10/2026) |
| `intranet.py` | Base → Registro mestre → Atualizar pela intranet (14/12/2026): lê as listas da Operação no SharePoint pelo Microsoft Graph e remonta uma linha por usina no formato do CSV, para a MESMA prévia do `importar_csv.py` |
| `intranet_diaria.py` | a análise diária da intranet (15/12/2026): das 06:00 em diante, uma vez por dia, deixa a prévia da atualização pronta (cifrada) para o administrador aprovar ou não, avisa no sino dele e lembra o que ele recusou até a intranet mudar o valor |
| `publicacao.py` | a cópia do cadastro no banco sai junto com o Aplicar da atualização (15/12/2026), pelas regras do "Publicar no banco"; a que não sai fica guardada, à vista na tela e no sino do administrador |
| `estrutura_campo.py` | a carga única da estrutura de O&M de 10/2026 (regiões de campo, código e região das equipes) e a conferência dela (`ferramentas/importar_estrutura_campo.py`) |
| `fracttal_pessoal.py` + `telas_fracttal.py` | tela Base → Acessos → Pessoas e setores: o pessoal do Fracttal ao lado do cadastro de pessoas (12/10/2026) |
| `setores.py` | o setor de cada pessoa do Fracttal e a lista de setores, no livro `nexus_setores` do banco (12/10/2026) |
| `ligacao_campo.py` | a ligação por ID do que o App de Campo grava: `usina_id` pelo `de_para`, `pessoa_id` pelo nome e `codigo_da_pessoa` (o HMAC do e-mail que o App manda). Morava em `campo/ligacao_cadastro.py` até 08/11/2026 (32 módulos, inclusive 5 fatos de `dados/`, iam ao Campo buscar a chave comum); o endereço antigo reexporta daqui para os ramos em andamento |
| `estrutura_usina.py` + `telas_equipamentos.py` + `depara_fontes.py` | tela Base → Equipamentos das usinas (com as fontes de dados na mesma tela desde 17/11/2026, o de-para da plataforma lido pela ponte): a usina ligada à mão às chaves do supervisório e os equipamentos dela nas colunas da aba Equipamentos (cabines, inversores, strings, potência), no livro `nexus_estrutura_usina` (13/10/2026; sem Fracttal na tela) |
| `acessos_planilha.py` + `acessos_usina.py` | o livro de acessos das usinas (a planilha de senhas do COS, cifrada e compacta) e a trilha de quem viu cada senha; a tela é a aba Início → Usinas (14/12/2026, seção própria abaixo) |
| `telas.py` | as rotas, penduradas nas torres Base e Pessoas |

Campo novo entra em `esquema.py`, e as telas, a importação e a lista acompanham sozinhas.

- Ligações, campo "usina do cadastro" do Ligar (12/11/2026, Levi: "tem que estar alinhado com o campo"): a lista é do Nexus (`nexus/static/lista-sugestoes.js`, por `data-lista` apontando para o JSON `#lig-usinas-opcoes`), não o `<datalist>` do navegador; abre colada embaixo do campo (position:fixed, reposicionada ao rolar, inclusive o `.cad-rolagem`), e o formulário manda o mesmo `id · título` em `usina`.

## Onde o dado mora

- **Fonte (onde se edita):** `C:\GridcoAuto\nexus\cadastro_ensaio.json` (servidor: `dados/cadastro_ensaio.json`), fora
  do OneDrive e do AppData, com o sensível cifrado. **Cópia para os outros setores:** o workbook `cadastro_nexus` no
  PostgreSQL (seção "No banco" abaixo), publicado por comando desde 04/10.
- **A chave da cifra** é a `NEXUS_CHAVE_CADASTRO` do `.env`. **Sem ela, CPF, telefone, endereço e receita não
  voltam.** Ela precisa de uma cópia num cofre.
- **Pessoa vai cifrada inteira**, porque quase todo campo identifica alguém. Na usina vão cifrados receita, CNPJ,
  contatos, endereço, CEP e coordenadas. As coordenadas são cifradas no arquivo, mas aparecem na tela sem pedir para
  revelar (`mascarar=False`).

## Regras que já custaram caro

- **Endereço nunca a partir da raiz** (porta única, 09/10/2026): as fichas, a lista, as Ligações, a Prévia, a
  Qualidade e a Visão saem com `{{ raiz }}`/`url_for`/`|na_raiz`, e os redirecionamentos de `telas.py` e
  `telas_ligacoes.py`, com `na_raiz` (o Nexus pode rodar debaixo de um prefixo: `/nexus` no servidor até a fase 4, hoje na raiz).
  Regra completa em `nexus/casca/CLAUDE.md` (o prefixo `/nexus`); o esquecimento quebra `tests/test_prefixo.py`.
- **Base · Chaves das fontes** (`chaves-fontes`, 09/10/2026) não é tela do cadastro: é o `/tokens` da Plataforma de
  Performance numa moldura, só para administrador do Nexus (`nexus/performance/CLAUDE.md`, seção "Porta única").
- **Base · Acessos** (`acessos`, 11/10/2026) também não é tela do cadastro: é quem é administrador do Nexus (a
  `NEXUS_ADMINS` e a lista da tela, num JSON da pasta de dados, fora do banco de propósito) e quem entrou em 30 dias. O
  código mora em `nexus/auth/` (`acessos.py`, `telas_acessos.py`); regras em `nexus/casca/CLAUDE.md`, seção "Acessos".
  Usa a página "só para administradores" do Cadastro (`cadastro/sem_permissao.html`, com `area` e `eyebrow`).
- **ID simples por cadastro** (1, 2, 3...). O IDUsina da planilha (UFV-001) fica em `id_bd` e é a chave da
  reimportação. Cliente tem cadastro próprio, com ID, porque há usinas de mesmo nome de clientes diferentes.
- **A chave de tudo é o ID numérico do cadastro** (decisão do Levi, 04/10: inner join por ID). O código da usina e o
  nome em cada sistema vivem na tabela `de_para`, nunca como chave. Plano: `docs/superpowers/plans/2026-10-04-governanca-ids.md`.
  Pelo código, 99% das linhas das outras bases casam; pelo nome, de 44% a 87%. 121 usinas estão sem código (52 em
  operação). A Matões 100 (usina 37) tem "CÓDIGO" escrito como valor na planilha; no Nexus é ATHN-MTS100 (04/10).

## Importar o BD_Operações (`importar.py`)

- Caminho: por comando (a tela Base → Importar do Excel saiu em 14/10/2026, a pedido do Levi): `montar` → conferir o
  `resumo` → `srv.aplicar_carga(carga, quem=QUEM_IMPORTACAO)` + `srv.auditar(...)`, que guarda uma cópia em
  `C:\GridcoAuto\nexus\backups\`. Depois, `ferramentas/publicar_cadastro.py --ensaio` e sem `--ensaio`. O Nexus no ar
  relê o arquivo sozinho (o cache segue o mtime), sem reiniciar.
- **A responsável pelo BD_Operações ainda mexe nele** (reestruturação de 05/10). O Levi sobe as atualizações à mão até a
  planilha ficar pronta (07/10). Em toda importação, olhe o que cada campo faria: preenche, apaga ou troca. Um campo
  que **apaga** em bloco quase sempre quer dizer que a planilha mudou de forma, e não de dado.
- **Coluna que sumiu não apaga o campo:** fica o valor do Nexus e o aviso diz qual coluna é. Em 07/10 a "RESPONSÁVEL
  O&M" saiu da planilha, e importar apagaria o responsável de 211 usinas, que o PCM usa. Em 08/10 ela voltou, com a
  região no lugar da pessoa (próximo item).
- **Região no lugar de pessoa = vaga** (estrutura de O&M de 10/2026): no BD de 08/10 a RESPONSÁVEL O&M tem 6 valores,
  1 pessoa (45 usinas) e 5 rótulos de região ("NE · Fortaleza-CE e Teresina-PI", "SE · Oeste de SP", "Sul ·
  Maringá-PR"...; 213 usinas): a região onde a vaga de Supervisor de Campo está aberta. Texto que não é pessoa do
  cadastro e é região (`importar.eh_rotulo_de_regiao`: tem "·", é macrorregião com traço ou número, ou o nome de uma
  região de campo do cadastro) NÃO cria pessoa: o Responsável O&M fica vazio e a região vai para `responsavel_om_vaga`
  (a lista mostra "Vaga · <região>"). A prévia tem o bloco "Vagas de Supervisor de Campo" (região, usinas e quantas
  tinham pessoa no Nexus e a perdem) e o aviso diz o total. O mesmo vale para o supervisor digitado na Relação Geral
  e para a lista Supervisor do Auxiliar; a comparação do supervisor calculado conta região × vaga como igual. Pessoa
  nova pela RESPONSÁVEL O&M nasce "Supervisor de Campo" (era "Supervisor"). O PCM recebe a região na AUXILIAR
  (`nexus/pcm/auxiliar.py`), como a AUXILIAR do BD traria.
- **A equipe guarda o código e a região de campo entre importações** (não vêm da planilha): sem isso, cada importação
  apagaria a região de todas as equipes.
- **Célula com o próprio nome da coluna** ("CÓDIGO" no código) é cabeçalho colado por engano: fica o valor do Nexus.
- **Preço por MWp:** 70 usinas têm a receita como `=preço * POTÊNCIA CONTRATUAL`. O preço vira campo e a receita fica
  automática. A regra não depende do nome da tabela do Excel: em 07/10 a tabela foi recriada como `Operacoes4`, e o
  preço das 70 usinas seria apagado.
- Importação de 07/10: o Gestor de Contrato foi preenchido em 159 usinas (coluna nova). Uma pessoa veio com "desistiu" na
  coluna Cluster e virou a equipe 146. O certo é Status = Desligado; quando a planilha for corrigida, a próxima
  importação marca essa equipe como excluída.

## Atualizar pelo CSV do BD_Operações novo (`importar_csv.py`, `/t/base/registro-mestre/atualizar`; 15/10/2026)

Levi, 15/10/2026, com o `operacao_usinas_2026-10-15.csv`: "Esse é o novo BD_Operações, conseguimos atualizar os dados do
Nexus com esse CSV? daqui a duas semanas vamos ter acesso em tempo real a esses dados". O CSV tem 258 usinas, 73 colunas,
`;` e decimal com vírgula. A tela (admin, botão "Atualizar pelo CSV" no Registro mestre) recebe o arquivo, mostra a
prévia **por coluna** e aplica só as colunas marcadas. Desenho da prévia (Levi, 16/10, sobre a 1ª versão, uma tabela
larga com uma linha "Ver as mudanças" embaixo de cada coluna: "muito espaçado, confuso"; o mockup aprovado: "Ficou bem
melhor!"): uma linha por coluna com caixa de marcar, agrupada pela seção da ficha (`USINAS.secoes`), a contagem e as
marcas "resume"/"sensível" à direita; clicar abre o usina a usina na própria linha (hoje → no CSV; a pessoa casada pelo
nome contido aparece com o nome do CSV em cinza ao lado); o que não casou vira aviso no topo; "Fica como está" e as
colunas sem campo ficam recolhidos; o botão Aplicar fica preso ao rodapé e diz quantas colunas vai aplicar. **A mesma regra (`proposta` + `aplicar`) é a que a fonte em tempo real vai usar**: troca a
leitura do arquivo pelas linhas da fonte.

Diferente da importação do `.xlsx` (que monta a carga inteira e marca como excluído o que não vem), aqui nada é criado
nem excluído: grava **usina a usina pela ficha** (`Servico.salvar`, versão + auditoria), só o que mudou. Regras, com o
caso que criou cada uma (as três primeiras são decisões do Levi no mesmo dia):

- **Equipe = a do CSV** ("Trocar pela do CSV"), pelo nome sem maiúscula/acento; a que não existe é criada sem código nem
  região. Em 15/10: 56 usinas mudam (as equipes por usina, "MGLGPRT02", "Pedra do Sal 1"..., viram as agrupadas que já
  existiam sem usina, "Pedra do Sal 1 a 4"), 2 criadas (Barreiras, Máquinas 1 a 2). "0" = vazio, "N/A" = não tem.
- **Célula vazia não apaga** ("Manter o do Nexus"): em 15/10, 50 latitudes, 36 modelos de tracker, 30 datas...
- **Valor de lista novo entra na lista** ("Aplicar os novos"): os status AGUARDANDO LIBERAÇÃO e PRONTA PARA MOBILIZAR.
  Só acento/maiúscula/hífen/espaço não é valor novo ("Centro Oeste" = "Centro-Oeste"); uma grafia só para todas as usinas.
- **Arredondamento fica o do Nexus**: 7,049 no CSV × 7,0488 no Nexus (o CSV mostra 3 casas). O mesmo número não conta
  como arredondado; texto com o mesmo número ("23.1" × "23,1", Tensão de linha) não muda.
- **Campo automático** (receita mensal = preço por MWp × potência): o CSV com a mesma conta não congela o valor.
- **"CÓDIGO" no código** (a Matões 100) não troca: é o código que liga ao Fracttal.
- **Pessoa (Responsável O&M) pelo nome contido**: o CSV traz o nome completo ("Fulana Rodrigues Prado", "Ciclano
  Araújo Rocha"; nomes fictícios, o repositório é público) e o cadastro o curto ("Fulana Prado", "Ciclano Araújo").
  Casa pelo nome inteiro, pelo nome padrão ou pelo nome do cadastro contido no do CSV, na ordem, com o mesmo primeiro
  nome e ao menos dois nomes, quando **uma** ficha serve (duas = não adivinha). Em 15/10: 158 usinas mudam de
  responsável; pelo nome inteiro, 203 ficariam sem par (com a regra, 3). Quem não está no cadastro ganha ficha (abaixo:
  até 16/10 ficava o responsável antigo, e o Levi não quis "que siga com os dados antigos"). Cliente só casa pelo nome
  exato.
- **"O CSV resume"**: o valor do CSV contido no do Nexus, que diz mais do que unidade ("SUN2000-250KTL-H1 +
  SUN2000-330KTL-H1" → "SUN2000-250KTL-H1"; "250 kW / 275 kVA" → "250"; "575 Wp" → "575" NÃO é resumo), é marcado na
  prévia para a pessoa decidir a coluna. Em 15/10: 48 marcas (fabricante dos módulos 11, concessionária 10, modelo do
  inversor 9...).
- **"Supervisor de contrato" = o Gestor de contrato da ficha** (23/11/2026, Levi: "pode ligar, chama de Gestor de
  contrato"): a coluna do CSV liga ao `gestor_contrato` pelo nome contido, como o Responsável O&M, e quem não tem ficha
  ganha uma com o vínculo "Gestor de contrato" (`VINCULO_DA_REF`). Até então a coluna ficava de fora e o gestor seguia
  o da importação do .xlsx de 07/10: no CSV de 23/11, 188 de 258 usinas tinham outro supervisor de contrato, e dois
  supervisores de campo ainda apareciam como gestores. Célula vazia não apaga (6 usinas sem supervisor no CSV de 23/11).
- Link do mapa que não é endereço (11 usinas com coordenada em graus no lugar do link) fica de fora, listado.
- As 19 colunas sem campo no Nexus (Mobilizado?, Impeditivo, Próximo passo, Pessoas a contratar, os kits...) ficam de
  fora e a prévia as lista.
- **AS PESSOAS DA USINA SÃO AS DO CSV** (Levi, 16/10: "não quero que siga com os dados antigos, tem que aplicar no Nexus
  também! Entenda... a regra ainda não é o Nexus, temos que nos adaptar as informações que vem"). O Responsável O&M e
  o técnico, o eletricista e o mantenedor de CADA usina vão para a própria usina (não saem mais só da equipe da pessoa):
  os três saem da "Pessoas da equipe" DELA ("Nome (Cargo), Nome (Cargo · Desligado)"; só a vírgula separa: "Manuel ...
  da Silva e Silva" é um nome só); quem atende duas equipes aparece nas duas (eram 4 em 16/10, que a ficha de uma equipe
  só deixava de fora); o CSV que lista a equipe sem um dos três deixa a usina SEM ele (o marcador "-", que no banco vai
  vazio e não deixa o Nexus deduzir pela equipe), em vez de herdar o técnico fixado no BD antigo; célula vazia não mexe.
  Na prévia são as colunas "Técnico O&M (Pessoas da equipe)" e afins, na seção Equipe e contatos. **16/10, real:** o
  técnico mudou em 62 usinas (7 ganharam; 55 ficaram sem, porque o Nexus mostrava como técnico quem o CSV diz ser
  mantenedor ou eletricista, como um mantenedor de duas usinas da mesma equipe na BA): usinas com técnico 203 → 150.
- **Quem não tem ficha ganha uma** (Levi, 16/10: "procure esses 5 no fractall, faça a relação e adicione no Nexus, não
  podemos ficar sem informação! Se adapte"): o Responsável O&M como Supervisor de Campo (como a importação antiga), o
  resto como Colaborador de campo com o cargo ("Técnico de O&M" → Técnico O&M, "Eletricista", "Mantenedor"/"Man") e a
  equipe do CSV, Ativo, com o nome e o **e-mail da conta do Fracttal** quando ela existe (é o e-mail que liga a ficha
  ao Fracttal, o critério do login; o pessoal vem de `fracttal_pessoal.ler_pessoal()`, 1 hora; Fracttal fora = nasce sem
  e-mail). Desligado sem ficha não entra; nome que serve a duas fichas não liga nem cria (aviso). A conta do Fracttal
  acha a ficha de outro nome pelo e-mail. Da ficha que existe, completa só o VAZIO (cargo, status, e-mail) e a equipe
  quando o CSV dá uma só. Os valores de vínculo, cargo e status que a lista não tem entram com os valores novos.
  Em 16/10: duas pessoas com conta ativa e sem ficha nasceram; 29 fichas completadas (24
  mantenedores sem cargo e status, 5 e-mails conferidos nome a nome). Na prévia, o grupo "Colaboradores".
- **A pessoa casa também pelo NOME PADRÃO calculado** (`_indice_pessoas`): o furo de 16/10 era casar só pelo nome
  completo, e o CSV escrevia o nome com uma letra trocada ou com a partícula do sobrenome separada, onde a ficha a tem
  junta; o nome padrão da ficha (o primeiro e o último nome) está contido no nome do CSV. Duas dessas pessoas não têm
  conta no Fracttal (ficha certa, nada a relacionar).
  não têm conta no Fracttal (ficha certa, nada a relacionar).

**Onde grava:** no cadastro da máquina em que a tela abre (`NEXUS_ARMAZEM_LOCAL`: o do servidor em app.gridco.com.br; o do
PC em `C:\GridcoAuto\nexus\cadastro_ensaio.json`). Os dois e a cópia no banco (`cadastro_nexus`) são donos
separados: aplicar no servidor não muda o PC nem o banco (os "dois donos do ID": equipe criada num não existe no outro).
**A perda no de-para trava o "Publicar no banco" (10/11/2026; `banco.perdas_de_para`).** O caso: em 09/11/2026, 16:44, o
botão do SERVIDOR (para levar ao banco a ficha 138, criada no servidor) recalculou o de-para com as bases que o servidor
lera em 07/10, sem as abas do BD_Thopen e do BD_Performance, e trocou o do banco (o `sync` é `replace=true`): o de-para foi
de 1.090 para 876 linhas, 187 ligações a usinas sumiram (BD_Thopen aba 100, BD_Performance aba 57, Base UFV 4, Fracttal
42), e a geração do Nexus, que acha a usina SÓ por elas, foi remontada no dia seguinte às 08:42 com as 47.485 linhas sem
usina. O resto das "770 alteradas" era reenvio igual (pessoas, equipes) e 36 usinas editadas no servidor. Consertado em
10/11 com o OK do Levi: o de-para devolvido ao estado de antes pelo histórico de linha da API
(`GET /api/sheets/{id}/rows/{n}/history`; as outras abas como estavam) e a geração remontada. Agora o botão lê o de-para
do banco antes de publicar, com quatro regras (`banco.ligacoes_que_nao_li`, `banco.chaves_que_perderia` e a lista do
aceite, `banco.a_aceitar`: `banco.chaves_que_trocariam` mais `ligacoes.novas_que_cruzam_cliente`), juntas numa função
só, `banco.conferir_com_o_banco`, por onde passa TODO caminho que publica: o botão e a
`ferramentas/publicar_cadastro.py` (até 12/11/2026 a ferramenta enviava direto, e rodada no PC apagaria as ligações que
só o servidor conhece, como os projetos da FAMA e o plant_id; nela a recusa lista as linhas PERDERIA, TROCARIA e LIGARIA
A OUTRO CLIENTE, o `--ensaio` mostra o mesmo sem enviar, e o aceite é o `--aceitar-trocas MARCA`):
(1) **a ligação de chave que esta máquina NÃO leu volta ao banco como estava** (12/11/2026: o banco tinha ligações
publicadas pelo PC, de chaves que o servidor não lê, como a usina que só a árvore de ativos do PC traz, e a publicação do
servidor não saía de jeito nenhum, porque não há o que ligar na tela para uma chave que a máquina não tem; o que a máquina
não leu, ela não apaga; só volta a ligada, e só se a usina ainda está no cadastro; a chave que o banco liga a duas usinas
volta com as duas: até a revisão de 12/11 voltava só a 1ª linha); (2) **a chave que ela LEU e deixaria
sem usina não publica**: a tela diz quantas, de que sistema e QUAL chave com a usina do banco (até 12/11 só dizia
quantas), para ligar nas Ligações; (3) **a chave que TROCARIA de usina por regra automática não publica sem o aceite**
(12/11/2026, à noite: a trava só barrava a chave que ficava sem usina, e na primeira publicação do servidor depois do
conserto das mantidas a chave do Fracttal de um cliente saiu da usina dele para a usina de outro cliente na mesma
cidade; a usina certa não tinha código no cadastro, e o código do local no Fracttal casou pelo sufixo com o da outra; só
a conferência com a cópia de antes mostrou, e foi corrigido com uma decisão de ligar e nova publicação). Troca é: a chave
tinha usina no banco e a publicação a liga a um conjunto DIFERENTE de usinas (outra, uma a menos ou uma a mais: a 2ª
usina errada é o mesmo erro, somado). Não é troca a que alguém ligou à mão nesta máquina (o "manual" já é escolha). Conta
só a chave que esta máquina LEU, nas linhas que ela calculou, antes de juntar as mantidas: a tela e a rota usam a mesma
função sobre o mesmo conjunto (a revisão de 12/11 achou a rota contando depois das mantidas e recusando uma troca que a
tela não mostrava, sem saída). A recusa volta com `?trocas=1`, e a seção lista cada chave com a usina do banco e a nova
(`telas_ligacoes._trocas_da_tela`; a lista lê o de-para do banco, por isso só abre com esse parâmetro): **Manter a do
banco** grava a decisão de ligar à usina do banco (só quando o banco liga a chave a UMA usina que ainda está no
cadastro, e não para a chave do BD_Operações, que é o ID do BD da ficha: `banco.COMO_ID_BD`, corrige-se no Registro
mestre), e **Publicar com estas ligações** manda a marca da lista (`banco.assinatura_das_trocas`), que só vale se o
conjunto calculado no clique for o mostrado. O pedido de outro site não publica (`auth.origem.de_outro_site`: a marca não
é segredo). A leitura do banco que falha também não publica. A publicação diz quantas ligações ficaram como estavam e
quantas chaves trocaram com o aceite.
**(4) A ligação NOVA que cruza cliente entra na mesma lista do aceite** (13/11/2026, `ligacoes.novas_que_cruzam_cliente`;
a lista inteira é a `banco.a_aceitar`). A trava da troca só olha a chave que o banco já ligava; o mesmo erro numa chave
nova (o local que acabou de entrar no Fracttal, com o sufixo do código igual ao da usina de outro cliente) passava
solto. Entra a chave que o banco ainda não liga e que uma regra automática ligaria a usina de cliente que não é o que a
chave diz: o cliente da chave é o campo do item ou, SÓ no Fracttal, o começo do nome (`_nome_e_cliente`; noutra base o
nome com " - " não começa pelo cliente, como o skid de uma usina no supervisório, e a revisão de 13/11 o achou entrando
na lista), e vale para ele o cliente do cadastro que as sugestões aceitam (`_clientes_da_chave`: o nome exato, ou o
começo do nome se for um só). Na lista a linha vem com o "No banco" vazio, "a chave diz <cliente>" e o **Não ligar** (a
decisão de desligar: a chave fica sem usina, nos buracos, para alguém ligar à certa; só quando a publicação a liga a UMA
usina). Não entra a ligada à mão nem a chave que não diz cliente.
Medido nos dados do PC antes de fazer: entre todas as ligações automáticas, duas cruzavam cliente, as duas antigas e
pelo cliente escrito errado na fonte (uma letra a menos), e a lista do aceite contra o banco deu zero. A chave nova com
o cliente escrito errado, ou com o nome do local fora do padrão do Fracttal, aparece uma vez na lista: quem publica
confere e aceita.
**Ainda aberto:** a chave que não diz cliente não é conferida, mesmo quando o prefixo do código diria (o local do
Fracttal sem Classificação 1, só com o código); e a chave ligada a duas usinas em que só uma é de outro cliente não tem
o "Não ligar" (sai pelo aceite da lista).
Para provar: `tests/test_cadastro_ligacoes.py` (os testes da troca e da ligação nova; cada regra quebrada de propósito
derruba um).
**As telas de campo leem o BANCO** (`campo/visao.py`, chamados, Acessos → Pessoas e setores: `cadastro_nexus`), não o arquivo:
para o responsável novo chegar nelas, aplique no PC e publique (`ferramentas/publicar_cadastro.py --bases-guardadas`,
com `--ensaio` e a comparação com o banco antes). Foi o caminho de 16/10/2026 (Levi: "mude logo pois precisamos da
informação de responsáveis, técnicos, usinas"): o banco era igual ao PC (0 diferenças, publicado do PC em 12/10); depois
do CSV, 2 inseridas, 320 atualizadas (251 usinas, 66 pessoas cujo supervisor calculado segue o responsável novo, 2
de-para), 0 apagadas; conferido decifrando o sensível das 258. **Atualize os dois donos antes de publicar de qualquer
um:** o "Publicar no banco" do servidor (Governança de dados) publica o arquivo DELE, e com o cadastro antigo lá o banco
voltaria atrás. O CSV não traz técnico: o Técnico O&M sai da equipe de cada pessoa (Colaboradores); em 16/10, 55
usinas sem técnico, 32 delas com "Pessoas da equipe" no CSV (coluna sem campo no Nexus).

**Tempo:** cada usina é uma gravação do arquivo inteiro: 251 usinas levaram 32 s no PC (a prévia, 0,2 s). A tela avisa
e o botão trava depois do primeiro clique (a prévia vale uma vez; o segundo pedido diria "venceu" enquanto o primeiro
grava). A prévia vive 30 min na memória do processo; o resultado volta por 303.

**Prova:** `tests/test_cadastro_atualizar_csv_15_10.py` (cada regra, a tela, só admin, pedido de outro site, só as
colunas marcadas, quem salvou a ficha depois da prévia ganha, a segunda prévia vazia). Com o arquivo real, numa CÓPIA
do cadastro do PC (15/10): 258/258 casadas, 251 mudam em 22 colunas, aplicar 251 com 0 erro e 0 conflito, e a prévia
de novo dá 0; pela tela (cópia), 20 de 22 colunas → 248 usinas.

## Atualizar pela intranet (`intranet.py`, `/t/base/registro-mestre/atualizar/intranet`; 14/12/2026)

**Para que serve.** O Levi exportava o CSV do Registro mestre à mão. Em 23/11/2026 a intranet (e-mail
"Estruturação da base de dados da Operação") liberou a leitura direta: a base da Operação mora em 21 listas do SharePoint
e o app do login Microsoft do Nexus ("Nexus Grid Co.") ganhou leitura, lista a lista, sem escrita. Levi, 14/12: "pode
construir, com prévia e clique". A tela Atualizar tem agora a intranet na frente e o CSV como reserva; as duas dão na
MESMA prévia e no MESMO Aplicar (`importar_csv.proposta(..., fonte=intranet.FONTE)`): nada é aplicado sozinho. Desde
15/12/2026 a comparação também roda sozinha toda manhã e o Aplicar publica a cópia do banco (seção seguinte).

**De onde vem o dado.** `GET /sites/{site}/lists/{lista}/items` do Graph, só com as colunas de `intranet.LISTAS` (12 das
21 listas: Usinas, Clientes, Equipes, Equipe_Membros, Colaboradores, Modelos_Equipamento, Fabricantes, Municipios,
Concessionarias, SPEs, Usina_UnidadesConsumidoras, Usina_Transformadores). `intranet.linhas()` remonta uma linha por
usina com os MESMOS nomes de coluna do CSV, resolvendo as ligações (`<Coluna>LookupId`).

**O que precisa estar no servidor.**
- A credencial é a do login Microsoft (`NEXUS_MS_TENANT_ID`, `NEXUS_MS_CLIENT_ID`, `NEXUS_MS_CLIENT_SECRET`, no `.env` do
  servidor): é o app que recebeu a leitura. O PC não tem; lá a tela diz o que falta e os botões ficam desligados.
- O `ids.json` do pacote (o site e o id de cada lista) é colado em Base → Chaves das fontes, aba Nexus (`NEXUS_INTRANET_IDS`,
  conferido antes de gravar por `intranet.conferir_ids`). Não é segredo, mas o repositório é público: identificador do
  SharePoint não entra no código, em teste nem em doc.

**Regras.**
- **Só as colunas de que o Nexus precisa.** A lista das pessoas vem pelo SharePoint com CPF, contatos e endereço; o pedido
  da intranet foi "use só o que precisar". `Colaboradores` pede Título, Cargo e Situação, NUNCA a lista inteira
  (`SO_AS_COLUNAS`), e `_item` joga fora o que o Graph mandar a mais. Coluna nova se acrescenta em `LISTAS`, com o motivo.
- **Três formas de pedido** (`_MODOS`): só as colunas com `$select=id`, só as colunas, todas as colunas. O Graph que
  recusa uma (400) recebe a seguinte, e a aceita fica lembrada por lista. Motivo: sem a credencial no PC, a forma exata
  que o tenant aceita só se prova no servidor. A das pessoas para na segunda.
- **Tudo ou nada.** Faltou uma lista, ou veio vazia uma que não pode (`NAO_PODE_VIR_VAZIA`), a leitura inteira é recusada:
  metade lida viraria "a intranet não tem", e a regra do CSV tiraria gente da usina.
- **Ligação que não resolve não vira vazio de mentira.** Se um membro ativo da equipe aponta para uma pessoa que não veio,
  a coluna "Pessoas da equipe" daquela usina sai VAZIA (vazio não mexe em nada), em vez de sair com um a menos.
- **O token só vai ao Graph**: `_pedir` recusa qualquer endereço fora de `graph.microsoft.com/v1.0` (a "página seguinte"
  vem na resposta) e não segue redirecionamento. O erro que vai à tela não leva endereço, token nem e-mail.
- 429/503/504 esperam o que o Graph pedir (até 8 s) e repetem; os 5.571 municípios ficam 24 h em memória.
- A auditoria grava "atualizou pela intranet" (a do CSV segue "atualizou pelo CSV").

**O que a intranet traz e o CSV exportado à mão deixou de trazer** (medido em 14/12 com o CSV de 23/11 e o de 11/12):
Tipo transformador, Tensão de linha, Transformador auxiliar, Nº transformadores, Nome SPE, Instalação, Conta contrato e
CNPJ (sumiram do CSV em novembro) e, no de 11/12, também CNPJ de faturamento, Prazo, Receita mensal e Receita contratual.
Como vazio não apaga, esses campos estavam parados no Nexus com o valor antigo.

**Ruído esperado na 1ª prévia** (normalização, uma vez só; dá para desmarcar a coluna): a tensão perde a unidade
("13,8 kV" vira "13,8"), o transformador auxiliar muda de formato ("15kVA" vira "1 × 15 kVA") e a coordenada ganha as
casas decimais que a lista tem a mais.

**Como provar.** `tests/test_cadastro_intranet_14_12.py` (12: as linhas, os conversores, só as colunas, as páginas, a
forma recusada, tudo ou nada, o token só no Graph, o `ids.json`, a tela, só admin, pedido de outro site, sem credencial
não vai à rede), com dado inventado e o Graph dublado. Com o pacote real de 23/11, numa CÓPIA do cadastro do PC (14/12):
259 linhas; 46 das 47 colunas em comum idênticas ao CSV do mesmo dia (a 47ª, as pessoas, difere só na ordem em 5 usinas);
as duas prévias concordam em 474 mudanças, 0 só no CSV, 243 só na intranet (as colunas que o CSV perdeu); aplicar tudo na
cópia: 258 usinas, 0 erro, 0 conflito, e a prévia seguinte dá 0. **O que só o servidor prova** é a resposta real do
Graph: Base → Registro mestre → Atualizar → "Testar a leitura" mostra, lista a lista, as linhas e a forma aceita.

## A análise diária da intranet e a cópia do banco junto com o Aplicar (`intranet_diaria.py`, `publicacao.py`; 15/12/2026)

**O caso.** Levi, 15/12/2026, depois de aplicar a 1ª atualização pela intranet (153 usinas): "Ué, mas esse botão que eu
apertei de aplicar a atualização do registro não foi? [...] tem que dar para subir direto no registro mestre hoje. E
outra, todo dia ao entrar no Nexus de manhã, tem que ter rodado essa análise do intranet para eu analisar e ver se aprova
ou não. Aí aparece só para mim, mas tem que ter diariamente". Duas faltas: o Aplicar gravava o Registro mestre e a cópia
do banco (`cadastro_nexus`, a que as outras telas leem) seguia a de 08/12, esperando o "Publicar no banco" de outra tela;
e a comparação com a intranet só rodava no clique.

**A cópia do banco sai junto (`publicacao.py`).** Depois de todo Aplicar (CSV ou intranet), a tela dispara, por trás, a
MESMA publicação do botão das Ligações: a conta saiu da rota para `telas_ligacoes.publicar_no_banco(srv, cfg, aceite)`,
que os dois chamam. As quatro regras valem iguais, e o que só a pessoa decide continua dela: a publicação que perderia
uma ligação do de-para, ou que trocaria uma chave de usina (o aceite), NÃO sai sozinha. O resultado fica em
`cadastro_publicacao.json` (pasta de dados): a tela da atualização diz "Publicado no banco em ..." (relê sozinha enquanto
publica) ou "A cópia do banco não foi publicada" com o porquê e o atalho das Ligações, e o administrador recebe o aviso
no sino por até 7 dias, até uma publicação sair (a do botão também limpa). A que ficou "andando" há mais de 10 min é a
que o reinício do Nexus cortou, e avisa. Só onde há o `GRIDCO_SQL_TOKEN` (o servidor); não lê as bases sozinha;
`NEXUS_CADASTRO_PUBLICAR_AO_APLICAR=0` desliga.

**A análise de toda manhã (`intranet_diaria.py`).**
- O laço (`ligar`, chamado pelo `servir.py`) acorda de 10 em 10 min e, das **06:00 de Brasília** em diante, roda UMA vez
  por dia a mesma conta do "Ver o que muda" (`intranet.ler` + `importar_csv.proposta`). O "já rodou hoje" mora em
  `intranet_diaria.json` (o Nexus reinicia a cada deploy). A leitura que falha tenta de novo a cada volta, até 6; só então
  o administrador é avisado de que a análise não rodou.
- Guarda o resumo em claro (só contagens e nomes de coluna) e, ao lado, a prévia inteira **cifrada** com a chave do
  cadastro (`intranet_diaria_previa.txt`; ela leva CNPJ, coordenada e ficha de pessoa). O sino lê só o resumo.
- **Só para o administrador:** o item do sino (`casca._sino_admin`) diz quantas usinas mudam, as colunas e a hora, e abre
  `/t/base/registro-mestre/atualizar/hoje`, a prévia guardada (sem ler a intranet de novo). Sem nada a aprovar, não há
  aviso. A prévia guardada não abre se alguma ficha dela foi salva depois da análise (a tela manda comparar de novo).
- **Aprovar** é o Aplicar de sempre. **Não aprovar** (o botão da prévia; e a coluna que fica DESMARCADA num Aplicar da
  intranet) guarda cada diferença em `intranet_recusadas.json`, por usina (ou pessoa) e coluna, com a marca (HMAC com a
  chave do cadastro) do valor da intranet: o valor não fica escrito. A diferença recusada deixa de ser proposta e de
  avisar ENQUANTO a intranet não mudar aquele valor (`proposta(..., recusa=...)`; aparece em "Fica como está" como "Não
  aprovada por você"), e não cria valor de lista nem equipe. "Voltar a propor" esquece as recusas. O caso que pediu a
  regra: a intranet tem a Potência real da UFV-046 (Linhares 1 da Thopen) com o valor da Linhares 1 da Axis; sem a
  memória, o sino acenderia toda manhã pela mesma linha.
- **Usina nova na intranet** não é criada pela atualização, mas avisa uma vez: conta no sino até a prévia ser vista
  (aplicada, não aprovada, ou aberta quando não há mais nada a decidir) e só volta quando aparecer outra.
- `NEXUS_INTRANET_DIARIA=0` desliga; sem a credencial ou o `ids.json` (`intranet.falta`) o laço não liga. A prévia do CSV
  não tem o Não aprovar (o arquivo não roda todo dia).

**Como provar.** `tests/test_cadastro_intranet_diaria_15_12.py` (17: o Aplicar publica e o banco recebe o valor aplicado;
a publicação barrada não sai, a tela e o sino dizem e o botão limpa; sem token ou com a chave desligada nada sai; a
publicação cortada pelo reinício; uma vez por dia das 06:00; resumo em claro e prévia cifrada, sem valor sensível no
disco; o aviso só do administrador, a prévia pronta e o Aplicar; o Não aprovar até a intranet mudar o valor; a coluna
desmarcada; a usina nova avisa uma vez; a leitura que falha; a ficha que mudou depois; a recusa sem rastro em lista e
equipe; a ficha nova recusada que uma usina ainda aponta; o CSV sem o Não aprovar; o laço só no `servir.py`; a
falha inesperada só com o tipo na tela). Com o pacote real de 23/11 numa CÓPIA do cadastro do PC e o
banco de mentira (15/12): análise 0,4 s sem a rede, prévia cifrada de 215 KB, 0 de 517 valores sensíveis no disco, a
guardada igual à calculada na hora, abrir "Ver e aprovar" 0,04 s; aplicar 31 de 32 colunas (258 usinas, 47 s), 1
publicação enviada, a coluna de fora como não aprovada; no dia seguinte 0 a mudar e nenhum aviso. **O que só o servidor
prova:** a análise das 06:00 com o Graph de verdade e a publicação com as regras contra o banco real.

## Estrutura de O&M de 10/2026: regiões de campo (`esquema.REGIOES_CAMPO`, `estrutura_campo.py`)

Levi, 08/10/2026, sobre a "Nova Estrutura O&M Equipe": "pode adaptar, deixa as vagas preparadas". Gerência de O&M →
Coordenação de Campo → **Supervisor de Campo** (1 por região de campo: lidera a equipe da região, **aprova e fecha as
OS**) → equipes volantes (E-01 a E-40). Em paralelo, o **Supervisor PM** = o Gestor de contrato (cliente, contrato,
SLA), por usina. O "Supervisor" de antes virou essas duas figuras; quem tem esse vínculo no cadastro é, na prática,
Gestor de contrato.
- **Região de campo** (a tela Base → Regiões de campo SAIU em 13/11/2026, Levi: "Exclua a parte de região de campos. Não
  vamos mais usar.": `/t/base/regioes-campo`, a ficha e a nova levam às Equipes, e a lista das Equipes não filtra
  mais pela região; o dado fica no cadastro e a ficha da equipe e a da usina ainda o mostram): nome, base, Supervisor de Campo e
  Coordenador de Campo (pessoas do cadastro). **Vazio é vaga** (`Campo.vazio`): a tela escreve "Vaga" no azul
  tracejado (`.cad-vaga`), nunca como erro nem pendência. A ficha lista as equipes da região; a lista diz quantas
  equipes com usina em operação ainda estão sem região.
- **Equipe**: `codigo` (E-xx, único) e `regiao_campo` (ref). A ficha da equipe diz a região e o Supervisor de Campo;
  a da usina, a região (pela equipe). Filtro de região na lista de Equipes.
- **Vínculos**: "Supervisor de Campo" e "Coordenador de Campo" entraram; "Gestor de contrato" aparece como "Gestor de
  contrato (Supervisor PM)" e "Supervisor" como "Supervisor (legado)" (`esquema.ROTULOS_LISTA`): o valor GRAVADO não
  mudou, para não quebrar ficha, banco e telas. **"COS"** entrou em 09/10/2026: é o campo da relação de quem é do COS
  (Levi: a PT pode ser aprovada por "pessoa do COS ... precisamos ter um campo onde fazemos essa relação"); a pessoa
  com esse vínculo (Pessoas > Colaborador, publicada no banco) pode dar o De acordo nas PT. Em 09/10 o cadastro não
  tinha ninguém do COS (só os colaboradores de campo e os supervisores legados).
- **Carga única** (`python ferramentas/importar_estrutura_campo.py <csv>`; ensaio por padrão, `--aplicar` grava no
  armazém LOCAL com cópia em `backups\<arquivo>_<data>_antes_estrutura_campo.json` e confere). O CSV
  (`C:\GridcoAuto\nexus\estrutura_campo_2026-10.csv`, fora do git) tem região, base, código e equipe. A equipe casa
  pelo nome exato; sem ele, sem acento/caixa/espaço, e só se for UMA viva; o resto vai para "fora" com o motivo. A
  região que já existe é reaproveitada (rodar de novo não muda nada) e a pessoa nunca vem do CSV. **Aplicada em 08/10
  no PC:** 8 regiões (todas com as duas vagas abertas), 34 das 39 equipes casadas pelo nome exato; fora (nenhuma
  equipe com o nome no cadastro nem no BD_Operações de 08/10: são equipes a criar): E-08 DF Oeste 01, E-16 MT Sul 02,
  E-10 ES Leste 01, E-31 SP Norte 01, E-25 PR Oeste 03. Usinas em operação por região: Norte-01 7, Nordeste 01 11,
  Nordeste 02 16, Centro Oeste 01 8, Sudeste 01 7, Sudeste 03 3, Sudeste 02 13, Sul 01 15; 97 sem região (equipes de
  fora da estrutura: as de uma usina só e as que não estão no CSV). Conferido no JSON cru: usinas, pessoas e clientes
  idênticos byte a byte; 34 equipes mudaram só em código, região e versão; +2 valores na lista de vínculos. O nome
  "Norte-01" veio com hífen no CSV (as outras com espaço): corrige-se na ficha.
- **Cuidado com um Nexus que subiu antes deste código** (o 5070 local de 08/10): ele não conhece os campos novos da
  equipe; salvar uma equipe ou importar o BD por ele regrava a equipe SEM o código e a região. Reinicie-o com este
  código antes de editar equipe pela tela.
- **A carga foi só no armazém do PC.** O servidor tem o próprio `dados/cadastro_ensaio.json` (os dois donos do
  cadastro: o passo 1 adiado, `nexus/dados/CLAUDE.md`): lá a tela Regiões de campo fica vazia, e uma publicação feita
  de lá (troca integral) mandaria a aba `regioes_campo` vazia e as equipes sem região, apagando a estrutura do banco.
  Publique só do PC, ou rode a mesma carga no servidor antes.
- **Falta:** criar as 5 equipes de fora (com código e região); pôr o Supervisor de Campo e o Coordenador quando
  existirem (a ficha da pessoa com vínculo "Supervisor de Campo"/"Coordenador de Campo" e o e-mail do Fracttal, que é
  como o login acha a pessoa); publicar; o histórico (SCD2) da região da equipe e do supervisor da região ainda não
  existe (o `historico.py` guarda só pessoa e usina).

## Pessoas e setores, a antiga Integração Fracttal (`fracttal_pessoal.py`, `telas_fracttal.py`; 12/10/2026)

**Base → Acessos → Acessos do cliente** (`/t/base/acessos-clientes`, na Base desde 12/11/2026; Levi: "Joga o acesso
cliente lá para bases"; desde 13/11/2026 é uma aba de Acessos, fora do menu: "Vai virar uma abinha chamada acessos do
cliente") são as contas por pessoa dos clientes no Dashboard Thopen. A aba mostra os números com a cor da situação, a
pessoa numa linha só (o nome e logo depois o usuário) e a Nova conta em duas colunas: o nome, o usuário e o papel à
esquerda; à direita, as carteiras DA THOPEN, que só aparecem no papel Cliente (Levi: "Só no caso de cliente da Thopen,
tá? Porque a gente vai ter mais de um cliente"). As abas de Acessos moram em `templates/acessos/_abas.html`. Veio
da torre Contratos e clientes, que saiu do menu; a view é `nexus/torres/base/acessos_clientes_tela.py` e as regras estão
em `nexus/contratos/CLAUDE.md` (leia lá antes de mexer). Não confundir com o Acessos, que é o que cada setor do Nexus vê.

**Mora em Base → Acessos, aba Pessoas e setores** (`/t/base/acessos?aba=pessoas`, desde 25/10/2026; Levi: "gostaria que
não tivesse uma tela só para integração fractall e sim fosse para acessos"). O `/t/base/fracttal` leva à aba, com os
filtros; a aba de telas e administradores não lê o Fracttal. **A busca e os filtros são da própria página** (Levi, no
mesmo dia: "cada pesquisa faz um carregamento novo na tabela que já está carregada"): todas as linhas vêm, cada uma com o
que cada filtro olha (`data-f-*`, `static/filtro-local.js`), e as de fora do filtro do endereço chegam escondidas; o
setor gravado na linha muda o filtro dela na hora (`static/acessos-pessoas.js`). **O campo Setor de cada linha vem só
com o setor dela** e a lista inteira entra ao tocar nele (o `<template id="fr-opcoes">`): com a lista em cada linha a
página passava de 300 KB (medido com 180 pessoas: 319 KB). **O Fracttal ligado às fichas fica guardado 2 min**
(`telas_fracttal._dados`, `RELACAO_S`): vencido, a cópia na hora e a releitura por trás, uma por vez (a 1ª abertura
fria levava ~2,4 s no PC); o "Ler o Fracttal de novo" lê na hora; leitura ruim não fica guardada. **A aba dos
administradores do App usa a mesma cópia, sem nunca ler o Fracttal na hora** (`telas_fracttal.copia_sem_esperar`, 2ª
revisão de 05/11/2026: a cópia como está e, vencida ou sem cópia, a releitura por trás; a leitura que falha fica anotada até a próxima boa, para aquela aba dizer "ainda está chegando" só quando não falhou; as pessoas daqui viram escolha de
administrador do App pela ligação de hoje de cada usuário; regras em `nexus/casca/CLAUDE.md`, seção Acessos). Prova:
`tests/test_base_acessos_pessoas_25_10.py` e `tests/test_base_fracttal.py`.


Levi: "Temos a relação do time de campo, precisamos da relação do pessoal do fractall e também posteriormente vamos
precisar relacionar os setores, mas não tenho uma base em mãos agora para setores". O cadastro de pessoas é a "Relação
Geral Colaboradores" (o time de campo: 124 colaboradores de campo e 10 supervisores em 12/10); o Fracttal tem o pessoal
inteiro. A tela põe as 150 pessoas do Fracttal (o `personnel`, 2 pedidos de 100, guardados por 1 hora; "Ler o Fracttal
de novo" força) ao lado das fichas, pelo **critério do login** (`visao.pessoa_do_login`): o e-mail da ficha ou, sem ele,
o nome de UMA ficha (completo, primeiro e último, ou o do e-mail); nome de duas fichas não liga, e a mesma ficha para
duas contas fica marcada. Mostra também as fichas sem conta no Fracttal (as ativas; "ver todas" inclui desligado e sem
status). **Medido em 12/10:** 150 no Fracttal (90 administradores, 54 de leitura, 6 sem acesso), 62 com ficha, 88 sem
ficha, 72 fichas sem conta (19 ativas). 1ª visita 2,5 s; depois, 0,02 s. **Origem** pelo domínio do e-mail
(`DOMINIOS_GRID`: gridco.com.br e gridco.com): das 88 sem ficha, 45 são da Grid Co. (o escritório: PCM, COS, engenharia,
gestão; a falta de verdade) e 43 externas (clientes com acesso de leitura, pelo domínio da empresa deles, e
e-mails pessoais); filtro Origem e a etiqueta "externo" na linha.
- **Setor** (`setores.py`; Levi, 12/10: "Como faço para definir um setor???? tem que dar possibilidade"): o Fracttal
  não diz o setor de ninguém (grupo 1, grupo 2 e campos próprios vazios nas 150) e não há base, então a lista nasce na
  tela. Botão **Setores** (ao lado da contagem): criar, renomear, excluir (o ID do excluído não
  volta). **Excluir deixa SEM SETOR quem estava nele** (09/11/2026, Levi: "não estou conseguindo excluir o setor"; até
  ali só setor vazio saía e 7 dos 8 tinham gente; a conta do banco leva até quem saiu do Fracttal, que a tela não mostra):
  cada pessoa ganha a decisão sem setor com `origem = excluir`, e o botão pergunta antes dizendo quantas ficam sem setor.
  A faixa de números do alto da aba (No Fracttal, Com ficha, Sem ficha, Fichas sem conta) saiu no mesmo dia ("pode
  tirar esse KPI"). Na linha, a caixa Setor grava na hora, sem recarregar (fetch; o resultado no aviso do canto e na borda da
  caixa: texto na linha mudava a largura da coluna); marcar várias abre a barra "Pôr no setor" embaixo. Filtro Setor (com
  "Sem setor") e a busca acham pelo nome do setor. Grava no livro **`nexus_setores`** (`dim_setor` + `fato_decisao_setor`,
  só acrescenta, vale a última decisão de cada pessoa; regras em `nexus/dados/CLAUDE.md`, "Setor do pessoal"): a pessoa
  pelo `fracttal_id` (id_personnel), a ficha (`pessoa_id`, `pessoa_ligada_por`) e o código do e-mail, **nunca nome nem
  e-mail**. Antes de gravar, relê o livro do banco; leitura que falha não grava (gravaria por cima). POST só da própria
  página (`_de_outro_site`) e só administrador. Sem `GRIDCO_SQL_TOKEN` ou com o banco fora, a tela avisa e a caixa
  fica só para ver. O livro nasce com o 1º setor criado (registrado no catálogo antes).
- **O código conhece alguns setores pelo `setor_id`** (`setor_ids.py`, 04/11/2026; Levi: "logo mais vou fazer
  alterações, não podemos ficar dependente de texto"): Engenharia 1, Performance 2, Zeladoria 3, Segurança 4, COS 5,
  Supervisão Campo 6, Chamados 7, PCM 9 e Responsável UFV 10 (as telas que são de cada um e quem age em cada área).
  **Renomear é seguro**: nada muda de quem vê nem de quem age. **Excluir e criar de novo NÃO é a mesma coisa**: o
  setor novo ganha outro ID, e o código não o reconhece até o ID entrar no `setor_ids.py` (por commit).
- **Desenho (12/10, Levi):** sem o título "Pessoal do Fracttal" ("não serve de nada"; os filtros saíram do cartão, como
  na lista de Colaboradores), sem a coluna Código e o "Como liga" virou a dica do (!) ao lado de "Ler o Fracttal de
  novo" (passar o mouse ou focar; Esc fecha). O código de cada pessoa (o `code` do Fracttal) segue guardado À PARTE no
  resultado do `ler_pessoal` (`codigos`, {id: código}), fora da linha da tela: é por ele que as OSs em verificação do
  Painel do responsável sabem quem do COS criou a OS (`code_create_by`; 29/10/2026, ver `nexus/torres/campo/CLAUDE.md`).
- **Só administrador** (nome e e-mail de todo o pessoal ficam na tela e na memória, nunca no banco). Prova:
  `tests/test_base_fracttal.py` (a ligação, o setor no banco falso, as recusas, a tela e o catálogo). Conferido em
  12/10 numa cópia com o banco e o Fracttal reais e o livro dos setores num arquivo local (6 setores, 1 pela linha,
  4 pela barra, filtro, celular).
- **A paginação do `personnel` mora em `ler_paginas`** (31/10/2026): o `ler_pessoal` desta tela e o catálogo de pessoas do
  OS Creator (`nexus/torres/oscreator/os_creator/catalogos.py`, etapa 4 do canto central, com o `catalogos_leitor.py`, que lê as
  pessoas pelo REST da
  empresa às 05h, 11h, 17h e 23h no servidor) leem o pessoal pelo mesmo caminho. O catálogo só aceita a leitura se ela
  trouxer os campos que as telas do OS Creator usam (o `active` e o `id_account`, que esta tela nunca viu no REST, entre
  eles; README do OS Creator, "Os catálogos pequenos num lugar só").

### Quem não está no Fracttal (`pessoas_fora.py`; 17/11/2026)

Levi: "Na parte de base > acessos > pessoas e setores tem que ter a opção de inserir uma pessoa que não está no
fracttal". Para quê: o setor de quem entra no Nexus é o daqui, e a lista era só o pessoal do Fracttal. Quem entra pela
conta Microsoft da Grid sem ter conta no Fracttal (escritório que não usa o Fracttal, quem acabou de chegar) ficava "Sem
setor, fale com o responsável", sem como ganhar um.
- **Na tela:** "Incluir pessoa" ao lado de Setores (o mesmo painel dele): nome, e-mail da Grid e setor (opcional). A
  pessoa entra na MESMA lista, com a etiqueta "fora do Fracttal", "sem conta" na coluna Acesso (o filtro Acesso no
  Fracttal ganha "Fora do Fracttal"), ligada às fichas pelo mesmo critério do login, e o setor muda pela linha como o das
  outras. "Tirar da lista" (embaixo do nome, com a pergunta antes) a tira e a deixa SEM SETOR: fora da lista, ela não abre
  tela de setor nenhum. A contagem diz quantos estão fora do Fracttal.
- **Recusa:** e-mail que não é da Grid (gridco.com.br; é com a conta Microsoft da Grid que a pessoa entra, quem é de fora
  não teria como entrar), e-mail que já está no Fracttal (a pessoa já está na lista), a mesma pessoa duas vezes (pelo
  código do e-mail), nome com menos de 3 letras; sem a `GRIDCO_SQL_TOKEN`, a `NEXUS_PESSOA_HMAC` ou a
  `NEXUS_CHAVE_CADASTRO` a tela avisa e nada grava. Só administrador, POST só da própria página.
- **O e-mail que depois aparece no Fracttal:** as duas linhas ficam, e a de fora ganha "agora no Fracttal" (tire-a e use
  a do Fracttal).
- **O dado:** livro `nexus_pessoas_fora_fracttal` · `dim_pessoa_fora_fracttal` (registrado no catálogo antes da 1ª
  gravação): 1 linha = 1 pessoa, o estado de agora, trocado inteiro sob a trava (relido antes, conferido depois); tirar
  marca `ativa = não` e o id não volta. Nome e e-mail só cifrados (Cofre, contexto `banco/pessoas_fora/<id>`); a pessoa
  pelo `pessoa_hmac`. **O id começa em 900.000.001** (o Fracttal ia de 1.352.379 a 2.072.681 em 17/11/2026), e é ele que
  vai no `fracttal_id` do `fato_decisao_setor`: por isso o setor, o portão por setor (que acha a pessoa do login pelo
  código do e-mail), o "excluir setor" e a aba dos administradores do App valem para ela sem mudar nada lá
  (`pessoas_fora.e_de_fora` diz se um id é da faixa). A cópia do livro dura 1 minuto, e a gravação a deixa em dia.
Prova: `tests/test_base_pessoas_fora_fracttal_17_11.py` (o login acha o setor dela; nada em claro no banco; as recusas;
tirar deixa sem setor) e a bancada local com o banco e o Fracttal falsos (incluir pela tela, o setor na linha).

### A coluna Nexus Field (13/11/2026)

Levi, pela sessão Nexus Field: "conseguimos saber que já instalou o nexus field e logou sem eu ter que ficar
cadastrando?" ("Pede"). O caso: um técnico do piloto da localização ficou numa versão antiga e só se soube perguntando.
- **A fonte é o App de Campo** (a v354, o contrato que a sessão do App mandou): a tabela dos aparelhos que a casca
  registra a cada abertura com login (a `pushaparelhos`, para os avisos), publicada de hora em hora aos :25, troca
  integral, no livro `aparelhos_nexus_field_app_campo · Aparelhos` (catálogo: o fato `aparelho_field`, registrado antes
  da 1ª publicação). Colunas pelo NOME: Pessoa (HMAC), Aparelho, Versão do Nexus Field, Instalado em, Último acesso. Sem
  e-mail: a tela casa a linha pelo código do e-mail dela (`ligacao_campo.codigo_da_pessoa`, NEXUS_PESSOA_HMAC). O Nexus
  não lê nada do Azure: é o App que publica no banco (a regra "Nexus sem Azure").
- **Por pessoa vale o celular do último acesso** (a versão, quando e o modelo; "N celulares" e os outros no título).
  **Versão antiga** = abaixo da mais nova que algum celular tem (`field_aparelhos.resumo`; nenhum número fixo no código:
  quando o 1º celular abrir com a versão nova, quem ficou na de antes vira antiga), em alerta.
- **A versão chega como o agente da casca** (o 1º livro, 13/11/2026 11:25, 4 linhas): `NexusField/1.2.4`, e o celular
  de teste com `NexusField/1.2.0-rc.1`. A conta lia só `1.2.4`/`v1.2.4`, e com o livro de verdade a versão atual ficava
  vazia e ninguém virava "versão antiga". Agora `field_aparelhos.versao` tira o nome antes da barra e põe a prévia
  (`-rc.1`) abaixo da mesma versão sem ela; a tela mostra `rotulo` (`1.2.4`, `1.2.0-rc.1`). Conferido no livro real: a
  atual é 1.2.4 e o celular da rc.1 aparece como antiga. **O "Aparelho" vem só como `android`** (a casca não manda o
  modelo): a coluna mostra isso até o App mandar o modelo.
- **Filtro "Nexus Field"** na própria página (Instalou, Versão antiga, Não instalou; `data-f-field`) e no endereço
  (`field=`). Quem não aparece não abriu o Nexus Field com login: o App pelo navegador e o celular sem os serviços do
  Google (sem FCM) não se registram. O livro que ainda não existe (o App não publicou) vira aviso, e todos ficam "não
  instalou".
Prova: `tests/test_base_acessos_nexus_field.py`.

## E-mails automáticos (24/11/2026; `/t/base/emails-automaticos`, `torres/base/emails_tela.py`, `campo/emails_app.py`, `campo/emails_controle.py`)

Levi, pela sessão do App: "Gostaria de poder controlar esses e-mails automáticos ou ter pelo menos um controle! E gostaria
que estivesse no Nexus"; aqui: "Só admin". O App de Campo manda pelo Microsoft Graph (naoresponda@) sete tipos:
`pt_aviso`, `luvas_tst`, `auditoria_diaria`, `seguranca_semanal`, `seguranca_relato`, `encaminhamento` e `avulso` (o
envio de teste do `email_avulso.json`). Até 24/11 os destinatários eram só App Settings do Azure.

**A tela** (só administrador): no alto, os números (ligados de 7 e quantos em teste, enviados e falhas em 7 dias, as
regras do Nexus e as a confirmar); embaixo, UM CARTÃO por tipo (25/11/2026, Levi: "Tô sentindo falta de uma coisa mais
visual"): o nome, ligado e teste, o Quando → Para (o PAPEL que recebe), o gráfico dos envios por dia em 30 dias, os
números de 7 dias, o último envio e a nota (e-mail de segurança, de onde vem a regra, "regra nova a confirmar" enquanto o
App não publicar os Tipos com a hora da regra). **O gráfico** (`emails_app.por_dia`): uma coluna por dia de Brasília,
contada em ENVIOS (o aviso para três pessoas é 1, no dia da 1ª linha dele), empilhada pela situação nas cores do
semáforo (enviado `--ok-cheio`, teste `--info-cheio`, falha `--critico-cheio`, barrado `--mudo`; a ordem passou no
validador do dataviz nos dois temas, e o contraste baixo no claro é compensado pela legenda, a dica e a tabela); a escala
é a do próprio tipo (o avulso e o aviso de PT têm volumes muito diferentes) e o teto diz o máximo por dia. Sem o livro
que conta o tipo, o cartão diz que o App ainda não publica os envios, sem gráfico (não é "nenhum envio"). A dica do
mouse (`base-emails.js`) diz o dia e as situações; no cartão, que é um link, as colunas ficam fora do teclado, e na
página do tipo o gráfico grande passa dia a dia. O clique abre o tipo: a regra que vale, o formulário, as Mudanças
(tiradas das próprias linhas do livro: quem, o que mudou, quem entrou e saiu da lista, o motivo; a linha que não
confere aparece como "Não vale"), o gráfico grande e os envios de 30 dias com a pessoa pelo nome (o código HMAC do livro trocado pelo nome do Registro mestre, do
Fracttal, do cadastro do App ou, para a caixa das regras, o próprio e-mail; o código nunca vai à tela).

**O contrato com o App** (fechado em 24/11/2026 com a sessão "App de campo sub"; a sessão Nexus de Base e Comando aceitou
com 5 ajustes: o Envios intocado, nenhum e-mail aberto, regra só por acréscimo, o formato da cifra e da assinatura, o
motivo em claro). O lado do App está no ar desde a v380 (24/11, 12:45). O texto do App:
`CONTRATO_email_controle_nexus.md` na pasta App_Campo do PCM.
- **O que o App publica**, de hora em hora aos :25, troca integral, em DOIS LIVROS PRÓPRIOS (a única mudança da v380 sobre
  o combinado: o `sync-xlsx` troca o livro inteiro, e uma aba nova no `email_app_campo` apagaria o "Envios" a cada
  publicação): `email_tipos_app_campo · Tipos` (Tipo, Nome, Gatilho, Destino padrão = o papel, Ligado sim/não, De onde
  vem a regra Nexus/App Setting, Modo, Enviados 7d em ENVIOS, Falhas 7d, Último envio e Regra do Nexus em, ISO UTC) e
  `email_todos_envios_app_campo · Todos os envios` (1 linha = 1 destinatário de 1 envio, 30 dias: ID `<quando>|<8
  hex>|<n>`, Tipo, Referência, Destinatário (HMAC), Papel, a cópia como "cópia", Quando, Via, Situação enviado | falhou |
  desligado | teste, Tentativas vazia, Erro sem e-mail). O Todos os envios nasce no 1º envio depois da v380 (livro vazio
  não sobe). O `email_app_campo · Envios` (o semanal, que a Segurança lê) segue igual, e a tela o usa enquanto o Todos os
  envios não existir. Catálogo: `envio_email_app` (fato) e `email_tipos_app_campo` (conhecida, apoio).
- **O que o Nexus escreve**: `nexus_email_controle · fato_email_regra` (fato `regra_email_app`, livro `so_cresce`),
  SÓ ACRÉSCIMO, 1 linha = 1 mudança com o estado inteiro do tipo: tipo, ligado ("sim"/"não"), modo (normal/teste),
  destinatarios, substitui_padrao ("sim"/"não"; "não" com lista vazia), alterado_por (HMAC do e-mail de quem mudou; vazio
  pela senha de administrador), alterado_em (ISO UTC com segundos, "2026-11-24T16:05:28Z"), motivo, assinatura. Vale,
  por tipo, a válida de `alterado_em` mais recente; no empate, a de baixo. Sem nenhuma válida, o App Setting.
- **A cifra da lista**: AES-256-GCM, chave HKDF-SHA256 SEM sal de 32 bytes da NEXUS_PESSOA_HMAC (os bytes UTF-8 do texto),
  info `nexus:email:controle/v1` (`cifra.aead_derivada`), dado associado `nexus/email-controle/<tipo>`, valor "cf1:" +
  base64url sem "=" do nonce de 12 bytes com a cifra e a tag (`cifra.cifrar_com`). O texto aberto é a lista JSON dos
  e-mails, minúsculos, sem repetição; vazio = lista vazia. A cifra de um tipo copiada para outro não abre.
- **A assinatura**: chave = HMAC-SHA256(NEXUS_PESSOA_HMAC, "nexus:email:controle"); assinatura = HMAC-SHA256(chave,
  "tipo|ligado|modo|destinatarios|substitui_padrao|alterado_em"), hex minúsculo, com o `destinatarios` como gravado.
- **A linha que não vale no App**: assinatura errada, cifra que não abre, ligado, modo ou substitui fora do domínio, tipo
  fora dos 7. O App relê a cada 5 min (a leitura que falha mantém a última boa: o controle nunca segura um aviso) e diz
  no `/health` (`emailControle`: as regras sem e-mail, `lidas`, `invalidas`, `lido_em`).
- **Como o App aplica**: desligado não manda e grava "desligado"; teste COM lista manda só à lista, sem cópia, com
  "[Teste] " no assunto (teste SEM lista funciona como normal, por isso a tela exige a lista); normal com lista soma ao
  padrão sem repetir ou, com `substitui_padrao` "sim", manda só à lista, sem cópia. Lista vazia não muda nada.

**As regras da edição** (`emails_controle.publicar`; nada grava quando recusa):
- Só administrador; POST só da própria página (`de_outro_site`) e com o código do formulário da sessão.
- Sem a NEXUS_PESSOA_HMAC nada grava (a linha iria sem assinatura e o App a descartaria), nem com a leitura do livro
  falhando (a gravação troca o livro inteiro, relido sob trava antes).
- Motivo obrigatório (8 a 200 letras), em claro: recusado com e-mail ou com o nome de uma pessoa do cadastro ou do
  Fracttal (o nome inteiro ou o primeiro e o último).
- Destinatário: pessoa do cadastro ou do Fracttal pelo nome (a lista de sugestões) ou caixa digitada só de
  @gridco.com.br / @gridco.com; até 30. Modo teste exige a lista.
- Desligar `pt_aviso`, `seguranca_semanal` ou `seguranca_relato` (`emails_app.CRITICOS`) pede a confirmação, que diz quem
  deixa de saber (`QUEM_DEIXA_DE_SABER`).
- A mesma regra de novo não grava ("Nada mudou"); a lista em outra ordem é a mesma. "Voltar ao padrão do App" publica
  ligado, normal e lista vazia (o livro não apaga linha).
- A linha nova vence também pela hora: no mesmo segundo da anterior, sai um segundo depois. Depois de gravar, a própria
  linha é conferida pela conta de leitura.
- **Quem edita: só administrador** (Levi, 25/11/2026: "Só administrador edita a regra"; o gestor não edita).

**Os e-mails que o próprio Nexus manda** (25/11/2026; Levi: "a informação do app de campo tem que chegar para o Nexus e o
Nexus passa essa informação para os e-mails"): a seção "Do Nexus" da mesma tela, com o teste, os e-mails criados na tela
(Novo e-mail, a prévia, o "Mandar agora") e os avisos que o App vai entregar ao Nexus. A regra deles mora noutro livro
(`nexus_email_regras`), no mesmo formato. O caminho inteiro: `nexus/emails/CLAUDE.md`.

**Prova**: `tests/test_base_emails_controle.py` (a linha do Nexus conferida pela conta do App reescrita no teste, sem
nada do Nexus; a linha do teste do App aberta no Nexus; o empate; as recusas; o histórico; a tela publicando, recusando
outro site e o teste sem lista, a confirmação do crítico, só administrador; o catálogo) e
`tests/test_base_emails_automaticos.py` (a leitura: a conta por envio, os números do Tipos sem o Todos os envios, o
"a confirmar", o semanal de reserva). Em 24/11/2026, além disso, as funções do App tiradas do `function_app.py` da v380
(`_email_regras`, `_email_controle`) rodaram sobre linhas do Nexus: com a chave real, a linha publicada pela tela na
cópia de prova deu `lidas 1, invalidas 0` e o PT em teste só para a lista, com "[Teste]". Na cópia de prova a regra vai
para um arquivo (`NEXUS_EMAIL_CONTROLE_ARQUIVO`); sem ele, a trava da cópia barra a gravação no banco. Depois de publicar
no servidor: o `/health` do App (`https://gridco-campo-mw.azurewebsites.net/api/health`, `emailControle`) tem de mostrar
a regra, com `lidas` > 0 e `invalidas` 0, em até 5 minutos.

## Equipamentos das usinas (`estrutura_usina.py`, `telas_equipamentos.py`, `/t/base/equipamentos`; 13/10/2026)

### Metas e equipamentos, do setor Performance (25/11/2026)

Levi: "Expõe as 43 usinas de fora para o time de Performance!"; "equipamento das usinas e metas. Eu gostaria que fossem um
só, escrito metas e equipamentos. E a pessoa clica, ela vai poder ver as metas das usinas, vai poder ver os equipamentos
das usinas e vai poder fazer o de para ali [...] o que a gente atualizar no de para vai atualizar na sala de controle.
Essa é a regra."

- **Um item no menu**, "Metas e equipamentos" (a `Tela("equipamentos")` renomeada; o endereço é o mesmo). As Metas das
  usinas (`/t/base/metas`) ficam por dentro (`dentro_de`), e as duas páginas têm as mesmas abas em cima
  (`cadastro/_metas_equip_abas.html`): "Equipamentos das usinas e de-para" | "Metas das usinas". O de-para segue dentro
  dos Equipamentos (as Fontes de dados e o Equipamento Supervisório da tabela dos inversores, desde 17/11/2026).
- **Quem abre e grava**: o administrador e quem tem a tela liberada no setor (`telas_equipamentos.pode_abrir`): o dono é
  o setor Performance (`do_setor`), e Base → Acessos pode marcá-la para outro setor. Até 25/11/2026 era só administrador
  (o `_tela` do cadastro, que segue valendo nas outras telas da Base). Portão por setor desligado não abre para quem não é
  administrador. A ficha do Registro mestre e o "De-para completo" da plataforma seguem só do administrador (o link da
  ficha some para os outros).
- **Desligar a chave tira o nome da fonte; a usina nova escolhe o nome que a fonte manda (10/12/2026).** Levi, na
  União 1 e 2: "Apaguei a fonte de dados UNI, NÃO DESFEZ AS CONEXÕES DE INVERSORES [...] o certo seria eu conseguir
  fazer tudo pela tela de Equipamentos". O `desligar_supervisorio` limpa o Equipamento Supervisório dos inversores que
  chegavam pela chave desligada (o "UNI_Inv_1.1" era o nome da fonte desligada). E a fonte que liga por inversor e manda o NOME
  numa usina que a plataforma ainda não conhece (sem alvo: a chave nova, ainda com a aba) deixou de ser "fora do
  cadastro da plataforma": a coluna Na fonte lista os nomes da fonte (`EqLigacao.nomesDaFonte`, `opcoesPeloNome`, com o nome
  gravado que não chega dela e "já no Inversor 1.2"), e o escolhido vai ao Equipamento Supervisório do Nexus pelo
  Salvar; com a usina valendo pelo Nexus, a plataforma liga pelo nome. Prova:
  `tests/test_base_equipamentos_uniao_pelo_nome_10_12.py`.
- **Gravar volta na hora; o banco grava por trás (10/12/2026).** Caso: o Levi tirou a chave UNI da União 1 e 2 e a faixa
  "Gravando…" passou de 29 s ("demorou pra caralho para carregar"). Medido com o livro de produção: o Nexus gasta 3,5 s
  (reler as 5 abas 2,3 s, refazer as visões 0,2 s, montar o xlsx 1,1 s); o resto é o banco montando o `sync-xlsx` das
  ~7.650 linhas (o Desligar carimbou 13:37:44Z nas linhas, o livro ficou marcado às 13:38:31Z: 47 s). E o Salvar gravava
  DUAS vezes (a estrutura e o "vale pelo Nexus" da usina). O padrão (reler, aplicar, `publicar` conferindo a contagem) não
  mudou; mudou QUANDO, como nas Anotações do responsável (`nexus/torres/campo/CLAUDE.md`, "Salvar na hora"). Tudo em
  `estrutura_usina.py`, seção "a gravação por trás"; só o `servir.py` liga (`ligar_gravacao_por_tras`): os testes e
  quem não liga gravam na hora, como antes (`_gravar` igual ao de sempre).
  - **O pedido** (todo `_gravar`: Ligar/Desligar chave, Salvar, Ligar pela aba, a virada, o modo de-para) aplica a mudança
    no livro de agora (o da fila, se há gravação esperando; senão o do banco, pela cópia quando a marca do livro não
    mudou) e volta. A `Recusada` e o banco que não lê seguem no pedido ("nada foi gravado"). A resposta diz
    `TEXTO_POR_TRAS`; o resultado leva `por_tras`.
  - **A fila**: o livro como ficará, as mudanças (com a função, para reaplicar) e a marca do banco em que ele se apoia; na
    memória e em `<NEXUS_DADOS>/estrutura_usina/pendente.json` (rascunho + `os.replace`; o disco que falha desfaz e o
    pedido diz que não gravou; o que não abre vira `.ilegivel`). O `ler` e o `ler_conferido` devolvem o livro da fila
    (`pendente`): a tela, o estado do modo de-para e o selo do próximo Salvar já são os novos, e o `gravando` não fica
    preso (a trava só dura a aplicação).
  - **O gravador** (um por vez, a thread `nexus-estrutura-gravador`): marca do banco igual à da fila = ninguém gravou no
    meio, vai o livro da fila. Diferente: relê; igual ao da fila = a tentativa anterior foi e a conferência não voltou
    (não grava de novo); diferente e com a marca que a NOSSA tentativa que falhou deixou (`tentou`) = a gravação pela
    metade, e o livro da fila vai por cima (reler e reaplicar nela perderia o que a metade apagou: provado com o banco falso
    que perde linhas); senão, outra máquina gravou: a fila passa a se apoiar no livro relido, com as mudanças reaplicadas
    em ordem, e a que ele recusa vira aviso. Depois de um reinício a fila tem só o livro (sem as funções): grava com a
    marca igual; com o banco mudado, não grava por cima e vira aviso. A mudança que chega enquanto o banco grava fica por
    cima e vai na volta seguinte; as que chegam juntas vão num `sync-xlsx` só.
  - **Erro de banco**: nada sai da fila; nova tentativa em 10 s, 30 s, 2 min e, daí em diante, 10 min (`ESPERAS_S`).
  - **A tela** (`estado_da_gravacao`, no alto da página): "Gravando no banco por trás, desde HH:MM: <o que>" (info); "A
    gravação no banco falhou às HH:MM (<erro>). Nada se perdeu..." (crítico); e a mudança que o banco recusou, por 24 h
    (`AVISO_VALE_H`), com o motivo. Nada some calado. As 24 h contam pelo MESMO relógio que carimba o aviso (`_agora`):
    até 14/12/2026 o corte saía do relógio real, e o teste que fixa a hora em 10/12 ficou vermelho do dia 11 em
    diante sem ninguém mexer no código. Hora nova no módulo sai de `_agora()`, nunca de `datetime.now` direto.
  - **O que segue igual**: a plataforma, o gêmeo e o coletor leem o banco; pegam a mudança quando o gravador termina
    (cerca de 1 min), não quando a tela volta. A corrida entre a nossa gravação e a marca relida logo depois (frações de
    segundo) é a mesma de sempre. Prova: `tests/test_base_estrutura_grava_por_tras_10_12.py` (16 testes; 6 mutações
    pegas: sem o rebase, sem o "já estava", sem a nossa metade, a leitura sem a fila, a base sem a fila, sem o disco).
    Medido no cliente de teste com o `publicar` dublado em 47 s: o POST do Desligar de 47.040 ms para 18 ms (no ar, mais
    a marca do livro, 0,6 a 2,3 s, e a releitura quando a cópia está velha).
- **"O que falta no cadastro": o bloco do alto, só com o que atrapalha a Sala (11/12/2026; nasceu em 28/11 como "o que
  falta" e em 30/11 virou "Conferir no Nexus")**. Desde 29/11/2026 (`ac774ec` na plataforma) a Sala, o tempo real e o
  gêmeo leem o cadastro SÓ do Nexus (a visão total). O "Conferir no Nexus" comparava o Nexus com a aba Equipamentos antiga
  do BD_Performance (nome antigo da chave, nome que a Sala mostra, só na aba, só no Nexus, outras diferenças, o kWp contra
  a aba) e mandava conferir o que não muda nada na Sala. Caso que derrubou (Levi, 11/12/2026, com os prints da Aruanã e
  da Taguaí: "está comparando muito com a aba antiga. O importante é que é o de para funcionar [...] se não [atrapalha],
  essas coisas aí ligadas a equipamentos do Nexus tem que ser revisado"): a Aruanã aparecia com "INVERSOR01 (Inversor
  1.1) está na aba e não no Nexus" tendo 10 de 10 inversores e 200 strings esperadas no de-para da plataforma, sem alerta;
  o aviso vinha só de a aba antiga chamar a chave de "Aruanã (56)". **Regra: nada do bloco vem da aba antiga.**
  `telas_equipamentos.o_que_falta(lista, est, dp, nome_usina)` monta, das usinas do Registro mestre (`_montar_lista`), da
  estrutura do Nexus e do de-para da plataforma (`depara_fontes.resumo`), a tabela **Nome | Usinas | O que falta** (o
  Nome centralizado e maior, 16px; cada valor com o nome do lugar ao lado, o que é cada lugar na dica `LUGAR`; o O que
  falta abre com **Quem corrige**), em quatro temas:
  - **Fonte sem de-para** (quem: Equipamentos do Nexus): a fonte da usina com luz vermelha ou amarela no de-para da
    plataforma, com o 1º alerta (sem strings esperadas, string morta não acusa). Sem a leitura do de-para, não aparece;
  - **Chave sem inversor** (quem: Equipamentos do Nexus): chave do supervisório e nenhum inversor (a Sala não tem o que
    vigiar);
  - **kWp que não fecha com o Registro mestre** (quem: Registro mestre): Registro × a SOMA DOS INVERSORES do Nexus (o que
    a Sala usa enquanto os dois não batem, `_info_da_total`), acima de 5% (`conferir_potencia` = "nao_fecha"). O par
    trocado no Registro (a Araçoiaba da Serra IA e IB: o de uma é a soma da outra, a menos de 1%) ganha "parece trocado
    com...";
  - **Registro mestre sem kWp** (quem: Registro mestre): a soma existe e a ficha não tem a potência.
  Embaixo, **Fora do Registro mestre**: chave no Nexus de usina que não está no Registro. Nada falta → "Nada falta".
  **Os lembretes** (`telas_equipamentos.LEMBRETES`): a etiqueta ao lado da usina de quem já pegou a pendência do kWp (a
  Diamantino e a Linhares 1, "Levi vai acertar o kWp no Registro mestre"); some com a pendência.
  **O que NÃO mudou**: a conferência em fundo (`valer_prontas`, `_VIRADA`, no subir, ao abrir a tela e no Salvar) segue
  marcando "no lugar da aba" pela regra do de-para (`segura_a_usina`, `fora_da_regra`, `comparar_chave`): a marca é a
  reserva da plataforma se a visão total falhar, e ligar ali as chaves antigas DOBRARIA a usina (a simulação de
  28/11/2026 com o `sobrepor`: Aruanã 10→20 inversores, União 12→24, Segredo 40→72). Só a tela parou de falar dela. O
  livro `nexus_conferencia_cadastro · fato_diferenca_confirmada` (as confirmações de 30/11 a 10/12) fica no catálogo,
  sem gravação nova.
  Prova: `tests/test_base_equipamentos_explica_30_11.py` (os quatro temas, sem `\baba\b` no resultado, o par trocado,
  a chave da diferença, o template sem a aba antiga, as rotas do Resolver).
- **O Resolver do kWp (30/11/2026**, Levi: "eu devo poder conseguir consertar esse problema pela visão de equipamentos
  da base. E aí ter um check [...] aparece já o cardzinho ali só para eu salvar [...] explique o motivo e mostre
  exatamente o que eu tô alterando"; "só admin grava o kWp"). Nos dois temas do kWp, o botão Resolver na linha da usina
  abre embaixo o motivo, o check (verde bate / vermelho ainda diverge / cinza sem conta) e o card "O que vai mudar", que
  só aparece com o check verde (`_resolver` monta; `static/cadastro-equipamentos-resolver.js` confere ao digitar e grava;
  rota POST JSON `/t/base/equipamentos/resolver`, que REFAZ a tabela com o banco de agora e só grava se a
  `diferenca_chave`, sha1 da usina, do tema e dos textos, ainda está lá: a diferença que mudou responde 409). O campo
  "Potência real no Registro mestre, em kWp" vem com a soma dos inversores; o check é o valor contra a soma (até
  `KWP_USINA_TOLERANCIA`, 5%; fora disso, "corrija os inversores primeiro"); o card mostra Registro mestre › usina ›
  Potência real, de MWp antes (ou "vazia") → MWp depois. **Só administrador** grava (o resto vê "Só o administrador grava
  o kWp"); grava pela ficha (`srv.salvar("usinas", id, {"potencia_real": MWp}, versao, quem=_quem())`, com o histórico e
  o conflito da ficha) e roda o `valer_prontas` da usina na hora, que refaz a visão com o kWp novo (a plataforma pega no
  próximo minuto). "1.200" é 1.200 kWp (o ponto de milhar; o teste pegou 1,2) no servidor (`_kwp_digitado`) e no JS. Os
  tipos "confirmar", "fora" e "abrir" saíram em 11/12/2026 com os temas da aba antiga (o "confirmar" responde 400).
- **A rodada de 07/12/2026** (Levi, com os prints da Boa Esperança do Sul e da Aruanã):
  - **Distribuir potência pelas strings**: sem kWp vazio, o botão redistribui em cada cabine (e nos inversores sem
    cabine) o total de HOJE dos inversores dela na proporção das strings ("mudei as strings botei para redistribuir e não
    distribuiu"). Só o grupo em que todo inversor tem strings e kWp; é rascunho (o Salvar grava). Com kWp vazio, segue o
    de antes (preenche o vazio pela cabine/usina);
  - **a faixa de carregamento** (`static/eq-carregando.js`, "Sinto falta de uma barra de carregamento justificando a
    demora"): no alto, o que acontece e os segundos a partir de 2 s; acende no abrir a usina, no Salvar, no Resolver, em
    todo formulário POST (`data-carregando` diz o texto) e no "Ler de novo"; com o movimento reduzido do Windows, não anda;
  - **a fonte digitável** ("TUDO O QUE TEM LISTA COMO FILTRO TEM QUE SER DIGITÁVEL"): "Ligar uma fonte a esta usina" é um
    campo com o `lista-sugestoes.js`; o texto "fonte · chave" escolhido vira a chave no oculto `chave_nova`; texto fora da
    lista não grava (viraria uma chave nova). O `lista-sugestoes.js` ganhou `listaSugestoesReligar(raiz)`, que o
    `cadastro-equipamentos-abrir.js` chama quando o painel troca sem recarregar;
  - **o nome do Fracttal ACEITO** ("esses problemas de nome no fractal não tem o que fazer, só façamos as ligações e
    aceitemos"): o tema saiu do bloco do alto; e o **bloco Fracttal** voltou dentro de Fontes de dados (o ativo
    ligado, Desligar e o campo digitável para ligar outro, pelos nomes das Ligações já lidos; rota `/equipamentos/fracttal`).
    O passo antigo (até 10/2026) lia os 22 mil ativos ao abrir: este não lê nada além do `de_para_atual.json`;
  - **as diferenças juntas numa frase** ("Nome no Fracttal: ... no Nexus; Potência da usina (kWp): ... no Nexus")
    viram uma por vez: juntas, o Fracttal engolia a potência (a Lyon I, a Monte Aprazível, a Nova Iguaçu, a Pacaembu e a
    Rondonópolis, as usinas novas do Registro);
  - **a janela "Ligar a..."** (saiu em 10/12/2026: o par se decide no cartão) levava a usina aberta (`data-usina` do `#dpx` → `?usina=` na rota da janela → `usina=` no
    `/admin/de-para` da plataforma, que põe o nome na busca da lista e escolhe a usina quando o nome é de UMA usina do
    cadastro; a lista ocupa a altura da janela) — "aparece uma janela pequena onde não tem nem o nome da UFV filtrado";
  - **o aviso do Salvar** deixou de dizer "ainda vale pela aba Equipamentos na Sala" (falso desde 29/11/2026: a plataforma
    lê só o Nexus): diz "Vale na Sala de controle...". Desde 11/12/2026 não fala da aba antiga (nem "Difere da aba
    antiga", nem as chaves que "seguem com a aba"), e o JSON do Salvar não leva mais `comparacao`, `fora_da_aba` nem
    `pendentes`.
  Prova: `tests/test_base_metas_equipamentos_07_12.py` (com a conta da redistribuição rodando no node).
- **A segunda rodada de 07/12/2026** (Levi, com o print da Aruanã):
  - **Fontes de dados enxuta** ("comicamente grande [...] olha quanto espaço vazio tem"): o Ligar uma fonte e o "lido ·
    Ler de novo · De-para completo" numa linha (`.eq-fontes-corpo` em grade; o `#dpx` com `display:contents` entra nela e
    o `cadastro-depara.js` segue achando tudo dentro dele), os cartões sem recuo e o Fracttal num cartão de UMA linha, no
    desenho do cartão da fonte; o campo para ligar outro nome fica atrás do **Trocar** (sem ativo ligado, aparece direto);
  - **o bloco do alto nasce recolhido** ("Ninguém lê isso [...] essa planilha aí de o que falta, ela seja
    recolhível"): sem o texto de abertura e a legenda; o que é cada lugar virou a dica (`title`) do nome dele (`LUGAR` no
    template); o título diz "Ver o que falta"/"Recolher" (o `display:flex` do summary apagava o triângulo do navegador), e
    o `localStorage` (`nexus.eq.conferir.aberto`) lembra quem o deixou aberto;
  - **"não leu hoje" no Equipamento Supervisório** ("Inversor 08. Hoje no 1.8. Não leu hoje. Como assim não leu hoje?"):
    "hoje no 1.8" virou "ligado ao 1.8" (o inversor da fonte já está ligado a outro desta usina) e "não leu hoje" virou
    "não mandou dado hoje" (a fonte não trouxe aquele inversor na leitura de hoje, o `na_fonte_hoje` da plataforma). E só
    aparece com a leitura de hoje na mão: com `fonte_hoje_erro` (o Nexus não abre a API PV quando a usina não está na
    tabela do ciclo) TODO inversor vinha "não leu hoje", e isso não se sabe (`leuHoje` em `eq-ligacao.js`).
  Prova: os quatro testes do fim de `tests/test_base_metas_equipamentos_07_12.py`.
- **A rodada de 08/12/2026** (Levi, com o print das Chaves do supervisório):
  - **a chave digitável** ("falei que tudo o que tivesse lista fosse digitável / a poha do ligar a chave [...] aparece todo
    bugado e nem dá para digitar"): o `<select>` nativo + "ou" + o campo da chave nova viraram UM campo
    (`#eq-chave`, `lista-sugestoes.js`). As opções vêm de `telas_equipamentos.opcoes_chave` como `{rotulo, chave, dono}`
    no JSON `#eq-chaves-aba`: as com motivo primeiro ("chave · nome parecido (N inv.)"), depois todas as da aba; o rótulo
    COMEÇA pela chave (é por ela que se digita) e a já ligada a outra usina diz "· já ligada a X". O
    `cadastro-equipamentos.js` troca o JSON pelos rótulos antes do `lista-sugestoes.js` rodar (o mesmo jeito do `#eq-fonte`)
    e, no envio, põe a chave no oculto `chave`: rótulo escolhido ou a chave digitada inteira (sem acento/caixa) vale; a
    já ligada recusa ("desligue lá antes", como o `<select>` a desabilitava); texto fora da lista só vale pela opção
    "Ligar a chave nova “…”" (`data-novo`), que é o antigo campo da chave nova. A rota `_chave` não mudou
    (lê `chave_nova` ou `chave`);
  - **o que falta, destacado** ("gostaria que destacasse o que falta na tela, além dessas barras do lado do nome"): a faixa
    `.eq-faltas` logo abaixo do alto da usina aberta, "Faltam N coisas nesta usina", uma pílula por item
    (`telas_equipamentos.faltas_da_usina` → `[{texto, onde, tom}]`): nenhuma fonte chegando (só com a leitura do De-para:
    sem ela não se afirma), fonte com luz amarela/vermelha (o 1º alerta dela), sem ativo do Fracttal, sem chave, sem
    inversor e kWp dos inversores que não fecha com o Registro mestre (com os dois números); os temas da aba antiga
    saíram em 11/12/2026 (o bloco do alto diz as mesmas coisas que a faixa). A pílula leva à seção (`#fontes`,
    `#passo-fracttal`, `#passo-chave`, `#passo-estrutura`) e abre o `<details>` recolhido no caminho; a seção com falta ganha a
    borda da cor (`eq-secao-falta--critico|alerta`, por `painel.falta_em`) e as Chaves nascem abertas quando faltam. Sem
    nada, "Nada falta nesta usina" em verde. Só vermelho/amarelo, sem emoji.
  Prova: `tests/test_base_metas_equipamentos_08_12.py` (as duas funções, o template sem `<select>`, a faixa renderizada
  na usina 2 da bancada). Os autouse `_sem_copias`/`_limpo` vão importados no teste que renderiza: sem eles, o livro
  guardado por 1 min vazava para o `test_equipamentos_ligar_pela_aba.py` (a rota via "nada a ligar").
- **A usina abre embaixo SEM recarregar (30/11/2026**, Levi: "quando eu clico na usina [...] as pendências somem e
  recarrega a página inteira"): `static/cadastro-equipamentos-abrir.js` pega o clique nos links `data-eq-abrir` (a tabela
  por tema e a lista), pede a mesma página com a usina, troca só o `#usina-aberta` e os botões do alto (`#eq-acoes`), marca
  a usina na lista e na tabela, faz `pushState` (o Voltar troca de volta) e roda de novo o `cadastro-equipamentos.js` e o
  `cadastro-depara.js` (`async=false`, na ordem). Os dois se calam na rodada anterior: `window.__eqVez.{editor,depara}`, e
  todo ouvinte do document/window começa com `viva()` (sem isso, o de-para velho mandaria as fontes da usina anterior ao
  editor novo). Rascunho não salvo pergunta antes (`window.__eqSujo`); Ctrl/meio-clique abre noutra aba; leitura que falha
  (ou a sessão que caiu no /entrar) segue o link normal. O bloco do alto fica aberto com a usina aberta.
  Prova: `tests/test_base_equipamentos_explica_30_11.py`.
- **O alto da usina aberta (28/11/2026)**: as etiquetas do cadastro (cliente, cidade/UF, a situação na cor dela, a equipe,
  o código) e o botão **Ver cadastro da UFV** (a ficha do Registro mestre, só do administrador), no lugar da linha de texto
  com o link "abrir a ficha no Registro mestre" (Levi: "fica feio e escondido").
- **O filtro da lista vale na página (28/11/2026**, Levi: "Por qual motivo toda vez que filtro atualiza a página
  novamente? é literalmente só filtrar"): a lista vem inteira (cada usina com `data-cliente` e `data-sit`, as situações em
  que entra), o formulário leva `data-fo="local"` e o `static/cadastro-equipamentos-filtro.js` esconde o que não passa: a
  busca no que se digita (o Enter não recarrega), o cliente e a situação no Aplicar. O endereço, os links das usinas e os
  formulários de gravação levam o filtro de agora. O filtro do endereço vale na 1ª carga (a usina fora dele vem `hidden`).
- **A regra do de-para na Sala**: o Salvar da usina grava a estrutura e, com a usina pronta (desde 27/11/2026 vale o
  Nexus em toda diferença de cadastro; só segura o que apagaria, desligaria ou dobraria dado nos leitores, ver "A fonte
  única de verdade" abaixo), marca a usina inteira "no lugar da aba" (`valer_prontas`); a plataforma relê a visão em ~60 s e a Sala de controle passa a mostrar o que se salvou aqui. A usina
  que não fica pronta segue marcada "com a aba", e o aviso do Salvar diz o que difere (é a lista do bloco de cima). Desde
  29/11/2026 a marca só importa na reserva: a plataforma lê a visão total, de todas as usinas.
- Prova: `tests/test_base_metas_e_equipamentos_25_11.py` (o item do menu, as abas, o setor Performance abrindo e o Salvar
  dele valendo na Sala, outro setor e o portão desligado de fora).

> Desde 05/11/2026 o guia "Como funciona" e a dica do (!) antigo ficam juntos na exclamação amarela do título (`explica`, `_explica.html`); o guia deixou de ser uma seção do painel vazio.

### Enxuta e numa tela só (17/11/2026)

Levi, com as fotos da Rio do Peixe I e II, pediu sete coisas, e cada uma virou uma regra da tela:

1. **"Tire esse KPIS"**: os quatro números do alto saíram.
2. **"Troque esse monte de texto por apenas um título o resto fica em exclamação!"**: cada parte da tela é só o título.
   As explicações viraram parágrafos do "!" do título da tela, que é um só por tela.
   - "Refazer a visão" é botão no alto, ao lado do "Ler de novo" (o "Ligar pela aba" saiu em 11/12/2026).
   - A lista das chaves que não ligam sozinhas fica num `<details>`.
3. **"Esses filtros devem ficar padrão histórico de OS do OS Creator, mesmas funcionalidades e padrões, só que
   lateral!"**: o formulário da lista leva `data-fo` (`static/filtros-os.js`).
   - Tem a busca e o botão Filtros, com o painel dentro da coluna (`.eq-filtros`, não por cima da usina aberta) e as
     etiquetas.
   - Cliente e Situação são listas de marcar (`?cliente=a&cliente=b`, `?filtro=x&filtro=y`). Dentro de uma lista vale
     qualquer um; entre as listas, todas.
   - Os filtros seguem nos endereços e nas gravações (`volta`, `_volta`, com as listas).
4. **"conforme eu for adicionando as cabines vai renomeando de acordo com a cabine: inversor 1.1, 1.2 [...] a pessoa
   pode digitar lá na tabela das cabines a quantidade de inversores, aí já gera automático"**:
   - O "N de Inversores" da cabine é um campo (`ajustarQtd`). A mais, nascem "Inversor <nº da cabine>.<n>", com a chave
     dos inversores da cabine (sem eles, a única chave ligada). A menos, saem só os novos e vazios do fim; o que já foi
     salvo ou tem dado se tira na tabela.
   - O "Adicionar inversor" põe o novo na última cabine, com o nome dela.
   - O inversor novo com o nome que o Nexus deu troca de nome junto quando muda de cabine.
   - O "Gerar inversores" saiu.
5. **"essa parte de chaves quero recolhida e o nome e potência da UFV já se repete em baixo"**:
   - As chaves do supervisório ficam num `<details class="ace-recolhe">` fechado, e a Usina Supervisório do editor
     também abre num clique.
   - O alto da usina é uma linha (cliente, código, cidade, a ficha); a potência fica nos quadros do editor.
6. **"Centralize os cabeçalhos! Todos"**: `.eq-pagina .cad-tabela th`.
7. **"Da para deixar tudo numa tela só! [...] vai ter uma parte onde eu escolho qual a fonte de dados e ele tenta lincar
   em uma outra coluna, caso não consiga eu mesmo linko"** (o Rio do Peixe dizia "nenhuma fonte chega" com a SCADA Grid
   Apolo na plataforma, porque a chave dela não estava ligada a usina nenhuma). A aba De-para saiu (`?aba=depara` é
   ignorado), e a usina aberta tem:
   - **Fontes de dados.** O "Ligar uma fonte a esta usina" lista as linhas do de-para que não chegam em usina nenhuma
     (`fontes_livres`). A mais parecida com o nome da usina vem primeiro e, com nota de 0,6 ou mais, já escolhida.
   - **A usina fora do tempo real** (08/12/2026, Levi, na Sapopema: "Nenhuma fonte de dados chega a esta usina [...] Não
     achei nada intuitivo, porquê está aparecendo só três opções de fonte?"). A chave "Sapopema (39)" estava ligada e a API
     PV tem a usina, mas a plataforma a deixava FORA do tempo real (a foto da migração de 11/10), e o de-para só lista o
     tempo real. A plataforma manda `fora_do_tempo_real` no `/api/admin/de-para`; `telas_equipamentos.fora_do_tempo_real`
     casa pelo nome igual a uma chave da usina (ou à exibição) ou parecido com a usina (0,75), e, sem fonte chegando, a
     falta diz "“Sapopema (39)” está na Thopen · API PV, mas fora do tempo real da plataforma" e a seção leva a Base ›
     Fontes do tempo real. Embaixo do Ligar, uma linha diz que a lista traz só as fontes que não chegam a usina nenhuma.
     Plataforma sem a lista (versão velha): nada muda. Teste: `tests/test_base_equipamentos_fora_tempo_real_08_12.py`.
   - Ligar = a chave que a fonte usa vira chave desta usina (o mesmo POST `/equipamentos/chave`, com `chave_nova`).
   - Embaixo ficam os cartões das fontes que chegam (`_depara_painel.html`, por fetch), **sem o lápis e sem o "No
     cadastro"**: o cadastro está logo abaixo, e dois rascunhos da mesma usina na mesma página brigariam pelo selo.
   - **O Equipamento Supervisório pela fonte (a ligação de verdade, 17/11/2026 à tarde).** A 1ª versão tinha a coluna
     "Na fonte", e escolher só punha o nome no Equipamento Supervisório do Nexus. Levi, na Rio do Peixe I e II: "esse
     ligar aí só aparece que não está ligado no tempo real e não deixa a pessoa fazer uma ligação real"; "esse na fonte
     é a mesma coisa que equipamento supervisório [...] o na fonte eu acho que seria a leitura da fonte em si". Não
     valia por dois motivos, medidos no dado real: a chave não estava no lugar da aba (a plataforma lia a aba), e na API
     PV pelo id, na conta oem@ e no scadaGridco a plataforma liga o inversor da fonte ao do cadastro pelo livro DELA
     (`nexus_depara`, id da fonte → nome do cadastro), nunca pelo Equipamento Supervisório. Hoje:
     - a leitura da fonte é a coluna **Na fonte** (de 17/11 a 10/12/2026 ela ocupou o lugar do Equipamento
       Supervisório; desde 10/12 o nome é digitado e a leitura fica ao lado: ver "A ligação mora na tabela, coluna Na
       fonte"): na chave com uma fonte que a plataforma liga inversor a inversor e que ela leu
       (`EqLigacao.fontesPorChave`, `static/eq-ligacao.js`), a célula é a lista dos inversores da fonte, com o ligado a
       este escolhido (farol verde; amarelo = escolhido e não salvo) e, nos outros, "ligado ao Inversor X". O inversor
       do Nexus é o do cadastro da plataforma pelo nome no supervisório e, sem ele, pelo nome (`alvoDo`, a régua do
       `_inversor_do_nexus`); o que a plataforma não tem liga pelo nome (a lista dos nomes que a fonte manda);
     - os cartões levam `alvos` (o cadastro que a plataforma lê, `pares`), e o `nome` do alvo é o que o decidir aceita;
     - **o Salvar grava a ligação na plataforma**: a estrutura primeiro (o Nexus) e, só com ela gravada, cada fonte num
       POST ao `/api/admin/de-para/decidir` (o mesmo do editor De-para de lá; `{id da fonte: nome do cadastro}`). Pelo
       navegador: o Nexus dá o passe da porta única (`POST /equipamentos/fontes/passe`, 60 s, uma vez, só admin e da
       mesma origem), o fetch o leva ao `/painel/nexus/entrar` (abre a sessão da plataforma, como a janela "Ligar a…") e
       grava. A ponte (a chave de leitura) segue só de leitura. Escolher o inversor da fonte que estava noutro o tira de
       lá; o que perde uma ligação decidida na tela manda "" (desfaz); a do código ou do nome não se desfaz por lá.
       Depois de gravar os cartões se releem (`eq-fontes-reler`) e mostram como a plataforma ficou;
     - **a Usina Supervisório se preenche sozinha**: com UMA chave na usina, o inversor sem chave entra nela. Desde
       21/12/2026 é o SERVIDOR que grava (`_sem_chave_para_a_unica`, no Ligar da 1ª chave e no Desligar que deixa uma
       só); o rascunho da tela (`chaveSozinha`) segue para o caso que escapar. Casos: os 20 inversores da Rio do Peixe
       nasceram antes de a chave ser ligada, todos sem chave (17/11); e a União 1 e 2 (21/12): o Desligar da UNI em 10/12
       deixou os 12 sem chave no banco, a chave "União 1 e 2" dizia "0 inversores na estrutura" por 11 dias enquanto a
       tabela os mostrava nela (só no rascunho), e o Levi ligou a "União" da aba antiga ("nome parecido (12 inv.)": os 12
       são DA ABA, não da estrutura) achando que faltava chave. Com duas ou mais chaves, a pessoa escolhe, e a faixa
       "Faltam" diz "N inversores sem chave do supervisório" (`faltas_da_usina`, crítico, leva à estrutura).
       Prova: `tests/test_base_chave_unica_21_12.py`.
     - **o "Desconsiderar" (10/12/2026)**, Levi, com os prints da Segredo: "Quando tiver inversores sem par deve ter a
       opção de ignorar" e "Inversor 3.4 tem dois na fonte porém eu não consigo escolher qual eu quero visualizar, acaba
       ficando ligado em dois". A API PV lista o inversor substituído (nº de série com "@") ao lado do novo, de mesmo
       nome; os dois ligam pelo nome, e ligação pelo nome não se desfaz pelo decidir. É o desconsiderar do Modo de-para
       da plataforma (estado dela, `fonte|plant_id|id`), que desde 10/12 tira a leitura do tempo real na conta principal
       da API PV. A plataforma diz por linha `desconsiderado` e `substituido` e, na usina, `desconsidera`
       (`depara_fontes.pares`: a linha desconsiderada fica `modo: "desconsiderado"`, sem alvo, fora do "repetido" e da
       contagem). No cartão (`cadastro-depara.js`) o botão Desconsiderar aparece na linha sem par, na de nome repetido e
       na de um inversor do cadastro com dois da fonte, e o Desfazer na desconsiderada (só com `desconsidera` e a tabela
       podendo gravar); o clique manda `eq-desconsiderar` e o `cadastro-equipamentos.js` grava na hora pelo passe (que
       agora diz `desconsiderar`). Na tabela, o inversor com dois da fonte vem com "escolha um dos 2"; escolher um deles
       e Salvar manda o OUTRO de mesmo nome ao Desconsiderar (`EqLigacao.desconsiderar`). Só o de mesmo nome: o de outro
       nome pode ser um inversor de verdade com o nome trocado, e tirar a leitura dele seria perder geração (esse se
       liga a outro ou se desconsidera pelo botão). "Sem ligação" sozinho não desconsidera nada. A opção diz
       "substituído na fonte". Prova: `tests/test_base_equipamentos_desconsiderar_10_12.py`.
     Prova: `tests/test_base_equipamentos_ligacao_real.py` (a conta no node, a rota do passe, os alvos). Na Rio do Peixe
     a fonte numera 1.1–1.10 e 2.1–2.10 (por planta) e o cadastro 1.1–4.5 (por skid): são os mesmos 20 inversores, e
     pelas strings a fonte 1.6–1.10 é o 2.1–2.5 do cadastro, a 2.1–2.5 é o 3.1–3.5 e a 2.6–2.10 é o 4.1–4.5 (o 2.x da
     fonte ligado ao 2.x do cadastro dava 20/18 e 18/20 no tempo real).
   - Sem usina aberta, a tela mostra as fontes que não chegam em usina nenhuma.

Prova: `tests/test_base_equipamentos_depara_fontes.py`, `tests/test_base_equipamentos.py` e
`tests/test_equipamentos_ligar_pela_aba.py`. Conferido em 17/11/2026 na prévia, com o dado de produção e o de-para de
13/11:
- na Céu Azul, a coluna mostra o INVERSOR01 casado no 3.1, oferece o INVERSOR09 no 3.7 e diz "sem leitura da fonte" na
  Céu Azul I;
- digitar 10 no "N de Inversores" da UG 03 criou o 3.9 e o 3.10.

### As fontes de dados e as três luzes (13/11/2026 numa aba, 17/11/2026 na mesma tela; `depara_fontes.py`, `cadastro-depara.js`, `cadastro/_depara_*.html`)

Levi, 13/11/2026: "o equipamentos das usinas tem que ser junto do de para de equipamentos, pois um complementa o outro,
certo? E no de para do equipamento, tem que ser possível editar o equipamento da usina. Deixa a visualização dos dois
parecida [...] o mais visual possível". A prévia aprovada: `docs/mockups/equipamentos-e-depara` (repositório da
plataforma). O item **De-para de equipamentos** saiu do menu (`dentro_de="equipamentos"`): o endereço segue, e o botão
"De-para completo" da aba leva a ele.

- **As três luzes** por usina na lista: chave do supervisório, equipamentos (o kWp dos inversores fecha com o Registro
  mestre: `_luz_equip`) e fonte (a pior fonte da usina). Apagada = sem leitura, nunca verde. A Situação "De-para
  pendente" filtra pela terceira.
- **De onde vem o de-para:** da PLATAFORMA, só leitura, pela ponte (`X-Nexus-Leitura`, `ponte.enviar`, tempo-limite de
  20 s e não os 150 da ponte, guardado 2 min): `/api/admin/de-para` (o diagnóstico) e `/api/admin/de-para/usina` (a
  usina de uma fonte, sem o `cadastro_usinas`). A plataforma deixa a chave ler **só esses dois caminhos exatos**
  (`plataforma/leitura_nexus._GET_EXATO`, 13/11/2026) e não abre a API PV em pedido do Nexus: o que a fonte "manda hoje"
  é o da tabela do ciclo dela. Falha fechada: resposta sem `X-Nexus-Leitura-Ok` não vale. Sem a ponte configurada, a
  tela abre e diz "sem leitura do de-para".
- **Como a linha chega à usina** (`por_usina`): pela chave (`usina_supervisorio`, no `norm`) e, sem ela, pelo nome de
  exibição gravado no Nexus quando ele é de UMA chave só (a API PV escreve "Alto Paraná 1"; a chave é "Alto Parana 1
  (40)"). Medido em 13/11/2026: 155 das 179 linhas pela chave, 18 pela exibição, 6 sem usina no Nexus (a chave está
  na aba, sem ligação). Essas aparecem no "Ligar uma fonte a esta usina" de cada usina e na tela sem usina aberta.
- **Os pares** (`pares`): um cartão por fonte; cada par é UMA linha da grade de três colunas (a fonte, o fio, o cadastro),
  para a cor do "sem par" atravessar a coluna do meio (Levi, 13/11, com a foto: "a coluna Liga está cortando a cor
  amarelo"). O fio vem do `origem` da plataforma: nome/código = liga, tela = decidido, ordem = conferir, sem = sem par.
  O alvo é o do cadastro que a PLATAFORMA lê (a aba, ou a visão do Nexus na chave no lugar da aba); o inversor do Nexus
  vai junto quando casa (o nome no supervisório e, sem ele, o nome do equipamento): é por ele que a coluna "Na fonte"
  sabe a linha ("só na aba" quando o alvo não está na estrutura do Nexus). Fonte sem a lista de inversores (a tabela do ciclo não tem a usina) = **"sem a lista da
  fonte"**, nunca "não chega da fonte" (o cadastro inteiro sobraria, e isso não se sabe). A fonte que liga pelo nome
  (Athon, Axis) não tem pares: o cartão traz os alertas e o cadastro.
- **Corrigir o cadastro é no editor da própria tela** (desde 17/11/2026, o lápis e o "+ No cadastro" dos cartões não
  aparecem: o `cadastro-depara.js` só os mostra com o `dpx-dados`, que a tela não manda mais; o código do diálogo ficou). A pergunta do Salvar na chave "lida da aba Excel"
  (13/11/2026) e o rótulo "cadastro da aba Excel / do Nexus" do cartão da fonte saíram (o rótulo em 11/12/2026): desde
  29/11/2026 a plataforma lê toda chave do Nexus.
- **A ligação mora na tabela, coluna Na fonte; o cartão só diz (10/12/2026).** Levi, com a União (a 2C manda "UG1
  INVERSOR01" e o Nexus tinha "Inversor 1.1"). Primeiro: "melhor nem ter o abrir para a plataforma, fazer tudo pela usina
  e de-para" (a janela da plataforma dizia "Nenhuma usina do cadastro com esse nome", porque a chave estava com 0
  inversores). Depois, com o "Ligar a…" virado lista no cartão: "tem que ligar duas coisas duas vezes [...] Adiciona mais
  uma coluna de na fonte [...] se fizer sentido, já linka automático. Se não fizer, a pessoa vai lá e faz. E aí inclui
  isso na parte da tabela de inversores". E por fim, com o print dos 12 pares no cartão: "não precisa ter aquela ligação
  zona [...] a ordem fica equipamento, na fonte e equipamento supervisório [...] É melhor deixar travado [...] no caso de
  duplicado, [...] a separação por ID para a pessoa escolher pelo ID na fonte". Hoje, na ordem Equipamento, Na fonte,
  Equipamento Supervisório:
  - **Na fonte** = o inversor da fonte ligado a este, com o farol na mesma linha (`celFonte`): a ligação da plataforma
    (`selLiga`, grava no `/decidir` pelo Salvar) quando ela conhece o inversor; pelo nome (`selPeloNome`: o escolhido vai
    ao Equipamento Supervisório) quando não conhece (a usina nova, o inversor novo ou de nome trocado); "pelo nome" na
    fonte que liga pelo nome (Athon, Axis). Digitar o nome refaz só a célula Na fonte da linha (redesenhar a tabela
    tiraria o foco de quem segue com o Tab). Farol amarelo = sugerido, escolhido e não salvo, o nome não chega da fonte, ou
    dois da fonte com o mesmo nome: a lista pede "escolha um dos 2 pelo id", com os dois no topo e o id de cada um, e o
    Salvar liga o escolhido e desconsidera o outro (o caso da Segredo 1.3);
  - **Equipamento Supervisório** = o nome como o supervisório o escreve (`celSup`), **travado** quando a chave tem a
    lista da fonte (vem do escolhido no Na fonte); digitável só sem ela (Athon, Axis, fonte sem leitura, chave sem fonte),
    onde ele é a própria ligação;
  - **a sugestão pelo número** (`sugerir`, `EqLigacao.sugerirPeloNumero`): ao ler as fontes, em cada chave, o inversor
    sem ligação e o da fonte sem ligação de mesmos números no nome ("UG1 INVERSOR01" e "Inversor 1.1" ou "UNI_Inv_1.1"),
    só em par de mão única, entram no rascunho, amarelos, com o aviso "N inversores ligados pelos números do nome". Nada
    grava sem o Salvar; uma vez por fonte nesta página (o Descartar não traz de volta). Na bancada, a União abriu com os
    12 ligados e um Salvar gravou tudo;
  - **o cartão não liga nem lista os pares** (a grade fonte/fio/cadastro saiu): mostra a fonte, de onde a plataforma lê
    o cadastro, a situação e os alertas, e lista só o que sobra (`sobras`): o inversor da fonte sem inversor desta usina
    nem escolhido na tabela, e o desconsiderado, com o Desconsiderar e o Desfazer. A situação conta o escolhido na tabela
    ("12 escolhidos na tabela: falta Salvar", depois "salvos: ligam na próxima leitura"), pelo `window.__eqTabela.quem`, e
    o cartão se refaz a cada `eq-rascunho` sem fechar. O "Abrir na plataforma" e a janela `#dpx-janela` saíram; a rota
    `/equipamentos/fontes/janela` ficou, sem botão que a abra. O editor do inversor pelo lápis (`#dpx-editor`) ficou sem
    quem o abra (o lápis morava na grade);
  - os valores da tabela dos inversores ficam no centro, como os cabeçalhos.
  Prova: `tests/test_base_equipamentos_na_fonte_10_12.py` (a conta da sugestão roda no node).
- Prova: `tests/test_base_equipamentos_depara_fontes.py` (a Céu Azul III de 13/11: o INVERSOR05 duas vezes, o INVERSOR09
  sem par, o INVERSOR07 que não chega).

Levi, 13/10/2026 (o atalho do Tempo real abria o editor do de-para da plataforma na fonte errada): "Temos que substituir a
aba equipamentos aproveitando o que tem lá e usando o Nexus como ponto de partida a partir daquele produto. Precisamos
ligar a usina do Fractal com Usina cadastrada no registro mestre com usina do supervisório para aí poder ligar os
inversores, quantidade de cabines, quantidade de inversor por cabine, quantidade de strings por inversor, potência sendo
calculado pelo kwp da usina e das cabines... precisamos ter uma versatilidade no Nexus, não pode ser âncora". E: "Não
quero que faça as conexões automaticamente, quero poder ver e fazer de forma versátil, pq se só você fizer vai ficar fácil
de entender para você, quando eu for fazer não vou entender nada".

- **Sem Fracttal na tela (13/10/2026, Levi: "já temos a ligação com o Fractall pelo registro mestre que é o código da
  UFV, só precisamos ligar o que aparece no repositório do que vai aparecer lá na plataforma de tempo real, então tem que
  funcionar mais como uma tabela que nem era na TEquipamentos do BD_Performance, você está complicando sem necessidade
  alguma!"; ligar ao OS Creator fica para depois).** Saíram o passo "Nome no Fracttal", o ativo do Fracttal de cada
  cabine e inversor (com o "Sugerir ativos pelo nome") e a leitura dos ~22 mil ativos ao abrir a usina (6,7 s medidos do
  PC). As rotas `/equipamentos/fracttal` e `/equipamentos/ativos` e os campos `equipamento_id`/`codigo_fracttal` do
  livro ficam (o que já foi gravado segue no Salvar, intacto); a "Usina Fractall" da visão continua vindo das Ligações.
  Desde 20/10/2026 quem grava os dois campos é o **de-para do tempo real** (abaixo), com o ID derivado do código; esta
  tela continua sem mostrá-los.
- **Ligar pela aba Equipamentos (13/10/2026, à tarde; Levi: "Em "Equipamentos da Usinas" ligue automaticamente pelos
  dados que temos na aba equipamentos do BD_Performance!" — o "não quero conexões automáticas" da manhã ficou para trás).**
  A seção do topo da tela e o POST `/equipamentos/ligar-aba` (`estrutura_usina.proposta_pela_aba` +
  `ligar_pela_aba`): cada chave da aba liga à usina do Registro mestre pela **Usina Fractall** dela, no de-para do
  Fracttal das Ligações (`ligacoes.ler`; exato ou o ÚNICO de mesmo nome normalizado), o mesmo ciclo das Ligações entre
  bases. **Não chuta** (cada uma sai na lista "não ligam sozinhas", com o motivo): chave sem Usina Fractall, com dois
  nomes do Fracttal (a Rodrigues 2), com nome fora das Ligações, ignorado (Colíder: tarefa interna) ou de duas usinas,
  usina fora do Registro mestre, e chave que as Ligações ignoram ou ligam a OUTRA usina nas abas de geração (`BD_Thopen
  · aba`, `BD_Performance · aba`): a "AP. do Taboado" tem na aba o nome do Fracttal da Aparecida do Taboado 1 e 2, mas
  é outra usina, fora da operação. A estrutura vem da aba como o "Trazer da aba" (`estrutura_da_aba`): a chave da usina
  é a única com a linha UFV, a cabine é da usina pelo nome (UG e Equipamento Parente), o nome de inversor repetido entre
  chaves ganha a chave no nome, e o mesmo nome no supervisório duas vezes na mesma chave fica só no 1º (aviso). **Só
  usina SEM estrutura gravada**: a que já tem algo (à mão ou de uma rodada anterior) fica como está, e a chave nova dela
  vai para a lista "não ligam sozinhas" com o que fazer (ligar a chave e usar o "Trazer da aba"); o botão conta só o que
  ele de fato grava (no servidor, logo depois da 1ª rodada, ele oferecia "Ligar 1 chave" e não ligava nada). Nasce
  FORA do lugar da aba (a visão segue vazia; os leitores não mudam até alguém marcar). Uma gravação só, com o livro
  relido dentro da trava. Medido no dado real em 13/10, com o de-para do PC de 12/10: 262 das 301 chaves em 123 usinas,
  251 cabines, 1.932 inversores, 29.148 strings; 38 de fora (19 sem Usina Fractall, 13 com o nome fora das Ligações, 5
  ignoradas, 1 com dois nomes). **Gravado em 13/10/2026 pela 5070** (o livro tinha só a CPP100 que o Levi ligou à mão):
  +262 chaves, +251 cabines, +1.932 inversores, +29.148 strings, visão e "no lugar da aba" seguem em 0. Conferido pela
  tela: 160 das 263 chaves iguais à aba; as outras com as diferenças do modelo (a cabine é da usina e sai na chave da
  usina, a potência da UFV é a do Registro mestre, o nome do Fracttal vem das Ligações, nome de inversor repetido entre
  chaves). **O botão saiu da tela em 11/12/2026** (com a aba antiga; a rota POST ficou, sem botão). Prova:
  `tests/test_equipamentos_ligar_pela_aba.py`.
- **O ponto de partida é a usina do Registro mestre.** À esquerda, as 258 usinas (busca enquanto se digita; os filtros
  do Histórico de OS na lateral: Cliente, o da ficha no Registro mestre, com quantas usinas cada um tem e "Sem cliente"
  (13/10/2026, Levi: "tem que dar para filtrar o cliente!"), e Situação: sem chave, sem inversores, kWp não fecha,
  de-para pendente; os filtros seguem ao abrir uma usina e depois de cada gravação); à direita, a usina aberta: Fontes
  de dados, Chaves do supervisório (recolhida) e Equipamentos.
- **Chaves do supervisório:** a "Usina Supervisório" da aba Equipamentos (`bd_performance · Equipamentos`), a chave que
  a plataforma usa por dentro. Uma usina pode ter várias; **uma chave serve a uma usina só** (a de outra usina é
  recusada). As opções vêm ordenadas, com o porquê escrito ("nome parecido"), nenhuma escolhida. Chave digitada que não está na aba liga, com aviso para conferir o nome exato. **Desligar a chave nunca
  apaga inversor:** os que chegavam por ela ficam na usina; com UMA chave que sobra, passam para ela, gravados (21/12/2026,
  a União 1 e 2); com duas ou mais, ficam sem chave, e a faixa "Faltam" os conta até ganharem outra.
- **Equipamentos, nas colunas da aba** (editor em JavaScript sobre um rascunho; só o Salvar grava, de uma vez, por
  fetch com JSON, e recebe de volta o estado gravado com os IDs novos, sem recarregar). As tabelas usam os nomes da aba:
  Cabines (UG): Equipamento, Potência (kWp), N de Inversores; Inversores: Usina Supervisório, Equipamento, Equipamento
  Supervisório, Equipamento Parente, Potência (kWp), Strings Ativas. **A cabine é da usina** e o inversor diz a chave por
  onde chega, o nome lá (`equipamento_supervisorio`), a cabine, kWp e strings esperadas. Porque na aba a
  UG fica numa chave e os inversores dela em outra (a Altair: "Altair" com a UFV e as 5 UG, e "Altair 1 (73)" a
  "Altair 5 (77)" com os inversores; 1.311 dos 2.201 inversores da aba apontam para UG de outra chave). Ajudas, todas
  só no rascunho: o **N de Inversores** da cabine ("Inversor c.n", continuando a numeração), **Distribuir
  potência** (cabine sem kWp = o que falta da usina ÷ as vazias; inversor sem kWp = o que falta da cabine ÷ os vazios).
- **Potência:** a da usina é a **real** do Registro mestre (`potencia_real`, MWp × 1.000) e, sem ela, a contratual (a
  tela diz qual). Medido em 13/10: a aba bate com a real (Araputanga 1: real 3,469 MWp, contratual 3,25; UFV da aba
  3.469,2 kWp); 68 das 258 usinas não têm a real. Conferência contra a soma das cabines e a dos inversores: até 0,5% fecha
  (verde), até 5% perto (amarelo), acima não fecha (vermelho). Inversor sem kWp conta o da cabine ÷ os inversores dela,
  e a soma diz quanto é calculado. A linhagem do kWp gravado (`potencia_regra`, 20/10/2026): o número que o Salvar desta
  tela devolve igual guarda a regra que tinha (o kWp que o de-para calculou segue `real_por_string`); número novo, o
  digitado e o do "Distribuir potência", é `informada`; o que veio da aba (o "Ligar pela aba") e o de antes de 20/10
  ficam vazios. O código do Fracttal trocado por aqui apaga o Conferido (era daquele código).
- **O livro `nexus_estrutura_usina`** (no catálogo antes de existir; nasce com a 1ª chave ligada): `dim_supervisorio`,
  `dim_cabine`, `dim_inversor`, estado atual (troca integral do livro inteiro, relido do banco sob trava antes de cada
  gravação; leitura que falha não grava). ID = maior + 1 e não volta; excluir marca `excluido = sim`; indicador 1/0
  (regra 3); quem mudou só em `alterado_por_hmac` (regra 8; o e-mail vai ao log da máquina). **Selo:** o Salvar leva a
  impressão do que a usina tinha quando a tela abriu (só os campos do negócio, para a data relida não dar mudança
  falsa); se outra aba ou pessoa mudou a usina no meio, nada grava e a tela pede para recarregar. A ordem é gravada
  (tirar um inversor muda a ordem dos seguintes, e isso conta como mudança). **Colunas de 20/10/2026, no FIM** (depois
  do controle, para quem lê por posição; a linha gravada antes lê vazio): `dim_cabine.potencia_regra`;
  `dim_inversor.potencia_regra`, `fracttal_ligado_por` e `conferido_em` (listas fechadas em
  `nexus/dados/dominios.py`; fora da lista = vazio). Entram no selo, menos a data do Conferido: o selo de toda usina
  mudou uma vez, no deploy delas (a aba aberta antes pede para recarregar).
- **A aba Equipamentos não muda** (o BD é do Levi e da equipe, nunca se mata). Medido em 13/10: 2.602 linhas, 301
  chaves, 247 UG, 2.201 inversores (214 sem nome no supervisório), 85 usinas de exibição com mais de uma chave, só UFV,
  UG e inversor (e 8 linhas vazias); "Chave" e "Chave 2" são concatenações de fórmula e "Observações" é texto livre.
- **No lugar da aba (as fases 2 a 5, 13/10/2026; Levi: "pode fazer todas as fases! vamos pra cima!").** Cada chave tem,
  no `dim_supervisorio`: o **nome de exibição** (`usina_exibicao`, o "Usina" da aba: nasce dela ao ligar; vazio = o do
  Registro mestre), a **chave da usina** (`principal`, uma por usina: a 1ª ligada; desligá-la passa para a 1ª das que
  ficam; o Trazer da aba, que saiu do editor em 11/12/2026, a passava para a chave com a UFV na aba) e a marca **no lugar da aba**
  (`substitui_aba`, nasce desmarcada; desde 24/11/2026 quem marca é o Nexus, abaixo). As marcadas saem numa **visão no formato da aba**
  (`aba_equipamentos`: as colunas da aba, com os IDs no fim), refeita a cada gravação da tela com o que ela sabe do
  Registro mestre e das Ligações (`info`: nome, cliente, potência real/contratual, 1º nome do Fracttal); só regrava se
  mudou. A UFV e as UG saem na chave da usina, com "Usina Supervisório" vazia quando a chave é o próprio nome de
  exibição (como 103 das 146 UFV da aba); o inversor sai sempre com a chave e com "Inversor " na frente se o nome não
  começar assim (os leitores só contam o que começa). Inversor sem chave não sai.
- **O Nexus é a fonte única: a usina pronta passa a valer sozinha (24/11/2026; Levi: "A ideia é usarmos só o do Nexus
  [...] o mais simples possível dentro do Nexus"; "OK" para a virada).** Caso: a Petrolina 2 (23/11) salvou 13 → 12
  strings e a Sala de controle seguiu com 13, porque a marca "No lugar da aba" ficava escondida nas chaves recolhidas.
  A caixa saiu da tela (a coluna virou "Vale na Sala", só leitura, e saiu também em 11/12/2026) e a pergunta do de-para
  das fontes também. Quem marca
  é `estrutura_usina.valer_prontas`: a MESMA regra do de-para (`_marcar`: a usina inteira, só diferença da regra; a que
  não passa fica com a aba), mais uma trava: **o kWp da usina no Registro mestre a mais de 5% do da aba segura a usina**
  (`KWP_USINA_TOLERANCIA`; a Sala passaria a usar o do Registro, e o PR mudaria junto: Diamantino pela metade, Linhares 1
  ×3, Cambé −15%, as Araçoiaba da Serra trocadas). Roda (1) ~2 min depois de o Nexus subir (`_virar_ao_subir`, pelo
  `record_once` da torre Base; não há outra rotina que rode sozinha), (2) em fundo ao abrir a tela, no máximo a cada 10
  min, e (3) no Salvar da Base, só a usina salva, na hora. O `salvar_usina` nunca desmarca pelo que a tela manda (a tela
  aberta antes da conferência mandaria "não"). Desde 11/12/2026 a tela não mostra o que a conferência segura (o bloco do
  alto é o "O que falta no cadastro", sem a aba antiga: ver acima). A medida a seco de 24/11/2026 (o banco real, o Registro e as
  Ligações do PC, com o código novo): 23 → 82 usinas valendo pelo Nexus (59 viram), 43 seguem com a aba (cabines, nome
  no Fracttal, usinas agrupadas, as 5 do kWp); o que a Sala vê mudar nas 59: strings em 25 inversores (a Petrolina 2),
  o kWp da usina pelo Registro em 19 (até −2,9%, Assis) e o "N de Inversores" da UFV em 12. Prova:
  `tests/test_base_equipamentos_depara.py` (o Salvar que vira, o que segue com a aba e por quê, a tela velha que não
  desmarca, a conferência de todas sem regravar, o kWp longe do Registro). O passo seguinte é acertar as 43 e as chaves
  que faltam até a aba não ser mais lida.
- **A fonte única de verdade: o Nexus vence a diferença de cadastro (27/11/2026; Levi, com a Ipixuna 2 salva na Base e
  a Sala ainda na aba, o 2.13 sem strings nem kWp: "resolvo isso aí para não mostrar nenhuma aba antiga. As abas têm que
  se conversar").** A regra da chave (`fora_da_regra`) deixa de exigir "só diferença da regra": vale o que está no
  Nexus (o kWp digitado, a cabine sem CABN, o Full O&M, o String Box, o cliente, o nome do inversor, o inversor que só o
  Nexus tem, a chave fora da aba, a UFV que muda de chave dentro da usina). Só segura a chave o que APAGARIA ou
  DESLIGARIA dado nos leitores (`SEGURA_SEMPRE`): o inversor que só a aba tem (sumiria com a geração: a CPP100, a Rio
  do Peixe), o nome no Fracttal (a usina sairia do índice do Fracttal: a Belo Jardim) e o nome de exibição (o
  USINA_GRUPO junta as plantas por ele: a Taguaí); e o kWp que o Nexus não tem (vazio ou zero) onde a aba tem, no
  inversor, na cabine ou na usina (a Pharma 2, 3 e 4). A usina inteira segura em `segura_a_usina`, no `valer_prontas` e
  também no Salvar (`_marcar`), por três motivos: (1) o kWp do Registro mestre a mais de 5% da **soma** das UFV das chaves
  na aba (era a da 1ª chave, e a Ipixuna 1 e 2 segurava por 1.823,3 × 3.270,0, uma diferença que não existe); (2) sem o
  kWp no Registro, a soma dos inversores no Nexus a mais de 5% da da aba (a Rodrigues II, com o Registro "0,,643"); (3) a
  aba com a usina também numa chave que o Nexus não conhece, com o mesmo nome de exibição, e que DOBRARIA (com
  inversores, ou com a UFV ou as UG quando o Nexus também as escreve): os leitores trocam só as chaves marcadas e
  ficariam com a usina duas vezes (a União 1 e 2: a aba inteira na "União", o Nexus com "UNI" e "União 1 e 2"; a
  Rodrigues II: a UFV e as três UG na "Rodrigues 2"; a "Coração 2" da aba, só com a UFV, não dobra e não segura). A usina
  já marcada fica de fora do (3). Medida a seco no banco real (`r148_simula_codigo_novo.py`, o `valer_prontas` de verdade
  com a gravação trocada por uma cópia em memória): das 43 que seguiam com a aba, **19 viram** e 24 seguem, cada uma com
  o motivo; nas 11 do kWp do Registro, a aba e o Nexus têm a MESMA soma de inversores e só o Registro difere (é o
  Registro que se confere, não a trava que se afrouxa).
- **A aba deixa de ser lida: a migração única e a visão TOTAL (27/11/2026; Levi: "NÃO PODE EXISTIR ABA ANTIGA, TUDO TEM
  QUE SER NOVO E INTERLIGAR, VOCÊ ESTÁ LENDO ALGO ANTIGO E COMPARANDO COM ALGO NOVO?" e "Resolva").** Duas peças:
  (1) **A migração única** (`estrutura_usina.migrar_da_aba`, na subida, antes da virada, pelo `_migrar_uma_vez` da
  tela): entra no Nexus o que só a aba tinha, sem tirar nem mudar nada que ele já tenha. As chaves de `MIGRACAO_ABA`
  das 16 usinas do Registro SEM estrutura (Lyon I, Nobres 1, Colíder 1 e 2, Coração 1 e 2, Segredo, Santo Inácio 1 e 2,
  Pacaembu - Areia Branca, Nova Iguaçu, Monte Aprazível, Rondonópolis, Ponto Belo 1, Ibipeba, Aruanã, e a Gravatá II e
  a Iramaia II, que tinham os inversores sem chave nenhuma: a chave nasce e eles passam a ela pelo nome), com o nome que
  a API PV manda quando a aba tinha outro (Segredo 1.2 a 1.5 (643) → (889) a (892), Aruanã (56) → Aruanã, provados
  pelos mesmos inversores); os inversores da chave do Nexus sem nenhum (CPP100, Rio do Peixe I e II); o kWp que o Nexus
  não tinha (Pharma 2, 3 e 4); o Full O&M "Sim" da aba onde o Nexus dizia "Não" (CPP100, Guatambu, Rio do Peixe: o "Não"
  veio do cadastro inicial e tirava a usina de trackers e do PR); e o nome de exibição que todos os inversores da chave
  têm na aba (Taguaí 1 (173) e 2 (174) → "Taguaí", como a Sala junta as duas). Ficam de fora as cópias do que o Nexus
  já tem ("União", "Rodrigues 2", "AP. do Taboado"). Roda UMA vez por pasta de dados (`migracao_aba_27_11.json`
  guarda o que ela fez): rodando a cada subida, devolveria o que alguém apagou no Nexus. Medida a seco no banco real:
  38 chaves em 16 usinas, 301 inversores, 21 kWp, Full O&M em 3, exibição em 2.
  (2) **A visão TOTAL** (`ABA_VISAO_TOTAL` = `aba_equipamentos_total`, `visao_total`): o mesmo formato da visão, de
  TODAS as usinas com estrutura no Nexus, marcadas ou não, sem comparação, refeita em toda gravação com `info`. É o que a
  plataforma e o gêmeo leem no lugar da aba (`ESTRUTURA_FONTE=nexus`, o padrão; ver `plataforma/CLAUDE.md`). Nela, o
  kWp da usina é o do Registro mestre, menos quando ele falta ou foge mais de 5% da soma dos inversores no Nexus (vale a
  soma, `_info_da_total`: é o que a Sala usa hoje, e o corte não muda o PR de ninguém calado; corrigido o Registro, ele
  volta a valer); e a usina que o Registro junta e a Sala separa (chaves com nomes de exibição diferentes: Ipixuna 1 e
  2, Santarém 1 e 2, Boa Esperança 1 e 2, Aparecida do Taboado, Coração) sai com uma UFV POR PLANTA, com o kWp dos
  inversores dela, como a aba tinha. O nome do Fracttal da visão é o 1º ligado que é uma Classificação 1 de verdade
  (`telas_equipamentos._fracttal_da_usina`: o "(sem Classificação 1) BWK100" vinha antes do "Thopen - Brodowski 1 - SP"
  e tirava a Brodowski do índice do Fracttal). A `aba_equipamentos` (só as marcadas) segue para quem ainda lê a aba (o
  coletor, as Ligações). **Prova, valor a valor** (o cadastro da plataforma carregado pelos dois caminhos, com o banco
  real e a migração em memória): nenhuma chave com inversor some (só as que trocam de nome); mudam só os valores que o
  Nexus tem diferentes da aba (a Ipixuna 2 com 177 strings, o 2.13 com 13). Prova: `tests/test_migracao_aba_27_11.py`.
- **Os leitores trocam as linhas das chaves da visão** (tiram da aba as de UFV, UG e inversor dessas chaves, pela chave
  efetiva "Usina Supervisório" ou, sem ela, "Usina", e põem as da visão; o resto segue da aba): a **plataforma**
  (`plataforma/estrutura_nexus.py`: o cadastro, o mapa do "Usina Fractall" e a disponibilidade; relê sozinha quando a
  visão muda; `ESTRUTURA_NEXUS=0` desliga; `/api/estrutura-nexus` diz o que entrou), o **gêmeo** (`gemeo/gemeo/ingest/
  cadastro.py`, a versão do cadastro leva o `updated_at` do livro), as **Ligações** daqui (a ponte aba → Fracttal) e o
  **coletor** (`load_name_mapping`, DESLIGADO por padrão: liga com `COLETOR_ESTRUTURA_NEXUS=1` ou `[nexus]
  estrutura_no_lugar_da_aba = sim` no config.ini, e na 22:30 só depois de build e release, que são do Levi). A mesma
  regra (`sobrepor`) nos quatro: mudou num, muda nos outros. **A linha da visão herda a grafia da aba** quando a chave
  bate pelo `texto` (espaços juntados; 20/10/2026): o Nexus guarda "Assis Chateaubriand Skid 1 (79)" e a aba e a API PV
  escrevem "Assis Chateaubriand  Skid 1 (79)", com espaço DUPLO; a plataforma busca o cadastro pela grafia exata da
  fonte, e a Skid 1 marcada perdia as strings esperadas, os nomes, o kWp e o Full O&M no tempo real. Vale a grafia da 1ª
  linha da aba com a chave, na "Usina Supervisório" (ou na "Usina") e no "Chave"/"Chave 2"; chave só do Nexus segue
  como ele grava. **O "Usina Fractall" também herda** (2ª revisão final, 21/10/2026), pela MESMA chave e quando o `texto`
  bate (só os espaços mudam): a plataforma acha a usina no índice do Fracttal pela description EXATA, e a Belo Jardim
  (usina 32, "Thopen - Belo Jardim  1 - PE", espaço duplo na aba, no Fracttal e nas Ligações) marcada com o nome de
  espaços juntados ficava "fora do Fracttal" (sem o badge de OS, sem as OS no Diagnóstico e com a cascata de queda em 0).
  Nos três leitores que este trabalho mexe: `sobrepor` daqui (as Ligações), `plataforma/estrutura_nexus.py`
  (`grafias_fracttal` + `herda_grafia`) e o gêmeo (`sobrepor_nexus`). O coletor não foi mexido (há trabalho de outra
  sessão sem commit lá; ele não usa o "Usina Fractall" no `load_name_mapping` e está desligado por padrão).
- **A comparação com a aba** (`comparar_usina` → `comparar_chave`): chave a chave, a aba contra a visão do que está
  SALVO (nome de exibição, Fracttal, cliente, Full O&M, String Box, UFV e o total de inversores, cabines e kWp, e cada
  inversor: nome, cabine, kWp, strings, o que só está de um lado). Só a conferência em fundo a usa (`segura_a_usina`); a
  coluna "Diferença com a aba" do editor saiu em 11/12/2026. O botão **Refazer a visão** (no topo, com chave marcada) é para
  quando o Registro mestre ou o Fracttal mudaram fora da tela. A comparação olha só o que a aba tem: o "Código
  Fracttal" da visão não conta (a chave com o ativo ligado continua "igual à aba"). Desde 20/10/2026 ela devolve
  também `itens` (cada diferença com o `tipo`), que o de-para do tempo real usa para decidir se a chave vale no lugar da aba (abaixo).
  Duas regras de 21/10/2026 (2ª revisão final): o **nome de exibição** é conferido contra TODOS os "Usina" das linhas da
  chave na aba (`agrupar_aba` guarda `usinas`, e o `usina` é o das linhas de inversor): na Taguaí (usina 136) a 1ª linha
  da "Taguaí 1 (173)" é uma UFV solta com Usina "Taguaí 1 (173)" e os inversores dizem "Taguaí"; o "Ligar pela aba"
  guardava o da UFV solta, a visão o escrevia em todos os inversores, a comparação (só com a 1ª linha) não via e o
  USINA_GRUPO dos leitores trocava. Hoje o "Ligar pela aba" semeia "Taguaí"; as duas chaves do banco de 20/10 (com
  "Taguaí 1 (173)" e "Taguaí 2 (174)") não valem no lugar da aba, e **acertar a exibição no Nexus NÃO basta** (3ª
  revisão, 21/10/2026): a chave tem na aba os dois "Usina" (a UFV solta com "Taguaí 1 (173)", os inversores com
  "Taguaí"), e qualquer exibição que o Nexus tenha difere de um deles. Só tirar da aba as duas linhas de UFV solta
  ("Taguaí 1 (173)" e "Taguaí 2 (174)", linhas 2213-2214 da aba) faz a usina valer; não foi feito. O **nome do Fracttal** é comparado pelo `texto` sem caixa (o
  acento conta, os espaços não): espaço o `sobrepor` resolve; acento ("Taguai" × "Taguaí") é outra description no índice.
- **De-para do tempo real (20/10/2026; Levi, com o protótipo do "Modo de-para": "Boa, é isso mesmo. Implementa no tempo
  real e adapta na base o de-para").** O "Modo de-para" do Tempo real e a Base · De-para de equipamentos (telas da
  plataforma, abertas pela porta única na MESMA origem) leem e gravam a estrutura por duas rotas JSON desta tela, só
  administrador (`_tela`) e só da mesma origem (`_de_outro_site`, o GET inclusive). O livro é do Nexus (um escritor por
  livro: a troca integral sob a trava deste processo); a ponte fonte → chave continua no `nexus_depara` da plataforma, e
  o Salvar da plataforma grava primeiro aqui e depois a ponte. O contrato:
  - `GET /t/base/equipamentos/depara/estado?chaves=A|B` (ou `?usinas=93,108`) → `{ok, usinas: [{usina_id, nome,
    codigo, selo, kwp, kwp_de ("real"|"contratual"|null), chaves: [{supervisorio_id, usina_supervisorio, principal,
    substitui_aba}], cabines: [{cabine_id, nome, codigo_fracttal, potencia_kwp, potencia_regra}], inversores:
    [{inversor_id, supervisorio_id, usina_supervisorio, nome, equipamento_supervisorio, cabine_id,
    strings_esperadas_qtd, potencia_kwp, codigo_fracttal, equipamento_id, potencia_regra, fracttal_ligado_por,
    conferido_em}]}], chaves_sem_usina, usinas_fora_do_registro, gravando}`: a usina INTEIRA de cada chave, como o
    banco tem AGORA (o selo que sai daqui é o que o salvar confere; a cópia de 1 minuto de antes de uma gravação de outra
    máquina daria 409 em seguida). **Conferida pela marca do livro** (`estrutura_usina.ler_conferido`, 11/11/2026): o
    `updated_at` do /api/workbooks anda a cada gravação (a última linha às 08:57:18 de 06/11 e o livro às 08:57:21); igual
    ao da cópia, vale a cópia; diferente ou sem marca, relê o livro inteiro. A marca é lida ANTES das linhas, para a
    gravação que acontecer no meio da leitura fazer o pedido seguinte reler. Caso: a abertura da Base → De-para de
    equipamentos levava ~14 s, e 12,6 s eram os 4 pedidos a esta rota, um atrás do outro, relendo o livro inteiro cada um
    (1.932 inversores; nenhum pedido ao Fracttal: as árvores saem da foto dos ativos que a leitura do OS Creator renova
    toda noite). Prova: `tests/test_base_depara_estado_conferido.py` e 5 mutações. **Até 400 chaves e 400 usinas por
    pedido** (`MAX_ESTADO`, 11/11/2026; o salvar segue com 50, `MAX_DEPARA`): a tela pedia em lotes de 50, um atrás do
    outro, e cada pedido no servidor custa a conferência da marca (0,6 a 2,3 s no ar); a plataforma manda tudo de uma vez e,
    recusada com 400 por um Nexus de antes, volta aos lotes de 50.
    `gravando` (2ª revisão final, 21/10/2026) = há um salvar do de-para em curso neste processo (da chegada do pedido à
    resposta, `estrutura_usina.em_curso`) ou a trava do livro ocupada: no estouro de 180 s e no 502/504 do proxy o pedido
    abandonado continua aqui (o waitress serve em threads), e o estado relido na hora devolvia o selo de antes (provado com
    o `livros.publicar` segurado). A tela espera o `gravando` cair antes de concluir "está como antes". Com a gravação por
    trás (10/12/2026) o estado já é o livro da fila (o selo novo) e a trava só dura a aplicação: o `gravando` cai na hora.
  - `POST /t/base/equipamentos/depara/salvar` `{itens: [{usina_supervisorio, usina_id, selo, inversores:
    [{equipamento_supervisorio, nome, strings, cabine_codigo_fracttal, codigo_fracttal, conferido}]}]}` (o `nome` é o
    do cadastro: a tela passou a mandar na 2ª revisão de 20/10) → `{ok, usinas (o estado novo, como o GET), kwp:
    {inversor_id: kWp}, visao_mudou, erros: [], avisos: [{usina_id, usina_supervisorio, tipo, texto}], mudancas,
    cabines_excluidas: [{cabine_id, usina_id, nome}], marcacao: [{usina_id, usina_supervisorio, principal, marcada,
    fora_da_regra: [textos]}]}`. O `tipo` do aviso é curto e ESTÁVEL (`estrutura_usina.TIPOS_AVISO`: `semeada_pela_aba`,
    `nao_marcada`, `sem_potencia`, `sem_strings`, `cabine_fora_do_padrao`, `cabine_excluida`, `cabine_sem_inversores`;
    `usina_supervisorio` vazio = aviso da usina inteira); a `marcacao` diz, chave a chave conferida, se passou a valer no
    lugar da aba e por que não. Recusa `{ok: false, motivo}` e, quando a recusa é de UMA usina, também `usina_id` e
    `usina_supervisorio` da culpada (a tela tira só ela do lote e reenvia o resto, no máximo 3 vezes; antes uma recusa
    derrubava até 50 chaves sem dizer de quem era): 400 o pedido torto (código fora da dimensão ou de outro tipo, strings
    que não são inteiro maior que zero, usina fora do Registro mestre), 409 o conflito com o gravado (selo velho, chave
    de outra usina, código em outro inversor, UG de mesmo número com outro código, inversor de outra chave, sem strings
    que já cobrem o Registro, a chave fora da aba E do livro, a chave irmã da aba fora do livro), 503 o banco, a
    dimensão, a aba (para semear) ou o token fora.
  - As regras (`estrutura_usina.salvar_depara`, num só `_gravar`): **remendo**, nunca exclui o que não veio (código,
    cabine ou strings vazios no pedido = não mexe); o selo de cada usina conferido antes de mexer em qualquer uma (um
    que não confere recusa tudo); a chave liga à usina como o `ligar_supervisorio`.
  - **A chave que o livro ainda não tem nasce SEMEADA PELA ABA (2ª revisão, 20/10/2026), antes do remendo**
    (`_semear_pela_aba`, o mesmo `estrutura_da_aba` do "Ligar pela aba"): Full O&M, String Box, o nome de exibição, as
    UG e TODOS os inversores da aba com o nome, as strings e o kWp da aba. Caso: a Coração 2 (usina 77, nada no Nexus)
    nascia com Full O&M = Não, só com os inversores que leram naquela hora e com o nome do código ("Inversor 2.1" no
    lugar do "Inversor 1.1" da aba, a coluna do BD); marcada, a usina saía de trackers, PR e ocorrências e o INVERSOR04
    parado deixava de ser esperado. A semeada só é a chave da usina (`principal`) se a usina não tem uma E a aba põe a
    UFV ou as UG nela (a "Coração 2 (112)" só tem inversores; a UFV está na "Coração 2"). A cabine de mesmo nome que a
    usina já tem é a mesma; o nome de inversor que a usina já usa em outra chave ganha a chave no nome (como no "Ligar
    pela aba": na Coração 1 e 2 as duas chaves têm "Inversor 1.1", e a 2ª semeada fica com "Inversor 1.1 · Coração 2
    (112)", que difere da aba e por isso não marca). Sem a aba lida, a chave nova é recusada (503), para não nascer pela
    metade. **A chave que não está na aba NEM no livro é recusada (409, com a culpada; 2ª revisão final, 21/10/2026):** era
    a "Nova chave" da tela (o nome que a fonte manda). Ela nunca vale no lugar da aba (os leitores não a conhecem), e
    gravada virava a chave da usina (`principal`) e prendia os códigos do Fracttal nos inversores dela: na Pharma 2 (usina
    108) vazia, a "PHARMA 2 API" criava "Inversor 2.1" a "2.6" com os THPN-PHS100-INVR2.x, e a "Pharma 2" da aba com os
    mesmos códigos levava 409 para sempre (o de-para não solta código). A tela tirou a opção; a chave nova liga na Base >
    Equipamentos das usinas, à vista. **A chave da aba que é da MESMA usina e não está no livro nem no pedido recusa a
    usina** (409, `irmas_da_aba`: a usina de cada chave da aba pela regra do "Ligar pela aba", a Usina Fractall nas
    Ligações, com o livro vazio; `telas_equipamentos._irmas_da_aba`): a regra do kWp dividiria o Registro só pelas strings
    das chaves do Nexus (a Coração 2 sozinha, 250 → 812,5 kWp, e a usina somaria 6.500 nos leitores contra 3.250). Na aba
    real a Usina Fractall da "Coração 1 (111)" é "Thopen - Coração 1 - SC", que as Ligações não têm: lá quem pega é a
    tela (as duas plantas estão na `pv`, e ela pede para salvar juntas). Medido com as Ligações reais: nenhuma das 66
    usinas da medida abaixo é recusada por isto.
  - **O inversor** se acha pela chave + nome no supervisório; sem ele, pelo NOME dentro da usina (o `nome` do pedido,
    senão o da aba para a chave e o nome no supervisório): o achado SEM nome no supervisório ganha o do pedido (os 214
    da aba de 13/10 sem ele, a Aquiraz 1 entre eles); o achado em OUTRA chave da usina recusa a usina (409, "o de-para
    dele é por essa chave": a Cambé pela chave de exibição "Cambé", com os inversores na "Cambé (85)"); o achado na
    mesma chave com OUTRO nome no supervisório também recusa (409: trocar o nome no supervisório é na Base > Equipamentos,
    à vista). Sem nenhum, o novo nasce com o `nome` do pedido, senão o da aba, e só então o "Inversor N.M" do código (o
    número do CÓDIGO, nunca da descrição: pela descrição com a marca, 2,2% de acerto na frota). O nome do que já existe
    NUNCA muda (decisão 5: é a coluna do BD).
  - **Só vale no lugar da aba o que difere da aba APENAS pela regra (2ª revisão, 20/10/2026; a decisão 1 do Levi era
    marcar toda chave salva, e a revisão provou o estrago na Coração 2 e no que a tela Equipamentos já listava: 103 de
    263 chaves diferentes em 13/10).** Depois do remendo, cada chave do pedido ainda não marcada é comparada com a aba
    (`comparar_chave`, que dá cada diferença com o `tipo`) e só marca se TODA diferença for da regra (`fora_da_regra`):
    as strings corretas; o kWp de inversor e de cabine que a regra calculou (linhagem `real_por_string`/
    `contratual_por_string`); a cabine pela CABN (a cabine que só o Nexus tem e a do inversor que mudou de UG têm o
    código; a UG que só a aba tem vale quando todas as UG vivas já são CABN); a potência da UFV quando vem do Registro
    mestre e o "N de Inversores" da UFV, que o Nexus conta (com a aba real a "Itajá" tem 2.596,16 × 2.596,0 e "—" × 8:
    só marca por isto); e o "Código Fracttal" (que a comparação nem olha). **Desde 27/11/2026 (a fonte única, acima) a
    regra é a inversa:** toda diferença de cadastro vale pelo Nexus, e só a de `SEGURA_SEMPRE` (o inversor que só a aba
    tem, o nome no Fracttal, o nome de exibição) e o kWp que o Nexus não tem GRAVAM a estrutura, NÃO marcam e vão nos
    avisos (`nao_marcada`: "não vale no lugar da aba porque: ..."). Até 27/11 o Full O&M, o String Box, o nome do
    inversor, o cliente, o inversor só do Nexus, a chave fora da aba e a UFV em outra chave também seguravam. A chave já
    marcada não é mais conferida (fica marcada, menos no caso da usina segura abaixo). A aba que não se leu (a rota manda
    `None`) não marca nada.
    **A usina vale por INTEIRO ou nada (2ª revisão final e 3ª revisão, 21/10/2026; `_marcar`):** todas as chaves da usina
    que ainda seguem com a aba são conferidas JUNTAS (as do pedido, a da UFV e das cabines e as outras com inversor no
    Nexus ou na aba) e só marcam se TODAS passarem, **sem exceção**; a que não passa segura as outras (`nao_marcada` com
    "“X”, da mesma usina, não vale(m) no lugar da aba, e a usina vale por inteiro ou nada", e um aviso da usina com
    quanto os leitores somariam se só as outras marcassem). Por quê: a regra recalcula o kWp da usina inteira, e marcar
    só parte deixava os leitores misturando a UFV e as UG do Nexus com inversores da aba (a Assis só com a Skid 1: UFV
    6.296 e inversores 6.446,0, +2,4%; a Rodrigues II: 2.116,8 × 2.339,4; a "Itajá" marcada sozinha com a UG 01 excluída
    e os inversores da Itaja 1, da aba, apontando para ela). Até a 3ª revisão a chave do pedido IGUAL à aba marcava
    sozinha ("os leitores não mudam com ela"), e era a porta do estado parcial: a Itaja 2 marcada sozinha e, no Salvar
    seguinte da Itaja 1 com 20 strings, levando 316,18 por inversor aos leitores (2.596 ÷ 156 × 19) ao lado da UG 02 da
    aba com 1.298,08. **A já marcada numa usina que fica segura:** se este Salvar mudou a visão dela (o que ela leva aos
    leitores, linha a linha contra a do começo do Salvar), ela VOLTA para a aba (`substitui_aba = 0`, aviso
    `nao_marcada` "valia no lugar da aba e voltou para a aba: este Salvar mudou o que ela leva aos leitores..."; na
    `marcacao`, `marcada: false`); é a mesma mistura pela outra porta (a chave marcada na Base > Equipamentos, ou a
    principal marcada sozinha antes desta regra). Se a visão dela não mudou, fica como está (tirá-la mudaria os leitores
    sem motivo). Na Itajá salvando só a Itaja 1, as três marcam (a Itaja 2 é conferida junto). A chave da UFV, que não é
    planta da API PV, entra sempre na conferência: sem ela a UG com o código da CABN e o kWp da soma ficariam fora dos
    leitores.
  - **Cabine = sempre a CABN do Fracttal** (decisão 2): "UG NN" pelo número da CABN (CABN2 → UG 02; o nome segue "UG"
    porque os leitores só reconhecem cabine assim); adota a UG de mesmo número ainda sem código (a da aba), cria se não
    houver; a UG de mesmo número com OUTRO código recusa a usina (Ipixuna do Pará, usina 56: a Santa Cecilia 1 é
    IPX100-CABN1 e a 2 é 2C-IPX100-CABN1, duas árvores no Fracttal, as duas "UG 01"). **A cabine SEM código do Fracttal
    e sem inversor no Nexus sai, a cada Salvar da usina (ajuste B; 3ª revisão: não só a que este Salvar esvaziou):**
    exclusão lógica (`excluido = sim`, conta nas `mudancas`, vai em `cabines_excluidas` e no aviso `cabine_excluida`).
    Pharma II: os inversores vão para a UG 02 da THPN-PHS100-CABN2 e a UG 01 da aba sai. **O guarda da cabine órfã**
    (21/10/2026), com a chave da UFV e das cabines no lugar da aba: (1) a UG para a qual uma chave que segue com a aba
    ainda aponta na aba ("Equipamento Parente") fica, com o aviso `cabine_sem_inversores` (sem ela os inversores dessa
    chave ficariam numa UG que os leitores não têm), e sai no Salvar em que nenhuma chave que segue com a aba apontar
    mais para ela; até a 3ª revisão só a recém-esvaziada era olhada, e a UG 01 da Itajá que o guarda segurou ficava no
    Nexus para sempre, indo aos leitores vazia e com o kWp antigo depois que a Itaja 1 passava a valer. (2) Com a chave da
    UFV JÁ valendo no começo do Salvar, mover de cabine os inversores de uma chave que seguia e segue com a aba **recusa a
    usina** (409, com a culpada: "a chave da UFV vale no lugar da aba e “X” segue com a aba: mover os inversores de “X”
    de cabine deixaria a UFV e as UG dos leitores sem fechar; acerte “X” ou salve as chaves juntas"): a "Itajá" marcada
    na Base e a Itaja 1 (Full O&M diferente na aba) levada para a CABN2 deixava a UG 02 com 2.596 kWp nos leitores e só
    os 1.298,08 da Itaja 2 apontando para ela. Com a Itaja 1 acertada, o mesmo Salvar marca as três e a UG 01 sai. Por
    quê, leitor a leitor: na **disponibilidade** da plataforma (`plataforma/disponibilidade.py`,
    `montar_catalogo`) toda linha UG entra em `ugs`, com kWp ou sem, e `n_cab` conta; a UG 01 vazia daria 2 cabines à
    Pharma II e desligaria a régua "site agrupado com 1 cabine por usina → a Cabine N é a usina N"
    (`disponibilidade.py:415`; a THPN-PHS100 é um site só para as Pharmas 2, 3 e 4); a cascata por inversor usa o
    "Equipamento Parente" e não muda. O **gêmeo** só usa a UG como agrupador quando a usina não tem UFV (a visão sempre
    tem). A cabine COM código do Fracttal (uma CABN) nunca sai por este caminho: fica, com o aviso
    `cabine_sem_inversores`. **Cabine cujo nome não é "UG NN"** (a "UFV" da Aparecida do Taboado, usina 11, e a "PEI" da
    usina 85, vindas do "Equipamento Parente" da aba no "Ligar pela aba") fica fora da conta do kWp e NÃO sai como linha
    de UG na visão (`visao_da_usina`): uma linha de Equipamento "UFV" com o kWp dela (458) seria lida pela plataforma e
    pelas Falhas como a usina (2.422); aviso `cabine_fora_do_padrao`. O inversor dela segue com o "Equipamento Parente"
    que tem.
  - **Ativo do Fracttal:** o `equipamento_id` é DERIVADO do código no servidor (`equipamento.equipamento_id`), nunca o do
    pedido, e o código tem de ser membro da `dim_equipamento` (o THPN-PHS100, sem usina na dimensão, é membro e liga);
    a dimensão com outro ID para o código recusa. O ativo renomeado no Fracttal aparece uma vez nas listas, com o código de
    hoje (`dimensao()["por_usina"]`), e o código antigo já gravado segue valendo (`por_codigo`, 25/12/2026). Inversor só INVRn.m, cabine só CABNn. Um código num inversor vivo só
    da frota, conferido depois de aplicar (a troca entre dois inversores passa; a culpada é a usina que o recebeu).
  - **kWp, a regra do Levi, na usina INTEIRA** (todos os inversores vivos, não só os do pedido: na Itajá, só a Itaja 1
    daria 649 kWp por inversor em vez de 324,5): kWp do Registro mestre (`potencia_real` × 1.000; sem a real, a
    contratual, decisão 3 alterada em 20/10) ÷ Σ strings corretas × strings do inversor, inclusive o kWp que era
    `informada`; a cabine = a soma dos inversores dela, dos valores sem arredondar (a Pharma II fecha 990,0). O Registro
    divergente da aba (Linhares 1 ×3,19, Diamantino ×0,5, Coração, Assis 6.296 contra 6.483,4) NÃO muda a regra: o
    Levi decidiu "aplica direto", e a tela mostra "kWp de hoje → novo". Nunca 0 nem vazio por cima de dado:
    - **sem a real E sem a contratual**, o kWp e a linhagem ficam COMO ESTAVAM, com o aviso `sem_potencia` (até a 2ª
      revisão viravam branco na usina inteira, o digitado à mão inclusive, e a chave marcada perdia o kWp nos leitores);
    - **o inversor vivo sem strings corretas** guarda o kWp de antes, e esse kWp é DESCONTADO do Registro antes de
      dividir pelos que têm strings: a usina continua somando o Registro (aviso `sem_strings`, com os nomes e o kWp de
      cada um). Sem o desconto a Sapopema, com 2 dos 20 sem strings, ia a 3.515,6 kWp contra 3.196 (+10%); com ele, os
      18 ficam com (3.196 − 319,6) ÷ 288 × 16 = 159,8 e a usina soma 3.196,0. Se o descontado já cobre o Registro, a
      usina é recusada (409, não sobra kWp). A tela faz a MESMA conta (`plataforma/static/depara_tabela.js`).
    O kWp e a origem vêm do `_usinas` da tela (o Registro DESTA máquina: o servidor e o PC podem divergir até o
    Publicar, ver "dois donos" acima).
  - **Conferido:** `fracttal_ligado_por` = `conferido` ou `sugestao` (com código; sem código, vazio); `conferido_em` =
    a hora (UTC) da 1ª vez com aquele código (conferir de novo não muda nada; desconferir apaga).
  - A visão leva o "Código Fracttal" (inversor e UG) depois dos IDs; os leitores de fora (a plataforma
    `estrutura_nexus.py`, o gêmeo, o coletor) mudam no mesmo trabalho, e o `sobrepor` herda a grafia da aba (acima). O
    "Usina Fractall" da visão sai COMO as Ligações o escrevem (só sem as pontas, nunca com o `texto`: 21/10/2026, a Belo
    Jardim acima).
  - **Prova:** `tests/test_base_equipamentos_depara.py` (51 casos; os 3 da 3ª revisão de 21/10, que falham no código
    de antes: a "Itajá" já valendo e a Itaja 1 movida de cabine recusada com 409 (e, acertada, as três marcam e a UG 01
    sai), a UG vazia que o guarda segurou saindo quando a Itaja 1 passa a valer, a Itaja 2 já marcada voltando para a aba
    quando o Salvar da Itaja 1 muda a visão dela (e ficando quando não muda); e a diferença fora da regra sem a exceção
    da chave igual à aba. Os 11 da 2ª revisão final: a Nova chave
    recusada e a chave da aba que passa com os mesmos códigos, a Assis só com a Skid 1 conferida inteira e os leitores
    fechando, a Assis segura pela Skid 3, a Rodrigues II segura pela principal, a Itajá sem a cabine órfã,
    a Coração 2 recusada sem a irmã e as duas juntas, a Belo Jardim (os dois nomes) e o acento, a
    Taguaí, o `gravando` durante e antes da trava; e 12 mutações, cada regra nova quebrada de propósito derruba um teste:
    `scratchpad/depara/r3/mutar_r3.py`. Os 38 de antes: a regra na Itajá e na Pharma II, a contratual na
    Aquiraz 1 semeada, o kWp que fica sem as duas potências, o desconto dos sem strings e a recusa quando não sobra, a
    cabine "UFV" fora da conta e da visão, o remendo, o Conferido, a Coração 2 semeada pela aba com os 4 inversores e o
    nome da aba, a aba não lida, o nome do inversor novo pelo pedido e pela aba, o casar pelo nome sem o nome no
    supervisório, o inversor de outra chave, as três chaves da Itajá marcadas, a diferença fora da regra que grava e não
    marca — desde 27/11/2026 o nome no Fracttal, o inversor só da aba e a exibição; o cliente, o Full O&M e o nome do
    inversor, que agora marcam, em `test_a_diferenca_de_cadastro_ja_nao_segura_vale_o_nexus` —, o inversor só do Nexus
    (que agora vale), a trava da usina pela soma das chaves e pelos inversores
    (`test_a_trava_do_kwp_da_usina_soma_as_chaves_e_confere_os_inversores_sem_o_registro`), a Rodrigues II segura pela
    "Rodrigues 2" que dobraria, a já marcada que fica, a CABN vazia que
    fica, o `fora_da_regra` pelo tipo, as recusas com a culpada, o código num inversor só, a comparação que ignora a
    coluna, o `sobrepor` que herda a grafia na Assis Skid 1 com os mapas da plataforma pela chave da API, a linhagem da
    tela, colunas no fim, só admin e mesma origem) e 17 mutações da 2ª rodada (cada regra nova quebrada de propósito
    derruba um teste). **Com o dado real, em memória** (a cópia do banco por GET de 20/10 e a aba real
    `BD_Performance_copia.xlsx`; nada gravado fora; script e saída em `scratchpad/depara/r2_nexus/prova_r2*` e, com as
    regras de 21/10, `scratchpad/depara/r3/medida_r3*`): Itajá 8 ×
    324,5 = 2.596,0, UG 01/02 1.298,0 com a CABN e as TRÊS chaves marcadas; salvar de novo = 0 mudanças, 0 gravações; os
    1.924 inversores das outras usinas sem nenhum valor diferente. Pharma II 4 × 169,024 + 2 × 156,951, UG 02 990,0, UG
    01 excluída, marcada. Coração 2 semeada (Full O&M Sim, 4 inversores "Inversor 1.x", o INVERSOR04 com 20 strings,
    812,5 kWp pela regra) e NÃO marcada: o nome no Fracttal da aba é vazio e o das Ligações é "Thopen - Coração 1 e 2 -
    SC". Assis Skid 1 marcada e, pela chave da API (espaço duplo), ESPERADO_INV, EQUIP_NAMES, USINA_DISPLAY,
    EQUIP_PARENTE e FULL_OM iguais a antes, POWER_INV com o kWp da regra (323,4 → 314,052: o Registro tem a contratual
    6.296) e o FRAC_COD_INV novo; pela grafia do Nexus, nada. Sapopema marcada, soma 3.196,0. Aquiraz 1: os 10 ganham o
    nome no supervisório pelo nome do cadastro e 326 kWp (contratual), e a chave NÃO marca (a aba não tem o nome no
    supervisório: a comparação vê 10 inversores de cada lado). **Medida da marca nas fontes da API PV** (pv, semp,
    alveslima, 2capi: as 130 plantas do levantamento salvas como a tela mandaria, com o nome do cadastro, as strings do
    Nexus ou da aba, o código e a CABN verdadeiros e Conferido; regras de 21/10, com as Ligações reais): 119 chaves do
    pedido em 66 usinas; **84 marcadas, 23 não (diferença própria), 6 seguras pela usina, 6 recusadas**; fora do pedido,
    as 43 chaves da UFV conferidas e 32 marcadas; 48 usinas inteiras no lugar da aba, 15 sem nenhuma chave marcada, e
    **0 no estado misto** (eram 6: Junco, Parelhas, Rodrigues I, Saturnino 1, Senador Elói I, Tanabi, com a UFV do Nexus e
    inversores da aba). Na 2ª rodada (as regras de 20/10) eram 92 marcadas, 21 não e 6 recusadas, com 39 das 43 da UFV
    marcadas. A 3ª revisão (sem a exceção da chave igual à aba, a volta da já marcada, o 409 e a limpeza das UG vazias)
    não muda a medida (84/23/6/6, 0 misto, nenhum 409 novo): o banco de 20/10 não tem chave marcada. A limpeza tira 18
    cabines contra 17: a mais é a UG 01 da Nova Londrina 2 (usina 103), vazia e sem código já antes do Salvar, e nenhum
    inversor da aba aponta para ela (os 10 estão na UG 02). Por que não: inversor só no Nexus 10 (o "(OLD)", "Cancelado", "xxxx" que a API ainda lista: a tela tem o
    "deixar de fora"), nome no Fracttal 6 (Brodowski "(sem Classificação 1) BWK100" nas Ligações, Coração, Santo Antônio
    da Platina), a UG que só a aba tem 5 (Ouro Branco 1 a 5), o nome de exibição 2 (Taguaí 1 e 2, a regra nova), nome do
    inversor 1 (Coração 2, o "· chave"), a cabine só no Nexus 1, a UFV em outra chave 1. As seguras: Junco 2.1 a 2.3 (pela
    Junco 1), Primavera 2 (116) (pela "Primavera 2"), Rodrigues 2.2 e 2.3 (pela 2.1). A Belo Jardim marca e os leitores
    seguem com "Thopen - Belo Jardim  1 - PE" (espaço duplo). As recusadas: Ipixuna do Pará (as duas CABN1, 3 chaves), Jucurutu (o "INVERSOR01 - OLD" da fonte casa com o de outra
    chave, 2) e Pharma 2 pela grafia da fonte de 20/10 ("Inversor 1.1" contra o "INVERSOR01" gravado, 1). Fora da conta: 4
    plantas sem chave na aba (a tela pede a escolha: Itaja 1/2 (228/229), Pharma 3/4) e 2 usinas com código repetido
    (Embu Guaçu, Indaiatuba: pendência "inversor repetido" na tela). **Gravar em produção é com o OK do Levi**; a
    Pharmas espera a foto do Fracttal renovada (PHS100 × PHS200/300/400, `nexus/dados/CLAUDE.md`).
- **Provas (13/10):** `tests/test_base_equipamentos.py` (20, entre eles a usina montada igual à aba: a comparação diz
  igual e `agrupar_aba(sobrepor(aba, visão)) == agrupar_aba(aba)`); na plataforma, `tests/test_estrutura_nexus.py` (os 13
  mapas do cadastro iguais com a estrutura igual à aba, e a esperada acompanha o Nexus quando muda); no gêmeo e no
  coletor, os testes de cada um. Com dado real, numa cópia (5071) com o banco só na memória: a **Altair** (6 chaves, 5
  cabines, 40 inversores) pelo Trazer da aba deu "igual à aba" nas 6 e, com as 6 no lugar da aba (46 linhas na visão), o
  cadastro da plataforma carregado com a aba real ficou com os **13 mapas iguais** (a UFV difere em 5e-12 kWp: a aba guarda
  o resultado de uma fórmula, o Nexus usa a potência real do Registro mestre).
- **Só administrador** (o Registro mestre e a gravação no banco; `_tela`); os POST só da própria página
  (`_de_outro_site`). Prova: `tests/test_base_equipamentos.py` (a aba agrupada, chave de uma usina só, desligar sem
  apagar inversor, criar/atualizar/excluir com ID que não volta, as recusas sem gravar nada, selo, sem token e banco
  fora, regra 8, ativos, a tela, a decisão do Fracttal pelas Ligações, catálogo e menu). Conferido em 13/10 numa cópia
  (5071) com o Registro, o Fracttal das Ligações e o banco reais para LER e a gravação só na memória de um proxy (o livro
  no banco é para sempre): Araputanga 1 de ponta a ponta (chave pela sugestão, Trazer da aba: 1 cabine, 10 inversores e
  236 strings, potência fechando com a real, os 10 ativos pelo nome, salvar duas vezes = "Nada mudou") e Ipixuna do
  Pará 1 à mão (chave digitada, 2 cabines, 8 inversores gerados, distribuir fechando 6.804 kWp, nome repetido recusado),
  no celular sem rolagem lateral e no tema claro.

## Metas das usinas (protótipo de 25/11/2026; `/t/base/metas`, `torres/base/metas_tela.py`, `performance/metas_pvsyst.py`)

Levi, 24/11/2026: "É por eles [os PVsyst] que a gente preenche as metas [...] das usinas que não são da Thopen [...] a
ideia seria a gente anexar esses PVSys e já preencher automático na meta". Nasceu na Performance e veio para a Base no
mesmo dia ("metas das usinas tem que estar na parte de base"); `/t/performance/metas...` responde 308 para cá.

- **As usinas são as do Registro mestre** (Levi: "essas usinas [...] são de acordo com o registro mestre"), menos as da
  Thopen (a Thopen manda a própria meta, no banco): 164 em 25/11/2026. A lista se DIGITA (`<input list>` + `<datalist>`,
  regra de ouro do Levi: "Sempre que for fazer [...] um filtro, ele tem que ser digitável"), e o que se digita filtra as
  listas de baixo (28/11/2026, "Quero a opção de filtrar por usina"). **Sem o campo do Ano** desde 28/11/2026 ("Esse filtro
  de ano em metas das usinas nem faz sentido"): abre a meta do ano de agora (sem ela, a do próximo ano que tiver), e o
  Salvar grava nesse ano. Nome repetido entre clientes ganha o cliente no rótulo.
- **Sem meta no ano (28/11/2026**, Levi: "mostrar as UFVs sem metas atualmente para que passamos ir atrás de pegar o PV
  Syst mas de uma forma visualmente boa"): `metas_tela.sem_meta` (nem salva no Nexus nem na Info Mensal no ano de agora),
  a barra por situação (em operação, aguardando liberação, a mobilizar, finalizada) e, numa caixa só, uma linha por
  cliente (o com mais usinas em operação sem meta primeiro) com as usinas em etiquetas, as em operação primeiro; a
  etiqueta abre a usina em cima, pronta para o Anexar PVsyst. Sem a Info Mensal (o banco fora), a lista não aparece e a
  tela diz por quê. Medido em 28/11/2026: 113 de 164 sem meta em 2026 (51 em operação, 6 aguardando, 56 a mobilizar). O kWp da conferência é o do Registro mestre (o real; sem ele, o contratual).
- **A meta de agora** (o que a tabela mostra, em valores limpos): a salva no Nexus para a usina e o ano; sem ela, a da aba
  Info Mensal do BD_Performance; sem as duas, vazia. A linha da Info Mensal casa pelo nome (`chave_nome`: sem acento,
  romano = número) ou, sem ele, pelo nome da usina em Base > Equipamentos (a "Usina" das chaves dela), se for um só. Medido
  em 25/11/2026: 23 pelo nome, 27 pelos Equipamentos (Ibirapuã 1 = "Ibirapuã I", Matões 100 = "MTS100"); as outras 114 não
  têm meta na aba (Faro, Elis, as que vão mobilizar). A tela diz a linha quando o nome difere. Lida uma vez, 10 min.
- **Editar** abre as células, do tamanho do número (Levi, vendo as caixas abertas com o valor miúdo embaixo: "é mais fácil
  ter um botão de editar"). Digita-se em pt-BR, PR em %; colar do Excel (tabulação/quebra) espalha para a direita e para
  baixo; texto que não é número fica como estava e é dito. O que muda contra a meta de agora fica com borda (e "Antes: X"
  no título) e conta "N valores a salvar". Cancelar volta à meta de agora.
- **Anexar PVsyst**: lê "Balances and main results" e o resumo P50/P70/P90 (kWh ou MWh: Iramaia II vem em kWh, Gravatá em
  MWh) e abre a tabela já para editar. A usina é a do projeto/arquivo quando clara (o PDF da Iramaia anexado com outra
  usina aberta vai para a Iramaia, e a tela diz); sem ela, a que estava aberta. A conta: P50 = E_Grid; P90 = P50 × (P90 ÷
  P50 do ano); P75 = P50 − (P50 − P90) × 0,6745 ÷ 1,2816; PR do mês; IPOA = GlobInc; GHI = GlobHor (ano 1, sem degradação;
  sem P90 no relatório, P90 e P75 vazios). kWp do PVsyst > 5% fora do Registro mestre pede confirmação no Salvar.
- **Salvar**: o P50 é obrigatório nos 12 meses. Cada Salvar entra no registro: quem, quando, origem ("PVsyst", "PVsyst
  editado", "Info Mensal" salva sem mexer, "manual") e cada valor de quanto para quanto; na 1ª vez, contra a meta que a
  tela mostrava (a da Info Mensal). A lista "Metas salvas" mostra o registro legível ("mar · PR 82,0% → 75,0%").
- **Onde fica**: `<pasta de dados>/metas_pvsyst/metas.json` (`{"versao": 2, "metas": {"<usina_id>|<ano>": ...}}`) +
  `pdf/<sha>.pdf`. O 1º formato (por nome, das 01:40 à ida para a Base) é lido sem o Abrir e não se perde. NÃO é livro
  do banco (livro é para sempre: o formato espera a validação); a Sala de controle e o Gerencial seguem com a Info Mensal.
- **O PVsyst em outra língua** (08/12/2026, Levi, com o da Nova Ipixuna 1: "a seção chama Balanços e resultados
  principais [...] tem que ser flexível para esses casos"). Os nomes das colunas (GlobHor … E_Grid) o PVsyst não traduz;
  os títulos e rótulos, sim: o leitor aceita inglês, português, espanhol e francês (o título da tabela, "Projeto:",
  "Potência sistema:", "Data da simulação:", "Índice de perf. PR", "Energia produzida (P50)", "Localização geográfica") e,
  sem o título, acha a tabela pelo cabeçalho das colunas. O relatório em português escreve a energia do resumo em GWh com 2
  casas e a simulada sem nenhuma ("7 GWh/ano"): vale o mais preciso entre a energia escrita e a produção específica × kWp
  (`_meia_casa`). Ele traz também a "(Sim.)": a conferência diz se a soma dos meses bate com ela, e o P50 que não bate vem
  com quanto (a Nova Ipixuna 1, lida nesta data: soma 6.524 MWh = simulada 6.521,6; P50 6.848,2, 5% acima; a meta usa a
  simulação mês a mês como P50, a regra de 25/11). O projeto que cabe igual em duas usinas ("A0258 - NOVA IPIXUNA" na
  Nova Ipixuna 1 e na 2) não escolhe: vale a usina aberta; o código do integrador ("A0258") sai do nome.
- **Todas as usinas** (08/12/2026, Levi: depois de clicar numa usina "não consigo voltar à visão inicial com todos os
  clientes e UFVs"): abrir a usina escreve o nome dela no campo, e o campo filtra as listas de baixo. O botão fecha a usina,
  limpa o campo (as listas voltam inteiras) e tira a usina do endereço.
- Prova: `tests/test_performance_metas_pvsyst_25_11.py` (Registro mestre e Info Mensal de mentira; o texto do PDF dublado) e
  `tests/test_base_metas_pvsyst_pt_e_voltar_08_12.py` (o relatório em português e o metas.js num DOM de mentira no node).

## As listas montadas uma vez por versão (`telas._lista`, `cadastro/_lista_linhas.html`; 19/10/2026)

Levi, 19/10/2026: "faça 2 e 3" (o Registro mestre entre os pesos do Nexus). O Registro mestre são ~300 usinas x 53
colunas (a maioria escondida: o seletor de colunas mostra sem recarregar), e a página tinha 1,3 MB e gastava 0,31 a
0,42 s de processador a cada visita no PC, para a mesma tabela.

- As linhas de toda lista do cadastro (Registro mestre, Clientes, Equipes, Regiões de campo, Colaboradores) saem do
  `_lista_linhas.html` e ficam guardadas (`_LINHAS_PRONTAS`, as últimas 40) pela chave: o arquivo do armazém e a marca
  dele (muda a cada gravação, inclusive por fora do Nexus), a lista, o dia (os avisos olham a data), a busca, os filtros,
  as colunas à vista e a raiz do endereço. Gravou, a próxima visita monta de novo.
- Sem o espaço em branco entre as células e sem o `class=""` vazio: a mesma tabela, 936 KB.
- Depois: 0,02 a 0,03 s por visita. Prova: `tests/test_pcm_e_registro_leves_19_10.py` (montadas uma vez; outra busca e
  outras colunas, outra chave; gravou, monta de novo).

## O livro de acessos das usinas (`acessos_planilha.py`, `acessos_usina.py`; 14/12/2026)

Levi, 14/12/2026, com o esboço da aba Início → Usinas: "ainda não tá aparecendo as senhas [...] AnyDesk, essas coisas. É
importante a gente ter isso"; e, ao aprovar: "se for armazenar essa planilha senhas em algum lugar, deixe no formato
compactado para não ocupar tanto espaço. A última vez que o Claude fez isso, ele botou em formato Excel e estava pesando
pra caramba. Pode até criar um book de senhas, pode até usar como base de dados, e aí eu vou subir na planilha senhas
para atualizando".

**Quem escreve segue sendo o COS, na planilha dele** ("Senhas", 10.COS › Documentos Estruturais). O administrador a envia
pela aba (Início → Usinas → Livro de acessos): **Conferir** mostra o que entraria (contagens e nomes, nunca senha) e
**Gravar** troca o livro. O arquivo é lido na memória e descartado: nunca fica guardado, nem no disco nem no banco.

**A planilha é lida pelo cabeçalho** (`acessos_planilha.ler`), e não pela posição (cada aba começa numa coluna): o bloco
de PORTAIS (PLATAFORMA | USUÁRIO | SENHA | IP ou LINK | OBS, com o rótulo à esquerda) e o bloco POR USINA (UFV ou COMANDO
REMOTO | ANYDESK | ANYDESK(SENHA) | COMANDO REMOTO | PC LOCAL(...) | LOGGER(...) | OBS). Regras: aba escondida não entra
(a "Planilha1" é a versão antiga em texto livre: 198 das 214 senhas dela estão nas abas à vista); o que está em coluna
sem cabeçalho conhecido e a OBS inteira vão à `nota`, que é segredo como a senha (a OBS traz senha no meio do texto);
"Sem comando remoto" é a informação, e não a senha; a aba sem cabeçalho (a "SUP") entra em blocos de 3 linhas ou mais;
a tabelinha no meio da aba com o cabeçalho dela (SENHA mais IP, LINK ou USUÁRIO na mesma linha: "Navegador | IP | USUARIO
| SENHA" na aba Axis) abre um bloco novo, e o texto à esquerda do cabeçalho vira o nome do acesso (sem isto o IP saía
como ID de AnyDesk, o usuário como senha, e o cabeçalho virava um acesso: 6 linhas erradas); na coluna de link vale o
endereço do hiperlink (http ou https), e não o texto que a célula mostra ("Fusion Solar" em 30 células).
Medido no arquivo de 14/12/2026: 16 abas, 363 acessos, 317 com senha.

**No banco, compacto e cifrado** (regra 8: a API tem leitura aberta):
- `nexus_acessos_usina · dim_pacote_acesso`: **1 linha = 1 aba da planilha**, com todos os acessos dela num texto só:
  JSON enxuto (listas, sem o nome do campo a cada linha), zlib, base85 e a cifra ESTÁVEL do Cofre, presa ao `pacote_id`.
  16 linhas e 17 KB para os 363 acessos (o .xlsx tem 84 KB; uma linha por acesso daria mais que o dobro). Por aba, e
  não o livro numa linha só, porque a cifra estável faz a aba que não mudou sair igual: a API não guarda versão nova dela, e
  a mesma planilha enviada duas vezes não grava nada. Em claro só o `pacote_id` (sha1 do nome da aba), a data, o
  `cliente_id`, as contagens e o código de quem enviou. A linha da planilha não entra no texto (uma linha inserida no
  alto mudaria tudo sem mudar acesso nenhum);
- `nexus_senhas_vistas · fato_senha_vista`: **1 linha = 1 senha mostrada a 1 pessoa**, só cresce. Quem viu e o nome do
  acesso vão cifrados; em claro o `pessoa_hmac`, a `usina_id` da ficha, o `cliente_id` e o `pacote_id`.

**Onde cada acesso aparece** (`_distribuir`; a ligação é feita na LEITURA, pelo nome que a planilha escreve: corrigiu o
nome no cadastro ou no de-para, o acesso liga sozinho, sem novo envio):
1. o nome liga a uma usina MOBILIZADA → é da usina. `ligar`: o nome inteiro pela regra do cadastro (`Nomes.usina`); sem o
   que vem depois de " - " e entre parênteses; a lista no fim do nome ("Nova Londrina 1 e 2" liga às duas); e, entre as
   usinas do CLIENTE da aba, a de mesma base cujo número bate ou falta num dos lados ("Tucano" são a Tucano 1 e a 2;
   "Guatambu 1,2,3 e 4" é a "Guatambu 1 a 4" do cadastro; "Córrego do Sapucaia 1 e 2" é a "Córrego de Sapucaia"), ou a
   ÚNICA cujo nome começa pela base ("Ipixuna" é a "Ipixuna do Pará 1");
   **os paralelos (21/12/2026)**, porque a ficha da Boa Esperança do Sul dizia que a planilha não tinha nada dela e a
   planilha escreve "Boa Esperança do Sul IA" e "IB" (Levi: "muitas vezes o nome vai estar diferente [...] fazendo
   adaptações dá para fazer de-para bonitinho"). Entre as usinas do cliente, comparando com o nome do cadastro E os
   apelidos do de-para (`SISTEMAS_APELIDO`: as abas e os nomes dos BDs e o plant_id da Plataforma; o do Fracttal não,
   "Thopen - X - UF" sem o resto é "Thopen" e casaria com tudo; código como "UFV-011" não conta), sempre UM candidato:
   o equipamento no fim sai ("Ibirapuã 1 CFTV"); o nome sem espaço ("PE II" é o "PEII" da Petrolina 2; "Dermeval Lobão"
   é o plant_id "dermeval_lobao" da Demerval Lobão 1); a abreviação ("Assis CH 1,2,3,4 e 5" é a Assis Chateaubriand, a
   dos 5 plant_id); o nome da usina dentro do texto, com duas palavras ou 8 letras ao menos ("ABC Morada Nova"); e a
   letra do bloco ("Santarém IA") só quando o cliente tem UMA usina com essa base (com a Santarém 1 e a 2 separadas no
   cadastro, não dá para saber de qual é o "IB", e não liga). O espaço que não é o comum (o cadastro escreve
   "Assis\xa0Chateaubriand") vira espaço no `_norm`;
2. não ligou, é do bloco de portais e a aba tem cliente (o nome do cliente está no nome ou no título da aba) → é do
   cliente, e aparece na ficha de todas as usinas dele. O cliente sem usina mobilizada não tem ficha onde aparecer, e os
   portais dele ficam soltos (a Sal Energia, com 5, na prova de 14/12/2026 com a planilha real). Na aba SEM cliente (a
   OmniSmart), o portal que diz os clientes ("Mesa Operacional 1 (Athon, 2C, Axis, Greenyellow e Ultragás)") vale para
   cada um deles (`clientes_do_texto`: o nome igual, o que começa o pedaço, ou o parecido, 0,85: "Ultragás" é a Ultragaz),
   com a aba e o rótulo de origem;
3. o resto fica SOLTO, à vista no pé da aba ("Acessos sem usina ligada"): nada some e nada é chutado. Em 14/12/2026:
   dos 363 acessos, 283 em usina (106 das 146 usinas com acesso próprio), 41 de cliente e 39 soltos (usina ainda não
   mobilizada, nome com erro de digitação como "Dermeval", as mesas do OmniSmart, os portais da Sal Energia). Com os
   paralelos, medido com a planilha de 21/12/2026 (368 acessos): de 106 para 111 usinas com acesso próprio (a Boa
   Esperança do Sul, a Santarem, a Assis Chateaubriand, a Demerval Lobão 1 e a Morada Nova; a Petrolina 2 e 3 e as
   Ibirapuã ganharam os que faltavam), 310 → 340 acessos em usina e 43 → 20 soltos; os 20 são de usina não mobilizada
   (Aruanã, Pacaembu, Nova Iguaçu, Colares), da SUP e da Sal Energia. Nenhuma usina perdeu acesso. A prova confere que
   os três somam o total, sem acesso em dois lugares.

**O "Mostrar"** (`revelar` + `registrar_vista`). Desde 21/12/2026 não há mais um botão por senha: o bloco Acessos e
senhas da ficha abre fechado e, aberto, pede TODAS as dele num pedido só (vários `ref`, até 200), cada uma com o botão de
copiar (Levi: "deixa recolhido. Se a pessoa quiser, ela expande e já mostra. E aí é possível copiar [...] como são
acessos de planilhas públicas que a empresa toda tem [...] que não fique exposto no GitHub público"). O livro segue só
cifrado no banco (nada da planilha no repositório, nem nos testes) e cada senha mostrada segue com a sua linha de quem
viu; uma referência torta recusa o pedido inteiro. A referência do acesso é `pacote.posição.marca`; a marca é a impressão
do acesso sem a senha, e a página aberta antes de um envio que mudou a aba é recusada ("recarregue"), em vez de receber a
senha de outro acesso. A linha de quem viu vai a um jornal cifrado no disco (`<dados>/acessos/fila_senhas_vistas.jsonl`,
a `Fila` do Mapa de equipe) ANTES de a senha sair: o disco que falha = 503 e a senha não sai. Do jornal ao banco vai em
lote, um minuto depois (`agendar`/`descarregar`: o banco só troca o livro inteiro, e uma gravação por clique travaria a
tela); o reinício do servidor não perde a linha, e o banco fora a devolve à fila. A senha de administrador (sem pessoa)
pode ver, e a linha vai sem o código, dizendo isso no que vai cifrado; para GRAVAR a planilha ela não serve (não diz quem
é a pessoa).

**Travas**: a planilha com menos da metade dos acessos do livro é recusada (`PERDA_MAX`: arquivo errado ou pela metade
não apaga as senhas); o livro que existe e não veio na leitura não é regravado por cima; só o administrador envia; outro
site e formulário vencido não gravam nem recebem senha; arquivo acima de 6 MB nem é lido.

**Sem a `NEXUS_CHAVE_CADASTRO` o livro não abre nem grava** (a mesma chave das fichas: ver "Onde o dado mora").

**Como provar**: `python -m pytest tests/test_inicio_usinas_14_12.py -q`. Nenhuma senha de verdade entra em teste, em
esboço versionado ou em log: os testes montam uma planilha inventada com o mesmo molde.

## As fichas de emergência das usinas (`emergencia_planilha.py`, `emergencia.py`; 28/12/2026)

Levi: "endereço de hospital, telefones de emergência, para que se caso aconteça alguma coisa, o COS saiba para onde ligar
[...] bora criar uma visualização destacada só para isso". O administrador envia a planilha consolidada em Início → Usinas
→ Fichas de emergência (Conferir e Gravar, como o Livro de acessos); o arquivo não fica guardado.

- **A usina liga pelo ID do BD** (`UFV ID` = de-para `BD_Operações`), nunca pelo nome. O ID que o cadastro não tem fica fora,
  à vista no Conferir. A janela mostra o nome e o cliente do Registro mestre, e a cidade, o endereço e a coordenada da
  ficha, com que a pesquisa achou os lugares e mediu as distâncias.
- **O que a planilha não achou não passa por lugar** ("mais próximo não identificado" vira vazio, com a observação à vista).
  O telefone de um hospital não achado vai para a observação: havia o de uma prefeitura no lugar do hospital, e no cartão
  grande passava por ele. O cartão mostra o 192.
- **Posto de saúde ganha a etiqueta "Não é hospital"** (`_NAO_E_HOSPITAL`), para o COS não mandar alguém para lá.
- `nexus_emergencia_usina · dim_emergencia_usina`: 1 linha = 1 usina, 195 KB para 197. Tudo cifrado (a API tem leitura
  aberta); em claro só o usina_id e a data. Cifra estável: a mesma planilha não regrava. Menos da metade das usinas = recusada.
- **A janela** (`_emergencia.html`, `static/emergencia.js` e `.css`) abre pelo botão do topo, em toda tela, e já na usina
  pelo `data-emergencia="<usina_id>"` (Início → Usinas, Usinas 360° e a ficha do COS). O 192, o 193 e o 190 estão no HTML:
  não dependem da leitura. As fichas vêm do `/t/emergencia`, da memória (`Copia`, aquecida pelo `inicio/quente.py`). Volta
  aberta se a tela se recarregar. De todo setor (`setor_telas.LIVRES`), menos do cliente e da visão do técnico.
- **A Segurança corrige e acrescenta** em Segurança · HSEQ → Emergência (`salvar`): o que ela mexeu fica em `mao`, dentro da
  cifra, e vence a planilha enviada depois (`_com_a_mao`). A regra da tela: `nexus/torres/hseq/CLAUDE.md`.
- **A planilha não entra no repositório** (endereço, telefone e nome de fornecedor); os testes usam dados inventados.
  Prova: `tests/test_emergencia_28_12.py`.

## O cliente pelo Registro mestre (`clientes_nomes.py`; 14/12/2026)

**Para que serve.** O cliente tem cadastro próprio, com ID, mas as outras bases o escrevem cada uma do seu jeito, e quem
cruza por nome não liga. Caso: a base que a Zeladoria trouxe do Radar escrevia 8 dos 16 clientes fora da grafia do
cadastro, e o Comando › Contratos não achava 5 deles (`nexus/torres/zeladoria/CLAUDE.md`, "O cliente pelo Registro
mestre"). O Levi: "Sempre adapte de acordo com o registro mestre do Nexus [...] O Nexus é superior a tudo". **O nome do
cliente é o do Registro mestre; a base que escreve diferente é que se adapta**, e este módulo diz qual cliente do
cadastro um nome escreve.

**A regra** (`Clientes(linhas de cadastro_nexus · clientes).oficial(nome)` / `.id(nome)`; a mesma régua das usinas: nome
que serve a dois não liga):
1. o nome igual ao do cadastro, sem acento, sem caixa e sem pontuação;
2. senão, o nome que começa com o nome de um cliente do cadastro, palavra inteira, e não cita outro cliente dele;
3. senão, o nome curto que começa o nome de UM cliente só.
Fora disso devolve `None`, e quem chama mostra o nome para alguém acertar: nunca por palpite. Cliente excluído não recebe
nome; dois clientes com o mesmo nome no cadastro não ligam (o conserto é na ficha). Puro, sem rede: quem tem o cadastro
lido entrega as linhas.

**Quem usa.** A volta da Zeladoria que reescreve o cliente das tabelas dela (`nexus/zeladoria/clientes_mestre.py`) e a
carga do Comando › Contratos, que leva o nome de lá sem mudar os ids (`contratos.edicao.carga`; `nexus/contratos/CLAUDE.md`,
"O cliente com o nome do Registro mestre"). **Fonte nova com cliente escrito** (planilha, sistema de fora) passa por aqui
para gravar o nome oficial ou o `cliente_id`; não se acrescenta exceção de nome no código. A que existia
(`comando.gerencial.chave_cliente` e a gêmea do Campo, `visao._chave_cliente`, por um cliente que a carga dos Contratos
escrevia com uma palavra a mais) saiu em 14/12/2026, depois de medido que nenhuma outra fonte escrevia o nome antigo.

**Prova.** `tests/test_cadastro_clientes_nomes.py` (nomes fictícios).

## No banco (PostgreSQL): `banco.py`

- Workbook `cadastro_nexus` da API db_performace: `clientes`, `equipes`, `pessoas`, `usinas`, `regioes_campo`,
  `de_para`, `atualizacao`. ID inteiro na 1ª coluna; referência vira `<campo>_id` (inteiro). Publicar:
  `python ferramentas/publicar_cadastro.py` (`--ensaio` monta e grava só o xlsx local; `--bases-guardadas` usa a última
  leitura das bases da tela Ligações, como o botão "Publicar no banco" da tela, sem ler de novo). Precisa de
  `GRIDCO_SQL_TOKEN` no `.env`. Desde 15/12/2026 o Aplicar da atualização do Registro mestre também publica, por trás e
  pelas mesmas regras (`publicacao.py`; a conta do botão mora em `telas_ligacoes.publicar_no_banco`).
- **`regioes_campo`** (10/2026): `regiao_campo_id`, nome, base, `supervisor_campo_id` e `coordenador_campo_id` (pessoa
  só por ID: o nome fica no `sensivel_cifrado` da ficha dela), `supervisor_campo_vaga`/`coordenador_campo_vaga`
  (sim/não, para não deduzir a vaga do ID vazio) e `ordem`. Coluna nova de aba que já existia vai no FIM, depois do
  `sensivel_cifrado` (`banco.COLUNAS_NO_FIM`: `equipes.codigo`, `equipes.regiao_campo_id`,
  `usinas.responsavel_om_vaga`), e a `atualizacao` ganhou `regioes_campo` no fim: quem lê por posição não se perde.
  **Ensaio de 08/10** (`--ensaio --bases-guardadas`, comparado com o banco por GET): clientes 16→16, equipes 146→146,
  pessoas 134→134, usinas 258→258, de_para 876→876 (as mesmas linhas), `regioes_campo` 0→8; nenhum ID some, nenhuma
  coluna sai, as de antes na mesma posição, nenhum valor das colunas de antes muda e nenhuma cifra é refeita. **Ainda
  não publicado** (é do Levi).
- O sensível vai numa coluna `sensivel_cifrado` (contexto `banco/<entidade>/<id>`), que só o Nexus abre. Da pessoa,
  só vínculo, cargo, equipe, status e supervisor vão em claro. **`ucs` vai cifrada:** no BD é o número da UC, não a
  quantidade (achado no 1º envio).
- **Texto cifrado é reaproveitado se o conteúdo não mudou:** o nonce é aleatório e a API guarda histórico por linha;
  sem isso, cada envio regravaria todas as linhas. Reenvio sem mudança = 1 linha (a data).
- **`de_para` tem uma linha por chave externa de cada base**, ligada ou não: `usina_id` vazio + `casou_por` diz por
  quê ("sem par no cadastro", "ignorado: …", "conflito com o de-para de trackers"). O "% ligado" sai daí.
- **A decisão à mão vai como "manual (dd/mm)", sem quem** (13/10/2026): até então ia o `quem` da decisão, e no login
  pelo Fracttal o `_quem()` era a sessão inteira (e-mail, nome e perfil) e caía no `casou_por` de um livro de leitura
  aberta (regra 8). Agora o `_quem()` é só o e-mail (ou "admin"), que fica na decisão local (`de_para_regras.json`) e a
  seção Ligações mostra; o banco recebe só o dia. As decisões guardadas até 13/10 tinham "Levi (pelo Claude)" e
  "Levi (aprovado no chat em 06/10/2026)": o próximo Publicar no banco já sai sem o nome.
- Ordem: regra de ignorar → código (com o prefixo do cliente, depois só "AAA999"; "IPX100" é de 2C e de Thopen, não
  casa) → nome do Fracttal → casamento por nome (`casamento.py`, para base sem código) → dica do de-para de trackers.
  Nome ou código que serve a duas usinas **não** casa.
- **Fracttal:** o código da usina sai do código de equipamento, nos dois formatos "MAB100-INVR2.4" e
  "THPN-SDI100-INVR11.1" (`codigo_do_equipamento`; ler só o 1º pedaço deu 47% em 04/10). Ativo **sem Classificação 1**
  não é "sem usina": a usina sai do código e, sem código, da "Localização ou parte de" ("// Thopen/ Thopen - Brodowski
  1 - SP/…"). Assim BWK200 e "Transformador 2" acham Brodowski e Nobres (Levi, 04/10: "você sabe que é Brodowski e
  Nobres"). **A usina sem tarefa vem da árvore de ativos** (27/10/2026, `usinas_da_arvore`): o
  `_ativos_classificacao_cache.json` que o motor do PCM grava AO LADO da foto (a Classificação 1 de cada ativo) dá as
  usinas "Cliente - Usina - UF" que as tarefas não têm, com `origem` "árvore de ativos do Fracttal"; grafia que só muda
  no espaço, caixa ou acento de uma chave que já existe não entra. Caso: 53 usinas iam ao App de Campo sem o nome do
  Fracttal (PCM → Técnicos por usina); 40 da Faro, da Apolo e da RenoGrid estavam na árvore e quase sem tarefa, e não
  apareciam nas Ligações. O cliente do Fracttal ("Faro") não é o do cadastro ("Faro Energy"): elas ligam à mão. **A usina que só a foto dos
  ativos tem** (12/11/2026, `usinas_da_foto`): a foto do banco (`nexus_ativos_fracttal · foto_ativos`, renovada toda noite,
  igual nas duas máquinas) dá a RAIZ de cada usina (o item cujo código é só o da usina e cujo nome é "Cliente - Usina -
  UF"), com o código, depois das tarefas, da árvore do PCM e dos almoxarifados; o item que saiu do Fracttal não entra.
  Caso: em 27/10 as 13 usinas de um cliente em operação não estavam no Fracttal; em 12/11 a foto já tinha 2.362 ativos com
  o prefixo dele, 14 usinas seguiam sem o nome do Fracttal no de-para e a tela não as mostrava (a árvore do PCM é um
  arquivo de quem rodou o PCM por último naquela máquina). Medido: 29 usinas novas na tela. Com o código no Registro
  mestre elas ligam sozinhas pelo código; sem ele, à mão.
- **`Plataforma · plant_id` (12/11/2026, `ligacoes.itens_plant`):** as falhas de string e de tracker e os eventos de
  tracker só têm o `plant_id` da fonte e o nome que a fonte dá à usina, e o de-para não conhecia nenhum dos dois. O
  sistema novo tem 1 chave por `plant_id` (lido de `falhas_performance`: cobertura, episódios de string e de tracker e
  tracker × dia) e liga pela **chave do supervisório** da estrutura das usinas (`nexus_estrutura_usina ·
  dim_supervisorio`: uma chave serve a uma usina só; a comparação junta os espaços e ignora a caixa), `casou_por` =
  "chave do supervisório". Não chuta: nome fora da estrutura, chave desligada, usina que saiu do Registro e `plant_id`
  cujos nomes levam a duas usinas ficam nos Buracos, com o nome da fonte no rótulo, para ligar à mão. A chave é só o
  `plant_id` porque os 26 que aparecem em mais de uma fonte são a mesma usina com o mesmo nome (medido). Não entra
  nas "Usinas fora" (`SEM_AUSENCIA`: a plataforma não cobre a carteira inteira). Medido em 12/11: 181 `plant_id`, 151
  ligados (90 usinas). Prova: `tests/test_dados_ligacoes_12_11.py`.
- **`casamento.py` (BD_Thopen, sem código):** romano → número, "1 e 2"/"1 a 4" abertos, usina sem número = a "1".
  Nome igual casa mesmo com cidade/estado diferente (o BD_Thopen erra: Saturnino "no PR", Sítio dos Nogueiras "no MT")
  e fica anotado; nome só-base precisa de localização igual e potência (±15%) — é o que separa "Ouro Branco I" (PR) da
  "Ouro Branco" (AL) e "AP. do Taboado" (0,41 MWp) da "Aparecida do Taboado 1 e 2". **Nunca cruza cliente:** E1 é E1,
  não Thopen, com usinas diferentes de mesmo nome (Levi, 04/10).
- **Decisões** moram em `C:\GridcoAuto\nexus\de_para_regras.json` (servidor: `dados/de_para_regras.json`), fora do
  git: `ignorar` (regra fixa "contem" ou chave exata da tela), `ligar` e `desligar` (chave → usina_id, vence o
  automático) e `ausencia` (usina ou cliente inteiro que a base não precisa ter). Fixas: teste, "Grid Co." e Porteiras.
- **A tabela dos buracos das Ligações** (12/11/2026, Levi: "Lista toda torta"): colunas de largura fixa (`lig-buracos` + `<colgroup>`, cadastro.css): base, chave, o por quê (o resto da largura), sugestões, ligar e ignorar; os campos ocupam a coluna com o botão do lado. Abaixo de 1080 px a tabela rola de lado (`cad-rolagem`). Não use `lig-tabela` no nome de outra classe: os testes cortam o HTML por essa palavra.
- **Ligações entre bases**, a seção do fim de Base → Governança de dados (`/t/base/governanca#ligacoes`; até 11/10/2026 a tela `/t/base/ligacoes`, que hoje redireciona para lá com os filtros — Levi: "essa visão de Base > Ligações entre bases vire uma seção no final de Governança de dados"; só admin com o cadastro ligado, os outros veem o aviso): "Ler as bases de novo" grava `de_para_atual.json` (as
  fontes lidas + o de_para; ~6–11 s); decidir reaplica sem rede; "Publicar no banco" manda ao `cadastro_nexus`. Abas:
  Buracos (com sugestões e ligar/ignorar), Ligado por nome (confirmar/desligar), Usinas fora (ausência esperada por
  cliente) e Decisões (desfazer).
- **Ligar as sugestões de 100% (11/11/2026, `L.sugestoes_de_100` + `POST /t/base/ligacoes/aceitar-sugestoes`).** Na aba Buracos, com UMA base escolhida, o botão liga de uma vez o buraco com exatamente uma sugestão, de nota 100 (a FAMA tinha 34 assim, o nome igual com o romano em arábico); pula o de duas ou mais sugestões, o abaixo de 100, o sem sugestão e a usina que é o 100% de duas chaves. Pede confirmação (`data-confirmar`, `cadastro-ligacoes.js`), reaplica uma vez e NÃO publica: o N do botão e a rota usam a mesma função. **O botão geral** (12/11/2026, Levi: "quando tiver mais de uma chave com nome no cadastro, tem que ter um botão de ligar usina com o cadastro"): "Ligar as N chaves com o nome no cadastro", no alto da seção, antes das bases, só com N >= 2 (`MINIMO_GERAL`), vale para TODAS as bases com ou sem uma escolhida: a mesma regra base a base, somada (`L.sugestoes_de_100_todas`); a mesma usina a 100% em bases diferentes liga (a chave do Fracttal e o projeto da FAMA da mesma usina), em duas chaves da mesma base fica. A rota é a mesma, com `alvo_sistema` = "todas" e o `confirmar` = "todas as bases" que só o botão geral manda (sem ele, erro; o `alvo_sistema` vazio continua erro); grava pelo `L.decidir` uma a uma com o motivo "nome igual ao do cadastro, ligado em lote" (o `decidir` guarda o motivo do ligar desde 12/11, só no arquivo local: o de-para publicado leva "manual (dd/mm)"), reaplica uma vez e volta com "N ligações feitas; publique no banco para valer" e o que ficou em cada base. Prova: `tests/test_cadastro_ligacoes_lote.py`.
- **Geração em linhas (08/10/2026): sistemas `BD_Thopen · aba` e `BD_Performance · aba`** (`ligacoes.FONTES_ABA`;
  chave = o nome da aba de geração, a mesma regra de `nexus.dados.geracao.abas_de_geracao`). "Ler as bases de novo" faz
  +171 leituras de 1 linha (~8 s) e lê a tabela Equipamentos. Os caminhos, nesta ordem:
  1. **O ciclo pela tabela Equipamentos do BD_Performance** (Levi, 08/10: "usa a tabela equipamentos da BD_Performance
     como base de de-para, se liga ao fractall e aí você ligaria o fractal as usinas do BD_Operações"). A "Usina" da
     tabela é o nome que as abas das DUAS bases usam (a aba ou a coluna Usina dela); a "Usina Fractall" é a Classificação
     1 do Fracttal, chave do sistema FRACTTAL. A aba leva `ponte` e `banco._pela_ponte` liga à usina a que o FRACTTAL
     liga aquele nome (exato ou, sem ele, a ÚNICA chave de mesmo nome normalizado: "Saturnino 1  - RJ" com 2 espaços,
     "Nobres 1 - CE" no Fracttal × "- MT" na tabela). `casou_por` = "equipamentos → Fracttal (<como o Fracttal ligou>)".
     Não chuta: usina com 2 nomes do Fracttal na tabela (a "Rodrigues 2": a linha UFV diz Rodrigues 1), chave do Fracttal
     de 2 usinas ou ignorada, e caminho antigo que diz OUTRA usina (`conflito: …`) não ligam pela ponte.
  2. Sem a ponte, o de antes: a aba do BD_Thopen herda a linha de mesmo nome do "Dados Gerais Usinas" (`igual_a`); a do
     BD_Performance vai pelo "Código Fractal" da "Info Geral" (`codigo_de`, "código (Info Geral)"); depois o nome.
  Decisão da tela (ligar, ignorar) vence a ponte: a "AP. do Taboado" fecharia pelo ciclo, mas está ignorada (fora da
  operação, 04/10). Medido em 08/10, calculado sem publicar (Fracttal = o publicado em 07/10): BD_Thopen 100 abas: 78
  pelo ciclo, 9 pelo Dados Gerais, 1 pelo Dados Gerais a 2 usinas (Primavera: a geração não liga), 11 ignoradas, 1 sem
  usina ("zz Rodrigues"); BD_Performance 53: 51 pelo ciclo, 2 pela Info Geral (Colíder 1 e 2). Onde o ciclo e o caminho
  antigo ligam os dois (129 abas), dão a mesma usina em 128 e nenhum conflito; na 129ª, a "Nova Londrina 1", o Dados
  Gerais dava 2 usinas e o ciclo decide uma. A lista das abas que o ciclo não fecha, com o motivo: `C:\GridcoAuto\nexus\
  geracao_de_para_faltando.csv` (fora do git). Os sistemas antigos saem idênticos (876 linhas, 0 diferenças contra o
  publicado). **Ainda não publicado** (é do Levi, passo 1/decisão 8): até lá o `usina_id` da geração fica 0%.
- **Os projetos da FAMA: sistema `FAMA · Projetos` (11/11/2026, `ligacao_fama.py`).** As OS que os clientes abrem na
  FAMA vão ao banco de 10 em 10 minutos (`nexus_os_fama`, `nexus/dados/CLAUDE.md`), e cada projeto da FAMA é uma usina.
  "Ler as bases de novo" lê a `nexus_os_fama · dim_projeto_fama` do banco (sem o livro, antes da 1ª volta do servidor, a
  FAMA não aparece). A **chave é o id do projeto na FAMA** (o nome pode mudar lá; o id, não), e a seção mostra o nome
  (`rotulo`), o id e quantas OS ele tem; a aba Decisões também diz o nome. **Nunca liga sozinho** (`so_decisao` no item):
  o de-para põe a linha sem usina e `casou_por` = `banco.A_DECIDIR`, e a **proposta pelo nome** aparece em "Sugestões do
  Nexus", um clique para ligar (o `decidir` de sempre, que grava "manual (dd/mm)"). O fato das OS liga SÓ pela linha
  "manual" do de-para publicado: decidir aqui e **Publicar no banco**, e a OS ganha a usina na volta seguinte. A trava da publicação (`banco.perdas_de_para`) compara a chave numérica normalizada (`_chave_comparavel`: "10.0", 10 e "10" são a mesma; revisão de 11/11/2026), senão o id do projeto devolvido pelo banco como número travaria toda publicação depois da 1ª ligação em "perderia N ligações"; nome e código seguem comparados como sempre. A proposta
  usa o normalizador da FAMA (`nome_fama`), e não o `banco.norm` nem o `ligacao_campo._norm`, que servem ao de-para
  inteiro e aos fatos: sem acento e sem caixa, o romano vira arábico (I a XXXIX, só a palavra inteira: "Vivi" e "Civil"
  ficam), o zero à esquerda, "UFV" e as preposições caem, a sigla do estado no fim cai (só as 27 UFs: "II" não é estado)
  e, do lado do cadastro e do Fracttal, o cliente da frente também ("<Cliente> - Usina 2 - UF" casa com "Usina II"). O
  nome igual é procurado no nome da usina, no título "<Cliente> - <Usina>" e nas chaves do Fracttal ligadas a ela; mais de
  uma usina (o mesmo nome em dois clientes), todas aparecem, divididas, e quem escolhe é a pessoa. Sem o nome igual, a
  contenção de palavras (a regra das sugestões, abaixo) contra os mesmos nomes, a 90% a única e a 80% cada uma de várias:
  o projeto não diz o cliente, então nunca a 100%. Os 90% são um DEGRAU, não uma segunda conferência (revisão de
  12/11/2026): ligada a chave do Fracttal da usina, o nome igual acha o projeto a 100%, e o clique seguinte do botão geral
  o liga; um erro na chave do Fracttal se espalha para a FAMA. A FAMA só cobre os
  clientes que a usam, sem lista no código: não tem a aba "Usinas fora" (`ligacoes.SEM_AUSENCIA`). Prova:
  `tests/test_cadastro_ligacoes_fama.py`.
- **A regra de ignorar "Grid Co." do Fracttal pega "RenoGrid - Colíder 1/2" por acaso** (`ignorado` compara texto
  normalizado contido: "renoGRID COlider"). Desde 27/10/2026 as duas chaves estão ligadas à mão (a decisão da tela vence
  a regra); trocar a regra por chave exata na tela Ligações continua a fazer.
- **A foto do Fracttal lida é só a das rodadas do Nexus (`geracoes/`), desde 08/11/2026**: a da pasta de origem do PCM (OneDrive da equipe) não se abre, porque o `pickle` executa código do arquivo. Caso antigo que continua: a foto de 05/10 daquela pasta **não abria neste PC** (`ModuleNotFoundError: pyarrow`: o motor do PCM a
  gravou com strings do pyarrow). O `fracttal()` pega a mais nova e "Ler as bases de novo" quebra (e o
  `publicar_cadastro.py` sem `--bases-guardadas` também, ainda em 08/10); as fotos das rodadas do Nexus (02/10) abrem.
  Instalar o `pyarrow` ou apontar outra foto.
- **As sugestões dos buracos** (`ligacoes.sugestoes`, `casamento.contencao`; 12/11/2026, Levi: "tem muita coisa que dá
  para vir sugerido do Nexus e não está vindo"). O caso: a chave do Fracttal e o projeto da FAMA diziam "Pinhal 1" (nome
  inventado aqui) e o cadastro "São Brás do Pinhal 1", e a parecença de letras (o corte de 0,78) não chegava. **A
  contenção:** as palavras significativas de um lado estão todas no outro (sem o cliente e a UF, sem acento e apóstrofo,
  o romano em arábico até o XXXIX, sem `casamento.GENERICAS_SUGESTAO`: usina, ufv, solar, cliente e as preposições), com
  o lado menor tendo uma palavra forte (três letras ou mais, e não só "Nova", "Santa", "Rio") e os MESMOS identificadores:
  o número e a LETRA solta ("Pinhal A" não é a "Pinhal B"; o "e" e o "a" só caem entre dois números, "1 e 2" e "1 a 4",
  que respondem por cada número; a letra com ponto, "S.", é abreviação), ou nenhum dos dois lados; a usina com número
  não responde pela chave sem. **A nota:** 100 só quando a chave cabe no nome do cadastro e ele é o ÚNICO do cliente
  assim (contado antes das travas de cidade e de potência). Abaixo de 100, fora do lote e a um clique (revisão de
  12/11/2026; ligação errada é pior que nenhuma): o nome do cadastro que cabe na chave, a chave com palavras A MAIS (95,
  `MESMO_A_MAIS`: "Nova Quimera 1" não é a "Quimera 1"; mesmo com o código igual); a UF da
  chave diferente da usina (95, sem vetar: município de mesmo nome noutro estado, e a base também erra a UF); a usina
  que já liga a OUTRA chave da mesma base (95, `_ja_ligada`); duas ou mais, 80 cada e nenhuma acima de 95; a chave sem o
  cliente, 90. A sugestão com ressalva leva o texto em `ressalva`, que vira o "por quê" do buraco. **O cliente**
  (`_clientes_da_chave`): o de nome igual vale sozinho; sem ele, o que começa igual palavra por palavra (`mesmo_cliente`:
  o Fracttal escreve o cliente mais curto que o cadastro, e a chave dele nunca tinha sugestão), só se for UM; dois pelo
  começo é dúvida, sem sugestão, e o "por quê" diz. **As travas continuam** (`_trava`): nunca outro cliente, número ou
  letra diferente, cidade diferente, potência 40%+ diferente; na 1ª versão real (04/10) ela sugeria "E1 -
  Andradina 1" para a Andradina da Thopen, "Marajoara 1" a 100% para a Marajoara 2 e "Ouro Branco" (AL) para as de
  Bandeirantes (PR). **O "por quê"** do buraco sem sugestão (`porque`, no lugar do "sem par no cadastro"; o motivo do
  de-para que diz mais, a ponte ou o "a decidir", fica embaixo): o cliente que o cadastro não tem; a usina de nome certo
  que a cidade ou a potência tiraram (ela vem antes, senão "o cadastro tem a X 2, não a 1" saía com a X 1 lá); "o cadastro
  tem a X 1, não a 2: crie no Registro mestre"; o lado sem número; e "o cadastro não tem usina parecida deste cliente: crie
  no Registro mestre". Medido em 12/11 no dado desta máquina (só leitura): das 693 chaves já ligadas, tratadas como
  buraco, 575 com uma sugestão de 100% (eram 384), todas certas; sem as decisões à mão do Fracttal (o estado do servidor,
  onde a FAMA tinha 34 a 100%), o botão de 100% de cada base, somado, daria 72 ligações: 36 iguais à decisão à
  mão e nenhuma diferente.
  Medido de novo depois da revisão (12/11, só leitura): 569 das 693 a 100%, todas certas; 6 das antigas pedem um clique
  (2 com palavras a mais, 4 com a UF diferente); o botão geral no servidor simulado segue em 72, nenhuma diferente.
  Prova: `tests/test_cadastro_ligacoes_sugestoes.py` (com as mutações da revisão de 12/11: o teto com duas contidas, a
  única contada antes das travas, a palavra forte de três letras, a letra, a UF, o cliente exato e o sentido da chave).
- **Teste da tela nunca grava na pasta real:** em 04/10 um teste gravou no arquivo de regras de verdade (o `create_app`
  não repassava `NEXUS_DADOS`). Hoje `pasta_dados` recusa em TESTING sem `NEXUS_DADOS`.
- Medido em 04/10 (no banco): BD_Operações 258/258, Fracttal 139/144, Tickets 136/156, BD_Performance 136/156,
  BD_Thopen 87/115. Os que sobram não estão no cadastro (20 usinas da Thopen em negociação nas bases da API; 28 do
  BD_Thopen como Ouro Branco I–V, Delmiro Gouvea 1–4, Lyon; no Fracttal, Solier Cascavel, Marajoara 2 e Porto Real 2/3
  da Thopen).
- Antes de publicar mudança de regra: `--ensaio` e a conferência (nada sensível em claro, todo FK acha o par, toda
  cifra abre). A API não apaga workbook: o `cadastro_nexus` é para sempre.
- **Abrir e salvar sem mexer não pode mudar nada.** Já aconteceu de um select sem o valor atual trocar o valor calado.
  Há teste que lê o formulário como o navegador.
- Nos campos de pessoa da usina (técnico, eletricista...), três valores diferentes: **"N/A"** = a usina não tem
  ("Não se aplica"), **"N/I"** = não informado, e **vazio** = automático. "N/A" e "N/I" não são nome de pessoa.
- **Mudança de regra pede prova:** `python -m pytest -q` e as mutações (quebrar a regra de propósito e ver o teste
  acusar). Antes de rodar mutação, saiba quem pode reiniciar o servidor do Nexus no meio dela (ou mute uma CÓPIA do
  repositório: o clone do OS Creator passa de 260 caracteres de caminho; use o nome curto 8.3 da pasta).
- Prova da estrutura de campo: `tests/test_cadastro_estrutura_campo.py` (a região com as vagas e a vaga que não é
  pendência, as telas e o abrir-e-salvar sem mudar nada, os rótulos dos vínculos, a região na RESPONSÁVEL O&M que vira
  vaga com a prévia, a equipe que não perde a região na importação, o banco sem nome em claro e com as colunas novas no
  fim, a carga única: exato, normalizado, ambíguo, excluída, código de outra equipe, rodar de novo, e a conferência).
