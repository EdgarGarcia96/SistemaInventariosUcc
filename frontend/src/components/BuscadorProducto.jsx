import { useState } from 'react'
import { useApi, useDebounce } from '../api/useApi'
import { num } from './ui'

/** Campo de búsqueda que lista productos activos y devuelve el elegido. */
export default function BuscadorProducto({ onElegir, excluir = [], autoFocus }) {
  const [texto, setTexto] = useState('')
  const q = useDebounce(texto, 250)
  const { datos, cargando } = useApi(q.length >= 2 ? '/productos' : null, { q, tamano: 8 })
  const items = (datos?.items || []).filter((p) => !excluir.includes(p.id))

  return (
    <div className="buscador-producto">
      <input
        type="search"
        value={texto}
        autoFocus={autoFocus}
        onChange={(e) => setTexto(e.target.value)}
        placeholder="Agregar producto: nombre o código"
        aria-label="Buscar producto para agregar"
      />
      {q.length >= 2 && (
        <ul className="sugerencias" role="listbox">
          {cargando && <li className="nota">Buscando…</li>}
          {!cargando && !items.length && <li className="nota">No hay productos con «{q}».</li>}
          {items.map((p) => (
            <li key={p.id}>
              <button
                type="button"
                role="option"
                onClick={() => {
                  onElegir(p)
                  setTexto('')
                }}
              >
                <strong>{p.nombre}</strong>
                <small>
                  {p.codigo} · {num(p.stock_total)} {p.unidad} en total
                </small>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
