from dataclasses import asdict, dataclass
from datetime import timedelta
from hashlib import sha256
from json import dumps

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.application import estoque
from app.application.acesso import buscar_pedido, buscar_unidade, exigir_unidade
from app.config import obter_config
from app.domain import pedido as regras
from app.domain.enums import (
    CanalPedido,
    FinalidadeConsentimento,
    FormaPagamento,
    Perfil,
    StatusPagamento,
    StatusPedido,
    TipoMovimentoEstoque,
    TipoMovimentoPontos,
)
from app.domain.erros import Conflito, NaoEncontrado, SemPermissao, detalhe
from app.domain.fidelidade import desconto_do_nivel
from app.domain.pagamento import GatewayPagamento
from app.domain.unidade import hoje
from app.infrastructure.auditoria import registrar
from app.infrastructure.consultas import melhor_promocao, nivel_do_cliente, tem_consentimento
from app.infrastructure.modelos import (
    ContaFidelidade,
    HistoricoStatus,
    ItemCardapio,
    ItemPedido,
    MovimentoEstoque,
    MovimentoPontos,
    Pagamento,
    Pedido,
    Usuario,
    agora,
)


@dataclass(frozen=True)
class NovoItem:
    produto_id: int
    quantidade: int


@dataclass(frozen=True)
class NovoPedido:
    unidade_id: int
    canal: CanalPedido
    itens: list[NovoItem]
    forma_pagamento: FormaPagamento
    cliente_id: int | None = None
    usar_pontos: int = 0

    def hash(self) -> str:
        return sha256(dumps(asdict(self), sort_keys=True).encode()).hexdigest()


def mudar_status(pedido: Pedido, novo: StatusPedido, usuario_id: int | None) -> None:
    pedido.status = novo
    pedido.historico.append(HistoricoStatus(status=novo, usuario_id=usuario_id))


def criar(
    sessao: Session, ator: Usuario, dados: NovoPedido, chave: str | None = None
) -> tuple[Pedido, bool]:
    """Devolve o pedido e se ele foi criado agora (falso quando a chave já tinha sido usada)."""
    if existente := _pedido_da_chave(sessao, ator, chave, dados):
        return existente, False

    regras.validar_canal(ator.perfil, dados.canal)
    buscar_unidade(sessao, dados.unidade_id)
    if ator.perfil != Perfil.CLIENTE:
        exigir_unidade(ator, dados.unidade_id)
    cliente_id = _definir_cliente(sessao, ator, dados)
    expirar_pendentes(sessao, dados.unidade_id)

    ofertas = _buscar_ofertas(sessao, dados)
    nivel = nivel_do_cliente(sessao, cliente_id)
    promocao = melhor_promocao(sessao, dados.unidade_id, dados.canal, nivel, agora())
    totais = regras.calcular_totais(
        [(ofertas[i.produto_id].preco_vigente, i.quantidade) for i in dados.itens],
        promocao.percentual if promocao else 0,
        dados.usar_pontos,
        desconto_do_nivel(nivel),
    )
    estoques = _reservar(sessao, dados)

    pedido = Pedido(
        unidade_id=dados.unidade_id,
        cliente_id=cliente_id,
        criado_por_id=ator.id,
        promocao_id=promocao.id if promocao else None,
        canal_pedido=dados.canal,
        forma_pagamento=dados.forma_pagamento,
        subtotal_centavos=totais.subtotal,
        desconto_promocao_centavos=totais.desconto_promocao,
        desconto_nivel_centavos=totais.desconto_nivel,
        desconto_pontos_centavos=totais.desconto_pontos,
        total_centavos=totais.total,
        pontos_usados=totais.pontos_usados,
        chave_idempotencia=chave,
        hash_requisicao=dados.hash() if chave else None,
        itens=[
            ItemPedido(
                produto_id=i.produto_id,
                nome_produto=ofertas[i.produto_id].produto.nome,
                quantidade=i.quantidade,
                preco_unitario_centavos=ofertas[i.produto_id].preco_vigente,
            )
            for i in dados.itens
        ],
    )
    mudar_status(pedido, StatusPedido.AGUARDANDO_PAGAMENTO, ator.id)
    sessao.add(pedido)
    try:
        sessao.flush()
    except IntegrityError:
        # Duas requisições com a mesma chave ao mesmo tempo: a primeira gravou, esta devolve a dela.
        sessao.rollback()
        if existente := _pedido_da_chave(sessao, ator, chave, dados):
            return existente, False
        raise

    for item in dados.itens:
        sessao.add(
            MovimentoEstoque(
                estoque_id=estoques[item.produto_id],
                tipo=TipoMovimentoEstoque.RESERVA,
                quantidade=item.quantidade,
                pedido_id=pedido.id,
                usuario_id=ator.id,
            )
        )
    if totais.pontos_usados:
        _debitar_pontos(sessao, cliente_id, pedido.id, totais.pontos_usados)
    registrar(
        sessao, "PEDIDO_CRIADO", "pedido", pedido.id, ator.id,
        canalPedido=dados.canal, unidadeId=dados.unidade_id, totalCentavos=totais.total, descontoCentavos=totais.subtotal - totais.total,
    )  # fmt: skip
    sessao.commit()
    return pedido, True


def atualizar_status(sessao: Session, ator: Usuario, pedido_id: int, novo: StatusPedido) -> Pedido:
    pedido = buscar_pedido(sessao, ator, pedido_id)
    anterior = pedido.status
    regras.validar_mudanca_operacional(ator.perfil, anterior, novo)
    mudar_status(pedido, novo, ator.id)
    sessao.flush()  # confere a versão antes de creditar os pontos
    if novo == StatusPedido.ENTREGUE:
        _creditar_pontos(sessao, pedido)
    registrar(
        sessao, "PEDIDO_STATUS_ALTERADO", "pedido", pedido.id, ator.id, de=anterior, para=novo
    )
    sessao.commit()
    return pedido


def cancelar(
    sessao: Session, gateway: GatewayPagamento, ator: Usuario, pedido_id: int, motivo: str
) -> Pedido:
    pedido = buscar_pedido(sessao, ator, pedido_id)
    regras.validar_cancelamento(ator.perfil, pedido.status)
    if any(p.status == StatusPagamento.PENDENTE for p in pedido.pagamentos):
        raise Conflito(
            "PAGAMENTO_EM_ANDAMENTO", "Há um pagamento em processamento para este pedido."
        )
    _desfazer(sessao, pedido, ator.id, "Pedido cancelado")
    for pagamento in pedido.pagamentos:
        if pagamento.status == StatusPagamento.APROVADO:
            retorno = gateway.estornar(pagamento.transacao_id, pagamento.valor_centavos)
            pagamento.status = StatusPagamento.ESTORNADO
            pagamento.retorno_gateway = {**pagamento.retorno_gateway, "refund": retorno}
    registrar(sessao, "PEDIDO_CANCELADO", "pedido", pedido.id, ator.id, motivo=motivo)
    sessao.commit()
    return pedido


def expirar_pendentes(sessao: Session, unidade_id: int) -> None:
    """Libera o estoque de pedidos abandonados. Roda antes de cada novo pedido da unidade."""
    limite = agora() - timedelta(minutes=obter_config().pedido_expira_minutos)
    vencidos = sessao.scalars(
        select(Pedido).where(
            Pedido.unidade_id == unidade_id,
            Pedido.status.in_(regras.AGUARDANDO_CLIENTE),
            Pedido.criado_em < limite,
            ~Pedido.pagamentos.any(Pagamento.status == StatusPagamento.PENDENTE),
        )
    ).all()
    for pedido in vencidos:
        try:
            _desfazer(sessao, pedido, None, "Pedido expirado")
            registrar(sessao, "PEDIDO_EXPIRADO", "pedido", pedido.id)
            sessao.commit()
        except StaleDataError:
            sessao.rollback()  # outra requisição mexeu neste pedido primeiro


def _pedido_da_chave(
    sessao: Session, ator: Usuario, chave: str | None, dados: NovoPedido
) -> Pedido | None:
    if not chave:
        return None
    pedido = sessao.scalar(
        select(Pedido).where(Pedido.criado_por_id == ator.id, Pedido.chave_idempotencia == chave)
    )
    if pedido and pedido.hash_requisicao != dados.hash():
        raise Conflito("CHAVE_REUTILIZADA", "Esta Idempotency-Key já foi usada com outro conteúdo.")
    return pedido


def _definir_cliente(sessao: Session, ator: Usuario, dados: NovoPedido) -> int | None:
    if ator.perfil == Perfil.CLIENTE:
        if dados.cliente_id not in (None, ator.id):
            raise SemPermissao("SEM_PERMISSAO", "Você só pode criar pedidos em seu próprio nome.")
        if dados.usar_pontos:
            if not tem_consentimento(sessao, ator.id, FinalidadeConsentimento.FIDELIDADE):
                raise Conflito(
                    "CONSENTIMENTO_NECESSARIO", "Aceite o programa de fidelidade para usar pontos."
                )
            conta = sessao.get(ContaFidelidade, ator.id)
            if not conta or conta.saldo < dados.usar_pontos:
                raise _pontos_insuficientes()
        return ator.id

    if dados.usar_pontos:
        raise SemPermissao("SEM_PERMISSAO", "Só o próprio cliente, autenticado, pode usar pontos.")
    if dados.cliente_id is not None:
        cliente = sessao.get(Usuario, dados.cliente_id)
        if not cliente or cliente.perfil != Perfil.CLIENTE or cliente.anonimizado_em:
            raise NaoEncontrado("CLIENTE_NAO_ENCONTRADO", "Cliente não encontrado.")
    return dados.cliente_id


def _buscar_ofertas(sessao: Session, dados: NovoPedido) -> dict[int, ItemCardapio]:
    ofertas = {
        o.produto_id: o
        for o in sessao.scalars(
            select(ItemCardapio).where(
                ItemCardapio.unidade_id == dados.unidade_id,
                ItemCardapio.produto_id.in_([i.produto_id for i in dados.itens]),
            )
        )
    }
    ausentes = [
        detalhe(f"itens[{n}].produtoId", "Não existe no cardápio desta unidade")
        for n, i in enumerate(dados.itens)
        if i.produto_id not in ofertas
    ]
    if ausentes:
        raise NaoEncontrado("PRODUTO_NAO_ENCONTRADO", "Produto não encontrado.", ausentes)
    indisponiveis = [
        detalhe(f"itens[{n}].produtoId", "Fora de venda no momento")
        for n, i in enumerate(dados.itens)
        if not ofertas[i.produto_id].a_venda(hoje())
    ]
    if indisponiveis:
        raise Conflito("PRODUTO_INDISPONIVEL", "Há produto indisponível no pedido.", indisponiveis)
    return ofertas


def _reservar(sessao: Session, dados: NovoPedido) -> dict[int, int]:
    estoques, faltas = {}, []
    # A ordem fixa por produto evita deadlock entre pedidos simultâneos.
    for n, item in sorted(enumerate(dados.itens), key=lambda par: par[1].produto_id):
        estoque_id = estoque.baixar(sessao, dados.unidade_id, item.produto_id, item.quantidade)
        if estoque_id is None:
            disponivel = estoque.saldo(sessao, dados.unidade_id, item.produto_id)
            faltas.append(detalhe(f"itens[{n}].quantidade", f"Disponível: {disponivel}"))
        else:
            estoques[item.produto_id] = estoque_id
    if faltas:
        sessao.rollback()
        raise Conflito(
            "ESTOQUE_INSUFICIENTE", "Não há quantidade suficiente para um ou mais itens.", faltas
        )
    return estoques


def _pontos_insuficientes() -> Conflito:
    return Conflito("PONTOS_INSUFICIENTES", "O saldo de pontos é menor que o solicitado.")


def _debitar_pontos(sessao: Session, cliente_id: int, pedido_id: int, pontos: int) -> None:
    debitado = sessao.scalar(
        update(ContaFidelidade)
        .where(ContaFidelidade.usuario_id == cliente_id, ContaFidelidade.saldo >= pontos)
        .values(saldo=ContaFidelidade.saldo - pontos)
        .returning(ContaFidelidade.usuario_id)
        .execution_options(synchronize_session=False)
    )
    if debitado is None:
        sessao.rollback()
        raise _pontos_insuficientes()
    sessao.add(
        MovimentoPontos(
            usuario_id=cliente_id,
            pedido_id=pedido_id,
            tipo=TipoMovimentoPontos.RESGATE,
            pontos=pontos,
        )
    )


def _somar_pontos(sessao: Session, pedido: Pedido, tipo: TipoMovimentoPontos, pontos: int) -> None:
    sessao.execute(
        update(ContaFidelidade)
        .where(ContaFidelidade.usuario_id == pedido.cliente_id)
        .values(saldo=ContaFidelidade.saldo + pontos)
        .execution_options(synchronize_session=False)
    )
    sessao.add(
        MovimentoPontos(usuario_id=pedido.cliente_id, pedido_id=pedido.id, tipo=tipo, pontos=pontos)
    )


def _creditar_pontos(sessao: Session, pedido: Pedido) -> None:
    pontos = regras.pontos_ganhos(pedido.total_centavos)
    if (
        pontos
        and pedido.cliente_id
        and tem_consentimento(sessao, pedido.cliente_id, FinalidadeConsentimento.FIDELIDADE)
    ):
        _somar_pontos(sessao, pedido, TipoMovimentoPontos.GANHO, pontos)


def _desfazer(sessao: Session, pedido: Pedido, usuario_id: int | None, motivo: str) -> None:
    # Com o preparo iniciado os ingredientes já foram usados e não voltam ao estoque.
    devolver_estoque = pedido.status != StatusPedido.EM_PREPARO
    mudar_status(pedido, StatusPedido.CANCELADO, usuario_id)
    sessao.flush()  # confere a versão antes de devolver qualquer coisa
    if devolver_estoque:
        for item in sorted(pedido.itens, key=lambda i: i.produto_id):
            estoque_id = estoque.repor(sessao, pedido.unidade_id, item.produto_id, item.quantidade)
            sessao.add(
                MovimentoEstoque(
                    estoque_id=estoque_id,
                    tipo=TipoMovimentoEstoque.DEVOLUCAO,
                    quantidade=item.quantidade,
                    motivo=motivo,
                    pedido_id=pedido.id,
                    usuario_id=usuario_id,
                )
            )
    if pedido.pontos_usados:
        _somar_pontos(sessao, pedido, TipoMovimentoPontos.ESTORNO, pedido.pontos_usados)
