import pytest

from app.domain.enums import CanalPedido, Perfil
from app.domain.enums import StatusPedido as S
from app.domain.erros import Conflito, SemPermissao
from app.domain.fidelidade import niveis_alcancados, nivel_por_frequencia
from app.domain.pedido import (
    calcular_totais,
    pontos_ganhos,
    validar_canal,
    validar_cancelamento,
    validar_mudanca_operacional,
)


def test_total_com_promocao_e_pontos():
    t = calcular_totais([(1850, 2), (990, 1)], percentual_promocao=10, pontos=100)
    assert (t.subtotal, t.desconto_promocao, t.desconto_pontos, t.total) == (4690, 469, 500, 3721)


def test_pontos_pagam_no_maximo_metade_e_o_excedente_nao_e_gasto():
    t = calcular_totais([(1000, 1)], 0, pontos=10_000)
    assert (t.total, t.pontos_usados) == (500, 100)


def test_ponto_ganho_por_real_inteiro():
    assert pontos_ganhos(3399) == 33


@pytest.mark.parametrize("novo", [S.PAGO, S.PAGAMENTO_RECUSADO, S.CANCELADO])
def test_status_automatico_nao_pode_ser_informado(novo):
    with pytest.raises(Conflito):
        validar_mudanca_operacional(Perfil.ADMIN, S.AGUARDANDO_PAGAMENTO, novo)


def test_nao_pula_etapa():
    with pytest.raises(Conflito):
        validar_mudanca_operacional(Perfil.GERENTE, S.PAGO, S.ENTREGUE)


def test_cozinha_nao_entrega():
    with pytest.raises(SemPermissao):
        validar_mudanca_operacional(Perfil.COZINHA, S.PRONTO, S.ENTREGUE)


def test_cliente_nao_usa_canal_de_balcao():
    with pytest.raises(SemPermissao):
        validar_canal(Perfil.CLIENTE, CanalPedido.BALCAO)


def test_cancelar_em_preparo_exige_gerencia():
    validar_cancelamento(Perfil.GERENTE, S.EM_PREPARO)
    with pytest.raises(SemPermissao):
        validar_cancelamento(Perfil.CLIENTE, S.EM_PREPARO)


def test_descontos_em_sequencia():
    t = calcular_totais([(10_000, 1)], percentual_promocao=10, pontos=10_000, percentual_nivel=8)
    # 100 - 10% = 90; menos 8% = 82,80; pontos cobrem no máximo metade disso.
    assert (t.desconto_promocao, t.desconto_nivel, t.desconto_pontos) == (1000, 720, 4140)
    assert t.total == 4140


@pytest.mark.parametrize(
    "pedidos,nivel", [(0, "BRONZE"), (4, "BRONZE"), (5, "PRATA"), (10, "OURO")]
)
def test_nivel_por_frequencia(pedidos, nivel):
    assert nivel_por_frequencia(pedidos) == nivel


def test_campanhas_alcancadas():
    assert niveis_alcancados("PRATA") == ["BRONZE", "PRATA"]
    assert niveis_alcancados(None) == []
