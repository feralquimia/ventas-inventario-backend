from sqlalchemy import CheckConstraint
from app.extensions import db
from .base import BaseModel

class Cliente(BaseModel):
    __tablename__ = "clientes"

    tipo = db.Column(db.String(20), nullable=False, default="natural")  # natural, juridica
    nombre = db.Column(db.String(200), nullable=False)
    apellido = db.Column(db.String(200))
    razon_social = db.Column(db.String(300))

    cedula = db.Column(db.String(20), unique=True)
    ruc = db.Column(db.String(20), unique=True)

    email = db.Column(db.String(200))
    telefono = db.Column(db.String(50))

    direccion = db.Column(db.Text)
    ciudad = db.Column(db.String(100))

    limite_credito = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    saldo_pendiente = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    es_general = db.Column(db.Boolean, nullable=False, default=False)

    __table_args__ = (
        CheckConstraint("limite_credito >= saldo_pendiente", name="ck_credito_ok"),
    )

    @property
    def nombre_completo(self):
        if self.tipo == "juridica":
            return self.razon_social or self.nombre
        return f"{self.nombre} {self.apellido or ''}".strip()

    @classmethod
    def crear_consumidor_final(cls):
        return cls(
            tipo="natural",
            nombre="Consumidor Final",
            ruc="9999999999999",
            es_general=True,
        )

    def to_dict(self):
        return {
            **self.to_dict_base(),
            "tipo": self.tipo,
            "nombre": self.nombre,
            "apellido": self.apellido,
            "razon_social": self.razon_social,
            "nombre_completo": self.nombre_completo,
            "cedula": self.cedula,
            "ruc": self.ruc,
            "email": self.email,
            "telefono": self.telefono,
            "direccion": self.direccion,
            "ciudad": self.ciudad,
            "limite_credito": float(self.limite_credito),
            "saldo_pendiente": float(self.saldo_pendiente),
            "credito_disponible": float(self.limite_credito - self.saldo_pendiente),
            "es_general": self.es_general,
        }
