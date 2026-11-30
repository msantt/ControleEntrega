from app.core.repository import BaseRepository
from app.modules.clientes.models import Cliente


class ClienteRepository(BaseRepository[Cliente]):
    model = Cliente
    prefix = "CLI"
    search_fields = ("nome", "documento", "email", "cidade", "codigo")
