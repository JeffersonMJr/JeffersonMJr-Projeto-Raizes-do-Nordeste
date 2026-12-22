"""Simula um pico: clientes disputando poucas unidades. Uso, com a API no ar e a carga aplicada:

python -m scripts.carga --pedidos 300 --simultaneos 20
"""

import argparse
import statistics
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import httpx

SENHA = "Senha@123"
PRODUTO = 5


def main() -> None:
    opcoes = argparse.ArgumentParser(description=__doc__)
    opcoes.add_argument("--url", default="http://localhost:8000")
    opcoes.add_argument("--pedidos", type=int, default=300)
    opcoes.add_argument("--simultaneos", type=int, default=20)
    args = opcoes.parse_args()

    with httpx.Client(base_url=args.url, timeout=60) as api:

        def entrar(email: str) -> dict:
            r = api.post("/auth/login", json={"email": email, "senha": SENHA})
            r.raise_for_status()
            return {"Authorization": f"Bearer {r.json()['accessToken']}"}

        def saldo() -> int:
            r = api.get("/estoque", params={"unidadeId": 1, "limit": 100}, headers=gerente)
            return next(s["quantidade"] for s in r.json()["dados"] if s["produtoId"] == PRODUTO)

        def pedir(_: int) -> tuple[int, float]:
            corpo = {
                "canalPedido": "TOTEM",
                "unidadeId": 1,
                "itens": [{"produtoId": PRODUTO, "quantidade": 1}],
                "formaPagamento": "MOCK",
            }
            inicio = time.perf_counter()
            r = api.post("/pedidos", json=corpo, headers=totem)
            return r.status_code, (time.perf_counter() - inicio) * 1000

        gerente, totem = entrar("gerente@raizes.com"), entrar("totem@raizes.com")
        antes = saldo()
        inicio = time.perf_counter()
        with ThreadPoolExecutor(args.simultaneos) as fila:
            respostas = list(fila.map(pedir, range(args.pedidos)))
        duracao = time.perf_counter() - inicio
        depois = saldo()

    codigos = Counter(codigo for codigo, _ in respostas)
    tempos = [ms for _, ms in respostas]
    print(
        f"Respostas: {dict(codigos)} em {duracao:.1f} s ({args.pedidos / duracao:.0f} por segundo)"
    )
    print(
        f"Tempo (ms): mediana {statistics.median(tempos):.0f}, "
        f"p95 {statistics.quantiles(tempos, n=20)[-1]:.0f}, máximo {max(tempos):.0f}"
    )
    print(f"Estoque: {antes} antes, {depois} depois, {codigos[201]} vendidos")
    print("Estoque coerente." if antes - depois == codigos[201] else "ERRO: estoque não confere.")


if __name__ == "__main__":
    main()
