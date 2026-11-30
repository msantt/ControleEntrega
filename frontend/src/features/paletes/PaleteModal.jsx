import { useQuery } from '@tanstack/react-query'
import { STATUS_PALETE, fmtDateTime, fmtNum } from '../../shared/format'
import { ErrorBox, Loading, Modal, PaleteBadge, PedidoBadge } from '../../shared/ui'
import { paletesApi } from './api'

export default function PaleteModal({ codigo, onClose }) {
  const { data: p, isLoading, error } = useQuery({ queryKey: ['palete', codigo], queryFn: () => paletesApi.get(codigo) })
  return (
    <Modal title={`Palete ${codigo}`} onClose={onClose} wide>
      {isLoading ? <Loading /> : error ? <ErrorBox error={error} /> : (
        <>
          <div className="kv">
            <div><span>Status</span><PaleteBadge status={p.status} /></div>
            <div><span>Quantidade</span><b>{fmtNum(p.quantidade)} un.</b></div>
            <div><span>Posição</span><b>{p.sequencia} de {p.total_paletes}</b></div>
            <div><span>Pedido / NF</span><b>{p.pedido_numero} / {p.nf}</b></div>
            <div><span>Cliente</span><b>{p.cliente_nome}</b></div>
            <div><span>Entregador</span><b>{p.entregador_nome ?? '—'}</b></div>
          </div>
          {p.motivo && <div className="error-box"><b>Motivo da recusa:</b> {p.motivo}</div>}
          <h4>Histórico</h4>
          <ul className="timeline">
            {p.eventos.slice().reverse().map((e, i) => (
              <li key={i}>
                <b>{STATUS_PALETE[e.para_status]?.label ?? e.para_status}</b>
                <span>{fmtDateTime(e.criado_em)}{e.usuario ? ` • ${e.usuario}` : ''}{e.entregador_codigo ? ` • ${e.entregador_codigo}` : ''}</span>
                {e.motivo && <em>“{e.motivo}”</em>}
              </li>
            ))}
          </ul>
        </>
      )}
    </Modal>
  )
}
