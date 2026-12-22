from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import Autenticado, Gateway, Sessao, erros, exige
from app.api.schemas import PagamentoCriado, PagamentoEntrada, PagamentoSaida
from app.application import pagamentos
from app.application.acesso import buscar_pedido
from app.domain.enums import Perfil
from app.infrastructure.modelos import Usuario

rotas = APIRouter(prefix="/pagamentos", tags=["Pagamentos"])
QuemPaga = Annotated[
    Usuario,
    exige(Perfil.CLIENTE, Perfil.TOTEM, Perfil.ATENDENTE, Perfil.GERENTE, Perfil.ADMIN),
]


@rotas.post(
    "",
    summary="Solicitar pagamento",
    response_model=PagamentoCriado,
    status_code=201,
    responses=erros(401, 403, 404, 409, 503),
)
def solicitar_pagamento(corpo: PagamentoEntrada, sessao: Sessao, gateway: Gateway, ator: QuemPaga):
    """Envia a cobrança ao gateway simulado e atualiza o pedido.

    A recusa também responde 201: a tentativa foi registrada, com `status` RECUSADO.
    **Perfis: CLIENTE (o próprio), TOTEM, ATENDENTE, GERENTE, ADMIN.**"""
    pagamento, status_pedido = pagamentos.pagar(
        sessao, gateway, ator, corpo.pedido_id, corpo.simular_resultado
    )
    return {
        **PagamentoSaida.model_validate(pagamento).model_dump(),
        "status_pedido": status_pedido,
        "retorno_gateway": pagamento.retorno_gateway,
    }


@rotas.get(
    "", summary="Listar pagamentos", response_model=list[PagamentoSaida], responses=erros(401, 404)
)
def listar_pagamentos(
    sessao: Sessao, ator: Autenticado, pedido_id: Annotated[int, Query(alias="pedidoId")]
):
    """Tentativas de pagamento de um pedido. **Dono, equipe da unidade ou ADMIN.**"""
    return buscar_pedido(sessao, ator, pedido_id).pagamentos
