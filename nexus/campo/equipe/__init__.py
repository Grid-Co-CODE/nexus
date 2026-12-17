"""Mapa de equipe (08/11/2026): onde cada técnico de campo está durante o dia, no mapa do Nexus, e o rastro dos
deslocamentos entre usinas.

O celular (Nexus Field, casca Android) manda os pontos de posição; o Nexus guarda a coordenada SÓ cifrada (Cofre, contexto
`equipe/ponto/<ponto_id>`), desenha o mapa dentro da janela de trabalho e fecha os deslocamentos (saída de uma usina,
chegada na outra). Este pacote é a casa única das réguas e dos nomes dos livros: as rotas, o armazenamento e a tela
importam daqui, para um número ou um nome nunca divergir entre eles.

Spec:  C:/GridcoAuto/app-campo-android/docs/superpowers/specs/2026-11-08-mapa-de-equipe-design.md
Plano: docs/superpowers/plans/2026-11-08-mapa-de-equipe.md

O dado está no catálogo (nexus/dados/catalogo.py) ANTES de existir, como manda a regra 10 da casa.
"""
from datetime import date

# Os pontos: um livro POR DIA, para a T.I. apagar o arquivo do dia inteiro depois de 7 dias (LGPD: a trilha de
# localização não fica além do necessário). Os deslocamentos (sem coordenada) ficam 6 meses desde 17/12/2026 (era 1
# ano; a versão 6 do termo), um livro por mês.
LIVRO_PONTOS_MOLDE = "nexus_equipe_pontos_AAAA_MM_DD"
ABA_PONTOS = "fato_ponto_equipe"
CAB_PONTOS = ("ponto_id", "data_id", "instante", "pessoa_id", "cifra")

LIVRO_DESLOC_MOLDE = "nexus_equipe_deslocamentos_AAAA_MM"
ABA_DESLOC = "fato_deslocamento_equipe"
CAB_DESLOC = ("deslocamento_id", "data_id", "pessoa_id", "usina_id_saida", "usina_id_chegada", "saida", "chegada",
              "duracao_min", "distancia_km")

# Aparelho do técnico que recebeu ou perdeu a chave do mapa (`evento` = emitida | revogada)
LIVRO_APARELHOS, ABA_APARELHOS = "nexus_equipe_aparelhos", "fato_evento_aparelho"
CAB_APARELHOS = ("evento_id", "instante", "data_id", "pessoa_id", "aparelho", "evento", "chave_hash", "app")

# Quem entrou no piloto (ou saiu) e quem decidiu; o decisor só por HMAC
LIVRO_PILOTO, ABA_PILOTO = "nexus_equipe_piloto", "fato_decisao_piloto"
# `teste` (09/11/2026): 1 = pessoa de teste posta pelo administrador (não é técnica de campo; fica fora da conta dos
# técnicos). As decisões de antes não têm a coluna: valem como 0
CAB_PILOTO = ("decisao_id", "instante", "data_id", "pessoa_id", "no_piloto", "decidida_por_hmac", "teste")

# Auditoria (LGPD): quem abriu o mapa, a rota ou o percurso de quem (`acao` = abriu_mapa | abriu_rota | abriu_percurso;
# abriu_resumo desde 17/12/2026, o resumo dos deslocamentos do PCM e da Performance).
# `periodo_de` e `periodo_ate` (10/11/2026, o percurso): o período visto, em UTC; vazios nas outras ações e nas linhas de
# antes da coluna
LIVRO_ACESSOS, ABA_ACESSOS = "nexus_equipe_acessos", "fato_acesso_mapa"
CAB_ACESSOS = ("acesso_id", "instante", "data_id", "pessoa_id", "pessoa_hmac", "acao", "alvo_pessoa_id", "usina_id",
               "periodo_de", "periodo_ate")

# A ciência do termo de LGPD do Nexus Field (17/12/2026, a versão 6; o jurídico pediu a ciência guardada também no
# Nexus, com a versão e a data e hora): uma linha quando a versão ou o instante da ciência muda, por pessoa e aparelho
LIVRO_CIENCIAS, ABA_CIENCIAS = "nexus_equipe_ciencias", "fato_ciencia_termo"
CAB_CIENCIAS = ("ciencia_id", "instante", "data_id", "pessoa_id", "aparelho", "termo", "ciencia_em")

# As réguas do desenho, num lugar só
JANELA_H = (6, 22)            # a trava do expediente: [6h, 22h) na hora do técnico (o `fuso` do lote); desde 17/12/2026
                              # o expediente é o do Iniciar ao Encerrar da casca 1.3.0 (expediente.py), dentro disto
GUARDA_PONTOS_DIAS = 7        # o livro do dia some pela T.I. depois disso; o diário em disco se poda sozinho
# As guardas da versão 6 do termo (17/12/2026): o resumo dos deslocamentos de 1 ano para 6 meses, e o registro de quem
# abriu o mapa, a rota ou o percurso (sem prazo até ali) também 6 meses. Quem apaga do banco é a T.I. (o Nexus não apaga
# livro: `so_cresce`), pela carta `docs/mapa-equipe-pedido-ti.md`, seção "A guarda de 6 meses": ela NÃO foi mandada, de
# propósito (a poda desligada): o Levi quer guardar uma cópia arquivada além dos 6 meses, e isso espera o jurídico dizer
# se pode, por quanto tempo e como vai no termo. Os dois livros nasceram em 08/11/2026: nada passa dos 6 meses antes de
# maio de 2027. Nenhuma tela do Nexus lê deslocamento nem acesso de mais de 7 dias
GUARDA_DESLOC_DIAS = 183
GUARDA_ACESSOS_DIAS = 183
MAX_PONTOS = 200              # teto de pontos por envio do celular
SEM_SINAL_MIN = 30            # sem ponto há mais que isto = "sem sinal" no mapa
RAIO_USINA_KM = 1.0           # até onde o técnico conta como "dentro" da usina (confirmado pelo Levi em 08/11/2026)
ORIGEM_APP = "https://gridco-campo-mw.azurewebsites.net"
# a versão do termo que a casca mostra hoje: a "5" da 1.2.3 (versionCode 32, publicada em 10/11/2026: a seção 2 declara o
# Início automático do Xiaomi); a "4" (a 1.2.2) dizia que os ajustes do celular vão ao Nexus. O "Celular pronto" do
# Piloto pede esta ou mais nova (campo/equipe/celulares.py). Mudou o termo na casca, muda aqui no mesmo trabalho
TERMO_ATUAL = "5"


def livro_pontos(dia: date) -> str:
    """O livro dos pontos do dia (AAAA_MM_DD)."""
    return f"nexus_equipe_pontos_{dia:%Y_%m_%d}"


def livro_deslocamentos(dia: date) -> str:
    """O livro dos deslocamentos do mês do dia (AAAA_MM)."""
    return f"nexus_equipe_deslocamentos_{dia:%Y_%m}"

