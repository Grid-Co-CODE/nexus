# Modificações pedidas: Performance e Contratos (14/12/2026)

Pedido da analista de contratos para o responsável pelo código do Nexus. **Parte 0** já está no ramo
`contratos/regras-pr-disp-sla` (falta revisar e juntar). **Partes 1 e 2** são para implementar depois: este arquivo diz
o que foi pedido, se dá para fazer com o dado que existe hoje, de onde vem cada número e o que ainda precisa ser
decidido. Toda conta de "como o relatório faz" foi lida no gerador externo de relatórios (`perdas_novas.py`, pasta
`Relatorios_Grid\app` do OneDrive da Performance). **O gerador não se altera**: a conta é copiada para o Nexus, e a
cópia é provada contra relatórios já emitidos.

**Fonte dos desligamentos: o COS** (decisão de 14/12/2026). A aba "Desligamentos" da planilha de Tickets não volta.

---

## 0. Já feito no ramo `contratos/regras-pr-disp-sla` (nada commitado em 14/12/2026)

- **Regras de expurgo** (detalhe em `nexus/contratos/CLAUDE.md`, "O PR e a disponibilidade pela conta do relatório"):
  - o padrão é expurgar;
  - a parada fora do prazo também sai, mas vai para "Em análise";
  - só a marcada "É da Grid" conta ("parcial" virou "sim");
  - o contrato sem prazo expurga tudo, sem alarme;
  - a Thopen usa a janela 07:30–17:30, só na disponibilidade;
  - o PR acima de 100% conta, sinalizado como `anomalia_etm`;
  - a meta de PR vem do BD, com a fonte dita na tela e "forçar contrato" para o gestor; a garantia de disponibilidade
    vem do contrato, com 98% como padrão;
  - o PR do contrato pesa cada usina pela geração esperada, como o gerador.
- **Dia sem geração:**
  - com a usina parada o dia inteiro (disponibilidade 0%), o dia conta no PR;
  - senão, sai do PR e o mês leva `falha_coleta`.
- **Gaveta do PR** (aba Indicadores):
  - a cascata em dois degraus: do PR sem perdas ao PR real, e do PR real ao expurgado;
  - "Não é da Grid" e "É da Grid" em cada parada, com a causa, e a conta já refeita;
  - os comentários pela conversa do Nexus (objeto `kpi:<usina_id>-<AAAAMM>`, cifrado).
- **Ajustes pedidos sobre a gaveta (14/12/2026), para fazer junto com as partes 1 e 2:**
  - **A cascata leva tudo o que tem impacto de PR:** string, tracker, limitação de potência, alarme de inversor,
    desligamentos, concessionária e baixo IPOA. Os dois degraus usam a mesma lista de ofensores. Hoje só entram os
    desligamentos e a concessionária, porque o resto depende da conta do item 2.
  - **A decisão é uma só para a gaveta e para a Performance:**
    - "É da Grid" / "Não é da Grid" e a causa ficam num lugar só, gravados pelo ofensor;
    - a gaveta dos indicadores, a aba Ofensores (1.1) e a visão de relatório (1.2) leem e gravam esse mesmo registro;
    - a lista de causas também é a mesma;
    - decidiu num lugar, aparece decidido nos outros.
    Para os desligamentos esse registro já existe (`nexus_paradas_decisoes`). Para os outros ofensores ele é estendido,
    com chave = tipo + id do ofensor, e não ganha um segundo livro.
  - **O comentário é um só para a gaveta e para o relatório:**
    - o comentário da usina no mês escrito na gaveta é o mesmo que aparece na visão de relatório (1.2.3), e vice-versa;
    - quando o livro de comentários do relatório existir, a gaveta passa a gravar nele;
    - as mensagens já gravadas na conversa `kpi:` são lidas como histórico ou migradas.
    Hoje a gaveta grava na conversa `kpi:` (parte já feita), que fica provisória até esse livro existir.
- **Arquivos fora da área de Contratos que mudaram** (para a revisão do dono do código):
  - `comando/relatorio_conta.py`, `relatorio_kpi.py`, `kpi_mes.py`, `relatorios_emitidos.py`, `conversa.py`;
  - `dados/catalogo.py`;
  - `torres/comando/__init__.py`, `contratos_tela.py`, `paradas_tela.py`;
  - `static/contratos.js` e `contratos.css`.
- **Testes:**
  - a suíte inteira deu 10.851 passando e 6 falhando, nenhuma das 6 nos arquivos acima: duas precisam do `node`, uma é
    largura de CSS em `insights-supervisor.css`, uma é a fonte `pausas_app_campo` na pré-leitura do Campo e duas
    dependem de tempo;
  - o JS não foi checado (sem `node` na máquina);
  - a gravação da decisão e do comentário não foi testada contra o banco real (o `.env` local só lê).

---

## 1. Na torre Performance

### 1.1 Aba "Ofensores": cadastro do que não vem do COS

**O pedido:** uma aba para o time cadastrar os ofensores que hoje ficam fora do Nexus, colando de uma planilha ou um a
um. Itens: **limitação de potência** e **alarmes de inversores**.

**Dá para fazer: sim.** O que existe:

- **A limitação de potência já tem cadastro:** Performance › Limitações (`campo/limitacoes.py`, livro
  `nexus_limitacao_inversor · fato_versao_limitacao`, desde 19/11/2026). Em 14/12/2026 o livro ainda não tem nenhuma
  linha no banco. A aba da planilha que ele substitui ("Inv. com lim. de potência", 90 linhas) parou em 09/2026.
  - **Proposta:** a aba Ofensores reúne o que já existe e acrescenta o que falta, sem um segundo cadastro de limitação.
- **Alarmes de inversores: não existe fonte hoje.**
  - O gerador não lê alarme nenhum.
  - A aba "Inv. com baixa perfor." da planilha (895 linhas) é baixa performance, não alarme.
  - O cadastro é novo, no mesmo molde da limitação: livro só de acréscimo, 1 linha = 1 versão, vale a última de cada id.
  - Campos: usina; inversores (códigos do Fracttal, `*` = todos); início; fim (vazio = em aberto); alarme/causa;
    Responsabilidade da Grid (sim/não); OS; comentário.
  - A causa e o comentário vão cifrados (Cofre), porque a API do banco tem leitura aberta.
- **Colar de planilha:**
  - uma caixa recebe o texto copiado do Excel (colunas separadas por tabulação);
  - o Nexus mostra uma prévia linha a linha (válida, recusada e o porquê, duplicada);
  - só grava o que o usuário confirmar.
  - As colunas aceitas são as da aba da planilha de Tickets, para o time colar sem rearrumar: Usina, Inversores
    afetados, Potência total, Limitação de potência, Causa raiz, Responsabilidade da Grid Co.?, Início/Fim da
    ocorrência.
  - A usina e o inversor casam pelo cadastro do Nexus. O que não casar fica de fora, com o aviso.
- **Limite que já existe:** a limitação sem a potência nominal do inversor não entra na conta (o Nexus não tem a
  potência AC por inversor). Colando a "Potência total" da planilha, o problema some.

### 1.2 Visão de relatório em Performance (a conta do gerador dentro do Nexus)

**O pedido:** uma página que monte o relatório de performance como o gerador monta hoje, com escolhas do time.

**Dá para fazer: sim, mas é o maior item.** A conta do gerador precisa ser copiada para um módulo puro do Nexus (sem tela
nem banco, testável). As funções a copiar, todas de `perdas_novas.py`:

| Função do gerador | O que é |
|---|---|
| `_ipoa_efetivo_dia` / `_ip_efetivo_dia` | Irradiação do dia: IPOA medido → GHI → IPOA previsto (o Nexus já tem: `relatorio_conta.pr_do_mes`) |
| `perda_string` | Perda por string (ver 2.1) |
| `perda_tracker` | Perda por tracker (ver 2.2) |
| `perda_desligamento` | Perda por desligamento (o Nexus já tem pelo COS) |
| `perda_baixo_ipoa` | Diferença entre a geração esperada pelo IPOA medido e pelo previsto |
| `_rec_loss_by_day` | Teto diário: a soma das perdas do dia não passa do que a usina poderia gerar |
| `_uma` / `_montar` | Junta tudo por usina e soma o período |
| `disponibilidade_cascata` | Disponibilidade direta e indireta (ver 2.5) |
| `limitacao_potencia_periodo` | Limitações do período (ver 2.3) |

**Teste de aceite:** o PPT da Athon de nov/26 (emitido em 03/12/2026).
- Hoje o PR real do Nexus já bate em 8 das 10 usinas. As duas que não batem mudaram no BD depois da emissão.
- Falta bater o **PR sem perdas**, a **perda por string e por tracker** e a **disponibilidade direta e indireta**.
- Na conferência de nov/26, a estimativa da plataforma (`falhas_performance · strings_episodios / trackers_episodios`)
  deu bem menos que o relatório (trackers: menos da metade). Por isso **não serve**: é a conta do gerador sobre as abas
  de Tickets que precisa vir.

#### 1.2.1 Ofensor acima do SLA: expurgável ou não

- **O pedido:** o time escolhe, ofensor a ofensor, se o que passou do SLA sai da conta ou não. A escolha **não aparece no
  documento impresso**.
- **Dá para fazer: sim.** É a regra que já está no ramo (parte 0), estendida a todos os ofensores:
  - o padrão é expurgar;
  - o que passou do prazo vai para "Em análise";
  - só o marcado "É da Grid" conta.
- **Para os desligamentos**, a decisão já existe (`nexus_paradas_decisoes · fato_validacao_parada`, rota
  `/t/comando/contratos/paradas/decidir`). A mesma decisão vale no relatório e nos indicadores de contrato: um lugar só
  para decidir.
- **Para string, tracker, limitação e alarme**, a decisão é nova. Um livro de decisões por ofensor, no molde do de
  paradas, com chave = tipo + id do ofensor.
  - As abas de Tickets já trazem "Responsabilidade da Grid Co.?" em strings, trackers e limitação; ela vira o ponto de
    partida, e a tela vence.
- **Decidido (14/12/2026): por ora, string, tracker, limitação e alarme não têm SLA.** Vale a regra do "contrato sem
  prazo":
  - o padrão é expurgar;
  - só o marcado "É da Grid" conta;
  - nada vai para "Em análise" por prazo.
  O SLA por tipo de ofensor pode entrar depois, como campo do contrato (`edicao.py`). Por isso o código não deve fixar
  "sem prazo" para esses tipos: deve ler o prazo do contrato, que hoje vem vazio.
- **Na impressão:** os botões e a coluna da decisão ficam fora do documento (CSS de impressão, `@media print`). O
  documento mostra só o resultado: o PR expurgado e a lista do que saiu.

#### 1.2.2 Irradiação da ETM ou do satélite

- **O pedido:** o time escolhe se a usina usa o dado da ETM ou o do satélite.
- **Dá para fazer: sim, com um cuidado.**
- **O que já existe:**
  - Performance › ETMs › Satélite (`performance/satelite_controle.py`, livro `nexus_etm_satelite`) decide quais usinas
    recebem satélite no BD; o coletor grava;
  - no modo `colunas`, a aba da usina ganha "Satélite GHI SARAH-3" e "Satélite GHI INPE";
  - no modo `ipoa`, o satélite preenche o IPOA vazio.
- **Proposta:** na visão de relatório, uma escolha por usina e período ("ETM" ou "Satélite") que diz qual coluna entra
  no PR.
  - A escolha é gravada (livro só de acréscimo, quem e quando).
  - O documento impresso **diz a fonte** ("irradiação: satélite SARAH-3 de dd/mm a dd/mm").
- **O cuidado:** o satélite dá **GHI** (plano horizontal), não IPOA (plano dos módulos). O PR sobre GHI sai mais alto que
  sobre IPOA e não se compara com a meta.
  - **Decidido (14/12/2026): o documento avisa sempre que usar satélite.** O aviso diz:
    - a usina;
    - os dias;
    - a fonte (SARAH-3 ou INPE);
    - se o PR ficou sobre GHI ou sobre o IPOA transposto, quando a usina tem o "IPOA DEF por PR" do coletor (modo
      `colunas`).
    A transposição não é obrigatória.
  - Só dá para escolher satélite nas usinas que o coletor já preenche. Para as outras, a escolha pede a usina na lista do
    ETMs › Satélite primeiro.

#### 1.2.3 Comentários do relatório

- **O pedido:** o time escreve os comentários que saem no relatório.
- **Dá para fazer: sim.**
- **Hoje:** o gerador lê a aba "Comentários" da planilha de Tickets e usa só a coluna "Resumo". As colunas são Usina,
  Cliente, Data (1º dia do mês), Resumo e outras reservadas. No banco, essa aba tem 60 linhas e a última é de
  01/09/2026.
- **Proposta:** um livro novo de comentários do relatório (usina ou cliente + período + texto).
  - O texto vai cifrado, a versão é só de acréscimo e vale a última.
  - A visão de relatório mostra o campo e o documento imprime o texto.
- **Não confundir com a conversa** `kpi:` da gaveta dos contratos (parte 0): aquela é a conversa interna do time; esta é
  o texto para o cliente.

#### 1.2.4 Filtros

**Dá para fazer: sim.** O gerador já aceita tudo isso (`gerar.py`: semanal, mensal, semestral, anual, personalizado; por
usina, cliente ou portfólio).

- **Período:** semanal, mensal, semestral, anual ou personalizado.
- **Data:**
  - personalizado: data de início e de fim;
  - mensal: mês/ano;
  - anual: ano;
  - semanal: a semana.
- **Visão:** por usina, por cliente ou portfólio Grid.
- **Seleção:** a lista de usinas, ou de clientes, conforme a visão, com as listas do Nexus (`lista-sugestoes.js`).
- **O mês aberto conta até ontem**, como os indicadores; o documento diz até que dia.

---

## 2. O PR expurgado (no relatório e nos indicadores de contrato)

**Princípio:** a perda de string, tracker, limitação e alarme **já está dentro do PR real**, porque a geração medida já veio
menor. Entrar no expurgado significa devolver essa energia ao PR quando a regra do 1.2.1 diz que não é da Grid. Cada
ofensor entra também no degrau 1 da cascata (do PR sem perdas ao PR real), como no relatório.

- **Pontos de PR de cada ofensor** = energia perdida × PR real ÷ geração do mês. É a conta que a gaveta já usa
  (`contratos/gaveta.cascata`).
- **Uma conta só para os dois lugares:** o módulo puro do 1.2 serve a visão de relatório e o livro
  `nexus_kpi_usina_mes`, que alimenta os indicadores de contrato. Hoje o livro sai de `comando/relatorio_kpi.py` e
  `relatorio_conta.py`; o novo módulo entra ali.

### 2.1 PR perdido por saída de strings

- **Conta do gerador** (`perda_string`), por ocorrência e por dia:
  `irradiação do dia × potência do inversor (MWp) × strings afetadas ÷ strings no inversor × horas de sol ÷ 12`.
  - A irradiação do dia segue a regra do PR: IPOA → GHI → previsto.
  - O dia passa pelo teto diário.
- **Dado:** `tickets_performance · Strings indisp`, 431 linhas, atualizada. Colunas usadas: Usina, Cliente, Inversor,
  Quantidade de strings no inversor, Quantidade de strings afetadas, Início e Fim da ocorrência, Responsabilidade da
  Grid Co.?.
- **A potência do inversor** vem de `bd_performance · Equipamentos`, por cliente, usina e inversor (`_pot_get`).
- **Dá para fazer: sim.**

### 2.2 PR perdido por saída de tracker

- **Conta do gerador** (`perda_tracker`), por ocorrência e por dia:
  `horas ÷ 12 × irradiação base × potência da usina (MWp) × termo`.
  - `f` = trackers parados ÷ trackers da usina.
  - Com IPOA e GHI válidos: `termo = 1 − (IPOA × (1 − f) + GHI × f) ÷ IPOA`. O tracker parado capta como fixo,
    aproximado pelo GHI.
  - Sem um dos dois: `termo = f × 20%`.
  - Teto diário.
- **Dado:** `tickets_performance · Trackers`, 3.323 linhas, atualizada. Colunas: Usina, Quantidade de trackers parados,
  Início e Fim da ocorrência, Responsabilidade da Grid Co.?.
- **Número de trackers da usina:** Info Geral do BD.
- **Atenção:** a aba antiga `Tracker` (278 linhas) não entra.
- **Dá para fazer: sim.**

### 2.3 PR perdido por limitação de potência

- **Conta do gerador** (`limitacao_potencia_periodo`):
  `horas de sol × potência total (MW) × (1 − limitação)`.
  - É uma **conta sem irradiação**: supõe a potência cheia todas as horas de sol. Por isso dá uma perda maior que a real
    nos dias nublados.
  - O gerador **lista** a limitação como ofensor, mas **não a põe na cascata do PR** (`_uma` não a soma).
- **No Nexus hoje:** só a limitação imposta pela distribuidora (causa com "restri"), lida da aba da planilha, volta no
  PR expurgado (`relatorio_kpi.limitacoes_dos_tickets`).
- **Proposta:** a fonte passa a ser o cadastro do Nexus (1.1), com a mesma regra de expurgo do 1.2.1.
  - **Decidido (14/12/2026): a perda é pesada pela irradiação do dia**, como string e tracker. A analista replica a mesma
    regra no gerador do relatório, então os dois lados ficam iguais. Os meses passados vêm dos relatórios já emitidos e
    não divergem.
  - **A regra, passo a passo** (os nomes entre parênteses são os do `perdas_novas.py`):
    1. **Por limitação:** usina, inversores afetados, potência total em kW (a nominal × os inversores), limitação (a
       fração da potência **liberada**: 0–1, ou %, que vira fração) e o início e o fim da ocorrência (sem fim = até o fim
       do período).
    2. **Por dia** do período, as horas da limitação na janela de sol 06–18 h (`horas_indisp_dia`), no máximo 12.
    3. **A irradiação do dia** é a mesma do PR e da string (`_ip_efetivo_dia`): IPOA válido → GHI → IPOA previsto do
       mês ÷ dias. Sem nenhum dos três, o dia não entra.
    4. **A perda do dia (MWh)** = `irradiação do dia (kWh/m²) × potência total (MWp) × (1 − limitação) × horas ÷ 12`.
       É a base PR 100%, como string e tracker: sem o PR previsto e sem o fator de temperatura.
    5. **O teto diário** (`_rec_loss_by_day`): a soma das perdas do dia (desligamento + string + tracker + limitação) não
       passa de `irradiação do dia × potência da UFV (MWp)`. O excedente sai nesta ordem: tracker → string → limitação
       → desligamento. A limitação entra depois da string porque o desligamento do inversor prevalece: inversor
       desligado não está limitado.
    6. **O período** é a soma dos dias. Na cascata, a limitação é um degrau próprio: "Limitação de potência". Os pontos
       de PR são `perda × PR real ÷ geração do período`.
    7. **Expurgo:** sai do PR expurgado quando não é da Grid ("Responsabilidade da Grid Co.?" = não, ou a decisão da
       tela). Por ora sem SLA (1.2.1). Na disponibilidade a limitação não entra (2.5).
  - **Exemplo:** 2 inversores de 100 kW, limitação liberando 60% (0,6), 6 h no dia, IPOA de 5,5 kWh/m².
    A perda é `5,5 × 0,2 × 0,4 × 6 ÷ 12 = 0,22 MWh`.
  - **O que a regra supõe:** a perda é proporcional à irradiação do dia, como se o inversor limitado perdesse
    (1 − limitação) da energia o dia todo. Na física, ele só perde o que passa do limite, no pico do dia. Num dia
    nublado ou com limitação alta (ex.: 90% liberado), a perda real é menor que a calculada. É a mesma aproximação da
    string. Para ficar exata, precisaria da curva horária, que o BD não tem.
- **Dá para fazer: sim.** Depende de o time cadastrar (o livro está vazio e a aba parou em 09/2026).

### 2.4 PR perdido por alarme de inversor

- **Conta:** a do desligamento do inversor (`perda_desligamento`):
  `irradiação do dia × potência do inversor (MWp) × horas de sol ÷ 12`, com teto diário.
  - Nos clientes que o gerador valoriza o desligamento pelo PR previsto (hoje só a Apolo), entra também o PR previsto.
- **Dado:** o cadastro novo do 1.1. **Não existe fonte hoje.**
- **Decidido (14/12/2026): o alarme derruba o inversor inteiro**, como um desligamento. O cadastro não precisa de "% da
  potência".
- **Dá para fazer: sim**, depois do cadastro.

### 2.5 Disponibilidade perdida por esses ofensores

- **Como o gerador faz hoje** (`disponibilidade_cascata`), com base de 12 h/dia (06–18 h) e teto de 12 h/dia:
  - **direta:** só desligamentos do próprio equipamento, sem comunicação nem queda de energia;
  - **indireta:** os ancestrais parados contam 100%, os descendentes pela potência, e os **trackers** em horas
    equivalentes pela energia (`_tracker_horas_equiv_por_dia`);
  - **strings não entram.**
  - Tudo é **bruto**: o gerador não usa a coluna "Responsabilidade da Grid".
- **O pedido:**
  - **string** conta no **ativo**: a hora parada do inversor × strings afetadas ÷ strings no inversor, que sobe para a
    usina pela potência do inversor;
  - **tracker** segue a regra do gerador (horas equivalentes pela energia);
  - **alarme** como desligamento do inversor inteiro;
  - **limitação: por ora NÃO conta na disponibilidade** (decidido em 14/12/2026). Só entra no PR. **No radar, para
    verificar depois:** se a limitação deve contar como fração (1 − limite) da potência do inversor.
- **Duas leituras:**
  - **disponibilidade bruta**, a cascata com todos os ofensores;
  - **disponibilidade contratual**, a mesma cascata contando só o que foi marcado "É da Grid" (regra do 1.2.1).
- **Fonte dos desligamentos:** o COS (`nexus_cos_normalizacoes`), como o Nexus já faz desde 01/10/2026.
  - A hierarquia (quem é pai de quem) e a potência vêm de `bd_performance · Equipamentos` (colunas Parent e Potência).
- **A Thopen** segue só com o COS, na janela 07:30–17:30.
- **Sem divergência com o relatório:** a analista replica estas regras no gerador. Os meses passados vêm dos
  relatórios já emitidos (`comando/relatorios_emitidos.py`), que não se recalculam. A tela e o documento dizem qual
  regra usaram.
- **Dá para fazer: sim.**

---

## 3. Decisões da analista de contratos (14/12/2026)

1. **SLA de string, tracker, limitação e alarme:** por ora não têm SLA. Expurga por padrão, só "É da Grid" conta, e nada
   vai para "Em análise" (1.2.1).
2. **Limitação:** a perda é pesada pela irradiação (2.3). Na disponibilidade não conta por ora (2.5).
   - **Radar:** verificar depois se a limitação deve contar na disponibilidade.
3. **Alarme:** derruba o inversor inteiro, como um desligamento (2.4).
4. **Satélite:** o documento avisa sempre que usar satélite (1.2.2).
5. **Cascata da gaveta:** leva todos os ofensores com impacto de PR (parte 0).
6. **Decisão e comentário:** são os mesmos na gaveta dos indicadores e na Performance (parte 0).

## 4. Ordem sugerida

1. O módulo puro com a conta do gerador (string, tracker, teto diário, cascata de disponibilidade), provado contra o PPT
   da Athon de nov/26: PR sem perdas, perdas por tipo, disponibilidade direta e indireta.
2. Ligar esse módulo ao livro `nexus_kpi_usina_mes` e à gaveta dos indicadores (degrau 1 completo; string e tracker no
   expurgado).
3. A aba Ofensores (colar de planilha; alarmes novos; a limitação reaproveitada).
4. A decisão por ofensor e o SLA por tipo.
5. A visão de relatório: filtros, ETM/satélite, comentários, impressão sem as decisões.
