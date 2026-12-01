"""Testes de integração das reservas: serviço, regras e banco juntos."""
import sqlite3
from datetime import date, datetime, timedelta

import pytest

from solar.persistencia import repositorios as repo
from solar.servicos import cadastro, reservas
from solar.servicos.erros import ErroDeNegocio, NaoEncontrado, SemPermissao
from tests.conftest import AGORA, em


def pedir(db, usuario, area, data, agora=AGORA, **extra):
    return reservas.solicitar(db, usuario=usuario, area_id=area, data=data,
                              agora=agora, **extra)


def regras_de(resultado):
    return sorted({v.regra for v in resultado.violacoes})


def em_atraso(db, cenario, unidade_id, atraso=True):
    return cadastro.definir_inadimplencia(
        db, usuario=cenario.sindico, unidade_id=unidade_id,
        inadimplente=atraso, agora=AGORA)


# --------------------------------------------------------------- solicitar

def test_ca06_1_reserva_valida_e_gravada_como_confirmada(db, cenario):
    resultado = pedir(db, cenario.ana, cenario.salao, em(10))
    assert resultado.aceita and resultado.status == "confirmada"
    gravada = repo.obter_reserva(db, resultado.reserva_id)
    assert gravada["status"] == "confirmada"
    assert gravada["unidade"] == "101"
    assert gravada["data"] == em(10).isoformat()
    assert [r["id"] for r in reservas.listar(db, usuario=cenario.ana)] \
        == [resultado.reserva_id]


def test_ca06_7_reserva_guarda_a_taxa_do_dia_do_pedido(db, cenario):
    resultado = pedir(db, cenario.ana, cenario.salao, em(10))
    assert repo.obter_reserva(db, resultado.reserva_id)[
        "valor_taxa_centavos"] == 22000


def test_ca03_2_mudar_a_taxa_nao_altera_reserva_ja_feita(db, cenario):
    antiga = pedir(db, cenario.ana, cenario.salao, em(10))
    cadastro.alterar_area(db, usuario=cenario.sindico, area_id=cenario.salao,
                          taxa_centavos=25000, ativa=True, agora=AGORA)
    nova = pedir(db, cenario.beto, cenario.salao, em(20))
    assert repo.obter_reserva(db, antiga.reserva_id)[
        "valor_taxa_centavos"] == 22000
    assert repo.obter_reserva(db, nova.reserva_id)[
        "valor_taxa_centavos"] == 25000


def test_ca03_3_area_inativa_nao_aceita_reserva(db, cenario):
    cadastro.alterar_area(db, usuario=cenario.sindico, area_id=cenario.salao,
                          taxa_centavos=22000, ativa=False, agora=AGORA)
    with pytest.raises(ErroDeNegocio):
        pedir(db, cenario.ana, cenario.salao, em(10))


def test_ca06_2_segunda_reserva_do_mes_e_recusada_em_qualquer_area(
        db, cenario):
    assert pedir(db, cenario.ana, cenario.salao, date(2026, 12, 5)).aceita
    segunda = pedir(db, cenario.ana, cenario.outra_area, date(2026, 12, 20))
    assert not segunda.aceita and regras_de(segunda) == ["RN01"]
    # O limite é da unidade: outra unidade reserva normalmente.
    assert pedir(db, cenario.beto, cenario.outra_area,
                 date(2026, 12, 20)).aceita
    # E no mês seguinte a mesma unidade reserva de novo.
    assert pedir(db, cenario.ana, cenario.salao, date(2027, 1, 9)).aceita


def test_ca06_3_antecedencia_minima_e_sem_limite_maximo(db, cenario):
    assert regras_de(pedir(db, cenario.ana, cenario.salao, em(1))) == ["RN03"]
    assert pedir(db, cenario.ana, cenario.salao, em(2)).aceita
    assert pedir(db, cenario.beto, cenario.salao, em(300)).aceita


def test_ca06_4_vale_a_ordem_de_chegada(db, cenario):
    primeiro = pedir(db, cenario.ana, cenario.salao, em(10))
    segundo = pedir(db, cenario.beto, cenario.salao, em(10))
    assert primeiro.aceita
    assert not segundo.aceita and regras_de(segundo) == ["RN04"]
    # A mesma data em outra área está livre.
    assert pedir(db, cenario.beto, cenario.outra_area, em(10)).aceita


def test_ca06_4_banco_recusa_duas_reservas_ativas_no_mesmo_dia(db, cenario):
    """Segunda barreira da RN04: o índice único do banco."""
    dados = dict(area_id=cenario.salao, unidade_id=cenario.u101,
                 data=em(10), status="confirmada", valor_taxa_centavos=22000,
                 solicitada_por=cenario.ana["id"], criada_em=AGORA)
    repo.inserir_reserva(db, **dados)
    with pytest.raises(sqlite3.IntegrityError):
        repo.inserir_reserva(db, **{**dados, "status": "aguardando"})


def test_ca06_5_salao_aceita_reservas_em_dias_seguidos(db, cenario):
    """A faxina é feita cedo, antes do próximo uso (entrevista 1)."""
    assert pedir(db, cenario.ana, cenario.salao, em(10)).aceita
    assert pedir(db, cenario.beto, cenario.salao, em(11)).aceita
    assert pedir(db, cenario.sindico, cenario.salao, em(9)).aceita


def test_ca06_6_recusa_traz_todas_as_regras_e_fica_no_historico(db, cenario):
    pedir(db, cenario.beto, cenario.salao, em(1), agora=AGORA - timedelta(
        days=5))
    resultado = pedir(db, cenario.ana, cenario.salao, em(1))
    assert regras_de(resultado) == ["RN03", "RN04"]
    assert reservas.listar(db, usuario=cenario.ana) == []
    ultimo = repo.listar_auditoria(db, limite=1)[0]
    assert ultimo["acao"] == "reserva.recusada"
    assert "RN03, RN04" in ultimo["detalhe"]


def test_ca06_4_conferencia_e_gravacao_acontecem_com_o_banco_travado(
        db, cenario, app, monkeypatch):
    """Defeito D05: dois pedidos simultâneos não podem passar juntos.

    Enquanto um pedido está sendo conferido, outra conexão não consegue
    gravar. Assim a conferência e a gravação valem como um passo só.
    """
    from solar.dominio import regras_reserva
    from solar.persistencia import banco

    outra = banco.conectar(app.config["BANCO"])
    outra.execute("PRAGMA busy_timeout = 0")
    tentativa = {}
    original = regras_reserva.verificar_reserva

    def conferir_e_tentar_gravar_por_fora(**dados):
        try:
            outra.execute("UPDATE unidade SET inadimplente = inadimplente")
            outra.commit()
            tentativa["gravou"] = True
        except sqlite3.OperationalError:
            tentativa["gravou"] = False
        return original(**dados)

    monkeypatch.setattr(regras_reserva, "verificar_reserva",
                        conferir_e_tentar_gravar_por_fora)
    assert pedir(db, cenario.ana, cenario.salao, em(10)).aceita
    outra.close()
    assert tentativa == {"gravou": False}


# -------------------------------------------- aguardando regularização

def test_ca08_1_unidade_em_atraso_segura_o_dia_aguardando(db, cenario):
    em_atraso(db, cenario, cenario.u101)
    resultado = pedir(db, cenario.ana, cenario.salao, em(10))
    assert resultado.aguardando
    assert repo.obter_reserva(db, resultado.reserva_id)["status"] \
        == "aguardando"
    # O dia fica guardado: outra unidade não pega a mesma data.
    assert regras_de(pedir(db, cenario.beto, cenario.salao, em(10))) \
        == ["RN04"]
    assert repo.listar_auditoria(db, limite=1)[0]["acao"] \
        == "reserva.recusada"
    acoes = [r["acao"] for r in repo.listar_auditoria(db)]
    assert "reserva.aguardando" in acoes


def test_ca08_2_marcar_a_unidade_em_dia_confirma_o_que_aguardava(
        db, cenario, relogio):
    em_atraso(db, cenario, cenario.u101)
    futura = pedir(db, cenario.ana, cenario.salao, em(10))
    confirmadas = cadastro.definir_inadimplencia(
        db, usuario=cenario.sindico, unidade_id=cenario.u101,
        inadimplente=False, agora=AGORA + timedelta(days=3))
    assert confirmadas == 1
    assert repo.obter_reserva(db, futura.reserva_id)["status"] \
        == "confirmada"
    registro = repo.listar_auditoria(db, limite=1)[0]
    assert registro["acao"] == "reserva.confirmada"
    assert "regularização" in registro["detalhe"]
    assert registro["usuario"] == "Síndica"


def test_ca08_2_reserva_que_aguardava_e_ja_passou_nao_e_confirmada(
        db, cenario):
    em_atraso(db, cenario, cenario.u101)
    reserva = pedir(db, cenario.ana, cenario.salao, em(3))
    confirmadas = cadastro.definir_inadimplencia(
        db, usuario=cenario.sindico, unidade_id=cenario.u101,
        inadimplente=False, agora=AGORA + timedelta(days=5))
    assert confirmadas == 0
    assert repo.obter_reserva(db, reserva.reserva_id)["status"] \
        == "aguardando"


def test_ca08_3_unidade_em_atraso_com_outra_regra_e_recusada(db, cenario):
    em_atraso(db, cenario, cenario.u101)
    resultado = pedir(db, cenario.ana, cenario.salao, em(1))
    assert not resultado.aceita and regras_de(resultado) == ["RN03"]


def test_ca08_4_reserva_que_aguarda_pode_ser_cancelada(db, cenario):
    em_atraso(db, cenario, cenario.u101)
    reserva = pedir(db, cenario.ana, cenario.salao, em(10))
    reservas.cancelar(db, usuario=cenario.ana, reserva_id=reserva.reserva_id,
                      agora=AGORA)
    assert repo.obter_reserva(db, reserva.reserva_id)["status"] \
        == "cancelada"
    assert pedir(db, cenario.beto, cenario.salao, em(10)).aceita


def test_ca10_3_reserva_que_aguarda_nao_e_conferida(db, cenario):
    em_atraso(db, cenario, cenario.u101)
    reserva = pedir(db, cenario.ana, cenario.salao, em(10))
    with pytest.raises(ErroDeNegocio):
        reservas.conferir(db, usuario=cenario.sindico,
                          reserva_id=reserva.reserva_id, taxa_paga=True,
                          termo_assinado=True, agora=AGORA)


# ---------------------------------------------------------------- cancelar

def test_ca07_1_cancelar_libera_o_dia_e_a_cota(db, cenario):
    reserva = pedir(db, cenario.ana, cenario.salao, em(10))
    reservas.cancelar(db, usuario=cenario.ana, reserva_id=reserva.reserva_id,
                      agora=AGORA)
    assert repo.obter_reserva(db, reserva.reserva_id)["status"] == "cancelada"
    assert pedir(db, cenario.beto, cenario.salao, em(10)).aceita
    assert pedir(db, cenario.ana, cenario.salao, em(12)).aceita


def test_ca07_2_morador_cancela_ate_72_horas_antes(db, cenario):
    reserva = pedir(db, cenario.ana, cenario.salao, date(2026, 11, 26))
    no_limite = datetime(2026, 11, 23, 0, 0)
    depois = datetime(2026, 11, 23, 9, 0)
    with pytest.raises(ErroDeNegocio) as erro:
        reservas.cancelar(db, usuario=cenario.ana,
                          reserva_id=reserva.reserva_id, agora=depois)
    assert "72 horas" in str(erro.value)
    reservas.cancelar(db, usuario=cenario.ana, reserva_id=reserva.reserva_id,
                      agora=no_limite)
    assert repo.obter_reserva(db, reserva.reserva_id)["status"] == "cancelada"


def test_ca07_2_sindico_cancela_depois_do_prazo_do_morador(db, cenario):
    reserva = pedir(db, cenario.ana, cenario.salao, date(2026, 11, 26))
    reservas.cancelar(db, usuario=cenario.sindico,
                      reserva_id=reserva.reserva_id,
                      agora=datetime(2026, 11, 26, 8, 0))
    assert repo.obter_reserva(db, reserva.reserva_id)["status"] == "cancelada"


def test_ca07_3_morador_nao_cancela_reserva_de_outra_unidade(db, cenario):
    reserva = pedir(db, cenario.ana, cenario.salao, em(10))
    with pytest.raises(NaoEncontrado):
        reservas.cancelar(db, usuario=cenario.beto,
                          reserva_id=reserva.reserva_id, agora=AGORA)
    assert repo.obter_reserva(db, reserva.reserva_id)["status"] == "confirmada"


def test_ca07_3_sindico_cancela_reserva_de_qualquer_unidade(db, cenario):
    reserva = pedir(db, cenario.ana, cenario.salao, em(10))
    reservas.cancelar(db, usuario=cenario.sindico,
                      reserva_id=reserva.reserva_id, agora=AGORA)
    assert repo.obter_reserva(db, reserva.reserva_id)["status"] == "cancelada"


def test_ca07_4_reserva_passada_ou_ja_cancelada_nao_e_cancelada(
        db, cenario, relogio):
    reserva = pedir(db, cenario.ana, cenario.salao, em(10))
    relogio.avancar(days=11)
    with pytest.raises(ErroDeNegocio):
        reservas.cancelar(db, usuario=cenario.sindico,
                          reserva_id=reserva.reserva_id, agora=relogio())
    outra = pedir(db, cenario.beto, cenario.salao, em(30))
    reservas.cancelar(db, usuario=cenario.beto, reserva_id=outra.reserva_id,
                      agora=AGORA)
    with pytest.raises(ErroDeNegocio):
        reservas.cancelar(db, usuario=cenario.beto,
                          reserva_id=outra.reserva_id, agora=AGORA)


# ------------------------------------------- reserva em nome de morador

def test_ca09_1_reserva_em_nome_segue_as_regras_da_unidade(db, cenario):
    pedir(db, cenario.ana, cenario.salao, em(10))
    em_nome = pedir(db, cenario.sindico, cenario.salao, em(12),
                    unidade_id=cenario.u101)
    assert regras_de(em_nome) == ["RN01"]
    assert pedir(db, cenario.sindico, cenario.salao, em(12),
                 unidade_id=cenario.u102).aceita


def test_ca09_2_reserva_fica_na_unidade_e_o_historico_mostra_o_sindico(
        db, cenario):
    resultado = pedir(db, cenario.sindico, cenario.salao, em(10),
                      unidade_id=cenario.u102)
    gravada = repo.obter_reserva(db, resultado.reserva_id)
    assert gravada["unidade"] == "102"
    assert gravada["solicitante"] == "Síndica"
    assert [r["id"] for r in reservas.listar(db, usuario=cenario.beto)] \
        == [resultado.reserva_id]
    assert repo.listar_auditoria(db, limite=1)[0]["usuario"] == "Síndica"


def test_ca09_1_morador_nao_reserva_para_outra_unidade(db, cenario):
    resultado = pedir(db, cenario.ana, cenario.salao, em(10),
                      unidade_id=cenario.u102)
    assert repo.obter_reserva(db, resultado.reserva_id)["unidade"] == "101"


# -------------------------------------------------- conferência (RN07)

def test_ca10_2_sindico_registra_taxa_termo_e_checklist(db, cenario):
    reserva = pedir(db, cenario.ana, cenario.salao, em(10))
    reservas.conferir(db, usuario=cenario.sindico,
                      reserva_id=reserva.reserva_id, taxa_paga=True,
                      termo_assinado=True, agora=AGORA)
    vista_pelo_morador = reservas.listar(db, usuario=cenario.ana)[0]
    assert vista_pelo_morador["taxa_paga"] == 1
    assert vista_pelo_morador["termo_assinado"] == 1


def test_ca10_3_morador_nao_altera_a_conferencia(db, cenario):
    reserva = pedir(db, cenario.ana, cenario.salao, em(10))
    with pytest.raises(SemPermissao):
        reservas.conferir(db, usuario=cenario.ana,
                          reserva_id=reserva.reserva_id, taxa_paga=True,
                          termo_assinado=True, agora=AGORA)
    assert repo.obter_reserva(db, reserva.reserva_id)["taxa_paga"] == 0


# ------------------------------------------------------------------ agenda

def agenda(db, cenario, usuario, area, ano=2026, mes=11):
    dias = reservas.agenda_do_mes(db, usuario=usuario,
                                  area=repo.obter_area(db, area), ano=ano,
                                  mes=mes, hoje=AGORA.date())
    return {d["data"]: d for d in dias}


def test_ca05_1_agenda_mostra_cada_dia_livre_ou_ocupado(db, cenario):
    pedir(db, cenario.ana, cenario.salao, em(10))      # 26/11
    dias = agenda(db, cenario, cenario.beto, cenario.salao)
    assert dias[em(10)]["situacao"] == "ocupado"
    assert dias[em(9)]["situacao"] == "livre"
    assert dias[em(11)]["situacao"] == "livre"


def test_ca05_2_morador_nao_ve_quem_reservou_e_o_sindico_ve(db, cenario):
    pedir(db, cenario.ana, cenario.salao, em(10))
    do_vizinho = agenda(db, cenario, cenario.beto, cenario.salao)[em(10)]
    da_sindica = agenda(db, cenario, cenario.sindico, cenario.salao)[em(10)]
    da_dona = agenda(db, cenario, cenario.ana, cenario.salao)[em(10)]
    assert do_vizinho["unidade"] is None and do_vizinho["minha"] is False
    assert da_sindica["unidade"] == "101"
    assert da_dona["minha"] is True


def test_ca08_5_vizinho_nao_sabe_que_a_reserva_aguarda(db, cenario):
    em_atraso(db, cenario, cenario.u101)
    pedir(db, cenario.ana, cenario.salao, em(10))
    do_vizinho = agenda(db, cenario, cenario.beto, cenario.salao)[em(10)]
    da_sindica = agenda(db, cenario, cenario.sindico, cenario.salao)[em(10)]
    assert do_vizinho["situacao"] == "ocupado"
    assert do_vizinho["aguardando"] is False and do_vizinho["unidade"] is None
    assert da_sindica["aguardando"] is True


def test_ca05_3_dias_perto_demais_nao_sao_reservaveis(db, cenario):
    dias = agenda(db, cenario, cenario.ana, cenario.salao)
    assert dias[em(1)]["reservavel"] is False
    assert dias[em(2)]["reservavel"] is True
    assert dias[em(-1)]["passado"] is True
    adiante = agenda(db, cenario, cenario.ana, cenario.salao, 2027, 6)
    assert adiante[date(2027, 6, 15)]["reservavel"] is True
