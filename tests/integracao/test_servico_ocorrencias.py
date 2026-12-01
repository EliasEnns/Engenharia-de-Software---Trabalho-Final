"""Testes de integração das ocorrências: serviço, regras e banco."""
import pytest

from solar.persistencia import repositorios as repo
from solar.servicos import ocorrencias
from solar.servicos.erros import ErroDeNegocio, NaoEncontrado, SemPermissao
from tests.conftest import AGORA


def abrir(db, usuario, titulo="Barulho depois das 22h",
          descricao="Som alto no andar de cima.", agora=AGORA, **extra):
    return ocorrencias.registrar(db, usuario=usuario, titulo=titulo,
                                 descricao=descricao, agora=agora, **extra)


def tratar(db, cenario, ocorrencia_id, agora, prioridade="media",
           estado="em_andamento", resposta=""):
    ocorrencias.tratar(db, usuario=cenario.sindico,
                       ocorrencia_id=ocorrencia_id, prioridade=prioridade,
                       novo_estado=estado, resposta=resposta, agora=agora)


def ver(db, usuario, ocorrencia_id, agora):
    return ocorrencias.obter(db, usuario=usuario,
                             ocorrencia_id=ocorrencia_id, agora=agora)


def test_ca11_1_ocorrencia_nasce_aberta_com_prioridade_media(db, cenario):
    numero = abrir(db, cenario.ana)
    gravada = ver(db, cenario.ana, numero, AGORA)
    assert gravada["estado"] == "aberta"
    assert gravada["prioridade"] == "media"
    assert gravada["aberta_em"] == "2026-11-16 10:00:00"
    assert gravada["unidade"] == "101"
    assert gravada["autor"] == "Ana do 101"


@pytest.mark.parametrize("titulo, descricao", [
    ("", "Texto"), ("Assunto", ""), ("   ", "   ")])
def test_ca11_2_assunto_ou_descricao_em_branco_e_recusado(
        db, cenario, titulo, descricao):
    with pytest.raises(ErroDeNegocio):
        abrir(db, cenario.ana, titulo=titulo, descricao=descricao)
    assert ocorrencias.listar(db, usuario=cenario.sindico, agora=AGORA) == []


def test_ca11_3_sindico_registra_em_nome_de_uma_unidade(db, cenario):
    numero = abrir(db, cenario.sindico, unidade_id=cenario.u102)
    gravada = ver(db, cenario.beto, numero, AGORA)
    assert gravada["unidade"] == "102"
    assert gravada["autor"] == "Síndica"


def test_ca11_3_morador_registra_so_para_a_propria_unidade(db, cenario):
    numero = abrir(db, cenario.ana, unidade_id=cenario.u102)
    assert ver(db, cenario.ana, numero, AGORA)["unidade"] == "101"


def test_ca12_1_morador_ve_estado_prazo_e_resposta(db, cenario, relogio):
    numero = abrir(db, cenario.ana)
    relogio.avancar(hours=5)
    tratar(db, cenario, numero, relogio(), prioridade="alta",
           resposta="Vou conversar com o morador de cima hoje.")
    vista = ver(db, cenario.ana, numero, relogio())
    assert vista["estado"] == "em_andamento"
    assert vista["prioridade"] == "alta"
    assert vista["resposta"] == "Vou conversar com o morador de cima hoje."
    assert vista["primeira_resposta_em"] == "2026-11-16 15:00:00"
    assert vista["limite_resposta"].isoformat(" ") == "2026-11-16 14:00:00"
    assert vista["respondida_fora_do_prazo"] is True


def test_ca12_2_morador_so_enxerga_ocorrencias_da_propria_unidade(
        db, cenario):
    da_ana = abrir(db, cenario.ana)
    do_beto = abrir(db, cenario.beto, titulo="Vaga ocupada")
    assert [o["id"] for o in ocorrencias.listar(
        db, usuario=cenario.ana, agora=AGORA)] == [da_ana]
    assert {o["id"] for o in ocorrencias.listar(
        db, usuario=cenario.sindico, agora=AGORA)} == {da_ana, do_beto}
    with pytest.raises(NaoEncontrado):
        ver(db, cenario.ana, do_beto, AGORA)


def test_ca13_2_ocorrencia_sem_resposta_atrasa_depois_do_prazo(
        db, cenario, relogio):
    numero = abrir(db, cenario.ana)                  # média: 72 horas
    relogio.avancar(hours=72)
    assert ver(db, cenario.sindico, numero, relogio())["atrasada"] is False
    relogio.avancar(minutes=1)
    assert ver(db, cenario.sindico, numero, relogio())["atrasada"] is True


def test_ca13_2_resposta_tira_a_ocorrencia_do_atraso(db, cenario, relogio):
    numero = abrir(db, cenario.ana)
    relogio.avancar(hours=80)
    tratar(db, cenario, numero, relogio(), resposta="Desculpe a demora.")
    vista = ver(db, cenario.sindico, numero, relogio())
    assert vista["atrasada"] is False


def test_ca13_5_resposta_fora_do_prazo_fica_marcada(db, cenario, relogio):
    numero = abrir(db, cenario.ana)
    relogio.avancar(hours=80)
    tratar(db, cenario, numero, relogio(), resposta="Desculpe a demora.")
    assert ver(db, cenario.ana, numero, relogio())[
        "respondida_fora_do_prazo"] is True


def test_ca13_2_mudar_estado_sem_responder_nao_para_o_prazo(
        db, cenario, relogio):
    numero = abrir(db, cenario.ana)
    tratar(db, cenario, numero, relogio(), estado="em_andamento")
    relogio.avancar(hours=73)
    assert ver(db, cenario.sindico, numero, relogio())["atrasada"] is True


def test_ca13_3_estado_so_avanca(db, cenario):
    numero = abrir(db, cenario.ana)
    tratar(db, cenario, numero, AGORA, estado="em_andamento")
    with pytest.raises(ErroDeNegocio):
        tratar(db, cenario, numero, AGORA, estado="aberta")
    tratar(db, cenario, numero, AGORA, estado="resolvida", resposta="Feito.")
    with pytest.raises(ErroDeNegocio):
        tratar(db, cenario, numero, AGORA, estado="em_andamento")
    assert ver(db, cenario.ana, numero, AGORA)["estado"] == "resolvida"


def test_ca13_4_nao_resolve_sem_resposta(db, cenario):
    numero = abrir(db, cenario.ana)
    with pytest.raises(ErroDeNegocio):
        tratar(db, cenario, numero, AGORA, estado="resolvida")
    assert ver(db, cenario.ana, numero, AGORA)["estado"] == "aberta"


def test_ca13_4_resolve_e_guarda_a_data(db, cenario, relogio):
    numero = abrir(db, cenario.ana)
    relogio.avancar(hours=2)
    tratar(db, cenario, numero, relogio(), estado="resolvida",
           resposta="O zelador trocou a lâmpada.")
    vista = ver(db, cenario.ana, numero, relogio())
    assert vista["resolvida_em"] == "2026-11-16 12:00:00"
    assert vista["primeira_resposta_em"] == "2026-11-16 12:00:00"


def test_ca13_6_morador_nao_trata_ocorrencia(db, cenario):
    numero = abrir(db, cenario.ana)
    with pytest.raises(SemPermissao):
        ocorrencias.tratar(db, usuario=cenario.ana, ocorrencia_id=numero,
                           prioridade="alta", novo_estado="resolvida",
                           resposta="Resolvi sozinha.", agora=AGORA)
    assert repo.obter_ocorrencia(db, numero)["estado"] == "aberta"


def test_ca11_2_assunto_tem_limite_de_tamanho_no_servidor(db, cenario):
    """Defeito D04: o limite de 120 caracteres valia só no navegador."""
    with pytest.raises(ErroDeNegocio):
        abrir(db, cenario.ana, titulo="x" * 121)
    assert abrir(db, cenario.ana, titulo="x" * 120)
