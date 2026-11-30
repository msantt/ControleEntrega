import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Button, Field, Modal } from '../../shared/ui'
import { clientesApi, materiaisApi } from '../cadastros/api'
import { useCriarPedido } from './usePedidos'

export default function NovoPedidoModal({ onClose, onCreated }) {
  const clientes = useQuery({ queryKey: ['clientes', 'select'], queryFn: () => clientesApi.list({ limit: 200 }) })
  const materiais = useQuery({ queryKey: ['materiais', 'select'], queryFn: () => materiaisApi.list({ limit: 200 }) })
  const [numero, setNumero] = useState('')
  const [cliente, setCliente] = useState('')
  const [obs, setObs] = useState('')
  const [itens, setItens] = useState([{ material_codigo: '', quantidade: '' }])
  const criar = useCriarPedido((p) => { onCreated?.(p); onClose() })

  const setItem = (i, patch) => setItens((l) => l.map((it, k) => (k === i ? { ...it, ...patch } : it)))
  const submit = (e) => {
    e.preventDefault()
    criar.mutate({
      numero: numero.trim(),
      cliente_codigo: cliente,
      observacao: obs.trim() || null,
      itens: itens.map((i) => ({ material_codigo: i.material_codigo, quantidade: Number(i.quantidade) })),
    })
  }
  const ativos = (l) => (l.data?.items ?? []).filter((x) => x.ativo)

  return (
    <Modal title="Novo pedido" onClose={onClose} wide>
      <form onSubmit={submit} className="form-grid">
        <Field label="Nº do pedido *" hint="Só letras e números (sem hífen). Entra no código do palete.">
          <input value={numero} onChange={(e) => setNumero(e.target.value.replace(/[^A-Za-z0-9]/g, ''))} maxLength={20} required autoFocus />
        </Field>
        <Field label="Cliente *">
          <select value={cliente} onChange={(e) => setCliente(e.target.value)} required>
            <option value="">Selecione…</option>
            {ativos(clientes).map((c) => <option key={c.codigo} value={c.codigo}>{c.nome} ({c.codigo})</option>)}
          </select>
        </Field>
        <div className="span-2">
          <strong>Itens</strong>
          {itens.map((it, i) => (
            <div className="item-row" key={i}>
              <select value={it.material_codigo} onChange={(e) => setItem(i, { material_codigo: e.target.value })} required>
                <option value="">Material…</option>
                {ativos(materiais).map((m) => <option key={m.codigo} value={m.codigo}>{m.nome}</option>)}
              </select>
              <input type="number" min="1" placeholder="Quantidade" value={it.quantidade} onChange={(e) => setItem(i, { quantidade: e.target.value })} required />
              {itens.length > 1 && <Button variant="danger-ghost" type="button" onClick={() => setItens((l) => l.filter((_, k) => k !== i))}>✕</Button>}
            </div>
          ))}
          <Button variant="ghost" type="button" onClick={() => setItens((l) => [...l, { material_codigo: '', quantidade: '' }])}>+ Item</Button>
        </div>
        <div className="span-2"><Field label="Observação"><input value={obs} onChange={(e) => setObs(e.target.value)} /></Field></div>
        <div className="form-actions">
          <Button variant="ghost" type="button" onClick={onClose}>Cancelar</Button>
          <Button busy={criar.isPending} type="submit">Criar pedido</Button>
        </div>
      </form>
    </Modal>
  )
}
