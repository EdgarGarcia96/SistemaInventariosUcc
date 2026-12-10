"""Movimientos de inventario: entradas, salidas, traslados y ajustes (RF04–RF07)."""
from datetime import date, datetime, time, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.errores import no_encontrado
from app.core.security import requiere_rol, usuario_actual
from app.db import get_db
from app.models import DetalleMovimiento, Movimiento, Producto, Usuario
from app.schemas import Kardex, MovimientoIn, MovimientoOut, MovimientosPagina, RecepcionIn, RecepcionOut
from app.services import inventario as svc

router = APIRouter(prefix="/movimientos", tags=["Movimientos"])


@router.post(
    "",
    response_model=MovimientoOut,
    status_code=201,
    summary="Registrar entrada, salida, traslado o ajuste",
    responses={200: {"description": "El uuid_cliente ya existía: se devuelve el movimiento original"},
               409: {"description": "Stock insuficiente u otro conflicto de negocio"}},
)
def registrar(datos: MovimientoIn, response: Response, db: Session = Depends(get_db),
              usuario: Usuario = Depends(usuario_actual)):
    resultado, creado = svc.registrar_movimiento(db, datos, usuario)
    if not creado:
        response.status_code = 200
    return resultado


@router.get("", response_model=MovimientosPagina, summary="Historial de movimientos con filtros")
def listar(
    sede_id: int | None = Query(None, description="Movimientos que salen o llegan a esta sede"),
    producto_id: int | None = None,
    tipo: Literal["entrada", "salida", "traslado", "ajuste"] | None = None,
    estado: Literal["aplicado", "en_transito", "recibido", "anulado"] | None = None,
    desde: date | None = None,
    hasta: date | None = None,
    pagina: int = Query(1, ge=1),
    tamano: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: Usuario = Depends(usuario_actual),
):
    consulta = select(Movimiento)
    if sede_id:
        consulta = consulta.where(or_(Movimiento.sede_origen_id == sede_id, Movimiento.sede_destino_id == sede_id))
    if producto_id:
        consulta = consulta.where(Movimiento.detalles.any(DetalleMovimiento.producto_id == producto_id))
    if tipo:
        consulta = consulta.where(Movimiento.tipo == tipo)
    if estado:
        consulta = consulta.where(Movimiento.estado == estado)
    if desde:
        consulta = consulta.where(Movimiento.creado_en >= datetime.combine(desde, time.min, svc.TZ_BOGOTA))
    if hasta:
        consulta = consulta.where(
            Movimiento.creado_en < datetime.combine(hasta + timedelta(days=1), time.min, svc.TZ_BOGOTA))
    total = db.scalar(select(func.count()).select_from(consulta.subquery()))
    movs = db.scalars(
        consulta.options(selectinload(Movimiento.detalles).selectinload(DetalleMovimiento.producto))
        .order_by(Movimiento.creado_en.desc(), Movimiento.id.desc())
        .offset((pagina - 1) * tamano).limit(tamano)
    ).all()
    return {"items": [svc.serializar(m) for m in movs], "total": total, "pagina": pagina, "tamano": tamano}


@router.get("/kardex", response_model=Kardex, summary="Kardex de un producto en una sede (saldo tras cada movimiento)")
def ver_kardex(
    producto_id: int,
    sede_id: int,
    desde: date | None = None,
    hasta: date | None = None,
    pagina: int = Query(1, ge=1),
    tamano: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: Usuario = Depends(usuario_actual),
):
    if db.get(Producto, producto_id) is None:
        raise no_encontrado("producto", producto_id=producto_id)
    return svc.kardex(db, producto_id, sede_id, desde, hasta, pagina, tamano)


@router.get("/{movimiento_id}", response_model=MovimientoOut, summary="Detalle de un movimiento")
def detalle(movimiento_id: int, db: Session = Depends(get_db), _: Usuario = Depends(usuario_actual)):
    mov = svc.cargar_movimiento(db, movimiento_id)
    if mov is None:
        raise no_encontrado("movimiento", movimiento_id=movimiento_id)
    return svc.serializar(mov)


@router.put("/{movimiento_id}/recepcion", response_model=RecepcionOut,
            summary="Confirmar la recepción de un traslado")
def recepcion(movimiento_id: int, datos: RecepcionIn, db: Session = Depends(get_db),
              usuario: Usuario = Depends(requiere_rol("encargado"))):
    return svc.recibir_traslado(db, movimiento_id, datos, usuario)
