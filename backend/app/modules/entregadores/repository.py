from app.core.repository import BaseRepository
from app.modules.entregadores.models import Entregador


class EntregadorRepository(BaseRepository[Entregador]):
    model = Entregador
    prefix = "ENT"
    search_fields = ("nome", "cpf", "placa", "codigo")
