"""O catálogo dos dados do Nexus: a matriz de barramento (método Kimball) como DADO, e não como desenho.

Levi, 05/10/2026: "prioridade 0 para a governança e controle de dados"; "precisamos construir e manter uma base sólida
para futuras análises correlacionadas". Cada processo que gera dado (um FATO: um fechamento, uma ronda, a geração de um
dia) se liga aos cadastros de referência (as DIMENSÕES: usina, pessoa, data...) por ID. Este arquivo é a fonte única:
a tela Base → Governança de dados, os testes e o CLAUDE.md da área leem daqui. Fonte nova entra AQUI primeiro (ver
`nexus/dados/CLAUDE.md`, "Como entra um dado novo"), e livro novo entra em `LIVROS` ANTES de existir no banco.

08/10/2026 (auditoria Kimball, passos 2 a 6): nenhum fato dizia o TIPO nem as MEDIDAS. Sem o tipo, ninguém sabe se
somar duas cargas conta em dobro (foto acumulada) ou não (transação); sem a soma de cada medida, a média da nota vira
soma e a irradiação de duas usinas vira "irradiação total". Todo fato ativo declara agora `tipo`, `chave`, `medidas`
(com a unidade e se soma), `fontes` e `janela_origem` (quanto a fonte guarda: o que sai da janela sai do fato enquanto
a carga for troca integral, o passo 0 adiado pelo Levi em 08/10).

Estados de cada ligação fato × dimensão:
  id      liga pelo ID do cadastro do Nexus (o certo)
  cod     código de um sistema (código da usina, plant_id, código do ativo, data, número da OS): liga pelo de-para
  hmac    a pessoa como código do e-mail (HMAC, NEXUS_PESSOA_HMAC): liga com a chave
  nome    texto livre: junção frágil
  largo   um equipamento por coluna (formato largo): precisa virar linhas
  prop    cadastro próprio, que só aquele livro usa
  nao     não tem

Estados de cada fato (`ESTADOS_FATO`):
  origem      só existe como a fonte grava (sem os IDs do Nexus)
  montado     o Nexus já monta o fato com os IDs (medido no `carregar_dados.py --ensaio`), mas a gravação espera
              decisão do Levi; `conformado_em` = o destino registrado em `LIVROS` (vazio se o destino é a decisão)
  conformado  o Nexus grava o fato com os IDs (`conformado_em` = onde)
  parte       virou FONTE de outro(s) fato(s) do catálogo (`parte_de`); a história fica, com a observação
  aposentado  a fonte não vale mais
  fora        fora do banco e sem montagem
"""
import re
from dataclasses import dataclass
from datetime import date

from . import almoxarifado, fato_chamado, fato_chamado_aberto, fato_inventario, fato_pt, fato_ronda, fato_tarefa_os, fato_uso_os, fatos, geracao
from . import almox_usinas, fato_atividade_mes, fato_os_fama, programacao, programacao_original
from ..zeladoria import tabelas as zeladoria_tabelas
from ..sso import tabelas as sso_tabelas

# o modelo (Fato, Livro, as dimensões e as regras) mora em modelo.py desde 05/11/2026; o catálogo o reexporta
from .modelo import (ESTADOS, ESTADOS_FATO, TIPOS_FATO, TIPO_ROTULO, SOMA, SUFIXOS_UNIDADE, Medida, medida_valida, _m, _fontes, DIMENSOES, DIM_IDS, Fato, _d, Livro)  # noqa: F401
# os fatos e livros que cada área declara na pasta dela (05/11/2026, Levi: "independente no setor dela")
from ..hseq import catalogo as hseq_catalogo  # noqa: E402


FATOS = (
    # ── Campo · App: o App grava de hora em hora (aos :25) ───────────────────────────────────────────────────────
    Fato("fechamento", "Fechamento de OS", "campo", "fechamentos_app_campo · Fechamentos",
         "1 linha = 1 tarefa fechada pelo App (o registro da nota do painel)",
         _d(data=("id", "data_id (Registrado em, dia de Brasília)"),
            usina=("id", "usina_id (de-para do Fracttal; código do ativo)"), equipe=("id", "equipe_id (Região)"),
            pessoa=("id", "pessoa_id (Técnico HMAC)"), equipamento=("id", "equipamento_id (Código do ativo)"),
            os=("cod", "os, id_os_fracttal")),
         tipo=fatos.TIPO_FECHAMENTO, chave=("fechamento_id",), medidas=_m(fatos.MEDIDAS_FECHAMENTO),
         fontes=("fechamentos_app_campo · Fechamentos",), janela_origem="90 dias (App)",
         estado="conformado", conformado_em="nexus_fatos · fato_fechamento",
         observacao="08/10: + equipamento_id e tarefa_chave (a mesma da programação); medidas com a unidade no nome. "
                    "Foto acumulada, não transação: a revisão (aprovada, devolvida, nota corrigida) muda a linha "
                    "depois (o passo 0 terá de ATUALIZAR pela chave, não só acrescentar)"),
    # o fato ÚNICO de ronda (08/10/2026, auditoria GR-1): antes, três livros com três grãos e domínios diferentes
    Fato("ronda", "Ronda", "campo", "rondas_app_campo · OS de ronda", fato_ronda.GRAO,
         _d(data=("id", "data_id (Início, dia de Brasília)"),
            usina=("id", "usina_id (de-para do Fracttal; código; checklist)"),
            equipe=("id", "equipe_id: papel registro (a Região do App); vazio na avulsa"),
            pessoa=("id", "pessoa_id; pessoa_hmac (hoje o App manda o NOME: liga só nome de 1 pessoa)"),
            equipamento=("id", "equipamento_id (o ativo-usina da OS)"),
            os=("cod", "os, id_os_fracttal (vazio sem OS)")),
         tipo=fato_ronda.TIPO, chave=fato_ronda.CHAVE, medidas=_m(fato_ronda.MEDIDAS),
         fontes=_fontes(fato_ronda.FONTES), janela_origem=fato_ronda.JANELA_ORIGEM,
         estado="conformado", conformado_em="nexus_fatos · fato_ronda",
         observacao="até 08/10 o catálogo dizia '1 linha = 1 OS de ronda': 124 de 867 linhas não têm OS. Une o App "
                    "(com e sem OS), o checklist da carga única e a avulsa válida; vala e sensor num domínio só "
                    "(dominios.py). O App guarda 90 dias: sem o passo 0, a ronda de 11/08 sai do fato em ~09/11"),
    # carga ÚNICA (Levi, 06/10/2026: "Atualize o banco de dados com essas rondas passadas sem OS, mas não será rotina")
    Fato("ronda_checklist", "Checklist da ronda sem OS", "campo", "nexus_rondas_checklist · fato_checklist_ronda",
         "1 linha = 1 ronda do App que ficou sem OS no Fracttal, com as respostas do checklist",
         _d(data=("id", "data_id"), usina=("id", "usina_id"), equipe=("id", "equipe_id"), pessoa=("id", "pessoa_id")),
         tipo="transacao", chave=("ronda_id",), estado="parte", parte_de=("ronda",),
         observacao="carga única de 06/10 (rondas de 11/08 a 06/10), do registro da ronda no App. Desde 08/10 é fonte "
                    "do fato_ronda (casa pelo Início): a resposta fica no fato mesmo depois que a ronda sai da janela "
                    "de 90 dias do App"),
    # o Nexus é a FONTE deste (Levi, 07/10/2026): ronda lançada à mão por quem a fez, entrando com o login do Fracttal
    Fato("ronda_avulsa", "Ronda avulsa", "campo", "nexus_rondas_avulsas · fato_ronda_avulsa",
         "1 linha = 1 lançamento no Nexus: ronda avulsa, nível validado pela foto (origem validacao_foto) ou a "
         "anulação de um deles (anula_id preenchido)",
         _d(data=("id", "data_id"), usina=("id", "usina_id"),
            equipe=("id", "equipe_id (a equipe da usina, não a da ronda)"),
            pessoa=("id", "pessoa_id; pessoa_hmac quando o cadastro não acha a pessoa")),
         tipo="transacao", chave=("id",), estado="parte", parte_de=("ronda",),
         observacao="sem fotos, GPS nem OS; conta na cobertura. Nome e comentário só cifrados (Cofre). Entra no "
                    "fato_ronda só a avulsa válida (fora: a anulada, a linha de anulação e a validação por foto). "
                    "Domínio do App desde 08/10, antes da 1ª gravação (decisão 3 do Levi): vala sem 'Suja', sensor "
                    "'Sujo'/'Limpo'/vazio (não verificado) e a anulação só com anula_id. No banco desde 08/10: as 63 "
                    "linhas da validação por foto (GET em 09/10)"),
    # o Nexus é a FONTE deste (Levi, 13/10/2026): a observação do Responsável O&M sobre a usina, escrita na janela da Meta
    # da Visão do responsável, "salvo em algum canto do Nexus para posteriormente poder juntar esse comentário para
    # relatórios"
    Fato("observacao_responsavel", "Observação do responsável", "campo", "nexus_observacoes · fato_observacao_responsavel",
         "1 linha = 1 observação escrita no Nexus por 1 Responsável O&M sobre 1 usina",
         _d(data=("id", "data_id (o dia de Brasília em que foi escrita; mes_id = o mês que a janela mostrava)"),
            usina=("id", "usina_id"), pessoa=("id", "pessoa_id; pessoa_hmac quando o cadastro não acha a pessoa")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_observacoes · fato_observacao_responsavel",),
         janela_origem="o Nexus é a fonte",
         observacao="o texto e o nome de quem escreveu só cifrados (Cofre, a chave do cadastro); do_responsavel = sim "
                    "quando quem escreveu é o Responsável O&M da usina, não quando cobria outro (férias). Só "
                    "responsável escreve (pelo login do Fracttal). O banco não apaga: nada se edita"),
    # o Nexus é a FONTE deste (Levi, 01/12/2026, na Minha equipe: "eu queria que a gente conseguisse incluir atividades
    # avulsas [...] o cara bota lá a equipe, a usina e um título só [...] a gente pode incluir como notas do supervisor"):
    # as anotações do responsável, com o dia e o turno. Registrado antes da 1ª gravação
    Fato("evento_anotacao_responsavel", "Anotação do responsável", "campo",
         "nexus_anotacoes_responsavel · fato_evento_anotacao",
         "1 linha = 1 evento (criou, editou, excluiu) sobre 1 anotação do responsável (anotacao_id)",
         _d(data=("id", "data_id (o dia de Brasília do evento); papel data_id_anotacao (o dia da anotação)"),
            usina=("id", "usina_id (escolhida na tela, só das usinas do responsável; usina_ligada_por)"),
            equipe=("id", "equipe_id (a equipe digitada, quando é o nome de UMA equipe do cadastro; equipe_ligada_por)"),
            pessoa=("id", "responsavel_pessoa_id (o dono da Minha equipe) e pessoa_id; pessoa_hmac de quem fez")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_anotacoes_responsavel · fato_evento_anotacao",),
         janela_origem="o Nexus é a fonte (só acrescenta: vale o último evento de cada anotação; excluiu a tira)",
         observacao="o título, a anotação, a equipe como foi digitada, a usina como estava e quem fez só cifrados em "
                    "dados_cifrados (Cofre, a chave do cadastro; o contexto é a linha: copiado para outra, não abre). "
                    "Em claro: os ids, o evento, o dia e o turno (manha, tarde, noite: os do Quadro do PCM). Grava quem "
                    "entrou com o login de pessoa; edita e exclui o autor ou o administrador"),
    # o Nexus é a FONTE destes dois (11/12/2026, a Verificação de OS, desde 22/12/2026 dentro da Aprovação: a página entregue ao Levi guardava
    # no navegador): a decisão da verificação de cada OS em revisão e as pendências com o cliente ou com um setor da Grid.
    # Registrados antes da 1ª gravação
    Fato("evento_verificacao_os", "Verificação de OS", "campo",
         "nexus_verificacao_os · fato_evento_verificacao",
         "1 linha = 1 decisão (decidiu, desfez) sobre a verificação de 1 OS do Fracttal (os_folio)",
         _d(data=("id", "data_id (o dia de Brasília da decisão)"),
            usina=("id", "usina_id (pelo de-para do Fracttal: usina_ligada_por = fracttal c1)"),
            pessoa=("id", "pessoa_id; pessoa_hmac de quem decidiu")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_verificacao_os · fato_evento_verificacao",),
         janela_origem="o Nexus é a fonte (só acrescenta: vale o último evento de cada OS; desfez a tira)",
         observacao="situacao = aprovada, devolvida ou cliente (aguardando o cliente), com a nota (0-100) e a classe "
                    "(A, B, C) da hora; o comentário e o nome de quem decidiu só cifrados em dados_cifrados (Cofre, a "
                    "chave do cadastro; o contexto é a linha). Decide o PCM, a Supervisão de Campo, o Responsável UFV ou "
                    "o administrador. NÃO é a aprovação do Fracttal (essa é o Concluir do OS Creator)"),
    Fato("evento_pendencia_os", "Pendência de OS", "campo",
         "nexus_verificacao_os · fato_evento_pendencia",
         "1 linha = 1 evento (criou, editou, status, excluiu) sobre 1 pendência (pendencia_id) de uma OS",
         _d(data=("id", "data_id (o dia de Brasília do evento); papel data_id_previsao (a previsão de atendimento)"),
            usina=("id", "usina_id (a usina da OS; usina_ligada_por)"),
            pessoa=("id", "pessoa_id; pessoa_hmac de quem fez")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_verificacao_os · fato_evento_pendencia",),
         janela_origem="o Nexus é a fonte (só acrescenta: cada evento leva a pendência inteira; excluiu a tira)",
         observacao="em claro: a OS, o tipo, o destino (Cliente ou o setor da Grid), o status e a prioridade; a "
                    "descrição, o material, a quantidade, o contato, a observação, o cliente, a usina e o cluster como "
                    "estavam e quem fez só cifrados em dados_cifrados"),
    # o Nexus é a FONTE deste (Levi, 18/10/2026: "Próximas peças: o mapa das usinas e as ocorrências com plano de ação.
    # siga!"): a ocorrência de uma usina, o plano de ação e o andamento, escritos na tela Campo · App > Ocorrências.
    # Registrado antes da 1ª gravação
    Fato("evento_ocorrencia", "Ocorrência com plano de ação", "campo", "nexus_ocorrencias · fato_evento_ocorrencia",
         "1 linha = 1 evento (criou, dados, acao, andamento) sobre 1 ocorrência de 1 usina",
         _d(data=("id", "data_id (o dia de Brasília do evento); papéis data_id_inicio, data_id_fim e data_id_prazo"),
            usina=("id", "usina_id (escolhida na tela, da lista do cadastro; usina_ligada_por)"),
            equipamento=("id", "equipamento_id (o código do ativo, quando está na dimensão; equipamento_ligado_por)"),
            pessoa=("id", "pessoa_id de quem fez (e o pessoa_hmac) e responsavel_pessoa_id, o responsável da ação"),
            os=("cod", "os (os números das OS do Fracttal, separados por vírgula)")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_ocorrencias · fato_evento_ocorrencia",),
         janela_origem="o Nexus é a fonte",
         observacao="ocorrencia_id junta os eventos de uma ocorrência: criou e dados levam a ocorrência inteira como "
                    "ficou (vale a última), acao leva uma ação do plano inteira (acao_id; vale a última de cada) e "
                    "andamento é uma linha do histórico. Domínios: criticidade baixa, media, alta, muito_alta; status "
                    "em_andamento, pausado, finalizado; situacao (da ação) a_fazer, em_andamento, concluida. O título, "
                    "a descrição, o chamado, o texto da ação, o andamento e quem só cifrados (Cofre, a chave do "
                    "cadastro). Só acrescenta: nada se edita nem se apaga"),
    # o Nexus é a FONTE deste (Levi, 24/10/2026: "em início quero uma sub aba chamada 'Sugestões'"): a sugestão que
    # qualquer pessoa manda pelo Início > Sugestões; o administrador lê a lista. Registrado antes da 1ª gravação
    Fato("sugestao", "Sugestão para o Nexus", "base", "nexus_sugestoes · fato_sugestao",
         "1 linha = 1 sugestão mandada por 1 pessoa no Início > Sugestões",
         _d(data=("id", "data_id (o dia de Brasília em que foi mandada)"),
            pessoa=("id", "pessoa_id de quem mandou (e o pessoa_hmac, o código do e-mail)")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_sugestoes · fato_sugestao",),
         janela_origem="o Nexus é a fonte",
         observacao="area = o id da torre do Nexus que a pessoa escolheu entre as que vê (cos, pcm, performance...), "
                    "vazio = nenhuma em especial. O título, a descrição, o nome e o e-mail de quem mandou e os nomes "
                    "dos anexos só cifrados (Cofre, a chave do cadastro). Os anexos ficam no disco do servidor "
                    "(pasta de dados do Nexus, sugestoes/<id>/), não no banco. Só acrescenta: nada se edita nem se "
                    "apaga"),
    # 03/11/2026 (Levi: "construa o que você sugere"; os setores conversando): quem assumiu, concluiu ou reabriu cada
    # insight do motor de regras (Comando → Insights). Registrado antes da 1ª gravação
    Fato("evento_insight", "Insight assumido ou concluído", "base", "nexus_insights · fato_evento_insight",
         "1 linha = 1 evento (assumiu, concluiu, reabriu) de 1 pessoa sobre 1 insight do motor de regras",
         _d(data=("id", "data_id (o dia de Brasília do evento)"),
            pessoa=("id", "pessoa_id de quem fez (e o pessoa_hmac)")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_insights · fato_evento_insight",),
         janela_origem="o Nexus é a fonte",
         observacao="insight_id = a regra e o objeto (N01:16702, R07:<usina_id>); regra e torre (a dona) em claro; "
                    "o dono vale o último assumiu/concluiu/reabriu. Avisar uma área e o retorno dela são pedidos com "
                    "prazo (pedido_area, nexus_pedidos, desde 03/11/2026; este livro nunca os gravou). O nome de quem "
                    "fez e a nota só cifrados (Cofre). Só acrescenta: nada se edita nem se apaga"),
    # 08/11/2026 (Mapa de equipe): onde o técnico está no expediente e o rastro entre usinas. Registrados antes da 1ª
    # gravação (regra 10). Nada pessoal em claro: a coordenada só cifrada (Cofre), o decisor e quem abriu só por HMAC
    Fato("ponto_equipe", "Ponto de posição da equipe", "campo", "nexus_equipe_pontos_AAAA_MM_DD · fato_ponto_equipe",
         "1 linha = 1 ponto de posição de 1 técnico num instante (celular do Nexus Field), dentro do expediente",
         _d(data=("id", "data_id (o dia de Brasília do ponto)"), pessoa=("id", "pessoa_id do técnico")),
         tipo="sem_medida", chave=("ponto_id",), fontes=("nexus_equipe_pontos_AAAA_MM_DD · fato_ponto_equipe",),
         janela_origem="7 dias (o livro do dia some pela T.I.)",
         observacao="a coordenada só existe cifrada (Cofre, contexto equipe/ponto/<ponto_id>), na coluna cifra; nada em "
                    "claro. Um livro por dia (nexus_equipe_pontos_AAAA_MM_DD): a T.I. apaga o livro do dia com mais de "
                    "7 dias (LGPD). O expediente é das 6h às 22h na hora do técnico (o fuso do lote que o celular "
                    "manda); o data_id é o dia de Brasília"),
    Fato("deslocamento_equipe", "Deslocamento da equipe entre usinas", "campo",
         "nexus_equipe_deslocamentos_AAAA_MM · fato_deslocamento_equipe",
         "1 linha = 1 deslocamento fechado de 1 técnico, da usina de saída à de chegada",
         _d(data=("id", "data_id (o dia de Brasília da saída)"), pessoa=("id", "pessoa_id do técnico"),
            usina=("id", "usina_id_saida e usina_id_chegada")),
         tipo="transacao", chave=("deslocamento_id",),
         medidas=_m([("duracao_min", "min", "aditiva"), ("distancia_km", "km", "aditiva")]),
         fontes=("nexus_equipe_deslocamentos_AAAA_MM · fato_deslocamento_equipe",),
         janela_origem="6 meses (o livro do mês some pela T.I.; a carta da guarda de 6 meses espera o jurídico)",
         observacao="sem coordenada: só as usinas, as horas, o tempo e a distância entre elas. Um livro por mês "
                    "(nexus_equipe_deslocamentos_AAAA_MM), guardado por 6 meses desde a versão 6 do termo (17/12/2026; "
                    "era 1 ano)"),
    Fato("evento_aparelho", "Aparelho da equipe habilitado ou revogado", "campo",
         "nexus_equipe_aparelhos · fato_evento_aparelho",
         "1 linha = 1 evento (emitida, revogada) da chave de 1 aparelho de 1 técnico para o Mapa de equipe",
         _d(data=("id", "data_id (o dia de Brasília do evento)"), pessoa=("id", "pessoa_id do técnico")),
         tipo="sem_medida", chave=("evento_id",), fontes=("nexus_equipe_aparelhos · fato_evento_aparelho",),
         janela_origem="o Nexus é a fonte",
         observacao="evento = emitida ou revogada; da chave só o hash (chave_hash), nunca a chave. Só acrescenta: nada "
                    "se edita nem se apaga"),
    Fato("decisao_piloto", "Decisão do piloto do Mapa de equipe", "campo", "nexus_equipe_piloto · fato_decisao_piloto",
         "1 linha = 1 decisão de pôr 1 técnico no piloto do Mapa de equipe ou de tirá-lo",
         _d(data=("id", "data_id (o dia de Brasília da decisão)"), pessoa=("id", "pessoa_id do técnico")),
         tipo="sem_medida", chave=("decisao_id",), fontes=("nexus_equipe_piloto · fato_decisao_piloto",),
         janela_origem="o Nexus é a fonte",
         observacao="no_piloto = 1 (entrou) ou 0 (saiu); vale a última decisão de cada pessoa. Quem decidiu só por "
                    "HMAC (decidida_por_hmac). teste = 1 (desde 09/11/2026): pessoa de teste posta pelo administrador, "
                    "que não é técnica de campo e fica fora da conta dos técnicos; as decisões de antes valem 0. Só "
                    "acrescenta: nada se edita nem se apaga"),
    Fato("acesso_mapa", "Acesso ao Mapa de equipe", "campo", "nexus_equipe_acessos · fato_acesso_mapa",
         "1 linha = 1 vez que 1 pessoa abriu o mapa, a rota ou o percurso de 1 técnico",
         _d(data=("id", "data_id (o dia de Brasília do acesso)"),
            pessoa=("id", "pessoa_id de quem abriu (e o pessoa_hmac); alvo_pessoa_id é o técnico visto"),
            usina=("id", "usina_id: a usina de destino da rota aberta (vazio no abriu_mapa)")),
         tipo="sem_medida", chave=("acesso_id",), fontes=("nexus_equipe_acessos · fato_acesso_mapa",),
         janela_origem="o Nexus é a fonte",
         observacao="trilha da LGPD: quem abriu o mapa, a rota ou o percurso (acao = abriu_mapa, abriu_rota ou "
                    "abriu_percurso; abriu_resumo desde 17/12/2026, o resumo dos deslocamentos do PCM e da "
                    "Performance) e de quem; no percurso (10/11/2026), periodo_de e periodo_ate dizem o período visto "
                    "(instantes UTC; vazios nas outras ações e nas linhas de antes da coluna). Guarda de 6 meses desde "
                    "a versão 6 do termo (17/12/2026; a carta à T.I. espera o jurídico). Só acrescenta: nada se edita "
                    "nem se apaga"),
    Fato("ciencia_termo", "Ciência do termo do Nexus Field", "campo", "nexus_equipe_ciencias · fato_ciencia_termo",
         "1 linha = 1 ciência de 1 versão do termo de LGPD do Nexus Field, de 1 técnico, em 1 aparelho",
         _d(data=("id", "data_id (o dia de Brasília da ciência)"), pessoa=("id", "pessoa_id do técnico")),
         tipo="sem_medida", chave=("ciencia_id",), fontes=("nexus_equipe_ciencias · fato_ciencia_termo",),
         janela_origem="o Nexus é a fonte",
         observacao="desde 17/12/2026 (a versão 6 do termo; o jurídico pediu a ciência guardada também no Nexus): a "
                    "casca 1.3.0 manda em cada lote a versão (termo) e o instante da ciência (ciencia_em, UTC); uma "
                    "linha quando o par muda, por pessoa e aparelho (o id é o hash dos quatro: o mesmo par repetido não "
                    "vira linha nova). instante = quando chegou ao Nexus. Só acrescenta: nada se edita nem se apaga"),
    # 14/12/2026 (a aba Início > Usinas; Levi: "ainda não tá aparecendo as senhas [...] é importante a gente ter isso"):
    # quem pediu para ver cada senha do livro de acessos das usinas. Registrado antes da 1ª gravação
    Fato("senha_vista", "Senha de usina mostrada", "base", "nexus_senhas_vistas · fato_senha_vista",
         "1 linha = 1 senha do livro de acessos mostrada a 1 pessoa na aba Início > Usinas",
         _d(data=("id", "data_id (o dia de Brasília em que a senha foi mostrada)"),
            pessoa=("id", "pessoa_hmac de quem viu (o código do e-mail); vazio na senha de administrador"),
            usina=("id", "usina_id da ficha em que a senha foi pedida (vazio no acesso sem usina ligada)"),
            cliente=("id", "cliente_id da aba da planilha de onde o acesso veio (vazio na aba sem cliente)")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_senhas_vistas · fato_senha_vista",),
         janela_origem="o Nexus é a fonte",
         observacao="a trilha de quem viu senha: a linha vai a um jornal cifrado no disco do servidor antes de a "
                    "senha aparecer e de lá ao banco, em lote. pacote_id = o código da aba da planilha no "
                    "nexus_acessos_usina. O nome e o e-mail de quem viu e o nome do acesso só cifrados (Cofre, a chave "
                    "do cadastro). Só acrescenta: nada se edita nem se apaga"),
    # 03/11/2026 (Fase 2 dos setores conversando): a conversa presa ao objeto (insight, OS, usina) com @menção de pessoa
    # e de área. Registrado antes da 1ª gravação
    Fato("mensagem_conversa", "Mensagem de conversa com menção", "base", "nexus_conversas · fato_mensagem",
         "1 linha = 1 mensagem (ou 1 marcação de lido) de 1 pessoa na conversa de 1 objeto (insight, OS ou usina)",
         _d(data=("id", "data_id (o dia de Brasília da mensagem)"),
            pessoa=("id", "pessoa_id de quem escreveu (e o pessoa_hmac)")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_conversas · fato_mensagem",),
         janela_origem="o Nexus é a fonte",
         observacao="objeto_tipo (insight, os, usina, kpi) e objeto_id (o id do insight, o número da OS, o usina_id; "
                    "no kpi, desde 14/12/2026, usina_id-AAAAMM: o indicador da usina no mês, a gaveta dos contratos) em "
                    "claro; evento mensagem ou leu (a pessoa marcou como lidas as menções daquele objeto; escrever "
                    "também conta como ler); mencoes_pessoas = os códigos do e-mail (pessoa_hmac) mencionados e "
                    "mencoes_areas = as torres mencionadas, separados por vírgula. O nome de quem escreveu e o texto "
                    "só cifrados (Cofre). Só acrescenta: nada se edita nem se apaga"),
    # 19/11/2026 (Levi: "crie, na parte de usina 360, um campo onde as pessoas consigam colocar limitações de potência dos
    # inversores. E aí vai ser usado também para o cálculo dos expurgos"): o cadastro do time em Performance › Limitações
    # de potência, que substitui a aba "Inv. com lim. de potência" da planilha de tickets. Registrado antes da 1ª gravação
    Fato("versao_limitacao", "Versão de uma limitação de potência de inversores", "performance",
         "nexus_limitacao_inversor · fato_versao_limitacao",
         "1 linha = 1 versão de um registro de limitação de potência de inversores de 1 usina (registrou, alterou, "
         "encerrou ou excluiu); vale a última versão de cada limitacao_id",
         _d(data=("id", "data_id (o dia de Brasília em que a versão foi registrada); data_id_inicio e data_id_fim, o "
                        "período da limitação"),
            usina=("id", "usina_id (escolhida na tela, do cadastro)"),
            equipamento=("cod", "inversores: os códigos dos inversores do Fracttal separados por ponto e vírgula (* = "
                                "todos os da usina)"),
            pessoa=("id", "pessoa_hmac de quem registrou (o código do e-mail do login)")),
         tipo="sem_medida", chave=("versao_id",), fontes=("nexus_limitacao_inversor · fato_versao_limitacao",),
         janela_origem="o Nexus é a fonte (só acrescenta: vale a última versão de cada limitação)",
         observacao="potencia_nominal_kw = a potência nominal de cada inversor limitado (vazio = não informada: não entra "
                    "no expurgo); limite_pct = o percentual da nominal que fica liberado; inversores_qtd = quantos "
                    "inversores (com *, os da usina no Fracttal no dia do registro); responsabilidade_grid = sim, nao ou "
                    "parcial (decide o expurgo); clipagem = problemas, sem ou conforme. A causa, os comentários e o "
                    "nome de quem registrou só cifrados (Cofre). Nada se edita nem se apaga"),
    Fato("versao_subtarefas", "Versão das subtarefas padrão de uma atividade da Performance", "performance",
         "nexus_subtarefas_performance · fato_versao_subtarefas",
         "1 linha = 1 versão salva da lista de subtarefas de 1 atividade da Performance no OS Creator (salvou) ou a volta "
         "dela ao plano do Fracttal (voltou_ao_fracttal)",
         _d(data=("id", "data_id (o dia de Brasília em que a versão foi salva)"),
            pessoa=("id", "pessoa_hmac de quem salvou (o código do e-mail do login do Fracttal)")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_subtarefas_performance · fato_versao_subtarefas",),
         janela_origem="o Nexus é a fonte (só acrescenta: a versão em vigor é a última de cada atividade)",
         observacao="atividade = a frase do plano da Performance (inspecao geral do inversor, recomposicao de string, "
                    "verificacao de tracker parado, coleta de dados de geracao): dimensão degenerada; subtarefas_json = "
                    "a lista em ordem, cada uma com o texto (desc), o tipo (texto, simnao, verif, num ou lista), se exige "
                    "anexo e a subtarefa do plano de onde veio (origem); n_subtarefas = o tamanho dela; tipo_tarefa = o "
                    "tipo de tarefa da OS (Corretiva, Preventiva...; vazio = o do plano). O nome de quem salvou só "
                    "cifrado (Cofre). Nada se edita nem se apaga"),
    # 02/12/2026 (Levi: "na parte de performance ETM, quero conseguir ter o controle das usinas que vão receber esses
    # dados de estação"): a lista das usinas que recebem irradiação de satélite no BD, em Performance › ETMs › Satélite.
    # Registrado antes da 1ª gravação (regra 10); a 1ª gravação leva a lista inicial de 02/12 (origem semente)
    Fato("decisao_satelite", "Decisão de usina com satélite no lugar da ETM", "performance",
         "nexus_etm_satelite · fato_decisao_satelite",
         "1 linha = 1 decisão de pôr, mudar ou tirar 1 usina (pela aba do BD) da lista que recebe irradiação de satélite; "
         "vale a última de cada (bd, aba)",
         _d(data=("id", "data_id (o dia de Brasília da decisão); desde = o primeiro dia que a usina recebe"),
            usina=("id", "usina_id (escolhida na tela, do cadastro; a lista inicial com os IDs do cadastro de 02/12)"),
            pessoa=("id", "decidida_por_hmac (o código do e-mail do login; vazio na lista inicial e na senha de "
                          "administrador)")),
         tipo="sem_medida", chave=("decidida_em", "bd", "aba"), fontes=("nexus_etm_satelite · fato_decisao_satelite",),
         janela_origem="o Nexus é a fonte (só acrescenta: vale a última decisão de cada aba)",
         observacao="bd = bd_performance ou bd_thopen; aba = o nome da aba da usina no BD (a chave do coletor); modo = "
                    "colunas (as colunas Satélite GHI SARAH-3 e Satélite GHI INPE e o IPOA DEF por PR) ou ipoa (o "
                    "satélite escolhido no IPOA vazio, em amarelo); ativo = sim ou nao; kwp = a potência real do "
                    "cadastro × 1000 no dia da decisão (o PR que escolhe entre o SARAH-3 e o INPE); origem = tela ou "
                    "semente. Tirar não apaga nada do BD. Quem grava o BD é o coletor, pela aba usinas_satelite"),
    # 04/11/2026 (Levi: "notificações para OSs abertas por mim ... e tem que ter um botão de marcar como lida!"): os avisos
    # das OS de cada pessoa no sino. Registrado antes da 1ª gravação
    Fato("evento_aviso", "Aviso de OS gerado ou lido", "base", "nexus_avisos · fato_evento_aviso",
         "1 linha = 1 evento de 1 aviso: gerou_os (a solicitação aprovada no OS Creator virou OS) ou leu (1 pessoa "
         "marcou o aviso como lido)",
         _d(data=("id", "data_id (o dia de Brasília do evento)"),
            pessoa=("id", "pessoa_hmac de quem leu ou aprovou (o código do e-mail)")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_avisos · fato_evento_aviso",),
         janela_origem="o Nexus é a fonte",
         observacao="aviso_id em claro: E:<id da OS>:<data de fim AAAAMMDDHHMM> (a OS executada, lida da lista central "
                    "de OS e nunca gravada aqui: só o leu dela), S:<código da solicitação>, A:<id da OS> (a OS criada "
                    "para a pessoa, 08/11/2026) ou L:<id de quem criou, ou um código curto do nome>:<minuto da criação> "
                    "(o lote de OS criadas para a pessoa) ou C:<id da OS> (a OS da solicitação da pessoa que foi cancelada, "
                    "11/11/2026; como o S: lido das solicitações do Fracttal pelo REST, nunca gravado aqui: só o leu) "
                    "ou F:<item_id da tarefa>:<desde AAAAMMDDHHMM> (a tarefa fora da programação com um motivo que cita "
                    "o setor da pessoa, 16/11/2026, lida do nexus_pcm_motivos: só o leu) ou P:<item_id da tarefa>:<desde "
                    "AAAAMMDDHHMM> (a OS que a pessoa criou, pausada pelo técnico no App ou pelo PCM, 22/11/2026, lida do "
                    "nexus_pcm_motivos: só o leu); "
                    "tipo execucao, solicitacao, atribuida, cancelada, fora ou pausada; os_id e folio da OS; destino_hmac = o código do NOME de quem pediu a solicitação (o "
                    "Fracttal só traz o nome; prefixo nome:, separado do código do e-mail). Os nomes (quem pediu, quem "
                    "aprovou) só cifrados (Cofre). Só acrescenta: nada se edita nem se apaga"),
    # 12/11/2026 (Levi: "os setores consigam conversar entre si sem ter que especificamente criar um OS"): as demandas
    # entre setores, com o tema e o prazo de cada setor (docs/superpowers/specs/2026-11-12-demandas-entre-setores-design.md).
    # Registradas antes da 1ª gravação. A lista de temas de cada setor é a dim_tema do mesmo livro
    Fato("demanda", "Demanda entre setores", "base", "nexus_demandas · fato_demanda",
         "1 linha = 1 demanda aberta por 1 pessoa para 1 pessoa de 1 setor, sobre 1 tema do setor",
         _d(data=("id", "data_id_criacao (o dia de Brasília em que foi aberta)"),
            pessoa=("cod", "de_hmac e para_hmac (o código do e-mail de quem pediu e de quem recebe); de_pessoa_id quando o "
                           "cadastro liga")),
         tipo="sem_medida", chave=("demanda_id",), fontes=("nexus_demandas · fato_demanda",),
         janela_origem="o Nexus é a fonte",
         observacao="de_setor_id e para_setor_id ligam à nexus_setores · dim_setor; tema_id à dim_tema do mesmo livro "
                    "(vale a última versão); prazo_dias_uteis = o do tema na hora em que foi aberta; os = o número da OS "
                    "vinculada (dimensão degenerada), só uma OS do retrato das usinas da demanda. As usinas vão na "
                    "fato_demanda_usina. O título, a descrição, os nomes e os anexos só cifrados (Cofre, a chave do "
                    "cadastro); no tema Desligamento programado (05/12/2026), a data e a hora desejadas também "
                    "(desligamento.desejado); os anexos no disco do servidor (demandas/<id>/). A situação de agora é o último passo "
                    "(fato_evento_demanda). Só acrescenta: nada se edita nem se apaga"),
    Fato("demanda_usina", "Usina de uma demanda", "base", "nexus_demandas · fato_demanda_usina",
         "1 linha = 1 usina citada em 1 demanda",
         _d(usina=("id", "usina_id")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_demandas · fato_demanda_usina",),
         janela_origem="o Nexus é a fonte",
         observacao="id = <demanda_id>-<usina_id>; demanda_id liga à fato_demanda. Só acrescenta"),
    Fato("evento_demanda", "Passo de uma demanda", "base", "nexus_demandas · fato_evento_demanda",
         "1 linha = 1 passo (em análise, pediu informação, informou, respondeu, devolveu, concluiu) de 1 pessoa em 1 "
         "demanda",
         _d(data=("id", "data_id (o dia de Brasília do passo)"),
            pessoa=("id", "pessoa_id de quem fez quando o cadastro liga (e o pessoa_hmac)")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_demandas · fato_evento_demanda",),
         janela_origem="o Nexus é a fonte",
         observacao="evento em claro; vale o último para a situação (Nova sem passo). O prazo é calculado, não gravado: "
                    "a abertura ou a última devolução + os dias úteis do tema + os dias úteis parados entre "
                    "pediu_informacao e informou. A conclusão sozinha (3 dias úteis depois do respondeu) é só da leitura. "
                    "O texto (a resposta, a pergunta, a justificativa) e o nome só cifrados (Cofre). os = o número da "
                    "OS atrelada naquela mensagem (dimensão degenerada; coluna no fim desde 13/11/2026, vazia nos passos "
                    "de antes e no passo sem OS), só uma OS do retrato das usinas da demanda. No respondeu do tema "
                    "Desligamento programado (05/12/2026), a data e a hora confirmadas e o protocolo da concessionária "
                    "vão no cifrado (confirmado, protocolo). Só acrescenta"),
    # 03/11/2026 (Fase 3 dos setores conversando): o pedido a uma área, com o prazo que quem pede escolhe, e o retorno
    # dela; o tempo de resposta de cada área sai daqui. Registrado antes da 1ª gravação
    Fato("pedido_area", "Pedido a uma área, com prazo", "base", "nexus_pedidos · fato_pedido_area",
         "1 linha = 1 evento (pediu, respondeu) de 1 pessoa sobre o pedido feito a 1 área sobre 1 objeto (insight, OS "
         "ou usina)",
         _d(data=("id", "data_id (o dia de Brasília do evento)"),
            pessoa=("id", "pessoa_id de quem fez (e o pessoa_hmac)")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_pedidos · fato_pedido_area",),
         janela_origem="o Nexus é a fonte",
         observacao="pedido_id = 1 pedido a 1 área (quem pede a três áreas grava três); objeto_tipo (insight, os, "
                    "usina) e objeto_id, torre (a área pedida), prazo (o dia que quem pediu escolheu, AAAA-MM-DD) e "
                    "status_retorno (recebido, andamento, resolvido) em claro; vale o último retorno; o tempo até a 1ª "
                    "resposta é o do 1º respondeu e o até resolver, o do 1º resolvido. No prazo = resolvido até o fim "
                    "do dia do prazo (Brasília). O nome de quem fez, a mensagem e o retorno só cifrados (Cofre). Só "
                    "acrescenta: nada se edita nem se apaga"),
    # 11/11/2026 (Levi: "Gostaria de conseguir responder as sugestões"): a resposta de um administrador a uma sugestão.
    # Registrado antes da 1ª resposta
    Fato("resposta_sugestao", "Resposta à sugestão", "base", "nexus_sugestoes · fato_resposta_sugestao",
         "1 linha = 1 resposta de 1 administrador a 1 sugestão",
         _d(data=("id", "data_id (o dia de Brasília da resposta)"),
            pessoa=("id", "pessoa_id de quem respondeu (e o pessoa_hmac); vazio quando foi pela senha de administrador")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_sugestoes · fato_resposta_sugestao",),
         janela_origem="o Nexus é a fonte",
         observacao="sugestao_id liga à fato_sugestao; a sugestão pode ter várias respostas, na ordem da gravação. O "
                    "texto e o nome de quem respondeu só cifrados (Cofre). Só acrescenta: nada se edita nem se apaga"),
    # 28/10/2026 (Levi: "No sugestões recebidas deve ter a opção de mudar o status da solicitação: Iniciada, Em
    # verificação e Conclusão"): o status de cada sugestão, por evento. Registrado antes da 1ª mudança
    Fato("status_sugestao", "Status da sugestão", "base", "nexus_sugestoes · fato_status_sugestao",
         "1 linha = 1 mudança de status de 1 sugestão, feita por 1 administrador",
         _d(data=("id", "data_id (o dia de Brasília da mudança)"),
            pessoa=("id", "pessoa_id de quem mudou (e o pessoa_hmac); vazio quando foi pela senha de administrador")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_sugestoes · fato_status_sugestao",),
         janela_origem="o Nexus é a fonte",
         observacao="sugestao_id liga à fato_sugestao; status = iniciada, em verificacao (verificacao) ou concluida; "
                    "vale a última de cada sugestão, na ordem da gravação; sem linha, a sugestão é Nova. O nome de quem "
                    "mudou só cifrado (Cofre). Só acrescenta: nada se edita nem se apaga"),
    # A área destes dois fatos é "comando" desde 12/11/2026: a torre Contratos e clientes saiu do menu e as Contestações
    # foram para o Comando (o `area` é o id da torre dona, e é o que agrupa o fato no organograma da Governança).
    # Comando → Contestações (Levi, 13/10/2026: "contestação ligada ao Nexus"; "ficaria na API do PG"). O
    # Dashboard Thopen (5080) é a FONTE: grava 1 linha por contestação × setor, a mesma divisão das mensagens do Teams.
    # Registrado antes da 1ª gravação. O que é do cliente vai só cifrado com a chave PÚBLICA (o 5080 não abre nada)
    # o acompanhamento de cada contestação (Levi, 15/10/2026: "um botão 'Pegar para mim' (...) onde o responsável poderá
    # inserir atualizações sobre a demanda com data e hora salva"). O Nexus é a FONTE; registrado antes da 1ª gravação
    Fato("tratamento_contestacao", "Acompanhamento da contestação", "comando",
         "nexus_contestacoes_tratamento · fato_tratamento_contestacao",
         "1 linha = 1 evento (atualização escrita, resolvida, reaberta; e o responsável que pegou, até 15/11/2026) "
         "sobre 1 contestação × 1 setor",
         _d(data=("id", "data_id (o dia de Brasília do evento)"),
            pessoa=("cod", "pessoa_hmac (o código do e-mail de quem escreveu, resolveu ou reabriu)")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_contestacoes_tratamento · fato_tratamento_contestacao",),
         janela_origem="o Nexus é a fonte",
         observacao="contestacao_linha_id liga à linha do thopen_contestacoes (o id dela, 1 contestação × 1 setor); "
                    "evento = atualizacao, resolvida ou reaberta (16/11/2026: o setor inteiro responde, sem dono; a "
                    "situação é a do último resolvida/reaberta) e responsavel (o 'Pegar para mim', só até 15/11/2026). "
                    "Quem (nome e e-mail) e o texto só cifrados (Cofre, a chave do cadastro); o evento em claro (o aviso "
                    "do topo lê). Só acrescenta: nada se edita nem se apaga"),
    # as edições dos contratos (18/11/2026, Levi: "Eu quero que essas informações sejam editáveis [...] Só gestores de
    # contrato ou administradores podem editar, e tudo com histórico"). O Nexus é a FONTE; registrado antes da 1ª gravação
    Fato("edicao_contrato", "Edição do contrato", "comando", "nexus_contratos_edicoes · fato_edicao_contrato",
         "1 linha = 1 mudança (incluir, alterar ou retirar) de 1 item de 1 contrato: os dados do contrato, um contrato "
         "lido do PDF, uma regra, uma obrigação, um serviço adicional ou as metas",
         _d(data=("id", "data_id (o dia de Brasília da mudança)"),
            pessoa=("cod", "pessoa_hmac (o código do e-mail de quem mudou)")),
         tipo="sem_medida", chave=("edicao_id",), fontes=("nexus_contratos_edicoes · fato_edicao_contrato",),
         janela_origem="o Nexus é a fonte",
         observacao="contrato_chave = o id do cliente (c + sha1 do nome normalizado); item_tipo e item_id dizem o que "
                    "mudou (o id fixo da carga inicial, ou o novo do item incluído); evento = inclusao, alteracao ou "
                    "retirada. O que era, o que ficou, o motivo, a prova (o texto colado e a lista dos anexos) e quem "
                    "(nome e e-mail) só cifrados (Cofre, a chave do cadastro); os arquivos da prova no disco do servidor "
                    "(contratos_edicoes/<edicao_id>/). O estado de agora = a carga inicial (a planilha de 16/11 e as fichas "
                    "dos PDFs de 18/11, na pasta de dados) + as mudanças na ordem. Só acrescenta: nada se apaga"),
    # a passagem de turno do COS (R12 do Fillipe: "a passagem é registrada no sistema; sem registro, ela não aconteceu").
    # Nada disso existia na Ronda COS (26/10/2026). O Nexus é a FONTE; registrado antes da 1ª gravação
    Fato("passagem_turno", "Passagem de turno do COS", "cos", "nexus_cos_turno · fato_passagem_turno",
         "1 linha = 1 evento (passagem escrita por quem sai, ou assumiu, de quem entra) sobre 1 troca de turno",
         _d(data=("id", "data_id (o dia de Brasília do evento); papel data_id_troca (o dia da troca)"),
            pessoa=("cod", "pessoa_hmac (o código do e-mail de quem passou ou assumiu)")),
         tipo="transacao", chave=("id",),
         medidas=_m((("abertas_qtd", "qtd", "nao"), ("criticas_qtd", "qtd", "nao"))),
         fontes=("nexus_cos_turno · fato_passagem_turno",),
         janela_origem="o Nexus é a fonte",
         observacao="troca_em é a hora da troca (06:00 ou 18:00 de Brasília, os turnos da Ronda COS) e turno_que_sai o "
                    "turno que termina nela (dia ou noite). As medidas só na passagem: o que estava aberto no Andamento "
                    "da Ronda COS na hora, somado entre os clientes (vazio se algum não foi lido); são fotos, não somam "
                    "entre passagens. Quem e o texto só cifrados (Cofre, a chave do cadastro). Só acrescenta: nada se "
                    "edita nem se apaga"),
    # o acompanhamento dos ativos com sinal da Confiabilidade (Levi, 18/10/2026: "os membros de engenharia ou
    # administradores pegar aqueles ativos com sinal para acompanhar ou alguém da engenharia poder encaminhar para a
    # pessoa ver!"). O Nexus é a FONTE; registrado antes da 1ª gravação
    Fato("acompanhamento_ativo", "Acompanhamento dos ativos da Engenharia", "engenharia",
         "nexus_engenharia_acompanhamento · fato_acompanhamento_ativo",
         "1 linha = 1 evento (pegou, encaminhou, dados, comentario, encerrou, comentario_editado, "
         "comentario_apagado, gerou_os) sobre 1 acompanhamento de 1 ativo",
         _d(data=("id", "data_id (o dia de Brasília do evento); papéis data_id_inicio_analise e data_id_fim_analise"),
            usina=("id", "usina_id (a ligação da Confiabilidade com o cadastro; usina_ligada_por)"),
            equipamento=("id", "equipamento_id (o código do ativo)"),
            pessoa=("cod", "pessoa_hmac (quem fez) e responsavel_hmac (quem acompanha)")),
         tipo="transacao", chave=("id",),
         medidas=_m((("falhas_30d_qtd", "qtd", "semi"), ("falhas_7d_qtd", "qtd", "semi"))),
         fontes=("nexus_engenharia_acompanhamento · fato_acompanhamento_ativo",),
         janela_origem="o Nexus é a fonte",
         observacao="acompanhamento_id junta os eventos de um acompanhamento; quem acompanha é o do último pegou ou "
                    "encaminhou; encerrou leva o fim e o diagnóstico (diagnostico_id aponta a aba dim_diagnostico do "
                    "mesmo livro). As medidas são a foto do sinal na entrada, só no evento que começa (somam entre "
                    "acompanhamentos, não no tempo de um ativo). os_id e os_folio (no fim, desde 29/10/2026) são a "
                    "OS de análise do Fracttal que o pegou ou o encaminhou do ativo livre criou (ou o gerou_os, no "
                    "acompanhamento de antes, desde 30/10/2026). alvo_id (no fim, desde 30/10/2026) é o comentário que "
                    "o comentario_editado ou o comentario_apagado aponta. Quem, o nome de quem acompanha, o texto e a "
                    "linha que foi para a nota da OS só cifrados (Cofre, a chave do cadastro). Só acrescenta: editar e "
                    "apagar um comentário são eventos novos"),
    Fato("acompanhamento_os", "A OS acompanhada pela Engenharia", "engenharia",
         "nexus_engenharia_os · fato_acompanhamento_os",
         "1 linha = 1 evento (status, prioridade, comentario, comentario_editado, comentario_apagado ou "
         "comentario_na_nota) da Engenharia sobre 1 OS do Fracttal",
         _d(data=("id", "data_id (o dia de Brasília do evento)"),
            usina=("id", "usina_id (a ligação do Quadro da equipe com o cadastro; usina_ligada_por)"),
            equipamento=("id", "equipamento_id (o código do ativo da OS)"),
            pessoa=("cod", "pessoa_hmac (quem fez)")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_engenharia_os · fato_acompanhamento_os",),
         janela_origem="o Nexus é a fonte",
         observacao="os_id é o id da OS no Fracttal e os_folio o nº; status_id e prioridade_id apontam as abas "
                    "dim_status_os e dim_prioridade_os do mesmo livro (as listas fixas do pedido de 24/10/2026); o "
                    "estado de agora é o do último evento de cada tipo. nota_fracttal diz se o comentário foi para a "
                    "nota da OS (\"sim\") ou por que não foi; o comentario_na_nota (desde 06/11/2026) diz que um que tinha "
                    "ficado só no Nexus foi levado depois. alvo_id (no fim, desde 30/10/2026) é o comentário que o "
                    "comentario_editado, o comentario_apagado ou o comentario_na_nota aponta. Quem, o texto e a linha "
                    "da nota só cifrados "
                    "(Cofre, a chave do cadastro). Só acrescenta: editar e apagar um comentário são eventos novos"),
    # 11/11/2026 (Levi: "a pessoa digita a OS e ela é incluída na cadeia das OSs, a pessoa pode renomear como ficará a
    # nomenclatura dessa OS na cadeia"): o Raio X da OS. Registrado antes da 1ª gravação
    Fato("os_na_cadeia", "OS incluída na cadeia do Raio X da OS", "engenharia", "nexus_cadeia_os · fato_os_na_cadeia",
         "1 linha = 1 evento (incluiu, renomeou ou tirou) de 1 OS incluída à mão na cadeia de 1 OS",
         _d(data=("id", "data_id (o dia de Brasília do evento)"),
            pessoa=("cod", "pessoa_hmac (quem fez)")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_cadeia_os · fato_os_na_cadeia",),
         janela_origem="o Nexus é a fonte",
         observacao="os_id e os_folio são a OS da página (o id do Fracttal e o nº); incluida_id e incluida_folio, a OS "
                    "incluída (conferida no Fracttal ao incluir). alvo_id é a inclusão que o renomeou ou o tirou aponta; "
                    "o estado de agora sai dos eventos, na ordem da gravação, e a incluída aparece só na cadeia da OS em "
                    "que entrou. O nome dado na cadeia e quem fez só cifrados (Cofre). Só acrescenta: nada se edita nem "
                    "se apaga"),
    Fato("marcacao_etm", "O que a Engenharia marca nas OS de ETM", "engenharia",
         "nexus_engenharia_etm · fato_marcacao_etm",
         "1 linha = 1 marcação (diagnostico, status_pos, etiqueta, acompanhamento ou finalizado) sobre 1 OS de ETM do "
         "Fracttal: da Engenharia até 24/11/2026, da Performance até 03/12/2026 (desde então o estado e o diagnóstico "
         "são do caso da usina, nexus_etm_casos)",
         _d(data=("id", "data_id (o dia de Brasília da marcação)"),
            usina=("id", "usina_id (a ligação da OS com o cadastro; usina_ligada_por)"),
            equipamento=("id", "equipamento_id (o código da ETM)"),
            pessoa=("cod", "pessoa_hmac (quem marcou)")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_engenharia_etm · fato_marcacao_etm",),
         janela_origem="o Nexus é a fonte; o histórico do app de ETM entra uma vez, com origem app_etm",
         observacao="os_id é o id da OS no Fracttal e os_folio o nº; valor_id aponta dim_diagnostico_etm, "
                    "dim_status_pos_etm ou dim_etiqueta_etm do mesmo livro (as listas do app de ETM) e 0 limpa; "
                    "ligado liga ou desliga a etiqueta, o acompanhamento e o finalizado. O estado de agora é o do último "
                    "evento de cada tipo. origem diz de onde veio (nexus, app_etm ou conferencia: o finalizado que a "
                    "conferência automática pelos dados diários do PG grava desde 25/11/2026, sem pessoa_hmac) e "
                    "origem_id a chave de lá. Desde 03/12/2026 a tela não marca mais: ficam o histórico do app e, só "
                    "onde NEXUS_ETM_CONFERENCIA_POR_OS=1, a conferência por OS; a virada dos casos e a linha do tempo do "
                    "caso o leem. Quem só "
                    "cifrado (Cofre, a chave do cadastro). Só acrescenta: nada se edita nem se apaga"),
    # o comentário avulso na ETM da usina, sem OS (Levi, 26/11/2026: "Não precisa ser OS alguma, mas é bom ter esse
    # comentário avulso [...] Para a gente ter um acompanhamento")
    Fato("comentario_etm_usina", "O comentário avulso da Performance na ETM de uma usina", "performance",
         "nexus_performance_etm · fato_comentario_etm_usina",
         "1 linha = 1 comentário avulso (sem OS) da Performance na ETM de 1 usina, na antiga gaveta da usina da tela "
         "Performance › ETMs (26/11 a 03/12/2026; desde os casos o comentário novo vai ao caso, nexus_etm_casos)",
         _d(data=("id", "data_id (o dia de Brasília do comentário)"),
            usina=("id", "usina_id (pelas OS de ETM da usina; usina_ligada_por) e usina_chave (sha1 do nome da usina "
                         "na tela ETMs)"),
            pessoa=("cod", "pessoa_hmac (quem comentou)")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_performance_etm · fato_comentario_etm_usina",),
         janela_origem="o Nexus é a fonte",
         observacao="usina_chave é o sha1 do nome com que a tela ETMs mostra a usina (o do Fracttal), sem caixa nem "
                    "espaço repetido: é por ela que a gaveta acha os comentários; usina_id vazio quando as OS de ETM da "
                    "usina não ligam ao cadastro. Quem e o texto só cifrados (Cofre, a chave do cadastro). Só acrescenta: "
                    "nada se edita nem se apaga"),
    # o caso de ETM de cada usina na Performance (Levi, 03/12/2026: um caso por usina, para sempre, com ciclos)
    Fato("caso_etm_evento", "Cada evento do caso de ETM de uma usina", "performance",
         "nexus_etm_casos · fato_caso_etm_evento",
         "1 linha = 1 evento do caso de ETM de 1 usina (sugerido, apontado, confirmado, movido, resolvido...), na linha "
         "do tempo da tela Performance › ETMs",
         _d(data=("id", "data_id (o dia de Brasília do evento) e data_id_conclusao (a última conclusão do caso que a "
                        "virada pôs em Resolvido: segunda data com papel próprio)"),
            usina=("id", "usina_id (do cadastro; usina_ligada_por diz por onde ligou) e caso_id (um por usina)"),
            equipamento=("id", "equipamento_id (a ETM do evento, pelo código do Fracttal)"),
            pessoa=("cod", "pessoa_hmac (quem fez; vazio no robô)")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_etm_casos · fato_caso_etm_evento",),
         janela_origem="o Nexus é a fonte",
         observacao="ciclo 1, 2, 3...: o caso volta e ganha ciclo novo. evento, regra, origem, modo e estado_de/"
                    "estado_para vêm das listas fechadas de dominios.py. valor_pct é o número do sinal (razão ou PR em "
                    "%) e dias_qtd os dias seguidos. diagnostico_id aponta a dim_diagnostico_caso_etm do mesmo livro "
                    "(os ids 1 a 4 são os da dim_diagnostico_etm do nexus_engenharia_etm). Os passos do Fracttal (OS "
                    "aberta, conferência) não são gravados: são lidos da cópia do Fracttal. Quem e o texto (o "
                    "comentário, o problema escrito) só cifrados (Cofre, a chave do cadastro). onde_ipoa, onde_ghi, "
                    "onde_temperatura e onde_chuva (07/12/2026, no fim da linha): onde está o problema, indicadores 1/0 "
                    "só no evento problema_onde (vazios nos outros; os quatro em 0 = limpou), os canais de "
                    "dominios.CANAIS_ETM; o último problema_onde do ciclo vale, e os Furos de coleta dão o furo do "
                    "mesmo canal como explicado na janela do ciclo. O problema_onde leva os canais também no "
                    "dados_cifrados: a instância antiga que regrava o livro com o cabeçalho de antes derruba as quatro "
                    "colunas, e a leitura as devolve por ele. Só acrescenta: nada se edita nem se apaga"),
    # a diferença com a aba antiga confirmada como certa no Nexus (30/11/2026, Levi, no "Conferir no Nexus" de Base ›
    # Metas e equipamentos: "tem que ter um check [...] aparece já o cardzinho ali só para eu salvar")
    Fato("diferenca_confirmada", "A diferença com a aba antiga confirmada como certa no Nexus", "base",
         "nexus_conferencia_cadastro · fato_diferenca_confirmada",
         "1 linha = 1 confirmação de que as diferenças de 1 usina num tema do \"Conferir no Nexus\" (as mesmas, pela "
         "diferenca_chave) estão certas no Nexus",
         _d(data=("id", "data_id (o dia de Brasília da confirmação)"),
            usina=("id", "usina_id (a usina do Registro mestre)"),
            pessoa=("cod", "pessoa_hmac (quem confirmou)")),
         tipo="sem_medida", chave=("id",), fontes=("nexus_conferencia_cadastro · fato_diferenca_confirmada",),
         janela_origem="o Nexus é a fonte",
         observacao="tema é o código do tema na tela (chave, Nome no Fracttal, Nome de exibição, kwp_aba...); "
                    "diferenca_chave é o sha1 da usina, do tema e dos textos da diferença: mudou um dos lados, a chave "
                    "muda e a usina volta à tabela. Sem texto livre nem nome. Só acrescenta: nada se edita nem se apaga"),
    # o FMEA e a causa raiz dos ativos da Confiabilidade (Levi, 29/10/2026: "Tem que ter emitir FEMEA emitir causa raiz
    # do pcm.gridco.com.br use como referência e implemente"). O Nexus é a FONTE; registrado antes da 1ª gravação
    Fato("relatorio_falha", "FMEA e causa raiz da Engenharia", "engenharia",
         "nexus_engenharia_relatorios · fato_relatorio_falha",
         "1 linha = 1 emissão (uma revisão) de 1 relatório de análise de falha, FMEA ou causa raiz, de 1 ativo",
         _d(data=("id", "data_id (o dia de Brasília da emissão)"),
            usina=("id", "usina_id (a ligação da Confiabilidade com o cadastro; usina_ligada_por)"),
            equipamento=("id", "equipamento_id (o código do ativo)"),
            pessoa=("cod", "pessoa_hmac (quem emitiu)")),
         tipo="transacao", chave=("id",),
         medidas=_m((("falhas_30d_qtd", "qtd", "semi"), ("ocorrencia_nivel", "nivel", "nao"),
                     ("severidade_nivel", "nivel", "nao"), ("deteccao_nivel", "nivel", "nao"),
                     ("rpn_pts", "pts", "nao"))),
         fontes=("nexus_engenharia_relatorios · fato_relatorio_falha",),
         janela_origem="o Nexus é a fonte",
         observacao="numero é FMEA-AAAA-NNNN ou RCA-AAAA-NNNN (tipo fmea ou rca) e revisao a revisão dele (0 = R00): "
                    "vale a maior de cada número, e cada linha traz a folha inteira. acompanhamento_id liga ao "
                    "acompanhamento aberto do ativo na emissão (nexus_engenharia_acompanhamento). padrao_biblioteca é "
                    "o padrão de modo de falha que a biblioteca reconheceu nas OS (nexus/engenharia/"
                    "biblioteca_falhas.py) e tipo_falha a lista fechada (eletrica, mecanica, comunicacao, ambiental, "
                    "operacao). As notas do RPN (1 a 10) e o rpn_pts (1 a 1000) só no FMEA; a ocorrência é medida "
                    "pelas falhas de 30 dias. O texto da análise, a equipe, os responsáveis, quem emitiu e a foto do "
                    "ativo e das OS só cifrados (Cofre, a chave do cadastro). Só acrescenta: nada se edita nem se "
                    "apaga"),
    Fato("contestacao_cliente", "Contestação do cliente", "comando", "thopen_contestacoes · contestacoes",
         "1 linha = 1 contestação de 1 cliente sobre 1 dia (ou intervalo) de 1 usina × 1 setor (Performance, COS "
         "ou Zeladoria)",
         _d(data=("cod", "data_id_recebida; data_id_contestada_ini e _fim (papéis)"),
            usina=("id", "usina_id (o de-para do 5080; vazio quando a usina tem dois ids, como Primavera); usina em "
                         "nome")),
         tipo="sem_medida", chave=("id",), fontes=("thopen_contestacoes · contestacoes",),
         janela_origem="o 5080 é a fonte (tudo desde a 1ª contestação)",
         observacao="contestacao_id junta as linhas de uma contestação que foi aos dois setores. Nome, contato, "
                    "mensagem e o que o cliente via só em dados_cifrados (X25519 + AES-GCM; abre com "
                    "NEXUS_CONTESTACAO_CHAVE_PRIVADA, no Nexus). avisado_teams = sim/não/sem canal: o Teams do setor "
                    "recebeu, recusou ou o setor não tem fluxo (o COS, desde 19/10/2026: a contestação chega pelo "
                    "Nexus). "
                    "O livro é trocado inteiro a cada contestação, relido antes e conferido depois"),
    Fato("pt", "Permissão de trabalho", "hseq", "pt_app_campo · PT", fato_pt.GRAO,
         _d(data=("id", "data_id_criacao, data_id_decisao (papéis)"), usina=("id", "usina_id"),
            equipe=("id", "equipe_id: papel registro (Região)"),
            pessoa=("id", "solicitante_pessoa_id, decisor_pessoa_id (+ os HMAC)"),
            equipamento=("id", "equipamento_id (Código do ativo)"), os=("cod", "os, pt")),
         tipo=fato_pt.TIPO, chave=fato_pt.CHAVE, medidas=_m(fato_pt.MEDIDAS), fontes=_fontes(fato_pt.FONTES),
         janela_origem=fato_pt.JANELA_ORIGEM, estado="conformado", conformado_em="nexus_fatos · fato_pt",
         observacao="até 08/10: '1 linha = 1 PT', mas eram 233 linhas para 227 números (o App decide por linha). PTs "
                    "= SUM(primeira_linha_da_pt). O decisor liga 0%: as 6 contas Admin estão fora do cadastro "
                    "(decisão 4). Sem o passo 0, a PT de 28/09 sai do fato em ~27/12. Desde a v315 do App (30/10/2026), "
                    "a coluna 'Itens NÃO' no fim do livro (os títulos dos itens respondidos NÃO, separados por '; ', "
                    "sem texto livre): fica fora do fato, lida crua pelo card de assinar a PT"),
    # o Nexus é a FONTE deste: a decisão da PT assinada no Nexus com o login do Fracttal do OS Creator (05/10/2026);
    # quem aplica no campo é o App (nexus/campo/decisao_pt.py). Decisão 4 do Levi (11/10/2026): POR LINHA, como o App
    # decide (a PT × ativo do pt_app_campo), na aba fato_decisao_pt (era "decisoes", nunca gravada) com o codigo_ativo
    Fato("decisao_pt", "Decisão de PT no Nexus", "hseq", "nexus_pt_decisoes · fato_decisao_pt",
         "1 linha = 1 decisão (De acordo ou Não autorizo) sobre 1 linha da PT (PT × ativo, como o App decide), tomada "
         "no Nexus",
         _d(data=("id", "data_id"), usina=("id", "usina_id"), pessoa=("hmac", "decidida_por_hmac"),
            equipamento=("cod", "codigo_ativo (o Código do ativo da linha no pt_app_campo; vazio na PT sem ativo, "
                                "como a da APR do dia)"),
            os=("cod", "os, pt")),
         tipo="sem_medida", chave=("decidida_em", "pt", "codigo_ativo"),
         fontes=("nexus_pt_decisoes · fato_decisao_pt",), janela_origem="o Nexus é a fonte",
         observacao="decisão 4 do Levi (11/10/2026): o contrato com o App, que lê este livro, é a PT pelo número e a "
                    "linha pelo codigo_ativo (as colunas de 05/10, o codigo_ativo e a assinatura no fim: o App v257 só aplica a "
                    "linha assinada, HMAC da NEXUS_PESSOA_HMAC, decisao_pt.assinatura); o motivo vai mascarado, "
                    "porque o técnico lê; quem decidiu só em HMAC. Até 11/10 gravava só o número e pegava a 1ª linha "
                    "(GR-4: numa PT de 3 ativos não dizia a qual valia). O primeiro que decide a linha vale (o App "
                    "aplica só a 1ª de cada linha). Quem pediu a PT não a decide (decidida_por_hmac nunca é o "
                    "solicitante_hmac da linha no fato pt; o App descarta essa decisão). O App (v257) não confere "
                    "quem pode decidir: a trava é do Nexus, antes de gravar"),
    # a ronda de extintores do App (v247, 08/10/2026), que substituiu o Forms da TST; registrados antes de o App
    # publicar o livro (09/10/2026, a tela Extintores do HSEQ). O extintor é cadastro próprio do App, fora do Fracttal
    # (a planilha da TST + os achados pelo técnico); o `Ativo` é o código do Fracttal de ONDE ele fica. Dois grãos, dois
    # fatos, e um livro para cada um: o App sobe uma aba por livro (sync-xlsx com replace troca o livro inteiro)
    Fato("extintor", "Extintor (situação)", "hseq", "extintores_app_campo · Extintores",
         "1 linha = 1 extintor do cadastro, com a última conferência e as duas validades",
         _d(data=("cod", "Última conferência (dia de Brasília); papel 2: Não reconhecido em"),
            usina=("nome", "Usina (nome do Fracttal; de reserva, o código do Ativo e o Código da usina)"),
            pessoa=("hmac", "Conferido por; papel 2: Não reconhecido por"),
            equipamento=("cod", "Ativo: o código do Fracttal de onde o extintor fica (ele mesmo é cadastro próprio)")),
         tipo="snapshot_acumulado", chave=("Código",),
         medidas=_m((("itens_nao_qtd", "qtd", "aditiva"), ("fotos_qtd", "qtd", "aditiva"))),
         fontes=("extintores_app_campo · Extintores",), janela_origem="o cadastro inteiro, com a última conferência",
         observacao="a linha muda a cada conferência e nunca fecha. Atrasado, perto de vencer e sem atualização são "
                    "conta do Nexus no dia (nexus/hseq/extintores.py, a mesma regra da TST que o App usa); o Status do "
                    "livro é o do App na hora da publicação. A observação do técnico não vai (só 'Tem informação "
                    "adicional', sim/não). Carga única em 09/10/2026 pelo Nexus, do cadastro do App (773, "
                    "ferramentas/carregar_extintores_cadastro.py), até o App publicar (v257, que a substitui). Não "
                    "reconhecido em/por (14/10/2026, duas colunas no fim): a equipe não achou o extintor na usina; "
                    "conferência depois da marca a desfaz, e o Nexus o tira de todas as contas e o lista à parte para "
                    "a TST conferir o cadastro"),
    # a APR de pré-execução feita no App (24/10/2026, a TST: "preciso de uma visibilidade de atividades realizadas sem
    # APR e sem PT"): o App publica desde a v298 do servidor; registrado antes da 1ª gravação, com as colunas combinadas
    Fato("apr", "APR de pré-execução (App)", "hseq", "apr_app_campo · APR",
         "1 linha = 1 APR de pré-execução feita no App (a do dia: 1 por técnico, OS e dia, com as versões do Novo risco "
         "juntas; a da tarefa e a da ronda, 1 cada)",
         _d(data=("cod", "Dia (de Brasília)"), usina=("nome", "Usina (o nome dos outros livros do App)"),
            pessoa=("hmac", "Técnico (HMAC)"), equipamento=("cod", "Código do ativo (vazio na do dia)"),
            os=("cod", "OS")),
         tipo="sem_medida", chave=("APR",),
         fontes=("apr_app_campo · APR",),
         janela_origem="90 dias pelo Dia (App), desde 09/10/2026 (v251; antes, a APR só existe no Fracttal)",
         observacao="colunas APR, Tipo (do dia, tarefa, ronda), OS, Dia, Criada em (UTC), Usina, Técnico (HMAC), Tarefa, "
                    "Código do ativo, Versões, Atividades críticas (os títulos da PT separados por \"; \"), Precisa de PT "
                    "(sim, não ou vazio = ainda não medido) e PT (o Número do livro PT). Sem nome nem e-mail. A tela "
                    "APR e PT (aba Sem APR ou PT, nexus/hseq/apr.py) cruza com o livro PT e o fato_fechamento. Até o "
                    "App publicar, o livro não existe"),
    Fato("conferencia_extintor", "Conferência de extintor", "hseq", "extintores_conferencias_app_campo · Conferências",
         "1 linha = 1 extintor conferido num mês (reenviar no mesmo mês regrava a linha)",
         _d(data=("cod", "Dia (de Brasília)"), usina=("nome", "Usina (nome do Fracttal; Código da usina)"),
            pessoa=("hmac", "Conferido por"),
            equipamento=("prop", "Código do extintor (cadastro próprio do App, fora do Fracttal)")),
         tipo="snapshot_periodico", chave=("Código", "Mês"),
         medidas=_m((("itens_nao_qtd", "qtd", "aditiva"), ("fotos_qtd", "qtd", "aditiva"))),
         fontes=("extintores_conferencias_app_campo · Conferências",),
         janela_origem="todas as conferências feitas pelo App",
         observacao="o histórico das conferências pelo App (as do Forms da TST, antes dele, ficaram na planilha da "
                    "TST). Mesma regra da observação: só sim/não. Até o App publicar, o livro não existe"),
    # os fatos que o Nexus grava pela Segurança · HSEQ, declarados na pasta dela (nexus/hseq/catalogo.py)
    *hseq_catalogo.FATOS,
    # o que o App de Campo mandou do e-mail semanal (contrato fechado com a sessão do App em 24/10/2026): registrado
    # antes de o App publicar, com as colunas combinadas
    Fato("envio_email_seguranca", "Envio do e-mail semanal da Segurança (App)", "hseq", "email_app_campo · Envios",
         "1 linha = 1 e-mail da semana para 1 destinatário, regravada a cada tentativa",
         _d(pessoa=("hmac", "Destinatário (HMAC): o mesmo código do nexus_hseq_email")),
         tipo="sem_medida", chave=("Semana", "Destinatário (HMAC)"),
         fontes=("email_app_campo · Envios",),
         janela_origem="todas as semanas que o App tentou mandar",
         observacao="colunas Semana, Destinatário (HMAC), Papel, Enviado em (UTC), Via (graph ou smtp), Tentativas, Erro "
                    "(só o código e o texto curto, sem e-mail nem nome) e Situação (enviado, pendente, vencido ou sem "
                    "e-mail); o que não saiu até a segunda seguinte vira vencido. Até o App publicar, o livro não "
                    "existe (e nada sai enquanto o tenant barrar o Microsoft Graph do App)"),
    # os e-mails automáticos do App (24/11/2026, Levi: "Gostaria de poder controlar esses e-mails automáticos [...] que
    # estivesse no Nexus"; contrato com a sessão do App, v380): cada envio que o App publica e a regra que o Nexus escreve.
    # Os dois livros do App são PRÓPRIOS (a troca integral do App apagaria uma aba nova no email_app_campo). Tela: Base ›
    # E-mails automáticos (nexus/campo/emails_app.py, emails_controle.py)
    Fato("envio_email_app", "Envio de e-mail automático do App", "base",
         "email_todos_envios_app_campo · Todos os envios",
         "1 linha = 1 destinatário de 1 envio (o ID é <quando>|<8 hex>|<n>: o que vem antes do último | é o envio)",
         _d(data=("cod", "Quando (ISO, UTC)"),
            pessoa=("hmac", "Destinatário (HMAC): o _pessoa_hmac do App, o mesmo código do cadastro; a caixa do COS "
                            "também vem como código")),
         tipo="sem_medida", chave=("ID",), fontes=("email_todos_envios_app_campo · Todos os envios",),
         janela_origem="30 dias (App), o mais novo primeiro",
         observacao="quem publica é o App (v380), de hora em hora aos :25, troca integral; livro vazio não sobe (nasce no "
                    "1º envio depois da v380). Colunas: ID, Tipo, Referência, Destinatário (HMAC), Papel (a cópia como "
                    "\"cópia\"), Quando, Via, Situação (enviado, falhou, desligado ou teste), Tentativas (vazia) e Erro. "
                    "Nenhum e-mail na Referência nem no Erro (vira \"(e-mail)\"). O semanal da Segurança segue também "
                    "no email_app_campo · Envios (o fato envio_email_seguranca)"),
    Fato("regra_email_app", "Regra dos e-mails automáticos do App", "base", "nexus_email_controle · fato_email_regra",
         "1 linha = 1 mudança da regra de 1 tipo de e-mail (o estado inteiro do tipo depois dela); vale, por tipo, a "
         "válida de alterado_em mais recente, no empate a de baixo",
         _d(data=("cod", "alterado_em (ISO, UTC, com segundos)"), pessoa=("hmac", "alterado_por (quem mudou)")),
         tipo="sem_medida", chave=("tipo", "alterado_em"), fontes=("nexus_email_controle · fato_email_regra",),
         janela_origem="o Nexus é a fonte (só acrescenta: o histórico de quem mudou o quê são as próprias linhas)",
         observacao="escrita em Base › E-mails automáticos, só por administrador (nexus/campo/emails_controle.py); o App "
                    "relê a cada 5 min e, sem nenhuma linha válida, segue o App Setting. Os destinatários só cifrados "
                    "(AES-256-GCM, chave HKDF sem sal da NEXUS_PESSOA_HMAC, info nexus:email:controle/v1, dado associado "
                    "nexus/email-controle/<tipo>); a linha assinada (HMAC da mesma chave, rótulo nexus:email:controle). "
                    "O motivo vai em claro e a tela recusa e-mail e nome nele"),
    # os e-mails que o PRÓPRIO Nexus manda (25/11/2026, nexus/emails/; Levi: "a informação do app de campo tem que
    # chegar para o Nexus e o Nexus passa essa informação para os e-mails")
    Fato("envio_email_nexus", "Envio de e-mail do Nexus", "base", "nexus_email_envios · fato_envio_email",
         "1 linha = 1 destinatário de 1 envio (o ID é <quando>|<8 hex>|<n>: o que vem antes do último | é o envio)",
         _d(data=("cod", "Quando (ISO, UTC)"),
            pessoa=("hmac", "Destinatário (HMAC): o mesmo código do App e do cadastro (codigo_da_pessoa)")),
         tipo="sem_medida", chave=("ID",), fontes=("nexus_email_envios · fato_envio_email",),
         janela_origem="35 dias, do diário da máquina que envia (o servidor)",
         observacao="quem publica é a fila dos e-mails do Nexus (nexus/emails/registro.py), a cada 5 min quando muda, "
                    "troca integral; o mesmo desenho do Todos os envios do App (ID, Tipo, Referência, Destinatário "
                    "(HMAC), Papel, Cópia, Quando, Via, Situação enviado | teste | desligado | falhou, Tentativas, Erro "
                    "sem e-mail), para a tela de E-mails automáticos ler os dois do mesmo jeito. Nenhum e-mail no livro"),
    Fato("regra_email_nexus", "Regra dos e-mails do Nexus", "base", "nexus_email_regras · fato_email_regra",
         "1 linha = 1 mudança da regra de 1 tipo de e-mail do Nexus (o estado inteiro do tipo depois dela); vale, por "
         "tipo, a válida de alterado_em mais recente",
         _d(data=("cod", "alterado_em (ISO, UTC, com segundos)"), pessoa=("hmac", "alterado_por (quem mudou)")),
         tipo="sem_medida", chave=("tipo", "alterado_em"), fontes=("nexus_email_regras · fato_email_regra",),
         janela_origem="o Nexus é a fonte (só acrescenta)",
         observacao="o mesmo formato, a mesma cifra e a mesma assinatura do regra_email_app (emails_controle.NEXUS), "
                    "num livro à parte porque o App descarta linha de tipo que ele não conhece; os tipos são os nx_..."),
    Fato("modelo_email_nexus", "E-mail criado na tela", "base", "nexus_email_modelos · fato_email_modelo",
         "1 linha = 1 versão de 1 e-mail criado em Base › E-mails automáticos › Novo e-mail; vale a mais nova de "
         "cada modelo_id (excluido = sim tira)",
         _d(data=("cod", "alterado_em (ISO, UTC, com segundos)"), pessoa=("hmac", "alterado_por (quem mudou)")),
         tipo="sem_medida", chave=("modelo_id", "alterado_em"), fontes=("nexus_email_modelos · fato_email_modelo",),
         janela_origem="o Nexus é a fonte (só acrescenta)",
         observacao="o modelo inteiro (nome, assunto, texto, fontes, para quem, agenda) só cifrado (AES-256-GCM, chave "
                    "HKDF da NEXUS_PESSOA_HMAC, info nexus:email:modelo/v1, dado associado nexus/email-modelo/<id>): o "
                    "texto livre pode citar alguém e a lista pode ter e-mails. nexus/emails/modelos.py"),
    Fato("decisao", "Decisão do painel", "campo", "decisoes_app_campo · Decisões",
         "1 linha = 1 decisão, tratamento ou devolução",
         _d(data=("cod", "Quando"), usina=("nome", "Usina (só a Central de atenção do App)"), pessoa=("hmac", "3 papéis"),
            equipamento=("cod", "Código do ativo (devolução)"), os=("cod", "OS")),
         tipo="sem_medida", fontes=("decisoes_app_campo · Decisões",), janela_origem="90 dias (App)",
         observacao="sem chave: mistura 3 eventos (decisão, tratamento, devolução: GR-3); dividir antes de conformar"),
    Fato("zeladoria", "Zeladoria", "campo", "zeladoria_app_campo · Zeladoria", "1 linha = 1 etapa registrada",
         _d(data=("cod", "Data"), usina=("nome", "Usina"), pessoa=("hmac", "Registrado por"), os=("cod", "OS")),
         tipo="transacao", medidas=_m((("fotos_qtd", "qtd", "aditiva"), ("respostas_nao_qtd", "qtd", "aditiva"))),
         fontes=("zeladoria_app_campo · Zeladoria",), janela_origem="90 dias (App)",
         observacao="sem chave: definir quando houver linha (vazio até 05/10: a tela é da v226 e ninguém registrou)"),
    # o placar do ciclo de pontos do App (13/10/2026, Levi: "traga o ranking de pontos dos técnicos para o Nexus"): quem
    # calcula é o App (`_ciclo_v2`, régua PLACAR_V2), que publica o mês corrente e o anterior de hora em hora; a linha do
    # mês corrente muda a cada publicação até o mês fechar (foto acumulada). Tela: Campo · App > Ranking de pontos
    Fato("ranking_pontos", "Ranking de pontos do ciclo", "campo", "ranking_app_campo · Ranking",
         "1 linha = 1 técnico × 1 ciclo de pontos (o placar como o App o calculou na hora da publicação)",
         _d(data=("cod", "Mês (AAAA-MM, o nome do ciclo); Início e Fim do ciclo (AAAA-MM-DD, desde a v362)"),
            pessoa=("hmac", "Técnico (HMAC)"), equipe=("nome", "Região")),
         tipo="snapshot_acumulado", chave=("Mês", "Técnico (HMAC)"),
         medidas=_m((("total_pts", "pts", "aditiva"), ("tarefas_pts", "pts", "aditiva"), ("rondas_pts", "pts", "aditiva"),
                     ("bonus_pts", "pts", "aditiva"), ("inventario_pts", "pts", "aditiva"), ("tarefas_qtd", "qtd", "aditiva"), ("rondas_qtd", "qtd", "aditiva"),
                     ("devolvidas_qtd", "qtd", "aditiva"), ("nota_media_pts", "pts", "nao"),
                     ("cumprimento_pct", "%", "nao"), ("pontualidade_pct", "%", "nao"))),
         fontes=("ranking_app_campo · Ranking",), janela_origem="o ciclo corrente e o anterior (App)",
         observacao="quem calcula é o App; o Nexus mostra, não recalcula (recalcular a nota deu 14% de acerto em 05/10). "
                    "A régua do mês vem nas colunas do próprio livro. Desde a v362 (19/11/2026) o ciclo vai do dia 20 ao "
                    "19 e o Mês é o nome dele (o mês em que termina: 2026-11 = 20/10 a 19/11); até 2026-10, o mês do "
                    "calendário. Até o App publicar, o livro não existe"),
    # as tarefas que não pontuaram cheio no placar (18/10/2026, Levi: "Quando tiver OSs devolvidas ou anuladas quero que
    # dê para clicar na linha e mostre qual foi a OS e o motivo!"): quem calcula e publica é o App (o extrato dele não vai
    # ao banco, e a anulação depende da ordem por pontos: a sessão do App, 18/10/2026). Registrado antes da 1ª publicação.
    # Tela: Campo · App > Ranking de pontos, a linha da pessoa
    Fato("ranking_tarefas", "Tarefas que não pontuaram cheio no ranking", "campo", "ranking_tarefas_app_campo · Tarefas",
         "1 linha = 1 tarefa de 1 técnico no mês que não pontuou cheio (devolvida, abaixo do piso ou anulada), como o "
         "App a listou na hora da publicação",
         _d(data=("cod", "Mês (AAAA-MM); Registrado em"), pessoa=("hmac", "Técnico (HMAC)"), os=("cod", "OS")),
         tipo="snapshot_acumulado", chave=("Mês", "Técnico (HMAC)", "OS", "Tarefa", "Situação"),
         medidas=_m((("nota_pts", "pts", "nao"), ("pontos_pts", "pts", "aditiva"))),
         fontes=("ranking_tarefas_app_campo · Tarefas",), janela_origem="o ciclo corrente e o anterior (App)",
         observacao="quem lista é o App (_ciclo_v2, a v287), do mesmo cálculo do placar: por pessoa e mês as linhas "
                    "batem com Devolvidas, Anuladas e Abaixo do piso do ranking_app_campo. Situação = devolvida, abaixo "
                    "do piso ou anulada (a anulada é uma tarefa boa que caiu pelas abaixo do piso do mês); Pontos = os "
                    "que a tarefa tinha antes da devolução e da anulação; o Motivo é o texto do App. Sobe com o "
                    "ranking_app_campo, aos :25; livro vazio não sobe"),
    # quem instalou o Nexus Field (13/11/2026, Levi, pela sessão Nexus Field: "conseguimos saber que já instalou o nexus
    # field e logou sem eu ter que ficar cadastrando?"): o App publica a tabela dos aparelhos que a casca registra a cada
    # abertura com login (a pushaparelhos, para os avisos). Registrado antes da 1ª publicação. Tela: Base → Acessos →
    # Pessoas e setores, a coluna Nexus Field (nexus/campo/field_aparelhos.py)
    Fato("aparelho_field", "Aparelho com o Nexus Field", "base", "aparelhos_nexus_field_app_campo · Aparelhos",
         "1 linha = 1 aparelho de 1 pessoa com o Nexus Field (a última abertura com login nesse aparelho)",
         _d(data=("cod", "Instalado em e Último acesso (ISO, UTC)"), pessoa=("hmac", "Pessoa (HMAC)")),
         tipo="sem_medida", chave=("Pessoa (HMAC)", "Aparelho", "Instalado em"),
         fontes=("aparelhos_nexus_field_app_campo · Aparelhos",),
         janela_origem="o que a tabela do App tem agora (até PUSH_MAX_APARELHOS por pessoa; o mais antigo sai)",
         observacao="quem publica é o App (a v354), de hora em hora aos :25, troca integral; livro vazio não sobe. "
                    "Colunas lidas pelo NOME: Pessoa (HMAC), Aparelho (o modelo), Versão do Nexus Field, Instalado em, "
                    "Último acesso; coluna nova só no fim. Sem e-mail nem o token do FCM. Quem não aparece não abriu o "
                    "Nexus Field com login (o App pelo navegador e o celular sem os serviços do Google não se "
                    "registram). A versão atual é a mais nova que algum aparelho tem"),
    # as tarefas pausadas no Fracttal, com o motivo do App (10/12/2026, um supervisor: "to com essa OS pausada
    # pelo operador, mas na visão do supervisor consta como em execução"): o App publica (a v415). Registrado antes da 1ª
    # publicação. Telas: a Visão do responsável e o prontuário (Pausadas pelo técnico), a Minha equipe (OS pausadas) e o
    # card da OS (nexus/campo/pausas_app.py)
    Fato("pausa_tarefa_app", "Tarefa pausada no Fracttal, com o motivo do App", "campo", "pausas_app_campo · Pausadas",
         "1 linha = 1 tarefa PAUSED no Fracttal em OS em processo, como o App a leu na hora da publicação",
         _d(data=("cod", "Pausada em e Gerado em (ISO, UTC)"), pessoa=("hmac", "Pessoa (HMAC)"), os=("cod", "OS"),
            equipamento=("cod", "Código")),
         tipo="sem_medida", chave=("ID da tarefa",),
         fontes=("pausas_app_campo · Pausadas",),
         janela_origem="o que está pausado agora no Fracttal (a leitura da conta inteira que o App já faz)",
         observacao="quem publica é o App (a v415), de hora em hora aos :25, troca integral; livro vazio e leitura do "
                    "Fracttal que falhou não sobem. Colunas lidas pelo NOME: ID da tarefa, OS, Código, Tarefa, Usina, "
                    "Pausada em, Categoria, Motivo (cifrado), Pessoa (HMAC), Origem, Gerado em; coluna nova só no fim. "
                    "Origem app = pausada pelo técnico no App; auto = a pausa automática do App (6 h sem registro); "
                    "fracttal = pausada ou repausada no Fracttal web ou no OS Creator Web. Desde a v416 o motivo e o "
                    "Pausada em são os do registro da pausa no Fracttal (a auditoria do App é a reserva). O motivo é texto livre do técnico e vem cifrado (HKDF-SHA256 da "
                    "NEXUS_PESSOA_HMAC com nexus-app-campo/motivo-pausa/v1, AES-256-GCM com o dado associado "
                    "campo/pausa/<ID da tarefa>, formato do Cofre)"),
    Fato("fechamento_coletor", "Fechamento pelo coletor", "campo", "campo_nexus · fechamentos",
         "1 linha = 1 tarefa da fila do Fracttal",
         _d(data=("cod", "fim"), usina=("id", "usina_id"), equipe=("nome", "regiao"), pessoa=("id", "pessoa_id"),
            equipamento=("cod", "codigo"), os=("cod", "os")),
         tipo="transacao", chave=("id_tarefa",), estado="aposentado",
         observacao="aposentado em 05/10: a nota batia com a do painel do App em só 14% das tarefas. Desde "
                    "27/12/2026 nem os códigos de ativo dele se leem; a retirada do livro é pedido à T.I."),
    # ── Performance ────────────────────────────────────────────────────────────────────────────────────────────
    # geração em linhas (08/10/2026, passo 6c): a fonte larga (um inversor por coluna) vira dois fatos
    # Fontes do tempo real (11/10/2026, Levi: "um espaço para administração do que entra no tempo real onde eu possa
    # através da fonte permitir qual usina entra e qual não entra"). Quem grava é a tela da plataforma (/admin/tempo-real,
    # só admin; plataforma/cobertura.py no PerformancePainel); a plataforma do PC e a do servidor leem com cache de 60 s e
    # filtram a lista de cada fonte ANTES da coleta (Tempo real, Monitoramento, Painel NOC e ronda).
    Fato("decisao_cobertura", "Decisão de cobertura do tempo real", "performance",
         "nexus_tempo_real · fato_decisao_cobertura",
         "1 linha = 1 decisão de incluir ou excluir 1 usina (a chave nativa da fonte) de 1 fonte do tempo real",
         _d(data=("id", "data_id (o dia de Brasília da decisão)"),
            usina=("nao", "a chave nativa da fonte (plant_id da API PV, id da SunOp, site da SolarEdge, power_plant_id "
                          "do banco, id do scadaGridco): o plant_id por fonte ainda não está no de_para (pendência 10)")),
         tipo="sem_medida", chave=("decidida_em", "fonte", "chave"),
         fontes=("nexus_tempo_real · fato_decisao_cobertura",),
         janela_origem="o Nexus é a fonte (só acrescenta: o vigente é a última decisão de cada fonte e chave)",
         observacao="fonte = a chave da aba do Monitoramento (pv, pg, sunop, axis, solaredge, semp, alveslima, 2capi, "
                    "greenyellow, salenergia, apolo); origem 'migracao' = a foto do dia em que a fonte passou a ser controlada "
                    "pela tela, 'tela' = a decisão de um administrador. Quem decidiu fica no log da máquina "
                    "(logs/cobertura.log da plataforma), não no banco (regra 8)"),
    # De-para de equipamentos (11/10/2026, Levi: "quero que o de-para da equipamentos seja feito na plataforma de forma
    # intuitiva"): a tela /admin/de-para da plataforma liga a usina que a API renomeou (pelo id) e o inversor que a fonte
    # não nomeia (conta oem@ da API PV, scadaGridco) ao cadastro. A decisão vence o de-para em código da plataforma.
    # 12/10/2026 (Levi: "precisamos trazer para o Nexus e deixar mais dinâmico com a plataforma"): também o APELIDO da
    # usina que a fonte manda só pelo nome (Athon, Axis: a chave é o nome), que antes exigia editar o Excel do cadastro.
    Fato("decisao_depara", "Decisão de de-para de equipamento", "performance",
         "nexus_depara · fato_decisao_depara",
         "1 linha = 1 decisão de ligar 1 usina (o id dela na fonte, ou o nome nas fontes que mandam só o nome) ou 1 "
         "inversor (o id dele na fonte) de 1 fonte ao cadastro (aba Equipamentos do BD_Performance)",
         _d(data=("id", "data_id (o dia de Brasília da decisão)"),
            usina=("nao", "usina_fonte (o id na fonte) + usina_supervisorio (chave de negócio do Equipamentos); o "
                          "plant_id por fonte ainda não está no de_para (pendência 10)"),
            equipamento=("nao", "inversor_fonte (o id na fonte) + equipamento_supervisorio (chave de negócio do "
                                "Equipamentos)")),
         tipo="sem_medida", chave=("decidida_em", "fonte", "usina_fonte", "inversor_fonte"),
         fontes=("nexus_depara · fato_decisao_depara",),
         janela_origem="o Nexus é a fonte (só acrescenta: o vigente é a última decisão de cada fonte, usina e inversor)",
         observacao="fonte = a chave da aba do Monitoramento; a usina liga nas contas da API PV (pv, semp, alveslima, "
                    "2capi) e o inversor na conta principal (pv, desde 12/10/2026), na conta oem@ (semp, alveslima, 2capi) e no scadaGridco (greenyellow, "
                    "salenergia, apolo); o apelido pelo nome, nas fontes que mandam a usina só pelo nome (sunop, axis: "
                    "usina_fonte = o nome exatamente como a fonte escreve). inversor_fonte vazio = a linha é da usina. "
                    "Valor vazio = desfaz (vale o nome da API ou "
                    "o de-para em código). O cadastro entra pela chave de negócio, que a plataforma confere antes de "
                    "gravar (nunca texto livre). Quem decidiu fica no log da máquina (logs/depara.log da plataforma), "
                    "não no banco (regra 8)"),
    # Vincular OS na tela Strings e trackers (20/10/2026, Levi: "Opção de vincular OS, eu clico no botão e buscas as OSs de
    # recomposição de string desse inversor"; "faça algo parecido com os trackers!"): até aqui não existia vínculo entre a
    # falha medida e a OS em lugar nenhum. A tela /painel/falhas da plataforma grava pela mesma cobertura.Decisoes dos dois
    # livros acima; a OS vinculada aparece na linha vinda daqui, e o Fracttal só é consultado no clique em Vincular OS.
    # Registrado antes da 1ª gravação (regra 10).
    Fato("decisao_vinculo_os", "Decisão de vínculo de OS a falha de string ou tracker", "performance",
         "nexus_falhas · fato_decisao_vinculo_os",
         "1 linha = 1 decisão de vincular ou desvincular 1 OS do Fracttal a 1 ocorrência de string (o inversor) ou 1 "
         "parada de tracker, tomada na tela Strings e trackers da plataforma",
         _d(data=("id", "data_id (o dia de Brasília da decisão) e data_id_inicio (o dia em que a falha começou: "
                        "papel, regra 7)"),
            usina=("cod", "plant_id + fonte, os mesmos dos episódios das falhas; o plant_id liga pelo de_para desde "
                          "12/11/2026 (sistema Plataforma · plant_id, pendência 10), depois de publicado"),
            equipamento=("nome", "equipamento: o inversor (\"Inversor 1.2\") ou o tracker, como a tela e os episódios o "
                                 "nomeiam; sem equipamento_id (o nome não é o código do ativo: regra 4)"),
            os=("cod", "os (o nº da OS do Fracttal: dimensão degenerada)")),
         tipo="sem_medida", chave=("decidida_em", "tipo", "fonte", "plant_id", "equipamento", "data_id_inicio", "os"),
         fontes=("nexus_falhas · fato_decisao_vinculo_os",),
         janela_origem="o Nexus é a fonte (só acrescenta: o vigente é a última decisão de cada tipo, fonte, plant_id, "
                       "equipamento, dia de início e OS)",
         observacao="tipo = strings (a ocorrência do inversor: os episódios das strings dele que se sobrepõem no tempo, "
                    "numa linha só) ou trackers (a parada de 1 tracker); data_id_inicio = o dia (AAAAMMDD) em que a ocorrência ou a parada "
                    "começou: com tipo, fonte, plant_id e equipamento é a chave de negócio da falha (a mesma da chave da "
                    "ocorrência na plataforma); decisao = vincular ou desvincular; origem = tela (a OS da busca no ativo) ou forcado (o "
                    "nº digitado à mão no Forçar vínculo, 22/10/2026: pode não ser do ativo). Na tela o vínculo cola "
                    "na falha do mesmo tipo, fonte, plant_id e equipamento cujos dias contêm o data_id_inicio (o início anda "
                    "quando o backfill refaz o dia). Só o número da OS: a descrição não vai. Quem vinculou fica no log da "
                    "máquina (logs/falhas_vinculos.log da plataforma), não no banco (regra 8)"),
    # Setor do pessoal do Fracttal (12/10/2026, Levi: "Como faço para definir um setor???? tem que dar possibilidade"):
    # o Fracttal não tem setor e ainda não há base; a tela Base > Acessos > Pessoas e setores cria a lista (dim_setor, no mesmo
    # livro) e põe cada pessoa num setor.
    Fato("decisao_setor", "Decisão de setor do pessoal", "base", "nexus_setores · fato_decisao_setor",
         "1 linha = 1 decisão de pôr 1 pessoa do Fracttal em 1 setor, ou de tirá-la (setor_id vazio), tomada por um "
         "administrador na aba Pessoas e setores de Base → Acessos",
         _d(data=("id", "data_id (o dia de Brasília da decisão)"),
            pessoa=("id", "pessoa_id quando a pessoa do Fracttal tem ficha (o critério do login; pessoa_ligada_por diz "
                          "como; vazio = sem ficha) + fracttal_id (o id_personnel; acima de 900.000.000, a pessoa "
                          "fora do Fracttal, nexus_pessoas_fora_fracttal) + pessoa_hmac (o código do e-mail)")),
         tipo="sem_medida", chave=("decidida_em", "fracttal_id"),
         fontes=("nexus_setores · fato_decisao_setor",),
         janela_origem="o Nexus é a fonte (só acrescenta: o setor de cada pessoa é a última decisão dela)",
         observacao="o setor liga pelo setor_id à dim_setor do mesmo livro (a lista nasce na tela; excluir marca "
                    "excluido = sim e o ID não volta; desde 09/11/2026 quem estava nele ganha a decisão sem setor, com "
                    "origem = excluir; a da tela é origem = tela). As duas abas vão juntas a cada gravação (gravar sem uma a "
                    "apagaria). Nada de nome nem e-mail (regra 8): quem decidiu vai em decidida_por_hmac e no log da "
                    "máquina"),
    # O que cada setor vê no Nexus (12/10/2026, Levi: "uma seção no BASE > ACESSOS onde eu possa controlar o que cada
    # pessoa de setor pode ver ao logar no Nexus"): a matriz setor × tela do menu, marcada na tela Base > Acessos.
    Fato("decisao_tela_setor", "Decisão de tela por setor", "base", "nexus_setor_telas · fato_decisao_tela_setor",
         "1 linha = 1 decisão de liberar (liberada = sim) ou fechar (nao) 1 tela do menu do Nexus para 1 setor, tomada "
         "por um administrador na tela Acessos",
         _d(data=("id", "data_id (o dia de Brasília da decisão)")),
         tipo="sem_medida", chave=("decidida_em", "setor_id", "tela"),
         fontes=("nexus_setor_telas · fato_decisao_tela_setor",),
         janela_origem="o Nexus é a fonte (só acrescenta: o que vale é a última decisão de cada setor × tela)",
         observacao="o setor liga pelo setor_id à nexus_setores · dim_setor; a tela é o endereço do menu "
                    "(torre/tela, o mesmo de /t/torre/tela). Tela nunca marcada = fechada; administrador do Nexus vê "
                    "tudo sem precisar de marca (setor nenhum dá administrador). Nada de nome nem e-mail (regra 8): quem decidiu vai em "
                    "decidida_por_hmac e no log da máquina"),
    # O setor dono de cada relatório da Central de emissão (14/10/2026, Levi: "adicione a opção de eu escolher de qual
    # setor é o relatório! Apenas administradores podem editar!"): por cima do padrão do código (Tela.do_setor).
    Fato("decisao_dono_relatorio", "Setor dono de cada relatório", "base",
         "nexus_relatorio_setor · fato_decisao_dono_relatorio",
         "1 linha = 1 decisão do setor dono de 1 relatório da Central de emissão (setor vazio = nenhum setor), tomada "
         "por um administrador na própria Central",
         _d(data=("id", "data_id (o dia de Brasília da decisão)")),
         tipo="sem_medida", chave=("decidida_em", "tela"),
         fontes=("nexus_relatorio_setor · fato_decisao_dono_relatorio",),
         janela_origem="o Nexus é a fonte (só acrescenta: o que vale é a última decisão de cada relatório)",
         observacao="o setor liga pelo setor_id à nexus_setores · dim_setor; a tela é o endereço do relatório "
                    "(relatorios/<tela>). O setor dono vê o relatório sem marca na matriz de Base > Acessos; sem "
                    "decisão vale o setor padrão do código, pelo nome. Nada de nome nem e-mail (regra 8): quem decidiu "
                    "vai em decidida_por_hmac e no log da máquina"),
    # A curadoria do PCM no Acompanhamento (14/10/2026, Levi, com o pacote do painel de acompanhamento do PCM O&M: "Quero
    # que libere na seção de PCM essa visão de acompanhamento"): o que a reunião de PCM decide sobre cada MPA e MPS
    # acompanhada (grupo, prazo do relatório, o que falta); no painel era um arquivo num computador.
    Fato("decisao_curadoria_pcm", "Curadoria das MPAs e MPSs do PCM", "pcm",
         "nexus_pcm_curadoria · fato_decisao_curadoria",
         "1 linha = 1 decisão da reunião de PCM sobre 1 MPA ou MPS acompanhada (item_id), ou sobre a regra do "
         "responsável da Manutenção (item_id manutencao); ativo \"não\" tira o item do painel",
         _d(data=("id", "data_id (o dia de Brasília da decisão)")),
         tipo="sem_medida", chave=("decidida_em", "item_id"),
         fontes=("nexus_pcm_curadoria · fato_decisao_curadoria",),
         janela_origem="o Nexus é a fonte (só acrescenta: o que vale é a última decisão de cada item)",
         observacao="o conteúdo (usina, OS, responsável, o que falta, observação) vai cifrado com a chave do cadastro em "
                    "dados_cifrados (regra 8: a API tem leitura aberta e ali há nome de gente); em claro só o item, o "
                    "tipo e o grupo. As pendências e o progresso não são da curadoria: o Acompanhamento recalcula pelo "
                    "Fracttal (o gestao_pcm.json) a cada leitura. A 1ª carga veio do arquivo do painel do PCM de "
                    "14/10/2026 (ferramentas/carregar_curadoria_pcm.py)"),
    # Os motivos das tarefas do PCM e o backoffice (16/10/2026, Levi, com a lista dos 11 motivos e "Quando a OS estiver
    # atrelada como responsável para alguém do time de backoffice, desconsiderar para a programação da semana"): o
    # Nexus é a FONTE; o cadastro dos motivos (dim_motivo) mora no mesmo livro. Registrado antes da 1ª gravação.
    Fato("decisao_motivo_pcm", "Motivo das tarefas do PCM", "pcm", "nexus_pcm_motivos · fato_decisao_motivo",
         "1 linha = 1 decisão sobre o motivo de 1 tarefa (OS + código do ativo + nome; item_id): marcar um motivo "
         "(motivo_id) ou tirá-lo (motivo_id vazio); um motivo por tarefa, vale a última decisão de cada tarefa",
         _d(data=("id", "data_id (o dia de Brasília da decisão)"),
            equipamento=("id", "equipamento_id (o código do ativo; vazio na marca feita pelo número da OS, que vale "
                               "para a tarefa em todos os ativos dela)"),
            pessoa=("cod", "decidida_por_hmac (o código do e-mail de quem marcou no Nexus, ou o código do técnico "
                           "que marcou pelo App, origem app; vazio com a senha de administrador)"),
            os=("cod", "os")),
         tipo="sem_medida", chave=("decidida_em", "item_id"),
         fontes=("nexus_pcm_motivos · fato_decisao_motivo",),
         janela_origem="o Nexus é a fonte (só acrescenta: o que vale é a última decisão de cada tarefa)",
         observacao="o motivo liga pelo motivo_id à dim_motivo do mesmo livro (o cadastro: excluir marca excluido = "
                    "sim e o ID não volta; a marca de motivo excluído deixa de valer). dim_motivo.setor_id (16/11/2026) "
                    "liga o motivo ao setor que ele cita, pelo setor_id do dim_setor (nexus_setores; vazio = o padrão "
                    "pelo motivo_id, 0 = nenhum): quem é do setor recebe o aviso da tarefa. tira_da_programacao = sim: a "
                    "geração da semana não programa a tarefa e o robô do PCM a tira da semana em curso. A tarefa entra "
                    "como tarefa_chave (a mesma conta da programação e do fechamento) e o texto, a usina, a observação "
                    "e quem marcou vão só cifrados em dados_cifrados (regra 8). As três abas vão juntas a cada "
                    "gravação. O Nexus publica o estado no Fora_da_programacao.json do repositório do PCM (o robô e o "
                    "App leem)"),
    Fato("decisao_backoffice_pcm", "Lista do backoffice do PCM", "pcm", "nexus_pcm_motivos · fato_decisao_backoffice",
         "1 linha = 1 decisão de pôr ou tirar 1 nome da lista do backoffice (nome_hmac); vale a última decisão de "
         "cada nome",
         _d(data=("id", "data_id (o dia de Brasília da decisão)"),
            pessoa=("cod", "nome_hmac (o código do nome, como ele aparece no responsável da OS do Fracttal) e "
                           "decidida_por_hmac (quem decidiu)")),
         tipo="sem_medida", chave=("decidida_em", "nome_hmac"),
         fontes=("nexus_pcm_motivos · fato_decisao_backoffice",),
         janela_origem="o Nexus é a fonte (só acrescenta)",
         observacao="a OS cujo responsável no Fracttal é um nome da lista (sem acento e sem caixa) fica fora da "
                    "geração da semana e o robô do PCM não a inclui como OS nova. O nome vai só cifrado "
                    "(dados_cifrados); o arquivo do robô, no repositório do PCM, leva os nomes em claro (decisão do "
                    "Levi, 16/10/2026: \"faz o simples\")"),
    # Os técnicos por usina (17/10/2026, Levi: "cria uma estrutura que liga usina e técnico e o PCM pode editar a
    # vontade" e "quero tirar do site de gestão"): o Nexus é a FONTE de quem cobre cada usina; o App de Campo lê daqui o
    # papel executa (as usinas da aba Ronda). Registrado antes da 1ª gravação.
    Fato("decisao_atribuicao_pcm", "Técnicos por usina", "pcm", "nexus_pcm_atribuicoes · fato_decisao_atribuicao",
         "1 linha = 1 decisão de pôr ou tirar 1 pessoa de 1 usina num papel (executa ou responsavel); vale a última "
         "decisão de cada usina, pessoa e papel",
         _d(data=("id", "data_id (o dia de Brasília da decisão; de_data_id e ate_data_id, o período do apoio)"),
            usina=("id", "usina_id (+ usina_fracttal, o nome da usina no Fracttal, por onde o App a acha)"),
            pessoa=("id", "pessoa_id + pessoa_hmac (o código do e-mail, por onde o App acha a pessoa) e "
                          "decidida_por_hmac (quem decidiu)")),
         tipo="sem_medida", chave=("decidida_em", "usina_id", "pessoa_id", "papel"),
         fontes=("nexus_pcm_atribuicoes · fato_decisao_atribuicao",),
         janela_origem="o Nexus é a fonte (só acrescenta: o que vale é a última decisão de cada usina, pessoa e papel)",
         observacao="executa = quem vê e pode rondar a usina no App de Campo (a aba Ronda). O apoio é a mesma ligação "
                    "com de_data_id e ate_data_id: vale do 1º ao último dia, sem ninguém precisar tirar. Cada linha "
                    "vai assinada (assinatura, HMAC com a chave derivada da NEXUS_PESSOA_HMAC): o App lê o livro pela "
                    "leitura aberta da API e só aplica a linha assinada, quando o interruptor dele "
                    "(NEXUS_ATRIBUICOES) estiver ligado. A observação do PCM vai só cifrada (dados_cifrados, regra 8). "
                    "A carga inicial (origem carga_inicial) é a regra da equipe do cadastro: cada pessoa de campo "
                    "recebe as usinas da equipe dela. responsavel (30/10/2026) = o Responsável UFV da ficha da usina "
                    "(responsavel_om_id), que o Nexus põe sozinho de hora em hora (origem cadastro, nexus/pcm/responsaveis.py): "
                    "o App manda a ele o aviso da PT aguardando assinatura e só ele assina a PT da usina. O usina_fracttal "
                    "(05/11/2026) nunca é o \"(sem Classificação …)\" quando a usina tem outro nome no de-para; entre os de "
                    "verdade, o que o App já usa (a foto organizacao_app_campo · Atribuicoes) e, sem ele, o 1º em ordem "
                    "alfabética"),
    # Os administradores do App de Campo (05/11/2026, Levi: "os administradores do App de Campo e os técnicos por usina
    # têm de ser escolhidos no Nexus"): o Nexus é a FONTE, num livro só deles (o contrato com o App). Registrado antes da
    # 1ª gravação.
    Fato("decisao_admin_app", "Administradores do App de Campo", "base", "nexus_acessos_app_campo · fato_admin_app",
         "1 linha = 1 decisão de pôr ou tirar 1 pessoa como administrador do App de Campo (ativo sim ou nao); vale a "
         "última decisão de cada código da pessoa e papel",
         _d(data=("id", "data_id (o dia de Brasília da decisão; de_data_id e ate_data_id, o período, vazios = sem "
                        "prazo)"),
            pessoa=("id", "pessoa_id (vazio = sem ficha: a pessoa de Pessoas e setores sem ficha ou o avulso, posto "
                          "pelo e-mail) + pessoa_hmac (o código do e-mail, por onde o App acha a pessoa) e "
                          "decidida_por_hmac (quem decidiu)")),
         tipo="sem_medida", chave=("decidida_em", "pessoa_hmac", "papel"),
         fontes=("nexus_acessos_app_campo · fato_admin_app",),
         janela_origem="o Nexus é a fonte (só acrescenta: o que vale é a última decisão de cada código e papel)",
         observacao="admin = quem administra o App de Campo; escolhido em Base → Acessos → Administradores do App de "
                    "Campo, só por administrador do Nexus (nexus/pcm/admins_app.py). O vigente é pelo código "
                    "(pessoa_hmac), não pelo pessoa_id: é por ele que o App acha a pessoa, e tirar leva o código da "
                    "linha que pôs. Pessoa sem código (sem e-mail na ficha nem usuário do Fracttal ligado, ou com o "
                    "código de duas fichas) não entra, nem o código que já vale na lista por outra ficha. Sem ficha "
                    "(05/11/2026: a maioria dos administradores do App é do escritório), o pessoa_id vai vazio: a "
                    "pessoa de Pessoas e setores (o código da ligação de hoje ou, sem ligação, o do e-mail do "
                    "Fracttal) ou o avulso, posto pelo e-mail digitado, só do domínio da Grid; a ligação à dimensão "
                    "pessoa se conta na própria aba (os sem ficha entre os que valem). Cada linha vai assinada "
                    "(assinatura, HMAC com a chave derivada da NEXUS_PESSOA_HMAC, rótulo nexus:pcm:admins-app): o App "
                    "lê de 5 em 5 min e só aplica a linha assinada; com a lista vazia ele não tira ninguém. A "
                    "observação e o e-mail do avulso vão só cifrados (dados_cifrados, regra 8)"),
    # o almoxarifado (25/10/2026, Levi: "No fractall temos almoxarifado, gostaria de uma visão para a gestão desse
    # almoxarifado na parte de PCM"): a varredura diária do inventário do Fracttal, que o App faz e publica; o livro do
    # App guarda só o último ciclo, e o histórico é o do Nexus (`fato_almoxarifado.py`). O item do inventário segue o
    # precedente do extintor (`prop` no lugar do equipamento): promover "item" a dimensão conformada mexe em todos os
    # fatos, e fica para quando vierem compras e consumo
    Fato("saldo_almox", "Saldo do almoxarifado", "pcm", f"{almoxarifado.LIVRO_SALDO} · {almoxarifado.ABA_SALDO}",
         "1 linha = 1 item × 1 almoxarifado × 1 ciclo completo da varredura (a releitura do Admin no mesmo dia é "
         "outra foto, com o mesmo data_id)",
         _d(data=("id", "data_id (o dia de Brasília do início do ciclo; ciclo_inicio, o ciclo)"),
            usina=("id", "usina_id (o local do almoxarifado, \"Cliente - Usina - UF\", só pela de-para do Fracttal)"),
            equipamento=("prop", "id_item (o item do inventário, cadastro próprio: nexus_almoxarifado · dim_item_almox)")),
         tipo="snapshot_periodico", chave=("saldo_id",), estado="conformado",
         conformado_em="nexus_almoxarifado_saldo_AAAA_MM · fato_saldo_almox",
         medidas=_m((("saldo_qtd", "a do item", "semi"), ("minimo_qtd", "a do item", "semi"),
                     ("custo_unitario_brl", "R$", "nao"))),
         fontes=(f"{almoxarifado.LIVRO_SALDO} · {almoxarifado.ABA_SALDO}",),
         janela_origem="o último ciclo completo (App)",
         observacao="o saldo soma entre almoxarifados do MESMO item, nunca no tempo nem entre itens (a unidade é a do "
                    "item: UNIDADE, METRO, MASSA). Mínimo 0 = sem mínimo cadastrado. O dia sem ciclo fica sem foto "
                    "(\"não medido\" não vira \"não mudou\"). Até o App publicar, o livro não existe. 30/10/2026: o "
                    "custo_unitario_brl é o custo da peça naquele almoxarifado como o Fracttal deu no ciclo (preço não "
                    "se soma: o valor em estoque é saldo × custo, feito na conta); vazio = o Fracttal não deu, nunca 0 "
                    "(as fotos de antes da coluna ficam vazias). O grão não mudou. A criticidade e a Curva ABC da peça, "
                    "as do cadastro dela no Fracttal, vão na dimensão do item (nexus_almoxarifado · dim_item_almox: "
                    "criticidade e curva_abc, esta A, B ou C; vazio = sem curva, nunca C: o Nexus não calcula curva)"),
    Fato("ciclo_varredura", "Ciclo da varredura do almoxarifado", "pcm",
         f"{almoxarifado.LIVRO_CICLO} · {almoxarifado.ABA_CICLO}",
         "1 linha = 1 ciclo da varredura que o Nexus viu (aplicado ou recusado, e a marca de anulado)",
         _d(data=("id", "data_id (o dia de Brasília do início do ciclo)")),
         tipo="snapshot_acumulado", chave=("ciclo_inicio",), estado="conformado",
         conformado_em="nexus_almoxarifado · fato_ciclo_varredura",
         medidas=_m((("itens_lista_qtd", "qtd", "nao"), ("itens_lidos_qtd", "qtd", "nao"), ("erros_qtd", "qtd", "nao"),
                     ("nao_lidos_qtd", "qtd", "nao"))),
         fontes=(f"{almoxarifado.LIVRO_CICLO} · {almoxarifado.ABA_CICLO}",),
         janela_origem="o último ciclo completo (App)",
         observacao="aplica só com 90% dos itens da lista lidos (a completude do próprio ciclo); o ciclo aplicado "
                    "errado se anula pela ferramenta (marca, não apaga: o livro só cresce)"),
    Fato("peca_lancada", "Peça lançada pelo App", "pcm", f"{almoxarifado.LIVRO_PECAS} · {almoxarifado.ABA_PECAS}",
         "1 linha = 1 peça lançada (ou recusada) pelo App numa tarefa de OS; o reenvio de uma recusada regrava a linha",
         _d(data=("id", "data_id (o dia de Brasília do uso, o do celular; data_id_recebida, o do servidor)"),
            usina=("id", "usina_id (o almoxarifado de onde a peça saiu, pela dim_almoxarifado)"),
            pessoa=("id", "pessoa_id (Lançado por, o HMAC do e-mail)"),
            equipamento=("prop", "id_item (e o codigo_ativo da tarefa, com a tarefa_chave, para achar o fechamento)"),
            os=("cod", "os")),
         tipo="snapshot_acumulado", chave=("lancamento_id",), estado="conformado",
         conformado_em="nexus_almoxarifado · fato_peca_lancada",
         medidas=_m((("quantidade_qtd", "a do item", "semi"), ("lancada", "1/0", "aditiva"))),
         fontes=(f"{almoxarifado.LIVRO_PECAS} · {almoxarifado.ABA_PECAS}",),
         janela_origem="90 dias (App)",
         observacao="a recusa vai como o domínio (dominios.RECUSA_PECA), nunca o texto do erro do Fracttal; a tarefa "
                    "vira tarefa_chave. A recusada nunca saiu do saldo do Fracttal. A 15ª coluna do livro (ID do almoxarifado da "
                    "usina da OS, 12/11/2026, o App v339) não entra no fato: a marca de outro almoxarifado do PCM a lê do "
                    "livro do App; a 16ª (Séries informadas, 28/12/2026, o App v438) também não: o Aceitar das requisições a lê "
                    "do livro, para a conferência do PCM"),
    # o inventário (26/10/2026: o técnico conta as peças no App e o PCM aprova e grava no Fracttal; desenho
    # docs/superpowers/specs/2026-10-26-inventario-almoxarifado-design.md): a contagem é o 5º livro do App, e o Nexus guarda
    # o resto (a revisão, a aprovação, as gravações, a régua e a curadoria) em livro dele, `nexus_almoxarifado_inventario`,
    # três fatos logo abaixo da contagem. Registrado ANTES de o App publicar: o livro novo não pode aparecer como "novo" no
    # radar da Governança
    Fato("contagem_inventario", "Contagem do inventário", "pcm",
         f"{almoxarifado.LIVRO_CONTAGENS} · {almoxarifado.ABA_CONTAGENS}",
         "1 linha = 1 peça de uma contagem enviada pelo App (a pendência fora do catálogo também; o genérico com saldo "
         "que é de mais de um específico vem em uma linha por específico)",
         _d(data=("cod", "Contada em (a hora do celular; Enviada em, a do servidor)"),
            usina=("nome", "Usina (o nome da usina no Fracttal, como os outros livros do App)"),
            pessoa=("hmac", "Contou (HMAC)"),
            equipamento=("prop", "ID do item (o item do inventário, cadastro próprio: nexus_almoxarifado · "
                                 "dim_item_almox; vazio no fora do catálogo)")),
         tipo="transacao", chave=("ID da contagem", "ID da linha"),
         medidas=_m((("contado_qtd", "a do item", "semi"),)),
         fontes=(f"{almoxarifado.LIVRO_CONTAGENS} · {almoxarifado.ABA_CONTAGENS}",), janela_origem="90 dias (App)",
         observacao="colunas ID da contagem, Enviada em e Contada em (UTC), ID do almoxarifado, Usina, Tipo (item, "
                    "identificar, fora_do_catalogo, avariado), ID do item, Código, Contado, Identificado como, "
                    "Descrição, Foto, Contou (HMAC), ID da linha e, desde 30/10/2026 e só no fim, Fabricante, Modelo, "
                    "Número de série (texto, ou n/a quando a peça não tem o dado), Fotos dos dados (as chaves das fotos "
                    "deles) e Recontagem de (o ID da contagem em que o PCM pediu para recontar); desde 03/12/2026, o \"Cadastro "
                    "errado?\" do App: Ajuste do cadastro (nome:…|fabricante:…|modelo:…), Foto do ajuste e Observação, e "
                    "a observação da contagem numa linha Tipo observacao, que não é peça. Contado vazio é "
                    "\"não contei\", nunca 0 (o 0 digitado é \"zerar\"; a API devolve texto, e o \"None\" do "
                    "sync-xlsx também é vazio: almoxarifado.contado). A linha é a "
                    "contagem × o ID da linha (um por peça contada, gerado pelo App, único dentro da contagem: duas "
                    "peças fora do catálogo com a mesma descrição não podem ter a mesma chave). A soma é entre "
                    "almoxarifados do MESMO item, nunca entre itens. Sem nome nem e-mail (quem contou, só o HMAC); a "
                    "descrição e a foto do fora do catálogo ficam só neste livro do App. O almoxarifado de teste "
                    "(NEXUS_ALMOX_TESTE_IDS) fica fora das telas e das contas. Até o App publicar, o livro não existe"),
    # o livro do Nexus para o inventário (26/10/2026, `fato_inventario.py`): o Nexus é a FONTE (a revisão, a aprovação e a
    # gravação são do PCM, na tela). A usina e o item ligam como no resto do almoxarifado: a usina pelo almoxarifado
    # (só pela de-para do Fracttal, com o `usina_ligada_por` em cada fato: regra 5), o item como `prop` (promover o item a
    # dimensão conformada fica para quando vierem compras e consumo)
    Fato("evento_inventario", "Evento do inventário do almoxarifado", "pcm",
         f"{fato_inventario.LIVRO} · {fato_inventario.ABA_EVENTO}",
         "1 linha = 1 evento do inventário de 1 contagem (recebida, aprovada, peça gravada, conflito, erro, peça tirada do "
         "lote, recontagem pedida, número corrigido, contagem substituída, curadoria, régua gravada ou recontagem de "
         "uma peça pedida) ou de 1 requisição de material (aceita pelo PCM ou sozinha, uma linha por peça; recusada; "
         "falha de um passo; travada, a que o Nexus não tenta de novo) ou de 1 lado de 1 transferência entre almoxarifados "
         "(o vínculo criado no destino, a saída na origem, a entrada no destino, a falha, a trava da resposta que não veio); "
         "nunca muda",
         _d(data=("id", "data_id (o dia de Brasília do evento; quando, a hora em UTC)"),
            usina=("id", "usina_id + usina_ligada_por (o almoxarifado da contagem, só pela de-para do Fracttal; vazio "
                         "quando não liga)"),
            pessoa=("id", "pessoa_id + pessoa_hmac (quem aprovou, corrigiu, tirou a peça ou pediu a recontagem; vazio no "
                          "evento do sistema)"),
            equipamento=("prop", "id_item + codigo (o item do inventário, cadastro próprio: nexus_almoxarifado · "
                                 "dim_item_almox)")),
         tipo="transacao", chave=("evento_id",), estado="conformado",
         conformado_em=f"{fato_inventario.LIVRO} · {fato_inventario.ABA_EVENTO}",
         medidas=_m((("de_qtd", "a do item", "semi"), ("para_qtd", "a do item", "semi"),
                     ("contado_qtd", "a do item", "semi"))),
         fontes=(f"{fato_inventario.LIVRO} · {fato_inventario.ABA_EVENTO}",),
         janela_origem="o Nexus é a fonte (só acrescenta; o estado de cada contagem sai dos eventos, na ordem da gravação)",
         observacao="de_qtd e para_qtd são o saldo do Fracttal antes e depois, no evento peca_gravada; contado_qtd é o que "
                    "o campo contou (no numero_corrigido, ao lado do corrigido, que é o para_qtd); na requisição aceita, "
                    "de_qtd e para_qtd são o saldo da peça antes e depois da saída, contado_qtd a quantidade requisitada e "
                    "movimento_fracttal o id da requisição, com a OS e a curva só em dados_cifrados; na transferência "
                    "(transferencia_saida na origem e transferencia_entrada no destino, a entrada só quando o destino relido "
                    "mostra a peça), de_qtd e para_qtd são o saldo daquele lado antes e depois, contado_qtd a quantidade "
                    "transferida e movimento_fracttal o número do folio daquele lado (MOV-21 é 21), com o id do movimento, os "
                    "folios inteiros, o outro almoxarifado e a referência do "
                    "PCM só em dados_cifrados. Soma entre almoxarifados "
                    "do MESMO item, nunca entre itens nem no tempo. movimento_fracttal é o número do movimento que o "
                    "Fracttal devolveu (dimensão degenerada); lote é o lote de 50 da gravação e, na transferência, o "
                    "código do Nexus (NX-TR- + 8 hexadecimais, como número inteiro), o mesmo nas linhas dela. O motivo do "
                    "PCM é texto "
                    "livre e vai só cifrado: em dados_cifrados (Cofre, amarrado à linha) e, na recontagem "
                    "(recontagem_pedida e recontagem_item_pedida, 12/11/2026), a cópia para o técnico em motivo_tecnico, a "
                    "última coluna, cifrada numa chave derivada da NEXUS_PESSOA_HMAC (o App não tem a do cadastro), vazia "
                    "sem ela; a pessoa só como pessoa_id e "
                    "pessoa_hmac (24 hexadecimais), nunca nome nem e-mail; situacao é uma das seis da peça no lote "
                    "(dominios.SITUACAO_INVENTARIO). O livro só cresce (so_cresce)"),
    Fato("regua_minimo", "Régua de mínimo e máximo do almoxarifado", "pcm",
         f"{fato_inventario.LIVRO} · {fato_inventario.ABA_REGUA}",
         "1 linha = 1 decisão do PCM sobre a sugestão, o recomendado (Grid) ou o acordado (cliente) de mínimo e máximo de "
         "1 peça num almoxarifado; vale a última de cada almoxarifado e peça",
         _d(data=("id", "data_id (o dia de Brasília da decisão; decidida_em, a hora em UTC)"),
            usina=("id", "usina_id + usina_ligada_por (o almoxarifado, só pela de-para do Fracttal; vazio quando não "
                         "liga)"),
            pessoa=("id", "pessoa_id + pessoa_hmac (quem decidiu)"),
            equipamento=("prop", "id_item + codigo (o item do inventário, cadastro próprio: nexus_almoxarifado · "
                                 "dim_item_almox)")),
         tipo="transacao", chave=("decidida_em", "id_almoxarifado", "id_item"), estado="conformado",
         conformado_em=f"{fato_inventario.LIVRO} · {fato_inventario.ABA_REGUA}",
         medidas=_m((("sugestao_min_qtd", "a do item", "semi"), ("sugestao_max_qtd", "a do item", "semi"),
                     ("recomendado_min_qtd", "a do item", "semi"), ("recomendado_max_qtd", "a do item", "semi"),
                     ("acordado_min_qtd", "a do item", "semi"), ("acordado_max_qtd", "a do item", "semi"),
                     ("gravado_fracttal", "1/0", "aditiva"))),
         fontes=(f"{fato_inventario.LIVRO} · {fato_inventario.ABA_REGUA}",),
         janela_origem="o Nexus é a fonte (só acrescenta; vale a última decisão de cada almoxarifado e peça)",
         observacao="a sugestão é a régua de 14/10 (mínimo 20% do saldo, máximo 2x; a peça avariada sem mínimo e máximo "
                    "3x); o recomendado é da Grid e fica só no Nexus; só o acordado com o cliente vai ao Fracttal, e "
                    "gravado_fracttal diz se foi (relido depois de gravar). Mínimo vazio é \"não decidido\", 0 é \"sem "
                    "mínimo\". Soma entre almoxarifados do MESMO item, nunca entre itens. Sem texto livre: a aba é só "
                    "número; a pessoa como pessoa_id e pessoa_hmac"),
    # a curadoria leva data_id, id_almoxarifado, usina_id e usina_ligada_por desde a revisão da Task 4 (26/10/2026, antes da
    # 1ª gravação): sem eles o fato não cruzava com o calendário nem com a usina por ID
    Fato("curadoria_inventario", "Curadoria do inventário do almoxarifado", "pcm",
         f"{fato_inventario.LIVRO} · {fato_inventario.ABA_CURADORIA}",
         "1 linha = 1 decisão do PCM (cadastrar, é a peça X, confirmar ou descartar) sobre 1 linha de 1 contagem que veio "
         "fora do catálogo, como genérico a identificar ou como avariada sem cadastro (a avariada da aba Avariados do App "
         "cujo -AV não está no catálogo, desde 30/10/2026); vale a última de cada contagem e linha",
         _d(data=("id", "data_id (o dia de Brasília da decisão; decidida_em, a hora em UTC)"),
            usina=("id", "usina_id + usina_ligada_por (o almoxarifado da contagem, id_almoxarifado, só pela de-para do "
                         "Fracttal; vazio quando não liga)"),
            pessoa=("id", "pessoa_id + pessoa_hmac (quem decidiu)"),
            equipamento=("prop", "id_item (a peça escolhida) e codigo_criado (a peça nova que o PCM cadastrou no "
                                 "Fracttal)")),
         tipo="sem_medida", chave=("decidida_em", "contagem_id", "chave_linha"), estado="conformado",
         conformado_em=f"{fato_inventario.LIVRO} · {fato_inventario.ABA_CURADORIA}",
         fontes=(f"{fato_inventario.LIVRO} · {fato_inventario.ABA_CURADORIA}",),
         janela_origem="o Nexus é a fonte (só acrescenta; vale a última decisão de cada contagem e linha)",
         observacao="contagem_id + chave_linha (o \"ID da linha\" do livro de contagens do App) identificam a linha. A "
                    "descrição e a foto da peça fora do catálogo ficam só no livro do App. O motivo do PCM (texto livre) "
                    "vai só em dados_cifrados; a pessoa como pessoa_id e pessoa_hmac (24 hexadecimais), nunca nome nem "
                    "e-mail"),
    # a declaração do técnico sobre o almoxarifado da usina (23/11/2026; o PCM: "quando o técnico botar que não tem
    # almoxarifado, mostra aqui para mim no inventário"): o App grava, o PCM confirma no Inventário. Registrado ANTES de o App
    # publicar (o contrato fechado com o App de Campo no mesmo dia): o livro novo não pode aparecer como "novo" no radar
    Fato("declaracao_almox_usina_app", "Declaração do técnico sobre o almoxarifado da usina", "pcm",
         f"{almoxarifado.LIVRO_DECLARACOES} · {almoxarifado.ABA_DECLARACOES}",
         "1 linha = 1 declaração de 1 técnico no App de que a usina não tem almoxarifado ou compartilha o de outra usina "
         "do mesmo cliente; vale a última de cada usina",
         _d(data=("cod", "Declarada em (a hora do servidor do App, UTC; Hora do celular, a do aparelho)"),
            usina=("nome", "Usina e Usina dona (o nome do local no Fracttal, o mesmo do nexus_almoxarifado_usinas)"),
            pessoa=("hmac", "Técnico (HMAC)")),
         tipo="sem_medida", chave=("ID da declaração",),
         fontes=(f"{almoxarifado.LIVRO_DECLARACOES} · {almoxarifado.ABA_DECLARACOES}",),
         janela_origem="o App é a fonte (só acrescenta)",
         observacao="colunas ID da declaração, Declarada em, Hora do celular, Usina, Situação (sem_almoxarifado ou "
                    "compartilha), Usina dona (só no compartilha), Técnico (HMAC), ID da contagem e ID do almoxarifado (de "
                    "onde saiu, quando saiu de uma contagem), Observação (até 300 caracteres) e Versão do App. A declaração "
                    "não muda nada sozinha (Levi, 23/11/2026): não tira a cobrança do App nem dá pontos; o PCM confirma ou "
                    "marca Próprio em Usinas e almoxarifados (o fato decisao_almox_usina), e a que o PCM decidiu depois sai "
                    "da lista do Inventário. A dona o App escolhe na dim_usina_cliente do nexus_almoxarifado_usinas. Sem "
                    "nome nem e-mail (o técnico só pelo HMAC)"),
    # o almoxarifado de cada usina (12/11/2026; o PCM: "Algumas usinas não tem almoxarifado ou compartilham os almoxarifados";
    # o Levi: "Passa para o cadastro do nexus"): a dimensão `dim_almoxarifado_usina` é o contrato com o App (a usina marcada), e
    # este é o histórico das marcações, como o das decisões de setor
    Fato("decisao_almox_usina", "Almoxarifado de cada usina (as marcações do PCM)", "pcm",
         f"{almox_usinas.LIVRO} · {almox_usinas.ABA_DECISAO}",
         "1 linha = 1 decisão do PCM de marcar 1 usina (sem almoxarifado, compartilha o almoxarifado da usina dona ou "
         "próprio) ou de desmarcá-la; vale a última de cada usina",
         _d(data=("id", "data_id (o dia de Brasília da decisão; decidida_em, a hora em UTC)"),
            usina=("id", "usina_id (escolhida na lista das usinas do cadastro com o local no Fracttal) + usina_dona_id "
                         "(a dona, só em compartilha)"),
            pessoa=("hmac", "pessoa_hmac (quem marcou, o codigo_da_pessoa; vazio pela senha de administrador)")),
         tipo="sem_medida", chave=("decidida_em", "usina_id"),
         fontes=(f"{almox_usinas.LIVRO} · {almox_usinas.ABA_DECISAO}",),
         janela_origem="o Nexus é a fonte (só acrescenta; a marcação de hoje de cada usina está na dim_almoxarifado_usina "
                       "do mesmo livro)",
         observacao="situacao é uma das três da dominios.SITUACAO_ALMOX_USINA ou desmarcada; cliente_por diz por onde o "
                    "mesmo cliente da dona foi conferido (o cadastro do Nexus ou o 1º nó do local no Fracttal). A "
                    "dim_almoxarifado_usina (o contrato com o App v343: usina_id, usina = o nome do local no Fracttal, "
                    "situacao, usina_dona_id e usina_dona só em compartilha, atualizado_em, pessoa_hmac) tem 1 linha por "
                    "usina marcada, e desmarcar a tira. Nada de nome de pessoa nem e-mail (regra 8)"),
    Fato("geracao_usina_dia", "Geração diária por usina", "performance",
         "bd_thopen · bd_performance (1 aba por usina)", geracao.GRAO_USINA,
         _d(data=("id", "data_id"),
            usina=("id", "usina_id pelo de-para 'BD_Thopen · aba' / 'BD_Performance · aba' (vazio = usina_motivo)")),
         tipo=geracao.TIPO, chave=geracao.CHAVE_USINA, medidas=_m(geracao.MEDIDAS_USINA),
         fontes=("bd_thopen · 1 aba por usina", "bd_performance · 1 aba por usina"),
         estado="conformado", conformado_em="nexus_geracao · fato_geracao_usina_dia",
         observacao="produto dos BDs, que seguem a fonte: grava depois de cada subida do bd_thopen ou do bd_performance "
                    "(decisão 8 do Levi, 11/10/2026: de-para das abas publicado, teto = potência × 24 h, IPOA do "
                    "bd_performance só o DEF). Aba que perde dias recusa a gravação. Os 3 agregados do inversor × dia "
                    "não se somam com ele. Cada dia da usina vem de UMA fonte (VIGENCIA_DA_FONTE, 16/12/2026): o dia "
                    "fora da vigência fica sem usina, com o motivo"),
    Fato("geracao_inversor_dia", "Geração diária por inversor", "performance",
         "bd_thopen · bd_performance (1 aba por usina)", geracao.GRAO_INVERSOR,
         _d(data=("id", "data_id"), usina=("id", "usina_id (o da aba)"),
            equipamento=("id", "equipamento_id pelo apelido 'BD_* · coluna'")),
         tipo=geracao.TIPO, chave=geracao.CHAVE_INVERSOR, medidas=_m(geracao.MEDIDAS_INVERSOR),
         fontes=("bd_thopen · 1 aba por usina", "bd_performance · 1 aba por usina"), estado="conformado", conformado_em="nexus_geracao_inversor_AAAA_MM · fato_geracao_inversor_dia",
         observacao="~700 mil linhas (29 a 36 MB de xlsx) não cabiam em troca integral: um livro por mês, nexus_geracao_inversor_AAAA_MM (decisão 8 do Levi, 11/10/2026), e só o mês que mudou é regravado"),
    Fato("geracao_thopen", "Geração diária (Thopen)", "performance", "bd_thopen · 1 aba por usina",
         "1 linha = usina × dia",
         _d(data=("cod", "Data"), usina=("nome", "Usina (aba)"), equipamento=("largo", "SKID 1…, Inversor 1.1…")),
         tipo="snapshot_periodico", chave=("aba", "Data"), estado="parte",
         parte_de=("geracao_usina_dia", "geracao_inversor_dia"),
         observacao="desde 08/10 vira linhas (regra 1: fonte larga vira linhas antes de entrar)"),
    Fato("geracao_demais", "Geração diária (demais)", "performance", "bd_performance · 1 aba por usina",
         "1 linha = usina × dia",
         _d(data=("cod", "Data"), usina=("nome", "aba: nome da usina em 43, código em 10"),
            equipamento=("largo", "Inversor 1.1…")),
         tipo="snapshot_periodico", chave=("aba", "Data"), estado="parte",
         parte_de=("geracao_usina_dia", "geracao_inversor_dia"),
         observacao="até 08/10 o catálogo dizia 'aba = código (MAB100)': vale em 10 das 53 abas de geração. Desde "
                    "08/10 a aba liga pelo de-para 'BD_Performance · aba' (o Código Fractal da Info Geral)"),
    Fato("meta_mensal", "Meta e histórico mensal", "performance", "bd_thopen · Dados Mensais, Historico",
         "1 linha = usina × mês", _d(data=("cod", "Mês"), usina=("nome", "Usina")),
         tipo="snapshot_periodico", chave=("Usina", "Mês"),
         medidas=_m((("meta_kwh", "kWh", "aditiva"), ("pr_pct", "%", "nao"), ("ipoa_meta_kwh_m2", "kWh/m²", "semi"))),
         fontes=("bd_thopen · Dados Mensais", "bd_thopen · Historico")),
    # plant_id no FIM das abas de episódio (08/10/2026, Operação no Mês do Dashboard Thopen): pelo nome, a Brodowski
    # junta os dois cadastros dela na API PV (uma metade com 52 trackers parados, a outra com 51) e dá 52 trackers em
    # vez de 103. Por isso a chave dos episódios é pelo plant_id: pelo nome, a do tracker repetia (medido nos pacotes
    # do PC em 08/10: 243 chaves em setembro e 132 em outubro, Brodowski, Fernandópolis, Barretos, Assis; pelo
    # plant_id, 0). O strings_inversor_dia agrega usina × inversor × dia e continua sem plant_id.
    # Campo novo vazio é NÃO MEDIDO (mês montado antes do deploy da plataforma; a janela está em nexus/dados/CLAUDE.md,
    # "Falhas da plataforma com plant_id"): lido como 0, viraria o "nenhum tracker parou com a usina comunicando" ou o
    # "nenhuma usina monitorada" que o spec da Operação no Mês manda barrar
    # GR-2 (auditoria 08/10): um registro só para dois grãos; virou fonte dos dois fatos abaixo, sem apagar a história
    Fato("falha_string", "Falha de string", "performance",
         "falhas_performance · strings_episodios, strings_inversor_dia", "1 linha = 1 episódio · inversor × dia",
         _d(data=("cod", "saiu / dia"), usina=("cod", "plant_id nos episódios (08/10/2026); usina em nome"),
            cliente=("nome", "cliente"), equipamento=("nome", "inversor, string")),
         tipo="snapshot_acumulado", estado="parte", parte_de=("falha_string_episodio", "falha_string_inversor_dia"),
         observacao="até 08/10 um registro só para dois grãos (GR-2): episódio e inversor × dia são dois fatos"),
    Fato("falha_string_episodio", "Falha de string (episódio)", "performance", "falhas_performance · strings_episodios",
         "1 linha = 1 episódio de string fora (saiu → voltou)",
         _d(data=("cod", "saiu"), usina=("cod", "plant_id nos episódios (08/10/2026); usina em nome"),
            cliente=("nome", "cliente"), equipamento=("nome", "inversor, string")),
         tipo="snapshot_acumulado", chave=("fonte", "plant_id", "inversor", "string", "saiu"),
         medidas=_m((("perda_kwh", "kWh", "aditiva"),)), fontes=("falhas_performance · strings_episodios",),
         observacao="o episódio aberto muda até voltar (foto acumulada). plant_id em todo mês publicado (o pacote do "
                    "mês já o trazia)"),
    Fato("falha_string_inversor_dia", "Falha de string (inversor × dia)", "performance",
         "falhas_performance · strings_inversor_dia", "1 linha = 1 inversor × 1 dia com string fora",
         _d(data=("cod", "dia"), usina=("nome", "usina (+ fonte)"), cliente=("nome", "cliente"),
            equipamento=("nome", "inversor")),
         tipo="snapshot_periodico", chave=("fonte", "usina", "inversor", "dia"),
         medidas=_m((("perda_kwh", "kWh", "aditiva"),)), fontes=("falhas_performance · strings_inversor_dia",),
         observacao="agrega usina × inversor × dia e continua sem plant_id (liga só pelo nome)"),
    Fato("falha_tracker", "Falha de tracker", "performance", "falhas_performance · trackers_episodios",
         "1 linha = 1 episódio",
         _d(data=("cod", "parou"), usina=("cod", "plant_id da fonte (08/10/2026); usina em nome"),
            cliente=("nome", "cliente"), equipamento=("nome", "tracker, inversor")),
         tipo="snapshot_acumulado", chave=("fonte", "plant_id", "tracker", "parou"),
         medidas=_m((("perda_kwh", "kWh", "aditiva"), ("duracao_min", "min", "aditiva"))),
         fontes=("falhas_performance · trackers_episodios",),
         observacao="dias_comunicou: dias do episódio, no mês, em que a USINA (qualquer fonte e cadastro dela) leu "
                    "string ou gerou. dias_sem_prova: dias do episódio ainda não fechados e sem prova (volta a 0 quando "
                    "o dia fecha). Vazio = não medido, nunca 0"),
    # tracker × dia (08/10/2026, revisão da tarde: a análise de performance pediu a tabela do Diário por dia). Grão
    # diferente do episódio:
    # outro fato (regra 1, como a falha de string), e o falha_tracker fica com o id dele
    Fato("falha_tracker_dia", "Falha de tracker (usina × dia)", "performance", "falhas_performance · trackers_dia",
         "1 linha = 1 usina × fonte × plant_id × 1 dia com tracker parado e a usina comunicando",
         _d(data=("cod", "dia"), usina=("cod", "plant_id da fonte; usina em nome"), cliente=("nome", "cliente"),
            equipamento=("nome", "trackers (lista)")),
         tipo="snapshot_periodico", chave=("fonte", "plant_id", "dia"), fontes=("falhas_performance · trackers_dia",),
         # na fonte a coluna é qtd; conformada vira trackers_qtd. Soma entre plant_id e usinas no mesmo dia; no tempo dá
         # tracker × dia, e não trackers distintos (o card do Dashboard Thopen conta os distintos pela lista)
         medidas=_m((("trackers_qtd", "qtd", "semi"),)),
         observacao="comunicou: 'sim' (a usina leu string ou gerou) ou 'sem prova' (dia corrente sem geração "
                    "fechada); o dia em que a usina não comunicou não entra. Trackers distintos no mês pela lista, "
                    "nunca pela soma da qtd"),
    # Levi, 08/10/2026: usina sem linha nos episódios não é "usina sem falha" — pode ser usina que a plataforma nem
    # mede. Sem esta aba, o card do Dashboard Thopen mostraria 0 onde o certo é "sem monitoramento"
    Fato("cobertura_falhas", "Cobertura do registro de falhas", "performance", "falhas_performance · cobertura",
         "1 linha = mês × fonte × plant_id (dias medidos de strings e de trackers)",
         _d(data=("cod", "mes"), usina=("cod", "plant_id da fonte; usina em nome"), cliente=("nome", "cliente")),
         tipo="snapshot_periodico", chave=("mes", "fonte", "plant_id"), fontes=("falhas_performance · cobertura",),
         # na fonte a coluna é dias_comunicou; conformada vira dias_comunicou_qtd (regra 3: unidade no nome). É da usina,
         # repetida em cada plant_id dela: não soma entre linhas
         medidas=_m((("dias_comunicou_qtd", "dias", "nao"),)),
         observacao="Separa 'sem falha' de 'sem monitoramento'. atualizacao.cobertura vazio = não medido; com número, "
                    "o plant_id sem linha = sem monitoramento. dias_comunicou é da USINA, repetido em cada plant_id "
                    "dela: não somar entre linhas"),
    # "Strings é OS" (Levi, 08/10/2026, revisão da tarde): a string do Dashboard Thopen vem da OS de recomposição do
    # Fracttal, pela data do evento, e não da régua de 2 h da plataforma. Outro processo (a ordem de serviço, não o
    # episódio medido): outro fato. 'texto' é a linha "Strings sem corrente: N (Ipv3, ...)" que o OS Creator escreve
    # nas observações; 'estimado' é a Grid completando as OS de outubro/2026 pelo monitoramento, sem tocar no Fracttal
    Fato("os_string", "OS de string", "performance", "falhas_performance · strings_os",
         "1 linha = 1 OS de recomposição de string do Fracttal com a data do evento no mês",
         _d(data=("cod", "data_evento (event_date do Fracttal, dia de Brasília)"),
            usina=("cod", "plant_id; usina em nome"), cliente=("nome", "cliente"),
            equipamento=("nome", "inversor; strings (lista)"), os=("cod", "os (dimensão degenerada)")),
         tipo="snapshot_acumulado", chave=("mes", "os"), fontes=("falhas_performance · strings_os",),
         # na fonte a coluna é qtd; conformada vira strings_qtd. A soma é strings × OS: a mesma string em duas OS conta
         # duas vezes (strings distintas saem da lista)
         medidas=_m((("strings_qtd", "qtd", "aditiva"),)),
         observacao="origem: texto, citadas, estimado ou sem_quantidade. Sem quantidade = qtd vazio, nunca 0. A OS "
                    "muda até fechar (status; a quantidade escrita depois troca a origem)"),
    # Rodada 4 do Dashboard Thopen (Levi, 09/10/2026): a coluna Disp (%) da tabela do Diário "calculada pelo Fracttal, da
    # mesma forma que calculamos pelo gerencial da plataforma". A plataforma publica o diário do índice do Gerencial ›
    # Disponibilidade (frac_disp_index.json), sem chamada nova ao Fracttal; o dia sem OS vem escrito (100 e 0 h). Desde
    # 15/10/2026 (Levi): de 10/2026 em diante só as OS do Fracttal, isolada da geração; setembro para trás, a
    # "Disponibilidade Usina (%)" do BD_Thopen, só as usinas da Thopen
    Fato("disponibilidade_dia", "Disponibilidade da usina por dia (Gerencial)", "performance",
         "falhas_performance · disponibilidade_dia",
         "1 linha = 1 usina do catálogo do Gerencial × 1 dia fechado do mês",
         _d(data=("cod", "dia"), usina=("nome", "usina (nome do Gerencial); usina_fracttal liga pelo de_para "
                                                "(Fracttal · Classificação 1)"),
            cliente=("nome", "cliente")),
         tipo="snapshot_periodico", chave=("mes", "dia", "usina"), fontes=("falhas_performance · disponibilidade_dia",),
         # na fonte: disp (%) e h_perdidas (horas equivalentes das OS, ponderadas pela potência). A % não soma; as horas
         # somam no tempo de uma usina, não entre usinas
         medidas=_m((("disp_pct", "%", "nao"), ("indisponibilidade_min", "min", "semi"))),
         janela_origem="o mês corrente e o anterior (o índice do Gerencial); mês que sai fica como foi publicado",
         observacao="disp = 100·(1 − h_perdidas/12); o 5080 calcula pelas horas (o disp de 1 casa desviava a média do "
                    "mês). De 10/2026 em diante só as OS do Fracttal (a geração não entra), e a Thopen, desde "
                    "29/10/2026, pelas normalizações do COS (nexus_cos_normalizacoes); setembro para trás, a "
                    "Disponibilidade Usina (%) do BD_Thopen, só a Thopen. Um site do Fracttal pode ser de duas usinas "
                    "(Aparecida do Taboado 1 e 2): ligar pelo nome primeiro"),
    Fato("parada_tracker", "Parada de tracker", "performance", "plataforma_series · trk_eventos",
         "1 linha = 1 parada", _d(data=("cod", "dia"), usina=("cod", "plant_id da fonte"),
                                  equipamento=("nome", "tracker")),
         tipo="transacao", chave=("plant_id", "tracker", "parada"), medidas=_m((("duracao_min", "min", "aditiva"),)),
         fontes=("plataforma_series · trk_eventos",)),
    # ── Gêmeo digital ──────────────────────────────────────────────────────────────────────────────────────────
    Fato("perda_equipamento", "Perda por equipamento", "performance",
         "gemeo_digital · perda_dia, cascata_dia, evento", "1 linha = usina × dia × equipamento × parcela",
         _d(data=("cod", "dia"), usina=("prop", "usina (25, do gêmeo)"),
            equipamento=("prop", "equipamento (9.918 + apelidos)")),
         tipo="snapshot_periodico", chave=("usina", "dia", "equipamento", "parcela"),
         medidas=_m((("perda_kwh", "kWh", "aditiva"),)), fontes=("gemeo_digital · perda_dia",), estado="aposentado",
         # 07/12/2026: o gêmeo deixou de publicar a perda_dia, a cascata_dia e o evento no workbook (a perda_dia inteira de
         # hora em hora ia a ~1,6 milhão de versões por dia no banco da API, o que encheu o disco em 05/12; Levi: "eu nem
         # uso"). A aba fica como estava em 07/12: o dado daqui para a frente está só no gêmeo
         observacao="o tracker e o inversor do gêmeo já têm apelido na dimensão de equipamento (Gêmeo · equipamento). "
                    "PARADO em 07/12/2026: o gêmeo deixou de publicar a perda_dia no workbook (gemeo/config.toml, "
                    "[publicar] abas); os dias depois disso estão só no gêmeo"),
    # ── Meta do mês por usina (Gerencial da plataforma) ────────────────────────────────────────────────────────────
    # Visão do responsável (12/10/2026, Levi: "construa a visão dos responsáveis da usina!"): a meta do mês de cada usina
    # sai do Gerencial da plataforma, a MESMA conta da Visão gerencial (`_gerencial_payload`), publicada pelo worker do
    # servidor de hora em hora e só quando muda (plataforma/gerencial_publicar.py). O Nexus só lê (Campo · App > Visão
    # do responsável), ligando o nome à usina do cadastro na hora.
    Fato("meta_usina_mes", "Meta do mês por usina (Gerencial)", "performance",
         "nexus_performance · fato_meta_usina_mes",
         "1 linha = 1 usina do Gerencial (a aba do BD ou a carteira do banco da Thopen) × 1 mês",
         _d(data=("cod", "mes_id (AAAAMM)"),
            usina=("nome", "usina (nome do Gerencial); a Visão do responsável liga pelo de_para das abas (BD_Thopen · "
                           "aba, BD_Performance · aba e as duas de cadastro) e, sem ele, pelo nome do cadastro"),
            cliente=("nome", "cliente, carteira")),
         tipo="snapshot_acumulado", chave=("mes_id", "usina"),
         medidas=_m((("prod_kwh", "kWh", "aditiva"), ("meta_kwh", "kWh", "aditiva"), ("atingimento_pct", "%", "nao"),
                     ("pr_pct", "%", "nao"), ("pr_meta_pct", "%", "nao"), ("ipoa_kwh_m2", "kWh/m²", "semi"),
                     ("ipoa_meta_kwh_m2", "kWh/m²", "semi"), ("dias_cobertos_qtd", "qtd", "nao"),
                     ("dias_mes_qtd", "qtd", "nao"), ("meta_dias_qtd", "qtd", "nao"), ("full_om", "1/0", "nao"))),
         fontes=("nexus_performance · fato_meta_usina_mes",),
         janela_origem="os meses publicados desde 10/2026: o corrente se refaz de hora em hora e o anterior até o dia "
                       "5; os outros ficam como foram publicados",
         observacao="a meta é a do mês até os dias cobertos (o Gerencial prorrateia: atingimento = produção ÷ meta). "
                    "fonte = de onde veio a produção (pg = banco da Thopen, bd = BD_Performance); meta_fonte = de onde "
                    "veio a meta (BD_Thopen, Info Mensal ou o P50 anual ÷ 12). A energia vai em kWh (o Gerencial mostra "
                    "MWh com 1 casa). O motivo do PR sem confiança (texto) fica de fora (regra 8). Grava só o worker do "
                    "servidor (Linux); GER_PUBLICAR=1 força numa máquina. Desde 18/10/2026 a coluna `anomalia` (no fim, "
                    "depois de meta_fonte): códigos de `dominios.ANOMALIA_META`, separados por vírgula: meta_baixa e "
                    "meta_alta (a meta do mês fora de 2 a 8 kWh por kWp por dia) e geracao_impossivel (dia tirado da "
                    "conta pelo filtro de geração acima da potência × 12 h); vazia = normal; só sinaliza, o número não "
                    "muda (a Visão do responsável diz que o dado pode estar errado)"),
    # o PR e a disponibilidade de cada usina em cada mês, com e sem o expurgo do contrato, já calculados (27/11/2026, Levi,
    # na aba Indicadores dos contratos: "Pode até criar um book sobre isso para você não ficar carregando, calculando toda
    # vez que abre"): derivado no Nexus da conta da Visão gerencial (nexus/comando/kpi_mes.py)
    # 28/11/2026 (Levi: o expurgo "é pelo SLA de religamento [...] Se não for, aí você deixa calculado automático, mas bota
    # assim para em análise"): cada parada com o prazo do contrato e a situação, derivada no Nexus; e a decisão de cada uma
    Fato("parada_religamento", "Parada de usina com o prazo de religamento do contrato", "comando",
         "derivado no Nexus das paradas da planilha de Tickets e do COS (nexus/comando/relatorio_kpi.py)",
         "1 linha = 1 parada de 1 equipamento de 1 usina (a da planilha de Tickets até 30/09/2026; a do COS desde "
         "01/10/2026)",
         _d(data=("id", "data_id_inicio (o dia de Brasília em que a parada começou)"),
            usina=("id", "usina_id (o COS já traz ligada; a planilha, pelo de-para do nome)"),
            cliente=("cod", "cliente (o nome do cadastro)"),
            equipamento=("cod", "equipamento (o nome da aba Equipamentos do bd_performance: ufv, inversor x.y, ug nn)")),
         tipo="snapshot_periodico", chave=("parada_id",),
         medidas=_m((("peso_pct", "%", "nao"), ("duracao_sol_min", "min", "aditiva"), ("prazo_min", "min", "nao"),
                     ("contra_grid_min", "min", "aditiva"), ("aberta", "1/0", "aditiva"), ("em_analise", "1/0", "aditiva"),
                     ("regra_padrao", "1/0", "aditiva"), ("energia_expurgada_kwh", "kWh", "aditiva"),
                     ("energia_contra_kwh", "kWh", "aditiva"))),
         fontes=("tickets_performance · Desligamentos", "nexus_cos_normalizacoes · fato_normalizacao",
                 "nexus_paradas_decisoes · dim_prazo_religamento", "nexus_paradas_decisoes · fato_validacao_parada"),
         janela_origem="a planilha de Tickets de 01/2026 a 14/09/2026 (no banco ela parou ali) e o COS desde 01/10/2026",
         estado="conformado", conformado_em="nexus_paradas · fato_parada_religamento",
         observacao="classe: queda (a usina desligada, que se religa), equipamento, manutencao ou rede (a falta de "
                    "energia da concessionária, que sai sempre); a falha de comunicação não é parada. situacao: rede, "
                    "no_prazo, fora ou aberta, pelo prazo do contrato no nível que o peso atinge, contado na janela "
                    "do contrato. contra_grid_min = as horas de sol DEPOIS do prazo × o peso (a parada no prazo, a "
                    "rede e a decisão 'nao' dão 0; 'sim' dá a parada inteira). em_analise = fora do prazo ou sem fim, "
                    "sem decisão. A decisão vem da tela Em análise ou da coluna 'Responsabilidade da Grid Co.?' da "
                    "planilha (decisao_origem). peso_pct vazio = a potência do equipamento não achada: a parada fica "
                    "fora da conta do mês (a potência vem da aba Equipamentos do bd_performance, que é apoio). O texto da "
                    "ocorrência fica na fonte (regra 8). Foto da hora: troca inteira"),
    Fato("validacao_parada", "Decisão sobre uma parada: é ou não culpa da Grid", "comando",
         "nexus_paradas_decisoes · fato_validacao_parada",
         "1 linha = 1 decisão de 1 pessoa sobre 1 parada (é ou não culpa da Grid)",
         _d(data=("id", "data_id_decisao (o dia de Brasília da decisão); data_id_parada (o dia em que a parada começou)"),
            usina=("id", "usina_id (a da parada)"),
            pessoa=("cod", "pessoa_hmac (o código do e-mail de quem decidiu)")),
         tipo="sem_medida", chave=("validacao_id",), fontes=("nexus_paradas_decisoes · fato_validacao_parada",),
         janela_origem="o Nexus é a fonte",
         estado="conformado", conformado_em="nexus_paradas_decisoes · fato_validacao_parada",
         observacao="decisao: sim (a parada inteira conta contra a Grid), nao (nada conta) ou parcial (só o que passou do "
                    "prazo); causa: lista fechada (rede, furto, cliente, fabricante, forca_maior, grid, prazo, outro), "
                    "sem texto livre. Vale a mais nova de cada parada_id. origem: tela (Em análise). Só acrescenta"),
    Fato("kpi_usina_mes", "PR e disponibilidade da usina no mês, com e sem o expurgo", "comando",
         "derivado no Nexus da conta da Visão gerencial (nexus/comando/kpi_mes.py, gerencial.montar + expurgos.aplicar)",
         "1 linha = 1 usina × 1 mês (o PR e a disponibilidade do mês, com e sem o expurgo do contrato)",
         _d(data=("id", "data_id_mes (o dia 1º do mês, AAAAMM01)"),
            usina=("id", "usina_id (a do cadastro, que a Visão gerencial já traz ligada)"),
            cliente=("cod", "cliente (o nome do cliente na Visão gerencial)")),
         tipo="snapshot_periodico", chave=("kpi_id",),
         medidas=_m((("pr_pct", "%", "nao"), ("pr_exp_pct", "%", "nao"),
                     ("disp_pct", "%", "nao"), ("disp_exp_pct", "%", "nao"), ("prod_kwh", "kWh", "aditiva"),
                     ("meta_kwh", "kWh", "aditiva"), ("mes_fechado", "1/0", "nao"), ("pr_prev_pct", "%", "nao"))),
         fontes=("nexus_performance · fato_meta_usina_mes", "falhas_performance · disponibilidade_dia",
                 "nexus_cos_normalizacoes · fato_normalizacao", "nexus_geracao · fato_geracao_usina_dia",
                 "nexus_relatorios_emitidos · fato_relatorio_usina_mes"),
         janela_origem="desde 10/2026 pela Visão gerencial e, antes disso, pelo histórico das BDs (desde 01/2025); o mês "
                       "fechado fica como foi gravado",
         estado="conformado", conformado_em="nexus_kpi_usina_mes · fato_kpi_usina_mes",
         observacao="a mesma conta da Visão gerencial e do Comando (o com_expurgo: a queda da rede e a limitação imposta "
                    "saem da conta; o PR expurgado = pr × (prod + E) ÷ prod). Sem expurgo no mês, o expurgado repete o "
                    "bruto. O PR acima de 100% é leitura errada e fica vazio. O contrato pondera pela potencia_kwp (a "
                    "potência da usina no mês, atributo da linha e peso da média, não medida; não "
                    "somar PR nem disponibilidade entre usinas). O mês fechado congela no dia 11 do seguinte (o Thopen "
                    "fecha no dia 10): depois disso a linha do banco não muda; antes, cada volta a troca. A linha do "
                    "banco que não veio na conta fica (o livro não encolhe). O texto do expurgo fica na conta viva "
                    "(regra 8). kpi_id = <usina_id>-<AAAAMM>. fonte = visao gerencial ou historico bd: o mês antes de "
                    "10/2026 vem do fato_geracao_usina_dia (o PR pela energia ÷ irradiação × a potência da Performance, só "
                    "na usina em que essa conta bate com o PR da Performance nos meses em comum; a disponibilidade da BD; "
                    "a disponibilidade expurgada vazia), gravado uma vez. Desde 02/12/2026 a conta do relatório (fonte = "
                    "relatorio de performance, com o SLA de religamento) vai a 2025, e o PR expurgado da Thopen e do "
                    "histórico vem do SLA pela geração média da usina (pr × (1 + horas de sol que saem × peso ÷ (12 h × "
                    "dias))), refeito a cada volta; vazio antes da 1ª parada registrada da usina. Desde 03/12/2026, nos "
                    "meses do pacote dos relatórios emitidos (jan–out/2026), a usina dele vem do relatório emitido com os "
                    "ajustes da gestão (fonte = relatorio emitido; pr_exp_pct = a Performance GRID, disp_exp_pct = a "
                    "conforme o contrato, pr_prev_pct = a Performance prevista, sinal_etm = o código da sinalização da "
                    "ETM); a excluída pela gestão é fonte = fora do calculo e a do mesmo cliente sem relatório, sem "
                    "relatorio emitido, as duas sem número"),
    # Os indicadores dos relatórios emitidos aos clientes em 2026 (03/12/2026; Levi, com o pacote R00 da Gestão O&M: "Até
    # novembro utiliza o que está nesse pacote aqui"): a fonte oficial de jan–out/2026, com as decisões da gestão por cima
    Fato("relatorio_usina_mes", "Indicadores da usina no mês, do relatório emitido ao cliente", "comando",
         "o pacote dos indicadores de 2026 da Gestão O&M (os relatórios emitidos, fora do repositório), pela "
         "ferramentas/indicadores_emitidos.py",
         "1 linha = 1 usina × 1 mês do relatório emitido ao cliente (jan/26 de Athon e Axis: a base interna)",
         _d(data=("id", "data_id_mes (o dia 1º do mês, AAAAMM01)"),
            usina=("id", "usina_id (o de-para e o nome, só entre as usinas do mesmo cliente)"),
            cliente=("cod", "cliente (o nome no pacote)")),
         tipo="snapshot_periodico", chave=("emitido_id",),
         medidas=_m((("geracao_kwh", "kWh", "aditiva"), ("meta_kwh", "kWh", "aditiva"), ("disp_ufv_pct", "%", "nao"),
                     ("disp_grid_pct", "%", "nao"), ("pr_ufv_pct", "%", "nao"), ("pr_meta_pct", "%", "nao"),
                     ("pr_grid_pct", "%", "nao"), ("ipoa_kwh_m2", "kWh/m²", "semi"), ("ipoa_meta_kwh_m2", "kWh/m²", "semi"))),
         fontes=("pacote dos indicadores · Base_Indicadores_Performance_2026", "pacote dos indicadores · hist_thopen"),
         janela_origem="jan a out/2026 (os meses do documento de indicadores)",
         estado="conformado", conformado_em="nexus_relatorios_emitidos · fato_relatorio_usina_mes",
         observacao="o número como o relatório trouxe, ANTES dos ajustes da gestão (fato_ajuste_validado): a conta "
                    "(nexus/comando/relatorios_emitidos.py) aplica os dois. pr_ufv_pct = Performance real, pr_grid_pct = "
                    "Performance GRID (conforme as regras do contrato; vazio no relatório que não a traz), pr_meta_pct = "
                    "Performance prevista, disp_grid_pct = a disponibilidade conforme as regras do contrato. A potencia_kwp "
                    "é a do documento (§2 da especificação; a Thopen, a da carteira por usina), atributo e peso da média, "
                    "não medida. modelo = o modelo do relatório (novo, powerbi, powerbi_visual, antigo, thopen_html, "
                    "base_interna). sinal_relatorio = o que o relatório diz da ETM, em código. Duas linhas da Thopen que o "
                    "cadastro tem como uma usina entram somadas (os percentuais pela potência). A usina sem cadastro no "
                    "Nexus não entra (a Thopen fora do Full O&M fica só no bloco da carteira)"),
    Fato("ajuste_validado", "Ajuste dos indicadores validado pela gestão", "comando",
         "o pacote dos indicadores de 2026 da Gestão O&M (ajustes_validados), pela ferramentas/indicadores_emitidos.py",
         "1 linha = 1 decisão da gestão sobre os indicadores (uma exclusão, uma sinalização, um número fixado), na ordem "
         "em que se aplica",
         _d(data=("id", "data_id_ini e data_id_fim (AAAAMM01, o período); data_id_decisao (AAAAMMDD)"),
            usina=("id", "usina_ids (a lista dos usina_id, ou * = todas do cliente)"),
            cliente=("cod", "cliente (o nome no pacote)"), pessoa=("nao", "quem validou vai só cifrado (em dados_cifrados), sem pessoa_id")),
         tipo="sem_medida", chave=("ajuste_id",),
         fontes=("pacote dos indicadores · ajustes_validados",),
         estado="conformado", conformado_em="nexus_relatorios_emitidos · fato_ajuste_validado",
         observacao="a ordem (ajuste_id) importa: aplicados um a um, como no pacote. campo = excluir, flag (valor = o "
                    "código da sinalização), potencia (valor em kWp, para a usina inteira), disp, pr, prx, prm, ger, meta "
                    "(o número fixado; ger e meta em kWh), prx_real (a Performance GRID igual à real) e renomear (já "
                    "aplicado na carga: valor = a usina de destino); os outros (nota, meta, regra_*) só registram a "
                    "decisão. O motivo e quem validou vão juntos em dados_cifrados (JSON cifrado, amarrado à linha: podem trazer o contrato e o nome da pessoa). A Performance "
                    "prevista do contrato escrita no motivo (Anexo VI) virou um prm por usina na carga"),
    Fato("carteira_mes", "Indicadores da carteira no mês, como bloco (a Thopen)", "comando",
         "o pacote dos indicadores de 2026 da Gestão O&M (thopen_portfolio), pela ferramentas/indicadores_emitidos.py",
         "1 linha = 1 carteira que entra como bloco × 1 mês",
         _d(data=("id", "data_id_mes (AAAAMM01)"), cliente=("cod", "cliente (o nome no pacote)")),
         tipo="snapshot_periodico", chave=("carteira_id",),
         medidas=_m((("usinas_qtd", "qtd", "nao"), ("geracao_kwh", "kWh", "aditiva"), ("meta_kwh", "kWh", "aditiva"),
                     ("pr_pct", "%", "nao"), ("pr_grid_pct", "%", "nao"), ("pr_meta_pct", "%", "nao"),
                     ("disp_pct", "%", "nao"))),
         fontes=("pacote dos indicadores · thopen_portfolio",),
         janela_origem="jan a out/2026",
         estado="conformado", conformado_em="nexus_relatorios_emitidos · fato_carteira_mes",
         observacao="é esta série, e não a média das usinas, que o documento usa para a Thopen (medido na carga: a média "
                    "das usinas pela potência dava 3,6 pontos acima). disp_pct é a disponibilidade pura do relatório "
                    "consolidado; a conforme as regras do contrato é 100% por um ajuste da gestão. potencia_kwp = a da "
                    "carteira no mês (peso, não medida)"),
    # As janelas da Visão do responsável (12/10/2026, Levi: "PR ao clicar aparece um card (...) essa mesma visão do PAINEL
    # NOC > HISTÓRICO > PR > PR DIÁRIO EXPANDIDO"; a meta "com uma tabelinha de dia do mês, geração meta, geração real"):
    # o dia a dia do Gerencial (a geração que fecha no atingimento, 13/10/2026) com o POA e o PR do PR diário do Painel
    # NOC (`/api/g/diario`), publicado com a meta do mês pelo worker do servidor
    Fato("desempenho_usina_dia", "Desempenho da usina por dia (Gerencial e Painel NOC)", "performance",
         "nexus_performance · fato_desempenho_usina_dia",
         "1 linha = 1 usina do Gerencial × 1 dia que o Gerencial conta no atingimento (ou com PR no PR diário)",
         _d(data=("cod", "data_id (o dia; mes_id = AAAAMM)"),
            usina=("nome", "usina (nome do Gerencial); a Visão do responsável liga pelo de_para das abas e pelo nome do "
                           "cadastro, como a meta do mês")),
         tipo="snapshot_acumulado", chave=("mes_id", "usina", "data_id"),
         medidas=_m((("geracao_kwh", "kWh", "aditiva"), ("meta_kwh", "kWh", "aditiva"), ("ipoa_kwh_m2", "kWh/m²", "semi"),
                     ("ipoa_meta_kwh_m2", "kWh/m²", "semi"), ("pr_pct", "%", "nao"), ("pr_meta_pct", "%", "nao"))),
         fontes=("nexus_performance · fato_desempenho_usina_dia",),
         janela_origem="os meses publicados desde 10/2026 (o corrente de hora em hora; o anterior até o dia 5)",
         observacao="geracao_kwh = a geração do dia que o Gerencial conta no atingimento: a soma dos dias fecha no "
                    "prod do mês (vazio = dia só do PR diário, fora da conta); meta_kwh = a meta do mês ÷ os dias do mês "
                    "(a do Gerencial, sem arredondar); POA e PR = os do PR diário do Painel NOC (vazios no dia com POA até "
                    "0,3 na Thopen). Até 13/10/2026 a geração vinha do PR diário e a soma não fechava em 78 de 131 "
                    "usinas. Grava o worker do servidor junto com a meta do mês"),
    # O que formou a disponibilidade (12/10/2026, Levi: "Quero também que apareça todas as OSs listadas que formaram
    # aquele valor"): as OS da conta do Gerencial › Disponibilidade, publicadas com o diário pela plataforma. A perda de
    # cada linha é a da OS naquela usina desde 13/10/2026 (`kwh_usina` do índice da Disponibilidade): repartida pela
    # potência, a OS de duas usinas punha a perda na usina errada quando o teto de 100% pegava uma e não a outra (e, até
    # 15/10/2026, quando a geração desmentia o dia numa só)
    Fato("disponibilidade_os", "OS que formaram a disponibilidade (Gerencial)", "performance",
         "falhas_performance · disponibilidade_os",
         "1 linha = 1 OS da conta da disponibilidade × 1 usina do escopo dela, no mês",
         _d(data=("cod", "inicio, fim (hora de Brasília)"),
            usina=("nome", "usina (nome do Gerencial); usina_fracttal liga pelo de_para (Fracttal · Classificação 1)"),
            equipamento=("cod", "codigo_ativo"), os=("cod", "os")),
         tipo="snapshot_acumulado", chave=("mes", "os", "usina"),
         medidas=_m((("duracao_sol_min", "min", "aditiva"), ("perda_kwh", "kWh", "aditiva"))),
         fontes=("falhas_performance · disponibilidade_os",),
         janela_origem="o mês corrente e o anterior (o índice do Gerencial); mês que sai fica como foi publicado",
         observacao="tipo = o tipo da tarefa (Religamento, Religamento Remoto, Corretiva Emergencial); origem = queda ou "
                    "equipamento; escopo = usina inteira, cabine N ou inversor N.M; duracao_sol_min = as horas de sol "
                    "(06–18 h) da OS dentro do mês, as mesmas em cada usina dela; perda_kwh = a perda da OS naquela "
                    "usina pela régua do Gerencial (kWp afetado × horas de sol, sem a irradiação; só o Fracttal, a "
                    "geração não entra desde 15/10/2026): as linhas de uma usina somam a perda dela no Gerencial, e a "
                    "usina do escopo em que a OS não tem hora de sol fica com 0. Até 13/10/2026 era a perda da OS "
                    "repartida pela potência (setembro: 47.893 kWh na usina errada entre Rodrigues 1 e 2). Mês de "
                    "setembro para trás vem do BD_Thopen, sem OS: a aba fica sem linha. Sem a descrição nem quem "
                    "criou (regra 8)"),
    # A parcela de cada OS em cada dia (14/10/2026, Dashboard Thopen, Levi: "A partir de outubro quero os comentários 100%
    # OS Fracttal. Comentários e disponibilidade!"): sai da MESMA varredura da disponibilidade_dia (disponibilidade._varrer
    # da plataforma), por isso as linhas de uma usina num dia somam o h_perdidas dela. É o que o 5080 escreve no
    # comentário de cada dia. Registrado antes da 1ª gravação (nasce na 1ª volta do worker depois do deploy da plataforma)
    Fato("disponibilidade_os_dia", "Parcela de cada OS na disponibilidade do dia (Gerencial)", "performance",
         "falhas_performance · disponibilidade_os_dia",
         "1 linha = 1 OS da conta da disponibilidade × 1 usina × 1 dia em que ela tirou disponibilidade",
         _d(data=("cod", "dia; inicio, fim da OS (hora de Brasília)"),
            usina=("nome", "usina (nome do Gerencial); usina_fracttal liga pelo de_para (Fracttal · Classificação 1)"),
            os=("cod", "os")),
         tipo="snapshot_periodico", chave=("mes", "dia", "usina", "os"),
         # na fonte: h_perdidas (horas equivalentes da OS no dia). Somam entre as OS de uma usina no dia e no tempo de
         # uma usina, não entre usinas (a mesma regra da disponibilidade_dia)
         medidas=_m((("indisponibilidade_min", "min", "semi"),)),
         fontes=("falhas_performance · disponibilidade_os_dia",),
         janela_origem="o mês corrente e o anterior (o índice do Gerencial); mês que sai fica como foi publicado",
         observacao="h_perdidas = as horas equivalentes que a OS tirou da usina naquele dia (fração da potência × "
                    "horas de sol, 06–18 h), na mesma conta da disponibilidade_dia: somadas, as linhas de uma usina num "
                    "dia dão o h_perdidas dela, e a disponibilidade do dia é 100 × (1 − h ÷ 12). trechos = os horários "
                    "do dia em que a OS foi dona da perda (\"06:00-08:06; 10:55-12:05\"): a OS de cabine coberta por "
                    "uma de usina inteira só conta fora dela (até 15/10/2026 o dia que a geração desmentia também não "
                    "tinha linha; desde então a geração não entra). tipo, origem, escopo e kWp são os da OS naquela "
                    "usina. Sem a descrição nem quem criou (regra 8)"),
    # ── Tickets ────────────────────────────────────────────────────────────────────────────────────────────────
    Fato("ticket", "Ticket de performance", "chamados",
         "tickets_performance · Tickets de Performance, Trackers, Strings indisp", "1 linha = 1 ticket",
         # a usina NÃO sai da coluna "Código da usina" do ticket (12/11/2026): ela é fórmula na planilha e chega ao banco
         # como 0 (692 de 774 linhas; as outras 82, vazias). A chave é a coluna "Usina", que a aba "Base de dados - Usinas"
         # do mesmo livro troca pelo código, a chave do de-para "Tickets · Base de dados - Usinas": 692 de 774 ligam (89,4%);
         # 81 têm a usina fora daquela aba e 1 não tem usina
         _d(data=("cod", "Início da ocorrência"),
            usina=("cod", "Usina → o código pela aba Base de dados - Usinas do mesmo livro (a coluna Código da usina do "
                          "ticket é fórmula e vem 0 do banco)"), cliente=("nome", "Cliente"),
            pessoa=("nome", "Supervisor(a), Responsável"), equipamento=("nome", "Equipamento, Inversor, Tracker"),
            os=("cod", "N° OS")),
         tipo="snapshot_acumulado", chave=("ID",),
         medidas=_m((("indisponibilidade_min", "min", "aditiva"), ("impacto_kwh", "kWh", "aditiva"))),
         fontes=("tickets_performance · Tickets de Performance", "tickets_performance · Trackers",
                 "tickets_performance · Strings indisp"),
         observacao="o ID falta em 57 de 774 tickets; as abas Trackers e Strings indisp não têm ID; o livro não é "
                    "atualizado desde 14/09/2026 e tem nomes em claro (Supervisor(a), Responsável, Solicitante)"),
    # Chamados de garantia no banco (12/10/2026, Levi: "O nexus é um ambiente centralizado e precisamos ter os dados se
    # conversando!"): as OS de acompanhamento de chamado do Fracttal (o quadro Acompanhamento de chamados do OS Creator),
    # publicadas pelo Nexus de hora em hora (nexus/campo/chamados_acompanhamento.py). Quem só conta chamados (a Visão do
    # responsável) lê daqui; o quadro continua ao vivo (é nele que se escreve o ticket e se finaliza)
    Fato("chamado", "Chamado de garantia (OS de acompanhamento)", "chamados",
         "fora do banco: API REST do Fracttal (OS de acompanhamento de chamado, tarefa Administrativa)",
         fato_chamado.GRAO,
         _d(data=("id", "data_id_abertura, data_id_fim (dia de Brasília; a abertura da OS retroativa vem da nota, "
                        "abertura_por = nota)"),
            usina=("id", "usina_id (de-para do Fracttal pelo site da OS; código do ativo)"),
            equipamento=("id", "equipamento_id (o código do ativo na dimensão de equipamento)"),
            os=("cod", "os (o nº da OS de acompanhamento)")),
         tipo=fato_chamado.TIPO, chave=fato_chamado.CHAVE, medidas=_m(fato_chamado.MEDIDAS),
         fontes=_fontes(fato_chamado.FONTES), janela_origem=fato_chamado.JANELA_ORIGEM,
         estado="conformado", conformado_em="nexus_chamados · fato_chamado",
         observacao="situacao = aberto (em processo), verificacao ou concluido; cancelada fica fora, como no quadro. O "
                    "REST não traz a subtarefa do ticket (testado em 12/10/2026): 'aguardando ticket' × 'com o "
                    "fabricante' só no quadro. fabricante e componente saem da marca da nota (categorias), nunca a "
                    "nota; sem pessoa (regra 8). local_falha (10/12/2026): o escolhido na tela de Garantias, um ou "
                    "mais da lista fechada (dominios.LOCAL_FALHA); a sugestão pela nota não entra"),
    # os chamados em aberto para o App de Campo (08/11/2026, desenho "o chamado do tracker na ronda"): o tracker com chamado
    # aberto aparece na ronda só com o aviso. Foto de 10 em 10 min pelo servidor, da lista central de OS do OS Creator
    Fato("chamado_aberto", "Chamado de garantia em aberto (para o App de Campo)", "chamados",
         "fora do banco: a lista central de OS do OS Creator (Inspeção de garantia e OS de acompanhamento)",
         fato_chamado_aberto.GRAO,
         _d(data=("id", "data_id_inspecao (o dia de Brasília em que a Inspeção nasceu)"),
            usina=("id", "usina_id (o do ativo na dimensão de equipamento)"),
            equipamento=("id", "equipamento_id (o código do ativo na dimensão de equipamento)"),
            os=("cod", "inspecao_folio, adm_folio (o nº da Inspeção e o da OS de acompanhamento)")),
         tipo=fato_chamado_aberto.TIPO, chave=fato_chamado_aberto.CHAVE, medidas=_m(fato_chamado_aberto.MEDIDAS),
         fontes=_fontes(fato_chamado_aberto.FONTES), janela_origem=fato_chamado_aberto.JANELA_ORIGEM,
         estado="conformado", conformado_em="nexus_chamados_abertos · fato_chamado_aberto",
         observacao="coluna = aguardando_inspecao, chegaram ou ticket_aberto, na régua do quadro do Acompanhamento; vazia "
                    "quando o ticket não é conhecido agora (o REST não traz a subtarefa e a cópia do quadro passou de 2 "
                    "h). Cada linha e a atualizacao vão assinadas (HMAC, rótulo nexus:oscreator:chamados-app): o App só "
                    "aceita a assinada. Sem pessoa nem texto livre (regra 8). Ligado pelo Levi em 08/11/2026 "
                    "(nexus/torres/oscreator/chamados_abertos.py, LIGADO_PADRAO)"),
    # ── PCM ────────────────────────────────────────────────────────────────────────────────────────────────────
    Fato("programacao", "Programação semanal", "pcm", "fora do banco: banco_dados.json do PCM (GitHub público)",
         programacao.GRAO,
         _d(data=("id", "data_id_semana, data_id_programada (+ criação da OS, fim da execução)"),
            usina=("id", "usina_id (Classificação 1 do Fracttal; código)"),
            equipe=("id", "equipe_id (Equipe Cluster)"),
            pessoa=("id", "pessoa_id_tecnico, pessoa_id_responsavel (pelo nome, só de 1 pessoa)"),
            equipamento=("id", "equipamento_id"), os=("cod", "os")),
         tipo=programacao.TIPO, chave=programacao.CHAVE, medidas=_m(programacao.MEDIDAS),
         fontes=_fontes(programacao.FONTES), janela_origem=programacao.JANELA_ORIGEM,
         estado="conformado", conformado_em="nexus_programacao · fato_programacao",
         observacao="até 08/10: '1 linha = tarefa × semana'; o grão medido é o bloco de agenda. As linhas foraDoPlano "
                    "são execução, outro grão: ficam fora. Decisão 7 (08/10, o Levi quer as semanas antigas): a fonte "
                    "guarda 4 semanas, então a carga grava pela mescla por semana (troca só as semanas do arquivo) e "
                    "não grava com a leitura do banco vazia ou que falha; as semanas desde a W21 vieram do git do PCM "
                    "(carga única, ferramentas/carregar_programacao_historica.py). Usina e equipe são as ATUAIS do "
                    "ativo (o robô reescreve): a da época sai do usinas_historico"),
    # A programação ORIGINAL e as atividades fora do plano (15/12/2026): o pedido de uma ferramenta de acompanhamento do
    # PCM, feita por uma pessoa da Grid, que só lê o banco e compara o plano publicado com a execução e as extras
    Fato("programacao_original", "Programação original publicada", "pcm",
         "fora do banco: banco_dados.json do PCM (a versão de antes da segunda-feira de cada semana)",
         programacao_original.GRAO_ORIGINAL,
         _d(data=("id", "data_id_semana, data_id_programada (+ criação da OS)"),
            usina=("id", "usina_id (a do arquivo naquela versão)"), equipe=("id", "equipe_id (Equipe Cluster)"),
            pessoa=("id", "pessoa_id_tecnico, pessoa_id_responsavel (pelo nome, só de 1 pessoa)"),
            equipamento=("id", "equipamento_id"), os=("cod", "os")),
         tipo=programacao_original.TIPO_ORIGINAL, chave=programacao_original.CHAVE_ORIGINAL,
         medidas=_m(programacao_original.MEDIDAS_ORIGINAL), fontes=_fontes(programacao_original.FONTES_ORIGINAL),
         janela_origem=programacao.JANELA_ORIGEM, estado="conformado",
         conformado_em="nexus_programacao_original · fato_programacao_original",
         observacao="a original = a última versão do arquivo antes da segunda-feira 00:00 da semana (o Publicar e a "
                    "republicação antes de começar; a reprogramação da semana em curso fica fora). Provisória "
                    "(fechada = 0) até a segunda; fechada (1) não muda mais. A publicada depois de começar fica com a "
                    "1ª versão em que apareceu (versao_regra). Sem o status: a execução está no fato_programacao, "
                    "pelo mesmo programacao_id. Histórico desde a W21 pelo git do PCM "
                    "(ferramentas/carregar_programacao_original.py)"),
    Fato("fora_do_plano", "Atividade fora do plano da semana", "pcm",
         "fora do banco: banco_dados.json do PCM (as linhas foraDoPlano)", programacao_original.GRAO_FORA,
         _d(data=("id", "data_id_semana, data_id_execucao (+ criação da OS, fim da execução)"),
            usina=("id", "usina_id"), equipe=("id", "equipe_id (Equipe Cluster)"),
            pessoa=("id", "pessoa_id_tecnico, pessoa_id_responsavel (pelo nome, só de 1 pessoa)"),
            equipamento=("id", "equipamento_id"), os=("cod", "os")),
         tipo=programacao_original.TIPO_FORA, chave=programacao_original.CHAVE_FORA,
         medidas=_m(programacao_original.MEDIDAS_FORA), fontes=_fontes(programacao_original.FONTES_FORA),
         janela_origem=programacao.JANELA_ORIGEM, estado="conformado",
         conformado_em="nexus_programacao_fora_do_plano · fato_fora_do_plano",
         observacao="a tarefa finalizada no Fracttal que o robô do PCM acrescenta à semana fora do plano, no dia em "
                    "que acabou e com a duração real: execução, por isso fora do fato_programacao. Mescla por semana; "
                    "a semana do arquivo sem extra nenhuma não apaga as do banco (o arquivo degradado de 26/10)"),
    Fato("pendente_programacao", "Tarefa que não coube na programação", "pcm",
         "fora do banco: banco_dados.json do PCM (semanas[].pendentes, a versão de antes da virada)",
         programacao_original.GRAO_PENDENTE,
         _d(data=("id", "data_id_semana"), usina=("id", "usina_id"), equipe=("id", "equipe_id (Equipe Cluster)"),
            equipamento=("id", "equipamento_id (o código só vem desde outubro de 2026)"), os=("cod", "os")),
         tipo=programacao_original.TIPO_PENDENTE, chave=programacao_original.CHAVE_PENDENTE,
         medidas=_m(programacao_original.MEDIDAS_PENDENTE), fontes=_fontes(programacao_original.FONTES_PENDENTE),
         janela_origem=programacao.JANELA_ORIGEM, estado="conformado",
         conformado_em="nexus_programacao_pendentes · fato_pendente_programacao",
         observacao="o backlog que o motor do PCM não pôs na agenda publicada, com o porquê em código fechado "
                    "(nao_coube_codigo, programacao_original.NAO_COUBE_CODIGOS; 'outro' = texto novo do motor, "
                    "contado no relatório da carga); o texto do motor não entra. Congela na virada, como a original. Sem datas: a criação "
                    "e a programada da OS estão no fato_tarefa_os"),
    # As tarefas das OS do Fracttal lidas pelo próprio Nexus (18/10/2026, Levi: "pegando tudo do Fracttal ou Nexus, sem
    # fontes externas!"): o que o gestao_pcm.json do robô do PCM dava às telas, agora no banco, de hora em hora
    # (nexus/campo/tarefas_os.py). Registrado antes de existir: o livro nasce na 1ª gravação, depois do ensaio
    # O que foi feito em cada usina em cada mês, guardado depois que as fontes esquecem (18/11/2026, Levi, sobre o
    # prontuário por mês: "o que foi feito no ativo"; guardar o fechamento do mês: "Ok", "faça funcionar"). Registrado
    # antes da 1ª gravação
    Fato("atividade_usina_mes", "O que foi feito na usina no mês", "campo",
         "nexus_fatos (fechamento, ronda, PT) + nexus_os · fato_tarefa_os + nexus_chamados · fato_chamado",
         fato_atividade_mes.GRAO,
         _d(data=("id", "data_id_mes (o dia 1º do mês, AAAAMM01)"),
            usina=("id", "usina_id (a do fato de origem, já ligada lá)")),
         tipo=fato_atividade_mes.TIPO, chave=fato_atividade_mes.CHAVE, medidas=_m(fato_atividade_mes.MEDIDAS),
         fontes=_fontes(fato_atividade_mes.FONTES), janela_origem=fato_atividade_mes.JANELA_ORIGEM,
         estado="conformado", conformado_em="nexus_atividade_mes · fato_atividade_usina_mes",
         observacao="foto do mês por tipo de atividade: tarefas executadas (pelo tipo da OS, sem a devolvida), rondas "
                    "(pelo tipo), zeladoria (em dias), PT e chamados abertos e finalizados. O mês é recalculado "
                    "enquanto cabe inteiro nas fontes (o dia 1º a até 85 dias; elas guardam 90) e depois fica como foi "
                    "gravado; a linha de mês aberto que some da conta fica com zero (o fato não encolhe). Não grava "
                    "com fonte vazia nem com o fato do banco relido vazio"),
    Fato("tarefa_os", "Tarefa de OS do Fracttal", "pcm",
         "fora do banco: API REST do Fracttal (work_orders, uma linha por tarefa)", fato_tarefa_os.GRAO,
         _d(data=("id", "data_id_criacao, data_id_programada, data_id_fim (dia de Brasília)"),
            usina=("id", "usina_id (de-para do Fracttal pelo site da OS; código do ativo)"),
            equipamento=("id", "equipamento_id (o código do ativo na dimensão de equipamento)"),
            os=("cod", "os (o nº da OS) e fracttal_os_id (o id da OS no Fracttal, para abrir o card)")),
         tipo=fato_tarefa_os.TIPO, chave=fato_tarefa_os.CHAVE, medidas=_m(fato_tarefa_os.MEDIDAS),
         fontes=_fontes(fato_tarefa_os.FONTES), janela_origem=fato_tarefa_os.JANELA_ORIGEM,
         estado="conformado", conformado_em="nexus_os · fato_tarefa_os",
         observacao="foto de hora em hora do que está aberto (status 1 e 2) e da zeladoria feita em 90 dias; "
                    "cancelada fica fora. O nome da tarefa vira tarefa_chave (a mesma conta da programação e dos "
                    "motivos); o responsável da OS só vira do_backoffice (1/0, pelo HMAC do nome contra a lista do "
                    "PCM), nunca o nome (regra 8). Leitura do Fracttal incompleta não grava"),
    # As OS que os clientes abrem na FAMA (11/11/2026, Levi: "A ideia é não ficarmos criando e editando e sim
    # acompanhando"): a fase 1 é sombra (o Nexus lê, grava, liga as usinas e mostra; nada muda no campo). Registrado antes
    # da 1ª gravação, que é a do servidor (só ele tem as três chaves: nexus/dados/fama.py)
    Fato("os_fama", "OS do cliente pela FAMA", "pcm",
         "fora do banco: API da FAMA (rota da prestadora, a lista inteira das OS atribuídas à Grid)", fato_os_fama.GRAO,
         _d(data=("id", "data_id_criacao, data_id_prevista (expected_execution_date) e data_id_fim (dia de Brasília)"),
            usina=("id", "usina_id (só a ligação decidida em Base → Ligações entre bases, sistema FAMA · Projetos, "
                         "chave = o id do projeto; a proposta pelo nome não liga)"),
            os=("cod", "fama_os_id (o id da OS na FAMA) e fama_projeto_id (o projeto, em dim_projeto_fama)")),
         tipo=fato_os_fama.TIPO, chave=fato_os_fama.CHAVE, medidas=_m(fato_os_fama.MEDIDAS),
         fontes=_fontes(fato_os_fama.FONTES), janela_origem=fato_os_fama.JANELA_ORIGEM,
         estado="conformado", conformado_em=f"{fato_os_fama.LIVRO} · {fato_os_fama.ABA}",
         observacao="foto acumulada: a OS anda de created a closed e a linha muda. O status, o tipo, a severidade, a "
                    "especialidade e o tipo de equipe vão pelo id e pelo nome do catálogo da FAMA (status, tipo e "
                    "severidade com a lista medida em 11/11/2026: fora dela, vazio e conta), e o contract_id. O título e "
                    "a descrição (texto livre do cliente) só cifrados, amarrados à linha; quem criou, o responsável, "
                    "quem aprovou e a empresa parceira não entram (regra 8). A leitura com menos de 95% das linhas do "
                    "banco não grava (a lista da FAMA só cresce); grava quando o sha muda e, sem mudança, uma vez por dia (o "
                    "batimento)"),
    # as normalizações da Ronda COS (29/10/2026, Levi: "calcule a disponibilidade por lá usando o de-para como
    # referência"): o Nexus grava, a plataforma faz a régua da disponibilidade da Thopen (só ela, decisão dele). Os
    # valores repetem os de nexus/cos/normalizacoes_banco.py (o teste confere): importar o módulo daqui seria circular
    Fato("normalizacao", "Normalização da Ronda COS", "cos", "fora do banco: API de normalizações da Ronda COS (Andamento)",
         "1 linha = 1 ocorrência normalizada da Ronda COS (o registro), no estado mais recente; a do conjunto "
         "de usinas (CONJUNTOS) vira uma linha por usina, com o registro e o código dela",
         _d(data=("id", "data_id_inicio (o dia de Brasília da falha) e data_id_volta (o da normalização)"),
            usina=("id", "usina_id (o código do Fracttal da usina contra o código do Registro mestre; só o código de "
                         "uma usina liga)"),
            cliente=("cod", "cliente (o nome da Ronda COS: THOPEN, AXIS...)"),
            equipamento=("cod", "equipamentos_codigos (os códigos do Fracttal, separados por ;; vazio = a usina "
                                "inteira)"),
            os=("cod", "os (o nº da OS no Fracttal) e os_relacionadas")),
         tipo="snapshot_acumulado", chave=("registro",),
         medidas=_m((("fora_min", "min", "aditiva"), ("equipamentos_qtd", "qtd", "nao"),
                     ("normalizada", "1/0", "aditiva"), ("hora_real", "1/0", "aditiva"),
                     ("geracao_parou", "1/0", "aditiva"))),
         fontes=("Ronda COS (API de normalizações) · normalizacoes",),
         janela_origem="desde 01/10/2026 (a memória do Nexus; o livro guarda o que já gravou)",
         estado="conformado", conformado_em="nexus_cos_normalizacoes · fato_normalizacao",
         observacao="a mesma ocorrência volta da API quando muda (o fim corrigido, a desfeita, a OS no Fracttal): a "
                    "linha é trocada pelo registro. inicio e normalizado_em em ISO (a hora conta na disponibilidade); "
                    "fora_min é a conta da Ronda COS. Desfeita (normalizada 0) e sem hora real (hora_real 0) ficam, "
                    "marcadas: quem conta as tira (o guia da API, seção 8). geracao_parou só na falha de comunicação "
                    "(vazio nos outros tipos). As proteções em códigos curtos (protecoes, separadas por ;). Os dois "
                    "nomes de pessoa e o texto livre da API (impacto, detalhes, informe) não entram (regra 8). Desde 09/11/2026 "
                    "entram relato_cliente e relato_continuacao, o relato ao cliente que a Ronda COS monta por "
                    "regras fixas sem copiar as notas (não é texto livre: sem nome nem telefone)"),
    # as ocorrências ainda abertas da Ronda COS (30/10/2026, Levi: "para as em aberto contar na disponibilidade
    # precisamos puxar os dados dessa fonte"): o retrato da hora, no mesmo livro das normalizações
    Fato("ocorrencia_aberta", "Ocorrência aberta da Ronda COS", "cos",
         "fora do banco: a fotografia do Andamento da Ronda COS (as ocorrências de cada usina)",
         "1 linha = 1 ocorrência ainda aberta na Ronda COS (o registro), no retrato da última volta; a do "
         "conjunto de usinas (CONJUNTOS) vira uma linha por usina, com o registro e o código dela",
         _d(data=("id", "data_id_inicio (o dia de Brasília da falha)"),
            usina=("id", "usina_id (o código do Fracttal da usina contra o código do Registro mestre; só o código de "
                         "uma usina liga)"),
            cliente=("cod", "cliente (THOPEN: só ela, a disponibilidade pelo COS)"),
            equipamento=("cod", "equipamentos_codigos (as tags do Fracttal, separadas por ;; vazio = sem a tag)"),
            os=("cod", "os (o nº da OS no Fracttal; vazio enquanto a ocorrência não tem OS)")),
         tipo="snapshot_periodico", chave=("registro",),
         medidas=_m((("equipamentos_qtd", "qtd", "nao"), ("dias_aberta_qtd", "dias", "nao"),
                     ("geracao_parou", "1/0", "aditiva"))),
         fontes=("Ronda COS (API do Andamento) · ocorrências abertas",),
         janela_origem="o que está aberto agora (a fotografia é trocada inteira a cada volta)",
         estado="conformado", conformado_em="nexus_cos_normalizacoes · fato_ocorrencia_aberta",
         observacao="quando a ocorrência normaliza, sai daqui e entra no fato_normalizacao (a mesma chave); a que já "
                    "está normalizada na memória do Nexus não entra (conta uma vez). As tags, o código do tipo e o "
                    "início vêm da fotografia ou, quando ela não manda, da rota das ocorrências de 30 dias "
                    "(equipamentos_de diz de onde: fotografia, ocorrencias ou vazio); sem a tag, equipamentos_citados guarda o que "
                    "o COS cita pelo nome em referência curta (Inversor 2.7 → INV2.7, Cabine 2 → CAB2). O tipo pelo rótulo vira código "
                    "pelas normalizações. abertas_em na atualizacao é a hora do retrato: na falha da leitura, o de "
                    "antes fica. Impacto, falha (texto livre), a última nota e o que se aguarda não entram (regra 8)"),
    # o comentário de cada dia para a Plataforma de Performance (09/11/2026, o dono: "Eu só preciso que os comentários
    # cheguem ao cliente pra explicar corretamente porque a disponibilidade está baixa naquele dia"): derivado, no mesmo
    # livro, dos dois fatos acima
    Fato("comentario_dia", "Comentário do dia da Ronda COS", "cos",
         "derivado no Nexus do fato_normalizacao e do fato_ocorrencia_aberta (nexus/cos/normalizacoes_banco.py)",
         "1 linha = 1 usina (o código do Fracttal) × 1 dia de Brasília em que uma ocorrência da Ronda COS tocou o "
         "horário de sol (06h às 18h)",
         _d(data=("id", "data_id (o dia de Brasília)"),
            usina=("id", "usina_id (o código do Fracttal da usina contra o código do Registro mestre; só o código de "
                         "uma usina liga); usina_codigo, o código da Ronda COS"),
            cliente=("cod", "cliente (o nome da Ronda COS)"),
            os=("cod", "os (as OS das ocorrências do dia, separadas por ;)")),
         tipo="snapshot_acumulado", chave=("usina_codigo", "data_id"),
         medidas=_m((("ocorrencias_qtd", "qtd", "nao"),)),
         fontes=("Ronda COS (API de normalizações) · normalizacoes",
                 "Ronda COS (API do Andamento) · ocorrências abertas"),
         janela_origem="desde 01/10/2026 (a memória das normalizações do Nexus)",
         estado="conformado", conformado_em="nexus_cos_normalizacoes · fato_comentario_dia",
         observacao="o texto pronto para o Comentário do dia na Plataforma de Performance, no lugar da linha montada só "
                    "com o tipo, as horas, a proteção e a OS. No 1º dia da ocorrência vai o relato_cliente; nos "
                    "seguintes, o relato_continuacao (a coluna relato_do_dia); a aberta vai como \"<evento> desde <início>, em atendimento pelo "
                    "COS\". Várias ocorrências no mesmo dia: uma por linha (\\n), pela hora de início; registros e os "
                    "dizem quais. O dia é o que a parada tocou entre 06h e 18h (a parada da noite não explica a "
                    "disponibilidade). A normalizada sem relato (sem hora real da volta) não entra: o dia fica sem "
                    "comentário do Nexus. Trocado inteiro a cada gravação, com as normalizações e as abertas"),
    # o uso das telas do OS Creator e os pedidos do Nexus ao Fracttal, por hora (31/10/2026, etapa 0 do canto central do OS
    # Creator): o servidor mede na memória (casca/uso_os.py e casca/fracttal_conta.py) e leva as horas fechadas ao banco.
    # O Nexus é a FONTE; registrado antes da 1ª gravação. Só contagens: nada de pessoa nem de setor (regra 8)
    Fato("uso_os_hora", "Uso das telas do OS Creator por hora", "os", f"{fato_uso_os.LIVRO_MOLDE} · {fato_uso_os.ABA_USO}",
         fato_uso_os.GRAO_USO,
         _d(data=("id", "data_id (o dia de Brasília da hora); hora (0 a 23) e hora_id (AAAAMMDDHH)")),
         tipo=fato_uso_os.TIPO, chave=fato_uso_os.CHAVE_USO, medidas=_m(fato_uso_os.MEDIDAS_USO),
         fontes=(f"{fato_uso_os.LIVRO_MOLDE} · {fato_uso_os.ABA_USO}",), janela_origem=fato_uso_os.JANELA_ORIGEM,
         estado="conformado", conformado_em=f"{fato_uso_os.LIVRO_MOLDE} · {fato_uso_os.ABA_USO}",
         observacao="um livro por mês (nexus_oscreator_uso_AAAA_MM, o mês é o do hora_id); só as horas fechadas: o "
                    "servidor as tira da memória no :05 da hora seguinte, guarda no disco dele e as leva ao banco UMA vez por "
                    "dia, às 04:45 de Brasília (gravar o livro do mês inteiro custa ~7 s de processador, e o Nexus é um "
                    "processo só); regravar a mesma hora troca a linha (a chave), não a repete. rota é o caminho sem a "
                    "query, com os números como <n> e os ids opacos como <id>; automatico 1 é o que a tela pede sozinha "
                    "(Histórico, Solicitações, a sessão), 0 é o clique da pessoa. pessoas_qtd conta quem pediu sem dizer "
                    "quem (depois de um reinício do servidor é aproximado); a mediana e o p95 (duracao_p50_ms, "
                    "duracao_p95_ms) saem de faixas de 3% (erro até 1,5%) e ficam vazios no balde só de pedidos que o teto "
                    "recusou (ocupado_qtd). Nunca o nome, o e-mail nem o SETOR da pessoa: há setor de uma ou duas pessoas "
                    "e o banco é de leitura aberta e não apaga; o corte por setor mora só no disco do servidor, por dia, 30 "
                    "dias, e o Raio-X mostra"),
    Fato("fracttal_hora", "Pedidos do Nexus ao Fracttal por hora", "os",
         f"{fato_uso_os.LIVRO_MOLDE} · {fato_uso_os.ABA_FRACTTAL}", fato_uso_os.GRAO_FRACTTAL,
         _d(data=("id", "data_id (o dia de Brasília da hora); hora (0 a 23) e hora_id (AAAAMMDDHH)")),
         tipo=fato_uso_os.TIPO, chave=fato_uso_os.CHAVE_FRACTTAL, medidas=_m(fato_uso_os.MEDIDAS_FRACTTAL),
         fontes=(f"{fato_uso_os.LIVRO_MOLDE} · {fato_uso_os.ABA_FRACTTAL}",), janela_origem=fato_uso_os.JANELA_ORIGEM,
         estado="conformado", conformado_em=f"{fato_uso_os.LIVRO_MOLDE} · {fato_uso_os.ABA_FRACTTAL}",
         observacao="a cota do Fracttal é de 200 pedidos por minuto para a empresa toda (o OS Creator, o App de Campo e os "
                    "robôs do Nexus); esta é a parte do Nexus, por quem pediu. origem é a rota do pedido (normalizada) ou "
                    "fundo:<nome da thread>, no máximo 50 de fundo por hora; metodo é o method do RPC, o recurso do REST "
                    "(work_orders), token ou outro. O total da hora e o pico por minuto de tudo junto NÃO estão aqui: moram "
                    "no fato fracttal_total_hora, 1 linha por hora (31/10/2026, Ruling N: um total no meio do detalhe mistura "
                    "dois grãos, e somar a coluna contaria em dobro). recusas_qtd são os 406 e 429 (o Fracttal pedindo "
                    "calma); erros_qtd, a exceção e o 5xx. esperas_qtd (a última coluna, desde 31/10/2026, etapa 5) são os "
                    "pedidos que esperaram a vez no porteiro do Nexus (no máximo 150 por minuto, 90 deles de fundo; fundo é "
                    "só a origem fundo: que o laço do servidor declara, e o resto é clique, que espera no máximo 2 s e nunca "
                    "é recusado; a fundo:<thread> que ninguém declarou, um pool ou a releitura por trás de uma tela, o "
                    "porteiro trata como clique, e o nome não diz qual: a lista dos laços que declaram está no "
                    "nexus/casca/CLAUDE.md), contados na hora em que saíram; vazia na hora de antes do porteiro. Só "
                    "contagens; vai ao banco uma vez por dia, às 04:45"),
    # o total da hora, na aba própria do mesmo livro do mês (Ruling N, 31/10/2026): o contador entrega a linha `*` no meio
    # do detalhe, e `fato_uso_os.separar_total` a leva para cá
    Fato("fracttal_total_hora", "Total de pedidos do Nexus ao Fracttal por hora", "os",
         f"{fato_uso_os.LIVRO_MOLDE} · {fato_uso_os.ABA_TOTAL}", fato_uso_os.GRAO_TOTAL,
         _d(data=("id", "data_id (o dia de Brasília da hora); hora (0 a 23) e hora_id (AAAAMMDDHH)")),
         tipo=fato_uso_os.TIPO, chave=fato_uso_os.CHAVE_TOTAL, medidas=_m(fato_uso_os.MEDIDAS_TOTAL),
         fontes=(f"{fato_uso_os.LIVRO_MOLDE} · {fato_uso_os.ABA_TOTAL}",), janela_origem=fato_uso_os.JANELA_ORIGEM,
         estado="conformado", conformado_em=f"{fato_uso_os.LIVRO_MOLDE} · {fato_uso_os.ABA_TOTAL}",
         observacao="1 linha por hora em que o Nexus pediu algo ao Fracttal (sem pedido, sem linha). É o total de TODAS as "
                    "origens juntas, e o pico por minuto é o maior número de pedidos num mesmo minuto da hora, de tudo junto: "
                    "não é a soma dos picos de cada origem, por isso não soma. A cota do Fracttal é de 200 pedidos por minuto "
                    "para a empresa toda (o OS Creator, o App de Campo e os robôs do Nexus): compare o pico com ela. Foi "
                    "separado do detalhe (fracttal_hora) porque o total dentro dele misturava dois grãos. recusas_qtd são os "
                    "406 e 429; erros_qtd, a exceção e o 5xx; esperas_qtd (a última coluna, desde 31/10/2026, etapa 5), os "
                    "pedidos da hora que esperaram a vez no porteiro do Nexus (150 por minuto, 90 deles de fundo), vazia na "
                    "hora de antes do porteiro. Só contagens; vai ao banco uma vez por dia, às 04:45"),
)
POR_ID = {f.id: f for f in FATOS}


# A fonte da geração de cada usina por período (`geracao.Vigencia`; 16/12/2026). A geração de um dia da usina vem de
# UMA base: a usina que troca de base tem a vigência das duas declarada aqui, por usina_id (nunca pelo nome da aba,
# que muda), e o dia fora dela fica no fato sem usina, com o motivo. Caso que criou: em 15/12/2026 a Thopen avisou que
# 9 usinas saíram da operação dela; de dezembro em diante a coleta as grava no BD_Performance, com o mesmo nome de aba,
# e o BD_Thopen seguiu com os mesmos dias de dezembro. Usina nova nesta lista: as duas pontas e o porquê, e a prova
# com as bases de verdade (o `nexus/dados/CLAUDE.md`, "A fonte de cada período").
_SAIRAM_DA_THOPEN_2026_12 = frozenset({4, 72, 108, 109, 110, 123, 124, 128, 130})
VIGENCIA_DA_FONTE = (
    geracao.Vigencia("bd_thopen", _SAIRAM_DA_THOPEN_2026_12, None, date(2026, 11, 30),
                     "saíram da operação da Thopen em dezembro/2026: o BD_Thopen vale até novembro"),
    geracao.Vigencia("bd_performance", _SAIRAM_DA_THOPEN_2026_12, date(2026, 12, 1), None,
                     "de dezembro/2026 em diante a coleta as grava no BD_Performance; o Nexus não liga essas abas "
                     "(Levi, 16/12/2026: só até novembro): a vigência protege se alguém as ligar"),
)


# A aba da planilha que foi trocada por outra e ficou velha no banco (`geracao.antigas`; 27/12/2026). A cópia que parou se
# acha sozinha pelos números; aqui só a que os números não provam: a SunPower tinha outros inversores (e o de 1.1 com o
# número de série no lugar do nome), e a "- Backup" escreve o inversor de outro jeito. {(fonte, aba velha): aba atual}
ABAS_ANTIGAS = {
    ("bd_performance", "SunPower"): "Cascavel (Sunpower)",
    ("bd_performance", "Ibirapuã I - Backup"): "Ibirapuã I",
}


# Os livros que o NEXUS grava (regra 10: nome `nexus_<assunto>`, para sempre; registrar AQUI antes de criar).
LIVROS = (
    Livro("nexus_dimensoes", ("dim_data", "feriados_locais", "pessoas_historico", "usinas_historico",
                              "qualidade_historico", "atualizacao"),
          "de hora em hora (:40)", "nexus/dados/carga.py", True,
          "qualidade_historico e as colunas novas do histórico (versao, *_id, inicio_presumido) entram na 1ª carga "
          "do servidor com o código de 08/10"),
    Livro("nexus_fatos", ("fato_fechamento", "fato_ronda", "fato_pt", "qualidade", "atualizacao"),
          "de hora em hora (:40)", "nexus/dados/carga.py", True,
          "fato_ronda e fato_pt entram na 1ª carga do servidor com o código de 08/10"),
    # no_banco conferido por GET na listagem do banco em 11/10/2026 (aqui e nos três abaixo)
    Livro("nexus_equipamentos", ("dim_equipamento", "equipamento_apelido", "qualidade", "atualizacao"),
          "de hora em hora (:40); grava só quando o sha das linhas muda", "nexus/dados/carga.py + equipamento.py",
          True, "no banco (GET em 11/10/2026: dim_equipamento 8.395, equipamento_apelido 4.619, última gravação às "
                "20:42, antes da foto_ativos): só os códigos dos livros do banco e do PCM. Com a foto gravada (21:06), "
                "a carga seguinte lê a foto do banco e a dimensão cresce (medido em 08/10 com as fotos locais: "
                "22.356). 25/12/2026: a última coluna, equipamento_atual_id, liga o código antigo do ativo ao de hoje "
                "(o PCM trocou 11.539 códigos em 23/12), entra na 1ª carga do servidor com o código"),
    # 31/10/2026 (tarefa 2.2 do canto central do OS Creator): deixou de ser carga única. Registrado ANTES da 1ª renovação:
    # as três colunas novas no fim, o grão e o novo sentido do foto_em; só cresce (o código que sai do Fracttal fica marcado)
    Livro("nexus_ativos_fracttal", ("foto_ativos", "atualizacao"),
          "toda noite (02:15 de Brasília), depois que o catálogo do OS Creator aceitou a leitura; grava só quando o sha "
          "das linhas muda",
          "nexus/torres/oscreator/os_creator/ativos_leitor.py + nexus/dados/foto_ativos.py (só o servidor)", True,
          "gravada em 11/10/2026 pela carga única (GET: foto_ativos 22.357 linhas, às 21:06); desde 31/10/2026 renovada "
          "toda noite pelo leitor REST do servidor (credencial da empresa, 1 pedido por segundo). 1 linha = 1 item do "
          "Fracttal com 1 código (fracttal_item_id + codigo), a raiz de cada cliente inclusive (a linha sem pai_item_id). "
          "Colunas novas no fim: id_type_item e id_group_task (os do Fracttal; o grupo cai no catálogo e na foto de antes "
          "quando o REST não o dá) e fora_do_fracttal_desde (data_id em que o código deixou de vir; o código fica). "
          "foto_em = o dia em que a linha mudou pela última vez. A leitura do banco curta não grava",
          so_cresce=True),
    Livro("nexus_atividade_mes", ("fato_atividade_usina_mes", "qualidade", "atualizacao"),
          "de hora em hora (:40), pela mescla por mês; grava só quando o sha das linhas muda",
          "nexus/dados/carga.py + fato_atividade_mes.py", False,
          "registrado em 18/11/2026, antes de existir: o mês fora da janela das fontes fica como foi gravado",
          so_cresce=("fato_atividade_usina_mes",)),
    Livro("nexus_programacao", ("fato_programacao", "qualidade", "atualizacao"),
          "de hora em hora (:40), pela mescla por semana; grava só quando o sha das linhas muda",
          "nexus/dados/carga.py + programacao.py (o histórico: ferramentas/carregar_programacao_historica.py)", True,
          "criado em 08/10/2026 pela carga única: W21 a W41, 14.276 blocos (W21 a W37 do git do PCM + as 4 semanas "
          "do arquivo), conferido por GET semana a semana"),
    Livro(programacao_original.LIVRO_ORIGINAL, (programacao_original.ABA_ORIGINAL, "atualizacao"),
          "de hora em hora (:40), com a carga da programação; grava só quando o sha das linhas muda",
          "nexus/dados/carga.py + programacao_original.py (o histórico: ferramentas/carregar_programacao_original.py)",
          True, "criado em 15/12/2026 pela carga única: W21 a W51, 24.492 blocos, conferido por GET semana a semana e "
          "pelo sha; a semana fechada não muda mais"),
    Livro(programacao_original.LIVRO_FORA, (programacao_original.ABA_FORA, "atualizacao"),
          "de hora em hora (:40), pela mescla por semana; grava só quando o sha das linhas muda",
          "nexus/dados/carga.py + programacao_original.py (o histórico: ferramentas/carregar_programacao_original.py)",
          True, "criado em 15/12/2026 pela carga única: W28 a W51 (antes não havia extra no arquivo), 11.064 linhas, "
          "conferido por GET semana a semana e pelo sha"),
    Livro(programacao_original.LIVRO_PENDENTE, (programacao_original.ABA_PENDENTE, "atualizacao"),
          "de hora em hora (:40), com a carga da programação; grava só quando o sha das linhas muda",
          "nexus/dados/carga.py + programacao_original.py (o histórico: ferramentas/carregar_programacao_original.py)",
          True, "criado em 15/12/2026 pela carga única: W32 a W51 (antes o motor não listava), 12.232 linhas, 0 "
          "motivo fora do código, conferido por GET semana a semana e pelo sha"),
    Livro("nexus_geracao", ("fato_geracao_usina_dia", "qualidade", "atualizacao", "meses"),
          "depois de cada subida do bd_thopen ou do bd_performance (a carga de hora em hora confere o updated_at deles)",
          "nexus/dados/carga.py (gerar_geracao) + geracao.py; à mão: ferramentas/carregar_geracao.py --gravar", True,
          "produto DERIVADO dos BDs, que seguem a fonte (Levi, 11/10/2026: preenchidos por API e à mão e subidos ao PG; "
          "nada do Nexus os substitui). Decisão 8 tomada em 11/10: de-para das abas publicado, teto = potência × 24 h, "
          "IPOA do bd_performance só o DEF, inversor × dia em um livro por mês"),
    # a família do inversor × dia: um livro por mês, nome nexus_geracao_inversor_AAAA_MM (o radar casa pelo padrão,
    # `da_familia`); só o mês que mudou é regravado (a aba `meses` do nexus_geracao guarda o sha de cada um)
    Livro("nexus_geracao_inversor_AAAA_MM", ("fato_geracao_inversor_dia",), "com o nexus_geracao, só o mês que mudou",
          "nexus/dados/carga.py (gerar_geracao) + geracao.py", True,
          "~700 mil linhas no total (29 a 36 MB num livro só não cabiam na troca integral); ~32 mil por mês"),
    # o almoxarifado (25/10/2026): o histórico que o livro do App não guarda (ele tem só o último ciclo). Só cresce: a
    # gravação relê o banco e acrescenta o ciclo novo; a foto do saldo vai num livro por mês (~270 linhas por ciclo)
    Livro("nexus_almoxarifado", ("fato_ciclo_varredura", "fato_peca_lancada", "dim_item_almox", "dim_almoxarifado",
                                 "qualidade", "atualizacao"),
          "de hora em hora (:40), com portão próprio: só com ciclo novo do App ou peça lançada nova",
          "nexus/dados/carga.py (gerar_almoxarifado) + fato_almoxarifado.py; NEXUS_ALMOX_GRAVAR=0 desliga", True,
          "1ª gravação em 27/12/2026; antes a carga só ensaiava, à espera de uma chave no servidor", so_cresce=("fato_ciclo_varredura", "fato_peca_lancada", "dim_item_almox", "dim_almoxarifado")),
    Livro("nexus_almoxarifado_saldo_AAAA_MM", ("fato_saldo_almox",), "com o nexus_almoxarifado, a cada ciclo aplicado",
          "nexus/dados/carga.py (gerar_almoxarifado) + fato_almoxarifado.py", True,
          "um livro por mês: ~1.040 linhas por ciclo (27/12/2026), ~31 mil por mês, só acrescentando", so_cresce=True),
    # o inventário do almoxarifado (26/10/2026): o PCM revisa, aprova e grava o saldo contado no Fracttal; o livro é o rastro
    # (cada evento, nunca muda), a régua de mínimo e máximo e a curadoria. Só cresce nas três abas de fato; a qualidade e a
    # atualização são refeitas a cada gravação, que troca o livro inteiro depois de relê-lo
    Livro(fato_inventario.LIVRO, fato_inventario.ABAS_FATO + ("qualidade", "atualizacao"),
          "a cada evento do inventário (revisão, aprovação, gravação no Fracttal), decisão da régua e da curadoria "
          "(PCM → Almoxarifado)",
          "nexus/dados/fato_inventario.py (acrescentar), pelas telas e pela gravação em segundo plano de "
          "nexus/pcm/inventario", False,
          "registrado em 26/10/2026 antes da 1ª gravação (regra 10): nasce no 1º evento do inventário (a 1ª contagem "
          "recebida pelo PCM). Gravar relê o livro inteiro antes (leitura que falha não grava), troca as cinco abas "
          "juntas e confere a contagem; texto livre só cifrado: em dados_cifrados (Cofre) e, desde 12/11/2026, a cópia do "
          "motivo da recontagem para o técnico em motivo_tecnico (preenchida também nas antigas, na gravação)",
          so_cresce=fato_inventario.ABAS_FATO),
    # o almoxarifado de cada usina (12/11/2026): o PCM marca na aba Usinas e almoxarifados, e o App de Campo (v343) lê a
    # dimensão por cima da App Setting dele. A dimensão encolhe ao desmarcar (sem trava); o histórico só cresce
    Livro(almox_usinas.LIVRO, almox_usinas.ABAS, "a cada marcação na aba Usinas e almoxarifados (PCM → Almoxarifado)",
          "nexus/dados/almox_usinas.py (trocar), pela tela de nexus/pcm/almox_usinas.py", False,
          "registrado em 12/11/2026 antes da 1ª gravação (regra 10): nasce na 1ª marcação. Gravar relê o livro inteiro "
          "antes (a leitura que falha, curta ou sem uma aba do livro que existe não grava), troca as duas abas juntas e "
          "confere a contagem; a tela lê com cache de 1 minuto",
          so_cresce=(almox_usinas.ABA_DECISAO,)),
    Livro("nexus_rondas_checklist", ("fato_checklist_ronda", "qualidade", "atualizacao"), "carga única (06/10/2026)",
          "ferramentas/carregar_checklist_rondas_sem_os.py", True,
          "a aba qualidade existe no banco desde a carga única e só entrou aqui em 09/10, quando o radar a achou"),
    Livro("nexus_rondas_avulsas", ("fato_ronda_avulsa",),
          "a cada lançamento no Nexus; importação da validação por foto (só a pedido)",
          "nexus/campo/ronda_avulsa.py + ferramentas/importar_avulsas_planilha.py --gravar", True,
          "criado em 08/10/2026 pela importação da validação por foto: 63 linhas (origem validacao_foto, usina_id "
          "63/63; a pessoa, fora do cadastro, só com o nome cifrado), conferido por GET em 09/10",
          so_cresce=True),
    Livro("nexus_contestacoes_tratamento", ("fato_tratamento_contestacao",),
          "a cada atualização, resolvida e reaberta na tela Contestações (o \"Pegar para mim\" saiu em 16/11/2026)",
          "nexus/contratos/tratamento.py, pela tela Comando > Contestações", False,
          "registrado em 15/10/2026 antes da 1ª gravação (regra 10): nasce na 1ª demanda que alguém pega",
          so_cresce=True),
    Livro("nexus_contratos_edicoes", ("fato_edicao_contrato",),
          "a cada mudança salva na tela Comando > Contratos (pelo gestor do contrato ou pelo administrador)",
          "nexus/contratos/edicao.py, pela tela Comando > Contratos", False,
          "registrado em 18/11/2026 antes da 1ª gravação (regra 10): nasce na 1ª mudança salva. O conteúdo só cifrado "
          "(Cofre); os anexos da prova no disco do servidor",
          so_cresce=True),
    Livro("nexus_cos_turno", ("fato_passagem_turno",),
          "a cada passagem registrada e a cada \"Assumi o turno\" (tela COS > Passagem de turno)",
          "nexus/cos/turno.py, pela tela COS > Passagem de turno", False,
          "registrado em 26/10/2026 antes da 1ª gravação (regra 10): nasce na 1ª passagem registrada",
          so_cresce=True),
    Livro("nexus_cos_normalizacoes", ("fato_normalizacao", "fato_ocorrencia_aberta", "fato_comentario_dia",
                                  "atualizacao"),
          "de hora em hora (entre :22 e :27), só na máquina que lê a API da Ronda COS (o servidor)",
          "nexus/cos/normalizacoes_banco.py (laço do app.py e do servir.py; NEXUS_NORMALIZACOES_PUBLICAR=0 desliga)",
          False,
          "registrado em 29/10/2026 antes de existir: nasce na 1ª volta do servidor depois do deploy. Grava só com a "
          "memória das normalizações completa e sem erro e se a última gravação tiver mais de 50 min; troca o livro "
          "inteiro, com as linhas de antes do que a memória guarda mantidas do banco. A fato_ocorrencia_aberta "
          "(30/10/2026) é o retrato das abertas da Thopen na mesma volta"),
    Livro("nexus_engenharia_acompanhamento", ("dim_diagnostico", "fato_acompanhamento_ativo"),
          "a cada pegar, encaminhar, salvar, comentário e mudança no cadastro dos diagnósticos (tela Engenharia > "
          "Confiabilidade)",
          "nexus/engenharia/acompanhamento.py, pela tela Engenharia > Confiabilidade", False,
          "registrado em 18/10/2026 antes da 1ª gravação (regra 10): nasce na 1ª gravação (o 1º Pegar ou a 1ª "
          "mudança no cadastro dos diagnósticos), com o cadastro inicial (Comunicação, Disjuntor). As duas abas "
          "vão juntas a cada gravação, sobre o livro relido do banco",
          so_cresce=True),
    Livro("nexus_engenharia_os", ("dim_status_os", "dim_prioridade_os", "fato_acompanhamento_os"),
          "a cada status, prioridade e comentário na página da OS (tela Engenharia > Quadro da equipe)",
          "nexus/engenharia/os_acompanhamento.py, pela página da OS do Quadro da equipe", False,
          "registrado em 24/10/2026 antes da 1ª gravação (regra 10): nasce no 1º status, prioridade ou comentário. As "
          "três abas vão juntas a cada gravação, sobre o livro relido do banco; as duas dim são as listas fixas do "
          "código",
          so_cresce=True),
    Livro("nexus_cadeia_os", ("fato_os_na_cadeia",),
          "a cada Incluir OS, Renomear e Tirar da cadeia no Raio X da OS",
          "nexus/engenharia/cadeia_os.py, pela página da OS (o Raio X da OS)", False,
          "registrado em 11/11/2026 antes da 1ª gravação (regra 10): nasce na 1ª OS incluída",
          so_cresce=True),
    Livro("nexus_engenharia_etm", ("dim_diagnostico_etm", "dim_status_pos_etm", "dim_etiqueta_etm",
                                   "fato_marcacao_etm"),
          "a cada marcação na OS de ETM até 03/12/2026 (a tela ETMs; desde os casos não marca mais), uma vez com o "
          "histórico do app de ETM e, só onde NEXUS_ETM_CONFERENCIA_POR_OS=1, a cada finalizado da conferência por OS",
          "nexus/performance/etm/marcas.py (historico.py e conferencia.py); lido pela virada e pela linha do tempo "
          "dos casos", False,
          "registrado em 26/10/2026 antes da 1ª gravação (regra 10): nasce na 1ª marcação. As quatro abas vão juntas a "
          "cada gravação, sobre o livro relido do banco; as três dim são as listas fixas do código",
          so_cresce=True),
    Livro("nexus_performance_etm", ("fato_comentario_etm_usina",),
          "a cada comentário avulso na gaveta da usina da tela Performance › ETMs, de 26/11 a 03/12/2026; desde os "
          "casos ninguém grava (o comentário novo vai ao caso) e a linha do tempo do caso o lê",
          "nexus/performance/etm/comentarios.py (a rota que gravava saiu com a gaveta da usina em 03/12/2026)", False,
          "registrado em 26/11/2026 antes da 1ª gravação (regra 10): nasce no 1º comentário avulso",
          so_cresce=True),
    Livro("nexus_etm_casos", ("fato_caso_etm_evento", "dim_diagnostico_caso_etm"),
          "a cada evento do caso de ETM de uma usina (robô, gaveta e arrastar da tela Performance › ETMs)",
          "nexus/performance/etm/livro.py (o catálogo dos diagnósticos: nexus/performance/etm/diagnosticos.py)", False,
          "registrado em 03/12/2026 antes da 1ª gravação (regra 10): nasce no 1º evento. Livro próprio, não aba do "
          "nexus_performance_etm: o publicar troca o livro inteiro e o gravador do comentário avulso seria recusado. "
          "A dim_diagnostico_caso_etm (05/12/2026, registrada antes da 1ª gravação dela) é o catálogo dos diagnósticos "
          "do caso: os 4 do app de ETM com os ids 1 a 4 e os que as pessoas acrescentam na gaveta, 1 linha = 1 "
          "diagnóstico, com quem criou (pessoa_hmac) e quando; vai em toda gravação do livro, junto dos eventos",
          so_cresce=True),
    Livro("nexus_conferencia_cadastro", ("fato_diferenca_confirmada",),
          "a cada Confirmar no \"Conferir no Nexus\" de Base › Metas e equipamentos",
          "nexus/cadastro/conferencia_resolvida.py, pelo Resolver da tabela por tema", False,
          "registrado em 30/11/2026 antes da 1ª gravação (regra 10): nasce na 1ª confirmação",
          so_cresce=True),
    Livro("nexus_engenharia_relatorios", ("fato_relatorio_falha",),
          "a cada FMEA ou causa raiz emitido (e a cada nova revisão) pela Engenharia",
          "nexus/engenharia/fmea.py, pela tela Engenharia > FMEA e causa raiz (e o Emitir da gaveta da Confiabilidade)",
          False,
          "registrado em 29/10/2026 antes da 1ª gravação (regra 10): nasce no 1º relatório emitido",
          so_cresce=True),
    Livro("nexus_observacoes", ("fato_observacao_responsavel",), "a cada observação escrita no Nexus",
          "nexus/campo/observacao_responsavel.py", False,
          "registrado em 13/10/2026 antes da 1ª gravação (regra 10): nasce na 1ª observação de um responsável",
          so_cresce=True),
    Livro("nexus_anotacoes_responsavel", ("fato_evento_anotacao",),
          "a cada anotação criada, editada ou excluída na Minha equipe",
          "nexus/campo/anotacoes_responsavel.py, pela Minha equipe (Usinas 360° > Visão do responsável)", False,
          "registrado em 01/12/2026 antes da 1ª gravação (regra 10): nasce na 1ª anotação. A página lê com cópia de 1 "
          "minuto e a gravação relê o banco antes (troca o livro inteiro)",
          so_cresce=True),
    Livro("nexus_verificacao_os", ("fato_evento_verificacao", "fato_evento_pendencia"),
          "a cada OS devolvida ou posta para aguardar na Aprovação de OS",
          "nexus/campo/verificacao_os_registro.py, pela Aprovação de OS (Usinas 360°; até 22/12/2026, a tela Verificação de OS)", False,
          "registrado em 11/12/2026 antes da 1ª gravação (regra 10): nasce na 1ª decisão ou pendência. A página lê com "
          "cópia de 1 minuto e a gravação relê o banco antes (troca o livro inteiro), por trás da tela",
          so_cresce=True),
    Livro("nexus_ocorrencias", ("fato_evento_ocorrencia",),
          "a cada ocorrência criada ou mudada, ação do plano e andamento (tela Usinas 360° > Ocorrências, que saiu em "
          "15/11/2026: nada escreve mais; os problemas da usina vão pela Caixa de entrada do Comando)",
          "nexus/campo/ocorrencias.py, pela tela Usinas 360° > Ocorrências", False,
          "registrado em 18/10/2026 antes da 1ª gravação (regra 10): nasce na 1ª ocorrência registrada",
          so_cresce=True),
    Livro("nexus_insights", ("fato_evento_insight",),
          "a cada Assumir, Concluir ou Reabrir de um insight",
          "nexus/comando/estado.py, pelas telas Comando → Insights e Caixa de entrada", False,
          "registrado em 03/11/2026 antes da 1ª gravação (regra 10): nasce no 1º Assumir",
          so_cresce=True),
    Livro("nexus_conversas", ("fato_mensagem",),
          "a cada mensagem e a cada Marcar como lida nas conversas (insight, OS, usina)",
          "nexus/comando/conversa.py, pelas telas Comando → Insights, Caixa de entrada e a conversa de cada objeto", False,
          "registrado em 03/11/2026 antes da 1ª gravação (regra 10): nasce na 1ª mensagem",
          so_cresce=True),
    Livro("nexus_demandas", ("dim_tema", "fato_demanda", "fato_demanda_usina", "fato_evento_demanda"),
          "a cada tema salvo, demanda aberta e passo (Comando → Caixa de entrada e Temas do setor)",
          "nexus/comando/demandas.py, pelas telas Comando → Caixa de entrada e Comando → Temas do setor", False,
          "registrado em 12/11/2026 antes da 1ª gravação (regra 10): nasce no 1º tema salvo. As abas vão juntas a cada "
          "gravação, sobre o livro relido do banco; a aba ainda vazia entra com a 1ª linha dela",
          so_cresce=True),
    Livro("nexus_pedidos", ("fato_pedido_area",),
          "a cada Pedir retorno a uma área e a cada Responder da área pedida (insight, OS, usina)",
          "nexus/comando/pedidos.py, pelas telas Comando → Insights, Caixa de entrada, a página de cada objeto e o "
          "Tempo de resposta", False,
          "registrado em 03/11/2026 antes da 1ª gravação (regra 10): nasce no 1º pedido",
          so_cresce=True),
    Livro("nexus_avisos", ("fato_evento_aviso",),
          "a cada solicitação aprovada no OS Creator e a cada Marcar como lida no sino",
          "nexus/comando/avisos.py, pelo sino do topo e pela aprovação da Fila do PCM (rotas_solic.AO_APROVAR)", False,
          "registrado em 04/11/2026 antes da 1ª gravação (regra 10): nasce no 1º aviso de solicitação ou de lido",
          so_cresce=True),
    Livro("nexus_limitacao_inversor", ("fato_versao_limitacao",),
          "a cada registro, alteração, encerramento ou exclusão de uma limitação de potência em Performance › Limitações de potência",
          "nexus/campo/limitacoes.py, pela tela Performance › Limitações de potência", False,
          "registrado em 19/11/2026 antes da 1ª gravação (regra 10): nasce na 1ª limitação registrada",
          so_cresce=True),
    Livro("nexus_etm_satelite", ("fato_decisao_satelite", "usinas_satelite"),
          "a cada pôr, mudar ou tirar uma usina em Performance › ETMs › Satélite",
          "nexus/performance/satelite_controle.py, pela tela Performance › ETMs › Satélite", False,
          "registrado em 02/12/2026 antes da 1ª gravação (regra 10): nasce na 1ª decisão, levando a lista inicial de "
          "02/12 (as 10 usinas do pedido do Levi). O coletor (fechamento noturno) lê a usinas_satelite pela API aberta e "
          "preenche o BD; sem o livro, usa a mesma lista fixa",
          so_cresce=("fato_decisao_satelite",)),
    Livro("nexus_subtarefas_performance", ("fato_versao_subtarefas",),
          "a cada Salvar padrão ou Voltar ao do Fracttal das subtarefas de uma atividade da Performance",
          "nexus/torres/oscreator/subtarefas_padrao.py, pela tela de criar OS da Performance no OS Creator "
          "(perf_web.SUBTAREFAS_PADRAO)", False,
          "registrado em 05/11/2026 antes da 1ª gravação (regra 10): nasce no 1º padrão salvo",
          so_cresce=True),
    # 19/11/2026 (Levi: "Tirar os dados do repositório e levar para o banco do Nexus" e "Tem que estar no banco do Nexus e
    # aí quem tiver um acesso do Nexus vai ter a informação completa"): o valor de contrato, a citação de cliente e de
    # fornecedor do clone do Radar da Zeladoria e o canal de abertura dos fabricantes do OS Creator saíram do repositório,
    # que é público; o arquivo guarda a ficha e este livro guarda o texto, cifrado. Registrado antes da 1ª gravação
    Livro("nexus_textos_reservados", ("dim_texto_reservado",),
          "quando um texto reservado entra ou muda (à mão, pela ferramenta; não há carga)",
          "ferramentas/textos_reservados.py (nexus/dados/textos_reservados.py); quem lê: /t/zeladoria/app e o canal de "
          "abertura dos fabricantes do OS Creator", False,
          "registrado em 19/11/2026 antes da 1ª gravação (regra 10). 1 linha = 1 ficha de 1 área; em claro só a área, a "
          "ficha e a data, o texto só cifrado (Cofre, preso à área e à ficha). Só cresce: ficha publicada não sai",
          so_cresce=True),
    # 14/12/2026 (Levi, ao aprovar a aba Início > Usinas: "pode até criar um book de senhas, pode até usar como base de
    # dados, e aí eu vou subir na planilha senhas para atualizando [...] deixe no formato compactado para não ocupar
    # tanto espaço"): a planilha de senhas do COS, cifrada e compacta, e a trilha de quem viu cada senha
    Livro("nexus_acessos_usina", ("dim_pacote_acesso",),
          "quando o administrador envia a planilha de senhas do COS (Início > Usinas > Livro de acessos)",
          "nexus/cadastro/acessos_usina.py, pela aba Início > Usinas", False,
          "registrado em 14/12/2026 antes da 1ª gravação (regra 10). 1 linha = 1 aba da planilha (um cliente ou uma "
          "frente) com todos os acessos dela num texto só: JSON enxuto, zlib e a cifra estável do Cofre, presa ao "
          "pacote_id (369 acessos em 16 linhas, 16 KB; o .xlsx tem 84 KB). Em claro só o código do pacote, a data, o "
          "cliente_id, as contagens e o código de quem enviou. Não é so_cresce: a aba que sai da planilha sai do livro; "
          "a planilha com menos da metade dos acessos é recusada pelo módulo"),
    # 28/12/2026 (Levi: "essas informações muito importantes de endereço de hospital, telefones de emergência, para que se
    # caso aconteça alguma coisa, o COS saiba para onde ligar"): a ficha de emergência de cada usina
    Livro("nexus_emergencia_usina", ("dim_emergencia_usina",),
          "quando o administrador envia a planilha das fichas (Início > Usinas > Fichas de emergência) ou a Segurança salva uma ficha",
          "nexus/cadastro/emergencia.py, pela aba Início > Usinas e por Segurança · HSEQ > Emergência", False,
          "registrado em 28/12/2026 antes da 1ª gravação (regra 10). 1 linha = 1 usina, ligada pelo ID do BD (UFV-000). Em "
          "claro só o usina_id, a data e o código de quem enviou; os lugares, os telefones, o endereço e a coordenada, só "
          "cifrados (Cofre, cifra estável presa ao usina_id). Não é so_cresce: a usina que sai da planilha sem dado da Segurança sai do livro; a "
          "planilha com menos da metade das usinas é recusada pelo módulo"),
    Livro("nexus_senhas_vistas", ("fato_senha_vista",),
          "a cada senha mostrada na aba Início > Usinas (em lote, um minuto depois do clique)",
          "nexus/cadastro/acessos_usina.py (o jornal em disco e o lote)", False,
          "registrado em 14/12/2026 antes da 1ª gravação (regra 10). A linha espera no jornal cifrado do disco "
          "(acessos/fila_senhas_vistas.jsonl) até o lote; o reinício do servidor não a perde",
          so_cresce=True),
    # 15/12/2026 (Levi: "Resolva o passo 2 e 3 para ele"): a ferramenta de acompanhamento do PCM, que só lê o banco, pediu
    # "uma visão restrita somente com os identificadores e nomes operacionais necessários, sem precisar utilizar a chave
    # geral". O nome vai com uma chave só dele; CPF, telefone e endereço seguem no cadastro, com a chave do cadastro
    Livro("nexus_nomes_equipe", ("dim_pessoa_nome",),
          "de hora em hora, pela carga, e só grava quando um nome entra, sai ou muda",
          "nexus/dados/nomes_equipe.py (a carga de hora em hora, depois do almoxarifado)", False,
          "registrado em 15/12/2026 antes da 1ª gravação (regra 10). 1 linha = 1 pessoa não excluída do cadastro; em "
          "claro só o pessoa_id (o dos fatos); o nome operacional (o Nome padrão do cadastro) cifrado com a "
          "NEXUS_CHAVE_NOMES_EQUIPE, preso à linha e com o nonce estável (o mesmo nome não gera versão nova na API). "
          "Não é so_cresce: a pessoa excluída sai"),
    Livro("nexus_sugestoes", ("fato_sugestao", "fato_status_sugestao", "fato_resposta_sugestao"),
          "a cada sugestão mandada, a cada mudança de status e a cada resposta (Início > Sugestões)",
          "nexus/casca/sugestoes.py, pela aba Início > Sugestões", True,
          "registrado em 24/10/2026 antes da 1ª gravação (regra 10); a aba do status registrada em 28/10/2026 antes "
          "da 1ª mudança; a das respostas em 11/11/2026 antes da 1ª resposta (nasce nela). As abas vão juntas a cada "
          "gravação, sobre o livro relido do banco",
          so_cresce=True),
    Livro("nexus_pt_decisoes", ("fato_decisao_pt",), "a cada decisão no Nexus", "nexus/campo/decisao_pt.py", False,
          "o livro não existe no banco (GET em 11/10/2026): nenhuma decisão gravada. A aba era 'decisoes' até a "
          "decisão 4 (11/10/2026), nunca gravada; o App lê a fato_decisao_pt",
          so_cresce=True),
    Livro("nexus_tempo_real", ("fato_decisao_cobertura",), "a cada decisão na tela Fontes do tempo real",
          "plataforma/cobertura.py (PerformancePainel), pela tela /admin/tempo-real da plataforma", True,
          "no banco desde 11/10/2026 (conferido por GET; a cada decisão cresce); a plataforma lê com cache de 60 s, "
          "no PC e no servidor"),
    Livro("nexus_depara", ("fato_decisao_depara",), "a cada decisão na tela De-para de equipamentos",
          "plataforma/depara.py (PerformancePainel), pela tela /admin/de-para da plataforma", True,
          "no banco desde 11/10/2026 (conferido por GET; a cada decisão cresce); a plataforma lê com cache de 60 s, "
          "no PC e no servidor"),
    # o Vincular OS da tela Strings e trackers (20/10/2026): grava a plataforma, pela mesma classe dos dois livros acima.
    # so_cresce declara o dado (a aba só cresce); a trava que ele liga é a do livros.publicar do Nexus, e a gravação da
    # plataforma não passa por ela
    Livro("nexus_falhas", ("fato_decisao_vinculo_os",), "a cada Vincular ou desvincular na tela Strings e trackers",
          "plataforma/falhas_vinculos.py (PerformancePainel), pela tela /painel/falhas da plataforma", False,
          "registrado em 20/10/2026 antes da 1ª gravação (regra 10): nasce no 1º vínculo feito na tela. A plataforma lê "
          "com cache de 60 s, no PC e no servidor, e grava pela cobertura.Decisoes (relê o livro, acrescenta, troca "
          "inteiro e confere a contagem), que não passa pela trava do livros.publicar; a dela, desde 20/10/2026: "
          "livro que existe e foi relido vazio ou menor que a última leitura boa não é gravado",
          so_cresce=True),
    Livro("nexus_performance", ("fato_meta_usina_mes", "fato_desempenho_usina_dia"), "de hora em hora, e só quando muda",
          "plataforma/gerencial_publicar.py (worker do servidor, `_ger_publicar` no app.py)", True,
          "no banco desde 12/10/2026 19:55 (1ª volta do worker do servidor depois do deploy da plataforma, conferida "
          "por GET). A Visão do responsável do Nexus lê; sem o livro, ela diz que a meta ainda não chegou"),
    Livro("nexus_paradas", ("fato_parada_religamento", "atualizacao"), "de hora em hora, na mesma volta do livro dos "
          "KPIs, só quando as paradas mudam",
          "nexus/comando/kpi_mes.py (relatorio_kpi.publicar_paradas; NEXUS_KPI_PUBLICAR=0 desliga numa máquina)", False,
          "registrado em 28/11/2026 antes de existir (regra 10): foto da hora, troca inteira; a tela Em análise dos "
          "contratos lê daqui"),
    Livro("nexus_paradas_decisoes", ("dim_prazo_religamento", "fato_validacao_parada"),
          "a cada decisão na tela Em análise; o prazo, quando a gestão muda o de um contrato (uma versão nova)",
          "nexus/torres/comando/paradas_tela.py e ferramentas/prazos_religamento.py", False,
          "registrado em 28/11/2026 antes de existir (regra 10). dim_prazo_religamento: 1 linha = 1 nível do prazo de "
          "religamento de 1 contrato numa versão (corte_pct, prazo_h, a janela, só dia útil, a fonte no contrato e a "
          "decisão da gestão); vale a versão mais nova de cada (cliente, usina_contem); sem linha, 6 h. Só acrescenta",
          so_cresce=True),
    Livro("nexus_kpi_usina_mes", ("fato_kpi_usina_mes", "atualizacao"), "de hora em hora (:47), uma máquina por vez, só "
          "quando as linhas mudam",
          "nexus/comando/kpi_mes.py (laço do app.py e do servir.py; NEXUS_KPI_PUBLICAR=0 desliga numa máquina)", False,
          "registrado em 27/11/2026 antes de existir (regra 10): nasce na 1ª volta depois do deploy. A aba Indicadores dos "
          "contratos lê dele; sem ele, faz a conta como antes",
          so_cresce=("fato_kpi_usina_mes",)),
    Livro("nexus_relatorios_emitidos", ("fato_relatorio_usina_mes", "fato_ajuste_validado", "fato_carteira_mes",
                                        "atualizacao"),
          "uma vez por pacote da Gestão O&M (a revisão nova do pacote grava de novo, inteiro)",
          "ferramentas/indicadores_emitidos.py (no PC, com o pacote fora do repositório; só grava se a conta bater o "
          "documento)", False,
          "registrado em 03/12/2026 antes de existir (regra 10). O kpi_mes lê dele a cada volta e põe os meses do pacote "
          "no nexus_kpi_usina_mes; a aba Indicadores dos contratos lê a carteira (a Thopen como bloco)"),
    Livro("nexus_chamados", ("fato_chamado",), "de hora em hora (:50), uma máquina por vez",
          "nexus/campo/chamados_acompanhamento.py (laço do Campo; NEXUS_CHAMADOS_PUBLICAR=0 desliga numa máquina)", True,
          "no banco desde 12/10/2026 (1ª gravação pelo Nexus do PC, conferida por GET: 18 linhas, 17 abertas e 1 em "
          "verificação, todas com usina); grava se a última gravação tiver mais de 50 min"),
    # um livro só do laço de 10 em 10 min (08/11/2026): a gravação troca o livro inteiro, e dividir o nexus_chamados com o
    # fato_chamado de hora em hora faria uma gravação apagar a aba da outra. É foto: encolhe quando os chamados fecham
    Livro("nexus_chamados_abertos", ("fato_chamado_aberto", "atualizacao"),
          "de 10 em 10 min (:03, :09, :24, :33, :43, :53), só o servidor (a lista central de OS só é fresca lá)",
          "nexus/torres/oscreator/chamados_abertos.py (servir.py; ligado desde 08/11/2026, LIGADO_PADRAO; "
          "NEXUS_CHAMADOS_ABERTOS=0 desliga numa máquina)", True,
          "registrado em 08/11/2026 antes da 1ª gravação; no banco desde 08/11/2026 06:14Z (1ª foto, conferida por GET: "
          "250 linhas, as 250 assinaturas e a da atualizacao conferem, 250 com equipamento_id e 248 com usina_id). O App "
          "de Campo lê (o aviso do tracker com chamado aberto na ronda) e trata a atualizacao com mais de 30 min como "
          "não lida"),
    Livro("nexus_os", ("fato_tarefa_os", "qualidade"), "de hora em hora (entre :10 e :20), uma máquina por vez",
          "nexus/campo/tarefas_os.py (laço do Campo; NEXUS_OS_PUBLICAR=0 desliga numa máquina)", True,
          "nasceu na 1ª gravação, à mão depois do ensaio (ferramentas/ensaio_tarefas_os.py --gravar, 18/10/2026: "
          "8.746 tarefas, conferidas por GET depois de gravar); grava só a leitura inteira do Fracttal e se a "
          "última gravação tiver mais de 50 min"),
    # as OS do cliente pela FAMA (11/11/2026, fase 1: sombra): o fato, os projetos da FAMA (a dimensão que a tela Base →
    # Ligações entre bases lê para ligar cada um à usina) e a qualidade. A dimensão só cresce: o projeto que some da FAMA
    # fica, com a ligação decidida dele; o fato segue a FAMA (até 5% a menos; abaixo disso é leitura incompleta)
    Livro(fato_os_fama.LIVRO, (fato_os_fama.ABA, fato_os_fama.ABA_DIM, "qualidade", "atualizacao"),
          "de 10 em 10 min (:05, :15, ..., :55), numa volta própria, só no servidor e com as três chaves; grava "
          "quando o sha do fato e da dimensão muda e uma vez por dia mesmo sem mudança (o batimento: "
          "atualizacao.situacao)",
          "nexus/dados/fama.py (a volta da FAMA, nexus/dados/carga.py ligar_fama) + nexus/dados/fato_os_fama.py", False,
          "registrado em 11/11/2026 antes da 1ª gravação (regra 10): nasce na 1ª volta do servidor depois do deploy. "
          "Lê a FAMA uma vez por volta (GET em blocos, 90 s para a resposta inteira, teto de 50 MB, sem seguir "
          "redirecionamento); erro, 401, 3xx ou resposta que não é lista não grava; o livro do banco "
          "que não vem inteiro, o de-para lido vazio e a leitura com menos de 95% das linhas do banco também não",
          so_cresce=(fato_os_fama.ABA_DIM,)),
    # a Zeladoria pronta para o dashboard do cliente (26/10/2026, Levi: "agora faz a mesma tela no dashboard do
    # cliente"; a decisão dele, pelo chat do Dashboard Thopen: o Nexus publica a visão e o 5080 só mostra). É VISÃO, não
    # fato: a conta da tela Zeladoria (nexus/campo/zeladoria.py) sobre o checklist das rondas, que só o Nexus lê
    Livro("nexus_zeladoria", ("zeladoria_semana", "atualizacao"),
          "de hora em hora (entre :32 e :37), só na máquina que relê o checklist das rondas (o servidor)",
          "nexus/campo/zeladoria_banco.py (laço do Campo; NEXUS_ZELADORIA_PUBLICAR=0 desliga; não liga onde "
          "NEXUS_CAMPO_AQUECER=0)", True,
          "registrado em 26/10/2026 antes de existir; nasceu na 1ª volta do servidor depois do deploy, 27/10/2026 às "
          "08:48 (687 linhas, 113 usinas, W33 a W44), conferida por GET: os totais pela linha mais recente de cada usina "
          "batem com a tela Zeladoria (30 com vegetação acima de 3, 21 com sujidade, 51 recomendações). Grava só com o "
          "checklist das rondas inteiro e novo (aprovadas relidas há menos de 3 h, fila da Aprovação há menos de 6 h), "
          "as rondas do banco sem erro e as OS de zeladoria presentes, e se a última gravação tiver mais de 50 min; "
          "troca o livro inteiro (as 12 semanas até a corrente)"),
    # a plataforma de zeladoria (o Radar de Fornecedores) dentro do Nexus (Levi, 03/11/2026: "trazer toda a estrutura da
    # plataforma de zeladoria com a mesma lógica e caminhos do BD"): as tabelas do Supabase com o mesmo nome, copiadas sob
    # comando até a troca; depois, a torre Zeladoria grava. Desenho: docs/superpowers/specs/2026-11-03-zeladoria-no-nexus-design.md
    *(Livro(nome, tuple(a for a, lv in zeladoria_tabelas.TABELAS.items() if lv == nome) + ("atualizacao",),
            "sob comando (ferramentas/copiar_zeladoria.py) até a troca; depois, a cada salvamento da torre Zeladoria",
            "nexus/zeladoria/copia.py (a cópia do Supabase do Radar); a torre Zeladoria depois da troca", True,
            obs, so_cresce=so)
      for nome, obs, so in (
          (zeladoria_tabelas.LIVRO_APP, "registrado em 03/11/2026 e gravado no mesmo dia (cópia da exportação das 17:07 UTC, 4.756 linhas nas 39 tabelas, conferidas uma a uma; em 06/11/2026, 5.148 linhas nas 41, com as duas do contrato de cada cliente): o estado do app da zeladoria, uma "
           "aba por tabela do Radar, com o dado pessoal, o texto livre e o nome do fornecedor cifrados", ()),
          (zeladoria_tabelas.LIVRO_FRACTTAL, "registrado e gravado em 03/11/2026: as rondas do Fracttal que o "
           "Radar lia (fracttal_rondas), o índice das fotos, o cursor da leitura e a última ronda de cada usina", ()),
          (zeladoria_tabelas.LIVRO_HISTORICO, "registrado e gravado em 03/11/2026: o registro de ações e as "
           "alterações das parcelas, das provisões e do cronograma, que só crescem", zeladoria_tabelas.HISTORICO))),
    # o SSO da zeladoria (a Integração de Segurança dos fornecedores: integração por vídeo, APR, EPI, vistoria, diário de
    # obra e cronograma), que morava no mesmo Supabase do Radar (Levi, 12/11/2026: "vamos migrar [...] pode pôr no mesmo
    # banco do Nexus"): as tabelas com o nome das views que o app usa, um livro por módulo. Regra em nexus/sso/CLAUDE.md
    *(Livro(nome, tuple(a for a, lv in sso_tabelas.TABELAS.items() if lv == nome) + ("atualizacao",),
            "a cada envio do site do SSO e a cada mudança da Gestão, em lote (desde 12/11/2026); a 1ª vez, a cópia "
            "sob comando (ferramentas/copiar_sso.py) da exportação do Supabase",
            "nexus/sso/gravacao.py, pela API do SSO (nexus/sso/api.py); a cópia em nexus/sso/copia.py", True,
            "registrado em 12/11/2026 e gravado no mesmo dia (a cópia da exportação de 12/11; o Supabase parou em 11/11); "
            "desde então o site do SSO grava pela API do Nexus; " + obs,
            so_cresce=tuple(a for a in sso_tabelas.SO_CRESCE if sso_tabelas.TABELAS.get(a) == nome))
      for nome, obs in (
          (sso_tabelas.LIVRO_INTEGRACAO, "a integração por vídeo: a sessão, as visualizações, as presenças (com CPF, "
           "telefone, e-mail e a assinatura, cifrados) e os perfis da gestão"),
          (sso_tabelas.LIVRO_APR, "as APR enviadas pelos fornecedores, com as assinaturas cifradas"),
          (sso_tabelas.LIVRO_EPI, "os checklists de EPI por serviço, com a assinatura cifrada"),
          (sso_tabelas.LIVRO_VISTORIA, "as vistorias antes e depois do serviço (a tabela public.checklists do Supabase)"),
          (sso_tabelas.LIVRO_DIARIO, "o diário de obra e a lista de usinas dele"),
          (sso_tabelas.LIVRO_CRONOGRAMA, "o cronograma dos fornecedores, o registro das alterações (só cresce) e a lista de "
           "fornecedores"),
          (sso_tabelas.LIVRO_ARQUIVOS, "o inventário dos arquivos do Storage (fotos, PDFs, vídeo): o arquivo em si ficou "
           "travado no Supabase; a lista guarda o caminho, o tamanho e o tipo de cada um"))),
    # a OS da zeladoria pelo link do terceiro (reunião de 25/11/2026; desenho em docs/superpowers/specs/2026-12-06-osg-
    # zeladoria-design.md): grão = 1 evento de 1 OS num dia; liga pela OS do Fracttal (`os_link`, o nº que o link põe,
    # conferido contra o Radar) e pela data; o CPF só como HMAC, o texto livre cifrado
    Livro(sso_tabelas.LIVRO_OSG, (sso_tabelas.ABA_OSG, "atualizacao"),
          "a cada justificativa do terceiro pelo link da OS e a cada liberação, prazo ou ida à nota pelas telas da "
          "Zeladoria, em lote (o gravador do SSO)",
          "nexus/sso/gravacao.py, pelo link da OS (nexus/sso/osg_rotas.py) e pelas telas OS em campo e Segurança das "
          "OS da torre Zeladoria", False,
          "registrado em 06/12/2026 antes de existir: nasce na 1ª mudança; até lá a leitura cria a aba vazia. "
          "1 linha = 1 evento (justificativa, excecao_cpf, excecao_apr, prazo, nota) de 1 OS num dia",
          so_cresce=(sso_tabelas.ABA_OSG,)),
    # as contas das empresas terceiras da zeladoria (07/12/2026; desenho em docs/superpowers/specs/2026-12-07-conta-
    # empresa-terceira-design.md): grão = 1 empresa do Radar; liga pelo fornecedor_id do Radar; usuário e hash da senha
    # cifrados, fora da API do site
    Livro(sso_tabelas.LIVRO_TERCEIROS, (sso_tabelas.ABA_CONTAS, sso_tabelas.ABA_SERVICOS, "atualizacao"),
          "a cada link de senha gerado pela zeladoria, senha criada pela empresa e conta desativada ou reativada, e a "
          "cada serviço criado, finalizado pelo terceiro, devolvido, cancelado ou aprovado (com a OS do Fracttal), em "
          "lote (o gravador do SSO)",
          "nexus/sso/gravacao.py, pela conta da empresa (nexus/sso/contas.py), pelo serviço (nexus/sso/servicos.py) e "
          "pelas telas OS em campo e Contas das empresas da torre Zeladoria", False,
          "registrado em 07/12/2026 antes de existir: nasce na 1ª mudança; até lá a leitura cria as abas vazias. "
          "dim_conta_terceiro: 1 linha = 1 empresa terceira (a conta dela, o estado de agora); fato_servico_zeladoria: "
          "1 linha = 1 serviço de uma empresa numa usina, do pedido à OS do Fracttal (retrato acumulado, uma data por "
          "marco)"),
    Livro("nexus_setores", ("dim_setor", "fato_decisao_setor"), "a cada mudança na aba Pessoas e setores de Base → Acessos",
          "nexus/cadastro/setores.py, pela tela Base > Acessos > Pessoas e setores", False,
          "registrado em 12/10/2026 antes de existir: nasce com o 1º setor criado na tela; a tela lê com cache de "
          "1 minuto e relê o banco antes de cada gravação",
          so_cresce=True),
    # quem não está no Fracttal (17/11/2026, Levi: "tem que ter a opção de inserir uma pessoa que não está no fracttal"):
    # a pessoa entra em Pessoas e setores e o setor dela vai no nexus_setores pelo id da faixa reservada
    Livro("nexus_pessoas_fora_fracttal", ("dim_pessoa_fora_fracttal",),
          "a cada Incluir pessoa e Tirar da lista na aba Pessoas e setores de Base → Acessos",
          "nexus/cadastro/pessoas_fora.py, pela tela Base > Acessos > Pessoas e setores", False,
          "registrado em 17/11/2026 antes de existir: nasce com a 1ª pessoa incluída. 1 linha = 1 pessoa, o estado de "
          "agora (trocado inteiro sob a trava, relido antes e conferido depois; tirar marca ativa = não e o id não "
          "volta). pessoa_fora_id a partir de 900.000.001 (o Fracttal ia até 2.072.681 em 17/11/2026): é ele que vai no "
          "fracttal_id do fato_decisao_setor. Nome e e-mail só cifrados (Cofre, a chave do cadastro); a pessoa liga pelo "
          "pessoa_hmac (o código do e-mail, como o login acha o setor); quem mudou só como HMAC",
          so_cresce=True),
    Livro("nexus_estrutura_usina", ("dim_supervisorio", "dim_cabine", "dim_inversor", "aba_equipamentos"),
          "a cada ligação de chave e a cada Salvar da tela Equipamentos das usinas, e a cada Salvar do modo de-para do "
          "tempo real (a plataforma, pelas rotas /t/base/equipamentos/depara/*)",
          "nexus/cadastro/estrutura_usina.py, pela tela Base > Equipamentos das usinas e pelo de-para do tempo real "
          "(salvar_depara)", False,
          "registrado em 13/10/2026 antes de existir: nasce com a 1ª chave do supervisório ligada na tela. Substitui, no "
          "Nexus, a aba Equipamentos do bd_performance (que segue como referência e não muda); a tela lê com cache de "
          "1 minuto e relê o banco antes de cada gravação. Quem mudou, só como HMAC (alterado_por_hmac). A aba "
          "aba_equipamentos é a VISÃO no formato da aba Equipamentos das chaves marcadas \"no lugar da aba\", refeita a "
          "cada gravação: a plataforma, o gêmeo, as Ligações e o coletor (quando ligado nele) trocam as linhas dessas "
          "chaves por ela. Desde 20/10/2026 (o de-para do tempo real), colunas no FIM: dim_cabine.potencia_regra e "
          "dim_inversor.potencia_regra, fracttal_ligado_por e conferido_em (listas em dominios.POTENCIA_REGRA e "
          "FRACTTAL_LIGADO_POR; a linha de antes lê vazio), e a visão leva o \"Código Fracttal\" do inversor e da UG "
          "depois dos IDs. O equipamento_id do ativo é derivado do código e conferido na dimensão de equipamento; o kWp "
          "do de-para é a regra do Levi (kWp do Registro mestre, a real ou, sem ela, a contratual, ÷ strings corretas da "
          "usina × strings do inversor)",
          so_cresce=("dim_supervisorio", "dim_cabine", "dim_inversor")),
    Livro("nexus_setor_telas", ("fato_decisao_tela_setor",), "a cada Salvar da seção Telas por setor (Base > Acessos)",
          "nexus/auth/setor_telas.py, pela tela Base > Acessos", False,
          "registrado em 12/10/2026 antes de existir: nasce com o 1º Salvar na tela; o portão de cada pedido e a "
          "tela leem com cache de 1 minuto, e a gravação relê o banco antes",
          so_cresce=True),
    Livro("nexus_relatorio_setor", ("fato_decisao_dono_relatorio",),
          "a cada Salvar da seção Setor de cada relatório (Relatórios > Central de emissão)",
          "nexus/auth/dono_relatorio.py, pela Central de emissão", False,
          "registrado em 14/10/2026 antes de existir: nasce com o 1º Salvar; livro próprio porque gravar troca o livro "
          "inteiro (no nexus_setor_telas uma gravação apagaria a outra aba); o portão e a Central leem com cache de 1 "
          "minuto, e a gravação relê o banco antes",
          so_cresce=True),
    Livro("nexus_pcm_curadoria", ("fato_decisao_curadoria",),
          "a cada carga da curadoria do PCM (ferramentas/carregar_curadoria_pcm.py; a tela de edição vem depois)",
          "nexus/pcm/acompanhamento/curadoria.py", True,
          "registrado em 14/10/2026 antes de existir e no banco desde a 1ª carga (GET em 27/10/2026: 56 linhas, todas de 14/10): nasce com a 1ª carga do arquivo do painel do PCM; o Acompanhamento "
          "lê com cache de 2 minutos, e a gravação relê o banco antes (troca o livro inteiro)",
          so_cresce=True),
    Livro("nexus_pcm_motivos", ("dim_motivo", "fato_decisao_motivo", "fato_decisao_backoffice"),
          "a cada marca de motivo (Quadro da semana e Fora da programação), a cada mudança no cadastro dos motivos e na "
          "lista do backoffice (Gerar a semana)",
          "nexus/pcm/motivos.py, pelas telas do PCM", True,
          "registrado em 16/10/2026 antes de existir; no banco (GET em 27/10/2026: 12 motivos, 124 decisões e 13 do backoffice): nasce com a 1ª gravação (o cadastro inicial, os 12 motivos do "
          "pedido do Levi, entra junto). As telas leem com cache de 1 minuto e a gravação relê o banco antes (troca o "
          "livro inteiro, as três abas juntas)",
          so_cresce=True),
    # o login por pessoa do Dashboard Thopen (14/10/2026): o Nexus é a fonte das contas; a senha, o 5080 grava no livro
    # dele (thopen_acessos · senhas, em CONHECIDAS)
    Livro("nexus_acessos_clientes", ("dim_conta_cliente",), "a cada ação na tela Acessos dos clientes",
          "nexus/contratos/acessos_clientes.py, pela tela Base > Acessos dos clientes", False,
          "registrado em 14/10/2026 antes de existir: nasce com a 1ª conta criada na tela. 1 linha = 1 conta (o estado "
          "atual; o livro é trocado inteiro sob a trava, relido antes e conferido depois). Nome e e-mail só cifrados, "
          "duas vezes: dados_5080 (selado para a pública do Dashboard Thopen, que lê a cada 2 min) e dados_nexus "
          "(Cofre, a chave do cadastro); o link de definir senha só como sha256; quem mudou só como HMAC",
          so_cresce=True),
    # os técnicos por usina (17/10/2026): o PCM põe e tira técnicos de cada usina; o App de Campo lê o executa daqui
    Livro("nexus_pcm_atribuicoes", ("fato_decisao_atribuicao",), "a cada decisão na tela Técnicos por usina",
          "nexus/pcm/atribuicoes.py, pela tela Técnicos por usina do PCM", True,
          "registrado em 17/10/2026 antes de existir; no banco (GET em 27/10/2026: 287 decisões): nasce com a 1ª decisão ou com a carga inicial (a regra da equipe "
          "do cadastro). A tela lê com cache de 1 minuto e a gravação relê o banco antes (troca o livro inteiro)",
          so_cresce=True),
    # os administradores do App de Campo (05/11/2026): escolhidos em Base → Acessos, lidos pelo App de 5 em 5 min. Livro
    # só deles (revisão de 05/11/2026): como aba do nexus_pcm_atribuicoes, um Nexus antigo que trocasse aquele livro
    # inteiro só com a aba dos técnicos os apagaria
    Livro("nexus_acessos_app_campo", ("fato_admin_app",),
          "a cada decisão na aba Administradores do App de Campo (Base → Acessos)",
          "nexus/pcm/admins_app.py, pela aba Administradores do App de Campo de Base → Acessos", False,
          "registrado em 05/11/2026 antes de existir: nasce com o 1º administrador posto na tela. A tela lê com cache de "
          "1 minuto e a gravação relê o banco antes (troca o livro inteiro); a leitura que não acha a aba do livro que "
          "existe não vira \"vazio\" (livros.abas_conferidas)",
          so_cresce=True),
    # o controle dos e-mails automáticos do App (24/11/2026): a regra que o Nexus escreve e o App relê de 5 em 5 min. Livro
    # só dele: um livro trocado inteiro com outras abas apagaria o histórico das regras
    Livro("nexus_email_controle", ("fato_email_regra",), "a cada mudança em Base › E-mails automáticos",
          "nexus/campo/emails_controle.py, pela tela Base › E-mails automáticos", False,
          "registrado em 24/11/2026 antes de existir: nasce com a 1ª regra publicada. A gravação relê o banco antes "
          "(troca o livro inteiro, sob trava) e confere a linha nova pela conta do App",
          so_cresce=True),
    Livro("nexus_email_regras", ("fato_email_regra",), "a cada mudança da regra de um e-mail do Nexus",
          "nexus/campo/emails_controle.py (alvo NEXUS), pela tela Base › E-mails automáticos", False,
          "registrado em 25/11/2026 antes de existir: nasce com a 1ª regra de um e-mail do Nexus (o e-mail criado na "
          "tela nasce com a regra \"desligado\")", so_cresce=True),
    Livro("nexus_email_modelos", ("fato_email_modelo",), "a cada e-mail criado, editado ou excluído na tela",
          "nexus/emails/modelos.py, pela tela Base › E-mails automáticos › Novo e-mail", False,
          "registrado em 25/11/2026 antes de existir; o modelo vai cifrado", so_cresce=True),
    Livro("nexus_email_envios", ("fato_envio_email",), "a cada 5 min, quando a fila dos e-mails do Nexus mandou algo",
          "nexus/emails/registro.py (o laço da fila, só na máquina que envia)", False,
          "registrado em 25/11/2026 antes de existir: nasce no 1º e-mail que o Nexus mandar. Guarda 35 dias (troca "
          "integral, encolhe de propósito: não é so_cresce)"),
    # a conferência das ligações (12/11/2026, Levi: "Quero uma análise das relações de dados e se as bases estão sendo
    # lincadas da maneira correta"): o ID gravado existe na dimensão? a chave do fato se repete? Uma vez por dia
    Livro("nexus_conferencia", ("qualidade", "atualizacao"), "1 vez por dia, na volta da carga de hora em hora",
          "nexus/dados/conferencia.py (o laço da carga)", False,
          "1 linha da qualidade = 1 coluna de ID (ou a chave) de 1 tabela, na última conferência: linhas, preenchidas, "
          "órfãs (o ID que a dimensão não tem) e as que repetem a chave. Trocado inteiro a cada conferência; só "
          "contagens, nenhum valor. Registrado em 12/11/2026 antes de existir: nasce na 1ª volta do servidor"),
    # os livros da Segurança · HSEQ, declarados na pasta dela (nexus/hseq/catalogo.py)
    *hseq_catalogo.LIVROS,
    # o uso das telas do OS Creator e os pedidos ao Fracttal, por hora (31/10/2026, etapa 0 do canto central do OS Creator):
    # um livro por mês, só cresce (a gravação relê o mês e troca as linhas de mesma chave)
    Livro(fato_uso_os.LIVRO_MOLDE, fato_uso_os.ABAS,
          "de hora em hora (:05) as horas fechadas vão ao disco do servidor; ao banco, uma vez por dia, às 04:45 "
          "(Brasília), só no servidor",
          "nexus/casca/uso_os.py (laço, ligado no servir.py) + nexus/dados/fato_uso_os.py", False,
          "registrado em 31/10/2026 antes da 1ª gravação (regra 10): nasce na 1ª gravação das 04:45 depois do deploy. Um "
          "livro por mês (AAAA_MM do hora_id, de Brasília) com três abas: o uso por rota, o detalhe do Fracttal por "
          "origem × método e o total da hora (1 linha por hora; a linha * que o contador entrega vai para ele). As três "
          "abas vão juntas a cada gravação, sobre o livro do mês relido (leitura curta não grava). Gravar o livro do mês "
          "inteiro a cada hora custaria ~7 s de processador num processo só (Ruling M): de hora em hora as linhas ficam "
          "no disco (casca/uso_os_pendente.json, até 3 dias), e o Raio-X lê o banco por cima do pendente. O banco fora "
          "deixa o pendente onde está e a gravação do dia seguinte leva tudo. Só contagens: nem pessoa nem setor (o corte "
          "por setor fica no disco do servidor)",
          so_cresce=True),
    # Mapa de equipe (08/11/2026): registrados antes da 1ª gravação (regra 10). Pontos: um livro por dia, que a T.I. apaga
    # com 7 dias e que, enquanto existe, só cresce (o gravador publica a união do diário com o banco; revisão final de
    # 08/11/2026); deslocamentos: um por mês, 1 ano
    Livro("nexus_equipe_pontos_AAAA_MM_DD", ("fato_ponto_equipe",),
          "o gravador em lote, a cada 5 min, quando o diário do dia tem ponto que o banco não tem",
          "nexus/campo/equipe/gravador.py, do diário que a rota /t/campo/equipe/posicoes enche", False,
          "registrado em 08/11/2026 antes da 1ª gravação (regra 10): nasce no 1º ponto do dia; a T.I. apaga o do dia "
          "com mais de 7 dias. Coordenada só cifrada. Só cresce enquanto existe: cada gravação é a união do diário "
          "com o banco (a máquina nova no meio do dia não encolhe o dia)", so_cresce=True),
    Livro("nexus_equipe_deslocamentos_AAAA_MM", ("fato_deslocamento_equipe",),
          "o gravador em lote, a cada 5 min, quando um deslocamento novo fecha",
          "nexus/campo/equipe/gravador.py, recalculado dos pontos de até 7 dias (pelo instante)", False,
          "registrado em 08/11/2026 antes da 1ª gravação (regra 10): nasce no 1º deslocamento do mês; guardado 6 "
          "meses (era 1 ano até a versão 6 do termo, 17/12/2026)",
          so_cresce=True),
    Livro("nexus_equipe_aparelhos", ("fato_evento_aparelho",),
          "a cada chave emitida ou revogada, levada pelo gravador em lote (a cada 5 min)",
          "a rota /t/campo/equipe/aparelho (e a de revogar), pelo jornal em disco e o gravador", False,
          "registrado em 08/11/2026 antes da 1ª gravação (regra 10): nasce na 1ª chave emitida", so_cresce=True),
    Livro("nexus_equipe_piloto", ("fato_decisao_piloto",), "a cada entrada ou saída do piloto",
          "nexus/campo/equipe, pela tela do Mapa de equipe", False,
          "registrado em 08/11/2026 antes da 1ª gravação (regra 10): nasce na 1ª decisão", so_cresce=True),
    Livro("nexus_equipe_acessos", ("fato_acesso_mapa",),
          "a cada abertura do mapa ou da rota, levada pelo gravador em lote (a cada 5 min)",
          "as rotas do Mapa de equipe, pelo jornal em disco e o gravador", False,
          "registrado em 08/11/2026 antes da 1ª gravação (regra 10): nasce na 1ª abertura (trilha da LGPD)",
          so_cresce=True),
    Livro("nexus_equipe_ciencias", ("fato_ciencia_termo",),
          "a cada ciência nova do termo que um lote do celular traz, levada pelo gravador em lote (a cada 5 min)",
          "a rota /t/campo/equipe/posicoes (os ajustes da casca 1.3.0), pelo jornal em disco e o gravador", False,
          "registrado em 17/12/2026 antes da 1ª gravação (regra 10): nasce na 1ª ciência da versão 6 do termo",
          so_cresce=True),
)
LIVRO_POR_NOME = {l.nome: l for l in LIVROS}
# Famílias de livro (um por período): o nome real casa pelo padrão, e as abas são as do Livro de molde no LIVROS.
FAMILIAS = {re.compile(r"^nexus_geracao_inversor_\d{4}_\d{2}$"): "nexus_geracao_inversor_AAAA_MM",
            re.compile(r"^nexus_almoxarifado_saldo_\d{4}_\d{2}$"): "nexus_almoxarifado_saldo_AAAA_MM",
            re.compile(r"^nexus_oscreator_uso_\d{4}_\d{2}$"): fato_uso_os.LIVRO_MOLDE,
            re.compile(r"^nexus_equipe_pontos_\d{4}_\d{2}_\d{2}$"): "nexus_equipe_pontos_AAAA_MM_DD",
            re.compile(r"^nexus_equipe_deslocamentos_\d{4}_\d{2}$"): "nexus_equipe_deslocamentos_AAAA_MM"}


def da_familia(livro: str, aba: str) -> bool:
    """A aba é de um livro de família registrado (ex.: nexus_geracao_inversor_2026_10 · fato_geracao_inversor_dia)."""
    for padrao, molde in FAMILIAS.items():
        if padrao.match(livro or ""):
            return aba in LIVRO_POR_NOME[molde].abas
    return False
# As abas que não são fato_/dim_/<dimensão>_historico/qualidade/atualizacao, e por quê (regra 10).
ABAS_FORA_DA_REGRA = {
    "feriados_locais": "a lista de feriados estaduais e municipais (a dim_data só tem os nacionais)",
    "qualidade_historico": "a qualidade do histórico (SCD2): sobreposição, buraco e membro sem vigente",
    "equipamento_apelido": "o que cada sistema chama de cada equipamento (o modelo do de_para das usinas)",
    "foto_ativos": "a foto dos ativos do Fracttal, renovada toda noite pelo leitor do servidor (1 linha = 1 item com 1 "
                   "código; o que saiu do Fracttal fica, com fora_do_fracttal_desde): insumo da dimensão de equipamento e "
                   "do catálogo de ativos do OS Creator na máquina sem cópia",
    "meses": "a lista dos livros do mês do inversor × dia, com o sha de cada um (a geração regrava só o mês que mudou)",
    "usinas_satelite": "a lista VIGENTE das usinas que recebem irradiação de satélite no BD (1 linha por usina: bd, aba, "
                       "modo, desde, kwp), refeita a cada decisão de Performance › ETMs › Satélite; é o que o coletor "
                       "lê (nexus/performance/satelite_controle.py)",
    "aba_equipamentos": "a visão da estrutura das usinas no formato da aba Equipamentos do bd_performance (as mesmas "
                        "colunas, com os IDs no fim), só das chaves marcadas \"no lugar da aba\": é o que deixa cada "
                        "leitor antigo da aba trocar a fonte sem ser reescrito (nexus/cadastro/estrutura_usina.py)",
    "zeladoria_semana": "a visão pronta da tela Zeladoria do Usinas 360° para o dashboard do cliente (26/10/2026): 1 linha "
                        "= usina × semana com leitura, os níveis da semana, a recomendação e a situação da zeladoria "
                        "em palavras do cliente; conta do Nexus (nexus/campo/zeladoria.py), não fato conformado: o "
                        "checklist das rondas que a origina não está no banco",
}
# as tabelas do SSO da zeladoria, com o nome das views que o app usa (12/11/2026)
ABAS_FORA_DA_REGRA.update({a: "cópia fiel da tabela do SSO da zeladoria (a Integração de Segurança), com o nome da view "
                              "que o app usa; os fatos vêm depois, a partir dela" for a in sso_tabelas.TABELAS
                           if a not in sso_tabelas.HISTORICO})
# as tabelas do Radar mantêm o nome do Supabase (o clone e a ponte usam o mesmo nome; os fatos vêm depois, a partir delas)
ABAS_FORA_DA_REGRA.update({a: "cópia fiel da tabela do Radar de Fornecedores (zeladoria), com o mesmo nome; os fatos "
                              "vêm depois, a partir dela" for a in zeladoria_tabelas.TABELAS
                           if not a.endswith("_historico")})


# As tabelas do banco que NÃO são fato nem livro do Nexus, cada uma com o papel e o porquê (Levi, 09/10/2026: "verifique
# se aparece a cada tabela nova que aparece"). O radar da Governança de dados (`radar.py`) compara a listagem do banco
# com o catálogo: aba que não é fonte ou destino de fato (FATOS), nem aba de livro do Nexus (LIVROS), nem aba de usina
# dos livros "1 aba por usina", nem está aqui, aparece como NOVA, sozinha. Para tirá-la de nova: vira fato, entra no LIVROS
# ou é declarada aqui dizendo o que é. A declaração é aba por aba (a aba nova num livro conhecido também aparece); "*"
# só no livro de teste. Nos livros "1 aba por usina", a aba declarada aqui não é aba de usina (a prévia não a lista).
PAPEIS_CONHECIDA = {"dimensao": "dimensão ou de-para", "controle": "controle da carga",
                    "apoio": "apoio do sistema de origem", "candidata": "candidata a fato",
                    "aposentada": "aposentada", "teste": "teste"}


@dataclass(frozen=True)
class Conhecida:
    livro: str
    abas: tuple                # os nomes exatos das abas; ("*",) = o livro inteiro (só teste)
    papel: str                 # PAPEIS_CONHECIDA
    motivo: str


CONHECIDAS = (
    Conhecida("cadastro_nexus", ("clientes", "equipes", "pessoas", "usinas", "de_para", "regioes_campo"), "dimensao",
              "o cadastro do Nexus: de onde saem as dimensões usina, cliente, equipe (com a região de campo) e pessoa, "
              "e o de-para dos sistemas"),
    Conhecida("cadastro_nexus", ("atualizacao",), "controle", "quando e de onde o cadastro foi publicado"),
    Conhecida("de_para_trackers", ("De-Para Trackers", "Resumo por usina", "Pendências"), "dimensao",
              "o de-para dos trackers do supervisório; a dimensão de equipamento lê dele o apelido 'Supervisório · "
              "tracker'"),
    Conhecida("falhas_performance", ("atualizacao",), "controle",
              "o controle da publicação da plataforma: as linhas de cada aba no mês"),
    # 29/10/2026: a Thopen pelas normalizações do COS vai nas abas de sempre (disponibilidade_dia e _os_dia, com fonte e
    # protecoes); estas guardaram a conta de antes só para o cliente do Dashboard Thopen até o Levi liberar
    Conhecida("falhas_performance", ("disponibilidade_dia_fracttal", "disponibilidade_os_dia_fracttal"), "aposentada",
              "a disponibilidade de antes da Thopen (só do Fracttal), para o cliente do Dashboard Thopen até a liberação "
              "da conta pelas normalizações do COS: gravadas de 29 a 30/10/2026; a plataforma parou de gravar na "
              "liberação (\"garanta que a única fonte seja a de normalizações\"); ficam no banco porque a API não apaga"),
    Conhecida("campo_nexus", ("rondas", "atualizacao"), "aposentada",
              "do coletor do Fracttal do Nexus, desligado em 05/10/2026 (o fato dele se aposentou); fica no banco "
              "porque a API não apaga livro"),
    # o catálogo de itens do inventário do Fracttal que o App publica a cada ciclo (25/10/2026): a fonte da
    # nexus_almoxarifado · dim_item_almox
    Conhecida(almoxarifado.LIVRO_ITENS, (almoxarifado.ABA_ITENS,), "dimensao",
              "os itens do inventário do Fracttal (peças e insumos) que estavam na lista no último ciclo da varredura do "
              "App: código, nome, unidade, família, avariado e, desde 30/10/2026, a criticidade e a Curva ABC do "
              "cadastro da peça no Fracttal; a fonte da dimensão do item do almoxarifado"),
    Conhecida("gemeo_digital", ("usina", "equipamento", "alias", "modelo"), "apoio",
              "o cadastro próprio do gêmeo digital: as 25 usinas, os equipamentos, os apelidos e os modelos dele"),
    Conhecida("gemeo_digital", ("cascata_dia", "evento"), "aposentada",
              "o detalhe do cálculo de perda do gêmeo, sem gravação desde 07/12/2026: o gêmeo guarda no banco dele; "
              "a retirada é pedido à T.I."),
    Conhecida("plataforma_series", ("trk_cobertura", "issues_history", "issues_active", "perdas_strings",
                                    "paradas_book", "perdas_dias", "paradas_fontes"), "candidata",
              "séries que a plataforma de performance grava e lê de volta (cobertura dos trackers, alertas, perdas de "
              "string, paradas do book); o fato catalogado é a trk_eventos"),
    Conhecida("plataforma_series", ("_meta",), "controle", "o controle da gravação das séries da plataforma"),
    Conhecida("plataforma_estado", ("strings_trancadas", "verified", "manutencao", "tracking", "etm_tickets",
                                    "os_atribuidas", "comentarios", "comments", "trackers_notas", "trackers_garantia",
                                    "trackers_notas_local"), "apoio",
              "o estado das telas da plataforma de performance (marcações, comentários e notas dos analistas)"),
    Conhecida("plataforma_estado", ("_meta",), "controle", "o controle da gravação do estado da plataforma"),
    Conhecida("tickets_performance", ("Comentários", "Base de dados - Usinas", "Edicoes do app v3"), "apoio",
              "abas de apoio da planilha de tickets: comentários, cadastro de usinas e o histórico das edições"),
    Conhecida("tickets_performance", ("Home", "Aux", "Check", "Resumo - Trackers", "Base de dados - Dashboard",
                                      "Base de dados - Usinas (desatu)", "Tracker", "Edicoes do app",
                                      "Edicoes do app v2"), "aposentada",
              "painéis e listas da planilha, paradas desde a última subida dela (14/09/2026), e o histórico das edições "
              "nos formatos antigos (copiado para a v3); ninguém lê, e a retirada é pedido à T.I."),
    # a Desligamentos saiu daqui em 28/11/2026: é a fonte do fato parada_religamento (as paradas até 30/09/2026)
    Conhecida("tickets_performance", ("Inv. com baixa perfor.", "Inv. com lim. de potência"),
              "candidata", "listas de acompanhamento da planilha de tickets (inversores com baixa performance ou com "
                           "limitação de potência), ainda sem fato no catálogo"),
    Conhecida("bd_thopen", ("Dados Gerais Usinas", "Clientes", "zz Caroá - Cliente"), "apoio",
              "o cadastro das usinas e dos clientes na planilha do coletor; o cadastro que vale é o do Nexus"),
    Conhecida("bd_thopen", ("Dados Mensais 2026", "Histórico Carteira", "Histórico Polaris"), "candidata",
              "históricos mensais (2026, por carteira, Polaris) que o fato Meta e histórico mensal ainda não lê"),
    Conhecida("bd_performance", ("Info Geral", "Base UFV", "Equipamentos", "BD_Trackers", "Aux"), "apoio",
              "o cadastro da planilha do coletor: as usinas (a Info Geral dá o Código Fractal das abas), os "
              "equipamentos e os trackers"),
    Conhecida("bd_performance", ("Info Mensal",), "candidata",
              "os dados mensais das usinas do BD_Performance, ainda sem fato no catálogo"),
    Conhecida("bd_performance", ("Ibirapuã I - Backup", "Falhas", "Trackers", "PVSyst", "Acumulado Anual"), "apoio",
              "abas ocultas da planilha (cópia de segurança, falhas antigas, PVSyst, acumulado)"),
    # o mapa de fórmulas dos BDs (11/11/2026, a tela Coletas da Performance; Levi: "Aceito também sua recomendação"): o
    # bd_performance e o bd_thopen sobem só valores (27/08/2026), e o Conversor não pode escrever por cima de fórmula.
    # Registrado ANTES de existir; quem grava é a coleta, na mesma subida do BD (nexus/performance/coletas/CLAUDE.md)
    Conhecida("bd_formulas", ("formulas_bd_performance", "abas_bd_performance", "formulas_bd_thopen", "abas_bd_thopen"),
              "apoio",
              "o mapa de fórmulas do BD_Performance e do BD_Thopen, que a coleta sobe junto com cada BD (o banco recebe "
              "só valores): formulas_<bd> = 1 linha por TRECHO de células com fórmula seguidas na mesma coluna (aba, "
              "coluna 1-based, linha_de, linha_ate do Excel, cabeçalho, o texto da 1ª célula sem o '=', subida_em; "
              "16/11/2026: 167 mil células em ~1.400 trechos); abas_<bd> = 1 linha por aba do Excel naquela subida (as "
              "abas renomeadas ficam velhas no banco). Escreve o src/mapa_formulas.py da coleta, logo depois de cada BD. "
              "A tela Coletas só usa o BD do banco com o mapa da mesma subida"),
    Conhecida("os_creator", ("temas", "chamados_obs"), "apoio",
              "a configuração do OS Creator (temas, observações dos chamados)"),
    Conhecida("os_creator", ("plataforma",), "aposentada",
              "o endereço do túnel antigo da plataforma: desde 22/12/2026 o endereço é fixo e ninguém lê; a retirada é "
              "pedido à T.I."),
    Conhecida("thopen_acessos", ("senhas",), "apoio",
              "as senhas do login por pessoa do Dashboard Thopen (14/10/2026): o 5080 grava 1 linha a cada senha "
              "definida pelo link (o hash scrypt, cifrado com a chave dele); o Nexus lê só quando cada conta definiu"),
    Conhecida("thopen_pedidos", ("atualizacao",), "controle",
              "o pedido do Atualizar do Dashboard Thopen (03/11/2026): o 5080 grava 1 linha a cada clique da conta da "
              "Grid (só a hora, sem quem pediu); o Nexus confere de minuto em minuto e grava as normalizações do COS na "
              "hora (nexus/cos/normalizacoes_banco.py)"),
    Conhecida("thopen_disp_excecao", ("disp_dia",), "apoio",
              "a disponibilidade de outubro/2026 por exceção, da planilha do Levi (06/11/2026: \"será uma exceção para "
              "outubro!\"): 1 linha = parte da usina × dia, com o kWp da parte; o Dashboard Thopen pondera as partes e "
              "usa o número no lugar da conta das OS e dos comentários, só nesse mês (thopen/disp_excecao.py da "
              "plataforma); gravada uma vez, de fora do 5080"),
    Conhecida("thopen_disp_fechamento", ("disp_dia",), "apoio",
              "a disponibilidade dos meses FECHADOS do Dashboard Thopen (13/11/2026, o cliente validou outubro num dia e "
              "no outro os números tinham mudado): 1 linha = usina do 5080 × dia de um mês fechado, o número que o "
              "dashboard mostrava na hora de fechar; o 5080 grava no dia 10 do mês seguinte (outubro/2026 fechado na "
              "mão em 13/11) e lê dali, no lugar de qualquer conta (thopen/disp_fechamento.py da plataforma)"),
    Conhecida("thopen_pvop_disp", ("disp_dia",), "apoio",
              "a disponibilidade do relatório diário da PV Operation, o monitoramento da Thopen (26/11/2026, conferida com "
              "a conta da Grid pelas ocorrências do COS): 1 linha = usina da PV Operation × dia, com a usina do 5080 e o "
              "kWp da parte; a conta Grid sobe o zip do e-mail no 5080, que grava e troca o dia que chega de novo "
              "(thopen/pvop_relatorio.py da plataforma)"),
    Conhecida("thopen_pvop_periodo", ("periodo",), "apoio",
              "os trechos dos inversores do mesmo relatório da PV Operation (26/11/2026): 1 linha = 1 trecho de 10 min ou "
              "mais de um inversor com potência ativa zerada ou sem comunicação; o 5080 grava junto com o thopen_pvop_disp"),
    Conhecida("thopen_pvop_justificativa", ("justificativa",), "apoio",
              "a justificativa da diferença entre a PV Operation e a conta da Grid (26/11/2026): 1 linha = usina do 5080 × "
              "dia, só o texto e a hora (quem escreveu não vai ao banco), a mais nova vence; a conta Grid escreve na aba "
              "Conferência PV Operation do 5080"),
    Conhecida("thopen_comentarios", ("comentarios",), "apoio",
              "os Comentários adicionais das usinas no Dashboard Thopen (11/12/2026, vários por usina, de toda conta que "
              "vê a usina; só quem escreveu edita ou exclui): 1 linha = 1 ação (criou, editou, apagou) sobre 1 comentário, "
              "só acrescentada; o texto vai selado com a chave do 5080 (o Nexus não abre) e quem escreveu só como "
              "conta_id; o 5080 grava e lê (thopen/comentarios_extra.py da plataforma)"),
    Conhecida("email_tipos_app_campo", ("Tipos",), "apoio",
              "o catálogo dos e-mails automáticos do App (v380, 24/11/2026): uma linha por tipo, com o destino padrão "
              "como PAPEL, se está ligado, de onde vem a regra (Nexus ou App Setting), o modo e os números de 7 dias; "
              "o App publica de hora em hora aos :25. Base › E-mails automáticos lê"),
    Conhecida("organizacao_app_campo", ("Atribuicoes",), "apoio",
              "a foto das atribuições do App de Campo (usina × pessoa em HMAC × papel), publicada pelo App para o PCM "
              "comparar na tela Técnicos por usina antes de o App passar a ler o nexus_pcm_atribuicoes (17/10/2026); "
              "sai quando a troca estiver feita"),
    Conhecida("pendencias_app_campo", ("Pendencias",), "apoio",
              "o que está travado no App de Campo e ninguém vê (v404, 15/12/2026): fila parada, execução de outra pessoa, "
              "registro esperando a APR do dia e almoxarifado sem par, 60 dias com as resolvidas, de hora em hora; o "
              "Raio-X (aba Pendências do App) lê e mostra as abertas; não vira fato"),
    Conhecida("zz_teste_claude_apagar", ("*",), "teste",
              "livro de teste da API, criado para provar a gravação; nunca é dado (a API não apaga livro)"),
)


def conhecida(livro: str, aba: str):
    """A declaração da aba em CONHECIDAS, ou None."""
    for c in CONHECIDAS:
        if c.livro == livro and (aba in c.abas or c.abas == ("*",)):
            return c
    return None


def aba_segue_a_regra(aba: str) -> bool:
    return (aba.startswith(("fato_", "dim_")) or aba.endswith("_historico") or aba in ("qualidade", "atualizacao")
            or aba in ABAS_FORA_DA_REGRA)


def conformado(f: Fato) -> bool:
    return f.estado == "conformado"


def ativos() -> list:
    """Os fatos que contam: sem os aposentados e sem os que viraram fonte de outro (`parte`)."""
    return [f for f in FATOS if f.estado not in ("aposentado", "parte")]


def resumo() -> dict:
    """Os números do topo da tela: quantos fatos, quantos já ligados por ID, quantos montados, quantos fora."""
    at = ativos()
    return {"fatos": len(at), "dimensoes": len(DIMENSOES), "conformados": sum(conformado(f) for f in at),
            "montados": sum(f.estado == "montado" for f in at), "fora": sum(f.estado == "fora" for f in at),
            "livros": len(LIVROS)}
