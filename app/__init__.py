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