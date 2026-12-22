from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import obter_config


class Base(DeclarativeBase):
    pass


_sqlite = obter_config().database_url.startswith("sqlite")
engine = create_engine(
    obter_config().database_url,
    connect_args={"check_same_thread": False, "timeout": 15} if _sqlite else {},
)

if _sqlite:

    @event.listens_for(engine, "connect")
    def _configurar_sqlite(conexao, _):
        # O SQLite só verifica chaves estrangeiras quando isso é ligado em cada conexão.
        conexao.execute("PRAGMA foreign_keys=ON")
        conexao.execute("PRAGMA journal_mode=WAL")


SessaoLocal = sessionmaker(engine, expire_on_commit=False)


def obter_sessao() -> Iterator[Session]:
    with SessaoLocal() as sessao:
        yield sessao
