"""Serviços: um módulo por assunto, cada função é um caso de uso.

Os serviços carregam os dados pelos repositórios, aplicam as regras do
domínio, gravam o resultado e registram a auditoria. Não conhecem Flask.
"""
SINDICO = "sindico"
MORADOR = "morador"


def eh_sindico(usuario) -> bool:
    return usuario["perfil"] == SINDICO
