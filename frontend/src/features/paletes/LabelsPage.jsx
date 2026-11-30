// Etiquetas imprimíveis: o QR contém SÓ o código do palete (ex.: 45123-9981-003).
import { useQuery } from '@tanstack/react-query'
import { QRCodeSVG } from 'qrcode.react'
import { Link, useParams } from 'react-router-dom'
import { fmtNum } from '../../shared/format'
import { Button, Empty, ErrorBox, Loading, PageHead } from '../../shared/ui'
import { paletesApi } from './api'

export default function LabelsPage() {
  const { nf } = useParams()
  const { data, isLoading, error } = useQuery({ queryKey: ['paletes-nf', nf], queryFn: () => paletesApi.daNf(nf) })
  const ativos = (data ?? []).filter((p) => p.status !== 'CANCELADO')

  return (
    <>
      <PageHead title={`Etiquetas • NF ${nf}`} subtitle="Cole uma etiqueta em cada palete antes de separar">
        <Link to={ativos[0] ? `/pedidos/${ativos[0].pedido_numero}` : '/pedidos'}><Button variant="ghost">← Voltar</Button></Link>
        <Button onClick={() => window.print()} disabled={!ativos.length}>🖨 Imprimir</Button>
      </PageHead>
      {isLoading ? <Loading /> : error ? <ErrorBox error={error} /> : !ativos.length ? <Empty>Nenhum palete gerado para esta NF.</Empty> : (
        <div className="labels">
          {ativos.map((p) => (
            <div className="label" key={p.codigo}>
              <QRCodeSVG value={p.codigo} size={132} level="M" />
              <div className="label-info">
                <div className="label-code">{p.codigo}</div>
                <div className="label-line"><b>{p.cliente_nome}</b></div>
                <div className="label-line">Pedido {p.pedido_numero} • NF {p.nf}</div>
                <div className="label-big">Palete {p.sequencia}/{p.total_paletes}</div>
                <div className="label-line"><b>{fmtNum(p.quantidade)} un.</b></div>
              </div>
            </div>
          ))}
        </div>
      )}
    </>
  )
}
