import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fmtNum, fmtTime } from '../../shared/format'
import { Button, ErrorBox, PageHead, PaleteBadge } from '../../shared/ui'
import { useAuth } from '../auth/AuthContext'
import { useFeed } from '../despacho/useDespacho'
import { paletesApi } from '../paletes/api'

// A bipagem NÃO acontece aqui: só o app Android / coletor cadastrado registra leituras (o servidor recusa o resto).
// Esta tela é para acompanhar o que está sendo bipado e consultar um palete (somente leitura).
function Consulta() {
  const [code, setCode] = useState('')
  const [alvo, setAlvo] = useState(null)
  const q = useQuery({ queryKey: ['palete', alvo], queryFn: () => paletesApi.get(alvo), enabled: !!alvo, retry: false })
  const p = q.data
  return (
    <div className="card">
      <h4>Consultar palete</h4>
      <p className="muted">Só consulta. Para registrar uma leitura, use o app de bipagem no celular/coletor.</p>
      <form className="scan-input" onSubmit={(e) => { e.preventDefault(); setAlvo(code.trim().toUpperCase() || null) }}>
        <input value={code} onChange={(e) => setCode(e.target.value)} placeholder="Ex.: 45123-9981-001" autoComplete="off" spellCheck={false} />
        <Button type="submit">Consultar</Button>
      </form>
      {q.isError && <ErrorBox error={q.error} />}
      {p && (
        <div className="kv" style={{ marginTop: 12 }}>
          <div><span>Status</span><PaleteBadge status={p.status} /></div>
          <div><span>Quantidade</span><b>{fmtNum(p.quantidade)} un.</b></div>
          <div><span>Palete</span><b>{p.sequencia}/{p.total_paletes}</b></div>
          <div><span>Cliente</span><b>{p.cliente_nome}</b></div>
          <div><span>Pedido / NF</span><b>{p.pedido_numero} / {p.nf}</b></div>
          <div><span>Entregador</span><b>{p.entregador_nome ?? '—'}</b></div>
        </div>
      )}
    </div>
  )
}

function Ao_vivo() {
  const feed = useFeed()
  if (feed.isLoading) return <div className="card empty">Carregando…</div>
  if (feed.isError) return <ErrorBox error={feed.error} />
  return (
    <div className="card">
      <h4>Últimas leituras (ao vivo)</h4>
      {feed.data.length === 0 ? <div className="empty">Nenhuma leitura ainda.</div> : (
        <ul className="feed-list">
          {feed.data.map((e, i) => (
            <li key={i}>
              <code>{e.codigo}</code> <PaleteBadge status={e.para_status} />
              <span className="muted">{e.cliente_nome} • NF {e.nf}</span>
              <span className="muted">por {e.usuario ?? '—'}{e.dispositivo ? ` em ${e.dispositivo}` : ''} às {fmtTime(e.criado_em)}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export default function BipagemPage() {
  const { can } = useAuth()
  return (
    <>
      <PageHead title="Bipagem" subtitle="Acompanhe as leituras feitas pelos coletores e pelo app Android" />
      <div className="scan-grid">
        <Consulta />
        {can('despacho:ver') ? <Ao_vivo /> : <div className="card empty">Seu cargo não vê o acompanhamento ao vivo.</div>}
      </div>
    </>
  )
}
