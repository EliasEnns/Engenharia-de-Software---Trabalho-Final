"""Sessão, controle de acesso por perfil e proteção de formulários."""
import hmac
import secrets
from functools import wraps

from flask import (abort, current_app, g, redirect, request, session,
                   url_for)

from ..persistencia import banco, repositorios as repo
from ..servicos import eh_sindico

ROTAS_ABERTAS = {"autenticacao.entrar", "static"}


def get_db():
    """Uma conexão por requisição, fechada ao final."""
    if "db" not in g:
        g.db = banco.conectar(current_app.config["BANCO"])
    return g.db


def agora():
    return current_app.config["RELOGIO"]()


def token_csrf() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


def exige_sindico(funcao):
    """Rotas marcadas com este decorador só respondem ao síndico."""
    @wraps(funcao)
    def protegida(*args, **kwargs):
        if not eh_sindico(g.usuario):
            abort(403)
        return funcao(*args, **kwargs)
    return protegida


def registrar(app):
    @app.before_request
    def carregar_usuario():
        """Toda rota exige sessão, exceto a tela de entrada."""
        g.usuario = None
        usuario_id = session.get("usuario_id")
        if usuario_id is not None:
            usuario = repo.obter_usuario(get_db(), usuario_id)
            if usuario is not None and usuario["ativo"]:
                g.usuario = usuario
            else:
                session.clear()
        if g.usuario is None and request.endpoint not in ROTAS_ABERTAS:
            return redirect(url_for("autenticacao.entrar"))

    @app.before_request
    def conferir_csrf():
        """Todo POST precisa trazer o token gerado para a sessão."""
        if request.method == "POST":
            enviado = request.form.get("csrf", "")
            if not hmac.compare_digest(enviado, session.get("csrf", "")) \
                    or not enviado:
                abort(400, "Formulário expirado. Volte e tente de novo.")

    @app.teardown_appcontext
    def fechar_db(_erro):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.context_processor
    def para_as_telas():
        return {
            "usuario": g.get("usuario"),
            "sindico": bool(g.get("usuario")) and eh_sindico(g.usuario),
            "csrf_token": token_csrf,
        }
