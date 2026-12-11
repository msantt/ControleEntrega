// MODEL dos relatórios: JSON para a tela, CSV para baixar (mesmos filtros).
import { api, baixarArquivo } from '../../shared/api/client'

const limpar = (p) => Object.fromEntries(Object.entries(p).filter(([, v]) => v !== '' && v != null))

export const relatoriosApi = {
  faturamento: (p) => api('/relatorios/faturamento', { params: limpar(p) }),
  entregas: (p) => api('/relatorios/entregas', { params: limpar(p) }),
  produtividade: (p) => api('/relatorios/produtividade', { params: limpar(p) }),
  parados: (p) => api('/relatorios/paletes-parados', { params: limpar(p) }),
  csv: (rota, p) => baixarArquivo(`/relatorios/${rota}`, { ...limpar(p), formato: 'csv' }, `${rota}.csv`),
}
