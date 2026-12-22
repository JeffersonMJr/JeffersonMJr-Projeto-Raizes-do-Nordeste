"""Erros de negócio. O domínio não conhece HTTP: a camada de API traduz o tipo em status."""


class ErroNegocio(Exception):
    def __init__(self, codigo: str, mensagem: str, detalhes: list[dict] | None = None):
        super().__init__(mensagem)
        self.codigo = codigo
        self.mensagem = mensagem
        self.detalhes = detalhes or []


class NaoAutenticado(ErroNegocio):
    pass


class SemPermissao(ErroNegocio):
    pass


class NaoEncontrado(ErroNegocio):
    pass


class Conflito(ErroNegocio):
    pass


class DadosInvalidos(ErroNegocio):
    pass


class ServicoIndisponivel(ErroNegocio):
    pass


def detalhe(campo: str, problema: str) -> dict:
    return {"field": campo, "issue": problema}
