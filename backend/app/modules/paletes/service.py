from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.events import hub
from app.core.exceptions import Conflict, NotFound
from app.modules.acesso import guard
from app.modules.acesso.catalogo import PERM_POR_STATUS
from app.modules.auth.models import User
from app.modules.entregadores.repository import EntregadorRepository
from app.modules.faturamentos.models import FaturamentoStatus
from app.modules.faturamentos.repository import FaturamentoRepository
from app.modules.paletes import domain
from app.modules.paletes.models import Palete, PaleteEvento
from app.modules.paletes.models import PaleteStatus as S
from app.modules.paletes.repository import PaleteRepository
from app.modules.paletes.schemas import PaleteAtual, ResumoFaturamento
from app.modules.pedidos.domain import calcular_status
from app.modules.pedidos.models import PedidoStatus
from app.modules.pedidos.repository import PedidoRepository

MAX_PALETES_POR_GERACAO = 500


class PaleteService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = PaleteRepository(db)
        self.faturamentos = FaturamentoRepository(db)
        self.pedidos = PedidoRepository(db)
        self.entregadores = EntregadorRepository(db)

    # ---------- leitura ----------
    def get(self, codigo: str) -> Palete:
        # com_eventos=True: o detalhe serializa os eventos, então eles já
        # vêm junto (selectinload, ver repository) em vez de 1 query por
        # palete na hora de serializar.
        p = self.repo.get_by_codigo(codigo, com_eventos=True)
        if not p:
            raise NotFound(f"Palete '{codigo.strip().upper()}' não encontrado")
        return p

    def listar(self, skip, limit, q, status, pedido, nf, entregador):
        return self.repo.list_filtered(skip, limit, q, status, pedido, nf, entregador)

    def do_faturamento(self, nf: str) -> list[Palete]:
        fat = self._fat(nf)
        return self.repo.do_faturamento(fat.id)

    def totais(self, paletes: list[Palete]) -> dict[int, int]:
        return self.repo.totais_por_faturamento(list({p.faturamento_id for p in paletes}))

    def resumo(self, nf: str) -> ResumoFaturamento:
        fat = self._fat(nf)
        agg = self.repo.agregado_por_status(fat.id)
        ativos = {s: v for s, v in agg.items() if s != "CANCELADO"}
        paletizado = sum(q for _, q in ativos.values())
        total = sum(n for n, _ in ativos.values())
        atual = self.repo.atual_do_faturamento(fat.id)
        return ResumoFaturamento(
            nf=fat.numero_nf, pedido_numero=fat.pedido.numero, faturado=fat.quantidade,
            paletizado=paletizado, a_paletizar=max(fat.quantidade - paletizado, 0), total_paletes=total,
            paletes_por_status={s: n for s, (n, _) in agg.items()},
            quantidade_por_status={s: q for s, (_, q) in agg.items()},
            entregue=agg.get("ENTREGUE", (0, 0))[1],
            palete_atual=PaleteAtual(codigo=atual.codigo, sequencia=atual.sequencia, quantidade=atual.quantidade,
                                     status=atual.status, posicao=f"{atual.sequencia}/{total}") if atual else None,
        )

    # ---------- geração de paletes (identificação por pedido + NF) ----------
    def gerar(self, nf: str, quantidade_por_palete: int) -> list[Palete]:
        fat = self._fat(nf)
        pedido = fat.pedido
        self.pedidos.get_for_update(pedido.id)  # serializa gerações concorrentes da mesma NF
        # Relê a NF depois da trava: ela pode ter sido cancelada enquanto
        # esta requisição esperava (o pedido já é relido pelo get_for_update).
        self.db.refresh(fat)

        # Sem esta checagem, gerar paletes num pedido cancelado faria o
        # status do pedido voltar para ABERTO/EM_SEPARACAO (o status é
        # derivado dos paletes) — o cancelamento seria "ressuscitado".
        # A criação de NF já barra pedido cancelado; a geração barra aqui.
        if pedido.status == PedidoStatus.CANCELADO:
            raise Conflict("Pedido cancelado não pode gerar paletes")
        # NF cancelada também não gera palete: ela foi estornada e o saldo
        # voltou para o pedido; gerar palete dela criaria etiqueta de uma
        # NF que não vale mais.
        if fat.status == FaturamentoStatus.CANCELADA:
            raise Conflict("NF cancelada não pode gerar paletes")

        agg = self.repo.agregado_por_status(fat.id)
        ja = sum(q for s, (_, q) in agg.items() if s != "CANCELADO")
        restante = fat.quantidade - ja
        if restante <= 0:
            raise Conflict("Toda a quantidade desta NF já está paletizada")

        partes = domain.dividir_quantidade(restante, quantidade_por_palete)
        if len(partes) > MAX_PALETES_POR_GERACAO:
            raise Conflict(f"Isso geraria {len(partes)} paletes (máx. {MAX_PALETES_POR_GERACAO}). "
                           "Aumente a quantidade por palete")

        seq = self.repo.max_sequencia(fat.id)  # inclui cancelados: códigos nunca se repetem
        novos = []
        for q in partes:
            seq += 1
            p = Palete(codigo=domain.montar_codigo(pedido.numero, fat.numero_nf, seq), pedido_id=pedido.id,
                       faturamento_id=fat.id, sequencia=seq, quantidade=q, status=S.AGUARDANDO)
            self.db.add(p)
            novos.append(p)
        try:
            self.db.flush()
            for p in novos:
                self.repo.add_evento(PaleteEvento(palete_id=p.id, de_status=None, para_status=S.AGUARDANDO.value))
            self._atualizar_status_pedido(pedido.id)
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise Conflict("Conflito ao gerar paletes (alguém gerou ao mesmo tempo). Tente novamente") from None
        hub.publish({"tipo": "palete.gerado", "nf": fat.numero_nf, "pedido": pedido.numero, "quantidade": len(novos)})
        return self.repo.do_faturamento(fat.id)

    # ---------- bipagem / transição ----------
    def transicionar(self, codigo: str, para: S, user: User, entregador_codigo: str | None = None,
                     motivo: str | None = None, dispositivo=None) -> Palete:
        guard.exigir(user, PERM_POR_STATUS[para.value])  # cada tipo de bipagem tem a sua permissão

        # Trava PEDIDO e depois PALETE (sempre nessa ordem, ver get_for_update).
        # Só travar o palete não bastava: o status do pedido é recalculado a
        # partir de TODOS os paletes dele. Com dois coletores entregando os
        # 2 últimos paletes no mesmo instante, cada transação via o outro
        # palete "ainda em trânsito" e o pedido ficava preso em
        # ENTREGA_PARCIAL para sempre (o estresse pegou 12 em 15).
        # Com a trava do pedido, bipagens do MESMO pedido fazem fila
        # (milissegundos); pedidos diferentes seguem em paralelo.
        pedido_id = self.repo.pedido_id_do_codigo(codigo)
        if pedido_id is not None:
            self.pedidos.get_for_update(pedido_id)
        p = self.repo.get_by_codigo(codigo, for_update=True)  # 2 bipadas do mesmo palete não se atropelam
        if not p:
            raise NotFound(f"Palete '{codigo.strip().upper()}' não encontrado — confira a etiqueta")
        de = p.status
        if de == para:
            raise Conflict(f"Palete {p.codigo} já está em {para.value}")
        if not domain.pode_transitar(de, para):
            ok = ", ".join(s.value for s in sorted(domain.TRANSICOES[de], key=lambda x: x.value)) or "nenhuma (estado final)"
            raise Conflict(f"Transição inválida: {de.value} → {para.value}. A partir de {de.value} só é possível: {ok}")

        entregador = None
        if para == S.CARREGADO:
            if not entregador_codigo:
                raise Conflict("Informe o entregador ao carregar o palete")
            entregador = self.entregadores.get_by_codigo(entregador_codigo)
            if not entregador:
                raise NotFound(f"Entregador '{entregador_codigo}' não encontrado")
            if not entregador.ativo:
                raise Conflict("Entregador inativo")
            p.entregador_id = entregador.id
        if para == S.RECUSADO:
            if not motivo or len(motivo.strip()) < 3:
                raise Conflict("Informe o motivo da recusa")
            p.motivo = motivo.strip()
        if para == S.CANCELADO:
            # Cancelar sem motivo some no histórico: depois ninguém sabe
            # por que aquele palete foi baixado. Mesma regra da recusa.
            if not motivo or len(motivo.strip()) < 3:
                raise Conflict("Informe o motivo do cancelamento")
            p.motivo = motivo.strip()
        if para == S.DEVOLVIDO:
            # Devolver só acontece depois de uma recusa, então o motivo da
            # recusa já está em p.motivo. Se quem bipou não repetir o motivo,
            # herda o da recusa — a devolução nunca fica sem motivo na
            # auditoria, e o fluxo antigo (bipar DEVOLVIDO sem repetir o
            # motivo) continua funcionando. Sem motivo nenhum, recusa.
            motivo_efetivo = motivo.strip() if motivo and len(motivo.strip()) >= 3 else p.motivo
            if not motivo_efetivo or len(motivo_efetivo.strip()) < 3:
                raise Conflict("Informe o motivo da devolução")
            p.motivo = motivo_efetivo.strip()

        # Salva ANTES de zerar abaixo: ao reabrir (voltar para AGUARDANDO
        # ou SEPARADO) o entregador é desvinculado do palete, mas o evento
        # de auditoria precisa guardar QUEM estava com ele até ali.
        # Antes deste fix o evento era criado depois do zeramento e perdia
        # o entregador (ficava None).
        entregador_evento_id = entregador.id if entregador else p.entregador_id
        # O motivo do evento também é capturado antes da limpeza abaixo.
        motivo_evento = motivo.strip() if motivo else p.motivo
        if para in (S.AGUARDANDO, S.SEPARADO):  # reabertura / desfazer carga
            p.entregador_id = None
            # Limpa o motivo nos dois casos: ao voltar, o motivo antigo
            # (recusa/cancelamento) não vale mais para o novo ciclo do
            # palete. Antes só AGUARDANDO limpava; SEPARADO mantinha um
            # motivo velho na tela.
            p.motivo = None

        p.status = para
        self.db.flush()
        self.repo.add_evento(PaleteEvento(
            palete_id=p.id, de_status=de.value, para_status=para.value, usuario_id=user.id,
            entregador_id=entregador_evento_id,
            motivo=motivo_evento, dispositivo_id=dispositivo.id if dispositivo else None,
        ))
        pedido_status = self._atualizar_status_pedido(p.pedido_id)
        self.db.commit()
        self.db.refresh(p)

        hub.publish({
            "tipo": "palete.status", "codigo": p.codigo, "de": de.value, "para": para.value,
            "pedido": p.pedido.numero, "pedido_status": pedido_status, "nf": p.faturamento.numero_nf,
            "cliente": p.pedido.cliente.nome, "quantidade": p.quantidade,
            "entregador": p.entregador.nome if p.entregador else None, "motivo": motivo,
            "dispositivo": dispositivo.nome if dispositivo else None, "usuario": user.nome,
        })
        return p

    # ---------- internos ----------
    def _fat(self, nf: str):
        fat = self.faturamentos.get_by_nf(nf)
        if not fat:
            raise NotFound(f"Faturamento (NF) '{nf}' não encontrado")
        return fat

    def _atualizar_status_pedido(self, pedido_id: int) -> str:
        self.db.flush()
        status = calcular_status(self.repo.status_do_pedido(pedido_id))
        pedido = self.pedidos.get(pedido_id)
        pedido.status = status
        return status.value
