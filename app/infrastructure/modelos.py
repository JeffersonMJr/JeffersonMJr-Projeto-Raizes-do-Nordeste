"""Mapeamento objeto-relacional. É a fonte das migrations e do DER."""

from datetime import UTC, date, datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    TypeDecorator,
    UniqueConstraint,
    false,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain import enums as e
from app.domain import unidade as regras_unidade
from app.infrastructure.banco import Base


def agora() -> datetime:
    return datetime.now(UTC)


class DataUTC(TypeDecorator):
    """O SQLite devolve datas sem fuso; aqui elas sempre voltam em UTC."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return value.astimezone(UTC) if value else value

    def process_result_value(self, value, dialect):
        return value.replace(tzinfo=UTC) if value and value.tzinfo is None else value


def enum(tipo):
    return Enum(
        tipo, native_enum=False, length=30, create_constraint=True, name=tipo.__name__.lower()
    )


class Unidade(Base):
    __tablename__ = "unidades"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120), unique=True)
    cidade: Mapped[str] = mapped_column(String(80))
    uf: Mapped[str] = mapped_column(String(2))
    formato: Mapped[e.FormatoUnidade] = mapped_column(
        enum(e.FormatoUnidade), default=e.FormatoUnidade.COMPLETA, server_default="COMPLETA"
    )
    ativa: Mapped[bool] = mapped_column(default=True)


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    senha_hash: Mapped[str | None] = mapped_column(String(255))
    perfil: Mapped[e.Perfil] = mapped_column(enum(e.Perfil))
    unidade_id: Mapped[int | None] = mapped_column(ForeignKey("unidades.id"))
    criado_em: Mapped[datetime] = mapped_column(DataUTC, default=agora)
    anonimizado_em: Mapped[datetime | None] = mapped_column(DataUTC)


class Consentimento(Base):
    """Histórico: cada concessão ou revogação é uma linha nova; vale a mais recente."""

    __tablename__ = "consentimentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    finalidade: Mapped[e.FinalidadeConsentimento] = mapped_column(enum(e.FinalidadeConsentimento))
    concedido: Mapped[bool]
    versao_termo: Mapped[str] = mapped_column(String(20))
    registrado_em: Mapped[datetime] = mapped_column(DataUTC, default=agora)


class Produto(Base):
    __tablename__ = "produtos"
    __table_args__ = (CheckConstraint("preco_centavos > 0", name="ck_produto_preco"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120), unique=True)
    descricao: Mapped[str] = mapped_column(String(500), default="")
    categoria: Mapped[str] = mapped_column(String(60))
    preco_centavos: Mapped[int]
    exige_cozinha_completa: Mapped[bool] = mapped_column(default=False, server_default=false())
    ativo: Mapped[bool] = mapped_column(default=True)


class ItemCardapio(Base):
    __tablename__ = "itens_cardapio"
    __table_args__ = (
        CheckConstraint("preco_centavos IS NULL OR preco_centavos > 0", name="ck_cardapio_preco"),
        CheckConstraint(
            "venda_inicio IS NULL OR venda_fim IS NULL OR venda_fim >= venda_inicio",
            name="ck_cardapio_epoca",
        ),
    )

    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades.id"), primary_key=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), primary_key=True)
    preco_centavos: Mapped[int | None]  # nulo: usa o preço da rede
    disponivel: Mapped[bool] = mapped_column(default=True)
    descricao_local: Mapped[str | None] = mapped_column(String(500))  # receita da região
    venda_inicio: Mapped[date | None]  # produto de época; nulo: o ano todo
    venda_fim: Mapped[date | None]
    produto: Mapped[Produto] = relationship(lazy="joined", innerjoin=True)
    unidade: Mapped[Unidade] = relationship(lazy="joined", innerjoin=True)

    @property
    def preco_vigente(self) -> int:
        return self.preco_centavos or self.produto.preco_centavos

    def a_venda(self, dia: date) -> bool:
        return (
            self.disponivel
            and self.produto.ativo
            and regras_unidade.na_epoca(self.venda_inicio, self.venda_fim, dia)
            and regras_unidade.pode_preparar(
                self.unidade.formato, self.produto.exige_cozinha_completa
            )
        )


class Estoque(Base):
    __tablename__ = "estoques"
    __table_args__ = (
        UniqueConstraint("unidade_id", "produto_id", name="uq_estoque_unidade_produto"),
        CheckConstraint("quantidade >= 0", name="ck_estoque_nao_negativo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades.id"))
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade: Mapped[int] = mapped_column(default=0)
    produto: Mapped[Produto] = relationship()


class Promocao(Base):
    __tablename__ = "promocoes"
    __table_args__ = (
        CheckConstraint("percentual BETWEEN 1 AND 90", name="ck_promocao_percentual"),
        CheckConstraint("fim > inicio", name="ck_promocao_periodo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    percentual: Mapped[int]
    unidade_id: Mapped[int | None] = mapped_column(ForeignKey("unidades.id"))  # nulo: toda a rede
    canal: Mapped[e.CanalPedido | None] = mapped_column(enum(e.CanalPedido))  # nulo: todos
    nivel_minimo: Mapped[e.NivelFidelidade | None] = mapped_column(enum(e.NivelFidelidade))
    inicio: Mapped[datetime] = mapped_column(DataUTC)
    fim: Mapped[datetime] = mapped_column(DataUTC)
    ativa: Mapped[bool] = mapped_column(default=True)


class Pedido(Base):
    __tablename__ = "pedidos"
    __table_args__ = (
        UniqueConstraint("criado_por_id", "chave_idempotencia", name="uq_pedido_idempotencia"),
        CheckConstraint("total_centavos >= 0", name="ck_pedido_total"),
        Index("ix_pedido_unidade_status", "unidade_id", "status"),
        Index("ix_pedido_canal", "canal_pedido"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    unidade_id: Mapped[int] = mapped_column(ForeignKey("unidades.id"))
    cliente_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), index=True)
    criado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    promocao_id: Mapped[int | None] = mapped_column(ForeignKey("promocoes.id"))
    canal_pedido: Mapped[e.CanalPedido] = mapped_column(enum(e.CanalPedido))
    status: Mapped[e.StatusPedido] = mapped_column(enum(e.StatusPedido))
    forma_pagamento: Mapped[e.FormaPagamento] = mapped_column(enum(e.FormaPagamento))
    subtotal_centavos: Mapped[int]
    desconto_promocao_centavos: Mapped[int] = mapped_column(default=0)
    desconto_nivel_centavos: Mapped[int] = mapped_column(default=0, server_default="0")
    desconto_pontos_centavos: Mapped[int] = mapped_column(default=0)
    total_centavos: Mapped[int]
    pontos_usados: Mapped[int] = mapped_column(default=0)
    chave_idempotencia: Mapped[str | None] = mapped_column(String(100))
    hash_requisicao: Mapped[str | None] = mapped_column(String(64))
    versao: Mapped[int] = mapped_column()  # controle de concorrência otimista
    criado_em: Mapped[datetime] = mapped_column(DataUTC, default=agora)

    itens: Mapped[list["ItemPedido"]] = relationship(order_by="ItemPedido.id", lazy="selectin")
    historico: Mapped[list["HistoricoStatus"]] = relationship(order_by="HistoricoStatus.id")
    pagamentos: Mapped[list["Pagamento"]] = relationship(order_by="Pagamento.id")

    __mapper_args__ = {"version_id_col": versao}


class ItemPedido(Base):
    __tablename__ = "itens_pedido"
    __table_args__ = (CheckConstraint("quantidade > 0", name="ck_item_quantidade"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    nome_produto: Mapped[str] = mapped_column(String(120))  # cópia do momento da compra
    quantidade: Mapped[int]
    preco_unitario_centavos: Mapped[int]


class HistoricoStatus(Base):
    __tablename__ = "historico_status"

    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos.id"), index=True)
    status: Mapped[e.StatusPedido] = mapped_column(enum(e.StatusPedido))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))  # nulo: sistema
    criado_em: Mapped[datetime] = mapped_column(DataUTC, default=agora)


class MovimentoEstoque(Base):
    __tablename__ = "movimentos_estoque"
    __table_args__ = (CheckConstraint("quantidade > 0", name="ck_movimento_quantidade"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    estoque_id: Mapped[int] = mapped_column(ForeignKey("estoques.id"), index=True)
    tipo: Mapped[e.TipoMovimentoEstoque] = mapped_column(enum(e.TipoMovimentoEstoque))
    quantidade: Mapped[int]
    motivo: Mapped[str] = mapped_column(String(200), default="")
    pedido_id: Mapped[int | None] = mapped_column(ForeignKey("pedidos.id"))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime] = mapped_column(DataUTC, default=agora)


class Pagamento(Base):
    __tablename__ = "pagamentos"
    __table_args__ = (
        # O banco garante no máximo uma cobrança em andamento ou aprovada por pedido.
        Index(
            "uq_pagamento_vigente",
            "pedido_id",
            unique=True,
            sqlite_where=text("status IN ('PENDENTE', 'APROVADO')"),
            postgresql_where=text("status IN ('PENDENTE', 'APROVADO')"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos.id"), index=True)
    status: Mapped[e.StatusPagamento] = mapped_column(enum(e.StatusPagamento))
    forma: Mapped[e.FormaPagamento] = mapped_column(enum(e.FormaPagamento))
    valor_centavos: Mapped[int]
    transacao_id: Mapped[str | None] = mapped_column(String(80), unique=True)
    mensagem: Mapped[str] = mapped_column(String(200), default="")
    retorno_gateway: Mapped[dict | None] = mapped_column(JSON)
    criado_em: Mapped[datetime] = mapped_column(DataUTC, default=agora)


class ContaFidelidade(Base):
    __tablename__ = "contas_fidelidade"
    __table_args__ = (CheckConstraint("saldo >= 0", name="ck_fidelidade_saldo"),)

    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), primary_key=True)
    saldo: Mapped[int] = mapped_column(default=0)


class MovimentoPontos(Base):
    __tablename__ = "movimentos_pontos"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("contas_fidelidade.usuario_id"), index=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos.id"))
    tipo: Mapped[e.TipoMovimentoPontos] = mapped_column(enum(e.TipoMovimentoPontos))
    pontos: Mapped[int]
    criado_em: Mapped[datetime] = mapped_column(DataUTC, default=agora)


class LogAuditoria(Base):
    __tablename__ = "logs_auditoria"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    acao: Mapped[str] = mapped_column(String(60), index=True)
    recurso: Mapped[str] = mapped_column(String(40))
    recurso_id: Mapped[int | None]
    detalhes: Mapped[dict] = mapped_column(JSON, default=dict)
    request_id: Mapped[str] = mapped_column(String(36))
    criado_em: Mapped[datetime] = mapped_column(DataUTC, default=agora)
