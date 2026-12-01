"""Cadastro de unidades, moradores e áreas. Exclusivo do síndico."""
from flask import (Blueprint, flash, g, redirect, render_template, request,
                   url_for)

from ..formatos import centavos_de
from ..persistencia import repositorios as repo
from ..servicos import cadastro
from ..servicos.erros import ErroDeNegocio
from .seguranca import agora, exige_sindico, get_db

bp = Blueprint("cadastro", __name__, url_prefix="/cadastro")


def _executar(acao, mensagem_ok, **dados):
    """Chama um serviço de cadastro e transforma erro em aviso na tela."""
    try:
        acao(get_db(), usuario=g.usuario, agora=agora(), **dados)
    except (ErroDeNegocio, ValueError) as erro:
        flash(str(erro), "erro")
    else:
        flash(mensagem_ok, "ok")


@bp.route("/unidades", methods=["GET", "POST"])
@exige_sindico
def unidades():
    if request.method == "POST":
        _executar(cadastro.criar_unidade, "Unidade cadastrada.",
                  identificacao=request.form.get("identificacao", ""))
        return redirect(url_for("cadastro.unidades"))
    return render_template("cadastro/unidades.html",
                           unidades=repo.listar_unidades(get_db()))


@bp.route("/unidades/<int:unidade_id>/inadimplencia", methods=["POST"])
@exige_sindico
def inadimplencia(unidade_id):
    inadimplente = request.form.get("inadimplente") == "1"
    confirmadas = cadastro.definir_inadimplencia(
        get_db(), usuario=g.usuario, unidade_id=unidade_id,
        inadimplente=inadimplente, agora=agora())
    if inadimplente:
        flash("Unidade marcada como em atraso. Os próximos pedidos dela "
              "ficam aguardando regularização.", "ok")
    elif confirmadas:
        flash(f"Unidade em dia. {confirmadas} reserva(s) que aguardavam "
              f"foram confirmadas.", "ok")
    else:
        flash("Unidade em dia.", "ok")
    return redirect(url_for("cadastro.unidades"))


@bp.route("/moradores", methods=["GET", "POST"])
@exige_sindico
def moradores():
    db = get_db()
    if request.method == "POST":
        unidade = request.form.get("unidade", "")
        _executar(cadastro.criar_usuario, "Usuário cadastrado.",
                  nome=request.form.get("nome", ""),
                  email=request.form.get("email", ""),
                  senha=request.form.get("senha", ""),
                  perfil=request.form.get("perfil", "morador"),
                  unidade_id=int(unidade) if unidade.isdigit() else None)
        return redirect(url_for("cadastro.moradores"))
    return render_template("cadastro/moradores.html",
                           usuarios=repo.listar_usuarios(db),
                           unidades=repo.listar_unidades(db))


@bp.route("/moradores/<int:usuario_id>/acesso", methods=["POST"])
@exige_sindico
def acesso(usuario_id):
    ativo = request.form.get("ativo") == "1"
    _executar(cadastro.definir_usuario_ativo,
              "Acesso ativado." if ativo else "Acesso desativado.",
              usuario_id=usuario_id, ativo=ativo)
    return redirect(url_for("cadastro.moradores"))


@bp.route("/areas", methods=["GET", "POST"])
@exige_sindico
def areas():
    if request.method == "POST":
        try:
            taxa = centavos_de(request.form.get("taxa", "0") or "0")
        except ValueError as erro:
            flash(str(erro), "erro")
        else:
            _executar(cadastro.criar_area, "Área cadastrada.",
                      nome=request.form.get("nome", ""), taxa_centavos=taxa)
        return redirect(url_for("cadastro.areas"))
    return render_template("cadastro/areas.html",
                           areas=repo.listar_areas(get_db()))


@bp.route("/areas/<int:area_id>", methods=["POST"])
@exige_sindico
def alterar_area(area_id):
    try:
        taxa = centavos_de(request.form.get("taxa", "0") or "0")
    except ValueError as erro:
        flash(str(erro), "erro")
    else:
        _executar(cadastro.alterar_area, "Área atualizada.",
                  area_id=area_id, taxa_centavos=taxa,
                  ativa="ativa" in request.form)
    return redirect(url_for("cadastro.areas"))
