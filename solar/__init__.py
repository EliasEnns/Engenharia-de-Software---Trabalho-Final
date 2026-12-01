"""Sistema de reservas e ocorrências do condomínio Solar da Liberdade.

Camadas, de fora para dentro:
    web           rotas Flask e telas
    servicos      casos de uso
    dominio       regras de negócio puras
    persistencia  SQL e banco SQLite
"""
import os
import secrets
from datetime import timedelta

from flask import Flask

from . import comandos, relogio, web


def create_app(config: dict = None) -> Flask:
    app = Flask(__name__, template_folder="web/telas",
                static_folder="web/estatico")
    app.config.update(
        # Sem SOLAR_SECRET a chave muda a cada partida e as sessões caem.
        SECRET_KEY=os.environ.get("SOLAR_SECRET") or secrets.token_hex(32),
        BANCO=os.environ.get("SOLAR_BANCO", "solar.db"),
        # O relógio é configurável para os testes fixarem a data.
        RELOGIO=relogio.agora,
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if config:
        app.config.update(config)
    web.registrar(app)
    comandos.registrar(app)
    return app
