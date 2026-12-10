import { useState } from 'react'
import { api } from '../api/client'
import { useToast } from '../context/ToastContext'
import { num } from './ui'

/** Confirmar lo que llegó de un traslado. Si llegó menos, queda registrada la diferencia. */
export default function RecepcionTraslado({ mov, onListo }) {
  const toast = useToast()
  const [abierto, setAbierto] = useState(false)
  const [recibido, setRecibido] = useState(() =>
    Object.fromEntries(mov.detalles.map((d) => [d.producto_id, String(d.cantidad)])),
  )
  const [nota, setNota] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState('')

  const invalido = mov.detalles.some((d) => {
    const v = Number(String(recibido[d.producto_id]).replace(',', '.'))
    return recibido[d.producto_id] === '' || Number.isNaN(v) || v < 0 || v > d.cantidad
  })

  async function confirmar() {
    setEnviando(true)
    setError('')
    try {
      const r = await api(`/movimientos/${mov.id}/recepcion`, {
        method: 'PUT',
        body: {
          nota: nota || undefined,
          detalles: mov.detalles.map((d) => ({
            producto_id: d.producto_id,
            cantidad_recibida: Number(String(recibido[d.producto_id]).replace(',', '.')),
          })),
        },
      })
      toast(
        r.diferencias.length
          ? `Recepción confirmada con ${r.diferencias.length} diferencia(s) registradas para revisión.`
          : 'Recepción confirmada: llegó completo y ya está sumado al stock.',
        { tipo: r.diferencias.length ? 'aviso' : 'ok' },
      )
      onListo?.()
    } catch (e) {
      setError(e.sinConexion ? 'Sin conexión. La recepción se confirma cuando vuelva la señal.' : e.message)
    } finally {
      setEnviando(false)
    }
  }

  if (!abierto)
    return (
      <button className="btn btn-primario btn-sm" onClick={() => setAbierto(true)}>
        Confirmar recepción
      </button>
    )

  return (
    <div className="recepcion">
      <p className="nota">Escribe lo que realmente llegó. Si es menos de lo enviado, la diferencia queda registrada.</p>
      {mov.detalles.map((d) => (
        <label key={d.producto_id} className="campo">
          <span>{d.nombre} (enviado: {num(d.cantidad)} {d.unidad})</span>
          <div className="campo-unidad">
            <input
              inputMode="decimal"
              value={recibido[d.producto_id]}
              onChange={(e) => setRecibido({ ...recibido, [d.producto_id]: e.target.value.replace(/[^0-9.,]/g, '') })}
            />
            <span>{d.unidad}</span>
          </div>
        </label>
      ))}
      <label className="campo">
        <span>Nota (opcional)</span>
        <input value={nota} onChange={(e) => setNota(e.target.value)} placeholder="Ej.: un bulto llegó roto" />
      </label>
      {error && <div className="alerta alerta-error" role="alert">{error}</div>}
      <div className="acciones-linea">
        <button className="btn btn-secundario btn-sm" onClick={() => setAbierto(false)} disabled={enviando}>Cancelar</button>
        <button className="btn btn-primario btn-sm" onClick={confirmar} disabled={enviando || invalido}>
          {enviando ? 'Confirmando…' : 'Confirmar'}
        </button>
      </div>
    </div>
  )
}
