// Config comum dos mapas. Tiles do OpenStreetMap (gratuito, exige a atribuição abaixo; para uso pesado/produção
// troque por um provedor próprio — só mudar TILE_URL).
import 'leaflet/dist/leaflet.css'

export const TILE_URL = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
export const TILE_ATTR = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
export const BRASIL = { center: [-14.2, -51.9], zoom: 4 }
