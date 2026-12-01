"""Comandos de terminal: criar o banco, o primeiro síndico e dados de teste.

Uso:
    flask --app solar init-db
    flask --app solar criar-sindico
    flask --app solar popular-demo
    flask --app solar copia-seguranca
"""
from datetime import datetime, timedelta

import click
from werkzeug.security import generate_password_hash

from .persistencia import banco, copia, repositorios as repo
from .servicos import cadastro, mural, ocorrencias, reservas

SENHA_DEMO = "solar1234"


def registrar(app):
    def abrir():
        db = banco.conectar(app.config["BANCO"])
        banco.criar_esquema(db)
        return db

    @app.cli.command("init-db")
    def init_db():
        """Cria as tabelas no banco, se ainda não existirem."""
        abrir().close()
        click.echo(f"Banco pronto em {app.config['BANCO']}.")

    @app.cli.command("criar-sindico")
    @click.option("--nome", prompt="Nome")
    @click.option("--email", prompt="E-mail")
    @click.password_option("--senha", prompt="Senha")
    def criar_sindico(nome, email, senha):
        """Cadastra o primeiro síndico, que depois cadastra o resto."""
        db = abrir()
        repo.criar_usuario(db, nome.strip(), email.strip().lower(),
                           generate_password_hash(senha), "sindico", None)
        db.commit()
        click.echo("Síndico cadastrado.")

    @app.cli.command("copia-seguranca")
    @click.option("--pasta", default="copias", show_default=True)
    def copia_seguranca(pasta):
        """Copia o banco para a pasta e apaga cópias com mais de 30 dias."""
        destino = copia.copiar_banco(app.config["BANCO"], pasta,
                                     app.config["RELOGIO"]().date())
        click.echo(f"Cópia gravada em {destino}.")

    @app.cli.command("popular-demo")
    def popular_demo():
        """Preenche um banco vazio com dados fictícios para demonstração."""
        db = abrir()
        if repo.listar_unidades(db):
            raise click.ClickException(
                "O banco já tem dados. Use um arquivo novo para a demo.")
        popular(db, app.config["RELOGIO"]())
        click.echo("Dados de demonstração criados.")
        click.echo(f"  Síndico: sindico@solar.local  senha: {SENHA_DEMO}")
        click.echo(f"  Morador: morador101@solar.local  senha: {SENHA_DEMO}")


def popular(db, agora: datetime):
    """Monta um condomínio fictício com datas relativas a hoje.

    Doze andares com sete apartamentos cada, como no prédio. Os nomes, as
    reservas, as ocorrências e os comunicados são inventados.
    """
    senha = generate_password_hash(SENHA_DEMO)
    unidades = {}
    for andar in range(1, 13):
        for final in range(1, 8):
            numero = andar * 100 + final
            unidades[numero] = repo.criar_unidade(db, str(numero))
    sindico_id = repo.criar_usuario(db, "Síndica (demo)",
                                    "sindico@solar.local", senha, "sindico",
                                    unidades[1207])
    moradores = {}
    for numero, unidade_id in unidades.items():
        moradores[numero] = repo.criar_usuario(
            db, f"Morador {numero}", f"morador{numero}@solar.local", senha,
            "morador", unidade_id)
    db.commit()
    sindico = repo.obter_usuario(db, sindico_id)

    def morador(numero):
        return repo.obter_usuario(db, moradores[numero])

    # Única área reservável pelo regimento. Taxa de R$ 220,00: R$ 200,00
    # para a faxineira e R$ 20,00 para o fundo de reserva do salão.
    salao = cadastro.criar_area(db, usuario=sindico, nome="Salão de festas",
                                taxa_centavos=22000, agora=agora)
    cadastro.definir_inadimplencia(db, usuario=sindico,
                                   unidade_id=unidades[302],
                                   inadimplente=True, agora=agora)

    hoje = agora.date()

    def reservar(numero, dias):
        return reservas.solicitar(db, usuario=morador(numero), area_id=salao,
                                  data=hoje + timedelta(days=dias),
                                  agora=agora)

    reservar(201, 5)
    reservar(101, 10)
    # Dia seguinte a outra reserva: a faxina é feita cedo, antes da festa.
    reservar(203, 11)
    # Unidade em atraso: o dia fica guardado, aguardando regularização.
    reservar(302, 14)
    reservar(202, 20)

    def relatar(numero, titulo, descricao, ha):
        return ocorrencias.registrar(db, usuario=morador(numero),
                                     titulo=titulo, descricao=descricao,
                                     agora=agora - ha)

    lampada = relatar(102, "Lâmpada queimada no corredor do 1º andar",
                      "Está apagada há alguns dias, em frente ao elevador.",
                      timedelta(days=6))
    relatar(201, "Barulho depois das 22h",
            "Som alto vindo do andar de cima em três noites desta semana.",
            timedelta(days=4))
    portao = relatar(301, "Portão da garagem não fecha",
                     "O portão fica aberto depois que o carro passa.",
                     timedelta(hours=5))
    relatar(101, "Vazamento na torneira do salão",
            "A torneira da pia do salão de festas está pingando.",
            timedelta(days=1))
    ocorrencias.tratar(db, usuario=sindico, ocorrencia_id=lampada,
                       prioridade="baixa", novo_estado="resolvida",
                       resposta="O zelador trocou a lâmpada.",
                       agora=agora - timedelta(days=3))
    ocorrencias.tratar(db, usuario=sindico, ocorrencia_id=portao,
                       prioridade="alta", novo_estado="em_andamento",
                       resposta="A empresa de manutenção vem amanhã cedo.",
                       agora=agora - timedelta(hours=2))

    mural.publicar(db, usuario=sindico, titulo="Limpeza da caixa d'água",
                   texto="A limpeza será feita na próxima quinta-feira, das "
                         "8h às 12h. Nesse período o abastecimento fica "
                         "interrompido.",
                   agora=agora - timedelta(days=5))
    for numero in (101, 102, 201, 301, 503, 704, 1105):
        mural.marcar_lidos(db, usuario=morador(numero),
                           agora=agora - timedelta(days=4))
    mural.publicar(db, usuario=sindico,
                   titulo="Assembleia geral no dia 15",
                   texto="A assembleia geral será no salão de festas, às "
                         "19h30. A pauta está no hall de entrada e nos "
                         "elevadores.",
                   agora=agora - timedelta(days=2))
