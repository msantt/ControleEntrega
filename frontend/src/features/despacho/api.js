import { api } from '../../shared/api/client'

export const despachoApi = {
  mapa: (limite = 30) => api('/despacho/mapa', { params: { limite } }),
  geo: (dias = 7) => api('/despacho/geo', { params: { dias } }),
  resumo: (dias = 7) => api('/despacho/resumo', { params: { dias } }),
  eventos: (limit = 15) => api('/despacho/eventos', { params: { limit } }),
}
