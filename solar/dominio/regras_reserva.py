"""Regras de negócio das reservas (RN01 a RN04 e RN06).

Tudo aqui é função pura: não acessa banco, não lê o relógio e não conhece
a web. Quem chama entrega os dados já carregados e a data de hoje. Por
isso estas regras são testadas sem subir o sistema.

O salão é reservado sempre pelo dia inteiro, porque a faxina é contratada
por dia (entrevista com a síndica, 30/11/2026).
"""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

# Valores fixos nesta versão (Etapa 1: sem tela de configuração).
LIMITE_RESERVAS_POR_MES = 1                       # RN01
ANTECEDENCIA_MINIMA_DIAS = 2                      # RN03, sem máximo
PRAZO_CANCELAMENTO_MORADOR = timedelta(hours=72)  # RN06

CONFIRMADA = "confirmada"
AGUARDANDO = "aguardando"     # unidade em atraso: segura a data (RN02)
CANCELADA = "cancelada"
ATIVAS = (CONFIRMADA, AGUARDANDO)
NOME_STATUS = {
    CONFIRMADA: "Confirmada",
    AGUARDANDO: "Aguardando regularização",
    CANCELADA: "Cancelada",
}


@dataclass(frozen=True)
class ReservaExistente:
    """O mínimo que as regras precisam saber de uma reserva já gravada."""
    data: date
    status: str = CONFIRMADA

    @property
    def ativa(self) -> bool:
        return self.status in ATIVAS


@dataclass(frozen=True)
class Violacao:
    """Uma regra que o pedido descumpre."""
    regra: str        # código da regra, por exemplo "RN03"
    mensagem: str     # texto mostrado a quem pediu


@dataclass(frozen=True)
class Decisao:
    status: str                    # confirmada, aguardando ou "" se recusada
    violacoes: tuple

    @property
    def aceita(self) -> bool:
        return bool(self.status)


def reservas_no_mes(reservas_da_unidade, ano: int, mes: int) -> int:
    """RN01: reservas ativas da unidade no mês da data de uso.

    Reserva cancelada não conta, em qualquer prazo.
    """
    return sum(1 for r in reservas_da_unidade
               if r.ativa and r.data.year == ano and r.data.month == mes)


def verificar_reserva(*, data: date, hoje: date, reservas_da_area,
                      reservas_da_unidade) -> list:
    """Confere um pedido contra RN01, RN03 e RN04.

    reservas_da_area: reservas da mesma área na data pedida.
    reservas_da_unidade: reservas da unidade no mês da data pedida.
    Lista vazia significa que o pedido pode seguir. A situação da unidade
    com o condomínio (RN02) não recusa o pedido: é tratada em decidir().
    """
    violacoes = []

    # RN03: antecedência mínima. Não há limite máximo.
    dias = (data - hoje).days
    if dias < 0:
        violacoes.append(Violacao("RN03", "Essa data já passou."))
    elif dias < ANTECEDENCIA_MINIMA_DIAS:
        violacoes.append(Violacao(
            "RN03",
            f"A reserva precisa ser feita com pelo menos "
            f"{ANTECEDENCIA_MINIMA_DIAS} dias de antecedência."))

    # RN01: limite de reservas da unidade no mês.
    if reservas_no_mes(reservas_da_unidade, data.year, data.month) \
            >= LIMITE_RESERVAS_POR_MES:
        violacoes.append(Violacao(
            "RN01", "A unidade já tem uma reserva nesse mês."))

    # RN04: um dia, uma reserva. Vale a ordem de chegada.
    if any(r.ativa and r.data == data for r in reservas_da_area):
        violacoes.append(Violacao(
            "RN04", "O salão já está reservado nesse dia."))

    return violacoes


def decidir(violacoes, *, unidade_em_dia: bool) -> Decisao:
    """Confirma, deixa aguardando ou recusa o pedido.

    RN02: pedido de unidade em atraso, sem outro impedimento, fica
    aguardando regularização e segura a data. Não há liberação manual: a
    reserva só é confirmada quando a unidade fica em dia (Art. 51).
    """
    violacoes = tuple(violacoes)
    if violacoes:
        return Decisao(status="", violacoes=violacoes)
    return Decisao(status=CONFIRMADA if unidade_em_dia else AGUARDANDO,
                   violacoes=())


def limite_cancelamento_morador(data_uso: date) -> datetime:
    """RN06: o morador cancela até 72 horas antes do início do dia."""
    return datetime.combine(data_uso, time.min) - PRAZO_CANCELAMENTO_MORADOR


def pode_cancelar(*, data_uso: date, agora: datetime,
                  pelo_sindico: bool) -> bool:
    """RN06: o morador cancela até 72 horas antes; o síndico, até o dia."""
    if data_uso < agora.date():
        return False
    if pelo_sindico:
        return True
    return agora <= limite_cancelamento_morador(data_uso)


def situacao_do_dia(data: date, reservas_da_area) -> str:
    """Devolve "livre" ou "ocupado", para montar a agenda."""
    return "ocupado" if any(r.ativa and r.data == data
                            for r in reservas_da_area) else "livre"
