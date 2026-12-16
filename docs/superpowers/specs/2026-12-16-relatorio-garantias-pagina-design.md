# O relatório de Garantias vira a página da analista de chamados (16/12/2026)

## Por quê
A analista de chamados montou à mão (com ajuda de IA, fora do Nexus) uma página HTML por cliente com os chamados de
garantia: "Chamados em Garantia - <cliente>", revisada até a Rev 15 de 10/12 e de novo em 15/12. Levi, 16/12/2026:
"Gostaria que seja possível, na parte de chamados, gerar relatórios exatamente nesse estilo aí, tá? Com as mesmas
funcionalidades [...] Dá para escolher qualquer cliente e ali em cima tem o logo da grid, tem o nome da grid, mas não tem
o logo. Coloca o logo também. Tá? O resto mantém". E o Início de Chamados (Visão geral) ganha o que a página tem.

Todo campo dela já está no quadro de Garantias (`acomp_web.cartao`): OS, usina, ativo, tipo, fornecedor (`marca`),
ticket, status (`status_ch`), com quem está (`geral`), dias, a última observação e os finalizados de 90 dias. Nada de
conta nova.

## Decisões (aprovadas pelo Levi em 16/12/2026)
1. O "Exportar relatório" de Chamados › Garantias passa a baixar a página `.html` (uma por cliente marcado; duas ou mais
   num `.zip`). O PDF de 28/10 (reportlab) sai: o PDF agora sai da própria página, no Exportar PDF.
2. Entra a opção "Todos os clientes": uma página só, com a coluna e o filtro Cliente (uso interno).
3. O visual é o da página dela, com duas trocas: o logo da Grid (ícone e nome, `assets/grid-logo.png`, embutido) no
   topo, e as cores da marca dos documentos da Grid (o navy `#090d18` e o verde `#b5d334` do PDF da OS) no lugar do roxo
   `#191528` ("nunca lilás") e do verde dela.
4. A página abre sem o Nexus (tudo embutido: dados, CSS, JS, logo), para ir por e-mail ao cliente.

## A página (o que ela faz)
- Topo navy com o fio verde: o logo, "Chamados em Garantia - <cliente>" e "Lista atualizada em <data> · fonte: Nexus".
- Abas Em andamento (Chegaram + Ticket aberto) e Concluídos (a coluna Finalizados do quadro: 90 dias; em verificação
  conta como concluído).
- Em andamento: os números (total; com o fabricante, com a Grid, com o cliente; em standby só quando houver), e o clique
  filtra. Concluídos: total, fornecedores, concluídos nos últimos 7 dias.
- "Chamados em andamento por fornecedor": uma barra por fornecedor dividida por com quem está (com o fabricante, com a
  Grid, com o cliente, sem status), o total ao lado; acompanha os filtros; o clique filtra o fornecedor.
- Filtros: Usina, Equipamento (o tipo), Status, Fornecedor, Busca (OS, ticket, ativo, comentário), Limpar filtros; o
  Cliente só na página de todos.
- Tabela com o cabeçalho que ordena; em andamento: OS, Usina, Equipamento, Fornecedor, Ticket / ocorrência, Com quem
  está, Última atualização (data em negrito e o texto, 3 linhas); concluídos: o Status vira Concluído em <data>. O
  clique na linha abre o histórico completo embaixo dela (as observações da tela, do mais novo ao mais antigo, o
  histórico da nota da OS retroativa e a abertura no fim); clique de novo fecha.
- Exportar PDF (a impressão do navegador, com o que está filtrado e o histórico aberto) e Exportar Excel (`.xlsx` do que
  está filtrado, gerado na própria página).
- Notas no pé, como as dela.

## Início de Chamados
- O painel "Por fabricante" troca as colunas pela barra da página: cada fabricante dividido por com quem está, nas cores
  dos tokens (`--info` fabricante, `--verde` Grid, `--alerta` cliente, cinza para sem status e standby).
- O painel "Com quem está" troca a barra deitada pelos números da página: com o fabricante, com a Grid, com o cliente.
- O resto do Início não muda. As contas são as do quadro (`chamados_vista.do_quadro`), sem conta nova.

## Fora
- O App de Campo, o quadro e a tabela da tela não mudam. A planilha "Exportar tabela" da tela fica.
- Nome de pessoa: a página leva o que a equipe escreve nas observações (é o que a analista já manda ao cliente); o
  responsável e o supervisor não entram em coluna.
