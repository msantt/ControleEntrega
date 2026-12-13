// MODEL (camada de dados): único lugar que fala HTTP. Nenhuma tela chama fetch direto.
//
// ONDE ESTÁ A API?
//  - Em produção o backend serve este front (mesma origem): a API é o próprio
//    endereço da página. Por isso o mesmo build funciona em qualquer PC da rede
//    (http://servidor:8000) sem recompilar nada.
//  - Em desenvolvimento (Vite na 5173, API na 8000) vale VITE_API_URL.
export const API_URL = (import.meta.env.DEV && import.meta.env.VITE_API_URL) || window.location.origin
const TOKEN_KEY = 'ce_token'

// O token fica no localStorage DESTE navegador: cada PC tem o seu login
// (e a sua sessão no servidor, que pode ser encerrada de outro lugar).
export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

export class ApiError extends Error {
  constructor(message, status, requestId) {
    super(message)
    this.status = status
    this.requestId = requestId // código para o suporte achar o erro no log do servidor
  }
}

function messageFrom(data, status) {
  const d = data?.detail
  if (typeof d === 'string') return d
  if (Array.isArray(d)) return d.map((e) => `${(e.loc || []).slice(1).join('.')}: ${e.msg}`).join(' • ')
  return `Erro ${status}`
}

function montarUrl(path, params) {
  const url = new URL(path, API_URL)
  Object.entries(params || {}).forEach(([k, v]) => v !== undefined && v !== null && v !== '' && url.searchParams.set(k, v))
  return url
}

async function requisitar(path, { method = 'GET', body, form, params } = {}) {
  // Accept: application/json é o que faz o backend tratar como chamada de API
  // (e não como navegação, que recebe o index.html). Ver backend/app/core/web.py.
  const headers = { Accept: 'application/json' }
  const token = tokenStore.get()
  if (token) headers.Authorization = `Bearer ${token}`
  let payload
  if (form) payload = new URLSearchParams(form)
  else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }
  let res
  try {
    res = await fetch(montarUrl(path, params), { method, headers, body: payload })
  } catch {
    throw new ApiError('Sem conexão com o servidor', 0)
  }
  if (!res.ok) {
    const data = await res.json().catch(() => null)
    // 401 com token = sessão expirou ou foi encerrada (em outro PC, troca de senha...)
    if (res.status === 401 && token) window.dispatchEvent(new Event('auth:expired'))
    throw new ApiError(messageFrom(data, res.status), res.status, res.headers.get('X-Request-ID'))
  }
  return res
}

export async function api(path, opts) {
  const res = await requisitar(path, opts)
  return res.status === 204 ? null : res.json().catch(() => null)
}

// Baixa um arquivo autenticado (ex.: CSV de relatório). Não dá para usar um
// <a href> simples porque o link precisaria do token no header.
export async function baixarArquivo(path, params, nomePadrao = 'arquivo.csv') {
  const res = await requisitar(path, { params })
  const nome = /filename="([^"]+)"/.exec(res.headers.get('Content-Disposition') || '')?.[1] || nomePadrao
  let blob = await res.blob()
  // BOM UTF-8 na frente do CSV: sem ele o Excel abre "Camaçari" como "CamaÃ§ari".
  if (nome.endsWith('.csv')) blob = new Blob(['\uFEFF', blob], { type: 'text/csv;charset=utf-8' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = nome
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}

export const wsUrl = (path) => API_URL.replace(/^http/, 'ws') + path
