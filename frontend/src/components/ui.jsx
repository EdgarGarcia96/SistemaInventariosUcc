// Piezas de interfaz reutilizadas en todas las pantallas.

const ETIQUETA = { ok: 'OK', bajo: 'Bajo', agotado: 'Agotado' }

/** Estado del inventario con texto y color a la vez (WCAG 1.4.1). */
export function Estado({ estado }) {
  return <span className={`estado estado-${estado}`}>{ETIQUETA[estado] || estado}</span>
}

export function Cargando({ texto = 'Cargando…' }) {
  return (
    <div className="cargando" role="status">
      <span className="spinner" aria-hidden="true" />
      {texto}
    </div>
  )
}

export function ErrorCaja({ error, onReintentar }) {
  if (!error) return null
  return (
    <div className="alerta alerta-error" role="alert">
      <strong>{error.sinConexion ? 'Sin conexión' : 'No se pudo completar'}</strong>
      <p>{error.sinConexion ? 'Revisa la señal; se muestran los datos que ya estaban cargados.' : error.message}</p>
      {onReintentar && (
        <button className="btn btn-secundario btn-sm" onClick={onReintentar}>
          Reintentar
        </button>
      )}
    </div>
  )
}

export function Vacio({ titulo, children }) {
  return (
    <div className="vacio">
      <strong>{titulo}</strong>
      {children && <p>{children}</p>}
    </div>
  )
}

const formatoNumero = new Intl.NumberFormat('es-CO', { maximumFractionDigits: 3 })
const formatoPesos = new Intl.NumberFormat('es-CO', { style: 'currency', currency: 'COP', maximumFractionDigits: 0 })
const formatoFecha = new Intl.DateTimeFormat('es-CO', {
  day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', timeZone: 'America/Bogota',
})

export const num = (n) => formatoNumero.format(Number(n) || 0)
export const pesos = (n) => formatoPesos.format(Number(n) || 0)
export const fecha = (iso) => (iso ? formatoFecha.format(new Date(iso)) : '')

export const TIPOS = {
  entrada: { texto: 'Entrada', signo: '+' },
  salida: { texto: 'Salida', signo: '−' },
  traslado: { texto: 'Traslado', signo: '⇄' },
  ajuste: { texto: 'Ajuste', signo: '±' },
}

export const MOTIVOS = {
  entrada: [['compra', 'Compra a proveedor'], ['devolucion_cliente', 'Devolución de cliente']],
  salida: [['venta', 'Venta'], ['merma', 'Merma o daño'], ['devolucion_proveedor', 'Devolución a proveedor'], ['consumo_interno', 'Consumo interno']],
  traslado: [['reposicion', 'Reposición de la otra sede'], ['pedido_cliente', 'Pedido de un cliente']],
  ajuste: [['conteo_fisico', 'Conteo físico'], ['dano', 'Producto dañado'], ['perdida', 'Pérdida'], ['error_registro', 'Error de registro']],
}
export const textoMotivo = (m) =>
  Object.values(MOTIVOS).flat().find(([v]) => v === m)?.[1] || (m === 'carga_inicial' ? 'Carga inicial' : m)

export const ESTADO_MOV = { aplicado: 'Aplicado', en_transito: 'En tránsito', recibido: 'Recibido', anulado: 'Anulado' }

export function uuid() {
  if (crypto.randomUUID) return crypto.randomUUID()
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0
    return (c === 'x' ? r : (r & 0x3) | 0x8).toString(16)
  })
}
