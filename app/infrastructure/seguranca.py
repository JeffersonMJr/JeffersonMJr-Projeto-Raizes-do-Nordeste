from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.config import obter_config
from app.domain.erros import NaoAutenticado

_hasher = PasswordHasher()
# Usado quando o e-mail não existe, para o login levar o mesmo tempo nos dois casos.
_HASH_FICTICIO = _hasher.hash("senha-ficticia")


def gerar_hash(senha: str) -> str:
    return _hasher.hash(senha)


def senha_confere(senha: str, senha_hash: str | None) -> bool:
    try:
        valida = _hasher.verify(senha_hash or _HASH_FICTICIO, senha)
    except (VerificationError, InvalidHashError):
        return False
    return valida and senha_hash is not None


def criar_token(usuario_id: int) -> str:
    agora = datetime.now(UTC)
    expira = agora + timedelta(seconds=obter_config().jwt_expira_segundos)
    return jwt.encode(
        {"sub": str(usuario_id), "iat": agora, "exp": expira},
        obter_config().jwt_secret,
        algorithm="HS256",
    )


def ler_token(token: str) -> int:
    try:
        dados = jwt.decode(
            token,
            obter_config().jwt_secret,
            algorithms=["HS256"],
            options={"require": ["exp", "sub"]},
        )
        return int(dados["sub"])
    except (jwt.InvalidTokenError, ValueError):
        raise NaoAutenticado("TOKEN_INVALIDO", "Token ausente, inválido ou expirado.") from None
