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