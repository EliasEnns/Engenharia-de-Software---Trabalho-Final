"""Página inicial: o que cada perfil precisa ver primeiro."""
from flask import Blueprint, g, render_template

from ..dominio import regras_ocorrencia, regras_reserva
from ..persistencia import repositorios as repo
from ..servicos import eh_sindico, mural, ocorrencias, reservas
from .seguranca import agora, get_db

bp = Blueprint("painel", __name__)


@bp.route("/")
def inicio():
    db, momento = get_db(), agora()
    proximas = [r for r in reservas.listar(db, usuario=g.usuario,
                                           a_partir_de=momento.date())
                if r["status"] in regras_reserva.ATIVAS]
    todas = ocorrencias.listar(db, usuario=g.usuario, agora=momento)
    em_aberto = [o for o in todas
                 if o["estado"] != regras_ocorrencia.RESOLVIDA]
    contexto = {
        "proximas": proximas[:8],
        "em_aberto": em_aberto,
        "atrasadas": [o for o in em_aberto if o["atrasada"]],
        "comunicados": mural.listar(db, usuario=g.usuario, limite=3),
        "nao_lidos": mural.nao_lidos(db, usuario=g.usuario),
    }
    if eh_sindico(g.usuario):
        contexto["aguardando"] = [
            r for r in proximas if r["status"] == regras_reserva.AGUARDANDO]
        contexto["sem_conferencia"] = [
            r for r in proximas
            if r["status"] == regras_reserva.CONFIRMADA
            and not (r["taxa_paga"] and r["termo_assinado"])]
        contexto["inadimplentes"] = [
            u for u in repo.listar_unidades(db) if u["inadimplente"]]
    return render_template("painel.html", **contexto)
