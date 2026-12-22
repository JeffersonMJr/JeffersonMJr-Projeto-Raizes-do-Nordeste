"""Regras do pedido: canais, transições de status e cálculo do total.

Valores monetários são inteiros em centavos, para não acumular erro de ponto flutuante.
"""

from dataclasses import dataclass

from app.domain.enums import CanalPedido, Perfil
from app.domain.enums import StatusPedido as S
from app.domain.erros import Conflito, SemPermissao

CENTAVOS_POR_PONTO = 5
DESCONTO_MAXIMO_PONTOS = 50  # % do valor já com os outros descontos
REAIS_POR_PONTO_GANHO = 1

CANAIS_POR_PERFIL: dict[Perfil, set[CanalPedido]] = {
    Perfil.CLIENTE: {CanalPedido.APP, CanalPedido.WEB, CanalPedido.PICKUP, CanalPedido.TOTEM},
    Perfil.TOTEM: {CanalPedido.TOTEM},
    Perfil.ATENDENTE: {CanalPedido.BALCAO, CanalPedido.PICKUP},
}

TRANSICOES: dict[S, set[S]] = {
    S.AGUARDANDO_PAGAMENTO: {S.PAGO, S.PAGAMENTO_RECUSADO, S.CANCELADO},
    S.PAGAMENTO_RECUSADO: {S.PAGO, S.PAGAMENTO_RECUSADO, S.CANCELADO},
    S.PAGO: {S.EM_PREPARO, S.CANCELADO},
    S.EM_PREPARO: {S.PRONTO, S.CANCELADO},
    S.PRONTO: {S.ENTREGUE},
    S.ENTREGUE: set(),
    S.CANCELADO: set(),
}

# Status que a operação pode informar. PAGO e PAGAMENTO_RECUSADO só vêm do gateway
# e CANCELADO tem rota própria, porque devolve estoque, pontos e dinheiro.
PERFIS_POR_STATUS: dict[S, set[Perfil]] = {
    S.EM_PREPARO: {Perfil.COZINHA, Perfil.GERENTE, Perfil.ADMIN},
    S.PRONTO: {Perfil.COZINHA, Perfil.GERENTE, Perfil.ADMIN},
    S.ENTREGUE: {Perfil.ATENDENTE, Perfil.GERENTE, Perfil.ADMIN},
}

AGUARDANDO_CLIENTE = {S.AGUARDANDO_PAGAMENTO, S.PAGAMENTO_RECUSADO}
EM_ABERTO = AGUARDANDO_CLIENTE | {S.PAGO, S.EM_PREPARO, S.PRONTO}


def validar_canal(perfil: Perfil, canal: CanalPedido) -> None:
    if canal not in CANAIS_POR_PERFIL.get(perfil, set()):
        raise SemPermissao(
            "CANAL_NAO_PERMITIDO", f"O perfil {perfil} não pode criar pedidos pelo canal {canal}."
        )


def validar_transicao(atual: S, novo: S) -> None:
    if novo not in TRANSICOES[atual]:
        raise Conflito(
            "TRANSICAO_INVALIDA", f"Não é possível mudar o pedido de {atual} para {novo}."
        )


def validar_mudanca_operacional(perfil: Perfil, atual: S, novo: S) -> None:
    if novo not in PERFIS_POR_STATUS:
        raise Conflito(
            "STATUS_NAO_MANUAL", f"O status {novo} não pode ser informado manualmente nesta rota."
        )
    if perfil not in PERFIS_POR_STATUS[novo]:
        raise SemPermissao(
            "SEM_PERMISSAO", f"O perfil {perfil} não pode marcar o pedido como {novo}."
        )
    validar_transicao(atual, novo)


def validar_cancelamento(perfil: Perfil, atual: S) -> None:
    validar_transicao(atual, S.CANCELADO)
    if atual == S.EM_PREPARO and perfil not in {Perfil.GERENTE, Perfil.ADMIN}:
        raise SemPermissao(
            "SEM_PERMISSAO", "Depois do início do preparo, só a gerência pode cancelar o pedido."
        )


@dataclass(frozen=True)
class Totais:
    subtotal: int
    desconto_promocao: int
    desconto_nivel: int
    desconto_pontos: int
    pontos_usados: int

    @property
    def total(self) -> int:
        return self.subtotal - self.desconto_promocao - self.desconto_nivel - self.desconto_pontos


def calcular_totais(
    itens: list[tuple[int, int]], percentual_promocao: int, pontos: int, percentual_nivel: int = 0
) -> Totais:
    """`itens` traz (preço unitário em centavos, quantidade). Só consome os pontos que geram desconto."""
    subtotal = sum(preco * quantidade for preco, quantidade in itens)
    desconto_promocao = subtotal * percentual_promocao // 100
    desconto_nivel = (subtotal - desconto_promocao) * percentual_nivel // 100
    teto = (subtotal - desconto_promocao - desconto_nivel) * DESCONTO_MAXIMO_PONTOS // 100
    pontos_usados = min(pontos, teto // CENTAVOS_POR_PONTO)
    return Totais(
        subtotal,
        desconto_promocao,
        desconto_nivel,
        pontos_usados * CENTAVOS_POR_PONTO,
        pontos_usados,
    )


def pontos_ganhos(total_centavos: int) -> int:
    return total_centavos // (REAIS_POR_PONTO_GANHO * 100)
