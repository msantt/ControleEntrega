import { api } from '../../shared/api/client'

export const paletesApi = {
  list: (params) => api('/paletes/', { params }),
  get: (codigo) => api(`/paletes/${encodeURIComponent(codigo)}`),
  daNf: (nf) => api(`/faturamentos/${nf}/paletes`),
  resumo: (nf) => api(`/faturamentos/${nf}/resumo`),
  gerar: (nf, quantidade_por_palete) => api(`/faturamentos/${nf}/paletes`, { method: 'POST', body: { quantidade_por_palete } }),
}
