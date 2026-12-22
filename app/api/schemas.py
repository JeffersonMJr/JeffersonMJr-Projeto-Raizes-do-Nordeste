"""Contratos de entrada e saída. O JSON usa camelCase e valores em reais."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import (
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    model_validator,
)
from pydantic.alias_generators import to_camel

from app.application.relatorios import Agrupamento
from app.domain import enums as e
from app.domain.pagamento import ResultadoSimulado


def _centavos_para_reais(valor):
    return valor / 100 if isinstance(valor, int) else valor


Reais = Annotated[float, BeforeValidator(_centavos_para_reais)]
Preco = Annotated[Decimal, Field(gt=0, le=10_000, decimal_places=2, examples=[18.5])]
Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
Senha = Annotated[str, Field(min_length=8, max_length=128, examples=["Senha@123"])]


def em_centavos(preco: Decimal | None) -> int | None:
    return None if preco is None else int(preco * 100)


class Entrada(BaseModel):
    # Campo desconhecido é erro: um nome digitado errado não passa despercebido.
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")


class Saida(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


class Pagina[T](Saida):
    dados: list[T]
    page: int = Field(examples=[1])
    limit: int = Field(examples=[10])
    total: int = Field(examples=[1])


class DetalheErro(BaseModel):
    field: str = Field(examples=["itens[0].quantidade"])
    issue: str = Field(examples=["Disponível: 1"])


class ErroPadrao(BaseModel):
    error: str = Field(examples=["NOME_DO_ERRO"])
    message: str = Field(examples=["Mensagem legível."])
    details: list[DetalheErro]
    timestamp: datetime
    path: str = Field(examples=["/pedidos"])
    requestId: str = Field(examples=["7f1c0a52-6a5e-4a0e-9a55-1d1f0f9f3f11"])


# --- autenticação e usuários


class LoginEntrada(Entrada):
    email: EmailStr = Field(examples=["maria@exemplo.com"])
    senha: str = Field(max_length=128, examples=["Senha@123"])


class UsuarioResumo(Saida):
    id: int = Field(examples=[7])
    nome: str = Field(examples=["Maria Silva"])
    perfil: e.Perfil = Field(examples=["CLIENTE"])


class LoginSaida(Saida):
    access_token: str = Field(examples=["eyJhbGciOiJIUzI1NiIs..."])
    token_type: str = Field(examples=["Bearer"])
    expires_in: int = Field(examples=[3600])
    user: UsuarioResumo


class ClienteEntrada(Entrada):
    nome: Texto = Field(examples=["João Souza"])
    email: EmailStr = Field(examples=["joao@exemplo.com"])
    senha: Senha
    aceita_fidelidade: bool = Field(
        default=False, description="Consentimento para o programa de pontos. Nunca vem marcado."
    )


class EquipeEntrada(Entrada):
    nome: Texto = Field(examples=["Ana Lima"])
    email: EmailStr = Field(examples=["ana@raizes.com"])
    senha: Senha
    perfil: e.Perfil = Field(examples=["ATENDENTE"])
    unidade_id: int | None = Field(default=None, examples=[1])


class UsuarioSaida(UsuarioResumo):
    email: str = Field(examples=["maria@exemplo.com"])
    unidade_id: int | None = Field(examples=[None])
    criado_em: datetime


class ConsentimentoEntrada(Entrada):
    finalidade: e.FinalidadeConsentimento = Field(examples=["FIDELIDADE"])
    concedido: bool = Field(examples=[True])


class ConsentimentoSaida(Saida):
    finalidade: e.FinalidadeConsentimento
    concedido: bool
    versao_termo: str = Field(examples=["2026-01"])
    registrado_em: datetime


# --- unidades, produtos, cardápio e promoções


class UnidadeEntrada(Entrada):
    nome: Texto = Field(examples=["Raízes Recife Antigo"])
    cidade: Texto = Field(examples=["Recife"])
    uf: str = Field(pattern="^[A-Z]{2}$", examples=["PE"])
    formato: e.FormatoUnidade = Field(
        default=e.FormatoUnidade.COMPLETA,
        description="REDUZIDA não vende produtos que exigem cozinha completa.",
        examples=["COMPLETA"],
    )


class UnidadeSaida(Saida):
    id: int = Field(examples=[1])
    nome: str = Field(examples=["Raízes Recife Antigo"])
    cidade: str = Field(examples=["Recife"])
    uf: str = Field(examples=["PE"])
    formato: e.FormatoUnidade = Field(examples=["COMPLETA"])


class ProdutoEntrada(Entrada):
    nome: Texto = Field(examples=["Bolo de rolo"])
    descricao: str = Field(default="", max_length=500, examples=["Fatia com goiabada"])
    categoria: Texto = Field(examples=["Doces"])
    preco: Preco
    exige_cozinha_completa: bool = False


class ProdutoAlteracao(Entrada):
    nome: Texto | None = None
    descricao: str | None = Field(default=None, max_length=500)
    categoria: Texto | None = None
    preco: Preco | None = None
    exige_cozinha_completa: bool | None = None

    @model_validator(mode="after")
    def _sem_nulos(self):
        if not self.model_fields_set:
            raise ValueError("Informe ao menos um campo")
        if any(getattr(self, campo) is None for campo in self.model_fields_set):
            raise ValueError("Os campos enviados não podem ser nulos")
        return self


class ProdutoSaida(Saida):
    id: int = Field(examples=[1])
    nome: str = Field(examples=["Tapioca de carne de sol"])
    descricao: str
    categoria: str = Field(examples=["Tapiocas"])
    preco: Reais = Field(validation_alias="preco_centavos", examples=[18.5])
    exige_cozinha_completa: bool = Field(examples=[False])


class CardapioEntrada(Entrada):
    preco: Preco | None = Field(default=None, description="Nulo usa o preço da rede.")
    disponivel: bool = True
    descricao_local: str | None = Field(
        default=None,
        max_length=500,
        description="Variação regional da receita. Nulo usa a descrição da rede.",
        examples=["Com carne de sol de Caruaru"],
    )
    venda_inicio: date | None = Field(
        default=None, description="Produto de época. Nulo: sem limite.", examples=["2027-06-01"]
    )
    venda_fim: date | None = Field(default=None, examples=["2027-06-30"])

    @model_validator(mode="after")
    def _epoca(self):
        if self.venda_inicio and self.venda_fim and self.venda_fim < self.venda_inicio:
            raise ValueError("O fim da venda deve ser igual ou posterior ao início")
        return self


class CardapioSaida(Saida):
    produto_id: int = Field(examples=[1])
    nome: str = Field(examples=["Tapioca de carne de sol"])
    descricao: str
    categoria: str = Field(examples=["Tapiocas"])
    preco: float = Field(examples=[18.5])
    disponivel: bool = Field(description="Verdadeiro quando está à venda e tem estoque.")
    venda_inicio: date | None
    venda_fim: date | None


class PromocaoEntrada(Entrada):
    nome: Texto = Field(examples=["São João no app"])
    percentual: int = Field(ge=1, le=90, examples=[10])
    unidade_id: int | None = Field(
        default=None, examples=[1], description="Nulo vale para toda a rede."
    )
    canal: e.CanalPedido | None = Field(
        default=None, examples=["APP"], description="Nulo vale para todos."
    )
    nivel_minimo: e.NivelFidelidade | None = Field(
        default=None,
        description="Campanha para clientes a partir deste nível. Nulo vale para todos.",
        examples=["PRATA"],
    )
    inicio: AwareDatetime = Field(examples=["2027-06-01T00:00:00-03:00"])
    fim: AwareDatetime = Field(examples=["2027-07-01T00:00:00-03:00"])

    @model_validator(mode="after")
    def _periodo(self):
        if self.fim <= self.inicio:
            raise ValueError("O fim deve ser depois do início")
        return self


class PromocaoSaida(Saida):
    id: int
    nome: str
    percentual: int
    unidade_id: int | None
    canal: e.CanalPedido | None
    nivel_minimo: e.NivelFidelidade | None
    inicio: datetime
    fim: datetime


# --- estoque


class TipoManual(e.StrEnum):
    ENTRADA = "ENTRADA"
    SAIDA = "SAIDA"


class MovimentoEntrada(Entrada):
    unidade_id: int = Field(examples=[1])
    produto_id: int = Field(examples=[1])
    tipo: TipoManual = Field(examples=["ENTRADA"])
    quantidade: int = Field(gt=0, le=100_000, examples=[20])
    motivo: str = Field(default="", max_length=200, examples=["Compra do fornecedor"])


class MovimentoSaida(Saida):
    id: int
    tipo: e.TipoMovimentoEstoque
    quantidade: int = Field(examples=[20])
    motivo: str
    pedido_id: int | None
    criado_em: datetime


class MovimentoCriado(MovimentoSaida):
    saldo_atual: int = Field(examples=[70])


class EstoqueSaida(Saida):
    unidade_id: int = Field(examples=[1])
    produto_id: int = Field(examples=[1])
    produto: str = Field(examples=["Tapioca de carne de sol"])
    quantidade: int = Field(examples=[50])


# --- pedidos e pagamentos


class ItemEntrada(Entrada):
    produto_id: int = Field(examples=[1])
    quantidade: int = Field(gt=0, le=100, examples=[2])


class PedidoEntrada(Entrada):
    canal_pedido: e.CanalPedido = Field(
        description="Canal de origem. Obrigatório.", examples=["APP"]
    )
    unidade_id: int = Field(examples=[1])
    cliente_id: int | None = Field(
        default=None,
        examples=[7],
        description="Opcional no balcão e no totem. No app, é o próprio usuário.",
    )
    itens: list[ItemEntrada] = Field(min_length=1, max_length=50)
    forma_pagamento: e.FormaPagamento = Field(examples=["MOCK"])
    usar_pontos: int = Field(default=0, ge=0, examples=[0])

    @model_validator(mode="after")
    def _sem_repeticao(self):
        ids = [i.produto_id for i in self.itens]
        if len(ids) != len(set(ids)):
            raise ValueError("Produto repetido: some as quantidades em um único item")
        return self


class ItemSaida(Saida):
    produto_id: int = Field(examples=[1])
    nome_produto: str = Field(examples=["Tapioca de carne de sol"])
    quantidade: int = Field(examples=[2])
    preco_unitario: Reais = Field(validation_alias="preco_unitario_centavos", examples=[18.5])


class PedidoSaida(Saida):
    id: int = Field(examples=[1])
    canal_pedido: e.CanalPedido = Field(examples=["APP"])
    status: e.StatusPedido = Field(examples=["AGUARDANDO_PAGAMENTO"])
    unidade_id: int = Field(examples=[1])
    cliente_id: int | None = Field(examples=[7])
    forma_pagamento: e.FormaPagamento = Field(examples=["MOCK"])
    subtotal: Reais = Field(validation_alias="subtotal_centavos", examples=[37.0])
    desconto_promocao: Reais = Field(validation_alias="desconto_promocao_centavos", examples=[3.7])
    desconto_nivel: Reais = Field(validation_alias="desconto_nivel_centavos", examples=[0.0])
    desconto_pontos: Reais = Field(validation_alias="desconto_pontos_centavos", examples=[0.0])
    pontos_usados: int = Field(examples=[0])
    total: Reais = Field(validation_alias="total_centavos", examples=[33.3])
    itens: list[ItemSaida]
    criado_em: datetime


class HistoricoSaida(Saida):
    status: e.StatusPedido
    criado_em: datetime


class PedidoDetalhe(PedidoSaida):
    historico: list[HistoricoSaida]


class StatusEntrada(Entrada):
    status: e.StatusPedido = Field(examples=["EM_PREPARO"])


class CancelamentoEntrada(Entrada):
    motivo: str = Field(default="", max_length=200, examples=["Cliente desistiu"])


class PagamentoEntrada(Entrada):
    pedido_id: int = Field(examples=[1])
    simular_resultado: ResultadoSimulado = Field(
        default=ResultadoSimulado.APROVADO,
        description="Só existe no mock: escolhe a resposta do gateway.",
        examples=["APROVADO"],
    )


class PagamentoSaida(Saida):
    id: int = Field(examples=[1])
    pedido_id: int = Field(examples=[1])
    status: e.StatusPagamento = Field(examples=["APROVADO"])
    forma: e.FormaPagamento = Field(examples=["MOCK"])
    valor: Reais = Field(validation_alias="valor_centavos", examples=[33.3])
    transacao_id: str | None = Field(examples=["mock_5b0c3f"])
    mensagem: str = Field(examples=["Pagamento aprovado."])
    criado_em: datetime


class PagamentoCriado(PagamentoSaida):
    status_pedido: e.StatusPedido = Field(examples=["PAGO"])
    retorno_gateway: dict = Field(examples=[{"provider": "GATEWAY_MOCK", "status": "approved"}])


# --- fidelidade e auditoria


class SaldoSaida(Saida):
    participa: bool = Field(examples=[True])
    pontos: int = Field(examples=[120])
    valor_em_reais: float = Field(examples=[6.0])
    nivel: e.NivelFidelidade | None = Field(
        description="Nulo sem consentimento.", examples=["PRATA"]
    )
    desconto_percentual: int = Field(examples=[4])


class PontosSaida(Saida):
    tipo: e.TipoMovimentoPontos = Field(examples=["GANHO"])
    pontos: int = Field(examples=[33])
    pedido_id: int = Field(examples=[1])
    criado_em: datetime


# --- relatórios


class LinhaVendas(Saida):
    grupo: str = Field(examples=["Raízes Recife Antigo"])
    pedidos: int = Field(examples=[12])
    faturamento: float = Field(examples=[420.5])
    descontos: float = Field(examples=[31.2])
    ticket_medio: float = Field(examples=[35.04])


class VendasSaida(Saida):
    inicio: date
    fim: date
    agrupar_por: Agrupamento
    linhas: list[LinhaVendas]


class LinhaProduto(Saida):
    produto_id: int = Field(examples=[1])
    nome: str = Field(examples=["Tapioca de carne de sol"])
    quantidade: int = Field(examples=[24])


class MaisVendidosSaida(Saida):
    inicio: date
    fim: date
    linhas: list[LinhaProduto]


class MeusDadosSaida(Saida):
    cadastro: UsuarioSaida
    consentimentos: list[ConsentimentoSaida]
    pontos: int
    pedidos: list[PedidoSaida]


class AuditoriaSaida(Saida):
    id: int
    usuario_id: int | None
    acao: str = Field(examples=["PEDIDO_STATUS_ALTERADO"])
    recurso: str = Field(examples=["pedido"])
    recurso_id: int | None
    detalhes: dict = Field(examples=[{"de": "PAGO", "para": "EM_PREPARO"}])
    request_id: str
    criado_em: datetime
