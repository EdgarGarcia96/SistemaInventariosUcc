import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { api } from '../api/client'
import { encolar } from '../api/cola'
import BuscadorProducto from '../components/BuscadorProducto'
import { MOTIVOS, TIPOS, num, uuid } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'

const VERBO = { entrada: 'Entrada', salida: 'Salida', traslado: 'Traslado', ajuste: 'Ajuste' }

export default function RegistrarMovimiento() {
  const { usuario, sedes, otraSede, catalogos, puede, nombreSede } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const [params] = useSearchParams()

  const tipoInicial = params.get('tipo') && TIPOS[params.get('tipo')] ? params.get('tipo') : 'salida'
  const [tipo, setTipo] = useState(tipoInicial === 'ajuste' && !puede('encargado') ? 'salida' : tipoInicial)
  const [sedeId, setSedeId] = useState(usuario.sede_id) // sede propia (origen o destino de la entrada)
  const [destinoId, setDestinoId] = useState(otraSede?.id || '')
  const [proveedorId, setProveedorId] = useState('')
  const [motivo, setMotivo] = useState(MOTIVOS[tipoInicial][0][0])
  const [nota, setNota] = useState('')
  const [lineas, setLineas] = useState([]) // {producto, existencias, cantidad, costo}
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState(null)
  const [idCliente, setIdCliente] = useState(uuid) // mismo uuid en los reintentos → sin duplicados
  const refError = useRef(null)

  useEffect(() => {
    if (error) refError.current?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }, [error])

  useEffect(() => {
    if (!destinoId && otraSede) setDestinoId(otraSede.id)
  }, [otraSede, destinoId])

  // Producto precargado desde el detalle (?producto=12&cantidad=18)
  useEffect(() => {
    const pid = params.get('producto')
    if (pid) agregar({ id: Number(pid) }, params.get('cantidad') || '')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  function cambiarTipo(t) {
    setTipo(t)
    setMotivo(MOTIVOS[t][0][0])
    setError(null)
    if (t === 'traslado' && Number(destinoId) === Number(sedeId)) {
      setDestinoId(sedes.find((s) => s.id !== Number(sedeId))?.id || '')
    }
  }

  async function agregar(p, cantidad = '') {
    if (lineas.some((l) => l.producto.id === p.id)) return
    try {
      const detalle = await api(`/productos/${p.id}`)
      setLineas((ls) => [...ls, { producto: detalle, cantidad: String(cantidad), costo: '' }])
    } catch (e) {
      toast(e.sinConexion ? 'Sin conexión: no se pudo cargar el producto.' : e.message, { tipo: 'error' })
    }
  }

  const actualizar = (id, campo, valor) =>
    setLineas((ls) => ls.map((l) => (l.producto.id === id ? { ...l, [campo]: valor } : l)))
  const quitar = (id) => setLineas((ls) => ls.filter((l) => l.producto.id !== id))

  const stockEn = (l, sid) => l.producto.existencias.find((e) => e.sede_id === Number(sid))?.cantidad ?? 0

  // Validación en el cliente para dar retroalimentación inmediata (el servidor vuelve a validar todo).
  // El stock insuficiente es solo un aviso: la existencia pudo cambiar y quien decide es el servidor (409).
  const problemas = useMemo(
    () =>
      lineas.map((l) => {
        const v = l.cantidad === '' ? NaN : Number(String(l.cantidad).replace(',', '.'))
        const unidad = l.producto.unidad
        const error = (msg) => ({ msg, bloquea: true })
        if (Number.isNaN(v)) return error('Escribe la cantidad')
        if (tipo === 'ajuste' ? v < 0 : v <= 0) return error(tipo === 'ajuste' ? 'No puede ser negativa' : 'Debe ser mayor que cero')
        if (!unidad.admite_decimales && !Number.isInteger(v)) return error(`Se maneja por ${unidad.nombre.toLowerCase()} completo`)
        if (tipo === 'ajuste' && v === stockEn(l, sedeId)) return error('Igual a lo registrado: no hay diferencia')
        if ((tipo === 'salida' || tipo === 'traslado') && v > stockEn(l, sedeId))
          return { msg: `Según lo cargado, solo hay ${num(stockEn(l, sedeId))} ${unidad.codigo} en ${nombreSede(sedeId)}`, bloquea: false }
        return null
      }),
    [lineas, tipo, sedeId, nombreSede],
  )

  const faltaProveedor = tipo === 'entrada' && motivo === 'compra' && !proveedorId
  const listo = lineas.length > 0 && problemas.every((p) => !p?.bloquea) && !faltaProveedor && !enviando

  function cuerpo() {
    const n = (x) => Number(String(x).replace(',', '.'))
    return {
      uuid_cliente: idCliente,
      tipo,
      motivo,
      nota: nota.trim() || undefined,
      sede_origen_id: tipo === 'entrada' ? undefined : Number(sedeId),
      sede_destino_id: tipo === 'entrada' ? Number(sedeId) : tipo === 'traslado' ? Number(destinoId) : undefined,
      proveedor_id: tipo === 'entrada' && proveedorId ? Number(proveedorId) : undefined,
      detalles: lineas.map((l) =>
        tipo === 'ajuste'
          ? { producto_id: l.producto.id, cantidad_contada: n(l.cantidad) }
          : { producto_id: l.producto.id, cantidad: n(l.cantidad), costo_unitario: l.costo ? n(l.costo) : undefined },
      ),
    }
  }

  async function guardar(e) {
    e.preventDefault()
    if (!listo) return
    setEnviando(true)
    setError(null)
    const body = cuerpo()
    const resumen = `${VERBO[tipo]} · ${lineas.length === 1 ? lineas[0].producto.nombre : `${lineas.length} productos`}`
    try {
      const r = await api('/movimientos', { method: 'POST', body })
      const nuevo = r.existencias[0]
      toast(
        tipo === 'traslado'
          ? `Traslado enviado a ${nombreSede(destinoId)}. Queda «en tránsito» hasta que lo reciban.`
          : lineas.length === 1
            ? `${VERBO[tipo]} registrada. Nuevo stock en ${nombreSede(nuevo.sede_id)}: ${num(nuevo.cantidad)} ${lineas[0].producto.unidad.codigo}.`
            : `${VERBO[tipo]} registrada con ${lineas.length} productos.`,
      )
      setIdCliente(uuid())
      navigate(lineas.length === 1 ? `/productos/${lineas[0].producto.id}` : '/movimientos')
    } catch (err) {
      if (err.sinConexion) {
        encolar(body, resumen)
        toast('Sin conexión: el movimiento quedó guardado en el celular y se enviará al volver la señal.', {
          tipo: 'aviso', duracion: 7000,
        })
        setIdCliente(uuid())
        setLineas([])
      } else {
        setError(err)
      }
    } finally {
      setEnviando(false)
    }
  }

  const sedesPropias = puede('propietario') ? sedes : sedes.filter((s) => s.id === usuario.sede_id)

  return (
    <form className="pila" onSubmit={guardar} noValidate>
      <div className="segmentado" role="group" aria-label="Tipo de movimiento">
        {Object.keys(TIPOS).map((t) => (
          <button
            type="button"
            key={t}
            aria-pressed={tipo === t}
            disabled={t === 'ajuste' && !puede('encargado')}
            title={t === 'ajuste' && !puede('encargado') ? 'Solo el encargado o el propietario' : ''}
            onClick={() => cambiarTipo(t)}
          >
            {TIPOS[t].texto}
          </button>
        ))}
      </div>

      <div className="tarjeta pila-sm">
        <div className="fila-2">
          <label className="campo">
            <span>{tipo === 'entrada' ? 'Llega a' : 'Sale de'}</span>
            <select value={sedeId} onChange={(e) => setSedeId(Number(e.target.value))} disabled={sedesPropias.length < 2}>
              {sedesPropias.map((s) => <option key={s.id} value={s.id}>{s.nombre}</option>)}
            </select>
          </label>
          {tipo === 'traslado' ? (
            <label className="campo">
              <span>Va para</span>
              <select value={destinoId} onChange={(e) => setDestinoId(Number(e.target.value))}>
                {sedes.filter((s) => s.id !== Number(sedeId)).map((s) => (
                  <option key={s.id} value={s.id}>{s.nombre}</option>
                ))}
              </select>
            </label>
          ) : (
            <label className="campo">
              <span>Motivo</span>
              <select value={motivo} onChange={(e) => setMotivo(e.target.value)}>
                {MOTIVOS[tipo].map(([v, t]) => <option key={v} value={v}>{t}</option>)}
              </select>
            </label>
          )}
        </div>
        {tipo === 'traslado' && (
          <label className="campo">
            <span>Motivo</span>
            <select value={motivo} onChange={(e) => setMotivo(e.target.value)}>
              {MOTIVOS.traslado.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
            </select>
          </label>
        )}
        {tipo === 'entrada' && (
          <label className="campo">
            <span>Proveedor {motivo === 'compra' && <em className="req">(obligatorio)</em>}</span>
            <select value={proveedorId} onChange={(e) => setProveedorId(e.target.value)}>
              <option value="">Elegir proveedor…</option>
              {catalogos.proveedores.map((p) => <option key={p.id} value={p.id}>{p.nombre}</option>)}
            </select>
          </label>
        )}
      </div>

      {error && (
        <div ref={refError}>
          <ErrorMovimiento error={error} lineas={lineas} onAjustar={(...a) => { actualizar(...a); setError(null) }} />
        </div>
      )}

      <section className="pila-sm">
        <h2 className="titulo-seccion">
          {tipo === 'ajuste' ? 'Productos contados' : 'Productos'} {lineas.length > 0 && `(${lineas.length})`}
        </h2>
        {lineas.map((l, i) => {
          const u = l.producto.unidad
          const actual = stockEn(l, sedeId)
          const v = Number(String(l.cantidad).replace(',', '.'))
          return (
            <div key={l.producto.id} className={`linea ${problemas[i] && l.cantidad !== '' ? (problemas[i].bloquea ? 'linea-error' : 'linea-aviso') : ''}`}>
              <div className="linea-cab">
                <div>
                  <strong>{l.producto.nombre}</strong>
                  <small>
                    {l.producto.codigo} · {l.producto.existencias.map((e) => `${e.sede}: ${num(e.cantidad)}`).join(' · ')}
                  </small>
                </div>
                <button type="button" className="btn-texto" onClick={() => quitar(l.producto.id)} aria-label={`Quitar ${l.producto.nombre}`}>
                  Quitar
                </button>
              </div>
              <div className="fila-2">
                <label className="campo">
                  <span>{tipo === 'ajuste' ? `Contado (registrado: ${num(actual)})` : 'Cantidad'}</span>
                  <div className="campo-unidad">
                    <input
                      inputMode={u.admite_decimales ? 'decimal' : 'numeric'}
                      value={l.cantidad}
                      onChange={(e) => actualizar(l.producto.id, 'cantidad', e.target.value.replace(/[^0-9.,]/g, ''))}
                      aria-invalid={!!problemas[i]?.bloquea && l.cantidad !== ''}
                      placeholder={u.admite_decimales ? '0,0' : '0'}
                    />
                    <span>{u.codigo}</span>
                  </div>
                </label>
                {tipo === 'entrada' ? (
                  <label className="campo">
                    <span>Costo unitario (opcional)</span>
                    <input inputMode="numeric" value={l.costo} placeholder="$"
                      onChange={(e) => actualizar(l.producto.id, 'costo', e.target.value.replace(/[^0-9.]/g, ''))} />
                  </label>
                ) : (
                  <div className="campo campo-info">
                    <span>{tipo === 'ajuste' ? 'Diferencia' : 'Quedarían'}</span>
                    <strong>
                      {l.cantidad === '' || Number.isNaN(v)
                        ? '—'
                        : tipo === 'ajuste'
                          ? `${v - actual > 0 ? '+' : ''}${num(v - actual)} ${u.codigo}`
                          : actual - v < 0
                            ? <span className="negativo">No alcanza ({num(actual - v)})</span>
                            : `${num(actual - v)} ${u.codigo}`}
                    </strong>
                  </div>
                )}
              </div>
              {problemas[i] && l.cantidad !== '' && (
                <p className={problemas[i].bloquea ? 'error-campo' : 'aviso-campo'}>{problemas[i].msg}</p>
              )}
            </div>
          )
        })}
        <BuscadorProducto onElegir={(p) => agregar(p)} excluir={lineas.map((l) => l.producto.id)} autoFocus={!lineas.length} />
      </section>

      <label className="campo">
        <span>Nota (opcional)</span>
        <input value={nota} onChange={(e) => setNota(e.target.value)} maxLength={500}
          placeholder={tipo === 'ajuste' ? 'Ej.: conteo del sábado, estante 3' : 'Ej.: factura 1234'} />
      </label>

      <div className="pie-fijo">
        <button className="btn btn-primario btn-bloque" disabled={!listo}>
          {enviando ? 'Guardando…' : `Guardar ${VERBO[tipo].toLowerCase()}`}
        </button>
        {faltaProveedor && lineas.length > 0 && <p className="nota centro">Elige el proveedor para guardar.</p>}
      </div>
    </form>
  )
}

/** Error de negocio devuelto por la API, con salidas concretas cuando falta stock. */
function ErrorMovimiento({ error, lineas, onAjustar }) {
  const d = error.datos
  if (error.codigo === 'STOCK_INSUFICIENTE') {
    const linea = lineas.find((l) => l.producto.id === d.producto_id)
    return (
      <div className="alerta alerta-error" role="alert">
        <strong>Stock insuficiente</strong>
        <p>{error.message} No se registró nada.</p>
        <div className="acciones-alerta">
          {d.disponible > 0 && linea && (
            <button type="button" className="btn btn-secundario btn-sm" onClick={() => onAjustar(d.producto_id, 'cantidad', String(d.disponible))}>
              Ajustar a {num(d.disponible)}
            </button>
          )}
          {d.otra_sede?.cantidad > 0 && (
            <span className="nota">
              En {d.otra_sede.sede} hay {num(d.otra_sede.cantidad)}: pide al encargado de esa sede un traslado.{' '}
              <Link to={`/productos/${d.producto_id}`}>Ver producto</Link>
            </span>
          )}
        </div>
      </div>
    )
  }
  return (
    <div className="alerta alerta-error" role="alert">
      <strong>{error.status === 403 ? 'Sin permiso' : 'No se pudo guardar'}</strong>
      <p>{error.message}</p>
    </div>
  )
}
