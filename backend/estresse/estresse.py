"""Teste de estresse do ControleEntrega, contra um servidor DE VERDADE.

Não é teste unitário: este script fala HTTP com o servidor rodando (o mesmo
que os PCs usam) e tenta quebrá-lo de 3 jeitos:

  1. CORRIDA (concorrência): várias requisições no MESMO instante disputando
     o mesmo recurso — dois coletores bipando o mesmo palete, duas NFs
     disputando o mesmo saldo, cancelar o pedido enquanto alguém fatura.
     Aqui não importa a velocidade, importa a REGRA: no fim, o banco tem que
     estar coerente (ex.: nunca faturar mais que o pedido).
  2. CARGA: N "usuários virtuais" navegando e bipando sem parar por T
     segundos. Mede requisições/s, latência (p50/p95/p99) e erros.
  3. VOLUME: gera dezenas de milhares de paletes e mede se as listas e os
     relatórios continuam rápidos com o banco cheio.

Cada cenário termina com ✔ (regra respeitada) ou ✘ (achou problema).

⚠️  Ele CRIA dados (pedidos S..., NFs, paletes, um cliente e um dispositivo
"Estresse"). Rode num banco de TESTE/homologação, nunca no da operação.

Uso (com o servidor no ar):
    cd backend
    python -m estresse.estresse --url http://localhost:8000 --email admin@... --senha ...
    python -m estresse.estresse --cenarios corrida              # só as corridas
    python -m estresse.estresse --cenarios carga --usuarios 60 --segundos 60
    python -m estresse.estresse --cenarios volume --volume 50000

O login precisa ser de um ADMIN (o script cadastra cliente, dispositivo etc.).
Senha também pode vir da variável de ambiente ESTRESSE_SENHA.
"""
from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import os
import random
import statistics
import sys
import time
import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass, field

import httpx

# ----------------------------------------------------------------------------
# Utilidades
# ----------------------------------------------------------------------------

OK, FALHA = "✔", "✘"  # ✔ ✘


def _digitos_verificadores(base: list[int], pesos: list[int]) -> int:
    resto = sum(d * p for d, p in zip(base, pesos, strict=False)) % 11
    return 0 if resto < 2 else 11 - resto


def cnpj_aleatorio() -> str:
    """CNPJ válido (dígitos verificadores certos), para o cadastro aceitar."""
    b = [random.randint(0, 9) for _ in range(8)] + [0, 0, 0, 1]
    b.append(_digitos_verificadores(b, [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]))
    b.append(_digitos_verificadores(b, [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]))
    return "".join(map(str, b))


def cpf_aleatorio() -> str:
    b = [random.randint(0, 9) for _ in range(9)]
    b.append(_digitos_verificadores(b, list(range(10, 1, -1))))
    b.append(_digitos_verificadores(b, list(range(11, 1, -1))))
    return "".join(map(str, b))


def percentil(valores: list[float], p: float) -> float:
    if not valores:
        return 0.0
    v = sorted(valores)
    k = (len(v) - 1) * p
    i, f = int(k), k - int(k)
    return v[i] if i + 1 >= len(v) else v[i] + (v[i + 1] - v[i]) * f


@dataclass
class Resultado:
    nome: str
    ok: bool
    detalhe: str
    extras: list[str] = field(default_factory=list)


@dataclass
class Medidas:
    """Latências (ms) e códigos HTTP por rota, para o relatório de carga."""
    lat: dict[str, list[float]] = field(default_factory=lambda: defaultdict(list))
    codigos: dict[str, Counter] = field(default_factory=lambda: defaultdict(Counter))
    erros_rede: Counter = field(default_factory=Counter)

    def registrar(self, rota: str, ms: float, codigo: int) -> None:
        self.lat[rota].append(ms)
        self.codigos[rota][codigo] += 1


# ----------------------------------------------------------------------------
# Cliente da API
# ----------------------------------------------------------------------------

class Api:
    def __init__(self, url: str, timeout: float = 60.0, conexoes: int = 200):
        self.url = url.rstrip("/")
        limites = httpx.Limits(max_connections=conexoes, max_keepalive_connections=conexoes)
        self.http = httpx.AsyncClient(base_url=self.url, timeout=timeout, limits=limites,
                                      headers={"Accept": "application/json"})
        self.h: dict[str, str] = {}       # Authorization do admin
        self.leitores: list[dict[str, str]] = []  # Authorization + X-Device-Token, 1 por coletor
        self.run = uuid.uuid4().hex[:5].upper()  # prefixo dos números desta rodada
        self._n = 0
        self.cliente = self.material = self.entregador = ""

    async def fechar(self):
        await self.http.aclose()

    def numero(self) -> str:
        """Número único de pedido/NF (só letras e dígitos, até 20)."""
        self._n += 1
        return f"S{self.run}{self._n:06d}"

    async def req(self, metodo: str, rota: str, *, medidas: Medidas | None = None, nome: str | None = None,
                  headers: dict | None = None, **kw) -> httpx.Response | None:
        t = time.perf_counter()
        try:
            r = await self.http.request(metodo, rota, headers=headers or self.h, **kw)
        except httpx.HTTPError as e:
            if medidas is not None:
                medidas.erros_rede[type(e).__name__] += 1
            return None
        if medidas is not None:
            medidas.registrar(nome or rota, (time.perf_counter() - t) * 1000, r.status_code)
        return r

    async def login(self, email: str, senha: str) -> dict[str, str]:
        r = await self.http.post("/auth/login", data={"username": email, "password": senha,
                                                      "client_id": "Estresse"})
        if r.status_code != 200:
            sys.exit(f"Login falhou ({r.status_code}): {r.text}")
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    async def preparar(self, email: str, senha: str) -> None:
        """Cadastros mínimos: material, cliente, entregador e um dispositivo de bipagem."""
        self.h = await self.login(email, senha)
        me = (await self.http.get("/auth/me", headers=self.h)).json()
        if not me.get("is_admin"):
            sys.exit("Use o login de um ADMIN (o script precisa cadastrar dispositivo, cliente...).")

        async def criar(rota, corpo):
            r = await self.http.post(rota, json=corpo, headers=self.h)
            if r.status_code != 201:
                sys.exit(f"Falha ao preparar {rota}: {r.status_code} {r.text}")
            return r.json()

        self.material = (await criar("/materiais/", {"nome": f"Material Estresse {self.run}"}))["codigo"]
        self.cliente = (await criar("/clientes/", {"nome": f"Cliente Estresse {self.run}",
                                                   "documento": cnpj_aleatorio(), "cidade": "Camaçari"}))["codigo"]
        self.entregador = (await criar("/entregadores/", {"nome": f"Entregador Estresse {self.run}",
                                                          "cpf": cpf_aleatorio()}))["codigo"]
        # Vários coletores, como na expedição de verdade. Com um só, as
        # bipagens fariam fila na linha do dispositivo e esconderiam corridas.
        for i in range(8):
            disp = await criar("/dispositivos/", {"nome": f"Estresse {self.run} #{i + 1}"})
            self.leitores.append({**self.h, "X-Device-Token": disp["token"]})

    async def pedido(self, quantidade: int) -> str:
        num = self.numero()
        r = await self.http.post("/pedidos/", headers=self.h, json={
            "numero": num, "cliente_codigo": self.cliente,
            "itens": [{"material_codigo": self.material, "quantidade": quantidade}]})
        assert r.status_code == 201, r.text
        return num

    async def nf(self, pedido: str, quantidade: int) -> str:
        num = self.numero()
        r = await self.http.post("/faturamentos/", headers=self.h,
                                 json={"numero_nf": num, "pedido_numero": pedido, "quantidade": quantidade})
        assert r.status_code == 201, r.text
        return num

    async def gerar(self, nf: str, por_palete: int) -> list[str]:
        r = await self.http.post(f"/faturamentos/{nf}/paletes", headers=self.h,
                                 json={"quantidade_por_palete": por_palete})
        assert r.status_code == 201, r.text
        return [p["codigo"] for p in r.json()]

    async def bipar(self, codigo: str, para: str, medidas: Medidas | None = None, leitor: int | None = None,
                    **extra) -> httpx.Response | None:
        """Bipa usando um coletor aleatório (ou o de índice `leitor`)."""
        h = self.leitores[leitor % len(self.leitores)] if leitor is not None else random.choice(self.leitores)
        corpo = {"codigo": codigo, "para": para, **extra}
        if para == "CARREGADO":
            corpo.setdefault("entregador_codigo", self.entregador)
        return await self.req("POST", "/paletes/scan", json=corpo, headers=h,
                              medidas=medidas, nome=f"POST /paletes/scan ({para})")

    async def levar_ate(self, codigo: str, status_final: str) -> None:
        """Anda com o palete pela máquina de estados até `status_final`."""
        for st in ("SEPARADO", "CARREGADO", "EM_TRANSITO", "ENTREGUE"):
            r = await self.bipar(codigo, st)
            assert r is not None and r.status_code == 200, (codigo, st, r and r.text)
            if st == status_final:
                return


def _resumo_codigos(respostas: list[httpx.Response | None]) -> Counter:
    return Counter(r.status_code if r is not None else "rede" for r in respostas)


def _tem_5xx(c: Counter) -> bool:
    return any(k == "rede" or (isinstance(k, int) and k >= 500) for k in c)


# ----------------------------------------------------------------------------
# 1) Corridas: regra de negócio sob concorrência
# ----------------------------------------------------------------------------

async def corrida_mesmo_palete(api: Api, n: int = 30) -> Resultado:
    """N coletores bipam o MESMO palete para SEPARADO no mesmo instante.
    Certo: exatamente 1 passa, o resto leva 409, e o histórico tem 1 evento só."""
    ped = await api.pedido(100)
    codigo = (await api.gerar(await api.nf(ped, 100), 100))[0]
    resp = await asyncio.gather(*(api.bipar(codigo, "SEPARADO", leitor=i) for i in range(n)))
    c = _resumo_codigos(resp)
    det = (await api.http.get(f"/paletes/{codigo}", headers=api.h)).json()
    eventos = sum(1 for e in det.get("eventos", []) if e.get("para_status") == "SEPARADO")
    ok = c.get(200) == 1 and c.get(409) == n - 1 and eventos == 1 and not _tem_5xx(c)
    return Resultado("Mesmo palete bipado por N coletores", ok,
                     f"{n} bipadas simultâneas -> {dict(c)}; eventos SEPARADO no histórico: {eventos}")


async def corrida_status_pedido(api: Api, rodadas: int = 15, k: int = 4) -> Resultado:
    """Os K últimos paletes de um pedido são ENTREGUES no mesmo instante.
    Certo: o pedido termina ENTREGUE. Se cada transação recalcular o status
    vendo a outra 'ainda em trânsito', o pedido fica preso em PARCIAL."""
    erradas = []
    for _ in range(rodadas):
        ped = await api.pedido(k * 10)
        codigos = await api.gerar(await api.nf(ped, k * 10), 10)
        await asyncio.gather(*(api.levar_ate(c, "EM_TRANSITO") for c in codigos))
        resp = await asyncio.gather(*(api.bipar(c, "ENTREGUE", leitor=i) for i, c in enumerate(codigos)))
        c = _resumo_codigos(resp)
        status = (await api.http.get(f"/pedidos/{ped}", headers=api.h)).json()["status"]
        if status != "ENTREGUE" or c.get(200) != k:
            erradas.append(f"{ped}: status={status} respostas={dict(c)}")
    return Resultado("Status do pedido com entregas simultâneas", not erradas,
                     f"{rodadas} pedidos x {k} paletes entregues juntos -> {len(erradas)} com status errado",
                     erradas[:5])


async def corrida_saldo_nf(api: Api, n: int = 30) -> Resultado:
    """N NFs de 100 un. disputam um pedido de 1.000 un. ao mesmo tempo.
    Certo: exatamente 10 passam e a soma faturada nunca passa de 1.000."""
    ped = await api.pedido(1000)
    resp = await asyncio.gather(*(api.req("POST", "/faturamentos/", json={
        "numero_nf": api.numero(), "pedido_numero": ped, "quantidade": 100}) for _ in range(n)))
    c = _resumo_codigos(resp)
    lista = (await api.http.get("/faturamentos/", params={"pedido": ped, "limit": 100}, headers=api.h)).json()
    soma = sum(f["quantidade"] for f in lista["items"] if f.get("status", "ATIVA") == "ATIVA")
    ok = c.get(201) == 10 and soma == 1000 and not _tem_5xx(c)
    return Resultado("Saldo do pedido disputado por N NFs", ok,
                     f"{n} NFs de 100 un. num pedido de 1000 -> {dict(c)}; faturado = {soma}")


async def corrida_cancelar_vs_faturar(api: Api, rodadas: int = 25) -> Resultado:
    """Cancelar o pedido e emitir NF dele no mesmo instante.
    Certo: nunca terminar com pedido CANCELADO **e** NF ativa."""
    ruins, codigos = [], Counter()
    for _ in range(rodadas):
        ped = await api.pedido(100)
        nf = api.numero()
        r_cancel, r_nf = await asyncio.gather(
            api.req("POST", f"/pedidos/{ped}/cancelar"),
            api.req("POST", "/faturamentos/", json={"numero_nf": nf, "pedido_numero": ped, "quantidade": 100}))
        codigos.update(_resumo_codigos([r_cancel, r_nf]))
        status = (await api.http.get(f"/pedidos/{ped}", headers=api.h)).json()["status"]
        nf_ok = r_nf is not None and r_nf.status_code == 201
        if status == "CANCELADO" and nf_ok:
            ruins.append(f"pedido {ped} CANCELADO com NF {nf} ativa")
    return Resultado("Cancelar pedido x emitir NF ao mesmo tempo", not ruins and not _tem_5xx(codigos),
                     f"{rodadas} disputas -> {len(ruins)} pedidos cancelados com NF valendo; códigos {dict(codigos)}",
                     ruins[:5])


async def corrida_gerar_paletes(api: Api, n: int = 15) -> Resultado:
    """N pessoas clicam 'Gerar paletes' na mesma NF ao mesmo tempo.
    Certo: paletizado == faturado (nada em dobro) e códigos sem repetir."""
    ped = await api.pedido(1000)
    nf = await api.nf(ped, 1000)
    resp = await asyncio.gather(*(api.req("POST", f"/faturamentos/{nf}/paletes",
                                          json={"quantidade_por_palete": 100}) for _ in range(n)))
    c = _resumo_codigos(resp)
    paletes = (await api.http.get(f"/faturamentos/{nf}/paletes", headers=api.h)).json()
    total = sum(p["quantidade"] for p in paletes if p["status"] != "CANCELADO")
    unicos = len({p["codigo"] for p in paletes}) == len(paletes)
    ok = total == 1000 and unicos and c.get(201) == 1 and not _tem_5xx(c)
    return Resultado("Gerar paletes da mesma NF em paralelo", ok,
                     f"{n} cliques simultâneos -> {dict(c)}; paletizado={total}/1000; códigos únicos={unicos}")


async def corrida_cancelar_nf_vs_gerar(api: Api, rodadas: int = 20) -> Resultado:
    """Cancelar a NF e gerar os paletes dela no mesmo instante.
    Certo: nunca terminar com NF CANCELADA e palete ativo."""
    ruins, codigos = [], Counter()
    for _ in range(rodadas):
        ped = await api.pedido(1000)
        nf = await api.nf(ped, 1000)
        r_c, r_g = await asyncio.gather(
            api.req("POST", f"/faturamentos/{nf}/cancelar", json={"motivo": "Teste de estresse"}),
            api.req("POST", f"/faturamentos/{nf}/paletes", json={"quantidade_por_palete": 100}))
        codigos.update(_resumo_codigos([r_c, r_g]))
        st = (await api.http.get(f"/faturamentos/{nf}", headers=api.h)).json()["status"]
        ativos = [p for p in (await api.http.get(f"/faturamentos/{nf}/paletes", headers=api.h)).json()
                  if p["status"] != "CANCELADO"]
        if st == "CANCELADA" and ativos:
            ruins.append(f"NF {nf} CANCELADA com {len(ativos)} paletes ativos")
    return Resultado("Cancelar NF x gerar paletes ao mesmo tempo", not ruins and not _tem_5xx(codigos),
                     f"{rodadas} disputas -> {len(ruins)} NFs canceladas com palete ativo; códigos {dict(codigos)}",
                     ruins[:5])


# ----------------------------------------------------------------------------
# 2) Carga: muita gente usando ao mesmo tempo
# ----------------------------------------------------------------------------

LEITURAS = [
    ("GET", "/pedidos/", {"limit": 50}),
    ("GET", "/paletes/", {"limit": 50}),
    ("GET", "/faturamentos/", {"limit": 50}),
    ("GET", "/despacho/resumo", None),
    ("GET", "/despacho/mapa", None),
    ("GET", "/despacho/eventos", None),
    ("GET", "/relatorios/faturamento", None),
    ("GET", "/relatorios/entregas", None),
    ("GET", "/relatorios/paletes-parados", None),
    ("GET", "/relatorios/produtividade", None),
    ("GET", "/auth/me", None),
]


async def carga(api: Api, usuarios: int, segundos: int, email: str, senha: str) -> Resultado:
    """`usuarios` pessoas: 3 em cada 4 navegam (leituras), 1 em cada 4 bipa
    paletes do começo ao fim. Cada pessoa tem o próprio login (sessão)."""
    medidas = Medidas()
    # Estoque de paletes para os bipadores (cada um anda com os seus).
    bipadores = max(1, usuarios // 4)
    por_bipador = 40
    ped = await api.pedido(bipadores * por_bipador * 10)
    estoque = await api.gerar(await api.nf(ped, bipadores * por_bipador * 10), 10)
    lotes = [estoque[i::bipadores] for i in range(bipadores)]

    tokens = [await api.login(email, senha) for _ in range(min(usuarios, 20))]  # sessões distintas
    fim = time.perf_counter() + segundos

    async def navegador(i: int):
        h = tokens[i % len(tokens)]
        while time.perf_counter() < fim:
            metodo, rota, params = random.choice(LEITURAS)
            await api.req(metodo, rota, params=params, headers=h, medidas=medidas, nome=f"{metodo} {rota}")

    async def bipador(lote: list[str]):
        for codigo in lote:
            for st in ("SEPARADO", "CARREGADO", "EM_TRANSITO", "ENTREGUE"):
                if time.perf_counter() >= fim:
                    return
                await api.bipar(codigo, st, medidas)

    t0 = time.perf_counter()
    await asyncio.gather(*(navegador(i) for i in range(usuarios - bipadores)), *(bipador(lt) for lt in lotes))
    dur = time.perf_counter() - t0

    linhas, total, ruins = [], 0, 0
    todas: list[float] = []
    for rota in sorted(medidas.lat):
        lat, cods = medidas.lat[rota], medidas.codigos[rota]
        n = len(lat)
        total += n
        todas += lat
        erros = sum(v for k, v in cods.items() if k >= 500)
        ruins += erros
        linhas.append(f"{rota:<42} {n:>6}  p50 {percentil(lat, .5):>7.0f}  p95 {percentil(lat, .95):>7.0f}"
                      f"  p99 {percentil(lat, .99):>7.0f}  max {max(lat):>7.0f} ms  5xx {erros}"
                      + (f"  outros {dict((k, v) for k, v in cods.items() if k not in (200, 201))}"
                         if any(k not in (200, 201) for k in cods) else ""))
    rede = sum(medidas.erros_rede.values())
    p95 = percentil(todas, .95)
    ok = ruins == 0 and rede == 0
    det = (f"{usuarios} usuários por {segundos}s -> {total} requisições ({total / dur:.0f}/s); "
           f"p50 {percentil(todas, .5):.0f} ms, p95 {p95:.0f} ms, max {max(todas, default=0):.0f} ms; "
           f"5xx={ruins}, falhas de rede={rede} {dict(medidas.erros_rede) if rede else ''}")
    return Resultado("Carga mista (navegação + bipagem)", ok, det, ["", *linhas])


# A tela de Despacho mantém estas consultas abertas (frontend/src/features/despacho/useDespacho.js);
# a cada evento do WebSocket ela recarrega todas.
CONSULTAS_DESPACHO = [("/despacho/mapa", {"limite": 30}), ("/despacho/resumo", None), ("/despacho/eventos", {"limit": 15})]


async def telas_ao_vivo(api: Api, telas: int, bipadas_por_s: float, segundos: int, janela_ms: int,
                        email: str, senha: str) -> Resultado:
    """O pico da expedição: `telas` monitores com o Despacho aberto (WebSocket)
    enquanto os coletores bipam `bipadas_por_s` paletes por segundo.

    Cada bipada vira um evento que chega em TODAS as telas, e cada tela
    recarrega as consultas dela. `janela_ms` = 0 imita o comportamento
    "recarrega a cada evento"; > 0 junta os eventos que chegarem nessa janela
    numa recarga só (o que o front faz desde a 6.1.1).

    Também confere se NENHUM evento se perdeu: cada tela guarda os códigos
    que viu chegar e, no fim, compara com as bipadas que deram 200. Com
    vários processos (WORKERS > 1) isso prova que o LISTEN/NOTIFY entrega o
    evento de um processo para as telas conectadas nos outros."""
    import websockets  # vem com uvicorn[standard]

    medidas = Medidas()
    total_bipadas = int(bipadas_por_s * segundos) + 10
    ped = await api.pedido(total_bipadas * 10)
    estoque = await api.gerar(await api.nf(ped, total_bipadas * 10), 10)
    tokens = [await api.login(email, senha) for _ in range(min(telas, 20))]
    ws_base = api.url.replace("http", "ws", 1)
    fim = time.perf_counter() + segundos
    eventos_recebidos = Counter()
    vistos: list[set[str]] = [set() for _ in range(telas)]  # códigos SEPARADO que cada tela recebeu
    confirmados: set[str] = set()  # bipadas que o servidor confirmou (200)
    coletores_fim = asyncio.Event()
    CARENCIA_S = 3.0  # tempo extra para os últimos eventos chegarem depois da última bipada

    async def recarregar(h):
        await asyncio.gather(*(api.req("GET", rota, params=params, headers=h, medidas=medidas,
                                       nome=f"(tela) GET {rota}") for rota, params in CONSULTAS_DESPACHO))

    async def tela(i: int):
        h = tokens[i % len(tokens)]
        token = h["Authorization"].split()[1]
        pendente: asyncio.Task | None = None
        try:
            async with websockets.connect(f"{ws_base}/despacho/ws?token={token}") as ws:
                await recarregar(h)  # a tela abre carregando tudo
                prazo = None  # vira "agora + carência" quando os coletores terminam
                while True:
                    if prazo is None and coletores_fim.is_set():
                        prazo = time.perf_counter() + CARENCIA_S
                    espera = 0.5 if prazo is None else prazo - time.perf_counter()
                    if espera <= 0:
                        break
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=espera)
                    except TimeoutError:
                        continue
                    eventos_recebidos[i] += 1
                    with contextlib.suppress(ValueError):
                        ev = json.loads(msg)
                        if ev.get("tipo") == "palete.status" and ev.get("para") == "SEPARADO":
                            vistos[i].add(ev["codigo"])
                    if janela_ms <= 0:
                        await recarregar(h)  # comportamento antigo: 1 evento = 1 recarga completa
                    elif pendente is None or pendente.done():
                        async def depois():
                            # espalha um pouco (jitter) para as telas não baterem no mesmo milissegundo
                            await asyncio.sleep(janela_ms / 1000 * random.uniform(1, 1.5))
                            await recarregar(h)
                        pendente = asyncio.create_task(depois())
                if pendente:
                    await pendente
        except Exception as e:  # noqa: BLE001 - conta como falha de rede no relatório
            medidas.erros_rede[f"ws:{type(e).__name__}"] += 1

    async def coletores():
        """Bipa SEPARADO num ritmo fixo (não espera a resposta para manter o ritmo)."""
        intervalo, i, pendentes = 1 / bipadas_por_s, 0, []

        async def bipa(codigo: str):
            r = await api.bipar(codigo, "SEPARADO", medidas)
            if r is not None and r.status_code == 200:
                confirmados.add(codigo)

        await asyncio.sleep(1)  # deixa as telas conectarem antes da primeira bipada
        while time.perf_counter() < fim and i < len(estoque):
            pendentes.append(asyncio.create_task(bipa(estoque[i])))
            i += 1
            await asyncio.sleep(intervalo)
        await asyncio.gather(*pendentes)
        coletores_fim.set()

    t0 = time.perf_counter()
    await asyncio.gather(*(tela(i) for i in range(telas)), coletores())
    dur = time.perf_counter() - t0

    linhas, todas, cinco = [], [], 0
    for rota in sorted(medidas.lat):
        lat, cods = medidas.lat[rota], medidas.codigos[rota]
        todas += lat
        e5 = sum(v for k, v in cods.items() if k >= 500)
        cinco += e5
        linhas.append(f"{rota:<42} {len(lat):>6}  p50 {percentil(lat, .5):>7.0f}  p95 {percentil(lat, .95):>7.0f}"
                      f"  max {max(lat):>7.0f} ms  5xx {e5}")
    scan = [v for k, lat in medidas.lat.items() if "scan" in k for v in lat]
    rede = sum(medidas.erros_rede.values())
    # Evento perdido = bipada confirmada (200) que alguma tela não recebeu.
    perdidos = sum(len(confirmados - v) for v in vistos)
    # Critério: a bipagem (o que o operador sente na mão) responde em < 1 s no p95, e nenhuma tela perde evento.
    ok = cinco == 0 and rede == 0 and perdidos == 0 and percentil(scan, .95) < 1000
    det = (f"{telas} telas, {bipadas_por_s:g} bipadas/s, janela {janela_ms} ms -> "
           f"{len(todas)} req em {dur:.0f}s ({len(todas) / dur:.0f}/s); bipagem p95 {percentil(scan, .95):.0f} ms; "
           f"eventos por tela ~{statistics.mean(eventos_recebidos.values() or [0]):.0f}; "
           f"perdidos {perdidos} de {len(confirmados) * telas}; 5xx={cinco}, rede={rede} "
           f"{dict(medidas.erros_rede) if rede else ''}")
    return Resultado("Telas ao vivo no pico da expedição", ok, det, ["", *linhas])


# ----------------------------------------------------------------------------
# 3) Volume: banco cheio
# ----------------------------------------------------------------------------

async def volume(api: Api, paletes: int) -> Resultado:
    """Gera `paletes` paletes (500 por NF, em paralelo) e mede as telas pesadas."""
    t0 = time.perf_counter()
    nfs = max(1, paletes // 500)
    sem = asyncio.Semaphore(8)

    async def uma_nf():
        async with sem:
            ped = await api.pedido(500 * 10)
            await api.gerar(await api.nf(ped, 500 * 10), 10)

    await asyncio.gather(*(uma_nf() for _ in range(nfs)))
    criacao = time.perf_counter() - t0

    medidas = Medidas()
    for _ in range(5):  # 5 medições de cada tela, uma de cada vez (latência pura)
        for metodo, rota, params in LEITURAS:
            await api.req(metodo, rota, params=params, medidas=medidas, nome=f"{metodo} {rota}")
    linhas, piores = [], []
    for rota, lat in sorted(medidas.lat.items()):
        med = statistics.median(lat)
        cods = dict(medidas.codigos[rota])
        linhas.append(f"{rota:<42} mediana {med:>7.0f} ms   max {max(lat):>7.0f} ms   {cods}")
        if med > 1000 or any(k >= 500 for k in cods):
            piores.append(rota)
    return Resultado(f"Volume ({nfs * 500} paletes novos)", not piores,
                     f"criados em {criacao:.0f}s; telas acima de 1 s ou com erro: {piores or 'nenhuma'}",
                     ["", *linhas])


# ----------------------------------------------------------------------------

async def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--email", required=True, help="login de um ADMIN")
    ap.add_argument("--senha", default=os.getenv("ESTRESSE_SENHA"))
    ap.add_argument("--cenarios", default="corrida,carga,ao-vivo",
                    help="corrida, carga, ao-vivo, volume (separados por vírgula)")
    ap.add_argument("--usuarios", type=int, default=40, help="usuários virtuais na carga")
    ap.add_argument("--segundos", type=int, default=30, help="duração da carga")
    ap.add_argument("--volume", type=int, default=20000, help="quantos paletes criar no cenário volume")
    ap.add_argument("--telas", type=int, default=20, help="telas de Despacho abertas (cenário 'ao-vivo')")
    ap.add_argument("--bipadas", type=float, default=2, help="bipadas por segundo (cenário 'ao-vivo')")
    ap.add_argument("--janela", type=int, default=1500,
                    help="ms para juntar eventos numa recarga (0 = recarrega a cada evento, como antes da 6.1.1)")
    a = ap.parse_args()
    if not a.senha:
        ap.error("informe --senha ou a variável ESTRESSE_SENHA")

    api = Api(a.url)
    resultados: list[Resultado] = []
    try:
        print(f"Servidor: {a.url}  | rodada {api.run}  | preparando cadastros...")
        await api.preparar(a.email, a.senha)
        cen = {c.strip() for c in a.cenarios.split(",")}
        etapas = []
        if "corrida" in cen:
            etapas += [corrida_mesmo_palete(api), corrida_status_pedido(api), corrida_saldo_nf(api),
                       corrida_cancelar_vs_faturar(api), corrida_cancelar_nf_vs_gerar(api),
                       corrida_gerar_paletes(api)]
        if "volume" in cen:
            etapas.append(volume(api, a.volume))
        if "carga" in cen:
            etapas.append(carga(api, a.usuarios, a.segundos, a.email, a.senha))
        if "ao-vivo" in cen:
            etapas.append(telas_ao_vivo(api, a.telas, a.bipadas, a.segundos, a.janela, a.email, a.senha))
        for etapa in etapas:  # um cenário por vez: não misturar os efeitos
            r = await etapa
            resultados.append(r)
            print(f"\n{OK if r.ok else FALHA} {r.nome}\n   {r.detalhe}")
            for linha in r.extras:
                print(f"     {linha}")
    finally:
        await api.fechar()

    falhas = [r for r in resultados if not r.ok]
    print(f"\n=== {len(resultados) - len(falhas)}/{len(resultados)} cenários OK ===")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
