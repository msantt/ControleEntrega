import { api } from '../../shared/api/client'

export const acessoApi = {
  catalogo: () => api('/acesso/catalogo'),
  auditoria: (limit = 60) => api('/acesso/auditoria', { params: { limit } }),

  setores: {
    list: () => api('/setores'),
    create: (nome) => api('/setores', { method: 'POST', body: { nome } }),
    update: (id, body) => api(`/setores/${id}`, { method: 'PATCH', body }),
    remove: (id) => api(`/setores/${id}`, { method: 'DELETE' }),
  },
  cargos: {
    list: () => api('/cargos'),
    create: (body) => api('/cargos', { method: 'POST', body }),
    update: (id, body) => api(`/cargos/${id}`, { method: 'PATCH', body }),
    setPermissoes: (id, permissoes) => api(`/cargos/${id}/permissoes`, { method: 'PUT', body: { permissoes } }),
    remove: (id) => api(`/cargos/${id}`, { method: 'DELETE' }),
  },
  usuarios: {
    list: (params) => api('/usuarios', { params }),
    get: (id) => api(`/usuarios/${id}`),
    convidar: (body) => api('/usuarios', { method: 'POST', body }),
    update: (id, body) => api(`/usuarios/${id}`, { method: 'PATCH', body }),
    setPermissoes: (id, body) => api(`/usuarios/${id}/permissoes`, { method: 'PUT', body }),
    reenviar: (id) => api(`/usuarios/${id}/reenviar-convite`, { method: 'POST' }),
    encerrarSessoes: (id) => api(`/usuarios/${id}/encerrar-sessoes`, { method: 'POST' }),
  },
}
