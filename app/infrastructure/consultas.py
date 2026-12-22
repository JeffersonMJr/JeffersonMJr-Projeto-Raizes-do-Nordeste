"""Consultas reutilizadas pelos casos de uso."""

from datetime import datetime, timedelta

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.domain.enums import (
    CanalPedido,
    FinalidadeConsentimento,
    NivelFidelidade,
    StatusPedido,
)
from app.domain.fidelidade import PERIODO_DIAS, niveis_alcancados, nivel_por_frequencia
from app.infrastructure.modelos import Consentimento, Pedido, Promocao, agora


def paginar(sessao: Session, consulta: Select, page: int, limit: int) -> tuple[list, int]:
    total = sessao.scalar(select(func.count()).select_from(consulta.order_by(None).subquery()))
    linhas = sessao.scalars(consulta.offset((page - 1) * limit).limit(limit)).all()
    return list(linhas), total or 0


def tem_consentimento(
    sessao: Session, usuario_id: int, finalidade: FinalidadeConsentimento
) -> bool:
    ultimo = sessao.scalar(
        select(Consentimento.concedido)
        .where(Consentimento.usuario_id == usuario_id, Consentimento.finalidade == finalidade)
        .order_by(Consentimento.id.desc())
        .limit(1)
    )
    return bool(ultimo)


def nivel_do_cliente(sessao: Session, usuario_id: int | None) -> NivelFidelidade | None:
    """Nulo quando não há cliente ou consentimento: sem ele, o consumo não é analisado."""
    if usuario_id is None or not tem_consentimento(
        sessao, usuario_id, FinalidadeConsentimento.FIDELIDADE
    ):
        return None
    entregues = sessao.scalar(
        select(func.count()).where(
            Pedido.cliente_id == usuario_id,
            Pedido.status == StatusPedido.ENTREGUE,
            Pedido.criado_em >= agora() - timedelta(days=PERIODO_DIAS),
        )
    )
    return nivel_por_frequencia(entregues or 0)


def melhor_promocao(
    sessao: Session,
    unidade_id: int,
    canal: CanalPedido,
    nivel: NivelFidelidade | None,
    momento: datetime,
) -> Promocao | None:
    return sessao.scalar(
        select(Promocao)
        .where(
            Promocao.ativa,
            Promocao.inicio <= momento,
            Promocao.fim > momento,
            or_(Promocao.unidade_id.is_(None), Promocao.unidade_id == unidade_id),
            or_(Promocao.canal.is_(None), Promocao.canal == canal),
            or_(
                Promocao.nivel_minimo.is_(None),
                Promocao.nivel_minimo.in_(niveis_alcancados(nivel)),
            ),
        )
        .order_by(Promocao.percentual.desc(), Promocao.id)
        .limit(1)
    )
