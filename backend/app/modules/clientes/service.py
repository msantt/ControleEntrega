from app.core.service import CrudService
from app.modules.clientes.models import Cliente
from app.modules.clientes.repository import ClienteRepository


class ClienteService(CrudService[Cliente]):
    repo_cls = ClienteRepository
    label = "Cliente"
    duplicate_msg = "Já existe um cliente com esse CPF/CNPJ"
