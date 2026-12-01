"""Casos de uso de reserva: agenda, pedido, cancelamento, conferência e
confirmação das reservas que aguardavam regularização."""
import calendar
from dataclasses import dataclass
from datetime import date, datetime

from ..dominio import regras_reserva as regras
from ..formatos import data_br
from ..persistencia import repositorios as repo
from . import eh_sindico
from .erros import ErroDeNegocio, NaoEncontrado, SemPermissao


@dataclass(frozen=True)
class ResultadoPedido:
    status: str            # confirmada, aguardando ou "" se recusada
    violacoes: tuple
    reserva_id: int = None

    @property
    def aceita(self) -> bool:
        return bool(self.status)

    @property
    def aguardando(self) -> bool:
        return self.status == regras.AGUARDANDO


def _para_regra(linha) -> regras.ReservaExistente:
    return regras.ReservaExistente(data=date.fromisoformat(linha["data"]),
                                   status=linha["status"])


def _descricao(reserva_ou_unidade, area_nome, data):
    return f"Unidade {reserva_ou_unidade}, {area_nome}, {data_br(data)}."


def solicitar(db, *, usuario, area_id, data: date, agora: datetime,
              unidade_id=None) -> ResultadoPedido:
    """Confere o pedido contra as regras e grava a reserva se passar.

    Morador reserva só para a própria unidade. O síndico pode reservar em
    nome de qualquer unidade, sob as mesmas regras.
    """
    if not eh_sindico(usuario) or unidade_id is None:
        unidade_id = usuario["unidade_id"]
    if unidade_id is None:
        raise ErroDeNegocio("Escolha a unidade da reserva.")

    # Trava o banco para escrita até o fim do pedido. Sem isso, dois
    # pedidos simultâneos poderiam ser conferidos antes de qualquer um
    # ser gravado, e os dois passariam.
    if not db.in_transaction:
        db.execute("BEGIN IMMEDIATE")
    try:
        resultado = _conferir_e_gravar(db, usuario, unidade_id, area_id,
                                       data, agora)
        db.commit()
        return resultado
    except Exception:
        db.rollback()
        raise


def _conferir_e_gravar(db, usuario, unidade_id, area_id, data,
                       agora) -> ResultadoPedido:
    unidade = repo.obter_unidade(db, unidade_id)
    area = repo.obter_area(db, area_id)
    if unidade is None:
        raise NaoEncontrado("Unidade não encontrada.")
    if area is None or not area["ativa"]:
        raise ErroDeNegocio("Essa área não está disponível para reserva.")

    da_area = repo.reservas_da_area_entre(db, area_id, data, data)
    da_unidade = repo.reservas_da_unidade_no_mes(db, unidade_id, data.year,
                                                 data.month)
    violacoes = regras.verificar_reserva(
        data=data,
        hoje=agora.date(),
        reservas_da_area=[_para_regra(r) for r in da_area],
        reservas_da_unidade=[_para_regra(r) for r in da_unidade],
    )
    decisao = regras.decidir(violacoes,
                             unidade_em_dia=not unidade["inadimplente"])
    descricao = _descricao(unidade["identificacao"], area["nome"], data)

    if not decisao.aceita:
        codigos = ", ".join(sorted({v.regra for v in decisao.violacoes}))
        repo.registrar_auditoria(
            db, agora, usuario["id"], "reserva.recusada", "reserva", None,
            f"{descricao} Regras: {codigos}.")
        return ResultadoPedido("", decisao.violacoes)

    # O índice único do banco é a segunda barreira da RN04. Se ele
    # recusar, o erro sobe e o pedido inteiro é desfeito.
    reserva_id = repo.inserir_reserva(
        db, area_id=area_id, unidade_id=unidade_id, data=data,
        status=decisao.status,
        valor_taxa_centavos=area["taxa_centavos"],   # RN07
        solicitada_por=usuario["id"], criada_em=agora)
    if decisao.status == regras.AGUARDANDO:
        repo.registrar_auditoria(
            db, agora, usuario["id"], "reserva.aguardando", "reserva",
            reserva_id, f"{descricao} Aguardando regularização da unidade.")
    else:
        repo.registrar_auditoria(
            db, agora, usuario["id"], "reserva.confirmada", "reserva",
            reserva_id, descricao)
    return ResultadoPedido(decisao.status, (), reserva_id)


def confirmar_aguardando(db, *, unidade_id, usuario, agora: datetime) -> int:
    """RN02: a unidade ficou em dia. Confirma as reservas que aguardavam.

    Só confirma reservas de hoje em diante. Chamado pelo cadastro, dentro
    da mesma gravação que baixa a pendência. Devolve quantas confirmou.
    """
    pendentes = repo.reservas_aguardando_da_unidade(db, unidade_id,
                                                    agora.date())
    for reserva in pendentes:
        repo.mudar_status_reserva(db, reserva["id"], regras.CONFIRMADA)
        repo.registrar_auditoria(
            db, agora, usuario["id"], "reserva.confirmada", "reserva",
            reserva["id"],
            _descricao(reserva["unidade"], reserva["area"], reserva["data"])
            + " Confirmada após a regularização da unidade.")
    return len(pendentes)


def _reserva_de(db, usuario, reserva_id):
    """Carrega a reserva se o usuário puder vê-la."""
    reserva = repo.obter_reserva(db, reserva_id)
    if reserva is None:
        raise NaoEncontrado("Reserva não encontrada.")
    if not eh_sindico(usuario) and \
            reserva["unidade_id"] != usuario["unidade_id"]:
        raise NaoEncontrado("Reserva não encontrada.")
    return reserva


def cancelar(db, *, usuario, reserva_id, agora: datetime) -> None:
    """RN06: cancela a reserva e libera o dia na hora."""
    reserva = _reserva_de(db, usuario, reserva_id)
    data_uso = date.fromisoformat(reserva["data"])
    if reserva["status"] == regras.CANCELADA:
        raise ErroDeNegocio("Essa reserva já foi cancelada.")
    if data_uso < agora.date():
        raise ErroDeNegocio("Reserva de data que já passou não pode ser "
                            "cancelada.")
    if not regras.pode_cancelar(data_uso=data_uso, agora=agora,
                                pelo_sindico=eh_sindico(usuario)):
        raise ErroDeNegocio(
            "O prazo para cancelar pelo sistema terminou 72 horas antes do "
            "dia reservado. Fale com o síndico.")
    repo.cancelar_reserva(db, reserva_id, agora)
    repo.registrar_auditoria(
        db, agora, usuario["id"], "reserva.cancelada", "reserva", reserva_id,
        _descricao(reserva["unidade"], reserva["area"], data_uso))
    db.commit()


def conferir(db, *, usuario, reserva_id, taxa_paga: bool,
             termo_assinado: bool, agora: datetime) -> None:
    """RN07: o síndico registra a taxa recebida e os papéis assinados.

    A taxa é paga em dinheiro na entrega da tag do salão, a quem confere
    o checklist. O campo do termo vale também para o checklist de itens,
    que o regimento manda assinar junto (Art. 53 e 58).
    """
    if not eh_sindico(usuario):
        raise SemPermissao()
    reserva = _reserva_de(db, usuario, reserva_id)
    if reserva["status"] != regras.CONFIRMADA:
        raise ErroDeNegocio("Só reserva confirmada é conferida.")
    repo.marcar_conferencia(db, reserva_id, taxa_paga, termo_assinado)
    repo.registrar_auditoria(
        db, agora, usuario["id"], "reserva.conferida", "reserva", reserva_id,
        f"Unidade {reserva['unidade']}, {reserva['area']}. "
        f"Taxa recebida: {'sim' if taxa_paga else 'não'}. "
        f"Termo e checklist assinados: {'sim' if termo_assinado else 'não'}.")
    db.commit()


def listar(db, *, usuario, a_partir_de: date = None):
    """Síndico vê todas as reservas. Morador vê as da própria unidade."""
    unidade_id = None if eh_sindico(usuario) else usuario["unidade_id"]
    return repo.listar_reservas(db, unidade_id, a_partir_de)


def agenda_do_mes(db, *, usuario, area, ano: int, mes: int, hoje: date):
    """Monta a agenda de uma área, dia a dia, para a tela de consulta.

    O morador vê se o dia está livre ou ocupado, sem saber por quem nem
    se a reserva aguarda regularização. O síndico vê a unidade e a
    situação de cada reserva (RN08).
    """
    ultimo_dia = calendar.monthrange(ano, mes)[1]
    inicio, fim = date(ano, mes, 1), date(ano, mes, ultimo_dia)
    linhas = repo.reservas_da_area_entre(db, area["id"], inicio, fim)
    ativas = [r for r in linhas if r["status"] in regras.ATIVAS]
    para_regra = [_para_regra(r) for r in ativas]
    ve_tudo = eh_sindico(usuario)

    dias = []
    for numero in range(1, ultimo_dia + 1):
        data = date(ano, mes, numero)
        antecedencia = (data - hoje).days
        reserva = next((r for r in ativas if r["data"] == data.isoformat()),
                       None)
        dias.append({
            "data": data,
            "situacao": regras.situacao_do_dia(data, para_regra),
            "reservavel": antecedencia >= regras.ANTECEDENCIA_MINIMA_DIAS,
            "passado": antecedencia < 0,
            "unidade": reserva["unidade"] if reserva and ve_tudo else None,
            "aguardando": bool(reserva and ve_tudo
                               and reserva["status"] == regras.AGUARDANDO),
            "minha": bool(reserva
                          and reserva["unidade_id"] == usuario["unidade_id"]),
        })
    return dias
