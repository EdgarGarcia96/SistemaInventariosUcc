import { useState } from 'react'
import { useAuth } from '../context/AuthContext'

const DEMO = [
  ['laura@ferreteria.co', 'Auxiliar · Santa Librada'],
  ['andres@ferreteria.co', 'Encargado · Santa Librada'],
  ['jorge@ferreteria.co', 'Encargado · La Aurora'],
  ['rosa@ferreteria.co', 'Propietaria'],
]

export default function Login() {
  const { entrar, aviso } = useAuth()
  const [correo, setCorreo] = useState('')
  const [clave, setClave] = useState('')
  const [ver, setVer] = useState(false)
  const [error, setError] = useState('')
  const [cargando, setCargando] = useState(false)

  async function enviar(e) {
    e.preventDefault()
    setError('')
    setCargando(true)
    try {
      await entrar(correo, clave)
    } catch (err) {
      setError(err.sinConexion ? 'No hay conexión con el servidor. Revisa la señal e inténtalo de nuevo.' : err.message)
    } finally {
      setCargando(false)
    }
  }

  return (
    <div className="login">
      <div className="login-marca">
        <img src="/icono.svg" alt="" width="56" height="56" />
        <h1>Inventario Ferretería</h1>
        <p>Santa Librada · La Aurora</p>
      </div>

      <form className="tarjeta login-form" onSubmit={enviar} noValidate>
        {aviso && <div className="alerta alerta-info">{aviso}</div>}
        <label className="campo">
          <span>Correo</span>
          <input type="email" autoComplete="username" value={correo} required
            onChange={(e) => setCorreo(e.target.value)} placeholder="nombre@ferreteria.co" />
        </label>
        <label className="campo">
          <span>Contraseña</span>
          <div className="campo-con-boton">
            <input type={ver ? 'text' : 'password'} autoComplete="current-password" value={clave} required
              onChange={(e) => setClave(e.target.value)} />
            <button type="button" className="btn-texto" onClick={() => setVer(!ver)} aria-pressed={ver}>
              {ver ? 'Ocultar' : 'Mostrar'}
            </button>
          </div>
        </label>
        {error && <div className="alerta alerta-error" role="alert">{error}</div>}
        <button className="btn btn-primario btn-bloque" disabled={cargando || !correo || !clave}>
          {cargando ? 'Entrando…' : 'Entrar'}
        </button>
        {cargando && (
          <p className="nota">Si es la primera visita del día, el servidor puede tardar hasta un minuto en despertar.</p>
        )}
      </form>

      <details className="tarjeta demo">
        <summary>Usuarios de demostración</summary>
        <p className="nota">Contraseña para todos: <code>Ferreteria2026</code></p>
        <ul>
          {DEMO.map(([c, r]) => (
            <li key={c}>
              <button type="button" className="btn-texto" onClick={() => { setCorreo(c); setClave('Ferreteria2026') }}>
                {c}
              </button>
              <span>{r}</span>
            </li>
          ))}
        </ul>
      </details>
    </div>
  )
}
