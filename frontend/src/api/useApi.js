import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from './client'

/**
 * Consulta GET con estados de carga y error. Vuelve a consultar cuando cambian la ruta o los filtros.
 * Devuelve { datos, cargando, error, recargar }.
 */
export function useApi(ruta, query) {
  const [estado, setEstado] = useState({ datos: null, cargando: !!ruta, error: null })
  const clave = ruta ? ruta + JSON.stringify(query || {}) : null
  const ultimo = useRef(null)

  const cargar = useCallback(async () => {
    if (!ruta) return
    ultimo.current?.abort()
    const ctrl = new AbortController()
    ultimo.current = ctrl
    setEstado((e) => ({ ...e, cargando: true, error: null }))
    try {
      const datos = await api(ruta, { query, signal: ctrl.signal })
      if (!ctrl.signal.aborted) setEstado({ datos, cargando: false, error: null })
    } catch (error) {
      if (error.name !== 'AbortError') setEstado((e) => ({ ...e, cargando: false, error }))
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [clave])

  useEffect(() => {
    cargar()
    return () => ultimo.current?.abort()
  }, [cargar])

  // Al volver la conexión o al sincronizar la cola, los datos se actualizan solos
  useEffect(() => {
    window.addEventListener('online', cargar)
    window.addEventListener('inventario:sincronizado', cargar)
    return () => {
      window.removeEventListener('online', cargar)
      window.removeEventListener('inventario:sincronizado', cargar)
    }
  }, [cargar])

  return { ...estado, recargar: cargar }
}

/** Retrasa un valor (p. ej. lo que se escribe en el buscador) para no consultar en cada tecla. */
export function useDebounce(valor, ms = 300) {
  const [v, setV] = useState(valor)
  useEffect(() => {
    const t = setTimeout(() => setV(valor), ms)
    return () => clearTimeout(t)
  }, [valor, ms])
  return v
}
