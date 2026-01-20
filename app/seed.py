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
