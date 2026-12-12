## Início do setor Chamados (12/12/2026)

Levi, 12/12/2026: "já começa a montar o de chamados [...] eu quero que siga esse mesmo padrão visual"; e, antes de
descansar: "Faz o esboço. Monta tudo, deixa pronto. E aí, se eu quiser mudar alguma coisa, eu mudo". Esboço com números
reais em `docs/mockups/inicio-chamados/` da Plataforma (local). No ar só para o administrador (`/?setor=chamados`): o
registro tem `liberado` False até o Levi olhar.

**Arquivos:** `nexus/inicio/chamados.py` (as fontes e a cópia), `nexus/inicio/chamados_vista.py` (as contas, puro),
`templates/_inicio_chamados.html`, `static/inicio-chamados.css` (a barra deitada na cor de ação, a 2ª cor neutra do fluxo
e a faixa de 5 pendências) e `tests/test_inicio_chamados_12_12.py`.

**A tela dona de tudo é Chamados › Garantias** (o quadro Acompanhamento de chamados do OS Creator). O Início não tem
conta própria: remonta o MESMO quadro, pela função da tela, e conta os cartões pelos campos que o cartão já traz.

| Fonte | De onde | Função dona |
|---|---|---|
| `quadro` | a cópia "TODOS" que a tela guarda (memória e disco do servidor) + as observações da equipe | `rotas_acomp._guardado_com_idade(("acomp", "TODOS"))`, `acomp_web.montar_quadro`, `chamados_obs_store.ultima_por_os / finalizado_por_os / status_por_os`, `acomp_local.grupo` e `acomp_local.escolhido` |
| `demandas` | a aba "Do meu setor" da Caixa de entrada | `comando/demandas.contas_do_setor(SID.CHAMADOS)` |

| Painel | O número | Campo do cartão |
|---|---|---|
| Chamados de garantia abertos | Chegaram + Ticket aberto (os números do alto do quadro, `q["n"]`); o gráfico é abriram × finalizados por semana, 12 semanas | `col`, `dias`, `dias_fim` |
| Sem atualização há 5 dias ou mais | os cartões com o aviso laranja aceso | `parada` (`acomp_web.parada`, `DIAS_PARADA`), `dias_sem` só para a faixa e a ordem |
| Com quem está | o status geral (Fabricante, Grid, Cliente, Standby, sem status) e quantos esperam o supervisor | `geral`, `status_ch` |
| Por fabricante | a marca da nota; o chamado sem ela conta nos abertos e é dito à parte | `marca`, `geral`, `dias` |
| Abertos há mais de 90 dias | os dias desde a chegada (a abertura da nota, na OS retroativa) | `dias` |
| Por cliente | o cliente da OS | `cliente`, `geral`, `parada` |
| Pendências | Esperam o ticket (a coluna Chegaram e o `mais_7` do quadro), Sem status, Sem local da falha (de tracker, `acomp_local`), Em verificação e Demandas do setor | |

**Regras:**
- **Nada vai ao Fracttal.** Quem relê a lista é a tela, com a sessão de quem a abre (ou o Atualizar dela). O bloco diz
  de quando é a leitura do quadro ("De onde vêm os números") e avisa quando ela passa de 2 h (a régua `VELHA_MAX` do
  quadro). Sem cópia nenhuma neste servidor, o aviso diz o motivo (alguém precisa abrir a tela de Garantias) e a
  página não fica perguntando: ela só busca o bloco de novo enquanto nada foi lido (o Nexus acabou de subir).
- **Depois de um reinício**, a 1ª leitura chama `ponte.ligar_garantias` (o que a 1ª visita ao /os faria) para a cópia
  em disco do quadro voltar; só quando o módulo do quadro ainda não foi importado no processo.
- **"Sem atualização" é o aviso do cartão**, não uma conta pela data: a régua do quadro é em horas e olha o histórico da
  nota da OS retroativa. Sem as observações lidas do banco o quadro não acende ninguém, e o painel vira "sem leitura
  agora" (nunca zero); as colunas de parada das tabelas dizem "sem leitura".
- **Sem nome de pessoa**: a cópia guarda o cartão enxuto (`chamados_vista.enxuto`: sem responsável, sem quem criou, sem o
  supervisor da usina, sem ticket e sem nota). "Esperam o supervisor" é só a contagem do status.
- A cópia vale 5 min (`VALIDADE_S`): o quadro só muda quando alguém o relê ou escreve nele.
- Os links: `/t/chamados/garantias` (a tela não aceita filtro pela URL), a OS em
  `/t/chamados/garantias?abrir=/os/chamados/acompanhamento/<nº>` e as demandas em `/t/comando/caixa-de-entrada?dem=setor`.

**De fora, de propósito:** Solicitações de clientes (a tela ainda está vazia no Nexus), Fabricantes (cadastro de
formulário, sem número que peça ação), as inspeções que o campo ainda não fez (moram no livro `nexus_chamados_abertos`,
que o Início não lê para não pesar) e as medianas do esboço (seriam conta nova: nenhuma tela as mostra).

**Provar:** `python -m pytest tests/test_inicio_chamados_12_12.py tests/test_inicio_setores_12_12.py -q`. Na tela: entrar
como administrador, `/?setor=chamados`, e conferir os números com o alto do quadro de Garantias (Chegaram, Ticket aberto,
Finalizados) e com os filtros de Status geral dele.
