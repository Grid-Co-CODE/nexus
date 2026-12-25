"""Configuração do Nexus: lê o .env e se recusa a subir se faltar variável.

Por que abortar no boot: na plataforma de Performance o coletor já ficou sem credencial em silêncio
depois de uma mudança de pasta (o .env era procurado relativo ao diretório de trabalho), e ninguém
percebeu até a coleta falhar. Aqui o .env é achado pelo caminho do próprio projeto e a falta de uma
variável derruba o processo com o nome dela na mensagem.
"""
import os
from pathlib import Path
from typing import Mapping

from dotenv import dotenv_values

RAIZ = Path(__file__).resolve().parent.parent
OBRIGATORIAS = ("NEXUS_SECRET_KEY", "NEXUS_SENHA_ADMIN")
# Opcionais: sem elas o Nexus sobe, e só a tela que depende delas avisa. O cadastro (29/09/2026) é a primeira:
# sem NEXUS_CHAVE_CADASTRO ele não abre, e o resto da casca segue igual (a torre COS não precisa dela).
OPCIONAIS = ("NEXUS_CHAVE_CADASTRO", "NEXUS_ARMAZEM_LOCAL",
             # tela Base → Ligações (04/10/2026): onde moram as decisões e o token para publicar no banco
             "NEXUS_DADOS", "NEXUS_DE_PARA_REGRAS", "GRIDCO_SQL_TOKEN", "GRIDCO_DB_API",
             # as leituras do Fracttal ao subir: a fila da Aprovação de OS, as rondas aprovadas, as OS de falha e o Quadro
             # da equipe da Engenharia (NEXUS_CAMPO_AQUECER=0 desliga numa máquina; a pré-carga das telas pelo banco
             # fica sempre ligada)
             "NEXUS_CAMPO_AQUECER",
             # a pessoa nos workbooks que o App de Campo manda (v226): HMAC do e-mail, a mesma chave do App Setting
             "NEXUS_PESSOA_HMAC",
             # aba Tempo real (04/10/2026): onde está a plataforma de Performance e a chave só de leitura dela (a ponte).
             # Desde a porta única (09/10/2026) a NEXUS_PLATAFORMA_URL é também a base que o NAVEGADOR usa para abrir as
             # telas da plataforma na moldura: no servidor, o próprio endereço (app.gridco.com.br), que também traz a ponte
             # de volta se a chave sair (revisão de 10/10/2026); vazia = a própria origem do Nexus
             "NEXUS_PLATAFORMA_URL", "NEXUS_PLATAFORMA_TOKEN",
             # porta única (09/10/2026, Levi: "a partir de segunda quero o Nexus como link principal"): a chave do passe que
             # abre as telas da Performance dentro do Nexus (a MESMA no .env da plataforma; 32 caracteres ou mais). Sem
             # ela as telas dizem "Performance ainda não ligada neste servidor" e o resto do Nexus segue igual
             "NEXUS_SSO_CHAVE",
             # camada de dados (05/10/2026): a carga de hora em hora liga onde há o token de escrita; "0" desliga
             "NEXUS_CARGA_DADOS",
             # o histórico do almoxarifado (25/10/2026): "1" liga a gravação; sem ela a carga só mede (Levi: o Nexus sobe
             # antes do App, em ensaio, e a gravação liga depois do ensaio com o 1º ciclo real)
             "NEXUS_ALMOX_GRAVAR",
             # o almoxarifado de TESTE do inventário (26/10/2026): IDs do Fracttal, separados por vírgula; ficam fora das
             # telas do PCM e do histórico (a prova das gravações é nele, nunca num almoxarifado de usina). O 2º almoxarifado
             # de teste, o 146124, é fixo no código (`almoxarifado.TESTE_FIXOS`, 12/11/2026) e não depende desta chave
             "NEXUS_ALMOX_TESTE_IDS",
             # o livro do inventário num arquivo (só na cópia de prova e nos testes; no servidor ele vem do banco,
             # `nexus_almoxarifado_inventario`, nexus/dados/fato_inventario.py)
             "NEXUS_ALMOX_INVENTARIO_ARQUIVO",
             # a gravação do inventário no Fracttal (27/10/2026, nexus/pcm/inventario/gravacao.py): só onde vale "1", o
             # servidor (a vez do almoxarifado e a espera do deploy moram na máquina que grava); vazia, o PC não grava
             "NEXUS_INVENTARIO_GRAVAR",
             # os chamados de garantia no banco (12/10/2026, nexus/campo/chamados_acompanhamento.py): "0" desliga numa máquina
             "NEXUS_CHAMADOS_PUBLICAR",
             # as tarefas das OS do Fracttal no banco (18/10/2026, nexus/campo/tarefas_os.py): "0" desliga numa máquina
             "NEXUS_OS_PUBLICAR",
             # a Zeladoria no banco para o dashboard do cliente (26/10/2026, nexus/campo/zeladoria_banco.py): "0" desliga;
             # onde NEXUS_CAMPO_AQUECER=0 (o PC) ela nem liga
             "NEXUS_ZELADORIA_PUBLICAR",
             # as normalizações da Ronda COS no banco (29/10/2026, nexus/cos/normalizacoes_banco.py): "0" desliga; onde
             # a fonte do Andamento não está ligada (o PC) cada volta só pula
             "NEXUS_NORMALIZACOES_PUBLICAR",
             # o PR e a disponibilidade de cada usina e mês no banco (27/11/2026, nexus/comando/kpi_mes.py): "0" desliga
             "NEXUS_KPI_PUBLICAR",
             # o retrato do COS para a plataforma de 120 em 120 s (18/12/2026, nexus/performance/cos_retrato.py): "0"
             # desliga; sem a chave do Andamento, a NEXUS_SSO_CHAVE ou a NEXUS_PLATAFORMA_URL ele já não faz nada
             "NEXUS_COS_RETRATO",
             # os relatos do App de Campo nas Sugestões do Início (21/11/2026, nexus/casca/relatos_app.py): a chave que o
             # Nexus manda ao servidor do App (a mesma do App Setting de lá; também pela tela Base → Chaves do Nexus, que
             # vence o .env) e, se mudar, o endereço da rota (só aqui). Sem a chave os relatos não aparecem
             "NEXUS_APP_RELATOS_CHAVE", "NEXUS_APP_RELATOS_URL",
             # a assinatura desenhada do De acordo da PT vai ao App antes da decisão (26/11/2026, campo/pt_desenho.py):
             # "1" liga, quando a rota do App estiver no ar; sem ela, o desenho é exigido e guardado só no Nexus
             "NEXUS_PT_ASSINATURA_APP",
             # a decisão de PT entregue ao App pelo Nexus (08/12/2026, campo/pt_entrega.py): ausente = ligada; "0" desliga
             "NEXUS_PT_DECISAO_APP",
             # login pelo Fracttal (06/10/2026): e-mails (separados por vírgula) que entram como admin (o Cadastro)
             "NEXUS_ADMINS",
             # Entrar com a Microsoft da Grid Co. (14/10/2026, nexus/auth/microsoft.py): as QUATRO primeiras ligam a porta
             # da Microsoft, e o Fracttal sai da porta; sem qualquer uma delas, a porta segue a do Fracttal. O diretório é
             # o ID (GUID) do Entra; a volta é o /entrar EXATO que a T.I. registrou. Domínios: padrão gridco.com.br
             "NEXUS_MS_CLIENT_ID", "NEXUS_MS_TENANT_ID", "NEXUS_MS_CLIENT_SECRET", "NEXUS_MS_VOLTA", "NEXUS_MS_DOMINIOS",
             # o Registro mestre direto da intranet (14/12/2026, nexus/cadastro/intranet.py): o ids.json do pacote (o site
             # do SharePoint e as listas), numa linha; o normal é colar em Base → Chaves das fontes, aba Nexus, que vence
             # esta. A credencial da leitura é a do login Microsoft, acima
             "NEXUS_INTRANET_IDS",
             # 15/12/2026: "0" desliga a análise diária da intranet (cadastro/intranet_diaria.py, das 06:00 em diante) e
             # a publicação da cópia do banco junto com o Aplicar da atualização (cadastro/publicacao.py)
             "NEXUS_INTRANET_DIARIA", "NEXUS_CADASTRO_PUBLICAR_AO_APLICAR",
             # Performance -> Clima e risco (06/10/2026): endereços das fontes públicas (INMET, focos e risco de fogo do INPE, e
             # a irradiação diária da NASA POWER, de 07/10); vazios valem os padrões de nexus/performance/clima/fontes.py. O do
             # risco leva {d} (o dia, de 0 a 3); o da NASA leva {lat}, {lon}, {inicio} e {fim}. O do FIRMS (10/10/2026) é a base dos
             # arquivos públicos de focos da NASA (fontes.FIRMS_ARQUIVOS vão depois dela).
             "NEXUS_CLIMA_INMET_URL", "NEXUS_CLIMA_FOCOS_URL", "NEXUS_CLIMA_RISCO_URL", "NEXUS_CLIMA_POWER_URL",
             "NEXUS_CLIMA_FIRMS_URL",
             # PCM -> Gestão PCM (07/10/2026): a senha que abre o mpas.json da Gerencial (o mesmo do painel do PCM);
             # sem ela a Fila mostra só o lado do Fracttal. As fontes trocam o endereço padrão (repositório do PCM).
             "NEXUS_PCM_MPAS_SENHA", "NEXUS_PCM_GESTAO_FONTE", "NEXUS_PCM_MPAS_FONTE",
             # os relatórios do PCM na Central (14/10/2026, nexus/pcm/relatorios): "0" desliga a emissão automática numa
             # máquina; as fontes trocam o endereço padrão (repositório do PCM) da Gerencial, da Confiabilidade, do BD de
             # Operações e dos feriados
             "NEXUS_PCM_RELATORIOS_AUTO", "NEXUS_PCM_GERENCIAL_FONTE", "NEXUS_PCM_ENGENHARIA_FONTE",
             "NEXUS_PCM_OPERACOES_FONTE", "NEXUS_PCM_FERIADOS_FONTE", "NEXUS_PCM_CONFIABILIDADE_FONTE",
             # o e-mail semanal das pendências da Segurança (24/10/2026, nexus/hseq/email_semanal.py): a publicação
             # de segunda, que o App de Campo manda, ligada no servidor desde 30/10/2026; "0" desliga
             "NEXUS_HSEQ_EMAIL_AUTO",
             # a curadoria do Acompanhamento do PCM num arquivo (só na cópia de prova; no servidor ela vem do banco)
             "NEXUS_PCM_CURADORIA_ARQUIVO",
             # o controle dos e-mails automáticos do App num arquivo (só na cópia de prova, para publicar a regra pela
             # tela sem gravar no banco; no servidor ela vai ao nexus_email_controle). nexus/campo/emails_controle.py
             "NEXUS_EMAIL_CONTROLE_ARQUIVO",
             # o envio de e-mail pelo próprio Nexus (25/11/2026, nexus/emails): as chaves também pela tela de Chaves;
             # a SAIDA_PASTA (cópia de prova) grava o e-mail num arquivo em vez de mandar
             "NEXUS_EMAIL_TENANT_ID", "NEXUS_EMAIL_CLIENT_ID", "NEXUS_EMAIL_CLIENT_SECRET", "NEXUS_EMAIL_REMETENTE",
             "NEXUS_EMAIL_SAIDA_PASTA", "NEXUS_EMAIL_ENVIOS_ARQUIVO", "NEXUS_EMAIL_ENVIAR",
             # o caminho em que o Nexus é servido (09/10/2026, "a partir de segunda quero o Nexus como link principal"):
             # /nexus no servidor (app.gridco.com.br/nexus); vazio = a raiz, o PC e a fase 4. Ver nexus/prefixo.py
             "NEXUS_PREFIXO",
             # o que cada setor vê (12/10/2026, Base → Acessos): padrão ligado; "0" desliga numa máquina (todos veem
             # tudo, como antes). Sem a NEXUS_PESSOA_HMAC fica desligado de qualquer jeito (nexus/auth/setor_telas.py)
             "NEXUS_ACESSO_POR_SETOR",
             # a pré-carga das telas de quem tem setor (12/10/2026, nexus/auth/pre_carga.py): padrão ligada; "0" desliga
             "NEXUS_PRE_CARGA",
             # Comando → Contestações (13/10/2026): a chave PRIVADA (X25519, base64) que abre o nome, o
             # contato e a mensagem do cliente que o Dashboard Thopen grava cifrados com a pública. Sem ela, a tela lista
             # as contestações sem esses dados (nexus/contratos/contestacoes.py)
             "NEXUS_CONTESTACAO_CHAVE_PRIVADA",
             # Base → Acessos dos clientes (14/10/2026, nexus/contratos/acessos_clientes.py): a chave
             # PÚBLICA do Dashboard Thopen (as contas vão seladas para ela; também pela tela Base → Chaves do Nexus) e o
             # endereço do painel nos links de definir senha (padrão https://app.gridco.com.br/performance)
             "NEXUS_ACESSOS_5080_PUBLICA", "NEXUS_THOPEN_URL",
             # Engenharia → ETMs (26/10/2026, nexus/performance/etm/historico.py): o histórico do app de ETM, trazido uma
             # vez — um token que leia as Issues do repositório privado do app e o repositório (dono/nome; o nome traz
             # o de uma pessoa, por isso não fica no código)
             "NEXUS_ETM_GITHUB_TOKEN", "NEXUS_ETM_GITHUB_REPO",
             # Performance → ETMs em casos (04/12/2026, nexus/performance/etm/conferencia.py): a conferência ANTIGA, por OS,
             # pelos dados do PG, desligada por padrão desde os casos (gravava "finalizado" no livro antigo sem o caso
             # saber); só "1" liga numa máquina
             "NEXUS_ETM_CONFERENCIA_POR_OS",
             # Campo · App → Aprovação de OS em quadro por fatos (05/11/2026, nexus/campo/prefiltro.py e prefiltro_fundo.py):
             # NEXUS_PREFILTRO=0 desliga a leitura das fotos por trás numa máquina; os limites das regras (horas depois do
             # fechamento, diferença da foto repetida e da captura de tela) e o ritmo da leitura (OS por volta, pausa)
             "NEXUS_PREFILTRO", "NEXUS_PREFILTRO_HORAS_TARDE", "NEXUS_PREFILTRO_DIF", "NEXUS_PREFILTRO_DIF_PRINT",
             "NEXUS_PREFILTRO_POR_VOLTA", "NEXUS_PREFILTRO_PAUSA_S",
             # Usinas 360° → Mapa de equipe (08/11/2026, nexus/campo/equipe): os dois IDs do Entra que conferem o login
             # do App de Campo ao registrar o celular (também pela tela Base → Chaves do Nexus) e o gravador em lote, que
             # só liga onde vale "1" (uma máquina; as rotas do celular respondem 503 onde ele não roda). Sem estarem
             # aqui, o .env nunca chegava ao app.config (revisão final de 08/11/2026)
             "NEXUS_EQUIPE_MS_CLIENT_ID", "NEXUS_EQUIPE_MS_TENANT_ID", "NEXUS_EQUIPE_GRAVA",
             # as OS da FAMA no programador da semana (nexus/pcm/fama_motor.py): "1" põe as OS da FAMA na geração e tira a
             # preventiva do Fracttal das usinas da FAMA. Desde 13/11/2026 ligado por padrão onde a FAMA é lida (o
             # `carregar_config` abaixo); "0" desliga. NEXUS_FAMA_APP=1 manda as OS da FAMA ao App junto com a semana:
             # até o App estar pronto para elas, a semana vai ao App sem elas (nexus/pcm/publicar.py)
             "NEXUS_FAMA_PROGRAMA", "NEXUS_FAMA_APP",
             # as OS que os clientes abrem na FAMA (11/11/2026): a chave da API (api.fama.energy, cabeçalho
             # X-Contractor-Key), posta pela T.I. no .env do servidor; é de PRESTADORA: só abre /v2/contractor/. A volta
             # de 10 em 10 minutos (nexus/dados/carga.ligar_fama, 12/11/2026) lê a lista das OS e grava o nexus_os_fama
             # (nexus/dados/fama.py, fase 1: sombra), só no servidor e só onde há também o GRIDCO_SQL_TOKEN e a
             # NEXUS_CHAVE_CADASTRO
             "NEXUS_FAMA_CHAVE",
             # o Nexus IA no prontuário (nexus/comando/ia.py, 13/11/2026): a chave de cada provedor de IA, a lista de
             # modelos (JSON, troca sem deploy) e o teto do mês em dólar. Sem chave, o modelo aparece "sem chave" na tela
             "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "XAI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY",
             "NEXUS_IA_MODELOS", "NEXUS_IA_TETO_USD", "NEXUS_IA_DIAGNOSTICO_MODELO",
             "NEXUS_IA_PADRAO", "NVIDIA_API_KEY",
             # os interruptores de laço (23/12/2026): "0" desliga nesta máquina, sem ela o laço liga. O código já as lia,
             # mas faltavam aqui, e o =0 do .env não desligava nada: a IA da noite (paga, comando/diagnostico_noite.py),
             # os responsáveis da PT (pcm/responsaveis.py), a foto diária dos extintores (hseq/extintores_historico.py)
             # e as solicitações do Fracttal (comando/solicitacoes_fracttal.py)
             "NEXUS_IA_NOITE", "NEXUS_RESPONSAVEIS", "NEXUS_HSEQ_EXT_FOTO_AUTO", "NEXUS_SOLICITACOES_FRACTTAL",
             # e as escolhas que caíam no padrão pelo mesmo motivo: o modelo da verificação de OS e o do resumo de ETM, o
             # Open-Meteo (chave e endereço) e o INPE do Satélite, o .exe do Nexus PCM e os nomes da equipe da Engenharia.
             # Quem impede a volta é o tests/test_config.py (toda chave lida do app.config está aqui ou na lista de lá)
             "NEXUS_VERIFICACAO_OS_MODELO", "NEXUS_IA_RESUMO_ETM_MODELO", "NEXUS_SATELITE_OPENMETEO_CHAVE",
             "NEXUS_SATELITE_OPENMETEO_URL", "NEXUS_SATELITE_INPE_URL", "NEXUS_PCM_APP_URL",
             "NEXUS_ENGENHARIA_RESPONSAVEIS")


class ConfigErro(RuntimeError):
    pass


def ler_ambiente() -> dict:
    """O .env do projeto, com as variáveis de ambiente do processo por cima (é assim no servidor)."""
    valores = {k: v for k, v in dotenv_values(RAIZ / ".env").items() if v is not None}
    valores.update({k: v for k, v in os.environ.items() if k.startswith("NEXUS_")})
    return valores


def carregar_config(env: Mapping[str, str] | None = None) -> dict:
    env = ler_ambiente() if env is None else env
    faltando = [nome for nome in OBRIGATORIAS if not (env.get(nome) or "").strip()]
    if faltando:
        # Só o nome da variável, nunca o valor: a mensagem vai para log e terminal.
        raise ConfigErro(
            "Variável obrigatória ausente no .env: " + ", ".join(faltando)
            + f". Copie o .env.example para {RAIZ / '.env'} e preencha."
        )
    cfg = {nome: env[nome] for nome in OBRIGATORIAS}
    cfg.update({nome: env[nome] for nome in OPCIONAIS if (env.get(nome) or "").strip()})
    # a FAMA no programador (13/11/2026, Levi: "fama tem que entrar no programador também [...] regra que tem em um tem
    # que ter em outro"): ligada por padrão onde a FAMA é lida (a NEXUS_FAMA_CHAVE está aqui, o servidor), e
    # NEXUS_FAMA_PROGRAMA=0 desliga. O padrão mora aqui porque o .env do servidor é da T.I. e o deploy não mexe nele; sem a
    # chave (o teste, a cópia de prova) fica desligada, como era
    if (cfg.get("NEXUS_FAMA_CHAVE") or "").strip() and "NEXUS_FAMA_PROGRAMA" not in cfg:
        cfg["NEXUS_FAMA_PROGRAMA"] = "1"
    return cfg
