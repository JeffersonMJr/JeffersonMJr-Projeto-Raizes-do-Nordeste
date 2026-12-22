import pytest

ADMIN, GERENTE = "admin@raizes.com", "gerente@raizes.com"


@pytest.fixture
def vendas_feitas(pedir, pagar):
    """Duas vendas no Recife e uma em Salvador; um pedido sem pagamento não conta."""
    for extra in ({}, {"canal": "WEB"}, {"unidadeId": 2, "canal": "WEB"}):
        pagar(pedir(**extra).json()["id"])
    pedir()


def _vendas(api, auth, **filtros):
    r = api.get("/relatorios/vendas", params=filtros, headers=auth)
    assert r.status_code == 200, r.text
    return {linha["grupo"]: linha for linha in r.json()["linhas"]}


def test_vendas_por_unidade_regiao_e_canal(api, como, vendas_feitas):
    admin = como(ADMIN)
    unidades = _vendas(api, admin)
    assert unidades["Raízes Recife Antigo"] == {
        "grupo": "Raízes Recife Antigo",
        "pedidos": 2,
        "faturamento": 70.3,
        "descontos": 3.7,
        "ticketMedio": 35.15,
    }
    assert unidades["Raízes Pelourinho"]["pedidos"] == 1
    assert _vendas(api, admin, agruparPor="REGIAO")["Nordeste"]["pedidos"] == 3
    canais = _vendas(api, admin, agruparPor="CANAL")
    assert (canais["APP"]["pedidos"], canais["WEB"]["pedidos"]) == (1, 2)


def test_gerente_so_ve_a_propria_unidade(api, como, vendas_feitas):
    assert list(_vendas(api, como(GERENTE))) == ["Raízes Recife Antigo"]
    r = api.get("/relatorios/vendas", params={"unidadeId": 2}, headers=como(GERENTE))
    assert r.status_code == 403


def test_cancelado_sai_do_relatorio_e_periodo_e_respeitado(api, maria, como, pedir, pagar):
    pedido = pedir().json()["id"]
    pagar(pedido)
    assert _vendas(api, como(ADMIN), inicio="2020-01-01", fim="2020-01-31") == {}
    api.post(f"/pedidos/{pedido}/cancelamento", json={}, headers=maria)
    assert _vendas(api, como(ADMIN)) == {}
    r = api.get(
        "/relatorios/vendas",
        params={"inicio": "2020-02-01", "fim": "2020-01-01"},
        headers=como(ADMIN),
    )
    assert r.status_code == 422


def test_produtos_mais_vendidos(api, como, pedir, pagar):
    itens = [{"produtoId": 1, "quantidade": 1}, {"produtoId": 5, "quantidade": 4}]
    pagar(pedir(itens=itens).json()["id"])
    r = api.get("/relatorios/produtos", headers=como(ADMIN)).json()
    assert [(x["nome"], x["quantidade"]) for x in r["linhas"]] == [
        ("Suco de cajá", 4),
        ("Tapioca de carne de sol", 1),
    ]


def test_cliente_nao_ve_relatorio(api, maria):
    assert api.get("/relatorios/vendas", headers=maria).status_code == 403
