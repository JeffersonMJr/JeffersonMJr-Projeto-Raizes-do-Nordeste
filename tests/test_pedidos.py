from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from app.infrastructure.modelos import LogAuditoria, Pagamento, Pedido, agora


def test_fluxo_completo(api, maria, pedir, entregar, saldo):
    r = pedir()
    assert r.status_code == 201
    pedido = r.json()
    assert pedido["status"] == "AGUARDANDO_PAGAMENTO"
    assert (pedido["subtotal"], pedido["descontoPromocao"], pedido["total"]) == (37.0, 3.7, 33.3)
    assert saldo() == 48

    final = entregar(pedido["id"])
    assert [h["status"] for h in final["historico"]] == [
        "AGUARDANDO_PAGAMENTO", "PAGO", "EM_PREPARO", "PRONTO", "ENTREGUE",
    ]  # fmt: skip
    assert api.get("/fidelidade/saldo", headers=maria).json()["pontos"] == 33


def test_canal_obrigatorio_e_valido(api, maria, pedir):
    corpo = {"unidadeId": 1, "itens": [{"produtoId": 1, "quantidade": 1}], "formaPagamento": "MOCK"}
    r = api.post("/pedidos", json=corpo, headers=maria)
    assert r.status_code == 422
    assert r.json()["details"] == [{"field": "canalPedido", "issue": "Campo obrigatório"}]
    assert pedir(canal="FAX").status_code == 422


def test_filtro_por_canal_e_status(api, como, pedir, pagar):
    totem = como("totem@raizes.com")
    pedir(canal="APP")
    pedir(canal="WEB")
    pago = pedir(canal="TOTEM", auth=totem).json()["id"]
    pagar(pago, auth=totem)

    def ids(**filtro):
        r = api.get("/pedidos", params=filtro, headers=como("gerente@raizes.com"))
        return [p["id"] for p in r.json()["dados"]]

    assert ids(canalPedido="TOTEM") == [pago]
    assert ids(canalPedido="TOTEM", status="AGUARDANDO_PAGAMENTO") == []
    assert len(ids()) == 3


def test_canal_incompativel_com_o_perfil(como, pedir):
    assert pedir(canal="BALCAO").status_code == 403
    assert pedir(canal="APP", auth=como("totem@raizes.com")).status_code == 403


def test_produto_e_unidade_inexistentes(pedir):
    r = pedir(produto=999)
    assert r.status_code == 404 and r.json()["details"][0]["field"] == "itens[0].produtoId"
    assert pedir(unidadeId=999).status_code == 404


def test_estoque_insuficiente_nao_reserva_nada(api, maria, pedir, saldo):
    itens = [{"produtoId": 1, "quantidade": 1}, {"produtoId": 4, "quantidade": 4}]
    r = pedir(itens=itens)
    assert r.status_code == 409
    assert r.json()["error"] == "ESTOQUE_INSUFICIENTE"
    assert r.json()["details"] == [{"field": "itens[1].quantidade", "issue": "Disponível: 3"}]
    assert (saldo(1), saldo(4)) == (50, 3)
    assert api.get("/pedidos", headers=maria).json()["total"] == 0


def test_disputa_pela_ultima_unidade(pedir, saldo):
    with ThreadPoolExecutor(8) as fila:
        codigos = list(fila.map(lambda _: pedir(produto=4, quantidade=1).status_code, range(8)))
    assert sorted(codigos) == [201] * 3 + [409] * 5
    assert saldo(4) == 0


def test_idempotencia(pedir, saldo):
    primeiro, segundo = pedir(chave="abc"), pedir(chave="abc")
    assert (primeiro.status_code, segundo.status_code) == (201, 200)
    assert primeiro.json()["id"] == segundo.json()["id"]
    assert saldo() == 48
    assert pedir(chave="abc", quantidade=5).json()["error"] == "CHAVE_REUTILIZADA"


def test_idempotencia_com_envios_simultaneos(pedir, saldo):
    with ThreadPoolExecutor(5) as fila:
        respostas = list(fila.map(lambda _: pedir(chave="xyz"), range(5)))
    assert len({r.json()["id"] for r in respostas}) == 1
    assert saldo() == 48


def test_pagamento_recusado_permite_nova_tentativa(pedir, pagar):
    pedido = pedir().json()["id"]
    r = pagar(pedido, "RECUSADO")
    assert r.status_code == 201
    assert (r.json()["status"], r.json()["statusPedido"]) == ("RECUSADO", "PAGAMENTO_RECUSADO")
    assert r.json()["retornoGateway"]["status"] == "declined"
    assert pagar(pedido).json()["statusPedido"] == "PAGO"


def test_nao_paga_duas_vezes(pedir, pagar, sessao):
    pedido = pedir().json()["id"]
    with ThreadPoolExecutor(5) as fila:
        codigos = list(fila.map(lambda _: pagar(pedido).status_code, range(5)))
    assert sorted(codigos) == [201, 409, 409, 409, 409]
    assert sessao.query(Pagamento).filter_by(status="APROVADO").count() == 1


def test_gateway_fora_do_ar(api, maria, pedir, pagar):
    pedido = pedir().json()["id"]
    r = pagar(pedido, "INDISPONIVEL")
    assert r.status_code == 503 and r.json()["error"] == "GATEWAY_INDISPONIVEL"
    r = api.get(f"/pedidos/{pedido}", headers=maria)
    assert r.json()["status"] == "AGUARDANDO_PAGAMENTO"
    assert pagar(pedido).status_code == 201


def test_cancelamento_devolve_estoque_e_dinheiro(api, maria, pedir, pagar, saldo):
    pedido = pedir().json()["id"]
    pagar(pedido)
    r = api.post(f"/pedidos/{pedido}/cancelamento", json={}, headers=maria)
    assert r.status_code == 200 and r.json()["status"] == "CANCELADO"
    assert saldo() == 50
    r2 = api.get("/pagamentos", params={"pedidoId": pedido}, headers=maria)
    assert r2.json()[0]["status"] == "ESTORNADO"
    r3 = api.post(f"/pedidos/{pedido}/cancelamento", json={}, headers=maria)
    assert r3.status_code == 409


def test_cancelamento_em_preparo_nao_devolve_estoque(
    api, maria, como, pedir, pagar, avancar, saldo
):
    pedido = pedir().json()["id"]
    pagar(pedido)
    avancar(pedido, "EM_PREPARO", "cozinha@raizes.com")
    rota = f"/pedidos/{pedido}/cancelamento"
    assert api.post(rota, json={}, headers=maria).status_code == 403
    assert api.post(rota, json={}, headers=como("gerente@raizes.com")).status_code == 200
    assert saldo() == 48


def test_cancelar_durante_o_pagamento_desfaz_a_cobranca(
    api, maria, pedir, pagar, sessao, monkeypatch
):
    from app.infrastructure.gateway_mock import GatewayMock

    pedido = pedir().json()["id"]
    cobrar = GatewayMock.cobrar

    def cobrar_com_atraso(self, solicitacao):
        # Reproduz um cancelamento que passou na verificação antes de a cobrança ser gravada.
        sessao.get(Pedido, pedido).status = "CANCELADO"
        sessao.commit()
        return cobrar(self, solicitacao)

    monkeypatch.setattr(GatewayMock, "cobrar", cobrar_com_atraso)
    r = pagar(pedido)
    assert r.status_code == 409 and r.json()["error"] == "PEDIDO_ALTERADO"
    sessao.expire_all()
    assert sessao.query(Pagamento).one().status == "ESTORNADO"


def test_transicoes_e_perfis(pedir, pagar, avancar):
    pedido = pedir().json()["id"]
    r = avancar(pedido, "EM_PREPARO", "cozinha@raizes.com")
    assert r.status_code == 409 and r.json()["error"] == "TRANSICAO_INVALIDA"
    pagar(pedido)
    assert avancar(pedido, "EM_PREPARO", "atendente@raizes.com").status_code == 403
    assert avancar(pedido, "PAGO", "gerente@raizes.com").json()["error"] == "STATUS_NAO_MANUAL"
    # Outra unidade nem fica sabendo que o pedido existe.
    assert avancar(pedido, "EM_PREPARO", "gerente.salvador@raizes.com").status_code == 404


def test_cliente_nao_ve_pedido_alheio(api, pedir):
    pedido = pedir().json()["id"]
    novo = {"nome": "João Souza", "email": "maria2@exemplo.com", "senha": "Senha@123"}
    api.post("/usuarios", json=novo)
    token = api.post("/auth/login", json={"email": novo["email"], "senha": novo["senha"]}).json()[
        "accessToken"
    ]
    joao = {"Authorization": f"Bearer {token}"}
    assert api.get(f"/pedidos/{pedido}", headers=joao).status_code == 404
    assert api.get("/pedidos", headers=joao).json()["total"] == 0


def test_resgate_e_estorno_de_pontos(api, maria, pedir, entregar):
    def pontos():
        return api.get("/fidelidade/saldo", headers=maria).json()["pontos"]

    entregar(pedir(quantidade=10).json()["id"])
    assert pontos() == 166
    assert pedir(usarPontos=167).json()["error"] == "PONTOS_INSUFICIENTES"
    pedido = pedir(usarPontos=100).json()
    assert (pedido["descontoPontos"], pedido["total"], pontos()) == (5.0, 28.3, 66)
    api.post(f"/pedidos/{pedido['id']}/cancelamento", json={}, headers=maria)
    assert pontos() == 166


def test_sem_consentimento_nao_ha_pontos(api, maria, pedir, entregar):
    api.post(
        "/usuarios/me/consentimentos",
        json={"finalidade": "FIDELIDADE", "concedido": False},
        headers=maria,
    )
    entregar(pedir().json()["id"])
    saldo = api.get("/fidelidade/saldo", headers=maria).json()
    assert saldo == {
        "participa": False,
        "pontos": 0,
        "valorEmReais": 0.0,
        "nivel": None,
        "descontoPercentual": 0,
    }
    assert pedir(usarPontos=1).json()["error"] == "CONSENTIMENTO_NECESSARIO"


def test_pedido_abandonado_libera_estoque(pedir, pagar, saldo, sessao):
    antigo = pedir(produto=4, quantidade=3).json()["id"]
    assert pedir(produto=4, quantidade=1).status_code == 409
    sessao.get(Pedido, antigo).criado_em = agora() - timedelta(minutes=31)
    sessao.commit()
    assert pedir(produto=4, quantidade=1).status_code == 201
    assert saldo(4) == 2
    assert pagar(antigo).status_code == 409


def test_acoes_do_pedido_ficam_na_auditoria(pedir, entregar, sessao):
    entregar(pedir().json()["id"])
    acoes = [log.acao for log in sessao.query(LogAuditoria) if not log.acao.startswith("LOGIN")]
    assert acoes == ["PEDIDO_CRIADO", "PAGAMENTO_APROVADO"] + ["PEDIDO_STATUS_ALTERADO"] * 3


def test_nivel_sobe_com_a_frequencia_e_libera_campanha(api, como, maria, pedir, entregar):
    campanha = {
        "nome": "Só para clientes frequentes",
        "percentual": 20,
        "nivelMinimo": "PRATA",
        "inicio": "2020-01-01T00:00:00-03:00",
        "fim": "2099-01-01T00:00:00-03:00",
    }
    api.post("/promocoes", json=campanha, headers=como("admin@raizes.com"))
    for _ in range(5):
        pedido = pedir().json()
        assert (pedido["descontoPromocao"], pedido["descontoNivel"]) == (3.7, 0)
        entregar(pedido["id"])
    saldo = api.get("/fidelidade/saldo", headers=maria).json()
    assert (saldo["nivel"], saldo["descontoPercentual"]) == ("PRATA", 4)
    pedido = pedir().json()
    # 20% de 37,00 e depois 4% sobre os 29,60 restantes.
    assert (pedido["descontoPromocao"], pedido["descontoNivel"]) == (7.4, 1.18)
    assert pedido["total"] == 28.42

    api.post(
        "/usuarios/me/consentimentos",
        json={"finalidade": "FIDELIDADE", "concedido": False},
        headers=maria,
    )
    pedido = pedir().json()
    assert (pedido["descontoPromocao"], pedido["descontoNivel"]) == (3.7, 0)
