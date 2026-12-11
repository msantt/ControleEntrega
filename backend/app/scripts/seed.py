"""Cria setores/cargos-padrão, o primeiro admin e (opcional) dados de demonstração.

    python -m app.scripts.seed            # só o admin (usa ADMIN_EMAIL/ADMIN_PASSWORD do .env)
    python -m app.scripts.seed --demo     # + clientes, entregadores, materiais, pedido, NF e paletes
"""
import sys

import app.models  # noqa: F401  (registra TODOS os models antes de usar o ORM)
from app.core.config import get_settings
from app.core.database import SessionLocal, utcnow
from app.core.security import hash_password
from app.modules.acesso.models import Cargo, Setor
from app.modules.acesso.repository import AcessoRepository
from app.modules.auth.models import User
from app.modules.auth.repository import UserRepository
from app.modules.clientes.service import ClienteService
from app.modules.entregadores.service import EntregadorService
from app.modules.faturamentos.schemas import FaturamentoCreate
from app.modules.faturamentos.service import FaturamentoService
from app.modules.materiais.service import MaterialService
from app.modules.paletes.service import PaleteService
from app.modules.pedidos.schemas import ItemIn, PedidoCreate
from app.modules.pedidos.service import PedidoService

# Cargos-padrão (o admin pode editar tudo isso depois na tela de Configurações).
# (setor, cargo, nível, permissões)
_BIPAR_CAMPO = ["paletes:despachar", "paletes:entregar", "paletes:recusar"]
_EXPEDICAO = ["despacho:ver", "paletes:ver", "pedidos:ver", "paletes:separar", "paletes:carregar", "paletes:despachar",
              "entregadores:ver"]
_EXPEDICAO_ANALISTA = _EXPEDICAO + ["paletes:entregar", "paletes:recusar", "paletes:devolver", "paletes:reabrir", "paletes:gerar"]
CARGOS_PADRAO = [
    ("Logística", "Entregador", 1, ["despacho:ver", "paletes:ver"] + _BIPAR_CAMPO),
    ("Expedição", "Auxiliar de Expedição", 1, _EXPEDICAO),
    ("Expedição", "Analista de Expedição", 2, _EXPEDICAO_ANALISTA),
    ("Expedição", "Coordenador de Expedição", 3, _EXPEDICAO_ANALISTA + ["paletes:cancelar", "relatorios:equipe"]),
    ("PCP", "Analista de PCP", 2, ["clientes:ver", "materiais:ver", "pedidos:ver", "pedidos:criar", "paletes:ver",
                                   "paletes:gerar", "despacho:ver"]),
    ("PCP", "Coordenador de PCP", 3, ["clientes:ver", "clientes:editar", "materiais:ver", "materiais:editar",
                                      "pedidos:ver", "pedidos:criar", "pedidos:excluir", "paletes:ver", "paletes:gerar",
                                      "despacho:ver"]),
    ("Faturamento", "Faturista", 2, ["clientes:ver", "pedidos:ver", "nf:criar", "paletes:ver", "paletes:gerar", "despacho:ver"]),
    ("Faturamento", "Coordenador de Faturamento", 3, ["clientes:ver", "pedidos:ver", "nf:criar", "nf:excluir", "paletes:ver",
                                                      "paletes:gerar", "despacho:ver"]),
    ("Logística", "Gerente de Logística", 4, _EXPEDICAO_ANALISTA + ["paletes:cancelar", "relatorios:equipe", "entregadores:editar", "clientes:ver",
                                                                   "materiais:ver", "pedidos:criar", "nf:criar", "nf:excluir"]),
]


def seed_acesso(db) -> None:
    repo = AcessoRepository(db)
    for setor_nome, cargo_nome, nivel, perms in CARGOS_PADRAO:
        setor = repo.setor_por_nome(setor_nome)
        if not setor:
            setor = Setor(nome=setor_nome)
            db.add(setor)
            db.flush()
        cargo = next((c for c in repo.cargos() if c.setor_id == setor.id and c.nome == cargo_nome), None)
        if cargo:
            continue  # já existe: não sobrescreve o que o admin editou
        cargo = Cargo(nome=cargo_nome, setor_id=setor.id, nivel=nivel)
        db.add(cargo)
        db.flush()
        repo.definir_permissoes_cargo(cargo.id, set(perms))
    db.commit()
    print("Setores e cargos-padrão garantidos.")


def seed_admin(db) -> None:
    s = get_settings()
    if not s.ADMIN_PASSWORD:
        sys.exit("Defina ADMIN_PASSWORD no .env para criar o admin.")
    email = s.ADMIN_EMAIL.strip().lower()
    if UserRepository(db).get_by_email(email):
        print(f"Admin '{email}' já existe.")
        return
    db.add(User(email=email, nome="Administrador", password_hash=hash_password(s.ADMIN_PASSWORD),
                is_admin=True, email_verificado_em=utcnow()))
    db.commit()
    print(f"Admin '{email}' criado.")


def seed_demo(db) -> None:
    if PedidoService(db).repo.get_by_numero("45123"):
        print("Demo já existe.")
        return
    c1 = ClienteService(db).create({"nome": "Indústria Alfa Ltda", "documento": "11222333000181",
                                    "cidade": "Camaçari", "uf": "BA", "endereco": "Av. das Indústrias, 100",
                                    "latitude": -12.6993, "longitude": -38.3242})
    c2 = ClienteService(db).create({"nome": "Comercial Beta ME", "documento": "11444777000161",
                                    "cidade": "Salvador", "uf": "BA", "endereco": "Rua do Comércio, 25",
                                    "latitude": -12.9714, "longitude": -38.5014})
    for nome, cpf, placa in [("Carlos Silva", "52998224725", "ABC1D23"), ("Joana Souza", "11144477735", "XYZ9K88")]:
        EntregadorService(db).create({"nome": nome, "cpf": cpf, "placa": placa})
    m1 = MaterialService(db).create({"nome": "Tampa PP 28mm", "unidade": "UN"})
    m2 = MaterialService(db).create({"nome": "Pote PP 500ml", "unidade": "UN"})

    PedidoService(db).create(PedidoCreate(numero="45123", cliente_codigo=c1.codigo, observacao="Entrega urgente",
                                          itens=[ItemIn(material_codigo=m1.codigo, quantidade=3000),
                                                 ItemIn(material_codigo=m2.codigo, quantidade=2000)]))
    PedidoService(db).create(PedidoCreate(numero="45124", cliente_codigo=c2.codigo,
                                          itens=[ItemIn(material_codigo=m2.codigo, quantidade=1500)]))
    FaturamentoService(db).create(FaturamentoCreate(numero_nf="9981", pedido_numero="45123", quantidade=5000))
    PaleteService(db).gerar("9981", 1200)  # -> 1200,1200,1200,1200,200
    print("Demo criada: pedido 45123 / NF 9981 com 5 paletes (45123-9981-001 .. 005).")


if __name__ == "__main__":
    with SessionLocal() as db:
        seed_acesso(db)
        seed_admin(db)
        if "--demo" in sys.argv:
            seed_demo(db)
