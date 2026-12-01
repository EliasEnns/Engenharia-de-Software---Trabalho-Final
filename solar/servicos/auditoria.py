"""Consulta e exportação do histórico de ações (troca de síndico)."""
import csv
import io

from ..persistencia import repositorios as repo
from . import eh_sindico
from .erros import SemPermissao

COLUNAS = ("quando", "usuario", "acao", "entidade", "entidade_id", "detalhe")


def _celula(valor) -> str:
    """Texto digitado por usuário não pode virar fórmula na planilha."""
    texto = "" if valor is None else str(valor)
    return "'" + texto if texto[:1] in ("=", "+", "-", "@") else texto


def listar(db, *, usuario, limite=None):
    if not eh_sindico(usuario):
        raise SemPermissao()
    return repo.listar_auditoria(db, limite)


def exportar_csv(db, *, usuario) -> str:
    """Todo o histórico em CSV, do mais antigo para o mais novo."""
    linhas = list(reversed(listar(db, usuario=usuario)))
    saida = io.StringIO()
    escritor = csv.writer(saida, delimiter=";")
    escritor.writerow(COLUNAS)
    for linha in linhas:
        escritor.writerow([_celula(linha[c]) for c in COLUNAS])
    return saida.getvalue()
