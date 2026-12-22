# Endpoints

Exemplos obtidos com a API em execução e a carga de dados. O contrato completo está em [openapi.json](openapi.json).

Todas as falhas usam o mesmo formato (veja [Erro padrão](#erro-padrão)).

## /auth

### Login

`POST /auth/login`

Autentica e devolve o token JWT. **Público.**

Request:

```json
{
  "email": "maria@exemplo.com",
  "senha": "Senha@123"
}
```

Response 200:

```json
{
  "accessToken": "eyJhbGciOiJIUzI1NiIs...",
  "tokenType": "Bearer",
  "expiresIn": 3600,
  "user": {
    "id": 7,
    "nome": "Maria Silva",
    "perfil": "CLIENTE"
  }
}
```

Status: 200, 401, 422

## /usuarios

### Cadastrar cliente

`POST /usuarios`

Cria uma conta de cliente. **Público.** O perfil nunca é escolhido por quem se cadastra.

Request:

```json
{
  "nome": "João Souza",
  "email": "joao@exemplo.com",
  "senha": "Senha@123",
  "aceitaFidelidade": true
}
```

Response 201:

```json
{
  "id": 8,
  "nome": "João Souza",
  "perfil": "CLIENTE",
  "email": "joao@exemplo.com",
  "unidadeId": null,
  "criadoEm": "2026-12-22T16:08:37.674800Z"
}
```

Status: 201, 409, 422

### Listar usuários

`GET /usuarios`

Lista contas. O acesso fica registrado na auditoria. **Perfil: ADMIN.**

Parâmetros: `page` (query), `limit` (query)

Exemplo: `GET /usuarios?page=1&limit=1`

Response 200:

```json
{
  "dados": [
    {
      "id": 1,
      "nome": "Administração da Matriz",
      "perfil": "ADMIN",
      "email": "admin@raizes.com",
      "unidadeId": null,
      "criadoEm": "2026-12-22T16:08:33.826291Z"
    }
  ],
  "page": 1,
  "limit": 1,
  "total": 8
}
```

Status: 200, 401, 403, 422

### Cadastrar equipe

`POST /usuarios/equipe`

Cria uma conta interna ou de totem. **Perfil: ADMIN.**

Request:

```json
{
  "nome": "Ana Lima",
  "email": "ana@raizes.com",
  "senha": "Senha@123",
  "perfil": "ATENDENTE",
  "unidadeId": 1
}
```

Response 201:

```json
{
  "id": 9,
  "nome": "Ana Lima",
  "perfil": "ATENDENTE",
  "email": "ana@raizes.com",
  "unidadeId": 1,
  "criadoEm": "2026-12-22T16:08:37.758751Z"
}
```

Status: 201, 401, 403, 404, 409, 422

### Meu perfil

`GET /usuarios/me`

Mostra a conta autenticada. **Qualquer perfil.**

Response 200:

```json
{
  "id": 7,
  "nome": "Maria Silva",
  "perfil": "CLIENTE",
  "email": "maria@exemplo.com",
  "unidadeId": null,
  "criadoEm": "2026-12-22T16:08:33.828060Z"
}
```

Status: 200, 401, 422

### Registrar consentimento

`POST /usuarios/me/consentimentos`

Concede ou revoga um consentimento. **Perfil: CLIENTE.**

Request:

```json
{
  "finalidade": "MARKETING",
  "concedido": false
}
```

Response 201:

```json
{
  "finalidade": "MARKETING",
  "concedido": false,
  "versaoTermo": "2026-01",
  "registradoEm": "2026-12-22T16:08:37.770736Z"
}
```

Status: 201, 401, 403, 422

### Listar consentimentos

`GET /usuarios/me/consentimentos`

Histórico de consentimentos; vale o mais recente de cada finalidade. **Perfil: CLIENTE.**

Response 200:

```json
[
  {
    "finalidade": "FIDELIDADE",
    "concedido": true,
    "versaoTermo": "2026-01",
    "registradoEm": "2026-12-22T16:08:33.828912Z"
  },
  {
    "finalidade": "MARKETING",
    "concedido": false,
    "versaoTermo": "2026-01",
    "registradoEm": "2026-12-22T16:08:37.770736Z"
  }
]
```

Status: 200, 401, 403, 422

### Exportar meus dados

`GET /usuarios/me/dados`

Reúne tudo o que a rede guarda sobre o titular (LGPD, art. 18). **Perfil: CLIENTE.**

Response 200:

```json
{
  "cadastro": {
    "id": 7,
    "nome": "Maria Silva",
    "perfil": "CLIENTE",
    "email": "maria@exemplo.com",
    "unidadeId": null,
    "criadoEm": "2026-12-22T16:08:33.828060Z"
  },
  "consentimentos": [
    {
      "finalidade": "FIDELIDADE",
      "concedido": true,
      "versaoTermo": "2026-01",
      "registradoEm": "2026-12-22T16:08:33.828912Z"
    },
    {
      "finalidade": "MARKETING",
      "concedido": false,
      "versaoTermo": "2026-01",
      "registradoEm": "2026-12-22T16:08:37.770736Z"
    }
  ],
  "pontos": 33,
  "pedidos": [
    {
      "id": 1,
      "canalPedido": "APP",
      "status": "ENTREGUE",
      "unidadeId": 1,
      "clienteId": 7,
      "formaPagamento": "MOCK",
      "subtotal": 37.0,
      "descontoPromocao": 3.7,
      "descontoNivel": 0.0,
      "descontoPontos": 0.0,
      "pontosUsados": 0,
      "total": 33.3,
      "itens": [
        {
          "produtoId": 1,
          "nomeProduto": "Tapioca de carne de sol",
          "quantidade": 2,
          "precoUnitario": 18.5
        }
      ],
      "criadoEm": "2026-12-22T16:08:37.951956Z"
    }
  ]
}
```

Status: 200, 401, 403, 422

### Anonimizar minha conta

`DELETE /usuarios/me`

Anonimiza a conta e encerra o acesso. Não tem volta. **Perfil: CLIENTE.**

Response 204 sem conteúdo.

Status: 204, 401, 403, 409, 422

## /unidades

### Listar unidades

`GET /unidades`

Lista as unidades ativas da rede. **Público.**

Parâmetros: `page` (query), `limit` (query)

Exemplo: `GET /unidades?page=1&limit=1`

Response 200:

```json
{
  "dados": [
    {
      "id": 1,
      "nome": "Raízes Recife Antigo",
      "cidade": "Recife",
      "uf": "PE",
      "formato": "COMPLETA"
    }
  ],
  "page": 1,
  "limit": 1,
  "total": 3
}
```

Status: 200, 422

### Criar unidade

`POST /unidades`

Abre uma unidade. **Perfil: ADMIN.**

Request:

```json
{
  "nome": "Raízes Boa Viagem",
  "cidade": "Recife",
  "uf": "PE",
  "formato": "REDUZIDA"
}
```

Response 201:

```json
{
  "id": 4,
  "nome": "Raízes Boa Viagem",
  "cidade": "Recife",
  "uf": "PE",
  "formato": "REDUZIDA"
}
```

Status: 201, 401, 403, 409, 422

### Consultar unidade

`GET /unidades/{unidade_id}`

Mostra uma unidade. **Público.**

Parâmetros: `unidade_id` (path, obrigatório)

Response 200:

```json
{
  "id": 1,
  "nome": "Raízes Recife Antigo",
  "cidade": "Recife",
  "uf": "PE",
  "formato": "COMPLETA"
}
```

Status: 200, 404, 422

### Consultar cardápio

`GET /unidades/{unidade_id}/cardapio`

Cardápio da unidade, com o preço local e a disponibilidade real. **Público.**

Parâmetros: `unidade_id` (path, obrigatório), `categoria` (query), `page` (query), `limit` (query)

Exemplo: `GET /unidades/1/cardapio?categoria=Doces`

Response 200:

```json
{
  "dados": [
    {
      "produtoId": 4,
      "nome": "Bolo de macaxeira",
      "descricao": "Fatia com coco",
      "categoria": "Doces",
      "preco": 9.9,
      "disponivel": true,
      "vendaInicio": null,
      "vendaFim": null
    }
  ],
  "page": 1,
  "limit": 10,
  "total": 1
}
```

Status: 200, 404, 422

### Definir item do cardápio

`PUT /unidades/{unidade_id}/cardapio/{produto_id}`

Inclui ou altera um produto no cardápio. **Perfis: ADMIN, GERENTE da unidade.**

Parâmetros: `unidade_id` (path, obrigatório), `produto_id` (path, obrigatório)

Request:

```json
{
  "preco": 15.9,
  "disponivel": true,
  "descricaoLocal": "Com charque desfiado"
}
```

Response 200:

```json
{
  "produtoId": 2,
  "nome": "Cuscuz recheado",
  "descricao": "Com charque desfiado",
  "categoria": "Cuscuz",
  "preco": 15.9,
  "disponivel": true,
  "vendaInicio": null,
  "vendaFim": null
}
```

Status: 200, 401, 403, 404, 409, 422

## /produtos

### Listar produtos

`GET /produtos`

Lista os produtos ativos da rede. **Público.**

Parâmetros: `categoria` (query), `page` (query), `limit` (query)

Exemplo: `GET /produtos?categoria=Doces`

Response 200:

```json
{
  "dados": [
    {
      "id": 4,
      "nome": "Bolo de macaxeira",
      "descricao": "Fatia com coco",
      "categoria": "Doces",
      "preco": 9.9,
      "exigeCozinhaCompleta": false
    }
  ],
  "page": 1,
  "limit": 10,
  "total": 1
}
```

Status: 200, 422

### Criar produto

`POST /produtos`

Cadastra um produto da rede. **Perfil: ADMIN.**

Request:

```json
{
  "nome": "Cartola",
  "descricao": "Banana, queijo e canela",
  "categoria": "Doces",
  "preco": 16.9
}
```

Response 201:

```json
{
  "id": 7,
  "nome": "Cartola",
  "descricao": "Banana, queijo e canela",
  "categoria": "Doces",
  "preco": 16.9,
  "exigeCozinhaCompleta": false
}
```

Status: 201, 401, 403, 409, 422

### Consultar produto

`GET /produtos/{produto_id}`

Mostra um produto. **Público.**

Parâmetros: `produto_id` (path, obrigatório)

Response 200:

```json
{
  "id": 1,
  "nome": "Tapioca de carne de sol",
  "descricao": "Com queijo coalho e manteiga de garrafa",
  "categoria": "Tapiocas",
  "preco": 18.5,
  "exigeCozinhaCompleta": false
}
```

Status: 200, 404, 422

### Alterar produto

`PATCH /produtos/{produto_id}`

Altera os campos enviados. **Perfil: ADMIN.**

Parâmetros: `produto_id` (path, obrigatório)

Request:

```json
{
  "preco": 17.5
}
```

Response 200:

```json
{
  "id": 7,
  "nome": "Cartola",
  "descricao": "Banana, queijo e canela",
  "categoria": "Doces",
  "preco": 17.5,
  "exigeCozinhaCompleta": false
}
```

Status: 200, 401, 403, 404, 409, 422

### Desativar produto

`DELETE /produtos/{produto_id}`

Tira o produto de venda sem apagar o histórico. **Perfil: ADMIN.**

Parâmetros: `produto_id` (path, obrigatório)

Response 204 sem conteúdo.

Status: 204, 401, 403, 404, 422

## /promocoes

### Listar promoções

`GET /promocoes`

Lista as promoções em vigor. No pedido vale a de maior percentual. **Público.**

Parâmetros: `page` (query), `limit` (query)

Response 200:

```json
{
  "dados": [
    {
      "id": 1,
      "nome": "Semana do app",
      "percentual": 10,
      "unidadeId": null,
      "canal": "APP",
      "nivelMinimo": null,
      "inicio": "2026-12-21T16:08:33.828201Z",
      "fim": "2027-12-22T16:08:33.828207Z"
    }
  ],
  "page": 1,
  "limit": 10,
  "total": 1
}
```

Status: 200, 422

### Criar promoção

`POST /promocoes`

Cria uma promoção. **Perfis: ADMIN (rede), GERENTE (própria unidade).**

Request:

```json
{
  "nome": "Terça do cuscuz",
  "percentual": 15,
  "unidadeId": 1,
  "canal": "BALCAO",
  "inicio": "2026-01-01T00:00:00-03:00",
  "fim": "2027-12-31T00:00:00-03:00"
}
```

Response 201:

```json
{
  "id": 2,
  "nome": "Terça do cuscuz",
  "percentual": 15,
  "unidadeId": 1,
  "canal": "BALCAO",
  "nivelMinimo": null,
  "inicio": "2026-01-01T00:00:00-03:00",
  "fim": "2027-12-31T00:00:00-03:00"
}
```

Status: 201, 401, 403, 404, 422

### Encerrar promoção

`DELETE /promocoes/{promocao_id}`

Encerra uma promoção. **Perfis: ADMIN, GERENTE da unidade.**

Parâmetros: `promocao_id` (path, obrigatório)

Response 204 sem conteúdo.

Status: 204, 401, 403, 404, 422

## /estoque

### Consultar saldos

`GET /estoque`

Saldo por produto em uma unidade. **Perfis internos da unidade e ADMIN.**

Parâmetros: `unidadeId` (query, obrigatório), `page` (query), `limit` (query)

Exemplo: `GET /estoque?unidadeId=1&limit=1`

Response 200:

```json
{
  "dados": [
    {
      "unidadeId": 1,
      "produtoId": 1,
      "produto": "Tapioca de carne de sol",
      "quantidade": 50
    }
  ],
  "page": 1,
  "limit": 1,
  "total": 6
}
```

Status: 200, 401, 403, 404, 422

### Movimentar estoque

`POST /estoque/movimentacoes`

Registra entrada ou saída manual. **Perfis: ADMIN, GERENTE da unidade.**

Request:

```json
{
  "unidadeId": 1,
  "produtoId": 1,
  "tipo": "ENTRADA",
  "quantidade": 20,
  "motivo": "Compra do fornecedor"
}
```

Response 201:

```json
{
  "id": 18,
  "tipo": "ENTRADA",
  "quantidade": 20,
  "motivo": "Compra do fornecedor",
  "pedidoId": null,
  "criadoEm": "2026-12-22T16:08:37.911738Z",
  "saldoAtual": 70
}
```

Status: 201, 401, 403, 404, 409, 422

### Listar movimentações

`GET /estoque/movimentacoes`

Histórico do estoque, do mais novo ao mais antigo. **Perfis: ADMIN, GERENTE da unidade.**

Parâmetros: `unidadeId` (query, obrigatório), `produtoId` (query), `page` (query), `limit` (query)

Exemplo: `GET /estoque/movimentacoes?unidadeId=1&limit=1`

Response 200:

```json
{
  "dados": [
    {
      "id": 18,
      "tipo": "ENTRADA",
      "quantidade": 20,
      "motivo": "Compra do fornecedor",
      "pedidoId": null,
      "criadoEm": "2026-12-22T16:08:37.911738Z"
    }
  ],
  "page": 1,
  "limit": 1,
  "total": 7
}
```

Status: 200, 401, 403, 404, 422

## /pedidos

### Criar pedido

`POST /pedidos`

Cria o pedido, calcula o total e reserva o estoque. **Perfis: CLIENTE, TOTEM, ATENDENTE.**

Parâmetros: `idempotency-key` (header)

Request:

```json
{
  "canalPedido": "APP",
  "unidadeId": 1,
  "itens": [
    {
      "produtoId": 1,
      "quantidade": 2
    }
  ],
  "formaPagamento": "MOCK"
}
```

Response 201:

```json
{
  "id": 1,
  "canalPedido": "APP",
  "status": "AGUARDANDO_PAGAMENTO",
  "unidadeId": 1,
  "clienteId": 7,
  "formaPagamento": "MOCK",
  "subtotal": 37.0,
  "descontoPromocao": 3.7,
  "descontoNivel": 0.0,
  "descontoPontos": 0.0,
  "pontosUsados": 0,
  "total": 33.3,
  "itens": [
    {
      "produtoId": 1,
      "nomeProduto": "Tapioca de carne de sol",
      "quantidade": 2,
      "precoUnitario": 18.5
    }
  ],
  "criadoEm": "2026-12-22T16:08:37.951956Z"
}
```

Status: 200, 201, 401, 403, 404, 409, 422

### Listar pedidos

`GET /pedidos`

Lista e filtra por canal, status e unidade. Cada perfil só vê o que lhe cabe.

**Cliente e totem:** os próprios. **Equipe:** os da unidade. **ADMIN:** todos.

Parâmetros: `canalPedido` (query), `status` (query), `unidadeId` (query), `page` (query), `limit` (query)

Exemplo: `GET /pedidos?canalPedido=TOTEM&status=AGUARDANDO_PAGAMENTO`

Response 200:

```json
{
  "dados": [
    {
      "id": 2,
      "canalPedido": "TOTEM",
      "status": "AGUARDANDO_PAGAMENTO",
      "unidadeId": 1,
      "clienteId": null,
      "formaPagamento": "MOCK",
      "subtotal": 18.5,
      "descontoPromocao": 0.0,
      "descontoNivel": 0.0,
      "descontoPontos": 0.0,
      "pontosUsados": 0,
      "total": 18.5,
      "itens": [
        {
          "produtoId": 1,
          "nomeProduto": "Tapioca de carne de sol",
          "quantidade": 1,
          "precoUnitario": 18.5
        }
      ],
      "criadoEm": "2026-12-22T16:08:37.964369Z"
    }
  ],
  "page": 1,
  "limit": 10,
  "total": 1
}
```

Status: 200, 401, 422

### Atualizar status

`PATCH /pedidos/{pedido_id}/status`

Avança o pedido. **EM_PREPARO e PRONTO: COZINHA. ENTREGUE: ATENDENTE. GERENTE e ADMIN: todos.**

Parâmetros: `pedido_id` (path, obrigatório)

Request:

```json
{
  "status": "EM_PREPARO"
}
```

Response 200:

```json
{
  "id": 1,
  "canalPedido": "APP",
  "status": "EM_PREPARO",
  "unidadeId": 1,
  "clienteId": 7,
  "formaPagamento": "MOCK",
  "subtotal": 37.0,
  "descontoPromocao": 3.7,
  "descontoNivel": 0.0,
  "descontoPontos": 0.0,
  "pontosUsados": 0,
  "total": 33.3,
  "itens": [
    {
      "produtoId": 1,
      "nomeProduto": "Tapioca de carne de sol",
      "quantidade": 2,
      "precoUnitario": 18.5
    }
  ],
  "criadoEm": "2026-12-22T16:08:37.951956Z",
  "historico": [
    {
      "status": "AGUARDANDO_PAGAMENTO",
      "criadoEm": "2026-12-22T16:08:37.952939Z"
    },
    {
      "status": "PAGO",
      "criadoEm": "2026-12-22T16:08:37.996664Z"
    },
    {
      "status": "EM_PREPARO",
      "criadoEm": "2026-12-22T16:08:38.009221Z"
    }
  ]
}
```

Status: 200, 401, 403, 404, 409, 422

### Consultar pedido

`GET /pedidos/{pedido_id}`

Mostra o pedido com o histórico de status. **Dono, equipe da unidade ou ADMIN.**

Parâmetros: `pedido_id` (path, obrigatório)

Response 200:

```json
{
  "id": 1,
  "canalPedido": "APP",
  "status": "ENTREGUE",
  "unidadeId": 1,
  "clienteId": 7,
  "formaPagamento": "MOCK",
  "subtotal": 37.0,
  "descontoPromocao": 3.7,
  "descontoNivel": 0.0,
  "descontoPontos": 0.0,
  "pontosUsados": 0,
  "total": 33.3,
  "itens": [
    {
      "produtoId": 1,
      "nomeProduto": "Tapioca de carne de sol",
      "quantidade": 2,
      "precoUnitario": 18.5
    }
  ],
  "criadoEm": "2026-12-22T16:08:37.951956Z",
  "historico": [
    {
      "status": "AGUARDANDO_PAGAMENTO",
      "criadoEm": "2026-12-22T16:08:37.952939Z"
    },
    {
      "status": "PAGO",
      "criadoEm": "2026-12-22T16:08:37.996664Z"
    },
    {
      "status": "EM_PREPARO",
      "criadoEm": "2026-12-22T16:08:38.009221Z"
    },
    {
      "status": "PRONTO",
      "criadoEm": "2026-12-22T16:08:38.016776Z"
    },
    {
      "status": "ENTREGUE",
      "criadoEm": "2026-12-22T16:08:38.024531Z"
    }
  ]
}
```

Status: 200, 401, 404, 422

### Cancelar pedido

`POST /pedidos/{pedido_id}/cancelamento`

Cancela e devolve estoque, pontos e pagamento. Com o preparo iniciado, só a gerência.

**Perfis: CLIENTE (o próprio), TOTEM, ATENDENTE, GERENTE, ADMIN.**

Parâmetros: `pedido_id` (path, obrigatório)

Request:

```json
{
  "motivo": "Cliente desistiu"
}
```

Response 200:

```json
{
  "id": 2,
  "canalPedido": "TOTEM",
  "status": "CANCELADO",
  "unidadeId": 1,
  "clienteId": null,
  "formaPagamento": "MOCK",
  "subtotal": 18.5,
  "descontoPromocao": 0.0,
  "descontoNivel": 0.0,
  "descontoPontos": 0.0,
  "pontosUsados": 0,
  "total": 18.5,
  "itens": [
    {
      "produtoId": 1,
      "nomeProduto": "Tapioca de carne de sol",
      "quantidade": 1,
      "precoUnitario": 18.5
    }
  ],
  "criadoEm": "2026-12-22T16:08:37.964369Z",
  "historico": [
    {
      "status": "AGUARDANDO_PAGAMENTO",
      "criadoEm": "2026-12-22T16:08:37.964687Z"
    },
    {
      "status": "CANCELADO",
      "criadoEm": "2026-12-22T16:08:38.042775Z"
    }
  ]
}
```

Status: 200, 401, 403, 404, 409, 422

## /pagamentos

### Solicitar pagamento

`POST /pagamentos`

Envia a cobrança ao gateway simulado e atualiza o pedido.

A recusa também responde 201: a tentativa foi registrada, com `status` RECUSADO.
**Perfis: CLIENTE (o próprio), TOTEM, ATENDENTE, GERENTE, ADMIN.**

Request:

```json
{
  "pedidoId": 1,
  "simularResultado": "APROVADO"
}
```

Response 201:

```json
{
  "id": 1,
  "pedidoId": 1,
  "status": "APROVADO",
  "forma": "MOCK",
  "valor": 33.3,
  "transacaoId": "mock_12e6c7f3b8334effad5af3589929c508",
  "mensagem": "Pagamento aprovado.",
  "criadoEm": "2026-12-22T16:08:37.991644Z",
  "statusPedido": "PAGO",
  "retornoGateway": {
    "provider": "GATEWAY_MOCK",
    "transactionId": "mock_12e6c7f3b8334effad5af3589929c508",
    "reference": "pagamento-1",
    "amount": 3330,
    "method": "MOCK",
    "status": "approved",
    "reasonCode": "00"
  }
}
```

Status: 201, 401, 403, 404, 409, 422, 503

### Listar pagamentos

`GET /pagamentos`

Tentativas de pagamento de um pedido. **Dono, equipe da unidade ou ADMIN.**

Parâmetros: `pedidoId` (query, obrigatório)

Exemplo: `GET /pagamentos?pedidoId=1`

Response 200:

```json
[
  {
    "id": 1,
    "pedidoId": 1,
    "status": "APROVADO",
    "forma": "MOCK",
    "valor": 33.3,
    "transacaoId": "mock_12e6c7f3b8334effad5af3589929c508",
    "mensagem": "Pagamento aprovado.",
    "criadoEm": "2026-12-22T16:08:37.991644Z"
  }
]
```

Status: 200, 401, 404, 422

## /fidelidade

### Consultar saldo

`GET /fidelidade/saldo`

Saldo de pontos e nível, que sobe com a frequência. O resgate é feito em `usarPontos`, ao criar o pedido. **Perfil: CLIENTE.**

Response 200:

```json
{
  "participa": true,
  "pontos": 33,
  "valorEmReais": 1.65,
  "nivel": "BRONZE",
  "descontoPercentual": 0
}
```

Status: 200, 401, 403, 422

### Consultar histórico

`GET /fidelidade/historico`

Ganhos, resgates e estornos de pontos. **Perfil: CLIENTE.**

Parâmetros: `page` (query), `limit` (query)

Response 200:

```json
{
  "dados": [
    {
      "tipo": "GANHO",
      "pontos": 33,
      "pedidoId": 1,
      "criadoEm": "2026-12-22T16:08:38.027877Z"
    }
  ],
  "page": 1,
  "limit": 10,
  "total": 1
}
```

Status: 200, 401, 403, 422

## /relatorios

### Relatório de vendas

`GET /relatorios/vendas`

Faturamento, descontos e ticket médio por unidade, região ou canal.

**Perfis: ADMIN (rede), GERENTE (própria unidade).**

Parâmetros: `agruparPor` (query), `inicio` (query), `fim` (query), `unidadeId` (query)

Exemplo: `GET /relatorios/vendas?agruparPor=REGIAO`

Response 200:

```json
{
  "inicio": "2026-11-23",
  "fim": "2026-12-22",
  "agruparPor": "REGIAO",
  "linhas": [
    {
      "grupo": "Nordeste",
      "pedidos": 1,
      "faturamento": 33.3,
      "descontos": 3.7,
      "ticketMedio": 33.3
    }
  ]
}
```

Status: 200, 401, 403, 404, 422

### Produtos mais vendidos

`GET /relatorios/produtos`

Produtos em ordem de quantidade vendida.

**Perfis: ADMIN (rede), GERENTE (própria unidade).**

Parâmetros: `inicio` (query), `fim` (query), `unidadeId` (query), `limit` (query)

Exemplo: `GET /relatorios/produtos?limit=3`

Response 200:

```json
{
  "inicio": "2026-11-23",
  "fim": "2026-12-22",
  "linhas": [
    {
      "produtoId": 1,
      "nome": "Tapioca de carne de sol",
      "quantidade": 2
    }
  ]
}
```

Status: 200, 401, 403, 404, 422

## /auditoria

### Consultar auditoria

`GET /auditoria`

Registro de ações sensíveis, do mais novo ao mais antigo. **Perfil: ADMIN.**

Parâmetros: `acao` (query), `recurso` (query), `recursoId` (query), `page` (query), `limit` (query)

Exemplo: `GET /auditoria?acao=PEDIDO_STATUS_ALTERADO&recursoId=1&limit=1`

Response 200:

```json
{
  "dados": [
    {
      "id": 26,
      "usuarioId": 3,
      "acao": "PEDIDO_STATUS_ALTERADO",
      "recurso": "pedido",
      "recursoId": 1,
      "detalhes": {
        "de": "PRONTO",
        "para": "ENTREGUE"
      },
      "requestId": "93b0bc9b-b3e0-432d-8ee2-fde9441a289d",
      "criadoEm": "2026-12-22T16:08:38.026523Z"
    }
  ],
  "page": 1,
  "limit": 1,
  "total": 3
}
```

Status: 200, 401, 403, 422

## /saude

### Verificar saúde

`GET /saude`

Confere se a API responde e alcança o banco. **Público.**

Response 200:

```json
{
  "status": "ok"
}
```

Status: 200, 422

## Erro padrão

```json
{
  "error": "ESTOQUE_INSUFICIENTE",
  "message": "Não há quantidade suficiente para um ou mais itens.",
  "details": [
    {
      "field": "itens[0].quantidade",
      "issue": "Disponível: 3"
    }
  ],
  "timestamp": "2026-12-22T16:08:38Z",
  "path": "/pedidos",
  "requestId": "aa24fdf0-489f-4d22-834c-71eb2c7e7485"
}
```
