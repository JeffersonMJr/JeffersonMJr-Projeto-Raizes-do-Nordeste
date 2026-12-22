from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.application import pedidos
from app.application.acesso import buscar_pedido
from app.config import obter_config
from app.domain.enums import StatusPagamento, StatusPedido
from app.domain.erros import Conflito, ServicoIndisponivel
from app.domain.pagamento import (
    GatewayIndisponivel,
    GatewayPagamento,
    ResultadoSimulado,
    RetornoPagamento,
    SolicitacaoPagamento,
)
from app.domain.pedido import validar_transicao
from app.infrastructure.auditoria import registrar
from app.infrastructure.modelos import Pagamento, Usuario


def pagar(
    sessao: Session,
    gateway: GatewayPagamento,
    ator: Usuario,
    pedido_id: int,
    simular: ResultadoSimulado,
) -> tuple[Pagamento, StatusPedido]:
    pedido = buscar_pedido(sessao, ator, pedido_id)
    pedidos.expirar_pendentes(sessao, pedido.unidade_id)
    if any(p.status == StatusPagamento.APROVADO for p in pedido.pagamentos):
        raise Conflito("PEDIDO_JA_PAGO", "Este pedido já foi pago.")
    validar_transicao(pedido.status, StatusPedido.PAGO)

    # A tentativa é gravada antes da chamada externa. Se a API cair no meio, sobra o registro,
    # e o índice único impede uma segunda cobrança simultânea.
    pagamento = Pagamento(
        pedido_id=pedido.id,
        status=StatusPagamento.PENDENTE,
        forma=pedido.forma_pagamento,
        valor_centavos=pedido.total_centavos,
    )
    sessao.add(pagamento)
    try:
        sessao.commit()
    except IntegrityError:
        sessao.rollback()
        raise Conflito(
            "PAGAMENTO_EM_ANDAMENTO", "Já existe um pagamento em processamento ou aprovado."
        ) from None

    solicitacao = SolicitacaoPagamento(
        referencia=f"pagamento-{pagamento.id}",
        valor_centavos=pagamento.valor_centavos,
        forma=pagamento.forma,
        simular=simular,
    )
    retorno = _cobrar(gateway, solicitacao)
    if retorno is None:
        pagamento.status = StatusPagamento.FALHA
        pagamento.mensagem = "O serviço de pagamento não respondeu."
        registrar(
            sessao, "PAGAMENTO_FALHOU", "pagamento", pagamento.id, ator.id, pedidoId=pedido.id
        )
        sessao.commit()
        raise ServicoIndisponivel(
            "GATEWAY_INDISPONIVEL",
            "O serviço de pagamento não respondeu. O pedido continua reservado; tente de novo.",
        )

    try:
        _preencher(
            pagamento,
            retorno,
            StatusPagamento.APROVADO if retorno.aprovado else StatusPagamento.RECUSADO,
        )
        novo = StatusPedido.PAGO if retorno.aprovado else StatusPedido.PAGAMENTO_RECUSADO
        pedidos.mudar_status(pedido, novo, ator.id)
        registrar(
            sessao, f"PAGAMENTO_{pagamento.status}", "pagamento", pagamento.id, ator.id,
            pedidoId=pedido.id, valorCentavos=pagamento.valor_centavos,
        )  # fmt: skip
        sessao.commit()
    except StaleDataError:
        # O pedido foi cancelado enquanto o gateway respondia: o dinheiro volta.
        sessao.rollback()
        sessao.refresh(pagamento)
        _preencher(pagamento, retorno, StatusPagamento.RECUSADO)
        if retorno.aprovado:
            gateway.estornar(retorno.transacao_id, pagamento.valor_centavos)
            pagamento.status = StatusPagamento.ESTORNADO
        registrar(
            sessao, "PAGAMENTO_DESFEITO", "pagamento", pagamento.id, ator.id, pedidoId=pedido_id
        )
        sessao.commit()
        raise Conflito(
            "PEDIDO_ALTERADO", "O pedido mudou durante o pagamento e nada foi cobrado."
        ) from None
    return pagamento, pedido.status


def _preencher(pagamento: Pagamento, retorno: RetornoPagamento, status: StatusPagamento) -> None:
    pagamento.status = status
    pagamento.transacao_id = retorno.transacao_id
    pagamento.mensagem = retorno.mensagem
    pagamento.retorno_gateway = retorno.payload


def _cobrar(
    gateway: GatewayPagamento, solicitacao: SolicitacaoPagamento
) -> RetornoPagamento | None:
    # A referência é a mesma em todas as tentativas, para o provedor reconhecer a repetição.
    for _ in range(obter_config().gateway_tentativas):
        try:
            return gateway.cobrar(solicitacao)
        except GatewayIndisponivel:
            continue
    return None
