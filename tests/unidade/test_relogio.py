"""Testes de unidade do relógio do sistema."""
from datetime import datetime, timezone

from solar import create_app, relogio


def test_relogio_converte_utc_para_o_horario_de_brasilia():
    """Defeito D02: servidor em UTC virava o dia três horas antes."""
    utc = datetime(2026, 11, 17, 1, 30, tzinfo=timezone.utc)
    assert relogio.horario_local(utc) == datetime(2026, 11, 16, 22, 30)


def test_sistema_usa_o_relogio_local_por_padrao():
    assert create_app().config["RELOGIO"] is relogio.agora
    assert relogio.agora().tzinfo is None
