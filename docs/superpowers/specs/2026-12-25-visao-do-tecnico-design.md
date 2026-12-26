# A visão do técnico no Nexus: 1ª etapa, só leitura (25/12/2026)

Pedido do Levi (25/12/2026): o técnico de campo entra no Nexus pelo computador, vê só as usinas dele e, no fim, executa a OS
com o mesmo aval do Nexus Field. "Pode construir" (25/12) aprovou a 1ª etapa: **só leitura**. A execução é a 2ª etapa e
espera as travas no servidor do App, o Nexus Field 1.3.0 e o termo de LGPD.

## Quem entra e como

- **A porta é a de sempre:** a conta Microsoft da Grid (ligada no servidor). Sem registro novo no Entra, sem conta do Fracttal.
- **Técnico = quem não tem setor e executa em alguma usina** (`pcm/atribuicoes.py`, papel `executa`, a lista de PCM ›
  Técnicos por usina que o App de Campo segue). O login vira pessoa só pelo e-mail exato de uma ficha do cadastro
  (`campo/tecnicos.py`). Quem tem setor segue com o dele.
- **Nasce fechada:** as telas se marcam em Base › Acessos no setor **Técnicos de campo** (id 901, fora do `dim_setor`, como o
  dos Clientes). Sem nenhuma marcada, o técnico segue no "Sem setor": publicar o código não muda nada para ninguém.
- **Modo técnico:** o administrador vê o Nexus como o técnico escolhido, com todas as telas, marcadas ou não.

## O recorte

O portão (`setor_telas.portao_tecnico`) só abre a torre `tecnico`; o resto do Nexus é 403. Dentro dela cada rota tira a
pessoa da sessão (`tecnico_da_sessao`) e as usinas do servidor (`usinas_do_tecnico`), nunca do endereço. Usina, OS, PT ou
demanda de outro: 404, igual à que não existe. Sem a leitura das atribuições, conjunto vazio: fecha.

## As telas (torre `tecnico`, `/t/tecnico/<tela>`)

| Tela | O que mostra | De onde (nenhuma conta nova) |
|---|---|---|
| Início | o dia: as OS de hoje, o que pede ação e as usinas | as outras telas |
| Caixa de entrada | as demandas do supervisor com prazo, responder e pedir informação | `comando/demandas.py` |
| Programação | a semana da equipe (as usinas do mesmo Responsável UFV) e a dele, no kanban do Quadro do PCM | arquivo do PCM (`pcm/fonte.py`) |
| Minhas OS | as abertas em nome dele e as das usinas, e a OS por dentro | `campo/responsaveis.manutencao_fonte`, a programação e `campo/os_completa.py` |
| Minhas usinas | lista e mapa, sem a posição da pessoa | `campo/perf_campo.py` |
| Rondas | as pendentes e as feitas nas usinas dele | `campo/visao.rondas` |
| APR e PT | as dele, sem nenhum botão de autorizar | `campo/visao.pts`, livro da APR do App |
| Meus pontos | o placar do App e o assistente | `campo/visao.ranking_pontos`, `comando/ia.py` (Haiku) |

## Decisões

- **Destinatário da demanda:** o técnico entra na lista de pessoas da Nova demanda com o setor virtual Técnicos de campo; o
  tema é o do setor de quem manda (sem tema próprio, os da Supervisão Campo), e o prazo sai do tema, como nas outras. Quem
  manda é qualquer pessoa que abra a Nova demanda.
- **Assistente:** Haiku, respostas curtas, com a régua do ciclo, as tarefas que não pontuaram cheio e o Guia do App. O que ele
  não sabe responder vira sugestão na área Pontos, que o administrador responde.
- **Fora desta etapa:** iniciar, pausar, anexar e concluir OS; criar APR ou PT; a posição do celular; pontos por OS no
  computador.
