import { useState } from 'react'
import { PageHead } from '../../shared/ui'
import { useAuth } from '../auth/AuthContext'
import AuditoriaTab from './AuditoriaTab'
import CargosTab from './CargosTab'
import SetoresTab from './SetoresTab'
import DispositivosTab from '../dispositivos/DispositivosTab'
import UsuariosTab from './UsuariosTab'

export default function ConfiguracoesPage() {
  const { can } = useAuth()
  const abas = [
    can('usuarios:gerenciar') && { id: 'usuarios', label: 'Usuários', View: UsuariosTab },
    can('cargos:gerenciar') && { id: 'cargos', label: 'Cargos', View: CargosTab },
    can('cargos:gerenciar') && { id: 'setores', label: 'Setores', View: SetoresTab },
    can('dispositivos:gerenciar') && { id: 'dispositivos', label: 'Dispositivos de bipagem', View: DispositivosTab },
    (can('usuarios:gerenciar') || can('cargos:gerenciar')) && { id: 'auditoria', label: 'Auditoria', View: AuditoriaTab },
  ].filter(Boolean)
  const [aba, setAba] = useState(abas[0].id)
  const { View } = abas.find((a) => a.id === aba) ?? abas[0]

  return (
    <>
      <PageHead title="Administração" subtitle="Quem entra no sistema, o que cada pessoa pode fazer e quais aparelhos podem bipar" />
      <div className="tabs">
        {abas.map((a) => <button key={a.id} className={a.id === aba ? 'on' : ''} onClick={() => setAba(a.id)}>{a.label}</button>)}
      </div>
      <View />
    </>
  )
}
