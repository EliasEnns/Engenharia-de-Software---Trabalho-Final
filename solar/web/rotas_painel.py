"""Página inicial."""
from flask import Blueprint, render_template

bp = Blueprint("painel", __name__)


@bp.route("/")
def inicio():
    return render_template("painel.html")
