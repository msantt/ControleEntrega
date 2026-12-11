import { useEffect, useRef, useState } from 'react'
import { fmtDateTime } from '../../shared/format'
import { Badge, Button, Empty, ErrorBox, Field, Loading, Modal } from '../../shared/ui'
import { useToast } from '../../shared/ui/Toast'
import { useAuth } from '../auth/AuthContext'
import { acessoApi } from './api'
import { PermissoesPorUsuario } from './PermissoesMatrix'
import { useAcao, useCargos, useCatalogo, useUsuarioDetalhe, useUsuarios } from './useAcesso'

const STATUS = { ativo: ['green', 'Ativo'], pendente: ['amber', 'Convite pendente'], inativo: ['gray', 'Inativo'] }

function CargoSelect({ value, onChange, cargos, required }) {
  const porSetor = {}
  cargos.filter((c) => c.ativo && c.setor.ativo).forEach((c) => (porSetor[c.setor.nome] ||= []).push(c))
  return (
    <select value={value ?? ''} onChange={(e) => onChange(e.target.value ? Number(e.target.value) : null)} required={required}>
      <option value="">{required ? 'Selecione…' : '— sem cargo —'}</option>
      {Object.entries(porSetor).map(([setor, lista]) => (
        <optgroup key={setor} label={setor}>
          {lista.map((c) => <option key={c.id} value={c.id}>{c.nome} (nível {c.nivel})</option>)}
        </optgroup>
      ))}
    </select>
  )
}

// ---------- resultado do convite: mostra o link (modo dev) ou confirma o envio ----------
function ResultadoConvite({ res, onClose }) {
  const toast = useToast()
  const copiar = async () => {
    try { await navigator.clipboard.writeText(res.convite_link); toast.ok('Link copiado') } catch { toast.error('Não consegui copiar; selecione e copie manualmente') }
  }
  return (
    <Modal title="Convite criado" onClose={onClose}>
      <p><b>{res.usuario.nome}</b> ({res.usuario.email}) foi cadastrado(a). Ela(e) só consegue entrar depois de criar a senha pelo link.</p>
      {res.email_enviado
        ? <div className="ok-box">✔ Email enviado para {res.usuario.email}.</div>
        : <div className="error-box">O email NÃO foi enviado: {res.email_erro}. Use “Reenviar convite” depois de corrigir o servidor de email.</div>}
      {res.convite_link && (
        <>
          <div className="warn-box">
            <b>Modo de desenvolvimento:</b> o sistema não envia email de verdade. Copie o link abaixo e mande pela pessoa (WhatsApp, por exemplo).
            Ele vale por tempo limitado e só funciona uma vez.
          </div>
          <div className="link-box">
            <input readOnly value={res.convite_link} onFocus={(e) => e.target.select()} />
            <Button onClick={copiar}>Copiar</Button>
          </div>
        </>
      )}
      <div className="form-actions"><Button onClick={onClose}>Fechar</Button></div>
    </Modal>
  )
}

function ConviteModal({ cargos, onClose, onDone }) {
  const { user: eu } = useAuth()
  const [v, setV] = useState({ nome: '', email: '', cargo_id: null, is_admin: false })
  const convidar = useAcao(acessoApi.usuarios.convidar)
  const submit = (e) => {
    e.preventDefault()
    convidar.mutate({ ...v, nome: v.nome.trim(), email: v.email.trim() }, { onSuccess: onDone })
  }
  return (
    <Modal title="Convidar usuário" onClose={onClose}>
      <form className="form-grid" onSubmit={submit}>
        <Field label="Nome *"><input value={v.nome} onChange={(e) => setV({ ...v, nome: e.target.value })} required autoFocus /></Field>
        <Field label="Email *"><input type="email" value={v.email} onChange={(e) => setV({ ...v, email: e.target.value })} required /></Field>
        <div className="span-2">
          <Field label={`Cargo ${v.is_admin ? '(opcional para admin)' : '*'}`} hint="O cargo define as permissões padrão. Depois você pode ajustar por pessoa.">
            <CargoSelect value={v.cargo_id} onChange={(id) => setV({ ...v, cargo_id: id })} cargos={cargos} required={!v.is_admin} />
          </Field>
        </div>
        {eu.is_admin && (
          <label className="span-2 perm-check"><input type="checkbox" checked={v.is_admin} onChange={(e) => setV({ ...v, is_admin: e.target.checked })} /> Administrador (acesso total)</label>
        )}
        <div className="form-actions">
          <Button variant="ghost" type="button" onClick={onClose}>Cancelar</Button>
          <Button busy={convidar.isPending} type="submit">Enviar convite</Button>
        </div>
      </form>
    </Modal>
  )
}

// ---------- detalhe: dados + permissões individuais ----------
function UsuarioModal({ id, cargos, onClose, onConvite }) {
  const { user: eu } = useAuth()
  const { data: catalogo } = useCatalogo()
  const { data: d, isLoading, error } = useUsuarioDetalhe(id)
  const [dados, setDados] = useState(null)
  const [estado, setEstado] = useState(null)
  const iniciado = useRef(false)  // preenche o formulário UMA vez: salvar uma seção não apaga o que foi digitado na outra

  useEffect(() => {
    if (!d || iniciado.current) return
    iniciado.current = true
    setDados({ nome: d.nome, email: d.email, cargo_id: d.cargo?.id ?? null, ativo: d.ativo, is_admin: d.is_admin })
    setEstado(Object.fromEntries([...d.concedidas.map((k) => [k, 'liberar']), ...d.negadas.map((k) => [k, 'negar'])]))
  }, [d])

  const salvarDados = useAcao((body) => acessoApi.usuarios.update(id, body), 'Dados salvos')
  const salvarPerms = useAcao((body) => acessoApi.usuarios.setPermissoes(id, body), 'Permissões salvas — já valem para o usuário')
  const reenviar = useAcao(() => acessoApi.usuarios.reenviar(id), 'Convite reenviado')
  const encerrarSessoes = useAcao(() => acessoApi.usuarios.encerrarSessoes(id), (r) => r.message)

  if (isLoading || !dados || !catalogo || !estado) return <Modal title="Usuário" onClose={onClose}>{error ? <ErrorBox error={error} /> : <Loading />}</Modal>

  const concedidas = Object.keys(estado).filter((k) => estado[k] === 'liberar')
  const negadas = Object.keys(estado).filter((k) => estado[k] === 'negar')
  const [tone, label] = STATUS[d.status]
  const ehEu = eu.id === d.id

  return (
    <Modal title={d.nome} onClose={onClose} wide>
      <div className="kv">
        <div><span>Email</span><b>{d.email}</b></div>
        <div><span>Situação</span><Badge tone={tone}>{label}</Badge> {d.is_admin && <Badge tone="indigo">Admin</Badge>}</div>
        <div><span>Email verificado</span><b>{d.email_verificado_em ? fmtDateTime(d.email_verificado_em) : 'ainda não'}</b></div>
        <div><span>Nível</span><b>{d.nivel === 99 ? 'Admin' : d.nivel}</b></div>
      </div>
      {d.pendencias?.length > 0 && <div className="error-box">{d.pendencias.map((t) => <div key={t}>⚠ {t}</div>)}</div>}
      {ehEu && <div className="warn-box">Esta é a sua conta. Você não pode desativar a si mesmo nem remover o último administrador.</div>}

      <div className="section-box">
        <h4>Dados</h4>
        <form className="form-grid" onSubmit={(e) => { e.preventDefault(); const mudouEmail = dados.email.trim().toLowerCase() !== d.email
          salvarDados.mutate({ nome: dados.nome, cargo_id: dados.cargo_id, ativo: dados.ativo, ...(mudouEmail ? { email: dados.email } : {}), ...(eu.is_admin ? { is_admin: dados.is_admin } : {}) },
            // convite pendente foi pro email errado: reemite pro novo (o link antigo morre no servidor)
            { onSuccess: () => { if (mudouEmail && d.status === 'pendente') reenviar.mutate(null, { onSuccess: onConvite }) } }) }}>
          <Field label="Email (é o login)"><input type="email" value={dados.email} onChange={(e) => setDados({ ...dados, email: e.target.value })} required /></Field>
          {dados.email.trim().toLowerCase() !== d.email && (
            <div className="warn-box">
              {d.status === 'pendente' ? 'O convite será reenviado para o novo email e o link antigo deixa de funcionar.'
                : 'O login passa a ser o novo email (a senha continua a mesma). Links pendentes enviados ao email antigo deixam de funcionar. Avise a pessoa.'}
            </div>
          )}
          <Field label="Nome"><input value={dados.nome} onChange={(e) => setDados({ ...dados, nome: e.target.value })} required /></Field>
          <Field label="Cargo"><CargoSelect value={dados.cargo_id} onChange={(c) => setDados({ ...dados, cargo_id: c })} cargos={cargos} /></Field>
          <label className="perm-check"><input type="checkbox" checked={dados.ativo} onChange={(e) => setDados({ ...dados, ativo: e.target.checked })} /> Ativo (pode entrar no sistema)</label>
          {eu.is_admin && <label className="perm-check"><input type="checkbox" checked={dados.is_admin} onChange={(e) => setDados({ ...dados, is_admin: e.target.checked })} /> Administrador</label>}
          <div className="form-actions">
            {d.status === 'pendente' && <Button variant="ghost" type="button" busy={reenviar.isPending} onClick={() => reenviar.mutate(null, { onSuccess: onConvite })}>Reenviar convite</Button>}
            {d.status === 'ativo' && <Button variant="ghost" type="button" busy={encerrarSessoes.isPending}
              title="Desloga a pessoa de todos os computadores agora (não muda senha nem permissões)"
              onClick={() => window.confirm(`Deslogar ${d.nome} de todos os computadores?`) && encerrarSessoes.mutate()}>Encerrar sessões</Button>}
            <Button busy={salvarDados.isPending} type="submit">Salvar dados</Button>
          </div>
        </form>
      </div>

      <div className="section-box">
        <h4>Permissões individuais</h4>
        {d.is_admin ? <div className="ok-box">Administrador tem acesso a tudo. Não há o que ajustar aqui.</div> : (
          <>
            <p className="muted">O <b>cargo</b> dá o padrão. Aqui você abre exceções: <b>Liberar</b> dá algo que o cargo não dá; <b>Negar</b> tira algo que o cargo dá (negar sempre vence).</p>
            <PermissoesPorUsuario catalogo={catalogo} cargoPerms={new Set(d.permissoes_cargo)} estado={estado} nivel={d.nivel}
              onChange={(k, v) => setEstado((s) => ({ ...s, [k]: v }))} />
            <div className="form-actions" style={{ marginTop: 10 }}>
              <Button busy={salvarPerms.isPending} onClick={() => salvarPerms.mutate({ concedidas, negadas })}>Salvar permissões</Button>
            </div>
          </>
        )}
      </div>
    </Modal>
  )
}

export default function UsuariosTab() {
  const { list, q, setQ, status, setStatus } = useUsuarios()
  const cargos = useCargos()
  const [convidando, setConvidando] = useState(false)
  const [aberto, setAberto] = useState(null)
  const [resultado, setResultado] = useState(null)

  return (
    <>
      <div className="page-actions" style={{ marginBottom: 12 }}>
        <input className="search" placeholder="Buscar por nome ou email…" value={q} onChange={(e) => setQ(e.target.value)} />
        <select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">Todas as situações</option>
          <option value="ativo">Ativos</option>
          <option value="pendente">Convite pendente</option>
          <option value="inativo">Inativos</option>
        </select>
        <Button onClick={() => setConvidando(true)} disabled={!cargos.data}>+ Convidar usuário</Button>
      </div>

      {list.isLoading ? <Loading /> : list.isError ? <ErrorBox error={list.error} /> : (
        <div className="card">
          {list.data.items.length === 0 ? <Empty>Nenhum usuário encontrado.</Empty> : (
            <div className="table-wrap">
              <table>
                <thead><tr><th>Nome</th><th>Email</th><th>Cargo</th><th>Último login</th><th>Situação</th></tr></thead>
                <tbody>
                  {list.data.items.map((u) => {
                    const [tone, label] = STATUS[u.status]
                    return (
                      <tr key={u.id} className={`clickable ${u.ativo ? '' : 'row-muted'}`} onClick={() => setAberto(u.id)}>
                        <td><b>{u.nome}</b> {u.is_admin && <Badge tone="indigo">Admin</Badge>} {u.pendencias?.length > 0 && <span title={u.pendencias.join('\n')}>⚠️</span>}</td>
                        <td>{u.email}</td>
                        <td>{u.cargo ? `${u.cargo.nome} • ${u.cargo.setor} (nív. ${u.cargo.nivel})` : '—'}</td>
                        <td className="muted">{u.ultimo_login_em ? fmtDateTime(u.ultimo_login_em) : 'nunca'}</td>
                        <td><Badge tone={tone}>{label}</Badge></td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {convidando && cargos.data && (
        <ConviteModal cargos={cargos.data} onClose={() => setConvidando(false)} onDone={(r) => { setConvidando(false); setResultado(r) }} />
      )}
      {aberto && cargos.data && <UsuarioModal id={aberto} cargos={cargos.data} onClose={() => setAberto(null)} onConvite={setResultado} />}
      {resultado && <ResultadoConvite res={resultado} onClose={() => setResultado(null)} />}
    </>
  )
}
