from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import requiere_rol
from app.db import get_db
from app.models import Usuario
from app.schemas import AlertasOut
from app.services.inventario import alertas_stock_bajo

router = APIRouter(prefix="/alertas", tags=["Alertas"])


@router.get("/stock-bajo", response_model=AlertasOut, summary="Productos en o bajo el stock mínimo")
def stock_bajo(sede_id: int | None = None, db: Session = Depends(get_db),
               _: Usuario = Depends(requiere_rol("encargado"))):
    return alertas_stock_bajo(db, sede_id)
