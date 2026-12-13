import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { STATUS_PALETE, STATUS_PEDIDO, fmtDateTime, fmtDay, fmtNum } from '../../shared/format'
import { Badge, Empty, ErrorBox, Loading, PageHead } from '../../shared/ui'
import { useAuth } from '../auth/AuthContext'
import { useFeed, useResumo } from '../despacho/useDespacho'

const sum = (o, keys) => keys.reduce((s, k) => s + (o?.[k] ?? 0), 0)

export default function DashboardPage() {
  const { prefs } = useAuth()
  const [dias, setDias] = useState(prefs.dashboard_dias) // período padrão = preferência do usuário
  const { data, isLoading, error } = useResumo(dias)
  const feed = useFeed()
  if (isLoading) return <Loading />
  if (error) return <ErrorBox error={error} />
  const p = data.paletes_por_status
  const cards = [
    { label: 'Total de paletes', value: data.total_paletes, icon: '📦' },
    { label: 'Na fábrica', value: sum(p, ['AGUARDANDO', 'SEPARADO']), icon: '🏭' },
    { label: 'Carregado / em trânsito', value: sum(p, ['CARREGADO', 'EM_TRANSITO']), icon: '🚚' },
    { label: 'Entregues', value: sum(p, ['ENTREGUE']), icon: '✅' },
    { label: 'Recusados / devolvidos', value: sum(p, ['RECUSADO', 'DEVOLVIDO']), icon: '⚠️', alert: sum(p, ['RECUSADO', 'DEVOLVIDO']) > 0 },
  ]

  return (
    <>
      <PageHead title="Visão geral" subtitle="Situação da expedição em tempo real" />
      <div className="cards">
        {cards.map((c) => (
          <div key={c.label} className={`card stat-card ${c.alert ? 'stat-alert' : ''}`}>
            <div className="stat-icon">{c.icon}</div>
            <span>{c.label}</span>
            <b>{fmtNum(c.value)}</b>
          </div>
        ))}
      </div>

      <div className="dash-grid">
        <div className="card">
          <div className="card-head">
            <h4>Entregas x recusas por dia</h4>
            <div className="seg">
              {[7, 30].map((d) => <button key={d} className={d === dias ? 'on' : ''} onClick={() => setDias(d)}>{d} dias</button>)}
            </div>
          </div>
          <div className="chart">
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={data.serie.map((s) => ({ ...s, dia: fmtDay(s.dia) }))}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="dia" />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Legend />
                <Bar dataKey="entregues" name="Entregues" fill="#10b981" radius={[4, 4, 0, 0]} />
                <Bar dataKey="recusados" name="Recusados" fill="#ef4444" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <h4>Pedidos por status</h4>
          {Object.keys(data.pedidos_por_status).length === 0 ? <Empty>Sem pedidos.</Empty> : (
            <ul className="plain">
              {Object.entries(data.pedidos_por_status).map(([k, n]) => (
                <li key={k}><Badge tone={STATUS_PEDIDO[k]?.tone}>{STATUS_PEDIDO[k]?.label ?? k}</Badge><b>{n}</b></li>
              ))}
            </ul>
          )}
          <h4>Últimas movimentações</h4>
          {!feed.data?.length ? <Empty>Sem movimentações.</Empty> : (
            <ul className="feed">
              {feed.data.map((e, i) => (
                <li key={i}>
                  <code>{e.codigo}</code>
                  <span>{STATUS_PALETE[e.para_status]?.label ?? e.para_status} • {e.cliente_nome}</span>
                  <small>{fmtDateTime(e.criado_em)}{e.usuario ? ` • ${e.usuario}` : ''}</small>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </>
  )
}
