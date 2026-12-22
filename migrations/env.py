from alembic import context

from app.infrastructure import modelos  # noqa: F401  registra as tabelas
from app.infrastructure.banco import Base, engine


def executar() -> None:
    with engine.connect() as conexao:
        if conexao.dialect.name == "sqlite":
            # O SQLite recria a tabela para alterá-la; com as chaves ligadas, isso falharia.
            conexao.exec_driver_sql("PRAGMA foreign_keys=OFF")
            conexao.commit()
        context.configure(
            connection=conexao,
            target_metadata=Base.metadata,
            render_as_batch=True,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


executar()
