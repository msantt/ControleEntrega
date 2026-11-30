from app.core.service import CrudService
from app.modules.materiais.models import Material
from app.modules.materiais.repository import MaterialRepository


class MaterialService(CrudService[Material]):
    repo_cls = MaterialRepository
    label = "Material"
    duplicate_msg = "Já existe um material com esse nome"
