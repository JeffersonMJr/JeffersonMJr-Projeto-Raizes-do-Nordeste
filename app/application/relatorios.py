from collections import defaultdict
from datetime import date, datetime, time, timedelta
from enum import StrEnum

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.application.acesso import buscar_unidade, exigir_unidade
from app.domain.enums import Perfil, StatusPedido
from app.domain.erros import DadosInvalidos, detalhe
from app.domain.unidade import FUSO_DA_REDE, hoje, regiao_da_uf
from app.infrastructure.modelos import ItemPedido, Pedido, Unidade, Usuario

VENDIDOS = [
    StatusPedido.PAGO,
    StatusPedido.EM_PREPARO,
    StatusPedido.PRONTO,
    StatusPedido.ENTREGUE,
]


class Agrupamento(StrEnum):
    UNIDADE = "UNIDADE"
    REGIAO = "REGIAO"
    CANAL = "CANAL"


def _filtros(
    sessao: Session, ator: Usuario, inicio: date | None, fim: date | None, unidade_id: int | None
) -> tuple[date, date, list]:
    fim = fim or hoje()
    inicio = inicio or fim - timedelta(days=29)
    if inicio > fim:
        raise DadosInvalidos(
            "VALIDACAO", "Dados inválidos.", [detalhe("inicio", "Deve ser até a data final")]
        )
    if ator.perfil != Perfil.ADMIN:
        unidade_id = unidade_id or ator.unidade_id
        exigir_unidade(ator, unidade_id)
    filtros = [
        Pedido.status.in_(VENDIDOS),
        Pedido.criado_em >= datetime.combine(inicio, time.min, FUSO_DA_REDE),
        Pedido.criado_em < datetime.combine(fim + timedelta(days=1), time.min, FUSO_DA_REDE),
    ]
    if unidade_id:
        buscar_unidade(sessao, unidade_id)
        filtros.append(Pedido.unidade_id == unidade_id)
    return inicio, fim, filtros


def vendas(
    sessao: Session,
    ator: Usuario,
    agrupar: Agrupamento,
    inicio: date | None,
    fim: date | None,
    unidade_id: int | None,
) -> dict:
    """Pedidos pagos e não cancelados, somados pelo agrupamento escolhido."""
    inicio, fim, filtros = _filtros(sessao, ator, inicio, fim, unidade_id)
    consulta = (
        select(
            Unidade.nome,
            Unidade.uf,
            Pedido.canal_pedido,
            func.count(Pedido.id),
            func.sum(Pedido.total_centavos),
            func.sum(Pedido.subtotal_centavos - Pedido.total_centavos),
        )
        .join(Unidade, Unidade.id == Pedido.unidade_id)
        .where(*filtros)
        .group_by(Unidade.id, Unidade.nome, Unidade.uf, Pedido.canal_pedido)
    )
    grupos: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for nome, uf, canal, pedidos, total, descontos in sessao.execute(consulta):
        chave = {
            Agrupamento.UNIDADE: nome,
            Agrupamento.REGIAO: regiao_da_uf(uf),
            Agrupamento.CANAL: canal.value,
        }[agrupar]
        for i, valor in enumerate((pedidos, total, descontos)):
            grupos[chave][i] += valor
    linhas = [
        {
            "grupo": grupo,
            "pedidos": pedidos,
            "faturamento": total / 100,
            "descontos": descontos / 100,
            "ticket_medio": round(total / pedidos / 100, 2),
        }
        for grupo, (pedidos, total, descontos) in sorted(
            grupos.items(), key=lambda g: g[1][1], reverse=True
        )
    ]
    return {"inicio": inicio, "fim": fim, "agrupar_por": agrupar, "linhas": linhas}


def mais_vendidos(
    sessao: Session,
    ator: Usuario,
    inicio: date | None,
    fim: date | None,
    unidade_id: int | None,
    limite: int,
) -> dict:
    inicio, fim, filtros = _filtros(sessao, ator, inicio, fim, unidade_id)
    quantidade = func.sum(ItemPedido.quantidade)
    linhas = sessao.execute(
        select(ItemPedido.produto_id, func.max(ItemPedido.nome_produto), quantidade)
        .join(Pedido, Pedido.id == ItemPedido.pedido_id)
        .where(*filtros)
        .group_by(ItemPedido.produto_id)
        .order_by(quantidade.desc(), ItemPedido.produto_id)
        .limit(limite)
    )
    return {
        "inicio": inicio,
        "fim": fim,
        "linhas": [{"produto_id": p, "nome": nome, "quantidade": qtd} for p, nome, qtd in linhas],
    }
