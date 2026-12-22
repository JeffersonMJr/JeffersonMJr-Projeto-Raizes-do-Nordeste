from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import Admin, Autenticado, Cliente, Limit, Page, Sessao, erros
from app.api.schemas import (
    ClienteEntrada,
    ConsentimentoEntrada,
    ConsentimentoSaida,
    EquipeEntrada,
    MeusDadosSaida,
    Pagina,
    UsuarioSaida,
)
from app.application import usuarios
from app.domain.enums import Perfil
from app.domain.erros import DadosInvalidos, detalhe
from app.infrastructure.auditoria import registrar
from app.infrastructure.consultas import paginar
from app.infrastructure.modelos import Consentimento, ContaFidelidade, Pedido, Usuario

rotas = APIRouter(prefix="/usuarios", tags=["Usuários e LGPD"])


@rotas.post(
    "",
    summary="Cadastrar cliente",
    response_model=UsuarioSaida,
    status_code=201,
    responses=erros(409),
)
def cadastrar_cliente(corpo: ClienteEntrada, sessao: Sessao):
    """Cria uma conta de cliente. **Público.** O perfil nunca é escolhido por quem se cadastra."""
    return usuarios.cadastrar(
        sessao, corpo.nome, corpo.email, corpo.senha, aceita_fidelidade=corpo.aceita_fidelidade
    )


@rotas.post(
    "/equipe",
    summary="Cadastrar equipe",
    response_model=UsuarioSaida,
    status_code=201,
    responses=erros(401, 403, 404, 409),
)
def cadastrar_equipe(corpo: EquipeEntrada, sessao: Sessao, ator: Admin):
    """Cria uma conta interna ou de totem. **Perfil: ADMIN.**"""
    if corpo.perfil == Perfil.CLIENTE:
        raise DadosInvalidos(
            "VALIDACAO", "Dados inválidos.", [detalhe("perfil", "Clientes usam POST /usuarios")]
        )
    return usuarios.cadastrar(
        sessao, corpo.nome, corpo.email, corpo.senha, corpo.perfil, corpo.unidade_id, ator=ator
    )


@rotas.get(
    "", summary="Listar usuários", response_model=Pagina[UsuarioSaida], responses=erros(401, 403)
)
def listar_usuarios(sessao: Sessao, ator: Admin, page: Page = 1, limit: Limit = 10):
    """Lista contas. O acesso fica registrado na auditoria. **Perfil: ADMIN.**"""
    dados, total = paginar(sessao, select(Usuario).order_by(Usuario.id), page, limit)
    registrar(
        sessao, "DADOS_PESSOAIS_CONSULTADOS", "usuario", None, ator.id, ids=[u.id for u in dados]
    )
    sessao.commit()
    return {"dados": dados, "page": page, "limit": limit, "total": total}


@rotas.get("/me", summary="Meu perfil", response_model=UsuarioSaida, responses=erros(401))
def meu_perfil(ator: Autenticado):
    """Mostra a conta autenticada. **Qualquer perfil.**"""
    return ator


@rotas.get(
    "/me/dados",
    summary="Exportar meus dados",
    response_model=MeusDadosSaida,
    responses=erros(401, 403),
)
def exportar_meus_dados(sessao: Sessao, ator: Cliente):
    """Reúne tudo o que a rede guarda sobre o titular (LGPD, art. 18). **Perfil: CLIENTE.**"""
    conta = sessao.get(ContaFidelidade, ator.id)
    resposta = {
        "cadastro": ator,
        "consentimentos": _consentimentos(sessao, ator),
        "pontos": conta.saldo if conta else 0,
        "pedidos": sessao.scalars(
            select(Pedido).where(Pedido.cliente_id == ator.id).order_by(Pedido.id)
        ).all(),
    }
    registrar(sessao, "DADOS_PESSOAIS_EXPORTADOS", "usuario", ator.id, ator.id)
    sessao.commit()
    return resposta


@rotas.get(
    "/me/consentimentos",
    summary="Listar consentimentos",
    response_model=list[ConsentimentoSaida],
    responses=erros(401, 403),
)
def listar_consentimentos(sessao: Sessao, ator: Cliente):
    """Histórico de consentimentos; vale o mais recente de cada finalidade. **Perfil: CLIENTE.**"""
    return _consentimentos(sessao, ator)


@rotas.post(
    "/me/consentimentos",
    summary="Registrar consentimento",
    response_model=ConsentimentoSaida,
    status_code=201,
    responses=erros(401, 403),
)
def registrar_consentimento(corpo: ConsentimentoEntrada, sessao: Sessao, ator: Cliente):
    """Concede ou revoga um consentimento. **Perfil: CLIENTE.**"""
    return usuarios.registrar_consentimento(sessao, ator, corpo.finalidade, corpo.concedido)


@rotas.delete(
    "/me", summary="Anonimizar minha conta", status_code=204, responses=erros(401, 403, 409)
)
def anonimizar_minha_conta(sessao: Sessao, ator: Cliente):
    """Anonimiza a conta e encerra o acesso. Não tem volta. **Perfil: CLIENTE.**"""
    usuarios.anonimizar(sessao, ator)


def _consentimentos(sessao: Sessao, ator: Usuario):
    return sessao.scalars(
        select(Consentimento).where(Consentimento.usuario_id == ator.id).order_by(Consentimento.id)
    ).all()
