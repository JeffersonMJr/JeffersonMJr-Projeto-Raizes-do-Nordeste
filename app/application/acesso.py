from sqlalchemy.orm import Session

from app.domain.enums import Perfil
from app.domain.erros import NaoEncontrado, SemPermissao
from app.infrastructure.modelos import Pedido, Unidade, Usuario


def exigir_unidade(ator: Usuario, unidade_id: int) -> None:
    if ator.perfil != Perfil.ADMIN and ator.unidade_id != unidade_id:
        raise SemPermissao("FORA_DA_UNIDADE", "Você só pode operar na unidade em que trabalha.")


def buscar_unidade(sessao: Session, unidade_id: int) -> Unidade:
    unidade = sessao.get(Unidade, unidade_id)
    if not unidade or not unidade.ativa:
        raise NaoEncontrado("UNIDADE_NAO_ENCONTRADA", "Unidade não encontrada.")
    return unidade


def pode_ver_pedido(ator: Usuario, pedido: Pedido) -> bool:
    if ator.perfil == Perfil.CLIENTE:
        return pedido.cliente_id == ator.id
    if ator.perfil == Perfil.TOTEM:
        return pedido.criado_por_id == ator.id
    return ator.perfil == Perfil.ADMIN or pedido.unidade_id == ator.unidade_id


def buscar_pedido(sessao: Session, ator: Usuario, pedido_id: int) -> Pedido:
    pedido = sessao.get(Pedido, pedido_id)
    # Pedido alheio responde 404, para não revelar quais números existem.
    if not pedido or not pode_ver_pedido(ator, pedido):
        raise NaoEncontrado("PEDIDO_NAO_ENCONTRADO", "Pedido não encontrado.")
    return pedido
