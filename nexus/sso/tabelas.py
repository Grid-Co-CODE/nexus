"""O mapa das tabelas do SSO: de onde cada uma veio no Supabase, a aba e o livro do Nexus, e o que vai cifrado.

A aba tem o nome da view que o app do SSO usa (`public.iv_presencas` etc.), para a futura ponte do app falar com o Nexus
sem tradução; a vistoria, que no Supabase era a tabela solta `public.checklists`, vira `vistoria_checklists` (o nome
"checklists" sozinho não diz de quê). Um livro por módulo: o banco recebe um arquivo por livro, e as assinaturas dentro
das linhas pesam (o APR passa de 4 MB).
"""
LIVRO_INTEGRACAO = "nexus_sso_integracao"
LIVRO_APR = "nexus_sso_apr"
LIVRO_EPI = "nexus_sso_epi"
LIVRO_VISTORIA = "nexus_sso_vistoria"
LIVRO_DIARIO = "nexus_sso_diario"
LIVRO_CRONOGRAMA = "nexus_sso_cronograma"
LIVRO_ARQUIVOS = "nexus_sso_arquivos"
# a OS da zeladoria pelo link do terceiro (06/12/2026, reunião de 25/11): os eventos de cada OS por dia (a justificativa
# do dia sem trabalho, as liberações da Grid, o prazo, as linhas levadas à nota do Fracttal). Nasceu depois da cópia de
# 12/11: o banco não o tem até a 1ª mudança, e a leitura cria a aba vazia (`leitura.ler_banco`)
LIVRO_OSG = "nexus_sso_osg"
# as contas das empresas terceiras e os serviços de zeladoria que a zeladoria cria no Nexus (07/12/2026, Levi: "Uma conta
# por empresa"; "a zeladoria criaria um OS fora do fractal... ao finalizar, que viraria um OS"). Também nasceu depois da
# cópia: vazio até a 1ª mudança
LIVRO_TERCEIROS = "nexus_sso_terceiros"

# tabela do Supabase (esquema.tabela) -> (aba no Nexus, livro)
ORIGEM = {
    "integracao_video.sessoes_video": ("iv_sessoes_video", LIVRO_INTEGRACAO),
    "integracao_video.visualizacoes": ("iv_visualizacoes", LIVRO_INTEGRACAO),
    "integracao_video.presencas": ("iv_presencas", LIVRO_INTEGRACAO),
    "integracao_video.perfis": ("iv_perfis", LIVRO_INTEGRACAO),
    "apr.submissoes": ("apr_submissoes", LIVRO_APR),
    "epi.checklists": ("epi_submissoes", LIVRO_EPI),
    "public.checklists": ("vistoria_checklists", LIVRO_VISTORIA),
    "diario.registros": ("diario_registros", LIVRO_DIARIO),
    "diario.usinas": ("diario_usinas", LIVRO_DIARIO),
    "cronograma.periodos": ("cronograma_periodos", LIVRO_CRONOGRAMA),
    "cronograma.periodos_historico": ("cronograma_historico", LIVRO_CRONOGRAMA),
    "cronograma.fornecedores": ("cronograma_fornecedores", LIVRO_CRONOGRAMA),
}
# o inventário dos arquivos do Storage (fotos, PDFs, vídeo): o arquivo em si ficou travado no Supabase em 11/11/2026; a
# lista diz o que existia, para resgatar depois sem perder a referência de nenhum
ABA_ARQUIVOS = "arquivos"
COLUNAS_ARQUIVOS = [("chave", "text"), ("bucket", "text"), ("caminho", "text"), ("bytes", "bigint"), ("tipo", "text"),
                    ("criado_em", "timestamp with time zone")]

# grão: um evento de uma OS num dia. `evento` e `motivo` são listas fechadas (em claro); `os_link` é o nº da OS do
# Fracttal que o link põe, conferido contra o Radar (em claro: é a ligação); o texto livre e quem fez vão cifrados. O
# `excecao_cpf` (o CPF liberado, só como HMAC) é de 06/12/2026: saiu com a conta da empresa em 07/12, e os antigos ficam
# no livro sem valer
ABA_OSG = "fato_evento_osg"       # regra 10 do catálogo: aba de livro do Nexus é fato_ ou dim_
COLUNAS_OSG = [("id", "uuid"), ("os_link", "text"), ("data", "date"), ("evento", "text"), ("motivo", "text"),
               ("texto", "text"), ("cpf_hmac", "text"), ("ate", "date"), ("prazo_fim", "date"), ("por", "text"),
               ("criado_em", "timestamp with time zone")]
# grão: 1 empresa terceira do Radar (`fornecedor_id`, em claro: é a ligação). Usuário, nome da empresa, o hash da senha
# (scrypt do werkzeug) e quem gerou o link vão cifrados como todo texto do SSO. `geracao` conta os links de senha (o link
# leva o número: vale uma vez, e o novo mata o velho); `sessao` avança a cada senha nova (quem entrou antes sai). Fora
# das `VIEWS`: a API do site não lê esta aba
ABA_CONTAS = "dim_conta_terceiro"
COLUNAS_CONTAS = [("id", "uuid"), ("fornecedor_id", "text"), ("empresa", "text"), ("usuario", "text"),
                  ("senha_hash", "text"), ("geracao", "integer"), ("sessao", "integer"), ("ativa", "boolean"),
                  ("link_em", "timestamp with time zone"), ("link_por", "text"), ("senha_em", "timestamp with time zone"),
                  ("criado_em", "timestamp with time zone")]
# grão: 1 serviço de zeladoria que a zeladoria cria para uma empresa terceira numa usina, do pedido à OS do Fracttal
# (07/12/2026, Levi: "a zeladoria criaria um OS fora do fractal ... ao ele finalizar, que viraria um OS ... com todo o
# histórico"). Um retrato acumulado (Kimball): uma linha por serviço, com a data de cada marco. `os_link` é a chave do
# link e dos registros (S<numero>), em claro como nas outras abas; usina_id e fornecedor_id são do Radar. O texto vai
# cifrado como todo texto do SSO. Fora das `VIEWS`: a API do site não lê esta aba
ABA_SERVICOS = "fato_servico_zeladoria"
COLUNAS_SERVICOS = [("id", "uuid"), ("numero", "integer"), ("os_link", "text"), ("usina_id", "text"), ("usina", "text"),
                    ("servico", "text"), ("descricao", "text"), ("fornecedor_id", "text"), ("empresa", "text"),
                    ("data_inicio", "date"), ("data_fim", "date"), ("status", "text"),
                    ("criado_em", "timestamp with time zone"), ("criado_por", "text"),
                    ("finalizado_em", "timestamp with time zone"), ("finalizado_por", "text"), ("final_texto", "text"),
                    ("devolvido_em", "timestamp with time zone"), ("devolvido_motivo", "text"),
                    ("cancelado_em", "timestamp with time zone"), ("cancelado_motivo", "text"),
                    ("data_inicio_real", "date"), ("data_fim_real", "date"),
                    ("aprovado_em", "timestamp with time zone"), ("aprovado_por", "text"),
                    ("os_fracttal", "text"), ("os_fracttal_id", "text"), ("os_pedido_em", "timestamp with time zone"),
                    ("os_erro", "text"), ("atualizado_em", "timestamp with time zone"), ("checklist", "jsonb")]
# a lista do Radar (`SERVICOS` do clone), com o nome para a tela
SERVICOS = {"rocagem": "Roçagem", "limpeza_modulos": "Limpeza de módulos", "poda_quimica": "Poda química",
            "outro": "Outro"}
STATUS_SERVICO = {"em_campo": "Em campo", "finalizado": "Aguardando revisão", "concluido": "Concluído",
                  "cancelado": "Cancelado"}
EVENTOS = ("justificativa", "excecao_cpf", "excecao_apr", "prazo", "nota")
MOTIVOS = {"chuva": "Chuva", "folga": "Folga", "imprevisto": "Acidente ou imprevisto no trajeto",
           "aguardando_grid": "Aguardando liberação da Grid Co.", "outro": "Outro"}
# as colunas que o link acrescenta às abas que o site já usa: `os_link` (a ligação em claro; o `numero_os` digitado
# segue cifrado), a hora em que a APR foi aberta no aparelho, e o avanço, as pendências e a data de cada foto do RDO
COLUNAS_NOVAS = {"apr_submissoes": [("os_link", "text"), ("aberta_em", "timestamp with time zone")],
                 "epi_submissoes": [("os_link", "text")],
                 "diario_registros": [("os_link", "text"), ("avanco", "text"), ("avanco_pct", "integer"),
                                      ("pendencias", "text"), ("fotos_datas", "jsonb")],
                 # o checklist da atividade (07/12/2026, `checklist.py`): a cópia do tema e as respostas do terceiro
                 ABA_SERVICOS: [("checklist", "jsonb")]}

TABELAS = {aba: livro for aba, livro in ORIGEM.values()} | {ABA_ARQUIVOS: LIVRO_ARQUIVOS, ABA_OSG: LIVRO_OSG,
                                                              ABA_CONTAS: LIVRO_TERCEIROS,
                                                              ABA_SERVICOS: LIVRO_TERCEIROS}
# os sete livros da cópia de 12/11/2026 (`copia.py` grava só estes)
LIVROS_DA_COPIA = (LIVRO_INTEGRACAO, LIVRO_APR, LIVRO_EPI, LIVRO_VISTORIA, LIVRO_DIARIO, LIVRO_CRONOGRAMA,
                   LIVRO_ARQUIVOS)
LIVROS = LIVROS_DA_COPIA + (LIVRO_OSG, LIVRO_TERCEIROS)
NOMES_LIVROS = {LIVRO_INTEGRACAO: "SSO · integração de segurança", LIVRO_APR: "SSO · APR", LIVRO_EPI: "SSO · EPI",
                LIVRO_VISTORIA: "SSO · vistoria", LIVRO_DIARIO: "SSO · diário de obra",
                LIVRO_CRONOGRAMA: "SSO · cronograma", LIVRO_ARQUIVOS: "SSO · inventário dos arquivos",
                LIVRO_OSG: "SSO · OS da zeladoria pelo link", LIVRO_TERCEIROS: "SSO · contas e serviços dos terceiros"}
# só cresce: o registro das alterações do cronograma
HISTORICO = ("cronograma_historico", ABA_OSG)
# as abas que nunca encolhem (12/11/2026, com o SSO gravando pelo Nexus): o RLS do Supabase não deixava apagar linha nelas
# (a presença, a visualização, a APR e a vistoria, que só ganha a marca de excluída), e o inventário dos arquivos só
# cresce. A trava do `livros.publicar` recusa a gravação que as encolheria. A lista de usinas do diário fica de fora: o
# fornecedor escreve nela sem lista fechada (já escreveu o nome de uma pessoa), e o administrador tira o que não é usina
SO_CRESCE = HISTORICO + ("iv_visualizacoes", "iv_presencas", "apr_submissoes", "vistoria_checklists", ABA_ARQUIVOS)

# ── colunas cifradas ────────────────────────────────────────────────────────────────────────────────────────────────
# Cifrado por padrão, como na Zeladoria (regra 8 de nexus/dados/CLAUDE.md): todo texto, JSON e lista. O SSO guarda CPF,
# telefone, e-mail, nome de quem assina e a própria assinatura em base64 dentro das linhas. Fica em claro só o que liga o
# dado ao tempo: ids, datas, estados, serviço e fase. Número, booleano, data, hora e uuid nunca são cifrados (o tipo vem
# do Postgres, anotado na exportação).
# A USINA VAI CIFRADA (12/11/2026, na volta do SSO a funcionar): no SSO ela é texto que o fornecedor DIGITA, e um
# fornecedor digitou o nome de uma pessoa como usina (5 vistorias e a lista de usinas do diário), que a 1ª cópia deixou
# em claro na API de leitura aberta. Ligar a usina do SSO ao cadastro, quando vier, é pelo de-para, não pelo texto em
# claro. A leitura aceita o texto em claro da cópia antiga (só decifra o que está cifrado); a página do administrador
# (`/t/sso/admin`, "Regravar cifrado") regrava os livros com a regra de agora.
# A revisão do mesmo dia achou a mesma porta em outros textos que o fornecedor escreve sem lista fechada (o número da OS,
# o serviço da vistoria e do diário, o número do certificado): também cifrados. Em claro, só o que é lista fechada e
# conferida (os estados, a origem, a fase da vistoria, que a API só aceita "antes" ou "depois", o serviço do EPI, com o
# CHECK do esquema) e o que o sistema escreve (o bucket e o tipo do inventário, a ação do cronograma, da Gestão).
_CLARO = {"id", "status", "status_aprovacao", "fase", "origem", "acao", "bucket", "tipo", "os_link"}
_CLARO_SUFIXOS = ("_id", "_em", "_at")
_CLARO_PREFIXOS = ("data_", "status_")
# a usina do diário e o fornecedor do cronograma são a chave da linha e são texto digitado (o MEI é pessoa): cifrados,
# com o contexto da chave (`sso/<aba>/-/<coluna>`, o `guardar`)
_CLARO_POR_ABA = {("epi_submissoes", "servico"), (ABA_OSG, "evento"), (ABA_OSG, "motivo"), (ABA_SERVICOS, "servico")}
_NAO_TEXTO = ("integer", "bigint", "smallint", "numeric", "real", "double precision", "boolean", "date", "time",
              "timestamp", "interval", "uuid")


def coluna_cifrada(aba: str, coluna: str, tipo: str | None = None) -> bool:
    c = str(coluna or "").strip().lower()
    t = str(tipo or "").strip().lower()
    if t.startswith(_NAO_TEXTO):
        return False
    if (aba, c) in _CLARO_POR_ABA or c == "data":
        return False
    return not (c in _CLARO or c.endswith(_CLARO_SUFIXOS) or c.startswith(_CLARO_PREFIXOS))
