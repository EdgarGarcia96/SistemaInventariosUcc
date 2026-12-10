"""Pantalla «Existencias»: cantidad por sede, estado y contadores para los filtros rápidos."""
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.security import usuario_actual
from app.db import get_db
from app.models import Producto, Sede, Usuario
from app.routers.productos import filtro_texto
from app.schemas import ExistenciasPagina
from app.services.inventario import CERO, estado_de, num

router = APIRouter(prefix="/existencias", tags=["Existencias"])
GRAVEDAD = {"ok": 0, "bajo": 1, "agotado": 2}


@router.get("", response_model=ExistenciasPagina, summary="Existencias por sede con filtros de estado")
def listar(
    sede_id: int | None = Query(None, description="Sin él, el estado es el peor entre sedes"),
    estado: Literal["ok", "bajo", "agotado"] | None = None,
    q: str | None = None,
    categoria_id: int | None = None,
    pagina: int = Query(1, ge=1),
    tamano: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: Usuario = Depends(usuario_actual),
):
    sedes = db.scalars(select(Sede).where(Sede.activa).order_by(Sede.id)).all()
    consulta = select(Producto).where(Producto.activo).options(selectinload(Producto.existencias))
    if q:
        consulta = consulta.where(filtro_texto(q))
    if categoria_id:
        consulta = consulta.where(Producto.categoria_id == categoria_id)

    filas = []
    resumen = {"ok": 0, "bajo": 0, "agotado": 0}
    for p in db.scalars(consulta.order_by(Producto.nombre)).all():
        cant = {e.sede_id: Decimal(e.cantidad) for e in p.existencias}
        minimo = Decimal(p.stock_minimo)
        estados = {s.id: estado_de(cant.get(s.id, CERO), minimo) for s in sedes}
        est = estados.get(sede_id, "ok") if sede_id else max(estados.values(), key=GRAVEDAD.get, default="ok")
        resumen[est] += 1
        filas.append({
            "producto_id": p.id, "codigo": p.codigo, "nombre": p.nombre, "categoria": p.categoria.nombre,
            "unidad": p.unidad.codigo, "admite_decimales": p.unidad.admite_decimales,
            "stock_minimo": num(minimo),
            "por_sede": {str(s.id): num(cant.get(s.id, CERO)) for s in sedes},
            "estado": est,
        })

    if estado:
        filas = [f for f in filas if f["estado"] == estado]
    ini = (pagina - 1) * tamano
    return {"items": filas[ini:ini + tamano], "resumen": resumen, "total": len(filas),
            "pagina": pagina, "tamano": tamano}
