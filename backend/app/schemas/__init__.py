"""Esquemas Pydantic: el contrato JSON entre la API y el frontend."""
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, PlainSerializer, field_validator, model_validator


def _a_numero(v: Decimal) -> int | float:
    """En el JSON las cantidades y precios salen como números (18, 2.5), no como texto."""
    return int(v) if v == v.to_integral_value() else float(v)


Num = Annotated[Decimal, PlainSerializer(_a_numero, return_type=int | float, when_used="json")]
Cantidad = Num
# SQLite devuelve fechas sin zona; se asume UTC para que el frontend las convierta bien
Fecha = Annotated[datetime, AfterValidator(lambda d: d if d.tzinfo else d.replace(tzinfo=timezone.utc))]
Estado = Literal["ok", "bajo", "agotado"]


class Base(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- Autenticación ----------
class LoginIn(BaseModel):
    correo: str = Field(min_length=3, max_length=120)
    clave: str = Field(min_length=1, max_length=100)


class UsuarioOut(Base):
    id: int
    nombre: str
    correo: str
    rol: str
    sede_id: int
    sede: str


class LoginOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expira_en: int
    usuario: UsuarioOut


# ---------- Catálogos auxiliares ----------
class SedeOut(Base):
    id: int
    nombre: str
    direccion: str | None


class CategoriaOut(Base):
    id: int
    nombre: str


class UnidadOut(Base):
    id: int
    codigo: str
    nombre: str
    admite_decimales: bool


class ProveedorOut(Base):
    id: int
    nombre: str
    nit: str


# ---------- Productos ----------
class ProductoBase(BaseModel):
    nombre: str = Field(min_length=2, max_length=120)
    categoria_id: int
    unidad_id: int
    precio_venta: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    stock_minimo: Decimal = Field(ge=0, max_digits=12, decimal_places=3)

    @field_validator("nombre")
    @classmethod
    def _limpia(cls, v: str) -> str:
        return " ".join(v.split())


class ProductoIn(ProductoBase):
    codigo: str = Field(min_length=1, max_length=30, pattern=r"^[A-Za-z0-9\-_.]+$")


class ProductoUpdate(ProductoBase):
    pass


class ExistenciaSede(BaseModel):
    sede_id: int
    sede: str
    cantidad: Cantidad
    estado: Estado


class ProductoResumen(BaseModel):
    id: int
    codigo: str
    nombre: str
    categoria: str
    unidad: str
    admite_decimales: bool
    precio_venta: Num
    stock_minimo: Cantidad
    stock_total: Cantidad


class ProductoDetalle(BaseModel):
    id: int
    codigo: str
    nombre: str
    categoria_id: int
    categoria: str
    unidad_id: int
    unidad: UnidadOut
    precio_venta: Num
    costo_promedio: Num
    stock_minimo: Cantidad
    activo: bool
    actualizado_en: Fecha
    existencias: list[ExistenciaSede]


class Pagina(BaseModel):
    total: int
    pagina: int
    tamano: int


class ProductosPagina(Pagina):
    items: list[ProductoResumen]


# ---------- Existencias ----------
class ExistenciaItem(BaseModel):
    producto_id: int
    codigo: str
    nombre: str
    categoria: str
    unidad: str
    admite_decimales: bool
    stock_minimo: Cantidad
    por_sede: dict[str, Cantidad]
    estado: Estado


class ExistenciasPagina(Pagina):
    items: list[ExistenciaItem]
    resumen: dict[str, int]


# ---------- Movimientos ----------
TipoMov = Literal["entrada", "salida", "traslado", "ajuste"]
MOTIVOS = {
    "entrada": {"compra", "devolucion_cliente", "carga_inicial"},
    "salida": {"venta", "merma", "devolucion_proveedor", "consumo_interno"},
    "traslado": {"reposicion", "pedido_cliente"},
    "ajuste": {"conteo_fisico", "dano", "perdida", "error_registro"},
}


class DetalleIn(BaseModel):
    producto_id: int
    # Para entradas, salidas y traslados: cantidad que se mueve (> 0).
    cantidad: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=3)
    # Para ajustes: lo que se contó físicamente (>= 0). El sistema calcula la diferencia.
    cantidad_contada: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=3)
    costo_unitario: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)


class MovimientoIn(BaseModel):
    uuid_cliente: UUID
    tipo: TipoMov
    sede_origen_id: int | None = None
    sede_destino_id: int | None = None
    proveedor_id: int | None = None
    motivo: str | None = Field(default=None, max_length=40)
    nota: str | None = Field(default=None, max_length=500)
    detalles: list[DetalleIn] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def _por_tipo(self):
        for d in self.detalles:
            if self.tipo == "ajuste" and d.cantidad_contada is None:
                raise ValueError("En un ajuste cada línea necesita cantidad_contada")
            if self.tipo != "ajuste" and d.cantidad is None:
                raise ValueError("Cada línea necesita una cantidad mayor que cero")
        ids = [d.producto_id for d in self.detalles]
        if len(ids) != len(set(ids)):
            raise ValueError("Un producto aparece repetido en las líneas; súmalas en una sola")
        return self


class ExistenciaAfectada(BaseModel):
    producto_id: int
    sede_id: int
    cantidad: Cantidad


class DetalleOut(BaseModel):
    producto_id: int
    codigo: str
    nombre: str
    unidad: str
    cantidad: Cantidad
    signo: int
    costo_unitario: Num | None
    cantidad_recibida: Cantidad | None


class MovimientoOut(BaseModel):
    id: int
    uuid_cliente: str
    tipo: str
    estado: str
    motivo: str | None
    nota: str | None
    sede_origen_id: int | None
    sede_origen: str | None
    sede_destino_id: int | None
    sede_destino: str | None
    proveedor: str | None
    usuario: str
    creado_en: Fecha
    recibido_por: str | None = None
    recibido_en: Fecha | None = None
    detalles: list[DetalleOut]
    existencias: list[ExistenciaAfectada] = []
    duplicado: bool = False


class MovimientosPagina(Pagina):
    items: list[MovimientoOut]


class KardexFila(BaseModel):
    id: int
    fecha: Fecha
    tipo: str
    estado: str
    cantidad: Cantidad
    saldo: Cantidad
    usuario: str
    motivo: str | None
    detalle: str


class Kardex(Pagina):
    producto_id: int
    sede_id: int
    saldo_inicial: Cantidad
    saldo_final: Cantidad
    items: list[KardexFila]


class RecepcionLinea(BaseModel):
    producto_id: int
    cantidad_recibida: Decimal = Field(ge=0, max_digits=12, decimal_places=3)


class RecepcionIn(BaseModel):
    detalles: list[RecepcionLinea] | None = None  # sin detalles = llegó completo
    nota: str | None = Field(default=None, max_length=500)


class Diferencia(BaseModel):
    producto_id: int
    nombre: str
    enviado: Cantidad
    recibido: Cantidad
    faltante: Cantidad


class RecepcionOut(BaseModel):
    id: int
    tipo: str
    estado: str
    recibido_por: int
    recibido_en: Fecha
    diferencias: list[Diferencia]
    existencias: list[ExistenciaAfectada]


# ---------- Alertas ----------
class AlertaItem(BaseModel):
    producto_id: int
    codigo: str
    nombre: str
    unidad: str
    sede_id: int
    sede: str
    cantidad: Cantidad
    stock_minimo: Cantidad
    estado: Estado
    sugerido_pedir: Cantidad
    disponible_otra_sede: Cantidad


class AlertasOut(BaseModel):
    generado_en: Fecha
    items: list[AlertaItem]


class FiltroFechas(BaseModel):
    desde: date | None = None
    hasta: date | None = None
