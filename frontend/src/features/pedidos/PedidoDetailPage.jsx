import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { fmtNum } from '../../shared/format'
import { Button, ErrorBox, Field, Loading, Modal, PageHead, PedidoBadge } from '../../shared/ui'
import { useAuth } from '../auth/AuthContext'
import FaturamentoPaletes from '../paletes/FaturamentoPaletes'
import { usePedidoDetalhe } from './usePedidos'

function NovaNfModal({ saldo, onSubmit, onClose, busy }) {
  const [nf, setNf] = useState('')
  const [qtd, setQtd] = useState(String(saldo))
  const [valor, setValor] = useState('')
  return (
    <Modal title="Novo faturamento (NF)" onClose={onClose}>
      <form className="form-grid" onSubmit={(e) => { e.preventDefault(); onSubmit({ numero_nf: nf.trim(), quantidade: Number(qtd), valor: valor ? Number(valor) : null }) }}>
        <Field label="Nº da NF *" hint="Só letras e números. Entra no código do palete.">
          <input value={nf} onChange={(e) => setNf(e.target.value.replace(/[^A-Za-z0-9]/g, ''))} maxLength={20} required autoFocus />
        </Field>
        <Field label={`Quantidade * (saldo ${fmtNum(saldo)})`}>
          <input type="number" min="1" max={saldo} value={qtd} onChange={(e) => setQtd(e.target.value)} required />
        </Field>
        <Field label="Valor (R$)"><input type="number" min="0" step="0.01" value={valor} onChange={(e) => setValor(e.target.value)} /></Field>
        <div className="form-actions">
          <Button variant="ghost" type="button" onClick={onClose}>Cancelar</Button>
          <Button busy={busy} type="submit">Registrar NF</Button>
        </div>
      </form>
    </Modal>
  )
}

export default function PedidoDetailPage() {
  const { numero } = useParams()
  const { can } = useAuth()
  const { pedido, faturamentos, faturado, criarNf, excluirNf } = usePedidoDetalhe(numero)
  const [novaNf, setNovaNf] = useState(false)

  if (pedido.isLoading) return <Loading />
  if (pedido.isError) return <ErrorBox error={pedido.error} />
  const p = pedido.data
  const saldo = p.quantidade_total - faturado

  return (
    <>
      <PageHead title={`Pedido ${p.numero}`} subtitle={`${p.cliente.nome} (${p.cliente.codigo})`}>
        <Link to="/pedidos"><Button variant="ghost">← Pedidos</Button></Link>
        {can('nf:criar') && saldo > 0 && <Button onClick={() => setNovaNf(true)}>+ Faturar (NF)</Button>}
      </PageHead>

      <div className="card">
        <div className="kv">
          <div><span>Status</span><PedidoBadge status={p.status} /></div>
          <div><span>Total do pedido</span><b>{fmtNum(p.quantidade_total)} un.</b></div>
          <div><span>Faturado</span><b>{fmtNum(faturado)} un.</b></div>
          <div><span>Saldo a faturar</span><b>{fmtNum(saldo)} un.</b></div>
        </div>
        {p.observacao && <p className="muted">Obs.: {p.observacao}</p>}
        <div className="table-wrap">
          <table>
            <thead><tr><th>Material</th><th>Código</th><th>Quantidade</th></tr></thead>
            <tbody>{p.itens.map((i) => <tr key={i.material_codigo}><td>{i.material_nome}</td><td><code>{i.material_codigo}</code></td><td>{fmtNum(i.quantidade)} {i.unidade}</td></tr>)}</tbody>
          </table>
        </div>
      </div>

      <h3 className="section-title">Faturamentos e paletes</h3>
      {faturamentos.isLoading ? <Loading /> : faturamentos.data?.items.length === 0 ? (
        <div className="card empty">Ainda sem NF. Registre o faturamento para gerar os paletes identificados.</div>
      ) : (
        faturamentos.data?.items.map((f) => (
          <div key={f.numero_nf}>
            <FaturamentoPaletes fat={f} />
            {can('nf:excluir') && (
              <div className="nf-foot"><Button variant="danger-ghost" onClick={() => window.confirm(`Excluir NF ${f.numero_nf}?`) && excluirNf.mutate(f.numero_nf)}>Excluir NF {f.numero_nf}</Button></div>
            )}
          </div>
        ))
      )}
      {novaNf && <NovaNfModal saldo={saldo} busy={criarNf.isPending} onClose={() => setNovaNf(false)} onSubmit={(b) => criarNf.mutate(b, { onSuccess: () => setNovaNf(false) })} />}
    </>
  )
}
