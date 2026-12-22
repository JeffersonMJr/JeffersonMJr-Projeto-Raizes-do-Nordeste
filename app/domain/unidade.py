"""Diferenças permitidas entre as unidades, sem sair do padrão da franquia."""

from datetime import date, datetime, timedelta, timezone

from app.domain.enums import FormatoUnidade

# As datas de venda e de relatório seguem o horário de Brasília.
FUSO_DA_REDE = timezone(timedelta(hours=-3))

REGIOES = {
    "Norte": {"AC", "AP", "AM", "PA", "RO", "RR", "TO"},
    "Nordeste": {"AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"},
    "Centro-Oeste": {"DF", "GO", "MT", "MS"},
    "Sudeste": {"ES", "MG", "RJ", "SP"},
    "Sul": {"PR", "RS", "SC"},
}


def hoje() -> date:
    return datetime.now(FUSO_DA_REDE).date()


def regiao_da_uf(uf: str) -> str:
    return next((regiao for regiao, ufs in REGIOES.items() if uf in ufs), "Não informada")


def pode_preparar(formato: FormatoUnidade, exige_cozinha_completa: bool) -> bool:
    return formato == FormatoUnidade.COMPLETA or not exige_cozinha_completa


def na_epoca(inicio: date | None, fim: date | None, dia: date) -> bool:
    return (inicio is None or inicio <= dia) and (fim is None or dia <= fim)
