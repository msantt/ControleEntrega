// Os 3 painéis do sistema. Cada um aparece só se o usuário tiver ao menos uma permissão de algum item.
//  - Operação: o dia a dia (dashboard, despacho, pedidos/NF, acompanhamento da bipagem)
//  - Cadastros: dados-mestre (clientes, entregadores, materiais)
//  - Administração: acesso (usuários, cargos, setores), dispositivos de bipagem e auditoria
// `perms` = basta ter UMA para ver o item.
export const PAINEIS = [
  {
    id: 'operacao', label: 'Operação', base: '/',
    itens: [
      { to: '/', label: 'Dashboard', end: true, perms: ['despacho:ver'] },
      { to: '/despacho', label: 'Despacho', perms: ['despacho:ver'] },
      { to: '/bipagem', label: 'Bipagem', perms: ['paletes:ver'] },
      { to: '/pedidos', label: 'Pedidos', perms: ['pedidos:ver'] },
      { to: '/relatorios', label: 'Relatórios', perms: ['pedidos:ver', 'despacho:ver', 'paletes:ver', 'relatorios:equipe'] },
    ],
  },
  {
    id: 'cadastros', label: 'Cadastros', base: '/cadastros',
    itens: [
      { to: '/cadastros/clientes', label: 'Clientes', perms: ['clientes:ver'] },
      { to: '/cadastros/entregadores', label: 'Entregadores', perms: ['entregadores:ver'] },
      { to: '/cadastros/materiais', label: 'Materiais', perms: ['materiais:ver'] },
    ],
  },
  {
    id: 'admin', label: 'Administração', base: '/admin',
    itens: [{ to: '/admin', label: 'Acesso e dispositivos', end: true, perms: ['usuarios:gerenciar', 'cargos:gerenciar', 'dispositivos:gerenciar'] }],
  },
]

export const painelDaRota = (pathname) =>
  PAINEIS.find((p) => p.base !== '/' && (pathname === p.base || pathname.startsWith(p.base + '/')))?.id ?? 'operacao'

export const painelVisivel = (p, can) => p.itens.some((i) => can(...i.perms))
export const primeiraRota = (p, can) => p.itens.find((i) => can(...i.perms))?.to
