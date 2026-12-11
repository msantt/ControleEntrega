// Aplica as preferências VISUAIS do usuário no <html>:
//   data-tema="claro|escuro"  -> variáveis de cor do styles.css
//   data-densidade="compacta" -> tabelas/espaçamentos menores
// "sistema" segue o modo claro/escuro do Windows/celular, inclusive se ele
// mudar com a tela aberta (matchMedia avisa).
const media = window.matchMedia?.('(prefers-color-scheme: dark)')
let atual = 'sistema'

function pintar() {
  const escuro = atual === 'escuro' || (atual === 'sistema' && media?.matches)
  document.documentElement.dataset.tema = escuro ? 'escuro' : 'claro'
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', escuro ? '#111827' : '#ff7a00')
}
media?.addEventListener?.('change', pintar)

export function aplicarPreferencias(prefs) {
  atual = prefs?.tema || 'sistema'
  pintar()
  document.documentElement.dataset.densidade = prefs?.densidade === 'compacta' ? 'compacta' : 'confortavel'
}
