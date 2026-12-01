"""Página inicial: as próximas reservas de cada perfil."""
from flask import Blueprint, g, render_template

from ..dominio import regras_reserva
from ..servicos import reservas
from .seguranca import agora, get_db

bp = Blueprint("painel", __name__)


@bp.route("/")
def inicio():
    db, momento = get_db(), agora()
    proximas = [r for r in reservas.listar(db, usuario=g.usuario,
                                           a_partir_de=momento.date())
                if r["status"] in regras_reserva.ATIVAS]
    return render_template("painel.html", proximas=proximas[:8])
