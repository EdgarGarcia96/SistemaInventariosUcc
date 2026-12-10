import { createContext, useCallback, useContext, useRef, useState } from 'react'

const ToastContext = createContext(null)

/** Mensajes breves de confirmación o error, anunciados también a lectores de pantalla. */
export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])
  const id = useRef(0)

  const cerrar = useCallback((tid) => setToasts((t) => t.filter((x) => x.id !== tid)), [])

  const mostrar = useCallback(
    (mensaje, { tipo = 'ok', accion, duracion = 4500 } = {}) => {
      const tid = ++id.current
      setToasts((t) => [...t.slice(-2), { id: tid, mensaje, tipo, accion }])
      setTimeout(() => cerrar(tid), duracion)
    },
    [cerrar],
  )

  return (
    <ToastContext.Provider value={mostrar}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className={`toast toast-${t.tipo}`}>
            <span>{t.mensaje}</span>
            {t.accion && (
              <button
                className="toast-accion"
                onClick={() => {
                  t.accion.fn()
                  cerrar(t.id)
                }}
              >
                {t.accion.texto}
              </button>
            )}
            <button className="toast-cerrar" aria-label="Cerrar mensaje" onClick={() => cerrar(t.id)}>
              ×
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}

export const useToast = () => useContext(ToastContext)
