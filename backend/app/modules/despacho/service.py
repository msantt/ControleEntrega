from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.config import get_settings

from app.core.database import utcnow
from app.modules.despacho.repository import DespachoRepository
from app.modules.despacho.schemas import (CardPalete, ClienteGeo, Coluna, EventoFeed, GeoDespacho, MapaDespacho, PontoFabrica,
                                                    PontoSerie, ResumoDespacho)
from app.modules.paletes.models import PaleteStatus

# ordem do "fluxo" na tela, da esquerda (fábrica) para a direita (cliente/retorno)
ORDEM = [PaleteStatus.AGUARDANDO, PaleteStatus.SEPARADO, PaleteStatus.CARREGADO, PaleteStatus.EM_TRANSITO,
         PaleteStatus.ENTREGUE, PaleteStatus.RECUSADO, PaleteStatus.DEVOLVIDO]


def situacao_do_cliente(contagem: dict[str, int]) -> str:
    """Resume o cliente numa cor. O pior caso vence: recusa/devolução > a caminho > ainda na fábrica > tudo entregue."""
    tem = lambda *ss: any(contagem.get(s, 0) for s in ss)  # noqa: E731
    if tem("RECUSADO", "DEVOLVIDO"):
        return "problema"
    if tem("CARREGADO", "EM_TRANSITO"):
        return "em_rota"
    if tem("AGUARDANDO", "SEPARADO"):
        return "na_fabrica"
    return "entregue"


class DespachoService:
    def __init__(self, db: Session):
        self.repo = DespachoRepository(db)

    def mapa(self, limite_por_coluna: int) -> MapaDespacho:
        agg = self.repo.agregado_status()
        colunas = []
        for st in ORDEM:
            total, qtd = agg.get(st.value, (0, 0))
            cards = [CardPalete(
                codigo=p.codigo, sequencia=p.sequencia, pedido_numero=p.pedido.numero, nf=p.faturamento.numero_nf,
                cliente_nome=p.pedido.cliente.nome, quantidade=p.quantidade,
                entregador_nome=p.entregador.nome if p.entregador else None, motivo=p.motivo, updated_at=p.updated_at,
            ) for p in self.repo.coluna(st, limite_por_coluna)]
            colunas.append(Coluna(status=st, total=total, quantidade=qtd, paletes=cards))
        return MapaDespacho(colunas=colunas, atualizado_em=utcnow())

    def geo(self, dias: int) -> GeoDespacho:
        s = get_settings()
        linhas = self.repo.por_cliente(utcnow() - timedelta(days=dias))
        por_cliente: dict[int, dict[str, int]] = {}
        unidades: dict[int, int] = {}
        for cid, st, n, q in linhas:
            por_cliente.setdefault(cid, {})[st] = n
            unidades[cid] = unidades.get(cid, 0) + q
        com, sem = [], []
        for c in sorted(self.repo.clientes_por_id(list(por_cliente)), key=lambda c: c.nome):
            item = ClienteGeo(id=c.id, codigo=c.codigo, nome=c.nome, cidade=c.cidade, uf=c.uf, latitude=c.latitude,
                              longitude=c.longitude, contagem=por_cliente[c.id], quantidade=unidades[c.id],
                              situacao=situacao_do_cliente(por_cliente[c.id]))
            (com if c.latitude is not None and c.longitude is not None else sem).append(item)
        fab = PontoFabrica(nome=s.FABRICA_NOME, latitude=s.FABRICA_LAT, longitude=s.FABRICA_LNG) \
            if s.FABRICA_LAT is not None and s.FABRICA_LNG is not None else None
        return GeoDespacho(fabrica=fab, clientes=com, sem_localizacao=sem, atualizado_em=utcnow())

    def resumo(self, dias: int) -> ResumoDespacho:
        agg = self.repo.agregado_status()
        ativos = {s: v for s, v in agg.items() if s != "CANCELADO"}
        return ResumoDespacho(
            total_paletes=sum(n for n, _ in ativos.values()),
            paletes_por_status={s: n for s, (n, _) in agg.items()},
            quantidade_por_status={s: q for s, (_, q) in agg.items()},
            pedidos_por_status=self.repo.pedidos_por_status(),
            serie=[PontoSerie(**p) for p in self.repo.serie_diaria(dias)],
        )

    def feed(self, limit: int) -> list[EventoFeed]:
        return [EventoFeed(
            codigo=e.palete.codigo, de_status=e.de_status, para_status=e.para_status, criado_em=e.criado_em,
            usuario=e.usuario.nome if e.usuario else None, pedido_numero=e.palete.pedido.numero,
            nf=e.palete.faturamento.numero_nf, cliente_nome=e.palete.pedido.cliente.nome, motivo=e.motivo,
            dispositivo=e.dispositivo.nome if e.dispositivo else None,
        ) for e in self.repo.feed(limit)]
