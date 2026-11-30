import { createContext, useCallback, useContext, useState } from 'react'

const ToastCtx = createContext(null)
export const useToast = () => useContext(ToastCtx)

export function ToastProvider({ children }) {
  const [items, setItems] = useState([])
  const push = useCallback((message, tone = 'info') => {
    const id = crypto.randomUUID()
    setItems((l) => [...l, { id, message, tone }])
    setTimeout(() => setItems((l) => l.filter((i) => i.id !== id)), 4500)
  }, [])
  const toast = {
    ok: (m) => push(m, 'ok'),
    error: (m) => push(m?.message || String(m), 'error'),
    info: (m) => push(m, 'info'),
  }
  return (
    <ToastCtx.Provider value={toast}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {items.map((t) => (
          <div key={t.id} className={`toast toast-${t.tone}`}>{t.message}</div>
        ))}
      </div>
    </ToastCtx.Provider>
  )
}
