"""Cópia de segurança do banco em arquivo datado (RNF16)."""
import sqlite3
from datetime import date, timedelta
from pathlib import Path

PREFIXO = "solar-"
DIAS_GUARDADOS = 30


def copiar_banco(origem: str, pasta: str, hoje: date,
                 dias_guardados: int = DIAS_GUARDADOS) -> Path:
    """Copia o banco para pasta/solar-AAAA-MM-DD.db e apaga cópias velhas.

    Usa a cópia própria do SQLite, que funciona com o sistema no ar.
    Para restaurar, basta colocar o arquivo copiado no lugar do banco.
    """
    destino_pasta = Path(pasta)
    destino_pasta.mkdir(parents=True, exist_ok=True)
    destino = destino_pasta / f"{PREFIXO}{hoje.isoformat()}.db"

    fonte = sqlite3.connect(origem)
    alvo = sqlite3.connect(destino)
    with alvo:
        fonte.backup(alvo)
    alvo.close()
    fonte.close()

    limite = hoje - timedelta(days=dias_guardados)
    for arquivo in destino_pasta.glob(f"{PREFIXO}*.db"):
        try:
            dia = date.fromisoformat(arquivo.stem[len(PREFIXO):])
        except ValueError:
            continue                      # arquivo que não é cópia nossa
        if dia < limite:
            arquivo.unlink()
    return destino
