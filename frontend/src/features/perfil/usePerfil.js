// PRESENTERS do "Meu perfil": sessões (PCs logados) e minha atividade.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useToast } from '../../shared/ui/Toast'
import { perfilApi } from './api'

export function useSessoes() {
  const qc = useQueryClient()
  const toast = useToast()
  const lista = useQuery({ queryKey: ['me', 'sessoes'], queryFn: perfilApi.sessoes, refetchInterval: 60_000 })
  const recarregar = () => qc.invalidateQueries({ queryKey: ['me', 'sessoes'] })
  const encerrar = useMutation({
    mutationFn: perfilApi.encerrarSessao,
    onSuccess: () => { toast.ok('Sessão encerrada: aquele dispositivo vai pedir login de novo'); recarregar() },
    onError: (e) => toast.error(e),
  })
  const encerrarOutras = useMutation({
    mutationFn: perfilApi.encerrarOutras,
    onSuccess: (r) => { toast.ok(r.message); recarregar() },
    onError: (e) => toast.error(e),
  })
  return { lista, encerrar, encerrarOutras }
}

export const useMinhaAtividade = (dias) =>
  useQuery({ queryKey: ['me', 'atividade', dias], queryFn: () => perfilApi.atividade(dias) })
