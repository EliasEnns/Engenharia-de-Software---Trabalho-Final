"""Testes de sistema: os fluxos completos pelo navegador simulado.

Aqui o sistema inteiro roda junto: rotas, sessão, serviços, regras e
banco. Cada teste faz o que um morador ou o síndico faria na tela.
"""
from datetime import timedelta

from solar.persistencia import repositorios as repo
from tests.conftest import SENHA, em, entrar, postar, texto, token

ANA = "ana@teste.local"
SINDICA = "sindico@teste.local"


# ------------------------------------------------------------------ acesso

def test_ca01_1_entrada_com_senha_certa_e_errada(cliente):
    errada = entrar(cliente, ANA, "senha-errada")
    assert errada.status_code == 401
    assert "E-mail ou senha incorretos" in texto(errada)
    assert cliente.get("/").status_code == 302

    certa = entrar(cliente, ANA)
    assert certa.status_code == 302
    inicio = cliente.get("/")
    assert inicio.status_code == 200
    assert "Olá, Ana do 101" in texto(inicio)


def test_ca01_4_acesso_desativado_derruba_a_sessao(cliente, cenario):
    entrar(cliente, ANA)
    sindica = cliente.application.test_client()
    entrar(sindica, SINDICA)
    postar(sindica, f"/cadastro/moradores/{cenario.ana['id']}/acesso",
           ativo="0")
    assert cliente.get("/").status_code == 302          # sessão aberta cai
    assert entrar(cliente, ANA).status_code == 401      # e não entra mais


def test_ca01_5_troca_de_senha_pela_tela(cliente):
    entrar(cliente, ANA)
    postar(cliente, "/conta/senha", senha_atual=SENHA,
           nova_senha="nova-senha-boa")
    postar(cliente, "/sair")
    assert entrar(cliente, ANA, SENHA).status_code == 401
    assert entrar(cliente, ANA, "nova-senha-boa").status_code == 302


def test_rnf05_sessao_expira_e_o_cookie_e_protegido(cliente):
    resposta = entrar(cliente, ANA)
    cookie = resposta.headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie
    assert "Expires=" in cookie
    assert cliente.application.config["PERMANENT_SESSION_LIFETIME"] \
        == timedelta(minutes=30)


# ---------------------------------------------------------------- reservas


def test_ca02_1_sindico_cadastra_unidade_e_morador_pela_tela(
        cliente, cenario, db):
    entrar(cliente, SINDICA)
    postar(cliente, "/cadastro/unidades", identificacao="301")
    repetida = postar(cliente, "/cadastro/unidades", identificacao="301")
    assert "Já existe uma unidade" in texto(cliente.get(
        repetida.headers["Location"]))
    nova = [u for u in repo.listar_unidades(db)
            if u["identificacao"] == "301"][0]
    postar(cliente, "/cadastro/moradores", nome="Dora do 301",
           email="dora@teste.local", senha="senha-inicial", perfil="morador",
           unidade=nova["id"])
    postar(cliente, "/sair")
    assert entrar(cliente, "dora@teste.local",
                  "senha-inicial").status_code == 302
    assert "Olá, Dora do 301" in texto(cliente.get("/"))


# ------------------------------------------------------------- ocorrências


# ------------------------------------------------------- mural e histórico
