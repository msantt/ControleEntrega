import { maskDocumento, maskTelefone } from '../../shared/format'
import { Badge } from '../../shared/ui'
import { clientesApi } from './api'
import CrudPage from './CrudPage'

const columns = [
  { key: 'codigo', label: 'Código', render: (r) => <code>{r.codigo}</code> },
  { key: 'nome', label: 'Nome' },
  { key: 'documento', label: 'CPF/CNPJ', render: (r) => maskDocumento(r.documento) },
  { key: 'cidade', label: 'Cidade', render: (r) => (r.cidade ? `${r.cidade}${r.uf ? '/' + r.uf : ''}` : '—') },
  { key: 'telefone', label: 'Telefone' },
  { key: 'geo', label: 'Mapa', render: (r) => (r.latitude != null ? '📍' : <span className="muted" title="Sem coordenadas: não aparece no mapa de despacho">—</span>) },
  { key: 'ativo', label: 'Situação', render: (r) => <Badge tone={r.ativo ? 'green' : 'gray'}>{r.ativo ? 'Ativo' : 'Inativo'}</Badge> },
]
const fields = [
  { name: 'nome', label: 'Nome / Razão social', required: true },
  { name: 'documento', label: 'CPF/CNPJ', required: true, mask: maskDocumento },
  { name: 'email', label: 'E-mail' },
  { name: 'telefone', label: 'Telefone', mask: maskTelefone },
  { name: 'endereco', label: 'Endereço' },
  { name: 'cidade', label: 'Cidade' },
  { name: 'uf', label: 'UF', maxLength: 2 },
  { name: 'latitude', label: 'Latitude', numero: true, placeholder: '-12.5000', optional: true },
  { name: 'longitude', label: 'Longitude', numero: true, placeholder: '-38.9000' },
  { type: 'mapa', name: 'mapa', label: '' },
  { name: 'ativo', label: 'Ativo', type: 'checkbox', editOnly: true },
]

export default function ClientesPage() {
  return <CrudPage title="Clientes" subtitle="Quem recebe os materiais" label="Cliente" queryKey="clientes" writePerm="clientes:editar" api={clientesApi} columns={columns} fields={fields} />
}
