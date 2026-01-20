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
