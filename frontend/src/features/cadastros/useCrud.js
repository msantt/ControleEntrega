// PRESENTER genérico: estado de busca/página + mutações. A tela só desenha.
import { useState } from 'react'
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useDebounce } from '../../shared/hooks/useDebounce'
import { useToast } from '../../shared/ui/Toast'

export const PAGE_SIZE = 15

export function useCrud({ key, api, label }) {
  const qc = useQueryClient()
  const toast = useToast()
  const [page, setPage] = useState(0)
  const [q, setQ] = useState('')
  const dq = useDebounce(q)

  const list = useQuery({
    queryKey: [key, { page, q: dq }],
    queryFn: () => api.list({ skip: page * PAGE_SIZE, limit: PAGE_SIZE, q: dq }),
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

  return { list, page, setPage: (p) => setPage(p), q, setQ: (v) => { setQ(v); setPage(0) }, save, remove }
}
