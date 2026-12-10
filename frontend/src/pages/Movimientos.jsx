import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { descartarConflicto, suscribirCola } from '../api/cola'
import { useApi } from '../api/useApi'
import RecepcionTraslado from '../components/RecepcionTraslado'
import { Cargando, ErrorCaja, ESTADO_MOV, TIPOS, Vacio, fecha, num, textoMotivo } from '../components/ui'
import { useAuth } from '../context/AuthContext'

export default function Movimientos() {
  const { usuario, puede } = useAuth()
  const navigate = useNavigate()
  const [tipo, setTipo] = useState('')
  const [alcance, setAlcance] = useState('mia')
  const [tamano, setTamano] = useState(20)
  const [abierto, setAbierto] = useState(null)
  const [cola, setCola] = useState({ pendientes: [], conflictos: [] })
  useEffect(() => suscribirCola(setCola), [])

  const { datos, cargando, error, recargar } = useApi('/movimientos', {
    tipo, tamano, sede_id: alcance === 'mia' ? usuario.sede_id : undefined,
  })

  return (
    <div className="pila">
      {cola.pendientes.length > 0 && (
        <div className="alerta alerta-aviso">
          <strong>{cola.pendientes.length} movimiento(s) guardados en el celular</strong>
          <ul className="lista-simple">
            {cola.pendientes.map((p) => <li key={p.movimiento.uuid_cliente}>{p.resumen} · {fecha(p.encolado_en)}</li>)}
          </ul>
          <p className="nota">Se enviarán solos cuando vuelva la conexión.</p>
        </div>
      )}
      {cola.conflictos.map((c) => (
        <div key={c.movimiento.uuid_cliente} className="alerta alerta-error">
          <strong>Rechazado al sincronizar: {c.resumen}</strong>
          <p>{c.error}</p>
          <button className="btn btn-secundario btn-sm" onClick={() => descartarConflicto(c.movimiento.uuid_cliente)}>
            Entendido, descartar
          </button>
        </div>
      ))}

      <div className="fila-controles">
        <div className="segmentado segmentado-sm" role="group" aria-label="Sede">
          <button aria-pressed={alcance === 'mia'} onClick={() => setAlcance('mia')}>Mi sede</button>
          <button aria-pressed={alcance === 'todas'} onClick={() => setAlcance('todas')}>Ambas</button>
        </div>
        <select value={tipo} onChange={(e) => setTipo(e.target.value)} aria-label="Tipo de movimiento">
          <option value="">Todos los tipos</option>
          {Object.entries(TIPOS).map(([t, v]) => <option key={t} value={t}>{v.texto}</option>)}
        </select>
      </div>

      <ErrorCaja error={error} onReintentar={recargar} />
      <ul className="lista">
        {(datos?.items || []).map((m) => {
          const porRecibir = m.estado === 'en_transito' && m.sede_destino_id === usuario.sede_id
          const puedeRecibir = porRecibir && puede('encargado')
          return (
            <li key={m.id} className="mov">
              <button className="mov-cab" onClick={() => setAbierto(abierto === m.id ? null : m.id)} aria-expanded={abierto === m.id}>
                <span className={`chip chip-${m.tipo}`}>{TIPOS[m.tipo].texto}</span>
                <span className="mov-cuerpo">
                  <strong>
                    {m.detalles.length === 1
                      ? `${num(m.detalles[0].cantidad)} ${m.detalles[0].unidad} · ${m.detalles[0].nombre}`
                      : `${m.detalles.length} productos`}
                  </strong>
                  <small>
                    {m.tipo === 'traslado'
                      ? `${m.sede_origen} → ${m.sede_destino}`
                      : m.sede_destino || m.sede_origen}{' '}
                    · {m.usuario} · {fecha(m.creado_en)}
                  </small>
                </span>
                {m.tipo === 'traslado' && (
                  <span className={`estado-mov estado-mov-${m.estado}`}>{ESTADO_MOV[m.estado]}</span>
                )}
              </button>
              {(abierto === m.id || puedeRecibir) && (
                <div className="mov-detalle">
                  <p className="nota">
                    N.º {m.id} · {textoMotivo(m.motivo)}
                    {m.proveedor && ` · ${m.proveedor}`}
                    {m.nota && ` · «${m.nota}»`}
                    {m.recibido_por && ` · recibió ${m.recibido_por} el ${fecha(m.recibido_en)}`}
                  </p>
                  <ul className="lista-simple">
                    {m.detalles.map((d) => (
                      <li key={d.producto_id}>
                        <Link to={`/productos/${d.producto_id}`}>{d.nombre}</Link>:{' '}
                        {m.tipo === 'ajuste' ? (d.signo > 0 ? '+' : '−') : ''}{num(d.cantidad)} {d.unidad}
                        {d.cantidad_recibida !== null && d.cantidad_recibida < d.cantidad &&
                          ` (llegaron ${num(d.cantidad_recibida)})`}
                      </li>
                    ))}
                  </ul>
                  {puedeRecibir && <RecepcionTraslado mov={m} onListo={recargar} />}
                  {porRecibir && !puede('encargado') && (
                    <p className="nota">El encargado de tu sede debe confirmar lo que llegó.</p>
                  )}
                </div>
              )}
            </li>
          )
        })}
      </ul>
      {cargando && <Cargando />}
      {datos && !datos.items.length && <Vacio titulo="Aún no hay movimientos con este filtro" />}
      {datos && datos.total > datos.items.length && (
        <button className="btn btn-secundario btn-bloque" onClick={() => setTamano(Math.min(100, tamano + 20))}>
          Ver más
        </button>
      )}

      <button className="fab" onClick={() => navigate('/movimientos/nuevo')}>+ Movimiento</button>
    </div>
  )
}
