import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { api, guardarSesion, leerSesion, onSesionVencida } from '../api/client'

const AuthContext = createContext(null)
const NIVEL = { auxiliar: 1, encargado: 2, propietario: 3 }
const CLAVE_CATALOGOS = 'inventario.catalogos'

export function AuthProvider({ children }) {
  const [sesion, setSesion] = useState(leerSesion)
  const [catalogos, setCatalogos] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem(CLAVE_CATALOGOS)) || null
    } catch {
      return null
    }
  })
  const [aviso, setAviso] = useState('')

  const salir = useCallback((mensaje = '') => {
    guardarSesion(null)
    setSesion(null)
    setAviso(mensaje)
  }, [])

  useEffect(() => {
    onSesionVencida(() => salir('Tu sesión venció. Vuelve a iniciar sesión.'))
  }, [salir])

  // Sedes, categorías, unidades y proveedores: se guardan para usarlos sin conexión
  const cargarCatalogos = useCallback(async () => {
    try {
      const [sedes, categorias, unidades, proveedores] = await Promise.all(
        ['/sedes', '/categorias', '/unidades', '/proveedores'].map((r) => api(r)),
      )
      const datos = { sedes, categorias, unidades, proveedores }
      localStorage.setItem(CLAVE_CATALOGOS, JSON.stringify(datos))
      setCatalogos(datos)
    } catch {
      /* sin red: se usan los guardados */
    }
  }, [])

  useEffect(() => {
    if (sesion) cargarCatalogos()
  }, [sesion, cargarCatalogos])

  const entrar = useCallback(async (correo, clave) => {
    const r = await api('/auth/login', { method: 'POST', body: { correo, clave } })
    const nueva = { token: r.access_token, usuario: r.usuario, expira: Date.now() + r.expira_en * 1000 }
    guardarSesion(nueva)
    setAviso('')
    setSesion(nueva)
    return nueva
  }, [])

  const valor = useMemo(() => {
    const usuario = sesion?.usuario
    const sedes = catalogos?.sedes || []
    return {
      sesion,
      usuario,
      catalogos: catalogos || { sedes: [], categorias: [], unidades: [], proveedores: [] },
      sedes,
      otraSede: sedes.find((s) => s.id !== usuario?.sede_id),
      nombreSede: (id) => sedes.find((s) => s.id === Number(id))?.nombre || `Sede ${id}`,
      puede: (rol) => !!usuario && NIVEL[usuario.rol] >= NIVEL[rol],
      entrar,
      salir,
      aviso,
      recargarCatalogos: cargarCatalogos,
    }
  }, [sesion, catalogos, entrar, salir, aviso, cargarCatalogos])

  return <AuthContext.Provider value={valor}>{children}</AuthContext.Provider>
}

export const useAuth = () => useContext(AuthContext)
