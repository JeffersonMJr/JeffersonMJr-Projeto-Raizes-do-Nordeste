import logging
from uuid import uuid4

from fastapi import FastAPI, Request
from sqlalchemy import text

from app.api import tratamento_erros
from app.api.deps import Sessao
from app.api.rotas import (
    auditoria,
    auth,
    catalogo,
    estoque,
    fidelidade,
    pagamentos,
    pedidos,
    relatorios,
    usuarios,
)
from app.api.schemas import ErroPadrao
from app.infrastructure.auditoria import request_id_atual

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

app = FastAPI(
    title="Raízes do Nordeste: API de pedidos",
    version="1.0.0",
    description=(
        "Pedidos multicanal da rede Raízes do Nordeste. Entre em `POST /auth/login`, copie o "
        "`accessToken` e use o botão **Authorize**. Todas as falhas seguem o modelo `ErroPadrao`."
    ),
    responses={422: {"model": ErroPadrao, "description": "Dados inválidos"}},
)
tratamento_erros.configurar(app)


@app.middleware("http")
async def identificar_requisicao(request: Request, proximo):
    request_id_atual.set(str(uuid4()))
    resposta = await proximo(request)
    resposta.headers["X-Request-Id"] = request_id_atual.get()
    return resposta


for rotas in (
    auth.rotas,
    usuarios.rotas,
    catalogo.unidades,
    catalogo.produtos,
    catalogo.promocoes,
    estoque.rotas,
    pedidos.rotas,
    pagamentos.rotas,
    fidelidade.rotas,
    relatorios.rotas,
    auditoria.rotas,
):
    app.include_router(rotas)


@app.get("/saude", summary="Verificar saúde", tags=["Saúde"])
def verificar_saude(sessao: Sessao) -> dict[str, str]:
    """Confere se a API responde e alcança o banco. **Público.**"""
    sessao.execute(text("SELECT 1"))
    return {"status": "ok"}
