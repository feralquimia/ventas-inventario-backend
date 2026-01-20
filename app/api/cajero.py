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
