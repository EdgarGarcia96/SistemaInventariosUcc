"""Reglas de negocio del inventario.

Este es el único módulo que modifica la tabla `existencia`. Cada operación ocurre en
una sola transacción: o se aplica completa o no cambia nada (RNF04).
"""
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.errores import ErrorNegocio, no_encontrado
from app.core.security import tiene_rol
from app.models import (
    DetalleMovimiento,
    Existencia,
    Movimiento,
    Producto,
    Proveedor,
    Sede,
    Usuario,
    ahora,
)
from app.schemas import MOTIVOS, MovimientoIn, RecepcionIn

CERO = Decimal("0")
TZ_BOGOTA = timezone(timedelta(hours=-5))
MOTIVO_POR_DEFECTO = {"entrada": "compra", "salida": "venta", "traslado": "reposicion"}


# ---------------------------------------------------------------- utilidades
def estado_de(cantidad: Decimal, minimo: Decimal) -> str:
    if cantidad <= 0:
        return "agotado"
    if cantidad <= minimo:
        return "bajo"
    return "ok"


def num(valor: Decimal | None) -> Decimal:
    """Normaliza: 18.000 → 18 y 2.500 → 2.5 para que el JSON se lea limpio."""
    if valor is None:
        return CERO
    d = Decimal(valor)
    return d.quantize(Decimal(1)) if d == d.to_integral_value() else d.normalize()


def _sede(db: Session, sede_id: int | None, campo: str) -> Sede:
    if sede_id is None:
        raise ErrorNegocio(422, "SEDE_OBLIGATORIA", f"Indica la {campo.replace('_', ' ')}.", campo=campo)
    sede = db.get(Sede, sede_id)
    if sede is None or not sede.activa:
        raise ErrorNegocio(404, "SEDE_NO_EXISTE", "La sede indicada no existe.", sede_id=sede_id)
    return sede


def _exigir_sede_propia(usuario: Usuario, sede_id: int, accion: str) -> None:
    if usuario.rol != "propietario" and usuario.sede_id != sede_id:
        raise ErrorNegocio(
            403,
            "SEDE_AJENA",
            f"Solo puedes {accion} en tu sede ({usuario.sede.nombre}).",
            sede_usuario_id=usuario.sede_id,
        )


def _bloquear_existencias(db: Session, producto_ids: list[int], sede_id: int) -> dict[int, Existencia]:
    """SELECT … FOR UPDATE: evita que dos personas vendan la misma última unidad a la vez."""
    filas = db.scalars(
        select(Existencia)
        .where(Existencia.sede_id == sede_id, Existencia.producto_id.in_(producto_ids))
        .order_by(Existencia.producto_id)
        .with_for_update()
    ).all()
    por_producto = {e.producto_id: e for e in filas}
    for pid in producto_ids:  # un producto creado antes de una sede nueva puede no tener fila
        if pid not in por_producto:
            e = Existencia(producto_id=pid, sede_id=sede_id, cantidad=CERO)
            db.add(e)
            por_producto[pid] = e
    db.flush()
    return por_producto


def _cantidad_en(db: Session, producto_id: int, sede_id: int) -> Decimal:
    e = db.get(Existencia, (producto_id, sede_id))
    return Decimal(e.cantidad) if e else CERO


# ---------------------------------------------------------------- serialización
def serializar(mov: Movimiento, existencias: list[Existencia] | None = None, duplicado: bool = False) -> dict:
    return {
        "id": mov.id,
        "uuid_cliente": mov.uuid_cliente,
        "tipo": mov.tipo,
        "estado": mov.estado,
        "motivo": mov.motivo,
        "nota": mov.nota,
        "sede_origen_id": mov.sede_origen_id,
        "sede_origen": mov.sede_origen.nombre if mov.sede_origen else None,
        "sede_destino_id": mov.sede_destino_id,
        "sede_destino": mov.sede_destino.nombre if mov.sede_destino else None,
        "proveedor": mov.proveedor.nombre if mov.proveedor else None,
        "usuario": mov.usuario.nombre,
        "creado_en": mov.creado_en,
        "recibido_por": mov.recibido_por.nombre if mov.recibido_por else None,
        "recibido_en": mov.recibido_en,
        "detalles": [
            {
                "producto_id": d.producto_id,
                "codigo": d.producto.codigo,
                "nombre": d.producto.nombre,
                "unidad": d.producto.unidad.codigo,
                "cantidad": num(d.cantidad),
                "signo": d.signo,
                "costo_unitario": d.costo_unitario,
                "cantidad_recibida": None if d.cantidad_recibida is None else num(d.cantidad_recibida),
            }
            for d in mov.detalles
        ],
        "existencias": [
            {"producto_id": e.producto_id, "sede_id": e.sede_id, "cantidad": num(e.cantidad)}
            for e in (existencias or [])
        ],
        "duplicado": duplicado,
    }


def cargar_movimiento(db: Session, mov_id: int) -> Movimiento | None:
    return db.scalar(
        select(Movimiento)
        .where(Movimiento.id == mov_id)
        .options(selectinload(Movimiento.detalles).selectinload(DetalleMovimiento.producto))
    )


# ---------------------------------------------------------------- registrar movimiento
def registrar_movimiento(db: Session, datos: MovimientoIn, usuario: Usuario) -> tuple[dict, bool]:
    """Devuelve (movimiento serializado, creado). creado=False si el uuid ya existía (idempotencia)."""
    uuid = str(datos.uuid_cliente)
    previo = db.scalar(select(Movimiento).where(Movimiento.uuid_cliente == uuid))
    if previo is not None:
        return serializar(previo, duplicado=True), False

    tipo = datos.tipo
    if tipo == "ajuste" and not tiene_rol(usuario, "encargado"):
        raise ErrorNegocio(403, "SIN_PERMISO", "Solo el encargado o el propietario pueden registrar ajustes.")

    # Motivo
    motivo = (datos.motivo or MOTIVO_POR_DEFECTO.get(tipo) or "").strip()
    if not motivo:
        raise ErrorNegocio(422, "MOTIVO_OBLIGATORIO", "Un ajuste necesita un motivo.")
    if motivo not in MOTIVOS[tipo]:
        raise ErrorNegocio(
            422, "MOTIVO_INVALIDO", f"El motivo «{motivo}» no aplica a un movimiento de {tipo}.",
            permitidos=sorted(MOTIVOS[tipo]),
        )

    # Sedes según el tipo
    origen = destino = None
    if tipo == "entrada":
        destino = _sede(db, datos.sede_destino_id, "sede_destino")
        _exigir_sede_propia(usuario, destino.id, "registrar entradas")
    else:
        origen = _sede(db, datos.sede_origen_id, "sede_origen")
        _exigir_sede_propia(usuario, origen.id, f"registrar {tipo}s" if tipo != "traslado" else "enviar traslados")
    if tipo == "traslado":
        destino = _sede(db, datos.sede_destino_id, "sede_destino")
        if destino.id == origen.id:
            raise ErrorNegocio(422, "MISMA_SEDE", "La sede de destino debe ser distinta de la de origen.")

    # Proveedor
    proveedor = None
    if tipo == "entrada":
        if datos.proveedor_id is None and motivo == "compra":
            raise ErrorNegocio(422, "PROVEEDOR_OBLIGATORIO", "Una entrada por compra necesita el proveedor.")
        if datos.proveedor_id is not None:
            proveedor = db.get(Proveedor, datos.proveedor_id)
            if proveedor is None:
                raise no_encontrado("proveedor", proveedor_id=datos.proveedor_id)

    # Productos: existen, están activos y la cantidad respeta la unidad
    ids = [d.producto_id for d in datos.detalles]
    productos = {
        p.id: p for p in db.scalars(select(Producto).where(Producto.id.in_(ids))).all()
    }
    for d in datos.detalles:
        p = productos.get(d.producto_id)
        if p is None or not p.activo:
            raise ErrorNegocio(
                404, "PRODUCTO_NO_EXISTE", "Uno de los productos no existe o está inactivo.",
                producto_id=d.producto_id,
            )
        valor = d.cantidad_contada if tipo == "ajuste" else d.cantidad
        if not p.unidad.admite_decimales and valor != valor.to_integral_value():
            raise ErrorNegocio(
                422, "UNIDAD_NO_FRACCIONABLE",
                f"«{p.nombre}» se maneja por {p.unidad.nombre.lower()} completo(a); no admite decimales.",
                producto_id=p.id, unidad=p.unidad.codigo,
            )

    sede_afectada = destino.id if tipo == "entrada" else origen.id
    try:
        existencias = _bloquear_existencias(db, ids, sede_afectada)
        mov = Movimiento(
            uuid_cliente=uuid,
            tipo=tipo,
            estado="en_transito" if tipo == "traslado" else "aplicado",
            sede_origen_id=origen.id if origen else None,
            sede_destino_id=destino.id if destino else None,
            proveedor_id=proveedor.id if proveedor else None,
            usuario_id=usuario.id,
            motivo=motivo,
            nota=datos.nota,
        )

        for d in datos.detalles:
            p = productos[d.producto_id]
            e = existencias[p.id]
            actual = Decimal(e.cantidad)
            if tipo == "entrada":
                total_previo = sum((Decimal(x.cantidad) for x in p.existencias), CERO)
                if d.costo_unitario is not None and total_previo + d.cantidad > 0:
                    p.costo_promedio = (
                        Decimal(p.costo_promedio or 0) * total_previo + d.costo_unitario * d.cantidad
                    ) / (total_previo + d.cantidad)
                e.cantidad = actual + d.cantidad
                mov.detalles.append(DetalleMovimiento(producto_id=p.id, cantidad=d.cantidad, signo=1,
                                                      costo_unitario=d.costo_unitario))
            elif tipo in ("salida", "traslado"):
                if d.cantidad > actual:
                    otra = db.scalar(
                        select(Existencia).join(Sede)
                        .where(Existencia.producto_id == p.id, Existencia.sede_id != sede_afectada, Sede.activa)
                        .order_by(Existencia.cantidad.desc())
                    )
                    raise ErrorNegocio(
                        409, "STOCK_INSUFICIENTE",
                        f"No hay suficiente «{p.nombre}» en {origen.nombre}: hay {num(actual)} "
                        f"y pediste {num(d.cantidad)} {p.unidad.codigo}.",
                        producto_id=p.id, nombre=p.nombre, unidad=p.unidad.codigo,
                        disponible=float(num(actual)), solicitado=float(num(d.cantidad)),
                        otra_sede=(
                            {"sede_id": otra.sede_id, "sede": otra.sede.nombre, "cantidad": float(num(otra.cantidad))}
                            if otra else None
                        ),
                    )
                e.cantidad = actual - d.cantidad
                mov.detalles.append(DetalleMovimiento(producto_id=p.id, cantidad=d.cantidad, signo=-1,
                                                      costo_unitario=p.costo_promedio))
            else:  # ajuste: la cantidad contada reemplaza a la registrada y se guarda la diferencia
                diferencia = d.cantidad_contada - actual
                if diferencia == 0:
                    continue
                e.cantidad = d.cantidad_contada
                mov.detalles.append(DetalleMovimiento(producto_id=p.id, cantidad=abs(diferencia),
                                                      signo=1 if diferencia > 0 else -1,
                                                      costo_unitario=p.costo_promedio))

        if not mov.detalles:
            raise ErrorNegocio(422, "SIN_DIFERENCIAS",
                               "El conteo coincide con lo registrado; no hay nada que ajustar.")

        db.add(mov)
        db.commit()
    except IntegrityError:
        db.rollback()
        # Dos envíos simultáneos del mismo uuid desde la cola sin conexión
        previo = db.scalar(select(Movimiento).where(Movimiento.uuid_cliente == uuid))
        if previo is not None:
            return serializar(previo, duplicado=True), False
        raise
    except Exception:
        db.rollback()
        raise

    mov = cargar_movimiento(db, mov.id)
    afectadas = [db.get(Existencia, (d.producto_id, sede_afectada)) for d in mov.detalles]
    return serializar(mov, afectadas), True


# ---------------------------------------------------------------- recepción de traslados
def recibir_traslado(db: Session, mov_id: int, datos: RecepcionIn, usuario: Usuario) -> dict:
    mov = db.scalar(select(Movimiento).where(Movimiento.id == mov_id).with_for_update())
    if mov is None:
        raise no_encontrado("movimiento", movimiento_id=mov_id)
    if mov.tipo != "traslado":
        raise ErrorNegocio(409, "NO_ES_TRASLADO", "Solo los traslados se confirman como recibidos.")
    if mov.estado != "en_transito":
        raise ErrorNegocio(409, "TRASLADO_NO_EN_TRANSITO",
                           f"Este traslado ya está «{mov.estado}».", estado=mov.estado)
    if not tiene_rol(usuario, "encargado"):
        raise ErrorNegocio(403, "SIN_PERMISO", "Solo el encargado de la sede destino confirma la recepción.")
    _exigir_sede_propia(usuario, mov.sede_destino_id, "confirmar traslados")

    enviados = {d.producto_id: d for d in mov.detalles}
    recibidos = {d.producto_id: Decimal(d.cantidad) for d in mov.detalles}
    if datos.detalles:
        for linea in datos.detalles:
            if linea.producto_id not in enviados:
                raise ErrorNegocio(422, "PRODUCTO_NO_ENVIADO", "Ese producto no hace parte del traslado.",
                                   producto_id=linea.producto_id)
            if linea.cantidad_recibida > enviados[linea.producto_id].cantidad:
                raise ErrorNegocio(422, "RECIBIDO_MAYOR_QUE_ENVIADO",
                                   "No se puede recibir más de lo que se envió.",
                                   producto_id=linea.producto_id)
            recibidos[linea.producto_id] = linea.cantidad_recibida

    try:
        existencias = _bloquear_existencias(db, list(enviados), mov.sede_destino_id)
        diferencias = []
        for pid, det in enviados.items():
            r = recibidos[pid]
            det.cantidad_recibida = r
            existencias[pid].cantidad = Decimal(existencias[pid].cantidad) + r
            if r < det.cantidad:
                diferencias.append({"producto_id": pid, "nombre": det.producto.nombre,
                                    "enviado": num(det.cantidad), "recibido": num(r),
                                    "faltante": num(Decimal(det.cantidad) - r)})
        mov.estado = "recibido"
        mov.recibido_por_id = usuario.id
        mov.recibido_en = ahora()
        mov.nota_recepcion = datos.nota
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {
        "id": mov.id, "tipo": mov.tipo, "estado": mov.estado,
        "recibido_por": usuario.id, "recibido_en": mov.recibido_en,
        "diferencias": diferencias,
        "existencias": [{"producto_id": e.producto_id, "sede_id": e.sede_id, "cantidad": num(e.cantidad)}
                        for e in existencias.values()],
    }


# ---------------------------------------------------------------- kardex
def _efectos(mov: Movimiento, producto_id: int, sede_id: int):
    """Filas (fecha, cantidad con signo, texto) que un movimiento produce en un producto y una sede."""
    for d in mov.detalles:
        if d.producto_id != producto_id:
            continue
        c = Decimal(d.cantidad)
        if mov.tipo == "entrada" and mov.sede_destino_id == sede_id:
            yield mov.creado_en, c, f"Entrada{' de ' + mov.proveedor.nombre if mov.proveedor else ''}"
        elif mov.tipo == "salida" and mov.sede_origen_id == sede_id:
            yield mov.creado_en, -c, "Salida"
        elif mov.tipo == "ajuste" and mov.sede_origen_id == sede_id:
            yield mov.creado_en, c * d.signo, "Ajuste por conteo"
        elif mov.tipo == "traslado":
            if mov.sede_origen_id == sede_id:
                yield mov.creado_en, -c, f"Traslado a {mov.sede_destino.nombre}"
            if mov.sede_destino_id == sede_id and mov.estado == "recibido" and d.cantidad_recibida is not None:
                yield mov.recibido_en, Decimal(d.cantidad_recibida), f"Traslado desde {mov.sede_origen.nombre}"


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def kardex(db: Session, producto_id: int, sede_id: int, desde: date | None, hasta: date | None,
           pagina: int, tamano: int) -> dict:
    movs = db.scalars(
        select(Movimiento)
        .join(DetalleMovimiento)
        .where(DetalleMovimiento.producto_id == producto_id,
               (Movimiento.sede_origen_id == sede_id) | (Movimiento.sede_destino_id == sede_id),
               Movimiento.estado != "anulado")
        .options(selectinload(Movimiento.detalles))
        .distinct()
    ).all()

    eventos = []
    for m in movs:
        for fecha, cantidad, texto in _efectos(m, producto_id, sede_id):
            eventos.append((_aware(fecha), m, cantidad, texto))
    eventos.sort(key=lambda x: (x[0], x[1].id))

    inicio = datetime.combine(desde, time.min, TZ_BOGOTA) if desde else None
    fin = datetime.combine(hasta + timedelta(days=1), time.min, TZ_BOGOTA) if hasta else None

    saldo = CERO
    saldo_inicial = CERO
    filas = []
    for fecha, m, cantidad, texto in eventos:
        if inicio and fecha < inicio:
            saldo += cantidad
            saldo_inicial = saldo
            continue
        if fin and fecha >= fin:
            break
        saldo += cantidad
        filas.append({
            "id": m.id, "fecha": fecha, "tipo": m.tipo, "estado": m.estado,
            "cantidad": num(cantidad), "saldo": num(saldo),
            "usuario": m.usuario.nombre, "motivo": m.motivo, "detalle": texto,
        })

    # Más reciente primero, como se lee en el celular
    filas.reverse()
    total = len(filas)
    ini = (pagina - 1) * tamano
    return {
        "producto_id": producto_id, "sede_id": sede_id,
        "saldo_inicial": num(saldo_inicial), "saldo_final": num(saldo),
        "items": filas[ini:ini + tamano], "total": total, "pagina": pagina, "tamano": tamano,
    }


# ---------------------------------------------------------------- alertas
def alertas_stock_bajo(db: Session, sede_id: int | None) -> dict:
    sedes = db.scalars(select(Sede).where(Sede.activa)).all()
    productos = db.scalars(
        select(Producto).where(Producto.activo).options(selectinload(Producto.existencias))
        .order_by(Producto.nombre)
    ).all()
    items = []
    for p in productos:
        cant = {e.sede_id: Decimal(e.cantidad) for e in p.existencias}
        minimo = Decimal(p.stock_minimo)
        for s in sedes:
            if sede_id and s.id != sede_id:
                continue
            c = cant.get(s.id, CERO)
            if c > minimo:
                continue
            otras = [cant.get(o.id, CERO) - minimo for o in sedes if o.id != s.id]
            items.append({
                "producto_id": p.id, "codigo": p.codigo, "nombre": p.nombre, "unidad": p.unidad.codigo,
                "sede_id": s.id, "sede": s.nombre,
                "cantidad": num(c), "stock_minimo": num(minimo), "estado": estado_de(c, minimo),
                # Repone hasta el doble del mínimo (criterio del Momento 2)
                "sugerido_pedir": num(max(minimo * 2 - c, CERO)),
                # Lo que la otra sede podría trasladar sin quedar ella bajo su mínimo
                "disponible_otra_sede": num(max(max(otras, default=CERO), CERO)),
            })
    items.sort(key=lambda i: (i["estado"] != "agotado", i["sede"], i["nombre"]))
    return {"generado_en": datetime.now(TZ_BOGOTA), "items": items}
