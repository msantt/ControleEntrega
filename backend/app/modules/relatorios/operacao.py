"""Relatórios de OPERAÇÃO: entregas por entregador, produtividade por pessoa
e paletes parados. Tudo só leitura, em cima da trilha `palete_eventos`.

Por que contar EVENTOS e não o status atual do palete: o status atual diz
onde o palete está agora; o evento diz o que aconteceu NO PERÍODO. "Quantas
entregas o Carlos fez em dezembro" é pergunta de evento — um palete entregue
em dezembro continua contando em dezembro mesmo que depois aconteça algo.

Período: `de`/`ate` são DIAS no fuso da fábrica (ver core/tempo.py),
inclusivos. Convertidos aqui para o intervalo [de 00:00, ate+1 00:00) local.
"""
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.database import utcnow
from app.core.exceptions import DomainError
from app.core.tempo import TZ, hoje_local
from app.modules.auth.models import User
from app.modules.dispositivos.models import Dispositivo
from app.modules.entregadores.models import Entregador
from app.modules.faturamentos.models import Faturamento
from app.modules.paletes.domain import FINAIS
from app.modules.paletes.models import Palete, PaleteEvento
from app.modules.paletes.models import PaleteStatus as S
from app.modules.pedidos.models import Pedido
from app.modules.relatorios.schemas import (
    EntregaPorEntregador,
    PaleteParado,
    ProdutividadeUsuario,
    RelatorioEntregas,
    RelatorioParados,
    RelatorioProdutividade,
)

MAX_DIAS = 366  # um ano: acima disso o relatório fica pesado e ninguém lê


def periodo(de: date | None, ate: date | None) -> tuple[date, date, datetime, datetime]:
    """Normaliza o período (padrão: últimos 30 dias) e devolve também os
    limites em datetime com fuso, prontos para comparar com `criado_em`."""
    ate = ate or hoje_local()
    de = de or ate - timedelta(days=29)
    if de > ate:
        raise DomainError("A data inicial (de) não pode ser maior que a final (ate)")
    if (ate - de).days >= MAX_DIAS:
        raise DomainError(f"Período máximo de {MAX_DIAS} dias")
    inicio = datetime.combine(de, time.min, tzinfo=TZ)
    fim = datetime.combine(ate + timedelta(days=1), time.min, tzinfo=TZ)
    return de, ate, inicio, fim


class RelatorioOperacaoService:
    def __init__(self, db: Session):
        self.db = db

    # ------------------------------------------------------------------ entregas
    def entregas(self, de: date | None, ate: date | None) -> RelatorioEntregas:
        de, ate, inicio, fim = periodo(de, ate)
        no_periodo = (PaleteEvento.criado_em >= inicio, PaleteEvento.criado_em < fim)

        # 1) Contagem por entregador e tipo (1 query GROUP BY).
        cont = self.db.execute(
            select(PaleteEvento.entregador_id, PaleteEvento.para_status, func.count(),
                   func.coalesce(func.sum(Palete.quantidade), 0))
            .join(Palete, Palete.id == PaleteEvento.palete_id)
            .where(*no_periodo, PaleteEvento.entregador_id.is_not(None),
                   PaleteEvento.para_status.in_([S.CARREGADO.value, S.ENTREGUE.value, S.RECUSADO.value]))
            .group_by(PaleteEvento.entregador_id, PaleteEvento.para_status)
        ).all()
        por_ent: dict[int, dict[str, tuple[int, int]]] = defaultdict(dict)
        for eid, st, n, qtd in cont:
            por_ent[eid][st] = (n, int(qtd))

        # 2) Tempo de rota: para cada ENTREGUE do período, a saída (EM_TRANSITO)
        #    mais recente ANTES dela, do mesmo palete. Feito em Python sobre 2
        #    queries (e não 1 por palete): volume de um mês cabe folgado.
        entregas = self.db.execute(
            select(PaleteEvento.palete_id, PaleteEvento.entregador_id, PaleteEvento.criado_em)
            .where(*no_periodo, PaleteEvento.para_status == S.ENTREGUE.value)
        ).all()
        saidas: dict[int, list[datetime]] = defaultdict(list)
        if entregas:
            for pid, quando in self.db.execute(
                select(PaleteEvento.palete_id, PaleteEvento.criado_em)
                .where(PaleteEvento.para_status == S.EM_TRANSITO.value,
                       PaleteEvento.palete_id.in_({e[0] for e in entregas}))
            ).all():
                saidas[pid].append(quando)
        horas: dict[int, list[float]] = defaultdict(list)
        for pid, eid, quando in entregas:
            anteriores = [s for s in saidas.get(pid, []) if s <= quando]
            if eid is not None and anteriores:
                horas[eid].append((quando - max(anteriores)).total_seconds() / 3600)

        nomes = {e.id: e for e in self.db.scalars(select(Entregador).where(Entregador.id.in_(list(por_ent)))).all()} \
            if por_ent else {}
        linhas = []
        for eid, m in por_ent.items():
            ent = nomes.get(eid)
            entregues, unidades = m.get(S.ENTREGUE.value, (0, 0))
            recusados = m.get(S.RECUSADO.value, (0, 0))[0]
            h = horas.get(eid)
            linhas.append(EntregaPorEntregador(
                entregador_codigo=ent.codigo if ent else None, entregador_nome=ent.nome if ent else "(removido)",
                carregados=m.get(S.CARREGADO.value, (0, 0))[0], entregues=entregues, recusados=recusados,
                unidades_entregues=unidades,
                tempo_medio_horas=round(sum(h) / len(h), 2) if h else None,
                taxa_recusa=round(recusados / (entregues + recusados), 4) if (entregues + recusados) else None,
            ))
        linhas.sort(key=lambda l: (-l.entregues, l.entregador_nome))
        return RelatorioEntregas(de=de, ate=ate, linhas=linhas,
                                 total_entregues=sum(l.entregues for l in linhas),
                                 total_recusados=sum(l.recusados for l in linhas),
                                 unidades_entregues=sum(l.unidades_entregues for l in linhas))

    # ------------------------------------------------------------ produtividade
    def produtividade(self, de: date | None, ate: date | None) -> RelatorioProdutividade:
        de, ate, inicio, fim = periodo(de, ate)
        # Bipagem = evento com de_status (a criação do palete não é leitura de ninguém).
        filtro = (PaleteEvento.criado_em >= inicio, PaleteEvento.criado_em < fim, PaleteEvento.de_status.is_not(None))
        rows = self.db.execute(
            select(PaleteEvento.usuario_id, PaleteEvento.para_status, func.count(),
                   func.min(PaleteEvento.criado_em), func.max(PaleteEvento.criado_em))
            .where(*filtro).group_by(PaleteEvento.usuario_id, PaleteEvento.para_status)
        ).all()
        aparelhos = self.db.execute(
            select(PaleteEvento.usuario_id, Dispositivo.nome).distinct()
            .join(Dispositivo, Dispositivo.id == PaleteEvento.dispositivo_id).where(*filtro)
        ).all()

        dados: dict[int | None, dict] = {}
        for uid, st, n, primeira, ultima in rows:
            d = dados.setdefault(uid, {"por_status": {}, "primeira": primeira, "ultima": ultima})
            d["por_status"][st] = n
            d["primeira"], d["ultima"] = min(d["primeira"], primeira), max(d["ultima"], ultima)
        disp: dict[int | None, set[str]] = defaultdict(set)
        for uid, nome in aparelhos:
            disp[uid].add(nome)
        ids = [u for u in dados if u is not None]
        nomes = {u.id: u.nome for u in self.db.scalars(select(User).where(User.id.in_(ids))).all()} if ids else {}

        linhas = [ProdutividadeUsuario(
            usuario_id=uid, usuario_nome=nomes.get(uid, "(usuário removido)") if uid else "(sem usuário)",
            total=sum(d["por_status"].values()), por_status=d["por_status"], dispositivos=sorted(disp.get(uid, ())),
            primeira=d["primeira"], ultima=d["ultima"],
        ) for uid, d in dados.items()]
        linhas.sort(key=lambda l: (-l.total, l.usuario_nome))
        return RelatorioProdutividade(de=de, ate=ate, linhas=linhas, total_bipagens=sum(l.total for l in linhas))

    # ----------------------------------------------------------- paletes parados
    def parados(self, horas_minimas: int, limite: int) -> RelatorioParados:
        """Paletes em andamento (não ENTREGUE/CANCELADO) sem mudar de status há
        mais de `horas_minimas`. É a lista "o que está esquecido no pátio/na rua"."""
        corte = utcnow() - timedelta(hours=horas_minimas)
        filtro = (Palete.status.notin_(FINAIS), Palete.updated_at < corte)
        por_status = {st.value: n for st, n in self.db.execute(
            select(Palete.status, func.count()).where(*filtro).group_by(Palete.status)).all()}
        paletes = self.db.scalars(
            select(Palete).where(*filtro)
            .options(joinedload(Palete.pedido).joinedload(Pedido.cliente), joinedload(Palete.pedido).lazyload(Pedido.itens),
                     joinedload(Palete.faturamento).lazyload(Faturamento.pedido), joinedload(Palete.entregador))
            .order_by(Palete.updated_at).limit(limite)
        ).unique().all()
        agora = utcnow()
        linhas = [PaleteParado(
            codigo=p.codigo, status=p.status.value, pedido=p.pedido.numero, nf=p.faturamento.numero_nf,
            cliente=p.pedido.cliente.nome, entregador=p.entregador.nome if p.entregador else None,
            parado_desde=p.updated_at, horas_parado=round((agora - p.updated_at).total_seconds() / 3600, 1),
        ) for p in paletes]
        return RelatorioParados(horas_minimas=horas_minimas, total=sum(por_status.values()),
                                por_status=por_status, linhas=linhas)


