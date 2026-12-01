"""Mural de comunicados."""
from flask import (Blueprint, flash, g, redirect, render_template, request,
                   url_for)

from ..servicos import mural
from ..servicos.erros import ErroDeNegocio
from .seguranca import agora, exige_sindico, get_db

bp = Blueprint("mural", __name__, url_prefix="/mural")


@bp.route("/")
def lista():
    return render_template(
        "mural.html", comunicados=mural.listar(get_db(), usuario=g.usuario))


@bp.route("/", methods=["POST"])
@exige_sindico
def publicar():
    try:
        mural.publicar(get_db(), usuario=g.usuario,
                       titulo=request.form.get("titulo", ""),
                       texto=request.form.get("texto", ""), agora=agora())
    except ErroDeNegocio as erro:
        flash(str(erro), "erro")
    else:
        flash("Comunicado publicado.", "ok")
    return redirect(url_for("mural.lista"))
