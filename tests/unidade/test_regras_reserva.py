"""Testes de unidade das regras de reserva (RN01 a RN04 e RN06)."""
from datetime import date, datetime, timedelta

import pytest

from solar.dominio import regras_reserva as regras
from solar.dominio.regras_reserva import (AGUARDANDO, CANCELADA, CONFIRMADA,
                                          ReservaExistente)

HOJE = date(2026, 11, 16)


def em(dias):
    return HOJE + timedelta(days=dias)


def verificar(data=em(10), da_area=(), da_unidade=()):
    return regras.verificar_reserva(
        data=data, hoje=HOJE, reservas_da_area=list(da_area),
        reservas_da_unidade=list(da_unidade))


def codigos(violacoes):
    return [v.regra for v in violacoes]


def test_ca06_1_pedido_dentro_das_regras_nao_tem_violacao():
    assert verificar() == []


# ------------------------------------------------------------------ RN04

@pytest.mark.parametrize("status", [CONFIRMADA, AGUARDANDO])
def test_ca06_4_dia_ja_reservado_e_recusado(status):
    violacoes = verificar(da_area=[ReservaExistente(em(10), status)])
    assert codigos(violacoes) == ["RN04"]


def test_ca07_1_reserva_cancelada_nao_ocupa_o_dia():
    assert verificar(da_area=[ReservaExistente(em(10), CANCELADA)]) == []


def test_ca06_5_dia_seguinte_e_vespera_de_outra_reserva_sao_aceitos():
    """A faxina é feita cedo, antes do próximo uso (entrevista 1)."""
    assert verificar(data=em(10),
                     da_area=[ReservaExistente(em(9))]) == []
    assert verificar(data=em(10),
                     da_area=[ReservaExistente(em(11))]) == []


# ------------------------------------------------------------------ RN03

@pytest.mark.parametrize("dias, recusa", [(1, True), (2, False), (60, False),
                                          (365, False)])
def test_ca06_3_antecedencia_minima_e_sem_maximo(dias, recusa):
    assert (codigos(verificar(data=em(dias))) == ["RN03"]) is recusa


@pytest.mark.parametrize("dias", [0, -1])
def test_ca06_3_hoje_e_data_passada_sao_recusados(dias):
    assert codigos(verificar(data=em(dias))) == ["RN03"]


# ------------------------------------------------------------------ RN01

DEZEMBRO = ReservaExistente(date(2026, 12, 5))


def test_ca06_2_segunda_reserva_do_mes_e_recusada():
    violacoes = verificar(data=date(2026, 12, 20), da_unidade=[DEZEMBRO])
    assert codigos(violacoes) == ["RN01"]


def test_ca06_2_reserva_aguardando_tambem_ocupa_a_cota():
    aguardando = ReservaExistente(date(2026, 12, 5), AGUARDANDO)
    assert codigos(verificar(data=date(2026, 12, 20),
                             da_unidade=[aguardando])) == ["RN01"]


def test_ca06_2_reserva_de_outro_mes_nao_conta():
    assert verificar(data=date(2027, 1, 10), da_unidade=[DEZEMBRO]) == []


def test_ca07_1_reserva_cancelada_nao_conta_no_limite():
    cancelada = ReservaExistente(date(2026, 12, 5), CANCELADA)
    assert verificar(data=date(2026, 12, 20), da_unidade=[cancelada]) == []


# -------------------------------------------------------- várias de uma vez

def test_ca06_6_recusa_lista_todas_as_regras_descumpridas():
    violacoes = verificar(data=em(1),
                          da_area=[ReservaExistente(em(1))],
                          da_unidade=[ReservaExistente(em(1))])
    assert sorted(codigos(violacoes)) == ["RN01", "RN03", "RN04"]
    assert all(v.mensagem.strip() for v in violacoes)


# ------------------------------------------------------------------ RN02

def test_ca06_1_unidade_em_dia_tem_a_reserva_confirmada():
    decisao = regras.decidir([], unidade_em_dia=True)
    assert decisao.aceita and decisao.status == CONFIRMADA


def test_ca08_1_unidade_em_atraso_fica_aguardando_regularizacao():
    decisao = regras.decidir([], unidade_em_dia=False)
    assert decisao.aceita and decisao.status == AGUARDANDO


def test_ca08_3_unidade_em_atraso_com_outra_regra_descumprida_e_recusada():
    violacao = regras.Violacao("RN04", "ocupado")
    decisao = regras.decidir([violacao], unidade_em_dia=False)
    assert not decisao.aceita
    assert decisao.violacoes == (violacao,)


# ------------------------------------------------------------------ RN06

def test_ca07_2_limite_do_morador_e_72_horas_antes_do_dia():
    assert regras.limite_cancelamento_morador(date(2026, 12, 10)) \
        == datetime(2026, 12, 7, 0, 0)


@pytest.mark.parametrize("agora, permitido", [
    (datetime(2026, 12, 6, 23, 59), True),
    (datetime(2026, 12, 7, 0, 0), True),
    (datetime(2026, 12, 7, 0, 1), False),
    (datetime(2026, 12, 9, 12, 0), False),
])
def test_ca07_2_morador_cancela_ate_72_horas_antes(agora, permitido):
    assert regras.pode_cancelar(data_uso=date(2026, 12, 10), agora=agora,
                                pelo_sindico=False) is permitido


@pytest.mark.parametrize("agora, permitido", [
    (datetime(2026, 12, 9, 12, 0), True),
    (datetime(2026, 12, 10, 18, 0), True),
    (datetime(2026, 12, 11, 8, 0), False),
])
def test_ca07_2_sindico_cancela_ate_o_proprio_dia(agora, permitido):
    assert regras.pode_cancelar(data_uso=date(2026, 12, 10), agora=agora,
                                pelo_sindico=True) is permitido


def test_ca07_4_reserva_passada_nao_e_cancelada_por_ninguem():
    ontem = datetime(2026, 12, 11, 9, 0)
    for sindico in (True, False):
        assert regras.pode_cancelar(data_uso=date(2026, 12, 10), agora=ontem,
                                    pelo_sindico=sindico) is False


# ---------------------------------------------------------------- agenda

def test_ca05_1_situacao_do_dia_na_agenda():
    reservas = [ReservaExistente(em(10)),
                ReservaExistente(em(12), AGUARDANDO),
                ReservaExistente(em(14), CANCELADA)]
    assert regras.situacao_do_dia(em(10), reservas) == "ocupado"
    assert regras.situacao_do_dia(em(12), reservas) == "ocupado"
    assert regras.situacao_do_dia(em(14), reservas) == "livre"
    assert regras.situacao_do_dia(em(11), reservas) == "livre"
