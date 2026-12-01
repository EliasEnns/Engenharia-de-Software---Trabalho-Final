"""Testes de unidade das regras de ocorrência (RN05)."""
from datetime import datetime, timedelta

import pytest

from solar.dominio import regras_ocorrencia as regras
from solar.dominio.regras_ocorrencia import (ABERTA, ALTA, BAIXA,
                                             EM_ANDAMENTO, MEDIA, RESOLVIDA)

ABERTURA = datetime(2026, 11, 16, 10, 0, 0)


@pytest.mark.parametrize("prioridade, prazo", [
    (ALTA, timedelta(hours=4)),
    (MEDIA, timedelta(hours=72)),
    (BAIXA, timedelta(days=7)),
])
def test_ca13_1_prazo_de_primeira_resposta_por_prioridade(prioridade, prazo):
    assert regras.limite_primeira_resposta(ABERTURA, prioridade) \
        == ABERTURA + prazo


def test_ca11_1_ocorrencia_nasce_com_prioridade_media():
    assert regras.PRIORIDADE_PADRAO == MEDIA


def test_ca13_2_no_limite_exato_ainda_nao_esta_atrasada():
    limite = ABERTURA + timedelta(hours=4)
    assert regras.esta_atrasada(ABERTURA, ALTA, None, limite) is False


def test_ca13_2_um_segundo_depois_do_limite_esta_atrasada():
    depois = ABERTURA + timedelta(hours=4, seconds=1)
    assert regras.esta_atrasada(ABERTURA, ALTA, None, depois) is True


def test_ca13_2_mesma_ocorrencia_atrasa_antes_se_a_prioridade_sobe():
    dois_dias = ABERTURA + timedelta(days=2)
    assert regras.esta_atrasada(ABERTURA, MEDIA, None, dois_dias) is False
    assert regras.esta_atrasada(ABERTURA, ALTA, None, dois_dias) is True


def test_ca13_2_ocorrencia_respondida_nao_fica_atrasada():
    respondida = ABERTURA + timedelta(hours=1)
    muito_depois = ABERTURA + timedelta(days=30)
    assert regras.esta_atrasada(ABERTURA, ALTA, respondida,
                                muito_depois) is False


def test_ca13_5_resposta_depois_do_prazo_fica_marcada():
    no_prazo = ABERTURA + timedelta(hours=3)
    fora = ABERTURA + timedelta(hours=5)
    assert regras.respondida_fora_do_prazo(ABERTURA, ALTA, no_prazo) is False
    assert regras.respondida_fora_do_prazo(ABERTURA, ALTA, fora) is True
    assert regras.respondida_fora_do_prazo(ABERTURA, ALTA, None) is False


@pytest.mark.parametrize("atual, novo, permitido", [
    (ABERTA, ABERTA, True),
    (ABERTA, EM_ANDAMENTO, True),
    (ABERTA, RESOLVIDA, True),
    (EM_ANDAMENTO, RESOLVIDA, True),
    (EM_ANDAMENTO, ABERTA, False),
    (RESOLVIDA, ABERTA, False),
    (RESOLVIDA, EM_ANDAMENTO, False),
])
def test_ca13_3_mudancas_de_estado_permitidas(atual, novo, permitido):
    assert regras.pode_mudar_estado(atual, novo) is permitido


def tratar(estado_atual=ABERTA, novo_estado=EM_ANDAMENTO, prioridade=MEDIA,
           resposta_atual="", nova_resposta=""):
    return regras.validar_tratamento(
        estado_atual=estado_atual, novo_estado=novo_estado,
        prioridade=prioridade, resposta_atual=resposta_atual,
        nova_resposta=nova_resposta)


def test_ca13_3_tratamento_valido_nao_tem_erro():
    assert tratar() == []
    assert tratar(novo_estado=RESOLVIDA, nova_resposta="Feito.") == []


def test_ca13_3_voltar_de_em_andamento_para_aberta_e_recusado():
    assert tratar(estado_atual=EM_ANDAMENTO, novo_estado=ABERTA) != []


def test_ca13_3_ocorrencia_resolvida_nao_e_alterada():
    erros = tratar(estado_atual=RESOLVIDA, novo_estado=RESOLVIDA,
                   resposta_atual="Feito.", nova_resposta="Mudei de ideia.")
    assert erros and "resolvida" in erros[0].lower()


def test_ca13_4_nao_resolve_sem_resposta():
    assert tratar(novo_estado=RESOLVIDA, nova_resposta="  ") != []


def test_ca13_4_resolve_com_resposta_dada_antes():
    assert tratar(estado_atual=EM_ANDAMENTO, novo_estado=RESOLVIDA,
                  resposta_atual="A empresa vem amanhã.") == []


def test_prioridade_e_estado_desconhecidos_sao_recusados():
    assert tratar(prioridade="urgentissima") != []
    assert tratar(novo_estado="arquivada") != []
