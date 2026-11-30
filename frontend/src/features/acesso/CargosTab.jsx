import { useEffect, useState } from 'react'
import { Badge, Button, Empty, ErrorBox, Field, Loading, Modal } from '../../shared/ui'
import { acessoApi } from './api'
import { PermissoesChecklist } from './PermissoesMatrix'
import { useAcao, useCargos, useCatalogo, useSetores } from './useAcesso'

function CargoModal({ cargo, setores, catalogo, onClose }) {
  const novo = !cargo
  const [v, setV] = useState({ nome: cargo?.nome ?? '', setor_id: cargo?.setor.id ?? '', nivel: cargo?.nivel ?? 1, ativo: cargo?.ativo ?? true })
  const [perms, setPerms] = useState(() => new Set(cargo?.permissoes ?? []))
  const salvar = useAcao(async () => {
    const body = { nome: v.nome.trim(), setor_id: Number(v.setor_id), nivel: Number(v.nivel) }
    const c = novo ? await acessoApi.cargos.create(body) : await acessoApi.cargos.update(cargo.id, { ...body, ativo: v.ativo })
    return acessoApi.cargos.setPermissoes(c.id, [...perms])
  }, novo ? 'Cargo criado' : 'Cargo salvo — vale já para quem tem esse cargo')
  const excluir = useAcao(() => acessoApi.cargos.remove(cargo.id), 'Cargo excluído')
  const toggle = (k) => setPerms((s) => { const n = new Set(s); n.has(k) ? n.delete(k) : n.add(k); return n })

  return (
    <Modal title={novo ? 'Novo cargo' : `Cargo: ${cargo.nome}`} onClose={onClose} wide>
      <form className="form-grid" onSubmit={(e) => { e.preventDefault(); salvar.mutate(null, { onSuccess: onClose }) }}>
        <Field label="Nome do cargo *"><input value={v.nome} onChange={(e) => setV({ ...v, nome: e.target.value })} required autoFocus /></Field>
        <Field label="Setor *">
          <select value={v.setor_id} onChange={(e) => setV({ ...v, setor_id: e.target.value })} required>
            <option value="">Selecione…</option>
            {setores.filter((s) => s.ativo || s.id === cargo?.setor.id).map((s) => <option key={s.id} value={s.id}>{s.nome}</option>)}
          </select>
        </Field>
        <Field label="Nível de responsabilidade *" hint="1 = operacional … 5 = diretoria. Ações sensíveis exigem nível mínimo.">
          <select value={v.nivel} onChange={(e) => setV({ ...v, nivel: e.target.value })}>
            {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        </Field>
        {!novo && <label className="perm-check"><input type="checkbox" checked={v.ativo} onChange={(e) => setV({ ...v, ativo: e.target.checked })} /> Cargo ativo</label>}
        <div className="span-2">
          <h4>Permissões padrão deste cargo</h4>
          <PermissoesChecklist catalogo={catalogo} value={perms} onToggle={toggle} />
        </div>
        <div className="form-actions">
          {!novo && <Button variant="danger-ghost" type="button" busy={excluir.isPending}
            onClick={() => window.confirm(`Excluir o cargo ${cargo.nome}?`) && excluir.mutate(null, { onSuccess: onClose })}>Excluir</Button>}
          <Button variant="ghost" type="button" onClick={onClose}>Cancelar</Button>
          <Button busy={salvar.isPending} type="submit">Salvar</Button>
        </div>
      </form>
    </Modal>
  )
}

export default function CargosTab() {
  const cargos = useCargos()
  const setores = useSetores()
  const catalogo = useCatalogo()
  const [edit, setEdit] = useState(null) // null | 'novo' | cargo

  if (cargos.isLoading || setores.isLoading || catalogo.isLoading) return <Loading />
  if (cargos.error || setores.error || catalogo.error) return <ErrorBox error={cargos.error || setores.error || catalogo.error} />

  return (
    <>
      <div className="page-actions" style={{ marginBottom: 12 }}>
        <Button onClick={() => setEdit('novo')} disabled={!setores.data.length}>+ Novo cargo</Button>
        {!setores.data.length && <span className="muted">Crie um setor primeiro.</span>}
      </div>
      <div className="card">
        {cargos.data.length === 0 ? <Empty>Nenhum cargo ainda.</Empty> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Setor</th><th>Cargo</th><th>Nível</th><th>Permissões</th><th>Usuários</th><th>Situação</th></tr></thead>
              <tbody>
                {cargos.data.map((c) => (
                  <tr key={c.id} className={`clickable ${c.ativo ? '' : 'row-muted'}`} onClick={() => setEdit(c)}>
                    <td>{c.setor.nome}</td><td><b>{c.nome}</b></td><td>{c.nivel}</td><td>{c.permissoes.length}</td><td>{c.qtd_usuarios}</td>
                    <td><Badge tone={c.ativo ? 'green' : 'gray'}>{c.ativo ? 'Ativo' : 'Inativo'}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
      {edit && <CargoModal cargo={edit === 'novo' ? null : edit} setores={setores.data} catalogo={catalogo.data} onClose={() => setEdit(null)} />}
    </>
  )
}
