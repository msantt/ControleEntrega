from app.core.service import CrudService
from app.modules.entregadores.models import Entregador
from app.modules.entregadores.repository import EntregadorRepository


class EntregadorService(CrudService[Entregador]):
    repo_cls = EntregadorRepository
    label = "Entregador"
    duplicate_msg = "Já existe um entregador com esse CPF"
