"""Casos de uso do cadastro: unidades, moradores e áreas comuns.

Só o síndico cadastra. A troca da própria senha é a única ação aberta
a qualquer usuário.
"""
import sqlite3
from datetime import datetime

from werkzeug.security import check_password_hash, generate_password_hash

from ..formatos import reais
from ..persistencia import repositorios as repo
from . import MORADOR, SINDICO, eh_sindico, reservas
from .erros import ErroDeNegocio, NaoEncontrado, SemPermissao

TAMANHO_MINIMO_SENHA = 8


def _exigir_sindico(usuario):
    if not eh_sindico(usuario):
        raise SemPermissao()


def criar_unidade(db, *, usuario, identificacao: str, agora: datetime) -> int:
    _exigir_sindico(usuario)
    identificacao = identificacao.strip()
    if not identificacao:
        raise ErroDeNegocio("Informe a identificação da unidade.")
    try:
        unidade_id = repo.criar_unidade(db, identificacao)
    except sqlite3.IntegrityError:
        db.rollback()
        raise ErroDeNegocio("Já existe uma unidade com essa identificação.")
    repo.registrar_auditoria(db, agora, usuario["id"], "unidade.criada",
                             "unidade", unidade_id, identificacao)
    db.commit()
    return unidade_id


def definir_inadimplencia(db, *, usuario, unidade_id, inadimplente: bool,
                          agora: datetime) -> int:
    """RN02: o síndico marca ou baixa a pendência da unidade.

    Ao baixar a pendência, as reservas da unidade que aguardavam
    regularização são confirmadas na mesma gravação. Devolve quantas.
    """
    _exigir_sindico(usuario)
    unidade = repo.obter_unidade(db, unidade_id)
    if unidade is None:
        raise NaoEncontrado("Unidade não encontrada.")
    repo.definir_inadimplencia(db, unidade_id, inadimplente)
    repo.registrar_auditoria(
        db, agora, usuario["id"], "unidade.inadimplencia", "unidade",
        unidade_id,
        f"Unidade {unidade['identificacao']} marcada como "
        + ("em atraso." if inadimplente else "em dia."))
    confirmadas = 0
    if not inadimplente:
        confirmadas = reservas.confirmar_aguardando(
            db, unidade_id=unidade_id, usuario=usuario, agora=agora)
    db.commit()
    return confirmadas


def criar_usuario(db, *, usuario, nome: str, email: str, senha: str,
                  perfil: str, unidade_id, agora: datetime) -> int:
    _exigir_sindico(usuario)
    nome, email = nome.strip(), email.strip().lower()
    if perfil not in (SINDICO, MORADOR):
        raise ErroDeNegocio("Perfil desconhecido.")
    if not nome or "@" not in email:
        raise ErroDeNegocio("Informe o nome e um e-mail válido.")
    if len(senha) < TAMANHO_MINIMO_SENHA:
        raise ErroDeNegocio(
            f"A senha precisa ter pelo menos {TAMANHO_MINIMO_SENHA} "
            f"caracteres.")
    if perfil == MORADOR and unidade_id is None:
        raise ErroDeNegocio("Todo morador precisa estar ligado a uma unidade.")
    if unidade_id is not None and repo.obter_unidade(db, unidade_id) is None:
        raise NaoEncontrado("Unidade não encontrada.")
    try:
        novo_id = repo.criar_usuario(db, nome, email,
                                     generate_password_hash(senha), perfil,
                                     unidade_id)
    except sqlite3.IntegrityError:
        db.rollback()
        raise ErroDeNegocio("Já existe um usuário com esse e-mail.")
    repo.registrar_auditoria(db, agora, usuario["id"], "usuario.criado",
                             "usuario", novo_id, f"{nome} ({perfil})")
    db.commit()
    return novo_id


def definir_usuario_ativo(db, *, usuario, usuario_id, ativo: bool,
                          agora: datetime) -> None:
    """Quem se muda perde o acesso, mas o histórico dele continua."""
    _exigir_sindico(usuario)
    alvo = repo.obter_usuario(db, usuario_id)
    if alvo is None:
        raise NaoEncontrado("Usuário não encontrado.")
    if alvo["id"] == usuario["id"] and not ativo:
        raise ErroDeNegocio("Você não pode desativar o próprio acesso.")
    repo.definir_usuario_ativo(db, usuario_id, ativo)
    repo.registrar_auditoria(
        db, agora, usuario["id"], "usuario.acesso", "usuario", usuario_id,
        f"{alvo['nome']}: acesso " + ("ativado." if ativo else "desativado."))
    db.commit()


def trocar_senha(db, *, usuario, senha_atual: str, nova_senha: str) -> None:
    if not check_password_hash(usuario["senha_hash"], senha_atual):
        raise ErroDeNegocio("A senha atual não confere.")
    if len(nova_senha) < TAMANHO_MINIMO_SENHA:
        raise ErroDeNegocio(
            f"A nova senha precisa ter pelo menos {TAMANHO_MINIMO_SENHA} "
            f"caracteres.")
    repo.alterar_senha(db, usuario["id"], generate_password_hash(nova_senha))
    db.commit()


def criar_area(db, *, usuario, nome: str, taxa_centavos: int,
               agora: datetime) -> int:
    _exigir_sindico(usuario)
    nome = nome.strip()
    if not nome:
        raise ErroDeNegocio("Informe o nome da área.")
    if taxa_centavos < 0:
        raise ErroDeNegocio("A taxa não pode ser negativa.")
    try:
        area_id = repo.criar_area(db, nome, taxa_centavos)
    except sqlite3.IntegrityError:
        db.rollback()
        raise ErroDeNegocio("Já existe uma área com esse nome.")
    repo.registrar_auditoria(db, agora, usuario["id"], "area.criada",
                             "area_comum", area_id, nome)
    db.commit()
    return area_id


def alterar_area(db, *, usuario, area_id, taxa_centavos: int, ativa: bool,
                 agora: datetime) -> None:
    """Muda a taxa ou a situação da área. Reservas já feitas guardam o
    valor antigo (RN07)."""
    _exigir_sindico(usuario)
    area = repo.obter_area(db, area_id)
    if area is None:
        raise NaoEncontrado("Área não encontrada.")
    if taxa_centavos < 0:
        raise ErroDeNegocio("A taxa não pode ser negativa.")
    repo.alterar_area(db, area_id, taxa_centavos, ativa)
    repo.registrar_auditoria(
        db, agora, usuario["id"], "area.alterada", "area_comum", area_id,
        f"{area['nome']}: taxa {reais(taxa_centavos)}, "
        f"{'ativa' if ativa else 'inativa'}.")
    db.commit()
