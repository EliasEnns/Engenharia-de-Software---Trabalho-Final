"""Testes de sistema: os fluxos completos pelo navegador simulado.

Aqui o sistema inteiro roda junto: rotas, sessão, serviços, regras e
banco. Cada teste faz o que um morador ou o síndico faria na tela.
"""
from datetime import timedelta

from solar.persistencia import repositorios as repo
from tests.conftest import SENHA, em, entrar, postar, texto, token

ANA = "ana@teste.local"
BETO = "beto@teste.local"
SINDICA = "sindico@teste.local"


def reservar(cliente, cenario, data, area=None, **extra):
    return postar(cliente, "/reservas/nova",
                  area=area or cenario.salao, data=data.isoformat(), **extra)


def agenda_de(cliente, cenario, data):
    return texto(cliente.get(f"/reservas/agenda?area={cenario.salao}"
                             f"&mes={data:%Y-%m}"))


# ------------------------------------------------------------------ acesso

def test_ca01_1_entrada_com_senha_certa_e_errada(cliente):
    errada = entrar(cliente, ANA, "senha-errada")
    assert errada.status_code == 401
    assert "E-mail ou senha incorretos" in texto(errada)
    assert cliente.get("/").status_code == 302

    certa = entrar(cliente, ANA)
    assert certa.status_code == 302
    inicio = cliente.get("/")
    assert inicio.status_code == 200
    assert "Olá, Ana do 101" in texto(inicio)


def test_ca01_2_sem_sessao_tudo_leva_a_tela_de_entrada(cliente):
    for endereco in ("/", "/reservas/", "/reservas/agenda", "/ocorrencias/",
                     "/mural/", "/cadastro/unidades", "/historico/",
                     "/historico/exportar.csv", "/nao-existe"):
        resposta = cliente.get(endereco)
        assert resposta.status_code == 302, endereco
        assert resposta.headers["Location"].endswith("/entrar"), endereco


def test_ca01_3_morador_nao_abre_tela_do_sindico(cliente):
    entrar(cliente, ANA)
    for endereco in ("/cadastro/unidades", "/cadastro/moradores",
                     "/cadastro/areas", "/historico/",
                     "/historico/exportar.csv"):
        resposta = cliente.get(endereco)
        assert resposta.status_code == 403, endereco
        assert "Acesso restrito" in texto(resposta)
    assert "Cadastro" not in texto(cliente.get("/"))


def test_ca01_3_morador_nao_executa_acao_do_sindico(cliente, cenario, db):
    entrar(cliente, ANA)
    assert postar(cliente, "/cadastro/unidades",
                  identificacao="999").status_code == 403
    assert postar(cliente, f"/cadastro/unidades/{cenario.u101}/inadimplencia",
                  inadimplente="0").status_code == 403
    assert postar(cliente, "/mural/", titulo="Vendo sofá",
                  texto="Tratar no 101").status_code == 403
    assert [u["identificacao"] for u in repo.listar_unidades(db)] \
        == ["101", "102", "201"]


def test_ca01_4_acesso_desativado_derruba_a_sessao(cliente, cenario):
    entrar(cliente, ANA)
    sindica = cliente.application.test_client()
    entrar(sindica, SINDICA)
    postar(sindica, f"/cadastro/moradores/{cenario.ana['id']}/acesso",
           ativo="0")
    assert cliente.get("/").status_code == 302          # sessão aberta cai
    assert entrar(cliente, ANA).status_code == 401      # e não entra mais


def test_ca01_5_troca_de_senha_pela_tela(cliente):
    entrar(cliente, ANA)
    postar(cliente, "/conta/senha", senha_atual=SENHA,
           nova_senha="nova-senha-boa")
    postar(cliente, "/sair")
    assert entrar(cliente, ANA, SENHA).status_code == 401
    assert entrar(cliente, ANA, "nova-senha-boa").status_code == 302


def test_rnf05_sessao_expira_e_o_cookie_e_protegido(cliente):
    resposta = entrar(cliente, ANA)
    cookie = resposta.headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie
    assert "Expires=" in cookie
    assert cliente.application.config["PERMANENT_SESSION_LIFETIME"] \
        == timedelta(minutes=30)


def test_rnf06_formulario_sem_token_e_recusado(cliente, cenario, db):
    entrar(cliente, ANA)
    sem_token = cliente.post("/reservas/nova", data={
        "area": cenario.salao, "data": em(10).isoformat()})
    token_errado = cliente.post("/reservas/nova", data={
        "area": cenario.salao, "data": em(10).isoformat(),
        "csrf": "0" * 32})
    assert sem_token.status_code == 400
    assert token_errado.status_code == 400
    assert repo.listar_reservas(db) == []


# ---------------------------------------------------------------- reservas

def test_ca06_1_morador_reserva_pela_agenda(cliente, cenario):
    entrar(cliente, ANA)
    link = f"data={em(10).isoformat()}"
    assert link in agenda_de(cliente, cenario, em(10))

    resposta = reservar(cliente, cenario, em(10))
    assert resposta.status_code == 302
    lista = texto(cliente.get("/reservas/"))
    assert "Reserva confirmada." in lista
    assert em(10).strftime("%d/%m/%Y") in lista
    assert "Taxa de R$ 220,00: a pagar na entrega da tag" in lista
    agenda = agenda_de(cliente, cenario, em(10))
    assert link not in agenda
    assert "Sua reserva" in agenda


def test_ca05_2_vizinho_ve_ocupado_sem_saber_por_quem(cliente, cenario):
    entrar(cliente, ANA)
    reservar(cliente, cenario, em(10))
    postar(cliente, "/sair")

    entrar(cliente, BETO)
    do_vizinho = agenda_de(cliente, cenario, em(10))
    assert ">Ocupado<" in do_vizinho
    assert "Unidade 101" not in do_vizinho
    assert "Ana" not in do_vizinho
    assert texto(cliente.get("/reservas/")).count("Confirmada") == 0
    postar(cliente, "/sair")

    entrar(cliente, SINDICA)
    assert "Unidade 101" in agenda_de(cliente, cenario, em(10))


def test_ca05_3_dia_perto_demais_nao_tem_link_de_reserva(cliente, cenario):
    entrar(cliente, ANA)
    agenda = agenda_de(cliente, cenario, em(1))
    assert f"data={em(1).isoformat()}" not in agenda
    assert f"data={em(2).isoformat()}" in agenda


def test_ca06_6_recusa_mostra_o_motivo_em_texto(cliente, cenario, db):
    entrar(cliente, BETO)
    reservar(cliente, cenario, em(10))
    postar(cliente, "/sair")
    entrar(cliente, ANA)
    reservar(cliente, cenario, em(12))
    resposta = reservar(cliente, cenario, em(10))
    pagina = texto(resposta)
    assert resposta.status_code == 200
    assert "A reserva não foi feita." in pagina
    assert "já tem uma reserva nesse mês" in pagina
    assert "já está reservado nesse dia" in pagina
    assert "(RN01)" in pagina and "(RN04)" in pagina
    assert len(repo.listar_reservas(db)) == 2


def test_ca06_3_pedido_para_amanha_e_recusado(cliente, cenario, db):
    entrar(cliente, ANA)
    pagina = texto(reservar(cliente, cenario, em(1)))
    assert "pelo menos 2 dias de antecedência" in pagina
    assert "(RN03)" in pagina
    assert repo.listar_reservas(db) == []


def test_ca06_4_segundo_pedido_para_o_mesmo_dia_e_recusado(cliente, cenario):
    entrar(cliente, ANA)
    reservar(cliente, cenario, em(10))
    postar(cliente, "/sair")
    entrar(cliente, BETO)
    pagina = texto(reservar(cliente, cenario, em(10)))
    assert "já está reservado nesse dia" in pagina
    assert "(RN04)" in pagina


def test_ca07_1_morador_cancela_e_o_dia_volta_para_a_agenda(
        cliente, cenario, db):
    entrar(cliente, ANA)
    reservar(cliente, cenario, em(10))
    numero = repo.listar_reservas(db)[0]["id"]
    postar(cliente, f"/reservas/{numero}/cancelar")
    lista = texto(cliente.get("/reservas/"))
    assert "O dia voltou a ficar livre na agenda." in lista
    assert "Cancelada" in lista
    assert f"data={em(10).isoformat()}" in agenda_de(cliente, cenario, em(10))


def test_ca07_2_cancelar_depois_do_prazo_orienta_falar_com_o_sindico(
        cliente, cenario, db, relogio):
    entrar(cliente, ANA)
    reservar(cliente, cenario, em(5))
    numero = repo.listar_reservas(db)[0]["id"]
    relogio.avancar(days=3)
    resposta = postar(cliente, f"/reservas/{numero}/cancelar")
    pagina = texto(cliente.get(resposta.headers["Location"]))
    assert "72 horas antes do dia reservado. Fale com o síndico." in pagina
    assert repo.obter_reserva(db, numero)["status"] == "confirmada"


def test_ca07_3_morador_nao_cancela_reserva_do_vizinho(cliente, cenario, db):
    entrar(cliente, ANA)
    reservar(cliente, cenario, em(10))
    numero = repo.listar_reservas(db)[0]["id"]
    postar(cliente, "/sair")
    entrar(cliente, BETO)
    assert postar(cliente, f"/reservas/{numero}/cancelar").status_code == 404
    assert repo.obter_reserva(db, numero)["status"] == "confirmada"


def test_ca08_1_unidade_em_atraso_ve_o_dia_guardado(cliente, cenario, db):
    repo.definir_inadimplencia(db, cenario.u101, True)
    db.commit()
    entrar(cliente, ANA)
    resposta = reservar(cliente, cenario, em(10))
    assert resposta.status_code == 302
    lista = texto(cliente.get("/reservas/"))
    assert "Pedido registrado e data guardada." in lista
    assert "Aguardando regularização" in lista
    assert "Taxa de R$ 220,00" not in lista


def test_ca08_2_marcar_em_dia_confirma_pela_tela(cliente, cenario, db):
    repo.definir_inadimplencia(db, cenario.u101, True)
    db.commit()
    entrar(cliente, ANA)
    reservar(cliente, cenario, em(10))
    postar(cliente, "/sair")

    entrar(cliente, SINDICA)
    painel = texto(cliente.get("/"))
    assert "Reservas aguardando regularização" in painel
    assert "unidade 101" in painel
    resposta = postar(cliente,
                      f"/cadastro/unidades/{cenario.u101}/inadimplencia",
                      inadimplente="0")
    pagina = texto(cliente.get(resposta.headers["Location"]))
    assert "1 reserva(s) que aguardavam foram confirmadas." in pagina
    assert repo.listar_reservas(db)[0]["status"] == "confirmada"
    assert "Confirmada após a regularização" in texto(
        cliente.get("/historico/"))


def test_ca08_5_vizinho_nao_sabe_que_a_reserva_aguarda(cliente, cenario, db):
    repo.definir_inadimplencia(db, cenario.u101, True)
    db.commit()
    entrar(cliente, ANA)
    reservar(cliente, cenario, em(10))
    postar(cliente, "/sair")
    entrar(cliente, BETO)
    agenda = agenda_de(cliente, cenario, em(10))
    assert ">Ocupado<" in agenda
    assert "aguardando" not in agenda.lower()
    postar(cliente, "/sair")
    entrar(cliente, SINDICA)
    assert "Unidade 101, aguardando regularização" in agenda_de(
        cliente, cenario, em(10))


def test_ca09_2_reserva_em_nome_aparece_para_o_morador(cliente, cenario):
    entrar(cliente, SINDICA)
    reservar(cliente, cenario, em(10), unidade=cenario.u101)
    postar(cliente, "/sair")
    entrar(cliente, ANA)
    assert em(10).strftime("%d/%m/%Y") in texto(cliente.get("/reservas/"))


def test_ca10_1_painel_do_sindico_lista_o_que_falta_conferir(
        cliente, cenario, db):
    entrar(cliente, ANA)
    reservar(cliente, cenario, em(10))
    numero = repo.listar_reservas(db)[0]["id"]
    postar(cliente, "/sair")

    entrar(cliente, SINDICA)
    painel = texto(cliente.get("/"))
    assert "Taxa de R$ 220,00 a receber" in painel
    assert "Termo e checklist não assinados" in painel

    postar(cliente, f"/reservas/{numero}/conferir", taxa_paga="on",
           termo_assinado="on")
    painel = texto(cliente.get("/"))
    assert "Tudo conferido." in painel
    postar(cliente, "/sair")

    entrar(cliente, ANA)
    lista = texto(cliente.get("/reservas/"))
    assert "Taxa de R$ 220,00: recebida" in lista
    assert "Termo e checklist assinados" in lista


def test_ca10_3_morador_nao_marca_conferencia(cliente, cenario, db):
    entrar(cliente, ANA)
    reservar(cliente, cenario, em(10))
    numero = repo.listar_reservas(db)[0]["id"]
    resposta = postar(cliente, f"/reservas/{numero}/conferir", taxa_paga="on")
    assert resposta.status_code == 403
    assert repo.obter_reserva(db, numero)["taxa_paga"] == 0


def test_ca04_2_atraso_nao_aparece_para_moradores(cliente, cenario, db):
    repo.definir_inadimplencia(db, cenario.u102, True)
    db.commit()
    entrar(cliente, ANA)
    for endereco in ("/", "/reservas/", "/reservas/agenda", "/reservas/nova",
                     "/ocorrencias/", "/mural/"):
        pagina = texto(cliente.get(endereco))
        assert "nadimplente" not in pagina, endereco
        assert "Unidades em atraso" not in pagina, endereco
        assert "102" not in pagina, endereco
    postar(cliente, "/sair")
    entrar(cliente, SINDICA)
    assert "Unidades em atraso" in texto(cliente.get("/"))


def test_ca03_1_sindico_cadastra_area_pela_tela(cliente, cenario, db):
    entrar(cliente, SINDICA)
    postar(cliente, "/cadastro/areas", nome="Espaço gourmet", taxa="220,00")
    area = [a for a in repo.listar_areas(db) if a["nome"] == "Espaço gourmet"]
    assert area and area[0]["taxa_centavos"] == 22000
    postar(cliente, "/sair")
    entrar(cliente, ANA)
    assert "Espaço gourmet" in texto(cliente.get("/reservas/agenda"))


def test_ca02_1_sindico_cadastra_unidade_e_morador_pela_tela(
        cliente, cenario, db):
    entrar(cliente, SINDICA)
    postar(cliente, "/cadastro/unidades", identificacao="301")
    repetida = postar(cliente, "/cadastro/unidades", identificacao="301")
    assert "Já existe uma unidade" in texto(cliente.get(
        repetida.headers["Location"]))
    nova = [u for u in repo.listar_unidades(db)
            if u["identificacao"] == "301"][0]
    postar(cliente, "/cadastro/moradores", nome="Dora do 301",
           email="dora@teste.local", senha="senha-inicial", perfil="morador",
           unidade=nova["id"])
    postar(cliente, "/sair")
    assert entrar(cliente, "dora@teste.local",
                  "senha-inicial").status_code == 302
    assert "Olá, Dora do 301" in texto(cliente.get("/"))


# ------------------------------------------------------------- ocorrências

def test_ca12_1_ciclo_completo_de_uma_ocorrencia(cliente, cenario, db):
    entrar(cliente, ANA)
    criada = postar(cliente, "/ocorrencias/nova", titulo="Portão não fecha",
                    descricao="O portão da garagem fica aberto.")
    endereco = criada.headers["Location"]
    pagina = texto(cliente.get(endereco))
    assert "Aberta" in pagina and "Prioridade média" in pagina
    assert "Ainda sem resposta." in pagina
    assert "Tratar ocorrência" not in pagina          # só o síndico trata
    postar(cliente, "/sair")

    entrar(cliente, SINDICA)
    assert "Portão não fecha" in texto(cliente.get("/ocorrencias/"))
    postar(cliente, endereco + "/tratar", prioridade="alta",
           estado="em_andamento",
           resposta="A empresa de manutenção vem amanhã.")
    postar(cliente, "/sair")

    entrar(cliente, ANA)
    pagina = texto(cliente.get(endereco))
    assert "Em andamento" in pagina and "Prioridade alta" in pagina
    assert "A empresa de manutenção vem amanhã." in pagina


def test_ca12_2_vizinho_nao_ve_nem_abre_a_ocorrencia(cliente, cenario):
    entrar(cliente, ANA)
    criada = postar(cliente, "/ocorrencias/nova",
                    titulo="Barulho no 102",
                    descricao="Som alto depois das 22h.")
    endereco = criada.headers["Location"]
    postar(cliente, "/sair")

    entrar(cliente, BETO)
    assert "Barulho no 102" not in texto(cliente.get("/ocorrencias/"))
    assert "Barulho no 102" not in texto(cliente.get("/"))
    assert cliente.get(endereco).status_code == 404
    assert cliente.get("/ocorrencias/9999").status_code == 404


def test_ca13_2_atrasada_aparece_primeiro_para_o_sindico(
        cliente, cenario, relogio):
    entrar(cliente, ANA)
    postar(cliente, "/ocorrencias/nova", titulo="Goteira antiga",
           descricao="Na garagem.")
    relogio.avancar(hours=80)
    postar(cliente, "/ocorrencias/nova", titulo="Lâmpada recente",
           descricao="No corredor.")
    postar(cliente, "/sair")

    entrar(cliente, SINDICA)
    painel = texto(cliente.get("/"))
    assert "1 ocorrência com prazo de resposta vencido" in painel
    lista = texto(cliente.get("/ocorrencias/"))
    assert lista.index("Goteira antiga") < lista.index("Lâmpada recente")
    assert lista.count("Atrasada") == 1


def test_ca13_4_resolver_sem_resposta_mostra_o_erro(cliente, cenario):
    entrar(cliente, ANA)
    criada = postar(cliente, "/ocorrencias/nova", titulo="Goteira",
                    descricao="Na garagem.")
    endereco = criada.headers["Location"]
    postar(cliente, "/sair")
    entrar(cliente, SINDICA)
    resposta = postar(cliente, endereco + "/tratar", prioridade="media",
                      estado="resolvida", resposta="")
    pagina = texto(cliente.get(resposta.headers["Location"]))
    assert "Para resolver é preciso registrar a resposta" in pagina
    assert "Tratar ocorrência" in pagina


def test_ca13_6_morador_nao_trata_pela_tela(cliente, cenario, db):
    entrar(cliente, ANA)
    criada = postar(cliente, "/ocorrencias/nova", titulo="Goteira",
                    descricao="Na garagem.")
    resposta = postar(cliente, criada.headers["Location"] + "/tratar",
                      prioridade="alta", estado="resolvida",
                      resposta="Resolvi sozinha.")
    assert resposta.status_code == 403
    assert repo.listar_ocorrencias(db)[0]["estado"] == "aberta"


# ------------------------------------------------------- mural e histórico

def test_ca14_1_comunicado_do_sindico_chega_ao_morador(cliente, cenario):
    entrar(cliente, SINDICA)
    postar(cliente, "/mural/", titulo="Limpeza da caixa d'água",
           texto="Quinta-feira, das 8h às 12h.")
    postar(cliente, "/sair")
    entrar(cliente, ANA)
    mural = texto(cliente.get("/mural/"))
    assert "Limpeza da caixa d&#39;água" in mural
    assert "Quinta-feira, das 8h às 12h." in mural
    assert "Publicar comunicado" not in mural


def test_ca15_2_tres_ultimos_comunicados_na_pagina_inicial(cliente, cenario,
                                                          relogio):
    entrar(cliente, SINDICA)
    for titulo in ("Aviso um", "Aviso dois", "Aviso três", "Aviso quatro"):
        postar(cliente, "/mural/", titulo=titulo, texto="Texto.")
        relogio.avancar(hours=1)
    postar(cliente, "/sair")
    entrar(cliente, ANA)
    inicio = texto(cliente.get("/"))
    assert "Aviso um" not in inicio
    assert (inicio.index("Aviso quatro") < inicio.index("Aviso três")
            < inicio.index("Aviso dois"))
    assert "Aviso um" in texto(cliente.get("/mural/"))


def test_ca17_1_pagina_inicial_avisa_os_comunicados_nao_lidos(cliente,
                                                               cenario):
    entrar(cliente, SINDICA)
    postar(cliente, "/mural/", titulo="Assembleia geral", texto="Dia 15.")
    postar(cliente, "/mural/", titulo="Limpeza da caixa", texto="Quinta.")
    postar(cliente, "/sair")
    entrar(cliente, ANA)
    inicio = texto(cliente.get("/"))
    assert "2 não lidos: abrir mural" in inicio
    assert inicio.count(">Novo<") == 2


def test_ca17_2_abrir_o_mural_marca_como_lido(cliente, cenario):
    entrar(cliente, SINDICA)
    postar(cliente, "/mural/", titulo="Assembleia geral", texto="Dia 15.")
    postar(cliente, "/sair")
    entrar(cliente, ANA)
    assert ">Novo<" in texto(cliente.get("/mural/"))   # destaca uma vez
    assert ">Novo<" not in texto(cliente.get("/mural/"))
    inicio = texto(cliente.get("/"))
    assert "não lido" not in inicio and "Ver mural" in inicio


def test_ca14_3_sindico_ve_quantos_moradores_leram(cliente, cenario):
    entrar(cliente, SINDICA)
    postar(cliente, "/mural/", titulo="Assembleia geral", texto="Dia 15.")
    assert "lido por 0 de 2 moradores" in texto(cliente.get("/mural/"))
    postar(cliente, "/sair")
    entrar(cliente, ANA)
    mural = texto(cliente.get("/mural/"))
    assert "lido por" not in mural          # morador não vê a contagem
    postar(cliente, "/sair")
    entrar(cliente, SINDICA)
    assert "lido por 1 de 2 moradores" in texto(cliente.get("/mural/"))


def test_ca16_3_sindico_exporta_o_historico_em_csv(cliente, cenario):
    entrar(cliente, ANA)
    reservar(cliente, cenario, em(10))
    postar(cliente, "/sair")
    entrar(cliente, SINDICA)
    resposta = cliente.get("/historico/exportar.csv")
    assert resposta.status_code == 200
    assert resposta.mimetype == "text/csv"
    assert "attachment" in resposta.headers["Content-Disposition"]
    linhas = texto(resposta).lstrip("﻿").splitlines()
    assert linhas[0] == "quando;usuario;acao;entidade;entidade_id;detalhe"
    assert "Ana do 101;reserva.confirmada;reserva" in linhas[1]


def test_rnf14_paginas_nao_dependem_de_javascript(cliente, cenario):
    entrar(cliente, SINDICA)
    for endereco in ("/", "/reservas/", "/reservas/agenda", "/reservas/nova",
                     "/ocorrencias/", "/ocorrencias/nova", "/mural/",
                     "/cadastro/unidades", "/cadastro/moradores",
                     "/cadastro/areas", "/historico/", "/conta/senha"):
        pagina = cliente.get(endereco)
        assert pagina.status_code == 200, endereco
        assert "<script" not in texto(pagina), endereco
        assert 'name="viewport"' in texto(pagina), endereco


def test_comandos_de_terminal_criam_banco_e_demonstracao(app):
    executor = app.test_cli_runner()
    assert "Banco pronto" in executor.invoke(args=["init-db"]).output
    saida = executor.invoke(args=["popular-demo"])
    assert saida.exit_code == 0, saida.output
    assert "sindico@solar.local" in saida.output
    cliente = app.test_client()
    assert entrar(cliente, "sindico@solar.local",
                  "solar1234").status_code == 302
    painel = texto(cliente.get("/"))
    assert "ocorrência com prazo de resposta vencido" in painel
    assert "Unidades em atraso" in painel
    assert "Reservas aguardando regularização" in painel
    repetida = executor.invoke(args=["popular-demo"])
    assert repetida.exit_code != 0


def test_ca05_1_agenda_com_mes_absurdo_volta_para_o_mes_atual(cliente,
                                                             cenario):
    """Defeito D03: mês fora de faixa derrubava a página com erro 500."""
    entrar(cliente, ANA)
    for mes in ("0001-01", "9999-12", "2026-13", "abc", "2026"):
        resposta = cliente.get(f"/reservas/agenda?mes={mes}")
        assert resposta.status_code == 200, mes
        assert "Novembro de 2026" in texto(resposta), mes


def test_rnf04_texto_digitado_nao_vira_codigo_na_pagina(cliente, cenario):
    entrar(cliente, ANA)
    criada = postar(cliente, "/ocorrencias/nova",
                    titulo="<script>alert(1)</script>",
                    descricao="<img src=x onerror=alert(1)>")
    pagina = texto(cliente.get(criada.headers["Location"]))
    assert "<script>alert(1)</script>" not in pagina
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in pagina
    assert "<img src=x" not in pagina
