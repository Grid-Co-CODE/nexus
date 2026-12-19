"""fracttal_erro.py: os dois erros que todo módulo do OS Creator conhece (31/10/2026, etapa 5.3 do canto central).

Moraram no `api.py` até a etapa 5.3 repartir o arquivo: cada módulo novo precisa deles para dizer `except FracttalError`, e um
módulo que importa o `api` ao carregar o importaria em círculo (o `api` importa os módulos novos no fim). Os dois ficam aqui, sem
importar nada do OS Creator; o `api.py` os reexporta (`api.FracttalError`, `api.SessionExpired`: o MESMO objeto, e é por ele que
as rotas, a ponte e os testes os conhecem)."""


class FracttalError(Exception):
    """Erro de API com mensagem amigável (já tratada) para exibir na UI."""


class ConexaoCaiu(FracttalError):
    """A conexão com o Fracttal caiu antes da resposta ("Connection aborted", "reset by peer"), sem ser tempo esgotado.
    À parte porque quem GRAVA precisa saber: o Fracttal pode ter gravado ou não, e só conferindo dá para pedir de novo
    (a solicitação confere: `os_solicitacoes.create_solicitacao`, 14/12/2026)."""


class SemConexao(FracttalError):
    """A conexão com o Fracttal nem abriu (19/12/2026): sem rota, recusada ou o aperto de mão sem volta, depois das tentativas
    da conexão reaproveitada (`nexus/casca/fracttal_http.py`). O pedido não saiu, então o Fracttal não gravou nada: quem grava
    pode dizer "nada foi gravado" sem conferir, e a tela que só confere um dado guardado pode seguir pela cópia. Não é um
    `ConexaoCaiu` de propósito: aquele é o que caiu DEPOIS de sair, e pede conferência."""


class SessionExpired(FracttalError):
    """Sessão do Fracttal morta (token rotacionado/expirado). O app detecta e força novo login."""
    session_expired = True       # marcador lido pelo ApiWorker (sem precisar importar a classe)
