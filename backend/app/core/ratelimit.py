"""Limitador simples em memória (1 processo): N falhas em uma janela => bloqueia por um tempo.
Para vários workers, trocar por Redis mantendo a mesma interface."""

# Por que DOIS limites (por email E por IP) e não só um?
# - Só por email: um atacante trava a conta da vítima errando a senha 5 vezes,
#   e pode testar milhares de emails diferentes do mesmo IP sem nunca ser parado.
# - Só por IP: um atacante com muitos IPs (ou atrás de um NAT grande, como uma
#   empresa inteira) continua tentando, e um IP compartilhado bloquearia todo mundo.
# - Os dois juntos: o limite por email protege cada conta, e o limite por IP
#   freia quem varre muitas contas de um só lugar (credential stuffing / força bruta).
# Nenhum dos dois é perfeito sozinho; juntos, o ataque fica bem mais caro.
import time
from collections import defaultdict, deque

from app.core.exceptions import TooManyRequests


class AttemptLimiter:
    def __init__(self, max_attempts: int, window_seconds: int):
        self.max, self.window = max_attempts, window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, key: str) -> deque[float]:
        q, now = self._hits[key], time.monotonic()
        while q and now - q[0] > self.window:
            q.popleft()
        return q

    def blocked(self, key: str) -> bool:
        return len(self._prune(key)) >= self.max

    def check(self, key: str) -> None:
        if self.blocked(key):
            raise TooManyRequests("Muitas tentativas. Aguarde alguns minutos e tente de novo")

    def fail(self, key: str) -> None:
        self._prune(key).append(time.monotonic())

    def reset(self, key: str) -> None:
        self._hits.pop(key, None)

    def clear(self) -> None:
        self._hits.clear()


# Login por email: 5 senhas erradas em 15 min bloqueiam AQUELA conta por 15 min.
# É um número baixo de propósito: usuário legítimo raramente erra 5 vezes seguidas,
# mas um robô tentando senhas precisa de centenas de tentativas para ter chance.
login_limiter = AttemptLimiter(max_attempts=5, window_seconds=15 * 60)

# Login por IP: 20 falhas em 15 min vindas do MESMO IP bloqueiam aquele IP.
# 20 é maior que 5 porque um IP pode ser uma empresa inteira (vários usuários
# legítimos atrás do mesmo IP). O que ele barra é a varredura: testar 20 contas
# diferentes do mesmo lugar em 15 min já é comportamento de ataque, não de uso normal.
# Só contam FALHAS (nunca logins com senha certa), para não punir quem usa muito o sistema.
login_ip_limiter = AttemptLimiter(max_attempts=20, window_seconds=15 * 60)

# Reset de senha por email: 3 pedidos em 15 min para o MESMO email.
# Sem isso, qualquer um poderia encher a caixa de entrada da vítima de emails de reset.
reset_limiter = AttemptLimiter(max_attempts=3, window_seconds=15 * 60)

# Reset de senha por IP: 10 pedidos em 15 min vindos do MESMO IP.
# Aqui contam PEDIDOS (não só falhas), porque o endpoint sempre responde igual
# — mesmo para email inexistente — então não dá para saber se "falhou".
# 10 é maior que 3 porque um IP pode atender vários usuários; o que ele barra é
# o envio em massa de resets para muitos emails diferentes de um só lugar.
reset_ip_limiter = AttemptLimiter(max_attempts=10, window_seconds=15 * 60)

# Limite honesto, em memória e para 1 processo só: se o backend reiniciar, os
# contadores zeram, e com vários workers cada um teria o seu contador.
# Em produção, trocar estes 4 limiters por Redis mantendo a mesma interface
# (blocked/check/fail/reset/clear) — o resto do código não precisa mudar.
# O bloqueio é sempre de 15 min (a janela): não há bloqueio progressivo de 1h
# aqui, para não travar um IP compartilhado por tempo demais sem evidência.
