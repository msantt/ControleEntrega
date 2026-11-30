import { api } from '../../shared/api/client'

export const dispositivosApi = {
  list: () => api('/dispositivos/'),
  create: (nome) => api('/dispositivos/', { method: 'POST', body: { nome } }),
  update: (id, body) => api(`/dispositivos/${id}`, { method: 'PATCH', body }),
  novoToken: (id) => api(`/dispositivos/${id}/novo-token`, { method: 'POST' }),
  remove: (id) => api(`/dispositivos/${id}`, { method: 'DELETE' }),
}
