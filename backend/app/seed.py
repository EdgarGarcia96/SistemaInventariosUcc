"""Datos de demostración: dos sedes, cuatro usuarios, 22 productos y un historial corto.

El stock inicial y el historial se cargan con el mismo servicio de movimientos que usa la
API, así el kardex de cada producto cuadra desde el primer día.

Ejecutar a mano:  python -m app.seed   (solo siembra si la base está vacía)
"""
import uuid
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_clave
from app.db import Base, SessionLocal, engine
from app.models import (
    Categoria,
    Existencia,
    Movimiento,
    Producto,
    Proveedor,
    Sede,
    UnidadMedida,
    Usuario,
    ahora,
)
from app.schemas import MovimientoIn, RecepcionIn
from app.services.inventario import recibir_traslado, registrar_movimiento

CLAVE_DEMO = "Ferreteria2026"

UNIDADES = [  # codigo, nombre, admite_decimales
    ("unidad", "Unidad", False), ("tubo", "Tubo", False), ("metro", "Metro", True),
    ("kg", "Kilogramo", True), ("galon", "Galón", True), ("bulto", "Bulto", False),
]
CATEGORIAS = ["Tubería", "Eléctricos", "Pinturas", "Tornillería", "Construcción", "Herramientas"]

# codigo, nombre, categoria, unidad, precio, minimo, costo, carga Santa Librada, carga La Aurora
PRODUCTOS = [
    ("10234", 'Tubo PVC sanitario 4" x 3 m', "Tubería", "tubo", 38500, 10, 29000, 26, 2),
    ("10240", 'Codo PVC sanitario 4" x 90°', "Tubería", "unidad", 6200, 15, 4100, 20, 22),
    ("10251", 'Tubo PVC presión 1/2" x 6 m', "Tubería", "tubo", 21000, 8, 15500, 12, 10),
    ("10260", "Soldadura líquida PVC 1/4 gal", "Tubería", "unidad", 32000, 4, 24000, 5, 6),
    ("20110", "Cable THHN 12 AWG", "Eléctricos", "metro", 3800, 50, 3100, 130, 75),
    ("20115", "Cable dúplex 2x14", "Eléctricos", "metro", 2900, 40, 2200, 80, 60),
    ("20130", "Toma doble con polo a tierra", "Eléctricos", "unidad", 8500, 10, 5600, 25, 14),
    ("20145", "Bombillo LED 9 W luz blanca", "Eléctricos", "unidad", 6500, 20, 3900, 50, 30),
    ("30020", "Pintura vinilo blanco tipo 1", "Pinturas", "galon", 62000, 6, 45000, 14, 9),
    ("30035", "Esmalte sintético negro", "Pinturas", "galon", 78000, 3, 56000, 4, 5),
    ("30050", 'Rodillo de felpa 9"', "Pinturas", "unidad", 12500, 5, 8000, 11, 6),
    ("30061", "Thinner corriente", "Pinturas", "galon", 28000, 4, 19000, 2, 6),
    ("40010", 'Puntilla 2" con cabeza', "Tornillería", "kg", 9800, 10, 7000, 23, 15),
    ("40022", 'Tornillo drywall 6 x 1"', "Tornillería", "unidad", 150, 600, 80, 1500, 800),
    ("40031", 'Chazo plástico 1/4"', "Tornillería", "unidad", 100, 300, 50, 450, 400),
    ("50001", "Cemento gris uso general 50 kg", "Construcción", "bulto", 34500, 15, 29000, 35, 16),
    ("50010", "Arena de peña (bulto)", "Construcción", "bulto", 6500, 20, 4000, 15, 40),
    ("20877", "Silicona transparente 280 ml", "Construcción", "unidad", 14900, 6, 9800, 6, 0),
    ("50030", "Impermeabilizante para techos", "Construcción", "galon", 89000, 2, 65000, 3, 0),
    ("60010", "Flexómetro 5 m", "Herramientas", "unidad", 18000, 4, 11000, 7, 5),
    ("60020", "Martillo de uña 16 oz", "Herramientas", "unidad", 26000, 3, 17000, 4, 3),
    ("60030", 'Disco de corte metal 4 1/2"', "Herramientas", "unidad", 4500, 20, 2600, 35, 26),
]


def _mov(db: Session, usuario: Usuario, dias_atras: float, **datos) -> Movimiento:
    """Registra con el servicio real y luego fecha el movimiento en el pasado."""
    resultado, _ = registrar_movimiento(db, MovimientoIn(uuid_cliente=uuid.uuid4(), **datos), usuario)
    mov = db.get(Movimiento, resultado["id"])
    mov.creado_en = ahora() - timedelta(days=dias_atras)
    db.commit()
    return mov


def sembrar(db: Session) -> bool:
    if db.scalar(select(Sede)) is not None:
        return False

    sl = Sede(nombre="Santa Librada", direccion="Cra. 1 # 75-20 Sur, Usme")
    la = Sede(nombre="La Aurora", direccion="Cl. 69J Sur # 0-45, Usme")
    db.add_all([sl, la])
    db.flush()

    clave = hash_clave(CLAVE_DEMO)
    rosa = Usuario(nombre="Rosa Garzón", correo="rosa@ferreteria.co", rol="propietario", sede_id=sl.id, clave_hash=clave)
    jorge = Usuario(nombre="Jorge Rincón", correo="jorge@ferreteria.co", rol="encargado", sede_id=la.id, clave_hash=clave)
    laura = Usuario(nombre="Laura Pérez", correo="laura@ferreteria.co", rol="auxiliar", sede_id=sl.id, clave_hash=clave)
    andres = Usuario(nombre="Andrés Molina", correo="andres@ferreteria.co", rol="encargado", sede_id=sl.id, clave_hash=clave)
    db.add_all([rosa, jorge, laura, andres])

    unidades = {c: UnidadMedida(codigo=c, nombre=n, admite_decimales=d) for c, n, d in UNIDADES}
    categorias = {n: Categoria(nombre=n) for n in CATEGORIAS}
    db.add_all([*unidades.values(), *categorias.values()])

    tuberias = Proveedor(nombre="Tuberías y Accesorios del Sur S.A.S.", nit="900123456-1", telefono="3101234567")
    electricos = Proveedor(nombre="Eléctricos Usme Ltda.", nit="830045678-2", telefono="3159876543")
    pinturas = Proveedor(nombre="Pinturas y Acabados La Quinta", nit="901234567-3", telefono="3204567890")
    materiales = Proveedor(nombre="Materiales de Construcción El Tunal S.A.S.", nit="900987654-4", telefono="3006543210")
    db.add_all([tuberias, electricos, pinturas, materiales])
    db.flush()

    prod = {}
    for codigo, nombre, cat, uni, precio, minimo, costo, _, _ in PRODUCTOS:
        p = Producto(codigo=codigo, nombre=nombre, categoria_id=categorias[cat].id, unidad_id=unidades[uni].id,
                     precio_venta=Decimal(precio), stock_minimo=Decimal(minimo), costo_promedio=Decimal(0))
        db.add(p)
        db.flush()
        for s in (sl, la):
            db.add(Existencia(producto_id=p.id, sede_id=s.id, cantidad=Decimal(0)))
        prod[codigo] = p
    db.commit()

    # --- Carga inicial: conteo físico de arranque en cada sede (hace 15 días)
    for sede, idx in ((sl, 7), (la, 8)):
        _mov(db, rosa, 15, tipo="entrada", sede_destino_id=sede.id, motivo="carga_inicial",
             nota="Conteo físico de arranque del sistema",
             detalles=[{"producto_id": prod[f[0]].id, "cantidad": f[idx], "costo_unitario": f[6]}
                       for f in PRODUCTOS if f[idx] > 0])

    # --- Historial de las últimas dos semanas
    _mov(db, laura, 10, tipo="salida", sede_origen_id=sl.id, motivo="venta",
         detalles=[{"producto_id": prod["10234"].id, "cantidad": 3}])
    _mov(db, andres, 9, tipo="entrada", sede_destino_id=sl.id, proveedor_id=tuberias.id, motivo="compra",
         detalles=[{"producto_id": prod["10240"].id, "cantidad": 20, "costo_unitario": 4100},
                   {"producto_id": prod["10251"].id, "cantidad": 6, "costo_unitario": 15200}])
    _mov(db, laura, 6, tipo="salida", sede_origen_id=sl.id, motivo="venta",
         detalles=[{"producto_id": prod["20110"].id, "cantidad": 9.5}])
    _mov(db, jorge, 5, tipo="salida", sede_origen_id=la.id, motivo="venta",
         detalles=[{"producto_id": prod["50001"].id, "cantidad": 4}])
    tr = _mov(db, andres, 3.2, tipo="traslado", sede_origen_id=sl.id, sede_destino_id=la.id, motivo="reposicion",
              detalles=[{"producto_id": prod["10234"].id, "cantidad": 5}])
    recibir_traslado(db, tr.id, RecepcionIn(nota="Llegó completo"), jorge)
    tr.recibido_en = ahora() - timedelta(days=3)
    db.commit()
    _mov(db, andres, 2, tipo="ajuste", sede_origen_id=sl.id, motivo="conteo_fisico",
         nota="Conteo semanal de tornillería",
         detalles=[{"producto_id": prod["40010"].id, "cantidad_contada": 22.5}])
    _mov(db, laura, 1, tipo="salida", sede_origen_id=sl.id, motivo="venta",
         detalles=[{"producto_id": prod["20877"].id, "cantidad": 3}])
    _mov(db, laura, 0.2, tipo="salida", sede_origen_id=sl.id, motivo="venta",
         detalles=[{"producto_id": prod["30061"].id, "cantidad": 2},
                   {"producto_id": prod["20145"].id, "cantidad": 2}])
    _mov(db, andres, 0.1, tipo="traslado", sede_origen_id=sl.id, sede_destino_id=la.id, motivo="reposicion",
         nota="Para obra del cliente de la Cl. 70 Sur",
         detalles=[{"producto_id": prod["50001"].id, "cantidad": 5}])
    return True


def crear_tablas_y_sembrar() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        sembrar(db)


if __name__ == "__main__":
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        print("Datos de demostración cargados." if sembrar(db) else "La base ya tenía datos; no se cambió nada.")
