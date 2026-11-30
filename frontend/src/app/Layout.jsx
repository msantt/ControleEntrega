import { useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import AlterarSenhaModal from '../features/auth/AlterarSenhaModal'
import { useAuth } from '../features/auth/AuthContext'
import { LiveProvider } from '../shared/hooks/useLive'
import { PAINEIS, painelDaRota, painelVisivel, primeiraRota } from './paineis'

export default function Layout() {
  const { user, logout, can } = useAuth()
  const { pathname } = useLocation()
  const [senha, setSenha] = useState(false)
  const papel = user.is_admin ? 'Administrador' : user.cargo ? `${user.cargo.nome} • ${user.cargo.setor}` : 'Sem cargo'
  const visiveis = PAINEIS.filter((p) => painelVisivel(p, can))
  const atual = PAINEIS.find((p) => p.id === painelDaRota(pathname)) ?? PAINEIS[0]
  return (
    <LiveProvider enabled={can('despacho:ver')}>
      <header className="topbar">
        <div className="topbar-in">
          <img src="/logo.png" alt="ControleEntrega" />
          {visiveis.length > 1 && (
            <div className="painel-switch" role="tablist" aria-label="Painéis">
              {visiveis.map((p) => (
                <NavLink key={p.id} to={primeiraRota(p, can)} role="tab" aria-selected={p.id === atual.id}
                  className={p.id === atual.id ? 'on' : ''}>{p.label}</NavLink>
              ))}
            </div>
          )}
          <div className="user">
            <span>{user.nome} <small>{papel}</small></span>
            <button className="btn btn-ghost" onClick={() => setSenha(true)} title="Alterar minha senha">🔑</button>
            <button className="btn btn-ghost" onClick={logout}>Sair</button>
          </div>
        </div>
        {atual.itens.filter((n) => can(...n.perms)).length > 1 && (
          <nav className="subnav">
            {atual.itens.filter((n) => can(...n.perms)).map((n) => (
              <NavLink key={n.to} to={n.to} end={n.end} className={({ isActive }) => (isActive ? 'active' : '')}>{n.label}</NavLink>
            ))}
          </nav>
        )}
      </header>
      <main className="container"><Outlet /></main>
      {senha && <AlterarSenhaModal onClose={() => setSenha(false)} />}
    </LiveProvider>
  )
}
