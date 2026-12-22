import pytest

GERENTE = "gerente@raizes.com"


def test_cardapio_tem_preco_da_unidade(api):
    def preco(unidade):
        itens = api.get(f"/unidades/{unidade}/cardapio").json()["dados"]
        return next(i["preco"] for i in itens if i["nome"] == "Café da manhã completo")

    assert (preco(1), preco(2)) == (32.9, 34.9)


def test_paginacao(api):
    r = api.get("/produtos", params={"page": 2, "limit": 2}).json()
    assert [p["id"] for p in r["dados"]] == [3, 4] and r["total"] == 6
    assert api.get("/produtos", params={"limit": 101}).status_code == 422


def test_ciclo_de_vida_do_produto(api, como):
    admin = como("admin@raizes.com")
    corpo = {"nome": "Cartola", "categoria": "Doces", "preco": 16.9}
    r = api.post("/produtos", json=corpo, headers=admin)
    assert r.status_code == 201 and r.json()["preco"] == 16.9
    rota = f"/produtos/{r.json()['id']}"
    assert api.post("/produtos", json=corpo, headers=admin).status_code == 409
    assert api.patch(rota, json={"preco": 17.5}, headers=admin).json()["preco"] == 17.5
    assert api.patch(rota, json={"nome": None}, headers=admin).status_code == 422
    assert api.delete(rota, headers=admin).status_code == 204
    assert api.get(rota).status_code == 404


def test_produto_sem_estoque_aparece_indisponivel(api, como):
    r = api.post(
        "/estoque/movimentacoes",
        json={"unidadeId": 1, "produtoId": 4, "tipo": "SAIDA", "quantidade": 3},
        headers=como(GERENTE),
    )
    assert r.status_code == 201 and r.json()["saldoAtual"] == 0
    itens = api.get("/unidades/1/cardapio").json()["dados"]
    assert next(i for i in itens if i["produtoId"] == 4)["disponivel"] is False


def test_saida_maior_que_o_saldo(api, como, saldo):
    r = api.post(
        "/estoque/movimentacoes",
        json={"unidadeId": 1, "produtoId": 4, "tipo": "SAIDA", "quantidade": 4},
        headers=como(GERENTE),
    )
    assert r.status_code == 409 and r.json()["details"][0]["issue"] == "Disponível: 3"
    assert saldo(4) == 3


@pytest.mark.parametrize("quantidade", [0, -5, 1.5, "abc"])
def test_quantidade_invalida(api, como, quantidade):
    r = api.post(
        "/estoque/movimentacoes",
        json={"unidadeId": 1, "produtoId": 4, "tipo": "ENTRADA", "quantidade": quantidade},
        headers=como(GERENTE),
    )
    assert r.status_code == 422


def test_gerente_nao_opera_outra_unidade(api, como):
    r = api.post(
        "/estoque/movimentacoes",
        json={"unidadeId": 2, "produtoId": 1, "tipo": "ENTRADA", "quantidade": 5},
        headers=como(GERENTE),
    )
    assert r.status_code == 403 and r.json()["error"] == "FORA_DA_UNIDADE"


def test_promocao_da_unidade(api, como, pedir):
    corpo = {
        "nome": "Terça do cuscuz",
        "percentual": 20,
        "unidadeId": 1,
        "inicio": "2020-01-01T00:00:00-03:00",
        "fim": "2099-01-01T00:00:00-03:00",
    }
    gerente = como(GERENTE)
    assert (
        api.post("/promocoes", json={**corpo, "unidadeId": None}, headers=gerente).status_code
        == 403
    )
    r = api.post("/promocoes", json=corpo, headers=gerente)
    assert r.status_code == 201
    # Vale a maior: 20% da unidade em vez dos 10% do aplicativo.
    assert pedir().json()["descontoPromocao"] == 7.4
    api.delete(f"/promocoes/{r.json()['id']}", headers=gerente)
    assert pedir().json()["descontoPromocao"] == 3.7


def _cardapio(api, auth, unidade, produto, **campos):
    return api.put(f"/unidades/{unidade}/cardapio/{produto}", json=campos, headers=auth)


def test_cozinha_reduzida_nao_vende_prato_de_cozinha_completa(api, como):
    r = _cardapio(api, como("admin@raizes.com"), 3, 3)
    assert r.status_code == 409 and r.json()["error"] == "COZINHA_INCOMPATIVEL"
    nomes = [i["nome"] for i in api.get("/unidades/3/cardapio").json()["dados"]]
    assert "Café da manhã completo" not in nomes and "Tapioca de carne de sol" in nomes


def test_produto_que_passa_a_exigir_cozinha_sai_da_unidade_reduzida(api, como):
    api.patch("/produtos/1", json={"exigeCozinhaCompleta": True}, headers=como("admin@raizes.com"))
    itens = api.get("/unidades/3/cardapio").json()["dados"]
    assert next(i for i in itens if i["produtoId"] == 1)["disponivel"] is False


def test_produto_de_epoca(api, como, pedir):
    gerente = como(GERENTE)
    fora = {"vendaInicio": "2020-06-01", "vendaFim": "2020-06-30"}
    assert _cardapio(api, gerente, 1, 6, **fora).json()["disponivel"] is False
    assert pedir(produto=6).json()["error"] == "PRODUTO_INDISPONIVEL"
    dentro = {"vendaInicio": "2020-06-01", "vendaFim": "2099-06-30"}
    assert _cardapio(api, gerente, 1, 6, **dentro).json()["disponivel"] is True
    assert pedir(produto=6).status_code == 201
    invertido = {"vendaInicio": "2020-06-30", "vendaFim": "2020-06-01"}
    assert _cardapio(api, gerente, 1, 6, **invertido).status_code == 422


def test_receita_regional(api, como):
    r = _cardapio(api, como(GERENTE), 1, 1, descricaoLocal="Com carne de sol de Caruaru")
    assert r.json()["descricao"] == "Com carne de sol de Caruaru"
    outra = api.get("/unidades/2/cardapio").json()["dados"]
    assert next(i for i in outra if i["produtoId"] == 1)["descricao"].startswith("Com queijo")
