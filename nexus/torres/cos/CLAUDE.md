# CLAUDE.md — torre COS

A torre do Centro de Operações: a mesa do operador, o ciclo da ocorrência e a comunicação com o cliente. É a pasta
do programador do tempo real/COS. Leia também o `CLAUDE.md` da raiz (convenções e regras da casa).

## As explicações das telas (05/11/2026)

O "De onde vem", o "Como se conta" e o "Como funciona" de cada tela (Ronda, Eventos, Ocorrências, Religamentos,
Acionamentos, OS em aberto, Passagem de turno) moram no "!" amarelo ao lado do título, o `explica` de
`nexus/templates/_explica.html` (o padrão do Nexus, pedido do Levi). Tela nova do COS segue o mesmo: nada de nota
`cn-nota` no pé para explicar como a tela funciona; o que muda com o dado (erro, dado faltando) fica na tela.

## O que a torre vai ser

As telas estão declaradas em `__init__.py`. Mesa do operador, Desempenho da equipe, Ronda padronizada, Parede de eventos,
Ocorrências, Religamentos e Acionamentos já leem o Andamento da Ronda COS, a Passagem de turno grava no banco do Nexus e OS
em aberto é o Panorama da Ronda COS (seções abaixo). Desde 05/11/2026 nenhuma tela do COS é placeholder. A base de produto são as specs do Fillipe, no SharePoint `Gridco/4. O&M/6.Gerencial/10. Nexus`:

- **R04, COS como visão global:**
  - **Mesas:** cada operador tem uma carteira de clientes, e o líder enxerga todas.
  - **Ciclo da ocorrência em cinco etapas:** detectada → cliente informado (até 15 min) → campo acionado (até
    30 min) → normalizada → encerrada.
  - **Ronda padronizada:** nove verificações, às 08h, 12h e 16h, e de noite às 20h, 00h e 04h.
  - **Desempenho por mesa:** MTTA, informado no prazo e religamento remoto.
- **R05, régua de devolutivas:** o aviso ao cliente sai sozinho no prazo, conforme a severidade. O operador pode
  segurar ou antecipar.
- **R12, passagem de turno:** a passagem é registrada no sistema; sem registro, ela não aconteceu.
- **R13, perfil de comunicação por cliente:** o que o cliente quer receber, quando e por onde, mais as regras dele
  (religamento suspenso, contato único). O mockup `Nexus_Mockup_GridCo_R13.html` mostra as telas.

**Acompanhamento COS** (09/10/2026, porta única; não é para construir aqui): é a tela `/cos` da Plataforma de Performance (MTTA das OS), aberta numa moldura do Nexus. O `__init__.py` só declara a `Tela("acompanhamento")` e chama `registrar_molduras(bp, TORRE)`; a regra mora fora da área do COS (`nexus/torres/moldura.py` e `nexus/performance/porta.py`). Não renomeie o id: ele é o mesmo na plataforma.

## Como construir uma tela

Crie uma view no `bp` desta torre **com a mesma rota da tela**. Ela vence o placeholder sozinha:

```python
from flask import render_template

@bp.route("/mesa")
def mesa():
    return render_template("cos/mesa.html", torre=TORRE, tela=TORRE.tela("mesa"))
```

- O template vai em `templates/cos/<tela>.html` e estende `base.html`. Login, menu (pelo setor) e tema vêm prontos.
- Tela nova: acrescente um `Tela(...)` em `TORRE.telas`. O id publicado não muda depois, porque vira endereço.
- **A regra fica fora daqui**: leitura de dado, cálculo do ciclo e prazos vão num módulo sem Flask (por exemplo,
  `nexus/cos/`), testável sem subir o servidor. É o padrão de `nexus/cadastro/` e `nexus/pcm/`. Esta pasta fica com
  as rotas e os templates.

## Como entregar (trava da área do COS, desde 05/10/2026)

Quem programa o COS tem escrita no repositório, mas a `main` só aceita o trabalho dele por **pull request**:

1. Crie um ramo (`cos/<assunto>`), commite e faça push dele.
2. Abra o pull request para a `main`. A conferência **pasta-da-area** (`.github/workflows/pasta-da-area.yml`, a do COS
   até 27/10/2026, quando ganhou a Engenharia) aprova se o pedido mexe só na área do COS e reprova, listando os
   arquivos, se mexe fora dela. Quem é do COS: a variável `LOGINS_COS` do repositório. O programador do COS é admin
   no GitHub por decisão do Levi (27/10/2026), e o admin passa por cima da regra da `main`: para ele a conferência só
   avisa.
3. Verde: pode juntar (merge). O servidor recebe na próxima atualização (`git pull`, ver `DEPLOY.md`).

**Área do COS:** `nexus/torres/cos/`, `nexus/cos/`, `nexus/static/cos.css` (ou `nexus/static/cos/`), `tests/cos/` e
`tests/test_cos*.py`. Precisou mexer fora (menu, casca, cadastro, `requirements.txt`)? Abra o pedido assim mesmo e
peça ao Levi: ele revisa e junta.

## Ronda padronizada e Parede de eventos: o Andamento da Ronda COS (22/10/2026)

As duas telas leem o **Andamento**, o sistema da Ronda COS que tira a fotografia da operação de hora em hora, manda o
flash de desligou e religou ao cliente e guarda os eventos das ocorrências. Decisão do dono: *"o ANDAMENTO e o RONDA COS
vão ser somente base de dados pra esse NEXUS"*. O Nexus **só lê e mostra**: o que é ocorrência, o problema, a cor da
usina e o que entra nos eventos (só o que já tem OS) são regra do Andamento, e reescrevê-las aqui daria duas respostas.

- **De onde:** `GET <Andamento>/api/nexus/<cliente>` e `GET <Andamento>/api/nexus/clientes`, com a chave de máquina
  no cabeçalho `X-Nexus-Chave`. O contrato é versionado (`versao: 1`): outro número é recusado com aviso na tela, em vez
  de mostrar campo errado. Sem nome de pessoa na resposta.
- **Configuração** (opcional; sem ela as telas dizem que a fonte não está ligada): `NEXUS_COS_ANDAMENTO_URL` (a porta
  3002 do servidor da Ronda COS) e `NEXUS_COS_ANDAMENTO_CHAVE` (a mesma do `ANDAMENTO_NEXUS_CHAVE` de lá; quem a tem é o
  dono da Ronda COS, e ela nunca vai a commit nem a mensagem). **O caminho é a tela Base → Chaves do Nexus** (desde
  22/10/2026): um administrador cola os dois, sem T.I. e sem reiniciar; o endereço é conferido falando com ele e a chave
  pedindo a lista de clientes com ela (`conferir_para_a_tela`). O `.env` e o ambiente continuam valendo, abaixo da tela.
  Se quiser fixar a ordem dos clientes, `NEXUS_COS_ANDAMENTO_CLIENTES` (senão a lista vem do Andamento).
- **A leitura** (`nexus/cos/andamento.py`): 5 s de teto, 30 s de cópia em memória por cliente, e na falha a última
  leitura boa continua na tela, dita velha. Nos testes, sem a chave na config do app, não se vai à rede.
- **A fotografia dos clientes vai ao WhatsApp pelo Andamento**, não pelo Nexus. A tela mostra o estado de cada envio
  (enviada, retida até zerar as pendências, sem grupo, falhou).
- ⚠ **A "Ronda padronizada" da spec R04 (nove verificações às 08h, 12h, 16h, 20h, 00h e 04h) ainda não tem de onde
  ler.** A pergunta da tela foi trocada pelo que ela responde hoje (a fotografia da hora e o que está aberto); as nove
  verificações são decisão de produto em aberto.
- ⚠ **O Andamento fala http**, sem TLS: a chave atravessa a internet em claro até haver HTTPS (ou rede privada) lá. Ela
  só abre leitura.

## Prazos da R04 (até 12/11/2026, "Ocorrências"): o ciclo de cada ocorrência no prazo da R04 (22/10/2026)

Desde 12/11/2026 (a reorganização do COS pelo dono) o nome "Ocorrências" é da lista das em andamento e das
normalizadas (a tela `normalizacoes`, abaixo); esta tela segue no mesmo id e endereço (`/t/cos/ocorrencias`).

*"Cada ocorrência cumpriu as cinco etapas no prazo?"* — detectada → cliente informado (15 min) → campo acionado (30 min)
→ normalizada → encerrada. Só lê: agir na ocorrência é na Ronda COS, pelo link de cada linha.

- **De onde:** `GET <Andamento>/api/nexus/<cliente>/ocorrencias?dias=N` (1, 7 ou 30 na tela; contrato próprio,
  `versao: 1`), lido em `andamento.ler_ocorrencias` com 60 s de cópia. O Andamento diz QUANDO cada etapa aconteceu e por
  qual caminho (sem nome de pessoa); **o prazo e o veredito são daqui** (`nexus/cos/ocorrencias.py`), porque a spec mora
  no Nexus. Os prazos são dado (`PRAZOS`, com o porquê) e a origem do relógio também (`CONTA_DE`).
- **O que o Andamento já separou e a tela não junta de volta:** "cliente informado" é o primeiro flash ou fotografia que
  nomeou a ocorrência ao grupo do CLIENTE (a cópia do COS não conta, e a ocorrência sem OS não é nomeada); antes de o
  Andamento mandar a um cliente, isso não se mede. "Campo acionado" é a primeira passagem a "Técnico acionado" feita por
  pessoa ou pela OS aberta com religamento local. A passagem automática da Ronda COS (quando a tratativa remota passa do
  tempo) não é ninguém acionando o campo: aparece como **só automático**, em âmbar, e fica fora da conta. Medido em
  22/10/2026: 80 de 195 entradas em "Técnico acionado" em 7 dias foram esse escalonamento.
- **Decisões tomadas na construção, para o dono revisar** (cada uma é uma linha em `ocorrencias.py`):
  1. os prazos contam do **início da falha** (`CONTA_DE = "inicio"`), o mesmo relógio do escalonamento a campo e do MTTA
     da Ronda COS. A outra leitura é a hora em que a Ronda COS registrou a ocorrência — mediana de 24 min depois do início
     na Thopen, e é essa demora que empurra o flash para depois dos 15 min;
  2. no **religamento remoto** o cliente sabe pelo aviso da volta (decisão de 21/10/2026: "pode ser só a normalização"):
     quando a volta foi avisada antes da ocorrência, é essa a hora de "cliente informado";
  3. normalizada **sem ir a campo**: dentro dos 30 min, "não precisou"; depois, "sem campo", em âmbar, fora da conta;
  4. o prazo se compara em **minutos inteiros** (o início é digitado em minutos; "em 30 min (prazo 30 min)" lido como fora
     por causa de segundos seria a tela se contradizendo);
  5. o link "abrir na Ronda COS" abre o **Console do Nexus** (a moldura de `/t/cos/console`) com `?registro=`
     (`ocorrencias.link_do_console`), e só para quem abre o Console e com o site da Ronda COS ligado. ⚠ Até 30/11/2026
     saía do endereço do Andamento na porta 3000, e com o Andamento em HTTPS (27/11) virou
     `https://andamento.<IP>.sslip.io:3000` — ERR_SSL_PROTOCOL_ERROR. O dono: "já que existe no próprio Nexus".
- A tela vem **depois do Acompanhamento** no menu, como a Ronda e a Parede: o cartão do COS na página inicial leva à
  primeira tela pronta, e ela continua sendo o Acompanhamento.
- Testes: `tests/test_cos_ocorrencias.py`, com controle positivo (o escalonamento contado, "só automático" e "não
  precisou" contados como cumpridos, a régua de "antes do envio" desligada e o link de volta à porta 3000 do Andamento: vermelhos).

## Religamentos: onde o remoto resolve e onde se repete (26/10/2026)

*"Onde o religamento remoto resolve e onde se repete na mesma cabine?"* Lê a rota das Ocorrências (30 dias por padrão;
7 no filtro), com quatro campos que o Andamento passou a mandar para esta tela, sem mudar a versão do contrato:
`ativos` (as tags, na ordem de `equipamentos`), `tipo_falha_codigo`, `protecoes` e `religamento` (`remoto`, `local`).
O desfecho e a repetição são daqui (`nexus/cos/religamentos.py`).

- **O desfecho:** com remoto, **resolveu** (fechou sem ir a campo), **foi a campo depois** (veio a OS com religamento
  local ou o campo foi acionado por pessoa) ou **ainda aberta**; só com local, **só local**. A passagem automática a
  "Técnico acionado" não é ida a campo (a mesma regra das Ocorrências). O "Persistiu"/"Parcial" do religamento remoto
  fica só no checklist da OS na Ronda COS: a tela não o inventa.
- **A repetição** é pela tag do equipamento (a ocorrência de vários conta em cada um; sem equipamento, a usina inteira):
  repete com `REPETE_A_PARTIR` (2) e fica vermelho com `REINCIDENTE_A_PARTIR` (3), a régua de reincidência do RDO.
- **Andamento antigo** (sem os campos novos): conta o remoto que normalizou pela plataforma e a OS com religamento local,
  agrupa pelo nome, e a tela diz que está incompleta.
- Testes: `tests/test_cos_religamentos.py` (controle positivo: contando o escalonamento automático como campo, vermelho).
- **O PDF dos religamentos remotos com falha, por cliente** (01/12/2026, o dono: *"coloca uma opção de download desses
  relatorios por cliente no nexus"*): o formulário "Baixar PDF" da tela (cliente da aba, período De/Até, de 13/11/2026 em
  diante, até 186 dias) leva a `/t/cos/religamentos/remotos.pdf`, que segue a marca da tela Religamentos. Lê na hora,
  sem cópia, `GET /api/nexus/<cliente>/religamentos-remotos?desde&ate` (contrato `versao` 1: as ocorrências com o campo
  de religamento da abertura respondido que NÃO religaram — a tentativa sem sucesso e a sem tentativa, com o motivo) e
  cada print (`.../print/<id>`, os bytes; quatro de cada vez, só `image/*`). O PDF é de `nexus/cos/religamentos_pdf.py`:
  o resumo, as tentativas por resultado e as sem tentativa por motivo, cada uma com os prints reduzidos a JPEG. O print
  que sumiu da Ronda COS (a retenção apaga) vira a frase "não está mais no servidor". Sem nome de pessoa: o Andamento não
  manda quem registrou nem quem anexou. A falha do Andamento volta à tela com o aviso (`?pdf=falhou`). A THOPEN de 13/11
  a 01/12 (187 ocorrências, 206 prints) dá ~10 MB, montado em ~5 s.
  - Testes: `tests/test_cos_religamentos_pdf.py` (controle positivo: sem o filtro `image/*` e sem a trava do cliente,
    vermelhos).

## Acionamentos e distribuidoras: quem aciono e o canal da distribuidora (26/10/2026)

*"Quem aciono e qual o canal da distribuidora desta UF?"* Duas metades, duas fontes (`nexus/cos/acionamentos.py`):

- **Quem aciono** é do cadastro do Nexus: o Supervisor de Campo da região da usina (ou "vaga"), o Responsável O&M e o
  técnico, o eletricista e o mantenedor da usina, com o contato que o cadastro guarda cifrado (o da ficha da usina, ou o
  corporativo da pessoa, ou o pessoal). Decifrado só para a tela, com link `tel:`; nada disso é gravado nem vai ao
  Andamento. Sem `NEXUS_CHAVE_CADASTRO`, a tela diz e não mostra contato.
- **A distribuidora** é do Andamento: `GET <Andamento>/api/nexus/<cliente>/distribuidoras` (`ler_distribuidoras`,
  `versao: 1`, 60 s de cópia): a UC de cada usina (a planilha do cliente que a Ronda COS usa para abrir o chamado; sem
  titular nem CNPJ), o canal de cada concessionária (o SMS de registro com o formato e a confiança, e o canal para abrir
  à mão, que a Ronda COS declara em código) e os chamados de 30 dias com o protocolo (o "por" só como sistema ou pessoa).
  Usina sem UC lá usa a concessionária do cadastro, casada ao canal pela mesma chave da Ronda COS
  (`chave_da_concessionaria`); nome que não casa fica "canal não levantado", sem chute.
- **A ligação** da usina do Andamento ao cadastro é pelo código (o `Ligador` dos fatos). A que tem UC lá e não liga aqui
  é listada no pé da tela, para o conserto no cadastro (Base → Ligações).
- **Número pela metade não vai à faixa:** sem a leitura do Andamento de todos os clientes, "com canal", "chamados" e
  "pedem ação" saem como "—". O Andamento de antes da rota responde 404, e a tela diz por cliente.
- Testes: `tests/test_cos_acionamentos.py` (controle positivo: sem o telefone pessoal como reserva, vermelho).

No celular (25/12/2026) cada linha das três tabelas é um cartão (`cn-tab--cartao`, `campo.css`): só a usina aparecia, e
quem se aciona ficava fora da tela.

## Passagem de turno: a R12 no banco do Nexus (26/10/2026)

*"O que o próximo turno precisa saber e quem assumiu?"* — R12: a passagem é registrada no sistema; sem registro, ela não
aconteceu. Nada disso existia: a Ronda COS só sabe os turnos e deduz o plantonista pelas ações nas ocorrências. **O Nexus
é a fonte**: livro `nexus_cos_turno` · `fato_passagem_turno` (`nexus/cos/turno.py`, no catálogo antes da 1ª gravação),
1 linha = 1 evento (`passagem` ou `assumiu`) sobre 1 troca, só acrescenta. Quem e o texto vão cifrados (o Cofre, como o
acompanhamento das Contestações); a pessoa liga pelo `pessoa_hmac`. Por mexer em `nexus/dados/` (catálogo e
`explica.py`), o pedido sai da área do COS e precisa da revisão do Levi.

- **Os turnos** são os da Ronda COS (`TURNOS`: dia das 06:00, noite das 18:00; `turnoInicio` de lá). Mudou lá, muda aqui.
- **A troca de cada passagem** (`destino`): a do fim do turno em curso, ou a que acabou de acontecer se escrita até
  `TOLERANCIA_MIN` (60 min) depois dela, com o atraso dito na tela. Quem já assumiu essa troca está no turno novo e
  escreve para a seguinte. Mais de um operador escreve na mesma troca (cada um a sua carteira).
- **Assumir:** só a troca que começou o turno em curso (ou a seguinte, a menos de 60 min), só com passagem e nunca a
  própria passagem. A senha de administrador lê e não grava (não diz quem é a pessoa).
- **A situação de cada troca:** sem passagem 60 min depois da hora, **sem registro** (vermelho: não aconteceu); com
  passagem e ninguém assumindo, **ninguém assumiu** (âmbar). A faixa conta só as trocas que já fecharam, em 7 dias.
- **O que estava aberto** na hora da passagem (`abertas_qtd`, `criticas_qtd`) é a soma do Andamento entre os clientes;
  com um cliente sem leitura, vai vazio (número pela metade não se grava). Sem o Andamento ligado, a passagem vai sem ele.
- Testes: `tests/test_cos_turno.py` (o relógio, a situação, a gravação cifrada, as recusas e a tela), com controle
  positivo (sem a trava da própria passagem ou sem o "sem registro", vermelhos).

## OS em aberto: o Panorama da Ronda COS (27/10/2026)

*"Que OS o COS abriu e seguem abertas no Fracttal, e há quanto tempo?"* — a tela "OS em aberto" da Ronda COS (o Panorama),
no Nexus, logo depois da Passagem de turno (pedido do dono). Só lê.

- **De onde:** `GET <Andamento>/api/nexus/os-abertas` (`ler_os_abertas`, `versao: 1`, 60 s de cópia), um retrato de TODOS
  os clientes numa resposta (a varredura da Ronda COS lê o Fracttal inteiro de 30 em 30 min). O Andamento de antes da rota
  responde 404, e a tela diz que ele ainda não a tem.
- **O que entra é regra de lá**, e o Nexus não refaz: só corretiva emergencial, religamento e religamento remoto (o que o
  COS abre); fora a classificação programada (a vazia fica), a usina de teste e o assunto encerrado (normalizada na Ronda
  COS **e** 100% no Fracttal; a normalizada abaixo de 100% fica). A situação (`pendente` ou `concluida` = feita, falta
  finalizar) e o alerta (pendente há mais de 1 h sem reconhecimento) também vêm prontos. A tela diz quantas cada corte tirou.
- **Daqui** (`nexus/cos/os_abertas.py`): os filtros (situação, com a pendente no padrão; cliente, tipo, idade, só sem
  registro, busca pelo nº, usina ou ativo), a idade na hora em que a tela abre (em horas até 48 h, como o Panorama conta)
  e as contas. As pílulas de cliente, tipo e idade contam sobre a situação, ANTES dos outros filtros; o alerta é do painel
  inteiro. A varredura parada há mais de 90 min (três passagens) acende o aviso: uma OS fechada pode seguir na lista.
- **Sem nome de pessoa e sem texto livre:** quem abriu, o responsável, a descrição, a nota e quem reconheceu ficam na
  Ronda COS. O detalhe abre no **card da OS** do OS Creator (`oscreator/card_os_abrir.html`, com o login do Fracttal de
  quem clica); reconhecer o alerta é na Ronda COS.
- Testes: `tests/test_cos_os_abertas.py` (controle positivo: a pílula contando depois do filtro, o padrão em "todas", o
  alerta pela situação e o 404 sem a frase própria, vermelhos).

## Ocorrências (até 12/11/2026, "Normalizações"): as em andamento e a hora da volta pela Ronda COS (27/10/2026)

**12/11/2026, a Ocorrências** (o dono, no protótipo do COS: a tela unificada "segue o padrão da tela de Normalizações"; o
protótipo desenhado do zero ele recusou). O id e o endereço ficam (`normalizacoes`): as marcas de Base → Acessos e os
favoritos são pelo id. No mês corrente, as ocorrências **em andamento** entram no topo da mesma tabela, no mesmo formato
de linha, com a pílula azul "Em andamento", e o filtro **Situação** separa as duas; nos meses de antes, só as
normalizadas (o mês é o da volta). Os números das normalizadas (total, OS aberta, mediana, hora real) contam só elas; as
em andamento têm o delas na faixa (e as de 7 dias ou mais).
- **De onde** (`_andamento_cos` na rota, `normalizacoes.andamento`): a fotografia de cada cliente (o que está aberto
  agora, de qualquer data: a Santarém aberta desde julho aparece), o ciclo de 7 dias (o início, o tipo, as proteções, as
  notas, quem abriu a OS) e o Panorama das OS abertas (o status da OS). São as cópias da Ronda e da Prazos da R04. A já
  normalizada (na memória ou no ciclo) não entra: conta uma vez, pela normalização. O cliente cuja fotografia não veio
  fica fora, e a tela diz.
- **A operação assistida** (30/11/2026, o dono: "Porque não encontro essa ocorrência de operação assistida?", a
  Aparecida do Taboado 3, inversor 1.3, aberta desde 19/10): o Andamento tira as 7 usinas da assistida da fotografia da
  Thopen (`regras/escopo.ts`, 19/11/2026), e a "Thopen - Operação Assistida" é cliente só de card, fora de `clientes()`.
  A aberta delas entra pelas abertas da API das normalizações (`fora_do_escopo_oem`, `_item_aberta_da_api`), uma vez, com
  "· operação assistida" na etapa. A de O&M que só a API traz continua fora (a fotografia manda nela).
- **A linha:** o Indisp. conta até agora ("e contando"; em dias depois de 48 h); na Normalização, em que pé ela está (a
  etapa e o que aguarda); as Proteções da abertura (o trip); a **Geração parou** pelo tipo (`PARAM_PELO_TIPO`: Sim nos
  desligamentos e na atuação de proteção; na falha de comunicação e no inversor offline "responde na volta", e "a
  conferir" quando foi aberta com a geração interrompida: pela regra do dono de 09/11, é desligamento); No Fracttal pelo
  Panorama, "Nova" quando a varredura ainda não viu a OS (`OS_NOVA_MIN`, 40 min) e "Fechada" quando a OS saiu das
  abertas com a ocorrência ainda aberta no COS; a conferência da OS só começa na normalização ("—").
- O CSV leva a coluna **Situação** no fim (as de antes não mudam de lugar) e se chama `ocorrencias-<mês>.csv`.
- A **OS em aberto** sai do menu e abre por dentro desta (`dentro_de`): quem a tinha marcada continua vendo.
- Testes: `tests/test_cos_normalizacoes.py` (as em andamento no formato da normalização, a OS nova, só no mês corrente,
  a Situação, os números das normalizadas iguais, a tela e o CSV).


*"Quando cada usina voltou, e a OS dela já fechou no Fracttal?"* — Levi: "Gostaria de inserir no COS" a API de
normalizações da Ronda COS (o guia `API-NORMALIZACOES.md`, do dono da Ronda COS). Por que importa: o Fracttal só encerra a
OS quando o técnico fecha, muitas vezes dias depois da volta; na semana até 27/10/2026, 208 de 341 normalizações tinham a
OS aberta no Fracttal (a OS 16702, de Mandaguaçu, normalizada em 19/10 às 05:53, seguia "em processo" oito dias depois).
A tela só lê. **Desde 29/10/2026 a memória vai ao banco** para a disponibilidade da Thopen (Levi: "calcule a
disponibilidade por lá usando o de-para como referência"; as decisões dele: o Nexus grava, vale só para a Thopen, conta
só o que está nas normalizações): `nexus/cos/normalizacoes_banco.py` grava `nexus_cos_normalizacoes · fato_normalizacao`
(1 linha = 1 `registro`, a usina ligada pelo código do Fracttal contra o Registro mestre, os dias de Brasília, a hora da
falha e da volta, o tipo, `geracao_parou` 1/0, as proteções em código) de hora em hora, entre :22 e :27, só onde a chave
do Andamento está (o servidor) e só com a memória completa e sem erro. Os dois nomes de pessoa e o texto livre não vão.
O ativo que junta várias usinas no Fracttal (o THPN-PHS100, "Pharmas 2, 3 e 4", que o COS usa desde novembro) é
repartido numa linha por usina (`CONJUNTOS`, 01/12/2026; regra no docstring do módulo e em `nexus/dados/CLAUDE.md`).
A régua (que tipo conta, a janela solar, o kWp) é da plataforma (`plataforma/disponibilidade.py` do PerformancePainel).
**Desde 30/10/2026 vão também as ainda abertas** (Levi: "para as em aberto contar na disponibilidade precisamos puxar os
dados dessa fonte"; a OS 16958 de Santarém, inversor parado desde 12/07 aguardando peça, não contava nada): na mesma volta,
`fato_ocorrencia_aberta` é o retrato das abertas da Thopen pela fotografia do Andamento (`GET /api/nexus/Thopen`, a lista
`ocorrencias` de cada usina, a da tela Ronda), completado pela rota das ocorrências de 30 dias quando a fotografia não
manda as tags, o código do tipo ou o início (`equipamentos_de` diz de onde veio a tag); sem a tag, o equipamento que o
COS cita pelo nome vai em referência curta (`equipamentos_citados`: "Inversor 2.7" → `INV2.7`; a OS 16958 de Santarém só
tinha o nome, e a régua contava um inversor médio na usina errada). O tipo pelo rótulo vira código
pelas normalizações (a API delas manda os dois). A que já está normalizada na memória não entra: conta uma vez, pela
normalização. Na falha da fotografia, o retrato de antes fica, com a hora dele (`abertas_em` na `atualizacao`). Impacto,
falha em texto, a última nota e o que se aguarda não vão. **Desde 12/11/2026 a API das normalizações manda as abertas**
(o dono da Ronda COS: "é só acrescentar `abertas=sim` na consulta. Elas vêm com `aberta: true`, `normalizado_em: null`
[...]. Ao ligar, releia uma vez desde 2026-08-01, depois siga o cursor"): a conferência de outubro da Thopen achou 46 dias
com a parada aberta na Ronda fora da disponibilidade (a OS 16956 de Ribeirão Cascalheiras vinha da fotografia como
"Desligamento", sem a tag, e a plataforma a deixava fora; a usina saía 100% em outubro). O pedido leva `abertas=sim`, a
memória vazia começa em `RELER_DESDE` (01/08/2026) e a aberta fica nela enquanto estiver aberta, de qualquer data; a
leitura separa `itens` (só as normalizadas: a tela, o Comando, o `fato_normalizacao`) de `abertas`. No
`fato_ocorrencia_aberta`, a aberta da API vence a fotografia nas tags (`equipamentos_de` = `normalizacoes`), no código do
tipo, no início e na `geracao_parou`; a fotografia segue com a etapa e os dias em aberto, e a aberta só da API entra
também (só a da Thopen). O relatório da volta conta `abertas_da_api` e `abertas_so_da_api`. A plataforma não muda: lê as
duas abas como antes. **O Atualizar do Dashboard Thopen (03/11/2026**, Levi: "fiz
umas alterações nas normalizações e precisava trazer"): a correção feita no Andamento esperava a volta da hora. O 5080
grava o pedido em `thopen_pedidos · atualizacao` (1 linha por clique da conta da Grid, só a hora) e o laço confere de
minuto em minuto pela versão do livro (uma leitura da listagem): o pedido mais novo que a última gravação faz a volta na
hora (`forcar`), no máximo uma a cada 2 min; a volta que não grava (a memória ainda carregando) tenta de novo. A
plataforma vê a gravação nova e refaz a conta da Thopen (o `CLAUDE.md` da plataforma). Prova:
`tests/test_cos_normalizacoes_banco.py`.
**O relato ao cliente no fato (09/11/2026**, o dono: "precisamos, de alguma forma, unir todas as informações para uma
informação final e completa pro cliente"): `relato_cliente` e `relato_continuacao`, que a API de normalizações passou a
mandar, vão ao `fato_normalizacao` (as duas últimas colunas). A Plataforma mostra o relato no Comentário do primeiro dia
em que a ocorrência aparece, e a continuação nos dias seguintes, no lugar da linha montada com o tipo, as horas, a
proteção e a OS. Não é texto livre: a Ronda COS monta o relato por regras fixas, sem copiar as notas, e a regra 8 segue
valendo para `impacto`, `detalhes` e `informe`. As colunas são calculadas na leitura da API, então valem para todas as
normalizações desde 01/10/2026 depois que o processo relê a memória (no deploy).
**O comentário do dia pronto (09/11/2026**, o dono: "Eu só preciso que os comentários cheguem ao cliente pra
explicar corretamente porque a disponibilidade está baixa naquele dia"): a Plataforma de Performance monta o Comentário
dela com o tipo, as horas, a proteção e a OS, e o código dela não é deste repositório. Para a mudança de lá ser uma
linha só ("se o Nexus tem o comentário desta usina e deste dia, mostra"), o Nexus monta o texto inteiro:
`fato_comentario_dia` no mesmo livro (`comentarios_do_dia`), 1 linha = usina × dia de Brasília em que a parada tocou o
horário de sol (`JANELA_DO_SOL_H`, 06h–18h: a parada da noite não explica o dia; a OS 15789 de Primavera, de 07/10 19:27 a
08/10 07:40, é de 08/10). A coluna `relato_do_dia` leva o relato no 1º dia da ocorrência e a continuação nos
seguintes; a ainda aberta vai como "<evento> desde <início>, em atendimento pelo COS" (o evento pelo tipo e pela
referência curta citada: CAB2 → Cabine 2); várias no mesmo dia, uma por linha (`\n`), pela hora de início, com
`registros` e `os` dizendo quais. A normalizada sem relato não entra (o dia fica sem comentário do Nexus, e a
Plataforma usa a linha dela). O nome da coluna não é "comentario": é nome proibido na governança (`PROIBIDAS`, texto
pessoal), e o relato não é texto pessoal. Mexe em `nexus/dados/` (catálogo e `explica.py`): o pedido sai da área do COS.
**Quem ganha o comentário** (`entra_no_comentario`, 25/11/2026 à tarde): **todas as usinas, em todo dia a partir de
01/10/2026** (`COMENTARIOS_DESDE`, o começo da memória), de toda ocorrência normalizada que tocou o sol do dia, também a
que começou antes (a 16956 de Ribeirão Cascalheiras, de 09/09 a 12/11, leva o relato em 01/10 e a continuação depois).
Antes era a Aparecida (ADT100) desde sempre, as outras usinas só com a ocorrência que começou a partir de 10/11 e a
operação assistida a partir de 01/11. O relatório de outubro da Thopen saiu com o comentário em branco (Pharma II,
Santana do Ipanema) ou errado (Inhapi: "Desligamento Cabine 2" no que a Ronda COS tem como QGBT 2 e SKID 2), porque sem a
linha do Nexus a Plataforma monta o comentário sozinha, e só do desligamento. O dono: "Sim, subir hoje". Medido em 25/11:
1.092 dias novos (842 de outubro e 250 de 01 a 09/11), em 81 usinas. ⚠ A linha só chega à Plataforma com a usina ligada (`usina_id`): Pacaembu (Areia Branca), Nova Iguaçu,
Rondonópolis, Monte Aprazível, Aparecida do Taboado 3 e Sol Maior não estão no Registro mestre, e as chaves delas no
de-para estão ignoradas desde 04/10 ("fora da operação da Grid"). Prova: `tests/test_cos_normalizacoes_banco.py`.
**A aberta no comentário** (`aberta_entra_no_comentario`, 25/11/2026, o dono: "Sim, nível 1"): entra só a aberta que
para a geração (desligamento de usina, cabine, SKID, QGBT ou inversor; atuação de proteção; falta da concessionária; ou a
"geração parou?" = sim), como "Inversor 2.7 desligado desde 12/07 às 06:00, em atendimento pelo COS." (o nome sai do que
o COS citou ou, sem isso, da tag: `_citados_dos_codigos`). A falha de comunicação, a string, o ventilador, o tracker, a
estação, o relé e a sem tipo ficam fora: foi a repetição delas na Mandaguaçu que tirou as abertas em 09/11. Medido em
25/11: 15 das 72 abertas da Thopen, 258 dias. Normalizada, a linha da aberta dá lugar ao relato.
**O furto na aberta** (30/11/2026, o dono, ao ver a Aparecida III: "cadê as informações dos furtos? tá muito genérico" e
"Sim, fazer agora"): a aberta cujo texto do time diz furto ou roubo entra de qualquer tipo, também a de string, e o texto
diz o furto: "Furto de cabos de strings nos inversores 1.4, 1.5 e 1.8 desde 17/11 às 13:13, em atendimento pelo COS." ou
"Inversor 1.2 desligado por furto de cabos de strings desde ...". O texto do time vem da descrição e das notas de pessoa
da API (e da falha e da última nota da fotografia). `furto_dos_textos` não conta "não houve furto", "suspeita" ou
"possível furto". Só o código vai ao banco, na coluna `furto` do `fato_ocorrencia_aberta` (regra 8). Vale nos dias a partir
de `FURTO_NO_COMENTARIO_DESDE` (01/12/2026): novembro ficou com o texto escrito à mão na Plataforma (`comentarios_pv` do
PerformancePainel). Medido em 30/11: 5 das 79 abertas da Thopen (Aparecida 3 e Guaratinguetá 5), sem falso positivo.

- **De onde:** `GET <Andamento>/api/normalizacoes?desde=&limite=` (contrato `versao: 1`, a mesma chave `X-Nexus-Chave`). A
  API é **incremental**: devolve `cursor` e `mais`. O Nexus guarda em memória (`nexus/cos/normalizacoes.py`) desde o
  1º dia do mês mais antigo da tela (desde 01/10/2026: `PRIMEIRO_MES`), **por `registro`** (o mesmo registro volta com o estado novo e SUBSTITUI: o cursor fica 2 min atrás do
  relógio de propósito), e pergunta pelo cursor a cada minuto. A 1ª carga vem em páginas de 500 com 15 s de teto (lá,
  360 itens levam ~2,4 s); no máximo 4 páginas por pedido da tela, e o resto no pedido seguinte, com o aviso "carregando".
  Falhou: a memória continua, dita velha, e a próxima tentativa espera 1 minuto. O processo reiniciado (deploy) carrega
  de novo. 404 = o Andamento sem a rota. **A cópia completa que venceu volta na hora e a pergunta vai por trás** (a thread
  `nexus-cos-normalizacoes`, uma de cada vez; 29/10/2026): o clique depois do minuto esperava a Ronda COS (com ela a 3 s, o
  filtro levava 3,2 s, e todos os que abriam a tela esperavam juntos na trava da carga). Sem cópia, ou com a 1ª carga pela
  metade, a leitura segue na hora.
- **O filtro é da página** (29/10/2026, Levi: "eu carrego a primeira vez e ele inventa de carregar sempre que clico"):
  cada filtro recarregava a página inteira (1,1 MB com ~1.000 normalizações no mês). As linhas do mês vêm todas, cada uma
  com o que cada filtro olha (`data-f-*`, a busca em `data-f-busca`, as contas da faixa em `data-aberta`, `data-dias`,
  `data-fora`, `data-hr`), e `static/cos/normalizacoes.js` só mostra e esconde, refaz a faixa e troca o endereço; a página
  aberta já filtrada chega com as de fora escondidas. O mês continua indo ao servidor. As contas são as do `painel`, de
  propósito iguais (as opções contam o mês e não mudam; o % arredonda como o Python): por isso não usa o
  `filtro-local.js`, que conta em cascata. Conferido no navegador: 10 combinações de filtro, as contas e as linhas iguais
  às do servidor, as 10 em 0,11 s.
- **O que é regra de lá:** o que é normalização, a hora da volta (`normalizado_em`, já a corrigida), `fora_min`,
  `hora_real` e a OS aberta no Fracttal (a varredura de 30 em 30 min de lá; `varrida_em`). **Daqui:** **o mês** pela hora
  da volta (o corrente no padrão e os anteriores só até outubro de 2026, `PRIMEIRO_MES`; 29/10/2026: "quero apenas de
  outubro para frente, não precisa carregar os outros meses", até ali eram 3 meses; os 1, 7 e 30 dias saíram em 27/10: "Pode tirar esses
  filtros de 7, 30 dias ou último dia"), os filtros, a faixa e "há quantos dias da volta a OS segue aberta" (7 dias ou
  mais em vermelho).
- **A tela, como o Levi pediu (27 e 28/10/2026, da 2ª à 4ª rodada):** as colunas OS, **Indisp.** (do início da falha
  até a normalização, em minutos e horas, nunca em dias: "Conta em minutos e horas"; "sem hora real" quando a volta não
  tem hora), Início, Normalização (com por onde foi registrada), Cliente, Usina (com a falha e os equipamentos embaixo),
  **Operador**, **Técnico** e No Fracttal, nessa ordem; sem a severidade (só no CSV). Filtros: cliente, usina (as do
  cliente escolhido), criado por (o operador), técnico, status no Fracttal (em processo, em verificação, fechada) e um
  texto livre (OS, usina, falha, equipamento, operador, técnico, informe). O "Como se conta" é a exclamação amarela ao
  lado do título, a macro `aviso` de `hseq/_legenda.html` (a mesma dos Extintores). As letras são 20% menores
  (`zoom:.8` no `.cos-norm`, "diminua o tamanho de todas as fontes em 20%"; até 820 px, `zoom:1`, desde 25/12/2026). **Exportar CSV** = `?formato=csv` com os
  filtros da tela (`;`, com BOM para o Excel; o texto que começa com `=`, `+`, `-` ou `@` vai com apóstrofo, para o
  Excel não o executar).
- **Operador e Técnico vêm da API** (desde 28/10/2026, `os_aberta_por` e `tecnico`; Levi: "boa, inclui lá"). Operador =
  quem abriu a OS, o operador de plantão (pela Ronda COS ou direto no Fracttal), em branco quando a OS já existia e só
  foi ligada; Técnico = o responsável atribuído no Fracttal, quem RECEBEU a OS (não prova quem foi ao local). São os
  únicos nomes de pessoa da API: só na tela e no CSV, o Nexus não os guarda (a memória é a do processo). **Nunca ler o
  Fracttal OS a OS para isso:** a 2ª rodada (27/10, `a37eeb7`) lia o `created_by` do REST, 30 OS por minuto, e saiu na 3ª
  ("Não precisa trazer o operador se for ficar puxando um a um no fractal, isso vai pesar muito nas requisições!"). As
  normalizações lidas antes de 28/10 não voltam sozinhas com os dois campos (a linha só volta quando muda): o Nexus relê
  desde o 1º dia do mês mais antigo a cada reinício, então o deploy os preenche. O "registrada pelo COS" embaixo da
  Normalização é o `declarada_por: pessoa` (até 27/10 dizia "Operador" ali, e confundia).
- **Proteções, Geração parou e Conferência da OS** (29/10/2026, Levi: "quero proteções, geração_parou e conferência da OS
  na tabela, quero que seja exportável também"), campos que a API passou a mandar em 29/10: `protecoes` (como o time
  escreve), `geracao_parou` (só na falha de comunicação, desde 28/10: Sim vermelho, Não verde) e `conferencia_da_os` (a
  Ronda COS relê a OS no Fracttal de 10 em 10 min: Aguardando técnico, Hora a corrigir (com os minutos da conclusão),
  Hora confere (falta finalizar), Finalizada, Travada, Ainda não lida; "—" = a OS não foi criada pela Ronda COS).
  Colunas depois da Usina (as duas primeiras) e no fim (a conferência); no CSV, todas as partes da conferência (tarefas,
  Data do Evento e conclusão no Fracttal, as duas diferenças em minutos, finalizada e lida em). Filtro **Tipo de falha**
  (29/10/2026, "quero um filtro para saber se foi falha de comunicação ou desligamento"): pelo rótulo da Ronda COS, com
  os tipos que existem no mês e quantas cada um (as opções vêm do dado, não de uma lista fixa daqui). Com 12 colunas, cada célula tem 7 px de folga dos lados e a Usina 150 px de mínimo: cabe em 1366 px.
  **Detalhes** (29/10/2026, "quero o campo detalhes no normalizações"): o `detalhes` da API (a ação, a descrição da
  ocorrência sem o planejamento do PCM e as notas das pessoas) numa linha de baixo, aberta pelo botão Detalhes embaixo do
  número da OS (o botão não abre o card da OS); a busca acha o texto e o CSV leva Ação, Descrição e Notas (juntas por
  " | "). É texto livre do time, às vezes com nome e telefone: só na tela e no CSV, e nunca texto real em teste (o guia
  da API, seção 2.3). O `impacto` não entrou.
- **As contas:** as opções dos filtros contam o mês, antes dos filtros; a faixa conta a lista filtrada SEM o status
  (senão a fatia aberta seria sempre 100%). A desfeita (`normalizada: false`) sai da lista e é dita à parte; a sem hora
  real fica na lista, marcada, e fora da mediana.
- **A chave e o endereço** só na tela Base → Chaves (o repositório é público).
- Testes: `tests/test_cos_normalizacoes_rapida_29_10.py` (a cópia vencida por trás, uma releitura só, as linhas do mês
  com os atributos e as de fora escondidas; 7 mutações pegas) e `tests/test_cos_normalizacoes.py` (o upsert pelo registro, a paginação que continua, a pausa de 1 min depois
  da falha e a desfeita fora: mutados, vermelhos; os filtros, as colunas, a Indisp., o operador e o técnico e o CSV).

**A versão do cliente (22/12/2026).** O cliente (e o administrador no Modo cliente) abre o mesmo endereço na versão dele
(`_ocorrencias_do_cliente`, `cos/ocorrencias_cliente.html`; a leitura é `ocorrencias_do_cliente()`, a mesma do cartão do Início dele): as usinas dele no mês do topo, sem pessoas, texto do turno,
conferência nem CSV, com a disponibilidade por dia, filtros próprios e Excel. Cliente de quem o COS nunca registrou ocorrência é "sem leitura",
e não "nenhuma": achar a usina no Fracttal não quer dizer que o COS a acompanha (27/12/2026). Mudou o item do `normalizacoes.painel`? `campo/versao_cliente.ocorrencias` muda
junto. A ligação da usina sem código no cadastro está em "Os nove pedidos" de `nexus/torres/campo/CLAUDE.md`.

**No Nexus Pocket (27/12/2026).** `/t/cos/normalizacoes/pocket` (`?usina=`, `?mes=`, `?pagina=`) e `/pocket/<registro>`, só JSON e só
leitura, sobre as mesmas leituras e a mesma conta do painel (`nexus/pocket/ocorrencias.py`). A lista não leva nome de pessoa nem o
texto do turno: só a ficha, uma por vez. `lida: false` quer dizer sem leitura, e a tela mostra um traço em vez de zero (a usina da
operação assistida nunca vem na fotografia: conta como lida quando as normalizações chegaram e trazem alguma dela; e o mês sem nenhuma
só é "nenhuma" na usina que o COS já registrou ou que está numa fotografia). `parcial: true`,
que faltou a fotografia de algum cliente. `?usina=`
que não é número responde 400. Mudou o item do `normalizacoes.painel`? Confira o `ocorrencias.py` junto. Prova: `tests/test_cos_pocket.py`.

## Fechamento do mês: o que falta corrigir antes de a disponibilidade congelar (29/12/2026)

**Para que serve.** O mês da Thopen congela no dia 10 do seguinte, e o número sai das ocorrências da Ronda COS. A tela junta as
que ainda têm algo a corrigir, da que pesa mais para a que pesa menos. Nasceu para cobrir a licença de quem fazia isso com um
script no próprio PC (`paradas.ps1`, da habilidade "demandas do COS"), que exigia a chave da Ronda COS na máquina: o Nexus já
lê a mesma API, então ninguém mais precisa da chave.

**Só lê.** Corrigir é no Console, com o login de quem corrige; a ficha (a linha aberta) diz o botão de cada caso e abre a
ocorrência em `/t/cos/console?registro=`, que acha a de qualquer idade, mesmo sem OS.

**De onde vem.** A memória da tela Ocorrências (`NO.ler`), sem leitura nova. As regras em `nexus/cos/fechamento.py`, as mesmas
do script:

- **conta como parada:** desligamento, atuação de proteção, inversor offline e falha da concessionária. Falha de comunicação só
  com `geracao_parou: true`; sem resposta (`null`) não conta e vira pendência. `hora_real: false` não conta, de qualquer tipo; o
  `null` não é isso;
- **horário de sol:** 07:30 às 17:30 na Thopen, 06:00 às 18:00 nos outros;
- **repetida:** a mesma usina e o mesmo conjunto de equipamentos, em duas paradas que contam e se cruzam. É achada no mês
  inteiro, antes dos filtros: filtrar um dia não pode esconder o par;
- **a ordem:** o que está errado com certeza (aberta, sem a volta, sem a resposta) antes do que é só conferir (mais de 24 h,
  repetida, sem causa); dentro de cada um, usina inteira, cabine, inversor e as horas de sol;
- **o mês que abre:** até o dia 9, o de antes (é ele que ainda aceita correção). O prazo só aparece na Thopen.

**Quem vê.** Sem `do_setor`, de propósito: só a gestão e quem for marcado em Base → Acessos.

**Como provar.** `tests/test_cos_fechamento_2912.py`. Em 29/12/2026 a conta foi comparada com a do script nas mesmas
ocorrências reais (4.085 normalizadas e 78 abertas, do livro `nexus_cos_normalizacoes`): Thopen em novembro e dezembro, e mais
três clientes em dezembro, com os totais, as seis listas e o "conta" de cada linha iguais. O livro não guarda a causa: a lista
"Sem causa" só se confere com a API ligada, no servidor.

**O que não tem tela.** A hora de INÍCIO não se corrige em lugar nenhum da Ronda COS. A lista de espera e o registro das
correções seguem fora do Nexus: seriam dado novo no banco (catálogo primeiro, `nexus/dados/CLAUDE.md`).

## Mesa do operador e Desempenho da equipe: as mesas da R04 (05/11/2026)

Spec R04: "cada operador tem uma carteira de clientes, e o líder enxerga todas" e "Desempenho por mesa: MTTA, informado no
prazo e religamento remoto". As duas leem o Andamento e só leem. Logo depois do Acompanhamento no menu: ele segue sendo a
1ª tela pronta (o cartão do COS no Início, `test_casca_inicio`).

- **A carteira é a da Ronda COS** (decisão do dono, 05/11/2026): a aba "Operador x clientes" de lá, pela rota
  `GET <Andamento>/api/nexus/carteiras` (`ler_carteiras`, `versao: 1`, 5 min de cópia). Cada carteira vem com `pessoa` =
  HMAC-SHA256 do e-mail (minúsculo, sem espaço) com a `NEXUS_COS_ANDAMENTO_CHAVE`; o Nexus faz a mesma conta com o e-mail
  do login (`andamento.chave_da_pessoa`) e acha a carteira de quem entrou. O e-mail não vai ao Andamento e não volta de
  lá; os testes dos dois lados usam o mesmo vetor. Só o papel OPERADOR tem carteira (o supervisor e a gestão veem tudo lá,
  o "líder" da spec). Sem carteira, sem e-mail (senha de administrador) ou sem a leitura, a tela mostra todas as mesas e
  diz por quê; qualquer um troca para "Todas as mesas". Cliente da carteira que o Andamento não acompanha é dito.
- **Mesa** (`nexus/cos/mesa.py`): o aberto em cada cliente pela fotografia (a conta de `turno.aberto_no_andamento`; um
  cliente sem leitura deixa a soma em "—", não em zero), e as ocorrências ABERTAS dos últimos 7 dias com a etapa "cliente
  informado" ou "campo acionado" correndo o prazo ou atrasada, pelos vereditos da tela Ocorrências (`ocorrencias.linha`),
  a atrasada primeiro. Avisar e acionar são na Ronda COS, pelo link de cada linha.
- **Desempenho** (`nexus/cos/desempenho.py`), por cliente e por turno, sem nome de operador (decisão do dono: desempenho
  com nome é dado pessoal), em 7 ou 30 dias:
  - **MTTA** do início da falha até a hora em que o COS viu (`detectada_em`, o `detectado_em` da Ronda COS, obrigatório no
    desvio aberto pela tela desde 03/11/2026; decisão do dono). Mediana em minutos, com a amostra ao lado: o desvio do sync
    ou de antes do campo não tem a hora, e a espera negativa fica fora, como no MTTA de lá.
  - **Informado no prazo** sobre as já decididas (os `CUMPRIU`/`NAO_CUMPRIU` da tela Ocorrências); a que corre o prazo
    aparece à parte.
  - **Religamento remoto** das normalizadas (`religamentos.religamento`).
  - **O turno** é o do início da falha (`turno.TURNOS`). **A mesa** é cada conjunto de clientes das carteiras, com quantos
    operadores o têm e a de quem entrou marcada.
- Testes: `tests/test_cos_mesa.py` e `tests/test_cos_desempenho.py` (controle positivo: a espera negativa no MTTA, o
  pendente contado como no prazo, o e-mail sem normalizar no HMAC e o turno de 06h na noite, vermelhos; tirar o filtro "só
  abertas" da Mesa não muda nada, porque a etapa da ocorrência fechada nunca fica correndo nem atrasada).

## Ficha da usina: tudo o que o COS sabe de uma usina, numa página (09/11/2026)

*"O que está acontecendo nesta usina, quem eu aciono e isso já aconteceu antes?"* Por que existe: a mesma usina aparecia
em oito telas (Ronda, Ocorrências, Mesa, Parede, Religamentos, Acionamentos, OS em aberto, Normalizações) e em nenhuma
dava para abri-la. Das dez telas próprias do COS, só duas tinham link para outra tela do COS. A Mesa dizia "Campo a
acionar · atrasada", e para saber quem chamar o operador abria Acionamentos e procurava a usina de novo; para saber se
ela repete, abria Religamentos e escolhia o cliente de novo; para ver a OS, abria OS em aberto e filtrava de novo.

- **Endereço:** `/t/cos/usina/<código>` (o `codigo` da fotografia, o mesmo `usina_codigo` das outras rotas do Andamento:
  `THPN-ALT100`). `/t/cos/usina` sem código, ou com um código que o Andamento não tem (404), é a lista das usinas de
  todos os clientes com a busca (nome, código ou cidade), as vermelhas primeiro.
- **Não é tela do menu**, de propósito: não tem marca própria em Base → Acessos e abre para quem tem ao menos uma tela do
  COS (`setor_telas.pode`, "o resto da torre"). Uma `Tela` nova nasceria sem marca em nenhum setor, e o link nas telas
  daria 403 aos operadores até alguém marcar.
- **Cada bloco segue a marca da tela dona** (`_ve` em `__init__.py`): o "Aberto agora" pela Ronda, o ciclo pelas
  Ocorrências, os religamentos, as OS em aberto, as normalizações, a linha do tempo pela Parede e o "quem acionar", com os
  telefones, só para quem abre Acionamentos. Ninguém vê na ficha o que a tela não lhe mostraria. O bloco que a pessoa não
  vê nem é lido (os telefones não são decifrados).
- **Nenhuma conta nova** (`nexus/cos/ficha.py`): cada bloco passa pela conta da tela dona (`ocorrencias.painel`,
  `religamentos.painel(..., "todos")`, `os_abertas.painel(..., "todas")`, `normalizacoes.painel`, `acionamentos.painel`)
  e só recorta pela usina. As leituras são as mesmas cópias das telas (o ciclo de 30 dias é o da tela Religamentos). A
  ficha e a tela dizem sempre a mesma coisa.
- **A chave:** `ficha.mesma(a, b)` casa o código inteiro; sem o prefixo de um dos lados (o `cod` dos eventos, "VER100"),
  casa pelo sufixo. Dois prefixos diferentes são dois clientes. `ficha.achar` procura o código inteiro em todos os
  clientes antes de tentar o sufixo. Os eventos trazem só o `cod`: `andamento.eventos` passou a mandar também o
  `codigo` da usina da mesma fotografia, para o link sair com o código inteiro.
- **O "quem acionar"** liga a usina do Andamento ao cadastro pelo `Ligador` (`ficha.acionar`). Sem ligação, a ficha diz
  ("o conserto é no cadastro"); fora de operação no cadastro, também.
- **O link do nome:** a macro `usina_link` de `templates/cos/_usina.html` (importada `with context`, para o `{{ raiz }}`).
  Nas linhas que abrem o card da OS (OS em aberto, Normalizações), o clique no nome não abre o card.
- Testes: `tests/test_cos_ficha.py`. Controle positivo: o prefixo ignorado na chave, a ficha sem a marca por bloco, o
  evento sem o código inteiro e os religamentos sem o recorte, todos vermelhos.
- De quebra (09/11/2026): a Ronda rolava 61 px de lado no celular (as duas colunas de "Por problema" e "Fotografias"
  com 420 px de mínimo); a coluna agora encolhe até a largura da tela.

## Monitoramento: o kW ao vivo e a curva do dia das usinas com logger e do SunOP (09/11/2026)

*"Quanto cada usina com logger ou do SunOP está gerando agora, e como foi a curva do dia?"* O dono: "geração em kw ao vivo
com a curva de cada usina atualizando constantemente, somente as que tem logger e as que são sunop, as da plataforma.
Ignora esse monitoramento que já existe no nexus" (a Performance › Tempo real é a Plataforma de Performance, outra fonte).

- **De onde:** o cartão da tela de monitoramento da Ronda COS. A API de lá ganhou, em 09/11/2026, três rotas de máquina
  só de leitura (`/geracao/*`, abertas só no próprio servidor e com a chave do Andamento); o Andamento as repassa:
  `GET <Andamento>/api/nexus/geracao` (`ler_geracao`, uma linha por cartão: `id`, `fonte` SCADA/SUNOP, `usina_codigo`,
  `nome`, `sub_usina`, `cliente`, `kw`, inversores, `situacao{chave,texto}`, `lido_em`, `minutos_atras`, `fresca`,
  `tem_curva`) e `GET <Andamento>/api/nexus/geracao/curvas?passo=15` (`ler_curvas`: `inicio`, `passo_min` e o `kw` de cada
  passo, a média das amostras de 5 min gravadas). Contrato `versao: 1`. O contrato da Ronda COS está em
  `docs/NEXUS-TORRE-COS.md` de lá.
- **A espera:** a montagem fria do cartão (logo depois de um deploy da Ronda COS) passou de 7 s e, aquecida, fica em
  ~1 s; o Andamento espera a API até 12 s (agora) e 20 s (curvas). O Nexus espera 15 s e 25 s (`TIMEOUT_GERACAO_S`,
  `TIMEOUT_CURVAS_S`, e não os 5 s das outras rotas), guarda 20 s e 60 s, e na falha a última leitura boa fica, dita
  velha. O 503 do Andamento é a API da Ronda COS fora: a tela diz isso.
- **Nada de regra de geração aqui** (`nexus/cos/monitoramento.py`): o kW, a situação e o frescor são os do cartão. Daqui
  são os filtros (a escolha de clientes e usinas, a situação, a busca), a faixa e o desenho da curva. **Gerando agora** soma só as usinas com leitura
  nova (`fresca`): um número parado não infla o total. `kw` nulo é "—", nunca zero.
- **A curva** (`monitoramento.curva`): das 05h às 19h, no mesmo eixo para todas; a escala vai de zero ao máximo da
  própria usina (a plataforma não guarda o kWp, e um teto inventado mentiria); onde falta amostra a linha quebra, sem
  ponte. A série do SunOP é gravada pela Ronda COS desde 13/11/2026 (`SUNOP-<código>`); a planta ainda sem amostra vem
  "sem curva". Uma série por linha, sem legenda; o traço é o
  `--verde-texto` (3:1 de contraste nos dois temas, pelo validador do dataviz). A dica do mouse mostra o kW de cada horário
  (`static/cos/monitoramento.js`).
- **O inversor desligado no topo** (15/12/2026; o dono: *"em casos em que existe 1 inversor desligado, o card não sobe pro
  topo, é essencial que tenha isso, assim como alarme do desligamento"*). A usina gerando com um inversor parado tem a
  situação GERANDO e descia junto das que geram; a marca ao vivo ("1 desligado · 7/8") só pintava o cartão. Desde a mesma
  data a linha do Andamento traz o **alarme** do cartão da Ronda COS, reduzido (`alarme{motivo,texto,desde_min,
  inversores_fora,total_inversores}`; `null` sem alarme e na API de antes), e `grupo_da_linha` põe a usina que GERA com
  alarme `PAROU` no grupo **"Inversor desligado"**: vermelho (`--critico`), logo depois da parada e antes da sem
  comunicação (`_ORDEM_DO_GRUPO`, e o mesmo na "Atenção agora"), contado "com alerta", com o texto do alarme na linha do
  estado ("1 de 10 inversores sem gerar (INV03)"). ⚠ **A regra é a do alarme da Ronda COS, não daqui**: ele já tem a
  persistência (5 min a falha, 30 min o parado), o ciclo do código 39 no amanhecer e a guarda da noite; o estado
  instantâneo de cada inversor acenderia toda manhã. Só o `PAROU`: o alarme de comunicação parcial (um coletor de dois,
  "N fora da leitura") segue no grupo da situação. O videowall fica na ordem fixa e pinta o cartão
  (`.cos-tv-u--inversor`). Só o SCADA: o SunOP e o SolarEdge mandam `alarme: null`. E, junto, na Ronda COS: **a usina que
  desligou e depois calou continua "Parada"** (o dono: *"era pra continuar em vermelho, já que a ocorrência crítica de
  origem foi um desligamento"*), pela situação que ela manda (`desligada_ao_calar`, `scada.alarme.ts` de lá). Testes:
  `tests/test_cos_monitoramento.py`, com controle positivo.
- **Ao vivo:** a página pede `?parcial=1` a cada 30 s pelo `nexusPedir` e troca só o corpo (`_monitoramento_corpo.html`),
  sem recarregar nem perder a rolagem; com a aba escondida ou um campo em uso, espera. Os links do corpo saem sem o
  `parcial` (`_url_da_pagina`).
- **Quem vê:** `Tela.do_setor = COS`: o setor COS a vê sem marca em Base → Acessos. No menu, desde 12/11/2026, logo
  depois do Acompanhamento, que segue a 1ª tela pronta (`test_casca_inicio`), abrindo o que se usa no turno
  (`_ORDEM_DO_MENU`, a ordem do dono: Monitoramento, Passagem de turno, Ronda, Parede; Ocorrências; Mesa, Desempenho,
  Prazos da R04, Religamentos, Acionamentos).
- **A visão por usina** (12/11/2026, o dono: "a visão da usina por gráfico, mas ao clicar quero ver o gráfico dos
  inversores, e se tiver algum inversor desligado, sinalizar"): no lugar da tabela, um cartão por usina (o kW, a situação
  e a curva do dia), agrupado por cliente, e em cima a **"Atenção agora"** (a mesma conta do videowall, `MO.parede`, agora
  também na tela normal). Clicar no cartão abre a janela dos inversores (`cos/_inversores.html`,
  `static/cos/inversores.js`): a curva da usina e a de cada inversor, o estado de cada um ao vivo de 3 em 3 s, e "aberto
  no COS" no inversor com ocorrência (`MO.abertas_de_inversor`). **Quem lê, desde 12/11/2026 à tarde, é o SERVIDOR do Nexus** (o dono: "o monitoramento do nexus ainda não ta igual do prototipo, corrija"): a janela pede `/t/cos/monitoramento/ronda-api/scada/monitoramento` e `.../scada/curva/<loggers>?dia=`, os mesmos caminhos da API da Ronda COS, e a rota `monitoramento_ronda_api` lê o Andamento (`/api/nexus/geracao/scada` e `/scada-curva`, a chave de máquina) com `AND.ler_ao_vivo`: 2 s de cópia para o ao vivo (60 s para a curva) e um pedido só por leitura no ar, então dez pessoas com a janela aberta são uma leitura a cada 2 s. Sem login da Ronda COS; o portão de setores dá a rota a quem vê o Monitoramento (ela mora debaixo dele). Com `NEXUS_COS_API_URL`, o navegador volta a ler a API direto, com o login da pessoa.
- **A leitura ao vivo em gzip** (15/12/2026; o dono, com a janela da Rio do Peixe I parada em "Lendo os inversores na
  Ronda COS…": *"a demora pra abrir essa tela ta me incomodando muito"*). Medido no Andamento no mesmo dia: a leitura ao
  vivo (`/api/nexus/geracao/scada`) tinha 1.780.543 bytes de JSON, 141.171 em gzip; o Andamento a montava em 0,2 a 4,6 s,
  e os pedidos deste servidor chegavam lá de 7 a 36 s um do outro, quando a tela pede 3 s depois de cada resposta.
  Ninguém comprimia. Agora `AND._pedir` manda `Accept-Encoding: gzip` e abre o que vier (`_corpo`; o Andamento só
  comprime quando o pedido diz que aceita, e o de antes respondia igual), e a rota `monitoramento/ronda-api/...` devolve
  gzip ao navegador que aceita, feito UMA vez por leitura (`AND.corpo_em_gzip`, guardado com a mesma chave e hora da
  cópia de `ler_ao_vivo`), em vez do `jsonify` de 1,78 MB a cada pedido. Sem o cabeçalho, como antes. Testes:
  `tests/test_cos_monitoramento.py` (os dois de 15/12), com controle positivo nos três pontos (o cabeçalho, a rota e a
  compressão única).
  - **E a curva da usina não espera a gravada** (mesmo dia; o dono, com a janela da Jucurutu 1.2 só com o ponto ao vivo:
    *"Quando abro as vezes demora muito pra mostar o grafico, fica só desse jeito e incomoda muito"*). Medido: o pedido
    da curva chegou ao Andamento às 08:20:23 e saiu em 12 ms, com a aba sem leitura ao vivo nova desde 08:04:55 — a
    espera era o caminho, não a curva. Enquanto a gravada de 5 em 5 min não chega, a da usina sai da série de 15 min que
    o cartão da grade já tem (`curvaProvisoria`, `baseDaUsina`, `static/cos/inversores.js`), com a ponta ao vivo por
    cima, e o texto diz qual está à vista ("a curva do cartão, de 15 em 15 min (a gravada de 5 em 5 min ainda está
    chegando)"). A gravada manda quando chega, vazia inclusive. A de cada inversor continua esperando a gravada: o
    cartão não tem série por inversor. Testes em `tests/test_cos_inversores_js.py`, com controle positivo.
- **O SunOP na janela e a contagem dele** (25/11/2026, o print do dono da aba Athon: "0 de N inversores" nos dez cartões
  e a janela sem gráfico). A contagem era o `CALC.InvsDisponivel` do portal, que vem ZERADO nas dez plantas (medido: a
  Capitão Poço com os 14 inversores gerando); a Ronda COS passou a contar os inversores que responderam, no mesmo sentido
  do SCADA. A janela, que parava num aviso para o SunOP, lê os inversores pela rota `sunop/monitoramento` (o Andamento
  `/api/nexus/geracao/sunop`, 15 s de cópia, `AND.TTL_SUNOP_AO_VIVO_S`; o portal é lido uma vez por minuto lá) e a curva
  de cada um pelo `scada/curva/SUNOP-<código>` de sempre. O laço do SunOP é de 20 s e só roda com cartão do SunOP na tela;
  `vivo` é a frota JUNTA (SCADA e SunOP), então a grade (a marca de inversor desligado, o "N/N inversores") e a janela
  tratam as duas igual. O estado do inversor do SunOP vem pronto da Ronda COS: em 0 kW com a usina gerando é "desligado";
  em 0 kW com alarme no portal, "em falha". O SunOP não guarda as strings: o detalhe mostra só a curva do inversor, e a
  janela nem pede o histórico delas. O dia e o zoom valem para ele (a série gravada).
- **Curva ou barras** (25/11/2026, o pedido do cliente: escolher entre a curva de hoje e as barras, "para comparar o
  desempenho dos inversores"): o seletor "Curva de hoje | Barras por inversor" fica no alto da tela normal
  (`[data-cos-vista-sel]`, fora do corpo trocado a cada 30 s; só com o ao vivo dos inversores, `cos_api`). A escolha vai
  no `<html data-cos-vista>` (o CSS esconde a curva e a linha do máximo, ou as barras) e no `localStorage`
  (`nexus.cos.monitoramento.vista`), por pessoa; quem nunca escolheu fica na curva, e o videowall também. As barras são
  desenhadas no navegador a partir da leitura ao vivo (`barrasDaUsina`, `desenharBarras` no `inversores.js`): uma por
  inversor, na ordem da usina, o kW de agora (ou a fração da nominal quando todos a têm), a cor do estado e a linha
  tracejada da mediana dos que estão gerando, sem limiar inventado. Testes no node: `test_cos_inversores_js.py`.
  **Na janela da usina também** (25/11/2026, o dono com a janela da Altair 5 aberta: "aqui tinha que ter a visualização em
  barra também"): o bloco "Cada inversor" tem Curvas | Barras, a MESMA escolha do alto da tela (trocar na janela troca a
  tela). Nas barras, um gráfico grande com uma coluna por inversor na ordem da usina, o eixo na unidade do que se compara e
  a mediana tracejada; o clique na coluna abre o inversor. O que se compara: **Agora (kW)**, ao vivo, ou **Energia do
  trecho** (`energiaDaSerie`: a curva GRAVADA de 5 em 5 min, cada ponto vale 5 min, nunca a ponta de 3 s), no dia inteiro
  ou no trecho do zoom; num dia que passou, só a energia e sem a cor do estado de agora. Com a nominal de todos, a energia
  vira kWh por kW. Nas barras, as curvas de cada inversor não são desenhadas (a grade está escondida).
- **Os inversores por SKID na janela da usina** (11/12/2026, o dono com o Castelo do Piauí aberto: *"A divisão por skid
  ficou mal organizada. Precisa deixar bem separado dentro do unico card"*). O cartão que junta vários coletores (Demerval
  Lobão, Macaíba e Castelo do Piauí da GreenYellow, Rodrigues 1, Parelhas, Rio do Peixe, Ipixuna 2C, União) manda `parte`
  em cada inversor ("SKID 1"), e o nome já sai "SKID 1 · INV01"; a janela ordenava só pelo estado e pelo número, e o
  INV01 do SKID 2 caía ao lado do INV01 do SKID 1. Com duas partes ou mais (`gruposPorParte`), "Cada inversor" abre um
  bloco por SKID, na ordem natural, com título e resumo ao vivo (`resumoDaParte`: quantos, quantos gerando, o kW somado), e
  o cartão do inversor diz só "INV01" (`nomeNoBloco`; o detalhe, a tabela e as barras seguem com o nome inteiro). Dentro do
  bloco vale a ordem de sempre. Com uma parte só, ou nenhuma, nada muda. ⚠ Junto: a ordem do estado usava `ORDEM[v] || 9`,
  e o DESLIGADO (0) ia para o fim; hoje é `posicaoDoEstado`, e o desligado vem primeiro, como o `ORDEM` manda.
- **O número de série do inversor** (26/11/2026, pedido do dono): o coletor 2026.11.26.1 lê o serial do equipamento, e a
  Ronda COS o manda em `numero_serie` em cada inversor de `/geracao/scada` (a chave nem vem quando não há; em 26/11 só o
  BER01 e o RCS estavam na versão nova). O servidor do Nexus repassa o cartão como veio. A janela escreve "S/N <serial>"
  (`textoDoSerial`) ao lado do nome no cartão do inversor, embaixo do nome nas barras (inclinado, depois dele), na dica da
  coluna, na tabela e no subtítulo do detalhe; sem serial, nada muda. O serial entra na assinatura da montagem: o que chega
  com o coletor atualizado aparece sem fechar a janela.
- **O nome de campo do inversor** (26/11/2026, o dono com o INV02 do Altair 1 aberto: "quero renomear esse INV 2 para INV3
  (que seria o correto em campo). Caso o inversor tivesse sido substituido, eu colocaria o SN do inversor Novo e já
  buscaria em tempo real"; a prévia aprovada fica na Ronda COS, `previa-renomear-inversor-nexus.html`). No detalhe do
  inversor, "Editar nome e S/N": "Nome em campo" e "Nº de série", com "Buscar" (onde o S/N está sendo lido agora), Salvar
  (o S/N novo só vai depois de buscado) e "Voltar ao nome do coletor". O cartão mostra o nome de campo com o do coletor,
  discreto (`textoDoColetor`, "coletor: INV02"); os nomes que esperam o S/N ficam numa faixa da janela, e com
  `provavel_troca` o atalho "Usar o S/N …" abre a edição já com o S/N novo; "Nomes e trocas dos inversores" é o
  histórico. **Quem grava e decide é a API da Ronda COS** (o nome segue o S/N, a troca de lugar, os 409), pelo Andamento
  (`/api/nexus/inversor-campo*`); o Nexus repassa em `/t/cos/monitoramento/ronda-api/inversor-campo*` (`AND._enviar`,
  que devolve a recusa COM o corpo, para a tela dizer a frase da API), põe o `quem` (o nome de quem está logado, nunca o
  que o navegador mandar), confere `_de_outro_site` na escrita e esquece a cópia do ao vivo depois de gravar. Só pela porta
  e só no cartão do SCADA (`podeEditarNome`): com `NEXUS_COS_API_URL` o botão não aparece. As frases da busca e da
  gravação são contas no node (`textoDaBusca`, `textoDoResultado`).
- **O detalhe de um inversor** (13/11/2026, o dono: "clicar num inversor e ver o gráfico individual desse inversor,
  junto com o gráfico das strings dele, individual ou em grupo, por exemplo por MPPT"): na janela da usina, o inversor é
  botão e troca o corpo pelo detalhe (`.cos-inv-det` no `cos/_inversores.html`; "Voltar à usina" e o Esc voltam, com o
  foco no inversor; o segundo Esc fecha). Mostra a curva dele (a gravada e a ponta), as entradas de agora (a corrente de
  cada string sob o MPPT que o coletor declarou; tensão, corrente e potência do MPPT) e as entradas **do dia**: Individual,
  Por MPPT ou Todas. Toda string tem a cor do índice dela (24 tons em ordem fixa, `--cos-str-1..24` no
  `static/cos/inversores.css`, escuro e claro; a mesma nos três modos), e no Todas o chip DESTACA (engrossa a escolhida e
  esmaece as outras; várias, sem teto; clicar de novo desfaz) — o dono, 13/11: "eu preciso que todas as strings apareçam
  com uma cor destacada, aí só estou podendo selecionar 4". A regra das entradas é a da Ronda COS (`entradas-do-inversor.ts`), portada:
  nunca um MPPT inventado (o Huawei, pelo SmartLogger, manda strings sem MPPT e não tem "Por MPPT"; o Sungrow sem leitura
  diz "o coletor não lê MPPT nem string deste inversor"). As contas (`NexusCosInversores`) têm teste no node:
  `tests/test_cos_inversores_js.py`. O Esc é pelo `cancel` do `<dialog>`: a versão pelo keydown, com uma marca desligada
  por `setTimeout`, deixava a janela sem fechar no segundo Esc rápido. Nenhum callback guardado lê o `det` global (o
  `fechar()` o zera antes da limpeza; foi o "Fechar não fecha" do PR #25).
- **Separar as linhas** (13/11/2026, o dono: "tipo o das strings, todas, ficam todas juntas e não consigo separar qual é
  qual, por isso o zoom"; as strings andam em 4 a 5 A e viram um feixe): com zoom, o eixo Y vai do menor ao maior do que
  se vê (`escalaJusta`, não começa em 0: base tracejada e "o eixo começa em X"); sem zoom, de 0 ao teto, como sempre.
  O arraste vira CAIXA: com 18 px ou mais de altura (`LIMIAR_Y_PX`) aplica também a faixa de valor, que vale só para o
  gráfico onde foi feita (`faixasY` por escala; os cartões do Individual e a grade dos inversores dividem a deles);
  quase só na vertical (menos de 8 px de largura), só o valor. "Dia inteiro" e o duplo clique zeram tudo; outro
  inversor mantém o horário e solta a faixa do detalhe. A linha MAIS PRÓXIMA do ponteiro (`maisPerto`), ou a do chip sob
  o mouse, engrossa, as outras esmaecem e ela ganha o nome; a dica vem em ordem de valor com ela marcada; no toque,
  tocar escolhe. "Ampliar" (~70% da altura da tela) na curva do inversor, no Todas e em cada gráfico do Por MPPT. "Só
  esta": duplo clique (ou Shift+Enter) no chip isola a string no Todas; "Mostrar todas" volta.
- **O zoom no horário** (13/11/2026, o dono: "quero poder dar zoom nos graficos, da usina, dos inversores, das
  strings.."): UM trecho para todo gráfico da janela (a curva da usina, a grade de inversores, a curva do inversor e as
  strings e MPPT nos três modos), como a cruz. Arrastar sobre um gráfico seleciona o trecho; Ctrl (ou Cmd) + roda
  aproxima e afasta em torno do ponteiro (a roda sozinha continua rolando a janela, que é longa e cheia de gráficos; a
  pinça do trackpad chega como roda com Ctrl); Shift + arrastar desliza; duplo clique volta ao dia inteiro; no toque, a
  pinça aproxima e um dedo na horizontal desliza (`touch-action: pan-y`: a vertical rola a página). Controles no topo
  fixo (`.cos-inv-zoom`: "−", "+", "Dia inteiro" e o trecho; setas deslizam, Home e End). Mínimo de 10 min (o gravado é
  de 5 em 5 min). O eixo Y é o do que se vê no trecho, com a escala comum entre irmãos. Em hoje, o trecho que contém
  agora acompanha a ponta; um do passado fica parado. Trocar o dia volta ao dia inteiro; outro inversor mantém; outra
  usina e fechar zeram. As contas (`limitarTrecho`, `aproximar`, `deslizar`, `seguirPonta`, `recortar`) têm teste no node.
  Os gestos ficam no BLOCO do gráfico (o SVG é refeito a cada zoom e o arraste capturado se perderia), e o clique que
  fecha um arraste não abre o inversor do cartão.
- **O dia e o histórico das strings** (13/11/2026, o dono: "como faço pra ver os gráficos de ontem ? precisamos
  armazenar por pelo menos 40 dias"): a janela escolhe o dia (Hoje, Ontem ou uma data até 40 dias atrás, `.cos-inv-dias`
  no topo fixo), para a curva da usina, a de cada inversor e as entradas do detalhe. As entradas vêm da `scada_entradas`
  da Ronda COS (5 em 5 min, 05:00 às 19:00, 45 dias), pela rota `.../ronda-api/scada/entradas/<logger>/<modbus>?dia=`
  (o Andamento `/api/nexus/geracao/scada-entradas`); a curva leva o `?dia=`. Cópia no servidor: 60 s para hoje, 1 h para
  um dia que passou (`AND.TTL_DIA_PASSADO_S`). Em hoje, a ponta é a de 3 s, como a da curva (cada leitura da usina
  aberta; a 1ª versão anotava de 20 em 20 s, e o dono viu o gráfico "somente depois de 50 segundos"), encaixada depois do
  último balde gravado, e o histórico do dia já é pedido ao passar o mouse no inversor; num dia que passou não há
  ponta, e a releitura de 3 s só mexe no estado e nas entradas de agora. Dia sem histórico diz por quê ("o histórico das
  strings começou em DD/MM"). 21 usinas inteiras vêm sem MPPT e sem string (medido em 13/11): é do coletor, e o detalhe
  delas mostra só a curva.
- **As usinas da assistida da Thopen** (o dono, 12/11/2026: "é THOPEN - Operação Assistida"; "atualizar somente o
  monitoramento. Ela não entra em nenhum outro lugar"): as 4 usinas com logger que a Ronda COS manda sem cliente (sem
  usina no cadastro dela) vão para o grupo "Thopen - Operação Assistida" (`MO.CLIENTE_SEM_CADASTRO`, pelo id do cartão).
  Só aqui; o cliente que a Ronda COS mandar vale primeiro.
- **Quais usinas ver: a escolha de clientes e usinas** (11/12/2026, o dono: "queria deixar um filtro em que o operador
  pudesse marcar quais usinas que ele quer ficar vendo no monitoramento. Podendo selecionar mais de um cliente"). Nos
  Filtros, o **Cliente** virou lista de marcar e entrou a **Usinas**, também de marcar, uma opção por cartão (o id do
  cartão, `scada-noig`, e não o código do Fracttal: a usina só de monitoramento, sem cliente nem código, também se marca;
  a "(sem cliente)" é um cliente da lista). Os dois valem **juntos** (a usina marcada E de um cliente marcado, como o
  Cliente e a Usina da PT), e a lista de usinas segue os clientes marcados, mantendo a marca de fora deles e a que não
  veio na leitura ("(não veio nesta leitura)": o id do cartão muda quando a planta ganha um coletor). Regra pura em
  `nexus/cos/monitoramento.py` (`Escolha`, `escolha_do_pedido`, `na_escolha`, `opcoes_de_usina`).
  - **Guardada no navegador, por pessoa** (decisão do dono, entre o navegador e o banco): num **cookie** desta tela
    (`MO.COOKIE_ESCOLHA`, caminho `/t/cos/monitoramento`, um ano), e não no `localStorage`, para o servidor já abrir a tela
    filtrada, sem recarregar. O `f=1` do formulário diz que a pessoa aplicou agora (o Aplicar, o × da etiqueta, o
    "Mostrar todas"): só a página inteira grava, nunca o pedaço de 30 s. Endereço com `cliente`/`usina` sem o `f` (o link
    que alguém mandou) vale e não troca a guardada. O videowall nunca lê a guardada (o endereço de cada tela da parede é a
    configuração dela); o "Abrir no videowall" leva a escolha no endereço. Acima de `COOKIE_MAX` a escolha vale na tela e
    não é guardada, e o aviso diz.
  - **Recorta a tela inteira, a "Atenção agora" também** (decisão do dono), e a tela diz à vista: o aviso verde abaixo
    dos filtros ("Mostrando N de M usinas, pela sua escolha…", com o "Mostrar todas"). N é a escolha antes da situação e
    da busca (as pílulas "Todas" dizem o mesmo número); M, a leitura inteira. O alarme de voz e a faixa de queda são do
    shell da Ronda COS e não passam por aqui.
  - O `_url` da torre passou a levar os filtros de vários valores inteiros (`cliente=A&cliente=B`): o de antes lia só o
    1º valor, e a pílula da situação perderia os outros clientes.
- Testes: `tests/test_cos_monitoramento.py` e, da escolha, `tests/test_cos_monitoramento_escolha.py`. Controle positivo:
  a soma com a leitura velha, a ponte por cima da falta de amostra, a gerando antes da parada, os links do corpo com o
  `parcial` e o teto de 5 s, todos vermelhos; na escolha, o cliente OU a usina, a guardada não lida, o videowall lendo a
  guardada, a marca de fora sumindo da lista, o `_url` de antes, o "Mostrar todas" sem apagar e a tela sem o aviso, todos
  vermelhos.
- **O videowall** (`?tv=1`, 09/11/2026; o dono: "preciso de uma tela de monitoramento adequada pra videowall, essa está
  feia"): `templates/cos/monitoramento_tv.html`, sem a casca (como o modo TV do Mapa de risco), a mesma leitura e a mesma
  conta, com o botão "Abrir no videowall" na tela normal.
  - **A regra das salas de controle (ISA-101):** a usina normal é neutra (superfície, nome, kW e a curva no verde do
    dado); só a anormal ganha cor E palavra: parada (crítico), sem comunicação (o `--semcom` da casa), sem leitura nova
    (alerta). Numa parede de 150 usinas o olho vai direto ao problema.
  - **Ordem fixa** (`painel(..., fixa=True)`): por cliente e nome, sempre a mesma; na parede o operador aprende onde
    cada usina fica. Cada cliente abre o grupo com um cartão com o total dele (`monitoramento.parede`).
  - **"Atenção agora"**, a coluna da direita, sempre à vista: a parada, a sem comunicação e a sem leitura nova, nessa
    ordem e a mais antiga primeiro. Quando as usinas não cabem legíveis (cartão abaixo de 8,5 rem), a grade gira em
    páginas de 15 s (`static/cos/monitoramento-tv.js`), e a coluna não sai da tela: nenhum problema fica na página
    escondida.
  - **Caber sem rolagem:** a letra base segue a altura da tela (1,6vh) e a do cartão segue o cartão (container query,
    `cqh`); o JavaScript acha as colunas que dão o maior cartão. ⚠ O cartão é o contêiner e o espaçamento fica no miolo
    (`.i`): no próprio contêiner o `cq` se mede pelo de fora, e o padding em `cqh` comia a altura do cartão.
  - **O endereço de cada tela da parede:** `?tv=1&cliente=Thopen` (um cliente por monitor) e `?escala=0.5` para a parede
    2 x 2 de 1080 (uma tela de 2160 com o dobro do tamanho físico; entre 0,4 e 2). Medido na prova com 150 usinas: numa
    tela de 1080, 3 páginas; na 2 x 2 com 0,5, tudo de uma vez.
  - Ao vivo como a tela normal (o corpo a cada 30 s pelo `nexusPedir`), com o relógio de Brasília, a tela acesa (Wake
    Lock, onde o navegador deixa) e os controles (tela cheia, sair) só ao mexer o mouse.

- **Só as com alarme, para o vídeo wall do Mapa de equipe** (01/12/2026, `monitoramento.alarmes`): o Levi pôs esta visão
  nas 2 telas da direita da parede do Mapa de equipe ("faça uma visão só que está com problema"). A régua é a desta tela
  (`anormal`: a parada, a sem comunicação, a sem leitura nova) mais o **inversor fora** (`alarme`): a usina GERANDO com
  menos inversores respondendo que o total, pela contagem da própria Ronda COS (`inversores_online`/`inversores_total`);
  o STANDBY não é alarme. Cada usina conta uma vez, no alarme mais grave (parada, sem comunicação, inversor, leitura
  velha). Os clientes em ordem alfabética (`dobrar`, o acento não pesa), cada um com o total (`usinas`, `com_alarme`,
  `por_alarme`, `kw_agora`). Quem desenha é `torres/campo/equipe_tela._monitoramento_tv`; mudou a régua aqui, muda lá.
- **As barras por inversor das sem alarme, para a mesma parede** (02/12/2026, `monitoramento.barras` e
  `sem_alarme_com_barras`): a cópia em Python da conta das barras desta tela (`static/cos/inversores.js`, `barrasDaUsina`,
  sem o modo de energia): a fração da nominal ou o kW, a mediana dos que estão gerando, a cor do estado da Ronda COS.
  **Mudou a conta das barras no `inversores.js`, muda no `barras` (e vice-versa).** Os inversores vêm do
  `andamento.ler_ao_vivo`, as mesmas rotas e cópias desta tela.
- **O desenho do protótipo v4** (16/12/2026; o dono aprovou o v4: *"aprovado, vamos seguir e depois ajustamos caso tenha
  algo pra alterar"*, e, no mesmo dia: *"no nexus é pra alterar so a aba de monitoramento do COS, nada além disso"*).
  **Só esta aba:** `static/cos/monitoramento-v4.css` e `monitoramento-v4.js` entram só em `cos/monitoramento.html` (o
  videowall fica como estava), e nada neles toca o menu, o topo ou o fundo do Nexus. As cores do v4 valem dentro de
  `.cos-mon-v4` e na janela dos inversores (`#cos-inv-dlg`); o que é fixo na tela (a camada de cor, a barra de leitura, as
  partículas, o aviso) fica na coluna da aba (`--mv-esq`, abaixo do `--topo`). O `test_cos_monitoramento_v4.py` cobra os
  dois lados, com o seletor de cada regra do CSS. O prefixo `mv-` é desta camada.
  - **A faixa de quatro cartões** (no lugar dos cinco; a faixa do v2): Gerando agora (o `kw_agora` de sempre), Usinas
    gerando (o "N/M", com as paradas e as sem comunicação separadas, que eram o "Paradas ou sem comunicação", e as sem
    leitura nova embaixo), **Energia gerada hoje** e **Inversores gerando agora** (N/M e o anel, pela leitura ao vivo do
    `inversores.js`, `faixaDosInversores`, com o "fora" e o "sem comunicação" de antes). A energia é a soma das médias de
    15 min das curvas da lista (`MO.faixa`, cada ponto vale 15 min), e o "vs. ontem" sai das curvas de ONTEM
    (`AND.ler_curvas(cfg, dia, esperar=False)`: o mesmo caminho com `dia=`, uma hora de cópia, e a primeira leitura vai
    por trás, sem segurar a tela). Só compara a usina que tem as duas curvas, até a última amostra de hoje dela; a potência
    "neste horário" é a última amostra de cada usina recente (até `RECENTE_MIN` do horário mais novo) contra a de ontem
    no mesmo horário; abaixo do limiar (o amanhecer) não compara.
  - **O movimento** (GSAP e Lenis pelo jsDelivr, versão fixa; sem eles a aba fica como era): a entrada, a curva que se
    desenha, os números que contam, a mola do cartão, a rolagem (o fundo, a barra de leitura e o título; **os cartões
    ficam no lugar da grade**: o balanço de cada cartão com a rolagem, do protótipo, entrou no ar e foi tirado no mesmo dia,
    porque na tela real os cartões ficavam tortos e cobriam os títulos dos clientes, e o "máx." e o cliente da "Atenção
    agora" ganharam linha própria), e a troca de 30 s animada: o `monitoramento.js` avisa
    `cos-mon:antes-da-troca` e `cos-mon:depois-da-troca`, e o cartão que mudou de grupo viaja ao lugar novo, com o
    contorno, o selo "agora"/"voltou", o aviso do topo e a cor de fundo do caso. O verde da volta fica 8 s (o tempo do
    aviso) mesmo com outra usina parada na grade, e só então o fundo volta ao vermelho; na troca com vários casos, o mais
    grave é anunciado por último e fica com o aviso e o fundo (até a correção do mesmo dia, a troca repintava o vermelho
    logo depois do anúncio, e o verde nunca aparecia).
  - **A janela no padrão da ficha**: o cabeçalho, a faixa (Potência agora, Máxima do dia, Energia hoje, Inversores online,
    "vs. ontem até esta hora") e a tabela dos inversores (carga e temperatura) são as peças da janela MOVIDAS, nunca
    refeitas: os ouvintes continuam. **A janela não leva backdrop-filter, transform, filter, perspective, contain nem
    will-change** (17/12/2026): qualquer um deles a torna a referência do `position:fixed` da caixa da curva
    (`#cos-inv-dica`), que ia parar longe do mouse e era cortada pela borda da janela; o teste
    `test_a_janela_nao_prende_a_caixa_da_curva` cobra. Os números saem do que o `inversores.js` já leu (`window.NexusCosJanela`: o cartão ao
    vivo, a curva de um dia, o dia à vista), sem pedido próprio.
  - **O mapa (Grade | Mapa, a etapa 2, no mesmo dia).** Cada usina no seu lugar, na cor do cartão, ligada ao COS
    (Fortaleza); as sub-usinas do mesmo lugar abrem numa espiral em volta dele; o painel de alertas, por grupo, ordena
    pela mudança mais nova (os selos da troca, `window.NexusCosSelos`); clicar na usina abre os inversores; o aviso do
    topo ganhou "Ver no mapa"; a parada mais nova leva o selo "PARADA · hora" (`window.NexusCosUltimaParada`).
    **A coordenada nunca vai à página:** `nexus/cos/mapa.py` lê o cadastro (a régua do Clima: em operação, no Brasil,
    `performance/clima/usinas.do_app`), casa o código CURTO do cartão com o código da ficha (a régua do Mapa de equipe) e
    manda a POSIÇÃO já no plano do mapa, com uma casa (`data-px`/`data-py` no cartão; Mercator, `LNG0`, `M0` e `ESCALA`,
    as mesmas três constantes de `static/cos/monitoramento-v4-mapa.js`, que o teste confere). O contorno (os estados do
    IBGE e os vizinhos, geografia pública) é o `static/cos/mapa-brasil.json`, lido na primeira vez que o mapa abre. Sem o
    cadastro (a chave, o armazém, o teste), o mapa não entra e a grade fica igual; a usina sem coordenada fica só na
    grade, e o mapa diz quantas. O videowall não tem mapa. `test_cos_monitoramento_mapa.py` cobra a posição, a ausência
    de coordenada (casas incomuns, como o do Mapa de equipe) e o escopo.
- **A plataforma também lê esta linha** (18/12/2026; o dono: *"Por que tantas usinas estão como sem comunicação, sendo
  que a gente tem elas [...] no COS também?"*). O retrato do COS (`nexus/performance/cos_retrato.py`, regra no
  `nexus/performance/CLAUDE.md`) manda à Plataforma de Performance, de 120 em 120 s, a `monitoramento._linha` de cada
  usina (sem o que é só da tela), pela MESMA cópia do `ler_geracao`: nenhuma leitura nova do Andamento. ⚠ Campo do
  `_linha` que muda de nome ou sai muda o contrato com a plataforma: mude o `plataforma/cos_retrato.py` junto, e o
  `tests/test_cos_retrato_plataforma.py` cobra.
## Console e Conferência de OS: a Ronda COS dentro do Nexus (12/11/2026)

O dono, no protótipo do COS: as duas telas da Ronda COS no menu do COS, dentro do Nexus. **Só a moldura**
(`cos/moldura_ronda.html`, as rotas `/console` e `/conferencia-os`): tudo o que se faz nelas é a Ronda COS, com o login
dela (na 1ª vez em cada navegador; o login pelo passe do Nexus é o passo seguinte).
- **O site em HTTPS** (`AND.web_da_ronda`): o Nexus é HTTPS e o navegador barra página HTTP dentro dele. O site vem pelo
  Caddy do servidor da Ronda COS; sem `NEXUS_COS_WEB_URL`, o endereço sai do do Andamento por IP
  (`https://console.<IP com hífens>.sslip.io`, o provisório até o DNS). O endereço completo vai na variável
  `plataforma_ronda` (o `test_prefixo` só aceita URL de outro sistema com "plataforma" no nome).
- **Lá na Ronda COS** (o ramo `conc/console-no-nexus`): a página aberta pelo HTTPS fala com a API pelo HTTPS, a API aceita
  as duas origens, e numa moldura o site põe o tema do Nexus e tira a barra lateral. A voz do alarme de queda fica nele
  (a do Nexus ainda não está no ar).
- **O tema** vai por postMessage `{tipo: "nexus-tema", tema}` só para a origem do site; o site avisa `console-pronto`.
- O Console aceita `?registro=` (abre com a ocorrência). As duas são do setor COS (`do_setor`) e vêm logo depois do
  Acompanhamento. Testes: `tests/test_cos_console_na_moldura.py`.

## O COS mais rápido e fluido (12/11/2026, o checkup do dono: "Quero que seja a aba mais fluida e tecnológica do nexus")

- **As telas não esperam a Ronda COS** (`nexus/cos/andamento.py`, `_com_copia`): a cópia vencida há pouco (até
  `COPIA_MAX_S`, 15 min) vem na hora e a releitura sai por trás, um pedido só por leitura no ar; a falha da leitura de
  trás aparece na tela (dita velha) sem esconder a cópia. A 1ª leitura fria de um cliente chama a dos outros em paralelo
  (`_aquecer_irmaos`, `LEITURAS_JUNTAS` de cada vez), e o 1º pedido a uma tela do COS enche as cópias por trás
  (`AND.aquecer`, pelo `before_request` da torre). Medido com a Ronda COS a 0,8 s por leitura (14 leituras, como a Mesa):
  fria 11,2 s → 3,2 s; cópia vencida 11,2 s → 0 s; 5 pessoas na mesma leitura fria, 5 pedidos → 1. Nos testes tudo segue
  síncrono. Testes: `tests/test_cos_andamento_copia.py`.
- **O COS mudo não prende o Nexus** (27/12/2026, `_pedir`, `MUDO_FALHAS` e `MUDO_S`): com o servidor de lá sem responder, cada leitura
  espera o prazo inteiro e a tela faz várias em fila. Medido: 190 s por celular que abria o Nexus Pocket, e 20 aberturas por minuto
  ocupavam as 32 linhas do Nexus. Depois de duas falhas seguidas sem resposta, as leituras dos 20 s seguintes falham na hora, com a
  cópia de antes na tela; a primeira resposta solta tudo. Seguida é a do pedido que saiu depois da falha anterior: num pico, duas
  leituras lentas que vencem juntas não calam as outras. O 502 e o 503 não contam, porque já voltam rápido. E a falha da leitura ao
  vivo vale 5 s, nunca o prazo dela: "Ontem" aberto com o COS fora ficava uma hora sem a curva. Testes:
  `tests/test_cos_andamento_leitura_presa.py`.
- **A OS nova não é "Fechada"** (`nexus/cos/ocorrencias.py`, `OS_NOVA_MIN`): fora do Panorama e aberta há menos de 40 min
  (a varredura do Fracttal é de 30 em 30 min) é "Nova" e conta como em processo.
- **A troca de tela sem piscar** (`cos/_fluido.html`, incluído no fim de cada tela do COS com a casca;
  `static/cos/fluido.css` e `fluido.js`): o topo e o menu parados e só o miolo troca (view transitions), e a tela do link
  em que o mouse para é buscada antes do clique (speculation rules). Nunca o que baixa arquivo, o `parcial` ou o videowall.

## Os filtros do COS no padrão do Histórico de OS (12/11/2026)

Levi: "Para todas as abas do COS que tiver filtro, eu quero esse padrão" (o do Histórico de OS do OS Creator: "o mesmo
estilo, as mesmas funcionalidades [...] Não é só um cartão suspenso"). Toda tela do COS com `<select>` de filtro usa o
componente do Nexus (`static/filtros-os.js`; a regra e as funções estão em `nexus/casca/CLAUDE.md`): o formulário leva
`data-fo` e o script vem logo depois. Ocorrências (`normalizacoes.html`) é `data-fo="local"`: o `cos/normalizacoes.js`
continua filtrando na página pelo `change` das `<select>`, que agora só chega no Aplicar. Prazos da R04, OS em aberto,
Acionamentos, Parede de eventos e Monitoramento vão ao servidor no Aplicar. No Monitoramento o script fica na
`monitoramento.html` (o corpo trocado a cada 30 s é montado de novo sozinho) e o painel aberto segura a troca do corpo
(`monitoramento.js`, `emUso`). As visões (`cn-seg`: mês, período, janela) e as pílulas com a contagem (`cn-chips`)
continuam como estão: são atalhos de um clique, não listas. **Tela nova com `<select>` de filtro já nasce com `data-fo`**
(o `tests/test_filtros_os.py` cobra).

## Regras desta torre

- Prazo e meta (15 min, 30 min, horários de ronda) são **dado**, e não número solto no código: um só lugar, com o
  porquê ao lado.
- Hora sempre no fuso da usina e de Brasília. O servidor de produção roda em UTC.
- Mensagem ao cliente: só texto público, nunca dado interno. O que sai fica registrado na ocorrência.
- Nome e telefone de pessoa vêm do cadastro (`nexus/cadastro/`), que já cifra. Não guarde cópia em outro lugar.
- O repositório é público: dado real (print, planilha, JSON exportado) não entra em commit, nem em teste.
