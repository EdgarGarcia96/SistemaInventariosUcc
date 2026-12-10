import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useApi, useDebounce } from '../api/useApi'
import { Cargando, ErrorCaja, Vacio, num, pesos } from '../components/ui'

/** Catálogo para la propietaria: crear, editar e inactivar productos (RF02). */
export default function Catalogo() {
  const [texto, setTexto] = useState('')
  const q = useDebounce(texto)
  const { datos, cargando, error, recargar } = useApi('/productos', { q, tamano: 100 })

  return (
    <div className="pila">
      <Link to="/productos/nuevo" className="btn btn-primario btn-bloque">+ Nuevo producto</Link>
      <div className="buscador">
        <input type="search" value={texto} onChange={(e) => setTexto(e.target.value)}
          placeholder="Buscar en el catálogo…" aria-label="Buscar en el catálogo" />
      </div>
      <ErrorCaja error={error} onReintentar={recargar} />
      {cargando && !datos && <Cargando />}
      {datos && <p className="nota">{datos.total} productos activos</p>}
      <ul className="lista">
        {(datos?.items || []).map((p) => (
          <li key={p.id}>
            <Link to={`/productos/${p.id}`} className="fila-catalogo">
              <span>
                <strong>{p.nombre}</strong>
                <small>{p.codigo} · {p.categoria} · mín. {num(p.stock_minimo)} {p.unidad}</small>
              </span>
              <span className="num">
                <strong>{pesos(p.precio_venta)}</strong>
                <small>{num(p.stock_total)} {p.unidad}</small>
              </span>
            </Link>
          </li>
        ))}
      </ul>
      {datos && !datos.items.length && <Vacio titulo="Sin productos con ese texto" />}
    </div>
  )
}
