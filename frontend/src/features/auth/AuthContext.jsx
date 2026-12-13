// PRESENTER da autenticação: guarda token/usuário/preferências e expõe
// login/logout/can/salvarPreferencias para as telas.
import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { aplicarPreferencias } from '../../app/tema'
import { tokenStore } from '../../shared/api/client'
import { authApi } from './api'

const AuthCtx = createContext(null)
export const useAuth = () => useContext(AuthCtx)

// Padrões iguais aos do backend (schemas.Preferencias): a tela já nasce certa
// mesmo antes de o /auth/me responder.
export const PREFS_PADRAO = {
  tema: 'sistema', pagina_inicial: null, itens_por_pagina: 20, densidade: 'confortavel', dashboard_dias: 7, som_alertas: true,
}

export function AuthProvider({ children }) {
  const qc = useQueryClient()
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(!!tokenStore.get())

  // Sai "localmente": limpa token, usuário e TODO o cache de dados — o
  // próximo a usar este PC não pode ver nada (nem do cache) do anterior.
  const limpar = useCallback(() => {
    tokenStore.clear()
    setUser(null)
    qc.clear()
    aplicarPreferencias(PREFS_PADRAO)
  }, [qc])

  // Logout de verdade: avisa o servidor para revogar a sessão DESTE PC
  // (o token para de valer na hora, mesmo que alguém tenha copiado).
  const logout = useCallback(async () => {
    try { await authApi.logout() } catch { /* sem rede: o token some daqui de qualquer jeito */ }
    limpar()
  }, [limpar])

  const carregar = useCallback(async () => {
    const me = await authApi.me()
    aplicarPreferencias(me.preferencias)
    setUser(me)
    return me
  }, [])

  useEffect(() => {
    if (!tokenStore.get()) return
    carregar().catch(limpar).finally(() => setLoading(false))
  }, [carregar, limpar])

  useEffect(() => {
    window.addEventListener('auth:expired', limpar)
    return () => window.removeEventListener('auth:expired', limpar)
  }, [limpar])

  const login = async (email, password) => {
    const { access_token } = await authApi.login(email, password)
    tokenStore.set(access_token)
    return carregar()
  }

  // Atualização OTIMISTA: aplica na tela na hora e salva no servidor; se o
  // servidor recusar, volta ao que era e repassa o erro para quem chamou.
  const salvarPreferencias = async (patch) => {
    const antes = user.preferencias
    const novo = { ...antes, ...patch }
    setUser((u) => ({ ...u, preferencias: novo }))
    aplicarPreferencias(novo)
    try {
      const salvo = await authApi.salvarPreferencias(patch)
      setUser((u) => ({ ...u, preferencias: salvo }))
      return salvo
    } catch (e) {
      setUser((u) => ({ ...u, preferencias: antes }))
      aplicarPreferencias(antes)
      throw e
    }
  }

  // true se o usuário tem QUALQUER uma das permissões (o backend já filtra pelo nível do cargo)
  const can = (...perms) => !!user && perms.some((p) => user.permissoes.includes(p))
  const prefs = user?.preferencias ?? PREFS_PADRAO

  return (
    <AuthCtx.Provider value={{ user, loading, login, logout, can, prefs, salvarPreferencias, recarregar: carregar }}>
      {children}
    </AuthCtx.Provider>
  )
}

// Itens por página escolhidos pelo usuário (usado por todas as listagens).
export const usePageSize = () => useAuth()?.prefs?.itens_por_pagina ?? PREFS_PADRAO.itens_por_pagina
