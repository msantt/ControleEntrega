// PRESENTERS de pedidos: listagem com filtros e detalhe (pedido + NFs) com suas ações.
import { useState } from 'react'
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useDebounce } from '../../shared/hooks/useDebounce'
import { useToast } from '../../shared/ui/Toast'
import { usePageSize } from '../auth/AuthContext'
import { faturamentosApi, pedidosApi } from './api'

export function usePedidosList() {
  const [page, setPage] = useState(0)
  const [q, setQ] = useState('')
  const [status, setStatus] = useState('')
  const dq = useDebounce(q)
  const pageSize = usePageSize() // preferência do usuário (20/50/100)
  const list = useQuery({
    queryKey: ['pedidos', { page, q: dq, status, pageSize }],
    queryFn: () => pedidosApi.list({ skip: page * pageSize, limit: pageSize, q: dq, status }),
    placeholderData: keepPreviousData,
  })
  return { list, pageSize, page, setPage, q, setQ: (v) => { setQ(v); setPage(0) }, status, setStatus: (v) => { setStatus(v); setPage(0) } }
}

export function useCriarPedido(onDone) {
  const qc = useQueryClient()
  const toast = useToast()
  return useMutation({
    mutationFn: pedidosApi.create,
    onSuccess: (p) => { toast.ok(`Pedido ${p.numero} criado`); qc.invalidateQueries({ queryKey: ['pedidos'] }); onDone?.(p) },
    onError: (e) => toast.error(e),
  })
}

export function usePedidoDetalhe(numero) {
  const qc = useQueryClient()
  const toast = useToast()
  const pedido = useQuery({ queryKey: ['pedido', numero], queryFn: () => pedidosApi.get(numero) })
  const faturamentos = useQuery({ queryKey: ['pedido', numero, 'nfs'], queryFn: () => faturamentosApi.list({ pedido: numero, limit: 100 }) })

  const refresh = () => qc.invalidateQueries({ queryKey: ['pedido', numero] })
  const criarNf = useMutation({
    mutationFn: (body) => faturamentosApi.create({ ...body, pedido_numero: numero }),
    onSuccess: (f) => { toast.ok(`NF ${f.numero_nf} registrada`); refresh() },
    onError: (e) => toast.error(e),
  })
  const excluirNf = useMutation({
    mutationFn: faturamentosApi.remove,
    onSuccess: () => { toast.ok('NF excluída'); refresh() },
    onError: (e) => toast.error(e),
  })
  const faturado = (faturamentos.data?.items ?? []).reduce((s, f) => s + f.quantidade, 0)
  return { pedido, faturamentos, faturado, criarNf, excluirNf }
}
