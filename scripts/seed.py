"""Dados fictícios para desenvolvimento e correção. Uso: python -m scripts.seed"""

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application.usuarios import VERSAO_TERMO
from app.domain.enums import (
    CanalPedido,
    FinalidadeConsentimento,
    FormatoUnidade,
    Perfil,
    TipoMovimentoEstoque,
)
from app.domain.unidade import hoje, pode_preparar
from app.infrastructure.banco import SessaoLocal
from app.infrastructure.modelos import (
    Consentimento,
    ContaFidelidade,
    Estoque,
    ItemCardapio,
    MovimentoEstoque,
    Produto,
    Promocao,
    Unidade,
    Usuario,
    agora,
)
from app.infrastructure.seguranca import gerar_hash

SENHA = "Senha@123"
CANJICA = "Canjica junina"

UNIDADES = [
    ("Raízes Recife Antigo", "Recife", "PE", FormatoUnidade.COMPLETA),
    ("Raízes Pelourinho", "Salvador", "BA", FormatoUnidade.COMPLETA),
    ("Raízes Caruaru", "Caruaru", "PE", FormatoUnidade.REDUZIDA),
]
# (nome, descrição, categoria, centavos, exige cozinha completa)
PRODUTOS = [
    ("Tapioca de carne de sol", "Com queijo coalho e manteiga de garrafa", "Tapiocas", 1850, False),
    ("Cuscuz recheado", "Cuscuz de milho com ovo e queijo", "Cuscuz", 1490, False),
    (
        "Café da manhã completo",
        "Cuscuz, ovos, queijo coalho, macaxeira e café",
        "Combos",
        3290,
        True,
    ),
    ("Bolo de macaxeira", "Fatia com coco", "Doces", 990, False),
    ("Suco de cajá", "Copo de 400 ml", "Bebidas", 950, False),
    (CANJICA, "Creme de milho-verde com canela", "Juninos", 1290, False),
]
# (e-mail, nome, perfil, posição da unidade)
CONTAS = [
    ("admin@raizes.com", "Administração da Matriz", Perfil.ADMIN, None),
    ("gerente@raizes.com", "Gerência Recife", Perfil.GERENTE, 0),
    ("atendente@raizes.com", "Atendimento Recife", Perfil.ATENDENTE, 0),
    ("cozinha@raizes.com", "Cozinha Recife", Perfil.COZINHA, 0),
    ("totem@raizes.com", "Totem 01 Recife", Perfil.TOTEM, 0),
    ("gerente.salvador@raizes.com", "Gerência Salvador", Perfil.GERENTE, 1),
    ("maria@exemplo.com", "Maria Silva", Perfil.CLIENTE, None),
]


def popular(sessao: Session) -> bool:
    if sessao.scalar(select(Usuario.id).limit(1)):
        return False
    unidades = [Unidade(nome=n, cidade=c, uf=uf, formato=f) for n, c, uf, f in UNIDADES]
    produtos = [
        Produto(nome=n, descricao=d, categoria=c, preco_centavos=p, exige_cozinha_completa=completa)
        for n, d, c, p, completa in PRODUTOS
    ]
    sessao.add_all(unidades)
    sessao.add_all(produtos)
    sessao.flush()

    # A canjica só é vendida em junho: neste ano ou, se o mês já passou, no próximo.
    ano = hoje().year + (hoje().month > 6)
    for indice, unidade in enumerate(unidades):
        for produto in produtos:
            if not pode_preparar(unidade.formato, produto.exige_cozinha_completa):
                continue
            # Salvador cobra mais caro no café da manhã; o bolo do Recife tem só 3 fatias.
            local = 3490 if indice == 1 and produto.nome == "Café da manhã completo" else None
            quantidade = 3 if indice == 0 and produto.nome == "Bolo de macaxeira" else 50
            junino = produto.nome == CANJICA
            sessao.add(
                ItemCardapio(
                    unidade_id=unidade.id,
                    produto_id=produto.id,
                    preco_centavos=local,
                    venda_inicio=date(ano, 6, 1) if junino else None,
                    venda_fim=date(ano, 6, 30) if junino else None,
                )
            )
            saldo = Estoque(unidade_id=unidade.id, produto_id=produto.id, quantidade=quantidade)
            sessao.add(saldo)
            sessao.flush()
            sessao.add(
                MovimentoEstoque(
                    estoque_id=saldo.id,
                    tipo=TipoMovimentoEstoque.ENTRADA,
                    quantidade=quantidade,
                    motivo="Carga inicial",
                )
            )

    senha_hash = gerar_hash(SENHA)
    for email, nome, perfil, posicao in CONTAS:
        usuario = Usuario(
            nome=nome,
            email=email,
            senha_hash=senha_hash,
            perfil=perfil,
            unidade_id=None if posicao is None else unidades[posicao].id,
        )
        sessao.add(usuario)
        sessao.flush()
        if perfil == Perfil.CLIENTE:
            sessao.add(ContaFidelidade(usuario_id=usuario.id, saldo=0))
            sessao.add(
                Consentimento(
                    usuario_id=usuario.id,
                    finalidade=FinalidadeConsentimento.FIDELIDADE,
                    concedido=True,
                    versao_termo=VERSAO_TERMO,
                )
            )

    sessao.add(
        Promocao(
            nome="Semana do app",
            percentual=10,
            canal=CanalPedido.APP,
            inicio=agora() - timedelta(days=1),
            fim=agora() + timedelta(days=365),
        )
    )
    sessao.commit()
    return True


if __name__ == "__main__":
    with SessaoLocal() as sessao_seed:
        criado = popular(sessao_seed)
    print("Dados criados." if criado else "O banco já tinha dados; nada foi alterado.")
