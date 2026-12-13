// Casca das telas logadas: topo (painéis + menu do usuário), subnavegação e
// o conteúdo da rota. Também liga o tempo real (WebSocket) e o alerta sonoro.
import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../features/auth/AuthContext'
import { LiveProvider, useLive } from '../shared/hooks/useLive'
import { useToast } from '../shared/ui/Toast'
import { PAINEIS, painelDaRota, painelVisivel, primeiraRota } from './paineis'

const iniciais = (nome) => nome.split(' ').filter(Boolean).slice(0, 2).map((p) => p[0]).join('').toUpperCase()

// Bipe curto gerado na hora (Web Audio): sem arquivo de som para baixar.
function bipe() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)()
    const osc = ctx.createOscillator()
    const gain = ctx.createGain()
    osc.frequency.value = 880
    gain.gain.setValueAtTime(0.15, ctx.currentTime)
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.4)
    osc.connect(gain).connect(ctx.destination)
    osc.start()
    osc.stop(ctx.currentTime + 0.4)
  } catch { /* navegador sem áudio: só o aviso visual basta */ }
}

// Avisa (toast + som, se a pessoa quiser) quando chega uma RECUSA ao vivo.
function AlertaRecusa() {
  const { last } = useLive()
  const { prefs } = useAuth()
  const toast = useToast()
  const visto = useRef(null)
  useEffect(() => {
    if (!last || last === visto.current || last.para !== 'RECUSADO') return
    visto.current = last
    toast.error(`Recusa: palete ${last.codigo} (${last.cliente})${last.motivo ? ` — ${last.motivo}` : ''}`)
    if (prefs.som_alertas) bipe()
  }, [last, prefs.som_alertas, toast])
  return null
}

function MenuUsuario() {
  const { user, logout } = useAuth()
  const [aberto, setAberto] = useState(false)
  const ref = useRef(null)
  const papel = user.is_admin ? 'Administrador' : user.cargo ? `${user.cargo.nome} • ${user.cargo.setor}` : 'Sem cargo'
  useEffect(() => {
    const fechar = (e) => ref.current && !ref.current.contains(e.target) && setAberto(false)
    document.addEventListener('mousedown', fechar)
    return () => document.removeEventListener('mousedown', fechar)
  }, [])
  return (
    <div className="user" ref={ref}>
      <button className="user-btn" onClick={() => setAberto((v) => !v)} aria-haspopup="menu" aria-expanded={aberto}>
        <span className="avatar" aria-hidden>{iniciais(user.nome)}</span>
        <span className="user-nome">{user.nome}<small>{papel}</small></span>
      </button>
      {aberto && (
        <div className="menu" role="menu">
          <div className="menu-head"><b>{user.nome}</b><small>{user.email}</small></div>
          <Link role="menuitem" to="/perfil" onClick={() => setAberto(false)}>👤 Meu perfil</Link>
          <Link role="menuitem" to="/perfil" state={{ aba: 'sessoes' }} onClick={() => setAberto(false)}>💻 Sessões e dispositivos</Link>
          <button role="menuitem" onClick={logout}>↪ Sair deste computador</button>
        </div>
      )}
    </div>
  )
}

export default function Layout() {
  const { can } = useAuth()
  const { pathname } = useLocation()
  const visiveis = PAINEIS.filter((p) => painelVisivel(p, can))
  const atual = PAINEIS.find((p) => p.id === painelDaRota(pathname)) ?? PAINEIS[0]
  const itens = atual.itens.filter((n) => can(...n.perms))
  return (
    <LiveProvider enabled={can('despacho:ver')}>
      <a className="skip" href="#conteudo">Pular para o conteúdo</a>
      <header className="topbar">
        <div className="topbar-in">
          <Link to="/" aria-label="Início"><img src="/logo.png" alt="ControleEntrega" /></Link>
          {visiveis.length > 1 && (
            <div className="painel-switch" role="tablist" aria-label="Painéis">
              {visiveis.map((p) => (
                <NavLink key={p.id} to={primeiraRota(p, can)} role="tab" aria-selected={p.id === atual.id}
                  className={p.id === atual.id ? 'on' : ''}>{p.label}</NavLink>
              ))}
            </div>
          )}
          <MenuUsuario />
        </div>
        {itens.length > 1 && (
          <nav className="subnav" aria-label="Seções">
            {itens.map((n) => (
              <NavLink key={n.to} to={n.to} end={n.end} className={({ isActive }) => (isActive ? 'active' : '')}>{n.label}</NavLink>
            ))}
          </nav>
        )}
      </header>
      <main className="container" id="conteudo"><Outlet /></main>
      <AlertaRecusa />
    </LiveProvider>
  )
}
