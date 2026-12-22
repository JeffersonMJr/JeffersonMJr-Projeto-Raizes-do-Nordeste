import logging
from datetime import UTC, datetime

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.orm.exc import StaleDataError
from starlette.exceptions import HTTPException

from app.domain import erros
from app.infrastructure.auditoria import request_id_atual

_STATUS = {
    erros.NaoAutenticado: 401,
    erros.SemPermissao: 403,
    erros.NaoEncontrado: 404,
    erros.Conflito: 409,
    erros.DadosInvalidos: 422,
    erros.ServicoIndisponivel: 503,
}
_HTTP = {
    404: ("ROTA_NAO_ENCONTRADA", "Rota não encontrada."),
    405: ("METODO_NAO_PERMITIDO", "Método não permitido nesta rota."),
}
_MENSAGENS = {
    "missing": "Campo obrigatório",
    "extra_forbidden": "Campo desconhecido",
    "json_invalid": "JSON inválido",
    "int_parsing": "Deve ser um número inteiro",
    "int_type": "Deve ser um número inteiro",
    "string_type": "Deve ser um texto",
    "bool_type": "Deve ser verdadeiro ou falso",
}


def _resposta(
    request: Request, status: int, codigo: str, mensagem: str, detalhes: list | None = None
) -> JSONResponse:
    corpo = {
        "error": codigo,
        "message": mensagem,
        "details": detalhes or [],
        "timestamp": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "path": request.url.path,
        "requestId": request_id_atual.get(),
    }
    cabecalhos = {"WWW-Authenticate": "Bearer"} if status == 401 else None
    return JSONResponse(corpo, status, cabecalhos)


def _campo(local: tuple) -> str:
    texto = ""
    for parte in local[1:] or local:
        texto += f"[{parte}]" if isinstance(parte, int) else f".{parte}"
    return texto.lstrip(".")


def _problema(erro: dict) -> str:
    contexto = erro.get("ctx", {})
    match erro["type"]:
        case "enum":
            return f"Valores aceitos: {contexto['expected'].replace(' or ', ', ')}"
        case "greater_than":
            return f"Deve ser maior que {contexto['gt']}"
        case "greater_than_equal":
            return f"Deve ser no mínimo {contexto['ge']}"
        case "less_than_equal":
            return f"Deve ser no máximo {contexto['le']}"
        case "string_too_short" | "too_short":
            return f"Tamanho mínimo: {contexto['min_length']}"
        case "string_too_long" | "too_long":
            return f"Tamanho máximo: {contexto['max_length']}"
        case "value_error" if "error" in contexto:
            return str(contexto["error"])
        case "value_error":
            return "E-mail inválido"
        case tipo:
            return _MENSAGENS.get(tipo, "Valor em formato inválido")


def configurar(app: FastAPI) -> None:
    @app.exception_handler(erros.ErroNegocio)
    def _negocio(request: Request, erro: erros.ErroNegocio):
        return _resposta(request, _STATUS[type(erro)], erro.codigo, erro.mensagem, erro.detalhes)

    @app.exception_handler(RequestValidationError)
    def _validacao(request: Request, erro: RequestValidationError):
        detalhes = [{"field": _campo(e["loc"]), "issue": _problema(e)} for e in erro.errors()]
        return _resposta(request, 422, "VALIDACAO", "Dados inválidos.", detalhes)

    @app.exception_handler(StaleDataError)
    def _concorrencia(request: Request, _: StaleDataError):
        return _resposta(
            request,
            409,
            "ALTERACAO_SIMULTANEA",
            "O registro mudou agora há pouco. Consulte de novo.",
        )

    @app.exception_handler(HTTPException)
    def _http(request: Request, erro: HTTPException):
        codigo, mensagem = _HTTP.get(erro.status_code, ("ERRO_HTTP", str(erro.detail)))
        return _resposta(request, erro.status_code, codigo, mensagem)

    @app.exception_handler(Exception)
    def _inesperado(request: Request, erro: Exception):
        logging.getLogger("raizes").error("Erro inesperado", exc_info=erro)
        return _resposta(
            request, 500, "ERRO_INTERNO", "Erro interno. Informe o requestId ao suporte."
        )
