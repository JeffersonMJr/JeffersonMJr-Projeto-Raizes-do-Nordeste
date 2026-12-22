from uuid import uuid4

from app.domain.pagamento import (
    GatewayIndisponivel,
    ResultadoSimulado,
    RetornoPagamento,
    SolicitacaoPagamento,
)


class GatewayMock:
    """Simula o provedor externo. Não recebe nem guarda dados de cartão."""

    def cobrar(self, solicitacao: SolicitacaoPagamento) -> RetornoPagamento:
        if solicitacao.simular == ResultadoSimulado.INDISPONIVEL:
            raise GatewayIndisponivel("Tempo de resposta esgotado (simulado).")
        aprovado = solicitacao.simular == ResultadoSimulado.APROVADO
        transacao = f"mock_{uuid4().hex}"
        mensagem = "Pagamento aprovado." if aprovado else "Pagamento recusado pela operadora."
        return RetornoPagamento(
            aprovado=aprovado,
            transacao_id=transacao,
            mensagem=mensagem,
            payload={
                "provider": "GATEWAY_MOCK",
                "transactionId": transacao,
                "reference": solicitacao.referencia,
                "amount": solicitacao.valor_centavos,
                "method": solicitacao.forma.value,
                "status": "approved" if aprovado else "declined",
                "reasonCode": "00" if aprovado else "51",
            },
        )

    def estornar(self, transacao_id: str, valor_centavos: int) -> dict:
        return {"transactionId": transacao_id, "amount": valor_centavos, "status": "refunded"}


def obter_gateway() -> GatewayMock:
    return GatewayMock()
