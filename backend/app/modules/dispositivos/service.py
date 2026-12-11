import hashlib
import secrets
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import utcnow
from app.core.exceptions import Conflict, NotFound
from app.modules.acesso.repository import AcessoRepository
from app.modules.auth.models import User
from app.modules.dispositivos.models import Dispositivo

PREFIXO = "dsp_"


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def _novo_token() -> str:
    return PREFIXO + secrets.token_urlsafe(32)


class DispositivoService:
    def __init__(self, db: Session):
        self.db = db
        self.audit = AcessoRepository(db)

    def listar(self) -> list[Dispositivo]:
        return list(self.db.scalars(select(Dispositivo).order_by(Dispositivo.nome)).unique())

    def get(self, id: int) -> Dispositivo:
        d = self.db.get(Dispositivo, id)
        if not d:
            raise NotFound("Dispositivo não encontrado")
        return d

    def criar(self, nome: str, ator: User) -> tuple[Dispositivo, str]:
        raw = _novo_token()
        d = Dispositivo(nome=nome.strip(), token_hash=hash_token(raw), token_prefixo=raw[:8], criado_por_id=ator.id)
        self.db.add(d)
        try:
            self.db.flush()
        except IntegrityError:
            self.db.rollback()
            raise Conflict(f"Já existe um dispositivo chamado '{nome.strip()}'") from None
        self.audit.registrar(ator, "dispositivo_criado", d.nome)
        self.db.commit()
        return d, raw

    def atualizar(self, id: int, data: dict, ator: User) -> Dispositivo:
        d = self.get(id)
        if data.get("nome") is not None:
            d.nome = data["nome"].strip()
        if data.get("ativo") is not None:
            d.ativo = data["ativo"]
        self.audit.registrar(ator, "dispositivo_alterado", d.nome, str(data))
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise Conflict("Já existe um dispositivo com esse nome") from None
        return d

    def novo_token(self, id: int, ator: User) -> tuple[Dispositivo, str]:
        """Troca o token (o antigo para de funcionar na hora). Use se o aparelho foi perdido."""
        d = self.get(id)
        raw = _novo_token()
        d.token_hash, d.token_prefixo = hash_token(raw), raw[:8]
        self.audit.registrar(ator, "dispositivo_token", d.nome)
        self.db.commit()
        return d, raw

    def excluir(self, id: int, ator: User) -> None:
        d = self.get(id)
        self.audit.registrar(ator, "dispositivo_excluido", d.nome)
        self.db.delete(d)
        self.db.commit()

    def autenticar(self, raw: str | None) -> Dispositivo | None:
        if not raw or not raw.startswith(PREFIXO):
            return None
        d = self.db.scalar(select(Dispositivo).where(Dispositivo.token_hash == hash_token(raw.strip())))
        if not d or not d.ativo:
            return None
        # "Último uso" no máximo 1x por minuto (igual à sessão do login).
        # Gravar a cada bipada fazia TODAS as bipagens do mesmo coletor
        # disputarem a mesma linha do banco até o commit: uma fila escondida.
        agora = utcnow()
        if d.ultimo_uso_em is None or agora - d.ultimo_uso_em >= timedelta(minutes=1):
            d.ultimo_uso_em = agora
        return d
