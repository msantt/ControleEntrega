// Mapa geográfico do despacho: um círculo por cliente, colorido pelo PIOR caso entre os paletes dele.
// O tempo real vem do LiveProvider (invalida ['despacho', ...]) -> este mapa se redesenha sozinho.
import { CircleMarker, MapContainer, Polyline, Popup, TileLayer, Tooltip, useMap } from 'react-leaflet'
import { useEffect, useMemo } from 'react'
import { STATUS_PALETE, fmtNum } from '../../shared/format'
import { useLive } from '../../shared/hooks/useLive'
import { BRASIL, TILE_ATTR, TILE_URL } from '../../shared/map/leaflet'

export const SITUACAO = {
  problema: { cor: '#dc2626', rotulo: 'Recusa / devolução' },
  em_rota: { cor: '#2563eb', rotulo: 'A caminho' },
  na_fabrica: { cor: '#d97706', rotulo: 'Ainda na fábrica' },
  entregue: { cor: '#16a34a', rotulo: 'Entregue' },
}

function Enquadra({ pontos }) {
  const map = useMap()
  const chave = pontos.map((p) => p.join(',')).join('|')
  useEffect(() => {
    if (pontos.length === 1) map.setView(pontos[0], 10)
    else if (pontos.length > 1) map.fitBounds(pontos, { padding: [40, 40], maxZoom: 11 })
  }, [chave]) // eslint-disable-line react-hooks/exhaustive-deps
  return null
}

export default function MapaGeo({ geo }) {
  const { flash } = useLive()
  const pontos = useMemo(
    () => [...geo.clientes.map((c) => [c.latitude, c.longitude]), ...(geo.fabrica ? [[geo.fabrica.latitude, geo.fabrica.longitude]] : [])],
    [geo],
  )
  const fab = geo.fabrica ? [geo.fabrica.latitude, geo.fabrica.longitude] : null
  return (
    <div className="geo-wrap">
      <div className="geo-map" data-testid="mapa-geo">
        <MapContainer center={BRASIL.center} zoom={BRASIL.zoom} scrollWheelZoom style={{ height: '100%', width: '100%' }}>
          <TileLayer url={TILE_URL} attribution={TILE_ATTR} />
          <Enquadra pontos={pontos} />
          {fab && (
            <CircleMarker center={fab} radius={11} pathOptions={{ color: '#111827', fillColor: '#111827', fillOpacity: 0.9 }}>
              <Tooltip permanent direction="top" offset={[0, -8]}>🏭 {geo.fabrica.nome}</Tooltip>
            </CircleMarker>
          )}
          {geo.clientes.map((c) => {
            const s = SITUACAO[c.situacao]
            const total = Object.values(c.contagem).reduce((a, b) => a + b, 0)
            return [
              fab && c.situacao === 'em_rota' && <Polyline key={`l${c.id}`} positions={[fab, [c.latitude, c.longitude]]} pathOptions={{ color: s.cor, weight: 2, dashArray: '6 8' }} />,
              <CircleMarker key={c.id} center={[c.latitude, c.longitude]} radius={Math.min(22, 9 + total)}
                pathOptions={{ color: s.cor, fillColor: s.cor, fillOpacity: 0.55, weight: flash.size ? 4 : 2 }}>
                <Tooltip direction="top">{c.nome} • {total} palete(s)</Tooltip>
                <Popup>
                  <b>{c.nome}</b><br />
                  {c.cidade ? `${c.cidade}${c.uf ? '/' + c.uf : ''}` : ''}<br />
                  <span style={{ color: s.cor, fontWeight: 700 }}>{s.rotulo}</span> • {fmtNum(c.quantidade)} un.
                  <ul className="geo-pop">
                    {Object.entries(c.contagem).map(([st, n]) => <li key={st}>{n} × {STATUS_PALETE[st]?.label ?? st}</li>)}
                  </ul>
                </Popup>
              </CircleMarker>,
            ]
          })}
        </MapContainer>
      </div>
      <aside className="geo-side">
        <h4>Legenda</h4>
        <ul className="geo-legend">
          {Object.values(SITUACAO).map((s) => <li key={s.rotulo}><i style={{ background: s.cor }} />{s.rotulo}</li>)}
          {geo.fabrica && <li><i style={{ background: '#111827' }} />Fábrica</li>}
        </ul>
        <small className="muted">Cada círculo é um cliente; a cor mostra o pior caso entre os paletes dele. Entregues aparecem por 7 dias.</small>
        {!geo.fabrica && <small className="muted">Dica: defina <code>FABRICA_LAT</code>/<code>FABRICA_LNG</code> no .env para ver a fábrica e as rotas.</small>}
        {geo.sem_localizacao.length > 0 && (
          <>
            <h4>Sem localização ({geo.sem_localizacao.length})</h4>
            <ul className="geo-sem">
              {geo.sem_localizacao.map((c) => <li key={c.id}>{c.nome} <small className="muted">{Object.values(c.contagem).reduce((a, b) => a + b, 0)} palete(s)</small></li>)}
            </ul>
            <small className="muted">Cadastre latitude/longitude do cliente (Cadastros → Clientes) para ele aparecer no mapa.</small>
          </>
        )}
      </aside>
    </div>
  )
}
