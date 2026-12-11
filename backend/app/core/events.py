"""Hub de eventos em tempo real (pub/sub em memória) para o WebSocket.

Os services chamam `hub.publish(evento)` DEPOIS do commit. Como os endpoints
síncronos rodam em threads, o publish é thread-safe (call_soon_threadsafe).

Limite: funciona com 1 processo. Para N workers, trocar por Postgres
LISTEN/NOTIFY ou Redis pub/sub mantendo a mesma interface (publish/subscribe).
"""
import asyncio
import contextlib


class EventHub:
    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue] = set()
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=200)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self._subscribers.discard(q)

    def publish(self, event: dict) -> None:
        if self._loop is None:
            return
        for q in list(self._subscribers):
            self._loop.call_soon_threadsafe(self._put, q, event)

    @staticmethod
    def _put(q: asyncio.Queue, event: dict) -> None:
        # Cliente lento (fila cheia): descarta o evento. Ao reconectar, o front
        # recarrega tudo pelo REST, então nada se perde de verdade.
        with contextlib.suppress(asyncio.QueueFull):
            q.put_nowait(event)


hub = EventHub()
