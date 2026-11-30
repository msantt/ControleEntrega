// VIEW genérica de cadastro (tabela + busca + modal criar/editar + excluir).
import { Suspense, lazy, useState } from 'react'
import { Button, Empty, ErrorBox, Field, Loading, Modal, PageHead, Pagination } from '../../shared/ui'
import { useAuth } from '../auth/AuthContext'
import { PAGE_SIZE, useCrud } from './useCrud'

const CoordPicker = lazy(() => import('../../shared/map/CoordPicker'))

const num = (s) => { const n = Number(String(s).replace(',', '.')); return String(s).trim() !== '' && Number.isFinite(n) ? n : null }

function FormModal({ title, fields, initial, onSubmit, onClose, busy }) {
  const [v, setV] = useState(() =>
    Object.fromEntries(fields.map((f) => [f.name, initial?.[f.name] ?? (f.type === 'checkbox' ? true : '')])),
  )
  const editing = !!initial
  const submit = (e) => {
    e.preventDefault()
    const body = {}
    for (const f of fields) {
      if (f.editOnly && !editing) continue
      const val = v[f.name]
      if (typeof val === 'string') {
        const t = val.trim()
        if (t === '' && !f.required && !editing) continue // criação: omite vazio
        if (t !== '' && f.numero && num(t) === null) { alert(`${f.label}: número inválido`); return }
        if (t === '' && !f.required && editing) { body[f.name] = null; continue }
        body[f.name] = f.numero ? num(t) : t
      } else body[f.name] = val
    }
    if (fields.some((f) => f.numero) && (body.latitude != null) !== (body.longitude != null)) {
      alert('Informe latitude e longitude juntas (ou deixe as duas vazias).'); return
    }
    onSubmit(body)
  }
  return (
    <Modal title={title} onClose={onClose}>
      <form onSubmit={submit} className="form-grid">
        {fields.filter((f) => !f.editOnly || editing).map((f) => f.type === 'mapa' ? (
          <div key="mapa" className="form-wide">
            <Suspense fallback={<div className="muted">Carregando mapa…</div>}>
              <CoordPicker lat={num(v.latitude)} lng={num(v.longitude)} onPick={(la, lo) => setV({ ...v, latitude: String(la), longitude: String(lo) })} />
            </Suspense>
          </div>
        ) : (
          <Field key={f.name} label={f.label + (f.required ? ' *' : '')}>
            {f.type === 'checkbox' ? (
              <input type="checkbox" checked={!!v[f.name]} onChange={(e) => setV({ ...v, [f.name]: e.target.checked })} />
            ) : (
              <input
                value={v[f.name]}
                required={f.required}
                maxLength={f.maxLength}
                placeholder={f.placeholder}
                onChange={(e) => setV({ ...v, [f.name]: f.mask ? f.mask(e.target.value) : e.target.value })}
              />
            )}
          </Field>
        ))}
        <div className="form-actions">
          <Button variant="ghost" type="button" onClick={onClose}>Cancelar</Button>
          <Button busy={busy} type="submit">Salvar</Button>
        </div>
      </form>
    </Modal>
  )
}

export default function CrudPage({ title, subtitle, label, queryKey, api, columns, fields, writePerm }) {
  const { can } = useAuth()
  const canWrite = can(writePerm)
  const { list, page, setPage, q, setQ, save, remove } = useCrud({ key: queryKey, api, label })
  const [editing, setEditing] = useState(null) // null | 'new' | row

  const submit = (body) =>
    save.mutate({ codigo: editing === 'new' ? null : editing.codigo, body }, { onSuccess: () => setEditing(null) })

  const del = (row) => {
    if (window.confirm(`Excluir ${label.toLowerCase()} ${row.codigo}?`)) remove.mutate(row.codigo)
  }

  return (
    <>
      <PageHead title={title} subtitle={subtitle}>
        <input className="search" placeholder="Buscar…" value={q} onChange={(e) => setQ(e.target.value)} />
        {canWrite && <Button onClick={() => setEditing('new')}>+ Novo</Button>}
      </PageHead>

      {list.isLoading ? <Loading /> : list.isError ? <ErrorBox error={list.error} /> : (
        <div className="card">
          {list.data.items.length === 0 ? <Empty /> : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>{columns.map((c) => <th key={c.key}>{c.label}</th>)}{canWrite && <th />}</tr>
                </thead>
                <tbody>
                  {list.data.items.map((row) => (
                    <tr key={row.codigo} className={row.ativo === false ? 'row-muted' : ''}>
                      {columns.map((c) => <td key={c.key}>{c.render ? c.render(row) : row[c.key] ?? '—'}</td>)}
                      {canWrite && (
                        <td className="row-actions">
                          <Button variant="ghost" onClick={() => setEditing(row)}>Editar</Button>
                          <Button variant="danger-ghost" onClick={() => del(row)}>Excluir</Button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <Pagination page={page} total={list.data.total} limit={PAGE_SIZE} onPage={setPage} />
        </div>
      )}

      {editing && (
        <FormModal
          title={editing === 'new' ? `Novo ${label.toLowerCase()}` : `Editar ${editing.codigo}`}
          fields={fields}
          initial={editing === 'new' ? null : editing}
          onSubmit={submit}
          onClose={() => setEditing(null)}
          busy={save.isPending}
        />
      )}
    </>
  )
}
