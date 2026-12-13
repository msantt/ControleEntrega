import { Suspense, lazy } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from '../features/auth/AuthContext'
import DefinirSenhaPage from '../features/auth/DefinirSenhaPage'
import EsqueciSenhaPage from '../features/auth/EsqueciSenhaPage'
import LoginPage from '../features/auth/LoginPage'
import ClientesPage from '../features/cadastros/ClientesPage'
import EntregadoresPage from '../features/cadastros/EntregadoresPage'
import MateriaisPage from '../features/cadastros/MateriaisPage'
import BipagemPage from '../features/bipagem/BipagemPage'
import DespachoPage from '../features/despacho/DespachoPage'
import LabelsPage from '../features/paletes/LabelsPage'
import PedidoDetailPage from '../features/pedidos/PedidoDetailPage'
import PedidosPage from '../features/pedidos/PedidosPage'
import { Loading } from '../shared/ui'
import Layout from './Layout'
import { PAINEIS, primeiraRota } from './paineis'

// telas com libs pesadas (gráfico) só carregam quando abertas
const DashboardPage = lazy(() => import('../features/dashboard/DashboardPage'))
const ConfiguracoesPage = lazy(() => import('../features/acesso/ConfiguracoesPage'))
const RelatoriosPage = lazy(() => import('../features/relatorios/RelatoriosPage'))
const PerfilPage = lazy(() => import('../features/perfil/PerfilPage'))

// Esconde a tela se faltar permissão (o backend é quem realmente barra; isto é só conforto de uso)
function Protected({ perms, children }) {
  const { can } = useAuth()
  if (!can(...perms)) return <Navigate to="/" replace />
  return children
}

function Home() {
  const { can } = useAuth()
  if (can('despacho:ver')) return <DashboardPage />
  const destino = PAINEIS.map((p) => primeiraRota(p, can)).find(Boolean)
  if (destino) return <Navigate to={destino} replace />
  return <div className="card empty">Seu usuário ainda não tem permissões. Fale com o administrador.</div>
}

export default function App() {
  const { user, loading } = useAuth()
  if (loading) return <Loading />

  return (
    <Suspense fallback={<Loading />}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/definir-senha" element={<DefinirSenhaPage />} />
        <Route path="/esqueci-senha" element={<EsqueciSenhaPage />} />
        {!user ? (
          <Route path="*" element={<Navigate to="/login" replace />} />
        ) : (
          <Route element={<Layout />}>
            <Route index element={<Home />} />
            <Route path="despacho" element={<Protected perms={['despacho:ver']}><DespachoPage /></Protected>} />
            <Route path="bipagem" element={<Protected perms={['paletes:ver']}><BipagemPage /></Protected>} />
            <Route path="pedidos" element={<Protected perms={['pedidos:ver']}><PedidosPage /></Protected>} />
            <Route path="pedidos/:numero" element={<Protected perms={['pedidos:ver']}><PedidoDetailPage /></Protected>} />
            <Route path="etiquetas/:nf" element={<Protected perms={['paletes:ver']}><LabelsPage /></Protected>} />
            <Route path="cadastros" element={<Navigate to="/cadastros/clientes" replace />} />
            <Route path="cadastros/clientes" element={<Protected perms={['clientes:ver']}><ClientesPage /></Protected>} />
            <Route path="cadastros/entregadores" element={<Protected perms={['entregadores:ver']}><EntregadoresPage /></Protected>} />
            <Route path="cadastros/materiais" element={<Protected perms={['materiais:ver']}><MateriaisPage /></Protected>} />
            <Route path="relatorios" element={<Protected perms={['pedidos:ver', 'despacho:ver', 'paletes:ver', 'relatorios:equipe']}><RelatoriosPage /></Protected>} />
            <Route path="perfil" element={<PerfilPage />} />
            <Route path="admin" element={<Protected perms={['usuarios:gerenciar', 'cargos:gerenciar', 'dispositivos:gerenciar']}><ConfiguracoesPage /></Protected>} />
            <Route path="configuracoes" element={<Navigate to="/admin" replace />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        )}
      </Routes>
    </Suspense>
  )
}
