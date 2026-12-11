"""Limitador de tentativas: N falhas numa janela => bloqueia, contando NO BANCO.

Por que no banco (e não num dicionário em memória, como era até a 6.1.1):
com vários processos (workers), cada processo teria o SEU contador. Com 4
workers, "5 senhas erradas bloqueiam a conta" virava 20 — o balanceamento
entre processos multiplicava as tentativas do atacante. O Postgres é o único
lugar que TODOS os processos enxergam, então a contagem fica lá.

Cada falha é uma linha (escopo, hash da chave, quando). "Está bloqueado?" =
contar as linhas dentro da janela. A janela desliza sozinha: linha velha
simplesmente para de contar (e é apagada de vez em quando).

A chave (email ou IP) é guardada como hash SHA-256 com o escopo: o
limitador só precisa saber se é a MESMA chave, não quem ela é. Assim a
tabela não vira uma lista de emails e IPs que tentaram entrar.
"""

# Por que DOIS limites (por email E por IP) e não só um?
# - Só por email: um atacante trava a conta da vítima errando a senha 5 vezes,
#   e pode testar milhares de emails diferentes do mesmo IP sem nunca ser parado.
# - Só por IP: um atacante com muitos IPs (ou atrás de um NAT grande, como uma
#   empresa inteira) continua tentando, e um IP compartilhado bloquearia todo mundo.
# - Os dois juntos: o limite por email protege cada conta, e o limite por IP
#   freia quem varre muitas contas de um só lugar (credential stuffing / força bruta).
# Nenhum dos dois é perfeito sozinho; juntos, o ataque fica bem mais caro.
import hashlib
import random
from datetime import datetime, timedelta

from sqlalchemy import BigInteger, DateTime, Index, String, delete, func, insert, select
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, engine, utcnow
from app.core.exceptions import TooManyRequests


class TentativaLimite(Base):
    """Uma falha (senha errada / pedido de reset) dentro de um escopo."""
    __tablename__ = "tentativas_limite"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    escopo: Mapped[str] = mapped_column(String(30))
    chave_hash: Mapped[str] = mapped_column(String(64))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (Index("ix_tentativas_limite_busca", "escopo", "chave_hash", "criado_em"),)


T = TentativaLimite.__table__


class AttemptLimiter:
    """Mesma interface da versão em memória: blocked / check / fail / reset / clear.

    Usa conexões PRÓPRIAS e curtas (engine.begin), fora da transação da
    requisição: um login com senha errada termina em erro (rollback), e a
    falha precisa ficar registrada mesmo assim.
    """

    def __init__(self, escopo: str, max_attempts: int, window_seconds: int):
        self.escopo, self.max, self.window = escopo, max_attempts, timedelta(seconds=window_seconds)

    def _hash(self, key: str) -> str:
        return hashlib.sha256(f"{self.escopo}:{key}".encode()).hexdigest()

    def blocked(self, key: str) -> bool:
        desde = utcnow() - self.window
        with engine.connect() as c:
            n = c.scalar(select(func.count()).select_from(T).where(
                T.c.escopo == self.escopo, T.c.chave_hash == self._hash(key), T.c.criado_em > desde))
        return n >= self.max

    def check(self, key: str) -> None:
        if self.blocked(key):
            raise TooManyRequests("Muitas tentativas. Aguarde alguns minutos e tente de novo")

    def fail(self, key: str) -> None:
        agora = utcnow()
        with engine.begin() as c:
            c.execute(insert(T).values(escopo=self.escopo, chave_hash=self._hash(key), criado_em=agora))
            # Faxina ocasional (1 em 50 falhas): linhas fora de qualquer janela
            # já não contam para nada. Sem isso a tabela só cresceria.
            if random.random() < 0.02:  # noqa: S311 - sorteio de faxina, não é segurança
                c.execute(delete(T).where(T.c.criado_em < agora - timedelta(days=1)))

    def reset(self, key: str) -> None:
        with engine.begin() as c:
            c.execute(delete(T).where(T.c.escopo == self.escopo, T.c.chave_hash == self._hash(key)))

    def clear(self) -> None:
        with engine.begin() as c:
            c.execute(delete(T).where(T.c.escopo == self.escopo))


# Login por email: 5 senhas erradas em 15 min bloqueiam AQUELA conta por 15 min.
# É um número baixo de propósito: usuário legítimo raramente erra 5 vezes seguidas,
# mas um robô tentando senhas precisa de centenas de tentativas para ter chance.
login_limiter = AttemptLimiter("login", max_attempts=5, window_seconds=15 * 60)

# Login por IP: 20 falhas em 15 min vindas do MESMO IP bloqueiam aquele IP.
# 20 é maior que 5 porque um IP pode ser uma empresa inteira (vários usuários
# legítimos atrás do mesmo IP). O que ele barra é a varredura: testar 20 contas
# diferentes do mesmo lugar em 15 min já é comportamento de ataque, não de uso normal.
# Só contam FALHAS (nunca logins com senha certa), para não punir quem usa muito o sistema.
login_ip_limiter = AttemptLimiter("login_ip", max_attempts=20, window_seconds=15 * 60)

# Reset de senha por email: 3 pedidos em 15 min para o MESMO email.
# Sem isso, qualquer um poderia encher a caixa de entrada da vítima de emails de reset.
reset_limiter = AttemptLimiter("reset", max_attempts=3, window_seconds=15 * 60)

# Reset de senha por IP: 10 pedidos em 15 min vindos do MESMO IP.
# Aqui contam PEDIDOS (não só falhas), porque o endpoint sempre responde igual
# — mesmo para email inexistente — então não dá para saber se "falhou".
# 10 é maior que 3 porque um IP pode atender vários usuários; o que ele barra é
# o envio em massa de resets para muitos emails diferentes de um só lugar.
reset_ip_limiter = AttemptLimiter("reset_ip", max_attempts=10, window_seconds=15 * 60)

# Contadores no banco: sobrevivem a reinício do servidor e valem para todos
# os processos. O bloqueio é sempre de 15 min (a janela): não há bloqueio
# progressivo de 1h aqui, para não travar um IP compartilhado por tempo
# demais sem evidência.
