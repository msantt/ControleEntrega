// Tempo real: UMA conexão WebSocket para o app todo. Cada evento do servidor invalida
// os caches do React Query -> as telas se atualizam sozinhas, sem polling.
import { createContext, useContext, useEffect, useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { tokenStore, wsUrl } from '../api/client'

const LiveCtx = createContext({ connected: false, flash: new Set(), last: null })
export const useLive = () => useContext(LiveCtx)

export function LiveProvider({ children, enabled = true }) {
  const qc = useQueryClient()
  const [connected, setConnected] = useState(false)
  const [flash, setFlash] = useState(() => new Set())
  const [last, setLast] = useState(null)
  const alive = useRef(true)

  useEffect(() => {
    alive.current = true
    if (!enabled) return undefined
    let ws
    let retry
    let attempt = 0

    const open = () => {
      const token = tokenStore.get()
      if (!token) return
      ws = new WebSocket(wsUrl(`/despacho/ws?token=${encodeURIComponent(token)}`))
      ws.onopen = () => {
        attempt = 0
        setConnected(true)
        qc.invalidateQueries() // pode ter perdido eventos enquanto offline: recarrega tudo
      }
      ws.onmessage = (m) => {
        const ev = JSON.parse(m.data)
        setLast(ev)
        for (const key of ['despacho', 'geo', 'paletes', 'palete', 'pedidos', 'pedido', 'resumo-nf', 'paletes-nf'])
          qc.invalidateQueries({ queryKey: [key] })
        if (ev.codigo) {
          setFlash((s) => new Set(s).add(ev.codigo))
          setTimeout(() => setFlash((s) => { const n = new Set(s); n.delete(ev.codigo); return n }), 4000)
        }
      }
      ws.onclose = () => {
        setConnected(false)
        if (alive.current) retry = setTimeout(open, Math.min(1000 * 2 ** attempt++, 15000))
      }
    }
    open()
    return () => {
      alive.current = false
      clearTimeout(retry)
      ws?.close()
    }
  }, [qc, enabled])

  return <LiveCtx.Provider value={{ connected, flash, last }}>{children}</LiveCtx.Provider>
}
