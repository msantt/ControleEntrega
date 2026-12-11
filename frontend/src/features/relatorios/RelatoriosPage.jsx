// VIEW de relatórios. Cada aba = um relatório do backend (/relatorios/*), com
// os mesmos filtros na tela e no CSV (o que você vê é o que você baixa).
import { useState } from 'react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { STATUS_PALETE, fmtDateTime, fmtHoras, fmtMoeda, fmtNum, fmtPct } from '../../shared/format'
import { Badge, Button, Empty, ErrorBox, Field, Loading, PageHead } from '../../shared/ui'
import { useToast } from '../../shared/ui/Toast'
import { useAuth } from '../auth/AuthContext'
import { relatoriosApi } from './api'

// Datas no fuso LOCAL (toISOString usaria UTC: às 22h no Brasil "hoje" viraria amanhã).
const isoLocal = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
const hoje = () => isoLocal(new Date())
const diasAtras = (n) => { const d = new Date(); d.setDate(d.getDate() - n); return isoLocal(d) }

// Filtro de período compartilhado (atalhos: 7/30/90 dias e mês atual).
function Periodo({ valor, onChange }) {
  const mes = () => { const d = new Date(); return isoLocal(new Date(d.getFullYear(), d.getMonth(), 1)) }
  return (
    <div className="filtros">
      <Field label="De"><input type="date" value={valor.de} max={valor.ate} onChange={(e) => onChange({ ...valor, de: e.target.value })} /></Field>
      <Field label="Até"><input type="date" value={valor.ate} min={valor.de} onChange={(e) => onChange({ ...valor, ate: e.target.value })} /></Field>
      <div className="seg">
        {[[7, '7d'], [30, '30d'], [90, '90d']].map(([n, l]) => <button key={n} type="button" onClick={() => onChange({ ...valor, de: diasAtras(n - 1), ate: hoje() })}>{l}</button>)}
        <button type="button" onClick={() => onChange({ ...valor, de: mes(), ate: hoje() })}>Mês</button>
      </div>
    </div>
  )
}

function useRelatorio(chave, fn, params) {
  return useQuery({ queryKey: ['relatorio', chave, params], queryFn: () => fn(params), placeholderData: keepPreviousData })
}

function BotaoCsv({ rota, params }) {
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  const baixar = async () => {
    setBusy(true)
    try { await relatoriosApi.csv(rota, params) } catch (e) { toast.error(e) } finally { setBusy(false) }
  }
  return <Button variant="ghost" busy={busy} onClick={baixar}>⬇ Baixar CSV</Button>
}

function Tabela({ colunas, linhas, vazio = 'Nada no período.' }) {
  if (!linhas.length) return <Empty>{vazio}</Empty>
  return (
    <div className="table-wrap">
      <table>
        <thead><tr>{colunas.map((c) => <th key={c.t} className={c.num ? 'num' : ''}>{c.t}</th>)}</tr></thead>
        <tbody>{linhas.map((l, i) => <tr key={i}>{colunas.map((c) => <td key={c.t} className={c.num ? 'num' : ''}>{c.v(l)}</td>)}</tr>)}</tbody>
      </table>
    </div>
  )
}

const Totais = ({ itens }) => (
  <div className="cards">{itens.map(([l, v]) => <div key={l} className="card stat-card"><span>{l}</span><b>{v}</b></div>)}</div>
)

function Faturamento() {
  const [f, setF] = useState({ de: diasAtras(29), ate: hoje(), agrupar: 'nf', status: '' })
  const r = useRelatorio('faturamento', relatoriosApi.faturamento, f)
  return (
    <>
      <div className="card">
        <div className="card-head wrap">
          <Periodo valor={f} onChange={setF} />
          <div className="filtros">
            <Field label="Agrupar por"><select value={f.agrupar} onChange={(e) => setF({ ...f, agrupar: e.target.value })}>
              <option value="nf">NF</option><option value="cliente">Cliente</option><option value="dia">Dia</option></select></Field>
            <Field label="Situação"><select value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}>
              <option value="">Todas</option><option value="ATIVA">Ativas</option><option value="CANCELADA">Canceladas</option></select></Field>
            <BotaoCsv rota="faturamento" params={f} />
          </div>
        </div>
      </div>
      {r.isLoading ? <Loading /> : r.isError ? <ErrorBox error={r.error} /> : (
        <>
          <Totais itens={[['NFs', fmtNum(r.data.totais.quantidade_nfs)], ['Valor faturado', fmtMoeda(r.data.totais.valor_total)],
            ['Unidades faturadas', fmtNum(r.data.totais.faturado_total)], ['Entregues', fmtNum(r.data.totais.entregues)],
            ['Recusadas', fmtNum(r.data.totais.recusados)], ['NFs canceladas', fmtNum(r.data.totais.canceladas)]]} />
          <div className="card">
            <Tabela linhas={r.data.linhas} colunas={[
              { t: f.agrupar === 'nf' ? 'NF' : f.agrupar === 'cliente' ? 'Cliente' : 'Dia', v: (l) => f.agrupar === 'cliente' ? l.cliente_nome : l.grupo },
              ...(f.agrupar === 'nf' ? [{ t: 'Pedido', v: (l) => l.pedido }, { t: 'Cliente', v: (l) => l.cliente_nome }, { t: 'Emissão', v: (l) => l.emitido_em?.split('-').reverse().join('/') }] : [{ t: 'NFs', num: true, v: (l) => l.quantidade_nfs }]),
              { t: 'Faturado', num: true, v: (l) => fmtNum(l.faturado) },
              { t: 'Paletizado', num: true, v: (l) => fmtNum(l.paletizado) },
              { t: 'Entregue', num: true, v: (l) => fmtNum(l.entregue) },
              { t: 'Recusado', num: true, v: (l) => fmtNum(l.recusado) },
              { t: 'Valor', num: true, v: (l) => fmtMoeda(l.valor) },
              ...(f.agrupar === 'nf' ? [{ t: 'Situação', v: (l) => <Badge tone={l.status === 'CANCELADA' ? 'gray' : 'green'}>{l.status === 'CANCELADA' ? 'Cancelada' : 'Ativa'}</Badge> }] : []),
            ]} />
          </div>
        </>
      )}
    </>
  )
}

function Entregas() {
  const [f, setF] = useState({ de: diasAtras(29), ate: hoje() })
  const r = useRelatorio('entregas', relatoriosApi.entregas, f)
  return (
    <>
      <div className="card"><div className="card-head wrap"><Periodo valor={f} onChange={setF} /><BotaoCsv rota="entregas" params={f} /></div></div>
      {r.isLoading ? <Loading /> : r.isError ? <ErrorBox error={r.error} /> : (
        <>
          <Totais itens={[['Paletes entregues', fmtNum(r.data.total_entregues)], ['Paletes recusados', fmtNum(r.data.total_recusados)],
            ['Unidades entregues', fmtNum(r.data.unidades_entregues)]]} />
          <div className="card">
            <Tabela linhas={r.data.linhas} vazio="Nenhuma entrega no período." colunas={[
              { t: 'Entregador', v: (l) => <><b>{l.entregador_nome}</b> <small className="muted">{l.entregador_codigo}</small></> },
              { t: 'Carregados', num: true, v: (l) => fmtNum(l.carregados) },
              { t: 'Entregues', num: true, v: (l) => fmtNum(l.entregues) },
              { t: 'Recusados', num: true, v: (l) => fmtNum(l.recusados) },
              { t: 'Unidades', num: true, v: (l) => fmtNum(l.unidades_entregues) },
              { t: 'Tempo médio de rota', num: true, v: (l) => fmtHoras(l.tempo_medio_horas) },
              { t: 'Taxa de recusa', num: true, v: (l) => <span className={l.taxa_recusa > 0.1 ? 'txt-red' : ''}>{fmtPct(l.taxa_recusa)}</span> },
            ]} />
          </div>
        </>
      )}
    </>
  )
}

function Parados() {
  const [f, setF] = useState({ horas: 24 })
  const r = useRelatorio('parados', relatoriosApi.parados, f)
  return (
    <>
      <div className="card"><div className="card-head wrap">
        <div className="filtros">
          <span className="muted">Sem movimentação há mais de</span>
          <div className="seg">{[4, 12, 24, 48, 72].map((h) => <button key={h} className={f.horas === h ? 'on' : ''} onClick={() => setF({ horas: h })}>{h}h</button>)}</div>
        </div>
        <BotaoCsv rota="paletes-parados" params={f} />
      </div></div>
      {r.isLoading ? <Loading /> : r.isError ? <ErrorBox error={r.error} /> : (
        <>
          <Totais itens={[['Paletes parados', fmtNum(r.data.total)], ...Object.entries(r.data.por_status).map(([st, n]) => [STATUS_PALETE[st]?.label ?? st, fmtNum(n)])]} />
          <div className="card">
            <Tabela linhas={r.data.linhas} vazio="Nenhum palete parado. 👌" colunas={[
              { t: 'Palete', v: (l) => <code>{l.codigo}</code> },
              { t: 'Status', v: (l) => <Badge tone={STATUS_PALETE[l.status]?.tone}>{STATUS_PALETE[l.status]?.label ?? l.status}</Badge> },
              { t: 'Cliente', v: (l) => l.cliente },
              { t: 'Pedido / NF', v: (l) => `${l.pedido} / ${l.nf}` },
              { t: 'Entregador', v: (l) => l.entregador ?? '—' },
              { t: 'Parado desde', v: (l) => fmtDateTime(l.parado_desde) },
              { t: 'Há', num: true, v: (l) => <b className={l.horas_parado > 48 ? 'txt-red' : ''}>{fmtHoras(l.horas_parado)}</b> },
            ]} />
          </div>
        </>
      )}
    </>
  )
}

const ETAPAS = ['SEPARADO', 'CARREGADO', 'EM_TRANSITO', 'ENTREGUE', 'RECUSADO', 'DEVOLVIDO']

function Produtividade() {
  const [f, setF] = useState({ de: diasAtras(6), ate: hoje() })
  const r = useRelatorio('produtividade', relatoriosApi.produtividade, f)
  return (
    <>
      <div className="card"><div className="card-head wrap"><Periodo valor={f} onChange={setF} /><BotaoCsv rota="produtividade" params={f} /></div></div>
      {r.isLoading ? <Loading /> : r.isError ? <ErrorBox error={r.error} /> : (
        <>
          <Totais itens={[['Bipagens no período', fmtNum(r.data.total_bipagens)], ['Pessoas', fmtNum(r.data.linhas.length)]]} />
          <div className="card">
            <Tabela linhas={r.data.linhas} vazio="Ninguém bipou no período." colunas={[
              { t: 'Pessoa', v: (l) => <b>{l.usuario_nome}</b> },
              { t: 'Total', num: true, v: (l) => <b>{fmtNum(l.total)}</b> },
              ...ETAPAS.map((e) => ({ t: STATUS_PALETE[e].label, num: true, v: (l) => fmtNum(l.por_status[e] ?? 0) })),
              { t: 'Aparelhos', v: (l) => l.dispositivos.join(', ') || '—' },
              { t: 'Última', v: (l) => fmtDateTime(l.ultima) },
            ]} />
          </div>
        </>
      )}
    </>
  )
}

export default function RelatoriosPage() {
  const { can } = useAuth()
  const abas = [
    can('pedidos:ver') && { id: 'faturamento', label: 'Faturamento', View: Faturamento },
    can('despacho:ver') && { id: 'entregas', label: 'Entregas por entregador', View: Entregas },
    can('paletes:ver') && { id: 'parados', label: 'Paletes parados', View: Parados },
    can('relatorios:equipe') && { id: 'produtividade', label: 'Produtividade da equipe', View: Produtividade },
  ].filter(Boolean)
  const [aba, setAba] = useState(abas[0]?.id)
  const atual = abas.find((a) => a.id === aba) ?? abas[0]
  if (!atual) return <Empty>Você não tem acesso a nenhum relatório.</Empty>
  return (
    <>
      <PageHead title="Relatórios" subtitle="Filtre o período, confira na tela e baixe em CSV para a planilha" />
      <div className="tabs" role="tablist">
        {abas.map((a) => <button key={a.id} role="tab" aria-selected={a.id === atual.id} className={a.id === atual.id ? 'on' : ''} onClick={() => setAba(a.id)}>{a.label}</button>)}
      </div>
      <atual.View />
    </>
  )
}
