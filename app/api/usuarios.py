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
