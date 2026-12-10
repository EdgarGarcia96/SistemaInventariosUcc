"""Configuración leída de variables de entorno (12-factor).

En local funciona sin configurar nada: usa SQLite y un secreto de desarrollo.
En producción (Render) se definen DATABASE_URL, JWT_SECRET y CORS_ORIGINS.
"""
import os
from dataclasses import dataclass, field


def _database_url() -> str:
    url = os.getenv("DATABASE_URL", "sqlite:///./inventario.db")
    # Render y Heroku entregan "postgres://", pero SQLAlchemy espera "postgresql://"
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+psycopg2://", 1)
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return url


def _lista(valor: str) -> list[str]:
    return [v.strip().rstrip("/") for v in valor.split(",") if v.strip()]


@dataclass(frozen=True)
class Settings:
    database_url: str = field(default_factory=_database_url)
    jwt_secret: str = field(default_factory=lambda: os.getenv("JWT_SECRET", "dev-secreto-cambiar-en-produccion"))
    jwt_algoritmo: str = "HS256"
    jwt_horas: int = field(default_factory=lambda: int(os.getenv("JWT_HORAS", "8")))
    cors_origins: list[str] = field(
        default_factory=lambda: _lista(os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"))
    )
    seed_demo: bool = field(default_factory=lambda: os.getenv("SEED_DEMO", "true").lower() in ("1", "true", "si", "yes"))


settings = Settings()
