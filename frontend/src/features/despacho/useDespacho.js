// PRESENTERS do despacho: só leitura; o tempo real vem do LiveProvider (invalida o cache).
import { useQuery } from '@tanstack/react-query'
import { despachoApi } from './api'

export const useMapa = () => useQuery({ queryKey: ['despacho', 'mapa'], queryFn: () => despachoApi.mapa(30) })
export const useGeo = () => useQuery({ queryKey: ['despacho', 'geo'], queryFn: () => despachoApi.geo(7) })
export const useResumo = (dias) => useQuery({ queryKey: ['despacho', 'resumo', dias], queryFn: () => despachoApi.resumo(dias) })
export const useFeed = () => useQuery({ queryKey: ['despacho', 'feed'], queryFn: () => despachoApi.eventos(15) })
