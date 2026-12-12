## O Início do setor PCM (12/12/2026)

Levi, 12/12/2026, com o Início da Performance aprovado: "já começa a montar o de chamados e o de segurança [...] e o de
PCM [...] eu quero que siga esse mesmo padrão visual"; com o esboço pronto: "Monta tudo, deixa pronto. E aí, se eu quiser
mudar alguma coisa, eu mudo." O esboço está em `docs/mockups/inicio-pcm` do repositório da plataforma.

**Arquivos:** `nexus/inicio/pcm.py` (as fontes e a `Copia`), `nexus/inicio/pcm_vista.py` (a vista, pura),
`templates/_inicio_pcm.html`, `static/inicio-pcm.css`, `tests/test_inicio_pcm_12_12.py`.

**Quem vê:** o registro (`nexus/inicio/__init__.py`, linha `pcm`). Enquanto `liberado` for falso, só o administrador,
por `/?setor=pcm`; ligado, o setor PCM (`setor_ids.PCM`).

### Cada painel e a função dona

| No bloco | Tela dona | Função (nenhuma conta nova) |
|---|---|---|
| Programação da semana (% feita, não iniciadas, coluna por dia, gaveta por cliente) | PCM › Quadro da semana | `pcm.telas._quadro_semana(cfg, None, None)` (a semana que o Quadro abre sem pedir) + `pcm.fama_quadro.separar_da_semana` + `pcm.quadro.estado` e `dia_de` |
| Fora da programação (número, por motivo, as mais antigas) | PCM › Fora da programação | `pcm.telas.linhas_fora(cfg, _gestao_tarefas(cfg), motivos.ler(cfg))`, a chamada do `_ctx_fora` |
| Religamentos abertos; MPM do mês vencida; Handover vencido; OS que rolam de semana | PCM › Insights do PCM | `pcm.insights_pcm.montar(gestao, bd, hoje)` |
| OS paradas há mais de 25 dias (número e linhas) | PCM › Acompanhamento › Radar de Backlog (`?aba=bkl`) | o número é o `parada` dos Insights; as linhas, as mesmas duas chamadas dele: `acompanhamento.dados.abertas` e `backlog` sobre `insights_pcm._tarefas` |
| Peças abaixo do mínimo (por almoxarifado) | PCM › Almoxarifado | `pcm.almoxarifado.montar()` (`kpis` e `por_almoxarifado`) |
| Não coube na semana N | PCM › Quadro da semana (`?semana=<N>&pend=1#pendentes`) | os `pendentes` da semana seguinte já publicada; sem ela, os da semana do Quadro |
| Inventário a revisar | PCM › Almoxarifado › Inventário (`/t/pcm/pecas/inventario`) | `pcm.inventario.revisao.resumo(cfg)["n"]`, o número da aba |
| Demandas para o PCM | Comando › Caixa de entrada (`?dem=setor`) | `comando.demandas.contas_do_setor(setor_ids.PCM)` |

A vista só arruma o que veio: ordena, corta nas 8 primeiras, agrupa por cliente, motivo, tipo ou tempo em aberto para o
gráfico. A OS de uma linha abre em `/t/comando/conversa/os/<os>`, o endereço que os Insights do PCM usam.

### Decisões (o mais conservador em cada dúvida)

- **A semana** é a que o Quadro da semana mostra como atual (a ativa no App; na falta dela, a mais nova publicada), e
  não a semana do calendário. O estado de cada tarefa é o do Quadro (`quadro.estado`, quatro estados); no painel a
  pausada soma com a em progresso em "em andamento", e a gaveta diz quantas são pausadas. As OS da FAMA saem da conta,
  como no Quadro.
- **MPM** é a conta "usinas com MPM do mês vencida" dos Insights, sem régua de "esperado até o dia". O `insights_pcm`
  não devolve o total de usinas nem o de tarefas do mês; por isso o "36 de 109 usinas · 49% do mês feito" e a coluna
  empilhada por cliente do esboço **não entraram** (seriam conta nova). O gráfico mostra as usinas com MPM vencida por
  cliente, e a gaveta as usinas na ordem dos Insights (a de menor parte feita primeiro).
- **Fora da programação** é o número da tela: as linhas que tiram a tarefa da programação, sem as finalizadas no
  Fracttal. As justificativas do App do dia que não tiram a tarefa são ditas à parte na gaveta, como o resumo da tela.
  Quem marcou e a observação não saem da fonte (nome de pessoa não vai ao bloco).
- **Almoxarifado** entra como painel (o saldo é da conta guardada de 5 minutos da tela). O saldo unitário é dito na
  gaveta e não soma no número, como na tela.
- **Inventário a revisar** é o número da aba (as contagens aprováveis), e não a régua "estado em revisáveis" do esboço.
- **O cliente** de cada linha é o da tela dona: na semana, o do Quadro (nome do cadastro); nos Insights e no Radar, o
  do nome da usina no Fracttal (`acompanhamento.dados.cliente_de`). Os dois nomes do mesmo cliente podem diferir na
  grafia.
- **Validade da cópia: 5 minutos** (`VALIDADE_S = 300`), e não o minuto do padrão: a Gestão PCM é um arquivo de ~15 MB
  e as fontes daqui já guardam por 5 minutos. A conta da Gestão PCM é guardada por versão do arquivo e por dia
  (`_MEMO`): a releitura de 30 s (quando alguma parte falha) não percorre as tarefas de novo. Medido em 12/12 sobre os
  arquivos reais: a semana 0,1 s e a Gestão PCM 1,0 s por leitura.

### O que ficou de fora, e por quê

- **OS fora do App:** `pcm.fora_do_app.ler()` pede a medição ao App de Campo pela rede quando a cópia de 10 minutos
  vence; o Início não dispara pedido. Segue na tela dela (PCM › OS fora do App).
- **MPA e MPS travadas** (Acompanhamento PCM): a conta é pesada e pede a Gerencial; segue na tela dela.
- **Total do mês da MPM** (usinas e tarefas do mês, % feito): não existe na função dona. Para entrar, o
  `insights_pcm.mpm_do_mes` teria de devolver os totais (mudança no módulo dono, com o teste dele).

### Como provar

`python -m pytest tests/test_inicio_pcm_12_12.py -q -p no:cacheprovider`: a vista com partes de mentira, a página
(`/?setor=pcm` e `/?parte=pcm`), a parte que não veio ("sem leitura agora", nunca zero), cada fonte contra a função
dona (a semana pelo `quadro.estado`; a Gestão PCM contra o `insights_pcm.montar`), nenhum nome de pessoa saindo das
fontes e cada link `/t/...` do bloco contra o menu e o mapa de rotas.
