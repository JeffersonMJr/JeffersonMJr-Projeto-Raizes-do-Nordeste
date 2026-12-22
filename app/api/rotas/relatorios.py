from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import Gestao, Sessao, erros
from app.api.schemas import MaisVendidosSaida, VendasSaida
from app.application import relatorios
from app.application.relatorios import Agrupamento

rotas = APIRouter(prefix="/relatorios", tags=["Relatórios"])
Inicio = Annotated[date | None, Query(description="Padrão: 30 dias até a data final")]
Fim = Annotated[date | None, Query(description="Padrão: hoje")]
UnidadeId = Annotated[int | None, Query(alias="unidadeId")]


@rotas.get(
    "/vendas",
    summary="Relatório de vendas",
    response_model=VendasSaida,
    responses=erros(401, 403, 404),
)
def relatorio_de_vendas(
    sessao: Sessao,
    ator: Gestao,
    agrupar_por: Annotated[Agrupamento, Query(alias="agruparPor")] = Agrupamento.UNIDADE,
    inicio: Inicio = None,
    fim: Fim = None,
    unidade_id: UnidadeId = None,
):
    """Faturamento, descontos e ticket médio por unidade, região ou canal.

    **Perfis: ADMIN (rede), GERENTE (própria unidade).**"""
    return relatorios.vendas(sessao, ator, agrupar_por, inicio, fim, unidade_id)


@rotas.get(
    "/produtos",
    summary="Produtos mais vendidos",
    response_model=MaisVendidosSaida,
    responses=erros(401, 403, 404),
)
def produtos_mais_vendidos(
    sessao: Sessao,
    ator: Gestao,
    inicio: Inicio = None,
    fim: Fim = None,
    unidade_id: UnidadeId = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
):
    """Produtos em ordem de quantidade vendida.

    **Perfis: ADMIN (rede), GERENTE (própria unidade).**"""
    return relatorios.mais_vendidos(sessao, ator, inicio, fim, unidade_id, limit)
