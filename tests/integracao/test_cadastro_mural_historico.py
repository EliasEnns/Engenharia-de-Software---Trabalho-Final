"""Testes de integração do cadastro, do mural e do histórico."""
import csv
import io
import sqlite3
from datetime import timedelta

import pytest

from solar.persistencia import repositorios as repo
from solar.servicos import (auditoria, autenticacao, cadastro, mural,
                            ocorrencias, reservas)
from solar.servicos.erros import ErroDeNegocio, SemPermissao
from tests.conftest import AGORA, SENHA, em


# ---------------------------------------------------------------- cadastro

def test_ca02_1_unidade_nova_aparece_e_repetida_e_recusada(db, cenario):
    cadastro.criar_unidade(db, usuario=cenario.sindico, identificacao="301",
                           agora=AGORA)
    assert "301" in [u["identificacao"] for u in repo.listar_unidades(db)]
    with pytest.raises(ErroDeNegocio):
        cadastro.criar_unidade(db, usuario=cenario.sindico,
                               identificacao="301", agora=AGORA)


def novo_morador(db, cenario, **mudancas):
    dados = dict(nome="Caio do 102", email="caio@teste.local",
                 senha="senha-inicial", perfil="morador",
                 unidade_id=cenario.u102)
    dados.update(mudancas)
    return cadastro.criar_usuario(db, usuario=cenario.sindico, agora=AGORA,
                                  **dados)


def test_ca02_2_morador_precisa_de_unidade(db, cenario):
    with pytest.raises(ErroDeNegocio):
        novo_morador(db, cenario, unidade_id=None)


def test_ca02_2_email_repetido_e_recusado(db, cenario):
    novo_morador(db, cenario)
    with pytest.raises(ErroDeNegocio):
        novo_morador(db, cenario, nome="Outro Caio")


def test_ca02_3_senha_curta_e_recusada(db, cenario):
    with pytest.raises(ErroDeNegocio):
        novo_morador(db, cenario, senha="1234567")


def test_ca02_3_senha_e_guardada_so_como_hash(db, cenario):
    novo_id = novo_morador(db, cenario)
    gravado = repo.obter_usuario(db, novo_id)
    assert "senha-inicial" not in gravado["senha_hash"]
    assert autenticacao.autenticar(db, "caio@teste.local", "senha-inicial")
    assert autenticacao.autenticar(db, "caio@teste.local", "errada") is None


def test_ca02_1_morador_nao_cadastra(db, cenario):
    with pytest.raises(SemPermissao):
        cadastro.criar_unidade(db, usuario=cenario.ana, identificacao="999",
                               agora=AGORA)
    with pytest.raises(SemPermissao):
        cadastro.definir_inadimplencia(db, usuario=cenario.ana,
                                       unidade_id=cenario.u101,
                                       inadimplente=False, agora=AGORA)


def test_ca01_4_usuario_desativado_nao_entra(db, cenario):
    assert autenticacao.autenticar(db, "ana@teste.local", SENHA)
    cadastro.definir_usuario_ativo(db, usuario=cenario.sindico,
                                   usuario_id=cenario.ana["id"], ativo=False,
                                   agora=AGORA)
    assert autenticacao.autenticar(db, "ana@teste.local", SENHA) is None


def test_sindico_nao_desativa_o_proprio_acesso(db, cenario):
    with pytest.raises(ErroDeNegocio):
        cadastro.definir_usuario_ativo(db, usuario=cenario.sindico,
                                       usuario_id=cenario.sindico["id"],
                                       ativo=False, agora=AGORA)


def test_ca01_5_troca_de_senha_exige_a_senha_atual(db, cenario):
    with pytest.raises(ErroDeNegocio):
        cadastro.trocar_senha(db, usuario=cenario.ana, senha_atual="errada",
                              nova_senha="nova-senha-boa")
    with pytest.raises(ErroDeNegocio):
        cadastro.trocar_senha(db, usuario=cenario.ana, senha_atual=SENHA,
                              nova_senha="curta")
    cadastro.trocar_senha(db, usuario=cenario.ana, senha_atual=SENHA,
                          nova_senha="nova-senha-boa")
    assert autenticacao.autenticar(db, "ana@teste.local", "nova-senha-boa")
    assert autenticacao.autenticar(db, "ana@teste.local", SENHA) is None


def test_ca03_1_area_nova_com_taxa(db, cenario):
    area_id = cadastro.criar_area(db, usuario=cenario.sindico,
                                  nome="Espaço gourmet", taxa_centavos=22000,
                                  agora=AGORA)
    area = repo.obter_area(db, area_id)
    assert (area["taxa_centavos"], area["ativa"]) == (22000, 1)
    assert area_id in [a["id"] for a in repo.listar_areas(
        db, somente_ativas=True)]
    with pytest.raises(ErroDeNegocio):
        cadastro.criar_area(db, usuario=cenario.sindico,
                            nome="Espaço gourmet", taxa_centavos=0,
                            agora=AGORA)


def test_ca04_1_atraso_marcado_pelo_sindico_vale_no_proximo_pedido(db,
                                                                   cenario):
    def pedir(dias):
        return reservas.solicitar(db, usuario=cenario.ana,
                                  area_id=cenario.salao, data=em(dias),
                                  agora=AGORA)

    cadastro.definir_inadimplencia(db, usuario=cenario.sindico,
                                   unidade_id=cenario.u101,
                                   inadimplente=True, agora=AGORA)
    assert pedir(10).aguardando
    cadastro.definir_inadimplencia(db, usuario=cenario.sindico,
                                   unidade_id=cenario.u101,
                                   inadimplente=False, agora=AGORA)
    assert pedir(40).status == "confirmada"
    with pytest.raises(SemPermissao):
        cadastro.definir_inadimplencia(db, usuario=cenario.ana,
                                       unidade_id=cenario.u101,
                                       inadimplente=True, agora=AGORA)


# ------------------------------------------------------------------- mural

def test_ca14_1_comunicado_publicado_fica_no_topo(db, cenario):
    mural.publicar(db, usuario=cenario.sindico, titulo="Antigo",
                   texto="Primeiro aviso.", agora=AGORA)
    mural.publicar(db, usuario=cenario.sindico, titulo="Novo",
                   texto="Segundo aviso.", agora=AGORA + timedelta(hours=1))
    primeiro = mural.listar(db, usuario=cenario.ana)[0]
    assert primeiro["titulo"] == "Novo"
    assert primeiro["autor"] == "Síndica"
    assert primeiro["publicado_em"] == "2026-11-16 11:00:00"


def test_ca14_1_comunicado_sem_titulo_ou_texto_e_recusado(db, cenario):
    with pytest.raises(ErroDeNegocio):
        mural.publicar(db, usuario=cenario.sindico, titulo=" ", texto="x",
                       agora=AGORA)


def test_ca14_2_morador_nao_publica(db, cenario):
    with pytest.raises(SemPermissao):
        mural.publicar(db, usuario=cenario.ana, titulo="Vendo sofá",
                       texto="Tratar no 101.", agora=AGORA)
    assert mural.listar(db, usuario=cenario.ana) == []


def test_ca14_3_sindico_ve_quantos_moradores_leram(db, cenario):
    mural.publicar(db, usuario=cenario.sindico, titulo="Assembleia",
                   texto="Dia 15, às 19h30.", agora=AGORA)
    assert mural.total_moradores(db) == 2
    assert mural.listar(db, usuario=cenario.sindico)[0]["leituras"] == 0
    mural.marcar_lidos(db, usuario=cenario.ana, agora=AGORA)
    mural.marcar_lidos(db, usuario=cenario.ana, agora=AGORA)   # sem duplicar
    assert mural.listar(db, usuario=cenario.sindico)[0]["leituras"] == 1
    mural.marcar_lidos(db, usuario=cenario.beto, agora=AGORA)
    assert mural.listar(db, usuario=cenario.sindico)[0]["leituras"] == 2


def test_ca15_1_mural_lista_do_mais_novo_para_o_mais_antigo(db, cenario):
    for dia, titulo in enumerate(["A", "B", "C", "D"]):
        mural.publicar(db, usuario=cenario.sindico, titulo=titulo, texto="x",
                       agora=AGORA + timedelta(days=dia))
    assert [c["titulo"] for c in mural.listar(db, usuario=cenario.ana)] \
        == ["D", "C", "B", "A"]
    assert [c["titulo"] for c in mural.listar(db, usuario=cenario.ana,
                                               limite=3)] == ["D", "C", "B"]


def test_ca17_1_comunicados_novos_contam_como_nao_lidos(db, cenario):
    mural.publicar(db, usuario=cenario.sindico, titulo="A", texto="x",
                   agora=AGORA)
    mural.publicar(db, usuario=cenario.sindico, titulo="B", texto="x",
                   agora=AGORA)
    assert mural.nao_lidos(db, usuario=cenario.ana) == 2
    assert [c["lido"] for c in mural.listar(db, usuario=cenario.ana)] \
        == [0, 0]
    # Quem publicou já leu.
    assert mural.nao_lidos(db, usuario=cenario.sindico) == 0


def test_ca17_2_abrir_o_mural_marca_tudo_como_lido_so_para_quem_abriu(
        db, cenario):
    mural.publicar(db, usuario=cenario.sindico, titulo="A", texto="x",
                   agora=AGORA)
    mural.marcar_lidos(db, usuario=cenario.ana, agora=AGORA)
    assert mural.nao_lidos(db, usuario=cenario.ana) == 0
    assert mural.nao_lidos(db, usuario=cenario.beto) == 1
    mural.publicar(db, usuario=cenario.sindico, titulo="B", texto="x",
                   agora=AGORA + timedelta(hours=1))
    assert mural.nao_lidos(db, usuario=cenario.ana) == 1


# --------------------------------------------------------------- histórico

def movimentar(db, cenario):
    """Passa por todas as ações que precisam deixar registro."""
    cadastro.definir_inadimplencia(db, usuario=cenario.sindico,
                                   unidade_id=cenario.u102,
                                   inadimplente=True, agora=AGORA)
    reservas.solicitar(db, usuario=cenario.beto, area_id=cenario.salao,
                       data=em(10), agora=AGORA)
    cadastro.definir_inadimplencia(db, usuario=cenario.sindico,
                                   unidade_id=cenario.u102,
                                   inadimplente=False, agora=AGORA)
    reservas.solicitar(db, usuario=cenario.ana, area_id=cenario.salao,
                       data=em(10), agora=AGORA)
    feita = reservas.solicitar(db, usuario=cenario.ana,
                               area_id=cenario.outra_area, data=em(10),
                               agora=AGORA)
    reservas.conferir(db, usuario=cenario.sindico,
                      reserva_id=feita.reserva_id, taxa_paga=True,
                      termo_assinado=False, agora=AGORA)
    reservas.cancelar(db, usuario=cenario.ana, reserva_id=feita.reserva_id,
                      agora=AGORA)
    numero = ocorrencias.registrar(db, usuario=cenario.ana, titulo="Goteira",
                                   descricao="Na garagem.", agora=AGORA)
    ocorrencias.tratar(db, usuario=cenario.sindico, ocorrencia_id=numero,
                       prioridade="alta", novo_estado="resolvida",
                       resposta="Telhado consertado.", agora=AGORA)
    mural.publicar(db, usuario=cenario.sindico, titulo="Aviso", texto="x",
                   agora=AGORA)


ACOES = ["unidade.inadimplencia", "reserva.aguardando",
         "unidade.inadimplencia", "reserva.confirmada", "reserva.recusada",
         "reserva.confirmada", "reserva.conferida", "reserva.cancelada",
         "ocorrencia.registrada", "ocorrencia.tratada",
         "comunicado.publicado"]


def test_ca16_1_cada_acao_gera_registro_com_data_e_autor(db, cenario):
    movimentar(db, cenario)
    registros = list(reversed(auditoria.listar(db, usuario=cenario.sindico)))
    assert [r["acao"] for r in registros] == ACOES
    assert all(r["quando"] == "2026-11-16 10:00:00" for r in registros)
    assert [r["usuario"] for r in registros][:5] == [
        "Síndica", "Beto do 102", "Síndica", "Síndica", "Ana do 101"]


def test_ca16_2_registro_do_historico_nao_e_alterado_nem_apagado(db, cenario):
    movimentar(db, cenario)
    with pytest.raises(sqlite3.DatabaseError):
        db.execute("UPDATE auditoria SET detalhe = 'apagado'")
    with pytest.raises(sqlite3.DatabaseError):
        db.execute("DELETE FROM auditoria")
    assert len(auditoria.listar(db, usuario=cenario.sindico)) == len(ACOES)


def test_ca16_3_exportacao_traz_tudo_do_mais_antigo_ao_mais_novo(db, cenario):
    movimentar(db, cenario)
    linhas = list(csv.reader(
        io.StringIO(auditoria.exportar_csv(db, usuario=cenario.sindico)),
        delimiter=";"))
    assert linhas[0] == ["quando", "usuario", "acao", "entidade",
                         "entidade_id", "detalhe"]
    assert len(linhas) == 1 + len(ACOES)
    assert linhas[1][2] == "unidade.inadimplencia"
    assert linhas[-1][2] == "comunicado.publicado"
    assert "regularização" in linhas[4][5]


def test_ca16_4_morador_nao_acessa_o_historico(db, cenario):
    with pytest.raises(SemPermissao):
        auditoria.listar(db, usuario=cenario.ana)
    with pytest.raises(SemPermissao):
        auditoria.exportar_csv(db, usuario=cenario.ana)


def test_ca14_1_titulo_do_comunicado_tem_limite_no_servidor(db, cenario):
    """Defeito D04, no mural."""
    with pytest.raises(ErroDeNegocio):
        mural.publicar(db, usuario=cenario.sindico, titulo="x" * 121,
                       texto="x", agora=AGORA)


def test_ca16_3_exportacao_neutraliza_formula_de_planilha(db, cenario):
    """Defeito D06: texto digitado por morador não vira fórmula no Excel."""
    ocorrencias.registrar(db, usuario=cenario.ana, titulo="=1+1",
                          descricao="Teste.", agora=AGORA)
    linhas = list(csv.reader(
        io.StringIO(auditoria.exportar_csv(db, usuario=cenario.sindico)),
        delimiter=";"))
    assert linhas[1][5] == "'=1+1"
