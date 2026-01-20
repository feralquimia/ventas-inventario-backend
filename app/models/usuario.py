from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db
from .base import BaseModel

class Usuario(BaseModel):
    __tablename__ = "usuarios"

    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(190), unique=True, nullable=False, index=True)

    nombre = db.Column(db.String(120), nullable=False)
    apellido = db.Column(db.String(120))

    password_hash = db.Column(db.String(255), nullable=False)

    rol = db.Column(db.String(30), nullable=False, default="cajero")  # admin, supervisor, cajero, almacen
    puede_anular = db.Column(db.Boolean, nullable=False, default=True)
    puede_eliminar = db.Column(db.Boolean, nullable=False, default=False)
    limite_descuento = db.Column(db.Numeric(5, 2), nullable=False, default=10.0)

    def set_password(self, raw_password: str):
        # Hash seguro y estable (PBKDF2)
        self.password_hash = generate_password_hash(raw_password, method="pbkdf2:sha256", salt_length=16)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    @property
    def nombre_completo(self):
        return f"{self.nombre} {self.apellido or ''}".strip()

    def to_public(self):
        return {
            **self.to_dict_base(),
            "username": self.username,
            "email": self.email,
            "nombre": self.nombre,
            "apellido": self.apellido,
            "nombre_completo": self.nombre_completo,
            "rol": self.rol,
            "puede_anular": self.puede_anular,
            "puede_eliminar": self.puede_eliminar,
            "limite_descuento": float(self.limite_descuento),
        }
