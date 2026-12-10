// Cola de movimientos sin conexión (RNF02).
// Si no hay red al guardar, el movimiento se guarda en el celular con su uuid_cliente
// y se envía solo cuando vuelve la conexión. El backend es idempotente por uuid_cliente,
// así que reintentar nunca duplica un movimiento.
import { api } from './client'

const CLAVE = 'inventario.cola'
const CLAVE_CONFLICTOS = 'inventario.conflictos'
const oyentes = new Set()

const leer = (clave) => {
  try {
    return JSON.parse(localStorage.getItem(clave)) || []
  } catch {
    return []
  }
}
const escribir = (clave, valor) => localStorage.setItem(clave, JSON.stringify(valor))

export function estadoCola() {
  return { pendientes: leer(CLAVE), conflictos: leer(CLAVE_CONFLICTOS) }
}

function notificar() {
  const estado = estadoCola()
  oyentes.forEach((fn) => fn(estado))
}

export function suscribirCola(fn) {
  oyentes.add(fn)
  fn(estadoCola())
  return () => oyentes.delete(fn)
}

export function encolar(movimiento, resumen) {
  escribir(CLAVE, [...leer(CLAVE), { movimiento, resumen, encolado_en: new Date().toISOString() }])
  notificar()
}

export function descartarConflicto(uuid) {
  escribir(CLAVE_CONFLICTOS, leer(CLAVE_CONFLICTOS).filter((c) => c.movimiento.uuid_cliente !== uuid))
  notificar()
}

let sincronizando = false

/** Envía en orden los movimientos pendientes. Devuelve cuántos se enviaron. */
export async function sincronizar() {
  if (sincronizando || !navigator.onLine) return 0
  sincronizando = true
  let enviados = 0
  try {
    for (const item of leer(CLAVE)) {
      try {
        await api('/movimientos', { method: 'POST', body: item.movimiento })
        enviados++
      } catch (e) {
        if (e.sinConexion) break // sigue sin red: se intenta más tarde
        if (e.status === 401) break // sesión vencida: se reintenta tras iniciar sesión
        // El servidor lo rechazó (p. ej. otra sede vendió la última unidad): pasa a conflictos
        escribir(CLAVE_CONFLICTOS, [...leer(CLAVE_CONFLICTOS), { ...item, error: e.message, codigo: e.codigo }])
      }
      escribir(CLAVE, leer(CLAVE).filter((x) => x.movimiento.uuid_cliente !== item.movimiento.uuid_cliente))
      notificar()
    }
  } finally {
    sincronizando = false
    notificar()
  }
  if (enviados > 0) window.dispatchEvent(new Event('inventario:sincronizado'))
  return enviados
}
