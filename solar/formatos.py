"""Conversões de dinheiro e de data usadas nas telas e nos registros."""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

DIAS_DA_SEMANA = ("segunda", "terça", "quarta", "quinta", "sexta",
                  "sábado", "domingo")
MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro")


def reais(centavos: int) -> str:
    """22000 vira 'R$ 220,00'."""
    inteiro, resto = divmod(int(centavos), 100)
    return f"R$ {inteiro:,}".replace(",", ".") + f",{resto:02d}"


def centavos_de(texto: str) -> int:
    """'220', '220,00' e 'R$ 1.234,50' viram centavos. Erro vira ValueError."""
    limpo = (texto or "").replace("R$", "").replace(" ", "")
    if "," in limpo:
        limpo = limpo.replace(".", "").replace(",", ".")
    try:
        valor = Decimal(limpo)
    except InvalidOperation:
        raise ValueError(f"Valor inválido: {texto!r}")
    if valor < 0:
        raise ValueError("O valor não pode ser negativo.")
    return int((valor * 100).to_integral_value())


def _como_data(valor):
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    return date.fromisoformat(str(valor)[:10])


def data_br(valor) -> str:
    return _como_data(valor).strftime("%d/%m/%Y") if valor else ""


def data_hora_br(valor) -> str:
    if not valor:
        return ""
    if not isinstance(valor, datetime):
        valor = datetime.fromisoformat(str(valor))
    return valor.strftime("%d/%m/%Y %H:%M")


def dia_da_semana(valor) -> str:
    return DIAS_DA_SEMANA[_como_data(valor).weekday()]


def nome_do_mes(mes: int) -> str:
    return MESES[mes - 1]
