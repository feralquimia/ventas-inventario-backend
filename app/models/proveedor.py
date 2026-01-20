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