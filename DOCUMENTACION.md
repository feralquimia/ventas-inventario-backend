# Documentación del Proyecto

**Ruta raíz:** `E:\REFRIGERACION\ventas_inventario_FIXED\ventas_inventario`  
**Generado:** `2026-01-19 18:18:36`  
**Archivos incluidos:** `38`

## Exclusiones por defecto

- Directorios: .cache, .git, .history, .idea, .mypy_cache, .pytest_cache, .ruff_cache, .tox, .venv, .vscode, **pycache**, build, dist, node_modules, venv
- Archivos: .DS_Store, Thumbs.db
- Extensiones: .7z, .a, .avi, .bin, .bmp, .bz2, .class, .db, .dll, .exe, .gif, .gz, .ico, .jpeg, .jpg, .lib, .mkv, .mov, .mp3, .mp4, .o, .pdf, .png, .pyc, .pyd, .pyo, .rar, .so, .sqlite, .sqlite3, .tar, .tiff, .wav, .webp, .xz, .zip
- Nota: `.env` se excluye (usa `--include-env` si lo quieres incluir)

## Árbol del proyecto (tree)

```text
ventas_inventario/
  app/
    __init__.py
    api/
      __init__.py
      auth.py
      base.py
      cajero.py
      clientes.py
      productos.py
      proveedores.py
      reportes.py
      reportes/
        pdf.py
        queries.py
        routes.py
        utils.py
      reportes_backup_2026_01_19.py
      usuarios.py
    extensions.py
    middleware/
      __init__.py
      roles.py
    models/
      __init__.py
      base.py
      cliente.py
      producto.py
      proveedor.py
      usuario.py
      venta.py
    seed.py
  config.py
  DOCUMENTACION.md
  documentar_proyecto.py
  migrations/
    alembic.ini
    env.py
    README
    script.py.mako
    versions/
      d814230f83f4_initial.py
  package-lock.json
  README.md
  requirements.txt
  run.py
```

## Contenido de archivos

### `app/__init__.py`

- Tamaño: `1586` bytes
- Modificado: `2026-01-19 17:41:39`

```python
from flask import Flask, request
from config import Config
from .extensions import db, migrate, jwt, cors

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)

    cors.init_app(
        app,
        resources={r"/api/*": {"origins": ["http://localhost:5173"]}},
        allow_headers=["Content-Type", "Authorization"],
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    )



    # Importar modelos para migraciones
    from app import models  # noqa: F401

    # Blueprints
    from app.api.auth import bp as auth_bp
    from app.api.productos import bp as productos_bp
    from app.api.clientes import bp as clientes_bp
    from app.api.cajero import bp as cajero_bp
    from app.api.reportes import bp as reportes_bp
    from app.api.usuarios import bp as usuarios_bp
    from app.api.proveedores import bp as proveedores_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(productos_bp, url_prefix="/api/productos")
    app.register_blueprint(clientes_bp, url_prefix="/api/clientes")
    app.register_blueprint(cajero_bp, url_prefix="/api/cajero")
    app.register_blueprint(reportes_bp, url_prefix="/api/reportes")
    app.register_blueprint(usuarios_bp, url_prefix="/api/usuarios")
    app.register_blueprint(proveedores_bp, url_prefix="/api/proveedores")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    # CLI seed
    from app.seed import seed_cli
    seed_cli(app)

    return app
```

### `app/api/__init__.py`

- Tamaño: `58` bytes
- Modificado: `2026-01-16 15:44:22`

```python
# app/api/__init__.py

# No debe haber create_app aquí.
```

### `app/api/auth.py`

- Tamaño: `3928` bytes
- Modificado: `2026-01-16 15:33:42`

```python
# app/api/auth.py

from flask import Blueprint, request, jsonify
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    jwt_required,
    get_jwt_identity,
)
from app.extensions import db
from app.models.usuario import Usuario
from app.middleware.roles import role_required
from .base import handle_db_errors

bp = Blueprint("auth", __name__)

ROLES_VALIDOS = {"admin", "supervisor", "cajero", "almacen"}


@bp.post("/login")
@handle_db_errors
def login():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    if not username or not password:
        return jsonify({"error": "username y password son requeridos"}), 400

    user = Usuario.query.filter_by(username=username, activo=True).first()
    if not user or not user.check_password(password):
        return jsonify({"error": "Credenciales incorrectas"}), 401

    # ✅ identity debe ser string para evitar: "Subject must be a string"
    access = create_access_token(
        identity=str(user.id),
        additional_claims={"rol": user.rol}
    )
    refresh = create_refresh_token(
        identity=str(user.id),
        additional_claims={"rol": user.rol}
    )

    return jsonify({
        "access_token": access,
        "refresh_token": refresh,
        "usuario": user.to_public()
    }), 200


@bp.post("/refresh")
@jwt_required(refresh=True)
@handle_db_errors
def refresh():
    # ✅ get_jwt_identity() retorna string, lo convertimos para DB
    uid = int(get_jwt_identity())

    user = Usuario.query.get(uid)
    if not user or not user.activo:
        return jsonify({"error": "Usuario no válido"}), 401

    access = create_access_token(
        identity=str(user.id),
        additional_claims={"rol": user.rol}
    )

    return jsonify({
        "access_token": access
    }), 200


@bp.get("/profile")
@jwt_required()
@handle_db_errors
def profile():
    """
    Endpoint que usa el frontend para cargar el usuario actual.
    """
    uid = int(get_jwt_identity())

    user = Usuario.query.get(uid)
    if not user or not user.activo:
        return jsonify({"error": "Usuario no válido"}), 401

    return jsonify(user.to_public()), 200


@bp.post("/register")
@jwt_required()
@role_required("admin")
@handle_db_errors
def register():
    data = request.get_json(silent=True) or {}

    required = ["username", "email", "nombre", "password", "rol"]
    missing = [f for f in required if not (data.get(f) or "").__str__().strip()]
    if missing:
        return jsonify({"error": "Campos requeridos faltantes", "missing": missing}), 400

    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip()
    nombre = (data.get("nombre") or "").strip()
    apellido = (data.get("apellido") or "").strip() or None
    password = data.get("password") or ""
    rol = (data.get("rol") or "").strip().lower()

    if rol not in ROLES_VALIDOS:
        return jsonify({
            "error": "Rol inválido",
            "roles_validos": sorted(list(ROLES_VALIDOS))
        }), 400

    if len(password) < 6:
        return jsonify({"error": "La contraseña debe tener mínimo 6 caracteres"}), 400

    # Unicidad
    if Usuario.query.filter_by(username=username).first():
        return jsonify({"error": "username ya existe"}), 400
    if Usuario.query.filter_by(email=email).first():
        return jsonify({"error": "email ya existe"}), 400

    user = Usuario(
        username=username,
        email=email,
        nombre=nombre,
        apellido=apellido,
        rol=rol,
        puede_anular=bool(data.get("puede_anular", True)),
        puede_eliminar=bool(data.get("puede_eliminar", False)),
        limite_descuento=data.get("limite_descuento", 10.0),
    )
    user.set_password(password)

    db.session.add(user)
    db.session.commit()

    return jsonify(user.to_public()), 201
```

### `app/api/base.py`

- Tamaño: `744` bytes
- Modificado: `2026-01-16 05:09:08`

```python
import os
from functools import wraps
from flask import jsonify
from sqlalchemy.exc import SQLAlchemyError
from app.extensions import db

def handle_db_errors(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except SQLAlchemyError:
            db.session.rollback()
            # En producción NO mostramos detalles
            return jsonify({"error": "Error de base de datos"}), 500
        except Exception as e:
            db.session.rollback()
            debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"
            if debug:
                return jsonify({"error": str(e)}), 500
            return jsonify({"error": "Error interno"}), 500
    return wrapper
```

### `app/api/cajero.py`

- Tamaño: `15297` bytes
- Modificado: `2026-01-17 16:48:17`

```python
"""API Cajero (POS).

Responsabilidades principales:
1) Entregar productos disponibles para venta (incluye servicios y/o sin control de stock).
2) Búsqueda rápida de productos y clientes.
3) Crear ventas con cálculo seguro de totales y descuento controlado.
4) Registrar pagos parciales/completos y anulaciones con devolución de stock.
5) Resumen de cierre diario.

Nota de diseño:
- El backend siempre recalcula precios/impuestos usando DB (NO acepta precio desde el cliente).
- Un producto se considera "vendible" si:
    - está activo
    - y (NO controla stock) o (es servicio) o (stock_actual > 0)
  Esto evita que servicios o ítems sin control de inventario desaparezcan del cajero.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Optional, Tuple

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from sqlalchemy import or_

from app.extensions import db
from app.middleware.roles import role_required
from app.models.cliente import Cliente
from app.models.producto import Producto
from app.models.usuario import Usuario
from app.models.venta import DetalleVenta, Pago, Venta

from .base import handle_db_errors


bp = Blueprint("cajero", __name__)


# ------------------------
# Constantes
# ------------------------

PAYMENT_METHODS = {"efectivo", "tarjeta", "transferencia", "credito"}


# ------------------------
# Helpers
# ------------------------


def _dec(v: Any, default: str = "0") -> Decimal:
    """Convierte a Decimal de forma segura."""
    try:
        return Decimal(str(v))
    except Exception:
        return Decimal(str(default))


def _to_int(v: Any, default: Optional[int] = None) -> Optional[int]:
    """Convierte a int de forma segura."""
    try:
        return int(v)
    except Exception:
        return default


def _jwt_user_id() -> int:
    """Obtiene el user_id del JWT.

    En el login, el access token se crea típicamente con:
      create_access_token(identity=str(user.id))
    Por eso aquí convertimos SIEMPRE a int.
    """

    raw = get_jwt_identity()
    uid = _to_int(raw, default=None)
    if uid is None:
        raise ValueError("JWT inválido: identity no es numérico")
    return uid


def _cliente_general() -> Optional[Cliente]:
    """Retorna el cliente general (Consumidor Final) si existe."""
    return Cliente.query.filter_by(es_general=True).first()


def _query_productos_vendibles():
    """Productos visibles en Cajero.

    Regla: el cajero debe ver productos activos que:
      - NO controlan stock, o
      - son servicios, o
      - tienen stock_actual > 0
    """

    return (
        Producto.query
        .filter(Producto.activo.is_(True))
        .filter(
            or_(
                Producto.controla_stock.is_(False),
                Producto.es_servicio.is_(True),
                Producto.stock_actual > 0,
            )
        )
    )


def _calcular_detalle(producto: Producto, cantidad: int) -> Tuple[Decimal, Decimal, Decimal]:
    """Retorna (precio_unitario, subtotal, impuestos) del item."""

    precio = _dec(producto.precio_venta, default="0")
    subtotal = precio * Decimal(cantidad)

    if producto.tiene_iva:
        porc = _dec(producto.porcentaje_impuesto, default="12.0")
        impuestos = subtotal * (porc / Decimal("100"))
    else:
        impuestos = Decimal("0")

    return precio, subtotal, impuestos


# ------------------------
# Endpoints
# ------------------------


@bp.get("/venta")
@jwt_required()
@role_required("admin", "supervisor", "cajero")
@handle_db_errors
def datos_iniciales():
    """Datos iniciales para el cajero."""

    productos = (
        _query_productos_vendibles()
        .order_by(Producto.nombre.asc())
        .limit(500)
        .all()
    )

    cg = _cliente_general()

    return (
        jsonify(
            {
                "fecha": datetime.now().isoformat(),
                "productos": [p.to_dict_cajero() for p in productos],
                "cliente_general": cg.to_dict() if cg else None,
            }
        ),
        200,
    )


@bp.get("/buscar")
@jwt_required()
@role_required("admin", "supervisor", "cajero")
@handle_db_errors
def buscar():
    """Búsqueda rápida de productos/clientes."""

    tipo = (request.args.get("tipo") or "producto").strip().lower()
    q = (request.args.get("q") or "").strip()

    if not q:
        return jsonify([]), 200

    if tipo == "producto":
        productos = (
            _query_productos_vendibles()
            .filter(
                or_(
                    Producto.codigo == q,
                    Producto.codigo_barras == q,
                    Producto.nombre.ilike(f"%{q}%"),
                    Producto.codigo.ilike(f"%{q}%"),
                )
            )
            .limit(15)
            .all()
        )
        return jsonify([p.to_dict_cajero() for p in productos]), 200

    if tipo == "cliente":
        clientes = (
            Cliente.query.filter(Cliente.activo.is_(True))
            .filter(
                or_(
                    Cliente.nombre.ilike(f"%{q}%"),
                    Cliente.apellido.ilike(f"%{q}%"),
                    Cliente.razon_social.ilike(f"%{q}%"),
                    Cliente.ruc == q,
                    Cliente.cedula == q,
                )
            )
            .limit(15)
            .all()
        )
        return jsonify([c.to_dict() for c in clientes]), 200

    return jsonify([]), 200


@bp.post("/venta")
@jwt_required()
@role_required("admin", "supervisor", "cajero")
@handle_db_errors
def crear_venta():
    """Crea una venta.

    Payload esperado:
    {
      "items": [{"producto_id": 1, "cantidad": 2}, ...],
      "cliente_id": 1 | null,
      "tipo_pago": "efectivo"|"tarjeta"|"transferencia"|"credito",
      "monto_pagado": 10.0,           # opcional
      "descuento": 0.0,               # opcional
      "referencia": "..."             # opcional
    }
    """

    data = request.get_json(silent=True) or {}
    items = data.get("items") or []

    if not items:
        return jsonify({"error": "No hay productos en la venta"}), 400

    user_id = _jwt_user_id()
    usuario = Usuario.query.get(user_id)
    if not usuario or not usuario.activo:
        return jsonify({"error": "Usuario no válido"}), 401

    # Cliente
    cliente_id = data.get("cliente_id")
    if cliente_id is not None:
        cliente_id = _to_int(cliente_id, default=None)

    if not cliente_id:
        cg = _cliente_general()
        cliente_id = cg.id if cg else None

    # Tipo de pago
    tipo_pago = (data.get("tipo_pago") or "efectivo").strip().lower()
    if tipo_pago not in PAYMENT_METHODS:
        return jsonify({"error": "Tipo de pago inválido"}), 400

    detalles: List[Tuple[Producto, int, Decimal, Decimal, Decimal]] = []
    subtotal_total = Decimal("0")
    impuestos_total = Decimal("0")

    # 1) Validar items y calcular totales
    for it in items:
        pid = _to_int(it.get("producto_id"), default=None)
        cant = _to_int(it.get("cantidad"), default=None)

        if pid is None or cant is None:
            return jsonify({"error": "Cada item requiere producto_id y cantidad"}), 400

        if cant <= 0:
            return jsonify({"error": "Cantidad inválida"}), 400

        producto = Producto.query.get(pid)
        if not producto or not producto.activo:
            return jsonify({"error": f"Producto {pid} no existe"}), 400

        # Stock solo si controla
        if producto.controla_stock and producto.stock_actual < cant:
            return (
                jsonify(
                    {
                        "error": f"Stock insuficiente: {producto.nombre}",
                        "producto_id": producto.id,
                        "stock_disponible": producto.stock_actual,
                        "solicitado": cant,
                    }
                ),
                400,
            )

        precio, sub, imp = _calcular_detalle(producto, cant)
        detalles.append((producto, cant, precio, sub, imp))
        subtotal_total += sub
        impuestos_total += imp

    # 2) Descuento (validado)
    descuento = _dec(data.get("descuento", 0), default="0")
    if descuento < 0:
        return jsonify({"error": "Descuento inválido"}), 400

    limite_pct = _dec(usuario.limite_descuento, default="10.0")
    max_desc = (subtotal_total * limite_pct) / Decimal("100")

    if descuento > max_desc:
        return (
            jsonify(
                {
                    "error": "Descuento excede el límite permitido",
                    "limite_pct": float(limite_pct),
                    "max_descuento": float(max_desc),
                }
            ),
            400,
        )

    total = subtotal_total + impuestos_total - descuento
    if total < 0:
        return jsonify({"error": "Total inválido"}), 400

    # 3) Crear venta
    venta = Venta(
        cliente_id=cliente_id,
        usuario_id=user_id,
        subtotal=subtotal_total,
        impuestos=impuestos_total,
        descuento=descuento,
        total=total,
        tipo_pago=tipo_pago,
        estado="pendiente",
        estado_pago="pendiente",
        monto_pagado=Decimal("0"),
        cambio=Decimal("0"),
        fecha_venta=date.today(),
    )
    db.session.add(venta)
    db.session.flush()

    # 4) Guardar detalle + descontar stock
    for producto, cant, precio, sub, imp in detalles:
        db.session.add(
            DetalleVenta(
                venta_id=venta.id,
                producto_id=producto.id,
                cantidad=cant,
                precio_unitario=precio,
                subtotal=sub,
                impuestos=imp,
            )
        )
        if producto.controla_stock:
            producto.stock_actual -= cant

    # 5) Registrar pago inmediato (si aplica)
    if tipo_pago in {"efectivo", "tarjeta", "transferencia"}:
        monto_recibido = _dec(data.get("monto_pagado", total), default=str(total))
        monto_aplicado = monto_recibido
        cambio = Decimal("0")

        if tipo_pago == "efectivo" and monto_recibido > total:
            cambio = monto_recibido - total
            monto_aplicado = total

        venta.monto_pagado = monto_aplicado
        venta.cambio = cambio

        if monto_aplicado < total:
            venta.estado_pago = "parcial"
            venta.estado = "pendiente"
        else:
            venta.estado_pago = "pagado"
            venta.estado = "completada"

        db.session.add(
            Pago(
                venta_id=venta.id,
                monto=monto_aplicado,
                metodo=tipo_pago,
                referencia=data.get("referencia", ""),
                estado="completado",
            )
        )

    # Si es crédito, queda pendiente por defecto
    db.session.commit()
    return jsonify({"venta": venta.to_dict_cajero()}), 201


@bp.post("/venta/<int:venta_id>/pagar")
@jwt_required()
@role_required("admin", "supervisor", "cajero")
@handle_db_errors
def pagar(venta_id: int):
    """Registra un pago a una venta existente."""

    venta = Venta.query.get_or_404(venta_id)

    if venta.estado == "anulada":
        return jsonify({"error": "Venta anulada"}), 400

    total = _dec(venta.total, default="0")
    pagado = _dec(venta.monto_pagado, default="0")

    restante = total - pagado
    if restante <= 0:
        return jsonify({"error": "Venta ya pagada"}), 400

    data = request.get_json(silent=True) or {}
    metodo = (data.get("metodo") or "efectivo").strip().lower()
    if metodo not in {"efectivo", "tarjeta", "transferencia"}:
        return jsonify({"error": "Método inválido"}), 400

    monto_recibido = _dec(data.get("monto", restante), default=str(restante))
    if monto_recibido <= 0:
        return jsonify({"error": "Monto inválido"}), 400

    # Si NO es efectivo, no permitimos que exceda el restante
    if metodo != "efectivo" and monto_recibido > restante:
        return jsonify({"error": "El pago excede el saldo restante"}), 400

    monto_aplicado = monto_recibido
    cambio = Decimal("0")

    # Efectivo puede tener cambio
    if metodo == "efectivo" and monto_recibido > restante:
        cambio = monto_recibido - restante
        monto_aplicado = restante

    db.session.add(
        Pago(
            venta_id=venta.id,
            monto=monto_aplicado,
            metodo=metodo,
            referencia=data.get("referencia", ""),
            estado="completado",
        )
    )

    venta.monto_pagado = pagado + monto_aplicado
    venta.cambio = _dec(venta.cambio, default="0") + cambio

    # Estado final
    if venta.monto_pagado >= total:
        venta.estado_pago = "pagado"
        venta.estado = "completada"
        venta.tipo_pago = metodo if metodo != "efectivo" else "efectivo"
    else:
        venta.estado_pago = "parcial"
        venta.estado = "pendiente"
        venta.tipo_pago = "mixto"

    db.session.commit()
    return jsonify({"venta": venta.to_dict_cajero()}), 200


@bp.post("/venta/<int:venta_id>/anular")
@jwt_required()
@role_required("admin", "supervisor")
@handle_db_errors
def anular(venta_id: int):
    """Anula una venta del día y devuelve stock (si corresponde)."""

    venta = Venta.query.get_or_404(venta_id)

    if venta.fecha_venta != date.today():
        return jsonify({"error": "Solo se pueden anular ventas del día"}), 400
    if venta.estado == "anulada":
        return jsonify({"error": "Venta ya anulada"}), 400

    # Devolver stock
    for d in venta.detalles:
        prod = d.producto
        if prod and prod.controla_stock:
            prod.stock_actual += d.cantidad

    venta.estado = "anulada"
    venta.estado_pago = "anulado"

    db.session.commit()
    return jsonify({"venta": venta.to_dict_cajero(), "mensaje": "Venta anulada"}), 200


@bp.post("/cierre")
@jwt_required()
@role_required("admin", "supervisor", "cajero")
@handle_db_errors
def cierre():
    """Resumen del cierre del día.

    Incluye ventas completadas + suma de pagos completados por método.
    """

    hoy = date.today()

    ventas = Venta.query.filter(Venta.fecha_venta == hoy, Venta.estado == "completada").all()
    venta_ids = [v.id for v in ventas]

    pagos: List[Pago] = []
    if venta_ids:
        pagos = (
            Pago.query.filter(Pago.venta_id.in_(venta_ids), Pago.estado == "completado").all()
        )

    tot_metodo = {
        "efectivo": Decimal("0"),
        "tarjeta": Decimal("0"),
        "transferencia": Decimal("0"),
    }

    for p in pagos:
        if p.metodo in tot_metodo:
            tot_metodo[p.metodo] += _dec(p.monto, default="0")

    total_ventas = sum(_dec(v.total, default="0") for v in ventas)
    total_cambio = sum(_dec(v.cambio, default="0") for v in ventas)

    return (
        jsonify(
            {
                "fecha": hoy.isoformat(),
                "ventas": len(ventas),
                "total_ventas": float(total_ventas),
                "cambio_total": float(total_cambio),
                "efectivo": float(tot_metodo["efectivo"]),
                "tarjeta": float(tot_metodo["tarjeta"]),
                "transferencia": float(tot_metodo["transferencia"]),
            }
        ),
        200,
    )
```

### `app/api/clientes.py`

- Tamaño: `3725` bytes
- Modificado: `2026-01-16 16:21:46`

```python
from flask import Blueprint, request, jsonify
from sqlalchemy import or_
from flask_jwt_extended import jwt_required
from app.middleware.roles import role_required
from app.extensions import db
from app.models.cliente import Cliente
from .base import handle_db_errors

bp = Blueprint("clientes", __name__)

@bp.get("")
@jwt_required()
@handle_db_errors
def list_clientes():
    q = (request.args.get("q") or "").strip()
    query = Cliente.query.filter_by(activo=True)

    if q:
        query = query.filter(or_(
            Cliente.nombre.ilike(f"%{q}%"),
            Cliente.apellido.ilike(f"%{q}%"),
            Cliente.razon_social.ilike(f"%{q}%"),
            Cliente.cedula.ilike(f"%{q}%"),
            Cliente.ruc.ilike(f"%{q}%")
        ))

    items = query.order_by(Cliente.nombre.asc()).limit(200).all()
    return jsonify([c.to_dict() for c in items]), 200


@bp.post("")
@jwt_required()
@role_required("admin", "supervisor")
@handle_db_errors
def create_cliente():
    data = request.get_json(silent=True) or {}
    if not data.get("nombre"):
        return jsonify({"error": "nombre es requerido"}), 400

    # ✅ Evitar crear más de 1 Consumidor Final
    if bool(data.get("es_general", False)):
        existe_general = Cliente.query.filter_by(es_general=True, activo=True).first()
        if existe_general:
            return jsonify({"error": "Ya existe un Consumidor Final"}), 400

    if data.get("cedula") and Cliente.query.filter_by(cedula=data["cedula"]).first():
        return jsonify({"error": "cedula ya existe"}), 400
    if data.get("ruc") and Cliente.query.filter_by(ruc=data["ruc"]).first():
        return jsonify({"error": "ruc ya existe"}), 400

    c = Cliente(
        tipo=data.get("tipo", "natural"),
        nombre=data["nombre"],
        apellido=data.get("apellido"),
        razon_social=data.get("razon_social"),
        cedula=data.get("cedula"),
        ruc=data.get("ruc"),
        email=data.get("email"),
        telefono=data.get("telefono"),
        direccion=data.get("direccion"),
        ciudad=data.get("ciudad"),
        limite_credito=data.get("limite_credito", 0),
        saldo_pendiente=data.get("saldo_pendiente", 0),
        es_general=bool(data.get("es_general", False)),
    )

    db.session.add(c)
    db.session.commit()
    return jsonify(c.to_dict()), 201


@bp.get("/<int:cid>")
@jwt_required()
@handle_db_errors
def get_cliente(cid):
    c = Cliente.query.get_or_404(cid)
    if not c.activo:
        return jsonify({"error": "Cliente inactivo"}), 404
    return jsonify(c.to_dict()), 200


@bp.patch("/<int:cid>")
@jwt_required()
@role_required("admin", "supervisor")
@handle_db_errors
def update_cliente(cid):
    c = Cliente.query.get_or_404(cid)
    if not c.activo:
        return jsonify({"error": "Cliente inactivo"}), 404

    data = request.get_json(silent=True) or {}

    # Consumidor Final no se puede desmarcar
    if "es_general" in data and c.es_general and data["es_general"] is False:
        return jsonify({"error": "No se puede desmarcar el Consumidor Final"}), 400

    permitidos = {
        "tipo", "nombre", "apellido", "razon_social",
        "cedula", "ruc", "email", "telefono",
        "direccion", "ciudad",
        "limite_credito", "saldo_pendiente"
    }

    for k, v in data.items():
        if k in permitidos:
            setattr(c, k, v)

    db.session.commit()
    return jsonify(c.to_dict()), 200


@bp.delete("/<int:cid>")
@jwt_required()
@role_required("admin")
@handle_db_errors
def delete_cliente(cid):
    c = Cliente.query.get_or_404(cid)

    if c.es_general:
        return jsonify({"error": "No se puede eliminar Consumidor Final"}), 400

    c.soft_delete()
    db.session.commit()
    return "", 204
```

### `app/api/productos.py`

- Tamaño: `10202` bytes
- Modificado: `2026-01-16 19:59:42`

```python
from decimal import Decimal

from flask import Blueprint, request, jsonify
from sqlalchemy import or_
from flask_jwt_extended import jwt_required

from app.middleware.roles import role_required
from app.extensions import db
from app.models.producto import Producto

# ✅ IMPORT PROVEEDOR (asegúrate que exista ese modelo)
try:
    from app.models.proveedor import Proveedor
except Exception:
    Proveedor = None  # Si no existe, no rompe la app

from .base import handle_db_errors

bp = Blueprint("productos", __name__)


# -----------------------
# Helpers seguros
# -----------------------
def _to_int(v, default=0):
    try:
        return int(v)
    except Exception:
        return default


def _to_dec(v, default="0"):
    try:
        return Decimal(str(v))
    except Exception:
        return Decimal(str(default))


def _to_bool(v, default=False):
    if v is None:
        return default
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return bool(v)
    s = str(v).strip().lower()
    if s in ("true", "1", "yes", "si", "sí", "on"):
        return True
    if s in ("false", "0", "no", "off"):
        return False
    return default


def _clean_str(v, default=""):
    s = (v or "").strip()
    return s if s else default


def _get_json():
    return request.get_json(silent=True) or {}


def _resolve_proveedor_id(raw_id):
    """
    Devuelve:
      - None si viene vacío
      - int válido si existe proveedor
      - error str si no es válido
    """
    if raw_id in (None, "", 0, "0"):
        return None

    try:
        pid = int(raw_id)
    except Exception:
        return "proveedor_id inválido"

    if Proveedor is None:
        return "Modelo Proveedor no disponible en backend"

    prov = Proveedor.query.get(pid)
    if not prov:
        return "Proveedor no existe"

    return pid


# -----------------------
# Endpoints
# -----------------------

@bp.route("", methods=["GET"], strict_slashes=False)
@bp.route("/", methods=["GET"], strict_slashes=False)
@jwt_required()
@handle_db_errors
def list_productos():
    """
    Soporta:
      - ?search=texto   (frontend)
      - ?q=texto        (legacy)
      - ?con_stock=true
      - ?categoria=...
      - ?proveedor_id=...
      - ?limit=200
    """
    search = _clean_str(request.args.get("search") or request.args.get("q") or "")
    con_stock = (request.args.get("con_stock") or "").strip().lower() == "true"
    categoria = _clean_str(request.args.get("categoria") or "")
    proveedor_id = request.args.get("proveedor_id")

    limit = _to_int(request.args.get("limit", 200), default=200)
    if limit <= 0:
        limit = 200
    if limit > 500:
        limit = 500

    query = Producto.query.filter_by(activo=True)

    if search:
        query = query.filter(
            or_(
                Producto.nombre.ilike(f"%{search}%"),
                Producto.codigo.ilike(f"%{search}%"),
                Producto.codigo_barras.ilike(f"%{search}%"),
            )
        )

    if con_stock:
        # solo si controla stock
        query = query.filter(Producto.stock_actual > 0)

    if categoria:
        # categoría guardada como string en Producto
        query = query.filter(Producto.categoria == categoria)

    if proveedor_id not in (None, "", "0"):
        try:
            pid = int(proveedor_id)
            query = query.filter(Producto.proveedor_id == pid)
        except Exception:
            # si mandan basura, mejor no filtrar, pero no romper
            pass

    items = query.order_by(Producto.nombre.asc()).limit(limit).all()
    return jsonify([p.to_dict() for p in items]), 200


@bp.route("", methods=["POST"], strict_slashes=False)
@bp.route("/", methods=["POST"], strict_slashes=False)
@jwt_required()
@role_required("admin", "supervisor", "almacen")
@handle_db_errors
def create_producto():
    data = _get_json()

    codigo = _clean_str(data.get("codigo"))
    nombre = _clean_str(data.get("nombre"))
    codigo_barras = _clean_str(data.get("codigo_barras"), default=None)

    categoria = _clean_str(data.get("categoria"), default="general")
    proveedor_id = data.get("proveedor_id")

    if not codigo or not nombre:
        return jsonify({"error": "codigo y nombre son requeridos"}), 400

    if data.get("precio_venta") is None:
        return jsonify({"error": "precio_venta es requerido"}), 400

    # UNIQUE codigo
    if Producto.query.filter_by(codigo=codigo).first():
        return jsonify({"error": "codigo ya existe"}), 400

    # UNIQUE codigo_barras
    if codigo_barras and Producto.query.filter_by(codigo_barras=codigo_barras).first():
        return jsonify({"error": "codigo_barras ya existe"}), 400

    # proveedor validación
    prov_ok = _resolve_proveedor_id(proveedor_id)
    if isinstance(prov_ok, str):
        return jsonify({"error": prov_ok}), 400

    precio_compra = _to_dec(data.get("precio_compra", 0), default="0")
    precio_venta = _to_dec(data.get("precio_venta", 0), default="0")
    if precio_compra < 0 or precio_venta < 0:
        return jsonify({"error": "Los precios no pueden ser negativos"}), 400

    stock_actual = _to_int(data.get("stock_actual", 0), default=0)
    stock_minimo = _to_int(data.get("stock_minimo", 10), default=10)
    stock_maximo = _to_int(data.get("stock_maximo", 100), default=100)

    if stock_actual < 0 or stock_minimo < 0 or stock_maximo < 0:
        return jsonify({"error": "Stock no puede ser negativo"}), 400

    controla_stock = _to_bool(data.get("controla_stock", True), default=True)
    tiene_iva = _to_bool(data.get("tiene_iva", True), default=True)
    es_servicio = _to_bool(data.get("es_servicio", False), default=False)

    porcentaje_impuesto = _to_dec(data.get("porcentaje_impuesto", 12.0), default="12.0")
    if porcentaje_impuesto < 0:
        return jsonify({"error": "porcentaje_impuesto inválido"}), 400

    # ✅ Si es servicio: no controla stock
    if es_servicio:
        controla_stock = False
        stock_actual = 0
        stock_minimo = 0

    p = Producto(
        codigo=codigo,
        codigo_barras=codigo_barras,
        nombre=nombre,
        descripcion=data.get("descripcion"),
        categoria=categoria or "general",
        proveedor_id=prov_ok,  # ✅ puede ser None
        precio_compra=precio_compra,
        precio_venta=precio_venta,
        stock_actual=stock_actual,
        stock_minimo=stock_minimo,
        stock_maximo=stock_maximo,
        controla_stock=controla_stock,
        tiene_iva=tiene_iva,
        porcentaje_impuesto=porcentaje_impuesto,
        es_servicio=es_servicio,
        activo=True,
    )

    db.session.add(p)
    db.session.commit()
    return jsonify(p.to_dict()), 201


@bp.get("/<int:pid>")
@jwt_required()
@handle_db_errors
def get_producto(pid):
    p = Producto.query.get_or_404(pid)
    if not p.activo:
        return jsonify({"error": "Producto inactivo"}), 404
    return jsonify(p.to_dict()), 200


def _apply_updates_producto(p: Producto, data: dict):
    """
    Aplica cambios permitidos para PUT/PATCH.
    Stock_actual NO se edita aquí. Solo por endpoint de stock.
    """

    # Bloqueado: stock_actual no se edita directo
    if "stock_actual" in data:
        return "No se permite editar stock_actual directamente"

    # ✅ Código
    if "codigo" in data:
        nuevo_codigo = _clean_str(data.get("codigo"))
        if not nuevo_codigo:
            return "codigo inválido"
        existe = Producto.query.filter_by(codigo=nuevo_codigo).first()
        if existe and existe.id != p.id:
            return "codigo ya existe"
        p.codigo = nuevo_codigo

    # ✅ Código barras
    if "codigo_barras" in data:
        nuevo_cb = _clean_str(data.get("codigo_barras"), default=None)
        if nuevo_cb:
            existe = Producto.query.filter_by(codigo_barras=nuevo_cb).first()
            if existe and existe.id != p.id:
                return "codigo_barras ya existe"
        p.codigo_barras = nuevo_cb

    # ✅ Categoría (string)
    if "categoria" in data:
        cat = _clean_str(data.get("categoria"), default="general")
        p.categoria = cat if cat else "general"

    # ✅ Proveedor id
    if "proveedor_id" in data:
        prov_ok = _resolve_proveedor_id(data.get("proveedor_id"))
        if isinstance(prov_ok, str):
            return prov_ok
        p.proveedor_id = prov_ok  # None o int

    # Campos directos permitidos
    permitidos = {
        "nombre", "descripcion",
        "precio_compra", "precio_venta",
        "stock_minimo", "stock_maximo",
        "controla_stock", "tiene_iva", "porcentaje_impuesto",
        "es_servicio",
        "activo"
    }

    for k, v in data.items():
        if k not in permitidos:
            continue

        if k in ("precio_compra", "precio_venta", "porcentaje_impuesto"):
            v = _to_dec(v, default="0")
            if v < 0:
                return f"{k} inválido"

        if k in ("stock_minimo", "stock_maximo"):
            v = _to_int(v, default=getattr(p, k))
            if v < 0:
                return f"{k} inválido"

        if k in ("controla_stock", "tiene_iva", "es_servicio", "activo"):
            v = _to_bool(v, default=getattr(p, k))

        setattr(p, k, v)

    # ✅ Si quedó como servicio: stock no aplica
    if p.es_servicio:
        p.controla_stock = False
        p.stock_actual = 0
        p.stock_minimo = 0

    return None


@bp.route("/<int:pid>", methods=["PATCH", "PUT"])
@jwt_required()
@role_required("admin", "supervisor", "almacen")
@handle_db_errors
def update_producto(pid):
    """
    ✅ Ya NO habrá 405:
      - PATCH /api/productos/<id>
      - PUT   /api/productos/<id>
    """
    p = Producto.query.get_or_404(pid)
    if not p.activo:
        return jsonify({"error": "Producto inactivo"}), 404

    data = _get_json()
    err = _apply_updates_producto(p, data)
    if err:
        return jsonify({"error": err}), 400

    db.session.commit()
    return jsonify(p.to_dict()), 200


@bp.delete("/<int:pid>")
@jwt_required()
@role_required("admin")
@handle_db_errors
def delete_producto(pid):
    p = Producto.query.get_or_404(pid)
    p.soft_delete()
    db.session.commit()
    return "", 204
```

### `app/api/proveedores.py`

- Tamaño: `3792` bytes
- Modificado: `2026-01-16 17:25:16`

```python
# app/api/proveedores.py

from flask import Blueprint, request, jsonify

from sqlalchemy import or_

from flask_jwt_extended import jwt_required

from app.middleware.roles import role_required

from app.extensions import db

from app.models.proveedor import Proveedor

from .base import handle_db_errors



bp = Blueprint("proveedores", __name__)



@bp.get("")

@jwt_required()

@handle_db_errors

def list_proveedores():

    q = (request.args.get("q") or "").strip()

    query = Proveedor.query.filter_by(activo=True)



    if q:

        query = query.filter(or_(

            Proveedor.nombre.ilike(f"%{q}%"),

            Proveedor.codigo.ilike(f"%{q}%"),

            Proveedor.ruc.ilike(f"%{q}%"),

            Proveedor.contacto.ilike(f"%{q}%")

        ))



    items = query.order_by(Proveedor.nombre.asc()).limit(200).all()

    return jsonify([p.to_dict() for p in items])



@bp.post("")

@jwt_required()

@role_required("admin", "supervisor", "almacen")

@handle_db_errors

def create_proveedor():

    data = request.get_json(silent=True) or {}

    if not data.get("codigo") or not data.get("nombre"):

        return jsonify({"error": "codigo y nombre son requeridos"}), 400



    if Proveedor.query.filter_by(codigo=data["codigo"]).first():

        return jsonify({"error": "código ya existe"}), 400

    if data.get("ruc") and Proveedor.query.filter_by(ruc=data["ruc"]).first():

        return jsonify({"error": "RUC ya existe"}), 400



    proveedor = Proveedor(

        codigo=data["codigo"],

        nombre=data["nombre"],

        contacto=data.get("contacto"),

        telefono=data.get("telefono"),

        email=data.get("email"),

        direccion=data.get("direccion"),

        ciudad=data.get("ciudad"),

        ruc=data.get("ruc"),

        plazo_credito=data.get("plazo_credito", 30),

        limite_credito=data.get("limite_credito", 0),

        saldo_pendiente=data.get("saldo_pendiente", 0),

    )

    db.session.add(proveedor)

    db.session.commit()

    return jsonify(proveedor.to_dict()), 201



@bp.get("/<int:pid>")

@jwt_required()

@handle_db_errors

def get_proveedor(pid):

    proveedor = Proveedor.query.get_or_404(pid)

    if not proveedor.activo:

        return jsonify({"error": "Proveedor inactivo"}), 404

    return jsonify(proveedor.to_dict())



@bp.patch("/<int:pid>")

@jwt_required()

@role_required("admin", "supervisor", "almacen")

@handle_db_errors

def update_proveedor(pid):

    proveedor = Proveedor.query.get_or_404(pid)

    if not proveedor.activo:

        return jsonify({"error": "Proveedor inactivo"}), 404



    data = request.get_json(silent=True) or {}



    # Campos permitidos

    permitidos = {

        "nombre", "contacto", "telefono", "email",

        "direccion", "ciudad", "ruc",

        "plazo_credito", "limite_credito", "saldo_pendiente"

    }



    for k, v in data.items():

        if k in permitidos:

            setattr(proveedor, k, v)



    db.session.commit()

    return jsonify(proveedor.to_dict())



@bp.delete("/<int:pid>")

@jwt_required()

@role_required("admin")

@handle_db_errors

def delete_proveedor(pid):

    proveedor = Proveedor.query.get_or_404(pid)

    proveedor.soft_delete()

    db.session.commit()

    return "", 204



@bp.get("/<int:pid>/productos")

@jwt_required()

@handle_db_errors

def get_productos_proveedor(pid):

    from app.models.producto import Producto



    proveedor = Proveedor.query.get_or_404(pid)

    productos = Producto.query.filter_by(

        proveedor_id=pid,

        activo=True

    ).order_by(Producto.nombre.asc()).all()



    return jsonify({

        "proveedor": proveedor.to_dict(),

        "productos": [p.to_dict() for p in productos],

        "total_productos": len(productos)

    })
```

### `app/api/reportes.py`

- Tamaño: `43437` bytes
- Modificado: `2026-01-19 18:11:00`

```python
"""
app/api/reportes.py

Este módulo contiene endpoints de reportes:
- Dashboard (hoy/ayer/mes + inventario + clientes)
- Reporte por día (agrupado por fecha con filtro)
- Detalle de un día
- Reporte mensual (por año)
- Reporte anual (por rango de años)
- Exportación PDF de todos los tipos
"""

from __future__ import annotations

from datetime import date, timedelta, datetime
from decimal import Decimal
from io import BytesIO
from typing import Optional, Tuple, List

from flask import Blueprint, jsonify, request, make_response
from flask_jwt_extended import jwt_required
from sqlalchemy import func, extract
from sqlalchemy.orm import selectinload

from reportlab.lib.pagesizes import letter, landscape
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle,
    Paragraph, Spacer, PageBreak
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER

from app.middleware.roles import role_required
from app.extensions import db
from app.models.venta import Venta, DetalleVenta
from app.models.producto import Producto
from app.models.cliente import Cliente
from .base import handle_db_errors

# ✅ Blueprint
bp = Blueprint("reportes", __name__)


# -------------------------------------------------------------------
# Helpers: parse / format / safe ops
# -------------------------------------------------------------------

def _to_float(v) -> float:
    """Convierte Decimal/None/str a float de forma segura."""
    if v is None:
        return 0.0
    try:
        return float(v)
    except Exception:
        return 0.0


def _parse_date(date_str: Optional[str]) -> Optional[date]:
    """Convierte string 'YYYY-MM-DD' a date; si falla retorna None."""
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except Exception:
        return None


def _parse_int(value: Optional[str], default: int, min_value: Optional[int] = None) -> int:
    """Parse int seguro, con default y mínimo."""
    try:
        v = int(value) if value is not None else default
    except ValueError:
        v = default
    if min_value is not None:
        v = max(v, min_value)
    return v


def _safe_div(a: float, b: float) -> float:
    """División segura."""
    return (a / b) if b else 0.0


def _money(v) -> str:
    """Formato moneda."""
    return f"${_to_float(v):,.2f}"


def _sanitize_filename(name: str) -> str:
    """Limpia el título para filename."""
    keep = []
    for ch in (name or "reporte"):
        if ch.isalnum() or ch in ("_", "-", " "):
            keep.append(ch)
    cleaned = "".join(keep).strip().replace(" ", "_")
    return cleaned or "reporte"


# -------------------------------------------------------------------
# Helpers: Queries reutilizables
# -------------------------------------------------------------------

def _q_ventas_resumen_por_fecha(fecha: date) -> Tuple[int, float]:
    """Cantidad y total ventas completadas para una fecha."""
    row = db.session.query(
        func.count(Venta.id),
        func.coalesce(func.sum(Venta.total), Decimal("0"))
    ).filter(
        Venta.fecha_venta == fecha,
        Venta.estado == "completada"
    ).first()
    return int(row[0] or 0), _to_float(row[1])


def _q_ventas_resumen_desde(desde: date) -> Tuple[int, float]:
    """Cantidad y total ventas completadas desde una fecha (inclusive)."""
    row = db.session.query(
        func.count(Venta.id),
        func.coalesce(func.sum(Venta.total), Decimal("0"))
    ).filter(
        Venta.fecha_venta >= desde,
        Venta.estado == "completada"
    ).first()
    return int(row[0] or 0), _to_float(row[1])


def _q_ventas_por_dia(desde: date, hasta: date):
    """Ventas agrupadas por día."""
    return db.session.query(
        Venta.fecha_venta,
        func.count(Venta.id).label("cantidad_ventas"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total_ventas"),
        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),
        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),
        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento")
    ).filter(
        Venta.fecha_venta.between(desde, hasta),
        Venta.estado == "completada"
    ).group_by(
        Venta.fecha_venta
    ).order_by(
        Venta.fecha_venta.desc()
    ).all()


def _q_ventas_por_mes(anio: int):
    """Ventas agrupadas por mes del año."""
    return db.session.query(
        extract('month', Venta.fecha_venta).label('mes'),
        func.count(Venta.id).label("cantidad_ventas"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total_ventas"),
        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),
        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),
        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento")
    ).filter(
        extract('year', Venta.fecha_venta) == anio,
        Venta.estado == "completada"
    ).group_by(
        extract('month', Venta.fecha_venta)
    ).order_by(
        extract('month', Venta.fecha_venta)
    ).all()


def _q_ventas_por_anio(desde: int, hasta: int):
    """Ventas agrupadas por año."""
    return db.session.query(
        extract('year', Venta.fecha_venta).label('anio'),
        func.count(Venta.id).label("cantidad_ventas"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total_ventas")
    ).filter(
        extract('year', Venta.fecha_venta).between(desde, hasta),
        Venta.estado == "completada"
    ).group_by(
        extract('year', Venta.fecha_venta)
    ).order_by(
        extract('year', Venta.fecha_venta).desc()
    ).all()


# -------------------------------------------------------------------
# Helpers: ReportLab (tablas / documento)
# -------------------------------------------------------------------

def _pdf_doc_landscape(buffer: BytesIO) -> SimpleDocTemplate:
    return SimpleDocTemplate(
        buffer,
        pagesize=landscape(letter),
        rightMargin=0.5 * inch,
        leftMargin=0.5 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch
    )


def _pdf_doc_portrait(buffer: BytesIO) -> SimpleDocTemplate:
    return SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.5 * inch,
        leftMargin=0.5 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch
    )


def _pdf_title(elements, titulo: str, subtitle: Optional[str] = None):
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Title"],
        fontSize=16,
        spaceAfter=6,
        alignment=TA_CENTER
    )
    elements.append(Paragraph(titulo, title_style))
    if subtitle:
        elements.append(Paragraph(subtitle, styles["Heading3"]))
    elements.append(Paragraph(
        f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
        styles["Normal"]
    ))
    elements.append(Spacer(1, 16))


def _pdf_table(data, col_widths, header_bg=colors.grey, body_bg=colors.beige, font_size=9, grid_color=colors.grey):
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), header_bg),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), font_size),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
        ("BACKGROUND", (0, 1), (-1, -1), body_bg),
        ("GRID", (0, 0), (-1, -1), 0.5, grid_color),
    ]))
    return t


# -------------------------------------------------------------------
# ENDPOINT: Dashboard
# -------------------------------------------------------------------

@bp.get("/dashboard")
@jwt_required()
@role_required("admin", "supervisor")
@handle_db_errors
def dashboard():
    """
    Retorna resumen general:
    - Ventas hoy / ayer / mes actual
    - Inventario: bajo stock y sin stock
    - Clientes: total y con crédito
    """
    hoy = date.today()
    ayer = hoy - timedelta(days=1)
    inicio_mes = hoy.replace(day=1)

    cant_hoy, total_hoy = _q_ventas_resumen_por_fecha(hoy)
    cant_ayer, total_ayer = _q_ventas_resumen_por_fecha(ayer)
    cant_mes, total_mes = _q_ventas_resumen_desde(inicio_mes)

    bajo_stock = Producto.query.filter(
        Producto.activo == True,
        Producto.controla_stock == True,
        Producto.stock_actual > 0,
        Producto.stock_actual <= Producto.stock_minimo
    ).count()

    sin_stock = Producto.query.filter(
        Producto.activo == True,
        Producto.controla_stock == True,
        Producto.stock_actual == 0
    ).count()

    clientes_total = Cliente.query.filter_by(activo=True).count()

    clientes_con_credito = Cliente.query.filter(
        Cliente.activo == True,
        Cliente.saldo_pendiente > 0
    ).count()

    return jsonify({
        "fecha": hoy.isoformat(),
        "ventas": {
            "hoy": {"cantidad": cant_hoy, "total": total_hoy},
            "ayer": {"cantidad": cant_ayer, "total": total_ayer},
            "mes": {"cantidad": cant_mes, "total": total_mes},
        },
        "inventario": {
            "bajo_stock": bajo_stock,
            "sin_stock": sin_stock
        },
        "clientes": {
            "total": clientes_total,
            "con_credito": clientes_con_credito
        }
    }), 200


# -------------------------------------------------------------------
# ENDPOINT: Reporte por día
# -------------------------------------------------------------------

@bp.get("/por-dia")
@jwt_required()
@role_required("admin", "supervisor")
@handle_db_errors
def reporte_por_dia():
    """
    Retorna ventas agrupadas por día.
    Filtros:
    1) desde=YYYY-MM-DD & hasta=YYYY-MM-DD
    2) limit=N  (últimos N días)

    Devuelve:
    - filtro: desde/hasta/dias
    - resumen: total_ventas, total_monto, promedio_diario, dias_con_ventas
    - dias: arreglo con cada día
    """
    desde_str = request.args.get("desde")
    hasta_str = request.args.get("hasta")
    limit_str = request.args.get("limit", "30")

    hoy = date.today()

    if desde_str and hasta_str:
        desde = _parse_date(desde_str)
        hasta = _parse_date(hasta_str)

        if not desde or not hasta:
            return jsonify({"error": "Formato de fecha inválido. Use YYYY-MM-DD"}), 400
        if desde > hasta:
            return jsonify({"error": "Fecha 'desde' no puede ser mayor que 'hasta'"}), 400
    else:
        limit = _parse_int(limit_str, 30, min_value=1)
        hasta = hoy
        desde = hoy - timedelta(days=limit - 1)

    resultados = _q_ventas_por_dia(desde, hasta)

    dias = []
    for res in resultados:
        total_res = _to_float(res.total_ventas)
        cant_res = int(res.cantidad_ventas or 0)

        dias.append({
            "fecha": res.fecha_venta.isoformat(),
            "ventas": {
                "cantidad": cant_res,
                "total": total_res,
                "subtotal": _to_float(res.subtotal),
                "impuestos": _to_float(res.impuestos),
                "descuento": _to_float(res.descuento),
                "promedio": _safe_div(total_res, cant_res)
            }
        })

    total_ventas = sum(d["ventas"]["cantidad"] for d in dias)
    total_monto = sum(d["ventas"]["total"] for d in dias)

    return jsonify({
        "filtro": {
            "desde": desde.isoformat(),
            "hasta": hasta.isoformat(),
            "dias": (hasta - desde).days + 1
        },
        "resumen": {
            "total_ventas": total_ventas,
            "total_monto": total_monto,
            "promedio_diario": _safe_div(total_monto, len(dias)),
            "dias_con_ventas": len(dias)
        },
        "dias": dias
    }), 200


# -------------------------------------------------------------------
# ENDPOINT: Reporte mensual
# -------------------------------------------------------------------

@bp.get("/por-mes")
@jwt_required()
@role_required("admin", "supervisor")
@handle_db_errors
def reporte_por_mes():
    """
    Retorna ventas agrupadas por mes para un año específico.
    Parámetro: anio=YYYY
    """
    anio_str = request.args.get("anio")
    if not anio_str:
        return jsonify({"error": "Parámetro 'anio' requerido (YYYY)"}), 400

    try:
        anio = int(anio_str)
        if anio < 2000 or anio > 2100:
            return jsonify({"error": "Año fuera de rango (2000-2100)"}), 400
    except ValueError:
        return jsonify({"error": "Año debe ser numérico"}), 400

    resultados = _q_ventas_por_mes(anio)

    meses_completos = []
    for mes_num in range(1, 13):
        mes_data = next((r for r in resultados if int(r.mes) == mes_num), None)
        if mes_data:
            meses_completos.append({
                "mes": int(mes_data.mes),
                "cantidad": int(mes_data.cantidad_ventas or 0),
                "total": _to_float(mes_data.total_ventas),
                "subtotal": _to_float(mes_data.subtotal),
                "impuestos": _to_float(mes_data.impuestos),
                "descuento": _to_float(mes_data.descuento)
            })
        else:
            meses_completos.append({
                "mes": mes_num,
                "cantidad": 0,
                "total": 0.0,
                "subtotal": 0.0,
                "impuestos": 0.0,
                "descuento": 0.0
            })

    meses_con_ventas = [m for m in meses_completos if m["cantidad"] > 0]
    total_ventas = sum(m["cantidad"] for m in meses_completos)
    total_monto = sum(m["total"] for m in meses_completos)

    return jsonify({
        "anio": anio,
        "resumen": {
            "total_ventas": total_ventas,
            "total_monto": total_monto,
            "promedio_mensual": _safe_div(total_monto, len(meses_con_ventas))
        },
        "meses": meses_completos
    }), 200


# -------------------------------------------------------------------
# ENDPOINT: Reporte anual
# -------------------------------------------------------------------

@bp.get("/por-anio")
@jwt_required()
@role_required("admin", "supervisor")
@handle_db_errors
def reporte_por_anio():
    """
    Retorna ventas agrupadas por año.
    Filtros:
    1) desde=YYYY & hasta=YYYY
    2) limit=N  (últimos N años)
    """
    desde_str = request.args.get("desde")
    hasta_str = request.args.get("hasta")
    limit_str = request.args.get("limit", "5")

    if desde_str and hasta_str:
        try:
            desde = int(desde_str)
            hasta = int(hasta_str)
            if desde > hasta:
                return jsonify({"error": "Año 'desde' no puede ser mayor que 'hasta'"}), 400
        except ValueError:
            return jsonify({"error": "Años deben ser numéricos"}), 400
    else:
        limit = _parse_int(limit_str, 5, min_value=1)
        hasta = date.today().year
        desde = hasta - limit + 1

    resultados = _q_ventas_por_anio(desde, hasta)

    anios = [{
        "anio": int(r.anio),
        "cantidad": int(r.cantidad_ventas or 0),
        "total": _to_float(r.total_ventas)
    } for r in resultados]

    anios.sort(key=lambda x: x["anio"], reverse=True)

    return jsonify({
        "resumen": {
            "total_ventas": sum(a["cantidad"] for a in anios),
            "total_monto": sum(a["total"] for a in anios),
            "anios": len(anios)
        },
        "anios": anios
    }), 200


# -------------------------------------------------------------------
# ENDPOINT: Detalle completo de un día
# -------------------------------------------------------------------

@bp.get("/detalle-dia/<string:fecha>")
@jwt_required()
@role_required("admin", "supervisor")
@handle_db_errors
def detalle_dia(fecha: str):
    """
    Retorna detalle de todas las ventas de una fecha:
    - resumen del día
    - métodos de pago
    - productos más vendidos
    - lista de ventas con items
    """
    fecha_obj = _parse_date(fecha)
    if not fecha_obj:
        return jsonify({"error": "Formato de fecha inválido. Use YYYY-MM-DD"}), 400

    ventas = (
        Venta.query.options(
            selectinload(Venta.detalles).selectinload(DetalleVenta.producto),
            selectinload(Venta.cliente),
            selectinload(Venta.usuario),
        )
        .filter(Venta.fecha_venta == fecha_obj, Venta.estado == "completada")
        .order_by(Venta.created_at.desc())
        .all()
    )

    totales = db.session.query(
        func.count(Venta.id).label("cantidad"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total"),
        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),
        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),
        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento"),
        func.coalesce(func.sum(Venta.monto_pagado), Decimal("0")).label("pagado"),
        func.coalesce(func.sum(Venta.cambio), Decimal("0")).label("cambio")
    ).filter(
        Venta.fecha_venta == fecha_obj,
        Venta.estado == "completada"
    ).first()

    metodos_query = db.session.query(
        Venta.tipo_pago,
        func.count(Venta.id).label("cantidad"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total")
    ).filter(
        Venta.fecha_venta == fecha_obj,
        Venta.estado == "completada"
    ).group_by(Venta.tipo_pago).all()

    metodos_pago = [{
        "metodo": m.tipo_pago,
        "cantidad": int(m.cantidad or 0),
        "total": _to_float(m.total)
    } for m in metodos_query]

    # ✅ Productos más vendidos (sin N+1)
    productos_query = db.session.query(
        DetalleVenta.producto_id,
        Producto.nombre.label("producto_nombre"),
        Producto.codigo.label("producto_codigo"),
        func.coalesce(func.sum(DetalleVenta.cantidad), 0).label("cantidad_vendida"),
        func.coalesce(func.sum(DetalleVenta.subtotal), Decimal("0")).label("total_vendido")
    ).join(Producto, Producto.id == DetalleVenta.producto_id) \
     .join(Venta, Venta.id == DetalleVenta.venta_id) \
     .filter(
        Venta.fecha_venta == fecha_obj,
        Venta.estado == "completada"
    ).group_by(
        DetalleVenta.producto_id, Producto.nombre, Producto.codigo
    ).order_by(
        func.sum(DetalleVenta.cantidad).desc()
    ).limit(10).all()

    productos_mas_vendidos = [{
        "producto_id": int(p.producto_id),
        "producto_nombre": p.producto_nombre,
        "producto_codigo": p.producto_codigo,
        "cantidad_vendida": int(p.cantidad_vendida or 0),
        "total_vendido": _to_float(p.total_vendido)
    } for p in productos_query]

    ventas_detalle = []
    for v in ventas:
        ventas_detalle.append({
            "id": v.id,
            "numero": f"V-{v.id:06d}",
            "cliente": v.cliente.nombre_completo if v.cliente else "Consumidor Final",
            "usuario": v.usuario.nombre_completo if v.usuario else None,
            "total": _to_float(v.total),
            "subtotal": _to_float(v.subtotal),
            "impuestos": _to_float(v.impuestos),
            "descuento": _to_float(v.descuento),
            "tipo_pago": v.tipo_pago,
            "estado": v.estado,
            "hora": v.created_at.strftime("%H:%M:%S") if v.created_at else None,
            "items": [{
                "producto": d.producto.nombre if d.producto else None,
                "cantidad": int(d.cantidad or 0),
                "precio_unitario": _to_float(d.precio_unitario),
                "subtotal": _to_float(d.subtotal)
            } for d in (v.detalles or [])]
        })

    return jsonify({
        "fecha": fecha_obj.isoformat(),
        "resumen": {
            "cantidad_ventas": int(totales.cantidad or 0),
            "total_ventas": _to_float(totales.total),
            "subtotal": _to_float(totales.subtotal),
            "impuestos": _to_float(totales.impuestos),
            "descuento": _to_float(totales.descuento),
            "monto_pagado": _to_float(totales.pagado),
            "cambio": _to_float(totales.cambio)
        },
        "metodos_pago": metodos_pago,
        "productos_mas_vendidos": productos_mas_vendidos,
        "ventas": ventas_detalle
    }), 200


# -------------------------------------------------------------------
# ENDPOINT: Exportar PDF
# -------------------------------------------------------------------

@bp.get("/exportar-pdf")
@jwt_required()
@role_required("admin", "supervisor")
@handle_db_errors
def exportar_pdf():
    """
    Exporta PDF con opciones:

    Parámetros:
    - tipo: diario | detalle | resumen | mensual | anual
    - fecha: YYYY-MM-DD (si tipo=detalle)
    - desde/hasta: YYYY-MM-DD (si tipo=diario)
    - anio: YYYY (si tipo=mensual)
    - desde_anio/hasta_anio: YYYY (si tipo=anual)
    - limit: N (si tipo=anual)
    - titulo: string opcional
    - inline=1: abre en navegador (Ctrl+P)
    """
    tipo = request.args.get("tipo", "resumen").lower().strip()
    fecha = request.args.get("fecha")
    desde = request.args.get("desde")
    hasta = request.args.get("hasta")
    anio = request.args.get("anio")
    desde_anio = request.args.get("desde_anio")
    hasta_anio = request.args.get("hasta_anio")
    limit = request.args.get("limit")
    titulo = request.args.get("titulo", "Reporte de Ventas")

    buffer = BytesIO()

    # Validación mínima (no queremos PDFs vacíos por mala request)
    try:
        if tipo == "detalle":
            if not fecha:
                return jsonify({"error": "Falta parámetro 'fecha' para tipo=detalle"}), 400
            generar_pdf_detalle_dia(buffer, fecha, titulo)

        elif tipo == "diario":
            if not (desde and hasta):
                return jsonify({"error": "Faltan parámetros 'desde' y 'hasta' para tipo=diario"}), 400
            generar_pdf_por_dia(buffer, desde, hasta, titulo)

        elif tipo == "mensual":
            if not anio:
                return jsonify({"error": "Falta parámetro 'anio' para tipo=mensual"}), 400
            generar_pdf_mensual(buffer, anio, titulo)

        elif tipo == "anual":
            generar_pdf_anual(buffer, desde_anio, hasta_anio, limit, titulo)

        else:
            generar_pdf_resumen(buffer, titulo)

    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    buffer.seek(0)

    inline = request.args.get("inline", "0") == "1"
    disposition = "inline" if inline else "attachment"

    safe_title = _sanitize_filename(titulo)
    filename = f"{safe_title}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"

    resp = make_response(buffer.getvalue())
    resp.headers["Content-Type"] = "application/pdf"
    resp.headers["Content-Disposition"] = f'{disposition}; filename="{filename}"'
    return resp


# -------------------------------------------------------------------
# PDF: Resumen (dashboard)
# -------------------------------------------------------------------

def generar_pdf_resumen(buffer: BytesIO, titulo: str):
    doc = _pdf_doc_landscape(buffer)

    hoy = date.today()
    ayer = hoy - timedelta(days=1)
    inicio_mes = hoy.replace(day=1)

    cant_hoy, total_hoy = _q_ventas_resumen_por_fecha(hoy)
    cant_ayer, total_ayer = _q_ventas_resumen_por_fecha(ayer)
    cant_mes, total_mes = _q_ventas_resumen_desde(inicio_mes)

    bajo_stock = Producto.query.filter(
        Producto.activo == True,
        Producto.controla_stock == True,
        Producto.stock_actual > 0,
        Producto.stock_actual <= Producto.stock_minimo
    ).count()

    sin_stock = Producto.query.filter(
        Producto.activo == True,
        Producto.controla_stock == True,
        Producto.stock_actual == 0
    ).count()

    clientes_total = Cliente.query.filter_by(activo=True).count()
    clientes_con_credito = Cliente.query.filter(
        Cliente.activo == True,
        Cliente.saldo_pendiente > 0
    ).count()

    styles = getSampleStyleSheet()
    heading_style = ParagraphStyle("CustomHeading", parent=styles["Heading2"], fontSize=12, spaceAfter=6)

    elements = []
    _pdf_title(elements, titulo)

    elements.append(Paragraph("VENTAS", heading_style))

    ventas_data = [
        ["Período", "Cantidad Ventas", "Total Ventas", "Promedio por Venta"],
        ["Hoy", cant_hoy, _money(total_hoy), _money(_safe_div(total_hoy, cant_hoy))],
        ["Ayer", cant_ayer, _money(total_ayer), _money(_safe_div(total_ayer, cant_ayer))],
        ["Mes Actual", cant_mes, _money(total_mes), _money(_safe_div(total_mes, cant_mes))],
    ]

    ventas_table = _pdf_table(
        ventas_data,
        col_widths=[2 * inch, 1.7 * inch, 2 * inch, 2 * inch],
        header_bg=colors.darkblue,
        body_bg=colors.beige,
        font_size=10,
        grid_color=colors.black
    )

    elements.append(ventas_table)
    elements.append(Spacer(1, 16))

    elements.append(Paragraph("INVENTARIO Y CLIENTES", heading_style))

    otros_data = [
        ["Ítem", "Cantidad"],
        ["Productos bajo stock", bajo_stock],
        ["Productos sin stock", sin_stock],
        ["Clientes activos", clientes_total],
        ["Clientes con crédito", clientes_con_credito],
    ]

    otros_table = _pdf_table(
        otros_data,
        col_widths=[3.5 * inch, 2 * inch],
        header_bg=colors.darkgreen,
        body_bg=colors.whitesmoke,
        font_size=10,
        grid_color=colors.black
    )

    elements.append(otros_table)
    elements.append(Spacer(1, 16))

    elements.append(Paragraph("Sistema de Ventas e Inventario", styles["Normal"]))
    elements.append(Paragraph("Reporte generado automáticamente", styles["Italic"]))

    doc.build(elements)
    return buffer


# -------------------------------------------------------------------
# PDF: Diario (desde/hasta)
# -------------------------------------------------------------------

def generar_pdf_por_dia(buffer: BytesIO, desde: str, hasta: str, titulo: str):
    desde_date = _parse_date(desde)
    hasta_date = _parse_date(hasta)

    if not desde_date or not hasta_date:
        raise ValueError("Fechas inválidas (use YYYY-MM-DD)")
    if desde_date > hasta_date:
        raise ValueError("Fecha 'desde' no puede ser mayor que 'hasta'")

    resultados = _q_ventas_por_dia(desde_date, hasta_date)

    doc = _pdf_doc_landscape(buffer)
    styles = getSampleStyleSheet()

    elements = []
    _pdf_title(elements, titulo, subtitle=f"Período: {desde_date.strftime('%d/%m/%Y')} - {hasta_date.strftime('%d/%m/%Y')}")

    total_ventas = sum(int(r.cantidad_ventas or 0) for r in resultados)
    total_monto = sum(_to_float(r.total_ventas) for r in resultados)

    resumen_data = [
        ["Días con Ventas", "Total Ventas", "Monto Total", "Promedio Diario"],
        [len(resultados), total_ventas, _money(total_monto), _money(_safe_div(total_monto, len(resultados)))]
    ]

    resumen_table = _pdf_table(
        resumen_data,
        col_widths=[2 * inch, 2 * inch, 2.5 * inch, 2.5 * inch],
        header_bg=colors.darkblue,
        body_bg=colors.lightblue,
        font_size=11,
        grid_color=colors.black
    )

    elements.append(resumen_table)
    elements.append(Spacer(1, 16))

    if resultados:
        elements.append(Paragraph("DETALLE POR DÍA", styles["Heading2"]))

        headers = ["Fecha", "Ventas", "Total", "Subtotal", "Impuestos", "Descuento", "Prom/Venta"]
        table_data = [headers]

        for res in resultados:
            cant = int(res.cantidad_ventas or 0)
            total = _to_float(res.total_ventas)
            promedio = _safe_div(total, cant)

            table_data.append([
                res.fecha_venta.strftime("%d/%m/%Y"),
                cant,
                _money(total),
                _money(res.subtotal),
                _money(res.impuestos),
                _money(res.descuento),
                _money(promedio)
            ])

        col_widths = [1.2 * inch, 0.8 * inch, 1.2 * inch, 1.2 * inch, 1 * inch, 1 * inch, 1.2 * inch]
        main_table = _pdf_table(table_data, col_widths=col_widths, header_bg=colors.grey, body_bg=colors.beige)

        elements.append(main_table)
    else:
        elements.append(Paragraph("No hay ventas en el período seleccionado", styles["Heading3"]))

    elements.append(Spacer(1, 16))
    elements.append(Paragraph("Fin del reporte", styles["Italic"]))

    doc.build(elements)
    return buffer


# -------------------------------------------------------------------
# PDF: Detalle de un día específico
# -------------------------------------------------------------------

def generar_pdf_detalle_dia(buffer: BytesIO, fecha_str: str, titulo: str):
    fecha = _parse_date(fecha_str)
    if not fecha:
        raise ValueError("Fecha inválida (use YYYY-MM-DD)")

    ventas = (
        Venta.query.options(
            selectinload(Venta.detalles).selectinload(DetalleVenta.producto),
            selectinload(Venta.cliente),
            selectinload(Venta.usuario),
        )
        .filter(Venta.fecha_venta == fecha, Venta.estado == "completada")
        .order_by(Venta.created_at.desc())
        .all()
    )

    totales = db.session.query(
        func.count(Venta.id).label("cantidad"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total"),
        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),
        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),
        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento")
    ).filter(
        Venta.fecha_venta == fecha,
        Venta.estado == "completada"
    ).first()

    metodos_query = db.session.query(
        Venta.tipo_pago,
        func.count(Venta.id).label("cantidad"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total")
    ).filter(
        Venta.fecha_venta == fecha,
        Venta.estado == "completada"
    ).group_by(Venta.tipo_pago).all()

    doc = _pdf_doc_portrait(buffer)
    styles = getSampleStyleSheet()

    elements = []
    _pdf_title(elements, titulo, subtitle=f"Fecha: {fecha.strftime('%Y-%m-%d')}")

    resumen_data = [
        ["Total Ventas", "Monto Total", "Subtotal", "Impuestos", "Descuento"],
        [
            int(totales.cantidad or 0),
            _money(totales.total),
            _money(totales.subtotal),
            _money(totales.impuestos),
            _money(totales.descuento),
        ]
    ]

    resumen_table = _pdf_table(
        resumen_data,
        col_widths=[1.2 * inch, 1.5 * inch, 1.5 * inch, 1.2 * inch, 1.2 * inch],
        header_bg=colors.darkgreen,
        body_bg=colors.lightgreen,
        font_size=10,
        grid_color=colors.black
    )
    elements.append(resumen_table)
    elements.append(Spacer(1, 12))

    if metodos_query:
        elements.append(Paragraph("MÉTODOS DE PAGO", styles["Heading2"]))

        metodos_data = [["Método", "Cantidad", "Total", "%"]]
        total_dia = _to_float(totales.total)

        for m in metodos_query:
            m_total = _to_float(m.total)
            porcentaje = (m_total / total_dia * 100) if total_dia > 0 else 0
            metodos_data.append([
                (m.tipo_pago or "").upper(),
                int(m.cantidad or 0),
                _money(m_total),
                f"{porcentaje:.1f}%"
            ])

        metodos_table = _pdf_table(
            metodos_data,
            col_widths=[1.5 * inch, 1 * inch, 1.5 * inch, 1 * inch],
            header_bg=colors.grey,
            body_bg=colors.whitesmoke,
            font_size=10
        )
        elements.append(metodos_table)
        elements.append(Spacer(1, 12))

    if ventas:
        elements.append(Paragraph(f"VENTAS DEL DÍA ({len(ventas)})", styles["Heading2"]))
        elements.append(Spacer(1, 6))

        for i, venta in enumerate(ventas, 1):
            venta_header = f"Venta #{venta.id} - {venta.created_at.strftime('%H:%M:%S') if venta.created_at else ''}"
            elements.append(Paragraph(venta_header, styles["Heading3"]))

            info_data = [
                ["Cliente", venta.cliente.nombre_completo if venta.cliente else "Consumidor Final"],
                ["Usuario", venta.usuario.nombre_completo if venta.usuario else ""],
                ["Total", _money(venta.total)],
                ["Método", (venta.tipo_pago or "").upper()],
            ]

            info_table = Table(info_data, colWidths=[1.5 * inch, 4 * inch])
            info_table.setStyle(TableStyle([
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("ALIGN", (0, 0), (0, -1), "LEFT"),
                ("ALIGN", (1, 0), (1, -1), "LEFT"),
                ("BACKGROUND", (0, 0), (-1, -1), colors.whitesmoke),
            ]))
            elements.append(info_table)
            elements.append(Spacer(1, 6))

            if venta.detalles:
                items_data = [["Producto", "Cant", "Precio", "Subtotal"]]
                for d in venta.detalles:
                    items_data.append([
                        d.producto.nombre if d.producto else "N/A",
                        int(d.cantidad or 0),
                        _money(d.precio_unitario),
                        _money(d.subtotal),
                    ])

                items_data.append(["TOTAL", "", "", _money(venta.total)])

                items_table = Table(items_data, colWidths=[3 * inch, 0.6 * inch, 1 * inch, 1.2 * inch])
                items_table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                    ("GRID", (0, 0), (-1, -2), 0.5, colors.grey),
                    ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),
                    ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                    ("BACKGROUND", (0, -1), (-1, -1), colors.lightblue),
                ]))
                elements.append(items_table)

            elements.append(Spacer(1, 10))

            if i % 3 == 0 and i < len(ventas):
                elements.append(PageBreak())

    else:
        elements.append(Paragraph("No hay ventas registradas para este día", styles["Heading3"]))

    elements.append(Spacer(1, 16))
    elements.append(Paragraph("Fin del reporte", styles["Italic"]))

    doc.build(elements)
    return buffer


# -------------------------------------------------------------------
# PDF: Mensual (por año)
# -------------------------------------------------------------------

def generar_pdf_mensual(buffer: BytesIO, anio_str: str, titulo: str):
    try:
        anio = int(anio_str)
    except ValueError:
        raise ValueError("Año inválido")

    resultados = _q_ventas_por_mes(anio)

    meses_nombres = ["Ene", "Feb", "Mar", "Abr", "May", "Jun",
                     "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]

    meses_data = []
    for mes_num in range(1, 13):
        mes_result = next((r for r in resultados if int(r.mes) == mes_num), None)
        if mes_result:
            meses_data.append({
                "mes": mes_num,
                "nombre": meses_nombres[mes_num - 1],
                "cantidad": int(mes_result.cantidad_ventas or 0),
                "total": _to_float(mes_result.total_ventas),
                "subtotal": _to_float(mes_result.subtotal),
                "impuestos": _to_float(mes_result.impuestos),
                "descuento": _to_float(mes_result.descuento)
            })
        else:
            meses_data.append({
                "mes": mes_num,
                "nombre": meses_nombres[mes_num - 1],
                "cantidad": 0,
                "total": 0.0,
                "subtotal": 0.0,
                "impuestos": 0.0,
                "descuento": 0.0
            })

    doc = _pdf_doc_landscape(buffer)
    styles = getSampleStyleSheet()

    elements = []
    _pdf_title(elements, titulo, subtitle=f"Año: {anio}")

    total_ventas = sum(m["cantidad"] for m in meses_data)
    total_monto = sum(m["total"] for m in meses_data)
    meses_con_ventas = [m for m in meses_data if m["cantidad"] > 0]

    resumen_data = [
        ["Año", "Meses con Ventas", "Total Ventas", "Monto Total", "Promedio Mensual"],
        [
            anio,
            len(meses_con_ventas),
            total_ventas,
            _money(total_monto),
            _money(_safe_div(total_monto, len(meses_con_ventas)))
        ]
    ]

    resumen_table = _pdf_table(
        resumen_data,
        col_widths=[1.5 * inch, 1.5 * inch, 1.5 * inch, 2 * inch, 2 * inch],
        header_bg=colors.darkblue,
        body_bg=colors.lightblue,
        font_size=10,
        grid_color=colors.black
    )

    elements.append(resumen_table)
    elements.append(Spacer(1, 16))

    elements.append(Paragraph("DETALLE POR MES", styles["Heading2"]))

    headers = ["Mes", "Ventas", "Total", "Subtotal", "Impuestos", "Descuento", "Prom/Venta"]
    table_data = [headers]

    for mes in meses_data:
        cant = mes["cantidad"]
        total = mes["total"]
        table_data.append([
            mes["nombre"],
            cant,
            _money(total),
            _money(mes["subtotal"]),
            _money(mes["impuestos"]),
            _money(mes["descuento"]),
            _money(_safe_div(total, cant))
        ])

    # Totales
    table_data.append([
        "TOTAL AÑO",
        total_ventas,
        _money(total_monto),
        _money(sum(m["subtotal"] for m in meses_data)),
        _money(sum(m["impuestos"] for m in meses_data)),
        _money(sum(m["descuento"] for m in meses_data)),
        _money(_safe_div(total_monto, total_ventas))
    ])

    col_widths = [1 * inch, 0.8 * inch, 1.2 * inch, 1.2 * inch, 1 * inch, 1 * inch, 1.2 * inch]
    main_table = Table(table_data, colWidths=col_widths, repeatRows=1)

    main_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 9),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
        ("BACKGROUND", (0, 1), (-1, -2), colors.beige),
        ("GRID", (0, 0), (-1, -2), 0.5, colors.grey),
        ("BACKGROUND", (0, -1), (-1, -1), colors.lightgreen),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),
    ]))

    elements.append(main_table)
    elements.append(Spacer(1, 16))
    elements.append(Paragraph(f"Reporte anual {anio} - Sistema de Ventas", styles["Italic"]))

    doc.build(elements)
    return buffer


# -------------------------------------------------------------------
# PDF: Anual (por rango de años)
# -------------------------------------------------------------------

def generar_pdf_anual(buffer: BytesIO, desde_anio_str: Optional[str], hasta_anio_str: Optional[str], limit_str: Optional[str], titulo: str):
    if desde_anio_str and hasta_anio_str:
        try:
            desde = int(desde_anio_str)
            hasta = int(hasta_anio_str)
            if desde > hasta:
                raise ValueError("Año 'desde' no puede ser mayor que 'hasta'")
        except ValueError as e:
            raise ValueError(f"Años inválidos: {e}")
    else:
        limit = _parse_int(limit_str, 5, min_value=1)
        hasta = date.today().year
        desde = hasta - limit + 1

    resultados = _q_ventas_por_anio(desde, hasta)

    anios_data = [{
        "anio": int(r.anio),
        "cantidad": int(r.cantidad_ventas or 0),
        "total": _to_float(r.total_ventas)
    } for r in resultados]

    anios_data.sort(key=lambda x: x["anio"], reverse=True)

    doc = _pdf_doc_landscape(buffer)
    styles = getSampleStyleSheet()

    elements = []
    subtitle = f"Período: {desde} - {hasta}" if (desde_anio_str and hasta_anio_str) else f"Últimos {len(anios_data)} años"
    _pdf_title(elements, titulo, subtitle=subtitle)

    total_ventas = sum(a["cantidad"] for a in anios_data)
    total_monto = sum(a["total"] for a in anios_data)

    resumen_data = [
        ["Años", "Total Ventas", "Monto Total", "Promedio Anual", "Promedio por Venta"],
        [
            len(anios_data),
            total_ventas,
            _money(total_monto),
            _money(_safe_div(total_monto, len(anios_data))),
            _money(_safe_div(total_monto, total_ventas)),
        ]
    ]

    resumen_table = _pdf_table(
        resumen_data,
        col_widths=[1.2 * inch, 1.5 * inch, 2 * inch, 1.8 * inch, 1.8 * inch],
        header_bg=colors.darkgreen,
        body_bg=colors.lightgreen,
        font_size=10,
        grid_color=colors.black
    )
    elements.append(resumen_table)
    elements.append(Spacer(1, 16))

    if anios_data:
        elements.append(Paragraph("DETALLE POR AÑO", styles["Heading2"]))

        headers = ["Año", "Ventas", "Total", "Promedio por Venta", "Crecimiento %"]
        table_data = [headers]

        growth_styles = []  # aquí guardamos estilos por fila (verde/rojo)
        for i, row in enumerate(anios_data):
            anio = row["anio"]
            cant = row["cantidad"]
            total = row["total"]
            promedio = _safe_div(total, cant)

            crecimiento = "N/A"
            if i < len(anios_data) - 1:
                prev_total = anios_data[i + 1]["total"]
                if prev_total > 0:
                    crec = ((total - prev_total) / prev_total) * 100
                    if crec > 0:
                        crecimiento = f"▲ {crec:+.1f}%"
                        growth_styles.append(("TEXTCOLOR", (4, i + 1), (4, i + 1), colors.green))
                    elif crec < 0:
                        crecimiento = f"▼ {crec:+.1f}%"
                        growth_styles.append(("TEXTCOLOR", (4, i + 1), (4, i + 1), colors.red))
                    else:
                        crecimiento = f"= {crec:+.1f}%"

            table_data.append([
                str(anio),
                cant,
                _money(total),
                _money(promedio),
                crecimiento
            ])

        col_widths = [1 * inch, 1 * inch, 1.5 * inch, 1.5 * inch, 1.5 * inch]
        main_table = Table(table_data, colWidths=col_widths, repeatRows=1)

        base_style = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
            ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ]
        base_style.extend(growth_styles)  # ✅ crecimiento coloreado sin lambdas

        main_table.setStyle(TableStyle(base_style))
        elements.append(main_table)
    else:
        elements.append(Paragraph("No hay ventas en el período seleccionado", styles["Heading3"]))

    elements.append(Spacer(1, 16))
    elements.append(Paragraph("Reporte histórico - Sistema de Ventas", styles["Italic"]))

    doc.build(elements)
    return buffer
```

### `app/api/reportes/pdf.py`

- Tamaño: `16723` bytes
- Modificado: `2026-01-19 17:53:43`

```python
# app/reportes/pdf.py

from __future__ import annotations



from datetime import datetime, date

from typing import Any



from reportlab.lib.pagesizes import letter, landscape

from reportlab.platypus import (

    SimpleDocTemplate, Table, TableStyle,

    Paragraph, Spacer, PageBreak

)

from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

from reportlab.lib.enums import TA_CENTER

from reportlab.lib.units import inch

from reportlab.lib import colors



from .utils import money, to_float, percent





# ---------------------------------------------------------

# PDF Helpers

# ---------------------------------------------------------



def _styles():

    styles = getSampleStyleSheet()

    title = ParagraphStyle(

        "TitleX",

        parent=styles["Title"],

        fontSize=16,

        alignment=TA_CENTER,

        spaceAfter=8,

    )

    subtitle = ParagraphStyle(

        "SubtitleX",

        parent=styles["Normal"],

        fontSize=10,

        spaceAfter=6,

    )

    section = ParagraphStyle(

        "SectionX",

        parent=styles["Heading2"],

        fontSize=12,

        spaceAfter=6,

    )

    return styles, title, subtitle, section





def _make_table(data, col_widths=None, header_bg=colors.grey, header_text=colors.whitesmoke, body_bg=colors.beige):

    t = Table(data, colWidths=col_widths, repeatRows=1)

    t.setStyle(TableStyle([

        ("BACKGROUND", (0, 0), (-1, 0), header_bg),

        ("TEXTCOLOR", (0, 0), (-1, 0), header_text),

        ("ALIGN", (0, 0), (-1, -1), "CENTER"),

        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),

        ("FONTSIZE", (0, 0), (-1, 0), 9),

        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),

        ("BACKGROUND", (0, 1), (-1, -1), body_bg),

        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),

    ]))

    return t





def _doc(buffer, horizontal: bool):

    return SimpleDocTemplate(

        buffer,

        pagesize=(landscape(letter) if horizontal else letter),

        rightMargin=0.5 * inch,

        leftMargin=0.5 * inch,

        topMargin=0.5 * inch,

        bottomMargin=0.5 * inch

    )





def _header(elements: list, titulo: str, subtitle_lines: list[str] | None = None):

    styles, title, subtitle, _ = _styles()

    elements.append(Paragraph(titulo, title))

    if subtitle_lines:

        for line in subtitle_lines:

            elements.append(Paragraph(line, subtitle))

    elements.append(Paragraph(f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}", styles["Normal"]))

    elements.append(Spacer(1, 12))





# ---------------------------------------------------------

# PDF: Resumen (Dashboard)

# ---------------------------------------------------------



def pdf_resumen(buffer, titulo: str, dashboard_data: dict[str, Any]):

    doc = _doc(buffer, horizontal=True)

    styles, _, _, section = _styles()



    hoy = dashboard_data["fecha"]

    v = dashboard_data["ventas"]

    inv = dashboard_data["inventario"]

    cli = dashboard_data["clientes"]



    elements = []

    _header(elements, titulo, [f"Fecha: {hoy}"])



    elements.append(Paragraph("VENTAS", section))

    ventas_data = [

        ["Período", "Cantidad", "Total", "Promedio/Venta"],

        ["Hoy", v["hoy"]["cantidad"], money(v["hoy"]["total"]),

         money(v["hoy"]["total"] / (v["hoy"]["cantidad"] or 1)) if v["hoy"]["cantidad"] else "$0.00"],

        ["Ayer", v["ayer"]["cantidad"], money(v["ayer"]["total"]),

         money(v["ayer"]["total"] / (v["ayer"]["cantidad"] or 1)) if v["ayer"]["cantidad"] else "$0.00"],

        ["Mes", v["mes"]["cantidad"], money(v["mes"]["total"]),

         money(v["mes"]["total"] / (v["mes"]["cantidad"] or 1)) if v["mes"]["cantidad"] else "$0.00"],

    ]

    elements.append(_make_table(ventas_data, col_widths=[2*inch, 1.3*inch, 1.7*inch, 1.7*inch]))

    elements.append(Spacer(1, 14))



    elements.append(Paragraph("INVENTARIO Y CLIENTES", section))

    otros_data = [

        ["Ítem", "Cantidad"],

        ["Productos bajo stock", inv["bajo_stock"]],

        ["Productos sin stock", inv["sin_stock"]],

        ["Clientes activos", cli["total"]],

        ["Clientes con crédito", cli["con_credito"]],

    ]

    elements.append(_make_table(otros_data, col_widths=[3.2*inch, 1.8*inch]))

    elements.append(Spacer(1, 12))



    elements.append(Paragraph("Fin del reporte", styles["Italic"]))

    doc.build(elements)

    return buffer





# ---------------------------------------------------------

# PDF: Diario (por rango)

# ---------------------------------------------------------



def pdf_por_dia(buffer, titulo: str, desde: date, hasta: date, response_data: dict[str, Any]):

    doc = _doc(buffer, horizontal=True)

    styles, _, _, section = _styles()



    resumen = response_data["resumen"]

    dias = response_data["dias"]



    elements = []

    _header(elements, titulo, [f"Período: {desde.strftime('%d/%m/%Y')} - {hasta.strftime('%d/%m/%Y')}"])



    elements.append(Paragraph("RESUMEN", section))

    resumen_data = [

        ["Días con ventas", "Total Ventas", "Monto Total", "Promedio Diario"],

        [

            resumen["dias_con_ventas"],

            resumen["total_ventas"],

            money(resumen["total_monto"]),

            money(resumen["promedio_diario"]),

        ]

    ]

    elements.append(_make_table(resumen_data, col_widths=[1.8*inch, 1.4*inch, 1.8*inch, 1.8*inch],

                                header_bg=colors.darkblue, body_bg=colors.lightblue))

    elements.append(Spacer(1, 14))



    elements.append(Paragraph("DETALLE POR DÍA", section))



    headers = ["Fecha", "Ventas", "Total", "Subtotal", "Impuestos", "Descuento", "Prom/Venta"]

    table_data = [headers]



    for d in dias:

        cant = d["ventas"]["cantidad"]

        total = d["ventas"]["total"]

        table_data.append([

            datetime.strptime(d["fecha"], "%Y-%m-%d").strftime("%d/%m/%Y"),

            cant,

            money(total),

            money(d["ventas"]["subtotal"]),

            money(d["ventas"]["impuestos"]),

            money(d["ventas"]["descuento"]),

            money(d["ventas"]["promedio"]),

        ])



    col_widths = [1.2*inch, 0.8*inch, 1.2*inch, 1.2*inch, 1.1*inch, 1.1*inch, 1.2*inch]

    elements.append(_make_table(table_data, col_widths=col_widths))

    elements.append(Spacer(1, 12))

    elements.append(Paragraph("Fin del reporte", styles["Italic"]))



    doc.build(elements)

    return buffer





# ---------------------------------------------------------

# PDF: Detalle Día

# ---------------------------------------------------------



def pdf_detalle_dia(buffer, titulo: str, fecha: date, detail_data: dict[str, Any]):

    doc = _doc(buffer, horizontal=False)

    styles, _, _, section = _styles()



    resumen = detail_data["resumen"]

    metodos = detail_data["metodos_pago"]

    ventas = detail_data["ventas"]



    elements = []

    _header(elements, titulo, [f"Fecha: {fecha.strftime('%Y-%m-%d')}"])



    elements.append(Paragraph("RESUMEN DEL DÍA", section))

    resumen_data = [

        ["Ventas", "Total", "Subtotal", "Impuestos", "Descuento"],

        [

            resumen["cantidad_ventas"],

            money(resumen["total_ventas"]),

            money(resumen["subtotal"]),

            money(resumen["impuestos"]),

            money(resumen["descuento"]),

        ]

    ]

    elements.append(_make_table(resumen_data, col_widths=[1.0*inch, 1.3*inch, 1.3*inch, 1.2*inch, 1.2*inch],

                                header_bg=colors.darkgreen, body_bg=colors.lightgreen))

    elements.append(Spacer(1, 12))



    if metodos:

        elements.append(Paragraph("MÉTODOS DE PAGO", section))

        total_dia = resumen["total_ventas"]



        metodos_data = [["Método", "Cantidad", "Total", "%"]]

        for m in metodos:

            metodos_data.append([

                (m["metodo"] or "").upper(),

                m["cantidad"],

                money(m["total"]),

                f"{percent(m['total'], total_dia):.1f}%"

            ])



        elements.append(_make_table(metodos_data, col_widths=[1.5*inch, 1.0*inch, 1.5*inch, 1.0*inch]))

        elements.append(Spacer(1, 12))



    elements.append(Paragraph(f"VENTAS ({len(ventas)})", section))

    elements.append(Spacer(1, 6))



    for i, v in enumerate(ventas, 1):

        elements.append(Paragraph(f"Venta {v['numero']} - {v.get('hora') or ''}", styles["Heading3"]))



        info_data = [

            ["Cliente", v["cliente"]],

            ["Usuario", v.get("usuario") or ""],

            ["Total", money(v["total"])],

            ["Método", (v.get("tipo_pago") or "").upper()],

        ]

        info_table = Table(info_data, colWidths=[1.3*inch, 4.8*inch])

        info_table.setStyle(TableStyle([

            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),

            ("ALIGN", (0, 0), (-1, -1), "LEFT"),

            ("BACKGROUND", (0, 0), (-1, -1), colors.whitesmoke),

            ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),

        ]))

        elements.append(info_table)

        elements.append(Spacer(1, 6))



        items = v.get("items") or []

        if items:

            items_data = [["Producto", "Cant", "Precio", "Subtotal"]]

            for it in items:

                items_data.append([

                    it.get("producto") or "N/A",

                    it.get("cantidad") or 0,

                    money(it.get("precio_unitario")),

                    money(it.get("subtotal")),

                ])

            items_data.append(["TOTAL", "", "", money(v["total"])])



            items_table = Table(items_data, colWidths=[3.1*inch, 0.7*inch, 1.0*inch, 1.2*inch])

            items_table.setStyle(TableStyle([

                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),

                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),

                ("ALIGN", (1, 0), (-1, -1), "RIGHT"),

                ("GRID", (0, 0), (-1, -2), 0.25, colors.lightgrey),

                ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),

                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),

                ("BACKGROUND", (0, -1), (-1, -1), colors.lightblue),

            ]))

            elements.append(items_table)



        elements.append(Spacer(1, 10))



        if i % 3 == 0 and i < len(ventas):

            elements.append(PageBreak())



    elements.append(Spacer(1, 10))

    elements.append(Paragraph("Fin del reporte", styles["Italic"]))



    doc.build(elements)

    return buffer





# ---------------------------------------------------------

# PDF: Mensual

# ---------------------------------------------------------



def pdf_mensual(buffer, titulo: str, anio: int, response_data: dict[str, Any]):

    doc = _doc(buffer, horizontal=True)

    styles, _, _, section = _styles()



    meses = response_data["meses"]

    resumen = response_data["resumen"]



    nombres = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]



    elements = []

    _header(elements, titulo, [f"Año: {anio}"])



    elements.append(Paragraph("RESUMEN", section))

    resumen_data = [

        ["Total Ventas", "Monto Total", "Promedio Mensual"],

        [

            resumen["total_ventas"],

            money(resumen["total_monto"]),

            money(resumen["promedio_mensual"]),

        ]

    ]

    elements.append(_make_table(resumen_data, col_widths=[1.6*inch, 2.0*inch, 2.0*inch],

                                header_bg=colors.darkblue, body_bg=colors.lightblue))

    elements.append(Spacer(1, 14))



    elements.append(Paragraph("DETALLE POR MES", section))

    headers = ["Mes", "Ventas", "Total", "Subtotal", "Impuestos", "Descuento", "Prom/Venta"]

    table_data = [headers]



    total_ventas = 0

    total_monto = 0.0

    total_sub = 0.0

    total_imp = 0.0

    total_desc = 0.0



    for m in meses:

        mes_num = m["mes"]

        cant = m["cantidad"]

        total = m["total"]

        promedio = (total / cant) if cant > 0 else 0.0



        table_data.append([

            nombres[mes_num - 1],

            cant,

            money(total),

            money(m["subtotal"]),

            money(m["impuestos"]),

            money(m["descuento"]),

            money(promedio),

        ])



        total_ventas += cant

        total_monto += total

        total_sub += to_float(m["subtotal"])

        total_imp += to_float(m["impuestos"])

        total_desc += to_float(m["descuento"])



    table_data.append([

        "TOTAL",

        total_ventas,

        money(total_monto),

        money(total_sub),

        money(total_imp),

        money(total_desc),

        money(total_monto / total_ventas) if total_ventas > 0 else "$0.00"

    ])



    col_widths = [1.0*inch, 0.8*inch, 1.2*inch, 1.2*inch, 1.1*inch, 1.1*inch, 1.2*inch]

    t = Table(table_data, colWidths=col_widths, repeatRows=1)



    style = [

        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),

        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),

        ("ALIGN", (0, 0), (-1, -1), "CENTER"),

        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),

        ("FONTSIZE", (0, 0), (-1, 0), 9),

        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),

        ("BACKGROUND", (0, 1), (-1, -2), colors.beige),

        ("GRID", (0, 0), (-1, -2), 0.5, colors.grey),

        ("BACKGROUND", (0, -1), (-1, -1), colors.lightgreen),

        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),

        ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),

    ]

    t.setStyle(TableStyle(style))



    elements.append(t)

    elements.append(Spacer(1, 12))

    elements.append(Paragraph("Fin del reporte", styles["Italic"]))



    doc.build(elements)

    return buffer





# ---------------------------------------------------------

# PDF: Anual

# ---------------------------------------------------------



def pdf_anual(buffer, titulo: str, desde: int, hasta: int, response_data: dict[str, Any]):

    doc = _doc(buffer, horizontal=True)

    styles, _, _, section = _styles()



    anios = response_data["anios"]

    resumen = response_data["resumen"]



    elements = []

    _header(elements, titulo, [f"Período: {desde} - {hasta}"])



    elements.append(Paragraph("RESUMEN", section))

    resumen_data = [

        ["Años", "Total Ventas", "Monto Total"],

        [resumen["anios"], resumen["total_ventas"], money(resumen["total_monto"])]

    ]

    elements.append(_make_table(resumen_data, col_widths=[1.2*inch, 1.6*inch, 2.0*inch],

                                header_bg=colors.darkgreen, body_bg=colors.lightgreen))

    elements.append(Spacer(1, 14))



    elements.append(Paragraph("DETALLE POR AÑO", section))



    headers = ["Año", "Ventas", "Total", "Prom/Venta", "Crecimiento %"]

    table_data = [headers]



    # crecimiento color por fila (sin lambdas)

    growth_colors = []



    for i, a in enumerate(anios):

        anio = a["anio"]

        cant = a["cantidad"]

        total = a["total"]

        prom = (total / cant) if cant > 0 else 0.0



        crec_txt = ""

        crec_color = colors.black



        if i < len(anios) - 1:

            prev_total = anios[i + 1]["total"]

            if prev_total > 0:

                crec = ((total - prev_total) / prev_total) * 100

                crec_txt = f"{crec:+.1f}%"

                if crec > 0:

                    crec_color = colors.green

                elif crec < 0:

                    crec_color = colors.red



        table_data.append([str(anio), cant, money(total), money(prom), crec_txt])

        growth_colors.append(crec_color)



    t = Table(table_data, colWidths=[1.0*inch, 1.0*inch, 1.6*inch, 1.6*inch, 1.4*inch], repeatRows=1)



    style = [

        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),

        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),

        ("ALIGN", (0, 0), (-1, -1), "CENTER"),

        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),

        ("FONTSIZE", (0, 0), (-1, 0), 9),

        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),

        ("BACKGROUND", (0, 1), (-1, -1), colors.beige),

        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),

    ]



    # aplicar colores por fila en la columna crecimiento

    for row_i, c in enumerate(growth_colors, start=1):

        style.append(("TEXTCOLOR", (4, row_i), (4, row_i), c))



    t.setStyle(TableStyle(style))

    elements.append(t)



    elements.append(Spacer(1, 12))

    elements.append(Paragraph("Fin del reporte", styles["Italic"]))



    doc.build(elements)

    return buffer
```

### `app/api/reportes/queries.py`

- Tamaño: `12534` bytes
- Modificado: `2026-01-19 17:52:58`

```python
# app/reportes/queries.py

from __future__ import annotations



from datetime import date, timedelta

from decimal import Decimal

from typing import Any



from sqlalchemy import func, extract



from app.extensions import db

from app.models.venta import Venta, DetalleVenta

from app.models.producto import Producto

from app.models.cliente import Cliente



from .utils import to_float, dec0





# ---------------------------------------------------------

# DASHBOARD

# ---------------------------------------------------------



def get_dashboard_data() -> dict[str, Any]:

    hoy = date.today()

    ayer = hoy - timedelta(days=1)

    inicio_mes = hoy.replace(day=1)



    ventas_hoy = db.session.query(

        func.count(Venta.id),

        func.coalesce(func.sum(Venta.total), dec0())

    ).filter(

        Venta.fecha_venta == hoy,

        Venta.estado == "completada"

    ).first()



    ventas_ayer = db.session.query(

        func.count(Venta.id),

        func.coalesce(func.sum(Venta.total), dec0())

    ).filter(

        Venta.fecha_venta == ayer,

        Venta.estado == "completada"

    ).first()



    ventas_mes = db.session.query(

        func.count(Venta.id),

        func.coalesce(func.sum(Venta.total), dec0())

    ).filter(

        Venta.fecha_venta >= inicio_mes,

        Venta.estado == "completada"

    ).first()



    bajo_stock = Producto.query.filter(

        Producto.activo == True,

        Producto.controla_stock == True,

        Producto.stock_actual > 0,

        Producto.stock_actual <= Producto.stock_minimo

    ).count()



    sin_stock = Producto.query.filter(

        Producto.activo == True,

        Producto.controla_stock == True,

        Producto.stock_actual == 0

    ).count()



    clientes_total = Cliente.query.filter_by(activo=True).count()



    clientes_con_credito = Cliente.query.filter(

        Cliente.activo == True,

        Cliente.saldo_pendiente > 0

    ).count()



    def pack(row):

        cant = int(row[0] or 0)

        total = to_float(row[1])

        return {"cantidad": cant, "total": total}



    return {

        "fecha": hoy.isoformat(),

        "ventas": {

            "hoy": pack(ventas_hoy),

            "ayer": pack(ventas_ayer),

            "mes": pack(ventas_mes),

        },

        "inventario": {

            "bajo_stock": int(bajo_stock),

            "sin_stock": int(sin_stock),

        },

        "clientes": {

            "total": int(clientes_total),

            "con_credito": int(clientes_con_credito),

        }

    }





# ---------------------------------------------------------

# REPORTE POR DIA

# ---------------------------------------------------------



def get_sales_by_day(desde: date, hasta: date) -> list[dict[str, Any]]:

    """

    Retorna lista de días con agregados.

    """

    resultados = db.session.query(

        Venta.fecha_venta,

        func.count(Venta.id).label("cantidad_ventas"),

        func.coalesce(func.sum(Venta.total), dec0()).label("total_ventas"),

        func.coalesce(func.sum(Venta.subtotal), dec0()).label("subtotal"),

        func.coalesce(func.sum(Venta.impuestos), dec0()).label("impuestos"),

        func.coalesce(func.sum(Venta.descuento), dec0()).label("descuento")

    ).filter(

        Venta.fecha_venta.between(desde, hasta),

        Venta.estado == "completada"

    ).group_by(

        Venta.fecha_venta

    ).order_by(

        Venta.fecha_venta.desc()

    ).all()



    dias = []

    for r in resultados:

        cant = int(r.cantidad_ventas or 0)

        total = to_float(r.total_ventas)

        dias.append({

            "fecha": r.fecha_venta.isoformat(),

            "ventas": {

                "cantidad": cant,

                "total": total,

                "subtotal": to_float(r.subtotal),

                "impuestos": to_float(r.impuestos),

                "descuento": to_float(r.descuento),

                "promedio": (total / cant) if cant > 0 else 0.0

            }

        })



    return dias





def build_sales_by_day_response(desde: date, hasta: date) -> dict[str, Any]:

    dias = get_sales_by_day(desde, hasta)

    total_ventas = sum(d["ventas"]["cantidad"] for d in dias)

    total_monto = sum(d["ventas"]["total"] for d in dias)



    return {

        "filtro": {

            "desde": desde.isoformat(),

            "hasta": hasta.isoformat(),

            "dias": (hasta - desde).days + 1

        },

        "resumen": {

            "total_ventas": total_ventas,

            "total_monto": total_monto,

            "promedio_diario": (total_monto / len(dias)) if dias else 0.0,

            "dias_con_ventas": len(dias)

        },

        "dias": dias

    }





# ---------------------------------------------------------

# REPORTE MENSUAL

# ---------------------------------------------------------



def get_sales_by_month(anio: int) -> list[dict[str, Any]]:

    """

    Retorna 12 meses, aunque algunos estén en cero.

    """

    resultados = db.session.query(

        extract("month", Venta.fecha_venta).label("mes"),

        func.count(Venta.id).label("cantidad_ventas"),

        func.coalesce(func.sum(Venta.total), dec0()).label("total_ventas"),

        func.coalesce(func.sum(Venta.subtotal), dec0()).label("subtotal"),

        func.coalesce(func.sum(Venta.impuestos), dec0()).label("impuestos"),

        func.coalesce(func.sum(Venta.descuento), dec0()).label("descuento")

    ).filter(

        extract("year", Venta.fecha_venta) == anio,

        Venta.estado == "completada"

    ).group_by(

        extract("month", Venta.fecha_venta)

    ).order_by(

        extract("month", Venta.fecha_venta)

    ).all()



    # Index rápido

    idx = {int(r.mes): r for r in resultados}



    meses = []

    for mes in range(1, 13):

        r = idx.get(mes)

        if r:

            meses.append({

                "mes": mes,

                "cantidad": int(r.cantidad_ventas or 0),

                "total": to_float(r.total_ventas),

                "subtotal": to_float(r.subtotal),

                "impuestos": to_float(r.impuestos),

                "descuento": to_float(r.descuento),

            })

        else:

            meses.append({

                "mes": mes,

                "cantidad": 0,

                "total": 0.0,

                "subtotal": 0.0,

                "impuestos": 0.0,

                "descuento": 0.0,

            })

    return meses





def build_sales_by_month_response(anio: int) -> dict[str, Any]:

    meses = get_sales_by_month(anio)

    total_ventas = sum(m["cantidad"] for m in meses)

    total_monto = sum(m["total"] for m in meses)

    meses_con_ventas = [m for m in meses if m["cantidad"] > 0]



    return {

        "anio": anio,

        "resumen": {

            "total_ventas": total_ventas,

            "total_monto": total_monto,

            "promedio_mensual": (total_monto / len(meses_con_ventas)) if meses_con_ventas else 0.0,

        },

        "meses": meses

    }





# ---------------------------------------------------------

# REPORTE ANUAL

# ---------------------------------------------------------



def get_sales_by_year(desde: int, hasta: int) -> list[dict[str, Any]]:

    resultados = db.session.query(

        extract("year", Venta.fecha_venta).label("anio"),

        func.count(Venta.id).label("cantidad_ventas"),

        func.coalesce(func.sum(Venta.total), dec0()).label("total_ventas")

    ).filter(

        extract("year", Venta.fecha_venta).between(desde, hasta),

        Venta.estado == "completada"

    ).group_by(

        extract("year", Venta.fecha_venta)

    ).order_by(

        extract("year", Venta.fecha_venta).desc()

    ).all()



    anios = []

    for r in resultados:

        anios.append({

            "anio": int(r.anio),

            "cantidad": int(r.cantidad_ventas or 0),

            "total": to_float(r.total_ventas)

        })



    anios.sort(key=lambda x: x["anio"], reverse=True)

    return anios





def build_sales_by_year_response(desde: int, hasta: int) -> dict[str, Any]:

    anios = get_sales_by_year(desde, hasta)

    return {

        "resumen": {

            "total_ventas": sum(a["cantidad"] for a in anios),

            "total_monto": sum(a["total"] for a in anios),

            "anios": len(anios)

        },

        "anios": anios

    }





# ---------------------------------------------------------

# DETALLE DIA

# ---------------------------------------------------------



def build_day_detail_response(fecha_obj: date) -> dict[str, Any]:

    ventas = Venta.query.filter(

        Venta.fecha_venta == fecha_obj,

        Venta.estado == "completada"

    ).order_by(Venta.created_at.desc()).all()



    totales = db.session.query(

        func.count(Venta.id).label("cantidad"),

        func.coalesce(func.sum(Venta.total), dec0()).label("total"),

        func.coalesce(func.sum(Venta.subtotal), dec0()).label("subtotal"),

        func.coalesce(func.sum(Venta.impuestos), dec0()).label("impuestos"),

        func.coalesce(func.sum(Venta.descuento), dec0()).label("descuento"),

        func.coalesce(func.sum(Venta.monto_pagado), dec0()).label("pagado"),

        func.coalesce(func.sum(Venta.cambio), dec0()).label("cambio")

    ).filter(

        Venta.fecha_venta == fecha_obj,

        Venta.estado == "completada"

    ).first()



    metodos_query = db.session.query(

        Venta.tipo_pago,

        func.count(Venta.id).label("cantidad"),

        func.coalesce(func.sum(Venta.total), dec0()).label("total")

    ).filter(

        Venta.fecha_venta == fecha_obj,

        Venta.estado == "completada"

    ).group_by(Venta.tipo_pago).all()



    metodos_pago = [

        {

            "metodo": m.tipo_pago,

            "cantidad": int(m.cantidad or 0),

            "total": to_float(m.total)

        }

        for m in metodos_query

    ]



    productos_query = db.session.query(

        DetalleVenta.producto_id,

        func.sum(DetalleVenta.cantidad).label("cantidad_vendida"),

        func.sum(DetalleVenta.subtotal).label("total_vendido")

    ).join(Venta).filter(

        Venta.fecha_venta == fecha_obj,

        Venta.estado == "completada"

    ).group_by(

        DetalleVenta.producto_id

    ).order_by(

        func.sum(DetalleVenta.cantidad).desc()

    ).limit(10).all()



    productos_mas_vendidos = []

    for p in productos_query:

        producto = Producto.query.get(p.producto_id)

        if producto:

            productos_mas_vendidos.append({

                "producto_id": p.producto_id,

                "producto_nombre": producto.nombre,

                "producto_codigo": producto.codigo,

                "cantidad_vendida": int(p.cantidad_vendida or 0),

                "total_vendido": to_float(p.total_vendido)

            })



    ventas_detalle = []

    for v in ventas:

        ventas_detalle.append({

            "id": v.id,

            "numero": f"V-{v.id:06d}",

            "cliente": v.cliente.nombre_completo if v.cliente else "Consumidor Final",

            "usuario": v.usuario.nombre_completo if v.usuario else None,

            "total": to_float(v.total),

            "subtotal": to_float(v.subtotal),

            "impuestos": to_float(v.impuestos),

            "descuento": to_float(v.descuento),

            "tipo_pago": v.tipo_pago,

            "estado": v.estado,

            "hora": v.created_at.strftime("%H:%M:%S") if v.created_at else None,

            "items": [

                {

                    "producto": d.producto.nombre if d.producto else None,

                    "cantidad": int(d.cantidad or 0),

                    "precio_unitario": to_float(d.precio_unitario),

                    "subtotal": to_float(d.subtotal)

                }

                for d in v.detalles

            ]

        })



    return {

        "fecha": fecha_obj.isoformat(),

        "resumen": {

            "cantidad_ventas": int(totales.cantidad or 0),

            "total_ventas": to_float(totales.total),

            "subtotal": to_float(totales.subtotal),

            "impuestos": to_float(totales.impuestos),

            "descuento": to_float(totales.descuento),

            "monto_pagado": to_float(totales.pagado),

            "cambio": to_float(totales.cambio)

        },

        "metodos_pago": metodos_pago,

        "productos_mas_vendidos": productos_mas_vendidos,

        "ventas": ventas_detalle

    }
```

### `app/api/reportes/routes.py`

- Tamaño: `7836` bytes
- Modificado: `2026-01-19 17:54:28`

```python
# app/reportes/routes.py

from __future__ import annotations



from datetime import date, timedelta, datetime

from io import BytesIO



from flask import Blueprint, jsonify, request

from flask_jwt_extended import jwt_required



from app.middleware.roles import role_required

from .base import handle_db_errors



from .utils import parse_date, safe_filename

from .queries import (

    get_dashboard_data,

    build_sales_by_day_response,

    build_sales_by_month_response,

    build_sales_by_year_response,

    build_day_detail_response,

)

from .pdf import (

    pdf_resumen,

    pdf_por_dia,

    pdf_detalle_dia,

    pdf_mensual,

    pdf_anual,

)



bp = Blueprint("reportes", __name__)





# ---------------------------------------------------------

# helpers de rutas

# ---------------------------------------------------------



def _resolve_date_range(desde_str: str | None, hasta_str: str | None, limit_str: str | None):

    """

    Rango por:

    - desde/hasta

    - limit (últimos N días)

    """

    hoy = date.today()



    if desde_str and hasta_str:

        desde = parse_date(desde_str)

        hasta = parse_date(hasta_str)

        if not desde or not hasta:

            return None, None, ("Formato de fecha inválido. Use YYYY-MM-DD", 400)

        if desde > hasta:

            return None, None, ("Fecha 'desde' no puede ser mayor que 'hasta'", 400)

        return desde, hasta, None



    # fallback: limit

    try:

        n = int(limit_str or "30")

        if n <= 0:

            return None, None, ("Parámetro 'limit' debe ser mayor que 0", 400)

        hasta = hoy

        desde = hoy - timedelta(days=n - 1)

        return desde, hasta, None

    except ValueError:

        return None, None, ("Parámetro 'limit' debe ser número entero", 400)





def _resolve_year_range(desde_str: str | None, hasta_str: str | None, limit_str: str | None):

    """

    Rango por:

    - desde/hasta (YYYY)

    - limit (últimos N años)

    """

    if desde_str and hasta_str:

        try:

            desde = int(desde_str)

            hasta = int(hasta_str)

            if desde > hasta:

                return None, None, ("Año 'desde' no puede ser mayor que 'hasta'", 400)

            return desde, hasta, None

        except ValueError:

            return None, None, ("Años deben ser numéricos", 400)



    try:

        n = int(limit_str or "5")

        if n <= 0:

            return None, None, ("Parámetro 'limit' debe ser mayor que 0", 400)

        hasta = date.today().year

        desde = hasta - n + 1

        return desde, hasta, None

    except ValueError:

        return None, None, ("Parámetro 'limit' debe ser número entero", 400)





# ---------------------------------------------------------

# endpoints JSON

# ---------------------------------------------------------



@bp.get("/dashboard")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def dashboard():

    return jsonify(get_dashboard_data()), 200





@bp.get("/por-dia")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def reporte_por_dia():

    desde, hasta, err = _resolve_date_range(

        request.args.get("desde"),

        request.args.get("hasta"),

        request.args.get("limit"),

    )

    if err:

        msg, code = err

        return jsonify({"error": msg}), code



    return jsonify(build_sales_by_day_response(desde, hasta)), 200





@bp.get("/por-mes")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def reporte_por_mes():

    anio_str = request.args.get("anio")

    if not anio_str:

        return jsonify({"error": "Parámetro 'anio' requerido (YYYY)"}), 400



    try:

        anio = int(anio_str)

        if anio < 2000 or anio > 2100:

            return jsonify({"error": "Año fuera de rango (2000-2100)"}), 400

    except ValueError:

        return jsonify({"error": "Año debe ser numérico"}), 400



    return jsonify(build_sales_by_month_response(anio)), 200





@bp.get("/por-anio")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def reporte_por_anio():

    desde, hasta, err = _resolve_year_range(

        request.args.get("desde"),

        request.args.get("hasta"),

        request.args.get("limit"),

    )

    if err:

        msg, code = err

        return jsonify({"error": msg}), code



    return jsonify(build_sales_by_year_response(desde, hasta)), 200





@bp.get("/detalle-dia/<string:fecha>")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def detalle_dia(fecha):

    fecha_obj = parse_date(fecha)

    if not fecha_obj:

        return jsonify({"error": "Formato de fecha inválido. Use YYYY-MM-DD"}), 400



    return jsonify(build_day_detail_response(fecha_obj)), 200





# ---------------------------------------------------------

# endpoint PDF

# ---------------------------------------------------------



@bp.get("/exportar-pdf")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def exportar_pdf():

    """

    tipo:

    - resumen (default)

    - diario

    - detalle

    - mensual

    - anual

    """

    tipo = (request.args.get("tipo", "resumen") or "resumen").strip().lower()

    titulo = request.args.get("titulo", "Reporte de Ventas")

    inline = request.args.get("inline", "0") == "1"



    buffer = BytesIO()



    # Construcción según tipo

    if tipo == "resumen":

        data = get_dashboard_data()

        pdf_resumen(buffer, titulo, data)



    elif tipo == "diario":

        desde, hasta, err = _resolve_date_range(

            request.args.get("desde"),

            request.args.get("hasta"),

            request.args.get("limit"),

        )

        if err:

            msg, code = err

            return jsonify({"error": msg}), code



        data = build_sales_by_day_response(desde, hasta)

        pdf_por_dia(buffer, titulo, desde, hasta, data)



    elif tipo == "detalle":

        fecha_str = request.args.get("fecha")

        fecha_obj = parse_date(fecha_str)

        if not fecha_obj:

            return jsonify({"error": "Parámetro 'fecha' inválido o faltante (YYYY-MM-DD)"}), 400



        data = build_day_detail_response(fecha_obj)

        pdf_detalle_dia(buffer, titulo, fecha_obj, data)



    elif tipo == "mensual":

        anio_str = request.args.get("anio")

        if not anio_str:

            return jsonify({"error": "Parámetro 'anio' requerido para tipo=mensual"}), 400



        try:

            anio = int(anio_str)

            if anio < 2000 or anio > 2100:

                return jsonify({"error": "Año fuera de rango (2000-2100)"}), 400

        except ValueError:

            return jsonify({"error": "Año debe ser numérico"}), 400



        data = build_sales_by_month_response(anio)

        pdf_mensual(buffer, titulo, anio, data)



    elif tipo == "anual":

        desde, hasta, err = _resolve_year_range(

            request.args.get("desde_anio"),

            request.args.get("hasta_anio"),

            request.args.get("limit"),

        )

        if err:

            msg, code = err

            return jsonify({"error": msg}), code



        data = build_sales_by_year_response(desde, hasta)

        pdf_anual(buffer, titulo, desde, hasta, data)



    else:

        return jsonify({"error": "Tipo inválido. Use resumen|diario|detalle|mensual|anual"}), 400



    buffer.seek(0)



    disposition = "inline" if inline else "attachment"

    filename = f"{safe_filename(titulo)}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"



    return buffer.getvalue(), 200, {

        "Content-Type": "application/pdf",

        "Content-Disposition": f'{disposition}; filename="{filename}"'

    }
```

### `app/api/reportes/utils.py`

- Tamaño: `1335` bytes
- Modificado: `2026-01-19 17:52:22`

```python
# app/reportes/utils.py

from __future__ import annotations



import re

from datetime import datetime, date

from decimal import Decimal





def to_float(v) -> float:

    """Convierte Decimal/None/str a float de forma segura."""

    if v is None:

        return 0.0

    try:

        return float(v)

    except Exception:

        return 0.0





def parse_date(date_str: str | None) -> date | None:

    """Convierte string 'YYYY-MM-DD' a date. Si falla => None."""

    if not date_str:

        return None

    try:

        return datetime.strptime(date_str, "%Y-%m-%d").date()

    except Exception:

        return None





def safe_filename(name: str, fallback: str = "reporte") -> str:

    """

    Limpia un string para usarlo como nombre de archivo:

    - espacios por _

    - elimina caracteres raros

    """

    if not name:

        return fallback

    name = name.strip().replace(" ", "_")

    name = re.sub(r"[^a-zA-Z0-9_\-\.]", "", name)

    return name or fallback





def money(v) -> str:

    """Formatea a dinero $X,XXX.XX"""

    return f"${to_float(v):,.2f}"





def percent(part, total) -> float:

    """Retorna % en float (0-100)."""

    t = to_float(total)

    if t <= 0:

        return 0.0

    return (to_float(part) / t) * 100.0





def dec0() -> Decimal:

    return Decimal("0")
```

### `app/api/reportes_backup_2026_01_19.py`

- Tamaño: `51321` bytes
- Modificado: `2026-01-17 18:50:26`

```python
"""
app/reportes/routes.py

Este módulo contiene los endpoints de reportes:
- Dashboard (hoy/ayer/mes + inventario + clientes)
- Reporte por día (agrupado por fecha con filtro)
- Detalle de un día
- Reporte mensual (por año)
- Reporte anual (por rango de años)
- Exportación PDF de todos los tipos
"""

from datetime import date, timedelta, datetime
from decimal import Decimal
from io import BytesIO

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import func, extract

from reportlab.lib.pagesizes import letter, landscape
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle,
    Paragraph, Spacer, PageBreak
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER

from app.middleware.roles import role_required
from app.extensions import db
from app.models.venta import Venta, DetalleVenta
from app.models.producto import Producto
from app.models.cliente import Cliente
from .base import handle_db_errors

# ✅ Blueprint del módulo
bp = Blueprint("reportes", __name__)


# -------------------------------------------------------------------
# Helpers (funciones pequeñas de apoyo)
# -------------------------------------------------------------------

def _to_float(v):
    """
    Convierte Decimal/None/str a float de forma segura.
    - Si v es None => 0.0
    - Si falla la conversión => 0.0
    """
    if v is None:
        return 0.0
    try:
        return float(v)
    except Exception:
        return 0.0


def _parse_date(date_str):
    """
    Convierte string 'YYYY-MM-DD' a objeto date.
    Si el formato es incorrecto => retorna None.
    """
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except Exception:
        return None


# -------------------------------------------------------------------
# ENDPOINT: Dashboard (hoy/ayer/mes + inventario + clientes)
# -------------------------------------------------------------------

@bp.get("/dashboard")
@jwt_required()
@role_required("admin", "supervisor")
@handle_db_errors
def dashboard():
    """
    Retorna un resumen general:
    - Ventas hoy / ayer / mes actual
    - Inventario: bajo stock y sin stock
    - Clientes: total y con crédito
    """
    hoy = date.today()
    ayer = hoy - timedelta(days=1)
    inicio_mes = hoy.replace(day=1)

    # -------------------------------
    # Ventas HOY
    # -------------------------------
    ventas_hoy = db.session.query(
        func.count(Venta.id),
        func.coalesce(func.sum(Venta.total), Decimal("0"))
    ).filter(
        Venta.fecha_venta == hoy,
        Venta.estado == "completada"
    ).first()

    cant_hoy = int(ventas_hoy[0] or 0)
    total_hoy = _to_float(ventas_hoy[1])

    # -------------------------------
    # Ventas AYER
    # -------------------------------
    ventas_ayer = db.session.query(
        func.count(Venta.id),
        func.coalesce(func.sum(Venta.total), Decimal("0"))
    ).filter(
        Venta.fecha_venta == ayer,
        Venta.estado == "completada"
    ).first()

    cant_ayer = int(ventas_ayer[0] or 0)
    total_ayer = _to_float(ventas_ayer[1])

    # -------------------------------
    # Ventas del MES ACTUAL
    # -------------------------------
    ventas_mes = db.session.query(
        func.count(Venta.id),
        func.coalesce(func.sum(Venta.total), Decimal("0"))
    ).filter(
        Venta.fecha_venta >= inicio_mes,
        Venta.estado == "completada"
    ).first()

    cant_mes = int(ventas_mes[0] or 0)
    total_mes = _to_float(ventas_mes[1])

    # -------------------------------
    # Inventario (alertas)
    # -------------------------------
    bajo_stock = Producto.query.filter(
        Producto.activo == True,
        Producto.controla_stock == True,
        Producto.stock_actual > 0,
        Producto.stock_actual <= Producto.stock_minimo
    ).count()

    sin_stock = Producto.query.filter(
        Producto.activo == True,
        Producto.controla_stock == True,
        Producto.stock_actual == 0
    ).count()

    # -------------------------------
    # Clientes
    # -------------------------------
    clientes_total = Cliente.query.filter_by(activo=True).count()

    clientes_con_credito = Cliente.query.filter(
        Cliente.activo == True,
        Cliente.saldo_pendiente > 0
    ).count()

    return jsonify({
        "fecha": hoy.isoformat(),
        "ventas": {
            "hoy": {"cantidad": cant_hoy, "total": total_hoy},
            "ayer": {"cantidad": cant_ayer, "total": total_ayer},
            "mes": {"cantidad": cant_mes, "total": total_mes},
        },
        "inventario": {
            "bajo_stock": bajo_stock,
            "sin_stock": sin_stock
        },
        "clientes": {
            "total": clientes_total,
            "con_credito": clientes_con_credito
        }
    }), 200


# -------------------------------------------------------------------
# ENDPOINT: Reporte por día (agrupa ventas por fecha)
# -------------------------------------------------------------------

@bp.get("/por-dia")
@jwt_required()
@role_required("admin", "supervisor")
@handle_db_errors
def reporte_por_dia():
    """
    Retorna ventas agrupadas por día.
    Puede filtrar de 2 formas:
    1) desde=YYYY-MM-DD & hasta=YYYY-MM-DD
    2) limit=N  (últimos N días)

    Devuelve:
    - filtro: desde/hasta/dias
    - resumen: total_ventas, total_monto, promedio_diario, dias_con_ventas
    - dias: arreglo con cada día
    """
    desde_str = request.args.get("desde")
    hasta_str = request.args.get("hasta")
    limit_str = request.args.get("limit", "30")

    hoy = date.today()

    # -------------------------------
    # Determinar rango
    # -------------------------------
    if desde_str and hasta_str:
        desde = _parse_date(desde_str)
        hasta = _parse_date(hasta_str)

        if not desde or not hasta:
            return jsonify({"error": "Formato de fecha inválido. Use YYYY-MM-DD"}), 400
        if desde > hasta:
            return jsonify({"error": "Fecha 'desde' no puede ser mayor que 'hasta'"}), 400

    else:
        # Por defecto: últimos N días
        try:
            limit = int(limit_str)
            hasta = hoy
            desde = hoy - timedelta(days=limit - 1)
        except ValueError:
            return jsonify({"error": "Parámetro 'limit' debe ser número entero"}), 400

    # -------------------------------
    # Consulta agrupada por día
    # -------------------------------
    resultados = db.session.query(
        Venta.fecha_venta,
        func.count(Venta.id).label("cantidad_ventas"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total_ventas"),
        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),
        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),
        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento")
    ).filter(
        Venta.fecha_venta.between(desde, hasta),
        Venta.estado == "completada"
    ).group_by(
        Venta.fecha_venta
    ).order_by(
        Venta.fecha_venta.desc()
    ).all()

    # -------------------------------
    # Formatear resultados
    # -------------------------------
    dias = []
    for res in resultados:
        total_res = _to_float(res.total_ventas)
        cant_res = int(res.cantidad_ventas or 0)

        dias.append({
            "fecha": res.fecha_venta.isoformat(),
            "ventas": {
                "cantidad": cant_res,
                "total": total_res,
                "subtotal": _to_float(res.subtotal),
                "impuestos": _to_float(res.impuestos),
                "descuento": _to_float(res.descuento),
                "promedio": (total_res / cant_res) if cant_res > 0 else 0
            }
        })

    # -------------------------------
    # Resumen global
    # -------------------------------
    total_ventas = sum(d["ventas"]["cantidad"] for d in dias)
    total_monto = sum(d["ventas"]["total"] for d in dias)

    return jsonify({
        "filtro": {
            "desde": desde.isoformat(),
            "hasta": hasta.isoformat(),
            "dias": (hasta - desde).days + 1
        },
        "resumen": {
            "total_ventas": total_ventas,
            "total_monto": total_monto,
            "promedio_diario": total_monto / len(dias) if dias else 0,
            "dias_con_ventas": len(dias)
        },
        "dias": dias
    }), 200


# -------------------------------------------------------------------
# ENDPOINT: Reporte mensual (agrupa ventas por mes)
# -------------------------------------------------------------------

@bp.get("/por-mes")
@jwt_required()
@role_required("admin", "supervisor")
@handle_db_errors
def reporte_por_mes():
    """
    Retorna ventas agrupadas por mes para un año específico.
    Parámetro: anio=YYYY
    """
    anio_str = request.args.get("anio")

    if not anio_str:
        return jsonify({"error": "Parámetro 'anio' requerido (YYYY)"}), 400

    try:
        anio = int(anio_str)
        if anio < 2000 or anio > 2100:
            return jsonify({"error": "Año fuera de rango (2000-2100)"}), 400
    except ValueError:
        return jsonify({"error": "Año debe ser numérico"}), 400

    # Consulta agrupada por mes
    resultados = db.session.query(
        extract('month', Venta.fecha_venta).label('mes'),
        func.count(Venta.id).label("cantidad_ventas"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total_ventas"),
        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),
        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),
        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento")
    ).filter(
        extract('year', Venta.fecha_venta) == anio,
        Venta.estado == "completada"
    ).group_by(
        extract('month', Venta.fecha_venta)
    ).order_by(
        extract('month', Venta.fecha_venta)
    ).all()

    # Crear array de 12 meses (incluso meses sin ventas)
    meses_completos = []
    for mes_num in range(1, 13):
        mes_data = next((r for r in resultados if int(r.mes) == mes_num), None)

        if mes_data:
            meses_completos.append({
                "mes": int(mes_data.mes),
                "cantidad": int(mes_data.cantidad_ventas or 0),
                "total": _to_float(mes_data.total_ventas),
                "subtotal": _to_float(mes_data.subtotal),
                "impuestos": _to_float(mes_data.impuestos),
                "descuento": _to_float(mes_data.descuento)
            })
        else:
            meses_completos.append({
                "mes": mes_num,
                "cantidad": 0,
                "total": 0.0,
                "subtotal": 0.0,
                "impuestos": 0.0,
                "descuento": 0.0
            })

    # Calcular resumen
    meses_con_ventas = [m for m in meses_completos if m["cantidad"] > 0]
    total_ventas = sum(m["cantidad"] for m in meses_completos)
    total_monto = sum(m["total"] for m in meses_completos)

    return jsonify({
        "anio": anio,
        "resumen": {
            "total_ventas": total_ventas,
            "total_monto": total_monto,
            "promedio_mensual": total_monto / len(meses_con_ventas) if meses_con_ventas else 0
        },
        "meses": meses_completos
    }), 200


# -------------------------------------------------------------------
# ENDPOINT: Reporte anual (agrupa ventas por año)
# -------------------------------------------------------------------

@bp.get("/por-anio")
@jwt_required()
@role_required("admin", "supervisor")
@handle_db_errors
def reporte_por_anio():
    """
    Retorna ventas agrupadas por año.
    Puede filtrar de 2 formas:
    1) desde=YYYY & hasta=YYYY
    2) limit=N  (últimos N años)
    """
    desde_str = request.args.get("desde")
    hasta_str = request.args.get("hasta")
    limit_str = request.args.get("limit", "5")

    # Determinar rango de años
    if desde_str and hasta_str:
        try:
            desde = int(desde_str)
            hasta = int(hasta_str)
            if desde > hasta:
                return jsonify({"error": "Año 'desde' no puede ser mayor que 'hasta'"}), 400
        except ValueError:
            return jsonify({"error": "Años deben ser numéricos"}), 400
    else:
        # Por defecto: últimos N años
        try:
            limit = int(limit_str)
            hasta = date.today().year
            desde = hasta - limit + 1
        except ValueError:
            return jsonify({"error": "Parámetro 'limit' debe ser número entero"}), 400

    # Consulta agrupada por año
    resultados = db.session.query(
        extract('year', Venta.fecha_venta).label('anio'),
        func.count(Venta.id).label("cantidad_ventas"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total_ventas")
    ).filter(
        extract('year', Venta.fecha_venta).between(desde, hasta),
        Venta.estado == "completada"
    ).group_by(
        extract('year', Venta.fecha_venta)
    ).order_by(
        extract('year', Venta.fecha_venta).desc()
    ).all()

    # Formatear resultados
    anios = []
    for res in resultados:
        anios.append({
            "anio": int(res.anio),
            "cantidad": int(res.cantidad_ventas or 0),
            "total": _to_float(res.total_ventas)
        })

    # Ordenar por año descendente
    anios.sort(key=lambda x: x["anio"], reverse=True)

    return jsonify({
        "resumen": {
            "total_ventas": sum(a["cantidad"] for a in anios),
            "total_monto": sum(a["total"] for a in anios),
            "anios": len(anios)
        },
        "anios": anios
    }), 200


# -------------------------------------------------------------------
# ENDPOINT: Detalle completo de un día
# -------------------------------------------------------------------

@bp.get("/detalle-dia/<string:fecha>")
@jwt_required()
@role_required("admin", "supervisor")
@handle_db_errors
def detalle_dia(fecha):
    """
    Retorna detalle de todas las ventas de una fecha:
    - resumen del día
    - métodos de pago
    - productos más vendidos
    - lista de ventas con items
    """
    fecha_obj = _parse_date(fecha)
    if not fecha_obj:
        return jsonify({"error": "Formato de fecha inválido. Use YYYY-MM-DD"}), 400

    # Ventas del día
    ventas = Venta.query.filter(
        Venta.fecha_venta == fecha_obj,
        Venta.estado == "completada"
    ).order_by(Venta.created_at.desc()).all()

    # Totales del día
    totales = db.session.query(
        func.count(Venta.id).label("cantidad"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total"),
        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),
        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),
        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento"),
        func.coalesce(func.sum(Venta.monto_pagado), Decimal("0")).label("pagado"),
        func.coalesce(func.sum(Venta.cambio), Decimal("0")).label("cambio")
    ).filter(
        Venta.fecha_venta == fecha_obj,
        Venta.estado == "completada"
    ).first()

    # Métodos de pago
    metodos_query = db.session.query(
        Venta.tipo_pago,
        func.count(Venta.id).label("cantidad"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total")
    ).filter(
        Venta.fecha_venta == fecha_obj,
        Venta.estado == "completada"
    ).group_by(Venta.tipo_pago).all()

    metodos_pago = [
        {
            "metodo": m.tipo_pago,
            "cantidad": int(m.cantidad or 0),
            "total": _to_float(m.total)
        }
        for m in metodos_query
    ]

    # Productos más vendidos
    productos_query = db.session.query(
        DetalleVenta.producto_id,
        func.sum(DetalleVenta.cantidad).label("cantidad_vendida"),
        func.sum(DetalleVenta.subtotal).label("total_vendido")
    ).join(Venta).filter(
        Venta.fecha_venta == fecha_obj,
        Venta.estado == "completada"
    ).group_by(
        DetalleVenta.producto_id
    ).order_by(
        func.sum(DetalleVenta.cantidad).desc()
    ).limit(10).all()

    productos_mas_vendidos = []
    for p in productos_query:
        producto = Producto.query.get(p.producto_id)
        if producto:
            productos_mas_vendidos.append({
                "producto_id": p.producto_id,
                "producto_nombre": producto.nombre,
                "producto_codigo": producto.codigo,
                "cantidad_vendida": int(p.cantidad_vendida or 0),
                "total_vendido": _to_float(p.total_vendido)
            })

    # Ventas detalladas (con items)
    ventas_detalle = []
    for v in ventas:
        ventas_detalle.append({
            "id": v.id,
            "numero": f"V-{v.id:06d}",
            "cliente": v.cliente.nombre_completo if v.cliente else "Consumidor Final",
            "usuario": v.usuario.nombre_completo if v.usuario else None,
            "total": _to_float(v.total),
            "subtotal": _to_float(v.subtotal),
            "impuestos": _to_float(v.impuestos),
            "descuento": _to_float(v.descuento),
            "tipo_pago": v.tipo_pago,
            "estado": v.estado,
            "hora": v.created_at.strftime("%H:%M:%S") if v.created_at else None,
            "items": [
                {
                    "producto": d.producto.nombre if d.producto else None,
                    "cantidad": int(d.cantidad or 0),
                    "precio_unitario": _to_float(d.precio_unitario),
                    "subtotal": _to_float(d.subtotal)
                }
                for d in v.detalles
            ]
        })

    return jsonify({
        "fecha": fecha_obj.isoformat(),
        "resumen": {
            "cantidad_ventas": int(totales.cantidad or 0),
            "total_ventas": _to_float(totales.total),
            "subtotal": _to_float(totales.subtotal),
            "impuestos": _to_float(totales.impuestos),
            "descuento": _to_float(totales.descuento),
            "monto_pagado": _to_float(totales.pagado),
            "cambio": _to_float(totales.cambio)
        },
        "metodos_pago": metodos_pago,
        "productos_mas_vendidos": productos_mas_vendidos,
        "ventas": ventas_detalle
    }), 200


# -------------------------------------------------------------------
# ENDPOINT: Exportar PDF
# -------------------------------------------------------------------

@bp.get("/exportar-pdf")
@jwt_required()
@role_required("admin", "supervisor")
@handle_db_errors
def exportar_pdf():
    """
    Exporta PDF con opciones de filtro.

    Parámetros:
    - tipo: diario | detalle | resumen | mensual | anual
    - fecha: YYYY-MM-DD (si tipo=detalle)
    - desde/hasta: YYYY-MM-DD (si tipo=diario)
    - anio: YYYY (si tipo=mensual)
    - desde_anio/hasta_anio: YYYY (si tipo=anual)
    - titulo: string opcional
    - inline=1: abre en navegador para imprimir (Ctrl+P)
      - inline=0 o no enviado: descarga como archivo
    """
    tipo = request.args.get("tipo", "diario")  # diario, detalle, resumen, mensual, anual
    fecha = request.args.get("fecha")
    desde = request.args.get("desde")
    hasta = request.args.get("hasta")
    anio = request.args.get("anio")
    desde_anio = request.args.get("desde_anio")
    hasta_anio = request.args.get("hasta_anio")
    limit = request.args.get("limit")
    titulo = request.args.get("titulo", "Reporte de Ventas")

    # ✅ Buffer en memoria
    buffer = BytesIO()

    # -------------------------------
    # Elegir generador PDF según tipo
    # -------------------------------
    if tipo == "detalle" and fecha:
        generar_pdf_detalle_dia(buffer, fecha, titulo)

    elif tipo == "diario" and desde and hasta:
        generar_pdf_por_dia(buffer, desde, hasta, titulo)

    elif tipo == "mensual" and anio:
        generar_pdf_mensual(buffer, anio, titulo)

    elif tipo == "anual":
        generar_pdf_anual(buffer, desde_anio, hasta_anio, limit, titulo)

    else:
        # default: resumen (dashboard)
        generar_pdf_resumen(buffer, titulo)

    buffer.seek(0)

    # ✅ inline=1 => abre en navegador para imprimir
    inline = request.args.get("inline", "0") == "1"
    disposition = "inline" if inline else "attachment"

    filename = f"{titulo.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"

    return buffer.getvalue(), 200, {
        "Content-Type": "application/pdf",
        "Content-Disposition": f'{disposition}; filename="{filename}"'
    }


# -------------------------------------------------------------------
# PDF: Resumen (dashboard)
# -------------------------------------------------------------------

def generar_pdf_resumen(buffer, titulo):
    """
    Genera un PDF en formato horizontal con resumen:
    - Ventas Hoy/Ayer/Mes
    - Inventario alertas
    - Clientes con crédito
    """
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(letter),
        rightMargin=0.5 * inch,
        leftMargin=0.5 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch
    )

    hoy = date.today()
    ayer = hoy - timedelta(days=1)
    inicio_mes = hoy.replace(day=1)

    ventas_hoy = db.session.query(
        func.count(Venta.id),
        func.coalesce(func.sum(Venta.total), Decimal("0"))
    ).filter(Venta.fecha_venta == hoy, Venta.estado == "completada").first()

    ventas_ayer = db.session.query(
        func.count(Venta.id),
        func.coalesce(func.sum(Venta.total), Decimal("0"))
    ).filter(Venta.fecha_venta == ayer, Venta.estado == "completada").first()

    ventas_mes = db.session.query(
        func.count(Venta.id),
        func.coalesce(func.sum(Venta.total), Decimal("0"))
    ).filter(Venta.fecha_venta >= inicio_mes, Venta.estado == "completada").first()

    bajo_stock = Producto.query.filter(
        Producto.activo == True,
        Producto.controla_stock == True,
        Producto.stock_actual > 0,
        Producto.stock_actual <= Producto.stock_minimo
    ).count()

    sin_stock = Producto.query.filter(
        Producto.activo == True,
        Producto.controla_stock == True,
        Producto.stock_actual == 0
    ).count()

    clientes_total = Cliente.query.filter_by(activo=True).count()
    clientes_con_credito = Cliente.query.filter(
        Cliente.activo == True,
        Cliente.saldo_pendiente > 0
    ).count()

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Title"],
        fontSize=16,
        spaceAfter=12,
        alignment=TA_CENTER
    )

    heading_style = ParagraphStyle(
        "CustomHeading",
        parent=styles["Heading2"],
        fontSize=12,
        spaceAfter=6
    )

    elements = []

    # Título del PDF
    elements.append(Paragraph(titulo, title_style))
    elements.append(Paragraph(
        f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
        styles["Normal"]
    ))
    elements.append(Spacer(1, 16))

    # -------------------------------
    # Tabla: Ventas
    # -------------------------------
    elements.append(Paragraph("VENTAS", heading_style))

    ventas_data = [
        ["Período", "Cantidad Ventas", "Total Ventas", "Promedio por Venta"],
        [
            "Hoy",
            ventas_hoy[0] or 0,
            f"${_to_float(ventas_hoy[1]):,.2f}",
            f"${_to_float(ventas_hoy[1]) / (ventas_hoy[0] or 1):,.2f}" if ventas_hoy[0] else "$0.00"
        ],
        [
            "Ayer",
            ventas_ayer[0] or 0,
            f"${_to_float(ventas_ayer[1]):,.2f}",
            f"${_to_float(ventas_ayer[1]) / (ventas_ayer[0] or 1):,.2f}" if ventas_ayer[0] else "$0.00"
        ],
        [
            "Mes Actual",
            ventas_mes[0] or 0,
            f"${_to_float(ventas_mes[1]):,.2f}",
            f"${_to_float(ventas_mes[1]) / (ventas_mes[0] or 1):,.2f}" if ventas_mes[0] else "$0.00"
        ],
    ]

    ventas_table = Table(ventas_data, colWidths=[2*inch, 1.7*inch, 2*inch, 2*inch])
    ventas_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 10),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 10),
        ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
        ("GRID", (0, 0), (-1, -1), 1, colors.black),
    ]))

    elements.append(ventas_table)
    elements.append(Spacer(1, 16))

    # -------------------------------
    # Tabla: Inventario + Clientes
    # -------------------------------
    elements.append(Paragraph("INVENTARIO Y CLIENTES", heading_style))

    otros_data = [
        ["Ítem", "Cantidad"],
        ["Productos bajo stock", bajo_stock],
        ["Productos sin stock", sin_stock],
        ["Clientes activos", clientes_total],
        ["Clientes con crédito", clientes_con_credito],
    ]

    otros_table = Table(otros_data, colWidths=[3.5*inch, 2*inch])
    otros_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 1, colors.black),
    ]))

    elements.append(otros_table)
    elements.append(Spacer(1, 16))

    elements.append(Paragraph("Sistema de Ventas e Inventario", styles["Normal"]))
    elements.append(Paragraph("Reporte generado automáticamente", styles["Italic"]))

    doc.build(elements)
    return buffer


# -------------------------------------------------------------------
# PDF: Diario (desde/hasta)
# -------------------------------------------------------------------

def generar_pdf_por_dia(buffer, desde, hasta, titulo):
    """
    Genera PDF horizontal con detalle agrupado por día (tabla principal).
    """
    desde_date = _parse_date(desde)
    hasta_date = _parse_date(hasta)

    if not desde_date or not hasta_date:
        raise ValueError("Fechas inválidas")

    resultados = db.session.query(
        Venta.fecha_venta,
        func.count(Venta.id).label("cantidad_ventas"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total_ventas"),
        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),
        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),
        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento")
    ).filter(
        Venta.fecha_venta.between(desde_date, hasta_date),
        Venta.estado == "completada"
    ).group_by(
        Venta.fecha_venta
    ).order_by(
        Venta.fecha_venta.desc()
    ).all()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(letter),
        rightMargin=0.5 * inch,
        leftMargin=0.5 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Title"],
        fontSize=16,
        spaceAfter=6,
        alignment=TA_CENTER
    )

    elements = []

    elements.append(Paragraph(titulo, title_style))
    elements.append(Paragraph(
        f"Período: {desde_date.strftime('%d/%m/%Y')} - {hasta_date.strftime('%d/%m/%Y')}",
        styles["Heading3"]
    ))
    elements.append(Paragraph(
        f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
        styles["Normal"]
    ))
    elements.append(Spacer(1, 16))

    # Resumen del período
    total_ventas = sum(int(r.cantidad_ventas or 0) for r in resultados)
    total_monto = sum(_to_float(r.total_ventas) for r in resultados)

    resumen_data = [
        ["Total Días", "Total Ventas", "Monto Total", "Promedio Diario"],
        [len(resultados), total_ventas, f"${total_monto:,.2f}",
         f"${(total_monto / len(resultados)):,.2f}" if resultados else "$0.00"]
    ]

    resumen_table = Table(resumen_data, colWidths=[2*inch, 2*inch, 2.5*inch, 2.5*inch])
    resumen_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 11),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 10),
        ("BACKGROUND", (0, 1), (-1, 1), colors.lightblue),
        ("GRID", (0, 0), (-1, -1), 1, colors.black),
    ]))

    elements.append(resumen_table)
    elements.append(Spacer(1, 16))

    # Tabla principal por día
    if resultados:
        elements.append(Paragraph("DETALLE POR DÍA", styles["Heading2"]))

        headers = ["Fecha", "Ventas", "Total", "Subtotal", "Impuestos", "Descuento", "Prom/Venta"]
        table_data = [headers]

        for res in resultados:
            cant = int(res.cantidad_ventas or 0)
            total = _to_float(res.total_ventas)
            promedio = (total / cant) if cant > 0 else 0

            table_data.append([
                res.fecha_venta.strftime("%d/%m/%Y"),
                cant,
                f"${total:,.2f}",
                f"${_to_float(res.subtotal):,.2f}",
                f"${_to_float(res.impuestos):,.2f}",
                f"${_to_float(res.descuento):,.2f}",
                f"${promedio:,.2f}"
            ])

        col_widths = [1.2*inch, 0.8*inch, 1.2*inch, 1.2*inch, 1*inch, 1*inch, 1.2*inch]

        main_table = Table(table_data, colWidths=col_widths, repeatRows=1)
        main_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
            ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ]))

        elements.append(main_table)
    else:
        elements.append(Paragraph("No hay ventas en el período seleccionado", styles["Heading3"]))

    elements.append(Spacer(1, 16))
    elements.append(Paragraph("Fin del reporte", styles["Italic"]))

    doc.build(elements)
    return buffer


# -------------------------------------------------------------------
# PDF: Detalle de un día específico
# -------------------------------------------------------------------

def generar_pdf_detalle_dia(buffer, fecha_str, titulo):
    """
    Genera un PDF vertical con:
    - Resumen del día
    - Métodos de pago
    - Listado de ventas con items
    """
    fecha = _parse_date(fecha_str)
    if not fecha:
        raise ValueError("Fecha inválida")

    ventas = Venta.query.filter(
        Venta.fecha_venta == fecha,
        Venta.estado == "completada"
    ).order_by(Venta.created_at.desc()).all()

    totales = db.session.query(
        func.count(Venta.id).label("cantidad"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total"),
        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),
        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),
        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento")
    ).filter(
        Venta.fecha_venta == fecha,
        Venta.estado == "completada"
    ).first()

    metodos_query = db.session.query(
        Venta.tipo_pago,
        func.count(Venta.id).label("cantidad"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total")
    ).filter(
        Venta.fecha_venta == fecha,
        Venta.estado == "completada"
    ).group_by(Venta.tipo_pago).all()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.5 * inch,
        leftMargin=0.5 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch
    )

    styles = getSampleStyleSheet()
    elements = []

    # Encabezado
    elements.append(Paragraph(titulo, styles["Title"]))
    elements.append(Paragraph(
        f"Fecha: {fecha.strftime('%Y-%m-%d')}",
        styles["Heading3"]
    ))
    elements.append(Paragraph(
        f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
        styles["Normal"]
    ))
    elements.append(Spacer(1, 16))

    # Resumen del día
    resumen_data = [
        ["Total Ventas", "Monto Total", "Subtotal", "Impuestos", "Descuento"],
        [
            int(totales.cantidad or 0),
            f"${_to_float(totales.total):,.2f}",
            f"${_to_float(totales.subtotal):,.2f}",
            f"${_to_float(totales.impuestos):,.2f}",
            f"${_to_float(totales.descuento):,.2f}",
        ]
    ]

    resumen_table = Table(resumen_data, colWidths=[1.2*inch, 1.5*inch, 1.5*inch, 1.2*inch, 1.2*inch])
    resumen_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.darkgreen),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("BACKGROUND", (0, 1), (-1, 1), colors.lightgreen),
        ("GRID", (0, 0), (-1, -1), 1, colors.black),
    ]))

    elements.append(resumen_table)
    elements.append(Spacer(1, 12))

    # Métodos de pago
    if metodos_query:
        elements.append(Paragraph("MÉTODOS DE PAGO", styles["Heading2"]))

        metodos_data = [["Método", "Cantidad", "Total", "%"]]
        total_dia = _to_float(totales.total)

        for m in metodos_query:
            m_total = _to_float(m.total)
            porcentaje = (m_total / total_dia * 100) if total_dia > 0 else 0

            metodos_data.append([
                (m.tipo_pago or "").upper(),
                int(m.cantidad or 0),
                f"${m_total:,.2f}",
                f"{porcentaje:.1f}%"
            ])

        metodos_table = Table(metodos_data, colWidths=[1.5*inch, 1*inch, 1.5*inch, 1*inch])
        metodos_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ]))

        elements.append(metodos_table)
        elements.append(Spacer(1, 12))

    # Listado de ventas + items
    if ventas:
        elements.append(Paragraph(f"VENTAS DEL DÍA ({len(ventas)})", styles["Heading2"]))
        elements.append(Spacer(1, 6))

        for i, venta in enumerate(ventas, 1):
            venta_header = f"Venta #{venta.id} - {venta.created_at.strftime('%H:%M:%S') if venta.created_at else ''}"
            elements.append(Paragraph(venta_header, styles["Heading3"]))

            info_data = [
                ["Cliente", venta.cliente.nombre_completo if venta.cliente else "Consumidor Final"],
                ["Usuario", venta.usuario.nombre_completo if venta.usuario else ""],
                ["Total", f"${_to_float(venta.total):,.2f}"],
                ["Método", (venta.tipo_pago or "").upper()],
            ]

            info_table = Table(info_data, colWidths=[1.5*inch, 4*inch])
            info_table.setStyle(TableStyle([
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("ALIGN", (0, 0), (0, -1), "LEFT"),
                ("ALIGN", (1, 0), (1, -1), "LEFT"),
                ("BACKGROUND", (0, 0), (-1, -1), colors.whitesmoke),
            ]))

            elements.append(info_table)
            elements.append(Spacer(1, 6))

            # Items
            if venta.detalles:
                items_data = [["Producto", "Cant", "Precio", "Subtotal"]]

                for detalle in venta.detalles:
                    items_data.append([
                        detalle.producto.nombre if detalle.producto else "N/A",
                        int(detalle.cantidad or 0),
                        f"${_to_float(detalle.precio_unitario):,.2f}",
                        f"${_to_float(detalle.subtotal):,.2f}",
                    ])

                items_data.append(["TOTAL", "", "", f"${_to_float(venta.total):,.2f}"])

                items_table = Table(items_data, colWidths=[3*inch, 0.6*inch, 1*inch, 1.2*inch])
                items_table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                    ("GRID", (0, 0), (-1, -2), 0.5, colors.grey),
                    ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),
                    ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                    ("BACKGROUND", (0, -1), (-1, -1), colors.lightblue),
                ]))

                elements.append(items_table)

            elements.append(Spacer(1, 10))

            # ✅ PageBreak real (mejor que Spacer) cada 3 ventas
            if i % 3 == 0 and i < len(ventas):
                elements.append(PageBreak())

    else:
        elements.append(Paragraph("No hay ventas registradas para este día", styles["Heading3"]))

    elements.append(Spacer(1, 16))
    elements.append(Paragraph("Fin del reporte", styles["Italic"]))

    doc.build(elements)
    return buffer


# -------------------------------------------------------------------
# PDF: Mensual (por año)
# -------------------------------------------------------------------

def generar_pdf_mensual(buffer, anio_str, titulo):
    """
    Genera PDF horizontal con ventas mensuales de un año.
    """
    try:
        anio = int(anio_str)
    except ValueError:
        raise ValueError("Año inválido")

    # Obtener datos mensuales
    resultados = db.session.query(
        extract('month', Venta.fecha_venta).label('mes'),
        func.count(Venta.id).label("cantidad_ventas"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total_ventas"),
        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),
        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),
        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento")
    ).filter(
        extract('year', Venta.fecha_venta) == anio,
        Venta.estado == "completada"
    ).group_by(
        extract('month', Venta.fecha_venta)
    ).order_by(
        extract('month', Venta.fecha_venta)
    ).all()

    # Crear array de 12 meses
    meses_nombres = ["Ene", "Feb", "Mar", "Abr", "May", "Jun",
                     "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]

    meses_data = []
    for mes_num in range(1, 13):
        mes_result = next((r for r in resultados if int(r.mes) == mes_num), None)
        if mes_result:
            meses_data.append({
                "mes": mes_num,
                "nombre": meses_nombres[mes_num-1],
                "cantidad": int(mes_result.cantidad_ventas or 0),
                "total": _to_float(mes_result.total_ventas),
                "subtotal": _to_float(mes_result.subtotal),
                "impuestos": _to_float(mes_result.impuestos),
                "descuento": _to_float(mes_result.descuento)
            })
        else:
            meses_data.append({
                "mes": mes_num,
                "nombre": meses_nombres[mes_num-1],
                "cantidad": 0,
                "total": 0.0,
                "subtotal": 0.0,
                "impuestos": 0.0,
                "descuento": 0.0
            })

    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(letter),
        rightMargin=0.5 * inch,
        leftMargin=0.5 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Title"],
        fontSize=16,
        spaceAfter=6,
        alignment=TA_CENTER
    )

    elements = []

    elements.append(Paragraph(titulo, title_style))
    elements.append(Paragraph(
        f"Año: {anio}",
        styles["Heading3"]
    ))
    elements.append(Paragraph(
        f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
        styles["Normal"]
    ))
    elements.append(Spacer(1, 16))

    # Resumen del año
    total_ventas = sum(m["cantidad"] for m in meses_data)
    total_monto = sum(m["total"] for m in meses_data)
    meses_con_ventas = [m for m in meses_data if m["cantidad"] > 0]

    resumen_data = [
        ["Año", "Meses con Ventas", "Total Ventas", "Monto Total", "Promedio Mensual"],
        [
            anio,
            len(meses_con_ventas),
            total_ventas,
            f"${total_monto:,.2f}",
            f"${(total_monto / len(meses_con_ventas)):,.2f}" if meses_con_ventas else "$0.00"
        ]
    ]

    resumen_table = Table(resumen_data, colWidths=[1.5*inch, 1.5*inch, 1.5*inch, 2*inch, 2*inch])
    resumen_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("BACKGROUND", (0, 1), (-1, 1), colors.lightblue),
        ("GRID", (0, 0), (-1, -1), 1, colors.black),
    ]))

    elements.append(resumen_table)
    elements.append(Spacer(1, 16))

    # Tabla principal por mes
    elements.append(Paragraph("DETALLE POR MES", styles["Heading2"]))

    headers = ["Mes", "Ventas", "Total", "Subtotal", "Impuestos", "Descuento", "Prom/Venta"]
    table_data = [headers]

    for mes in meses_data:
        cant = mes["cantidad"]
        total = mes["total"]
        promedio = (total / cant) if cant > 0 else 0

        table_data.append([
            mes["nombre"],
            cant,
            f"${total:,.2f}",
            f"${mes['subtotal']:,.2f}",
            f"${mes['impuestos']:,.2f}",
            f"${mes['descuento']:,.2f}",
            f"${promedio:,.2f}"
        ])

    # Añadir totales
    table_data.append([
        "TOTAL AÑO",
        total_ventas,
        f"${total_monto:,.2f}",
        f"${sum(m['subtotal'] for m in meses_data):,.2f}",
        f"${sum(m['impuestos'] for m in meses_data):,.2f}",
        f"${sum(m['descuento'] for m in meses_data):,.2f}",
        f"${(total_monto / total_ventas):,.2f}" if total_ventas > 0 else "$0.00"
    ])

    col_widths = [1*inch, 0.8*inch, 1.2*inch, 1.2*inch, 1*inch, 1*inch, 1.2*inch]

    main_table = Table(table_data, colWidths=col_widths, repeatRows=1)
    main_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 9),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
        ("BACKGROUND", (0, 1), (-1, -2), colors.beige),
        ("GRID", (0, 0), (-1, -2), 0.5, colors.grey),
        ("BACKGROUND", (0, -1), (-1, -1), colors.lightgreen),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),
    ]))

    elements.append(main_table)
    elements.append(Spacer(1, 16))

    elements.append(Paragraph(f"Reporte anual {anio} - Sistema de Ventas", styles["Italic"]))

    doc.build(elements)
    return buffer


# -------------------------------------------------------------------
# PDF: Anual (por rango de años)
# -------------------------------------------------------------------

def generar_pdf_anual(buffer, desde_anio_str, hasta_anio_str, limit_str, titulo):
    """
    Genera PDF horizontal con ventas anuales.
    """
    # Determinar rango
    if desde_anio_str and hasta_anio_str:
        try:
            desde = int(desde_anio_str)
            hasta = int(hasta_anio_str)
            if desde > hasta:
                raise ValueError("Año 'desde' no puede ser mayor que 'hasta'")
        except ValueError as e:
            raise ValueError(f"Años inválidos: {e}")
    else:
        # Usar limit
        try:
            limit = int(limit_str or "5")
            hasta = date.today().year
            desde = hasta - limit + 1
        except ValueError:
            raise ValueError("Parámetro 'limit' inválido")

    # Obtener datos anuales
    resultados = db.session.query(
        extract('year', Venta.fecha_venta).label('anio'),
        func.count(Venta.id).label("cantidad_ventas"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total_ventas")
    ).filter(
        extract('year', Venta.fecha_venta).between(desde, hasta),
        Venta.estado == "completada"
    ).group_by(
        extract('year', Venta.fecha_venta)
    ).order_by(
        extract('year', Venta.fecha_venta).desc()
    ).all()

    # Formatear resultados
    anios_data = []
    for res in resultados:
        anios_data.append({
            "anio": int(res.anio),
            "cantidad": int(res.cantidad_ventas or 0),
            "total": _to_float(res.total_ventas)
        })

    # Ordenar descendente
    anios_data.sort(key=lambda x: x["anio"], reverse=True)

    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(letter),
        rightMargin=0.5 * inch,
        leftMargin=0.5 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Title"],
        fontSize=16,
        spaceAfter=6,
        alignment=TA_CENTER
    )

    elements = []

    elements.append(Paragraph(titulo, title_style))

    if desde_anio_str and hasta_anio_str:
        elements.append(Paragraph(
            f"Período: {desde} - {hasta}",
            styles["Heading3"]
        ))
    else:
        elements.append(Paragraph(
            f"Últimos {len(anios_data)} años",
            styles["Heading3"]
        ))

    elements.append(Paragraph(
        f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
        styles["Normal"]
    ))
    elements.append(Spacer(1, 16))

    # Resumen del período
    total_ventas = sum(a["cantidad"] for a in anios_data)
    total_monto = sum(a["total"] for a in anios_data)

    resumen_data = [
        ["Años", "Total Ventas", "Monto Total", "Promedio Anual", "Promedio por Venta"],
        [
            len(anios_data),
            total_ventas,
            f"${total_monto:,.2f}",
            f"${(total_monto / len(anios_data)):,.2f}" if anios_data else "$0.00",
            f"${(total_monto / total_ventas):,.2f}" if total_ventas > 0 else "$0.00"
        ]
    ]

    resumen_table = Table(resumen_data, colWidths=[1.2*inch, 1.5*inch, 2*inch, 1.8*inch, 1.8*inch])
    resumen_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.darkgreen),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("BACKGROUND", (0, 1), (-1, 1), colors.lightgreen),
        ("GRID", (0, 0), (-1, -1), 1, colors.black),
    ]))

    elements.append(resumen_table)
    elements.append(Spacer(1, 16))

    # Tabla principal por año
    if anios_data:
        elements.append(Paragraph("DETALLE POR AÑO", styles["Heading2"]))

        headers = ["Año", "Ventas", "Total", "Promedio por Venta", "Crecimiento %"]
        table_data = [headers]

        for i, anio_data in enumerate(anios_data):
            anio = anio_data["anio"]
            cant = anio_data["cantidad"]
            total = anio_data["total"]
            promedio = (total / cant) if cant > 0 else 0

            # Calcular crecimiento respecto al año anterior
            crecimiento = ""
            if i < len(anios_data) - 1:
                anio_anterior = anios_data[i + 1]["total"]
                if anio_anterior > 0:
                    crec = ((total - anio_anterior) / anio_anterior) * 100
                    color = "▲" if crec > 0 else "▼" if crec < 0 else "="
                    crecimiento = f"{color} {crec:+.1f}%"

            table_data.append([
                str(anio),
                cant,
                f"${total:,.2f}",
                f"${promedio:,.2f}",
                crecimiento
            ])

        col_widths = [1*inch, 1*inch, 1.5*inch, 1.5*inch, 1.5*inch]

        main_table = Table(table_data, colWidths=col_widths, repeatRows=1)
        main_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
            ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("TEXTCOLOR", (4, 1), (4, -1), lambda r, c, s:
             colors.green if "▲" in str(s) else colors.red if "▼" in str(s) else colors.black),
        ]))

        elements.append(main_table)
    else:
        elements.append(Paragraph("No hay ventas en el período seleccionado", styles["Heading3"]))

    elements.append(Spacer(1, 16))

    # Gráfico de tendencia (simple tabla)
    if len(anios_data) > 1:
        elements.append(Paragraph("TENDENCIA ANUAL", styles["Heading2"]))

        tendencia_data = [["Año", "Total Ventas", "Índice"]]

        # Normalizar para mostrar tendencia
        max_total = max(a["total"] for a in anios_data) if anios_data else 1

        for anio_data in anios_data:
            porcentaje = (anio_data["total"] / max_total) * 100
            barra = "█" * int(porcentaje / 5)  # Cada 5% un bloque

            tendencia_data.append([
                str(anio_data["anio"]),
                f"${anio_data['total']:,.2f}",
                f"{barra} {porcentaje:.1f}%"
            ])

        tendencia_table = Table(tendencia_data, colWidths=[1*inch, 2*inch, 3*inch])
        tendencia_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
        ]))

        elements.append(tendencia_table)

    elements.append(Spacer(1, 16))
    elements.append(Paragraph("Reporte histórico - Sistema de Ventas", styles["Italic"]))

    doc.build(elements)
    return buffer
```

### `app/api/usuarios.py`

- Tamaño: `2649` bytes
- Modificado: `2026-01-16 15:30:18`

```python
from flask import Blueprint, request, jsonify

from flask_jwt_extended import jwt_required, get_jwt_identity



from app.extensions import db

from app.models.usuario import Usuario

from app.middleware.roles import role_required

from .base import handle_db_errors



bp = Blueprint("usuarios", __name__)





@bp.get("")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def list_usuarios():

    """

    GET /api/usuarios?q=texto

    Devuelve lista de usuarios (activos e inactivos).

    """

    q = (request.args.get("q") or "").strip()



    query = Usuario.query

    if q:

        like = f"%{q}%"

        query = query.filter(

            (Usuario.username.ilike(like)) |

            (Usuario.email.ilike(like)) |

            (Usuario.nombre.ilike(like)) |

            (Usuario.apellido.ilike(like))

        )



    items = query.order_by(Usuario.id.desc()).limit(200).all()

    return jsonify([u.to_public() for u in items]), 200





@bp.get("/<int:uid>")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def get_usuario(uid: int):

    """

    GET /api/usuarios/<id>

    """

    u = Usuario.query.get_or_404(uid)

    return jsonify(u.to_public()), 200





@bp.patch("/<int:uid>")

@jwt_required()

@role_required("admin")  # solo admin edita

@handle_db_errors

def update_usuario(uid: int):

    """

    PATCH /api/usuarios/<id>

    Permite editar datos del usuario.

    """

    u = Usuario.query.get_or_404(uid)

    data = request.get_json(silent=True) or {}



    # Campos permitidos a editar

    permitidos = {

        "nombre",

        "apellido",

        "email",

        "rol",

        "puede_anular",

        "puede_eliminar",

        "limite_descuento",

    }



    for k, v in data.items():

        if k in permitidos:

            setattr(u, k, v)



    # Si querés permitir cambio de password por admin:

    if data.get("password"):

        u.set_password(data["password"])



    db.session.commit()

    return jsonify(u.to_public()), 200





@bp.patch("/<int:uid>/toggle")

@jwt_required()

@role_required("admin")  # solo admin activa/desactiva

@handle_db_errors

def toggle_usuario(uid: int):

    """

    PATCH /api/usuarios/<id>/toggle

    Activa/Desactiva usuario.

    """

    u = Usuario.query.get_or_404(uid)



    # Evitar que el admin se desactive a sí mismo

    current_id = int(get_jwt_identity())

    if u.id == current_id:

        return jsonify({"error": "No puedes desactivar tu propio usuario"}), 400



    u.activo = not bool(u.activo)

    db.session.commit()

    return jsonify(u.to_public()), 200
```

### `app/extensions.py`

- Tamaño: `216` bytes
- Modificado: `2025-12-28 21:59:54`

```python
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from flask_cors import CORS

db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()
cors = CORS()
```

### `app/middleware/__init__.py`

- Tamaño: `0` bytes
- Modificado: `2026-01-16 15:33:44`

```python

```

### `app/middleware/roles.py`

- Tamaño: `709` bytes
- Modificado: `2026-01-16 05:46:44`

```python
from functools import wraps
from flask import jsonify
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
from app.models.usuario import Usuario

def role_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user_id = int(get_jwt_identity())

            user = Usuario.query.get(user_id)
            if not user or not user.activo:
                return jsonify({"error": "Usuario no válido"}), 401
            if roles and user.rol not in roles:
                return jsonify({"error": "No autorizado"}), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator
```

### `app/models/__init__.py`

- Tamaño: `358` bytes
- Modificado: `2026-01-16 17:25:50`

```python
# app/models/__init__.py
from .base import BaseModel
from .usuario import Usuario
from .cliente import Cliente
from .proveedor import Proveedor
from .producto import Producto
from .venta import Venta, DetalleVenta, Pago

__all__ = [
    'BaseModel',
    'Usuario',
    'Cliente',
    'Proveedor',
    'Producto',
    'Venta',
    'DetalleVenta',
    'Pago'
]
```

### `app/models/base.py`

- Tamaño: `755` bytes
- Modificado: `2025-12-28 21:59:54`

```python
from sqlalchemy import func
from app.extensions import db

class BaseModel(db.Model):
    __abstract__ = True

    id = db.Column(db.Integer, primary_key=True)
    activo = db.Column(db.Boolean, nullable=False, default=True)

    created_at = db.Column(db.DateTime, nullable=False, server_default=func.now())
    updated_at = db.Column(db.DateTime, nullable=False, server_default=func.now(), onupdate=func.now())

    def soft_delete(self):
        self.activo = False

    def to_dict_base(self):
        return {
            "id": self.id,
            "activo": self.activo,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
```

### `app/models/cliente.py`

- Tamaño: `2143` bytes
- Modificado: `2025-12-28 21:59:54`

```python
from sqlalchemy import CheckConstraint
from app.extensions import db
from .base import BaseModel

class Cliente(BaseModel):
    __tablename__ = "clientes"

    tipo = db.Column(db.String(20), nullable=False, default="natural")  # natural, juridica
    nombre = db.Column(db.String(200), nullable=False)
    apellido = db.Column(db.String(200))
    razon_social = db.Column(db.String(300))

    cedula = db.Column(db.String(20), unique=True)
    ruc = db.Column(db.String(20), unique=True)

    email = db.Column(db.String(200))
    telefono = db.Column(db.String(50))

    direccion = db.Column(db.Text)
    ciudad = db.Column(db.String(100))

    limite_credito = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    saldo_pendiente = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    es_general = db.Column(db.Boolean, nullable=False, default=False)

    __table_args__ = (
        CheckConstraint("limite_credito >= saldo_pendiente", name="ck_credito_ok"),
    )

    @property
    def nombre_completo(self):
        if self.tipo == "juridica":
            return self.razon_social or self.nombre
        return f"{self.nombre} {self.apellido or ''}".strip()

    @classmethod
    def crear_consumidor_final(cls):
        return cls(
            tipo="natural",
            nombre="Consumidor Final",
            ruc="9999999999999",
            es_general=True,
        )

    def to_dict(self):
        return {
            **self.to_dict_base(),
            "tipo": self.tipo,
            "nombre": self.nombre,
            "apellido": self.apellido,
            "razon_social": self.razon_social,
            "nombre_completo": self.nombre_completo,
            "cedula": self.cedula,
            "ruc": self.ruc,
            "email": self.email,
            "telefono": self.telefono,
            "direccion": self.direccion,
            "ciudad": self.ciudad,
            "limite_credito": float(self.limite_credito),
            "saldo_pendiente": float(self.saldo_pendiente),
            "credito_disponible": float(self.limite_credito - self.saldo_pendiente),
            "es_general": self.es_general,
        }
```

### `app/models/producto.py`

- Tamaño: `6079` bytes
- Modificado: `2026-01-16 17:24:16`

```python
# app/models/producto.py
from sqlalchemy import CheckConstraint
from datetime import date
from app.extensions import db
from .base import BaseModel

class Producto(BaseModel):
    __tablename__ = "productos"

    codigo = db.Column(db.String(50), unique=True, nullable=False, index=True)
    codigo_barras = db.Column(db.String(100), unique=True, index=True)

    # Relación con proveedor
    proveedor_id = db.Column(db.Integer, db.ForeignKey('proveedores.id'))
    proveedor = db.relationship('Proveedor', backref='productos')

    nombre = db.Column(db.String(200), nullable=False, index=True)
    descripcion = db.Column(db.Text)

    # Categorización
    categoria = db.Column(db.String(100), default="general")
    unidad_medida = db.Column(db.String(50), default="unidad")  # unidad, kg, litro, etc.
    marca = db.Column(db.String(100))

    # Precios
    precio_compra = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    precio_venta = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    precio_mayorista = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    margen_ganancia = db.Column(db.Numeric(5, 2), nullable=False, default=30.0)  # porcentaje

    # Stock
    stock_actual = db.Column(db.Integer, nullable=False, default=0)
    stock_minimo = db.Column(db.Integer, nullable=False, default=5)
    stock_maximo = db.Column(db.Integer, nullable=False, default=100)

    # Fechas importantes
    fecha_ingreso = db.Column(db.Date, nullable=False, default=date.today)
    fecha_ultima_compra = db.Column(db.Date)
    fecha_ultima_venta = db.Column(db.Date)

    # Control de inventario
    controla_stock = db.Column(db.Boolean, nullable=False, default=True)
    ubicacion = db.Column(db.String(100))  # estante, pasillo, etc.

    # Impuestos
    tiene_iva = db.Column(db.Boolean, nullable=False, default=True)
    porcentaje_impuesto = db.Column(db.Numeric(5, 2), nullable=False, default=12.0)

    # Tipo de producto
    es_servicio = db.Column(db.Boolean, nullable=False, default=False)
    es_perecible = db.Column(db.Boolean, nullable=False, default=False)

    # Fechas para productos perecederos
    fecha_caducidad = db.Column(db.Date)
    dias_caducidad = db.Column(db.Integer)  # días para caducar después de fabricación

    # Estadísticas
    total_comprado = db.Column(db.Integer, nullable=False, default=0)  # unidades compradas históricamente
    total_vendido = db.Column(db.Integer, nullable=False, default=0)   # unidades vendidas históricamente

    __table_args__ = (
        CheckConstraint("stock_actual >= 0", name="ck_stock_no_negativo"),
        CheckConstraint("precio_venta >= precio_compra", name="ck_precio_venta_mayor"),
        CheckConstraint("stock_minimo >= 0", name="ck_stock_minimo_positivo"),
        CheckConstraint("stock_maximo > stock_minimo", name="ck_stock_maximo_mayor"),
    )

    @property
    def alerta_stock_bajo(self):
        return self.stock_actual <= self.stock_minimo

    @property
    def alerta_stock_sobre(self):
        return self.stock_actual >= self.stock_maximo

    @property
    def dias_en_inventario(self):
        if self.fecha_ingreso:
            return (date.today() - self.fecha_ingreso).days
        return 0

    @property
    def valor_inventario(self):
        return float(self.precio_compra) * self.stock_actual

    @property
    def rotacion(self):
        if self.total_vendido > 0 and self.dias_en_inventario > 0:
            return (self.total_vendido / self.dias_en_inventario) * 30  # estimado mensual
        return 0

    def to_dict(self):
        return {
            **self.to_dict_base(),
            "codigo": self.codigo,
            "codigo_barras": self.codigo_barras,
            "proveedor_id": self.proveedor_id,
            "proveedor_nombre": self.proveedor.nombre if self.proveedor else None,
            "nombre": self.nombre,
            "descripcion": self.descripcion,
            "categoria": self.categoria,
            "unidad_medida": self.unidad_medida,
            "marca": self.marca,
            "precio_compra": float(self.precio_compra),
            "precio_venta": float(self.precio_venta),
            "precio_mayorista": float(self.precio_mayorista),
            "margen_ganancia": float(self.margen_ganancia),
            "stock_actual": self.stock_actual,
            "stock_minimo": self.stock_minimo,
            "stock_maximo": self.stock_maximo,
            "fecha_ingreso": self.fecha_ingreso.isoformat() if self.fecha_ingreso else None,
            "fecha_ultima_compra": self.fecha_ultima_compra.isoformat() if self.fecha_ultima_compra else None,
            "fecha_ultima_venta": self.fecha_ultima_venta.isoformat() if self.fecha_ultima_venta else None,
            "controla_stock": self.controla_stock,
            "ubicacion": self.ubicacion,
            "tiene_iva": self.tiene_iva,
            "porcentaje_impuesto": float(self.porcentaje_impuesto),
            "es_servicio": self.es_servicio,
            "es_perecible": self.es_perecible,
            "fecha_caducidad": self.fecha_caducidad.isoformat() if self.fecha_caducidad else None,
            "dias_caducidad": self.dias_caducidad,
            "total_comprado": self.total_comprado,
            "total_vendido": self.total_vendido,
            "alerta_stock_bajo": self.alerta_stock_bajo,
            "alerta_stock_sobre": self.alerta_stock_sobre,
            "dias_en_inventario": self.dias_en_inventario,
            "valor_inventario": self.valor_inventario,
            "rotacion": self.rotacion,
        }

    def to_dict_cajero(self):
        return {
            "id": self.id,
            "codigo": self.codigo,
            "codigo_barras": self.codigo_barras,
            "nombre": self.nombre,
            "precio_venta": float(self.precio_venta),
            "stock": self.stock_actual,
            "tiene_iva": self.tiene_iva,
            "porcentaje_impuesto": float(self.porcentaje_impuesto),
            "es_servicio": self.es_servicio,
            "unidad_medida": self.unidad_medida,
        }
```

### `app/models/proveedor.py`

- Tamaño: `1780` bytes
- Modificado: `2026-01-16 17:23:54`

```python
# app/models/proveedor.py

from sqlalchemy import CheckConstraint

from app.extensions import db

from .base import BaseModel



class Proveedor(BaseModel):

    __tablename__ = "proveedores"



    codigo = db.Column(db.String(50), unique=True, nullable=False, index=True)

    nombre = db.Column(db.String(200), nullable=False)

    contacto = db.Column(db.String(200))

    telefono = db.Column(db.String(50))

    email = db.Column(db.String(200))

    direccion = db.Column(db.Text)

    ciudad = db.Column(db.String(100))

    ruc = db.Column(db.String(20), unique=True)



    # Campos para crédito/compras

    plazo_credito = db.Column(db.Integer, nullable=False, default=30)  # días

    limite_credito = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    saldo_pendiente = db.Column(db.Numeric(10, 2), nullable=False, default=0)



    __table_args__ = (

        CheckConstraint("limite_credito >= saldo_pendiente", name="ck_proveedor_credito_ok"),

    )



    @property

    def nombre_completo(self):

        return f"{self.nombre} ({self.codigo})"



    def to_dict(self):

        return {

            **self.to_dict_base(),

            "codigo": self.codigo,

            "nombre": self.nombre,

            "contacto": self.contacto,

            "telefono": self.telefono,

            "email": self.email,

            "direccion": self.direccion,

            "ciudad": self.ciudad,

            "ruc": self.ruc,

            "plazo_credito": self.plazo_credito,

            "limite_credito": float(self.limite_credito),

            "saldo_pendiente": float(self.saldo_pendiente),

            "credito_disponible": float(self.limite_credito - self.saldo_pendiente),

            "nombre_completo": self.nombre_completo,

        }
```

### `app/models/usuario.py`

- Tamaño: `1751` bytes
- Modificado: `2026-01-16 05:29:24`

```python
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db
from .base import BaseModel

class Usuario(BaseModel):
    __tablename__ = "usuarios"

    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(190), unique=True, nullable=False, index=True)

    nombre = db.Column(db.String(120), nullable=False)
    apellido = db.Column(db.String(120))

    password_hash = db.Column(db.String(255), nullable=False)

    rol = db.Column(db.String(30), nullable=False, default="cajero")  # admin, supervisor, cajero, almacen
    puede_anular = db.Column(db.Boolean, nullable=False, default=True)
    puede_eliminar = db.Column(db.Boolean, nullable=False, default=False)
    limite_descuento = db.Column(db.Numeric(5, 2), nullable=False, default=10.0)

    def set_password(self, raw_password: str):
        # Hash seguro y estable (PBKDF2)
        self.password_hash = generate_password_hash(raw_password, method="pbkdf2:sha256", salt_length=16)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    @property
    def nombre_completo(self):
        return f"{self.nombre} {self.apellido or ''}".strip()

    def to_public(self):
        return {
            **self.to_dict_base(),
            "username": self.username,
            "email": self.email,
            "nombre": self.nombre,
            "apellido": self.apellido,
            "nombre_completo": self.nombre_completo,
            "rol": self.rol,
            "puede_anular": self.puede_anular,
            "puede_eliminar": self.puede_eliminar,
            "limite_descuento": float(self.limite_descuento),
        }
```

### `app/models/venta.py`

- Tamaño: `3574` bytes
- Modificado: `2025-12-28 21:59:54`

```python
from datetime import date
from app.extensions import db
from .base import BaseModel

class Venta(BaseModel):
    __tablename__ = "ventas"

    cliente_id = db.Column(db.Integer, db.ForeignKey("clientes.id"))
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=False)

    subtotal = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    impuestos = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    descuento = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    total = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    tipo_pago = db.Column(db.String(20), nullable=False, default="efectivo")  # efectivo, tarjeta, transferencia, credito, mixto
    estado = db.Column(db.String(20), nullable=False, default="pendiente")    # pendiente, completada, anulada
    estado_pago = db.Column(db.String(20), nullable=False, default="pendiente")  # pendiente, parcial, pagado, anulado

    monto_pagado = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    cambio = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    fecha_venta = db.Column(db.Date, nullable=False, default=date.today)

    cliente = db.relationship("Cliente", backref="ventas")
    usuario = db.relationship("Usuario", backref="ventas")

    detalles = db.relationship("DetalleVenta", backref="venta", cascade="all, delete-orphan")
    pagos = db.relationship("Pago", backref="venta", cascade="all, delete-orphan")

    def to_dict_cajero(self):
        return {
            "id": self.id,
            "numero": f"V-{self.id:06d}",
            "fecha": self.created_at.isoformat() if self.created_at else None,
            "cliente": self.cliente.nombre_completo if self.cliente else "Consumidor Final",
            "subtotal": float(self.subtotal),
            "impuestos": float(self.impuestos),
            "descuento": float(self.descuento),
            "total": float(self.total),
            "estado": self.estado,
            "estado_pago": self.estado_pago,
            "tipo_pago": self.tipo_pago,
            "monto_pagado": float(self.monto_pagado),
            "cambio": float(self.cambio),
            "items": [
                {
                    "producto_id": d.producto_id,
                    "producto": d.producto.nombre if d.producto else None,
                    "cantidad": d.cantidad,
                    "precio_unitario": float(d.precio_unitario),
                    "subtotal": float(d.subtotal),
                    "impuestos": float(d.impuestos),
                }
                for d in self.detalles
            ],
        }

class DetalleVenta(BaseModel):
    __tablename__ = "detalles_venta"

    venta_id = db.Column(db.Integer, db.ForeignKey("ventas.id"), nullable=False)
    producto_id = db.Column(db.Integer, db.ForeignKey("productos.id"), nullable=False)

    cantidad = db.Column(db.Integer, nullable=False)
    precio_unitario = db.Column(db.Numeric(10, 2), nullable=False)
    subtotal = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    impuestos = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    producto = db.relationship("Producto", backref="detalles_venta")

class Pago(BaseModel):
    __tablename__ = "pagos"

    venta_id = db.Column(db.Integer, db.ForeignKey("ventas.id"), nullable=False)
    monto = db.Column(db.Numeric(10, 2), nullable=False)
    metodo = db.Column(db.String(20), nullable=False)  # efectivo, tarjeta, transferencia
    referencia = db.Column(db.String(100))
    estado = db.Column(db.String(20), nullable=False, default="completado")
```

### `app/seed.py`

- Tamaño: `952` bytes
- Modificado: `2025-12-28 21:59:54`

```python
from flask import Flask
from app.extensions import db
from app.models.usuario import Usuario
from app.models.cliente import Cliente

def seed_cli(app: Flask):
    @app.cli.command("seed")
    def seed():
        # Admin
        admin = Usuario.query.filter_by(username="admin").first()
        if not admin:
            admin = Usuario(
                username="admin",
                email="admin@sistema.local",
                nombre="Administrador",
                apellido=None,
                rol="admin",
                puede_anular=True,
                puede_eliminar=True,
                limite_descuento=50.0,
            )
            admin.set_password("admin123")
            db.session.add(admin)

        # Consumidor Final
        if not Cliente.query.filter_by(es_general=True).first():
            db.session.add(Cliente.crear_consumidor_final())

        db.session.commit()
        print("Seed OK: admin + consumidor final")
```

### `config.py`

- Tamaño: `830` bytes
- Modificado: `2026-01-16 05:08:40`

```python
import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "change-me")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "change-me-too")

    # No usamos SQLite. Se exige MySQL via DATABASE_URL.
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL")
    if not SQLALCHEMY_DATABASE_URI:
        raise RuntimeError(
            "DATABASE_URL no está configurado. Ejemplo: "
            "mysql+pymysql://root:TU_PASSWORD@localhost:3306/ventas_inventario_db"
        )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # JWT
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=8)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=30)

    # IVA por defecto (porcentaje, ejemplo 12.0 = 12%)
    IVA_POR_DEFECTO = float(os.getenv("IVA_POR_DEFECTO", "12.0"))
```

### `DOCUMENTACION.md`

- Tamaño: `203927` bytes
- Modificado: `2026-01-19 18:18:36`

````markdown
# Documentación del Proyecto

**Ruta raíz:** `E:\REFRIGERACION\ventas_inventario_FIXED\ventas_inventario`

**Generado:** `2026-01-19 18:18:36`

**Archivos incluidos:** `38`

## Exclusiones por defecto

- Directorios: .cache, .git, .history, .idea, .mypy_cache, .pytest_cache, .ruff_cache, .tox, .venv, .vscode, **pycache**, build, dist, node_modules, venv

- Archivos: .DS_Store, Thumbs.db

- Extensiones: .7z, .a, .avi, .bin, .bmp, .bz2, .class, .db, .dll, .exe, .gif, .gz, .ico, .jpeg, .jpg, .lib, .mkv, .mov, .mp3, .mp4, .o, .pdf, .png, .pyc, .pyd, .pyo, .rar, .so, .sqlite, .sqlite3, .tar, .tiff, .wav, .webp, .xz, .zip

- Nota: `.env` se excluye (usa `--include-env` si lo quieres incluir)

## Árbol del proyecto (tree)

```text

ventas_inventario/

  app/

    __init__.py

    api/

      __init__.py

      auth.py

      base.py

      cajero.py

      clientes.py

      productos.py

      proveedores.py

      reportes.py

      reportes/

        pdf.py

        queries.py

        routes.py

        utils.py

      reportes_backup_2026_01_19.py

      usuarios.py

    extensions.py

    middleware/

      __init__.py

      roles.py

    models/

      __init__.py

      base.py

      cliente.py

      producto.py

      proveedor.py

      usuario.py

      venta.py

    seed.py

  config.py

  DOCUMENTACION.md

  documentar_proyecto.py

  migrations/

    alembic.ini

    env.py

    README

    script.py.mako

    versions/

      d814230f83f4_initial.py

  package-lock.json

  README.md

  requirements.txt

  run.py
```
````

## Contenido de archivos

### `app/__init__.py`

- Tamaño: `1586` bytes

- Modificado: `2026-01-19 17:41:39`

```python

from flask import Flask, request

from config import Config

from .extensions import db, migrate, jwt, cors



def create_app():

    app = Flask(__name__)

    app.config.from_object(Config)



    db.init_app(app)

    migrate.init_app(app, db)

    jwt.init_app(app)



    cors.init_app(

        app,

        resources={r"/api/*": {"origins": ["http://localhost:5173"]}},

        allow_headers=["Content-Type", "Authorization"],

        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],

    )







    # Importar modelos para migraciones

    from app import models  # noqa: F401



    # Blueprints

    from app.api.auth import bp as auth_bp

    from app.api.productos import bp as productos_bp

    from app.api.clientes import bp as clientes_bp

    from app.api.cajero import bp as cajero_bp

    from app.api.reportes import bp as reportes_bp

    from app.api.usuarios import bp as usuarios_bp

    from app.api.proveedores import bp as proveedores_bp



    app.register_blueprint(auth_bp, url_prefix="/api/auth")

    app.register_blueprint(productos_bp, url_prefix="/api/productos")

    app.register_blueprint(clientes_bp, url_prefix="/api/clientes")

    app.register_blueprint(cajero_bp, url_prefix="/api/cajero")

    app.register_blueprint(reportes_bp, url_prefix="/api/reportes")

    app.register_blueprint(usuarios_bp, url_prefix="/api/usuarios")

    app.register_blueprint(proveedores_bp, url_prefix="/api/proveedores")



    @app.get("/health")

    def health():

        return {"status": "ok"}



    # CLI seed

    from app.seed import seed_cli

    seed_cli(app)



    return app

```

### `app/api/__init__.py`

- Tamaño: `58` bytes

- Modificado: `2026-01-16 15:44:22`

```python

# app/api/__init__.py


# No debe haber create_app aquí.

```

### `app/api/auth.py`

- Tamaño: `3928` bytes

- Modificado: `2026-01-16 15:33:42`

```python

# app/api/auth.py



from flask import Blueprint, request, jsonify

from flask_jwt_extended import (

    create_access_token,

    create_refresh_token,

    jwt_required,

    get_jwt_identity,

)

from app.extensions import db

from app.models.usuario import Usuario

from app.middleware.roles import role_required

from .base import handle_db_errors



bp = Blueprint("auth", __name__)



ROLES_VALIDOS = {"admin", "supervisor", "cajero", "almacen"}





@bp.post("/login")

@handle_db_errors

def login():

    data = request.get_json(silent=True) or {}

    username = (data.get("username") or "").strip()

    password = data.get("password") or ""



    if not username or not password:

        return jsonify({"error": "username y password son requeridos"}), 400



    user = Usuario.query.filter_by(username=username, activo=True).first()

    if not user or not user.check_password(password):

        return jsonify({"error": "Credenciales incorrectas"}), 401



    # ✅ identity debe ser string para evitar: "Subject must be a string"

    access = create_access_token(

        identity=str(user.id),

        additional_claims={"rol": user.rol}

    )

    refresh = create_refresh_token(

        identity=str(user.id),

        additional_claims={"rol": user.rol}

    )



    return jsonify({

        "access_token": access,

        "refresh_token": refresh,

        "usuario": user.to_public()

    }), 200





@bp.post("/refresh")

@jwt_required(refresh=True)

@handle_db_errors

def refresh():

    # ✅ get_jwt_identity() retorna string, lo convertimos para DB

    uid = int(get_jwt_identity())



    user = Usuario.query.get(uid)

    if not user or not user.activo:

        return jsonify({"error": "Usuario no válido"}), 401



    access = create_access_token(

        identity=str(user.id),

        additional_claims={"rol": user.rol}

    )



    return jsonify({

        "access_token": access

    }), 200





@bp.get("/profile")

@jwt_required()

@handle_db_errors

def profile():

    """

    Endpoint que usa el frontend para cargar el usuario actual.

    """

    uid = int(get_jwt_identity())



    user = Usuario.query.get(uid)

    if not user or not user.activo:

        return jsonify({"error": "Usuario no válido"}), 401



    return jsonify(user.to_public()), 200





@bp.post("/register")

@jwt_required()

@role_required("admin")

@handle_db_errors

def register():

    data = request.get_json(silent=True) or {}



    required = ["username", "email", "nombre", "password", "rol"]

    missing = [f for f in required if not (data.get(f) or "").__str__().strip()]

    if missing:

        return jsonify({"error": "Campos requeridos faltantes", "missing": missing}), 400



    username = (data.get("username") or "").strip()

    email = (data.get("email") or "").strip()

    nombre = (data.get("nombre") or "").strip()

    apellido = (data.get("apellido") or "").strip() or None

    password = data.get("password") or ""

    rol = (data.get("rol") or "").strip().lower()



    if rol not in ROLES_VALIDOS:

        return jsonify({

            "error": "Rol inválido",

            "roles_validos": sorted(list(ROLES_VALIDOS))

        }), 400



    if len(password) < 6:

        return jsonify({"error": "La contraseña debe tener mínimo 6 caracteres"}), 400



    # Unicidad

    if Usuario.query.filter_by(username=username).first():

        return jsonify({"error": "username ya existe"}), 400

    if Usuario.query.filter_by(email=email).first():

        return jsonify({"error": "email ya existe"}), 400



    user = Usuario(

        username=username,

        email=email,

        nombre=nombre,

        apellido=apellido,

        rol=rol,

        puede_anular=bool(data.get("puede_anular", True)),

        puede_eliminar=bool(data.get("puede_eliminar", False)),

        limite_descuento=data.get("limite_descuento", 10.0),

    )

    user.set_password(password)



    db.session.add(user)

    db.session.commit()



    return jsonify(user.to_public()), 201

```

### `app/api/base.py`

- Tamaño: `744` bytes

- Modificado: `2026-01-16 05:09:08`

```python

import os

from functools import wraps

from flask import jsonify

from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db



def handle_db_errors(fn):

    @wraps(fn)

    def wrapper(*args, **kwargs):

        try:

            return fn(*args, **kwargs)

        except SQLAlchemyError:

            db.session.rollback()

            # En producción NO mostramos detalles

            return jsonify({"error": "Error de base de datos"}), 500

        except Exception as e:

            db.session.rollback()

            debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"

            if debug:

                return jsonify({"error": str(e)}), 500

            return jsonify({"error": "Error interno"}), 500

    return wrapper

```

### `app/api/cajero.py`

- Tamaño: `15297` bytes

- Modificado: `2026-01-17 16:48:17`

```python

"""API Cajero (POS).



Responsabilidades principales:

1) Entregar productos disponibles para venta (incluye servicios y/o sin control de stock).

2) Búsqueda rápida de productos y clientes.

3) Crear ventas con cálculo seguro de totales y descuento controlado.

4) Registrar pagos parciales/completos y anulaciones con devolución de stock.

5) Resumen de cierre diario.



Nota de diseño:

- El backend siempre recalcula precios/impuestos usando DB (NO acepta precio desde el cliente).

- Un producto se considera "vendible" si:

    - está activo

    - y (NO controla stock) o (es servicio) o (stock_actual > 0)

  Esto evita que servicios o ítems sin control de inventario desaparezcan del cajero.

"""



from __future__ import annotations



from datetime import date, datetime

from decimal import Decimal

from typing import Any, Dict, Iterable, List, Optional, Tuple



from flask import Blueprint, jsonify, request

from flask_jwt_extended import get_jwt_identity, jwt_required

from sqlalchemy import or_



from app.extensions import db

from app.middleware.roles import role_required

from app.models.cliente import Cliente

from app.models.producto import Producto

from app.models.usuario import Usuario

from app.models.venta import DetalleVenta, Pago, Venta



from .base import handle_db_errors





bp = Blueprint("cajero", __name__)





# ------------------------

# Constantes

# ------------------------



PAYMENT_METHODS = {"efectivo", "tarjeta", "transferencia", "credito"}





# ------------------------

# Helpers

# ------------------------





def _dec(v: Any, default: str = "0") -> Decimal:

    """Convierte a Decimal de forma segura."""

    try:

        return Decimal(str(v))

    except Exception:

        return Decimal(str(default))





def _to_int(v: Any, default: Optional[int] = None) -> Optional[int]:

    """Convierte a int de forma segura."""

    try:

        return int(v)

    except Exception:

        return default





def _jwt_user_id() -> int:

    """Obtiene el user_id del JWT.



    En el login, el access token se crea típicamente con:

      create_access_token(identity=str(user.id))

    Por eso aquí convertimos SIEMPRE a int.

    """



    raw = get_jwt_identity()

    uid = _to_int(raw, default=None)

    if uid is None:

        raise ValueError("JWT inválido: identity no es numérico")

    return uid





def _cliente_general() -> Optional[Cliente]:

    """Retorna el cliente general (Consumidor Final) si existe."""

    return Cliente.query.filter_by(es_general=True).first()





def _query_productos_vendibles():

    """Productos visibles en Cajero.



    Regla: el cajero debe ver productos activos que:

      - NO controlan stock, o

      - son servicios, o

      - tienen stock_actual > 0

    """



    return (

        Producto.query

        .filter(Producto.activo.is_(True))

        .filter(

            or_(

                Producto.controla_stock.is_(False),

                Producto.es_servicio.is_(True),

                Producto.stock_actual > 0,

            )

        )

    )





def _calcular_detalle(producto: Producto, cantidad: int) -> Tuple[Decimal, Decimal, Decimal]:

    """Retorna (precio_unitario, subtotal, impuestos) del item."""



    precio = _dec(producto.precio_venta, default="0")

    subtotal = precio * Decimal(cantidad)



    if producto.tiene_iva:

        porc = _dec(producto.porcentaje_impuesto, default="12.0")

        impuestos = subtotal * (porc / Decimal("100"))

    else:

        impuestos = Decimal("0")



    return precio, subtotal, impuestos





# ------------------------

# Endpoints

# ------------------------





@bp.get("/venta")

@jwt_required()

@role_required("admin", "supervisor", "cajero")

@handle_db_errors

def datos_iniciales():

    """Datos iniciales para el cajero."""



    productos = (

        _query_productos_vendibles()

        .order_by(Producto.nombre.asc())

        .limit(500)

        .all()

    )



    cg = _cliente_general()



    return (

        jsonify(

            {

                "fecha": datetime.now().isoformat(),

                "productos": [p.to_dict_cajero() for p in productos],

                "cliente_general": cg.to_dict() if cg else None,

            }

        ),

        200,

    )





@bp.get("/buscar")

@jwt_required()

@role_required("admin", "supervisor", "cajero")

@handle_db_errors

def buscar():

    """Búsqueda rápida de productos/clientes."""



    tipo = (request.args.get("tipo") or "producto").strip().lower()

    q = (request.args.get("q") or "").strip()



    if not q:

        return jsonify([]), 200



    if tipo == "producto":

        productos = (

            _query_productos_vendibles()

            .filter(

                or_(

                    Producto.codigo == q,

                    Producto.codigo_barras == q,

                    Producto.nombre.ilike(f"%{q}%"),

                    Producto.codigo.ilike(f"%{q}%"),

                )

            )

            .limit(15)

            .all()

        )

        return jsonify([p.to_dict_cajero() for p in productos]), 200



    if tipo == "cliente":

        clientes = (

            Cliente.query.filter(Cliente.activo.is_(True))

            .filter(

                or_(

                    Cliente.nombre.ilike(f"%{q}%"),

                    Cliente.apellido.ilike(f"%{q}%"),

                    Cliente.razon_social.ilike(f"%{q}%"),

                    Cliente.ruc == q,

                    Cliente.cedula == q,

                )

            )

            .limit(15)

            .all()

        )

        return jsonify([c.to_dict() for c in clientes]), 200



    return jsonify([]), 200





@bp.post("/venta")

@jwt_required()

@role_required("admin", "supervisor", "cajero")

@handle_db_errors

def crear_venta():

    """Crea una venta.



    Payload esperado:

    {

      "items": [{"producto_id": 1, "cantidad": 2}, ...],

      "cliente_id": 1 | null,

      "tipo_pago": "efectivo"|"tarjeta"|"transferencia"|"credito",

      "monto_pagado": 10.0,           # opcional

      "descuento": 0.0,               # opcional

      "referencia": "..."             # opcional

    }

    """



    data = request.get_json(silent=True) or {}

    items = data.get("items") or []



    if not items:

        return jsonify({"error": "No hay productos en la venta"}), 400



    user_id = _jwt_user_id()

    usuario = Usuario.query.get(user_id)

    if not usuario or not usuario.activo:

        return jsonify({"error": "Usuario no válido"}), 401



    # Cliente

    cliente_id = data.get("cliente_id")

    if cliente_id is not None:

        cliente_id = _to_int(cliente_id, default=None)



    if not cliente_id:

        cg = _cliente_general()

        cliente_id = cg.id if cg else None



    # Tipo de pago

    tipo_pago = (data.get("tipo_pago") or "efectivo").strip().lower()

    if tipo_pago not in PAYMENT_METHODS:

        return jsonify({"error": "Tipo de pago inválido"}), 400



    detalles: List[Tuple[Producto, int, Decimal, Decimal, Decimal]] = []

    subtotal_total = Decimal("0")

    impuestos_total = Decimal("0")



    # 1) Validar items y calcular totales

    for it in items:

        pid = _to_int(it.get("producto_id"), default=None)

        cant = _to_int(it.get("cantidad"), default=None)



        if pid is None or cant is None:

            return jsonify({"error": "Cada item requiere producto_id y cantidad"}), 400



        if cant <= 0:

            return jsonify({"error": "Cantidad inválida"}), 400



        producto = Producto.query.get(pid)

        if not producto or not producto.activo:

            return jsonify({"error": f"Producto {pid} no existe"}), 400



        # Stock solo si controla

        if producto.controla_stock and producto.stock_actual < cant:

            return (

                jsonify(

                    {

                        "error": f"Stock insuficiente: {producto.nombre}",

                        "producto_id": producto.id,

                        "stock_disponible": producto.stock_actual,

                        "solicitado": cant,

                    }

                ),

                400,

            )



        precio, sub, imp = _calcular_detalle(producto, cant)

        detalles.append((producto, cant, precio, sub, imp))

        subtotal_total += sub

        impuestos_total += imp



    # 2) Descuento (validado)

    descuento = _dec(data.get("descuento", 0), default="0")

    if descuento < 0:

        return jsonify({"error": "Descuento inválido"}), 400



    limite_pct = _dec(usuario.limite_descuento, default="10.0")

    max_desc = (subtotal_total * limite_pct) / Decimal("100")



    if descuento > max_desc:

        return (

            jsonify(

                {

                    "error": "Descuento excede el límite permitido",

                    "limite_pct": float(limite_pct),

                    "max_descuento": float(max_desc),

                }

            ),

            400,

        )



    total = subtotal_total + impuestos_total - descuento

    if total < 0:

        return jsonify({"error": "Total inválido"}), 400



    # 3) Crear venta

    venta = Venta(

        cliente_id=cliente_id,

        usuario_id=user_id,

        subtotal=subtotal_total,

        impuestos=impuestos_total,

        descuento=descuento,

        total=total,

        tipo_pago=tipo_pago,

        estado="pendiente",

        estado_pago="pendiente",

        monto_pagado=Decimal("0"),

        cambio=Decimal("0"),

        fecha_venta=date.today(),

    )

    db.session.add(venta)

    db.session.flush()



    # 4) Guardar detalle + descontar stock

    for producto, cant, precio, sub, imp in detalles:

        db.session.add(

            DetalleVenta(

                venta_id=venta.id,

                producto_id=producto.id,

                cantidad=cant,

                precio_unitario=precio,

                subtotal=sub,

                impuestos=imp,

            )

        )

        if producto.controla_stock:

            producto.stock_actual -= cant



    # 5) Registrar pago inmediato (si aplica)

    if tipo_pago in {"efectivo", "tarjeta", "transferencia"}:

        monto_recibido = _dec(data.get("monto_pagado", total), default=str(total))

        monto_aplicado = monto_recibido

        cambio = Decimal("0")



        if tipo_pago == "efectivo" and monto_recibido > total:

            cambio = monto_recibido - total

            monto_aplicado = total



        venta.monto_pagado = monto_aplicado

        venta.cambio = cambio



        if monto_aplicado < total:

            venta.estado_pago = "parcial"

            venta.estado = "pendiente"

        else:

            venta.estado_pago = "pagado"

            venta.estado = "completada"



        db.session.add(

            Pago(

                venta_id=venta.id,

                monto=monto_aplicado,

                metodo=tipo_pago,

                referencia=data.get("referencia", ""),

                estado="completado",

            )

        )



    # Si es crédito, queda pendiente por defecto

    db.session.commit()

    return jsonify({"venta": venta.to_dict_cajero()}), 201





@bp.post("/venta/<int:venta_id>/pagar")

@jwt_required()

@role_required("admin", "supervisor", "cajero")

@handle_db_errors

def pagar(venta_id: int):

    """Registra un pago a una venta existente."""



    venta = Venta.query.get_or_404(venta_id)



    if venta.estado == "anulada":

        return jsonify({"error": "Venta anulada"}), 400



    total = _dec(venta.total, default="0")

    pagado = _dec(venta.monto_pagado, default="0")



    restante = total - pagado

    if restante <= 0:

        return jsonify({"error": "Venta ya pagada"}), 400



    data = request.get_json(silent=True) or {}

    metodo = (data.get("metodo") or "efectivo").strip().lower()

    if metodo not in {"efectivo", "tarjeta", "transferencia"}:

        return jsonify({"error": "Método inválido"}), 400



    monto_recibido = _dec(data.get("monto", restante), default=str(restante))

    if monto_recibido <= 0:

        return jsonify({"error": "Monto inválido"}), 400



    # Si NO es efectivo, no permitimos que exceda el restante

    if metodo != "efectivo" and monto_recibido > restante:

        return jsonify({"error": "El pago excede el saldo restante"}), 400



    monto_aplicado = monto_recibido

    cambio = Decimal("0")



    # Efectivo puede tener cambio

    if metodo == "efectivo" and monto_recibido > restante:

        cambio = monto_recibido - restante

        monto_aplicado = restante



    db.session.add(

        Pago(

            venta_id=venta.id,

            monto=monto_aplicado,

            metodo=metodo,

            referencia=data.get("referencia", ""),

            estado="completado",

        )

    )



    venta.monto_pagado = pagado + monto_aplicado

    venta.cambio = _dec(venta.cambio, default="0") + cambio



    # Estado final

    if venta.monto_pagado >= total:

        venta.estado_pago = "pagado"

        venta.estado = "completada"

        venta.tipo_pago = metodo if metodo != "efectivo" else "efectivo"

    else:

        venta.estado_pago = "parcial"

        venta.estado = "pendiente"

        venta.tipo_pago = "mixto"



    db.session.commit()

    return jsonify({"venta": venta.to_dict_cajero()}), 200





@bp.post("/venta/<int:venta_id>/anular")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def anular(venta_id: int):

    """Anula una venta del día y devuelve stock (si corresponde)."""



    venta = Venta.query.get_or_404(venta_id)



    if venta.fecha_venta != date.today():

        return jsonify({"error": "Solo se pueden anular ventas del día"}), 400

    if venta.estado == "anulada":

        return jsonify({"error": "Venta ya anulada"}), 400



    # Devolver stock

    for d in venta.detalles:

        prod = d.producto

        if prod and prod.controla_stock:

            prod.stock_actual += d.cantidad



    venta.estado = "anulada"

    venta.estado_pago = "anulado"



    db.session.commit()

    return jsonify({"venta": venta.to_dict_cajero(), "mensaje": "Venta anulada"}), 200





@bp.post("/cierre")

@jwt_required()

@role_required("admin", "supervisor", "cajero")

@handle_db_errors

def cierre():

    """Resumen del cierre del día.



    Incluye ventas completadas + suma de pagos completados por método.

    """



    hoy = date.today()



    ventas = Venta.query.filter(Venta.fecha_venta == hoy, Venta.estado == "completada").all()

    venta_ids = [v.id for v in ventas]



    pagos: List[Pago] = []

    if venta_ids:

        pagos = (

            Pago.query.filter(Pago.venta_id.in_(venta_ids), Pago.estado == "completado").all()

        )



    tot_metodo = {

        "efectivo": Decimal("0"),

        "tarjeta": Decimal("0"),

        "transferencia": Decimal("0"),

    }



    for p in pagos:

        if p.metodo in tot_metodo:

            tot_metodo[p.metodo] += _dec(p.monto, default="0")



    total_ventas = sum(_dec(v.total, default="0") for v in ventas)

    total_cambio = sum(_dec(v.cambio, default="0") for v in ventas)



    return (

        jsonify(

            {

                "fecha": hoy.isoformat(),

                "ventas": len(ventas),

                "total_ventas": float(total_ventas),

                "cambio_total": float(total_cambio),

                "efectivo": float(tot_metodo["efectivo"]),

                "tarjeta": float(tot_metodo["tarjeta"]),

                "transferencia": float(tot_metodo["transferencia"]),

            }

        ),

        200,

    )

```

### `app/api/clientes.py`

- Tamaño: `3725` bytes

- Modificado: `2026-01-16 16:21:46`

```python

from flask import Blueprint, request, jsonify

from sqlalchemy import or_

from flask_jwt_extended import jwt_required

from app.middleware.roles import role_required

from app.extensions import db

from app.models.cliente import Cliente

from .base import handle_db_errors



bp = Blueprint("clientes", __name__)



@bp.get("")

@jwt_required()

@handle_db_errors

def list_clientes():

    q = (request.args.get("q") or "").strip()

    query = Cliente.query.filter_by(activo=True)



    if q:

        query = query.filter(or_(

            Cliente.nombre.ilike(f"%{q}%"),

            Cliente.apellido.ilike(f"%{q}%"),

            Cliente.razon_social.ilike(f"%{q}%"),

            Cliente.cedula.ilike(f"%{q}%"),

            Cliente.ruc.ilike(f"%{q}%")

        ))



    items = query.order_by(Cliente.nombre.asc()).limit(200).all()

    return jsonify([c.to_dict() for c in items]), 200





@bp.post("")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def create_cliente():

    data = request.get_json(silent=True) or {}

    if not data.get("nombre"):

        return jsonify({"error": "nombre es requerido"}), 400



    # ✅ Evitar crear más de 1 Consumidor Final

    if bool(data.get("es_general", False)):

        existe_general = Cliente.query.filter_by(es_general=True, activo=True).first()

        if existe_general:

            return jsonify({"error": "Ya existe un Consumidor Final"}), 400



    if data.get("cedula") and Cliente.query.filter_by(cedula=data["cedula"]).first():

        return jsonify({"error": "cedula ya existe"}), 400

    if data.get("ruc") and Cliente.query.filter_by(ruc=data["ruc"]).first():

        return jsonify({"error": "ruc ya existe"}), 400



    c = Cliente(

        tipo=data.get("tipo", "natural"),

        nombre=data["nombre"],

        apellido=data.get("apellido"),

        razon_social=data.get("razon_social"),

        cedula=data.get("cedula"),

        ruc=data.get("ruc"),

        email=data.get("email"),

        telefono=data.get("telefono"),

        direccion=data.get("direccion"),

        ciudad=data.get("ciudad"),

        limite_credito=data.get("limite_credito", 0),

        saldo_pendiente=data.get("saldo_pendiente", 0),

        es_general=bool(data.get("es_general", False)),

    )



    db.session.add(c)

    db.session.commit()

    return jsonify(c.to_dict()), 201





@bp.get("/<int:cid>")

@jwt_required()

@handle_db_errors

def get_cliente(cid):

    c = Cliente.query.get_or_404(cid)

    if not c.activo:

        return jsonify({"error": "Cliente inactivo"}), 404

    return jsonify(c.to_dict()), 200





@bp.patch("/<int:cid>")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def update_cliente(cid):

    c = Cliente.query.get_or_404(cid)

    if not c.activo:

        return jsonify({"error": "Cliente inactivo"}), 404



    data = request.get_json(silent=True) or {}



    # Consumidor Final no se puede desmarcar

    if "es_general" in data and c.es_general and data["es_general"] is False:

        return jsonify({"error": "No se puede desmarcar el Consumidor Final"}), 400



    permitidos = {

        "tipo", "nombre", "apellido", "razon_social",

        "cedula", "ruc", "email", "telefono",

        "direccion", "ciudad",

        "limite_credito", "saldo_pendiente"

    }



    for k, v in data.items():

        if k in permitidos:

            setattr(c, k, v)



    db.session.commit()

    return jsonify(c.to_dict()), 200





@bp.delete("/<int:cid>")

@jwt_required()

@role_required("admin")

@handle_db_errors

def delete_cliente(cid):

    c = Cliente.query.get_or_404(cid)



    if c.es_general:

        return jsonify({"error": "No se puede eliminar Consumidor Final"}), 400



    c.soft_delete()

    db.session.commit()

    return "", 204

```

### `app/api/productos.py`

- Tamaño: `10202` bytes

- Modificado: `2026-01-16 19:59:42`

```python

from decimal import Decimal



from flask import Blueprint, request, jsonify

from sqlalchemy import or_

from flask_jwt_extended import jwt_required



from app.middleware.roles import role_required

from app.extensions import db

from app.models.producto import Producto



# ✅ IMPORT PROVEEDOR (asegúrate que exista ese modelo)

try:

    from app.models.proveedor import Proveedor

except Exception:

    Proveedor = None  # Si no existe, no rompe la app



from .base import handle_db_errors



bp = Blueprint("productos", __name__)





# -----------------------

# Helpers seguros

# -----------------------

def _to_int(v, default=0):

    try:

        return int(v)

    except Exception:

        return default





def _to_dec(v, default="0"):

    try:

        return Decimal(str(v))

    except Exception:

        return Decimal(str(default))





def _to_bool(v, default=False):

    if v is None:

        return default

    if isinstance(v, bool):

        return v

    if isinstance(v, (int, float)):

        return bool(v)

    s = str(v).strip().lower()

    if s in ("true", "1", "yes", "si", "sí", "on"):

        return True

    if s in ("false", "0", "no", "off"):

        return False

    return default





def _clean_str(v, default=""):

    s = (v or "").strip()

    return s if s else default





def _get_json():

    return request.get_json(silent=True) or {}





def _resolve_proveedor_id(raw_id):

    """

    Devuelve:

      - None si viene vacío

      - int válido si existe proveedor

      - error str si no es válido

    """

    if raw_id in (None, "", 0, "0"):

        return None



    try:

        pid = int(raw_id)

    except Exception:

        return "proveedor_id inválido"



    if Proveedor is None:

        return "Modelo Proveedor no disponible en backend"



    prov = Proveedor.query.get(pid)

    if not prov:

        return "Proveedor no existe"



    return pid





# -----------------------

# Endpoints

# -----------------------



@bp.route("", methods=["GET"], strict_slashes=False)

@bp.route("/", methods=["GET"], strict_slashes=False)

@jwt_required()

@handle_db_errors

def list_productos():

    """

    Soporta:

      - ?search=texto   (frontend)

      - ?q=texto        (legacy)

      - ?con_stock=true

      - ?categoria=...

      - ?proveedor_id=...

      - ?limit=200

    """

    search = _clean_str(request.args.get("search") or request.args.get("q") or "")

    con_stock = (request.args.get("con_stock") or "").strip().lower() == "true"

    categoria = _clean_str(request.args.get("categoria") or "")

    proveedor_id = request.args.get("proveedor_id")



    limit = _to_int(request.args.get("limit", 200), default=200)

    if limit <= 0:

        limit = 200

    if limit > 500:

        limit = 500



    query = Producto.query.filter_by(activo=True)



    if search:

        query = query.filter(

            or_(

                Producto.nombre.ilike(f"%{search}%"),

                Producto.codigo.ilike(f"%{search}%"),

                Producto.codigo_barras.ilike(f"%{search}%"),

            )

        )



    if con_stock:

        # solo si controla stock

        query = query.filter(Producto.stock_actual > 0)



    if categoria:

        # categoría guardada como string en Producto

        query = query.filter(Producto.categoria == categoria)



    if proveedor_id not in (None, "", "0"):

        try:

            pid = int(proveedor_id)

            query = query.filter(Producto.proveedor_id == pid)

        except Exception:

            # si mandan basura, mejor no filtrar, pero no romper

            pass



    items = query.order_by(Producto.nombre.asc()).limit(limit).all()

    return jsonify([p.to_dict() for p in items]), 200





@bp.route("", methods=["POST"], strict_slashes=False)

@bp.route("/", methods=["POST"], strict_slashes=False)

@jwt_required()

@role_required("admin", "supervisor", "almacen")

@handle_db_errors

def create_producto():

    data = _get_json()



    codigo = _clean_str(data.get("codigo"))

    nombre = _clean_str(data.get("nombre"))

    codigo_barras = _clean_str(data.get("codigo_barras"), default=None)



    categoria = _clean_str(data.get("categoria"), default="general")

    proveedor_id = data.get("proveedor_id")



    if not codigo or not nombre:

        return jsonify({"error": "codigo y nombre son requeridos"}), 400



    if data.get("precio_venta") is None:

        return jsonify({"error": "precio_venta es requerido"}), 400



    # UNIQUE codigo

    if Producto.query.filter_by(codigo=codigo).first():

        return jsonify({"error": "codigo ya existe"}), 400



    # UNIQUE codigo_barras

    if codigo_barras and Producto.query.filter_by(codigo_barras=codigo_barras).first():

        return jsonify({"error": "codigo_barras ya existe"}), 400



    # proveedor validación

    prov_ok = _resolve_proveedor_id(proveedor_id)

    if isinstance(prov_ok, str):

        return jsonify({"error": prov_ok}), 400



    precio_compra = _to_dec(data.get("precio_compra", 0), default="0")

    precio_venta = _to_dec(data.get("precio_venta", 0), default="0")

    if precio_compra < 0 or precio_venta < 0:

        return jsonify({"error": "Los precios no pueden ser negativos"}), 400



    stock_actual = _to_int(data.get("stock_actual", 0), default=0)

    stock_minimo = _to_int(data.get("stock_minimo", 10), default=10)

    stock_maximo = _to_int(data.get("stock_maximo", 100), default=100)



    if stock_actual < 0 or stock_minimo < 0 or stock_maximo < 0:

        return jsonify({"error": "Stock no puede ser negativo"}), 400



    controla_stock = _to_bool(data.get("controla_stock", True), default=True)

    tiene_iva = _to_bool(data.get("tiene_iva", True), default=True)

    es_servicio = _to_bool(data.get("es_servicio", False), default=False)



    porcentaje_impuesto = _to_dec(data.get("porcentaje_impuesto", 12.0), default="12.0")

    if porcentaje_impuesto < 0:

        return jsonify({"error": "porcentaje_impuesto inválido"}), 400



    # ✅ Si es servicio: no controla stock

    if es_servicio:

        controla_stock = False

        stock_actual = 0

        stock_minimo = 0



    p = Producto(

        codigo=codigo,

        codigo_barras=codigo_barras,

        nombre=nombre,

        descripcion=data.get("descripcion"),

        categoria=categoria or "general",

        proveedor_id=prov_ok,  # ✅ puede ser None

        precio_compra=precio_compra,

        precio_venta=precio_venta,

        stock_actual=stock_actual,

        stock_minimo=stock_minimo,

        stock_maximo=stock_maximo,

        controla_stock=controla_stock,

        tiene_iva=tiene_iva,

        porcentaje_impuesto=porcentaje_impuesto,

        es_servicio=es_servicio,

        activo=True,

    )



    db.session.add(p)

    db.session.commit()

    return jsonify(p.to_dict()), 201





@bp.get("/<int:pid>")

@jwt_required()

@handle_db_errors

def get_producto(pid):

    p = Producto.query.get_or_404(pid)

    if not p.activo:

        return jsonify({"error": "Producto inactivo"}), 404

    return jsonify(p.to_dict()), 200





def _apply_updates_producto(p: Producto, data: dict):

    """

    Aplica cambios permitidos para PUT/PATCH.

    Stock_actual NO se edita aquí. Solo por endpoint de stock.

    """



    # Bloqueado: stock_actual no se edita directo

    if "stock_actual" in data:

        return "No se permite editar stock_actual directamente"



    # ✅ Código

    if "codigo" in data:

        nuevo_codigo = _clean_str(data.get("codigo"))

        if not nuevo_codigo:

            return "codigo inválido"

        existe = Producto.query.filter_by(codigo=nuevo_codigo).first()

        if existe and existe.id != p.id:

            return "codigo ya existe"

        p.codigo = nuevo_codigo



    # ✅ Código barras

    if "codigo_barras" in data:

        nuevo_cb = _clean_str(data.get("codigo_barras"), default=None)

        if nuevo_cb:

            existe = Producto.query.filter_by(codigo_barras=nuevo_cb).first()

            if existe and existe.id != p.id:

                return "codigo_barras ya existe"

        p.codigo_barras = nuevo_cb



    # ✅ Categoría (string)

    if "categoria" in data:

        cat = _clean_str(data.get("categoria"), default="general")

        p.categoria = cat if cat else "general"



    # ✅ Proveedor id

    if "proveedor_id" in data:

        prov_ok = _resolve_proveedor_id(data.get("proveedor_id"))

        if isinstance(prov_ok, str):

            return prov_ok

        p.proveedor_id = prov_ok  # None o int



    # Campos directos permitidos

    permitidos = {

        "nombre", "descripcion",

        "precio_compra", "precio_venta",

        "stock_minimo", "stock_maximo",

        "controla_stock", "tiene_iva", "porcentaje_impuesto",

        "es_servicio",

        "activo"

    }



    for k, v in data.items():

        if k not in permitidos:

            continue



        if k in ("precio_compra", "precio_venta", "porcentaje_impuesto"):

            v = _to_dec(v, default="0")

            if v < 0:

                return f"{k} inválido"



        if k in ("stock_minimo", "stock_maximo"):

            v = _to_int(v, default=getattr(p, k))

            if v < 0:

                return f"{k} inválido"



        if k in ("controla_stock", "tiene_iva", "es_servicio", "activo"):

            v = _to_bool(v, default=getattr(p, k))



        setattr(p, k, v)



    # ✅ Si quedó como servicio: stock no aplica

    if p.es_servicio:

        p.controla_stock = False

        p.stock_actual = 0

        p.stock_minimo = 0



    return None





@bp.route("/<int:pid>", methods=["PATCH", "PUT"])

@jwt_required()

@role_required("admin", "supervisor", "almacen")

@handle_db_errors

def update_producto(pid):

    """

    ✅ Ya NO habrá 405:

      - PATCH /api/productos/<id>

      - PUT   /api/productos/<id>

    """

    p = Producto.query.get_or_404(pid)

    if not p.activo:

        return jsonify({"error": "Producto inactivo"}), 404



    data = _get_json()

    err = _apply_updates_producto(p, data)

    if err:

        return jsonify({"error": err}), 400



    db.session.commit()

    return jsonify(p.to_dict()), 200





@bp.delete("/<int:pid>")

@jwt_required()

@role_required("admin")

@handle_db_errors

def delete_producto(pid):

    p = Producto.query.get_or_404(pid)

    p.soft_delete()

    db.session.commit()

    return "", 204

```

### `app/api/proveedores.py`

- Tamaño: `3792` bytes

- Modificado: `2026-01-16 17:25:16`

```python

# app/api/proveedores.py


from flask import Blueprint, request, jsonify


from sqlalchemy import or_


from flask_jwt_extended import jwt_required


from app.middleware.roles import role_required


from app.extensions import db


from app.models.proveedor import Proveedor


from .base import handle_db_errors





bp = Blueprint("proveedores", __name__)





@bp.get("")


@jwt_required()


@handle_db_errors


def list_proveedores():


    q = (request.args.get("q") or "").strip()


    query = Proveedor.query.filter_by(activo=True)





    if q:


        query = query.filter(or_(


            Proveedor.nombre.ilike(f"%{q}%"),


            Proveedor.codigo.ilike(f"%{q}%"),


            Proveedor.ruc.ilike(f"%{q}%"),


            Proveedor.contacto.ilike(f"%{q}%")


        ))





    items = query.order_by(Proveedor.nombre.asc()).limit(200).all()


    return jsonify([p.to_dict() for p in items])





@bp.post("")


@jwt_required()


@role_required("admin", "supervisor", "almacen")


@handle_db_errors


def create_proveedor():


    data = request.get_json(silent=True) or {}


    if not data.get("codigo") or not data.get("nombre"):


        return jsonify({"error": "codigo y nombre son requeridos"}), 400





    if Proveedor.query.filter_by(codigo=data["codigo"]).first():


        return jsonify({"error": "código ya existe"}), 400


    if data.get("ruc") and Proveedor.query.filter_by(ruc=data["ruc"]).first():


        return jsonify({"error": "RUC ya existe"}), 400





    proveedor = Proveedor(


        codigo=data["codigo"],


        nombre=data["nombre"],


        contacto=data.get("contacto"),


        telefono=data.get("telefono"),


        email=data.get("email"),


        direccion=data.get("direccion"),


        ciudad=data.get("ciudad"),


        ruc=data.get("ruc"),


        plazo_credito=data.get("plazo_credito", 30),


        limite_credito=data.get("limite_credito", 0),


        saldo_pendiente=data.get("saldo_pendiente", 0),


    )


    db.session.add(proveedor)


    db.session.commit()


    return jsonify(proveedor.to_dict()), 201





@bp.get("/<int:pid>")


@jwt_required()


@handle_db_errors


def get_proveedor(pid):


    proveedor = Proveedor.query.get_or_404(pid)


    if not proveedor.activo:


        return jsonify({"error": "Proveedor inactivo"}), 404


    return jsonify(proveedor.to_dict())





@bp.patch("/<int:pid>")


@jwt_required()


@role_required("admin", "supervisor", "almacen")


@handle_db_errors


def update_proveedor(pid):


    proveedor = Proveedor.query.get_or_404(pid)


    if not proveedor.activo:


        return jsonify({"error": "Proveedor inactivo"}), 404





    data = request.get_json(silent=True) or {}





    # Campos permitidos


    permitidos = {


        "nombre", "contacto", "telefono", "email",


        "direccion", "ciudad", "ruc",


        "plazo_credito", "limite_credito", "saldo_pendiente"


    }





    for k, v in data.items():


        if k in permitidos:


            setattr(proveedor, k, v)





    db.session.commit()


    return jsonify(proveedor.to_dict())





@bp.delete("/<int:pid>")


@jwt_required()


@role_required("admin")


@handle_db_errors


def delete_proveedor(pid):


    proveedor = Proveedor.query.get_or_404(pid)


    proveedor.soft_delete()


    db.session.commit()


    return "", 204





@bp.get("/<int:pid>/productos")


@jwt_required()


@handle_db_errors


def get_productos_proveedor(pid):


    from app.models.producto import Producto





    proveedor = Proveedor.query.get_or_404(pid)


    productos = Producto.query.filter_by(


        proveedor_id=pid,


        activo=True


    ).order_by(Producto.nombre.asc()).all()





    return jsonify({


        "proveedor": proveedor.to_dict(),


        "productos": [p.to_dict() for p in productos],


        "total_productos": len(productos)


    })

```

### `app/api/reportes.py`

- Tamaño: `43437` bytes

- Modificado: `2026-01-19 18:11:00`

```python

"""

app/api/reportes.py



Este módulo contiene endpoints de reportes:

- Dashboard (hoy/ayer/mes + inventario + clientes)

- Reporte por día (agrupado por fecha con filtro)

- Detalle de un día

- Reporte mensual (por año)

- Reporte anual (por rango de años)

- Exportación PDF de todos los tipos

"""



from __future__ import annotations



from datetime import date, timedelta, datetime

from decimal import Decimal

from io import BytesIO

from typing import Optional, Tuple, List



from flask import Blueprint, jsonify, request, make_response

from flask_jwt_extended import jwt_required

from sqlalchemy import func, extract

from sqlalchemy.orm import selectinload



from reportlab.lib.pagesizes import letter, landscape

from reportlab.platypus import (

    SimpleDocTemplate, Table, TableStyle,

    Paragraph, Spacer, PageBreak

)

from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

from reportlab.lib import colors

from reportlab.lib.units import inch

from reportlab.lib.enums import TA_CENTER



from app.middleware.roles import role_required

from app.extensions import db

from app.models.venta import Venta, DetalleVenta

from app.models.producto import Producto

from app.models.cliente import Cliente

from .base import handle_db_errors



# ✅ Blueprint

bp = Blueprint("reportes", __name__)





# -------------------------------------------------------------------

# Helpers: parse / format / safe ops

# -------------------------------------------------------------------



def _to_float(v) -> float:

    """Convierte Decimal/None/str a float de forma segura."""

    if v is None:

        return 0.0

    try:

        return float(v)

    except Exception:

        return 0.0





def _parse_date(date_str: Optional[str]) -> Optional[date]:

    """Convierte string 'YYYY-MM-DD' a date; si falla retorna None."""

    if not date_str:

        return None

    try:

        return datetime.strptime(date_str, "%Y-%m-%d").date()

    except Exception:

        return None





def _parse_int(value: Optional[str], default: int, min_value: Optional[int] = None) -> int:

    """Parse int seguro, con default y mínimo."""

    try:

        v = int(value) if value is not None else default

    except ValueError:

        v = default

    if min_value is not None:

        v = max(v, min_value)

    return v





def _safe_div(a: float, b: float) -> float:

    """División segura."""

    return (a / b) if b else 0.0





def _money(v) -> str:

    """Formato moneda."""

    return f"${_to_float(v):,.2f}"





def _sanitize_filename(name: str) -> str:

    """Limpia el título para filename."""

    keep = []

    for ch in (name or "reporte"):

        if ch.isalnum() or ch in ("_", "-", " "):

            keep.append(ch)

    cleaned = "".join(keep).strip().replace(" ", "_")

    return cleaned or "reporte"





# -------------------------------------------------------------------

# Helpers: Queries reutilizables

# -------------------------------------------------------------------



def _q_ventas_resumen_por_fecha(fecha: date) -> Tuple[int, float]:

    """Cantidad y total ventas completadas para una fecha."""

    row = db.session.query(

        func.count(Venta.id),

        func.coalesce(func.sum(Venta.total), Decimal("0"))

    ).filter(

        Venta.fecha_venta == fecha,

        Venta.estado == "completada"

    ).first()

    return int(row[0] or 0), _to_float(row[1])





def _q_ventas_resumen_desde(desde: date) -> Tuple[int, float]:

    """Cantidad y total ventas completadas desde una fecha (inclusive)."""

    row = db.session.query(

        func.count(Venta.id),

        func.coalesce(func.sum(Venta.total), Decimal("0"))

    ).filter(

        Venta.fecha_venta >= desde,

        Venta.estado == "completada"

    ).first()

    return int(row[0] or 0), _to_float(row[1])





def _q_ventas_por_dia(desde: date, hasta: date):

    """Ventas agrupadas por día."""

    return db.session.query(

        Venta.fecha_venta,

        func.count(Venta.id).label("cantidad_ventas"),

        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total_ventas"),

        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),

        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),

        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento")

    ).filter(

        Venta.fecha_venta.between(desde, hasta),

        Venta.estado == "completada"

    ).group_by(

        Venta.fecha_venta

    ).order_by(

        Venta.fecha_venta.desc()

    ).all()





def _q_ventas_por_mes(anio: int):

    """Ventas agrupadas por mes del año."""

    return db.session.query(

        extract('month', Venta.fecha_venta).label('mes'),

        func.count(Venta.id).label("cantidad_ventas"),

        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total_ventas"),

        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),

        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),

        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento")

    ).filter(

        extract('year', Venta.fecha_venta) == anio,

        Venta.estado == "completada"

    ).group_by(

        extract('month', Venta.fecha_venta)

    ).order_by(

        extract('month', Venta.fecha_venta)

    ).all()





def _q_ventas_por_anio(desde: int, hasta: int):

    """Ventas agrupadas por año."""

    return db.session.query(

        extract('year', Venta.fecha_venta).label('anio'),

        func.count(Venta.id).label("cantidad_ventas"),

        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total_ventas")

    ).filter(

        extract('year', Venta.fecha_venta).between(desde, hasta),

        Venta.estado == "completada"

    ).group_by(

        extract('year', Venta.fecha_venta)

    ).order_by(

        extract('year', Venta.fecha_venta).desc()

    ).all()





# -------------------------------------------------------------------

# Helpers: ReportLab (tablas / documento)

# -------------------------------------------------------------------



def _pdf_doc_landscape(buffer: BytesIO) -> SimpleDocTemplate:

    return SimpleDocTemplate(

        buffer,

        pagesize=landscape(letter),

        rightMargin=0.5 * inch,

        leftMargin=0.5 * inch,

        topMargin=0.5 * inch,

        bottomMargin=0.5 * inch

    )





def _pdf_doc_portrait(buffer: BytesIO) -> SimpleDocTemplate:

    return SimpleDocTemplate(

        buffer,

        pagesize=letter,

        rightMargin=0.5 * inch,

        leftMargin=0.5 * inch,

        topMargin=0.5 * inch,

        bottomMargin=0.5 * inch

    )





def _pdf_title(elements, titulo: str, subtitle: Optional[str] = None):

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(

        "CustomTitle",

        parent=styles["Title"],

        fontSize=16,

        spaceAfter=6,

        alignment=TA_CENTER

    )

    elements.append(Paragraph(titulo, title_style))

    if subtitle:

        elements.append(Paragraph(subtitle, styles["Heading3"]))

    elements.append(Paragraph(

        f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",

        styles["Normal"]

    ))

    elements.append(Spacer(1, 16))





def _pdf_table(data, col_widths, header_bg=colors.grey, body_bg=colors.beige, font_size=9, grid_color=colors.grey):

    t = Table(data, colWidths=col_widths, repeatRows=1)

    t.setStyle(TableStyle([

        ("BACKGROUND", (0, 0), (-1, 0), header_bg),

        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),

        ("ALIGN", (0, 0), (-1, -1), "CENTER"),

        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),

        ("FONTSIZE", (0, 0), (-1, 0), font_size),

        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),

        ("BACKGROUND", (0, 1), (-1, -1), body_bg),

        ("GRID", (0, 0), (-1, -1), 0.5, grid_color),

    ]))

    return t





# -------------------------------------------------------------------

# ENDPOINT: Dashboard

# -------------------------------------------------------------------



@bp.get("/dashboard")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def dashboard():

    """

    Retorna resumen general:

    - Ventas hoy / ayer / mes actual

    - Inventario: bajo stock y sin stock

    - Clientes: total y con crédito

    """

    hoy = date.today()

    ayer = hoy - timedelta(days=1)

    inicio_mes = hoy.replace(day=1)



    cant_hoy, total_hoy = _q_ventas_resumen_por_fecha(hoy)

    cant_ayer, total_ayer = _q_ventas_resumen_por_fecha(ayer)

    cant_mes, total_mes = _q_ventas_resumen_desde(inicio_mes)



    bajo_stock = Producto.query.filter(

        Producto.activo == True,

        Producto.controla_stock == True,

        Producto.stock_actual > 0,

        Producto.stock_actual <= Producto.stock_minimo

    ).count()



    sin_stock = Producto.query.filter(

        Producto.activo == True,

        Producto.controla_stock == True,

        Producto.stock_actual == 0

    ).count()



    clientes_total = Cliente.query.filter_by(activo=True).count()



    clientes_con_credito = Cliente.query.filter(

        Cliente.activo == True,

        Cliente.saldo_pendiente > 0

    ).count()



    return jsonify({

        "fecha": hoy.isoformat(),

        "ventas": {

            "hoy": {"cantidad": cant_hoy, "total": total_hoy},

            "ayer": {"cantidad": cant_ayer, "total": total_ayer},

            "mes": {"cantidad": cant_mes, "total": total_mes},

        },

        "inventario": {

            "bajo_stock": bajo_stock,

            "sin_stock": sin_stock

        },

        "clientes": {

            "total": clientes_total,

            "con_credito": clientes_con_credito

        }

    }), 200





# -------------------------------------------------------------------

# ENDPOINT: Reporte por día

# -------------------------------------------------------------------



@bp.get("/por-dia")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def reporte_por_dia():

    """

    Retorna ventas agrupadas por día.

    Filtros:

    1) desde=YYYY-MM-DD & hasta=YYYY-MM-DD

    2) limit=N  (últimos N días)



    Devuelve:

    - filtro: desde/hasta/dias

    - resumen: total_ventas, total_monto, promedio_diario, dias_con_ventas

    - dias: arreglo con cada día

    """

    desde_str = request.args.get("desde")

    hasta_str = request.args.get("hasta")

    limit_str = request.args.get("limit", "30")



    hoy = date.today()



    if desde_str and hasta_str:

        desde = _parse_date(desde_str)

        hasta = _parse_date(hasta_str)



        if not desde or not hasta:

            return jsonify({"error": "Formato de fecha inválido. Use YYYY-MM-DD"}), 400

        if desde > hasta:

            return jsonify({"error": "Fecha 'desde' no puede ser mayor que 'hasta'"}), 400

    else:

        limit = _parse_int(limit_str, 30, min_value=1)

        hasta = hoy

        desde = hoy - timedelta(days=limit - 1)



    resultados = _q_ventas_por_dia(desde, hasta)



    dias = []

    for res in resultados:

        total_res = _to_float(res.total_ventas)

        cant_res = int(res.cantidad_ventas or 0)



        dias.append({

            "fecha": res.fecha_venta.isoformat(),

            "ventas": {

                "cantidad": cant_res,

                "total": total_res,

                "subtotal": _to_float(res.subtotal),

                "impuestos": _to_float(res.impuestos),

                "descuento": _to_float(res.descuento),

                "promedio": _safe_div(total_res, cant_res)

            }

        })



    total_ventas = sum(d["ventas"]["cantidad"] for d in dias)

    total_monto = sum(d["ventas"]["total"] for d in dias)



    return jsonify({

        "filtro": {

            "desde": desde.isoformat(),

            "hasta": hasta.isoformat(),

            "dias": (hasta - desde).days + 1

        },

        "resumen": {

            "total_ventas": total_ventas,

            "total_monto": total_monto,

            "promedio_diario": _safe_div(total_monto, len(dias)),

            "dias_con_ventas": len(dias)

        },

        "dias": dias

    }), 200





# -------------------------------------------------------------------

# ENDPOINT: Reporte mensual

# -------------------------------------------------------------------



@bp.get("/por-mes")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def reporte_por_mes():

    """

    Retorna ventas agrupadas por mes para un año específico.

    Parámetro: anio=YYYY

    """

    anio_str = request.args.get("anio")

    if not anio_str:

        return jsonify({"error": "Parámetro 'anio' requerido (YYYY)"}), 400



    try:

        anio = int(anio_str)

        if anio < 2000 or anio > 2100:

            return jsonify({"error": "Año fuera de rango (2000-2100)"}), 400

    except ValueError:

        return jsonify({"error": "Año debe ser numérico"}), 400



    resultados = _q_ventas_por_mes(anio)



    meses_completos = []

    for mes_num in range(1, 13):

        mes_data = next((r for r in resultados if int(r.mes) == mes_num), None)

        if mes_data:

            meses_completos.append({

                "mes": int(mes_data.mes),

                "cantidad": int(mes_data.cantidad_ventas or 0),

                "total": _to_float(mes_data.total_ventas),

                "subtotal": _to_float(mes_data.subtotal),

                "impuestos": _to_float(mes_data.impuestos),

                "descuento": _to_float(mes_data.descuento)

            })

        else:

            meses_completos.append({

                "mes": mes_num,

                "cantidad": 0,

                "total": 0.0,

                "subtotal": 0.0,

                "impuestos": 0.0,

                "descuento": 0.0

            })



    meses_con_ventas = [m for m in meses_completos if m["cantidad"] > 0]

    total_ventas = sum(m["cantidad"] for m in meses_completos)

    total_monto = sum(m["total"] for m in meses_completos)



    return jsonify({

        "anio": anio,

        "resumen": {

            "total_ventas": total_ventas,

            "total_monto": total_monto,

            "promedio_mensual": _safe_div(total_monto, len(meses_con_ventas))

        },

        "meses": meses_completos

    }), 200





# -------------------------------------------------------------------

# ENDPOINT: Reporte anual

# -------------------------------------------------------------------



@bp.get("/por-anio")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def reporte_por_anio():

    """

    Retorna ventas agrupadas por año.

    Filtros:

    1) desde=YYYY & hasta=YYYY

    2) limit=N  (últimos N años)

    """

    desde_str = request.args.get("desde")

    hasta_str = request.args.get("hasta")

    limit_str = request.args.get("limit", "5")



    if desde_str and hasta_str:

        try:

            desde = int(desde_str)

            hasta = int(hasta_str)

            if desde > hasta:

                return jsonify({"error": "Año 'desde' no puede ser mayor que 'hasta'"}), 400

        except ValueError:

            return jsonify({"error": "Años deben ser numéricos"}), 400

    else:

        limit = _parse_int(limit_str, 5, min_value=1)

        hasta = date.today().year

        desde = hasta - limit + 1



    resultados = _q_ventas_por_anio(desde, hasta)



    anios = [{

        "anio": int(r.anio),

        "cantidad": int(r.cantidad_ventas or 0),

        "total": _to_float(r.total_ventas)

    } for r in resultados]



    anios.sort(key=lambda x: x["anio"], reverse=True)



    return jsonify({

        "resumen": {

            "total_ventas": sum(a["cantidad"] for a in anios),

            "total_monto": sum(a["total"] for a in anios),

            "anios": len(anios)

        },

        "anios": anios

    }), 200





# -------------------------------------------------------------------

# ENDPOINT: Detalle completo de un día

# -------------------------------------------------------------------



@bp.get("/detalle-dia/<string:fecha>")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def detalle_dia(fecha: str):

    """

    Retorna detalle de todas las ventas de una fecha:

    - resumen del día

    - métodos de pago

    - productos más vendidos

    - lista de ventas con items

    """

    fecha_obj = _parse_date(fecha)

    if not fecha_obj:

        return jsonify({"error": "Formato de fecha inválido. Use YYYY-MM-DD"}), 400



    ventas = (

        Venta.query.options(

            selectinload(Venta.detalles).selectinload(DetalleVenta.producto),

            selectinload(Venta.cliente),

            selectinload(Venta.usuario),

        )

        .filter(Venta.fecha_venta == fecha_obj, Venta.estado == "completada")

        .order_by(Venta.created_at.desc())

        .all()

    )



    totales = db.session.query(

        func.count(Venta.id).label("cantidad"),

        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total"),

        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),

        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),

        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento"),

        func.coalesce(func.sum(Venta.monto_pagado), Decimal("0")).label("pagado"),

        func.coalesce(func.sum(Venta.cambio), Decimal("0")).label("cambio")

    ).filter(

        Venta.fecha_venta == fecha_obj,

        Venta.estado == "completada"

    ).first()



    metodos_query = db.session.query(

        Venta.tipo_pago,

        func.count(Venta.id).label("cantidad"),

        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total")

    ).filter(

        Venta.fecha_venta == fecha_obj,

        Venta.estado == "completada"

    ).group_by(Venta.tipo_pago).all()



    metodos_pago = [{

        "metodo": m.tipo_pago,

        "cantidad": int(m.cantidad or 0),

        "total": _to_float(m.total)

    } for m in metodos_query]



    # ✅ Productos más vendidos (sin N+1)

    productos_query = db.session.query(

        DetalleVenta.producto_id,

        Producto.nombre.label("producto_nombre"),

        Producto.codigo.label("producto_codigo"),

        func.coalesce(func.sum(DetalleVenta.cantidad), 0).label("cantidad_vendida"),

        func.coalesce(func.sum(DetalleVenta.subtotal), Decimal("0")).label("total_vendido")

    ).join(Producto, Producto.id == DetalleVenta.producto_id) \

     .join(Venta, Venta.id == DetalleVenta.venta_id) \

     .filter(

        Venta.fecha_venta == fecha_obj,

        Venta.estado == "completada"

    ).group_by(

        DetalleVenta.producto_id, Producto.nombre, Producto.codigo

    ).order_by(

        func.sum(DetalleVenta.cantidad).desc()

    ).limit(10).all()



    productos_mas_vendidos = [{

        "producto_id": int(p.producto_id),

        "producto_nombre": p.producto_nombre,

        "producto_codigo": p.producto_codigo,

        "cantidad_vendida": int(p.cantidad_vendida or 0),

        "total_vendido": _to_float(p.total_vendido)

    } for p in productos_query]



    ventas_detalle = []

    for v in ventas:

        ventas_detalle.append({

            "id": v.id,

            "numero": f"V-{v.id:06d}",

            "cliente": v.cliente.nombre_completo if v.cliente else "Consumidor Final",

            "usuario": v.usuario.nombre_completo if v.usuario else None,

            "total": _to_float(v.total),

            "subtotal": _to_float(v.subtotal),

            "impuestos": _to_float(v.impuestos),

            "descuento": _to_float(v.descuento),

            "tipo_pago": v.tipo_pago,

            "estado": v.estado,

            "hora": v.created_at.strftime("%H:%M:%S") if v.created_at else None,

            "items": [{

                "producto": d.producto.nombre if d.producto else None,

                "cantidad": int(d.cantidad or 0),

                "precio_unitario": _to_float(d.precio_unitario),

                "subtotal": _to_float(d.subtotal)

            } for d in (v.detalles or [])]

        })



    return jsonify({

        "fecha": fecha_obj.isoformat(),

        "resumen": {

            "cantidad_ventas": int(totales.cantidad or 0),

            "total_ventas": _to_float(totales.total),

            "subtotal": _to_float(totales.subtotal),

            "impuestos": _to_float(totales.impuestos),

            "descuento": _to_float(totales.descuento),

            "monto_pagado": _to_float(totales.pagado),

            "cambio": _to_float(totales.cambio)

        },

        "metodos_pago": metodos_pago,

        "productos_mas_vendidos": productos_mas_vendidos,

        "ventas": ventas_detalle

    }), 200





# -------------------------------------------------------------------

# ENDPOINT: Exportar PDF

# -------------------------------------------------------------------



@bp.get("/exportar-pdf")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def exportar_pdf():

    """

    Exporta PDF con opciones:



    Parámetros:

    - tipo: diario | detalle | resumen | mensual | anual

    - fecha: YYYY-MM-DD (si tipo=detalle)

    - desde/hasta: YYYY-MM-DD (si tipo=diario)

    - anio: YYYY (si tipo=mensual)

    - desde_anio/hasta_anio: YYYY (si tipo=anual)

    - limit: N (si tipo=anual)

    - titulo: string opcional

    - inline=1: abre en navegador (Ctrl+P)

    """

    tipo = request.args.get("tipo", "resumen").lower().strip()

    fecha = request.args.get("fecha")

    desde = request.args.get("desde")

    hasta = request.args.get("hasta")

    anio = request.args.get("anio")

    desde_anio = request.args.get("desde_anio")

    hasta_anio = request.args.get("hasta_anio")

    limit = request.args.get("limit")

    titulo = request.args.get("titulo", "Reporte de Ventas")



    buffer = BytesIO()



    # Validación mínima (no queremos PDFs vacíos por mala request)

    try:

        if tipo == "detalle":

            if not fecha:

                return jsonify({"error": "Falta parámetro 'fecha' para tipo=detalle"}), 400

            generar_pdf_detalle_dia(buffer, fecha, titulo)



        elif tipo == "diario":

            if not (desde and hasta):

                return jsonify({"error": "Faltan parámetros 'desde' y 'hasta' para tipo=diario"}), 400

            generar_pdf_por_dia(buffer, desde, hasta, titulo)



        elif tipo == "mensual":

            if not anio:

                return jsonify({"error": "Falta parámetro 'anio' para tipo=mensual"}), 400

            generar_pdf_mensual(buffer, anio, titulo)



        elif tipo == "anual":

            generar_pdf_anual(buffer, desde_anio, hasta_anio, limit, titulo)



        else:

            generar_pdf_resumen(buffer, titulo)



    except ValueError as e:

        return jsonify({"error": str(e)}), 400



    buffer.seek(0)



    inline = request.args.get("inline", "0") == "1"

    disposition = "inline" if inline else "attachment"



    safe_title = _sanitize_filename(titulo)

    filename = f"{safe_title}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"



    resp = make_response(buffer.getvalue())

    resp.headers["Content-Type"] = "application/pdf"

    resp.headers["Content-Disposition"] = f'{disposition}; filename="{filename}"'

    return resp





# -------------------------------------------------------------------

# PDF: Resumen (dashboard)

# -------------------------------------------------------------------



def generar_pdf_resumen(buffer: BytesIO, titulo: str):

    doc = _pdf_doc_landscape(buffer)



    hoy = date.today()

    ayer = hoy - timedelta(days=1)

    inicio_mes = hoy.replace(day=1)



    cant_hoy, total_hoy = _q_ventas_resumen_por_fecha(hoy)

    cant_ayer, total_ayer = _q_ventas_resumen_por_fecha(ayer)

    cant_mes, total_mes = _q_ventas_resumen_desde(inicio_mes)



    bajo_stock = Producto.query.filter(

        Producto.activo == True,

        Producto.controla_stock == True,

        Producto.stock_actual > 0,

        Producto.stock_actual <= Producto.stock_minimo

    ).count()



    sin_stock = Producto.query.filter(

        Producto.activo == True,

        Producto.controla_stock == True,

        Producto.stock_actual == 0

    ).count()



    clientes_total = Cliente.query.filter_by(activo=True).count()

    clientes_con_credito = Cliente.query.filter(

        Cliente.activo == True,

        Cliente.saldo_pendiente > 0

    ).count()



    styles = getSampleStyleSheet()

    heading_style = ParagraphStyle("CustomHeading", parent=styles["Heading2"], fontSize=12, spaceAfter=6)



    elements = []

    _pdf_title(elements, titulo)



    elements.append(Paragraph("VENTAS", heading_style))



    ventas_data = [

        ["Período", "Cantidad Ventas", "Total Ventas", "Promedio por Venta"],

        ["Hoy", cant_hoy, _money(total_hoy), _money(_safe_div(total_hoy, cant_hoy))],

        ["Ayer", cant_ayer, _money(total_ayer), _money(_safe_div(total_ayer, cant_ayer))],

        ["Mes Actual", cant_mes, _money(total_mes), _money(_safe_div(total_mes, cant_mes))],

    ]



    ventas_table = _pdf_table(

        ventas_data,

        col_widths=[2 * inch, 1.7 * inch, 2 * inch, 2 * inch],

        header_bg=colors.darkblue,

        body_bg=colors.beige,

        font_size=10,

        grid_color=colors.black

    )



    elements.append(ventas_table)

    elements.append(Spacer(1, 16))



    elements.append(Paragraph("INVENTARIO Y CLIENTES", heading_style))



    otros_data = [

        ["Ítem", "Cantidad"],

        ["Productos bajo stock", bajo_stock],

        ["Productos sin stock", sin_stock],

        ["Clientes activos", clientes_total],

        ["Clientes con crédito", clientes_con_credito],

    ]



    otros_table = _pdf_table(

        otros_data,

        col_widths=[3.5 * inch, 2 * inch],

        header_bg=colors.darkgreen,

        body_bg=colors.whitesmoke,

        font_size=10,

        grid_color=colors.black

    )



    elements.append(otros_table)

    elements.append(Spacer(1, 16))



    elements.append(Paragraph("Sistema de Ventas e Inventario", styles["Normal"]))

    elements.append(Paragraph("Reporte generado automáticamente", styles["Italic"]))



    doc.build(elements)

    return buffer





# -------------------------------------------------------------------

# PDF: Diario (desde/hasta)

# -------------------------------------------------------------------



def generar_pdf_por_dia(buffer: BytesIO, desde: str, hasta: str, titulo: str):

    desde_date = _parse_date(desde)

    hasta_date = _parse_date(hasta)



    if not desde_date or not hasta_date:

        raise ValueError("Fechas inválidas (use YYYY-MM-DD)")

    if desde_date > hasta_date:

        raise ValueError("Fecha 'desde' no puede ser mayor que 'hasta'")



    resultados = _q_ventas_por_dia(desde_date, hasta_date)



    doc = _pdf_doc_landscape(buffer)

    styles = getSampleStyleSheet()



    elements = []

    _pdf_title(elements, titulo, subtitle=f"Período: {desde_date.strftime('%d/%m/%Y')} - {hasta_date.strftime('%d/%m/%Y')}")



    total_ventas = sum(int(r.cantidad_ventas or 0) for r in resultados)

    total_monto = sum(_to_float(r.total_ventas) for r in resultados)



    resumen_data = [

        ["Días con Ventas", "Total Ventas", "Monto Total", "Promedio Diario"],

        [len(resultados), total_ventas, _money(total_monto), _money(_safe_div(total_monto, len(resultados)))]

    ]



    resumen_table = _pdf_table(

        resumen_data,

        col_widths=[2 * inch, 2 * inch, 2.5 * inch, 2.5 * inch],

        header_bg=colors.darkblue,

        body_bg=colors.lightblue,

        font_size=11,

        grid_color=colors.black

    )



    elements.append(resumen_table)

    elements.append(Spacer(1, 16))



    if resultados:

        elements.append(Paragraph("DETALLE POR DÍA", styles["Heading2"]))



        headers = ["Fecha", "Ventas", "Total", "Subtotal", "Impuestos", "Descuento", "Prom/Venta"]

        table_data = [headers]



        for res in resultados:

            cant = int(res.cantidad_ventas or 0)

            total = _to_float(res.total_ventas)

            promedio = _safe_div(total, cant)



            table_data.append([

                res.fecha_venta.strftime("%d/%m/%Y"),

                cant,

                _money(total),

                _money(res.subtotal),

                _money(res.impuestos),

                _money(res.descuento),

                _money(promedio)

            ])



        col_widths = [1.2 * inch, 0.8 * inch, 1.2 * inch, 1.2 * inch, 1 * inch, 1 * inch, 1.2 * inch]

        main_table = _pdf_table(table_data, col_widths=col_widths, header_bg=colors.grey, body_bg=colors.beige)



        elements.append(main_table)

    else:

        elements.append(Paragraph("No hay ventas en el período seleccionado", styles["Heading3"]))



    elements.append(Spacer(1, 16))

    elements.append(Paragraph("Fin del reporte", styles["Italic"]))



    doc.build(elements)

    return buffer





# -------------------------------------------------------------------

# PDF: Detalle de un día específico

# -------------------------------------------------------------------



def generar_pdf_detalle_dia(buffer: BytesIO, fecha_str: str, titulo: str):

    fecha = _parse_date(fecha_str)

    if not fecha:

        raise ValueError("Fecha inválida (use YYYY-MM-DD)")



    ventas = (

        Venta.query.options(

            selectinload(Venta.detalles).selectinload(DetalleVenta.producto),

            selectinload(Venta.cliente),

            selectinload(Venta.usuario),

        )

        .filter(Venta.fecha_venta == fecha, Venta.estado == "completada")

        .order_by(Venta.created_at.desc())

        .all()

    )



    totales = db.session.query(

        func.count(Venta.id).label("cantidad"),

        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total"),

        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),

        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),

        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento")

    ).filter(

        Venta.fecha_venta == fecha,

        Venta.estado == "completada"

    ).first()



    metodos_query = db.session.query(

        Venta.tipo_pago,

        func.count(Venta.id).label("cantidad"),

        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total")

    ).filter(

        Venta.fecha_venta == fecha,

        Venta.estado == "completada"

    ).group_by(Venta.tipo_pago).all()



    doc = _pdf_doc_portrait(buffer)

    styles = getSampleStyleSheet()



    elements = []

    _pdf_title(elements, titulo, subtitle=f"Fecha: {fecha.strftime('%Y-%m-%d')}")



    resumen_data = [

        ["Total Ventas", "Monto Total", "Subtotal", "Impuestos", "Descuento"],

        [

            int(totales.cantidad or 0),

            _money(totales.total),

            _money(totales.subtotal),

            _money(totales.impuestos),

            _money(totales.descuento),

        ]

    ]



    resumen_table = _pdf_table(

        resumen_data,

        col_widths=[1.2 * inch, 1.5 * inch, 1.5 * inch, 1.2 * inch, 1.2 * inch],

        header_bg=colors.darkgreen,

        body_bg=colors.lightgreen,

        font_size=10,

        grid_color=colors.black

    )

    elements.append(resumen_table)

    elements.append(Spacer(1, 12))



    if metodos_query:

        elements.append(Paragraph("MÉTODOS DE PAGO", styles["Heading2"]))



        metodos_data = [["Método", "Cantidad", "Total", "%"]]

        total_dia = _to_float(totales.total)



        for m in metodos_query:

            m_total = _to_float(m.total)

            porcentaje = (m_total / total_dia * 100) if total_dia > 0 else 0

            metodos_data.append([

                (m.tipo_pago or "").upper(),

                int(m.cantidad or 0),

                _money(m_total),

                f"{porcentaje:.1f}%"

            ])



        metodos_table = _pdf_table(

            metodos_data,

            col_widths=[1.5 * inch, 1 * inch, 1.5 * inch, 1 * inch],

            header_bg=colors.grey,

            body_bg=colors.whitesmoke,

            font_size=10

        )

        elements.append(metodos_table)

        elements.append(Spacer(1, 12))



    if ventas:

        elements.append(Paragraph(f"VENTAS DEL DÍA ({len(ventas)})", styles["Heading2"]))

        elements.append(Spacer(1, 6))



        for i, venta in enumerate(ventas, 1):

            venta_header = f"Venta #{venta.id} - {venta.created_at.strftime('%H:%M:%S') if venta.created_at else ''}"

            elements.append(Paragraph(venta_header, styles["Heading3"]))



            info_data = [

                ["Cliente", venta.cliente.nombre_completo if venta.cliente else "Consumidor Final"],

                ["Usuario", venta.usuario.nombre_completo if venta.usuario else ""],

                ["Total", _money(venta.total)],

                ["Método", (venta.tipo_pago or "").upper()],

            ]



            info_table = Table(info_data, colWidths=[1.5 * inch, 4 * inch])

            info_table.setStyle(TableStyle([

                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),

                ("ALIGN", (0, 0), (0, -1), "LEFT"),

                ("ALIGN", (1, 0), (1, -1), "LEFT"),

                ("BACKGROUND", (0, 0), (-1, -1), colors.whitesmoke),

            ]))

            elements.append(info_table)

            elements.append(Spacer(1, 6))



            if venta.detalles:

                items_data = [["Producto", "Cant", "Precio", "Subtotal"]]

                for d in venta.detalles:

                    items_data.append([

                        d.producto.nombre if d.producto else "N/A",

                        int(d.cantidad or 0),

                        _money(d.precio_unitario),

                        _money(d.subtotal),

                    ])



                items_data.append(["TOTAL", "", "", _money(venta.total)])



                items_table = Table(items_data, colWidths=[3 * inch, 0.6 * inch, 1 * inch, 1.2 * inch])

                items_table.setStyle(TableStyle([

                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),

                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),

                    ("ALIGN", (1, 0), (-1, -1), "RIGHT"),

                    ("GRID", (0, 0), (-1, -2), 0.5, colors.grey),

                    ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),

                    ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),

                    ("BACKGROUND", (0, -1), (-1, -1), colors.lightblue),

                ]))

                elements.append(items_table)



            elements.append(Spacer(1, 10))



            if i % 3 == 0 and i < len(ventas):

                elements.append(PageBreak())



    else:

        elements.append(Paragraph("No hay ventas registradas para este día", styles["Heading3"]))



    elements.append(Spacer(1, 16))

    elements.append(Paragraph("Fin del reporte", styles["Italic"]))



    doc.build(elements)

    return buffer





# -------------------------------------------------------------------

# PDF: Mensual (por año)

# -------------------------------------------------------------------



def generar_pdf_mensual(buffer: BytesIO, anio_str: str, titulo: str):

    try:

        anio = int(anio_str)

    except ValueError:

        raise ValueError("Año inválido")



    resultados = _q_ventas_por_mes(anio)



    meses_nombres = ["Ene", "Feb", "Mar", "Abr", "May", "Jun",

                     "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]



    meses_data = []

    for mes_num in range(1, 13):

        mes_result = next((r for r in resultados if int(r.mes) == mes_num), None)

        if mes_result:

            meses_data.append({

                "mes": mes_num,

                "nombre": meses_nombres[mes_num - 1],

                "cantidad": int(mes_result.cantidad_ventas or 0),

                "total": _to_float(mes_result.total_ventas),

                "subtotal": _to_float(mes_result.subtotal),

                "impuestos": _to_float(mes_result.impuestos),

                "descuento": _to_float(mes_result.descuento)

            })

        else:

            meses_data.append({

                "mes": mes_num,

                "nombre": meses_nombres[mes_num - 1],

                "cantidad": 0,

                "total": 0.0,

                "subtotal": 0.0,

                "impuestos": 0.0,

                "descuento": 0.0

            })



    doc = _pdf_doc_landscape(buffer)

    styles = getSampleStyleSheet()



    elements = []

    _pdf_title(elements, titulo, subtitle=f"Año: {anio}")



    total_ventas = sum(m["cantidad"] for m in meses_data)

    total_monto = sum(m["total"] for m in meses_data)

    meses_con_ventas = [m for m in meses_data if m["cantidad"] > 0]



    resumen_data = [

        ["Año", "Meses con Ventas", "Total Ventas", "Monto Total", "Promedio Mensual"],

        [

            anio,

            len(meses_con_ventas),

            total_ventas,

            _money(total_monto),

            _money(_safe_div(total_monto, len(meses_con_ventas)))

        ]

    ]



    resumen_table = _pdf_table(

        resumen_data,

        col_widths=[1.5 * inch, 1.5 * inch, 1.5 * inch, 2 * inch, 2 * inch],

        header_bg=colors.darkblue,

        body_bg=colors.lightblue,

        font_size=10,

        grid_color=colors.black

    )



    elements.append(resumen_table)

    elements.append(Spacer(1, 16))



    elements.append(Paragraph("DETALLE POR MES", styles["Heading2"]))



    headers = ["Mes", "Ventas", "Total", "Subtotal", "Impuestos", "Descuento", "Prom/Venta"]

    table_data = [headers]



    for mes in meses_data:

        cant = mes["cantidad"]

        total = mes["total"]

        table_data.append([

            mes["nombre"],

            cant,

            _money(total),

            _money(mes["subtotal"]),

            _money(mes["impuestos"]),

            _money(mes["descuento"]),

            _money(_safe_div(total, cant))

        ])



    # Totales

    table_data.append([

        "TOTAL AÑO",

        total_ventas,

        _money(total_monto),

        _money(sum(m["subtotal"] for m in meses_data)),

        _money(sum(m["impuestos"] for m in meses_data)),

        _money(sum(m["descuento"] for m in meses_data)),

        _money(_safe_div(total_monto, total_ventas))

    ])



    col_widths = [1 * inch, 0.8 * inch, 1.2 * inch, 1.2 * inch, 1 * inch, 1 * inch, 1.2 * inch]

    main_table = Table(table_data, colWidths=col_widths, repeatRows=1)



    main_table.setStyle(TableStyle([

        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),

        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),

        ("ALIGN", (0, 0), (-1, -1), "CENTER"),

        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),

        ("FONTSIZE", (0, 0), (-1, 0), 9),

        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),

        ("BACKGROUND", (0, 1), (-1, -2), colors.beige),

        ("GRID", (0, 0), (-1, -2), 0.5, colors.grey),

        ("BACKGROUND", (0, -1), (-1, -1), colors.lightgreen),

        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),

        ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),

    ]))



    elements.append(main_table)

    elements.append(Spacer(1, 16))

    elements.append(Paragraph(f"Reporte anual {anio} - Sistema de Ventas", styles["Italic"]))



    doc.build(elements)

    return buffer





# -------------------------------------------------------------------

# PDF: Anual (por rango de años)

# -------------------------------------------------------------------



def generar_pdf_anual(buffer: BytesIO, desde_anio_str: Optional[str], hasta_anio_str: Optional[str], limit_str: Optional[str], titulo: str):

    if desde_anio_str and hasta_anio_str:

        try:

            desde = int(desde_anio_str)

            hasta = int(hasta_anio_str)

            if desde > hasta:

                raise ValueError("Año 'desde' no puede ser mayor que 'hasta'")

        except ValueError as e:

            raise ValueError(f"Años inválidos: {e}")

    else:

        limit = _parse_int(limit_str, 5, min_value=1)

        hasta = date.today().year

        desde = hasta - limit + 1



    resultados = _q_ventas_por_anio(desde, hasta)



    anios_data = [{

        "anio": int(r.anio),

        "cantidad": int(r.cantidad_ventas or 0),

        "total": _to_float(r.total_ventas)

    } for r in resultados]



    anios_data.sort(key=lambda x: x["anio"], reverse=True)



    doc = _pdf_doc_landscape(buffer)

    styles = getSampleStyleSheet()



    elements = []

    subtitle = f"Período: {desde} - {hasta}" if (desde_anio_str and hasta_anio_str) else f"Últimos {len(anios_data)} años"

    _pdf_title(elements, titulo, subtitle=subtitle)



    total_ventas = sum(a["cantidad"] for a in anios_data)

    total_monto = sum(a["total"] for a in anios_data)



    resumen_data = [

        ["Años", "Total Ventas", "Monto Total", "Promedio Anual", "Promedio por Venta"],

        [

            len(anios_data),

            total_ventas,

            _money(total_monto),

            _money(_safe_div(total_monto, len(anios_data))),

            _money(_safe_div(total_monto, total_ventas)),

        ]

    ]



    resumen_table = _pdf_table(

        resumen_data,

        col_widths=[1.2 * inch, 1.5 * inch, 2 * inch, 1.8 * inch, 1.8 * inch],

        header_bg=colors.darkgreen,

        body_bg=colors.lightgreen,

        font_size=10,

        grid_color=colors.black

    )

    elements.append(resumen_table)

    elements.append(Spacer(1, 16))



    if anios_data:

        elements.append(Paragraph("DETALLE POR AÑO", styles["Heading2"]))



        headers = ["Año", "Ventas", "Total", "Promedio por Venta", "Crecimiento %"]

        table_data = [headers]



        growth_styles = []  # aquí guardamos estilos por fila (verde/rojo)

        for i, row in enumerate(anios_data):

            anio = row["anio"]

            cant = row["cantidad"]

            total = row["total"]

            promedio = _safe_div(total, cant)



            crecimiento = "N/A"

            if i < len(anios_data) - 1:

                prev_total = anios_data[i + 1]["total"]

                if prev_total > 0:

                    crec = ((total - prev_total) / prev_total) * 100

                    if crec > 0:

                        crecimiento = f"▲ {crec:+.1f}%"

                        growth_styles.append(("TEXTCOLOR", (4, i + 1), (4, i + 1), colors.green))

                    elif crec < 0:

                        crecimiento = f"▼ {crec:+.1f}%"

                        growth_styles.append(("TEXTCOLOR", (4, i + 1), (4, i + 1), colors.red))

                    else:

                        crecimiento = f"= {crec:+.1f}%"



            table_data.append([

                str(anio),

                cant,

                _money(total),

                _money(promedio),

                crecimiento

            ])



        col_widths = [1 * inch, 1 * inch, 1.5 * inch, 1.5 * inch, 1.5 * inch]

        main_table = Table(table_data, colWidths=col_widths, repeatRows=1)



        base_style = [

            ("BACKGROUND", (0, 0), (-1, 0), colors.grey),

            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),

            ("ALIGN", (0, 0), (-1, -1), "CENTER"),

            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),

            ("FONTSIZE", (0, 0), (-1, 0), 9),

            ("BOTTOMPADDING", (0, 0), (-1, 0), 6),

            ("BACKGROUND", (0, 1), (-1, -1), colors.beige),

            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),

        ]

        base_style.extend(growth_styles)  # ✅ crecimiento coloreado sin lambdas



        main_table.setStyle(TableStyle(base_style))

        elements.append(main_table)

    else:

        elements.append(Paragraph("No hay ventas en el período seleccionado", styles["Heading3"]))



    elements.append(Spacer(1, 16))

    elements.append(Paragraph("Reporte histórico - Sistema de Ventas", styles["Italic"]))



    doc.build(elements)

    return buffer

```

### `app/api/reportes/pdf.py`

- Tamaño: `16723` bytes

- Modificado: `2026-01-19 17:53:43`

```python

# app/reportes/pdf.py


from __future__ import annotations





from datetime import datetime, date


from typing import Any





from reportlab.lib.pagesizes import letter, landscape


from reportlab.platypus import (


    SimpleDocTemplate, Table, TableStyle,


    Paragraph, Spacer, PageBreak


)


from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle


from reportlab.lib.enums import TA_CENTER


from reportlab.lib.units import inch


from reportlab.lib import colors





from .utils import money, to_float, percent








# ---------------------------------------------------------


# PDF Helpers


# ---------------------------------------------------------





def _styles():


    styles = getSampleStyleSheet()


    title = ParagraphStyle(


        "TitleX",


        parent=styles["Title"],


        fontSize=16,


        alignment=TA_CENTER,


        spaceAfter=8,


    )


    subtitle = ParagraphStyle(


        "SubtitleX",


        parent=styles["Normal"],


        fontSize=10,


        spaceAfter=6,


    )


    section = ParagraphStyle(


        "SectionX",


        parent=styles["Heading2"],


        fontSize=12,


        spaceAfter=6,


    )


    return styles, title, subtitle, section








def _make_table(data, col_widths=None, header_bg=colors.grey, header_text=colors.whitesmoke, body_bg=colors.beige):


    t = Table(data, colWidths=col_widths, repeatRows=1)


    t.setStyle(TableStyle([


        ("BACKGROUND", (0, 0), (-1, 0), header_bg),


        ("TEXTCOLOR", (0, 0), (-1, 0), header_text),


        ("ALIGN", (0, 0), (-1, -1), "CENTER"),


        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),


        ("FONTSIZE", (0, 0), (-1, 0), 9),


        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),


        ("BACKGROUND", (0, 1), (-1, -1), body_bg),


        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),


    ]))


    return t








def _doc(buffer, horizontal: bool):


    return SimpleDocTemplate(


        buffer,


        pagesize=(landscape(letter) if horizontal else letter),


        rightMargin=0.5 * inch,


        leftMargin=0.5 * inch,


        topMargin=0.5 * inch,


        bottomMargin=0.5 * inch


    )








def _header(elements: list, titulo: str, subtitle_lines: list[str] | None = None):


    styles, title, subtitle, _ = _styles()


    elements.append(Paragraph(titulo, title))


    if subtitle_lines:


        for line in subtitle_lines:


            elements.append(Paragraph(line, subtitle))


    elements.append(Paragraph(f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}", styles["Normal"]))


    elements.append(Spacer(1, 12))








# ---------------------------------------------------------


# PDF: Resumen (Dashboard)


# ---------------------------------------------------------





def pdf_resumen(buffer, titulo: str, dashboard_data: dict[str, Any]):


    doc = _doc(buffer, horizontal=True)


    styles, _, _, section = _styles()





    hoy = dashboard_data["fecha"]


    v = dashboard_data["ventas"]


    inv = dashboard_data["inventario"]


    cli = dashboard_data["clientes"]





    elements = []


    _header(elements, titulo, [f"Fecha: {hoy}"])





    elements.append(Paragraph("VENTAS", section))


    ventas_data = [


        ["Período", "Cantidad", "Total", "Promedio/Venta"],


        ["Hoy", v["hoy"]["cantidad"], money(v["hoy"]["total"]),


         money(v["hoy"]["total"] / (v["hoy"]["cantidad"] or 1)) if v["hoy"]["cantidad"] else "$0.00"],


        ["Ayer", v["ayer"]["cantidad"], money(v["ayer"]["total"]),


         money(v["ayer"]["total"] / (v["ayer"]["cantidad"] or 1)) if v["ayer"]["cantidad"] else "$0.00"],


        ["Mes", v["mes"]["cantidad"], money(v["mes"]["total"]),


         money(v["mes"]["total"] / (v["mes"]["cantidad"] or 1)) if v["mes"]["cantidad"] else "$0.00"],


    ]


    elements.append(_make_table(ventas_data, col_widths=[2*inch, 1.3*inch, 1.7*inch, 1.7*inch]))


    elements.append(Spacer(1, 14))





    elements.append(Paragraph("INVENTARIO Y CLIENTES", section))


    otros_data = [


        ["Ítem", "Cantidad"],


        ["Productos bajo stock", inv["bajo_stock"]],


        ["Productos sin stock", inv["sin_stock"]],


        ["Clientes activos", cli["total"]],


        ["Clientes con crédito", cli["con_credito"]],


    ]


    elements.append(_make_table(otros_data, col_widths=[3.2*inch, 1.8*inch]))


    elements.append(Spacer(1, 12))





    elements.append(Paragraph("Fin del reporte", styles["Italic"]))


    doc.build(elements)


    return buffer








# ---------------------------------------------------------


# PDF: Diario (por rango)


# ---------------------------------------------------------





def pdf_por_dia(buffer, titulo: str, desde: date, hasta: date, response_data: dict[str, Any]):


    doc = _doc(buffer, horizontal=True)


    styles, _, _, section = _styles()





    resumen = response_data["resumen"]


    dias = response_data["dias"]





    elements = []


    _header(elements, titulo, [f"Período: {desde.strftime('%d/%m/%Y')} - {hasta.strftime('%d/%m/%Y')}"])





    elements.append(Paragraph("RESUMEN", section))


    resumen_data = [


        ["Días con ventas", "Total Ventas", "Monto Total", "Promedio Diario"],


        [


            resumen["dias_con_ventas"],


            resumen["total_ventas"],


            money(resumen["total_monto"]),


            money(resumen["promedio_diario"]),


        ]


    ]


    elements.append(_make_table(resumen_data, col_widths=[1.8*inch, 1.4*inch, 1.8*inch, 1.8*inch],


                                header_bg=colors.darkblue, body_bg=colors.lightblue))


    elements.append(Spacer(1, 14))





    elements.append(Paragraph("DETALLE POR DÍA", section))





    headers = ["Fecha", "Ventas", "Total", "Subtotal", "Impuestos", "Descuento", "Prom/Venta"]


    table_data = [headers]





    for d in dias:


        cant = d["ventas"]["cantidad"]


        total = d["ventas"]["total"]


        table_data.append([


            datetime.strptime(d["fecha"], "%Y-%m-%d").strftime("%d/%m/%Y"),


            cant,


            money(total),


            money(d["ventas"]["subtotal"]),


            money(d["ventas"]["impuestos"]),


            money(d["ventas"]["descuento"]),


            money(d["ventas"]["promedio"]),


        ])





    col_widths = [1.2*inch, 0.8*inch, 1.2*inch, 1.2*inch, 1.1*inch, 1.1*inch, 1.2*inch]


    elements.append(_make_table(table_data, col_widths=col_widths))


    elements.append(Spacer(1, 12))


    elements.append(Paragraph("Fin del reporte", styles["Italic"]))





    doc.build(elements)


    return buffer








# ---------------------------------------------------------


# PDF: Detalle Día


# ---------------------------------------------------------





def pdf_detalle_dia(buffer, titulo: str, fecha: date, detail_data: dict[str, Any]):


    doc = _doc(buffer, horizontal=False)


    styles, _, _, section = _styles()





    resumen = detail_data["resumen"]


    metodos = detail_data["metodos_pago"]


    ventas = detail_data["ventas"]





    elements = []


    _header(elements, titulo, [f"Fecha: {fecha.strftime('%Y-%m-%d')}"])





    elements.append(Paragraph("RESUMEN DEL DÍA", section))


    resumen_data = [


        ["Ventas", "Total", "Subtotal", "Impuestos", "Descuento"],


        [


            resumen["cantidad_ventas"],


            money(resumen["total_ventas"]),


            money(resumen["subtotal"]),


            money(resumen["impuestos"]),


            money(resumen["descuento"]),


        ]


    ]


    elements.append(_make_table(resumen_data, col_widths=[1.0*inch, 1.3*inch, 1.3*inch, 1.2*inch, 1.2*inch],


                                header_bg=colors.darkgreen, body_bg=colors.lightgreen))


    elements.append(Spacer(1, 12))





    if metodos:


        elements.append(Paragraph("MÉTODOS DE PAGO", section))


        total_dia = resumen["total_ventas"]





        metodos_data = [["Método", "Cantidad", "Total", "%"]]


        for m in metodos:


            metodos_data.append([


                (m["metodo"] or "").upper(),


                m["cantidad"],


                money(m["total"]),


                f"{percent(m['total'], total_dia):.1f}%"


            ])





        elements.append(_make_table(metodos_data, col_widths=[1.5*inch, 1.0*inch, 1.5*inch, 1.0*inch]))


        elements.append(Spacer(1, 12))





    elements.append(Paragraph(f"VENTAS ({len(ventas)})", section))


    elements.append(Spacer(1, 6))





    for i, v in enumerate(ventas, 1):


        elements.append(Paragraph(f"Venta {v['numero']} - {v.get('hora') or ''}", styles["Heading3"]))





        info_data = [


            ["Cliente", v["cliente"]],


            ["Usuario", v.get("usuario") or ""],


            ["Total", money(v["total"])],


            ["Método", (v.get("tipo_pago") or "").upper()],


        ]


        info_table = Table(info_data, colWidths=[1.3*inch, 4.8*inch])


        info_table.setStyle(TableStyle([


            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),


            ("ALIGN", (0, 0), (-1, -1), "LEFT"),


            ("BACKGROUND", (0, 0), (-1, -1), colors.whitesmoke),


            ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),


        ]))


        elements.append(info_table)


        elements.append(Spacer(1, 6))





        items = v.get("items") or []


        if items:


            items_data = [["Producto", "Cant", "Precio", "Subtotal"]]


            for it in items:


                items_data.append([


                    it.get("producto") or "N/A",


                    it.get("cantidad") or 0,


                    money(it.get("precio_unitario")),


                    money(it.get("subtotal")),


                ])


            items_data.append(["TOTAL", "", "", money(v["total"])])





            items_table = Table(items_data, colWidths=[3.1*inch, 0.7*inch, 1.0*inch, 1.2*inch])


            items_table.setStyle(TableStyle([


                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),


                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),


                ("ALIGN", (1, 0), (-1, -1), "RIGHT"),


                ("GRID", (0, 0), (-1, -2), 0.25, colors.lightgrey),


                ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),


                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),


                ("BACKGROUND", (0, -1), (-1, -1), colors.lightblue),


            ]))


            elements.append(items_table)





        elements.append(Spacer(1, 10))





        if i % 3 == 0 and i < len(ventas):


            elements.append(PageBreak())





    elements.append(Spacer(1, 10))


    elements.append(Paragraph("Fin del reporte", styles["Italic"]))





    doc.build(elements)


    return buffer








# ---------------------------------------------------------


# PDF: Mensual


# ---------------------------------------------------------





def pdf_mensual(buffer, titulo: str, anio: int, response_data: dict[str, Any]):


    doc = _doc(buffer, horizontal=True)


    styles, _, _, section = _styles()





    meses = response_data["meses"]


    resumen = response_data["resumen"]





    nombres = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]





    elements = []


    _header(elements, titulo, [f"Año: {anio}"])





    elements.append(Paragraph("RESUMEN", section))


    resumen_data = [


        ["Total Ventas", "Monto Total", "Promedio Mensual"],


        [


            resumen["total_ventas"],


            money(resumen["total_monto"]),


            money(resumen["promedio_mensual"]),


        ]


    ]


    elements.append(_make_table(resumen_data, col_widths=[1.6*inch, 2.0*inch, 2.0*inch],


                                header_bg=colors.darkblue, body_bg=colors.lightblue))


    elements.append(Spacer(1, 14))





    elements.append(Paragraph("DETALLE POR MES", section))


    headers = ["Mes", "Ventas", "Total", "Subtotal", "Impuestos", "Descuento", "Prom/Venta"]


    table_data = [headers]





    total_ventas = 0


    total_monto = 0.0


    total_sub = 0.0


    total_imp = 0.0


    total_desc = 0.0





    for m in meses:


        mes_num = m["mes"]


        cant = m["cantidad"]


        total = m["total"]


        promedio = (total / cant) if cant > 0 else 0.0





        table_data.append([


            nombres[mes_num - 1],


            cant,


            money(total),


            money(m["subtotal"]),


            money(m["impuestos"]),


            money(m["descuento"]),


            money(promedio),


        ])





        total_ventas += cant


        total_monto += total


        total_sub += to_float(m["subtotal"])


        total_imp += to_float(m["impuestos"])


        total_desc += to_float(m["descuento"])





    table_data.append([


        "TOTAL",


        total_ventas,


        money(total_monto),


        money(total_sub),


        money(total_imp),


        money(total_desc),


        money(total_monto / total_ventas) if total_ventas > 0 else "$0.00"


    ])





    col_widths = [1.0*inch, 0.8*inch, 1.2*inch, 1.2*inch, 1.1*inch, 1.1*inch, 1.2*inch]


    t = Table(table_data, colWidths=col_widths, repeatRows=1)





    style = [


        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),


        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),


        ("ALIGN", (0, 0), (-1, -1), "CENTER"),


        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),


        ("FONTSIZE", (0, 0), (-1, 0), 9),


        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),


        ("BACKGROUND", (0, 1), (-1, -2), colors.beige),


        ("GRID", (0, 0), (-1, -2), 0.5, colors.grey),


        ("BACKGROUND", (0, -1), (-1, -1), colors.lightgreen),


        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),


        ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),


    ]


    t.setStyle(TableStyle(style))





    elements.append(t)


    elements.append(Spacer(1, 12))


    elements.append(Paragraph("Fin del reporte", styles["Italic"]))





    doc.build(elements)


    return buffer








# ---------------------------------------------------------


# PDF: Anual


# ---------------------------------------------------------





def pdf_anual(buffer, titulo: str, desde: int, hasta: int, response_data: dict[str, Any]):


    doc = _doc(buffer, horizontal=True)


    styles, _, _, section = _styles()





    anios = response_data["anios"]


    resumen = response_data["resumen"]





    elements = []


    _header(elements, titulo, [f"Período: {desde} - {hasta}"])





    elements.append(Paragraph("RESUMEN", section))


    resumen_data = [


        ["Años", "Total Ventas", "Monto Total"],


        [resumen["anios"], resumen["total_ventas"], money(resumen["total_monto"])]


    ]


    elements.append(_make_table(resumen_data, col_widths=[1.2*inch, 1.6*inch, 2.0*inch],


                                header_bg=colors.darkgreen, body_bg=colors.lightgreen))


    elements.append(Spacer(1, 14))





    elements.append(Paragraph("DETALLE POR AÑO", section))





    headers = ["Año", "Ventas", "Total", "Prom/Venta", "Crecimiento %"]


    table_data = [headers]





    # crecimiento color por fila (sin lambdas)


    growth_colors = []





    for i, a in enumerate(anios):


        anio = a["anio"]


        cant = a["cantidad"]


        total = a["total"]


        prom = (total / cant) if cant > 0 else 0.0





        crec_txt = ""


        crec_color = colors.black





        if i < len(anios) - 1:


            prev_total = anios[i + 1]["total"]


            if prev_total > 0:


                crec = ((total - prev_total) / prev_total) * 100


                crec_txt = f"{crec:+.1f}%"


                if crec > 0:


                    crec_color = colors.green


                elif crec < 0:


                    crec_color = colors.red





        table_data.append([str(anio), cant, money(total), money(prom), crec_txt])


        growth_colors.append(crec_color)





    t = Table(table_data, colWidths=[1.0*inch, 1.0*inch, 1.6*inch, 1.6*inch, 1.4*inch], repeatRows=1)





    style = [


        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),


        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),


        ("ALIGN", (0, 0), (-1, -1), "CENTER"),


        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),


        ("FONTSIZE", (0, 0), (-1, 0), 9),


        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),


        ("BACKGROUND", (0, 1), (-1, -1), colors.beige),


        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),


    ]





    # aplicar colores por fila en la columna crecimiento


    for row_i, c in enumerate(growth_colors, start=1):


        style.append(("TEXTCOLOR", (4, row_i), (4, row_i), c))





    t.setStyle(TableStyle(style))


    elements.append(t)





    elements.append(Spacer(1, 12))


    elements.append(Paragraph("Fin del reporte", styles["Italic"]))





    doc.build(elements)


    return buffer

```

### `app/api/reportes/queries.py`

- Tamaño: `12534` bytes

- Modificado: `2026-01-19 17:52:58`

```python

# app/reportes/queries.py


from __future__ import annotations





from datetime import date, timedelta


from decimal import Decimal


from typing import Any





from sqlalchemy import func, extract





from app.extensions import db


from app.models.venta import Venta, DetalleVenta


from app.models.producto import Producto


from app.models.cliente import Cliente





from .utils import to_float, dec0








# ---------------------------------------------------------


# DASHBOARD


# ---------------------------------------------------------





def get_dashboard_data() -> dict[str, Any]:


    hoy = date.today()


    ayer = hoy - timedelta(days=1)


    inicio_mes = hoy.replace(day=1)





    ventas_hoy = db.session.query(


        func.count(Venta.id),


        func.coalesce(func.sum(Venta.total), dec0())


    ).filter(


        Venta.fecha_venta == hoy,


        Venta.estado == "completada"


    ).first()





    ventas_ayer = db.session.query(


        func.count(Venta.id),


        func.coalesce(func.sum(Venta.total), dec0())


    ).filter(


        Venta.fecha_venta == ayer,


        Venta.estado == "completada"


    ).first()





    ventas_mes = db.session.query(


        func.count(Venta.id),


        func.coalesce(func.sum(Venta.total), dec0())


    ).filter(


        Venta.fecha_venta >= inicio_mes,


        Venta.estado == "completada"


    ).first()





    bajo_stock = Producto.query.filter(


        Producto.activo == True,


        Producto.controla_stock == True,


        Producto.stock_actual > 0,


        Producto.stock_actual <= Producto.stock_minimo


    ).count()





    sin_stock = Producto.query.filter(


        Producto.activo == True,


        Producto.controla_stock == True,


        Producto.stock_actual == 0


    ).count()





    clientes_total = Cliente.query.filter_by(activo=True).count()





    clientes_con_credito = Cliente.query.filter(


        Cliente.activo == True,


        Cliente.saldo_pendiente > 0


    ).count()





    def pack(row):


        cant = int(row[0] or 0)


        total = to_float(row[1])


        return {"cantidad": cant, "total": total}





    return {


        "fecha": hoy.isoformat(),


        "ventas": {


            "hoy": pack(ventas_hoy),


            "ayer": pack(ventas_ayer),


            "mes": pack(ventas_mes),


        },


        "inventario": {


            "bajo_stock": int(bajo_stock),


            "sin_stock": int(sin_stock),


        },


        "clientes": {


            "total": int(clientes_total),


            "con_credito": int(clientes_con_credito),


        }


    }








# ---------------------------------------------------------


# REPORTE POR DIA


# ---------------------------------------------------------





def get_sales_by_day(desde: date, hasta: date) -> list[dict[str, Any]]:


    """


    Retorna lista de días con agregados.


    """


    resultados = db.session.query(


        Venta.fecha_venta,


        func.count(Venta.id).label("cantidad_ventas"),


        func.coalesce(func.sum(Venta.total), dec0()).label("total_ventas"),


        func.coalesce(func.sum(Venta.subtotal), dec0()).label("subtotal"),


        func.coalesce(func.sum(Venta.impuestos), dec0()).label("impuestos"),


        func.coalesce(func.sum(Venta.descuento), dec0()).label("descuento")


    ).filter(


        Venta.fecha_venta.between(desde, hasta),


        Venta.estado == "completada"


    ).group_by(


        Venta.fecha_venta


    ).order_by(


        Venta.fecha_venta.desc()


    ).all()





    dias = []


    for r in resultados:


        cant = int(r.cantidad_ventas or 0)


        total = to_float(r.total_ventas)


        dias.append({


            "fecha": r.fecha_venta.isoformat(),


            "ventas": {


                "cantidad": cant,


                "total": total,


                "subtotal": to_float(r.subtotal),


                "impuestos": to_float(r.impuestos),


                "descuento": to_float(r.descuento),


                "promedio": (total / cant) if cant > 0 else 0.0


            }


        })





    return dias








def build_sales_by_day_response(desde: date, hasta: date) -> dict[str, Any]:


    dias = get_sales_by_day(desde, hasta)


    total_ventas = sum(d["ventas"]["cantidad"] for d in dias)


    total_monto = sum(d["ventas"]["total"] for d in dias)





    return {


        "filtro": {


            "desde": desde.isoformat(),


            "hasta": hasta.isoformat(),


            "dias": (hasta - desde).days + 1


        },


        "resumen": {


            "total_ventas": total_ventas,


            "total_monto": total_monto,


            "promedio_diario": (total_monto / len(dias)) if dias else 0.0,


            "dias_con_ventas": len(dias)


        },


        "dias": dias


    }








# ---------------------------------------------------------


# REPORTE MENSUAL


# ---------------------------------------------------------





def get_sales_by_month(anio: int) -> list[dict[str, Any]]:


    """


    Retorna 12 meses, aunque algunos estén en cero.


    """


    resultados = db.session.query(


        extract("month", Venta.fecha_venta).label("mes"),


        func.count(Venta.id).label("cantidad_ventas"),


        func.coalesce(func.sum(Venta.total), dec0()).label("total_ventas"),


        func.coalesce(func.sum(Venta.subtotal), dec0()).label("subtotal"),


        func.coalesce(func.sum(Venta.impuestos), dec0()).label("impuestos"),


        func.coalesce(func.sum(Venta.descuento), dec0()).label("descuento")


    ).filter(


        extract("year", Venta.fecha_venta) == anio,


        Venta.estado == "completada"


    ).group_by(


        extract("month", Venta.fecha_venta)


    ).order_by(


        extract("month", Venta.fecha_venta)


    ).all()





    # Index rápido


    idx = {int(r.mes): r for r in resultados}





    meses = []


    for mes in range(1, 13):


        r = idx.get(mes)


        if r:


            meses.append({


                "mes": mes,


                "cantidad": int(r.cantidad_ventas or 0),


                "total": to_float(r.total_ventas),


                "subtotal": to_float(r.subtotal),


                "impuestos": to_float(r.impuestos),


                "descuento": to_float(r.descuento),


            })


        else:


            meses.append({


                "mes": mes,


                "cantidad": 0,


                "total": 0.0,


                "subtotal": 0.0,


                "impuestos": 0.0,


                "descuento": 0.0,


            })


    return meses








def build_sales_by_month_response(anio: int) -> dict[str, Any]:


    meses = get_sales_by_month(anio)


    total_ventas = sum(m["cantidad"] for m in meses)


    total_monto = sum(m["total"] for m in meses)


    meses_con_ventas = [m for m in meses if m["cantidad"] > 0]





    return {


        "anio": anio,


        "resumen": {


            "total_ventas": total_ventas,


            "total_monto": total_monto,


            "promedio_mensual": (total_monto / len(meses_con_ventas)) if meses_con_ventas else 0.0,


        },


        "meses": meses


    }








# ---------------------------------------------------------


# REPORTE ANUAL


# ---------------------------------------------------------





def get_sales_by_year(desde: int, hasta: int) -> list[dict[str, Any]]:


    resultados = db.session.query(


        extract("year", Venta.fecha_venta).label("anio"),


        func.count(Venta.id).label("cantidad_ventas"),


        func.coalesce(func.sum(Venta.total), dec0()).label("total_ventas")


    ).filter(


        extract("year", Venta.fecha_venta).between(desde, hasta),


        Venta.estado == "completada"


    ).group_by(


        extract("year", Venta.fecha_venta)


    ).order_by(


        extract("year", Venta.fecha_venta).desc()


    ).all()





    anios = []


    for r in resultados:


        anios.append({


            "anio": int(r.anio),


            "cantidad": int(r.cantidad_ventas or 0),


            "total": to_float(r.total_ventas)


        })





    anios.sort(key=lambda x: x["anio"], reverse=True)


    return anios








def build_sales_by_year_response(desde: int, hasta: int) -> dict[str, Any]:


    anios = get_sales_by_year(desde, hasta)


    return {


        "resumen": {


            "total_ventas": sum(a["cantidad"] for a in anios),


            "total_monto": sum(a["total"] for a in anios),


            "anios": len(anios)


        },


        "anios": anios


    }








# ---------------------------------------------------------


# DETALLE DIA


# ---------------------------------------------------------





def build_day_detail_response(fecha_obj: date) -> dict[str, Any]:


    ventas = Venta.query.filter(


        Venta.fecha_venta == fecha_obj,


        Venta.estado == "completada"


    ).order_by(Venta.created_at.desc()).all()





    totales = db.session.query(


        func.count(Venta.id).label("cantidad"),


        func.coalesce(func.sum(Venta.total), dec0()).label("total"),


        func.coalesce(func.sum(Venta.subtotal), dec0()).label("subtotal"),


        func.coalesce(func.sum(Venta.impuestos), dec0()).label("impuestos"),


        func.coalesce(func.sum(Venta.descuento), dec0()).label("descuento"),


        func.coalesce(func.sum(Venta.monto_pagado), dec0()).label("pagado"),


        func.coalesce(func.sum(Venta.cambio), dec0()).label("cambio")


    ).filter(


        Venta.fecha_venta == fecha_obj,


        Venta.estado == "completada"


    ).first()





    metodos_query = db.session.query(


        Venta.tipo_pago,


        func.count(Venta.id).label("cantidad"),


        func.coalesce(func.sum(Venta.total), dec0()).label("total")


    ).filter(


        Venta.fecha_venta == fecha_obj,


        Venta.estado == "completada"


    ).group_by(Venta.tipo_pago).all()





    metodos_pago = [


        {


            "metodo": m.tipo_pago,


            "cantidad": int(m.cantidad or 0),


            "total": to_float(m.total)


        }


        for m in metodos_query


    ]





    productos_query = db.session.query(


        DetalleVenta.producto_id,


        func.sum(DetalleVenta.cantidad).label("cantidad_vendida"),


        func.sum(DetalleVenta.subtotal).label("total_vendido")


    ).join(Venta).filter(


        Venta.fecha_venta == fecha_obj,


        Venta.estado == "completada"


    ).group_by(


        DetalleVenta.producto_id


    ).order_by(


        func.sum(DetalleVenta.cantidad).desc()


    ).limit(10).all()





    productos_mas_vendidos = []


    for p in productos_query:


        producto = Producto.query.get(p.producto_id)


        if producto:


            productos_mas_vendidos.append({


                "producto_id": p.producto_id,


                "producto_nombre": producto.nombre,


                "producto_codigo": producto.codigo,


                "cantidad_vendida": int(p.cantidad_vendida or 0),


                "total_vendido": to_float(p.total_vendido)


            })





    ventas_detalle = []


    for v in ventas:


        ventas_detalle.append({


            "id": v.id,


            "numero": f"V-{v.id:06d}",


            "cliente": v.cliente.nombre_completo if v.cliente else "Consumidor Final",


            "usuario": v.usuario.nombre_completo if v.usuario else None,


            "total": to_float(v.total),


            "subtotal": to_float(v.subtotal),


            "impuestos": to_float(v.impuestos),


            "descuento": to_float(v.descuento),


            "tipo_pago": v.tipo_pago,


            "estado": v.estado,


            "hora": v.created_at.strftime("%H:%M:%S") if v.created_at else None,


            "items": [


                {


                    "producto": d.producto.nombre if d.producto else None,


                    "cantidad": int(d.cantidad or 0),


                    "precio_unitario": to_float(d.precio_unitario),


                    "subtotal": to_float(d.subtotal)


                }


                for d in v.detalles


            ]


        })





    return {


        "fecha": fecha_obj.isoformat(),


        "resumen": {


            "cantidad_ventas": int(totales.cantidad or 0),


            "total_ventas": to_float(totales.total),


            "subtotal": to_float(totales.subtotal),


            "impuestos": to_float(totales.impuestos),


            "descuento": to_float(totales.descuento),


            "monto_pagado": to_float(totales.pagado),


            "cambio": to_float(totales.cambio)


        },


        "metodos_pago": metodos_pago,


        "productos_mas_vendidos": productos_mas_vendidos,


        "ventas": ventas_detalle


    }

```

### `app/api/reportes/routes.py`

- Tamaño: `7836` bytes

- Modificado: `2026-01-19 17:54:28`

```python

# app/reportes/routes.py


from __future__ import annotations





from datetime import date, timedelta, datetime


from io import BytesIO





from flask import Blueprint, jsonify, request


from flask_jwt_extended import jwt_required





from app.middleware.roles import role_required


from .base import handle_db_errors





from .utils import parse_date, safe_filename


from .queries import (


    get_dashboard_data,


    build_sales_by_day_response,


    build_sales_by_month_response,


    build_sales_by_year_response,


    build_day_detail_response,


)


from .pdf import (


    pdf_resumen,


    pdf_por_dia,


    pdf_detalle_dia,


    pdf_mensual,


    pdf_anual,


)





bp = Blueprint("reportes", __name__)








# ---------------------------------------------------------


# helpers de rutas


# ---------------------------------------------------------





def _resolve_date_range(desde_str: str | None, hasta_str: str | None, limit_str: str | None):


    """


    Rango por:


    - desde/hasta


    - limit (últimos N días)


    """


    hoy = date.today()





    if desde_str and hasta_str:


        desde = parse_date(desde_str)


        hasta = parse_date(hasta_str)


        if not desde or not hasta:


            return None, None, ("Formato de fecha inválido. Use YYYY-MM-DD", 400)


        if desde > hasta:


            return None, None, ("Fecha 'desde' no puede ser mayor que 'hasta'", 400)


        return desde, hasta, None





    # fallback: limit


    try:


        n = int(limit_str or "30")


        if n <= 0:


            return None, None, ("Parámetro 'limit' debe ser mayor que 0", 400)


        hasta = hoy


        desde = hoy - timedelta(days=n - 1)


        return desde, hasta, None


    except ValueError:


        return None, None, ("Parámetro 'limit' debe ser número entero", 400)








def _resolve_year_range(desde_str: str | None, hasta_str: str | None, limit_str: str | None):


    """


    Rango por:


    - desde/hasta (YYYY)


    - limit (últimos N años)


    """


    if desde_str and hasta_str:


        try:


            desde = int(desde_str)


            hasta = int(hasta_str)


            if desde > hasta:


                return None, None, ("Año 'desde' no puede ser mayor que 'hasta'", 400)


            return desde, hasta, None


        except ValueError:


            return None, None, ("Años deben ser numéricos", 400)





    try:


        n = int(limit_str or "5")


        if n <= 0:


            return None, None, ("Parámetro 'limit' debe ser mayor que 0", 400)


        hasta = date.today().year


        desde = hasta - n + 1


        return desde, hasta, None


    except ValueError:


        return None, None, ("Parámetro 'limit' debe ser número entero", 400)








# ---------------------------------------------------------


# endpoints JSON


# ---------------------------------------------------------





@bp.get("/dashboard")


@jwt_required()


@role_required("admin", "supervisor")


@handle_db_errors


def dashboard():


    return jsonify(get_dashboard_data()), 200








@bp.get("/por-dia")


@jwt_required()


@role_required("admin", "supervisor")


@handle_db_errors


def reporte_por_dia():


    desde, hasta, err = _resolve_date_range(


        request.args.get("desde"),


        request.args.get("hasta"),


        request.args.get("limit"),


    )


    if err:


        msg, code = err


        return jsonify({"error": msg}), code





    return jsonify(build_sales_by_day_response(desde, hasta)), 200








@bp.get("/por-mes")


@jwt_required()


@role_required("admin", "supervisor")


@handle_db_errors


def reporte_por_mes():


    anio_str = request.args.get("anio")


    if not anio_str:


        return jsonify({"error": "Parámetro 'anio' requerido (YYYY)"}), 400





    try:


        anio = int(anio_str)


        if anio < 2000 or anio > 2100:


            return jsonify({"error": "Año fuera de rango (2000-2100)"}), 400


    except ValueError:


        return jsonify({"error": "Año debe ser numérico"}), 400





    return jsonify(build_sales_by_month_response(anio)), 200








@bp.get("/por-anio")


@jwt_required()


@role_required("admin", "supervisor")


@handle_db_errors


def reporte_por_anio():


    desde, hasta, err = _resolve_year_range(


        request.args.get("desde"),


        request.args.get("hasta"),


        request.args.get("limit"),


    )


    if err:


        msg, code = err


        return jsonify({"error": msg}), code





    return jsonify(build_sales_by_year_response(desde, hasta)), 200








@bp.get("/detalle-dia/<string:fecha>")


@jwt_required()


@role_required("admin", "supervisor")


@handle_db_errors


def detalle_dia(fecha):


    fecha_obj = parse_date(fecha)


    if not fecha_obj:


        return jsonify({"error": "Formato de fecha inválido. Use YYYY-MM-DD"}), 400





    return jsonify(build_day_detail_response(fecha_obj)), 200








# ---------------------------------------------------------


# endpoint PDF


# ---------------------------------------------------------





@bp.get("/exportar-pdf")


@jwt_required()


@role_required("admin", "supervisor")


@handle_db_errors


def exportar_pdf():


    """


    tipo:


    - resumen (default)


    - diario


    - detalle


    - mensual


    - anual


    """


    tipo = (request.args.get("tipo", "resumen") or "resumen").strip().lower()


    titulo = request.args.get("titulo", "Reporte de Ventas")


    inline = request.args.get("inline", "0") == "1"





    buffer = BytesIO()





    # Construcción según tipo


    if tipo == "resumen":


        data = get_dashboard_data()


        pdf_resumen(buffer, titulo, data)





    elif tipo == "diario":


        desde, hasta, err = _resolve_date_range(


            request.args.get("desde"),


            request.args.get("hasta"),


            request.args.get("limit"),


        )


        if err:


            msg, code = err


            return jsonify({"error": msg}), code





        data = build_sales_by_day_response(desde, hasta)


        pdf_por_dia(buffer, titulo, desde, hasta, data)





    elif tipo == "detalle":


        fecha_str = request.args.get("fecha")


        fecha_obj = parse_date(fecha_str)


        if not fecha_obj:


            return jsonify({"error": "Parámetro 'fecha' inválido o faltante (YYYY-MM-DD)"}), 400





        data = build_day_detail_response(fecha_obj)


        pdf_detalle_dia(buffer, titulo, fecha_obj, data)





    elif tipo == "mensual":


        anio_str = request.args.get("anio")


        if not anio_str:


            return jsonify({"error": "Parámetro 'anio' requerido para tipo=mensual"}), 400





        try:


            anio = int(anio_str)


            if anio < 2000 or anio > 2100:


                return jsonify({"error": "Año fuera de rango (2000-2100)"}), 400


        except ValueError:


            return jsonify({"error": "Año debe ser numérico"}), 400





        data = build_sales_by_month_response(anio)


        pdf_mensual(buffer, titulo, anio, data)





    elif tipo == "anual":


        desde, hasta, err = _resolve_year_range(


            request.args.get("desde_anio"),


            request.args.get("hasta_anio"),


            request.args.get("limit"),


        )


        if err:


            msg, code = err


            return jsonify({"error": msg}), code





        data = build_sales_by_year_response(desde, hasta)


        pdf_anual(buffer, titulo, desde, hasta, data)





    else:


        return jsonify({"error": "Tipo inválido. Use resumen|diario|detalle|mensual|anual"}), 400





    buffer.seek(0)





    disposition = "inline" if inline else "attachment"


    filename = f"{safe_filename(titulo)}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"





    return buffer.getvalue(), 200, {


        "Content-Type": "application/pdf",


        "Content-Disposition": f'{disposition}; filename="{filename}"'


    }

```

### `app/api/reportes/utils.py`

- Tamaño: `1335` bytes

- Modificado: `2026-01-19 17:52:22`

```python

# app/reportes/utils.py


from __future__ import annotations





import re


from datetime import datetime, date


from decimal import Decimal








def to_float(v) -> float:


    """Convierte Decimal/None/str a float de forma segura."""


    if v is None:


        return 0.0


    try:


        return float(v)


    except Exception:


        return 0.0








def parse_date(date_str: str | None) -> date | None:


    """Convierte string 'YYYY-MM-DD' a date. Si falla => None."""


    if not date_str:


        return None


    try:


        return datetime.strptime(date_str, "%Y-%m-%d").date()


    except Exception:


        return None








def safe_filename(name: str, fallback: str = "reporte") -> str:


    """


    Limpia un string para usarlo como nombre de archivo:


    - espacios por _


    - elimina caracteres raros


    """


    if not name:


        return fallback


    name = name.strip().replace(" ", "_")


    name = re.sub(r"[^a-zA-Z0-9_\-\.]", "", name)


    return name or fallback








def money(v) -> str:


    """Formatea a dinero $X,XXX.XX"""


    return f"${to_float(v):,.2f}"








def percent(part, total) -> float:


    """Retorna % en float (0-100)."""


    t = to_float(total)


    if t <= 0:


        return 0.0


    return (to_float(part) / t) * 100.0








def dec0() -> Decimal:


    return Decimal("0")

```

### `app/api/reportes_backup_2026_01_19.py`

- Tamaño: `51321` bytes

- Modificado: `2026-01-17 18:50:26`

```python

"""

app/reportes/routes.py



Este módulo contiene los endpoints de reportes:

- Dashboard (hoy/ayer/mes + inventario + clientes)

- Reporte por día (agrupado por fecha con filtro)

- Detalle de un día

- Reporte mensual (por año)

- Reporte anual (por rango de años)

- Exportación PDF de todos los tipos

"""



from datetime import date, timedelta, datetime

from decimal import Decimal

from io import BytesIO



from flask import Blueprint, jsonify, request

from flask_jwt_extended import jwt_required

from sqlalchemy import func, extract



from reportlab.lib.pagesizes import letter, landscape

from reportlab.platypus import (

    SimpleDocTemplate, Table, TableStyle,

    Paragraph, Spacer, PageBreak

)

from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

from reportlab.lib import colors

from reportlab.lib.units import inch

from reportlab.lib.enums import TA_CENTER



from app.middleware.roles import role_required

from app.extensions import db

from app.models.venta import Venta, DetalleVenta

from app.models.producto import Producto

from app.models.cliente import Cliente

from .base import handle_db_errors



# ✅ Blueprint del módulo

bp = Blueprint("reportes", __name__)





# -------------------------------------------------------------------

# Helpers (funciones pequeñas de apoyo)

# -------------------------------------------------------------------



def _to_float(v):

    """

    Convierte Decimal/None/str a float de forma segura.

    - Si v es None => 0.0

    - Si falla la conversión => 0.0

    """

    if v is None:

        return 0.0

    try:

        return float(v)

    except Exception:

        return 0.0





def _parse_date(date_str):

    """

    Convierte string 'YYYY-MM-DD' a objeto date.

    Si el formato es incorrecto => retorna None.

    """

    try:

        return datetime.strptime(date_str, "%Y-%m-%d").date()

    except Exception:

        return None





# -------------------------------------------------------------------

# ENDPOINT: Dashboard (hoy/ayer/mes + inventario + clientes)

# -------------------------------------------------------------------



@bp.get("/dashboard")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def dashboard():

    """

    Retorna un resumen general:

    - Ventas hoy / ayer / mes actual

    - Inventario: bajo stock y sin stock

    - Clientes: total y con crédito

    """

    hoy = date.today()

    ayer = hoy - timedelta(days=1)

    inicio_mes = hoy.replace(day=1)



    # -------------------------------

    # Ventas HOY

    # -------------------------------

    ventas_hoy = db.session.query(

        func.count(Venta.id),

        func.coalesce(func.sum(Venta.total), Decimal("0"))

    ).filter(

        Venta.fecha_venta == hoy,

        Venta.estado == "completada"

    ).first()



    cant_hoy = int(ventas_hoy[0] or 0)

    total_hoy = _to_float(ventas_hoy[1])



    # -------------------------------

    # Ventas AYER

    # -------------------------------

    ventas_ayer = db.session.query(

        func.count(Venta.id),

        func.coalesce(func.sum(Venta.total), Decimal("0"))

    ).filter(

        Venta.fecha_venta == ayer,

        Venta.estado == "completada"

    ).first()



    cant_ayer = int(ventas_ayer[0] or 0)

    total_ayer = _to_float(ventas_ayer[1])



    # -------------------------------

    # Ventas del MES ACTUAL

    # -------------------------------

    ventas_mes = db.session.query(

        func.count(Venta.id),

        func.coalesce(func.sum(Venta.total), Decimal("0"))

    ).filter(

        Venta.fecha_venta >= inicio_mes,

        Venta.estado == "completada"

    ).first()



    cant_mes = int(ventas_mes[0] or 0)

    total_mes = _to_float(ventas_mes[1])



    # -------------------------------

    # Inventario (alertas)

    # -------------------------------

    bajo_stock = Producto.query.filter(

        Producto.activo == True,

        Producto.controla_stock == True,

        Producto.stock_actual > 0,

        Producto.stock_actual <= Producto.stock_minimo

    ).count()



    sin_stock = Producto.query.filter(

        Producto.activo == True,

        Producto.controla_stock == True,

        Producto.stock_actual == 0

    ).count()



    # -------------------------------

    # Clientes

    # -------------------------------

    clientes_total = Cliente.query.filter_by(activo=True).count()



    clientes_con_credito = Cliente.query.filter(

        Cliente.activo == True,

        Cliente.saldo_pendiente > 0

    ).count()



    return jsonify({

        "fecha": hoy.isoformat(),

        "ventas": {

            "hoy": {"cantidad": cant_hoy, "total": total_hoy},

            "ayer": {"cantidad": cant_ayer, "total": total_ayer},

            "mes": {"cantidad": cant_mes, "total": total_mes},

        },

        "inventario": {

            "bajo_stock": bajo_stock,

            "sin_stock": sin_stock

        },

        "clientes": {

            "total": clientes_total,

            "con_credito": clientes_con_credito

        }

    }), 200





# -------------------------------------------------------------------

# ENDPOINT: Reporte por día (agrupa ventas por fecha)

# -------------------------------------------------------------------



@bp.get("/por-dia")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def reporte_por_dia():

    """

    Retorna ventas agrupadas por día.

    Puede filtrar de 2 formas:

    1) desde=YYYY-MM-DD & hasta=YYYY-MM-DD

    2) limit=N  (últimos N días)



    Devuelve:

    - filtro: desde/hasta/dias

    - resumen: total_ventas, total_monto, promedio_diario, dias_con_ventas

    - dias: arreglo con cada día

    """

    desde_str = request.args.get("desde")

    hasta_str = request.args.get("hasta")

    limit_str = request.args.get("limit", "30")



    hoy = date.today()



    # -------------------------------

    # Determinar rango

    # -------------------------------

    if desde_str and hasta_str:

        desde = _parse_date(desde_str)

        hasta = _parse_date(hasta_str)



        if not desde or not hasta:

            return jsonify({"error": "Formato de fecha inválido. Use YYYY-MM-DD"}), 400

        if desde > hasta:

            return jsonify({"error": "Fecha 'desde' no puede ser mayor que 'hasta'"}), 400



    else:

        # Por defecto: últimos N días

        try:

            limit = int(limit_str)

            hasta = hoy

            desde = hoy - timedelta(days=limit - 1)

        except ValueError:

            return jsonify({"error": "Parámetro 'limit' debe ser número entero"}), 400



    # -------------------------------

    # Consulta agrupada por día

    # -------------------------------

    resultados = db.session.query(

        Venta.fecha_venta,

        func.count(Venta.id).label("cantidad_ventas"),

        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total_ventas"),

        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),

        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),

        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento")

    ).filter(

        Venta.fecha_venta.between(desde, hasta),

        Venta.estado == "completada"

    ).group_by(

        Venta.fecha_venta

    ).order_by(

        Venta.fecha_venta.desc()

    ).all()



    # -------------------------------

    # Formatear resultados

    # -------------------------------

    dias = []

    for res in resultados:

        total_res = _to_float(res.total_ventas)

        cant_res = int(res.cantidad_ventas or 0)



        dias.append({

            "fecha": res.fecha_venta.isoformat(),

            "ventas": {

                "cantidad": cant_res,

                "total": total_res,

                "subtotal": _to_float(res.subtotal),

                "impuestos": _to_float(res.impuestos),

                "descuento": _to_float(res.descuento),

                "promedio": (total_res / cant_res) if cant_res > 0 else 0

            }

        })



    # -------------------------------

    # Resumen global

    # -------------------------------

    total_ventas = sum(d["ventas"]["cantidad"] for d in dias)

    total_monto = sum(d["ventas"]["total"] for d in dias)



    return jsonify({

        "filtro": {

            "desde": desde.isoformat(),

            "hasta": hasta.isoformat(),

            "dias": (hasta - desde).days + 1

        },

        "resumen": {

            "total_ventas": total_ventas,

            "total_monto": total_monto,

            "promedio_diario": total_monto / len(dias) if dias else 0,

            "dias_con_ventas": len(dias)

        },

        "dias": dias

    }), 200





# -------------------------------------------------------------------

# ENDPOINT: Reporte mensual (agrupa ventas por mes)

# -------------------------------------------------------------------



@bp.get("/por-mes")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def reporte_por_mes():

    """

    Retorna ventas agrupadas por mes para un año específico.

    Parámetro: anio=YYYY

    """

    anio_str = request.args.get("anio")



    if not anio_str:

        return jsonify({"error": "Parámetro 'anio' requerido (YYYY)"}), 400



    try:

        anio = int(anio_str)

        if anio < 2000 or anio > 2100:

            return jsonify({"error": "Año fuera de rango (2000-2100)"}), 400

    except ValueError:

        return jsonify({"error": "Año debe ser numérico"}), 400



    # Consulta agrupada por mes

    resultados = db.session.query(

        extract('month', Venta.fecha_venta).label('mes'),

        func.count(Venta.id).label("cantidad_ventas"),

        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total_ventas"),

        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),

        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),

        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento")

    ).filter(

        extract('year', Venta.fecha_venta) == anio,

        Venta.estado == "completada"

    ).group_by(

        extract('month', Venta.fecha_venta)

    ).order_by(

        extract('month', Venta.fecha_venta)

    ).all()



    # Crear array de 12 meses (incluso meses sin ventas)

    meses_completos = []

    for mes_num in range(1, 13):

        mes_data = next((r for r in resultados if int(r.mes) == mes_num), None)



        if mes_data:

            meses_completos.append({

                "mes": int(mes_data.mes),

                "cantidad": int(mes_data.cantidad_ventas or 0),

                "total": _to_float(mes_data.total_ventas),

                "subtotal": _to_float(mes_data.subtotal),

                "impuestos": _to_float(mes_data.impuestos),

                "descuento": _to_float(mes_data.descuento)

            })

        else:

            meses_completos.append({

                "mes": mes_num,

                "cantidad": 0,

                "total": 0.0,

                "subtotal": 0.0,

                "impuestos": 0.0,

                "descuento": 0.0

            })



    # Calcular resumen

    meses_con_ventas = [m for m in meses_completos if m["cantidad"] > 0]

    total_ventas = sum(m["cantidad"] for m in meses_completos)

    total_monto = sum(m["total"] for m in meses_completos)



    return jsonify({

        "anio": anio,

        "resumen": {

            "total_ventas": total_ventas,

            "total_monto": total_monto,

            "promedio_mensual": total_monto / len(meses_con_ventas) if meses_con_ventas else 0

        },

        "meses": meses_completos

    }), 200





# -------------------------------------------------------------------

# ENDPOINT: Reporte anual (agrupa ventas por año)

# -------------------------------------------------------------------



@bp.get("/por-anio")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def reporte_por_anio():

    """

    Retorna ventas agrupadas por año.

    Puede filtrar de 2 formas:

    1) desde=YYYY & hasta=YYYY

    2) limit=N  (últimos N años)

    """

    desde_str = request.args.get("desde")

    hasta_str = request.args.get("hasta")

    limit_str = request.args.get("limit", "5")



    # Determinar rango de años

    if desde_str and hasta_str:

        try:

            desde = int(desde_str)

            hasta = int(hasta_str)

            if desde > hasta:

                return jsonify({"error": "Año 'desde' no puede ser mayor que 'hasta'"}), 400

        except ValueError:

            return jsonify({"error": "Años deben ser numéricos"}), 400

    else:

        # Por defecto: últimos N años

        try:

            limit = int(limit_str)

            hasta = date.today().year

            desde = hasta - limit + 1

        except ValueError:

            return jsonify({"error": "Parámetro 'limit' debe ser número entero"}), 400



    # Consulta agrupada por año

    resultados = db.session.query(

        extract('year', Venta.fecha_venta).label('anio'),

        func.count(Venta.id).label("cantidad_ventas"),

        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total_ventas")

    ).filter(

        extract('year', Venta.fecha_venta).between(desde, hasta),

        Venta.estado == "completada"

    ).group_by(

        extract('year', Venta.fecha_venta)

    ).order_by(

        extract('year', Venta.fecha_venta).desc()

    ).all()



    # Formatear resultados

    anios = []

    for res in resultados:

        anios.append({

            "anio": int(res.anio),

            "cantidad": int(res.cantidad_ventas or 0),

            "total": _to_float(res.total_ventas)

        })



    # Ordenar por año descendente

    anios.sort(key=lambda x: x["anio"], reverse=True)



    return jsonify({

        "resumen": {

            "total_ventas": sum(a["cantidad"] for a in anios),

            "total_monto": sum(a["total"] for a in anios),

            "anios": len(anios)

        },

        "anios": anios

    }), 200





# -------------------------------------------------------------------

# ENDPOINT: Detalle completo de un día

# -------------------------------------------------------------------



@bp.get("/detalle-dia/<string:fecha>")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def detalle_dia(fecha):

    """

    Retorna detalle de todas las ventas de una fecha:

    - resumen del día

    - métodos de pago

    - productos más vendidos

    - lista de ventas con items

    """

    fecha_obj = _parse_date(fecha)

    if not fecha_obj:

        return jsonify({"error": "Formato de fecha inválido. Use YYYY-MM-DD"}), 400



    # Ventas del día

    ventas = Venta.query.filter(

        Venta.fecha_venta == fecha_obj,

        Venta.estado == "completada"

    ).order_by(Venta.created_at.desc()).all()



    # Totales del día

    totales = db.session.query(

        func.count(Venta.id).label("cantidad"),

        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total"),

        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),

        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),

        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento"),

        func.coalesce(func.sum(Venta.monto_pagado), Decimal("0")).label("pagado"),

        func.coalesce(func.sum(Venta.cambio), Decimal("0")).label("cambio")

    ).filter(

        Venta.fecha_venta == fecha_obj,

        Venta.estado == "completada"

    ).first()



    # Métodos de pago

    metodos_query = db.session.query(

        Venta.tipo_pago,

        func.count(Venta.id).label("cantidad"),

        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total")

    ).filter(

        Venta.fecha_venta == fecha_obj,

        Venta.estado == "completada"

    ).group_by(Venta.tipo_pago).all()



    metodos_pago = [

        {

            "metodo": m.tipo_pago,

            "cantidad": int(m.cantidad or 0),

            "total": _to_float(m.total)

        }

        for m in metodos_query

    ]



    # Productos más vendidos

    productos_query = db.session.query(

        DetalleVenta.producto_id,

        func.sum(DetalleVenta.cantidad).label("cantidad_vendida"),

        func.sum(DetalleVenta.subtotal).label("total_vendido")

    ).join(Venta).filter(

        Venta.fecha_venta == fecha_obj,

        Venta.estado == "completada"

    ).group_by(

        DetalleVenta.producto_id

    ).order_by(

        func.sum(DetalleVenta.cantidad).desc()

    ).limit(10).all()



    productos_mas_vendidos = []

    for p in productos_query:

        producto = Producto.query.get(p.producto_id)

        if producto:

            productos_mas_vendidos.append({

                "producto_id": p.producto_id,

                "producto_nombre": producto.nombre,

                "producto_codigo": producto.codigo,

                "cantidad_vendida": int(p.cantidad_vendida or 0),

                "total_vendido": _to_float(p.total_vendido)

            })



    # Ventas detalladas (con items)

    ventas_detalle = []

    for v in ventas:

        ventas_detalle.append({

            "id": v.id,

            "numero": f"V-{v.id:06d}",

            "cliente": v.cliente.nombre_completo if v.cliente else "Consumidor Final",

            "usuario": v.usuario.nombre_completo if v.usuario else None,

            "total": _to_float(v.total),

            "subtotal": _to_float(v.subtotal),

            "impuestos": _to_float(v.impuestos),

            "descuento": _to_float(v.descuento),

            "tipo_pago": v.tipo_pago,

            "estado": v.estado,

            "hora": v.created_at.strftime("%H:%M:%S") if v.created_at else None,

            "items": [

                {

                    "producto": d.producto.nombre if d.producto else None,

                    "cantidad": int(d.cantidad or 0),

                    "precio_unitario": _to_float(d.precio_unitario),

                    "subtotal": _to_float(d.subtotal)

                }

                for d in v.detalles

            ]

        })



    return jsonify({

        "fecha": fecha_obj.isoformat(),

        "resumen": {

            "cantidad_ventas": int(totales.cantidad or 0),

            "total_ventas": _to_float(totales.total),

            "subtotal": _to_float(totales.subtotal),

            "impuestos": _to_float(totales.impuestos),

            "descuento": _to_float(totales.descuento),

            "monto_pagado": _to_float(totales.pagado),

            "cambio": _to_float(totales.cambio)

        },

        "metodos_pago": metodos_pago,

        "productos_mas_vendidos": productos_mas_vendidos,

        "ventas": ventas_detalle

    }), 200





# -------------------------------------------------------------------

# ENDPOINT: Exportar PDF

# -------------------------------------------------------------------



@bp.get("/exportar-pdf")

@jwt_required()

@role_required("admin", "supervisor")

@handle_db_errors

def exportar_pdf():

    """

    Exporta PDF con opciones de filtro.



    Parámetros:

    - tipo: diario | detalle | resumen | mensual | anual

    - fecha: YYYY-MM-DD (si tipo=detalle)

    - desde/hasta: YYYY-MM-DD (si tipo=diario)

    - anio: YYYY (si tipo=mensual)

    - desde_anio/hasta_anio: YYYY (si tipo=anual)

    - titulo: string opcional

    - inline=1: abre en navegador para imprimir (Ctrl+P)

      - inline=0 o no enviado: descarga como archivo

    """

    tipo = request.args.get("tipo", "diario")  # diario, detalle, resumen, mensual, anual

    fecha = request.args.get("fecha")

    desde = request.args.get("desde")

    hasta = request.args.get("hasta")

    anio = request.args.get("anio")

    desde_anio = request.args.get("desde_anio")

    hasta_anio = request.args.get("hasta_anio")

    limit = request.args.get("limit")

    titulo = request.args.get("titulo", "Reporte de Ventas")



    # ✅ Buffer en memoria

    buffer = BytesIO()



    # -------------------------------

    # Elegir generador PDF según tipo

    # -------------------------------

    if tipo == "detalle" and fecha:

        generar_pdf_detalle_dia(buffer, fecha, titulo)



    elif tipo == "diario" and desde and hasta:

        generar_pdf_por_dia(buffer, desde, hasta, titulo)



    elif tipo == "mensual" and anio:

        generar_pdf_mensual(buffer, anio, titulo)



    elif tipo == "anual":

        generar_pdf_anual(buffer, desde_anio, hasta_anio, limit, titulo)



    else:

        # default: resumen (dashboard)

        generar_pdf_resumen(buffer, titulo)



    buffer.seek(0)



    # ✅ inline=1 => abre en navegador para imprimir

    inline = request.args.get("inline", "0") == "1"

    disposition = "inline" if inline else "attachment"



    filename = f"{titulo.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"



    return buffer.getvalue(), 200, {

        "Content-Type": "application/pdf",

        "Content-Disposition": f'{disposition}; filename="{filename}"'

    }





# -------------------------------------------------------------------

# PDF: Resumen (dashboard)

# -------------------------------------------------------------------



def generar_pdf_resumen(buffer, titulo):

    """

    Genera un PDF en formato horizontal con resumen:

    - Ventas Hoy/Ayer/Mes

    - Inventario alertas

    - Clientes con crédito

    """

    doc = SimpleDocTemplate(

        buffer,

        pagesize=landscape(letter),

        rightMargin=0.5 * inch,

        leftMargin=0.5 * inch,

        topMargin=0.5 * inch,

        bottomMargin=0.5 * inch

    )



    hoy = date.today()

    ayer = hoy - timedelta(days=1)

    inicio_mes = hoy.replace(day=1)



    ventas_hoy = db.session.query(

        func.count(Venta.id),

        func.coalesce(func.sum(Venta.total), Decimal("0"))

    ).filter(Venta.fecha_venta == hoy, Venta.estado == "completada").first()



    ventas_ayer = db.session.query(

        func.count(Venta.id),

        func.coalesce(func.sum(Venta.total), Decimal("0"))

    ).filter(Venta.fecha_venta == ayer, Venta.estado == "completada").first()



    ventas_mes = db.session.query(

        func.count(Venta.id),

        func.coalesce(func.sum(Venta.total), Decimal("0"))

    ).filter(Venta.fecha_venta >= inicio_mes, Venta.estado == "completada").first()



    bajo_stock = Producto.query.filter(

        Producto.activo == True,

        Producto.controla_stock == True,

        Producto.stock_actual > 0,

        Producto.stock_actual <= Producto.stock_minimo

    ).count()



    sin_stock = Producto.query.filter(

        Producto.activo == True,

        Producto.controla_stock == True,

        Producto.stock_actual == 0

    ).count()



    clientes_total = Cliente.query.filter_by(activo=True).count()

    clientes_con_credito = Cliente.query.filter(

        Cliente.activo == True,

        Cliente.saldo_pendiente > 0

    ).count()



    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(

        "CustomTitle",

        parent=styles["Title"],

        fontSize=16,

        spaceAfter=12,

        alignment=TA_CENTER

    )



    heading_style = ParagraphStyle(

        "CustomHeading",

        parent=styles["Heading2"],

        fontSize=12,

        spaceAfter=6

    )



    elements = []



    # Título del PDF

    elements.append(Paragraph(titulo, title_style))

    elements.append(Paragraph(

        f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",

        styles["Normal"]

    ))

    elements.append(Spacer(1, 16))



    # -------------------------------

    # Tabla: Ventas

    # -------------------------------

    elements.append(Paragraph("VENTAS", heading_style))



    ventas_data = [

        ["Período", "Cantidad Ventas", "Total Ventas", "Promedio por Venta"],

        [

            "Hoy",

            ventas_hoy[0] or 0,

            f"${_to_float(ventas_hoy[1]):,.2f}",

            f"${_to_float(ventas_hoy[1]) / (ventas_hoy[0] or 1):,.2f}" if ventas_hoy[0] else "$0.00"

        ],

        [

            "Ayer",

            ventas_ayer[0] or 0,

            f"${_to_float(ventas_ayer[1]):,.2f}",

            f"${_to_float(ventas_ayer[1]) / (ventas_ayer[0] or 1):,.2f}" if ventas_ayer[0] else "$0.00"

        ],

        [

            "Mes Actual",

            ventas_mes[0] or 0,

            f"${_to_float(ventas_mes[1]):,.2f}",

            f"${_to_float(ventas_mes[1]) / (ventas_mes[0] or 1):,.2f}" if ventas_mes[0] else "$0.00"

        ],

    ]



    ventas_table = Table(ventas_data, colWidths=[2*inch, 1.7*inch, 2*inch, 2*inch])

    ventas_table.setStyle(TableStyle([

        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),

        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),

        ("ALIGN", (0, 0), (-1, -1), "CENTER"),

        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),

        ("FONTSIZE", (0, 0), (-1, 0), 10),

        ("BOTTOMPADDING", (0, 0), (-1, 0), 10),

        ("BACKGROUND", (0, 1), (-1, -1), colors.beige),

        ("GRID", (0, 0), (-1, -1), 1, colors.black),

    ]))



    elements.append(ventas_table)

    elements.append(Spacer(1, 16))



    # -------------------------------

    # Tabla: Inventario + Clientes

    # -------------------------------

    elements.append(Paragraph("INVENTARIO Y CLIENTES", heading_style))



    otros_data = [

        ["Ítem", "Cantidad"],

        ["Productos bajo stock", bajo_stock],

        ["Productos sin stock", sin_stock],

        ["Clientes activos", clientes_total],

        ["Clientes con crédito", clientes_con_credito],

    ]



    otros_table = Table(otros_data, colWidths=[3.5*inch, 2*inch])

    otros_table.setStyle(TableStyle([

        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),

        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),

        ("ALIGN", (0, 0), (-1, -1), "CENTER"),

        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),

        ("GRID", (0, 0), (-1, -1), 1, colors.black),

    ]))



    elements.append(otros_table)

    elements.append(Spacer(1, 16))



    elements.append(Paragraph("Sistema de Ventas e Inventario", styles["Normal"]))

    elements.append(Paragraph("Reporte generado automáticamente", styles["Italic"]))



    doc.build(elements)

    return buffer





# -------------------------------------------------------------------

# PDF: Diario (desde/hasta)

# -------------------------------------------------------------------



def generar_pdf_por_dia(buffer, desde, hasta, titulo):

    """

    Genera PDF horizontal con detalle agrupado por día (tabla principal).

    """

    desde_date = _parse_date(desde)

    hasta_date = _parse_date(hasta)



    if not desde_date or not hasta_date:

        raise ValueError("Fechas inválidas")



    resultados = db.session.query(

        Venta.fecha_venta,

        func.count(Venta.id).label("cantidad_ventas"),

        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total_ventas"),

        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),

        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),

        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento")

    ).filter(

        Venta.fecha_venta.between(desde_date, hasta_date),

        Venta.estado == "completada"

    ).group_by(

        Venta.fecha_venta

    ).order_by(

        Venta.fecha_venta.desc()

    ).all()



    doc = SimpleDocTemplate(

        buffer,

        pagesize=landscape(letter),

        rightMargin=0.5 * inch,

        leftMargin=0.5 * inch,

        topMargin=0.5 * inch,

        bottomMargin=0.5 * inch

    )



    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(

        "CustomTitle",

        parent=styles["Title"],

        fontSize=16,

        spaceAfter=6,

        alignment=TA_CENTER

    )



    elements = []



    elements.append(Paragraph(titulo, title_style))

    elements.append(Paragraph(

        f"Período: {desde_date.strftime('%d/%m/%Y')} - {hasta_date.strftime('%d/%m/%Y')}",

        styles["Heading3"]

    ))

    elements.append(Paragraph(

        f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",

        styles["Normal"]

    ))

    elements.append(Spacer(1, 16))



    # Resumen del período

    total_ventas = sum(int(r.cantidad_ventas or 0) for r in resultados)

    total_monto = sum(_to_float(r.total_ventas) for r in resultados)



    resumen_data = [

        ["Total Días", "Total Ventas", "Monto Total", "Promedio Diario"],

        [len(resultados), total_ventas, f"${total_monto:,.2f}",

         f"${(total_monto / len(resultados)):,.2f}" if resultados else "$0.00"]

    ]



    resumen_table = Table(resumen_data, colWidths=[2*inch, 2*inch, 2.5*inch, 2.5*inch])

    resumen_table.setStyle(TableStyle([

        ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),

        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),

        ("ALIGN", (0, 0), (-1, -1), "CENTER"),

        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),

        ("FONTSIZE", (0, 0), (-1, 0), 11),

        ("BOTTOMPADDING", (0, 0), (-1, 0), 10),

        ("BACKGROUND", (0, 1), (-1, 1), colors.lightblue),

        ("GRID", (0, 0), (-1, -1), 1, colors.black),

    ]))



    elements.append(resumen_table)

    elements.append(Spacer(1, 16))



    # Tabla principal por día

    if resultados:

        elements.append(Paragraph("DETALLE POR DÍA", styles["Heading2"]))



        headers = ["Fecha", "Ventas", "Total", "Subtotal", "Impuestos", "Descuento", "Prom/Venta"]

        table_data = [headers]



        for res in resultados:

            cant = int(res.cantidad_ventas or 0)

            total = _to_float(res.total_ventas)

            promedio = (total / cant) if cant > 0 else 0



            table_data.append([

                res.fecha_venta.strftime("%d/%m/%Y"),

                cant,

                f"${total:,.2f}",

                f"${_to_float(res.subtotal):,.2f}",

                f"${_to_float(res.impuestos):,.2f}",

                f"${_to_float(res.descuento):,.2f}",

                f"${promedio:,.2f}"

            ])



        col_widths = [1.2*inch, 0.8*inch, 1.2*inch, 1.2*inch, 1*inch, 1*inch, 1.2*inch]



        main_table = Table(table_data, colWidths=col_widths, repeatRows=1)

        main_table.setStyle(TableStyle([

            ("BACKGROUND", (0, 0), (-1, 0), colors.grey),

            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),

            ("ALIGN", (0, 0), (-1, -1), "CENTER"),

            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),

            ("FONTSIZE", (0, 0), (-1, 0), 9),

            ("BOTTOMPADDING", (0, 0), (-1, 0), 6),

            ("BACKGROUND", (0, 1), (-1, -1), colors.beige),

            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),

        ]))



        elements.append(main_table)

    else:

        elements.append(Paragraph("No hay ventas en el período seleccionado", styles["Heading3"]))



    elements.append(Spacer(1, 16))

    elements.append(Paragraph("Fin del reporte", styles["Italic"]))



    doc.build(elements)

    return buffer





# -------------------------------------------------------------------

# PDF: Detalle de un día específico

# -------------------------------------------------------------------



def generar_pdf_detalle_dia(buffer, fecha_str, titulo):

    """

    Genera un PDF vertical con:

    - Resumen del día

    - Métodos de pago

    - Listado de ventas con items

    """

    fecha = _parse_date(fecha_str)

    if not fecha:

        raise ValueError("Fecha inválida")



    ventas = Venta.query.filter(

        Venta.fecha_venta == fecha,

        Venta.estado == "completada"

    ).order_by(Venta.created_at.desc()).all()



    totales = db.session.query(

        func.count(Venta.id).label("cantidad"),

        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total"),

        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),

        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),

        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento")

    ).filter(

        Venta.fecha_venta == fecha,

        Venta.estado == "completada"

    ).first()



    metodos_query = db.session.query(

        Venta.tipo_pago,

        func.count(Venta.id).label("cantidad"),

        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total")

    ).filter(

        Venta.fecha_venta == fecha,

        Venta.estado == "completada"

    ).group_by(Venta.tipo_pago).all()



    doc = SimpleDocTemplate(

        buffer,

        pagesize=letter,

        rightMargin=0.5 * inch,

        leftMargin=0.5 * inch,

        topMargin=0.5 * inch,

        bottomMargin=0.5 * inch

    )



    styles = getSampleStyleSheet()

    elements = []



    # Encabezado

    elements.append(Paragraph(titulo, styles["Title"]))

    elements.append(Paragraph(

        f"Fecha: {fecha.strftime('%Y-%m-%d')}",

        styles["Heading3"]

    ))

    elements.append(Paragraph(

        f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",

        styles["Normal"]

    ))

    elements.append(Spacer(1, 16))



    # Resumen del día

    resumen_data = [

        ["Total Ventas", "Monto Total", "Subtotal", "Impuestos", "Descuento"],

        [

            int(totales.cantidad or 0),

            f"${_to_float(totales.total):,.2f}",

            f"${_to_float(totales.subtotal):,.2f}",

            f"${_to_float(totales.impuestos):,.2f}",

            f"${_to_float(totales.descuento):,.2f}",

        ]

    ]



    resumen_table = Table(resumen_data, colWidths=[1.2*inch, 1.5*inch, 1.5*inch, 1.2*inch, 1.2*inch])

    resumen_table.setStyle(TableStyle([

        ("BACKGROUND", (0, 0), (-1, 0), colors.darkgreen),

        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),

        ("ALIGN", (0, 0), (-1, -1), "CENTER"),

        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),

        ("BACKGROUND", (0, 1), (-1, 1), colors.lightgreen),

        ("GRID", (0, 0), (-1, -1), 1, colors.black),

    ]))



    elements.append(resumen_table)

    elements.append(Spacer(1, 12))



    # Métodos de pago

    if metodos_query:

        elements.append(Paragraph("MÉTODOS DE PAGO", styles["Heading2"]))



        metodos_data = [["Método", "Cantidad", "Total", "%"]]

        total_dia = _to_float(totales.total)



        for m in metodos_query:

            m_total = _to_float(m.total)

            porcentaje = (m_total / total_dia * 100) if total_dia > 0 else 0



            metodos_data.append([

                (m.tipo_pago or "").upper(),

                int(m.cantidad or 0),

                f"${m_total:,.2f}",

                f"{porcentaje:.1f}%"

            ])



        metodos_table = Table(metodos_data, colWidths=[1.5*inch, 1*inch, 1.5*inch, 1*inch])

        metodos_table.setStyle(TableStyle([

            ("BACKGROUND", (0, 0), (-1, 0), colors.grey),

            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),

            ("ALIGN", (0, 0), (-1, -1), "CENTER"),

            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),

        ]))



        elements.append(metodos_table)

        elements.append(Spacer(1, 12))



    # Listado de ventas + items

    if ventas:

        elements.append(Paragraph(f"VENTAS DEL DÍA ({len(ventas)})", styles["Heading2"]))

        elements.append(Spacer(1, 6))



        for i, venta in enumerate(ventas, 1):

            venta_header = f"Venta #{venta.id} - {venta.created_at.strftime('%H:%M:%S') if venta.created_at else ''}"

            elements.append(Paragraph(venta_header, styles["Heading3"]))



            info_data = [

                ["Cliente", venta.cliente.nombre_completo if venta.cliente else "Consumidor Final"],

                ["Usuario", venta.usuario.nombre_completo if venta.usuario else ""],

                ["Total", f"${_to_float(venta.total):,.2f}"],

                ["Método", (venta.tipo_pago or "").upper()],

            ]



            info_table = Table(info_data, colWidths=[1.5*inch, 4*inch])

            info_table.setStyle(TableStyle([

                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),

                ("ALIGN", (0, 0), (0, -1), "LEFT"),

                ("ALIGN", (1, 0), (1, -1), "LEFT"),

                ("BACKGROUND", (0, 0), (-1, -1), colors.whitesmoke),

            ]))



            elements.append(info_table)

            elements.append(Spacer(1, 6))



            # Items

            if venta.detalles:

                items_data = [["Producto", "Cant", "Precio", "Subtotal"]]



                for detalle in venta.detalles:

                    items_data.append([

                        detalle.producto.nombre if detalle.producto else "N/A",

                        int(detalle.cantidad or 0),

                        f"${_to_float(detalle.precio_unitario):,.2f}",

                        f"${_to_float(detalle.subtotal):,.2f}",

                    ])



                items_data.append(["TOTAL", "", "", f"${_to_float(venta.total):,.2f}"])



                items_table = Table(items_data, colWidths=[3*inch, 0.6*inch, 1*inch, 1.2*inch])

                items_table.setStyle(TableStyle([

                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),

                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),

                    ("ALIGN", (1, 0), (-1, -1), "RIGHT"),

                    ("GRID", (0, 0), (-1, -2), 0.5, colors.grey),

                    ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),

                    ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),

                    ("BACKGROUND", (0, -1), (-1, -1), colors.lightblue),

                ]))



                elements.append(items_table)



            elements.append(Spacer(1, 10))



            # ✅ PageBreak real (mejor que Spacer) cada 3 ventas

            if i % 3 == 0 and i < len(ventas):

                elements.append(PageBreak())



    else:

        elements.append(Paragraph("No hay ventas registradas para este día", styles["Heading3"]))



    elements.append(Spacer(1, 16))

    elements.append(Paragraph("Fin del reporte", styles["Italic"]))



    doc.build(elements)

    return buffer





# -------------------------------------------------------------------

# PDF: Mensual (por año)

# -------------------------------------------------------------------



def generar_pdf_mensual(buffer, anio_str, titulo):

    """

    Genera PDF horizontal con ventas mensuales de un año.

    """

    try:

        anio = int(anio_str)

    except ValueError:

        raise ValueError("Año inválido")



    # Obtener datos mensuales

    resultados = db.session.query(

        extract('month', Venta.fecha_venta).label('mes'),

        func.count(Venta.id).label("cantidad_ventas"),

        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total_ventas"),

        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),

        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),

        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento")

    ).filter(

        extract('year', Venta.fecha_venta) == anio,

        Venta.estado == "completada"

    ).group_by(

        extract('month', Venta.fecha_venta)

    ).order_by(

        extract('month', Venta.fecha_venta)

    ).all()



    # Crear array de 12 meses

    meses_nombres = ["Ene", "Feb", "Mar", "Abr", "May", "Jun",

                     "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]



    meses_data = []

    for mes_num in range(1, 13):

        mes_result = next((r for r in resultados if int(r.mes) == mes_num), None)

        if mes_result:

            meses_data.append({

                "mes": mes_num,

                "nombre": meses_nombres[mes_num-1],

                "cantidad": int(mes_result.cantidad_ventas or 0),

                "total": _to_float(mes_result.total_ventas),

                "subtotal": _to_float(mes_result.subtotal),

                "impuestos": _to_float(mes_result.impuestos),

                "descuento": _to_float(mes_result.descuento)

            })

        else:

            meses_data.append({

                "mes": mes_num,

                "nombre": meses_nombres[mes_num-1],

                "cantidad": 0,

                "total": 0.0,

                "subtotal": 0.0,

                "impuestos": 0.0,

                "descuento": 0.0

            })



    doc = SimpleDocTemplate(

        buffer,

        pagesize=landscape(letter),

        rightMargin=0.5 * inch,

        leftMargin=0.5 * inch,

        topMargin=0.5 * inch,

        bottomMargin=0.5 * inch

    )



    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(

        "CustomTitle",

        parent=styles["Title"],

        fontSize=16,

        spaceAfter=6,

        alignment=TA_CENTER

    )



    elements = []



    elements.append(Paragraph(titulo, title_style))

    elements.append(Paragraph(

        f"Año: {anio}",

        styles["Heading3"]

    ))

    elements.append(Paragraph(

        f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",

        styles["Normal"]

    ))

    elements.append(Spacer(1, 16))



    # Resumen del año

    total_ventas = sum(m["cantidad"] for m in meses_data)

    total_monto = sum(m["total"] for m in meses_data)

    meses_con_ventas = [m for m in meses_data if m["cantidad"] > 0]



    resumen_data = [

        ["Año", "Meses con Ventas", "Total Ventas", "Monto Total", "Promedio Mensual"],

        [

            anio,

            len(meses_con_ventas),

            total_ventas,

            f"${total_monto:,.2f}",

            f"${(total_monto / len(meses_con_ventas)):,.2f}" if meses_con_ventas else "$0.00"

        ]

    ]



    resumen_table = Table(resumen_data, colWidths=[1.5*inch, 1.5*inch, 1.5*inch, 2*inch, 2*inch])

    resumen_table.setStyle(TableStyle([

        ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),

        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),

        ("ALIGN", (0, 0), (-1, -1), "CENTER"),

        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),

        ("BACKGROUND", (0, 1), (-1, 1), colors.lightblue),

        ("GRID", (0, 0), (-1, -1), 1, colors.black),

    ]))



    elements.append(resumen_table)

    elements.append(Spacer(1, 16))



    # Tabla principal por mes

    elements.append(Paragraph("DETALLE POR MES", styles["Heading2"]))



    headers = ["Mes", "Ventas", "Total", "Subtotal", "Impuestos", "Descuento", "Prom/Venta"]

    table_data = [headers]



    for mes in meses_data:

        cant = mes["cantidad"]

        total = mes["total"]

        promedio = (total / cant) if cant > 0 else 0



        table_data.append([

            mes["nombre"],

            cant,

            f"${total:,.2f}",

            f"${mes['subtotal']:,.2f}",

            f"${mes['impuestos']:,.2f}",

            f"${mes['descuento']:,.2f}",

            f"${promedio:,.2f}"

        ])



    # Añadir totales

    table_data.append([

        "TOTAL AÑO",

        total_ventas,

        f"${total_monto:,.2f}",

        f"${sum(m['subtotal'] for m in meses_data):,.2f}",

        f"${sum(m['impuestos'] for m in meses_data):,.2f}",

        f"${sum(m['descuento'] for m in meses_data):,.2f}",

        f"${(total_monto / total_ventas):,.2f}" if total_ventas > 0 else "$0.00"

    ])



    col_widths = [1*inch, 0.8*inch, 1.2*inch, 1.2*inch, 1*inch, 1*inch, 1.2*inch]



    main_table = Table(table_data, colWidths=col_widths, repeatRows=1)

    main_table.setStyle(TableStyle([

        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),

        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),

        ("ALIGN", (0, 0), (-1, -1), "CENTER"),

        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),

        ("FONTSIZE", (0, 0), (-1, 0), 9),

        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),

        ("BACKGROUND", (0, 1), (-1, -2), colors.beige),

        ("GRID", (0, 0), (-1, -2), 0.5, colors.grey),

        ("BACKGROUND", (0, -1), (-1, -1), colors.lightgreen),

        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),

        ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),

    ]))



    elements.append(main_table)

    elements.append(Spacer(1, 16))



    elements.append(Paragraph(f"Reporte anual {anio} - Sistema de Ventas", styles["Italic"]))



    doc.build(elements)

    return buffer





# -------------------------------------------------------------------

# PDF: Anual (por rango de años)

# -------------------------------------------------------------------



def generar_pdf_anual(buffer, desde_anio_str, hasta_anio_str, limit_str, titulo):

    """

    Genera PDF horizontal con ventas anuales.

    """

    # Determinar rango

    if desde_anio_str and hasta_anio_str:

        try:

            desde = int(desde_anio_str)

            hasta = int(hasta_anio_str)

            if desde > hasta:

                raise ValueError("Año 'desde' no puede ser mayor que 'hasta'")

        except ValueError as e:

            raise ValueError(f"Años inválidos: {e}")

    else:

        # Usar limit

        try:

            limit = int(limit_str or "5")

            hasta = date.today().year

            desde = hasta - limit + 1

        except ValueError:

            raise ValueError("Parámetro 'limit' inválido")



    # Obtener datos anuales

    resultados = db.session.query(

        extract('year', Venta.fecha_venta).label('anio'),

        func.count(Venta.id).label("cantidad_ventas"),

        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total_ventas")

    ).filter(

        extract('year', Venta.fecha_venta).between(desde, hasta),

        Venta.estado == "completada"

    ).group_by(

        extract('year', Venta.fecha_venta)

    ).order_by(

        extract('year', Venta.fecha_venta).desc()

    ).all()



    # Formatear resultados

    anios_data = []

    for res in resultados:

        anios_data.append({

            "anio": int(res.anio),

            "cantidad": int(res.cantidad_ventas or 0),

            "total": _to_float(res.total_ventas)

        })



    # Ordenar descendente

    anios_data.sort(key=lambda x: x["anio"], reverse=True)



    doc = SimpleDocTemplate(

        buffer,

        pagesize=landscape(letter),

        rightMargin=0.5 * inch,

        leftMargin=0.5 * inch,

        topMargin=0.5 * inch,

        bottomMargin=0.5 * inch

    )



    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(

        "CustomTitle",

        parent=styles["Title"],

        fontSize=16,

        spaceAfter=6,

        alignment=TA_CENTER

    )



    elements = []



    elements.append(Paragraph(titulo, title_style))



    if desde_anio_str and hasta_anio_str:

        elements.append(Paragraph(

            f"Período: {desde} - {hasta}",

            styles["Heading3"]

        ))

    else:

        elements.append(Paragraph(

            f"Últimos {len(anios_data)} años",

            styles["Heading3"]

        ))



    elements.append(Paragraph(

        f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",

        styles["Normal"]

    ))

    elements.append(Spacer(1, 16))



    # Resumen del período

    total_ventas = sum(a["cantidad"] for a in anios_data)

    total_monto = sum(a["total"] for a in anios_data)



    resumen_data = [

        ["Años", "Total Ventas", "Monto Total", "Promedio Anual", "Promedio por Venta"],

        [

            len(anios_data),

            total_ventas,

            f"${total_monto:,.2f}",

            f"${(total_monto / len(anios_data)):,.2f}" if anios_data else "$0.00",

            f"${(total_monto / total_ventas):,.2f}" if total_ventas > 0 else "$0.00"

        ]

    ]



    resumen_table = Table(resumen_data, colWidths=[1.2*inch, 1.5*inch, 2*inch, 1.8*inch, 1.8*inch])

    resumen_table.setStyle(TableStyle([

        ("BACKGROUND", (0, 0), (-1, 0), colors.darkgreen),

        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),

        ("ALIGN", (0, 0), (-1, -1), "CENTER"),

        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),

        ("BACKGROUND", (0, 1), (-1, 1), colors.lightgreen),

        ("GRID", (0, 0), (-1, -1), 1, colors.black),

    ]))



    elements.append(resumen_table)

    elements.append(Spacer(1, 16))



    # Tabla principal por año

    if anios_data:

        elements.append(Paragraph("DETALLE POR AÑO", styles["Heading2"]))



        headers = ["Año", "Ventas", "Total", "Promedio por Venta", "Crecimiento %"]

        table_data = [headers]



        for i, anio_data in enumerate(anios_data):

            anio = anio_data["anio"]

            cant = anio_data["cantidad"]

            total = anio_data["total"]

            promedio = (total / cant) if cant > 0 else 0



            # Calcular crecimiento respecto al año anterior

            crecimiento = ""

            if i < len(anios_data) - 1:

                anio_anterior = anios_data[i + 1]["total"]

                if anio_anterior > 0:

                    crec = ((total - anio_anterior) / anio_anterior) * 100

                    color = "▲" if crec > 0 else "▼" if crec < 0 else "="

                    crecimiento = f"{color} {crec:+.1f}%"



            table_data.append([

                str(anio),

                cant,

                f"${total:,.2f}",

                f"${promedio:,.2f}",

                crecimiento

            ])



        col_widths = [1*inch, 1*inch, 1.5*inch, 1.5*inch, 1.5*inch]



        main_table = Table(table_data, colWidths=col_widths, repeatRows=1)

        main_table.setStyle(TableStyle([

            ("BACKGROUND", (0, 0), (-1, 0), colors.grey),

            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),

            ("ALIGN", (0, 0), (-1, -1), "CENTER"),

            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),

            ("FONTSIZE", (0, 0), (-1, 0), 9),

            ("BOTTOMPADDING", (0, 0), (-1, 0), 6),

            ("BACKGROUND", (0, 1), (-1, -1), colors.beige),

            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),

            ("TEXTCOLOR", (4, 1), (4, -1), lambda r, c, s:

             colors.green if "▲" in str(s) else colors.red if "▼" in str(s) else colors.black),

        ]))



        elements.append(main_table)

    else:

        elements.append(Paragraph("No hay ventas en el período seleccionado", styles["Heading3"]))



    elements.append(Spacer(1, 16))



    # Gráfico de tendencia (simple tabla)

    if len(anios_data) > 1:

        elements.append(Paragraph("TENDENCIA ANUAL", styles["Heading2"]))



        tendencia_data = [["Año", "Total Ventas", "Índice"]]



        # Normalizar para mostrar tendencia

        max_total = max(a["total"] for a in anios_data) if anios_data else 1



        for anio_data in anios_data:

            porcentaje = (anio_data["total"] / max_total) * 100

            barra = "█" * int(porcentaje / 5)  # Cada 5% un bloque



            tendencia_data.append([

                str(anio_data["anio"]),

                f"${anio_data['total']:,.2f}",

                f"{barra} {porcentaje:.1f}%"

            ])



        tendencia_table = Table(tendencia_data, colWidths=[1*inch, 2*inch, 3*inch])

        tendencia_table.setStyle(TableStyle([

            ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),

            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),

            ("ALIGN", (0, 0), (-1, -1), "LEFT"),

            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),

            ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),

        ]))



        elements.append(tendencia_table)



    elements.append(Spacer(1, 16))

    elements.append(Paragraph("Reporte histórico - Sistema de Ventas", styles["Italic"]))



    doc.build(elements)

    return buffer

```

### `app/api/usuarios.py`

- Tamaño: `2649` bytes

- Modificado: `2026-01-16 15:30:18`

```python

from flask import Blueprint, request, jsonify


from flask_jwt_extended import jwt_required, get_jwt_identity





from app.extensions import db


from app.models.usuario import Usuario


from app.middleware.roles import role_required


from .base import handle_db_errors





bp = Blueprint("usuarios", __name__)








@bp.get("")


@jwt_required()


@role_required("admin", "supervisor")


@handle_db_errors


def list_usuarios():


    """


    GET /api/usuarios?q=texto


    Devuelve lista de usuarios (activos e inactivos).


    """


    q = (request.args.get("q") or "").strip()





    query = Usuario.query


    if q:


        like = f"%{q}%"


        query = query.filter(


            (Usuario.username.ilike(like)) |


            (Usuario.email.ilike(like)) |


            (Usuario.nombre.ilike(like)) |


            (Usuario.apellido.ilike(like))


        )





    items = query.order_by(Usuario.id.desc()).limit(200).all()


    return jsonify([u.to_public() for u in items]), 200








@bp.get("/<int:uid>")


@jwt_required()


@role_required("admin", "supervisor")


@handle_db_errors


def get_usuario(uid: int):


    """


    GET /api/usuarios/<id>


    """


    u = Usuario.query.get_or_404(uid)


    return jsonify(u.to_public()), 200








@bp.patch("/<int:uid>")


@jwt_required()


@role_required("admin")  # solo admin edita


@handle_db_errors


def update_usuario(uid: int):


    """


    PATCH /api/usuarios/<id>


    Permite editar datos del usuario.


    """


    u = Usuario.query.get_or_404(uid)


    data = request.get_json(silent=True) or {}





    # Campos permitidos a editar


    permitidos = {


        "nombre",


        "apellido",


        "email",


        "rol",


        "puede_anular",


        "puede_eliminar",


        "limite_descuento",


    }





    for k, v in data.items():


        if k in permitidos:


            setattr(u, k, v)





    # Si querés permitir cambio de password por admin:


    if data.get("password"):


        u.set_password(data["password"])





    db.session.commit()


    return jsonify(u.to_public()), 200








@bp.patch("/<int:uid>/toggle")


@jwt_required()


@role_required("admin")  # solo admin activa/desactiva


@handle_db_errors


def toggle_usuario(uid: int):


    """


    PATCH /api/usuarios/<id>/toggle


    Activa/Desactiva usuario.


    """


    u = Usuario.query.get_or_404(uid)





    # Evitar que el admin se desactive a sí mismo


    current_id = int(get_jwt_identity())


    if u.id == current_id:


        return jsonify({"error": "No puedes desactivar tu propio usuario"}), 400





    u.activo = not bool(u.activo)


    db.session.commit()


    return jsonify(u.to_public()), 200

```

### `app/extensions.py`

- Tamaño: `216` bytes

- Modificado: `2025-12-28 21:59:54`

```python

from flask_sqlalchemy import SQLAlchemy

from flask_migrate import Migrate

from flask_jwt_extended import JWTManager

from flask_cors import CORS



db = SQLAlchemy()

migrate = Migrate()

jwt = JWTManager()

cors = CORS()

```

### `app/middleware/__init__.py`

- Tamaño: `0` bytes

- Modificado: `2026-01-16 15:33:44`

```python



```

### `app/middleware/roles.py`

- Tamaño: `709` bytes

- Modificado: `2026-01-16 05:46:44`

```python

from functools import wraps

from flask import jsonify

from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity

from app.models.usuario import Usuario



def role_required(*roles):

    def decorator(fn):

        @wraps(fn)

        def wrapper(*args, **kwargs):

            verify_jwt_in_request()

            user_id = int(get_jwt_identity())



            user = Usuario.query.get(user_id)

            if not user or not user.activo:

                return jsonify({"error": "Usuario no válido"}), 401

            if roles and user.rol not in roles:

                return jsonify({"error": "No autorizado"}), 403

            return fn(*args, **kwargs)

        return wrapper

    return decorator

```

### `app/models/__init__.py`

- Tamaño: `358` bytes

- Modificado: `2026-01-16 17:25:50`

```python

# app/models/__init__.py

from .base import BaseModel

from .usuario import Usuario

from .cliente import Cliente

from .proveedor import Proveedor

from .producto import Producto

from .venta import Venta, DetalleVenta, Pago



__all__ = [

    'BaseModel',

    'Usuario',

    'Cliente',

    'Proveedor',

    'Producto',

    'Venta',

    'DetalleVenta',

    'Pago'

]

```

### `app/models/base.py`

- Tamaño: `755` bytes

- Modificado: `2025-12-28 21:59:54`

```python

from sqlalchemy import func

from app.extensions import db



class BaseModel(db.Model):

    __abstract__ = True



    id = db.Column(db.Integer, primary_key=True)

    activo = db.Column(db.Boolean, nullable=False, default=True)



    created_at = db.Column(db.DateTime, nullable=False, server_default=func.now())

    updated_at = db.Column(db.DateTime, nullable=False, server_default=func.now(), onupdate=func.now())



    def soft_delete(self):

        self.activo = False



    def to_dict_base(self):

        return {

            "id": self.id,

            "activo": self.activo,

            "created_at": self.created_at.isoformat() if self.created_at else None,

            "updated_at": self.updated_at.isoformat() if self.updated_at else None,

        }

```

### `app/models/cliente.py`

- Tamaño: `2143` bytes

- Modificado: `2025-12-28 21:59:54`

```python

from sqlalchemy import CheckConstraint

from app.extensions import db

from .base import BaseModel



class Cliente(BaseModel):

    __tablename__ = "clientes"



    tipo = db.Column(db.String(20), nullable=False, default="natural")  # natural, juridica

    nombre = db.Column(db.String(200), nullable=False)

    apellido = db.Column(db.String(200))

    razon_social = db.Column(db.String(300))



    cedula = db.Column(db.String(20), unique=True)

    ruc = db.Column(db.String(20), unique=True)



    email = db.Column(db.String(200))

    telefono = db.Column(db.String(50))



    direccion = db.Column(db.Text)

    ciudad = db.Column(db.String(100))



    limite_credito = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    saldo_pendiente = db.Column(db.Numeric(10, 2), nullable=False, default=0)



    es_general = db.Column(db.Boolean, nullable=False, default=False)



    __table_args__ = (

        CheckConstraint("limite_credito >= saldo_pendiente", name="ck_credito_ok"),

    )



    @property

    def nombre_completo(self):

        if self.tipo == "juridica":

            return self.razon_social or self.nombre

        return f"{self.nombre} {self.apellido or ''}".strip()



    @classmethod

    def crear_consumidor_final(cls):

        return cls(

            tipo="natural",

            nombre="Consumidor Final",

            ruc="9999999999999",

            es_general=True,

        )



    def to_dict(self):

        return {

            **self.to_dict_base(),

            "tipo": self.tipo,

            "nombre": self.nombre,

            "apellido": self.apellido,

            "razon_social": self.razon_social,

            "nombre_completo": self.nombre_completo,

            "cedula": self.cedula,

            "ruc": self.ruc,

            "email": self.email,

            "telefono": self.telefono,

            "direccion": self.direccion,

            "ciudad": self.ciudad,

            "limite_credito": float(self.limite_credito),

            "saldo_pendiente": float(self.saldo_pendiente),

            "credito_disponible": float(self.limite_credito - self.saldo_pendiente),

            "es_general": self.es_general,

        }

```

### `app/models/producto.py`

- Tamaño: `6079` bytes

- Modificado: `2026-01-16 17:24:16`

```python

# app/models/producto.py

from sqlalchemy import CheckConstraint

from datetime import date

from app.extensions import db

from .base import BaseModel



class Producto(BaseModel):

    __tablename__ = "productos"



    codigo = db.Column(db.String(50), unique=True, nullable=False, index=True)

    codigo_barras = db.Column(db.String(100), unique=True, index=True)



    # Relación con proveedor

    proveedor_id = db.Column(db.Integer, db.ForeignKey('proveedores.id'))

    proveedor = db.relationship('Proveedor', backref='productos')



    nombre = db.Column(db.String(200), nullable=False, index=True)

    descripcion = db.Column(db.Text)



    # Categorización

    categoria = db.Column(db.String(100), default="general")

    unidad_medida = db.Column(db.String(50), default="unidad")  # unidad, kg, litro, etc.

    marca = db.Column(db.String(100))



    # Precios

    precio_compra = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    precio_venta = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    precio_mayorista = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    margen_ganancia = db.Column(db.Numeric(5, 2), nullable=False, default=30.0)  # porcentaje



    # Stock

    stock_actual = db.Column(db.Integer, nullable=False, default=0)

    stock_minimo = db.Column(db.Integer, nullable=False, default=5)

    stock_maximo = db.Column(db.Integer, nullable=False, default=100)



    # Fechas importantes

    fecha_ingreso = db.Column(db.Date, nullable=False, default=date.today)

    fecha_ultima_compra = db.Column(db.Date)

    fecha_ultima_venta = db.Column(db.Date)



    # Control de inventario

    controla_stock = db.Column(db.Boolean, nullable=False, default=True)

    ubicacion = db.Column(db.String(100))  # estante, pasillo, etc.



    # Impuestos

    tiene_iva = db.Column(db.Boolean, nullable=False, default=True)

    porcentaje_impuesto = db.Column(db.Numeric(5, 2), nullable=False, default=12.0)



    # Tipo de producto

    es_servicio = db.Column(db.Boolean, nullable=False, default=False)

    es_perecible = db.Column(db.Boolean, nullable=False, default=False)



    # Fechas para productos perecederos

    fecha_caducidad = db.Column(db.Date)

    dias_caducidad = db.Column(db.Integer)  # días para caducar después de fabricación



    # Estadísticas

    total_comprado = db.Column(db.Integer, nullable=False, default=0)  # unidades compradas históricamente

    total_vendido = db.Column(db.Integer, nullable=False, default=0)   # unidades vendidas históricamente



    __table_args__ = (

        CheckConstraint("stock_actual >= 0", name="ck_stock_no_negativo"),

        CheckConstraint("precio_venta >= precio_compra", name="ck_precio_venta_mayor"),

        CheckConstraint("stock_minimo >= 0", name="ck_stock_minimo_positivo"),

        CheckConstraint("stock_maximo > stock_minimo", name="ck_stock_maximo_mayor"),

    )



    @property

    def alerta_stock_bajo(self):

        return self.stock_actual <= self.stock_minimo



    @property

    def alerta_stock_sobre(self):

        return self.stock_actual >= self.stock_maximo



    @property

    def dias_en_inventario(self):

        if self.fecha_ingreso:

            return (date.today() - self.fecha_ingreso).days

        return 0



    @property

    def valor_inventario(self):

        return float(self.precio_compra) * self.stock_actual



    @property

    def rotacion(self):

        if self.total_vendido > 0 and self.dias_en_inventario > 0:

            return (self.total_vendido / self.dias_en_inventario) * 30  # estimado mensual

        return 0



    def to_dict(self):

        return {

            **self.to_dict_base(),

            "codigo": self.codigo,

            "codigo_barras": self.codigo_barras,

            "proveedor_id": self.proveedor_id,

            "proveedor_nombre": self.proveedor.nombre if self.proveedor else None,

            "nombre": self.nombre,

            "descripcion": self.descripcion,

            "categoria": self.categoria,

            "unidad_medida": self.unidad_medida,

            "marca": self.marca,

            "precio_compra": float(self.precio_compra),

            "precio_venta": float(self.precio_venta),

            "precio_mayorista": float(self.precio_mayorista),

            "margen_ganancia": float(self.margen_ganancia),

            "stock_actual": self.stock_actual,

            "stock_minimo": self.stock_minimo,

            "stock_maximo": self.stock_maximo,

            "fecha_ingreso": self.fecha_ingreso.isoformat() if self.fecha_ingreso else None,

            "fecha_ultima_compra": self.fecha_ultima_compra.isoformat() if self.fecha_ultima_compra else None,

            "fecha_ultima_venta": self.fecha_ultima_venta.isoformat() if self.fecha_ultima_venta else None,

            "controla_stock": self.controla_stock,

            "ubicacion": self.ubicacion,

            "tiene_iva": self.tiene_iva,

            "porcentaje_impuesto": float(self.porcentaje_impuesto),

            "es_servicio": self.es_servicio,

            "es_perecible": self.es_perecible,

            "fecha_caducidad": self.fecha_caducidad.isoformat() if self.fecha_caducidad else None,

            "dias_caducidad": self.dias_caducidad,

            "total_comprado": self.total_comprado,

            "total_vendido": self.total_vendido,

            "alerta_stock_bajo": self.alerta_stock_bajo,

            "alerta_stock_sobre": self.alerta_stock_sobre,

            "dias_en_inventario": self.dias_en_inventario,

            "valor_inventario": self.valor_inventario,

            "rotacion": self.rotacion,

        }



    def to_dict_cajero(self):

        return {

            "id": self.id,

            "codigo": self.codigo,

            "codigo_barras": self.codigo_barras,

            "nombre": self.nombre,

            "precio_venta": float(self.precio_venta),

            "stock": self.stock_actual,

            "tiene_iva": self.tiene_iva,

            "porcentaje_impuesto": float(self.porcentaje_impuesto),

            "es_servicio": self.es_servicio,

            "unidad_medida": self.unidad_medida,

        }

```

### `app/models/proveedor.py`

- Tamaño: `1780` bytes

- Modificado: `2026-01-16 17:23:54`

```python

# app/models/proveedor.py


from sqlalchemy import CheckConstraint


from app.extensions import db


from .base import BaseModel





class Proveedor(BaseModel):


    __tablename__ = "proveedores"





    codigo = db.Column(db.String(50), unique=True, nullable=False, index=True)


    nombre = db.Column(db.String(200), nullable=False)


    contacto = db.Column(db.String(200))


    telefono = db.Column(db.String(50))


    email = db.Column(db.String(200))


    direccion = db.Column(db.Text)


    ciudad = db.Column(db.String(100))


    ruc = db.Column(db.String(20), unique=True)





    # Campos para crédito/compras


    plazo_credito = db.Column(db.Integer, nullable=False, default=30)  # días


    limite_credito = db.Column(db.Numeric(10, 2), nullable=False, default=0)


    saldo_pendiente = db.Column(db.Numeric(10, 2), nullable=False, default=0)





    __table_args__ = (


        CheckConstraint("limite_credito >= saldo_pendiente", name="ck_proveedor_credito_ok"),


    )





    @property


    def nombre_completo(self):


        return f"{self.nombre} ({self.codigo})"





    def to_dict(self):


        return {


            **self.to_dict_base(),


            "codigo": self.codigo,


            "nombre": self.nombre,


            "contacto": self.contacto,


            "telefono": self.telefono,


            "email": self.email,


            "direccion": self.direccion,


            "ciudad": self.ciudad,


            "ruc": self.ruc,


            "plazo_credito": self.plazo_credito,


            "limite_credito": float(self.limite_credito),


            "saldo_pendiente": float(self.saldo_pendiente),


            "credito_disponible": float(self.limite_credito - self.saldo_pendiente),


            "nombre_completo": self.nombre_completo,


        }

```

### `app/models/usuario.py`

- Tamaño: `1751` bytes

- Modificado: `2026-01-16 05:29:24`

```python

from werkzeug.security import generate_password_hash, check_password_hash

from app.extensions import db

from .base import BaseModel



class Usuario(BaseModel):

    __tablename__ = "usuarios"



    username = db.Column(db.String(80), unique=True, nullable=False, index=True)

    email = db.Column(db.String(190), unique=True, nullable=False, index=True)



    nombre = db.Column(db.String(120), nullable=False)

    apellido = db.Column(db.String(120))



    password_hash = db.Column(db.String(255), nullable=False)



    rol = db.Column(db.String(30), nullable=False, default="cajero")  # admin, supervisor, cajero, almacen

    puede_anular = db.Column(db.Boolean, nullable=False, default=True)

    puede_eliminar = db.Column(db.Boolean, nullable=False, default=False)

    limite_descuento = db.Column(db.Numeric(5, 2), nullable=False, default=10.0)



    def set_password(self, raw_password: str):

        # Hash seguro y estable (PBKDF2)

        self.password_hash = generate_password_hash(raw_password, method="pbkdf2:sha256", salt_length=16)



    def check_password(self, raw_password: str) -> bool:

        return check_password_hash(self.password_hash, raw_password)



    @property

    def nombre_completo(self):

        return f"{self.nombre} {self.apellido or ''}".strip()



    def to_public(self):

        return {

            **self.to_dict_base(),

            "username": self.username,

            "email": self.email,

            "nombre": self.nombre,

            "apellido": self.apellido,

            "nombre_completo": self.nombre_completo,

            "rol": self.rol,

            "puede_anular": self.puede_anular,

            "puede_eliminar": self.puede_eliminar,

            "limite_descuento": float(self.limite_descuento),

        }

```

### `app/models/venta.py`

- Tamaño: `3574` bytes

- Modificado: `2025-12-28 21:59:54`

```python

from datetime import date

from app.extensions import db

from .base import BaseModel



class Venta(BaseModel):

    __tablename__ = "ventas"



    cliente_id = db.Column(db.Integer, db.ForeignKey("clientes.id"))

    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=False)



    subtotal = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    impuestos = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    descuento = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    total = db.Column(db.Numeric(10, 2), nullable=False, default=0)



    tipo_pago = db.Column(db.String(20), nullable=False, default="efectivo")  # efectivo, tarjeta, transferencia, credito, mixto

    estado = db.Column(db.String(20), nullable=False, default="pendiente")    # pendiente, completada, anulada

    estado_pago = db.Column(db.String(20), nullable=False, default="pendiente")  # pendiente, parcial, pagado, anulado



    monto_pagado = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    cambio = db.Column(db.Numeric(10, 2), nullable=False, default=0)



    fecha_venta = db.Column(db.Date, nullable=False, default=date.today)



    cliente = db.relationship("Cliente", backref="ventas")

    usuario = db.relationship("Usuario", backref="ventas")



    detalles = db.relationship("DetalleVenta", backref="venta", cascade="all, delete-orphan")

    pagos = db.relationship("Pago", backref="venta", cascade="all, delete-orphan")



    def to_dict_cajero(self):

        return {

            "id": self.id,

            "numero": f"V-{self.id:06d}",

            "fecha": self.created_at.isoformat() if self.created_at else None,

            "cliente": self.cliente.nombre_completo if self.cliente else "Consumidor Final",

            "subtotal": float(self.subtotal),

            "impuestos": float(self.impuestos),

            "descuento": float(self.descuento),

            "total": float(self.total),

            "estado": self.estado,

            "estado_pago": self.estado_pago,

            "tipo_pago": self.tipo_pago,

            "monto_pagado": float(self.monto_pagado),

            "cambio": float(self.cambio),

            "items": [

                {

                    "producto_id": d.producto_id,

                    "producto": d.producto.nombre if d.producto else None,

                    "cantidad": d.cantidad,

                    "precio_unitario": float(d.precio_unitario),

                    "subtotal": float(d.subtotal),

                    "impuestos": float(d.impuestos),

                }

                for d in self.detalles

            ],

        }



class DetalleVenta(BaseModel):

    __tablename__ = "detalles_venta"



    venta_id = db.Column(db.Integer, db.ForeignKey("ventas.id"), nullable=False)

    producto_id = db.Column(db.Integer, db.ForeignKey("productos.id"), nullable=False)



    cantidad = db.Column(db.Integer, nullable=False)

    precio_unitario = db.Column(db.Numeric(10, 2), nullable=False)

    subtotal = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    impuestos = db.Column(db.Numeric(10, 2), nullable=False, default=0)



    producto = db.relationship("Producto", backref="detalles_venta")



class Pago(BaseModel):

    __tablename__ = "pagos"



    venta_id = db.Column(db.Integer, db.ForeignKey("ventas.id"), nullable=False)

    monto = db.Column(db.Numeric(10, 2), nullable=False)

    metodo = db.Column(db.String(20), nullable=False)  # efectivo, tarjeta, transferencia

    referencia = db.Column(db.String(100))

    estado = db.Column(db.String(20), nullable=False, default="completado")

```

### `app/seed.py`

- Tamaño: `952` bytes

- Modificado: `2025-12-28 21:59:54`

```python

from flask import Flask

from app.extensions import db

from app.models.usuario import Usuario

from app.models.cliente import Cliente



def seed_cli(app: Flask):

    @app.cli.command("seed")

    def seed():

        # Admin

        admin = Usuario.query.filter_by(username="admin").first()

        if not admin:

            admin = Usuario(

                username="admin",

                email="admin@sistema.local",

                nombre="Administrador",

                apellido=None,

                rol="admin",

                puede_anular=True,

                puede_eliminar=True,

                limite_descuento=50.0,

            )

            admin.set_password("admin123")

            db.session.add(admin)



        # Consumidor Final

        if not Cliente.query.filter_by(es_general=True).first():

            db.session.add(Cliente.crear_consumidor_final())



        db.session.commit()

        print("Seed OK: admin + consumidor final")
```

### `documentar_proyecto.py`

- Tamaño: `10632` bytes
- Modificado: `2026-01-16 04:49:30`

````python
# documentar_proyecto.py

# Genera un SOLO archivo Markdown con el tree y el contenido de los archivos del proyecto.

#

# Ejemplos:

#   python documentar_proyecto.py --root . --out DOCUMENTACION.md

#   python documentar_proyecto.py --root . --out DOCUMENTACION.md --include-env

#

# No truncar NADA:

#   python documentar_proyecto.py --root . --out DOCUMENTACION.md --no-truncate

#

# No truncar SOLO archivos principales (patrones glob):

#   python documentar_proyecto.py --root . --out DOCUMENTACION.md --full "run.py" "config.py" "app/**/*.py"

#

# Nota: Los patrones usan estilo glob:

#   app/**/*.py  -> todos los .py dentro de app y subcarpetas

#   app/refrigeracion/routes.py -> un archivo específico



from __future__ import annotations



import argparse

import os

from pathlib import Path

from datetime import datetime

from typing import List, Tuple, Optional

from fnmatch import fnmatch



# -------------------------------

# EXCLUSIONES POR DEFECTO

# -------------------------------

EXCLUDE_DIRS_DEFAULT = {

    "venv", ".venv", "__pycache__", ".git", ".idea", ".vscode",

    "node_modules", "dist", "build", ".mypy_cache", ".pytest_cache",

    ".ruff_cache", ".tox", ".history", ".cache"

}



EXCLUDE_FILES_DEFAULT = {

    ".DS_Store", "Thumbs.db"

}



EXCLUDE_EXT_DEFAULT = {

    ".pyc", ".pyo", ".pyd", ".so", ".dll", ".exe", ".bin", ".class", ".o",

    ".a", ".lib", ".zip", ".7z", ".rar", ".tar", ".gz", ".bz2", ".xz",

    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".tiff",

    ".mp3", ".wav", ".mp4", ".avi", ".mov", ".mkv", ".pdf", ".db",

    ".sqlite", ".sqlite3"

}



EXCLUDE_NAME_PATTERNS_DEFAULT = {

    ".env",

}



# -------------------------------

# Helpers

# -------------------------------

def guess_lang(path: Path) -> str:

    ext = path.suffix.lower()

    mapping = {

        ".py": "python",

        ".js": "javascript",

        ".ts": "typescript",

        ".jsx": "javascript",

        ".tsx": "typescript",

        ".html": "html",

        ".css": "css",

        ".scss": "scss",

        ".json": "json",

        ".yml": "yaml",

        ".yaml": "yaml",

        ".sql": "sql",

        ".md": "markdown",

        ".txt": "text",

        ".ini": "ini",

        ".env": "bash",

        ".sh": "bash",

        ".bat": "bat",

        ".ps1": "powershell",

        ".java": "java",

        ".cs": "csharp",

        ".xml": "xml",

    }

    return mapping.get(ext, "")



def is_text_file(path: Path) -> bool:

    try:

        with open(path, "rb") as f:

            chunk = f.read(4096)

        if b"\x00" in chunk:

            return False

        return True

    except Exception:

        return False



def should_exclude_file(

    path: Path,

    exclude_files: set,

    exclude_ext: set,

    exclude_name_patterns: set,

    include_env: bool

) -> bool:

    name = path.name



    if name in exclude_files:

        return True



    if path.suffix.lower() in exclude_ext:

        return True



    if not include_env:

        for pat in exclude_name_patterns:

            if name == pat or name.startswith(pat + "."):

                return True



    return False



def should_exclude_dir(dir_name: str, exclude_dirs: set) -> bool:

    return dir_name in exclude_dirs



def build_tree(root: Path, files: List[Path]) -> str:

    root_name = root.name

    lines = [f"{root_name}/"]



    rels = [p.relative_to(root) for p in files]

    rels_sorted = sorted(rels, key=lambda x: str(x).lower())



    seen_dirs = set()

    for rel in rels_sorted:

        parts = rel.parts

        for i in range(1, len(parts)):

            d = Path(*parts[:i])

            if d not in seen_dirs:

                indent = "  " * i

                lines.append(f"{indent}{d.name}/")

                seen_dirs.add(d)

        indent = "  " * len(parts)

        lines.append(f"{indent}{parts[-1]}")



    return "\n".join(lines)



def read_file_limited(path: Path, max_bytes: Optional[int], max_lines: int) -> Tuple[str, bool]:

    """

    Lee el archivo con límites (streaming, no carga todo si hay límite).

    max_bytes:

      - None o <=0 => sin límite

    max_lines:

      - 0 => sin límite

    """

    truncated = False



    with open(path, "rb") as f:

        if max_bytes is None or max_bytes <= 0:

            raw = f.read()

        else:

            raw = f.read(max_bytes + 1)

            if len(raw) > max_bytes:

                raw = raw[:max_bytes]

                truncated = True



    try:

        text = raw.decode("utf-8", errors="replace")

    except Exception:

        text = raw.decode(errors="replace")



    if max_lines and max_lines > 0:

        lines = text.splitlines()

        if len(lines) > max_lines:

            text = "\n".join(lines[:max_lines])

            truncated = True



    return text, truncated



def collect_files(

    root: Path,

    exclude_dirs: set,

    exclude_files: set,

    exclude_ext: set,

    exclude_name_patterns: set,

    include_env: bool

) -> List[Path]:

    all_files: List[Path] = []



    for dirpath, dirnames, filenames in os.walk(root):

        dirnames[:] = [d for d in dirnames if not should_exclude_dir(d, exclude_dirs)]



        for fname in filenames:

            fpath = Path(dirpath) / fname



            if should_exclude_file(

                fpath, exclude_files=exclude_files, exclude_ext=exclude_ext,

                exclude_name_patterns=exclude_name_patterns, include_env=include_env

            ):

                continue



            try:

                _ = fpath.relative_to(root)

            except Exception:

                continue



            all_files.append(fpath)



    all_files.sort(key=lambda p: str(p.relative_to(root)).lower())

    return all_files



def _normalize_rel(rel: Path) -> str:

    # Para que los globs funcionen igual en Windows/Linux

    return rel.as_posix()



def matches_any_pattern(rel_posix: str, patterns: List[str]) -> bool:

    for pat in patterns:

        # normalizamos patrón también

        pat_norm = pat.replace("\\", "/")

        if fnmatch(rel_posix, pat_norm):

            return True

    return False



# -------------------------------

# Main

# -------------------------------

def main():

    parser = argparse.ArgumentParser(description="Documenta un proyecto en un archivo Markdown.")

    parser.add_argument("--root", required=True, help="Ruta raíz del proyecto (ej: .)")

    parser.add_argument("--out", required=True, help="Archivo de salida Markdown (ej: DOCUMENTACION.md)")



    parser.add_argument("--include-env", action="store_true", help="Incluye .env y .env.* (por defecto se excluye)")

    parser.add_argument("--max-bytes", type=int, default=300_000, help="Máximo bytes por archivo (default 300000)")

    parser.add_argument("--max-lines", type=int, default=1500, help="Máximo líneas por archivo (default 1500). 0 = sin límite")



    # NUEVO:

    parser.add_argument("--no-truncate", action="store_true", help="No trunca ningún archivo (sin límites)")

    parser.add_argument("--full", nargs="*", default=[], help="Patrones glob de archivos que NO se truncarán")



    args = parser.parse_args()



    root = Path(args.root).resolve()

    out = Path(args.out).resolve()



    if not root.exists() or not root.is_dir():

        raise SystemExit(f"ERROR: --root no existe o no es carpeta: {root}")



    exclude_dirs = set(EXCLUDE_DIRS_DEFAULT)

    exclude_files = set(EXCLUDE_FILES_DEFAULT)

    exclude_ext = set(EXCLUDE_EXT_DEFAULT)

    exclude_name_patterns = set(EXCLUDE_NAME_PATTERNS_DEFAULT)



    files = collect_files(

        root=root,

        exclude_dirs=exclude_dirs,

        exclude_files=exclude_files,

        exclude_ext=exclude_ext,

        exclude_name_patterns=exclude_name_patterns,

        include_env=args.include_env

    )



    tree = build_tree(root, files)



    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")



    out.parent.mkdir(parents=True, exist_ok=True)



    with open(out, "w", encoding="utf-8") as f:

        f.write("# Documentación del Proyecto\n\n")

        f.write(f"**Ruta raíz:** `{root}`  \n")

        f.write(f"**Generado:** `{now}`  \n")

        f.write(f"**Archivos incluidos:** `{len(files)}`  \n\n")



        f.write("## Exclusiones por defecto\n")

        f.write("- Directorios: " + ", ".join(sorted(exclude_dirs)) + "\n")

        f.write("- Archivos: " + ", ".join(sorted(exclude_files)) + "\n")

        f.write("- Extensiones: " + ", ".join(sorted(exclude_ext)) + "\n")

        if not args.include_env:

            f.write("- Nota: `.env` se excluye (usa `--include-env` si lo quieres incluir)\n")

        f.write("\n")



        f.write("## Árbol del proyecto (tree)\n\n")

        f.write("```text\n")

        f.write(tree + "\n")

        f.write("```\n\n")



        f.write("## Contenido de archivos\n\n")



        for path in files:

            rel = path.relative_to(root)

            rel_posix = _normalize_rel(rel)



            if not is_text_file(path):

                f.write(f"### `{rel_posix}`\n\n")

                f.write("> Archivo omitido: parece binario o no legible como texto.\n\n")

                continue



            # Determinar límites por archivo

            if args.no_truncate or matches_any_pattern(rel_posix, args.full):

                max_bytes = None     # sin límite

                max_lines = 0        # sin límite

            else:

                max_bytes = args.max_bytes

                max_lines = args.max_lines



            try:

                content, truncated = read_file_limited(path, max_bytes=max_bytes, max_lines=max_lines)

            except Exception as e:

                f.write(f"### `{rel_posix}`\n\n")

                f.write(f"> No se pudo leer el archivo: `{e}`\n\n")

                continue



            size = path.stat().st_size

            mtime = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")

            lang = guess_lang(path)



            f.write(f"### `{rel_posix}`\n\n")

            f.write(f"- Tamaño: `{size}` bytes  \n")

            f.write(f"- Modificado: `{mtime}`  \n")

            if truncated:

                f.write("- Nota: **TRUNCADO** por límite (bytes/líneas)\n")

            f.write("\n")



            f.write(f"```{lang}\n")

            f.write(content.rstrip() + "\n")

            f.write("```\n\n")



    print(f"✅ Documentación generada en: {out}")



if __name__ == "__main__":

    main()
````

### `migrations/alembic.ini`

- Tamaño: `857` bytes
- Modificado: `2026-01-16 18:51:30`

```ini
# A generic, single database configuration.

[alembic]
# template used to generate migration files
# file_template = %%(rev)s_%%(slug)s

# set to 'true' to run the environment during
# the 'revision' command, regardless of autogenerate
# revision_environment = false


# Logging configuration
[loggers]
keys = root,sqlalchemy,alembic,flask_migrate

[handlers]
keys = console

[formatters]
keys = generic

[logger_root]
level = WARN
handlers = console
qualname =

[logger_sqlalchemy]
level = WARN
handlers =
qualname = sqlalchemy.engine

[logger_alembic]
level = INFO
handlers =
qualname = alembic

[logger_flask_migrate]
level = INFO
handlers =
qualname = flask_migrate

[handler_console]
class = StreamHandler
args = (sys.stderr,)
level = NOTSET
formatter = generic

[formatter_generic]
format = %(levelname)-5.5s [%(name)s] %(message)s
datefmt = %H:%M:%S
```

### `migrations/env.py`

- Tamaño: `3344` bytes
- Modificado: `2026-01-16 18:51:30`

```python
import logging
from logging.config import fileConfig

from flask import current_app

from alembic import context

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
fileConfig(config.config_file_name)
logger = logging.getLogger('alembic.env')


def get_engine():
    try:
        # this works with Flask-SQLAlchemy<3 and Alchemical
        return current_app.extensions['migrate'].db.get_engine()
    except (TypeError, AttributeError):
        # this works with Flask-SQLAlchemy>=3
        return current_app.extensions['migrate'].db.engine


def get_engine_url():
    try:
        return get_engine().url.render_as_string(hide_password=False).replace(
            '%', '%%')
    except AttributeError:
        return str(get_engine().url).replace('%', '%%')


# add your model's MetaData object here
# for 'autogenerate' support
# from myapp import mymodel
# target_metadata = mymodel.Base.metadata
config.set_main_option('sqlalchemy.url', get_engine_url())
target_db = current_app.extensions['migrate'].db

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def get_metadata():
    if hasattr(target_db, 'metadatas'):
        return target_db.metadatas[None]
    return target_db.metadata


def run_migrations_offline():
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url, target_metadata=get_metadata(), literal_binds=True
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """

    # this callback is used to prevent an auto-migration from being generated
    # when there are no changes to the schema
    # reference: http://alembic.zzzcomputing.com/en/latest/cookbook.html
    def process_revision_directives(context, revision, directives):
        if getattr(config.cmd_opts, 'autogenerate', False):
            script = directives[0]
            if script.upgrade_ops.is_empty():
                directives[:] = []
                logger.info('No changes in schema detected.')

    conf_args = current_app.extensions['migrate'].configure_args
    if conf_args.get("process_revision_directives") is None:
        conf_args["process_revision_directives"] = process_revision_directives

    connectable = get_engine()

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=get_metadata(),
            **conf_args
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

### `migrations/README`

- Tamaño: `41` bytes
- Modificado: `2026-01-16 18:51:30`

```
Single-database configuration for Flask.
```

### `migrations/script.py.mako`

- Tamaño: `494` bytes
- Modificado: `2026-01-16 18:51:30`

```
"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
Create Date: ${create_date}

"""
from alembic import op
import sqlalchemy as sa
${imports if imports else ""}

# revision identifiers, used by Alembic.
revision = ${repr(up_revision)}
down_revision = ${repr(down_revision)}
branch_labels = ${repr(branch_labels)}
depends_on = ${repr(depends_on)}


def upgrade():
    ${upgrades if upgrades else "pass"}


def downgrade():
    ${downgrades if downgrades else "pass"}
```

### `migrations/versions/d814230f83f4_initial.py`

- Tamaño: `11233` bytes
- Modificado: `2026-01-16 18:51:32`

```python
"""initial

Revision ID: d814230f83f4
Revises:
Create Date: 2026-01-17 02:51:32.575257

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'd814230f83f4'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # ### commands auto generated by Alembic - please adjust! ###
    op.create_table('clientes',
    sa.Column('tipo', sa.String(length=20), nullable=False),
    sa.Column('nombre', sa.String(length=200), nullable=False),
    sa.Column('apellido', sa.String(length=200), nullable=True),
    sa.Column('razon_social', sa.String(length=300), nullable=True),
    sa.Column('cedula', sa.String(length=20), nullable=True),
    sa.Column('ruc', sa.String(length=20), nullable=True),
    sa.Column('email', sa.String(length=200), nullable=True),
    sa.Column('telefono', sa.String(length=50), nullable=True),
    sa.Column('direccion', sa.Text(), nullable=True),
    sa.Column('ciudad', sa.String(length=100), nullable=True),
    sa.Column('limite_credito', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('saldo_pendiente', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('es_general', sa.Boolean(), nullable=False),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('activo', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('limite_credito >= saldo_pendiente', name='ck_credito_ok'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('cedula'),
    sa.UniqueConstraint('ruc')
    )
    op.create_table('proveedores',
    sa.Column('codigo', sa.String(length=50), nullable=False),
    sa.Column('nombre', sa.String(length=200), nullable=False),
    sa.Column('contacto', sa.String(length=200), nullable=True),
    sa.Column('telefono', sa.String(length=50), nullable=True),
    sa.Column('email', sa.String(length=200), nullable=True),
    sa.Column('direccion', sa.Text(), nullable=True),
    sa.Column('ciudad', sa.String(length=100), nullable=True),
    sa.Column('ruc', sa.String(length=20), nullable=True),
    sa.Column('plazo_credito', sa.Integer(), nullable=False),
    sa.Column('limite_credito', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('saldo_pendiente', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('activo', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('limite_credito >= saldo_pendiente', name='ck_proveedor_credito_ok'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('ruc')
    )
    with op.batch_alter_table('proveedores', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_proveedores_codigo'), ['codigo'], unique=True)

    op.create_table('usuarios',
    sa.Column('username', sa.String(length=80), nullable=False),
    sa.Column('email', sa.String(length=190), nullable=False),
    sa.Column('nombre', sa.String(length=120), nullable=False),
    sa.Column('apellido', sa.String(length=120), nullable=True),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('rol', sa.String(length=30), nullable=False),
    sa.Column('puede_anular', sa.Boolean(), nullable=False),
    sa.Column('puede_eliminar', sa.Boolean(), nullable=False),
    sa.Column('limite_descuento', sa.Numeric(precision=5, scale=2), nullable=False),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('activo', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('usuarios', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_usuarios_email'), ['email'], unique=True)
        batch_op.create_index(batch_op.f('ix_usuarios_username'), ['username'], unique=True)

    op.create_table('productos',
    sa.Column('codigo', sa.String(length=50), nullable=False),
    sa.Column('codigo_barras', sa.String(length=100), nullable=True),
    sa.Column('proveedor_id', sa.Integer(), nullable=True),
    sa.Column('nombre', sa.String(length=200), nullable=False),
    sa.Column('descripcion', sa.Text(), nullable=True),
    sa.Column('categoria', sa.String(length=100), nullable=True),
    sa.Column('unidad_medida', sa.String(length=50), nullable=True),
    sa.Column('marca', sa.String(length=100), nullable=True),
    sa.Column('precio_compra', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('precio_venta', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('precio_mayorista', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('margen_ganancia', sa.Numeric(precision=5, scale=2), nullable=False),
    sa.Column('stock_actual', sa.Integer(), nullable=False),
    sa.Column('stock_minimo', sa.Integer(), nullable=False),
    sa.Column('stock_maximo', sa.Integer(), nullable=False),
    sa.Column('fecha_ingreso', sa.Date(), nullable=False),
    sa.Column('fecha_ultima_compra', sa.Date(), nullable=True),
    sa.Column('fecha_ultima_venta', sa.Date(), nullable=True),
    sa.Column('controla_stock', sa.Boolean(), nullable=False),
    sa.Column('ubicacion', sa.String(length=100), nullable=True),
    sa.Column('tiene_iva', sa.Boolean(), nullable=False),
    sa.Column('porcentaje_impuesto', sa.Numeric(precision=5, scale=2), nullable=False),
    sa.Column('es_servicio', sa.Boolean(), nullable=False),
    sa.Column('es_perecible', sa.Boolean(), nullable=False),
    sa.Column('fecha_caducidad', sa.Date(), nullable=True),
    sa.Column('dias_caducidad', sa.Integer(), nullable=True),
    sa.Column('total_comprado', sa.Integer(), nullable=False),
    sa.Column('total_vendido', sa.Integer(), nullable=False),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('activo', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('precio_venta >= precio_compra', name='ck_precio_venta_mayor'),
    sa.CheckConstraint('stock_actual >= 0', name='ck_stock_no_negativo'),
    sa.CheckConstraint('stock_maximo > stock_minimo', name='ck_stock_maximo_mayor'),
    sa.CheckConstraint('stock_minimo >= 0', name='ck_stock_minimo_positivo'),
    sa.ForeignKeyConstraint(['proveedor_id'], ['proveedores.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('productos', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_productos_codigo'), ['codigo'], unique=True)
        batch_op.create_index(batch_op.f('ix_productos_codigo_barras'), ['codigo_barras'], unique=True)
        batch_op.create_index(batch_op.f('ix_productos_nombre'), ['nombre'], unique=False)

    op.create_table('ventas',
    sa.Column('cliente_id', sa.Integer(), nullable=True),
    sa.Column('usuario_id', sa.Integer(), nullable=False),
    sa.Column('subtotal', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('impuestos', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('descuento', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('total', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('tipo_pago', sa.String(length=20), nullable=False),
    sa.Column('estado', sa.String(length=20), nullable=False),
    sa.Column('estado_pago', sa.String(length=20), nullable=False),
    sa.Column('monto_pagado', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('cambio', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('fecha_venta', sa.Date(), nullable=False),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('activo', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['cliente_id'], ['clientes.id'], ),
    sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('detalles_venta',
    sa.Column('venta_id', sa.Integer(), nullable=False),
    sa.Column('producto_id', sa.Integer(), nullable=False),
    sa.Column('cantidad', sa.Integer(), nullable=False),
    sa.Column('precio_unitario', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('subtotal', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('impuestos', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('activo', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['producto_id'], ['productos.id'], ),
    sa.ForeignKeyConstraint(['venta_id'], ['ventas.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('pagos',
    sa.Column('venta_id', sa.Integer(), nullable=False),
    sa.Column('monto', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('metodo', sa.String(length=20), nullable=False),
    sa.Column('referencia', sa.String(length=100), nullable=True),
    sa.Column('estado', sa.String(length=20), nullable=False),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('activo', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['venta_id'], ['ventas.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    # ### end Alembic commands ###


def downgrade():
    # ### commands auto generated by Alembic - please adjust! ###
    op.drop_table('pagos')
    op.drop_table('detalles_venta')
    op.drop_table('ventas')
    with op.batch_alter_table('productos', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_productos_nombre'))
        batch_op.drop_index(batch_op.f('ix_productos_codigo_barras'))
        batch_op.drop_index(batch_op.f('ix_productos_codigo'))

    op.drop_table('productos')
    with op.batch_alter_table('usuarios', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_usuarios_username'))
        batch_op.drop_index(batch_op.f('ix_usuarios_email'))

    op.drop_table('usuarios')
    with op.batch_alter_table('proveedores', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_proveedores_codigo'))

    op.drop_table('proveedores')
    op.drop_table('clientes')
    # ### end Alembic commands ###
```

### `package-lock.json`

- Tamaño: `96` bytes
- Modificado: `2026-01-16 06:45:58`

```json
{
  "name": "ventas_inventario",
  "lockfileVersion": 3,
  "requires": true,
  "packages": {}
}
```

### `README.md`

- Tamaño: `1330` bytes
- Modificado: `2025-12-28 21:59:54`

````markdown
# Ventas & Inventario (POS) - Flask + MySQL

Backend para POS (caja), inventario básico, clientes y autenticación JWT.

## 1) Requisitos

- Python 3.10+
- MySQL 8+

## 2) Instalación

```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

pip install -r requirements.txt
```
````

## 3) Configurar .env

Copia `.env.example` a `.env` y ajusta `DATABASE_URL`.

Ejemplo:
`mysql+pymysql://root:TU_PASSWORD@localhost:3306/ventas_inventario_db`

## 4) Crear BD (si aún no existe)

```sql
CREATE DATABASE ventas_inventario_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

## 5) Migraciones

```bash
# Windows:
set FLASK_APP=run.py
# Linux/Mac:
export FLASK_APP=run.py

flask db init
flask db migrate -m "init"
flask db upgrade
```

## 6) Seed (admin + consumidor final)

```bash
flask --app run.py seed
```

Credenciales iniciales:

- username: admin
- password: admin123

## 7) Ejecutar

```bash
python run.py
```

## Endpoints

- POST /api/auth/login
- POST /api/auth/register (solo admin)
- GET/POST/PATCH/DELETE /api/productos
- GET/POST/PATCH/DELETE /api/clientes
- GET /api/cajero/venta
- POST /api/cajero/venta
- GET /api/cajero/buscar?tipo=producto&q=xxx
- POST /api/cajero/venta/<id>/pagar
- POST /api/cajero/venta/<id>/anular
- POST /api/cajero/cierre
- GET /api/reportes/dashboard

````

### `requirements.txt`

- Tamaño: `161` bytes
- Modificado: `2025-12-28 21:59:54`

```text
Flask==3.0.3
Flask-SQLAlchemy==3.1.1
Flask-Migrate==4.0.7
Flask-JWT-Extended==4.6.0
Flask-Cors==4.0.1
python-dotenv==1.0.1
PyMySQL==1.1.1
passlib[bcrypt]==1.7.4
````

### `run.py`

- Tamaño: `358` bytes
- Modificado: `2025-12-28 21:59:54`

```python
#!/usr/bin/env python3
import os
from dotenv import load_dotenv
from app import create_app

load_dotenv()

app = create_app()

if __name__ == "__main__":
    host = os.getenv("FLASK_HOST", "0.0.0.0")
    port = int(os.getenv("FLASK_PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "true").lower() == "true"
    app.run(host=host, port=port, debug=debug)
```
