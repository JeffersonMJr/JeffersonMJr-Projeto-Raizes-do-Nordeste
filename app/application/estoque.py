from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.application.acesso import buscar_unidade, exigir_unidade
from app.domain.enums import TipoMovimentoEstoque as Tipo
from app.domain.erros import Conflito, NaoEncontrado, detalhe
from app.infrastructure.auditoria import registrar
from app.infrastructure.modelos import Estoque, MovimentoEstoque, Produto, Usuario


def baixar(sessao: Session, unidade_id: int, produto_id: int, quantidade: int) -> int | None:
    """Baixa atômica: a condição no próprio UPDATE impede vender a mesma unidade duas vezes."""
    return sessao.scalar(
        update(Estoque)
        .where(
            Estoque.unidade_id == unidade_id,
            Estoque.produto_id == produto_id,
            Estoque.quantidade >= quantidade,
        )
        .values(quantidade=Estoque.quantidade - quantidade)
        .returning(Estoque.id)
        .execution_options(synchronize_session=False)
    )


def repor(sessao: Session, unidade_id: int, produto_id: int, quantidade: int) -> int | None:
    return sessao.scalar(
        update(Estoque)
        .where(Estoque.unidade_id == unidade_id, Estoque.produto_id == produto_id)
        .values(quantidade=Estoque.quantidade + quantidade)
        .returning(Estoque.id)
        .execution_options(synchronize_session=False)
    )


def saldo(sessao: Session, unidade_id: int, produto_id: int) -> int:
    return (
        sessao.scalar(
            select(Estoque.quantidade).where(
                Estoque.unidade_id == unidade_id, Estoque.produto_id == produto_id
            )
        )
        or 0
    )


def movimentar(
    sessao: Session,
    ator: Usuario,
    unidade_id: int,
    produto_id: int,
    tipo: Tipo,
    quantidade: int,
    motivo: str,
) -> tuple[MovimentoEstoque, int]:
    buscar_unidade(sessao, unidade_id)
    exigir_unidade(ator, unidade_id)
    if not sessao.get(Produto, produto_id):
        raise NaoEncontrado("PRODUTO_NAO_ENCONTRADO", "Produto não encontrado.")

    if tipo == Tipo.ENTRADA:
        estoque_id = repor(sessao, unidade_id, produto_id, quantidade)
        if estoque_id is None:
            novo = Estoque(unidade_id=unidade_id, produto_id=produto_id, quantidade=quantidade)
            sessao.add(novo)
            sessao.flush()
            estoque_id = novo.id
    else:
        estoque_id = baixar(sessao, unidade_id, produto_id, quantidade)
        if estoque_id is None:
            disponivel = saldo(sessao, unidade_id, produto_id)
            raise Conflito(
                "ESTOQUE_INSUFICIENTE",
                "A saída é maior que o saldo da unidade.",
                [detalhe("quantidade", f"Disponível: {disponivel}")],
            )

    movimento = MovimentoEstoque(
        estoque_id=estoque_id, tipo=tipo, quantidade=quantidade, motivo=motivo, usuario_id=ator.id
    )
    sessao.add(movimento)
    sessao.flush()
    registrar(
        sessao, "ESTOQUE_MOVIMENTADO", "estoque", estoque_id, ator.id,
        tipo=tipo, quantidade=quantidade, produtoId=produto_id, unidadeId=unidade_id,
    )  # fmt: skip
    novo_saldo = saldo(sessao, unidade_id, produto_id)
    sessao.commit()
    return movimento, novo_saldo
