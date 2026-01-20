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
