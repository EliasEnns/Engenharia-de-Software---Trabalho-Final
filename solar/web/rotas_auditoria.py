"""Histórico de ações, com exportação para a troca de síndico."""
from flask import Blueprint, Response, g, render_template

from ..servicos import auditoria
from .seguranca import agora, exige_sindico, get_db

bp = Blueprint("auditoria", __name__, url_prefix="/historico")


@bp.route("/")
@exige_sindico
def lista():
    return render_template(
        "historico.html",
        registros=auditoria.listar(get_db(), usuario=g.usuario, limite=200))


@bp.route("/exportar.csv")
@exige_sindico
def exportar():
    conteudo = auditoria.exportar_csv(get_db(), usuario=g.usuario)
    nome = f"historico-solar-{agora():%Y-%m-%d}.csv"
    # O BOM faz o Excel abrir os acentos corretamente.
    return Response(
        "﻿" + conteudo, mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={nome}"})
