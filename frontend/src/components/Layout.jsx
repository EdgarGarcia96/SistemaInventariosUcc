import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { onLentitud } from '../api/client'
import { sincronizar, suscribirCola } from '../api/cola'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'

const NAV = [
  { a: '/', texto: 'Inicio', icono: 'M4 11 12 4l8 7v8a1 1 0 0 1-1 1h-5v-6h-4v6H5a1 1 0 0 1-1-1z' },
  { a: '/movimientos', texto: 'Movimientos', icono: 'M7 7h13l-3-3M17 17H4l3 3' },
  { a: '/existencias', texto: 'Stock', icono: 'M4 7l8-4 8 4-8 4zM4 7v10l8 4 8-4V7M12 11v10' },
  { a: '/alertas', texto: 'Alertas', icono: 'M12 4a5 5 0 0 1 5 5v4l2 3H5l2-3V9a5 5 0 0 1 5-5zM10 19a2 2 0 0 0 4 0' },
]

const TITULOS = [
  [/^\/$/, 'Inicio'],
  [/^\/movimientos\/nuevo/, 'Registrar movimiento'],
  [/^\/movimientos/, 'Movimientos'],
  [/^\/existencias/, 'Existencias'],
  [/^\/productos\/nuevo/, 'Nuevo producto'],
  [/^\/productos\/\d+\/editar/, 'Editar producto'],
  [/^\/productos\/\d+/, 'Detalle de producto'],
  [/^\/productos/, 'Catálogo'],
  [/^\/alertas/, 'Alertas'],
]

function Icono({ d }) {
  return (
    <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.8"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={d} />
    </svg>
  )
}

export default function Layout() {
  const { usuario, nombreSede, salir } = useAuth()
  const toast = useToast()
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const [enLinea, setEnLinea] = useState(navigator.onLine)
  const [cola, setCola] = useState({ pendientes: [], conflictos: [] })
  const [lento, setLento] = useState(false)

  useEffect(() => suscribirCola(setCola), [])
  useEffect(() => onLentitud(setLento), [])

  useEffect(() => {
    const enviar = async () => {
      const n = await sincronizar()
      if (n > 0) toast(`Se enviaron ${n} movimiento(s) que estaban pendientes.`)
    }
    const on = () => {
      setEnLinea(true)
      enviar()
    }
    const off = () => setEnLinea(false)
    window.addEventListener('online', on)
    window.addEventListener('offline', off)
    enviar()
    const t = setInterval(enviar, 30000)
    return () => {
      window.removeEventListener('online', on)
      window.removeEventListener('offline', off)
      clearInterval(t)
    }
  }, [toast])

  const titulo = TITULOS.find(([re]) => re.test(pathname))?.[1] || ''
  const pendientes = cola.pendientes.length

  return (
    <div className="app">
      <header className="barra-superior">
        <div>
          <h1>{titulo}</h1>
          <p className="sub">
            {usuario.nombre} · {nombreSede(usuario.sede_id)} · <span className="rol">{usuario.rol}</span>
          </p>
        </div>
        <div className="barra-acciones">
          <span
            className={`conexion ${enLinea ? (pendientes ? 'conexion-pendiente' : 'conexion-ok') : 'conexion-off'}`}
            title={pendientes ? `${pendientes} movimiento(s) por enviar` : enLinea ? 'Conectado al servidor' : 'Sin conexión'}
          >
            <span className="punto" aria-hidden="true" />
            {enLinea ? (pendientes ? `${pendientes} por enviar` : 'En línea') : 'Sin conexión'}
          </span>
          <button className="btn-texto" onClick={() => { salir(); navigate('/') }}>
            Salir
          </button>
        </div>
      </header>

      {lento && (
        <div className="aviso-lento" role="status">
          El servidor está despertando (plan gratuito); la primera respuesta puede tardar hasta un minuto.
        </div>
      )}
      {cola.conflictos.length > 0 && pathname !== '/movimientos' && (
        <button className="aviso-conflicto" onClick={() => navigate('/movimientos')}>
          {cola.conflictos.length} movimiento(s) sin conexión fueron rechazados al sincronizar. Revisar →
        </button>
      )}

      <main className="contenido">
        <Outlet />
      </main>

      <nav className="barra-inferior" aria-label="Navegación principal">
        {NAV.map((n) => (
          <NavLink key={n.a} to={n.a} end={n.a === '/'} className={({ isActive }) => (isActive ? 'activo' : '')}>
            <Icono d={n.icono} />
            <span>{n.texto}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  )
}
