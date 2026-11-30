import { maskCpf, maskTelefone } from '../../shared/format'
import { Badge } from '../../shared/ui'
import { entregadoresApi } from './api'
import CrudPage from './CrudPage'

const columns = [
  { key: 'codigo', label: 'Código', render: (r) => <code>{r.codigo}</code> },
  { key: 'nome', label: 'Nome' },
  { key: 'cpf', label: 'CPF', render: (r) => maskCpf(r.cpf) },
  { key: 'placa', label: 'Placa' },
  { key: 'telefone', label: 'Telefone' },
  { key: 'ativo', label: 'Situação', render: (r) => <Badge tone={r.ativo ? 'green' : 'gray'}>{r.ativo ? 'Ativo' : 'Inativo'}</Badge> },
]
const fields = [
  { name: 'nome', label: 'Nome', required: true },
  { name: 'cpf', label: 'CPF', required: true, mask: maskCpf },
  { name: 'telefone', label: 'Telefone', mask: maskTelefone },
  { name: 'placa', label: 'Placa do veículo', maxLength: 8 },
  { name: 'ativo', label: 'Ativo', type: 'checkbox', editOnly: true },
]

export default function EntregadoresPage() {
  return <CrudPage title="Entregadores" subtitle="Motoristas e veículos" label="Entregador" queryKey="entregadores" writePerm="entregadores:editar" api={entregadoresApi} columns={columns} fields={fields} />
}
