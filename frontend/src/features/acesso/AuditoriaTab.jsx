import { AUDIT_ACOES, fmtDateTime } from '../../shared/format'
import { Empty, ErrorBox, Loading } from '../../shared/ui'
import { useAuditoria } from './useAcesso'

export default function AuditoriaTab() {
  const { data, isLoading, error } = useAuditoria()
  if (isLoading) return <Loading />
  if (error) return <ErrorBox error={error} />
  return (
    <div className="card">
      <p className="muted">Quem mudou o quê no controle de acesso (últimos 60 registros). Não pode ser editado.</p>
      {data.length === 0 ? <Empty>Sem registros.</Empty> : (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Quando</th><th>Quem</th><th>O quê</th><th>Alvo</th><th>Detalhe</th></tr></thead>
            <tbody>
              {data.map((a) => (
                <tr key={a.id}>
                  <td>{fmtDateTime(a.criado_em)}</td><td>{a.ator ?? '—'}</td><td>{AUDIT_ACOES[a.acao] ?? a.acao}</td><td>{a.alvo}</td>
                  <td className="muted" style={{ maxWidth: 360, wordBreak: 'break-word' }}>{a.detalhe ?? ''}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
