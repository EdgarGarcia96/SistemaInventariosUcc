import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { useAuth } from './context/AuthContext'
import Alertas from './pages/Alertas'
import Catalogo from './pages/Catalogo'
import Existencias from './pages/Existencias'
import Inicio from './pages/Inicio'
import Login from './pages/Login'
import Movimientos from './pages/Movimientos'
import ProductoDetalle from './pages/ProductoDetalle'
import ProductoForm from './pages/ProductoForm'
import RegistrarMovimiento from './pages/RegistrarMovimiento'

function SoloRol({ rol, children }) {
  const { puede } = useAuth()
  return puede(rol) ? children : <Navigate to="/" replace />
}

export default function App() {
  const { sesion } = useAuth()
  if (!sesion) return <Login />

  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Inicio />} />
        <Route path="existencias" element={<Existencias />} />
        <Route path="movimientos" element={<Movimientos />} />
        <Route path="movimientos/nuevo" element={<RegistrarMovimiento />} />
        <Route path="alertas" element={<Alertas />} />
        <Route path="productos" element={<SoloRol rol="propietario"><Catalogo /></SoloRol>} />
        <Route path="productos/nuevo" element={<SoloRol rol="propietario"><ProductoForm /></SoloRol>} />
        <Route path="productos/:id" element={<ProductoDetalle />} />
        <Route path="productos/:id/editar" element={<SoloRol rol="propietario"><ProductoForm /></SoloRol>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
