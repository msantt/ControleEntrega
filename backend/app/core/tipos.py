"""Tipos reutilizáveis nos schemas (Pydantic).

`Dinheiro`: valores monetários ficam como `Decimal` dentro do Python (conta
exata, sem o erro de arredondamento do float: 0.1 + 0.2 != 0.3), mas saem
no JSON como NÚMERO. O Pydantic 2 serializa Decimal como string ("100.00")
por padrão, o que quebrava quem consome a API esperando número (o front,
planilhas, o app Android). O CSV continua usando o Decimal exato.
"""
from decimal import Decimal
from typing import Annotated

from pydantic import PlainSerializer

Dinheiro = Annotated[Decimal, PlainSerializer(lambda v: float(v), return_type=float, when_used="json")]
