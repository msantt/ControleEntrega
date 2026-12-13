"""Hub de eventos em tempo real para o WebSocket — funciona com VÁRIOS processos.

O problema: com N workers (processos), o coletor bipa no processo A e a tela
do Despacho está conectada no processo B. Um hub em memória (como era até a
6.1.1) só avisaria as telas do processo A.

A solução usa o próprio Postgres como "rádio" (LISTEN/NOTIFY):

    bipagem (processo A) --pg_notify('controle_eventos', json)--> Postgres
    Postgres --> ouvinte do processo A --> telas conectadas em A
             --> ouvinte do processo B --> telas conectadas em B

Ninguém entrega direto para as próprias telas: TODO evento faz a volta pelo
Postgres, inclusive no processo que publicou. Assim não há entrega dobrada
e o caminho é o mesmo com 1 ou 10 processos.

Por que o ouvinte é uma THREAD com conexão síncrona (e não asyncio)?
O modo assíncrono do psycopg não funciona com o event loop padrão do
Windows (Proactor), que é onde o sistema roda. A thread funciona em
qualquer sistema e entrega no loop com call_soon_threadsafe.

Se o ouvinte cair (banco reiniciou), ele reconecta sozinho e, ao voltar,
manda um evento {"tipo": "resync"}: as telas recarregam tudo pelo REST,
porque podem ter perdido eventos enquanto ele estava fora.
"""
import asyncio
import contextlib
import json
import logging
import threading

from sqlalchemy import text

logger = logging.getLogger("controle_entrega.eventos")

CANAL = "controle_eventos"
# NOTIFY aceita até 8000 bytes. Nossos eventos têm ~300; acima do limite
# vira um "resync" (a tela recarrega tudo) em vez de dar erro.
MAX_PAYLOAD = 7900


class EventHub:
    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue] = set()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._dsn: str | None = None
        self._thread: threading.Thread | None = None
        self._parar = threading.Event()
        self.pronto = threading.Event()  # LISTEN ativo (os testes esperam por isto)

    # ---------- ciclo de vida (chamado no lifespan do app) ----------
    def iniciar(self, loop: asyncio.AbstractEventLoop, dsn: str | None) -> None:
        """Liga o ouvinte. Sem dsn (ex.: scripts), entrega só no próprio processo."""
        self._loop, self._dsn = loop, dsn
        if not dsn:
            return
        self._parar.clear()
        self.pronto.clear()
        self._thread = threading.Thread(target=self._escutar, name="ouvinte-eventos", daemon=True)
        self._thread.start()
        if not self.pronto.wait(timeout=10):
            logger.warning("Ouvinte de eventos não conectou em 10 s; tentando em segundo plano.")

    def parar(self) -> None:
        self._parar.set()
        if self._thread:
            self._thread.join(timeout=3)
        self._thread = None
        self.pronto.clear()

    # mantido para quem usa o hub sem Postgres (compatibilidade)
    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    # ---------- telas (WebSocket) ----------
    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=200)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self._subscribers.discard(q)

    # ---------- publicar (chamado pelos services, DEPOIS do commit) ----------
    def publish(self, event: dict) -> None:
        payload = json.dumps(event, default=str, ensure_ascii=False)
        if len(payload.encode()) > MAX_PAYLOAD:
            payload = json.dumps({"tipo": "resync"})
        if not self._dsn:
            self._entregar_local(payload)
            return
        try:
            from app.core.database import engine  # import tardio: evita ciclo database <-> events
            with engine.begin() as conn:
                conn.execute(text("SELECT pg_notify(:canal, :payload)"), {"canal": CANAL, "payload": payload})
        except Exception:
            # Banco fora: pelo menos as telas DESTE processo ficam sabendo.
            logger.exception("Falha ao publicar evento no Postgres; entregando só neste processo")
            self._entregar_local(payload)

    # ---------- internos ----------
    def _escutar(self) -> None:
        """Thread: mantém um LISTEN aberto e repassa cada NOTIFY às telas deste processo."""
        import psycopg

        espera, primeira = 1.0, True
        while not self._parar.is_set():
            try:
                with psycopg.connect(self._dsn, autocommit=True) as conn:
                    conn.execute(f"LISTEN {CANAL}")
                    self.pronto.set()
                    if not primeira:
                        logger.info("Ouvinte de eventos reconectado")
                        self._entregar_local(json.dumps({"tipo": "resync"}))
                    primeira, espera = False, 1.0
                    while not self._parar.is_set():
                        # timeout curto: de segundo em segundo confere se é hora de parar
                        for n in conn.notifies(timeout=1.0):
                            self._entregar_local(n.payload)
            except Exception as e:  # noqa: BLE001 - qualquer queda vira reconexão
                self.pronto.clear()
                if self._parar.is_set():
                    break
                logger.warning("Ouvinte de eventos caiu (%s); reconectando em %.0f s", type(e).__name__, espera)
                self._parar.wait(espera)
                espera = min(espera * 2, 30)

    def _entregar_local(self, payload: str) -> None:
        if self._loop is None or self._loop.is_closed():
            return
        evento = json.loads(payload)
        with contextlib.suppress(RuntimeError):  # loop fechando no desligamento
            self._loop.call_soon_threadsafe(self._distribuir, evento)

    def _distribuir(self, evento: dict) -> None:
        for q in list(self._subscribers):
            # Cliente lento (fila cheia): descarta o evento. Ao reconectar, o front
            # recarrega tudo pelo REST, então nada se perde de verdade.
            with contextlib.suppress(asyncio.QueueFull):
                q.put_nowait(evento)


hub = EventHub()
