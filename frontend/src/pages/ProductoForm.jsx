import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { api } from '../api/client'
import { Cargando, ErrorCaja } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'

const VACIO = { codigo: '', nombre: '', categoria_id: '', unidad_id: '', precio_venta: '', stock_minimo: '' }

/** Crear o editar un producto. El código no cambia después de creado y el stock solo cambia con movimientos. */
export default function ProductoForm() {
  const { id } = useParams()
  const editando = !!id
  const { catalogos } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const [f, setF] = useState(VACIO)
  const [cargando, setCargando] = useState(editando)
  const [errorCarga, setErrorCarga] = useState(null)
  const [errores, setErrores] = useState({})
  const [mensaje, setMensaje] = useState('')
  const [enviando, setEnviando] = useState(false)

  useEffect(() => {
    if (!editando) return
    api(`/productos/${id}`)
      .then((p) => setF({
        codigo: p.codigo, nombre: p.nombre, categoria_id: p.categoria_id, unidad_id: p.unidad_id,
        precio_venta: String(p.precio_venta), stock_minimo: String(p.stock_minimo),
      }))
      .catch(setErrorCarga)
      .finally(() => setCargando(false))
  }, [id, editando])

  const cambiar = (campo) => (e) => {
    setF({ ...f, [campo]: e.target.value })
    setErrores({ ...errores, [campo]: undefined })
  }

  function validar() {
    const e = {}
    if (!editando && !/^[A-Za-z0-9\-_.]+$/.test(f.codigo.trim())) e.codigo = 'Usa letras, números, guion o punto'
    if (f.nombre.trim().length < 2) e.nombre = 'Escribe el nombre del producto'
    if (!f.categoria_id) e.categoria_id = 'Elige una categoría'
    if (!f.unidad_id) e.unidad_id = 'Elige la unidad de medida'
    if (f.precio_venta === '' || Number(f.precio_venta) < 0) e.precio_venta = 'Precio inválido'
    if (f.stock_minimo === '' || Number(f.stock_minimo) < 0) e.stock_minimo = 'Mínimo inválido'
    setErrores(e)
    return !Object.keys(e).length
  }

  async function guardar(ev) {
    ev.preventDefault()
    setMensaje('')
    if (!validar()) return
    setEnviando(true)
    const cuerpo = {
      nombre: f.nombre.trim(), categoria_id: Number(f.categoria_id), unidad_id: Number(f.unidad_id),
      precio_venta: Number(f.precio_venta), stock_minimo: Number(String(f.stock_minimo).replace(',', '.')),
    }
    try {
      const p = editando
        ? await api(`/productos/${id}`, { method: 'PUT', body: cuerpo })
        : await api('/productos', { method: 'POST', body: { ...cuerpo, codigo: f.codigo.trim() } })
      toast(editando ? 'Producto actualizado.' : `Producto ${p.codigo} creado con existencia 0 en cada sede.`)
      navigate(`/productos/${p.id}`)
    } catch (e) {
      if (e.codigo === 'CODIGO_REPETIDO') setErrores({ codigo: e.message })
      else setMensaje(e.sinConexion ? 'Sin conexión: el catálogo solo se modifica en línea.' : e.message)
    } finally {
      setEnviando(false)
    }
  }

  if (cargando) return <Cargando />
  if (errorCarga) return <ErrorCaja error={errorCarga} />

  const campo = (nombre, etiqueta, input) => (
    <label className="campo">
      <span>{etiqueta}</span>
      {input}
      {errores[nombre] && <span className="error-campo">{errores[nombre]}</span>}
    </label>
  )

  return (
    <form className="pila tarjeta" onSubmit={guardar} noValidate>
      {campo('codigo', 'Código', (
        <input value={f.codigo} onChange={cambiar('codigo')} disabled={editando} maxLength={30}
          placeholder="Ej.: 20877" aria-invalid={!!errores.codigo} />
      ))}
      {editando && <p className="nota">El código no se cambia para no romper el historial.</p>}
      {campo('nombre', 'Nombre', (
        <input value={f.nombre} onChange={cambiar('nombre')} maxLength={120} placeholder="Ej.: Silicona transparente 280 ml"
          aria-invalid={!!errores.nombre} />
      ))}
      <div className="fila-2">
        {campo('categoria_id', 'Categoría', (
          <select value={f.categoria_id} onChange={cambiar('categoria_id')} aria-invalid={!!errores.categoria_id}>
            <option value="">Elegir…</option>
            {catalogos.categorias.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}
          </select>
        ))}
        {campo('unidad_id', 'Unidad de medida', (
          <select value={f.unidad_id} onChange={cambiar('unidad_id')} aria-invalid={!!errores.unidad_id}>
            <option value="">Elegir…</option>
            {catalogos.unidades.map((u) => (
              <option key={u.id} value={u.id}>{u.nombre}{u.admite_decimales ? ' (fraccionable)' : ''}</option>
            ))}
          </select>
        ))}
      </div>
      <div className="fila-2">
        {campo('precio_venta', 'Precio de venta ($)', (
          <input inputMode="numeric" value={f.precio_venta} onChange={cambiar('precio_venta')} aria-invalid={!!errores.precio_venta} />
        ))}
        {campo('stock_minimo', 'Stock mínimo', (
          <input inputMode="decimal" value={f.stock_minimo} onChange={cambiar('stock_minimo')} aria-invalid={!!errores.stock_minimo} />
        ))}
      </div>
      {mensaje && <div className="alerta alerta-error" role="alert">{mensaje}</div>}
      <button className="btn btn-primario btn-bloque" disabled={enviando}>
        {enviando ? 'Guardando…' : editando ? 'Guardar cambios' : 'Crear producto'}
      </button>
    </form>
  )
}
