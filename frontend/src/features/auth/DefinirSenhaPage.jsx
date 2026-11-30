// Página aberta pelo LINK do email (convite ou redefinição). Pública: quem tem o link ainda não tem sessão.
import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Button, Field, Loading } from '../../shared/ui'
import { useToast } from '../../shared/ui/Toast'
import { authApi } from './api'
import { useAuth } from './AuthContext'

export default function DefinirSenhaPage() {
  const [params] = useSearchParams()
  const token = params.get('token') || ''
  const nav = useNavigate()
  const toast = useToast()
  const { logout } = useAuth()
  const [info, setInfo] = useState(null)
  const [erro, setErro] = useState('')
  const [senha, setSenha] = useState('')
  const [confirma, setConfirma] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!token) return setErro('Link incompleto. Abra o link do email por inteiro.')
    authApi.validarToken(token).then(setInfo).catch((e) => setErro(e.message))
  }, [token])

  const submit = async (e) => {
    e.preventDefault()
    if (senha !== confirma) return toast.error('As senhas não conferem')
    setBusy(true)
    try {
      await authApi.definirSenha(token, senha)
      logout() // se já havia outra pessoa logada neste navegador, sai antes de entrar com a nova conta
      toast.ok('Senha definida! Entre com seu email e a nova senha.')
      nav('/login', { replace: true })
    } catch (err) {
      toast.error(err)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="login-wrap">
      <form className="login-card" onSubmit={submit}>
        <img src="/logo.png" alt="ControleEntrega" />
        {erro ? (
          <>
            <h2>Link indisponível</h2>
            <div className="error-box">{erro}</div>
            <Link className="link-small" to="/esqueci-senha">Esqueci minha senha</Link>
            <Link className="link-small" to="/login">Voltar ao login</Link>
          </>
        ) : !info ? <Loading /> : (
          <>
            <h2>{info.tipo === 'convite' ? `Bem-vindo(a), ${info.nome.split(' ')[0]}!` : 'Nova senha'}</h2>
            <p className="muted">Conta: <b>{info.email}</b>. {info.tipo === 'convite' ? 'Criar a senha confirma o seu email.' : ''}</p>
            <Field label="Nova senha" hint="Mínimo 8 caracteres, com letras e números.">
              <input type="password" autoComplete="new-password" value={senha} onChange={(e) => setSenha(e.target.value)} minLength={8} required autoFocus />
            </Field>
            <Field label="Repita a senha">
              <input type="password" autoComplete="new-password" value={confirma} onChange={(e) => setConfirma(e.target.value)} required />
            </Field>
            <Button busy={busy} type="submit">Salvar senha</Button>
          </>
        )}
      </form>
    </div>
  )
}
