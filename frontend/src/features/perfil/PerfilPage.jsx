// VIEW "Meu perfil": tudo o que é DA PESSOA logada (e do PC que ela está usando).
//   Meus dados · Preferências (o "save") · Sessões (onde estou logado) · Minha atividade · Este computador
import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { PAINEIS } from '../../app/paineis'
import { estePc } from '../../shared/estePc'
import { STATUS_PALETE, AUDIT_ACOES, fmtDateTime, fmtDay, fmtNum, tempoRelativo } from '../../shared/format'
import { useInstalarApp } from '../../shared/hooks/useInstalarApp'
import { Badge, Button, Empty, ErrorBox, Field, Loading, PageHead } from '../../shared/ui'
import { useToast } from '../../shared/ui/Toast'
import AlterarSenhaModal from '../auth/AlterarSenhaModal'
import { useAuth } from '../auth/AuthContext'
import { useMinhaAtividade, useSessoes } from './usePerfil'

const iniciais = (nome) => nome.split(' ').filter(Boolean).slice(0, 2).map((p) => p[0]).join('').toUpperCase()

function MeusDados() {
  const { user } = useAuth()
  const [senha, setSenha] = useState(false)
  return (
    <div className="card">
      <div className="perfil-head">
        <div className="avatar avatar-lg" aria-hidden>{iniciais(user.nome)}</div>
        <div>
          <h3>{user.nome}</h3>
          <div className="muted">{user.email}</div>
          <div style={{ marginTop: 6 }}>
            {user.is_admin ? <Badge tone="indigo">Administrador</Badge>
              : user.cargo ? <Badge tone="blue">{user.cargo.nome} • {user.cargo.setor} • nível {user.cargo.nivel}</Badge>
                : <Badge tone="amber">Sem cargo</Badge>}
          </div>
        </div>
      </div>
      <div className="kv">
        <div><span>Último login</span><b>{fmtDateTime(user.ultimo_login_em)}</b></div>
        <div><span>Permissões</span><b>{user.permissoes.length}</b></div>
      </div>
      <h4>O que você pode fazer</h4>
      <div className="chips">{user.permissoes.map((p) => <span key={p} className="chip chip-static">{p}</span>)}</div>
      <p className="muted">Nome, email e cargo são alterados pelo administrador (Administração → Usuários).</p>
      <Button variant="ghost" onClick={() => setSenha(true)}>🔑 Alterar minha senha</Button>
      {senha && <AlterarSenhaModal onClose={() => setSenha(false)} />}
    </div>
  )
}

function Preferencias() {
  const { prefs, salvarPreferencias, can } = useAuth()
  const toast = useToast()
  // Só oferece como "página inicial" o que a pessoa pode abrir.
  const rotas = PAINEIS.flatMap((p) => p.itens).filter((i) => can(...i.perms))
  const salvar = (patch) => salvarPreferencias(patch).then(() => toast.ok('Preferência salva')).catch((e) => toast.error(e))
  const Seg = ({ campo, opcoes }) => (
    <div className="seg">
      {opcoes.map(([v, l]) => <button key={String(v)} type="button" className={prefs[campo] === v ? 'on' : ''} onClick={() => salvar({ [campo]: v })}>{l}</button>)}
    </div>
  )
  return (
    <div className="card">
      <p className="muted">Suas escolhas ficam salvas na sua conta: valem em <b>qualquer computador</b> em que você entrar.</p>
      <div className="pref-list">
        <div className="pref"><div><b>Tema</b><small>“Sistema” acompanha o modo claro/escuro do Windows.</small></div>
          <Seg campo="tema" opcoes={[['sistema', 'Sistema'], ['claro', 'Claro'], ['escuro', 'Escuro']]} /></div>
        <div className="pref"><div><b>Densidade</b><small>Compacta mostra mais linhas por tela.</small></div>
          <Seg campo="densidade" opcoes={[['confortavel', 'Confortável'], ['compacta', 'Compacta']]} /></div>
        <div className="pref"><div><b>Itens por página</b><small>Pedidos e cadastros.</small></div>
          <Seg campo="itens_por_pagina" opcoes={[[20, '20'], [50, '50'], [100, '100']]} /></div>
        <div className="pref"><div><b>Gráfico do dashboard</b><small>Período padrão ao abrir.</small></div>
          <Seg campo="dashboard_dias" opcoes={[[7, '7 dias'], [30, '30 dias']]} /></div>
        <div className="pref"><div><b>Página inicial</b><small>O que abre logo depois do login.</small></div>
          <select value={prefs.pagina_inicial ?? ''} onChange={(e) => salvar({ pagina_inicial: e.target.value || null })}>
            <option value="">Padrão (Dashboard)</option>
            {rotas.map((r) => <option key={r.to} value={r.to}>{r.label}</option>)}
          </select></div>
        <div className="pref"><div><b>Alerta sonoro</b><small>Bipe quando chega uma recusa ao vivo.</small></div>
          <label className="switch"><input type="checkbox" checked={prefs.som_alertas} onChange={(e) => salvar({ som_alertas: e.target.checked })} /><span /></label></div>
      </div>
    </div>
  )
}

function Sessoes() {
  const { lista, encerrar, encerrarOutras } = useSessoes()
  if (lista.isLoading) return <Loading />
  if (lista.isError) return <ErrorBox error={lista.error} />
  const outras = lista.data.filter((s) => !s.atual).length
  return (
    <div className="card">
      <div className="card-head">
        <p className="muted" style={{ margin: 0 }}>Onde sua conta está aberta agora. Não reconhece algum? Encerre e troque a senha.</p>
        <Button variant="ghost" disabled={!outras} busy={encerrarOutras.isPending} onClick={() => encerrarOutras.mutate()}>Sair de todos os outros ({outras})</Button>
      </div>
      <ul className="sessoes">
        {lista.data.map((s) => (
          <li key={s.id} className={s.atual ? 'atual' : ''}>
            <div className="sessao-ico" aria-hidden>{/Android|iPhone|iPad/.test(s.dispositivo || '') ? '📱' : '💻'}</div>
            <div className="sessao-info">
              <b>{s.dispositivo || 'Dispositivo'} {s.atual && <Badge tone="green">este dispositivo</Badge>}</b>
              <small>IP {s.ip || '—'} • entrou {fmtDateTime(s.criado_em)} • ativo {tempoRelativo(s.ultimo_uso_em)}</small>
            </div>
            {!s.atual && <Button variant="danger-ghost" busy={encerrar.isPending && encerrar.variables === s.id} onClick={() => encerrar.mutate(s.id)}>Encerrar</Button>}
          </li>
        ))}
      </ul>
    </div>
  )
}

function MinhaAtividade() {
  const [dias, setDias] = useState(30)
  const { data, isLoading, error } = useMinhaAtividade(dias)
  if (isLoading) return <Loading />
  if (error) return <ErrorBox error={error} />
  const porStatus = Object.entries(data.por_status).sort((a, b) => b[1] - a[1])
  return (
    <>
      <div className="cards">
        <div className="card stat-card"><div className="stat-icon">📟</div><span>Bipagens em {dias} dias</span><b>{fmtNum(data.total_bipagens)}</b></div>
        {porStatus.slice(0, 3).map(([st, n]) => (
          <div key={st} className="card stat-card"><span>{STATUS_PALETE[st]?.label ?? st}</span><b>{fmtNum(n)}</b></div>
        ))}
      </div>
      <div className="dash-grid">
        <div className="card">
          <div className="card-head">
            <h4>Minhas bipagens por dia</h4>
            <div className="seg">{[7, 30, 90].map((d) => <button key={d} className={d === dias ? 'on' : ''} onClick={() => setDias(d)}>{d} dias</button>)}</div>
          </div>
          <div className="chart">
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={data.por_dia.map((p) => ({ ...p, dia: fmtDay(p.dia) }))}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="dia" />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="bipagens" name="Bipagens" fill="#ff7a00" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
        <div className="card">
          <h4>Últimas leituras</h4>
          {!data.eventos.length ? <Empty>Nenhuma bipagem sua ainda.</Empty> : (
            <ul className="feed">
              {data.eventos.map((e, i) => (
                <li key={i}>
                  <code>{e.codigo}</code>
                  <span>{STATUS_PALETE[e.de_status]?.label ?? e.de_status} → <b>{STATUS_PALETE[e.para_status]?.label ?? e.para_status}</b></span>
                  <small>{fmtDateTime(e.criado_em)}{e.dispositivo ? ` • ${e.dispositivo}` : ''}</small>
                </li>
              ))}
            </ul>
          )}
          {data.acoes.length > 0 && (
            <>
              <h4>Minhas ações de administração</h4>
              <ul className="feed">
                {data.acoes.map((a, i) => (
                  <li key={i}><span>{AUDIT_ACOES[a.acao] ?? a.acao} • {a.alvo}</span><small>{fmtDateTime(a.criado_em)}</small></li>
                ))}
              </ul>
            </>
          )}
        </div>
      </div>
    </>
  )
}

function EsteComputador() {
  const toast = useToast()
  const [nome, setNome] = useState(estePc.nome())
  const { disponivel, instalado, instalar, seguro } = useInstalarApp()
  return (
    <div className="card">
      <h4>Nome deste computador</h4>
      <p className="muted">Fica guardado só <b>neste navegador</b> (é do aparelho, não da sua conta) e aparece na lista de sessões
        de quem entrar aqui — ex.: “PC Expedição 01”. Vale a partir do próximo login.</p>
      <form className="inline-form" onSubmit={(e) => { e.preventDefault(); estePc.definir(nome); toast.ok('Nome salvo neste computador') }}>
        <input value={nome} onChange={(e) => setNome(e.target.value)} placeholder="Ex.: PC Expedição 01" maxLength={80} />
        <Button type="submit">Salvar</Button>
      </form>
      <h4>Instalar o ControleEntrega</h4>
      {instalado ? <div className="ok-box">✔ Você já está usando o app instalado.</div>
        : disponivel ? <Button onClick={() => instalar().then((ok) => ok && toast.ok('Instalado! Procure o ícone na Área de Trabalho'))}>⬇ Instalar neste computador</Button>
          : <div className="warn-box">
              {seguro ? 'O navegador ainda não ofereceu a instalação (use Chrome ou Edge; se já instalou, abra pelo ícone).'
                : 'Instalação pelo navegador exige HTTPS. Neste PC, use o instalador: pasta instalador → Instalar-Cliente.bat (cria o atalho em modo app).'}
            </div>}
    </div>
  )
}

const ABAS = [
  { id: 'dados', label: 'Meus dados', View: MeusDados },
  { id: 'preferencias', label: 'Preferências', View: Preferencias },
  { id: 'sessoes', label: 'Sessões e dispositivos', View: Sessoes },
  { id: 'atividade', label: 'Minha atividade', View: MinhaAtividade },
  { id: 'pc', label: 'Este computador', View: EsteComputador },
]

export default function PerfilPage() {
  const { state } = useLocation()
  const [aba, setAba] = useState(state?.aba ?? 'dados')
  useEffect(() => { if (state?.aba) setAba(state.aba) }, [state])
  const { View } = ABAS.find((a) => a.id === aba)
  return (
    <>
      <PageHead title="Meu perfil" subtitle="Seus dados, suas preferências e onde sua conta está aberta" />
      <div className="tabs" role="tablist">
        {ABAS.map((a) => <button key={a.id} role="tab" aria-selected={a.id === aba} className={a.id === aba ? 'on' : ''} onClick={() => setAba(a.id)}>{a.label}</button>)}
      </div>
      <View />
    </>
  )
}
