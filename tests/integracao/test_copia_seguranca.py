"""Testes de integração da cópia de segurança (RNF16)."""
from datetime import date

from solar.persistencia import banco, copia, repositorios as repo
from solar.servicos import mural
from tests.conftest import AGORA


def test_rnf16_copia_pode_ser_aberta_e_tem_os_mesmos_dados(
        app, db, cenario, tmp_path):
    mural.publicar(db, usuario=cenario.sindico, titulo="Aviso", texto="x",
                   agora=AGORA)
    destino = copia.copiar_banco(app.config["BANCO"], tmp_path / "copias",
                                 date(2026, 11, 16))
    assert destino.name == "solar-2026-11-16.db"
    restaurado = banco.conectar(str(destino))
    assert [u["identificacao"] for u in repo.listar_unidades(restaurado)] \
        == ["101", "102", "201"]
    assert repo.listar_comunicados(restaurado, cenario.ana["id"])[0][
        "titulo"] == "Aviso"
    assert len(repo.listar_auditoria(restaurado)) == 1
    restaurado.close()


def test_rnf16_copias_com_mais_de_trinta_dias_sao_apagadas(
        app, cenario, tmp_path):
    pasta = tmp_path / "copias"
    for dia in (date(2026, 10, 1), date(2026, 10, 17), date(2026, 11, 15)):
        copia.copiar_banco(app.config["BANCO"], pasta, dia)
    (pasta / "anotacoes.db").write_text("não é cópia")
    copia.copiar_banco(app.config["BANCO"], pasta, date(2026, 11, 16))
    assert sorted(a.name for a in pasta.iterdir()) == [
        "anotacoes.db", "solar-2026-10-17.db", "solar-2026-11-15.db",
        "solar-2026-11-16.db"]
