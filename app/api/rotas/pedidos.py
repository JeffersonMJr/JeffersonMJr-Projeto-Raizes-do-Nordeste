from typing import Annotated

from fastapi import APIRouter, Header, Query, Response
from sqlalchemy import select

from app.api.deps import Autenticado, Gateway, Limit, Page, Sessao, erros, exige
from app.api.schemas import (
    CancelamentoEntrada,
    Pagina,
    PedidoDetalhe,
    PedidoEntrada,
    PedidoSaida,
    StatusEntrada,
)
from app.application import pedidos
from app.application.acesso import buscar_pedido
from app.domain.enums import CanalPedido, Perfil, StatusPedido
from app.infrastructure.consultas import paginar
from app.infrastructure.modelos import Pedido, Usuario

rotas = APIRouter(prefix="/pedidos", tags=["Pedidos"])
QuemPede = Annotated[Usuario, exige(Perfil.CLIENTE, Perfil.TOTEM, Perfil.ATENDENTE)]
Operacao = Annotated[Usuario, exige(Perfil.COZINHA, Perfil.ATENDENTE, Perfil.GERENTE, Perfil.ADMIN)]
QuemCancela = Annotated[
    Usuario,
    exige(Perfil.CLIENTE, Perfil.TOTEM, Perfil.ATENDENTE, Perfil.GERENTE, Perfil.ADMIN),
]


@rotas.post(
    "",
    summary="Criar pedido",
    response_model=PedidoSaida,
    status_code=201,
    responses={
        200: {"model": PedidoSaida, "description": "Repetição da mesma Idempotency-Key"},
        **erros(401, 403, 404, 409),
    },
)
def criar_pedido(
    corpo: PedidoEntrada,
    sessao: Sessao,
    ator: QuemPede,
    resposta: Response,
    idempotency_key: Annotated[
        str | None, Header(max_length=100, description="Evita pedido duplicado em reenvios")
    ] = None,
):
    """Cria o pedido, calcula o total e reserva o estoque. **Perfis: CLIENTE, TOTEM, ATENDENTE.**"""
    novo = pedidos.NovoPedido(
        unidade_id=corpo.unidade_id,
        canal=corpo.canal_pedido,
        itens=[pedidos.NovoItem(i.produto_id, i.quantidade) for i in corpo.itens],
        forma_pagamento=corpo.forma_pagamento,
        cliente_id=corpo.cliente_id,
        usar_pontos=corpo.usar_pontos,
    )
    pedido, criado = pedidos.criar(sessao, ator, novo, idempotency_key)
    if not criado:
        resposta.status_code = 200
    return pedido


@rotas.get("", summary="Listar pedidos", response_model=Pagina[PedidoSaida], responses=erros(401))
def listar_pedidos(
    sessao: Sessao,
    ator: Autenticado,
    canal: Annotated[CanalPedido | None, Query(alias="canalPedido")] = None,
    status: StatusPedido | None = None,
    unidade_id: Annotated[int | None, Query(alias="unidadeId")] = None,
    page: Page = 1,
    limit: Limit = 10,
):
    """Lista e filtra por canal, status e unidade. Cada perfil só vê o que lhe cabe.

    **Cliente e totem:** os próprios. **Equipe:** os da unidade. **ADMIN:** todos."""
    consulta = select(Pedido).order_by(Pedido.id.desc())
    if ator.perfil == Perfil.CLIENTE:
        consulta = consulta.where(Pedido.cliente_id == ator.id)
    elif ator.perfil == Perfil.TOTEM:
        consulta = consulta.where(Pedido.criado_por_id == ator.id)
    elif ator.perfil != Perfil.ADMIN:
        consulta = consulta.where(Pedido.unidade_id == ator.unidade_id)
    if canal:
        consulta = consulta.where(Pedido.canal_pedido == canal)
    if status:
        consulta = consulta.where(Pedido.status == status)
    if unidade_id:
        consulta = consulta.where(Pedido.unidade_id == unidade_id)
    dados, total = paginar(sessao, consulta, page, limit)
    return {"dados": dados, "page": page, "limit": limit, "total": total}


@rotas.get(
    "/{pedido_id}",
    summary="Consultar pedido",
    response_model=PedidoDetalhe,
    responses=erros(401, 404),
)
def consultar_pedido(pedido_id: int, sessao: Sessao, ator: Autenticado):
    """Mostra o pedido com o histórico de status. **Dono, equipe da unidade ou ADMIN.**"""
    return buscar_pedido(sessao, ator, pedido_id)


@rotas.patch(
    "/{pedido_id}/status",
    summary="Atualizar status",
    response_model=PedidoDetalhe,
    responses=erros(401, 403, 404, 409),
)
def atualizar_status(pedido_id: int, corpo: StatusEntrada, sessao: Sessao, ator: Operacao):
    """Avança o pedido. **EM_PREPARO e PRONTO: COZINHA. ENTREGUE: ATENDENTE. GERENTE e ADMIN: todos.**"""
    return pedidos.atualizar_status(sessao, ator, pedido_id, corpo.status)


@rotas.post(
    "/{pedido_id}/cancelamento",
    summary="Cancelar pedido",
    response_model=PedidoDetalhe,
    responses=erros(401, 403, 404, 409),
)
def cancelar_pedido(
    pedido_id: int, corpo: CancelamentoEntrada, sessao: Sessao, gateway: Gateway, ator: QuemCancela
):
    """Cancela e devolve estoque, pontos e pagamento. Com o preparo iniciado, só a gerência.

    **Perfis: CLIENTE (o próprio), TOTEM, ATENDENTE, GERENTE, ADMIN.**"""
    return pedidos.cancelar(sessao, gateway, ator, pedido_id, corpo.motivo)
