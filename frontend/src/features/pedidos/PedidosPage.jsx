import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { STATUS_PEDIDO, fmtDateTime, fmtNum } from '../../shared/format'
import { Button, Empty, ErrorBox, Loading, PageHead, Pagination, PedidoBadge } from '../../shared/ui'
import { useAuth } from '../auth/AuthContext'
import NovoPedidoModal from './NovoPedidoModal'
import { PEDIDOS_PAGE, usePedidosList } from './usePedidos'

export default function PedidosPage() {
  const nav = useNavigate()
  const { can } = useAuth()
  const { list, page, setPage, q, setQ, status, setStatus } = usePedidosList()
  const [novo, setNovo] = useState(false)

  return (
    <>
      <PageHead title="Pedidos" subtitle="Do pedido ao faturamento e aos paletes">
        <input className="search" placeholder="Nº do pedido ou cliente…" value={q} onChange={(e) => setQ(e.target.value)} />
        <select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">Todos os status</option>
          {Object.entries(STATUS_PEDIDO).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
        </select>
        {can('pedidos:criar') && <Button onClick={() => setNovo(true)}>+ Novo pedido</Button>}
      </PageHead>

      {list.isLoading ? <Loading /> : list.isError ? <ErrorBox error={list.error} /> : (
        <div className="card">
          {list.data.items.length === 0 ? <Empty /> : (
            <div className="table-wrap">
              <table>
                <thead><tr><th>Pedido</th><th>Cliente</th><th>Qtd total</th><th>Status</th><th>Criado em</th></tr></thead>
                <tbody>
                  {list.data.items.map((p) => (
                    <tr key={p.numero} className="clickable" onClick={() => nav(`/pedidos/${p.numero}`)}>
                      <td><code>{p.numero}</code></td>
                      <td>{p.cliente.nome}</td>
                      <td>{fmtNum(p.quantidade_total)}</td>
                      <td><PedidoBadge status={p.status} /></td>
                      <td>{fmtDateTime(p.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <Pagination page={page} total={list.data.total} limit={PEDIDOS_PAGE} onPage={setPage} />
        </div>
      )}
      {novo && <NovoPedidoModal onClose={() => setNovo(false)} onCreated={(p) => nav(`/pedidos/${p.numero}`)} />}
    </>
  )
}
