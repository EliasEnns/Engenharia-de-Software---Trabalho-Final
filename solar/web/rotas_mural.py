"""Mural de comunicados."""
from flask import (Blueprint, flash, g, redirect, render_template, request,
                   url_for)

from ..servicos import eh_sindico, mural
from ..servicos.erros import ErroDeNegocio
from .seguranca import agora, exige_sindico, get_db

bp = Blueprint("mural", __name__, url_prefix="/mural")


@bp.route("/")
def lista():
    db = get_db()
    # Lê a lista antes de marcar, para destacar o que era novo (HU17).
    comunicados = mural.listar(db, usuario=g.usuario)
    mural.marcar_lidos(db, usuario=g.usuario, agora=agora())
    return render_template(
        "mural.html", comunicados=comunicados,
        total_moradores=mural.total_moradores(db)
        if eh_sindico(g.usuario) else None)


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
