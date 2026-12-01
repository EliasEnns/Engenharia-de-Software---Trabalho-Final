-- Modelo de dados do sistema (Etapa 5).
-- Datas ficam em texto ISO (AAAA-MM-DD e AAAA-MM-DDTHH:MM:SS).
-- Valores em dinheiro ficam em centavos, para não usar ponto flutuante.

CREATE TABLE IF NOT EXISTS unidade (
    id             INTEGER PRIMARY KEY,
    identificacao  TEXT    NOT NULL UNIQUE,
    inadimplente   INTEGER NOT NULL DEFAULT 0 CHECK (inadimplente IN (0, 1))
);

CREATE TABLE IF NOT EXISTS usuario (
    id          INTEGER PRIMARY KEY,
    nome        TEXT    NOT NULL,
    email       TEXT    NOT NULL UNIQUE,
    senha_hash  TEXT    NOT NULL,
    perfil      TEXT    NOT NULL CHECK (perfil IN ('sindico', 'morador')),
    unidade_id  INTEGER REFERENCES unidade (id),
    ativo       INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1)),
    -- Todo morador pertence a uma unidade. O síndico pode ser externo.
    CHECK (perfil = 'sindico' OR unidade_id IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS area_comum (
    id                     INTEGER PRIMARY KEY,
    nome                   TEXT    NOT NULL UNIQUE,
    taxa_centavos          INTEGER NOT NULL DEFAULT 0 CHECK (taxa_centavos >= 0),
    ativa                  INTEGER NOT NULL DEFAULT 1 CHECK (ativa IN (0, 1))
);

CREATE TABLE IF NOT EXISTS reserva (
    id                       INTEGER PRIMARY KEY,
    area_id                  INTEGER NOT NULL REFERENCES area_comum (id),
    unidade_id               INTEGER NOT NULL REFERENCES unidade (id),
    -- O salão é reservado sempre pelo dia inteiro (RN04).
    data                     TEXT    NOT NULL,
    -- aguardando: unidade em atraso, segura a data até regularizar (RN02).
    status                   TEXT    NOT NULL DEFAULT 'confirmada'
        CHECK (status IN ('confirmada', 'aguardando', 'cancelada')),
    -- RN07: valor da taxa no dia do pedido, para não mudar com o tempo.
    valor_taxa_centavos      INTEGER NOT NULL CHECK (valor_taxa_centavos >= 0),
    taxa_paga                INTEGER NOT NULL DEFAULT 0 CHECK (taxa_paga IN (0, 1)),
    -- Termo de responsabilidade e checklist do salão, assinados em papel.
    termo_assinado           INTEGER NOT NULL DEFAULT 0
        CHECK (termo_assinado IN (0, 1)),
    solicitada_por           INTEGER NOT NULL REFERENCES usuario (id),
    criada_em                TEXT    NOT NULL,
    cancelada_em             TEXT
);

-- RN04 também no banco: duas reservas ativas no mesmo dia nunca são
-- gravadas, mesmo que dois pedidos cheguem ao mesmo tempo.
CREATE UNIQUE INDEX IF NOT EXISTS reserva_ativa_unica
    ON reserva (area_id, data) WHERE status IN ('confirmada', 'aguardando');
CREATE INDEX IF NOT EXISTS reserva_por_unidade ON reserva (unidade_id, data);

CREATE TABLE IF NOT EXISTS ocorrencia (
    id                   INTEGER PRIMARY KEY,
    unidade_id           INTEGER NOT NULL REFERENCES unidade (id),
    registrada_por       INTEGER NOT NULL REFERENCES usuario (id),
    titulo               TEXT    NOT NULL,
    descricao            TEXT    NOT NULL,
    prioridade           TEXT    NOT NULL DEFAULT 'media'
        CHECK (prioridade IN ('alta', 'media', 'baixa')),
    estado               TEXT    NOT NULL DEFAULT 'aberta'
        CHECK (estado IN ('aberta', 'em_andamento', 'resolvida')),
    aberta_em            TEXT    NOT NULL,
    resposta             TEXT,
    primeira_resposta_em TEXT,
    resolvida_em         TEXT,
    -- Ocorrência só fica resolvida com resposta registrada.
    CHECK (estado <> 'resolvida' OR resposta IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS ocorrencia_por_unidade ON ocorrencia (unidade_id);

CREATE TABLE IF NOT EXISTS comunicado (
    id             INTEGER PRIMARY KEY,
    titulo         TEXT    NOT NULL,
    texto          TEXT    NOT NULL,
    publicado_por  INTEGER NOT NULL REFERENCES usuario (id),
    publicado_em   TEXT    NOT NULL
);

-- Quem já leu cada comunicado (HU17).
CREATE TABLE IF NOT EXISTS leitura_comunicado (
    comunicado_id  INTEGER NOT NULL REFERENCES comunicado (id),
    usuario_id     INTEGER NOT NULL REFERENCES usuario (id),
    lido_em        TEXT    NOT NULL,
    PRIMARY KEY (comunicado_id, usuario_id)
);

CREATE TABLE IF NOT EXISTS auditoria (
    id           INTEGER PRIMARY KEY,
    quando       TEXT    NOT NULL,
    usuario_id   INTEGER REFERENCES usuario (id),
    acao         TEXT    NOT NULL,
    entidade     TEXT    NOT NULL,
    entidade_id  INTEGER,
    detalhe      TEXT    NOT NULL DEFAULT ''
);

-- O histórico só recebe linhas novas. Alterar ou apagar é barrado aqui,
-- no banco, e não depende de a aplicação se comportar.
CREATE TRIGGER IF NOT EXISTS auditoria_sem_alteracao
BEFORE UPDATE ON auditoria
BEGIN
    SELECT RAISE(ABORT, 'O registro de auditoria nao pode ser alterado.');
END;

CREATE TRIGGER IF NOT EXISTS auditoria_sem_exclusao
BEFORE DELETE ON auditoria
BEGIN
    SELECT RAISE(ABORT, 'O registro de auditoria nao pode ser apagado.');
END;
