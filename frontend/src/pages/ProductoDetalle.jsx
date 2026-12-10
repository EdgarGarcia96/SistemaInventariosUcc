import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api/client'
import { useApi } from '../api/useApi'
import { Cargando, ErrorCaja, Estado, ESTADO_MOV, TIPOS, fecha, num, pesos, textoMotivo } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'

export default function ProductoDetalle() {
  const { id } = useParams()
  const { usuario, puede } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const [sedeKardex, setSedeKardex] = useState(usuario.sede_id)
  const prod = useApi(`/productos/${id}`)
  const kardex = useApi('/movimientos/kardex', { producto_id: id, sede_id: sedeKardex, tamano: 30 })

  if (prod.cargando && !prod.datos) return <Cargando />
  if (prod.error && !prod.datos)
    return (
      <div className="pila">
        <ErrorCaja error={prod.error} onReintentar={prod.recargar} />
        <Link to="/existencias">← Volver a existencias</Link>
      </div>
    )

  const p = prod.datos
  const maximo = Math.max(...p.existencias.map((e) => e.cantidad), p.stock_minimo * 2, 1)
  const mia = p.existencias.find((e) => e.sede_id === usuario.sede_id)
  const otra = p.existencias.find((e) => e.sede_id !== usuario.sede_id)

  async function inactivar() {
    if (!window.confirm(`¿Inactivar «${p.nombre}»? Dejará de aparecer en búsquedas, pero su historial se conserva.`)) return
    try {
      await api(`/productos/${p.id}`, { method: 'DELETE' })
      toast('Producto inactivado.')
      navigate('/productos')
    } catch (e) {
      toast(e.message, { tipo: 'error', duracion: 7000 })
    }
  }

  return (
    <div className="pila con-pie">
      <section className="tarjeta">
        <p className="eyebrow">{p.categoria} · {p.codigo}</p>
        <h2 className="titulo-producto">{p.nombre}</h2>
        <p className="sub">
          {pesos(p.precio_venta)} por {p.unidad.nombre.toLowerCase()} · mínimo {num(p.stock_minimo)} {p.unidad.codigo}
          {p.unidad.admite_decimales && ' · se vende fraccionado'}
        </p>

        <div className="barras" aria-label="Existencias por sede">
          {p.existencias.map((e) => (
            <div key={e.sede_id} className="barra-sede">
              <div className="barra-etiqueta">
                <span>{e.sede}{e.sede_id === usuario.sede_id && ' (mi sede)'}</span>
                <span><strong>{num(e.cantidad)}</strong> {p.unidad.codigo} <Estado estado={e.estado} /></span>
              </div>
              <div className="barra" role="img" aria-label={`${num(e.cantidad)} de mínimo ${num(p.stock_minimo)}`}>
                <div className={`barra-relleno relleno-${e.estado}`} style={{ width: `${(e.cantidad / maximo) * 100}%` }} />
                <div className="barra-minimo" style={{ left: `${(p.stock_minimo / maximo) * 100}%` }} title="Stock mínimo" />
              </div>
            </div>
          ))}
          <p className="nota">La línea vertical marca el stock mínimo.</p>
        </div>

        {puede('propietario') && (
          <div className="acciones-linea">
            <Link to={`/productos/${p.id}/editar`} className="btn btn-secundario btn-sm">Editar</Link>
            <button className="btn btn-peligro btn-sm" onClick={inactivar}>Inactivar</button>
          </div>
        )}
      </section>

      <section>
        <div className="titulo-con-accion">
          <h2 className="titulo-seccion">Kardex</h2>
          <div className="segmentado segmentado-sm" role="group" aria-label="Sede del kardex">
            {p.existencias.map((e) => (
              <button key={e.sede_id} aria-pressed={sedeKardex === e.sede_id} onClick={() => setSedeKardex(e.sede_id)}>
                {e.sede}
              </button>
            ))}
          </div>
        </div>
        <ErrorCaja error={kardex.error} onReintentar={kardex.recargar} />
        {kardex.cargando && !kardex.datos && <Cargando />}
        {kardex.datos && (
          <div className="kardex" role="table" aria-label="Kardex">
            <div className="kardex-cab" role="row">
              <span role="columnheader">Movimiento</span>
              <span role="columnheader" className="num">Cant.</span>
              <span role="columnheader" className="num">Saldo</span>
            </div>
            {kardex.datos.items.map((f, i) => (
              <div key={`${f.id}-${i}`} className="kardex-fila" role="row">
                <span role="cell">
                  <strong>{f.detalle}</strong>
                  <small>
                    {fecha(f.fecha)} · {f.usuario} · {textoMotivo(f.motivo)}
                    {f.tipo === 'traslado' && f.estado === 'en_transito' && ` · ${ESTADO_MOV[f.estado]}`}
                  </small>
                </span>
                <span role="cell" className={`num ${f.cantidad < 0 ? 'negativo' : 'positivo'}`}>
                  {f.cantidad > 0 ? '+' : ''}{num(f.cantidad)}
                </span>
                <span role="cell" className="num"><strong>{num(f.saldo)}</strong></span>
              </div>
            ))}
            {!kardex.datos.items.length && <p className="nota">Sin movimientos en esta sede.</p>}
          </div>
        )}
      </section>

      <div className="pie-fijo pie-doble">
        <button
          className="btn btn-secundario"
          disabled={!mia || mia.cantidad <= 0}
          onClick={() => navigate(`/movimientos/nuevo?tipo=traslado&producto=${p.id}`)}
          title={otra ? `Enviar a ${otra.sede}` : ''}
        >
          {TIPOS.traslado.signo} Trasladar
        </button>
        <button className="btn btn-primario" onClick={() => navigate(`/movimientos/nuevo?tipo=salida&producto=${p.id}`)}>
          Registrar salida
        </button>
      </div>
    </div>
  )
}
