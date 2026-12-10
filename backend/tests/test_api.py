"""Pruebas de integración de la API contra una base SQLite temporal con los datos de demostración.

Ejecutar:  cd backend && pytest -v
"""
import os
import tempfile
import uuid

import pytest

_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp.name}")
os.environ["SEED_DEMO"] = "true"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

API = "/api/v1"
CLAVE = "Ferreteria2026"
SANTA_LIBRADA, LA_AURORA = 1, 2


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c
    os.unlink(_tmp.name)


def _token(client, correo):
    r = client.post(f"{API}/auth/login", json={"correo": correo, "clave": CLAVE})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def laura(client):  # auxiliar, Santa Librada
    return _token(client, "laura@ferreteria.co")


@pytest.fixture(scope="session")
def andres(client):  # encargado, Santa Librada
    return _token(client, "andres@ferreteria.co")


@pytest.fixture(scope="session")
def jorge(client):  # encargado, La Aurora
    return _token(client, "jorge@ferreteria.co")


@pytest.fixture(scope="session")
def rosa(client):  # propietaria
    return _token(client, "rosa@ferreteria.co")


def _producto(client, h, codigo):
    items = client.get(f"{API}/productos", params={"q": codigo}, headers=h).json()["items"]
    return client.get(f"{API}/productos/{items[0]['id']}", headers=h).json()


def _stock(prod, sede_id):
    return next(e["cantidad"] for e in prod["existencias"] if e["sede_id"] == sede_id)


def _mov(**datos):
    return {"uuid_cliente": str(uuid.uuid4()), **datos}


# ------------------------------------------------------------------ autenticación
def test_health(client):
    assert client.get("/health").json()["estado"] == "ok"


def test_login_incorrecto_no_revela_cual_dato_fallo(client):
    r = client.post(f"{API}/auth/login", json={"correo": "laura@ferreteria.co", "clave": "mala"})
    assert r.status_code == 401
    assert r.json()["detail"]["codigo"] == "CREDENCIALES_INVALIDAS"


def test_sin_token_responde_401(client):
    r = client.get(f"{API}/productos")
    assert r.status_code == 401 and r.json()["detail"]["codigo"] == "SIN_SESION"


def test_token_invalido_responde_401(client):
    r = client.get(f"{API}/productos", headers={"Authorization": "Bearer abc.def.ghi"})
    assert r.status_code == 401


# ------------------------------------------------------------------ productos (CRUD)
def test_buscar_productos(client, laura):
    r = client.get(f"{API}/productos", params={"q": "pvc"}, headers=laura).json()
    assert r["total"] >= 2 and all("PVC" in p["nombre"] for p in r["items"])


def test_detalle_con_existencias_por_sede(client, laura):
    p = _producto(client, laura, "10234")
    assert _stock(p, SANTA_LIBRADA) == 18 and _stock(p, LA_AURORA) == 7
    assert {e["estado"] for e in p["existencias"]} == {"ok", "bajo"}


def test_producto_inexistente_404(client, laura):
    r = client.get(f"{API}/productos/99999", headers=laura)
    assert r.status_code == 404 and r.json()["detail"]["codigo"] == "PRODUCTO_NO_EXISTE"


def test_auxiliar_no_puede_crear_producto(client, laura):
    r = client.post(f"{API}/productos", headers=laura, json={
        "codigo": "X1", "nombre": "Prueba", "categoria_id": 1, "unidad_id": 1, "precio_venta": 1, "stock_minimo": 1})
    assert r.status_code == 403


def test_crud_producto_completo(client, rosa):
    nuevo = {"codigo": "70001", "nombre": "Llave de paso 1/2", "categoria_id": 1, "unidad_id": 1,
             "precio_venta": 15000, "stock_minimo": 4}
    r = client.post(f"{API}/productos", json=nuevo, headers=rosa)
    assert r.status_code == 201
    pid = r.json()["id"]
    assert all(e["cantidad"] == 0 for e in r.json()["existencias"])

    assert client.post(f"{API}/productos", json=nuevo, headers=rosa).status_code == 409  # código repetido

    cambio = {k: v for k, v in nuevo.items() if k != "codigo"} | {"precio_venta": 16500}
    r = client.put(f"{API}/productos/{pid}", json=cambio, headers=rosa)
    assert r.status_code == 200 and r.json()["precio_venta"] == 16500

    assert client.delete(f"{API}/productos/{pid}", headers=rosa).status_code == 204
    assert client.get(f"{API}/productos/{pid}", headers=rosa).status_code == 404  # inactivo


def test_validacion_de_datos_422(client, rosa):
    r = client.post(f"{API}/productos", headers=rosa, json={
        "codigo": "X2", "nombre": "Prueba", "categoria_id": 1, "unidad_id": 1, "precio_venta": -5, "stock_minimo": 1})
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "DATOS_INVALIDOS"


def test_no_se_inactiva_producto_con_existencias(client, rosa):
    p = _producto(client, rosa, "10234")
    r = client.delete(f"{API}/productos/{p['id']}", headers=rosa)
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "PRODUCTO_CON_EXISTENCIAS"


# ------------------------------------------------------------------ movimientos
def test_entrada_varias_lineas_suma_stock(client, andres):
    tubo, cable = _producto(client, andres, "10234"), _producto(client, andres, "20110")
    r = client.post(f"{API}/movimientos", headers=andres, json=_mov(
        tipo="entrada", sede_destino_id=SANTA_LIBRADA, proveedor_id=1, motivo="compra",
        detalles=[{"producto_id": tubo["id"], "cantidad": 20, "costo_unitario": 29000},
                  {"producto_id": cable["id"], "cantidad": 2.5, "costo_unitario": 3100}]))
    assert r.status_code == 201, r.text
    nuevo = {e["producto_id"]: e["cantidad"] for e in r.json()["existencias"]}
    assert nuevo[tubo["id"]] == _stock(tubo, SANTA_LIBRADA) + 20
    assert nuevo[cable["id"]] == _stock(cable, SANTA_LIBRADA) + 2.5
    assert len(r.json()["detalles"]) == 2


def test_salida_sin_stock_suficiente_no_cambia_nada(client, laura):
    tubo = _producto(client, laura, "10234")
    antes = _stock(tubo, SANTA_LIBRADA)
    r = client.post(f"{API}/movimientos", headers=laura, json=_mov(
        tipo="salida", sede_origen_id=SANTA_LIBRADA, motivo="venta",
        detalles=[{"producto_id": tubo["id"], "cantidad": antes + 7}]))
    assert r.status_code == 409
    d = r.json()["detail"]
    assert d["codigo"] == "STOCK_INSUFICIENTE" and d["disponible"] == antes and d["otra_sede"]["sede_id"] == LA_AURORA
    assert _stock(_producto(client, laura, "10234"), SANTA_LIBRADA) == antes


def test_salida_valida_descuenta(client, laura):
    tubo = _producto(client, laura, "10234")
    antes = _stock(tubo, SANTA_LIBRADA)
    r = client.post(f"{API}/movimientos", headers=laura, json=_mov(
        tipo="salida", sede_origen_id=SANTA_LIBRADA, motivo="venta",
        detalles=[{"producto_id": tubo["id"], "cantidad": 3}]))
    assert r.status_code == 201
    assert r.json()["existencias"][0]["cantidad"] == antes - 3


def test_cantidad_negativa_o_cero_rechazada(client, laura):
    for cantidad in (0, -4):
        r = client.post(f"{API}/movimientos", headers=laura, json=_mov(
            tipo="salida", sede_origen_id=SANTA_LIBRADA, detalles=[{"producto_id": 1, "cantidad": cantidad}]))
        assert r.status_code == 422


def test_decimales_solo_si_la_unidad_los_admite(client, laura):
    tubo = _producto(client, laura, "10234")
    r = client.post(f"{API}/movimientos", headers=laura, json=_mov(
        tipo="salida", sede_origen_id=SANTA_LIBRADA, detalles=[{"producto_id": tubo["id"], "cantidad": 1.5}]))
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "UNIDAD_NO_FRACCIONABLE"


def test_producto_inexistente_en_movimiento(client, laura):
    r = client.post(f"{API}/movimientos", headers=laura, json=_mov(
        tipo="salida", sede_origen_id=SANTA_LIBRADA, detalles=[{"producto_id": 99999, "cantidad": 1}]))
    assert r.status_code == 404 and r.json()["detail"]["codigo"] == "PRODUCTO_NO_EXISTE"


def test_auxiliar_no_registra_en_otra_sede(client, laura):
    r = client.post(f"{API}/movimientos", headers=laura, json=_mov(
        tipo="salida", sede_origen_id=LA_AURORA, detalles=[{"producto_id": 1, "cantidad": 1}]))
    assert r.status_code == 403 and r.json()["detail"]["codigo"] == "SEDE_AJENA"


def test_auxiliar_no_puede_ajustar(client, laura):
    r = client.post(f"{API}/movimientos", headers=laura, json=_mov(
        tipo="ajuste", sede_origen_id=SANTA_LIBRADA, motivo="conteo_fisico",
        detalles=[{"producto_id": 1, "cantidad_contada": 10}]))
    assert r.status_code == 403


def test_ajuste_por_conteo_registra_diferencia(client, andres):
    puntilla = _producto(client, andres, "40010")
    antes = _stock(puntilla, SANTA_LIBRADA)
    r = client.post(f"{API}/movimientos", headers=andres, json=_mov(
        tipo="ajuste", sede_origen_id=SANTA_LIBRADA, motivo="conteo_fisico",
        detalles=[{"producto_id": puntilla["id"], "cantidad_contada": antes - 1.25}]))
    assert r.status_code == 201, r.text
    det = r.json()["detalles"][0]
    assert det["signo"] == -1 and det["cantidad"] == 1.25


def test_ajuste_sin_motivo_rechazado(client, andres):
    r = client.post(f"{API}/movimientos", headers=andres, json=_mov(
        tipo="ajuste", sede_origen_id=SANTA_LIBRADA, detalles=[{"producto_id": 1, "cantidad_contada": 3}]))
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "MOTIVO_OBLIGATORIO"


def test_idempotencia_cola_sin_conexion(client, laura):
    cuerpo = _mov(tipo="salida", sede_origen_id=SANTA_LIBRADA, motivo="venta",
                  detalles=[{"producto_id": _producto(client, laura, "20145")["id"], "cantidad": 1}])
    r1 = client.post(f"{API}/movimientos", headers=laura, json=cuerpo)
    r2 = client.post(f"{API}/movimientos", headers=laura, json=cuerpo)  # reintento
    assert r1.status_code == 201 and r2.status_code == 200
    assert r1.json()["id"] == r2.json()["id"] and r2.json()["duplicado"] is True


def test_traslado_en_transito_y_recepcion_con_faltante(client, andres, jorge):
    cemento = _producto(client, andres, "50001")
    sl, la = _stock(cemento, SANTA_LIBRADA), _stock(cemento, LA_AURORA)
    r = client.post(f"{API}/movimientos", headers=andres, json=_mov(
        tipo="traslado", sede_origen_id=SANTA_LIBRADA, sede_destino_id=LA_AURORA,
        detalles=[{"producto_id": cemento["id"], "cantidad": 4}]))
    assert r.status_code == 201 and r.json()["estado"] == "en_transito"
    mov_id = r.json()["id"]

    # En tránsito: salió del origen y aún no llega al destino
    c = _producto(client, andres, "50001")
    assert _stock(c, SANTA_LIBRADA) == sl - 4 and _stock(c, LA_AURORA) == la

    # El encargado de la sede de origen no puede confirmar
    assert client.put(f"{API}/movimientos/{mov_id}/recepcion", json={}, headers=andres).status_code == 403

    r = client.put(f"{API}/movimientos/{mov_id}/recepcion", headers=jorge, json={
        "detalles": [{"producto_id": cemento["id"], "cantidad_recibida": 3}], "nota": "Un bulto roto"})
    assert r.status_code == 200 and r.json()["estado"] == "recibido"
    assert r.json()["diferencias"][0]["faltante"] == 1
    assert _stock(_producto(client, jorge, "50001"), LA_AURORA) == la + 3

    # No se puede recibir dos veces
    assert client.put(f"{API}/movimientos/{mov_id}/recepcion", json={}, headers=jorge).status_code == 409


def test_kardex_saldo_cuadra_con_existencia(client, laura):
    tubo = _producto(client, laura, "10234")
    k = client.get(f"{API}/movimientos/kardex", params={"producto_id": tubo["id"], "sede_id": SANTA_LIBRADA},
                   headers=laura).json()
    assert k["saldo_final"] == _stock(tubo, SANTA_LIBRADA)
    assert k["items"][0]["saldo"] == k["saldo_final"]


def test_historial_filtra_traslados_en_transito(client, laura):
    r = client.get(f"{API}/movimientos", params={"estado": "en_transito"}, headers=laura).json()
    assert r["total"] >= 1 and all(m["tipo"] == "traslado" for m in r["items"])


# ------------------------------------------------------------------ existencias y alertas
def test_existencias_con_filtro_de_estado(client, laura):
    r = client.get(f"{API}/existencias", params={"estado": "agotado"}, headers=laura).json()
    assert r["total"] == r["resumen"]["agotado"] >= 1
    assert all(i["estado"] == "agotado" for i in r["items"])


def test_alertas_solo_para_encargado(client, laura, andres):
    assert client.get(f"{API}/alertas/stock-bajo", headers=laura).status_code == 403
    r = client.get(f"{API}/alertas/stock-bajo", params={"sede_id": SANTA_LIBRADA}, headers=andres).json()
    assert r["items"] and all(i["cantidad"] <= i["stock_minimo"] for i in r["items"])
    assert all(i["sugerido_pedir"] == max(2 * i["stock_minimo"] - i["cantidad"], 0) for i in r["items"])
