"""Las nueve entidades del modelo relacional del Momento 2 (Figura 2)."""
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

CANTIDAD = Numeric(12, 3)
DINERO = Numeric(12, 2)

ROLES = ("propietario", "encargado", "auxiliar")
TIPOS_MOV = ("entrada", "salida", "traslado", "ajuste")
ESTADOS_MOV = ("aplicado", "en_transito", "recibido", "anulado")


def ahora() -> datetime:
    return datetime.now(timezone.utc)


def _en(col: str, valores: tuple[str, ...]) -> str:
    return f"{col} IN ({', '.join(repr(v) for v in valores)})"


class Sede(Base):
    __tablename__ = "sede"
    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(60), unique=True)
    direccion: Mapped[str | None] = mapped_column(String(120))
    activa: Mapped[bool] = mapped_column(Boolean, default=True)


class Usuario(Base):
    __tablename__ = "usuario"
    __table_args__ = (CheckConstraint(_en("rol", ROLES), name="ck_usuario_rol"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(80))
    correo: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    clave_hash: Mapped[str] = mapped_column(String(100))
    rol: Mapped[str] = mapped_column(String(15))
    sede_id: Mapped[int] = mapped_column(ForeignKey("sede.id"))
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    sede: Mapped[Sede] = relationship()


class Categoria(Base):
    __tablename__ = "categoria"
    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(60), unique=True)


class UnidadMedida(Base):
    __tablename__ = "unidad_medida"
    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(15), unique=True)
    nombre: Mapped[str] = mapped_column(String(40))
    admite_decimales: Mapped[bool] = mapped_column(Boolean, default=False)


class Producto(Base):
    __tablename__ = "producto"
    __table_args__ = (
        CheckConstraint("precio_venta >= 0", name="ck_producto_precio"),
        CheckConstraint("stock_minimo >= 0", name="ck_producto_minimo"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    nombre: Mapped[str] = mapped_column(String(120), index=True)
    categoria_id: Mapped[int] = mapped_column(ForeignKey("categoria.id"))
    unidad_id: Mapped[int] = mapped_column(ForeignKey("unidad_medida.id"))
    precio_venta: Mapped[Decimal] = mapped_column(DINERO, default=0)
    costo_promedio: Mapped[Decimal] = mapped_column(DINERO, default=0)
    stock_minimo: Mapped[Decimal] = mapped_column(CANTIDAD, default=0)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora)
    actualizado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora, onupdate=ahora)

    categoria: Mapped[Categoria] = relationship()
    unidad: Mapped[UnidadMedida] = relationship()
    existencias: Mapped[list["Existencia"]] = relationship(back_populates="producto")


class Existencia(Base):
    """Cantidad materializada de un producto en una sede. Solo la cambia el servicio de movimientos."""

    __tablename__ = "existencia"
    __table_args__ = (CheckConstraint("cantidad >= 0", name="ck_existencia_no_negativa"),)
    producto_id: Mapped[int] = mapped_column(ForeignKey("producto.id"), primary_key=True)
    sede_id: Mapped[int] = mapped_column(ForeignKey("sede.id"), primary_key=True)
    cantidad: Mapped[Decimal] = mapped_column(CANTIDAD, default=0)
    actualizado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora, onupdate=ahora)

    producto: Mapped[Producto] = relationship(back_populates="existencias")
    sede: Mapped[Sede] = relationship()


class Proveedor(Base):
    __tablename__ = "proveedor"
    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100))
    nit: Mapped[str] = mapped_column(String(20), unique=True)
    telefono: Mapped[str | None] = mapped_column(String(20))


class Movimiento(Base):
    __tablename__ = "movimiento"
    __table_args__ = (
        CheckConstraint(_en("tipo", TIPOS_MOV), name="ck_mov_tipo"),
        CheckConstraint(_en("estado", ESTADOS_MOV), name="ck_mov_estado"),
        CheckConstraint(
            "tipo <> 'traslado' OR (sede_origen_id IS NOT NULL AND sede_destino_id IS NOT NULL "
            "AND sede_origen_id <> sede_destino_id)",
            name="ck_mov_traslado_sedes",
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    uuid_cliente: Mapped[str] = mapped_column(String(36), unique=True)
    tipo: Mapped[str] = mapped_column(String(10))
    estado: Mapped[str] = mapped_column(String(12), default="aplicado")
    sede_origen_id: Mapped[int | None] = mapped_column(ForeignKey("sede.id"))
    sede_destino_id: Mapped[int | None] = mapped_column(ForeignKey("sede.id"))
    proveedor_id: Mapped[int | None] = mapped_column(ForeignKey("proveedor.id"))
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    motivo: Mapped[str | None] = mapped_column(String(40))
    nota: Mapped[str | None] = mapped_column(Text)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora, index=True)
    # Recepción de traslados
    recibido_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    recibido_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    nota_recepcion: Mapped[str | None] = mapped_column(Text)

    detalles: Mapped[list["DetalleMovimiento"]] = relationship(
        back_populates="movimiento", cascade="all, delete-orphan", order_by="DetalleMovimiento.id"
    )
    usuario: Mapped[Usuario] = relationship(foreign_keys=[usuario_id])
    recibido_por: Mapped[Usuario | None] = relationship(foreign_keys=[recibido_por_id])
    sede_origen: Mapped[Sede | None] = relationship(foreign_keys=[sede_origen_id])
    sede_destino: Mapped[Sede | None] = relationship(foreign_keys=[sede_destino_id])
    proveedor: Mapped[Proveedor | None] = relationship()


class DetalleMovimiento(Base):
    __tablename__ = "detalle_movimiento"
    __table_args__ = (
        CheckConstraint("cantidad > 0", name="ck_detalle_cantidad_positiva"),
        CheckConstraint("signo IN (-1, 1)", name="ck_detalle_signo"),
        Index("ix_detalle_producto", "producto_id", "movimiento_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    movimiento_id: Mapped[int] = mapped_column(ForeignKey("movimiento.id", ondelete="CASCADE"))
    producto_id: Mapped[int] = mapped_column(ForeignKey("producto.id"))
    cantidad: Mapped[Decimal] = mapped_column(CANTIDAD)
    # +1 suma, -1 resta. Solo los ajustes pueden ir en cualquiera de los dos sentidos.
    signo: Mapped[int] = mapped_column(SmallInteger, default=1)
    costo_unitario: Mapped[Decimal | None] = mapped_column(DINERO)
    cantidad_recibida: Mapped[Decimal | None] = mapped_column(CANTIDAD)

    movimiento: Mapped[Movimiento] = relationship(back_populates="detalles")
    producto: Mapped[Producto] = relationship()
