// PRESENTER genérico: estado de busca/página + mutações. A tela só desenha.
import { useState } from 'react'
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useDebounce } from '../../shared/hooks/useDebounce'
import { useToast } from '../../shared/ui/Toast'
import { usePageSize } from '../auth/AuthContext'

export function useCrud({ key, api, label }) {
  const qc = useQueryClient()
  const toast = useToast()
  const [page, setPage] = useState(0)
  const [q, setQ] = useState('')
  const dq = useDebounce(q)
  const pageSize = usePageSize() // preferência do usuário (20/50/100)

  const list = useQuery({
    queryKey: [key, { page, q: dq, pageSize }],
    queryFn: () => api.list({ skip: page * pageSize, limit: pageSize, q: dq }),
    placeholderData: keepPreviousData,
  })

  const refresh = () => qc.invalidateQueries({ queryKey: [key] })
  const onError = (e) => toast.error(e)

  const save = useMutation({
    mutationFn: ({ codigo, body }) => (codigo ? api.update(codigo, body) : api.create(body)),
    onSuccess: (_, v) => { toast.ok(`${label} ${v.codigo ? 'atualizado' : 'cadastrado'}`); refresh() },
    onError,
  })
  const remove = useMutation({
    mutationFn: (codigo) => api.remove(codigo),
    onSuccess: () => { toast.ok(`${label} excluído`); refresh() },
    onError,
  })

  return { list, pageSize, page, setPage: (p) => setPage(p), q, setQ: (v) => { setQ(v); setPage(0) }, save, remove }
}
