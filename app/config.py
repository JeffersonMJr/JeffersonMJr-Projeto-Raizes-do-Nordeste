from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./raizes.db"
    # Sem valor padrão de propósito: a API não sobe com um segredo conhecido.
    jwt_secret: str = Field(min_length=32)
    jwt_expira_segundos: int = 3600
    pedido_expira_minutos: int = 30
    gateway_tentativas: int = Field(default=3, ge=1)


@lru_cache
def obter_config() -> Config:
    return Config()
