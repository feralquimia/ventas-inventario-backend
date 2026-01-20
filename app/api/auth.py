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
