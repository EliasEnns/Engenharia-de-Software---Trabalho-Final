"""Casos de uso do mural de comunicados."""
from datetime import datetime

from ..persistencia import repositorios as repo
from . import eh_sindico
from .erros import ErroDeNegocio, SemPermissao

TAMANHO_MAXIMO_TITULO = 120


def publicar(db, *, usuario, titulo: str, texto: str, agora: datetime) -> int:
    if not eh_sindico(usuario):
        raise SemPermissao()
    titulo, texto = titulo.strip(), texto.strip()
    if not titulo or not texto:
        raise ErroDeNegocio("Informe o título e o texto do comunicado.")
    if len(titulo) > TAMANHO_MAXIMO_TITULO:
        raise ErroDeNegocio(f"O título pode ter no máximo "
                            f"{TAMANHO_MAXIMO_TITULO} caracteres.")
    comunicado_id = repo.inserir_comunicado(db, titulo, texto, usuario["id"],
                                            agora)
    repo.registrar_auditoria(
        db, agora, usuario["id"], "comunicado.publicado", "comunicado",
        comunicado_id, titulo)
    db.commit()
    return comunicado_id


def listar(db, *, usuario, limite=None):
    """Comunicados do mais novo para o mais antigo."""
    return repo.listar_comunicados(db, usuario["id"], limite)
