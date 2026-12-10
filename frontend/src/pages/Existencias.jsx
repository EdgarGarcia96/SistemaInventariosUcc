import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { useApi, useDebounce } from '../api/useApi'
import { useAuth } from '../context/AuthContext'
import { Cargando, ErrorCaja, Estado, Vacio, num } from '../components/ui'

const FILTROS = [
  ['', 'Todos'],
  ['ok', 'OK'],
  ['bajo', 'Bajo'],
  ['agotado', 'Agotado'],
]

export default function Existencias() {
  const { usuario, sedes, catalogos } = useAuth()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const estado = params.get('estado') || ''
  const [texto, setTexto] = useState(params.get('q') || '')
  const [alcance, setAlcance] = useState(params.get('alcance') || 'mia')
  const [categoria, setCategoria] = useState('')
  const [tamano, setTamano] = useState(30)
  const q = useDebounce(texto)

  const { datos, cargando, error, recargar } = useApi('/existencias', {
    q, estado, categoria_id: categoria, tamano,
    sede_id: alcance === 'mia' ? usuario.sede_id : undefined,
  })

  const cambiarEstado = (e) => {
    const p = new URLSearchParams(params)
    if (e) p.set('estado', e)
    else p.delete('estado')
    setParams(p, { replace: true })
  }

  const resumen = datos?.resumen
  const conteo = (e) => (resumen ? (e ? resumen[e] : resumen.ok + resumen.bajo + resumen.agotado) : null)

  return (
    <div className="pila">
      <div className="buscador">
        <input
          type="search"
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
          placeholder="Buscar por nombre o código…"
          aria-label="Buscar producto"
        />
      </div>

      <div className="fila-controles">
        <div className="segmentado segmentado-sm" role="group" aria-label="Estado calculado para">
          <button aria-pressed={alcance === 'mia'} onClick={() => setAlcance('mia')}>Mi sede</button>
          <button aria-pressed={alcance === 'todas'} onClick={() => setAlcance('todas')}>Ambas</button>
        </div>
        <select value={categoria} onChange={(e) => setCategoria(e.target.value)} aria-label="Categoría">
          <option value="">Todas las categorías</option>
          {catalogos.categorias.map((c) => (
            <option key={c.id} value={c.id}>{c.nombre}</option>
          ))}
        </select>
      </div>

      <div className="filtros" role="group" aria-label="Filtrar por estado">
        {FILTROS.map(([valor, txt]) => (
          <button
            key={valor}
            className={`filtro ${valor ? `filtro-${valor}` : ''}`}
            aria-pressed={estado === valor}
            onClick={() => cambiarEstado(valor)}
          >
            {txt}
            {conteo(valor) !== null && <span className="filtro-n">{conteo(valor)}</span>}
          </button>
        ))}
      </div>

      <ErrorCaja error={error} onReintentar={recargar} />

      <div className="tabla-stock" role="table" aria-label="Existencias por sede">
        <div className="tabla-stock-cab" role="row">
          <span role="columnheader">Producto</span>
          {sedes.map((s) => (
            <span key={s.id} role="columnheader" className={`num ${s.id === usuario.sede_id ? 'mi-sede' : ''}`}>
              {s.nombre}
            </span>
          ))}
          <span role="columnheader">Estado</span>
        </div>
        {(datos?.items || []).map((p) => (
          <Link key={p.producto_id} to={`/productos/${p.producto_id}`} className="tabla-stock-fila" role="row">
            <span role="cell" className="prod">
              <strong>{p.nombre}</strong>
              <small>{p.codigo} · mín. {num(p.stock_minimo)} {p.unidad}</small>
            </span>
            {sedes.map((s) => (
              <span key={s.id} role="cell" className={`num ${s.id === usuario.sede_id ? 'mi-sede' : ''}`}>
                {num(p.por_sede[s.id])}
              </span>
            ))}
            <span role="cell"><Estado estado={p.estado} /></span>
          </Link>
        ))}
      </div>

      {cargando && <Cargando />}
      {datos && !datos.items.length && (
        <Vacio titulo="Sin resultados">Prueba con otra palabra, otro código o quita el filtro.</Vacio>
      )}
      {datos && datos.total > datos.items.length && (
        <button className="btn btn-secundario btn-bloque" onClick={() => setTamano(Math.min(100, tamano + 30))}>
          Ver más ({datos.total - datos.items.length} restantes)
        </button>
      )}

      <button className="fab" onClick={() => navigate('/movimientos/nuevo')}>
        + Movimiento
      </button>
    </div>
  )
}
