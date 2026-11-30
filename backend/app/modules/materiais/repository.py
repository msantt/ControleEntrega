from app.core.repository import BaseRepository
from app.modules.materiais.models import Material


class MaterialRepository(BaseRepository[Material]):
    model = Material
    prefix = "MAT"
    search_fields = ("nome", "codigo")
