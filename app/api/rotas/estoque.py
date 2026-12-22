from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.deps import Gestao, Limit, Page, Sessao, erros, exige
from app.api.schemas import (
    EstoqueSaida,
    MovimentoCriado,
    MovimentoEntrada,
    MovimentoSaida,
    Pagina,
)
from app.application import estoque
from app.application.acesso import buscar_unidade, exigir_unidade
from app.domain.enums import Perfil, TipoMovimentoEstoque
from app.infrastructure.consultas import paginar
from app.infrastructure.modelos import Estoque, MovimentoEstoque, Usuario

rotas = APIRouter(prefix="/estoque", tags=["Estoque"])
Consulta = Annotated[Usuario, exige(Perfil.ADMIN, Perfil.GERENTE, Perfil.ATENDENTE, Perfil.COZINHA)]
UnidadeId = Annotated[int, Query(alias="unidadeId", examples=[1])]


@rotas.get(
    "",
    summary="Consultar saldos",
    response_model=Pagina[EstoqueSaida],
    responses=erros(401, 403, 404),
)
def consultar_saldos(
    sessao: Sessao, ator: Consulta, unidade_id: UnidadeId, page: Page = 1, limit: Limit = 10
):
    """Saldo por produto em uma unidade. **Perfis internos da unidade e ADMIN.**"""
    buscar_unidade(sessao, unidade_id)
    exigir_unidade(ator, unidade_id)
    consulta = select(Estoque).where(Estoque.unidade_id == unidade_id).order_by(Estoque.produto_id)
    linhas, total = paginar(sessao, consulta, page, limit)
    dados = [
        {
            "unidade_id": s.unidade_id,
            "produto_id": s.produto_id,
            "produto": s.produto.nome,
            "quantidade": s.quantidade,
        }
        for s in linhas
    ]
    return {"dados": dados, "page": page, "limit": limit, "total": total}


@rotas.post(
    "/movimentacoes",
    summary="Movimentar estoque",
    response_model=MovimentoCriado,
    status_code=201,
    responses=erros(401, 403, 404, 409),
)
def movimentar_estoque(corpo: MovimentoEntrada, sessao: Sessao, ator: Gestao):
    """Registra entrada ou saída manual. **Perfis: ADMIN, GERENTE da unidade.**"""
    movimento, saldo = estoque.movimentar(
        sessao,
        ator,
        corpo.unidade_id,
        corpo.produto_id,
        TipoMovimentoEstoque(corpo.tipo),
        corpo.quantidade,
        corpo.motivo,
    )
    return {**MovimentoSaida.model_validate(movimento).model_dump(), "saldo_atual": saldo}


@rotas.get(
    "/movimentacoes",
    summary="Listar movimentações",
    response_model=Pagina[MovimentoSaida],
    responses=erros(401, 403, 404),
)
def listar_movimentacoes(
    sessao: Sessao,
    ator: Gestao,
    unidade_id: UnidadeId,
    produto_id: Annotated[int | None, Query(alias="produtoId")] = None,
    page: Page = 1,
    limit: Limit = 10,
):
    """Histórico do estoque, do mais novo ao mais antigo. **Perfis: ADMIN, GERENTE da unidade.**"""
    buscar_unidade(sessao, unidade_id)
    exigir_unidade(ator, unidade_id)
    consulta = (
        select(MovimentoEstoque)
        .join(Estoque, Estoque.id == MovimentoEstoque.estoque_id)
        .where(Estoque.unidade_id == unidade_id)
        .order_by(MovimentoEstoque.id.desc())
    )
    if produto_id:
        consulta = consulta.where(Estoque.produto_id == produto_id)
    dados, total = paginar(sessao, consulta, page, limit)
    return {"dados": dados, "page": page, "limit": limit, "total": total}
