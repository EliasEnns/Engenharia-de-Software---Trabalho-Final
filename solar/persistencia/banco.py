"""Conexão com o SQLite e criação do esquema."""
import sqlite3
from pathlib import Path

ESQUEMA = Path(__file__).with_name("esquema.sql")


def conectar(caminho: str) -> sqlite3.Connection:
    db = sqlite3.connect(caminho)
    db.row_factory = sqlite3.Row            # linhas acessadas por nome
    db.execute("PRAGMA foreign_keys = ON")  # o SQLite não liga sozinho
    return db


def criar_esquema(db: sqlite3.Connection) -> None:
    db.executescript(ESQUEMA.read_text(encoding="utf-8"))
    db.commit()
