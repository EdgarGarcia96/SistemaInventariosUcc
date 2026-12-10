import { Link, useNavigate } from 'react-router-dom'
import { useApi } from '../api/useApi'
import { useAuth } from '../context/AuthContext'
import { Cargando, ErrorCaja, ESTADO_MOV, TIPOS, fecha, num } from '../components/ui'

const ACCESOS = [
  { tipo: 'entrada', texto: 'Entrada', ayuda: 'Llegó mercancía' },
  { tipo: 'salida', texto: 'Salida', ayuda: 'Venta o merma' },
  { tipo: 'traslado', texto: 'Traslado', ayuda: 'A la otra sede' },
  { tipo: 'ajuste', texto: 'Ajuste', ayuda: 'Tras un conteo', rol: 'encargado' },
]

export default function Inicio() {
  const { usuario, puede, nombreSede } = useAuth()
  const navigate = useNavigate()
  const sede = usuario.sede_id
  const stock = useApi('/existencias', { sede_id: sede, tamano: 1 })
  const transito = useApi('/movimientos', { estado: 'en_transito', sede_id: sede, tamano: 50 })
  const ultimos = useApi('/movimientos', { sede_id: sede, tamano: 5 })

  const porRecibir = (transito.datos?.items || []).filter((m) => m.sede_destino_id === sede)
  const resumen = stock.datos?.resumen

  return (
    <div className="pila">
      <section className="contadores" aria-label="Resumen de la sede">
        <Link to="/existencias?estado=bajo" className="contador contador-bajo">
          <strong>{resumen ? resumen.bajo : '–'}</strong>
          <span>Bajo el mínimo</span>
        </Link>
        <Link to="/existencias?estado=agotado" className="contador contador-agotado">
          <strong>{resumen ? resumen.agotado : '–'}</strong>
          <span>Agotados</span>
        </Link>
        <Link to="/alertas" className="contador contador-transito">
          <strong>{transito.datos ? porRecibir.length : '–'}</strong>
          <span>Por recibir</span>
        </Link>
      </section>
      <ErrorCaja error={stock.error} onReintentar={stock.recargar} />

      <section>
        <h2 className="titulo-seccion">Registrar</h2>
        <div className="accesos">
          {ACCESOS.map((a) => {
            const permitido = !a.rol || puede(a.rol)
            return (
              <button
                key={a.tipo}
                className={`acceso acceso-${a.tipo}`}
                disabled={!permitido}
                title={permitido ? '' : 'Solo el encargado o el propietario registran ajustes'}
                onClick={() => navigate(`/movimientos/nuevo?tipo=${a.tipo}`)}
              >
                <span className="acceso-signo" aria-hidden="true">{TIPOS[a.tipo].signo}</span>
                <strong>{a.texto}</strong>
                <small>{permitido ? a.ayuda : 'Requiere encargado'}</small>
              </button>
            )
          })}
        </div>
        {puede('propietario') && (
          <Link to="/productos" className="btn btn-secundario btn-bloque mt">
            Administrar catálogo de productos
          </Link>
        )}
      </section>

      <section>
        <div className="titulo-con-accion">
          <h2 className="titulo-seccion">Últimos movimientos en {nombreSede(sede)}</h2>
          <Link to="/movimientos">Ver todos</Link>
        </div>
        {ultimos.cargando && !ultimos.datos && <Cargando />}
        <ul className="lista">
          {(ultimos.datos?.items || []).map((m) => (
            <li key={m.id} className="fila-mov">
              <span className={`chip chip-${m.tipo}`}>{TIPOS[m.tipo].texto}</span>
              <div className="fila-mov-cuerpo">
                <strong>
                  {m.detalles.length === 1
                    ? `${num(m.detalles[0].cantidad)} ${m.detalles[0].unidad} · ${m.detalles[0].nombre}`
                    : `${m.detalles.length} productos`}
                </strong>
                <small>
                  {m.usuario} · {fecha(m.creado_en)}
                  {m.tipo === 'traslado' && ` · ${ESTADO_MOV[m.estado]}`}
                </small>
              </div>
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}
