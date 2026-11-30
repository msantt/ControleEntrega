import { useEffect } from 'react'
import { STATUS_PALETE, STATUS_PEDIDO } from '../format'

export function Badge({ tone = 'gray', children }) {
  return <span className={`badge badge-${tone}`}>{children}</span>
}
export const PaleteBadge = ({ status }) => <Badge tone={STATUS_PALETE[status]?.tone}>{STATUS_PALETE[status]?.label ?? status}</Badge>
export const PedidoBadge = ({ status }) => <Badge tone={STATUS_PEDIDO[status]?.tone}>{STATUS_PEDIDO[status]?.label ?? status}</Badge>

export function Button({ variant = 'primary', busy, children, ...p }) {
  return (
    <button className={`btn btn-${variant}`} disabled={busy || p.disabled} {...p}>
      {busy ? 'Aguarde…' : children}
    </button>
  )
}

export function Modal({ title, onClose, children, wide }) {
  useEffect(() => {
    const h = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [onClose])
  return (
    <div className="overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={`modal ${wide ? 'modal-wide' : ''}`} role="dialog" aria-modal="true" aria-label={title}>
        <div className="modal-head">
          <h3>{title}</h3>
          <button className="icon-btn" onClick={onClose} aria-label="Fechar">✕</button>
        </div>
        {children}
      </div>
    </div>
  )
}

export function Field({ label, children, hint }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
      {hint && <small>{hint}</small>}
    </label>
  )
}

export function Pagination({ page, total, limit, onPage }) {
  const pages = Math.max(1, Math.ceil(total / limit))
  return (
    <div className="pagination">
      <span>{total} registro(s)</span>
      <div>
        <Button variant="ghost" disabled={page <= 0} onClick={() => onPage(page - 1)}>‹ Anterior</Button>
        <span className="page-n">{page + 1} / {pages}</span>
        <Button variant="ghost" disabled={page + 1 >= pages} onClick={() => onPage(page + 1)}>Próxima ›</Button>
      </div>
    </div>
  )
}

export const Empty = ({ children = 'Nada por aqui ainda.' }) => <div className="empty">{children}</div>
export const Loading = () => <div className="empty">Carregando…</div>
export const ErrorBox = ({ error }) => <div className="error-box">{error?.message || 'Erro inesperado'}</div>
export const PageHead = ({ title, subtitle, children }) => (
  <div className="page-head">
    <div>
      <h2>{title}</h2>
      {subtitle && <p>{subtitle}</p>}
    </div>
    <div className="page-actions">{children}</div>
  </div>
)
