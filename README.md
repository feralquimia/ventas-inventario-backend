# Ventas & Inventario (POS) - Flask + MySQL

Backend para POS (caja), inventario básico, clientes y autenticación JWT.

## 1) Requisitos
- Python 3.10+
- MySQL 8+

## 2) Instalación
```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

pip install -r requirements.txt
```

## 3) Configurar .env
Copia `.env.example` a `.env` y ajusta `DATABASE_URL`.

Ejemplo:
`mysql+pymysql://root:TU_PASSWORD@localhost:3306/ventas_inventario_db`

## 4) Crear BD (si aún no existe)
```sql
CREATE DATABASE ventas_inventario_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

## 5) Migraciones
```bash
# Windows:
set FLASK_APP=run.py
# Linux/Mac:
export FLASK_APP=run.py

flask db init
flask db migrate -m "init"
flask db upgrade
```

## 6) Seed (admin + consumidor final)
```bash
flask --app run.py seed
```

Credenciales iniciales:
- username: admin
- password: admin123

## 7) Ejecutar
```bash
python run.py
```

## Endpoints
- POST /api/auth/login
- POST /api/auth/register (solo admin)
- GET/POST/PATCH/DELETE /api/productos
- GET/POST/PATCH/DELETE /api/clientes
- GET /api/cajero/venta
- POST /api/cajero/venta
- GET /api/cajero/buscar?tipo=producto&q=xxx
- POST /api/cajero/venta/<id>/pagar
- POST /api/cajero/venta/<id>/anular
- POST /api/cajero/cierre
- GET /api/reportes/dashboard
