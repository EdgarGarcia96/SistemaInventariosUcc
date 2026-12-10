"""CRUD de productos (RF02) y consulta de producto con existencias por sede (RF03)."""
from decimal import Decimal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.errores import ErrorNegocio, no_encontrado
from app.core.security import requiere_rol, usuario_actual
from app.db import get_db
from app.models import Categoria, Existencia, Producto, Sede, UnidadMedida, Usuario
from app.schemas import ProductoDetalle, ProductoIn, ProductosPagina, ProductoUpdate
from app.services.inventario import CERO, estado_de, num

router = APIRouter(prefix="/productos", tags=["Productos"])


def filtro_texto(q: str):
    patron = f"%{q.strip().lower()}%"
    return or_(func.lower(Producto.nombre).like(patron), func.lower(Producto.codigo).like(patron))


def _detalle(db: Session, p: Producto) -> dict:
    sedes = db.scalars(select(Sede).where(Sede.activa).order_by(Sede.id)).all()
    cant = {e.sede_id: Decimal(e.cantidad) for e in p.existencias}
    minimo = Decimal(p.stock_minimo)
    return {
        "id": p.id, "codigo": p.codigo, "nombre": p.nombre,
        "categoria_id": p.categoria_id, "categoria": p.categoria.nombre,
        "unidad_id": p.unidad_id, "unidad": p.unidad,
        "precio_venta": p.precio_venta, "costo_promedio": Decimal(p.costo_promedio or 0).quantize(Decimal("0.01")),
        "stock_minimo": num(minimo), "activo": p.activo, "actualizado_en": p.actualizado_en,
        "existencias": [
            {"sede_id": s.id, "sede": s.nombre, "cantidad": num(cant.get(s.id, CERO)),
             "estado": estado_de(cant.get(s.id, CERO), minimo)}
            for s in sedes
        ],
    }


def _obtener(db: Session, producto_id: int, incluso_inactivo: bool = False) -> Producto:
    p = db.scalar(select(Producto).where(Producto.id == producto_id).options(selectinload(Producto.existencias)))
    if p is None or (not p.activo and not incluso_inactivo):
        raise no_encontrado("producto", producto_id=producto_id)
    return p


def _validar_referencias(db: Session, categoria_id: int, unidad_id: int) -> None:
    if db.get(Categoria, categoria_id) is None:
        raise ErrorNegocio(422, "CATEGORIA_NO_EXISTE", "La categoría indicada no existe.", categoria_id=categoria_id)
    if db.get(UnidadMedida, unidad_id) is None:
        raise ErrorNegocio(422, "UNIDAD_NO_EXISTE", "La unidad de medida indicada no existe.", unidad_id=unidad_id)


@router.get("", response_model=ProductosPagina, summary="Buscar y listar productos activos")
def listar(
    q: str | None = Query(None, description="Nombre o código (también el leído por escáner)"),
    categoria_id: int | None = None,
    pagina: int = Query(1, ge=1),
    tamano: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: Usuario = Depends(usuario_actual),
):
    consulta = select(Producto).where(Producto.activo)
    if q:
        consulta = consulta.where(filtro_texto(q))
    if categoria_id:
        consulta = consulta.where(Producto.categoria_id == categoria_id)
    total = db.scalar(select(func.count()).select_from(consulta.subquery()))
    productos = db.scalars(
        consulta.options(selectinload(Producto.existencias)).order_by(Producto.nombre)
        .offset((pagina - 1) * tamano).limit(tamano)
    ).all()
    items = [
        {
            "id": p.id, "codigo": p.codigo, "nombre": p.nombre, "categoria": p.categoria.nombre,
            "unidad": p.unidad.codigo, "admite_decimales": p.unidad.admite_decimales,
            "precio_venta": p.precio_venta, "stock_minimo": num(p.stock_minimo),
            "stock_total": num(sum((Decimal(e.cantidad) for e in p.existencias), CERO)),
        }
        for p in productos
    ]
    return {"items": items, "total": total, "pagina": pagina, "tamano": tamano}


@router.get("/{producto_id}", response_model=ProductoDetalle, summary="Detalle con existencias por sede")
def detalle(producto_id: int, db: Session = Depends(get_db), _: Usuario = Depends(usuario_actual)):
    return _detalle(db, _obtener(db, producto_id))


@router.post("", response_model=ProductoDetalle, status_code=201, summary="Crear producto")
def crear(datos: ProductoIn, db: Session = Depends(get_db), _: Usuario = Depends(requiere_rol("propietario"))):
    codigo = datos.codigo.strip().upper()
    if db.scalar(select(Producto).where(func.upper(Producto.codigo) == codigo)):
        raise ErrorNegocio(409, "CODIGO_REPETIDO", f"Ya existe un producto con el código {codigo}.", codigo_producto=codigo)
    _validar_referencias(db, datos.categoria_id, datos.unidad_id)
    p = Producto(codigo=codigo, **datos.model_dump(exclude={"codigo"}))
    db.add(p)
    db.flush()
    # Una fila de existencia en 0 por cada sede: el stock solo cambia con movimientos
    for s in db.scalars(select(Sede)).all():
        db.add(Existencia(producto_id=p.id, sede_id=s.id, cantidad=CERO))
    db.commit()
    return _detalle(db, _obtener(db, p.id))


@router.put("/{producto_id}", response_model=ProductoDetalle, summary="Actualizar producto")
def actualizar(producto_id: int, datos: ProductoUpdate, db: Session = Depends(get_db),
               _: Usuario = Depends(requiere_rol("propietario"))):
    p = _obtener(db, producto_id)
    _validar_referencias(db, datos.categoria_id, datos.unidad_id)
    nueva_unidad = db.get(UnidadMedida, datos.unidad_id)
    if not nueva_unidad.admite_decimales and any(
        Decimal(e.cantidad) != Decimal(e.cantidad).to_integral_value() for e in p.existencias
    ):
        raise ErrorNegocio(409, "EXISTENCIAS_FRACCIONADAS",
                           "Hay existencias con decimales; no se puede pasar a una unidad entera.")
    for campo, valor in datos.model_dump().items():
        setattr(p, campo, valor)
    db.commit()
    return _detalle(db, _obtener(db, p.id))


@router.delete("/{producto_id}", status_code=204, summary="Inactivar producto (borrado lógico)")
def inactivar(producto_id: int, db: Session = Depends(get_db), _: Usuario = Depends(requiere_rol("propietario"))):
    p = _obtener(db, producto_id)
    total = sum((Decimal(e.cantidad) for e in p.existencias), CERO)
    if total > 0:
        raise ErrorNegocio(409, "PRODUCTO_CON_EXISTENCIAS",
                           f"No se puede inactivar: aún hay {num(total)} {p.unidad.codigo} en las sedes.",
                           existencias=float(num(total)))
    p.activo = False
    db.commit()
    return Response(status_code=204)
