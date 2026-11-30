import { Badge } from '../../shared/ui'
import { materiaisApi } from './api'
import CrudPage from './CrudPage'

const columns = [
  { key: 'codigo', label: 'Código', render: (r) => <code>{r.codigo}</code> },
  { key: 'nome', label: 'Material' },
  { key: 'unidade', label: 'Unidade' },
  { key: 'ativo', label: 'Situação', render: (r) => <Badge tone={r.ativo ? 'green' : 'gray'}>{r.ativo ? 'Ativo' : 'Inativo'}</Badge> },
]
const fields = [
  { name: 'nome', label: 'Nome do material', required: true },
  { name: 'unidade', label: 'Unidade (UN, KG, CX…)', maxLength: 10, placeholder: 'UN' },
  { name: 'ativo', label: 'Ativo', type: 'checkbox', editOnly: true },
]

export default function MateriaisPage() {
  return <CrudPage title="Materiais" subtitle="O que é expedido (a quantidade fica no pedido e nos paletes)" label="Material" queryKey="materiais" writePerm="materiais:editar" api={materiaisApi} columns={columns} fields={fields} />
}
