import os
import shutil
import tempfile
from pathlib import Path

_PASTA = Path(tempfile.mkdtemp(prefix="raizes-testes-"))
_BANCO = _PASTA / "teste.db"
_MODELO = _PASTA / "modelo.db"
# Definido antes de importar a aplicação: os testes nunca tocam no banco do .env.
os.environ["DATABASE_URL"] = f"sqlite:///{_BANCO}"
os.environ["JWT_SECRET"] = "segredo-usado-somente-nos-testes-automatizados"

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.infrastructure.banco import SessaoLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from scripts.seed import SENHA, popular  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _banco_modelo():
    """Aplica as migrations reais e a carga uma vez; cada teste recebe uma cópia."""
    command.upgrade(Config("alembic.ini"), "head")
    with SessaoLocal() as sessao:
        popular(sessao)
    engine.dispose()
    shutil.copy(_BANCO, _MODELO)
    yield
    engine.dispose()
    shutil.rmtree(_PASTA)


@pytest.fixture(autouse=True)
def _banco_limpo(_banco_modelo):
    engine.dispose()
    for sufixo in ("-wal", "-shm"):
        Path(f"{_BANCO}{sufixo}").unlink(missing_ok=True)
    shutil.copy(_MODELO, _BANCO)


@pytest.fixture
def sessao():
    with SessaoLocal() as s:
        yield s


@pytest.fixture
def api():
    with TestClient(app) as cliente:
        yield cliente


@pytest.fixture
def como(api):
    """Cabeçalho de autenticação de uma conta da carga: como("maria@exemplo.com")."""

    def entrar(email: str) -> dict:
        r = api.post("/auth/login", json={"email": email, "senha": SENHA})
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['accessToken']}"}

    return entrar


@pytest.fixture
def maria(como):
    return como("maria@exemplo.com")


@pytest.fixture
def pedir(api, maria):
    def criar(produto=1, quantidade=2, canal="APP", auth=None, chave=None, **extra):
        cabecalhos = dict(auth or maria)
        if chave:
            cabecalhos["Idempotency-Key"] = chave
        corpo = {
            "canalPedido": canal,
            "unidadeId": 1,
            "itens": [{"produtoId": produto, "quantidade": quantidade}],
            "formaPagamento": "MOCK",
            **extra,
        }
        return api.post("/pedidos", json=corpo, headers=cabecalhos)

    return criar


@pytest.fixture
def pagar(api, maria):
    def cobrar(pedido_id, resultado="APROVADO", auth=None):
        return api.post(
            "/pagamentos",
            json={"pedidoId": pedido_id, "simularResultado": resultado},
            headers=auth or maria,
        )

    return cobrar


@pytest.fixture
def saldo(api, como):
    def consultar(produto=1, unidade=1):
        r = api.get(
            "/estoque",
            params={"unidadeId": unidade, "limit": 100},
            headers=como("admin@raizes.com"),
        )
        return next(s["quantidade"] for s in r.json()["dados"] if s["produtoId"] == produto)

    return consultar


@pytest.fixture
def avancar(api, como):
    def mudar(pedido_id, status, email):
        return api.patch(
            f"/pedidos/{pedido_id}/status", json={"status": status}, headers=como(email)
        )

    return mudar


@pytest.fixture
def entregar(pagar, avancar):
    def concluir(pedido_id):
        assert pagar(pedido_id).status_code == 201
        assert avancar(pedido_id, "EM_PREPARO", "cozinha@raizes.com").status_code == 200
        assert avancar(pedido_id, "PRONTO", "cozinha@raizes.com").status_code == 200
        r = avancar(pedido_id, "ENTREGUE", "atendente@raizes.com")
        assert r.status_code == 200
        return r.json()

    return concluir
