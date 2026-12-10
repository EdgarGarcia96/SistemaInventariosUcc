"""Errores de negocio con forma única: {"detail": {"codigo", "mensaje", ...datos}}."""
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ErrorNegocio(Exception):
    def __init__(self, status: int, codigo: str, mensaje: str, **datos):
        self.status = status
        self.codigo = codigo
        self.mensaje = mensaje
        self.datos = datos


def no_encontrado(recurso: str, **datos) -> ErrorNegocio:
    return ErrorNegocio(404, f"{recurso.upper()}_NO_EXISTE", f"El {recurso} no existe o está inactivo.", **datos)


def registrar_manejadores(app: FastAPI) -> None:
    @app.exception_handler(ErrorNegocio)
    async def _negocio(_: Request, exc: ErrorNegocio):
        return JSONResponse(
            status_code=exc.status,
            content={"detail": {"codigo": exc.codigo, "mensaje": exc.mensaje, **exc.datos}},
        )

    @app.exception_handler(RequestValidationError)
    async def _validacion(_: Request, exc: RequestValidationError):
        errores = [
            {"campo": ".".join(str(p) for p in e["loc"] if p != "body"), "mensaje": e["msg"]}
            for e in exc.errors()
        ]
        primero = errores[0] if errores else {"campo": "", "mensaje": ""}
        return JSONResponse(
            status_code=422,
            content={
                "detail": {
                    "codigo": "DATOS_INVALIDOS",
                    "mensaje": f"Revisa el campo «{primero['campo']}»: {primero['mensaje']}",
                    "errores": errores,
                }
            },
        )
