from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import Cliente, Limit, Page, Sessao, erros
from app.api.schemas import Pagina, PontosSaida, SaldoSaida
from app.domain.fidelidade import desconto_do_nivel
from app.domain.pedido import CENTAVOS_POR_PONTO
from app.infrastructure.consultas import nivel_do_cliente, paginar
from app.infrastructure.modelos import ContaFidelidade, MovimentoPontos

rotas = APIRouter(prefix="/fidelidade", tags=["Fidelidade"])


@rotas.get(
    "/saldo", summary="Consultar saldo", response_model=SaldoSaida, responses=erros(401, 403)
)
def consultar_saldo(sessao: Sessao, ator: Cliente):
    """Saldo de pontos e nível, que sobe com a frequência. O resgate é feito em `usarPontos`, ao criar o pedido. **Perfil: CLIENTE.**"""
    conta = sessao.get(ContaFidelidade, ator.id)
    pontos = conta.saldo if conta else 0
    nivel = nivel_do_cliente(sessao, ator.id)
    return {
        "participa": nivel is not None,
        "pontos": pontos,
        "valor_em_reais": pontos * CENTAVOS_POR_PONTO / 100,
        "nivel": nivel,
        "desconto_percentual": desconto_do_nivel(nivel),
    }


@rotas.get(
    "/historico",
    summary="Consultar histórico",
    response_model=Pagina[PontosSaida],
    responses=erros(401, 403),
)
def consultar_historico(sessao: Sessao, ator: Cliente, page: Page = 1, limit: Limit = 10):
    """Ganhos, resgates e estornos de pontos. **Perfil: CLIENTE.**"""
    consulta = (
        select(MovimentoPontos)
        .where(MovimentoPontos.usuario_id == ator.id)
        .order_by(MovimentoPontos.id.desc())
    )
    dados, total = paginar(sessao, consulta, page, limit)
    return {"dados": dados, "page": page, "limit": limit, "total": total}
