"""Telas de ocorrência: registro, acompanhamento e tratamento."""
from flask import (Blueprint, flash, g, redirect, render_template, request,
                   url_for)

from ..dominio import regras_ocorrencia
from ..persistencia import repositorios as repo
from ..servicos import eh_sindico, ocorrencias
from ..servicos.erros import ErroDeNegocio
from .seguranca import agora, exige_sindico, get_db

bp = Blueprint("ocorrencias", __name__, url_prefix="/ocorrencias")


@bp.route("/")
def lista():
    todas = ocorrencias.listar(get_db(), usuario=g.usuario, agora=agora())
    # Atrasadas primeiro, depois as em aberto, por último as resolvidas.
    todas.sort(key=lambda o: (not o["atrasada"],
                              o["estado"] == regras_ocorrencia.RESOLVIDA))
    return render_template("ocorrencias/lista.html", ocorrencias=todas)


@bp.route("/nova", methods=["GET", "POST"])
def nova():
    db = get_db()
    if request.method == "POST":
        unidade = request.form.get("unidade", "")
        try:
            ocorrencia_id = ocorrencias.registrar(
                db, usuario=g.usuario,
                titulo=request.form.get("titulo", ""),
                descricao=request.form.get("descricao", ""),
                unidade_id=int(unidade) if unidade.isdigit() else None,
                agora=agora())
        except ErroDeNegocio as erro:
            flash(str(erro), "erro")
        else:
            flash("Ocorrência registrada. O síndico já pode vê-la.", "ok")
            return redirect(url_for("ocorrencias.detalhe",
                                    ocorrencia_id=ocorrencia_id))
    unidades = repo.listar_unidades(db) if eh_sindico(g.usuario) else []
    return render_template("ocorrencias/nova.html", unidades=unidades)


@bp.route("/<int:ocorrencia_id>")
def detalhe(ocorrencia_id):
    ocorrencia = ocorrencias.obter(get_db(), usuario=g.usuario,
                                   ocorrencia_id=ocorrencia_id, agora=agora())
    return render_template("ocorrencias/detalhe.html", o=ocorrencia,
                           regras=regras_ocorrencia)


@bp.route("/<int:ocorrencia_id>/tratar", methods=["POST"])
@exige_sindico
def tratar(ocorrencia_id):
    try:
        ocorrencias.tratar(
            get_db(), usuario=g.usuario, ocorrencia_id=ocorrencia_id,
            prioridade=request.form.get("prioridade", ""),
            novo_estado=request.form.get("estado", ""),
            resposta=request.form.get("resposta", ""), agora=agora())
    except ErroDeNegocio as erro:
        flash(str(erro), "erro")
    else:
        flash("Ocorrência atualizada.", "ok")
    return redirect(url_for("ocorrencias.detalhe",
                            ocorrencia_id=ocorrencia_id))
