import { useState } from 'react'
import { Button, Field, Modal } from '../../shared/ui'
import { useToast } from '../../shared/ui/Toast'
import { authApi } from './api'

export default function AlterarSenhaModal({ onClose }) {
  const toast = useToast()
  const [v, setV] = useState({ atual: '', nova: '', confirma: '' })
  const [busy, setBusy] = useState(false)
  const submit = async (e) => {
    e.preventDefault()
    if (v.nova !== v.confirma) return toast.error('As senhas não conferem')
    setBusy(true)
    try {
      await authApi.alterarSenha(v.atual, v.nova)
      toast.ok('Senha alterada')
      onClose()
    } catch (err) {
      toast.error(err)
    } finally {
      setBusy(false)
    }
  }
  const set = (k) => (e) => setV({ ...v, [k]: e.target.value })
  return (
    <Modal title="Alterar senha" onClose={onClose}>
      <form className="form-grid" onSubmit={submit}>
        <div className="span-2"><Field label="Senha atual"><input type="password" value={v.atual} onChange={set('atual')} required autoFocus /></Field></div>
        <Field label="Nova senha" hint="8+ caracteres, com letras e números"><input type="password" value={v.nova} onChange={set('nova')} minLength={8} required /></Field>
        <Field label="Repita a nova senha"><input type="password" value={v.confirma} onChange={set('confirma')} required /></Field>
        <div className="form-actions">
          <Button variant="ghost" type="button" onClick={onClose}>Cancelar</Button>
          <Button busy={busy} type="submit">Salvar</Button>
        </div>
      </form>
    </Modal>
  )
}
