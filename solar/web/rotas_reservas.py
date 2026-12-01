"""Telas de reserva: agenda, pedido, cancelamento e conferência."""
from datetime import date

from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)

from ..dominio import regras_reserva
from ..persistencia import repositorios as repo
from ..servicos import eh_sindico, reservas
from ..servicos.erros import ErroDeNegocio
from .seguranca import agora, exige_sindico, get_db

bp = Blueprint("reservas", __name__, url_prefix="/reservas")


def _data(texto):
    try:
        return date.fromisoformat(texto or "")
    except ValueError:
        return None


def _inteiro(texto):
    return int(texto) if (texto or "").isdigit() else None


@bp.route("/")
def lista():
    hoje = agora().date()
    todas = reservas.listar(get_db(), usuario=g.usuario)
    return render_template(
        "reservas/lista.html", hoje=hoje.isoformat(),
        proximas=[r for r in todas if r["data"] >= hoje.isoformat()],
        anteriores=[r for r in reversed(todas)
                    if r["data"] < hoje.isoformat()][:30])


@bp.route("/agenda")
def agenda():
    db, hoje = get_db(), agora().date()
    areas = repo.listar_areas(db, somente_ativas=True)
    if not areas:
        return render_template("reservas/agenda.html", areas=[], area=None)
    area = repo.obter_area(db, _inteiro(request.args.get("area"))
                           or areas[0]["id"])
    if area is None or not area["ativa"]:
        abort(404)
    try:
        ano, mes = map(int, request.args.get("mes", "").split("-"))
        date(ano, mes, 1)
        if not 2000 <= ano <= 2100:
            raise ValueError("ano fora da faixa")
    except ValueError:
        ano, mes = hoje.year, hoje.month
    anterior = (ano, mes - 1) if mes > 1 else (ano - 1, 12)
    proximo = (ano, mes + 1) if mes < 12 else (ano + 1, 1)
    return render_template(
        "reservas/agenda.html", areas=areas, area=area, ano=ano, mes=mes,
        mes_anterior="%04d-%02d" % anterior,
        mes_proximo="%04d-%02d" % proximo,
        dias=reservas.agenda_do_mes(db, usuario=g.usuario, area=area,
                                    ano=ano, mes=mes, hoje=hoje),
        regras=regras_reserva)


@bp.route("/nova", methods=["GET", "POST"])
def nova():
    db = get_db()
    areas = repo.listar_areas(db, somente_ativas=True)
    unidades = repo.listar_unidades(db) if eh_sindico(g.usuario) else []
    origem = request.form if request.method == "POST" else request.args
    pedido = {
        "area": _inteiro(origem.get("area")),
        "data": origem.get("data", ""),
        "unidade": _inteiro(origem.get("unidade")),
    }
    resultado = None

    if request.method == "POST":
        data = _data(pedido["data"])
        if data is None or pedido["area"] is None:
            flash("Escolha a área e a data.", "erro")
        else:
            try:
                resultado = reservas.solicitar(
                    db, usuario=g.usuario, area_id=pedido["area"], data=data,
                    unidade_id=pedido["unidade"], agora=agora())
            except ErroDeNegocio as erro:
                flash(str(erro), "erro")
        if resultado is not None and resultado.aguardando:
            flash("Pedido registrado e data guardada. A reserva é confirmada "
                  "quando a situação da unidade com o condomínio for "
                  "regularizada. Procure o síndico.", "aviso")
            return redirect(url_for("reservas.lista"))
        if resultado is not None and resultado.aceita:
            flash("Reserva confirmada.", "ok")
            return redirect(url_for("reservas.lista"))

    return render_template(
        "reservas/nova.html", areas=areas, unidades=unidades, pedido=pedido,
        resultado=resultado, regras=regras_reserva)


@bp.route("/<int:reserva_id>/cancelar", methods=["POST"])
def cancelar(reserva_id):
    try:
        reservas.cancelar(get_db(), usuario=g.usuario,
                          reserva_id=reserva_id, agora=agora())
    except ErroDeNegocio as erro:
        flash(str(erro), "erro")
    else:
        flash("Reserva cancelada. O dia voltou a ficar livre na agenda.",
              "ok")
    return redirect(url_for("reservas.lista"))


@bp.route("/<int:reserva_id>/conferir", methods=["POST"])
@exige_sindico
def conferir(reserva_id):
    try:
        reservas.conferir(
            get_db(), usuario=g.usuario, reserva_id=reserva_id,
            taxa_paga="taxa_paga" in request.form,
            termo_assinado="termo_assinado" in request.form, agora=agora())
    except ErroDeNegocio as erro:
        flash(str(erro), "erro")
    else:
        flash("Conferência registrada.", "ok")
    return redirect(url_for("reservas.lista"))
