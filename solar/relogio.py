"""Relógio do sistema."""
from datetime import datetime


def agora() -> datetime:
    return datetime.now().replace(microsecond=0)
