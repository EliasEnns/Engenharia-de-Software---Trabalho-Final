"""Relógio do sistema, sempre no horário de Brasília.

As regras de prazo comparam datas. Se o servidor estiver em outro fuso,
como UTC, o dia viraria três horas antes para quem mora em Criciúma.
O Brasil não tem horário de verão desde 2019, então o deslocamento é
fixo e não depende de base de fusos instalada.
"""
from datetime import datetime, timedelta, timezone

BRASILIA = timezone(timedelta(hours=-3))


def horario_local(instante: datetime) -> datetime:
    """Converte um instante com fuso para a hora de Brasília, sem fuso."""
    return instante.astimezone(BRASILIA).replace(tzinfo=None)


def agora() -> datetime:
    return horario_local(datetime.now(timezone.utc))
