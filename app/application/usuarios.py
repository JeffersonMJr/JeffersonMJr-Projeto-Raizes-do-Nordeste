from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.application.acesso import buscar_unidade
from app.domain.enums import FinalidadeConsentimento, Perfil
from app.domain.erros import Conflito, DadosInvalidos, NaoAutenticado, detalhe
from app.domain.pedido import EM_ABERTO
from app.infrastructure.auditoria import registrar
from app.infrastructure.modelos import (
    Consentimento,
    ContaFidelidade,
    Pedido,
    Usuario,
    agora,
)
from app.infrastructure.seguranca import criar_token, gerar_hash, senha_confere

VERSAO_TERMO = "2026-01"


def entrar(sessao: Session, email: str, senha: str) -> tuple[str, Usuario]:
    usuario = sessao.scalar(select(Usuario).where(Usuario.email == email.lower()))
    if not senha_confere(senha, usuario.senha_hash if usuario else None):
        registrar(sessao, "LOGIN_FALHOU", "usuario", usuario.id if usuario else None)
        sessao.commit()
        raise NaoAutenticado("CREDENCIAIS_INVALIDAS", "E-mail ou senha inválidos.")
    registrar(sessao, "LOGIN", "usuario", usuario.id, usuario.id)
    sessao.commit()
    return criar_token(usuario.id), usuario


def cadastrar(
    sessao: Session,
    nome: str,
    email: str,
    senha: str,
    perfil: Perfil = Perfil.CLIENTE,
    unidade_id: int | None = None,
    aceita_fidelidade: bool = False,
    ator: Usuario | None = None,
) -> Usuario:
    if perfil not in (Perfil.CLIENTE, Perfil.ADMIN):
        if unidade_id is None:
            raise DadosInvalidos(
                "VALIDACAO", "Dados inválidos.", [detalhe("unidadeId", "Obrigatório neste perfil")]
            )
        buscar_unidade(sessao, unidade_id)
    usuario = Usuario(
        nome=nome,
        email=email.lower(),
        senha_hash=gerar_hash(senha),
        perfil=perfil,
        unidade_id=unidade_id if perfil not in (Perfil.CLIENTE, Perfil.ADMIN) else None,
    )
    sessao.add(usuario)
    try:
        sessao.flush()
    except IntegrityError:
        sessao.rollback()
        raise Conflito("EMAIL_JA_CADASTRADO", "Este e-mail já está cadastrado.") from None
    registrar(
        sessao,
        "USUARIO_CRIADO",
        "usuario",
        usuario.id,
        ator.id if ator else usuario.id,
        perfil=perfil,
    )
    if perfil == Perfil.CLIENTE:
        sessao.add(ContaFidelidade(usuario_id=usuario.id, saldo=0))
        if aceita_fidelidade:
            _anotar_consentimento(sessao, usuario, FinalidadeConsentimento.FIDELIDADE, True)
    sessao.commit()
    return usuario


def registrar_consentimento(
    sessao: Session, usuario: Usuario, finalidade: FinalidadeConsentimento, concedido: bool
) -> Consentimento:
    consentimento = _anotar_consentimento(sessao, usuario, finalidade, concedido)
    sessao.commit()
    return consentimento


def _anotar_consentimento(
    sessao: Session, usuario: Usuario, finalidade: FinalidadeConsentimento, concedido: bool
) -> Consentimento:
    consentimento = Consentimento(
        usuario_id=usuario.id, finalidade=finalidade, concedido=concedido, versao_termo=VERSAO_TERMO
    )
    sessao.add(consentimento)
    registrar(
        sessao, "CONSENTIMENTO_REGISTRADO", "usuario", usuario.id, usuario.id,
        finalidade=finalidade, concedido=concedido,
    )  # fmt: skip
    return consentimento


def anonimizar(sessao: Session, usuario: Usuario) -> None:
    """Apaga o que identifica a pessoa. Os pedidos ficam, sem dados pessoais, por dever fiscal."""
    abertos = sessao.scalar(
        select(func.count()).where(Pedido.cliente_id == usuario.id, Pedido.status.in_(EM_ABERTO))
    )
    if abertos:
        raise Conflito("PEDIDO_EM_ABERTO", "Conclua ou cancele os pedidos em aberto primeiro.")
    usuario.nome = "Titular anonimizado"
    usuario.email = f"anonimizado-{usuario.id}@invalido.local"
    usuario.senha_hash = None
    usuario.anonimizado_em = agora()
    if conta := sessao.get(ContaFidelidade, usuario.id):
        conta.saldo = 0
    registrar(sessao, "USUARIO_ANONIMIZADO", "usuario", usuario.id, usuario.id)
    sessao.commit()
