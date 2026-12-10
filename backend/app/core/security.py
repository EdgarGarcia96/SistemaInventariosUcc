"""Hash de contraseñas (bcrypt), tokens JWT y verificación de rol en el servidor."""
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errores import ErrorNegocio
from app.db import get_db
from app.models import Usuario

NIVEL = {"auxiliar": 1, "encargado": 2, "propietario": 3}  # roles acumulativos

_bearer = HTTPBearer(auto_error=False)


def hash_clave(clave: str) -> str:
    return bcrypt.hashpw(clave.encode(), bcrypt.gensalt()).decode()


def verificar_clave(clave: str, clave_hash: str) -> bool:
    try:
        return bcrypt.checkpw(clave.encode(), clave_hash.encode())
    except ValueError:
        return False


def crear_token(usuario: Usuario) -> tuple[str, int]:
    segundos = settings.jwt_horas * 3600
    payload = {
        "sub": str(usuario.id),
        "rol": usuario.rol,
        "sede_id": usuario.sede_id,
        "exp": datetime.now(timezone.utc) + timedelta(seconds=segundos),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algoritmo), segundos


def usuario_actual(
    cred: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> Usuario:
    if cred is None:
        raise ErrorNegocio(401, "SIN_SESION", "Inicia sesión para continuar.")
    try:
        payload = jwt.decode(cred.credentials, settings.jwt_secret, algorithms=[settings.jwt_algoritmo])
    except jwt.ExpiredSignatureError:
        raise ErrorNegocio(401, "SESION_VENCIDA", "Tu sesión venció. Vuelve a iniciar sesión.")
    except jwt.InvalidTokenError:
        raise ErrorNegocio(401, "TOKEN_INVALIDO", "La sesión no es válida. Vuelve a iniciar sesión.")
    usuario = db.get(Usuario, int(payload["sub"]))
    if usuario is None or not usuario.activo:
        raise ErrorNegocio(401, "USUARIO_INACTIVO", "El usuario no existe o fue desactivado.")
    return usuario


def requiere_rol(minimo: str):
    def _dep(usuario: Usuario = Depends(usuario_actual)) -> Usuario:
        if NIVEL[usuario.rol] < NIVEL[minimo]:
            raise ErrorNegocio(403, "SIN_PERMISO", f"Esta acción requiere el rol {minimo} o superior.")
        return usuario

    return _dep


def tiene_rol(usuario: Usuario, minimo: str) -> bool:
    return NIVEL[usuario.rol] >= NIVEL[minimo]
