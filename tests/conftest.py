"""Montagem comum dos testes.

O relógio é fixo em 16/11/2026 às 10h, para que as regras de prazo
deem sempre o mesmo resultado. Cada teste usa um banco novo e vazio.
Os nomes dos testes trazem o critério de aceitação que verificam
(ca06_2 = critério CA06.2 da Etapa 2).
"""
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pytest
from werkzeug.security import generate_password_hash

from solar import create_app
from solar.persistencia import banco, repositorios as repo

AGORA = datetime(2026, 11, 16, 10, 0, 0)
HOJE = AGORA.date()
SENHA = "senha-de-teste"
SENHA_HASH = generate_password_hash(SENHA)


def em(dias: int) -> date:
    """Data a tantos dias de hoje."""
    return HOJE + timedelta(days=dias)


class Relogio:
    """Relógio que o teste pode adiantar."""

    def __init__(self):
        self.agora = AGORA

    def __call__(self):
        return self.agora

    def avancar(self, **intervalo):
        self.agora += timedelta(**intervalo)


@pytest.fixture
def relogio():
    return Relogio()


@pytest.fixture
def app(tmp_path, relogio):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "chave-de-teste",
        "BANCO": str(tmp_path / "teste.db"),
        "RELOGIO": relogio,
    })
    conexao = banco.conectar(app.config["BANCO"])
    banco.criar_esquema(conexao)
    conexao.close()
    return app


@pytest.fixture
def db(app):
    conexao = banco.conectar(app.config["BANCO"])
    yield conexao
    conexao.close()


@pytest.fixture
def cenario(db):
    """Três unidades, uma síndica, dois moradores e duas áreas."""
    u101 = repo.criar_unidade(db, "101")
    u102 = repo.criar_unidade(db, "102")
    u201 = repo.criar_unidade(db, "201")
    sindico = repo.criar_usuario(db, "Síndica", "sindico@teste.local",
                                 SENHA_HASH, "sindico", u201)
    m101 = repo.criar_usuario(db, "Ana do 101", "ana@teste.local",
                              SENHA_HASH, "morador", u101)
    m102 = repo.criar_usuario(db, "Beto do 102", "beto@teste.local",
                              SENHA_HASH, "morador", u102)
    salao = repo.criar_area(db, "Salão de festas", 22000)
    # Segunda área, sem taxa, só para testar regras entre áreas.
    outra_area = repo.criar_area(db, "Outra área", 0)
    db.commit()
    return SimpleNamespace(
        u101=u101, u102=u102, u201=u201,
        sindico=repo.obter_usuario(db, sindico),
        ana=repo.obter_usuario(db, m101),
        beto=repo.obter_usuario(db, m102),
        salao=salao, outra_area=outra_area,
    )


@pytest.fixture
def cliente(app, cenario):
    return app.test_client()


# ----------------------------------------------------- ajuda para a web

def token(cliente) -> str:
    """Token de formulário da sessão atual."""
    cliente.get("/entrar")
    with cliente.session_transaction() as sessao:
        return sessao["csrf"]


def postar(cliente, url, **dados):
    dados["csrf"] = token(cliente)
    return cliente.post(url, data=dados)


def entrar(cliente, email, senha=SENHA):
    return postar(cliente, "/entrar", email=email, senha=senha)


def texto(resposta) -> str:
    return resposta.get_data(as_text=True)
