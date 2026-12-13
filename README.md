# Sistema de inventarios · Ferretería de Usme

Aplicación web progresiva (PWA) para controlar el inventario de una ferretería familiar con dos sedes en Usme, Bogotá: **Santa Librada** y **La Aurora**. Responde en segundos «¿lo tiene?» para las dos sedes, registra entradas, salidas, traslados y ajustes con su responsable, y avisa qué productos están por debajo del mínimo.

Proyecto integrador del curso **Web y sistemas móviles**, Universidad Cooperativa de Colombia (Momento 3: implementación y despliegue).
Autor: **Edgar Arturo Garcia Orjuela**.

| | Enlace |
|---|---|
| Frontend (Netlify) | <https://sistemainventariosucc.netlify.app> |
| API (Render) | <https://inventario-api-7iee.onrender.com> |
| Documentación interactiva de la API | <https://inventario-api-7iee.onrender.com/docs> |

> El backend usa el plan gratuito de Render: si nadie lo ha usado en 15 minutos, la primera petición tarda cerca de un minuto mientras el servidor despierta. La aplicación lo avisa en pantalla.

**Usuarios de demostración** (contraseña `Ferreteria2026`):

| Correo | Rol | Sede |
|---|---|---|
| `laura@ferreteria.co` | Auxiliar | Santa Librada |
| `andres@ferreteria.co` | Encargado | Santa Librada |
| `jorge@ferreteria.co` | Encargado | La Aurora |
| `rosa@ferreteria.co` | Propietaria | Ambas |

---

## Contenido

1. [Funcionalidades](#funcionalidades)
2. [Arquitectura](#arquitectura)
3. [Tecnologías](#tecnologías)
4. [Estructura del repositorio](#estructura-del-repositorio)
5. [Ejecutar en local](#ejecutar-en-local)
6. [API REST](#api-rest)
7. [Pruebas](#pruebas)
8. [Despliegue](#despliegue)
9. [Capturas](#capturas)
10. [Retos, aprendizajes y mejoras futuras](#retos-aprendizajes-y-mejoras-futuras)

---

## Funcionalidades

- **Inicio de sesión con roles** (auxiliar, encargado, propietaria). Los permisos se verifican en el servidor; la interfaz atenúa lo que el rol no puede hacer.
- **Existencias por sede**: búsqueda por nombre o código, filtros rápidos *OK / Bajo / Agotado* con contador y columnas para las dos sedes.
- **Registro de movimientos** con varias líneas por movimiento:
  - *Entrada* con proveedor y costo unitario (actualiza el costo promedio).
  - *Salida* por venta, merma o devolución, sin permitir stock negativo.
  - *Traslado* entre sedes, que queda **en tránsito** hasta que el encargado de destino confirma lo que llegó (y registra faltantes).
  - *Ajuste* por conteo físico: se escribe lo contado y el sistema calcula la diferencia. Solo encargado o propietaria.
- **Unidades fraccionables**: metros de cable, kilos de puntilla y galones admiten decimales; tubos, bultos y unidades no.
- **Detalle de producto con kardex**: cada movimiento con su responsable, la cantidad con signo y el saldo resultante.
- **Alertas de reposición**: productos en o bajo el mínimo, cantidad sugerida para pedir y cuánto podría trasladar la otra sede.
- **Catálogo (CRUD)** para la propietaria: crear, editar e inactivar productos (borrado lógico que conserva el historial).
- **Funciona con mala señal**: si no hay conexión al guardar, el movimiento queda en una cola del celular y se envía solo al volver la red, sin duplicarse.
- **Mensajes claros**: confirmaciones, indicadores de carga y errores de negocio traducidos al lenguaje de la ferretería (p. ej. «hay 18 y pediste 25» con la opción *Ajustar a 18*).

## Arquitectura

Arquitectura cliente–servidor en tres capas, tal como se diseñó en el Momento 2. El frontend nunca habla con la base de datos: todas las reglas de negocio viven en la API.

```mermaid
flowchart LR
  subgraph Cliente["Celular / navegador (Netlify)"]
    UI["PWA React + Vite<br/>pantallas y validación inmediata"]
    SW["Service worker<br/>app sin conexión"]
    COLA["Cola local<br/>movimientos pendientes"]
  end
  subgraph Servidor["API FastAPI (Render)"]
    R["Routers /api/v1<br/>auth · productos · existencias<br/>movimientos · alertas"]
    S["Servicios<br/>reglas de inventario en una transacción"]
    SEG["Seguridad<br/>JWT + bcrypt + roles"]
  end
  DB[("PostgreSQL (Render)<br/>9 tablas, CHECK cantidad ≥ 0")]
  UI -- "HTTPS + JSON<br/>Authorization: Bearer" --> R
  COLA -. "reintento idempotente<br/>(uuid_cliente)" .-> R
  R --> SEG
  R --> S
  S -- "SQLAlchemy<br/>SELECT … FOR UPDATE" --> DB
```

**Flujo de una salida:** la interfaz prevalida (cantidad > 0, decimales según la unidad, aviso si no alcanza) → la API vuelve a validar todo, verifica rol y sede, bloquea las filas de existencia (`SELECT … FOR UPDATE`), descuenta y guarda cabecera + detalle en **una sola transacción** → responde `201` con el nuevo stock, o `409 STOCK_INSUFICIENTE` con lo disponible y lo que hay en la otra sede → la interfaz muestra la confirmación o las opciones.

**Modelo de datos** (9 entidades): `sede`, `usuario`, `categoria`, `unidad_medida`, `producto`, `existencia` (PK producto + sede, `CHECK cantidad >= 0`), `proveedor`, `movimiento` (cabecera con tipo, estado y `uuid_cliente` único) y `detalle_movimiento` (`CHECK cantidad > 0`).

## Tecnologías

| Capa | Tecnología | Para qué |
|---|---|---|
| Frontend | React 19, Vite 8, React Router 7 | Interfaz de una sola página, rápida de compilar |
| | vite-plugin-pwa (Workbox) | Instalable en el celular y abre sin conexión |
| | `fetch` nativo | Comunicación con la API (cliente propio en `src/api/client.js`) |
| Backend | Python 3.13, FastAPI | API REST con validación Pydantic y documentación OpenAPI automática |
| | SQLAlchemy 2 | Acceso a datos y transacciones |
| | PyJWT + bcrypt | Sesiones con token y contraseñas con hash |
| Base de datos | PostgreSQL 16 (producción), SQLite (desarrollo) | Datos relacionales con restricciones |
| Pruebas | pytest + TestClient, Postman / Newman | 27 pruebas automáticas y 38 peticiones con 62 verificaciones |
| Despliegue | Render (API + PostgreSQL), Netlify (frontend) | Planes gratuitos, despliegue automático desde GitHub |

## Estructura del repositorio

```
├── backend/
│   ├── app/
│   │   ├── main.py            # app FastAPI, CORS, routers en /api/v1, /health
│   │   ├── core/              # configuración, seguridad (JWT, bcrypt, roles), errores
│   │   ├── models/            # 9 tablas SQLAlchemy
│   │   ├── schemas/           # contratos JSON (Pydantic)
│   │   ├── routers/           # auth, catalogos, productos, existencias, movimientos, alertas
│   │   ├── services/          # reglas de negocio del inventario (único que modifica existencias)
│   │   ├── db.py              # motor y sesión
│   │   └── seed.py            # datos de demostración
│   ├── tests/test_api.py      # pruebas de integración
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/               # cliente HTTP, cola sin conexión, hook useApi
│   │   ├── context/           # sesión y mensajes (toasts)
│   │   ├── components/        # Layout, buscador de productos, recepción de traslados, UI
│   │   └── pages/             # Login, Inicio, Existencias, RegistrarMovimiento, ProductoDetalle,
│   │                          # Movimientos, Alertas, Catalogo, ProductoForm
│   └── vite.config.js
├── postman/                   # colección de pruebas de la API
├── docs/                      # capturas y resultados de pruebas
├── render.yaml                # Blueprint de Render (API + base de datos)
└── netlify.toml               # configuración de Netlify
```

## Ejecutar en local

Requisitos: **Python 3.11+** y **Node.js 20+**.

### Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    ·    macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

La API queda en <http://localhost:8000> y la documentación interactiva en <http://localhost:8000/docs>. Sin configurar nada usa SQLite (`backend/inventario.db`) y carga los datos de demostración la primera vez. Para usar PostgreSQL, copia `.env.example` como `.env` o define `DATABASE_URL`.

| Variable | Por defecto | Descripción |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./inventario.db` | Cadena de conexión (acepta `postgres://…` de Render) |
| `JWT_SECRET` | secreto de desarrollo | Clave para firmar los tokens. **Cambiar en producción** |
| `JWT_HORAS` | `8` | Duración de la sesión |
| `CORS_ORIGINS` | `http://localhost:5173` | Orígenes permitidos, separados por coma |
| `SEED_DEMO` | `true` | Carga los datos de demostración si la base está vacía |

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Abre <http://localhost:5173>. Por defecto apunta a `http://localhost:8000`; para otra API crea `frontend/.env` con `VITE_API_URL=https://tu-api.onrender.com`.

## API REST

Base: `/api/v1`. Todas las rutas (menos el login) exigen `Authorization: Bearer <token>`. Los errores siempre tienen la forma `{"detail": {"codigo": "...", "mensaje": "...", ...datos}}`.

| Método | Ruta | Operación | Rol mínimo |
|---|---|---|---|
| POST | `/auth/login` | Iniciar sesión y obtener el token | Público |
| GET | `/auth/me` | Usuario de la sesión | auxiliar |
| GET | `/sedes`, `/categorias`, `/unidades`, `/proveedores` | Listas para formularios | auxiliar |
| GET | `/productos?q=&categoria_id=&pagina=&tamano=` | Buscar y listar productos activos | auxiliar |
| GET | `/productos/{id}` | Detalle con existencias por sede | auxiliar |
| POST | `/productos` | Crear producto (existencia 0 en cada sede) | propietario |
| PUT | `/productos/{id}` | Actualizar nombre, categoría, unidad, precio, mínimo | propietario |
| DELETE | `/productos/{id}` | Inactivar (borrado lógico; 409 si aún tiene stock) | propietario |
| GET | `/existencias?sede_id=&estado=&q=` | Existencias por sede con estado y contadores | auxiliar |
| POST | `/movimientos` | Registrar entrada, salida, traslado o ajuste | auxiliar (ajuste: encargado) |
| GET | `/movimientos?sede_id=&producto_id=&tipo=&estado=&desde=&hasta=` | Historial con filtros | auxiliar |
| GET | `/movimientos/kardex?producto_id=&sede_id=` | Kardex con saldo tras cada movimiento | auxiliar |
| GET | `/movimientos/{id}` | Detalle de un movimiento | auxiliar |
| PUT | `/movimientos/{id}/recepcion` | Confirmar la llegada de un traslado | encargado de la sede destino |
| GET | `/alertas/stock-bajo?sede_id=` | Productos en o bajo el mínimo, con cantidad sugerida | encargado |
| GET | `/health` | Estado de la API y la base | Público |

**Reglas de negocio validadas en el servidor**

| Regla | Respuesta |
|---|---|
| Cantidad cero o negativa | `422 DATOS_INVALIDOS` |
| Producto que no existe o está inactivo | `404 PRODUCTO_NO_EXISTE` |
| Salida o traslado mayor que la existencia | `409 STOCK_INSUFICIENTE` (con `disponible` y `otra_sede`); no cambia nada |
| Decimales en una unidad entera (tubos, bultos…) | `422 UNIDAD_NO_FRACCIONABLE` |
| Auxiliar o encargado registrando en otra sede | `403 SEDE_AJENA` |
| Ajuste por un auxiliar | `403 SIN_PERMISO` |
| Código de producto repetido | `409 CODIGO_REPETIDO` |
| Mismo `uuid_cliente` enviado dos veces | `200` con el movimiento original, sin duplicar |
| Recibir un traslado ya recibido | `409 TRASLADO_NO_EN_TRANSITO` |
| Cantidad negativa escrita directo en la base | rechazada por `CHECK (cantidad >= 0)` |

Ejemplo de salida rechazada:

```http
POST /api/v1/movimientos
{"uuid_cliente": "6f1c…", "tipo": "salida", "sede_origen_id": 1, "motivo": "venta",
 "detalles": [{"producto_id": 1, "cantidad": 25}]}

409 Conflict
{"detail": {"codigo": "STOCK_INSUFICIENTE",
  "mensaje": "No hay suficiente «Tubo PVC sanitario 4\" x 3 m» en Santa Librada: hay 18 y pediste 25 tubo.",
  "producto_id": 1, "disponible": 18, "solicitado": 25,
  "otra_sede": {"sede_id": 2, "sede": "La Aurora", "cantidad": 7}}}
```

## Pruebas

**Automáticas (pytest)**: 27 pruebas de integración que levantan la API contra una base temporal con los datos de demostración. Cubren autenticación, CRUD, todas las reglas de negocio, traslados con faltantes, idempotencia, kardex y alertas. Pasan con SQLite y con PostgreSQL 16.

```bash
cd backend
pytest -v
# Contra PostgreSQL:
DATABASE_URL=postgresql://usuario:clave@localhost:5432/inventario_test pytest -v
```

**Postman**: importa `postman/inventario-ferreteria.postman_collection.json` y ejecútala completa con el *Collection Runner* (38 peticiones, 62 verificaciones). Para probar producción cambia la variable `base_url` por `https://TU-API.onrender.com/api/v1`. También corre por consola:

```bash
npx newman run postman/inventario-ferreteria.postman_collection.json
```

Los resultados están en [`docs/pruebas/`](docs/pruebas).

**Manuales (interfaz)**: registro de entradas, salidas, traslados y ajustes; actualización del stock y del kardex; recepción con faltante; mensajes de stock insuficiente; navegación entre pantallas; modo sin conexión y sincronización. Ver capturas.

## Despliegue

### 1. Backend y base de datos en Render

1. Crea una cuenta en <https://render.com> e inicia sesión con GitHub.
2. **New → Blueprint** → elige este repositorio. Render lee `render.yaml` y crea la base PostgreSQL `inventario-db` y el servicio web `inventario-api`.
3. Cuando pida `CORS_ORIGINS`, escribe por ahora `*` (luego se cambia por la URL de Netlify).
4. Al terminar, abre `https://inventario-api-7iee.onrender.com/health`: debe responder `{"estado":"ok", … "base_de_datos":"postgresql"}`.

> La base gratuita de Render vence a los 30 días; después se crea otra y la API la vuelve a sembrar sola.

### 2. Frontend en Netlify

1. Crea una cuenta en <https://netlify.com> con GitHub → **Add new site → Import an existing project** → este repositorio. Netlify toma la configuración de `netlify.toml`.
2. La URL de la API ya está en `netlify.toml` (`VITE_API_URL`). Vite la copia dentro del JavaScript al compilar, así que si cambia hay que hacer un nuevo deploy.
3. **Deploy**. Copia la URL del sitio (en este proyecto, `https://sistemainventariosucc.netlify.app`).
4. Vuelve a Render → `inventario-api` → **Environment** → cambia `CORS_ORIGINS` por esa URL → **Save** (se redespliega solo).

### 3. Verificación en producción

- [ ] `GET /health` responde `ok` con `postgresql`.
- [ ] `/docs` abre la documentación interactiva.
- [ ] El frontend inicia sesión con un usuario de demostración.
- [ ] Una salida descuenta el stock y aparece en el kardex.
- [ ] La colección de Postman pasa completa con `base_url` de producción.

> Si el navegador sigue llamando a una URL anterior después de un deploy, es el service worker de la PWA: F12 → Application → Service workers → **Unregister** y recarga con Ctrl + Shift + R.

## Capturas

| Inicio de sesión | Inicio (auxiliar) | Existencias por sede | Detalle y kardex |
|---|---|---|---|
| ![Login](docs/capturas/01-login.png) | ![Inicio](docs/capturas/02-inicio-auxiliar.png) | ![Existencias](docs/capturas/03-existencias.png) | ![Kardex](docs/capturas/05-detalle-kardex.png) |

| Stock insuficiente | Salida confirmada | Recepción de traslado | Alertas de reposición |
|---|---|---|---|
| ![Stock insuficiente](docs/capturas/07-salida-stock-insuficiente.png) | ![Confirmada](docs/capturas/08-salida-confirmada.png) | ![Recepción](docs/capturas/11-recepcion-traslado.png) | ![Alertas](docs/capturas/10-alertas-encargado.png) |

| Entrada con varias líneas | Ajuste por conteo | Sin conexión | Sincronizado |
|---|---|---|---|
| ![Entrada](docs/capturas/13-entrada-varias-lineas.png) | ![Ajuste](docs/capturas/15-ajuste-conteo.png) | ![Sin conexión](docs/capturas/17-cola-pendiente.png) | ![Sincronizado](docs/capturas/18-sincronizado.png) |

## Retos, aprendizajes y mejoras futuras

**Retos**

- *Que el stock nunca se descuadre.* Se resolvió con una regla única: solo el servicio de movimientos modifica `existencia`, siempre dentro de la misma transacción que guarda el movimiento, con bloqueo de filas y una restricción `CHECK` como última defensa.
- *Trabajar con mala señal sin duplicar ventas.* Cada movimiento lleva un `uuid_cliente` generado en el celular; si se reintenta, la API devuelve el original.
- *Decimales sin errores de redondeo.* `NUMERIC(12,3)` en la base y `Decimal` en Python; la regla de decimales depende de la unidad de medida.
- *Diferencias entre SQLite y PostgreSQL* (zonas horarias, tipos numéricos): las pruebas se corren contra ambos motores.

**Aprendizajes**

- Un contrato de API claro (esquemas Pydantic + `/docs`) hace que el frontend y el backend avancen sin adivinar.
- Validar dos veces no es redundante: el cliente da retroalimentación inmediata y el servidor protege los datos.
- Los mensajes de error son parte del diseño: un `409` con «hay 18 y pediste 25» y una acción sugerida vale más que «error».

**Mejoras futuras**

- Lectura de códigos de barras con la cámara.
- Anular movimientos con contramovimiento y botón «Deshacer».
- Reportes de rotación y productos sin movimiento por periodo.
- Tarea programada que envíe las alertas cada mañana y notificaciones push.
- Gestión de usuarios y proveedores desde la interfaz; recuperación de contraseña.
- Migraciones con Alembic y respaldos automáticos de la base.
- Integración con caja o facturación electrónica para no registrar la venta dos veces.
