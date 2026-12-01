"""Entrar, sair e trocar a própria senha."""
from flask import (Blueprint, flash, g, redirect, render_template, request,
                   session, url_for)

from ..servicos import autenticacao, cadastro
from ..servicos.erros import ErroDeNegocio
from .seguranca import get_db

bp = Blueprint("autenticacao", __name__)


@bp.route("/entrar", methods=["GET", "POST"])
def entrar():
    if request.method == "POST":
        usuario = autenticacao.autenticar(get_db(), request.form.get("email"),
                                          request.form.get("senha"))
        if usuario is None:
            flash("E-mail ou senha incorretos.", "erro")
            return render_template("entrar.html"), 401
        session.clear()               # nova sessão a cada entrada
        session.permanent = True      # expira após 30 min sem uso
        session["usuario_id"] = usuario["id"]
        return redirect(url_for("painel.inicio"))
    return render_template("entrar.html")


@bp.route("/sair", methods=["POST"])
def sair():
    session.clear()
    return redirect(url_for("autenticacao.entrar"))


@bp.route("/conta/senha", methods=["GET", "POST"])
def senha():
    if request.method == "POST":
        try:
            cadastro.trocar_senha(
                get_db(), usuario=g.usuario,
                senha_atual=request.form.get("senha_atual", ""),
                nova_senha=request.form.get("nova_senha", ""))
        except ErroDeNegocio as erro:
            flash(str(erro), "erro")
        else:
            flash("Senha alterada.", "ok")
            return redirect(url_for("painel.inicio"))
    return render_template("senha.html")
