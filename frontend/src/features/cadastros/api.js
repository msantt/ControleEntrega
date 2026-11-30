import { api } from '../../shared/api/client'

// Fábrica de API REST por recurso: /clientes, /entregadores, /materiais
export const crudApi = (base) => ({
  list: (params) => api(`/${base}/`, { params }),
  create: (body) => api(`/${base}/`, { method: 'POST', body }),
  update: (codigo, body) => api(`/${base}/${codigo}`, { method: 'PATCH', body }),
  remove: (codigo) => api(`/${base}/${codigo}`, { method: 'DELETE' }),
})

export const clientesApi = crudApi('clientes')
export const entregadoresApi = crudApi('entregadores')
export const materiaisApi = crudApi('materiais')
