# app/models/producto.py
from sqlalchemy import CheckConstraint
from datetime import date
from app.extensions import db
from .base import BaseModel

class Producto(BaseModel):
    __tablename__ = "productos"

    codigo = db.Column(db.String(50), unique=True, nullable=False, index=True)
    codigo_barras = db.Column(db.String(100), unique=True, index=True)
    
    # Relación con proveedor
    proveedor_id = db.Column(db.Integer, db.ForeignKey('proveedores.id'))
    proveedor = db.relationship('Proveedor', backref='productos')

    nombre = db.Column(db.String(200), nullable=False, index=True)
    descripcion = db.Column(db.Text)
    
    # Categorización
    categoria = db.Column(db.String(100), default="general")
    unidad_medida = db.Column(db.String(50), default="unidad")  # unidad, kg, litro, etc.
    marca = db.Column(db.String(100))

    # Precios
    precio_compra = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    precio_venta = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    precio_mayorista = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    margen_ganancia = db.Column(db.Numeric(5, 2), nullable=False, default=30.0)  # porcentaje

    # Stock
    stock_actual = db.Column(db.Integer, nullable=False, default=0)
    stock_minimo = db.Column(db.Integer, nullable=False, default=5)
    stock_maximo = db.Column(db.Integer, nullable=False, default=100)
    
    # Fechas importantes
    fecha_ingreso = db.Column(db.Date, nullable=False, default=date.today)
    fecha_ultima_compra = db.Column(db.Date)
    fecha_ultima_venta = db.Column(db.Date)
    
    # Control de inventario
    controla_stock = db.Column(db.Boolean, nullable=False, default=True)
    ubicacion = db.Column(db.String(100))  # estante, pasillo, etc.
    
    # Impuestos
    tiene_iva = db.Column(db.Boolean, nullable=False, default=True)
    porcentaje_impuesto = db.Column(db.Numeric(5, 2), nullable=False, default=12.0)
    
    # Tipo de producto
    es_servicio = db.Column(db.Boolean, nullable=False, default=False)
    es_perecible = db.Column(db.Boolean, nullable=False, default=False)
    
    # Fechas para productos perecederos
    fecha_caducidad = db.Column(db.Date)
    dias_caducidad = db.Column(db.Integer)  # días para caducar después de fabricación

    # Estadísticas
    total_comprado = db.Column(db.Integer, nullable=False, default=0)  # unidades compradas históricamente
    total_vendido = db.Column(db.Integer, nullable=False, default=0)   # unidades vendidas históricamente

    __table_args__ = (
        CheckConstraint("stock_actual >= 0", name="ck_stock_no_negativo"),
        CheckConstraint("precio_venta >= precio_compra", name="ck_precio_venta_mayor"),
        CheckConstraint("stock_minimo >= 0", name="ck_stock_minimo_positivo"),
        CheckConstraint("stock_maximo > stock_minimo", name="ck_stock_maximo_mayor"),
    )

    @property
    def alerta_stock_bajo(self):
        return self.stock_actual <= self.stock_minimo

    @property
    def alerta_stock_sobre(self):
        return self.stock_actual >= self.stock_maximo

    @property
    def dias_en_inventario(self):
        if self.fecha_ingreso:
            return (date.today() - self.fecha_ingreso).days
        return 0

    @property
    def valor_inventario(self):
        return float(self.precio_compra) * self.stock_actual

    @property
    def rotacion(self):
        if self.total_vendido > 0 and self.dias_en_inventario > 0:
            return (self.total_vendido / self.dias_en_inventario) * 30  # estimado mensual
        return 0

    def to_dict(self):
        return {
            **self.to_dict_base(),
            "codigo": self.codigo,
            "codigo_barras": self.codigo_barras,
            "proveedor_id": self.proveedor_id,
            "proveedor_nombre": self.proveedor.nombre if self.proveedor else None,
            "nombre": self.nombre,
            "descripcion": self.descripcion,
            "categoria": self.categoria,
            "unidad_medida": self.unidad_medida,
            "marca": self.marca,
            "precio_compra": float(self.precio_compra),
            "precio_venta": float(self.precio_venta),
            "precio_mayorista": float(self.precio_mayorista),
            "margen_ganancia": float(self.margen_ganancia),
            "stock_actual": self.stock_actual,
            "stock_minimo": self.stock_minimo,
            "stock_maximo": self.stock_maximo,
            "fecha_ingreso": self.fecha_ingreso.isoformat() if self.fecha_ingreso else None,
            "fecha_ultima_compra": self.fecha_ultima_compra.isoformat() if self.fecha_ultima_compra else None,
            "fecha_ultima_venta": self.fecha_ultima_venta.isoformat() if self.fecha_ultima_venta else None,
            "controla_stock": self.controla_stock,
            "ubicacion": self.ubicacion,
            "tiene_iva": self.tiene_iva,
            "porcentaje_impuesto": float(self.porcentaje_impuesto),
            "es_servicio": self.es_servicio,
            "es_perecible": self.es_perecible,
            "fecha_caducidad": self.fecha_caducidad.isoformat() if self.fecha_caducidad else None,
            "dias_caducidad": self.dias_caducidad,
            "total_comprado": self.total_comprado,
            "total_vendido": self.total_vendido,
            "alerta_stock_bajo": self.alerta_stock_bajo,
            "alerta_stock_sobre": self.alerta_stock_sobre,
            "dias_en_inventario": self.dias_en_inventario,
            "valor_inventario": self.valor_inventario,
            "rotacion": self.rotacion,
        }

    def to_dict_cajero(self):
        return {
            "id": self.id,
            "codigo": self.codigo,
            "codigo_barras": self.codigo_barras,
            "nombre": self.nombre,
            "precio_venta": float(self.precio_venta),
            "stock": self.stock_actual,
            "tiene_iva": self.tiene_iva,
            "porcentaje_impuesto": float(self.porcentaje_impuesto),
            "es_servicio": self.es_servicio,
            "unidad_medida": self.unidad_medida,
        }