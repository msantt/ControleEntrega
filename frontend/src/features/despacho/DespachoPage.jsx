// Mapa de despacho: uma coluna por etapa do fluxo; o palete "anda" de coluna sozinho quando é bipado.
import { Suspense, lazy, useMemo, useState } from 'react'
import { STATUS_PALETE, fmtNum, fmtTime } from '../../shared/format'
import { useLive } from '../../shared/hooks/useLive'
import { ErrorBox, Loading, PageHead } from '../../shared/ui'
import PaleteModal from '../paletes/PaleteModal'
import { useGeo, useMapa } from './useDespacho'

const MapaGeo = lazy(() => import('./MapaGeo')) // Leaflet só carrega quando abre a aba Mapa

function VistaMapa() {
  const { data, isLoading, error } = useGeo()
  if (isLoading) return <Loading />
  if (error) return <ErrorBox error={error} />
  return <Suspense fallback={<Loading />}><MapaGeo geo={data} /></Suspense>
}

export default function DespachoPage() {
  const { data, isLoading, error } = useMapa()
  const { connected, flash } = useLive()
  const [filtro, setFiltro] = useState('')
  const [aberto, setAberto] = useState(null)
  const [vista, setVista] = useState('quadro')

  const colunas = useMemo(() => {
    const f = filtro.trim().toLowerCase()
    if (!data) return []
    return data.colunas.map((c) => ({
      ...c,
      paletes: f ? c.paletes.filter((p) => [p.codigo, p.cliente_nome, p.pedido_numero, p.nf].join(' ').toLowerCase().includes(f)) : c.paletes,
    }))
  }, [data, filtro])

  return (
    <>
      <PageHead title="Mapa de despacho" subtitle="Cada palete aparece na etapa em que está agora">
        <span className={`live ${connected ? 'live-on' : 'live-off'}`}><i /> {connected ? 'Ao vivo' : 'Reconectando…'}</span>
        <div className="seg" role="tablist" aria-label="Vista">
          <button role="tab" aria-selected={vista === 'quadro'} className={vista === 'quadro' ? 'on' : ''} onClick={() => setVista('quadro')}>Quadro</button>
          <button role="tab" aria-selected={vista === 'mapa'} className={vista === 'mapa' ? 'on' : ''} onClick={() => setVista('mapa')}>Mapa</button>
        </div>
        {vista === 'quadro' && <input className="search" placeholder="Filtrar por cliente, pedido, NF, código…" value={filtro} onChange={(e) => setFiltro(e.target.value)} />}
      </PageHead>

      {vista === 'mapa' ? <VistaMapa /> : isLoading ? <Loading /> : error ? <ErrorBox error={error} /> : (
        <div className="board">
          {colunas.map((c) => (
            <section key={c.status} className={`col col-${STATUS_PALETE[c.status].tone}`}>
              <header>
                <b>{STATUS_PALETE[c.status].label}</b>
                <span>{c.total} palete(s) • {fmtNum(c.quantidade)} un.</span>
              </header>
              <div className="col-body">
                {c.paletes.length === 0 && <div className="col-empty">—</div>}
                {c.paletes.map((p) => (
                  <button key={p.codigo} className={`pcard ${flash.has(p.codigo) ? 'pcard-flash' : ''}`} onClick={() => setAberto(p.codigo)}>
                    <code>{p.codigo}</code>
                    <strong>{p.cliente_nome}</strong>
                    <span>{fmtNum(p.quantidade)} un. • Ped {p.pedido_numero} • NF {p.nf}</span>
                    {p.entregador_nome && <span>🚚 {p.entregador_nome}</span>}
                    {(c.status === 'RECUSADO' || c.status === 'DEVOLVIDO') && p.motivo && <em>“{p.motivo}”</em>}
                    <small>{fmtTime(p.updated_at)}</small>
                  </button>
                ))}
                {c.total > c.paletes.length && !filtro && <div className="col-empty">+{c.total - c.paletes.length} mais antigos</div>}
              </div>
            </section>
          ))}
        </div>
      )}
      {aberto && <PaleteModal codigo={aberto} onClose={() => setAberto(null)} />}
    </>
  )
}
