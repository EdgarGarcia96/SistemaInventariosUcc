"""Punto de entrada de la API del sistema de inventarios de la ferretería."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from sqlalchemy import text

from app.core.config import settings
from app.core.errores import registrar_manejadores
from app.db import Base, SessionLocal, engine
from app.routers import alertas, auth, catalogos, existencias, movimientos, productos

VERSION = "1.0.0"


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    if settings.seed_demo:
        from app.seed import sembrar

        with SessionLocal() as db:
            sembrar(db)
    yield


app = FastAPI(
    title="API Inventarios Ferretería – Usme",
    version=VERSION,
    description=(
        "API REST del sistema de inventarios para una ferretería con dos sedes (Santa Librada y La Aurora). "
        "Inicia sesión en **POST /api/v1/auth/login**, copia el `access_token` y pégalo en **Authorize**."
    ),
    lifespan=lifespan,
)

todos = settings.cors_origins == ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if todos else settings.cors_origins,
    allow_origin_regex=None if todos else r"https://.*--[a-z0-9-]+\.netlify\.app",  # deploy previews
    allow_methods=["*"],
    allow_headers=["*"],
)
registrar_manejadores(app)

API = "/api/v1"
for r in (auth, catalogos, productos, existencias, movimientos, alertas):
    app.include_router(r.router, prefix=API)


@app.get("/", include_in_schema=False)
def raiz():
    return RedirectResponse("/docs")


@app.get("/health", tags=["Estado"], summary="Verificar que la API y la base respondan")
def health():
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
    return {"estado": "ok", "version": VERSION, "base_de_datos": engine.dialect.name}
