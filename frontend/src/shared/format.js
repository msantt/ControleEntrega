export const STATUS_PALETE = {
  AGUARDANDO: { label: 'Aguardando', tone: 'gray' },
  SEPARADO: { label: 'Separado', tone: 'blue' },
  CARREGADO: { label: 'Carregado', tone: 'indigo' },
  EM_TRANSITO: { label: 'Em trânsito', tone: 'orange' },
  ENTREGUE: { label: 'Entregue', tone: 'green' },
  RECUSADO: { label: 'Recusado', tone: 'red' },
  DEVOLVIDO: { label: 'Devolvido', tone: 'amber' },
  CANCELADO: { label: 'Cancelado', tone: 'gray' },
}

export const STATUS_PEDIDO = {
  ABERTO: { label: 'Aberto', tone: 'gray' },
  EM_SEPARACAO: { label: 'Em separação', tone: 'blue' },
  EM_TRANSITO: { label: 'Em trânsito', tone: 'orange' },
  ENTREGA_PARCIAL: { label: 'Entrega parcial', tone: 'indigo' },
  ENTREGUE: { label: 'Entregue', tone: 'green' },
  COM_RECUSA: { label: 'Com recusa', tone: 'red' },
  CANCELADO: { label: 'Cancelado', tone: 'gray' },
}

export const AUDIT_ACOES = {
  usuario_convidado: 'Usuário convidado', convite_reenviado: 'Convite reenviado', usuario_alterado: 'Usuário alterado',
  usuario_permissoes: 'Permissões do usuário', cargo_criado: 'Cargo criado', cargo_alterado: 'Cargo alterado',
  cargo_permissoes: 'Permissões do cargo', cargo_excluido: 'Cargo excluído', setor_criado: 'Setor criado',
  setor_alterado: 'Setor alterado', setor_excluido: 'Setor excluído', senha_definida: 'Senha definida', senha_alterada: 'Senha alterada',
  dispositivo_criado: 'Dispositivo cadastrado', dispositivo_alterado: 'Dispositivo alterado', dispositivo_token: 'Token de dispositivo trocado', dispositivo_excluido: 'Dispositivo excluído',
}

export const nf = new Intl.NumberFormat('pt-BR')
export const fmtNum = (n) => nf.format(n ?? 0)
export const fmtDateTime = (iso) =>
  iso ? new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) : '—'
export const fmtTime = (iso) => (iso ? new Date(iso).toLocaleTimeString('pt-BR', { timeStyle: 'short' }) : '—')
export const fmtDay = (iso) => {
  const [, m, d] = iso.split('-')
  return `${d}/${m}`
}

const digits = (v) => (v || '').replace(/\D/g, '')

export function maskDocumento(v) {
  const d = digits(v).slice(0, 14)
  if (d.length <= 11)
    return d.replace(/(\d{3})(\d)/, '$1.$2').replace(/(\d{3})(\d)/, '$1.$2').replace(/(\d{3})(\d{1,2})$/, '$1-$2')
  return d
    .replace(/(\d{2})(\d)/, '$1.$2')
    .replace(/(\d{3})(\d)/, '$1.$2')
    .replace(/(\d{3})(\d)/, '$1/$2')
    .replace(/(\d{4})(\d{1,2})$/, '$1-$2')
}
export const maskCpf = (v) =>
  digits(v).slice(0, 11).replace(/(\d{3})(\d)/, '$1.$2').replace(/(\d{3})(\d)/, '$1.$2').replace(/(\d{3})(\d{1,2})$/, '$1-$2')
export function maskTelefone(v) {
  const d = digits(v).slice(0, 11)
  if (d.length <= 10) return d.replace(/(\d{2})(\d)/, '($1) $2').replace(/(\d{4})(\d{1,4})$/, '$1-$2')
  return d.replace(/(\d{2})(\d)/, '($1) $2').replace(/(\d{5})(\d{1,4})$/, '$1-$2')
}
