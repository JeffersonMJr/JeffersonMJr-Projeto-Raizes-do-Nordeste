from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.deps import Admin, Gestao, Limit, Page, Sessao, erros
from app.api.schemas import (
    CardapioEntrada,
    CardapioSaida,
    Pagina,
    ProdutoAlteracao,
    ProdutoEntrada,
    ProdutoSaida,
    PromocaoEntrada,
    PromocaoSaida,
    UnidadeEntrada,
    UnidadeSaida,
    em_centavos,
)
from app.application import catalogo, estoque
from app.application.acesso import buscar_unidade
from app.domain.unidade import hoje
from app.infrastructure.consultas import paginar
from app.infrastructure.modelos import Estoque, ItemCardapio, Produto, Promocao, Unidade, agora

unidades = APIRouter(prefix="/unidades", tags=["Unidades e cardápio"])
produtos = APIRouter(prefix="/produtos", tags=["Produtos"])
promocoes = APIRouter(prefix="/promocoes", tags=["Promoções"])


@unidades.get("", summary="Listar unidades", response_model=Pagina[UnidadeSaida])
def listar_unidades(sessao: Sessao, page: Page = 1, limit: Limit = 10):
    """Lista as unidades ativas da rede. **Público.**"""
    dados, total = paginar(
        sessao, select(Unidade).where(Unidade.ativa).order_by(Unidade.id), page, limit
    )
    return {"dados": dados, "page": page, "limit": limit, "total": total}


@unidades.post(
    "",
    summary="Criar unidade",
    response_model=UnidadeSaida,
    status_code=201,
    responses=erros(401, 403, 409),
)
def criar_unidade(corpo: UnidadeEntrada, sessao: Sessao, ator: Admin):
    """Abre uma unidade. **Perfil: ADMIN.**"""
    return catalogo.criar_unidade(sessao, ator, **corpo.model_dump())


@unidades.get(
    "/{unidade_id}", summary="Consultar unidade", response_model=UnidadeSaida, responses=erros(404)
)
def consultar_unidade(unidade_id: int, sessao: Sessao):
    """Mostra uma unidade. **Público.**"""
    return buscar_unidade(sessao, unidade_id)


@unidades.get(
    "/{unidade_id}/cardapio",
    summary="Consultar cardápio",
    response_model=Pagina[CardapioSaida],
    responses=erros(404),
)
def consultar_cardapio(
    unidade_id: int,
    sessao: Sessao,
    categoria: str | None = Query(None, max_length=60),
    page: Page = 1,
    limit: Limit = 10,
):
    """Cardápio da unidade, com o preço local e a disponibilidade real. **Público.**"""
    buscar_unidade(sessao, unidade_id)
    consulta = (
        select(ItemCardapio)
        .join(ItemCardapio.produto)
        .where(ItemCardapio.unidade_id == unidade_id, Produto.ativo)
        .order_by(Produto.categoria, Produto.nome)
    )
    if categoria:
        consulta = consulta.where(Produto.categoria == categoria)
    itens, total = paginar(sessao, consulta, page, limit)
    saldos = dict(
        sessao.execute(
            select(Estoque.produto_id, Estoque.quantidade).where(
                Estoque.unidade_id == unidade_id,
                Estoque.produto_id.in_([i.produto_id for i in itens]),
            )
        ).all()
    )
    dados = [_item(i, saldos.get(i.produto_id, 0)) for i in itens]
    return {"dados": dados, "page": page, "limit": limit, "total": total}


@unidades.put(
    "/{unidade_id}/cardapio/{produto_id}",
    summary="Definir item do cardápio",
    response_model=CardapioSaida,
    responses=erros(401, 403, 404, 409),
)
def definir_item_do_cardapio(
    unidade_id: int, produto_id: int, corpo: CardapioEntrada, sessao: Sessao, ator: Gestao
):
    """Inclui ou altera um produto no cardápio. **Perfis: ADMIN, GERENTE da unidade.**"""
    item = catalogo.definir_item_cardapio(
        sessao,
        ator,
        unidade_id,
        produto_id,
        em_centavos(corpo.preco),
        corpo.disponivel,
        corpo.descricao_local,
        corpo.venda_inicio,
        corpo.venda_fim,
    )
    return _item(item, estoque.saldo(sessao, unidade_id, produto_id))


def _item(item: ItemCardapio, saldo: int) -> dict:
    return {
        "produto_id": item.produto_id,
        "nome": item.produto.nome,
        "descricao": item.descricao_local or item.produto.descricao,
        "categoria": item.produto.categoria,
        "preco": item.preco_vigente / 100,
        "disponivel": item.a_venda(hoje()) and saldo > 0,
        "venda_inicio": item.venda_inicio,
        "venda_fim": item.venda_fim,
    }


@produtos.get("", summary="Listar produtos", response_model=Pagina[ProdutoSaida])
def listar_produtos(
    sessao: Sessao,
    categoria: str | None = Query(None, max_length=60),
    page: Page = 1,
    limit: Limit = 10,
):
    """Lista os produtos ativos da rede. **Público.**"""
    consulta = select(Produto).where(Produto.ativo).order_by(Produto.id)
    if categoria:
        consulta = consulta.where(Produto.categoria == categoria)
    dados, total = paginar(sessao, consulta, page, limit)
    return {"dados": dados, "page": page, "limit": limit, "total": total}


@produtos.post(
    "",
    summary="Criar produto",
    response_model=ProdutoSaida,
    status_code=201,
    responses=erros(401, 403, 409),
)
def criar_produto(corpo: ProdutoEntrada, sessao: Sessao, ator: Admin):
    """Cadastra um produto da rede. **Perfil: ADMIN.**"""
    return catalogo.criar_produto(sessao, ator, **_campos(corpo))


@produtos.get(
    "/{produto_id}", summary="Consultar produto", response_model=ProdutoSaida, responses=erros(404)
)
def consultar_produto(produto_id: int, sessao: Sessao):
    """Mostra um produto. **Público.**"""
    return catalogo.buscar_produto(sessao, produto_id)


@produtos.patch(
    "/{produto_id}",
    summary="Alterar produto",
    response_model=ProdutoSaida,
    responses=erros(401, 403, 404, 409),
)
def alterar_produto(produto_id: int, corpo: ProdutoAlteracao, sessao: Sessao, ator: Admin):
    """Altera os campos enviados. **Perfil: ADMIN.**"""
    return catalogo.alterar_produto(sessao, ator, produto_id, _campos(corpo))


@produtos.delete(
    "/{produto_id}", summary="Desativar produto", status_code=204, responses=erros(401, 403, 404)
)
def desativar_produto(produto_id: int, sessao: Sessao, ator: Admin):
    """Tira o produto de venda sem apagar o histórico. **Perfil: ADMIN.**"""
    catalogo.desativar_produto(sessao, ator, produto_id)


def _campos(corpo: ProdutoEntrada | ProdutoAlteracao) -> dict:
    campos = corpo.model_dump(exclude_unset=True)
    if "preco" in campos:
        campos["preco_centavos"] = em_centavos(campos.pop("preco"))
    return campos


@promocoes.get("", summary="Listar promoções", response_model=Pagina[PromocaoSaida])
def listar_promocoes(sessao: Sessao, page: Page = 1, limit: Limit = 10):
    """Lista as promoções em vigor. No pedido vale a de maior percentual. **Público.**"""
    momento = agora()
    consulta = (
        select(Promocao)
        .where(Promocao.ativa, Promocao.inicio <= momento, Promocao.fim > momento)
        .order_by(Promocao.id)
    )
    dados, total = paginar(sessao, consulta, page, limit)
    return {"dados": dados, "page": page, "limit": limit, "total": total}


@promocoes.post(
    "",
    summary="Criar promoção",
    response_model=PromocaoSaida,
    status_code=201,
    responses=erros(401, 403, 404),
)
def criar_promocao(corpo: PromocaoEntrada, sessao: Sessao, ator: Gestao):
    """Cria uma promoção. **Perfis: ADMIN (rede), GERENTE (própria unidade).**"""
    return catalogo.criar_promocao(sessao, ator, **corpo.model_dump())


@promocoes.delete(
    "/{promocao_id}", summary="Encerrar promoção", status_code=204, responses=erros(401, 403, 404)
)
def encerrar_promocao(promocao_id: int, sessao: Sessao, ator: Gestao):
    """Encerra uma promoção. **Perfis: ADMIN, GERENTE da unidade.**"""
    catalogo.encerrar_promocao(sessao, ator, promocao_id)
