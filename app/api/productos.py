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
