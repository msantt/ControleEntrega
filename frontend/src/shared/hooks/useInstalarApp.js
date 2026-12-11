// "Instalar o ControleEntrega neste PC" (PWA).
//
// Chrome/Edge disparam `beforeinstallprompt` quando o site é instalável
// (manifest + service worker + HTTPS ou localhost). Guardamos o evento e
// mostramos NOSSO botão; ao clicar, chamamos prompt() e o navegador abre a
// janelinha "Instalar app". Depois de instalado, o sistema abre em janela
// própria, com ícone na Área de Trabalho/Menu Iniciar, como um programa.
//
// Em http://IP-DA-REDE (sem HTTPS) o navegador NÃO oferece instalação: aí
// use o instalador do Windows (instalador/Instalar-Cliente.bat), que cria
// o atalho em modo app. Ver INSTALACAO.md.
import { useEffect, useState } from 'react'

let eventoGuardado = null // fora do React: o evento pode chegar antes de a tela montar
window.addEventListener('beforeinstallprompt', (e) => { e.preventDefault(); eventoGuardado = e })

export const rodandoComoApp = () =>
  window.matchMedia?.('(display-mode: standalone)').matches || window.navigator.standalone === true

export function useInstalarApp() {
  const [disponivel, setDisponivel] = useState(!!eventoGuardado)
  const [instalado, setInstalado] = useState(rodandoComoApp())

  useEffect(() => {
    const onPrompt = (e) => { e.preventDefault(); eventoGuardado = e; setDisponivel(true) }
    const onInstalado = () => { eventoGuardado = null; setDisponivel(false); setInstalado(true) }
    window.addEventListener('beforeinstallprompt', onPrompt)
    window.addEventListener('appinstalled', onInstalado)
    return () => {
      window.removeEventListener('beforeinstallprompt', onPrompt)
      window.removeEventListener('appinstalled', onInstalado)
    }
  }, [])

  const instalar = async () => {
    if (!eventoGuardado) return false
    eventoGuardado.prompt()
    const { outcome } = await eventoGuardado.userChoice
    eventoGuardado = null
    setDisponivel(false)
    return outcome === 'accepted'
  }

  return { disponivel, instalado, instalar, seguro: window.isSecureContext }
}
