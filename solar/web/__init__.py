"""Camada web: rotas Flask, sessão e telas. Não contém regra de negócio."""
from flask import render_template

from .. import formatos
from ..dominio import regras_ocorrencia, regras_reserva
from ..servicos.erros import NaoEncontrado, SemPermissao
from . import (rotas_auditoria, rotas_autenticacao, rotas_cadastro,
               rotas_mural, rotas_ocorrencias, rotas_painel, rotas_reservas,
               seguranca)


def registrar(app):
    seguranca.registrar(app)
    for modulo in (rotas_autenticacao, rotas_painel, rotas_reservas,
                   rotas_ocorrencias, rotas_mural, rotas_cadastro,
                   rotas_auditoria):
        app.register_blueprint(modulo.bp)

    app.jinja_env.filters.update(
        reais=formatos.reais,
        data_br=formatos.data_br,
        data_hora_br=formatos.data_hora_br,
        dia_da_semana=formatos.dia_da_semana,
    )
    app.jinja_env.globals.update(
        NOME_STATUS=regras_reserva.NOME_STATUS,
        NOME_PRIORIDADE=regras_ocorrencia.NOME_PRIORIDADE,
        NOME_ESTADO=regras_ocorrencia.NOME_ESTADO,
        nome_do_mes=formatos.nome_do_mes,
    )

    @app.errorhandler(NaoEncontrado)
    @app.errorhandler(404)
    def nao_encontrado(erro):
        return render_template("erro.html", titulo="Não encontrado",
                               mensagem="Essa página não existe ou não "
                                        "está disponível para você."), 404

    @app.errorhandler(SemPermissao)
    @app.errorhandler(403)
    def sem_permissao(erro):
        return render_template("erro.html", titulo="Acesso restrito",
                               mensagem="Essa área é exclusiva do "
                                        "síndico."), 403
