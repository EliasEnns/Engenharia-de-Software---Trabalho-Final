"""Casos de uso do mural de comunicados e da leitura de cada um."""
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
    # Quem publica já leu: o comunicado não aparece como novo para ele.
    repo.marcar_comunicados_lidos(db, usuario["id"], agora)
    repo.registrar_auditoria(
        db, agora, usuario["id"], "comunicado.publicado", "comunicado",
        comunicado_id, titulo)
    db.commit()
    return comunicado_id


def listar(db, *, usuario, limite=None):
    """Comunicados do mais novo para o mais antigo, com a marca de lido
    para o usuário e a contagem de moradores que já leram."""
    return repo.listar_comunicados(db, usuario["id"], limite)


def marcar_lidos(db, *, usuario, agora: datetime) -> None:
    """HU17: abrir o mural marca como lidos todos os comunicados."""
    repo.marcar_comunicados_lidos(db, usuario["id"], agora)
    db.commit()


def nao_lidos(db, *, usuario) -> int:
    return repo.contar_nao_lidos(db, usuario["id"])


def total_moradores(db) -> int:
    """Moradores com acesso, para o síndico ver quantos leram cada aviso."""
    return repo.contar_moradores_ativos(db)
