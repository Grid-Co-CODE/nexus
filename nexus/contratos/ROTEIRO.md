# Roteiro — quem chega aos Contratos do Nexus (10/12/2026)

Para quem analisa os contratos e vai ligar os dados e a lógica direto no Nexus (Levi, 10/12/2026: o mesmo acesso de quem
programa o COS). Este arquivo é a porta de entrada: o acesso, como rodar, onde mora cada coisa, de onde vem cada número e
como entregar. A regra completa de cada parte está no `CLAUDE.md` desta pasta; leia a seção da parte em que for mexer.

## 1. Os acessos

| O quê | Como | Quem faz |
|---|---|---|
| **GitHub** (`Grid-Co-CODE/nexus`, repositório PÚBLICO) | colaboradora com o papel **admin**, o mesmo de quem programa o COS; aceitar o convite em `github.com/Grid-Co-CODE/nexus/invitations`. O login vai na variável `LOGINS_CONTRATOS` (a área dela na conferência `pasta-da-area`) | o Levi convida; ela aceita |
| **Nexus no ar** (`app.gridco.com.br`) | "Entrar com a Microsoft", com a conta `@gridco.com.br`. O menu mostra as telas marcadas para o setor dela em Base → Acessos (o administrador vê tudo); o robô "Pergunte sobre o contrato" é só do administrador e do setor "Supervisor de Contrato" | o Levi marca em Base → Acessos |
| **Os dados no PC** (para rodar o Nexus e ler o banco) | um `.env` **de leitura** e o IP do PC liberado no banco (o `db_performace` responde 403 "acesso somente pela rede interna" fora da lista de IPs) | o Levi entrega o `.env` em mãos e libera o IP |

**O `.env` de leitura**: `NEXUS_SECRET_KEY` e `NEXUS_SENHA_ADMIN` próprias do PC dela (geradas lá, nunca as do servidor),
`NEXUS_CHAVE_CADASTRO` (abre o texto cifrado: os textos reservados dos contratos e o cofre do cadastro) e **sem o
`GRIDCO_SQL_TOKEN`** (é ele que grava no banco: sem ele, nada do PC muda o banco). O `.env` nunca vai a commit, e-mail ou
chat; a cópia do `.env.example` diz o que cada variável faz.

## 2. Rodar no PC

```
git clone https://github.com/Grid-Co-CODE/nexus.git
cd nexus
python -m pip install -r requirements.txt
(o .env de leitura ao lado do app.py)
python ferramentas/subir_copia_de_prova.py --porta 5170
python -m pytest -q tests/test_contratos*.py tests/test_comando_kpi*.py tests/test_comando_relatorios_emitidos*.py
```

- **A cópia de prova** (`ferramentas/subir_copia_de_prova.py`) é o jeito de trabalhar: lê o banco de verdade, não carrega
  nada ao subir, não lê o Fracttal e **não grava fora da máquina** (a trava recusa todo pedido de escrita que sai). Entra-se
  pela senha de administrador do `.env` dela. **Os contratos se leem no Nexus no ar** (Comando → Contratos, como
  administradora): a carga inicial deles mora na pasta de dados do servidor, e a cópia do PC abre a tela sem eles. No
  PC ficam os livros do banco (seção 4), a lógica e os testes.
- **A suíte inteira** leva alguns minutos; o teste de nomes no repositório (`tests/test_sem_nomes_no_repositorio.py`) só
  roda com o `.env` e é ele que segura o que não pode entrar (regra 6).

## 3. Onde mora cada coisa (a área dos Contratos)

| Parte | Regra (sem Flask) | Tela | Testes |
|---|---|---|---|
| O contrato editável, com histórico | `nexus/contratos/edicao.py` (livro `nexus_contratos_edicoes`) | `nexus/torres/comando/contratos_tela.py`, `comando/contratos.html`, `static/contratos.js` e `contratos.css` | `test_contratos_editavel_18_11.py` |
| As fichas lidas dos PDFs | `fichas.py`, `pdf_contrato.py` | a aba do contrato e o PDF à esquerda (`contratos_pdf.py`) | `test_contratos_fichas_18_11.py` |
| Pontos de atenção e de divergência | `pontos.py` | a aba Pontos | `test_contratos_pontos_19_11.py` |
| Indicadores (o ano contratual, os últimos 12 meses) | `indicadores.py`, `gaveta.py` | a aba Indicadores e a gaveta de cada célula | `test_contratos_indicadores_26_11.py`, `test_contratos_gaveta_28_11.py` |
| O livro do PR e da disponibilidade | `nexus/comando/kpi_mes.py` (livro `nexus_kpi_usina_mes`) | — | `test_comando_kpi_mes_27_11.py`, `test_comando_kpi_sla_media_02_12.py` |
| Jan a out/2026 pelos relatórios emitidos | `nexus/comando/relatorios_emitidos.py` (livro `nexus_relatorios_emitidos`), gravado por `ferramentas/indicadores_emitidos.py` | — | `test_comando_relatorios_emitidos_03_12.py`, `test_contratos_metas_thopen_04_12.py` |
| Quem cuida de quê (por setor) | `setores.py` | a visão reduzida | `test_contratos_quem_cuida_26_11.py` |
| A planilha de controle de obrigações | `controle.py`, `calendario.py` | o calendário do contrato | `test_contratos_controle.py`, `test_contratos_calendario_js.py` |
| A Nexus IA dos contratos | `dossie_contrato.py` (o contrato em Markdown) | `contratos_ia.py`, `_contratos_ia.html`, `static/contratos-ia.js` | `test_contratos_ia_30_11.py` |
| Contestações do cliente | `contestacoes.py`, `tratamento.py` (livro `nexus_contestacoes_tratamento`) | `contestacoes_tela.py`, `comando/contestacoes.html` | `test_contratos_contestacoes.py` |

Fora da área (o Levi revisa): o resto do Comando (Caixa de entrada, Insights, Nova demanda), o cadastro (Registro mestre,
o de-para dos nomes das usinas), a Performance, o PCM, a zeladoria, a casca e o catálogo dos dados.

## 4. De onde vem cada número

O Nexus **não guarda planilha**: todo setor grava e lê pelo banco (`db_performace`, PostgreSQL da T.I.), ligado pelo
`usina_id` do cadastro. Os Contratos juntam o que as telas donas já calculam:

- **PR e disponibilidade** (com e sem o expurgo do contrato): o livro `nexus_kpi_usina_mes`, uma linha por usina e mês,
  gravado de hora em hora pelo laço do app. As fontes, por ordem: de jan a out/2026, o **relatório emitido ao cliente**
  (o pacote R00 com os ajustes validados pela gestão); depois, a conta do relatório de performance com o SLA de
  religamento de cada contrato; antes de 10/2026, o histórico das BDs (`nexus_geracao`). O expurgo tira da conta a queda
  da rede e a limitação imposta (`comando/expurgos.py`); sujidade e vegetação não saem.
- **Metas de PR**: a BD Performance (Info Mensal), por usina e mês; na Thopen, a aba Dados Mensais da BD Thopen.
- **MPM, MPS e MPA**: as tarefas do ano do PCM (feita = Finalizada), ligadas à usina pelo nome.
- **Supressão vegetal e lavagem**: o Radar da Zeladoria junto com as OS finalizadas do Fracttal; a OS a até 10 dias de um
  serviço do mesmo tipo é o mesmo serviço.
- **Paradas e SLA de religamento**: o livro `nexus_paradas`; a tela Em análise mostra as paradas fora do prazo.
- **Texto do contrato** (valor, citação de cliente): cifrado no livro `nexus_textos_reservados`, nunca no arquivo.

**Para ler um livro direto no Python** (com o IP liberado; fora do app, como as ferramentas fazem):

```python
import requests
from nexus.cadastro.ligacoes import BASE_API
from nexus.dados import livros
linhas = livros.ler(BASE_API, requests.Session(), "nexus_kpi_usina_mes")   # lista de dicts; a 2ª posição é a aba
```

Dentro de uma rota do app, o par é `conexao.base()` e `conexao.sessao()` (`nexus/dados/conexao.py`).

O nome de cada livro e a sua aba estão no catálogo (`nexus/dados/catalogo.py`) e em Base → Governança de dados.
**Fonte nova** (uma planilha dos contratos, um sistema do cliente) entra primeiro no catálogo, com o grão e as
dimensões declarados, e vai ao banco com IDs, nunca com nome em claro: leia `nexus/dados/CLAUDE.md` antes.

## 5. Como entregar

1. Um ramo por assunto (`contratos/<assunto>`), commit e push do ramo.
2. Pull request para a `main`. A conferência **pasta-da-area** diz se o pedido mexe só na área dos Contratos (a tabela
   da seção 3) ou lista os arquivos de fora. O papel admin passa por cima da regra da `main`: para ela a conferência só
   **avisa**. Fora da área, peça ao Levi para revisar antes de juntar.
3. Juntar na `main` = **produção reinicia sozinha** em ~2 min. De segunda a sexta, das 7h às 19h, sai no máximo um
   reinício por hora (cada um esfria as telas de todos por 15 a 20 min): junte o que der num pedido só.
4. Antes de juntar: os testes da área passando e a tela conferida na cópia de prova, no computador e em 375 px.

## 6. O que não pode entrar no repositório (ele é público)

- **Nome de colega** (cite pelo papel: "o gestor do contrato", "o supervisor da equipe X"); fixture de teste com nome
  fictício.
- **Valor de contrato, citação de cliente ou de fornecedor, e-mail de terceiro**: o texto vai cifrado para o banco
  (`nexus/dados/CLAUDE.md`, "Os textos reservados"), e a tela de quem está logado mostra tudo.
- **Dado real** (o pacote dos relatórios, planilhas, prints) e **segredo** (o `.env`).

E as regras do Nexus que valem aqui: tudo em pt-BR; a explicação da tela no "!" amarelo ao lado do título; cor só por
token, nos dois temas; endereço nunca a partir da raiz (`nexusRota()` no JavaScript); teste com data fixa congela o
relógio; o `CLAUDE.md` desta pasta é atualizado **no mesmo trabalho** que muda a regra.

## 7. O primeiro dia

1. Ler, nesta ordem: a raiz `CLAUDE.md` (as regras), o `CLAUDE.md` desta pasta (Contratos e Indicadores primeiro) e o
   `nexus/dados/CLAUDE.md` (como o dado entra no banco).
2. Abrir os Contratos no Nexus no ar: escolher um cliente, abrir a aba Indicadores e clicar
   numa célula do PR (a gaveta diz de onde veio o número).
3. Rodar os testes da área (seção 2) e ler um deles: é o jeito mais rápido de ver a regra com dado de mentira.
