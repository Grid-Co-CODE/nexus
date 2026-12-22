"""O que cada fato do catálogo é, em linguagem de quem não é da área de dados.

Levi, 09/10/2026, sobre o detalhe do organograma: "Deixe a linguagem do card mais amigável e entendível para alguém que
quer saber para o que essa tabela serve, o que ela faz, de onde vem etc!". O catálogo (`catalogo.py`) é o contrato
técnico (grão, chave, tipo, medidas, por onde liga cada dimensão) e continua a fonte única disso; aqui mora só o "para
que serve", que nenhum campo do catálogo dizia. O resto do texto amigável da tela (de onde vem, quem grava, como liga)
sai do próprio catálogo em `telas.py`, para não haver duas versões da mesma regra.

Cada fato que a tela mostra (todo fato que não se aposentou) tem as duas frases: `RESUMO`, uma linha no cartão do
organograma, e `PARA_QUE`, o parágrafo da gaveta. Fato novo no catálogo sem texto aqui derruba
`test_todo_fato_mostrado_tem_o_texto_amigavel`. Sem nome de colega (o repositório é público): papel, nunca pessoa.
"""

RESUMO = {
    # ── Campo · App ──
    "fechamento": "Cada tarefa que o técnico fecha no App, com a nota do painel",
    "ronda": "Cada ronda feita nas usinas, pelo App ou lançada no Nexus",
    "ronda_checklist": "As respostas das rondas antigas que ficaram sem OS",
    "ronda_avulsa": "Ronda lançada à mão no Nexus e o nível validado pela foto",
    "observacao_responsavel": "A observação do Responsável O&M sobre a usina, com dia e hora",
    "evento_anotacao_responsavel": "As anotações do responsável na Minha equipe, com o dia e o turno",
    "evento_verificacao_os": "A decisão sobre cada OS em revisão: aprovada, devolvida ou cliente",
    "evento_pendencia_os": "As pendências das OS com o cliente ou com um setor da Grid",
    "evento_ocorrencia": "Cada ocorrência das usinas, o plano de ação e o andamento",
    "sugestao": "As sugestões que as pessoas mandam para melhorar o Nexus",
    "status_sugestao": "Cada mudança de status das sugestões, de Iniciada a Concluída",
    "demanda": "As demandas que um setor abre para outro, com o tema e o prazo",
    "demanda_usina": "As usinas citadas em cada demanda",
    "evento_demanda": "Cada passo das demandas, da análise à conclusão",
    "aparelho_field": "Cada celular com o Nexus Field e a versão dele",
    "resposta_sugestao": "As respostas dos administradores às sugestões",
    "evento_insight": "Quem assumiu ou concluiu cada insight do motor de regras",
    # ── Mapa de equipe (08/11/2026) ──
    "ponto_equipe": "Os pontos de posição do técnico no expediente, só cifrados",
    "deslocamento_equipe": "Cada deslocamento do técnico entre duas usinas, com tempo e distância",
    "evento_aparelho": "Cada aparelho que recebeu ou perdeu a chave do mapa de equipe",
    "decisao_piloto": "Quem entrou ou saiu do piloto do mapa de equipe, e quem decidiu",
    "acesso_mapa": "Quem abriu o mapa de equipe ou a rota de um técnico, e quando",
    "ciencia_termo": "A ciência do técnico a cada versão do termo do Nexus Field",
    "senha_vista": "Quem pediu para ver cada senha de acesso das usinas, e quando",
    "pedido_area": "Os pedidos de retorno a cada área, com o prazo e a resposta",
    "mensagem_conversa": "As mensagens com @menção de cada insight, OS e usina",
    "evento_aviso": "Os avisos das OS no sino: solicitação que virou OS e quem já leu",
    "versao_limitacao": "As limitações de potência dos inversores, registradas pelo time",
    "decisao_satelite": "As usinas que recebem irradiação de satélite no BD no lugar da estação",
    "versao_subtarefas": "As subtarefas padrão de cada atividade da Performance",
    "tratamento_contestacao": "Quem pegou cada contestação do cliente e o que escreveu sobre ela",
    "edicao_contrato": "Cada mudança nos contratos: quem, o quê, quando, o motivo e a prova",
    "passagem_turno": "Quem passou cada turno do COS, o que deixou pendente e quem assumiu",
    "normalizacao": "Quando cada usina voltou pela hora do COS, o tipo e as proteções",
    "ocorrencia_aberta": "As paradas que o COS ainda não normalizou, com o começo e o ativo",
    "comentario_dia": "O comentário de cada dia de parada, pronto para o cliente",
    "acompanhamento_ativo": "Quem acompanha cada ativo com sinal, o diagnóstico e os comentários",
    "acompanhamento_os": "O status, a prioridade e os comentários da Engenharia em cada OS",
    "os_na_cadeia": "As OS que alguém incluiu à mão na cadeia do Raio X de uma OS",
    "marcacao_etm": "O diagnóstico e as marcações da Engenharia em cada OS de ETM",
    "comentario_etm_usina": "O comentário avulso da Performance na ETM de uma usina, sem OS",
    "caso_etm_evento": "Cada evento do caso de ETM de uma usina, com a linha do tempo",
    "diferenca_confirmada": "A diferença com a aba antiga que alguém confirmou estar certa no Nexus",
    "relatorio_falha": "Cada FMEA e cada causa raiz emitidos pela Engenharia, com as revisões",
    "contestacao_cliente": "O que o cliente contestou no Dashboard Thopen, por setor",
    "decisao": "O que o painel do App decidiu: aprovar, tratar ou devolver",
    "zeladoria": "Cada etapa da vistoria de zeladoria feita pelo App",
    "ranking_pontos": "O placar de pontos do ciclo de cada técnico, como o App calcula",
    "ranking_tarefas": "As OS que não pontuaram cheio no ranking, com o motivo",
    "pausa_tarefa_app": "Cada tarefa pausada no Fracttal, com o motivo e desde quando",
    # ── Segurança · HSEQ ──
    "pt": "Cada Permissão de Trabalho pedida no App, por equipamento",
    "decisao_pt": "A decisão sobre cada equipamento de uma PT, tomada no Nexus",
    "extintor": "Cada extintor das usinas, com as validades e a última conferência",
    "apr": "Cada APR de pré-execução feita no App, com as atividades críticas",
    "conferencia_extintor": "Cada conferência mensal de extintor feita pelo App",
    # ── Performance ──
    "decisao_cobertura": "Que usina de cada fonte entra no tempo real, decidido pela tela",
    "decisao_depara": "Como cada usina e inversor de cada fonte liga ao cadastro",
    "decisao_vinculo_os": "A OS do Fracttal vinculada a cada falha de string e de tracker",
    "meta_usina_mes": "Quanto cada usina gerou no mês contra a meta, pelo Gerencial",
    "kpi_usina_mes": "O PR e a disponibilidade de cada usina no mês, com e sem expurgo",
    "relatorio_usina_mes": "Os indicadores de cada usina no mês, do relatório emitido ao cliente",
    "ajuste_validado": "Cada decisão da gestão sobre os indicadores dos relatórios",
    "carteira_mes": "Os indicadores da carteira da Thopen no mês, como bloco",
    "parada_religamento": "Cada parada de usina com o prazo de religamento do contrato",
    "validacao_parada": "A decisão de cada parada fora do prazo: é ou não culpa da Grid",
    "desempenho_usina_dia": "A geração, o POA e o PR de cada usina dia a dia, contra a meta",
    "disponibilidade_os": "As OS de religamento e corretiva que tiraram disponibilidade",
    "disponibilidade_os_dia": "Quanto cada OS tirou da disponibilidade em cada dia",
    # ── Base ──
    "decisao_setor": "O setor de cada pessoa do Fracttal, escolhido na tela",
    "decisao_tela_setor": "Que telas do Nexus cada setor vê, marcado na tela Acessos",
    "decisao_dono_relatorio": "O setor dono de cada relatório, escolhido na Central",
    "decisao_curadoria_pcm": "O que a reunião de PCM decidiu sobre cada MPA e MPS acompanhada",
    "decisao_motivo_pcm": "O motivo de cada tarefa do PCM, e as que saíram da programação por ele",
    "decisao_backoffice_pcm": "Quem é do backoffice: as OS dessas pessoas ficam fora da programação",
    "decisao_atribuicao_pcm": "Quem cobre cada usina: os técnicos que o PCM põe e tira",
    "decisao_admin_app": "Quem administra o App de Campo, escolhido no Nexus",
    "envio_email_app": "Cada e-mail automático que o App mandou, para quem e se saiu",
    "regra_email_app": "Cada mudança feita no Nexus nos e-mails automáticos do App",
    "envio_email_nexus": "Cada e-mail que o próprio Nexus mandou, para quem e se saiu",
    "regra_email_nexus": "Cada mudança na regra de um e-mail que o Nexus manda",
    "modelo_email_nexus": "Cada e-mail criado ou mudado na tela de E-mails automáticos",
    "decisao_almox_usina": "Cada marcação do PCM sobre o almoxarifado de uma usina",
    "declaracao_almox_usina_app": "O que o técnico disse no App sobre o almoxarifado da usina",
    "saldo_almox": "O saldo de cada peça em cada almoxarifado, a cada varredura diária",
    "ciclo_varredura": "Cada varredura do almoxarifado: se leu tudo e se valeu",
    "peca_lancada": "Cada peça que o técnico lançou (ou tentou lançar) pelo App numa OS",
    "contagem_inventario": "Cada peça que o técnico contou no inventário do almoxarifado",
    "evento_inventario": "Cada passo do inventário do almoxarifado, para auditar",
    "regua_minimo": "O mínimo e o máximo de cada peça, o recomendado e o acordado",
    "curadoria_inventario": "O que o PCM decidiu sobre a peça contada fora do catálogo",
    "envio_email_seguranca": "O que o App mandou do e-mail semanal da Segurança",
    "geracao_usina_dia": "Quanto cada usina gerou por dia, com a irradiação",
    "geracao_inversor_dia": "Quanto cada inversor gerou por dia",
    "geracao_thopen": "A planilha de geração das usinas Thopen, uma aba por usina",
    "geracao_demais": "A planilha de geração das demais usinas, uma aba por usina",
    "meta_mensal": "A meta de geração de cada usina por mês e o histórico",
    "falha_string": "O registro antigo das falhas de string, hoje em duas tabelas",
    "falha_string_episodio": "Cada vez que uma string parou, até voltar, e a perda",
    "falha_string_inversor_dia": "A perda por strings fora, por inversor e por dia",
    "falha_tracker": "Cada vez que um tracker parou, quanto tempo e a perda",
    "falha_tracker_dia": "Quantos trackers ficaram parados por usina e por dia",
    "cobertura_falhas": "Que usinas a plataforma de fato monitorou em cada mês",
    "os_string": "Cada OS de recomposição de string aberta no Fracttal",
    "disponibilidade_dia": "A disponibilidade de cada usina por dia, pela régua do Gerencial",
    "parada_tracker": "Cada parada de tracker registrada pela plataforma",
    "perda_equipamento": "Quanto cada equipamento deixou de gerar por dia",
    # ── Chamados ──
    "ticket": "Os tickets de performance abertos para cada falha",
    "chamado": "Cada chamado de garantia aberto com o fabricante e em que pé está",
    "chamado_aberto": "Os chamados de garantia abertos agora, para o técnico ver na ronda",
    # ── PCM ──
    "programacao": "A agenda semanal de manutenção montada pelo PCM",
    "programacao_original": "A agenda de cada semana como foi publicada, antes das mudanças",
    "fora_do_plano": "As tarefas que o campo finalizou fora da agenda da semana",
    "pendente_programacao": "As tarefas que não couberam na agenda publicada da semana, e o porquê",
    "tarefa_os": "Cada tarefa das OS abertas no Fracttal e a zeladoria feita",
    "atividade_usina_mes": "O que foi feito em cada usina em cada mês, guardado para sempre",
    "os_fama": "Cada OS que o cliente abriu na FAMA para a Grid, com a usina do Nexus",
    # ── OS Creator ──
    "uso_os_hora": "O uso de cada tela do OS Creator, hora a hora",
    "fracttal_hora": "Os pedidos do Nexus ao Fracttal, por hora e por quem pediu",
    "fracttal_total_hora": "O total de pedidos do Nexus ao Fracttal por hora e o pico por minuto",
}

PARA_QUE = {
    "ponto_equipe": "Guarda os pontos de posição que o celular do técnico manda durante o expediente (das 6h às 22h), "
                    "para o Mapa de equipe mostrar onde cada um está. A coordenada só existe cifrada (Cofre) e o livro "
                    "do dia é apagado pela T.I. depois de 7 dias; serve para a coordenação de campo acompanhar a equipe.",
    "deslocamento_equipe": "Guarda cada deslocamento fechado do técnico, da usina de saída à de chegada, com a hora, o "
                           "tempo e a distância, sem coordenada. Fica 6 meses; serve para medir o tempo perdido na "
                           "estrada e planejar melhor a rota das equipes.",
    "evento_aparelho": "Guarda cada vez que um aparelho recebeu ou perdeu a chave para mandar a posição ao Nexus, com "
                       "o dia e a hora. Serve para saber qual celular da equipe está habilitado e para revogar o que "
                       "foi perdido ou trocado.",
    "decisao_piloto": "Guarda cada decisão de colocar um técnico no piloto do Mapa de equipe ou de tirá-lo, com o dia e "
                      "a hora, e quem decidiu só por HMAC. Serve para provar que só participa do piloto quem foi "
                      "incluído de propósito.",
    "senha_vista": "Guarda cada vez que alguém clicou em Mostrar numa senha da aba Início → Usinas (AnyDesk, computador "
                   "da usina, portal, logger): o dia, a hora, a usina e quem foi. A senha não fica aqui, só o registro "
                   "de que foi vista. Serve para saber quem teve acesso a qual senha.",
    "acesso_mapa": "Guarda cada vez que alguém abriu o Mapa de equipe ou a rota de um técnico, com o dia e a hora. É a "
                   "trilha da LGPD: serve para responder quem viu a localização de quem, e quando.",
    "ciencia_termo": "Guarda cada vez que o técnico tomou ciência de uma versão do termo de LGPD do Nexus Field, com a "
                     "versão, o dia e a hora e o aparelho. Serve para provar ao jurídico quem foi avisado de quê, e "
                     "quando, sem depender do celular.",
    "fechamento": "Guarda cada tarefa de manutenção que o técnico fecha no App de Campo, com a nota que o painel deu, "
                  "as fotos, as peças e o tempo gasto. Serve para acompanhar a qualidade e a produção do campo por "
                  "usina, equipe, técnico e equipamento, e para ligar o que foi feito ao que o PCM programou.",
    "ronda": "Junta todas as rondas feitas nas usinas: as do App (com e sem OS no Fracttal), as respostas antigas que "
             "ficaram sem OS e as rondas avulsas lançadas no Nexus. Serve para saber que usina foi visitada, quando, e "
             "o que a ronda encontrou: vegetação, sujidade, vala, sensores e falhas.",
    "ronda_checklist": "Guarda, de uma vez só, as respostas do checklist das rondas do App que ficaram sem OS no "
                       "Fracttal (de 11/08 a 06/10/2026). Alimenta a tabela de Ronda, para que essas respostas não se "
                       "percam quando o App apagar o que passa de 90 dias.",
    "ronda_avulsa": "Recebe a ronda lançada à mão no Nexus por quem a fez (sem o App), o nível de vegetação e "
                    "sujidade validado pela foto e a anulação de um lançamento. A ronda avulsa válida entra na tabela "
                    "de Ronda e conta na cobertura; a validação pela foto fica fora, porque não é uma ronda feita.",
    "contestacao_cliente": "Guarda cada contestação que o cliente fez no Dashboard Thopen (geração, disponibilidade, "
                           "desligamento, string, tracker ou ronda de um dia), separada pelo setor que responde: "
                           "Performance, COS ou Zeladoria. Quem é o cliente, o contato e a mensagem vão cifrados; só o Nexus "
                           "abre, na tela Comando → Contestações.",
    "observacao_responsavel": "Guarda o que o Responsável O&M escreveu sobre a usina na Visão do responsável, com o dia "
                              "e a hora e se ele cobria outro responsável (férias). O texto e o nome vão cifrados; "
                              "serve para juntar as observações nos relatórios.",
    "evento_verificacao_os": "Guarda a decisão de quem verificou cada OS em revisão na Aprovação de OS (aprovada, "
                             "devolvida ao técnico ou aguardando o cliente), com a nota da hora e o comentário, para a "
                             "equipe saber o que já foi olhado. O comentário e o nome vão cifrados. Não é a aprovação do "
                             "Fracttal.",
    "evento_pendencia_os": "Guarda cada pendência de uma OS que depende do cliente (material, autorização, acesso) ou de "
                           "um setor da Grid (Chamados, HSEQ, Suprimentos...), com o status, a prioridade e a previsão. "
                           "Cada criação, edição e exclusão é uma linha, e o texto vai cifrado. Serve para cobrar e "
                           "mandar os e-mails por cliente e por setor.",
    "evento_anotacao_responsavel": "Guarda cada anotação que o supervisor faz na Minha equipe para se lembrar de uma "
                                   "atividade avulsa (chamar um técnico, ajeitar o portão): a usina, a equipe, o título, "
                                   "o dia e o turno. Cada criação, edição e exclusão é uma linha, e o texto vai cifrado. "
                                   "A página mostra as de hoje em diante no alto da programação e lembra no turno.",
    "mensagem_conversa": "Guarda as mensagens que as pessoas trocam na conversa de cada insight, OS e usina, com quem "
                         "foi mencionado (uma pessoa ou uma área inteira) e quem já leu. Serve para a Caixa de entrada "
                         "e o sino avisarem quem foi chamado e para o combinado entre os setores ficar registrado.",
    "versao_limitacao": "Guarda cada limitação de potência de inversores que o time registra em Performance › Limitações de potência: que "
                        "inversores, quanto da potência ficou liberado, desde quando até quando, a causa e se a "
                        "responsabilidade é da Grid Co. Serve para o cálculo dos expurgos do contrato e para tirar a "
                        "aba de limitações da planilha de tickets.",
    "decisao_satelite": "Guarda cada vez que a Performance põe, muda ou tira uma usina da lista que recebe irradiação de "
                        "satélite no BD (em Performance › Validação de dados › Satélite): a aba do BD, o modo, desde quando e o kWp. "
                        "Serve para o coletor saber, toda noite, em quais usinas sem estação (ou com a estação parada) "
                        "preencher o GHI do SARAH-3 e do INPE, e para saber quem decidiu e quando.",
    "versao_subtarefas": "Guarda cada versão das subtarefas padrão de uma atividade da Performance (a inspeção do inversor, "
                         "a recomposição de string, o tracker parado, a coleta de geração), com quem salvou e quando. "
                         "Serve para toda OS nova da atividade já sair com essas subtarefas, sem mexer no plano do "
                         "Fracttal, e para saber quem mudou o padrão.",
    "evento_aviso": "Guarda os avisos das OS de cada pessoa no sino do topo: a solicitação aprovada no OS Creator que "
                    "virou OS (para quem pediu) e cada Marcar como lida. O aviso de OS executada vem da lista central de "
                    "OS e não é gravado aqui, só o lido dele. Os nomes vão cifrados; serve para o sino não repetir o que "
                    "a pessoa já leu, em qualquer computador.",
    "evento_insight": "Guarda quem assumiu, concluiu ou reabriu cada insight que o motor de regras do Nexus apontou "
                      "(a OS normalizada que segue aberta, o chamado parado com o fabricante, o extintor vencido), com "
                      "o dia e a hora. Serve para cada insight ter um dono e sair da Caixa de entrada quando é tratado.",
    "pedido_area": "Guarda cada pedido de retorno que alguém fez a uma área sobre um insight, uma OS ou uma usina, "
                   "com o prazo que quem pediu escolheu, e cada resposta da área (recebido, em andamento, resolvido). "
                   "Serve para quem pediu acompanhar, para a área ver o que está atrasado e para medir quanto tempo "
                   "cada área leva para responder e se resolve no prazo.",
    "resposta_sugestao": "Guarda cada resposta que um administrador escreveu a uma sugestão, com o dia e a hora. Serve "
                         "para a pessoa que sugeriu ler a resposta em Minhas sugestões.",
    "demanda": "Guarda cada demanda que uma pessoa abriu para outra de outro setor (sem abrir uma OS): o tema, o prazo "
               "do setor, a OS e o texto, cifrado. Serve para a Caixa de entrada do Comando e para medir em quanto "
               "tempo cada setor responde.",
    "demanda_usina": "Guarda as usinas que cada demanda cita. Serve para achar as demandas de uma usina.",
    "aparelho_field": "Guarda cada celular em que alguém entrou no Nexus Field, com o modelo, a versão do app, quando "
                      "instalou e o último acesso. Serve para saber quem já instalou e quem ficou numa versão antiga, "
                      "sem cadastro à mão.",
    "evento_demanda": "Guarda cada passo das demandas (em análise, pediu informação, respondeu, devolveu, concluiu), com "
                      "o dia, quem fez e a OS atrelada na mensagem. Serve para a situação de agora, o prazo, a linha do "
                      "tempo e as OS atreladas de cada demanda.",
    "status_sugestao": "Guarda cada vez que um administrador mudou o status de uma sugestão (Iniciada, Em "
                       "verificação ou Concluída), com o dia e a hora. Serve para a pessoa acompanhar em Minhas "
                       "sugestões e para contar as que ainda não foram concluídas.",
    "sugestao": "Guarda cada sugestão que alguém mandou pelo Início → Sugestões: o título, a descrição, a área do "
                "Nexus a que se refere e os anexos, com o dia e quem mandou. O texto e quem mandou vão cifrados; os "
                "administradores leem a lista na mesma aba.",
    "evento_ocorrencia": "Guarda as ocorrências que o Responsável O&M registra nas usinas (um problema que pede "
                         "acompanhamento: o equipamento, a criticidade, o status, o começo e o fim), o plano de ação "
                         "de cada uma (o que fazer, quem faz, até quando e em que pé está) e o andamento, com o dia e "
                         "a hora. Serve para cobrar as ações que vencem, ver as ocorrências abertas de cada usina na "
                         "Visão geral e, com o tempo, saber o que se repete por usina e equipamento. O texto e quem "
                         "escreveu vão cifrados; a tela Usinas 360° → Ocorrências mostra.",
    "edicao_contrato": "Guarda cada mudança feita na tela Comando > Contratos: o item (os dados do contrato, uma regra, "
                       "uma obrigação, um serviço adicional, as metas), o que era e o que ficou, quem mudou e quando, o "
                       "motivo e a prova (o e-mail, a mensagem ou o documento). Só o gestor do contrato e o administrador "
                       "mudam; o conteúdo vai cifrado.",
    "tratamento_contestacao": "Guarda o acompanhamento de cada contestação do cliente: quem pegou a demanda (\"Pegar "
                              "para mim\") e cada atualização que o responsável escreveu, com o dia e a hora. Quem e o "
                              "texto vão cifrados; a tela Comando → Contestações mostra.",
    "comentario_dia": "Guarda, por usina e por dia, o comentário que explica ao cliente a parada daquele dia: o "
                      "relato da Ronda COS (a causa, os chamados com a concessionária, a religada que não "
                      "segurou e a volta) no primeiro dia, a continuação nos seguintes e as paradas ainda em "
                      "atendimento. A Plataforma de Performance o mostra no Comentário do dia, ao lado da "
                      "disponibilidade.",
    "ocorrencia_aberta": "Guarda, de hora em hora, as ocorrências da Thopen que a Ronda COS ainda não normalizou: "
                         "quando a falha começou, o tipo, o equipamento, a etapa (aguardando peça, técnico acionado) e "
                         "há quantos dias está aberta. É o que faz a parada que segue aberta contar na disponibilidade "
                         "da Thopen; quando a usina volta, a ocorrência sai daqui e vai para as normalizações.",
    "normalizacao": "Guarda cada normalização da Ronda COS: quando a falha começou, a hora em que o COS registrou a "
                    "volta, o tipo de falha, se a geração parou (na falha de comunicação) e as proteções que atuaram. "
                    "É a base da disponibilidade da Thopen desde 29/10/2026: a hora da volta é a do COS, e não o "
                    "fechamento da OS no Fracttal, que vem horas ou dias depois.",
    "passagem_turno": "Guarda cada troca de turno do COS (06:00 e 18:00): o que quem saiu escreveu para o próximo turno, "
                      "quantas ocorrências estavam abertas na hora e quem entrou e assumiu, com o dia e a hora. Serve "
                      "para provar que a passagem aconteceu (sem registro, ela não aconteceu) e, com o tempo, ver as "
                      "trocas sem registro ou que ninguém assumiu. Quem e o texto vão cifrados; a tela COS → Passagem "
                      "de turno mostra.",
    "acompanhamento_ativo": "Guarda o acompanhamento dos ativos que acenderam na Confiabilidade: quem da Engenharia "
                            "pegou cada ativo (ou para quem foi encaminhado), o início e o fim da análise, o "
                            "diagnóstico e cada comentário, com o dia e a hora. Serve para saber quem está olhando "
                            "cada ativo e, com o tempo, quais diagnósticos se repetem por família, usina e cliente, "
                            "quanto leva uma análise e se o ativo voltou a falhar depois dela. Quem e o texto vão "
                            "cifrados; a tela Engenharia → Confiabilidade mostra.",
    "os_na_cadeia": "Guarda as OS que alguém juntou à cadeia de uma OS no Raio X da OS (o Incluir OS), com o nome que deu a "
                     "cada uma, para quem abre a OS ver as OS ligadas a ela que o Fracttal não liga sozinho (a OS pai e as "
                     "filhas ele já liga).",
    "acompanhamento_os": "Guarda o que a Engenharia diz de cada OS no Quadro da equipe: o status da análise (os oito "
                         "do time, como Diagnóstico em Andamento ou Stand-By), a prioridade (média, alta ou urgente) "
                         "e cada comentário, com o dia e a hora; o comentário vai também para a nota da OS no "
                         "Fracttal. Serve para saber em que pé está cada OS da Engenharia, quais pararam e, com o "
                         "tempo, quanto cada etapa leva por tipo de ativo e usina. Quem e o texto vão cifrados.",
    "caso_etm_evento": "Guarda cada passo do caso de ETM de uma usina na Performance (o robô sugeriu, alguém apontou, "
                       "confirmou, moveu, comentou, resolveu, reabriu): é a linha do tempo do caso, com o ciclo, a regra "
                       "e o número do sinal, e o texto e quem fez só cifrados. Pedido do Levi em 03/12/2026: um caso "
                       "por usina, para sempre. Desde 07/12/2026 guarda também onde está o problema (IPOA, GHI, "
                       "Temperatura, Chuva), que os Furos de coleta usam para dar o furo do canal como explicado.",
    "diferenca_confirmada": "Guarda cada vez que alguém da Performance confirma, no Conferir no Nexus de Base › Metas e "
                            "equipamentos, que a diferença de uma usina com a aba antiga está certa no Nexus (o nome "
                            "antigo da chave, o nome novo do Fracttal): a usina sai da lista enquanto a diferença for a "
                            "mesma, e fica quem confirmou e quando.",
    "comentario_etm_usina": "Guarda o comentário que a Performance escreveu na ETM de uma usina sem ligar a OS nenhuma, "
                            "na antiga gaveta da usina da tela ETMs (de 26/11 a 03/12/2026): o acompanhamento da "
                            "estação (o que se viu, o que se combinou com o cliente) com quem escreveu e quando. Desde os "
                            "casos de ETM o comentário novo vai ao caso, e estes seguem na linha do tempo dele.",
    "marcacao_etm": "Guarda o que se marcou em cada OS das Estações Meteorológicas na tela ETMs até 03/12/2026 (a "
                    "Engenharia e, depois, a Performance): o diagnóstico (falha de equipamento, de comunicação, sujidade "
                    "ou outro), o status pós-OS (chamado de garantia, alinhamento com o cliente ou regularizado), as "
                    "etiquetas, o acompanhamento e o finalizado, com o dia e a hora. Desde então o estado e o "
                    "diagnóstico são do caso da usina; estas marcações seguem na linha do tempo do caso e serviram de "
                    "ponto de partida para a virada. Quem marcou vai cifrado.",
    "relatorio_falha": "Guarda cada relatório de análise de falha que a Engenharia emite na Confiabilidade: o FMEA (o "
                       "modo, o efeito e a causa da falha, e o risco em número, o RPN = ocorrência x severidade x "
                       "detecção) e a causa raiz (os cinco porquês, a causa e as ações com a matriz GUT), cada um com "
                       "o número (FMEA-2026-0001) e as revisões. Serve para guardar a análise de cada ativo que "
                       "falha muito e, com o tempo, ver quais modos de falha e tipos de falha se repetem por família, "
                       "usina e cliente e se o RPN caiu depois das ações. O texto da análise e quem emitiu vão "
                       "cifrados; a tela Engenharia → FMEA e causa raiz mostra.",
    "decisao": "Registra as decisões tomadas no painel do App de Campo: a aprovação de uma tarefa, o tratamento de um "
               "alerta da Central de atenção do App e a devolução de uma tarefa ao técnico. Serve para saber quem decidiu o "
               "quê, quando e sobre qual OS.",
    "zeladoria": "Guarda cada etapa da vistoria de zeladoria feita pelo App, com as fotos e as respostas do "
                 "checklist. Serve para acompanhar a conservação das usinas e o que ficou com resposta \"não\".",
    "ranking_tarefas": "Guarda, para cada técnico e mês, as tarefas que não pontuaram cheio no placar do App: as "
                       "devolvidas, as de nota abaixo do piso e as anuladas por elas, com a OS, a nota e o motivo. "
                       "Quem lista é o App; o Nexus mostra na linha do técnico no Ranking de pontos, para o supervisor "
                       "cobrar com o dado na mão.",
    "pausa_tarefa_app": "Mostra que a OS está parada, e por quê: cada tarefa pausada no Fracttal, com o motivo e a nota "
                        "do registro da pausa, desde quando e quem pausou (o técnico no App, a pausa automática do App "
                        "ou alguém no Fracttal). Quem lê e publica é o App; o Nexus tira essas OS de \"em execução\" e "
                        "as mostra como pausadas pelo técnico na Visão do responsável, no prontuário, na Minha equipe "
                        "e no card da OS.",
    "ranking_pontos": "Guarda o placar do ciclo de pontos do App de Campo: uma linha por técnico e mês, com a posição, "
                      "os pontos de tarefas, de rondas e de bônus, e quem ficou fora do ciclo e por quê. Quem calcula é "
                      "o App, pela régua do ciclo; o Nexus mostra na tela Ranking de pontos, sem recalcular.",
    "pt": "Guarda cada Permissão de Trabalho (PT) pedida pelo técnico no App, uma linha por equipamento: quem pediu, "
          "quem decidiu, quanto tempo esperou e se o equipamento precisou parar. Serve para acompanhar a segurança e "
          "o tempo de liberação do trabalho no campo.",
    "decisao_cobertura": "Guarda cada decisão de incluir ou tirar uma usina de uma fonte do tempo real, tomada por um "
                         "administrador na tela Fontes do tempo real. A Plataforma de Performance lê esta tabela e só "
                         "coleta e mostra as usinas incluídas; usina nova numa fonte espera a liberação.",
    "parada_religamento": "Guarda cada parada de usina (a da planilha de Tickets e, desde outubro, a do COS) com o prazo "
                          "de religamento do contrato e se a usina voltou dentro dele. A que passou do prazo vai para "
                          "análise; é daqui que sai a disponibilidade expurgada dos contratos.",
    "validacao_parada": "Guarda a decisão de cada parada que passou do prazo do contrato: é culpa da Grid, não é, ou só o "
                        "que passou do prazo. Quem decide é a Performance, o gestor do contrato ou a supervisão de campo.",
    "kpi_usina_mes": "Guarda, para cada usina e cada mês, o PR e a disponibilidade com e sem o expurgo do contrato (a "
                     "queda da rede e a limitação imposta), já calculados pela conta da Visão gerencial, e a potência para "
                     "a média do contrato. A aba Indicadores dos contratos lê daqui sem refazer a conta; o mês fechado "
                     "fica como foi gravado.",
    "relatorio_usina_mes": "Guarda os números de cada usina e mês como o relatório emitido ao cliente trouxe em 2026 "
                           "(jan a out): a Performance real, a Performance GRID, a prevista, a disponibilidade e a geração "
                           "contra a meta. É a base oficial dos indicadores desses meses; a aba Indicadores dos contratos "
                           "usa estes números, com os ajustes da gestão por cima.",
    "ajuste_validado": "Guarda cada decisão da gestão sobre os indicadores dos relatórios: a usina que fica fora da conta, a "
                       "sinalização de ETM, a disponibilidade e a Performance fixadas. O motivo e quem validou ficam "
                       "cifrados; a ordem em que se aplicam também fica guardada.",
    "carteira_mes": "Guarda os indicadores da carteira da Thopen mês a mês, do relatório consolidado: é como o documento "
                    "conta a Thopen, como um bloco, e não pela média das usinas.",
    "meta_usina_mes": "Guarda, para cada usina e cada mês, a produção, a meta até os dias cobertos, o atingimento e o "
                      "PR contra o PR previsto, os mesmos números da Visão gerencial da plataforma. É de onde a Visão "
                      "do responsável do Nexus tira a meta do mês de cada usina.",
    "desempenho_usina_dia": "Guarda, para cada usina e cada dia do mês, a geração que o Gerencial conta, a meta do dia, "
                            "o POA e o PR contra o PR previsto. É de onde as janelas de Meta e de PR da Visão do "
                            "responsável tiram o dia a dia: a soma dos dias fecha no atingimento do Gerencial.",
    "disponibilidade_os": "Guarda cada OS de religamento ou de corretiva emergencial que entrou na conta da "
                          "disponibilidade do mês: a usina, o equipamento, o tipo, o início, o fim, as horas de sol e a "
                          "energia perdida. É o porquê do número que a janela de Disponibilidade mostra.",
    "disponibilidade_os_dia": "Guarda, para cada dia, quanto cada OS de religamento ou de corretiva emergencial tirou da "
                              "disponibilidade da usina e em que horários. Somadas, as OS do dia dão a perda do dia: "
                              "é o comentário que o Dashboard Thopen mostra ao lado da disponibilidade.",
    "decisao_depara": "Guarda cada decisão de ligar uma usina ou um inversor de uma fonte ao cadastro, tomada por um "
                      "administrador na tela De-para de equipamentos (quando a fonte renomeia a usina ou não dá nome ao "
                      "inversor). A Plataforma de Performance lê esta tabela e ela vence o de-para escrito no código.",
    "decisao_vinculo_os": "Guarda cada decisão de vincular (ou desvincular) uma OS do Fracttal a uma falha que a "
                          "plataforma mediu (a ocorrência de strings paradas de um inversor ou a parada de um tracker), "
                          "tomada na tela Strings e trackers. A Plataforma de Performance lê esta tabela para mostrar as "
                          "OS de cada falha sem perguntar nada ao Fracttal (a busca lá só acontece no clique em Vincular "
                          "OS). Guarda só o número da OS: nem a descrição nem quem vinculou.",
    "decisao_setor": "Guarda cada decisão de pôr uma pessoa do Fracttal num setor (ou de tirá-la), tomada por um "
                     "administrador na aba Pessoas e setores de Base → Acessos; a lista de setores fica no mesmo livro. O setor de cada "
                     "pessoa é a última decisão dela, e as de antes contam quando ela mudou. Não guarda nome nem e-mail: "
                     "a pessoa vai pelo número do Fracttal e pela ficha do cadastro.",
    "decisao_dono_relatorio": "Guarda cada escolha do setor dono de um relatório da Central de emissão, feita por um "
                              "administrador na própria Central. O setor dono vê o relatório sem marcar nada em "
                              "Acessos e aparece no cartão; sem escolha, vale o setor padrão de cada relatório. Não "
                              "guarda nome nem e-mail de quem escolheu.",
    "decisao_curadoria_pcm": "Guarda o que a reunião de PCM decide sobre cada MPA e MPS que ela acompanha: o grupo "
                             "(Engenharia, auxílio da Manutenção, atrasada ou fora do ranking), o prazo do relatório da "
                             "Engenharia, o que falta em campo e o bloqueio. É o que a tela Acompanhamento do PCM usa "
                             "para montar as abas MPA e MPS; as pendências vêm do Fracttal. O conteúdo vai cifrado.",
    "decisao_motivo_pcm": "Guarda cada vez que o PCM ou um supervisor marca (ou tira) o motivo de uma tarefa no Nexus: "
                          "Engenharia, Chamados, Aguardando Material, Sinistro e os outros do cadastro. Os motivos de "
                          "espera tiram a tarefa da programação da semana até alguém tirar o motivo; é daqui que sai o "
                          "painel Fora da programação e o arquivo que o robô do PCM e o App de Campo leem. A tarefa, a "
                          "observação e quem marcou vão cifrados.",
    "decisao_backoffice_pcm": "Guarda quem entra e quem sai da lista do backoffice, mantida no Gerar a semana: a OS "
                              "cujo responsável no Fracttal é alguém da lista não entra na programação da semana. O "
                              "nome vai cifrado.",
    "envio_email_seguranca": "Guarda, para cada e-mail semanal da Segurança, se o App de Campo conseguiu mandar, por "
                             "onde, em quantas tentativas e o erro, quando houve. Não leva e-mail nem nome, só o código.",
    "decisao_atribuicao_pcm": "Guarda cada vez que o PCM põe ou tira um técnico de uma usina na tela Técnicos por "
                              "usina, fixo ou de apoio (com as datas). É a lista de quem vê e pode rondar cada usina no "
                              "App de Campo: o App lê daqui. A observação vai cifrada.",
    "decisao_almox_usina": "Guarda cada vez que o PCM marca uma usina como sem almoxarifado, como usando o almoxarifado de "
                           "outra usina do mesmo cliente ou como tendo o próprio, ou tira a marcação. O App de Campo segue a "
                           "marcação de hoje: o técnico conta o almoxarifado da dona, a usina sem almoxarifado deixa de ser "
                           "cobrada no inventário.",
    "declaracao_almox_usina_app": "Guarda cada vez que um técnico diz no App de Campo que a usina não tem almoxarifado ou "
                                  "que usa o de outra usina do mesmo cliente. Não muda nada sozinha: aparece para o PCM "
                                  "no Inventário, que confirma ou marca a usina como tendo o próprio.",
    "envio_email_app": "Guarda, para cada e-mail automático do App de Campo (o aviso de PT, as luvas, a auditoria, o "
                       "semanal da Segurança, o relato, o encaminhamento), cada destinatário, quando saiu e se saiu, "
                       "falhou, foi barrado por estar desligado ou foi de teste. A pessoa vai só como código; os últimos "
                       "30 dias.",
    "regra_email_app": "Guarda cada mudança que um administrador faz em Base › E-mails automáticos: ligar e desligar, o "
                       "modo teste e os destinatários a mais, com o motivo e quem mudou. O App lê de 5 em 5 minutos e "
                       "aplica a mais nova de cada tipo; a lista de e-mails vai cifrada.",
    "envio_email_nexus": "Guarda, para cada e-mail que o próprio Nexus mandou (o de teste, os criados na tela e os avisos que "
                         "o App de Campo entrega ao Nexus), cada destinatário, quando saiu e se saiu, falhou, foi barrado "
                         "por estar desligado ou foi de teste. A pessoa vai só como código; os últimos 35 dias.",
    "regra_email_nexus": "Guarda cada mudança que um administrador faz na regra de um e-mail do Nexus: ligar e desligar, o "
                         "modo teste e os destinatários a mais, com o motivo e quem mudou. A lista de e-mails vai cifrada.",
    "modelo_email_nexus": "Guarda cada versão de um e-mail criado em Base › E-mails automáticos: o nome, o assunto, o texto, o "
                          "que ele traz, para quem e quando sai. Vai inteiro cifrado.",
    "decisao_admin_app": "Guarda cada vez que um administrador do Nexus põe ou tira alguém dos administradores do App de "
                         "Campo, na aba de Base → Acessos: uma ficha do cadastro, uma pessoa de Pessoas e setores ou um "
                         "e-mail da Grid digitado (o avulso). O App lê esta lista de 5 em 5 minutos e reconhece a pessoa "
                         "pelo código do e-mail; com a lista vazia ele não tira ninguém. A observação e o e-mail do "
                         "avulso vão cifrados.",
    "saldo_almox": "Guarda, a cada varredura diária do App, quanto de cada peça há em cada almoxarifado do "
                   "Fracttal, o mínimo cadastrado e o custo unitário que o Fracttal deu. É o histórico que o "
                   "Fracttal não mostra: dá para ver quando uma peça ficou abaixo do mínimo e, mais adiante, prever a "
                   "reposição. O dia sem varredura fica sem foto, sem inventar que nada mudou.",
    "ciclo_varredura": "Guarda cada varredura do almoxarifado que o App fez: quantos itens o Fracttal listou, "
                       "quantos foram lidos e se o Nexus aplicou o ciclo (só com 90% lidos). É por ele que se "
                       "sabe se o saldo de um dia é confiável.",
    "peca_lancada": "Guarda cada peça que o técnico lançou pelo App numa tarefa de OS, de qual almoxarifado e "
                    "quanto, e as que o Fracttal recusou (com o motivo em poucas palavras). Liga a peça à tarefa "
                    "fechada, para saber o que cada manutenção consumiu.",
    "contagem_inventario": "Guarda cada peça que o técnico contou no almoxarifado, pelo App, e as que ele não achou no "
                           "catálogo. Peça deixada em branco quer dizer que ninguém contou, e nunca vira zero. É a "
                           "entrada do inventário: o PCM compara com o saldo do Fracttal antes de gravar qualquer ajuste.",
    "evento_inventario": "Guarda cada acontecimento do inventário do almoxarifado, na ordem em que aconteceu: a contagem "
                         "que chegou do App, a aprovação do PCM, cada peça gravada no Fracttal (de quanto para quanto e o "
                         "número do movimento), os conflitos e erros, a peça tirada do lote, a recontagem pedida (da "
                         "contagem inteira ou só de algumas peças), o "
                         "número corrigido e a contagem trocada por outra mais nova. Nunca muda: é a auditoria de quem "
                         "mexeu no estoque, quando e por quê (o motivo vai cifrado).",
    "regua_minimo": "Guarda cada decisão do PCM sobre o mínimo e o máximo de uma peça num almoxarifado: a sugestão do "
                    "Nexus (20% do saldo e o dobro dele), o recomendado pela Grid e o acordado com o cliente. Só o "
                    "acordado vai ao Fracttal, onde dispara o alarme de estoque baixo; o recomendado fica aqui, com quem "
                    "decidiu e quando, para defender o mínimo diante do cliente. Vale a última decisão de cada peça.",
    "curadoria_inventario": "Guarda cada decisão do PCM sobre uma peça que o técnico contou e não estava no catálogo (ou "
                            "que era um genérico a identificar): cadastrar a peça nova no Fracttal, dizer que é uma peça "
                            "que já existe, confirmar a escolha do técnico ou descartar. Mostra o código criado e quem "
                            "decidiu; o motivo vai cifrado. Vale a última decisão de cada linha da contagem.",
    "decisao_tela_setor":"Guarda cada decisão de liberar ou fechar uma tela do menu do Nexus para um setor, tomada por "
                          "um administrador na tela Acessos. O que cada setor vê é a última decisão de cada tela; tela "
                          "nunca marcada fica fechada, e quem é administrador do Nexus vê tudo sem precisar de marca. "
                          "O Nexus "
                          "lê esta tabela a cada clique (com cópia de 1 minuto) para montar o menu e abrir ou fechar "
                          "cada tela. Não guarda nome nem e-mail.",
    "decisao_pt": "Guarda cada decisão (De acordo ou Não autorizo) tomada no Nexus sobre uma PT, equipamento por "
                  "equipamento, como o App decide: a PT de três equipamentos tem três decisões. Decide o Supervisor "
                  "de Campo, o gestor de contrato, alguém do COS (no plantão do fim de semana) ou um administrador, nunca quem pediu a PT. O App "
                  "de Campo lê esta tabela e aplica a decisão na PT do técnico. O motivo é gravado sem dado pessoal, "
                  "porque o técnico o lê.",
    "extintor": "Lista cada extintor das usinas (o cadastro da TST e os que o técnico acha na ronda), com onde ele "
                "fica, a classe, o peso, as duas validades (recarga e teste hidrostático) e a última conferência. "
                "Serve para saber o que está vencido, o que vence nos próximos 30 dias e o que ninguém confere há mais "
                "de 30 dias, por supervisor de campo e por gestor de contrato (a tela Extintores, em Segurança).",
    "apr": "Guarda cada APR de pré-execução que o técnico faz no App antes do serviço: a OS, o dia, as atividades "
           "críticas marcadas, se pedia PT e o número da PT feita. É o que mostra a atividade feita sem APR ou a APR "
           "que pedia PT e ficou sem.",
    "conferencia_extintor": "Guarda cada conferência de extintor feita na ronda mensal do App: a carga, os itens "
                            "com \"não\", as validades lidas na etiqueta e quem conferiu. Serve para acompanhar, mês a "
                            "mês, se a ronda de extintores está sendo feita e o que ela encontrou.",
    "geracao_usina_dia": "A energia que cada usina gerou em cada dia (kWh), com a irradiação e a chuva, tirada das "
                         "planilhas do coletor e posta uma linha por dia. É a base da análise de performance: comparar "
                         "com a meta, achar os dias ruins e calcular as perdas.",
    "geracao_inversor_dia": "A energia que cada inversor gerou em cada dia. Serve para achar o inversor que gera "
                            "menos que os vizinhos da mesma usina. São cerca de 700 mil linhas, por isso onde gravar "
                            "ainda é uma decisão.",
    "geracao_thopen": "É a planilha de geração das usinas da carteira Thopen como o coletor da API PV grava: uma aba "
                      "por usina, um dia por linha e um inversor por coluna. Alimenta as duas tabelas de geração do "
                      "Nexus (por usina e por inversor), onde a usina e o inversor ganham os IDs.",
    "geracao_demais": "É a planilha de geração das demais usinas (fora da carteira Thopen) como o coletor da API PV "
                      "grava: uma aba por usina, um dia por linha e um inversor por coluna. Alimenta as duas tabelas "
                      "de geração do Nexus, onde a usina e o inversor ganham os IDs.",
    "meta_mensal": "A meta de geração de cada usina em cada mês, com o PR e a irradiação esperados, e o histórico do "
                   "que foi gerado. Serve para dizer se a usina está acima ou abaixo do esperado no mês.",
    "falha_string": "É como as falhas de string eram catalogadas até 08/10/2026: um registro só para dois tipos de "
                    "linha. Os dados são os mesmos das duas tabelas que ficaram no lugar dele (o episódio e o "
                    "inversor por dia), gravados pela plataforma de performance.",
    "falha_string_episodio": "Guarda cada vez que uma string parou de gerar, de quando saiu até quando voltou, e "
                             "quanta energia se perdeu (kWh). Serve para priorizar o reparo e medir a perda por usina, "
                             "inversor e string.",
    "falha_string_inversor_dia": "Soma, por inversor e por dia, a energia perdida com strings fora. Serve para ver a "
                                 "perda do mês por usina e por inversor.",
    "falha_tracker": "Guarda cada vez que um tracker parou, de quando parou até quando voltou, quanto tempo ficou "
                     "parado e quanta energia se perdeu. Diz também em quantos dias a usina estava comunicando, para "
                     "separar a falha de verdade da falta de dado.",
    "falha_tracker_dia": "Conta, por usina e por dia, quantos trackers ficaram parados enquanto a usina comunicava. "
                         "É a tabela do diário de trackers do Dashboard Thopen.",
    "cobertura_falhas": "Diz, mês a mês, que usinas a plataforma de performance de fato monitorou e em quantos dias. "
                        "Serve para separar \"sem falha\" de \"sem monitoramento\": a usina sem linha aqui não está "
                        "sendo medida.",
    "os_string": "Guarda cada OS de recomposição de string do Fracttal, pela data do evento, com quantas strings ela "
                 "cita. É de onde o Dashboard Thopen tira as strings do mês; a OS sem quantidade fica vazia, nunca "
                 "zero.",
    "disponibilidade_dia": "Guarda a disponibilidade de cada usina em cada dia fechado do mês, pelas horas paradas "
                           "das OS do Fracttal (a mesma conta do Gerencial da plataforma). É a coluna Disp (%) e a "
                           "disponibilidade do mês do Dashboard Thopen, de 10/2026 em diante.",
    "parada_tracker": "Guarda cada parada de tracker que a plataforma de performance registrou, com a duração. Serve "
                      "para acompanhar a disponibilidade dos trackers de cada usina.",
    "perda_equipamento": "O gêmeo digital calcula, para cada dia, quanto cada equipamento deixou de gerar em cada "
                         "parcela da cascata de perdas. Serve para saber onde está a energia perdida em cada usina. "
                         "Parou em 07/12/2026: os dias seguintes ficam só no gêmeo.",
    "ticket": "Guarda os tickets de performance: cada problema aberto para acompanhamento, com o início, o tempo de "
              "indisponibilidade e a energia perdida. Serve para acompanhar o problema até fechar e medir o impacto "
              "de cada falha.",
    "chamado": "Guarda cada chamado de garantia aberto com o fabricante (a OS de acompanhamento de chamado do "
               "Fracttal): a usina, o equipamento, o fabricante e se está aberto, em verificação ou concluído. É de onde "
               "a Visão do responsável conta os chamados de cada usina, os mesmos do quadro Acompanhamento de chamados.",
    "chamado_aberto": "Guarda os chamados de garantia que estão abertos agora (a Inspeção ainda aberta ou a OS de "
                      "acompanhamento em processo): o ativo, a usina, o nº das duas OS e em que coluna do quadro do "
                      "Acompanhamento de chamados ele está. O App de Campo lê para mostrar na ronda que o tracker já tem "
                      "chamado aberto, e o técnico não abrir outro em cima.",
    "programacao": "A agenda semanal de manutenção que o PCM monta: que tarefa, em que usina, com qual equipe e em "
                   "que dia e hora. Serve para comparar o planejado com o que o campo fez e ver a carga de cada "
                   "equipe. O Nexus guarda as semanas desde a W21 de 2026, além das 4 que o arquivo do PCM guarda.",
    "programacao_original": "Guarda a agenda de cada semana como o PCM a publicou, antes de a semana começar: a "
                            "reprogramação feita durante a semana não a muda. Serve para comparar o plano original "
                            "com o que foi reprogramado, executado e acrescentado: o mesmo bloco tem o mesmo número "
                            "na agenda atualizada. Desde a W21 de 2026.",
    "fora_do_plano": "Guarda as tarefas finalizadas no Fracttal que não estavam na agenda da semana (as atividades "
                     "extras), no dia em que acabaram e com a duração real. Serve para medir quanto do trabalho da "
                     "semana veio fora do plano.",
    "pendente_programacao": "Guarda as tarefas que o motor do PCM não conseguiu pôr na agenda publicada da semana (o "
                            "backlog) e o porquê: sem folga nos dias da usina, sem capacidade, a MPA da noite, a usina "
                            "sem dia. Serve para ver o que ficou de fora e por quanto tempo a OS segue em andamento.",
    "atividade_usina_mes": "Guarda, para cada usina e cada mês, quantas rondas, tarefas executadas (por tipo), dias de "
                           "zeladoria, PT e chamados de garantia abertos e finalizados houve. As fontes desses números "
                           "guardam só 90 dias; esta tabela conta enquanto o mês ainda está nelas e depois mantém o mês "
                           "como ficou. Serve para o prontuário da usina mostrar o que foi feito num mês antigo.",
    "tarefa_os": "Guarda cada tarefa das OS abertas no Fracttal (em processo e em verificação) e a zeladoria feita nos "
                 "últimos 90 dias, lidas pelo próprio Nexus de hora em hora: a usina, o equipamento, o tipo, a data "
                 "programada e em que pé está. É de onde a Visão do responsável conta as OS abertas e atrasadas e a "
                 "zeladoria de cada usina.",
    "os_fama": "Guarda cada OS que um cliente abriu na FAMA (a plataforma do cliente) e atribuiu à Grid, desde 2023, "
               "lida pelo Nexus de 10 em 10 minutos: o projeto da FAMA, a usina do Nexus (quando a ligação foi decidida na "
               "seção Ligações entre bases), as datas de criação, prevista e de fim, o status, o tipo e a severidade. O "
               "título e a descrição só existem cifrados, e quem criou ou aprovou não é guardado. Serve para o PCM "
               "acompanhar as OS do cliente sem redigitar nada.",
    "uso_os_hora": "Guarda, de hora em hora, quantas vezes cada tela do OS Creator foi aberta, por quantas pessoas "
                   "diferentes, quanto demorou (a mediana e o p95), quantos erros deu, quantas vezes o Nexus respondeu "
                   "\"ocupado\" e quantos pedidos fez ao Fracttal, separando o clique da pessoa do que a tela pede "
                   "sozinha. Serve para saber quais telas pesam e a que horas, e para medir o antes e o depois de cada "
                   "mudança no OS Creator. Só contagens: nunca quem abriu nem o setor dela.",
    "fracttal_hora": "Guarda, hora a hora, quantos pedidos o Nexus fez ao Fracttal, quem pediu (a tela ou a tarefa de "
                     "fundo) e para quê, quantos o Fracttal recusou por excesso, quantos deram erro e quantos esperaram "
                     "a vez no porteiro do Nexus. Serve para achar quem mais gasta a cota do Fracttal (200 por minuto "
                     "para a empresa toda) e se cada mudança alivia essa conta. O total da hora, somando todos, fica na "
                     "tabela ao lado.",
    "fracttal_total_hora": "Guarda, hora a hora, o total de pedidos que o Nexus fez ao Fracttal (todas as telas e tarefas "
                           "juntas), quantos o Fracttal recusou por excesso, quantos esperaram a vez no porteiro do "
                           "Nexus (que segura o Nexus em 150 por minuto) e o maior número de pedidos num único minuto da "
                           "hora. O Fracttal aceita 200 por minuto para a empresa toda: o pico mostra os horários de "
                           "aperto de verdade e se cada mudança alivia a cota. O pico não se soma: o de uma hora não é a "
                           "soma dos de cada tela.",
}


# os textos dos fatos que cada área declara na pasta dela (a Segurança desde 05/11/2026)
from ..hseq import catalogo as _hseq  # noqa: E402

RESUMO.update(_hseq.RESUMO)
PARA_QUE.update(_hseq.PARA_QUE)
