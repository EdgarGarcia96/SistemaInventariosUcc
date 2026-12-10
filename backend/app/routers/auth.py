from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errores import ErrorNegocio
from app.core.security import crear_token, usuario_actual, verificar_clave
from app.db import get_db
from app.models import Usuario
from app.schemas import LoginIn, LoginOut, UsuarioOut

router = APIRouter(prefix="/auth", tags=["Autenticación"])


def _usuario_out(u: Usuario) -> UsuarioOut:
    return UsuarioOut(id=u.id, nombre=u.nombre, correo=u.correo, rol=u.rol, sede_id=u.sede_id, sede=u.sede.nombre)


@router.post("/login", response_model=LoginOut, summary="Iniciar sesión y obtener el token")
def login(datos: LoginIn, db: Session = Depends(get_db)):
    usuario = db.scalar(select(Usuario).where(func.lower(Usuario.correo) == datos.correo.strip().lower()))
    if usuario is None or not usuario.activo or not verificar_clave(datos.clave, usuario.clave_hash):
        # Mensaje genérico: no revela si falló el correo o la contraseña
        raise ErrorNegocio(401, "CREDENCIALES_INVALIDAS", "Correo o contraseña incorrectos.")
    token, segundos = crear_token(usuario)
    return LoginOut(access_token=token, expira_en=segundos, usuario=_usuario_out(usuario))


@router.get("/me", response_model=UsuarioOut, summary="Usuario de la sesión actual")
def me(usuario: Usuario = Depends(usuario_actual)):
    return _usuario_out(usuario)
