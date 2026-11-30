// PRESENTERS do controle de acesso: leitura (queries) e ações (mutations) com toast + recarga de cache.
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useDebounce } from '../../shared/hooks/useDebounce'
import { useToast } from '../../shared/ui/Toast'
import { acessoApi } from './api'

export const useCatalogo = () => useQuery({ queryKey: ['acesso', 'catalogo'], queryFn: acessoApi.catalogo, staleTime: Infinity })
export const useSetores = () => useQuery({ queryKey: ['acesso', 'setores'], queryFn: acessoApi.setores.list })
export const useCargos = () => useQuery({ queryKey: ['acesso', 'cargos'], queryFn: acessoApi.cargos.list })
export const useAuditoria = () => useQuery({ queryKey: ['acesso', 'auditoria'], queryFn: () => acessoApi.auditoria(60) })
export const useUsuarioDetalhe = (id) => useQuery({ queryKey: ['acesso', 'usuario', id], queryFn: () => acessoApi.usuarios.get(id) })

export function useUsuarios() {
  const [q, setQ] = useState('')
  const [status, setStatus] = useState('')
  const dq = useDebounce(q)
  const list = useQuery({ queryKey: ['acesso', 'usuarios', { q: dq, status }], queryFn: () => acessoApi.usuarios.list({ q: dq, status, limit: 200 }) })
  return { list, q, setQ, status, setStatus }
}

// Fábrica de ação: roda a chamada, avisa (toast) e recarrega tudo de "acesso".
export function useAcao(fn, okMsg) {
  const qc = useQueryClient()
  const toast = useToast()
  return useMutation({
    mutationFn: fn,
    onSuccess: (data) => {
      if (okMsg) toast.ok(typeof okMsg === 'function' ? okMsg(data) : okMsg)
      qc.invalidateQueries({ queryKey: ['acesso'] })
    },
    onError: (e) => toast.error(e),
  })
}
