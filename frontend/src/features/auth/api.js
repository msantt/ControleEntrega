import { api } from '../../shared/api/client'

export const authApi = {
  login: (email, password) => api('/auth/login', { method: 'POST', form: { username: email, password } }),
  me: () => api('/auth/me'),
  validarToken: (token) => api('/auth/token/validar', { method: 'POST', body: { token } }),
  definirSenha: (token, password) => api('/auth/definir-senha', { method: 'POST', body: { token, password } }),
  esqueciSenha: (email) => api('/auth/esqueci-senha', { method: 'POST', body: { email } }),
  alterarSenha: (senha_atual, nova_senha) => api('/auth/alterar-senha', { method: 'POST', body: { senha_atual, nova_senha } }),
}
