"""Testes de unidade das conversões de dinheiro e data."""
from datetime import date

import pytest

from solar import formatos


@pytest.mark.parametrize("centavos, esperado", [
    (22000, "R$ 220,00"), (0, "R$ 0,00"), (7050, "R$ 70,50"),
    (123456, "R$ 1.234,56")])
def test_ca06_7_dinheiro_e_mostrado_em_reais(centavos, esperado):
    assert formatos.reais(centavos) == esperado


@pytest.mark.parametrize("texto, esperado", [
    ("220", 22000), ("220,00", 22000), ("220.00", 22000), ("R$ 220,00", 22000),
    ("1.234,56", 123456), ("0", 0), ("79,9", 7990)])
def test_ca03_1_taxa_digitada_vira_centavos(texto, esperado):
    assert formatos.centavos_de(texto) == esperado


@pytest.mark.parametrize("texto", ["", "oitenta", "-5", "8,0,0"])
def test_ca03_1_taxa_invalida_e_recusada(texto):
    with pytest.raises(ValueError):
        formatos.centavos_de(texto)


def test_datas_no_formato_brasileiro():
    assert formatos.data_br("2026-12-25") == "25/12/2026"
    assert formatos.data_br(date(2026, 12, 25)) == "25/12/2026"
    assert formatos.data_hora_br("2026-11-16 10:05:00") == "16/11/2026 10:05"
    assert formatos.dia_da_semana("2026-11-16") == "segunda"
    assert formatos.nome_do_mes(3) == "março"
