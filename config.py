import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "change-me")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "change-me-too")

    # No usamos SQLite. Se exige MySQL via DATABASE_URL.
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL")
    if not SQLALCHEMY_DATABASE_URI:
        raise RuntimeError(
            "DATABASE_URL no está configurado. Ejemplo: "
            "mysql+pymysql://root:TU_PASSWORD@localhost:3306/ventas_inventario_db"
        )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # JWT
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=8)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=30)

    # IVA por defecto (porcentaje, ejemplo 12.0 = 12%)
    IVA_POR_DEFECTO = float(os.getenv("IVA_POR_DEFECTO", "12.0"))
