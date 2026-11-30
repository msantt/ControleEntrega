import { useState } from 'react'
import { Badge, Button, Empty, ErrorBox, Loading } from '../../shared/ui'
import { acessoApi } from './api'
import { useAcao, useSetores } from './useAcesso'

export default function SetoresTab() {
  const { data, isLoading, error } = useSetores()
  const [nome, setNome] = useState('')
  const criar = useAcao(() => acessoApi.setores.create(nome.trim()), 'Setor criado')
  const alternar = useAcao(({ id, ativo }) => acessoApi.setores.update(id, { ativo }))
  const excluir = useAcao((id) => acessoApi.setores.remove(id), 'Setor excluído')

  if (isLoading) return <Loading />
  if (error) return <ErrorBox error={error} />
  return (
    <>
      <form className="inline-form" onSubmit={(e) => { e.preventDefault(); criar.mutate(null, { onSuccess: () => setNome('') }) }}>
        <input placeholder="Nome do novo setor (ex.: Qualidade)" value={nome} onChange={(e) => setNome(e.target.value)} required minLength={2} />
        <Button busy={criar.isPending} type="submit">+ Adicionar setor</Button>
      </form>
      <div className="card">
        {data.length === 0 ? <Empty>Nenhum setor.</Empty> : (
          <table>
            <thead><tr><th>Setor</th><th>Situação</th><th /></tr></thead>
            <tbody>
              {data.map((s) => (
                <tr key={s.id} className={s.ativo ? '' : 'row-muted'}>
                  <td><b>{s.nome}</b></td>
                  <td><Badge tone={s.ativo ? 'green' : 'gray'}>{s.ativo ? 'Ativo' : 'Inativo'}</Badge></td>
                  <td className="row-actions">
                    <Button variant="ghost" onClick={() => alternar.mutate({ id: s.id, ativo: !s.ativo })}>{s.ativo ? 'Desativar' : 'Ativar'}</Button>
                    <Button variant="danger-ghost" onClick={() => window.confirm(`Excluir o setor ${s.nome}?`) && excluir.mutate(s.id)}>Excluir</Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  )
}
