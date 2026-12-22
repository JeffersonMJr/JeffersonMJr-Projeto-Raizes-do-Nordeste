from datetime import date

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.application.acesso import buscar_unidade, exigir_unidade
from app.domain.enums import Perfil
from app.domain.erros import Conflito, NaoEncontrado, SemPermissao
from app.domain.unidade import pode_preparar
from app.infrastructure.auditoria import registrar
from app.infrastructure.modelos import ItemCardapio, Produto, Promocao, Unidade, Usuario


def _salvar(sessao: Session, ator: Usuario, objeto, recurso: str, acao: str) -> None:
    sessao.add(objeto)
    try:
        sessao.flush()
    except IntegrityError:
        sessao.rollback()
        raise Conflito("NOME_JA_CADASTRADO", f"Já existe {recurso} com este nome.") from None
    registrar(sessao, acao, recurso, objeto.id, ator.id)
    sessao.commit()


def buscar_produto(sessao: Session, produto_id: int) -> Produto:
    produto = sessao.get(Produto, produto_id)
    if not produto or not produto.ativo:
        raise NaoEncontrado("PRODUTO_NAO_ENCONTRADO", "Produto não encontrado.")
    return produto


def criar_unidade(sessao: Session, ator: Usuario, **campos) -> Unidade:
    unidade = Unidade(**campos)
    _salvar(sessao, ator, unidade, "unidade", "UNIDADE_CRIADA")
    return unidade


def criar_produto(sessao: Session, ator: Usuario, **campos) -> Produto:
    produto = Produto(**campos)
    _salvar(sessao, ator, produto, "produto", "PRODUTO_CRIADO")
    return produto


def alterar_produto(sessao: Session, ator: Usuario, produto_id: int, campos: dict) -> Produto:
    produto = buscar_produto(sessao, produto_id)
    for campo, valor in campos.items():
        setattr(produto, campo, valor)
    _salvar(sessao, ator, produto, "produto", "PRODUTO_ALTERADO")
    return produto


def desativar_produto(sessao: Session, ator: Usuario, produto_id: int) -> None:
    """Exclusão lógica: pedidos antigos continuam apontando para o produto."""
    produto = buscar_produto(sessao, produto_id)
    produto.ativo = False
    _salvar(sessao, ator, produto, "produto", "PRODUTO_DESATIVADO")


def definir_item_cardapio(
    sessao: Session,
    ator: Usuario,
    unidade_id: int,
    produto_id: int,
    preco_centavos: int | None,
    disponivel: bool,
    descricao_local: str | None = None,
    venda_inicio: date | None = None,
    venda_fim: date | None = None,
) -> ItemCardapio:
    unidade = buscar_unidade(sessao, unidade_id)
    exigir_unidade(ator, unidade_id)
    produto = buscar_produto(sessao, produto_id)
    if not pode_preparar(unidade.formato, produto.exige_cozinha_completa):
        raise Conflito(
            "COZINHA_INCOMPATIVEL",
            "Este produto exige cozinha completa, e a unidade opera em formato reduzido.",
        )
    item = sessao.get(ItemCardapio, (unidade_id, produto_id))
    if not item:
        item = ItemCardapio(
            unidade_id=unidade_id, produto_id=produto_id, produto=produto, unidade=unidade
        )
        sessao.add(item)
    item.preco_centavos = preco_centavos
    item.disponivel = disponivel
    item.descricao_local = descricao_local
    item.venda_inicio = venda_inicio
    item.venda_fim = venda_fim
    registrar(
        sessao, "CARDAPIO_ALTERADO", "unidade", unidade_id, ator.id,
        produtoId=produto_id, disponivel=disponivel, precoCentavos=preco_centavos,
    )  # fmt: skip
    sessao.commit()
    return item


def criar_promocao(sessao: Session, ator: Usuario, **campos) -> Promocao:
    _exigir_alcance(ator, campos["unidade_id"])
    if campos["unidade_id"] is not None:
        buscar_unidade(sessao, campos["unidade_id"])
    promocao = Promocao(**campos)
    sessao.add(promocao)
    sessao.flush()
    registrar(
        sessao, "PROMOCAO_CRIADA", "promocao", promocao.id, ator.id, percentual=promocao.percentual
    )
    sessao.commit()
    return promocao


def encerrar_promocao(sessao: Session, ator: Usuario, promocao_id: int) -> None:
    promocao = sessao.get(Promocao, promocao_id)
    if not promocao or not promocao.ativa:
        raise NaoEncontrado("PROMOCAO_NAO_ENCONTRADA", "Promoção não encontrada.")
    _exigir_alcance(ator, promocao.unidade_id)
    promocao.ativa = False
    registrar(sessao, "PROMOCAO_ENCERRADA", "promocao", promocao.id, ator.id)
    sessao.commit()


def _exigir_alcance(ator: Usuario, unidade_id: int | None) -> None:
    if ator.perfil != Perfil.ADMIN and unidade_id != ator.unidade_id:
        raise SemPermissao("FORA_DA_UNIDADE", "A gerência só cria promoções da própria unidade.")
