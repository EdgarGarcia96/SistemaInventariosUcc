"""Listas de apoyo para los formularios del frontend (sedes, categorías, unidades, proveedores)."""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import usuario_actual
from app.db import get_db
from app.models import Categoria, Proveedor, Sede, UnidadMedida
from app.schemas import CategoriaOut, ProveedorOut, SedeOut, UnidadOut

router = APIRouter(tags=["Catálogos"], dependencies=[Depends(usuario_actual)])


@router.get("/sedes", response_model=list[SedeOut])
def sedes(db: Session = Depends(get_db)):
    return db.scalars(select(Sede).where(Sede.activa).order_by(Sede.id)).all()


@router.get("/categorias", response_model=list[CategoriaOut])
def categorias(db: Session = Depends(get_db)):
    return db.scalars(select(Categoria).order_by(Categoria.nombre)).all()


@router.get("/unidades", response_model=list[UnidadOut])
def unidades(db: Session = Depends(get_db)):
    return db.scalars(select(UnidadMedida).order_by(UnidadMedida.nombre)).all()


@router.get("/proveedores", response_model=list[ProveedorOut])
def proveedores(db: Session = Depends(get_db)):
    return db.scalars(select(Proveedor).order_by(Proveedor.nombre)).all()
