from enum import StrEnum


class Perfil(StrEnum):
    ADMIN = "ADMIN"  # matriz: enxerga toda a rede
    GERENTE = "GERENTE"  # administra a própria unidade
    ATENDENTE = "ATENDENTE"
    COZINHA = "COZINHA"
    TOTEM = "TOTEM"  # conta do equipamento de autoatendimento
    CLIENTE = "CLIENTE"


class FormatoUnidade(StrEnum):
    COMPLETA = "COMPLETA"
    REDUZIDA = "REDUZIDA"  # sem cozinha completa


class NivelFidelidade(StrEnum):
    BRONZE = "BRONZE"
    PRATA = "PRATA"
    OURO = "OURO"


class CanalPedido(StrEnum):
    APP = "APP"
    TOTEM = "TOTEM"
    BALCAO = "BALCAO"
    PICKUP = "PICKUP"
    WEB = "WEB"


class StatusPedido(StrEnum):
    AGUARDANDO_PAGAMENTO = "AGUARDANDO_PAGAMENTO"
    PAGAMENTO_RECUSADO = "PAGAMENTO_RECUSADO"
    PAGO = "PAGO"
    EM_PREPARO = "EM_PREPARO"
    PRONTO = "PRONTO"
    ENTREGUE = "ENTREGUE"
    CANCELADO = "CANCELADO"


class FormaPagamento(StrEnum):
    MOCK = "MOCK"
    PIX = "PIX"
    CARTAO = "CARTAO"


class StatusPagamento(StrEnum):
    PENDENTE = "PENDENTE"
    APROVADO = "APROVADO"
    RECUSADO = "RECUSADO"
    FALHA = "FALHA"  # o gateway não respondeu
    ESTORNADO = "ESTORNADO"


class TipoMovimentoEstoque(StrEnum):
    ENTRADA = "ENTRADA"
    SAIDA = "SAIDA"
    RESERVA = "RESERVA"  # baixa automática ao criar o pedido
    DEVOLUCAO = "DEVOLUCAO"  # cancelamento ou expiração do pedido


class TipoMovimentoPontos(StrEnum):
    GANHO = "GANHO"
    RESGATE = "RESGATE"
    ESTORNO = "ESTORNO"


class FinalidadeConsentimento(StrEnum):
    FIDELIDADE = "FIDELIDADE"
    MARKETING = "MARKETING"
