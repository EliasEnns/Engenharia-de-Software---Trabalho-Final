"""Regras de negócio das ocorrências (RN05).

Funções puras, como em regras_reserva: recebem datas e estados e
devolvem a resposta, sem banco e sem relógio.
"""
from datetime import datetime, timedelta

ALTA = "alta"
MEDIA = "media"
BAIXA = "baixa"
PRIORIDADES = (ALTA, MEDIA, BAIXA)
PRIORIDADE_PADRAO = MEDIA   # toda ocorrência nasce com prazo correndo
NOME_PRIORIDADE = {ALTA: "Alta", MEDIA: "Média", BAIXA: "Baixa"}

# RN05: prazo de primeira resposta, contado da abertura. Caso urgente
# pede retorno urgente (entrevista com a síndica, 30/11/2026).
PRAZO_PRIMEIRA_RESPOSTA = {
    ALTA: timedelta(hours=4),
    MEDIA: timedelta(hours=72),
    BAIXA: timedelta(days=7),
}

ABERTA = "aberta"
EM_ANDAMENTO = "em_andamento"
RESOLVIDA = "resolvida"
ESTADOS = (ABERTA, EM_ANDAMENTO, RESOLVIDA)
NOME_ESTADO = {
    ABERTA: "Aberta",
    EM_ANDAMENTO: "Em andamento",
    RESOLVIDA: "Resolvida",
}

# Mudanças de estado permitidas. Ocorrência resolvida não volta.
TRANSICOES = {
    ABERTA: {EM_ANDAMENTO, RESOLVIDA},
    EM_ANDAMENTO: {RESOLVIDA},
    RESOLVIDA: set(),
}


def limite_primeira_resposta(aberta_em: datetime, prioridade: str) -> datetime:
    """Até quando o síndico precisa dar a primeira resposta."""
    return aberta_em + PRAZO_PRIMEIRA_RESPOSTA[prioridade]


def esta_atrasada(aberta_em: datetime, prioridade: str,
                  primeira_resposta_em, agora: datetime) -> bool:
    """Atrasada: o prazo passou e ainda não houve resposta."""
    if primeira_resposta_em is not None:
        return False
    return agora > limite_primeira_resposta(aberta_em, prioridade)


def respondida_fora_do_prazo(aberta_em: datetime, prioridade: str,
                             primeira_resposta_em) -> bool:
    """A resposta veio, mas depois do prazo. Fica no histórico."""
    if primeira_resposta_em is None:
        return False
    return primeira_resposta_em > limite_primeira_resposta(aberta_em,
                                                           prioridade)


def pode_mudar_estado(atual: str, novo: str) -> bool:
    return novo == atual or novo in TRANSICOES[atual]


def validar_tratamento(*, estado_atual: str, novo_estado: str,
                       prioridade: str, resposta_atual: str,
                       nova_resposta: str) -> list:
    """Confere o que o síndico quer fazer com a ocorrência.

    Devolve a lista de erros. Lista vazia significa que pode gravar.
    """
    erros = []
    if prioridade not in PRIORIDADES:
        erros.append("Prioridade desconhecida.")
    if novo_estado not in ESTADOS:
        erros.append("Estado desconhecido.")
        return erros
    if estado_atual == RESOLVIDA:
        erros.append("Ocorrência resolvida não pode mais ser alterada.")
        return erros
    if not pode_mudar_estado(estado_atual, novo_estado):
        erros.append(
            f"Não é possível passar de {NOME_ESTADO[estado_atual]} para "
            f"{NOME_ESTADO[novo_estado]}.")
    tem_resposta = bool((nova_resposta or "").strip()
                        or (resposta_atual or "").strip())
    if novo_estado == RESOLVIDA and not tem_resposta:
        erros.append("Para resolver é preciso registrar a resposta "
                     "dada ao morador.")
    return erros
