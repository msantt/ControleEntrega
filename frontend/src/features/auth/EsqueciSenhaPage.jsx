import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Button, Field } from '../../shared/ui'
import { authApi } from './api'

export default function EsqueciSenhaPage() {
  const [email, setEmail] = useState('')
  const [enviado, setEnviado] = useState(false)
  const [busy, setBusy] = useState(false)
  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    try { await authApi.esqueciSenha(email) } catch { /* resposta é sempre a mesma por segurança */ }
    setEnviado(true)
    setBusy(false)
  }
  return (
    <div className="login-wrap">
      <form className="login-card" onSubmit={submit}>
        <img src="/logo.png" alt="ControleEntrega" />
        <h2>Esqueci minha senha</h2>
        {enviado ? (
          <div className="ok-box">Se esse email estiver cadastrado, enviamos um link para criar uma nova senha. Ele vale por pouco tempo e só funciona uma vez.</div>
        ) : (
          <>
            <Field label="Seu email"><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus /></Field>
            <Button busy={busy} type="submit">Enviar link</Button>
          </>
        )}
        <Link className="link-small" to="/login">Voltar ao login</Link>
      </form>
    </div>
  )
}
