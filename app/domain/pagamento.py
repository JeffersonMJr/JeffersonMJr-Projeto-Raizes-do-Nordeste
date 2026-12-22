"""Porta de saída para o pagamento. A aplicação depende deste contrato, não do provedor."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from app.domain.enums import FormaPagamento


class ResultadoSimulado(StrEnum):
    APROVADO = "APROVADO"
    RECUSADO = "RECUSADO"
    INDISPONIVEL = "INDISPONIVEL"


@dataclass(frozen=True)
class SolicitacaoPagamento:
    referencia: str
    valor_centavos: int
    forma: FormaPagamento
    simular: ResultadoSimulado = ResultadoSimulado.APROVADO


@dataclass(frozen=True)
class RetornoPagamento:
    aprovado: bool
    transacao_id: str
    mensagem: str
    payload: dict


class GatewayIndisponivel(Exception):
    pass


class GatewayPagamento(Protocol):
    def cobrar(self, solicitacao: SolicitacaoPagamento) -> RetornoPagamento: ...

    def estornar(self, transacao_id: str, valor_centavos: int) -> dict: ...
