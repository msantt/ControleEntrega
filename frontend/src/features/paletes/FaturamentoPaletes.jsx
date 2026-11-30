// Um bloco por NF: quanto foi faturado, quanto já virou palete, qual é o "palete atual" e a lista de paletes.
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { fmtNum, STATUS_PALETE } from '../../shared/format'
import { Button, ErrorBox, Loading, PaleteBadge } from '../../shared/ui'
import { useToast } from '../../shared/ui/Toast'
import { useAuth } from '../auth/AuthContext'
import { paletesApi } from './api'
import PaleteModal from './PaleteModal'

export default function FaturamentoPaletes({ fat }) {
  const { can } = useAuth()
  const toast = useToast()
  const qc = useQueryClient()
  const [qpp, setQpp] = useState('')
  const [open, setOpen] = useState(null)

  const resumo = useQuery({ queryKey: ['resumo-nf', fat.numero_nf], queryFn: () => paletesApi.resumo(fat.numero_nf) })
  const paletes = useQuery({ queryKey: ['paletes-nf', fat.numero_nf], queryFn: () => paletesApi.daNf(fat.numero_nf) })

  const gerar = useMutation({
    mutationFn: () => paletesApi.gerar(fat.numero_nf, Number(qpp)),
    onSuccess: (r) => {
      toast.ok(`${r.length} palete(s) no total para a NF ${fat.numero_nf}`)
      setQpp('')
      qc.invalidateQueries({ queryKey: ['resumo-nf'] }); qc.invalidateQueries({ queryKey: ['paletes-nf'] }); qc.invalidateQueries({ queryKey: ['pedido'] })
    },
    onError: (e) => toast.error(e),
  })

  const r = resumo.data
  const pct = r ? Math.min(100, Math.round((r.entregue / Math.max(r.faturado, 1)) * 100)) : 0

  return (
    <div className="card nf-card">
      <div className="nf-head">
        <div>
          <h3>NF {fat.numero_nf}</h3>
          <small>{fmtNum(fat.quantidade)} un. faturadas</small>
        </div>
        {paletes.data?.length > 0 && <Link to={`/etiquetas/${fat.numero_nf}`}><Button variant="ghost">🏷 Etiquetas</Button></Link>}
      </div>

      {resumo.isLoading ? <Loading /> : resumo.error ? <ErrorBox error={resumo.error} /> : (
        <>
          <div className="stats">
            <div><span>Faturado</span><b>{fmtNum(r.faturado)}</b></div>
            <div><span>Paletizado</span><b>{fmtNum(r.paletizado)}</b></div>
            <div><span>A paletizar</span><b>{fmtNum(r.a_paletizar)}</b></div>
            <div><span>Entregue</span><b>{fmtNum(r.entregue)}</b></div>
            <div className="stat-atual">
              <span>Palete atual</span>
              {r.palete_atual ? (
                <b>{r.palete_atual.posicao} • {fmtNum(r.palete_atual.quantidade)} un. <PaleteBadge status={r.palete_atual.status} /></b>
              ) : <b>—</b>}
            </div>
          </div>
          <div className="progress" title={`${pct}% entregue`}><div style={{ width: `${pct}%` }} /></div>

          {can('paletes:gerar') && r.a_paletizar > 0 && (
            <form className="inline-form" onSubmit={(e) => { e.preventDefault(); gerar.mutate() }}>
              <input type="number" min="1" placeholder={`Un. por palete (restam ${fmtNum(r.a_paletizar)})`} value={qpp} onChange={(e) => setQpp(e.target.value)} required />
              <Button busy={gerar.isPending} type="submit">Gerar paletes</Button>
            </form>
          )}
        </>
      )}

      {paletes.data?.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Código</th><th>Palete</th><th>Qtd</th><th>Status</th><th>Entregador</th></tr></thead>
            <tbody>
              {paletes.data.map((p) => (
                <tr key={p.codigo} className="clickable" onClick={() => setOpen(p.codigo)}>
                  <td><code>{p.codigo}</code></td>
                  <td>{p.sequencia}/{p.total_paletes}</td>
                  <td>{fmtNum(p.quantidade)}</td>
                  <td><PaleteBadge status={p.status} /></td>
                  <td>{p.entregador_nome ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {open && <PaleteModal codigo={open} onClose={() => setOpen(null)} />}
    </div>
  )
}
