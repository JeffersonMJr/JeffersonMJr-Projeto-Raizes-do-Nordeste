# Raízes do Nordeste: API de pedidos

Back-end da rede de lanchonetes Raízes do Nordeste. Atende pedidos feitos por App, Web, Totem, Balcão e Pickup, com cardápio e estoque por unidade, pagamento simulado, fidelidade, auditoria e relatórios para a matriz.

O fluxo principal, do início ao fim: **pedido → pagamento mock → preparo → entrega**.

Repositório: <https://github.com/JeffersonMJr/JeffersonMJr-Projeto-Raizes-do-Nordeste>

## Requisitos

- Python 3.12 ou mais novo
- Nada mais: o banco é SQLite, criado pelas migrations

Principais bibliotecas: FastAPI, SQLAlchemy, Alembic, Pydantic, PyJWT e argon2-cffi (versões em `requirements.txt`).

## Como executar

**1. Ambiente e dependências**

```bash
python -m venv .venv
source .venv/bin/activate        # Windows (PowerShell): .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**2. Variáveis de ambiente**

```bash
cp .env.example .env             # Windows (PowerShell): Copy-Item .env.example .env
```

O valor de exemplo de `JWT_SECRET` serve para testar no seu computador. Em qualquer outro lugar, gere um novo com o comando indicado no próprio arquivo.

| Variável | Para que serve | Padrão |
|---|---|---|
| `DATABASE_URL` | Endereço do banco | `sqlite:///./raizes.db` |
| `JWT_SECRET` | Assina os tokens; mínimo de 32 caracteres | obrigatória |
| `JWT_EXPIRA_SEGUNDOS` | Validade do token | `3600` |
| `PEDIDO_EXPIRA_MINUTOS` | Prazo para pagar antes de o estoque ser liberado | `30` |
| `GATEWAY_TENTATIVAS` | Tentativas de cobrança antes do erro 503 | `3` |

**3. Banco e carga de dados**

```bash
alembic upgrade head
python -m scripts.seed
```

**4. API**

```bash
uvicorn app.main:app --reload
```

## Documentação da API

- Swagger: <http://localhost:8000/docs>
- OpenAPI ao vivo: <http://localhost:8000/openapi.json>
- Sem executar nada: [docs/openapi.json](docs/openapi.json) e [docs/endpoints.md](docs/endpoints.md)

No Swagger, use `POST /auth/login`, copie o `accessToken` e cole em **Authorize**. A página do Swagger baixa seus arquivos de uma CDN, então precisa de internet.

## Contas da carga de dados

Todas são fictícias e usam a senha `Senha@123`.

| E-mail | Perfil | Unidade |
|---|---|---|
| `admin@raizes.com` | ADMIN | toda a rede |
| `gerente@raizes.com` | GERENTE | 1, Recife |
| `atendente@raizes.com` | ATENDENTE | 1, Recife |
| `cozinha@raizes.com` | COZINHA | 1, Recife |
| `totem@raizes.com` | TOTEM | 1, Recife |
| `gerente.salvador@raizes.com` | GERENTE | 2, Salvador |
| `maria@exemplo.com` | CLIENTE | |

## Testes

**Coleção Postman** ([docs/postman_collection.json](docs/postman_collection.json)): 32 cenários numerados, 19 de sucesso e 13 de erro.

1. Com a API no ar e a carga aplicada, importe o arquivo no Postman.
2. Abra a coleção, clique em **Run** e execute as pastas na ordem.

A pasta `01 Auth` guarda os tokens usados nas demais. Se a API estiver em outro endereço, mude a variável `baseUrl` da coleção. Pelo terminal, com Node instalado:

```bash
npx newman run docs/postman_collection.json
```

**Testes automatizados**: usam um banco temporário e não precisam da API no ar.

```bash
pytest
```

**Teste de pico**: com a API no ar, simula 300 pedidos disputando o mesmo produto e confere se o estoque fecha. Ele consome o estoque de suco da unidade 1.

```bash
python -m scripts.carga --pedidos 300 --simultaneos 20
```

## Regras das unidades

- Unidade de formato `REDUZIDA` não vende produto que exige cozinha completa.
- O cardápio aceita preço, receita (`descricaoLocal`) e época de venda (`vendaInicio`, `vendaFim`) por unidade.
- O cliente que aceita o programa sobe de nível com os pedidos entregues em 90 dias: PRATA com 5 (4% de desconto) e OURO com 10 (8%).

## Organização

```
app/
  domain/          regras de negócio, status, erros e contrato do gateway
  application/     casos de uso: pedidos, pagamentos, estoque, usuários, catálogo, relatórios
  infrastructure/  modelos do banco, consultas, segurança, auditoria e gateway mock
  api/             rotas, contratos, autenticação, perfis e tratamento de erros
migrations/        versões do banco (Alembic)
scripts/           carga de dados, teste de pico e exportação da documentação
tests/             testes de domínio e de API
docs/              OpenAPI, endpoints, coleção Postman e diagramas
```

| Diagrama | Arquivo |
|---|---|
| DER | [der.png](docs/diagramas/der.png) |
| Classes | [classes.png](docs/diagramas/classes.png) |
| Casos de uso | [casos-de-uso.png](docs/diagramas/casos-de-uso.png) |
| Sequência do fluxo crítico | [sequencia.png](docs/diagramas/sequencia.png) |
| Estados do pedido | [estados.png](docs/diagramas/estados.png) |
| Arquitetura | [arquitetura.png](docs/diagramas/arquitetura.png) |

Depois de mudar modelos ou rotas, `python -m scripts.exportar_docs` atualiza o `openapi.json` e a fonte do DER.

## Pagamento simulado

`POST /pagamentos` aceita `simularResultado` para escolher a resposta do gateway:

| Valor | Resposta | Pedido |
|---|---|---|
| `APROVADO` | 201 | `PAGO` |
| `RECUSADO` | 201, com `status` RECUSADO | `PAGAMENTO_RECUSADO`, aceita nova tentativa |
| `INDISPONIVEL` | 503 | não muda, aceita nova tentativa |

## Limites conhecidos

- O token vale até expirar; não há refresh nem logout no servidor.
- Não há limite de tentativas de login.
- Se a API cair durante uma cobrança, o pagamento fica `PENDENTE` e precisa de conciliação manual.
- Só o SQLite foi testado. Em produção, o caminho é um banco servidor, como o PostgreSQL.
