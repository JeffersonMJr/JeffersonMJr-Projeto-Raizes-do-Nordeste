from fastapi import APIRouter

from app.api.deps import Sessao, erros
from app.api.schemas import LoginEntrada, LoginSaida
from app.application import usuarios
from app.config import obter_config

rotas = APIRouter(prefix="/auth", tags=["Autenticação"])


@rotas.post("/login", summary="Login", response_model=LoginSaida, responses=erros(401))
def login(corpo: LoginEntrada, sessao: Sessao):
    """Autentica e devolve o token JWT. **Público.**"""
    token, usuario = usuarios.entrar(sessao, corpo.email, corpo.senha)
    return LoginSaida(
        access_token=token,
        token_type="Bearer",
        expires_in=obter_config().jwt_expira_segundos,
        user=usuario,
    )
