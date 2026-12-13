// Cliente HTTP de la API. Usa fetch, agrega el token JWT y traduce los errores
// del backend ({"detail": {"codigo", "mensaje", ...}}) a una excepción con datos útiles.

// API en producción (Render). En local se usa localhost:8000; VITE_API_URL, si existe, manda sobre ambas.
const API_PRODUCCION = 'https://inventario-api-7iee.onrender.com'
const enLocal = ['localhost', '127.0.0.1'].includes(window.location.hostname)
export const API_URL = (import.meta.env.VITE_API_URL || (enLocal ? 'http://localhost:8000' : API_PRODUCCION)).replace(/\/$/, '')
const BASE = `${API_URL}/api/v1`
const CLAVE_SESION = 'inventario.sesion'

export class ApiError extends Error {
  constructor(status, detail) {
    super(detail?.mensaje || 'Ocurrió un error inesperado.')
    this.status = status
    this.codigo = detail?.codigo || 'ERROR'
    this.datos = detail || {}
  }
}

/** Error de red: no hubo respuesta del servidor (sin señal o servidor apagado). */
export class SinConexion extends Error {
  constructor() {
    super('No hay conexión con el servidor.')
    this.sinConexion = true
  }
}

export function leerSesion() {
  try {
    return JSON.parse(localStorage.getItem(CLAVE_SESION))
  } catch {
    return null
  }
}

export function guardarSesion(sesion) {
  if (sesion) localStorage.setItem(CLAVE_SESION, JSON.stringify(sesion))
  else localStorage.removeItem(CLAVE_SESION)
}

let alVencerSesion = () => {}
export function onSesionVencida(fn) {
  alVencerSesion = fn
}

// Avisa a la interfaz cuando una petición tarda (Render gratuito «duerme» el servidor)
const oyentesLentitud = new Set()
export function onLentitud(fn) {
  oyentesLentitud.add(fn)
  return () => oyentesLentitud.delete(fn)
}
let lentas = 0
const avisar = () => oyentesLentitud.forEach((fn) => fn(lentas > 0))

export async function api(ruta, { method = 'GET', body, query, signal } = {}) {
  const url = new URL(BASE + ruta)
  if (query) {
    Object.entries(query).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') url.searchParams.set(k, v)
    })
  }
  const headers = { Accept: 'application/json' }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  const sesion = leerSesion()
  if (sesion?.token) headers.Authorization = `Bearer ${sesion.token}`

  let marcada = false
  const temporizador = setTimeout(() => {
    marcada = true
    lentas++
    avisar()
  }, 4000)

  let res
  try {
    res = await fetch(url, { method, headers, body: body === undefined ? undefined : JSON.stringify(body), signal })
  } catch (e) {
    if (e.name === 'AbortError') throw e
    throw new SinConexion()
  } finally {
    clearTimeout(temporizador)
    if (marcada) {
      lentas--
      avisar()
    }
  }

  if (res.status === 204) return null
  const datos = await res.json().catch(() => null)
  if (!res.ok) {
    const detail = typeof datos?.detail === 'object' ? datos.detail : { mensaje: datos?.detail }
    if (res.status === 401 && ruta !== '/auth/login') alVencerSesion()
    throw new ApiError(res.status, detail)
  }
  return datos
}
