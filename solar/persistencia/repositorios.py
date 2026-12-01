"""Repositórios: leitura e gravação de cada entidade no banco.

Nenhuma regra de negócio mora aqui. As funções só executam SQL e
devolvem linhas. Quem decide o que pode ou não é a camada de serviços.
"""
from datetime import date

# ---------------------------------------------------------------- unidade

def listar_unidades(db):
    return db.execute(
        "SELECT * FROM unidade ORDER BY identificacao").fetchall()


def obter_unidade(db, unidade_id):
    return db.execute(
        "SELECT * FROM unidade WHERE id = ?", (unidade_id,)).fetchone()


def criar_unidade(db, identificacao):
    cur = db.execute(
        "INSERT INTO unidade (identificacao) VALUES (?)", (identificacao,))
    return cur.lastrowid


def definir_inadimplencia(db, unidade_id, inadimplente):
    db.execute("UPDATE unidade SET inadimplente = ? WHERE id = ?",
               (1 if inadimplente else 0, unidade_id))


# ---------------------------------------------------------------- usuário

_USUARIO = """
    SELECT u.*, un.identificacao AS unidade
      FROM usuario u LEFT JOIN unidade un ON un.id = u.unidade_id
"""


def listar_usuarios(db):
    return db.execute(_USUARIO + " ORDER BY u.nome").fetchall()


def obter_usuario(db, usuario_id):
    return db.execute(_USUARIO + " WHERE u.id = ?", (usuario_id,)).fetchone()


def obter_usuario_por_email(db, email):
    return db.execute(_USUARIO + " WHERE u.email = ?", (email,)).fetchone()


def criar_usuario(db, nome, email, senha_hash, perfil, unidade_id):
    cur = db.execute(
        "INSERT INTO usuario (nome, email, senha_hash, perfil, unidade_id) "
        "VALUES (?, ?, ?, ?, ?)",
        (nome, email, senha_hash, perfil, unidade_id))
    return cur.lastrowid


def alterar_senha(db, usuario_id, senha_hash):
    db.execute("UPDATE usuario SET senha_hash = ? WHERE id = ?",
               (senha_hash, usuario_id))


def definir_usuario_ativo(db, usuario_id, ativo):
    db.execute("UPDATE usuario SET ativo = ? WHERE id = ?",
               (1 if ativo else 0, usuario_id))


# ------------------------------------------------------------- área comum

def listar_areas(db, somente_ativas=False):
    sql = "SELECT * FROM area_comum"
    if somente_ativas:
        sql += " WHERE ativa = 1"
    return db.execute(sql + " ORDER BY nome").fetchall()


def obter_area(db, area_id):
    return db.execute(
        "SELECT * FROM area_comum WHERE id = ?", (area_id,)).fetchone()


def criar_area(db, nome, taxa_centavos):
    cur = db.execute(
        "INSERT INTO area_comum (nome, taxa_centavos) VALUES (?, ?)",
        (nome, taxa_centavos))
    return cur.lastrowid


def alterar_area(db, area_id, taxa_centavos, ativa):
    db.execute(
        "UPDATE area_comum SET taxa_centavos = ?, ativa = ? WHERE id = ?",
        (taxa_centavos, 1 if ativa else 0, area_id))


# ---------------------------------------------------------------- reserva

_RESERVA = """
    SELECT r.*, a.nome AS area, un.identificacao AS unidade,
           u.nome AS solicitante
      FROM reserva r
      JOIN area_comum a ON a.id = r.area_id
      JOIN unidade un   ON un.id = r.unidade_id
      JOIN usuario u    ON u.id = r.solicitada_por
"""


def inserir_reserva(db, *, area_id, unidade_id, data, status,
                    valor_taxa_centavos, solicitada_por, criada_em):
    cur = db.execute(
        "INSERT INTO reserva (area_id, unidade_id, data, status, "
        "valor_taxa_centavos, solicitada_por, criada_em) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (area_id, unidade_id, data.isoformat(), status, valor_taxa_centavos,
         solicitada_por, criada_em.isoformat(" ", "seconds")))
    return cur.lastrowid


def obter_reserva(db, reserva_id):
    return db.execute(_RESERVA + " WHERE r.id = ?", (reserva_id,)).fetchone()


def reservas_da_area_entre(db, area_id, inicio: date, fim: date):
    return db.execute(
        _RESERVA + " WHERE r.area_id = ? AND r.data BETWEEN ? AND ? "
        "ORDER BY r.data",
        (area_id, inicio.isoformat(), fim.isoformat())).fetchall()


def reservas_da_unidade_no_mes(db, unidade_id, ano, mes):
    prefixo = f"{ano:04d}-{mes:02d}-%"
    return db.execute(
        _RESERVA + " WHERE r.unidade_id = ? AND r.data LIKE ?",
        (unidade_id, prefixo)).fetchall()


def listar_reservas(db, unidade_id=None, a_partir_de: date = None):
    sql, filtros, valores = _RESERVA, [], []
    if unidade_id is not None:
        filtros.append("r.unidade_id = ?")
        valores.append(unidade_id)
    if a_partir_de is not None:
        filtros.append("r.data >= ?")
        valores.append(a_partir_de.isoformat())
    if filtros:
        sql += " WHERE " + " AND ".join(filtros)
    return db.execute(sql + " ORDER BY r.data, r.id", valores).fetchall()


def reservas_aguardando_da_unidade(db, unidade_id, a_partir_de: date):
    return db.execute(
        _RESERVA + " WHERE r.unidade_id = ? AND r.status = 'aguardando' "
        "AND r.data >= ? ORDER BY r.data",
        (unidade_id, a_partir_de.isoformat())).fetchall()


def mudar_status_reserva(db, reserva_id, status):
    db.execute("UPDATE reserva SET status = ? WHERE id = ?",
               (status, reserva_id))


def cancelar_reserva(db, reserva_id, cancelada_em):
    db.execute(
        "UPDATE reserva SET status = 'cancelada', cancelada_em = ? "
        "WHERE id = ?",
        (cancelada_em.isoformat(" ", "seconds"), reserva_id))


def marcar_conferencia(db, reserva_id, taxa_paga, termo_assinado):
    db.execute(
        "UPDATE reserva SET taxa_paga = ?, termo_assinado = ? WHERE id = ?",
        (1 if taxa_paga else 0, 1 if termo_assinado else 0, reserva_id))


# ------------------------------------------------------------- ocorrência

_OCORRENCIA = """
    SELECT o.*, un.identificacao AS unidade, u.nome AS autor
      FROM ocorrencia o
      JOIN unidade un ON un.id = o.unidade_id
      JOIN usuario u  ON u.id = o.registrada_por
"""


def inserir_ocorrencia(db, *, unidade_id, registrada_por, titulo, descricao,
                       prioridade, aberta_em):
    cur = db.execute(
        "INSERT INTO ocorrencia (unidade_id, registrada_por, titulo, "
        "descricao, prioridade, aberta_em) VALUES (?, ?, ?, ?, ?, ?)",
        (unidade_id, registrada_por, titulo, descricao, prioridade,
         aberta_em.isoformat(" ", "seconds")))
    return cur.lastrowid


def obter_ocorrencia(db, ocorrencia_id):
    return db.execute(
        _OCORRENCIA + " WHERE o.id = ?", (ocorrencia_id,)).fetchone()


def listar_ocorrencias(db, unidade_id=None):
    sql, valores = _OCORRENCIA, []
    if unidade_id is not None:
        sql += " WHERE o.unidade_id = ?"
        valores.append(unidade_id)
    return db.execute(sql + " ORDER BY o.aberta_em DESC, o.id DESC",
                      valores).fetchall()


def gravar_tratamento(db, ocorrencia_id, *, prioridade, estado, resposta,
                      primeira_resposta_em, resolvida_em):
    db.execute(
        "UPDATE ocorrencia SET prioridade = ?, estado = ?, resposta = ?, "
        "primeira_resposta_em = ?, resolvida_em = ? WHERE id = ?",
        (prioridade, estado, resposta, primeira_resposta_em, resolvida_em,
         ocorrencia_id))


# ------------------------------------------------------------- comunicado

def inserir_comunicado(db, titulo, texto, publicado_por, publicado_em):
    cur = db.execute(
        "INSERT INTO comunicado (titulo, texto, publicado_por, publicado_em) "
        "VALUES (?, ?, ?, ?)",
        (titulo, texto, publicado_por, publicado_em.isoformat(" ", "seconds")))
    return cur.lastrowid


def listar_comunicados(db, leitor_id, limite=None):
    """Comunicados com a contagem de moradores que leram e se o leitor já
    leu cada um."""
    sql = """
        SELECT c.*, u.nome AS autor,
               (SELECT COUNT(*) FROM leitura_comunicado l
                  JOIN usuario m ON m.id = l.usuario_id
                 WHERE l.comunicado_id = c.id AND m.perfil = 'morador')
                   AS leituras,
               EXISTS (SELECT 1 FROM leitura_comunicado l
                        WHERE l.comunicado_id = c.id AND l.usuario_id = ?)
                   AS lido
          FROM comunicado c JOIN usuario u ON u.id = c.publicado_por
         ORDER BY c.publicado_em DESC, c.id DESC"""
    if limite:
        sql += f" LIMIT {int(limite)}"
    return db.execute(sql, (leitor_id,)).fetchall()


def marcar_comunicados_lidos(db, usuario_id, quando):
    """Marca como lidos, para o usuário, todos os comunicados existentes."""
    db.execute(
        "INSERT OR IGNORE INTO leitura_comunicado "
        "(comunicado_id, usuario_id, lido_em) "
        "SELECT id, ?, ? FROM comunicado",
        (usuario_id, quando.isoformat(" ", "seconds")))


def contar_nao_lidos(db, usuario_id):
    return db.execute(
        "SELECT COUNT(*) FROM comunicado c WHERE NOT EXISTS ("
        "SELECT 1 FROM leitura_comunicado l "
        "WHERE l.comunicado_id = c.id AND l.usuario_id = ?)",
        (usuario_id,)).fetchone()[0]


def contar_moradores_ativos(db):
    return db.execute(
        "SELECT COUNT(*) FROM usuario WHERE perfil = 'morador' AND ativo = 1"
    ).fetchone()[0]


# -------------------------------------------------------------- auditoria

def registrar_auditoria(db, quando, usuario_id, acao, entidade, entidade_id,
                        detalhe=""):
    db.execute(
        "INSERT INTO auditoria (quando, usuario_id, acao, entidade, "
        "entidade_id, detalhe) VALUES (?, ?, ?, ?, ?, ?)",
        (quando.isoformat(" ", "seconds"), usuario_id, acao, entidade,
         entidade_id, detalhe))


def listar_auditoria(db, limite=None):
    sql = ("SELECT a.*, u.nome AS usuario FROM auditoria a "
           "LEFT JOIN usuario u ON u.id = a.usuario_id "
           "ORDER BY a.id DESC")
    if limite:
        sql += f" LIMIT {int(limite)}"
    return db.execute(sql).fetchall()
