"""Fuso horário da operação.

O banco guarda tudo em UTC (padrão correto: um instante é um instante).
Mas "o dia" de um relatório é o dia NA FÁBRICA: uma entrega às 22h de
segunda em Camaçari é 01h de terça em UTC, e sem converter ela cairia no
dia errado do gráfico. Por isso séries diárias agrupam por `FUSO`.
"""
from datetime import date, datetime
from zoneinfo import ZoneInfo

FUSO = "America/Sao_Paulo"  # mesmo horário de Brasília/Bahia (sem horário de verão desde 2019)
TZ = ZoneInfo(FUSO)


def hoje_local() -> date:
    return datetime.now(TZ).date()
