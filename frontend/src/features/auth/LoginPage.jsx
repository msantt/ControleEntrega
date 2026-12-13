import { useState } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { Button, Field } from '../../shared/ui'
import { useAuth } from './AuthContext'

export default function LoginPage() {
  const { user, login } = useAuth()
  const [form, setForm] = useState({ email: '', password: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  // Depois do login, abre a página inicial que a PESSOA escolheu (preferência salva na conta).
  if (user) return <Navigate to={user.preferencias?.pagina_inicial || '/'} replace />

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await login(form.email, form.password)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="login-wrap">
      <form className="login-card" onSubmit={submit}>
        <img src="/logo.png" alt="ControleEntrega" />
        <h2>Entrar</h2>
        <Field label="Email">
          <input type="email" autoFocus autoComplete="username" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required />
        </Field>
        <Field label="Senha">
          <input type="password" autoComplete="current-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required />
        </Field>
        {error && <div className="error-box">{error}</div>}
        <Button busy={busy} type="submit">Entrar</Button>
        <Link className="link-small" to="/esqueci-senha">Esqueci minha senha</Link>
      </form>
    </div>
  )
}
