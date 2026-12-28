"""Os setores que o CÓDIGO conhece, pelo `setor_id` do `dim_setor` (livro `nexus_setores`; Base → Acessos → Pessoas e
setores).

04/11/2026, Levi, antes de renomear setores: "logo mais vou fazer alterações, não podemos ficar dependente de texto". Até
aqui o código achava o setor pelo NOME, sem acento nem caixa: renomear quebrava calado, sem erro, e o "Responsável UFV" do
banco já não casava com o "Responsáveis UFV" do código (as telas do PCM e do Campo que são do setor 10 não abriam
sozinhas para ele, e ele não marcava o motivo das tarefas). O ID nunca muda nem volta a ser usado (excluir só marca
`excluido`, `cadastro/setores.py`); o nome fica só para mostrar.

Setor novo que o código precise conhecer: o ID dele aqui, lido em Base → Acessos → Pessoas e setores (ou no livro), e o
`tests/test_setor_por_id.py` cobra que toda tela e toda regra usam um destes.
"""
ENGENHARIA = 1
PERFORMANCE = 2
ZELADORIA = 3
SEGURANCA = 4
COS = 5
SUPERVISAO_CAMPO = 6
CHAMADOS = 7
PCM = 9
RESPONSAVEL_UFV = 10
# 17/12/2026 (a versão 6 do termo do Nexus Field: o Supervisor de Contrato vê o Mapa de equipe como o COS); o 11 é a
# Manutenção, que o código não usa
SUPERVISOR_CONTRATO = 12
# 28/12/2026, Levi: "sempre que um profissional de campo logar no Nexus, ele vai ter aquela visão ali do técnico [...] a
# visão dele vai ser limitada a isso". Quem é deste setor só tem a visão do técnico (`setor_telas._acesso_do_profissional`)
PROFISSIONAL_CAMPO = 14

# os IDs desta lista, para o teste e para quem precisa conferir
# o setor dos CLIENTES (07/11/2026): não mora no dim_setor (não há pessoa do Fracttal nele); é quem entra pelo acesso
# de cliente (`auth/clientes.py`). As telas dele se marcam em Base → Acessos como as de qualquer setor, mas só as que
# recortam pelas usinas do cliente (`Tela.do_cliente`). Fora de TODOS de propósito: nenhuma tela é DONA dele
CLIENTES = 900
# o setor dos TÉCNICOS de campo (25/12/2026), do mesmo jeito: não mora no dim_setor; é quem executa em alguma usina pelo
# PCM › Técnicos por usina e não tem setor (`campo/tecnicos.py`; o que tem é o PROFISSIONAL_CAMPO). Só as telas da visão do
# técnico (`Tela.do_tecnico`), todas, sem marcar (28/12/2026): o ID segue como o destinatário da Nova demanda
TECNICOS = 901

TODOS = frozenset({ENGENHARIA, PERFORMANCE, ZELADORIA, SEGURANCA, COS, SUPERVISAO_CAMPO, CHAMADOS, PCM, RESPONSAVEL_UFV,
                   SUPERVISOR_CONTRATO, PROFISSIONAL_CAMPO})
