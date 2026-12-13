import { api } from '../../shared/api/client'
import { estePc } from '../../shared/estePc'

export const authApi = {
  // client_id (campo padrão do formulário OAuth2) = nome deste PC: aparece na lista de sessões.
  login: (email, password) => api('/auth/login', { method: 'POST', form: { username: email, password, client_id: estePc.nome() } }),
  logout: () => api('/auth/logout', { method: 'POST' }),
  me: () => api('/auth/me'),
  validarToken: (token) => api('/auth/token/validar', { method: 'POST', body: { token } }),
  definirSenha: (token, password) => api('/auth/definir-senha', { method: 'POST', body: { token, password } }),
  esqueciSenha: (email) => api('/auth/esqueci-senha', { method: 'POST', body: { email } }),
  alterarSenha: (senha_atual, nova_senha) => api('/auth/alterar-senha', { method: 'POST', body: { senha_atual, nova_senha } }),

  // o "save" do usuário + painel pessoal
  preferencias: () => api('/auth/me/preferencias'),
  salvarPreferencias: (patch) => api('/auth/me/preferencias', { method: 'PATCH', body: patch }),
  atividade: (dias = 30) => api('/auth/me/atividade', { params: { dias } }),
  sessoes: () => api('/auth/sessoes'),
  encerrarSessao: (id) => api(`/auth/sessoes/${id}`, { method: 'DELETE' }),
  encerrarOutras: () => api('/auth/sessoes/encerrar-outras', { method: 'POST' }),
}
