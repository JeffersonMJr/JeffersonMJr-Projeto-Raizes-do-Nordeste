"""Nível do cliente: quanto mais frequente, maior o desconto."""

from app.domain.enums import NivelFidelidade as N

PERIODO_DIAS = 90

# (pedidos entregues no período, nível, % de desconto), do maior para o menor
FAIXAS = [(10, N.OURO, 8), (5, N.PRATA, 4), (0, N.BRONZE, 0)]


def nivel_por_frequencia(pedidos_entregues: int) -> N:
    return next(nivel for minimo, nivel, _ in FAIXAS if pedidos_entregues >= minimo)


def desconto_do_nivel(nivel: N | None) -> int:
    return next((desconto for _, n, desconto in FAIXAS if n == nivel), 0)


def niveis_alcancados(nivel: N | None) -> list[N]:
    """Níveis cujas campanhas servem ao cliente: o dele e os abaixo."""
    ordem = [n for _, n, _ in reversed(FAIXAS)]
    return ordem[: ordem.index(nivel) + 1] if nivel else []
