import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { fmtDateTime } from '../../shared/format'
import { Badge, Button, Empty, ErrorBox, Field, Loading, Modal } from '../../shared/ui'
import { useToast } from '../../shared/ui/Toast'
import { dispositivosApi } from './api'

function TokenModal({ res, onClose }) {
  const toast = useToast()
  const copiar = async () => {
    try { await navigator.clipboard.writeText(res.token); toast.ok('Token copiado') } catch { toast.error('Não consegui copiar; selecione e copie manualmente') }
  }
  return (
    <Modal title={`Token de “${res.dispositivo.nome}”`} onClose={onClose}>
      <p><b>Guarde agora: este token não aparece de novo.</b> Digite/cole ele uma única vez no app Android do aparelho. Se perder, gere um novo (o antigo deixa de funcionar).</p>
      <div className="token-box">{res.token}</div>
      <div className="form-actions"><Button variant="ghost" onClick={copiar}>Copiar</Button><Button onClick={onClose}>Já guardei</Button></div>
    </Modal>
  )
}

export default function DispositivosTab() {
  const qc = useQueryClient()
  const toast = useToast()
  const [nome, setNome] = useState('')
  const [token, setToken] = useState(null)
  const list = useQuery({ queryKey: ['dispositivos'], queryFn: dispositivosApi.list })
  const refresh = () => qc.invalidateQueries({ queryKey: ['dispositivos'] })
  const act = (fn, after) => useMutation({ mutationFn: fn, onSuccess: (d) => { refresh(); after?.(d) }, onError: (e) => toast.error(e) })
  const criar = act(dispositivosApi.create, (r) => { setNome(''); setToken(r) })
  const alterar = act(({ id, body }) => dispositivosApi.update(id, body))
  const trocar = act(dispositivosApi.novoToken, (r) => setToken(r))
  const excluir = act(dispositivosApi.remove)

  return (
    <>
      <div className="card">
        <p className="muted">Só aparelhos cadastrados aqui conseguem registrar bipagem. O app Android envia o token do aparelho + o login do operador, então cada leitura fica registrada com <b>quem</b> e <b>em qual aparelho</b>.</p>
        <form className="page-actions" onSubmit={(e) => { e.preventDefault(); criar.mutate(nome.trim()) }}>
          <Field label="Novo dispositivo"><input value={nome} onChange={(e) => setNome(e.target.value)} placeholder="Ex.: Coletor Expedição 01" minLength={2} required /></Field>
          <Button busy={criar.isPending} type="submit">+ Cadastrar</Button>
        </form>
      </div>
      {list.isLoading ? <Loading /> : list.isError ? <ErrorBox error={list.error} /> : (
        <div className="card">
          {list.data.length === 0 ? <Empty>Nenhum dispositivo cadastrado: ninguém consegue bipar ainda.</Empty> : (
            <div className="table-wrap">
              <table>
                <thead><tr><th>Nome</th><th>Token</th><th>Último uso</th><th>Situação</th><th /></tr></thead>
                <tbody>
                  {list.data.map((d) => (
                    <tr key={d.id} className={d.ativo ? '' : 'row-muted'}>
                      <td><b>{d.nome}</b></td>
                      <td><code>{d.token_prefixo}…</code></td>
                      <td>{d.ultimo_uso_em ? fmtDateTime(d.ultimo_uso_em) : 'nunca'}</td>
                      <td><Badge tone={d.ativo ? 'green' : 'gray'}>{d.ativo ? 'Ativo' : 'Bloqueado'}</Badge></td>
                      <td style={{ whiteSpace: 'nowrap' }}>
                        <Button variant="ghost" onClick={() => alterar.mutate({ id: d.id, body: { ativo: !d.ativo } })}>{d.ativo ? 'Bloquear' : 'Ativar'}</Button>{' '}
                        <Button variant="ghost" onClick={() => window.confirm(`Gerar novo token para "${d.nome}"? O atual para de funcionar.`) && trocar.mutate(d.id)}>Novo token</Button>{' '}
                        <Button variant="ghost" onClick={() => window.confirm(`Excluir "${d.nome}"? As leituras antigas continuam no histórico.`) && excluir.mutate(d.id)}>Excluir</Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
      {token && <TokenModal res={token} onClose={() => setToken(null)} />}
    </>
  )
}
