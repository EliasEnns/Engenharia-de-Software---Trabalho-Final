"""Casos de uso de ocorrência: registrar, consultar e tratar."""
from datetime import datetime

from ..dominio import regras_ocorrencia as regras
from ..persistencia import repositorios as repo
from . import eh_sindico
from .erros import ErroDeNegocio, NaoEncontrado, SemPermissao


TAMANHO_MAXIMO_ASSUNTO = 120


def _instante(texto):
    return datetime.fromisoformat(texto) if texto else None


def com_prazo(linha, agora: datetime) -> dict:
    """Junta à ocorrência o que depende do relógio: limite e atraso."""
    aberta_em = _instante(linha["aberta_em"])
    respondida_em = _instante(linha["primeira_resposta_em"])
    dados = dict(linha)
    dados["limite_resposta"] = regras.limite_primeira_resposta(
        aberta_em, linha["prioridade"])
    dados["atrasada"] = regras.esta_atrasada(
        aberta_em, linha["prioridade"], respondida_em, agora)
    dados["respondida_fora_do_prazo"] = regras.respondida_fora_do_prazo(
        aberta_em, linha["prioridade"], respondida_em)
    return dados


def registrar(db, *, usuario, titulo: str, descricao: str, agora: datetime,
              unidade_id=None) -> int:
    """Abre uma ocorrência. O prazo de resposta começa a correr já."""
    if not eh_sindico(usuario) or unidade_id is None:
        unidade_id = usuario["unidade_id"]
    titulo, descricao = titulo.strip(), descricao.strip()
    if unidade_id is None:
        raise ErroDeNegocio("Escolha a unidade da ocorrência.")
    if repo.obter_unidade(db, unidade_id) is None:
        raise NaoEncontrado("Unidade não encontrada.")
    if not titulo or not descricao:
        raise ErroDeNegocio("Informe o assunto e a descrição.")
    if len(titulo) > TAMANHO_MAXIMO_ASSUNTO:
        raise ErroDeNegocio(f"O assunto pode ter no máximo "
                            f"{TAMANHO_MAXIMO_ASSUNTO} caracteres.")
    ocorrencia_id = repo.inserir_ocorrencia(
        db, unidade_id=unidade_id, registrada_por=usuario["id"],
        titulo=titulo, descricao=descricao,
        prioridade=regras.PRIORIDADE_PADRAO, aberta_em=agora)
    repo.registrar_auditoria(
        db, agora, usuario["id"], "ocorrencia.registrada", "ocorrencia",
        ocorrencia_id, titulo)
    db.commit()
    return ocorrencia_id


def listar(db, *, usuario, agora: datetime) -> list:
    """RN08: o morador só enxerga as ocorrências da própria unidade."""
    unidade_id = None if eh_sindico(usuario) else usuario["unidade_id"]
    return [com_prazo(o, agora)
            for o in repo.listar_ocorrencias(db, unidade_id)]


def obter(db, *, usuario, ocorrencia_id, agora: datetime) -> dict:
    linha = repo.obter_ocorrencia(db, ocorrencia_id)
    if linha is None:
        raise NaoEncontrado("Ocorrência não encontrada.")
    if not eh_sindico(usuario) and \
            linha["unidade_id"] != usuario["unidade_id"]:
        raise NaoEncontrado("Ocorrência não encontrada.")
    return com_prazo(linha, agora)


def tratar(db, *, usuario, ocorrencia_id, prioridade: str, novo_estado: str,
           resposta: str, agora: datetime) -> None:
    """O síndico classifica, responde e muda o estado da ocorrência."""
    if not eh_sindico(usuario):
        raise SemPermissao()
    atual = repo.obter_ocorrencia(db, ocorrencia_id)
    if atual is None:
        raise NaoEncontrado("Ocorrência não encontrada.")
    resposta = (resposta or "").strip()
    erros = regras.validar_tratamento(
        estado_atual=atual["estado"], novo_estado=novo_estado,
        prioridade=prioridade, resposta_atual=atual["resposta"] or "",
        nova_resposta=resposta)
    if erros:
        raise ErroDeNegocio(" ".join(erros))

    texto_final = resposta or atual["resposta"]
    primeira = atual["primeira_resposta_em"]
    if resposta and primeira is None:
        primeira = agora.isoformat(" ", "seconds")
    resolvida_em = atual["resolvida_em"]
    if novo_estado == regras.RESOLVIDA:
        resolvida_em = agora.isoformat(" ", "seconds")

    repo.gravar_tratamento(
        db, ocorrencia_id, prioridade=prioridade, estado=novo_estado,
        resposta=texto_final, primeira_resposta_em=primeira,
        resolvida_em=resolvida_em)
    repo.registrar_auditoria(
        db, agora, usuario["id"], "ocorrencia.tratada", "ocorrencia",
        ocorrencia_id,
        f"Prioridade {regras.NOME_PRIORIDADE[prioridade].lower()}, "
        f"estado {regras.NOME_ESTADO[novo_estado].lower()}."
        + (f" Resposta: {resposta}" if resposta else ""))
    db.commit()
