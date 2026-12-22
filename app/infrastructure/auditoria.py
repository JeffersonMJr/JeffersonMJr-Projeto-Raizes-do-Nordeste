import json
import logging
from contextvars import ContextVar

from sqlalchemy.orm import Session

from app.infrastructure.modelos import LogAuditoria

request_id_atual: ContextVar[str] = ContextVar("request_id", default="-")
_log = logging.getLogger("raizes.auditoria")


def registrar(
    sessao: Session,
    acao: str,
    recurso: str,
    recurso_id: int | None = None,
    usuario_id: int | None = None,
    **detalhes,
) -> None:
    """Grava na mesma transação da ação. Os detalhes levam ids e status, nunca nome, e-mail ou senha."""
    sessao.add(
        LogAuditoria(
            usuario_id=usuario_id,
            acao=acao,
            recurso=recurso,
            recurso_id=recurso_id,
            detalhes=detalhes,
            request_id=request_id_atual.get(),
        )
    )
    _log.info(
        json.dumps(
            {
                "acao": acao,
                "recurso": recurso,
                "recursoId": recurso_id,
                "usuarioId": usuario_id,
                "requestId": request_id_atual.get(),
                **detalhes,
            }
        )
    )
