"""Importa TODOS os models para o Alembic/SQLAlchemy enxergarem o metadata completo."""
from app.core.database import Base  # noqa: F401
from app.core.ratelimit import TentativaLimite  # noqa: F401  (contador de tentativas de login/reset)
from app.modules.acesso.models import AcessoAuditoria, Cargo, CargoPermissao, Setor, UsuarioPermissao  # noqa: F401
from app.modules.auth.models import EmailToken, Sessao, User  # noqa: F401
from app.modules.clientes.models import Cliente  # noqa: F401
from app.modules.dispositivos.models import Dispositivo  # noqa: F401
from app.modules.entregadores.models import Entregador  # noqa: F401
from app.modules.faturamentos.models import Faturamento  # noqa: F401
from app.modules.materiais.models import Material  # noqa: F401
from app.modules.paletes.models import Palete, PaleteEvento  # noqa: F401
from app.modules.pedidos.models import Pedido, PedidoItem  # noqa: F401
