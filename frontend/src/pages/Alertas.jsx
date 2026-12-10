import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useApi } from '../api/useApi'
import RecepcionTraslado from '../components/RecepcionTraslado'
import { Cargando, ErrorCaja, Estado, Vacio, fecha, num } from '../components/ui'
import { useAuth } from '../context/AuthContext'

export default function Alertas() {
  const { usuario, puede, nombreSede } = useAuth()
  const navigate = useNavigate()
  const encargado = puede('encargado')
  const [alcance, setAlcance] = useState('mia')
  const sede = alcance === 'mia' ? usuario.sede_id : undefined

  // El encargado ve la cantidad sugerida para pedir; el auxiliar, lo que está bajo o agotado en su sede
  const alertas = useApi(encargado ? '/alertas/stock-bajo' : null, { sede_id: sede })
  const bajos = useApi(encargado ? null : '/existencias', { sede_id: usuario.sede_id, tamano: 100 })
  const transito = useApi('/movimientos', { estado: 'en_transito', sede_id: usuario.sede_id, tamano: 50 })
  const porRecibir = (transito.datos?.items || []).filter((m) => m.sede_destino_id === usuario.sede_id)
  const enviados = (transito.datos?.items || []).filter((m) => m.sede_origen_id === usuario.sede_id)

  return (
    <div className="pila">
      <section className="pila-sm">
        <h2 className="titulo-seccion">Traslados por recibir en {nombreSede(usuario.sede_id)}</h2>
        <ErrorCaja error={transito.error} onReintentar={transito.recargar} />
        {transito.cargando && !transito.datos && <Cargando />}
        {transito.datos && !porRecibir.length && <p className="nota">No hay traslados en camino hacia tu sede.</p>}
        {porRecibir.map((m) => (
          <div key={m.id} className="tarjeta pila-sm">
            <div>
              <strong>Desde {m.sede_origen}</strong>
              <p className="sub">Enviado por {m.usuario} · {fecha(m.creado_en)}{m.nota && ` · «${m.nota}»`}</p>
            </div>
            <ul className="lista-simple">
              {m.detalles.map((d) => <li key={d.producto_id}>{num(d.cantidad)} {d.unidad} · {d.nombre}</li>)}
            </ul>
            {encargado ? (
              <RecepcionTraslado mov={m} onListo={() => { transito.recargar(); alertas.recargar() }} />
            ) : (
              <p className="nota">El encargado de la sede confirma la recepción.</p>
            )}
          </div>
        ))}
        {enviados.length > 0 && (
          <p className="nota">
            {enviados.length} traslado(s) enviados desde tu sede siguen en camino. <Link to="/movimientos">Ver</Link>
          </p>
        )}
      </section>

      <section className="pila-sm">
        <div className="titulo-con-accion">
          <h2 className="titulo-seccion">Reposición</h2>
          {encargado && (
            <div className="segmentado segmentado-sm" role="group" aria-label="Sede">
              <button aria-pressed={alcance === 'mia'} onClick={() => setAlcance('mia')}>Mi sede</button>
              <button aria-pressed={alcance === 'todas'} onClick={() => setAlcance('todas')}>Ambas</button>
            </div>
          )}
        </div>

        {encargado && (
          <>
            <ErrorCaja error={alertas.error} onReintentar={alertas.recargar} />
            {alertas.cargando && !alertas.datos && <Cargando />}
            {alertas.datos && (
              <p className="nota">Productos en o bajo el mínimo. Se sugiere pedir hasta el doble del mínimo.</p>
            )}
            {alertas.datos?.items.map((a) => (
              <Link key={`${a.producto_id}-${a.sede_id}`} to={`/productos/${a.producto_id}`} className="tarjeta alerta-item">
                <div>
                  <strong>{a.nombre}</strong>
                  <small>{a.sede} · hay {num(a.cantidad)} de mínimo {num(a.stock_minimo)} {a.unidad}</small>
                  {a.disponible_otra_sede > 0 && (
                    <small className="sugerencia-traslado">
                      La otra sede puede trasladar hasta {num(a.disponible_otra_sede)} sin quedar bajo su mínimo
                    </small>
                  )}
                </div>
                <div className="alerta-item-der">
                  <Estado estado={a.estado} />
                  <span className="sugerido">Pedir {num(a.sugerido_pedir)}</span>
                </div>
              </Link>
            ))}
            {alertas.datos && !alertas.datos.items.length && <Vacio titulo="Todo en orden">Ningún producto está bajo su mínimo.</Vacio>}
          </>
        )}

        {!encargado && (
          <>
            {bajos.cargando && !bajos.datos && <Cargando />}
            {(bajos.datos?.items || []).filter((i) => i.estado !== 'ok').map((i) => (
              <Link key={i.producto_id} to={`/productos/${i.producto_id}`} className="tarjeta alerta-item">
                <div>
                  <strong>{i.nombre}</strong>
                  <small>hay {num(i.por_sede[usuario.sede_id])} de mínimo {num(i.stock_minimo)} {i.unidad}</small>
                </div>
                <Estado estado={i.estado} />
              </Link>
            ))}
            <p className="nota">Avísale al encargado para que gestione la compra o un traslado.</p>
          </>
        )}
      </section>

      {encargado && (
        <button className="fab" onClick={() => navigate('/movimientos/nuevo?tipo=entrada')}>+ Entrada</button>
      )}
    </div>
  )
}
