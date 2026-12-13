// Tempo real: UMA conexão WebSocket para o app todo. Cada evento do servidor invalida
// os caches do React Query -> as telas se atualizam sozinhas, sem polling.
import { createContext, useContext, useEffect, useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { tokenStore, wsUrl } from '../api/client'

// Consultas que mudam quando um palete anda (só as que estão na tela recarregam).
const CHAVES_AO_VIVO = ['despacho', 'geo', 'paletes', 'palete', 'pedidos', 'pedido', 'resumo-nf', 'paletes-nf']
const JANELA_MS = 1000 // espera para juntar eventos numa recarga só
const JITTER_MS = 500 // + até meio segundo sorteado por tela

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
    let recarga = null

    // Junta os eventos numa recarga só. Antes, CADA bipada fazia TODAS as
    // telas abertas recarregarem tudo na hora: no teste de estresse, 60
    // bipadas viraram 2.400 requisições (20 telas × 3 consultas × 40
    // eventos) e o servidor engasgava no pico da expedição. Agora a
    // 1ª bipada agenda UMA recarga daqui a ~1 s; as que chegarem nesse
    // meio-tempo pegam carona. O sorteio (jitter) espalha as telas para
    // não baterem todas no mesmo milissegundo. O "flash" do palete
    // continua instantâneo — só os números esperam ~1 s.
    const agendarRecarga = () => {
      if (recarga) return
      recarga = setTimeout(() => {
        recarga = null
        for (const key of CHAVES_AO_VIVO) qc.invalidateQueries({ queryKey: [key] })
      }, JANELA_MS + Math.random() * JITTER_MS)
    }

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
        agendarRecarga()
        if (ev.codigo) {
          setFlash((s) => new Set(s).add(ev.codigo))
          setTimeout(() => setFlash((s) => { const n = new Set(s); n.delete(ev.codigo); return n }), 4000)
        }
      }
      ws.onclose = () => {
        setConnected(false)
        // Espera crescente (1 s, 2 s, 4 s... até 15 s) com sorteio: se o servidor
        // reiniciar, as telas não voltam todas no mesmo instante.
        if (alive.current) retry = setTimeout(open, Math.min(1000 * 2 ** attempt++, 15000) * (0.5 + Math.random()))
      }
    }
    open()
    return () => {
      alive.current = false
      clearTimeout(retry)
      clearTimeout(recarga)
      ws?.close()
    }
  }, [qc, enabled])

  return <LiveCtx.Provider value={{ connected, flash, last }}>{children}</LiveCtx.Provider>
}
