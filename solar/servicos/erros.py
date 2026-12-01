"""Erros que os serviços devolvem para a camada web."""


class ErroDeNegocio(Exception):
    """O pedido é inválido. A mensagem pode ser mostrada ao usuário."""


class NaoEncontrado(Exception):
    """O registro não existe ou não pertence a quem pediu.

    Os dois casos recebem a mesma resposta de propósito, para um morador
    não descobrir o que existe em outra unidade.
    """


class SemPermissao(Exception):
    """O perfil do usuário não pode executar a ação."""
