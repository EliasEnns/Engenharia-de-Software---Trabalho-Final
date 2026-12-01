"""Teste de sistema de desempenho (RNF01 e RNF02).

Carrega o volume de um condomínio grande depois de alguns anos de uso
e mede o tempo de resposta das telas mais pesadas, vistas pelo síndico,
que é quem enxerga todos os dados.
"""
import time
from datetime import timedelta

from solar.persistencia import repositorios as repo
from tests.conftest import AGORA, HOJE, SENHA_HASH, entrar, postar

UNIDADES = 100
RESERVAS = 2000
OCORRENCIAS = 1000
COMUNICADOS = 200
LIMITE_SEGUNDOS = 1.0


def carregar_volume(db):
    unidades = [repo.criar_unidade(db, f"{andar}{numero:02d}")
                for andar in range(1, 11) for numero in range(1, 11)]
    sindico = repo.criar_usuario(db, "Síndica", "sindico@teste.local",
                                 SENHA_HASH, "sindico", unidades[0])
    areas = [repo.criar_area(db, f"Área {n}", 22000) for n in range(4)]
    # Uma reserva por área e por dia: 1.800 passadas e 200 futuras.
    combinacoes = [(dia, area) for dia in range(-450, 50) for area in areas]
    assert len(combinacoes) == RESERVAS
    for indice, (dia, area) in enumerate(combinacoes):
        repo.inserir_reserva(
            db, area_id=area, unidade_id=unidades[indice % UNIDADES],
            data=HOJE + timedelta(days=dia), status="confirmada",
            valor_taxa_centavos=22000, solicitada_por=sindico,
            criada_em=AGORA)
    for indice in range(OCORRENCIAS):
        repo.inserir_ocorrencia(
            db, unidade_id=unidades[indice % UNIDADES],
            registrada_por=sindico, titulo=f"Ocorrência {indice}",
            descricao="Descrição de teste.", prioridade="media",
            aberta_em=AGORA - timedelta(hours=indice))
    for indice in range(COMUNICADOS):
        repo.inserir_comunicado(db, f"Comunicado {indice}", "Texto.",
                                sindico, AGORA - timedelta(days=indice))
    db.commit()
    return areas


def test_rnf01_rnf02_telas_respondem_em_ate_um_segundo(app, db, capsys):
    areas = carregar_volume(db)
    cliente = app.test_client()
    entrar(cliente, "sindico@teste.local")

    def medir(nome, acao):
        tempos = []
        for _ in range(5):
            inicio = time.perf_counter()
            resposta = acao()
            tempos.append(time.perf_counter() - inicio)
            assert resposta.status_code in (200, 302), nome
        return nome, max(tempos)

    medidas = [
        medir("Página inicial", lambda: cliente.get("/")),
        medir("Agenda do mês", lambda: cliente.get("/reservas/agenda")),
        medir("Lista de reservas", lambda: cliente.get("/reservas/")),
        medir("Lista de ocorrências", lambda: cliente.get("/ocorrencias/")),
        medir("Mural", lambda: cliente.get("/mural/")),
        medir("Histórico", lambda: cliente.get("/historico/")),
    ]
    pedidos = iter(range(5))
    def pedir():
        n = next(pedidos)
        return postar(cliente, "/reservas/nova", area=areas[0], unidade=n + 1,
                      data=(HOJE + timedelta(days=60 + n)).isoformat())
    medidas.append(medir("Pedido de reserva", pedir))

    with capsys.disabled():
        print("\nDesempenho com %d unidades, %d reservas, %d ocorrências:"
              % (UNIDADES, RESERVAS, OCORRENCIAS))
        for nome, pior in medidas:
            print(f"  {nome:22s} pior de 5: {pior * 1000:6.0f} ms")
    for nome, pior in medidas:
        assert pior < LIMITE_SEGUNDOS, f"{nome}: {pior:.2f} s"
