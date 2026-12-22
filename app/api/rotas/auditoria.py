from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.deps import Admin, Limit, Page, Sessao, erros
from app.api.schemas import AuditoriaSaida, Pagina
from app.infrastructure.consultas import paginar
from app.infrastructure.modelos import LogAuditoria

rotas = APIRouter(prefix="/auditoria", tags=["Auditoria"])


@rotas.get(
    "",
    summary="Consultar auditoria",
    response_model=Pagina[AuditoriaSaida],
    responses=erros(401, 403),
)
def consultar_auditoria(
    sessao: Sessao,
    _: Admin,
    acao: Annotated[str | None, Query(max_length=60, examples=["PEDIDO_CRIADO"])] = None,
    recurso: Annotated[str | None, Query(max_length=40, examples=["pedido"])] = None,
    recurso_id: Annotated[int | None, Query(alias="recursoId")] = None,
    page: Page = 1,
    limit: Limit = 10,
):
    """Registro de ações sensíveis, do mais novo ao mais antigo. **Perfil: ADMIN.**"""
    consulta = select(LogAuditoria).order_by(LogAuditoria.id.desc())
    if acao:
        consulta = consulta.where(LogAuditoria.acao == acao)
    if recurso:
        consulta = consulta.where(LogAuditoria.recurso == recurso)
    if recurso_id:
        consulta = consulta.where(LogAuditoria.recurso_id == recurso_id)
    dados, total = paginar(sessao, consulta, page, limit)
    return {"dados": dados, "page": page, "limit": limit, "total": total}
