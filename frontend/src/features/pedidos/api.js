import { api } from '../../shared/api/client'

export const pedidosApi = {
  list: (params) => api('/pedidos/', { params }),
  get: (numero) => api(`/pedidos/${numero}`),
  create: (body) => api('/pedidos/', { method: 'POST', body }),
  remove: (numero) => api(`/pedidos/${numero}`, { method: 'DELETE' }),
}

export const faturamentosApi = {
  list: (params) => api('/faturamentos/', { params }),
  create: (body) => api('/faturamentos/', { method: 'POST', body }),
  remove: (nf) => api(`/faturamentos/${nf}`, { method: 'DELETE' }),
}
