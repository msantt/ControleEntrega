// PRESENTER da autenticação: guarda token/usuário e expõe login/logout para as telas.
import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { tokenStore } from '../../shared/api/client'
import { authApi } from './api'

const AuthCtx = createContext(null)
export const useAuth = () => useContext(AuthCtx)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(!!tokenStore.get())

  const logout = useCallback(() => {
    tokenStore.clear()
    setUser(null)
  }, [])

  useEffect(() => {
    if (!tokenStore.get()) return
    authApi.me().then(setUser).catch(logout).finally(() => setLoading(false))
  }, [logout])

  useEffect(() => {
    window.addEventListener('auth:expired', logout)
    return () => window.removeEventListener('auth:expired', logout)
  }, [logout])

  const login = async (email, password) => {
    const { access_token } = await authApi.login(email, password)
    tokenStore.set(access_token)
    setUser(await authApi.me())
  }

  // true se o usuário tem QUALQUER uma das permissões (o backend já filtra pelo nível do cargo)
  const can = (...perms) => !!user && perms.some((p) => user.permissoes.includes(p))

  return <AuthCtx.Provider value={{ user, loading, login, logout, can }}>{children}</AuthCtx.Provider>
}
