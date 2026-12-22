from typing import Annotated

from fastapi import Depends, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.api.schemas import ErroPadrao
from app.domain.enums import Perfil
from app.domain.erros import NaoAutenticado, SemPermissao
from app.domain.pagamento import GatewayPagamento
from app.infrastructure.banco import obter_sessao
from app.infrastructure.gateway_mock import obter_gateway
from app.infrastructure.modelos import Usuario
from app.infrastructure.seguranca import ler_token

_portador = HTTPBearer(auto_error=False, description="accessToken devolvido por POST /auth/login")

Sessao = Annotated[Session, Depends(obter_sessao)]
Gateway = Annotated[GatewayPagamento, Depends(obter_gateway)]
Page = Annotated[int, Query(ge=1, description="Página, a partir de 1")]
Limit = Annotated[int, Query(ge=1, le=100, description="Itens por página")]


def usuario_atual(
    sessao: Sessao,
    credencial: Annotated[HTTPAuthorizationCredentials | None, Depends(_portador)],
) -> Usuario:
    if not credencial:
        raise NaoAutenticado("NAO_AUTENTICADO", "Envie o token no cabeçalho Authorization.")
    # O perfil vem do banco a cada chamada: uma conta anonimizada perde o acesso na hora.
    usuario = sessao.get(Usuario, ler_token(credencial.credentials))
    if not usuario or usuario.anonimizado_em:
        raise NaoAutenticado("TOKEN_INVALIDO", "Token ausente, inválido ou expirado.")
    return usuario


Autenticado = Annotated[Usuario, Depends(usuario_atual)]


def exige(*perfis: Perfil):
    def verificar(usuario: Autenticado) -> Usuario:
        if usuario.perfil not in perfis:
            raise SemPermissao("SEM_PERMISSAO", "Seu perfil não tem acesso a esta operação.")
        return usuario

    return Depends(verificar)


Admin = Annotated[Usuario, exige(Perfil.ADMIN)]
Gestao = Annotated[Usuario, exige(Perfil.ADMIN, Perfil.GERENTE)]
Cliente = Annotated[Usuario, exige(Perfil.CLIENTE)]

_DESCRICOES = {
    401: "Não autenticado",
    403: "Sem permissão",
    404: "Não encontrado",
    409: "Conflito com uma regra de negócio",
    503: "Serviço externo indisponível",
}


def erros(*codigos: int) -> dict:
    return {c: {"model": ErroPadrao, "description": _DESCRICOES[c]} for c in codigos}
