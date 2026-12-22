from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.config import obter_config
from app.infrastructure.modelos import LogAuditoria, Usuario

NOVO = {"nome": "João Souza", "email": "joao@exemplo.com", "senha": "Outra@123"}


def test_login_valido(api):
    r = api.post("/auth/login", json={"email": "maria@exemplo.com", "senha": "Senha@123"})
    assert r.status_code == 200
    assert r.json()["accessToken"] and r.json()["user"]["perfil"] == "CLIENTE"


def test_login_nao_revela_se_o_email_existe(api):
    a = api.post("/auth/login", json={"email": "maria@exemplo.com", "senha": "errada"})
    b = api.post("/auth/login", json={"email": "ninguem@exemplo.com", "senha": "errada"})
    assert a.status_code == b.status_code == 401
    assert (a.json()["error"], a.json()["message"]) == (b.json()["error"], b.json()["message"])


def test_erro_padronizado(api):
    r = api.get("/pedidos")
    assert r.status_code == 401
    assert set(r.json()) == {"error", "message", "details", "timestamp", "path", "requestId"}
    assert r.json()["requestId"] == r.headers["X-Request-Id"]


def _token(segredo, **dados):
    return jwt.encode({"sub": "1", **dados}, segredo, algorithm="HS256")


def test_tokens_forjado_e_vencido(api):
    futuro = datetime.now(UTC) + timedelta(hours=1)
    passado = datetime.now(UTC) - timedelta(seconds=5)
    for token in (
        _token("um-segredo-diferente-com-mais-de-32-letras", exp=futuro),
        _token(obter_config().jwt_secret, exp=passado),
        _token(obter_config().jwt_secret),
        "lixo",
    ):
        r = api.get("/usuarios/me", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 401


@pytest.mark.parametrize(
    "metodo,rota", [("GET", "/auditoria"), ("GET", "/usuarios"), ("GET", "/estoque?unidadeId=1")]
)
def test_cliente_nao_acessa_area_interna(api, maria, metodo, rota):
    assert api.request(metodo, rota, headers=maria).status_code == 403


def test_cadastro_ignora_tentativa_de_virar_admin(api):
    r = api.post("/usuarios", json={**NOVO, "perfil": "ADMIN"})
    assert r.status_code == 422
    r = api.post("/usuarios", json=NOVO)
    assert r.status_code == 201 and r.json()["perfil"] == "CLIENTE"
    assert "senha" not in r.text


def test_email_repetido_e_invalido(api):
    assert api.post("/usuarios", json={**NOVO, "email": "MARIA@exemplo.com"}).status_code == 409
    r = api.post("/usuarios", json={**NOVO, "email": "sem-arroba"})
    assert r.status_code == 422
    assert r.json()["details"] == [{"field": "email", "issue": "E-mail inválido"}]


def test_senha_guardada_com_hash(sessao):
    assert sessao.get(Usuario, 7).senha_hash.startswith("$argon2id$")


def test_equipe_exige_unidade(api, como):
    corpo = {**NOVO, "perfil": "COZINHA"}
    admin = como("admin@raizes.com")
    assert api.post("/usuarios/equipe", json=corpo, headers=admin).status_code == 422
    r = api.post("/usuarios/equipe", json={**corpo, "unidadeId": 1}, headers=admin)
    assert r.status_code == 201


def test_exportacao_reune_os_dados_do_titular(api, maria, pedir):
    pedir()
    dados = api.get("/usuarios/me/dados", headers=maria).json()
    assert dados["cadastro"]["email"] == "maria@exemplo.com"
    assert len(dados["pedidos"]) == 1 and dados["consentimentos"][0]["concedido"] is True


def test_anonimizacao(api, maria, pedir, entregar, sessao):
    pedido = pedir().json()["id"]
    r = api.delete("/usuarios/me", headers=maria)
    assert r.status_code == 409 and r.json()["error"] == "PEDIDO_EM_ABERTO"
    entregar(pedido)
    assert api.delete("/usuarios/me", headers=maria).status_code == 204
    assert api.get("/usuarios/me", headers=maria).status_code == 401
    usuario = sessao.get(Usuario, 7)
    assert "Maria" not in usuario.nome and "maria" not in usuario.email
    assert usuario.senha_hash is None


def test_consulta_a_dados_pessoais_gera_auditoria_sem_dados_pessoais(api, como, sessao):
    api.get("/usuarios", headers=como("admin@raizes.com"))
    logs = sessao.query(LogAuditoria).all()
    assert "DADOS_PESSOAIS_CONSULTADOS" in {log.acao for log in logs}
    assert "@" not in str([log.detalhes for log in logs])
