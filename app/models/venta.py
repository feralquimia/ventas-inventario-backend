from datetime import date
from app.extensions import db
from .base import BaseModel

class Venta(BaseModel):
    __tablename__ = "ventas"

    cliente_id = db.Column(db.Integer, db.ForeignKey("clientes.id"))
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=False)

    subtotal = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    impuestos = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    descuento = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    total = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    tipo_pago = db.Column(db.String(20), nullable=False, default="efectivo")  # efectivo, tarjeta, transferencia, credito, mixto
    estado = db.Column(db.String(20), nullable=False, default="pendiente")    # pendiente, completada, anulada
    estado_pago = db.Column(db.String(20), nullable=False, default="pendiente")  # pendiente, parcial, pagado, anulado

    monto_pagado = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    cambio = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    fecha_venta = db.Column(db.Date, nullable=False, default=date.today)

    cliente = db.relationship("Cliente", backref="ventas")
    usuario = db.relationship("Usuario", backref="ventas")

    detalles = db.relationship("DetalleVenta", backref="venta", cascade="all, delete-orphan")
    pagos = db.relationship("Pago", backref="venta", cascade="all, delete-orphan")

    def to_dict_cajero(self):
        return {
            "id": self.id,
            "numero": f"V-{self.id:06d}",
            "fecha": self.created_at.isoformat() if self.created_at else None,
            "cliente": self.cliente.nombre_completo if self.cliente else "Consumidor Final",
            "subtotal": float(self.subtotal),
            "impuestos": float(self.impuestos),
            "descuento": float(self.descuento),
            "total": float(self.total),
            "estado": self.estado,
            "estado_pago": self.estado_pago,
            "tipo_pago": self.tipo_pago,
            "monto_pagado": float(self.monto_pagado),
            "cambio": float(self.cambio),
            "items": [
                {
                    "producto_id": d.producto_id,
                    "producto": d.producto.nombre if d.producto else None,
                    "cantidad": d.cantidad,
                    "precio_unitario": float(d.precio_unitario),
                    "subtotal": float(d.subtotal),
                    "impuestos": float(d.impuestos),
                }
                for d in self.detalles
            ],
        }

class DetalleVenta(BaseModel):
    __tablename__ = "detalles_venta"

    venta_id = db.Column(db.Integer, db.ForeignKey("ventas.id"), nullable=False)
    producto_id = db.Column(db.Integer, db.ForeignKey("productos.id"), nullable=False)

    cantidad = db.Column(db.Integer, nullable=False)
    precio_unitario = db.Column(db.Numeric(10, 2), nullable=False)
    subtotal = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    impuestos = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    producto = db.relationship("Producto", backref="detalles_venta")

class Pago(BaseModel):
    __tablename__ = "pagos"

    venta_id = db.Column(db.Integer, db.ForeignKey("ventas.id"), nullable=False)
    monto = db.Column(db.Numeric(10, 2), nullable=False)
    metodo = db.Column(db.String(20), nullable=False)  # efectivo, tarjeta, transferencia
    referencia = db.Column(db.String(100))
    estado = db.Column(db.String(20), nullable=False, default="completado")
