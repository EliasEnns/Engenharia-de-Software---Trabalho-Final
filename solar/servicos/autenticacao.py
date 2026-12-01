"""Entrada no sistema por e-mail e senha."""
from werkzeug.security import check_password_hash

from ..persistencia import repositorios as repo


def autenticar(db, email: str, senha: str):
    """Devolve o usuário se e-mail e senha conferem e o acesso está ativo.

    A senha nunca é guardada. O banco tem só o hash com sal, e a
    comparação é feita pelo werkzeug.
    """
    usuario = repo.obter_usuario_por_email(db, (email or "").strip().lower())
    if usuario is None or not usuario["ativo"]:
        return None
    if not check_password_hash(usuario["senha_hash"], senha or ""):
        return None
    return usuario
