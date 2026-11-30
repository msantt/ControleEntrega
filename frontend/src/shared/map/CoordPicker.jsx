// Mini-mapa para marcar um ponto com um clique (usado no cadastro de cliente). Lazy: só carrega o Leaflet quando abre.
import { CircleMarker, MapContainer, TileLayer, useMap, useMapEvents } from 'react-leaflet'
import { useEffect } from 'react'
import { BRASIL, TILE_ATTR, TILE_URL } from './leaflet'

function Clique({ onPick }) {
  useMapEvents({ click: (e) => onPick(Number(e.latlng.lat.toFixed(6)), Number(e.latlng.lng.toFixed(6))) })
  return null
}
function Centraliza({ ponto }) {
  const map = useMap()
  useEffect(() => { if (ponto) map.setView(ponto, Math.max(map.getZoom(), 12)) }, [ponto?.[0], ponto?.[1]]) // eslint-disable-line react-hooks/exhaustive-deps
  return null
}

export default function CoordPicker({ lat, lng, onPick }) {
  const ponto = Number.isFinite(lat) && Number.isFinite(lng) ? [lat, lng] : null
  return (
    <div className="map-picker">
      <MapContainer center={ponto ?? BRASIL.center} zoom={ponto ? 12 : BRASIL.zoom} scrollWheelZoom style={{ height: 260, width: '100%' }}>
        <TileLayer url={TILE_URL} attribution={TILE_ATTR} />
        <Clique onPick={onPick} />
        <Centraliza ponto={ponto} />
        {ponto && <CircleMarker center={ponto} radius={9} pathOptions={{ color: '#c2410c', fillColor: '#f97316', fillOpacity: 0.9 }} />}
      </MapContainer>
      <small className="muted">Clique no mapa para marcar o local do cliente.</small>
    </div>
  )
}
