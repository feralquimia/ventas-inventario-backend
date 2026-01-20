"""
app/api/reportes.py

=====================================================================================
MÓDULO: REPORTES (Ventas + Inventario + Clientes) + Exportación PDF
=====================================================================================

Este archivo agrupa en un solo módulo varios reportes del sistema. Su propósito es
servir como centro de generación de reportes para:

1) Dashboard general (Resumen rápido)
   - Ventas hoy
   - Ventas ayer
   - Ventas del mes actual
   - Inventario: bajo stock / sin stock
   - Clientes: activos / con crédito

2) Reporte por día (agrupado)
   - Lista de días con ventas en un rango o por últimos N días
   - Incluye resumen: total ventas, monto, promedio diario

3) Detalle de un día
   - Ventas del día en detalle (incluye items)
   - Métodos de pago
   - Productos más vendidos

4) Reporte mensual
   - Resumen por meses del año (enero a diciembre)
   - Llenado completo aunque no existan ventas en ciertos meses

5) Reporte anual
   - Resumen por años (rango o últimos N años)
   - Incluye crecimiento porcentual comparado con el año anterior

6) Exportación PDF (todos los anteriores)
   - Resumen (dashboard)
   - Diario (rango desde/hasta)
   - Detalle día (por fecha)
   - Mensual (por año)
   - Anual (rango / últimos N años)

=====================================================================================
SOBRE SEGURIDAD (JWT + ROLES)
=====================================================================================

Todos los endpoints están protegidos con:
- @jwt_required() -> requiere token JWT válido
- @role_required("admin", "supervisor") -> solo roles autorizados

Esto evita que usuarios sin privilegios puedan acceder a información sensible
(ventas, totales, datos de clientes, etc.).

=====================================================================================
SOBRE PERFORMANCE Y DISEÑO MONOLÍTICO
=====================================================================================

Este archivo está “grande” por diseño porque:
- Incluye endpoints + consultas + generación de PDF en el mismo módulo.
- Está pensado como un “centro de reportes”.

Sin embargo, el mantenimiento es más difícil porque:
- Las responsabilidades no están separadas en servicios
- La lógica PDF está mezclada con la lógica API
- Los estilos y tablas PDF están definidos en funciones del mismo archivo

Aun así, esta versión ya queda razonablemente ordenada por secciones:
- Helpers básicos (parse, money, safe-div)
- Helpers de queries (consultas reutilizables)
- Helpers de PDF (ReportLab)
- Endpoints
- Funciones generadoras de PDF por tipo

=====================================================================================
REQUERIMIENTOS
=====================================================================================

Dependencias externas utilizadas:
- Flask + Blueprints
- flask_jwt_extended
- SQLAlchemy
- ReportLab (PDF)

Modelos esperados:
- Venta
- DetalleVenta
- Producto
- Cliente

Campos clave esperados (aprox):
- Venta.fecha_venta : date
- Venta.total, subtotal, impuestos, descuento : Decimal/float
- Venta.estado : string ("completada")
- Venta.created_at : datetime
- Venta.tipo_pago : string (efectivo/tarjeta/transferencia/otros)
- Venta.monto_pagado, Venta.cambio : Decimal/float
- DetalleVenta.cantidad, subtotal, precio_unitario
- Producto.stock_actual, stock_minimo, controla_stock, activo
- Cliente.saldo_pendiente, activo

=====================================================================================
"""

from __future__ import annotations

from datetime import date, timedelta, datetime
from decimal import Decimal
from io import BytesIO
from typing import Optional, Tuple, List

from flask import Blueprint, jsonify, request, make_response
from flask_jwt_extended import jwt_required
from sqlalchemy import func, extract
from sqlalchemy.orm import selectinload

from reportlab.lib.pagesizes import letter, landscape
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle,
    Paragraph, Spacer, PageBreak
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER

from app.middleware.roles import role_required
from app.extensions import db
from app.models.venta import Venta, DetalleVenta
from app.models.producto import Producto
from app.models.cliente import Cliente
from .base import handle_db_errors


# =============================================================================
# ✅ Blueprint
# =============================================================================
# Blueprint de reportes.
# Esto permite montar los endpoints bajo un prefijo, por ejemplo:
# /api/reportes/dashboard
#
# Nota: El prefijo se define en el registro del blueprint en tu create_app()
bp = Blueprint("reportes", __name__)



# =============================================================================
# Helpers: parse / format / safe ops
# =============================================================================
# Estas funciones son pequeñas utilidades para:
# - evitar errores de conversiones
# - manejar valores None
# - formatear moneda para PDF
# - parsear fechas/int con validaciones mínimas
#
# Son muy importantes porque muchas columnas vienen como Decimal
# y si no conviertes bien, Python/ReportLab puede fallar.
# =============================================================================

def _to_float(v) -> float:
    """
    Convierte a float de forma segura.

    ¿Por qué existe?
    - SQLAlchemy puede retornar valores tipo Decimal.
    - Algunas columnas pueden venir None.
    - ReportLab y JSON se manejan mejor con float.

    Ejemplos:
    - Decimal('10.50') -> 10.5
    - None -> 0.0
    - "12.3" -> 12.3 (si es convertible)
    """
    if v is None:
        return 0.0
    try:
        return float(v)
    except Exception:
        return 0.0



def _parse_date(date_str: Optional[str]) -> Optional[date]:
    """
    Convierte un string 'YYYY-MM-DD' a date.

    Retorna None si:
    - no viene string
    - el formato no corresponde
    - parse falla

    Se usa para endpoints que reciben fechas por query param o path param.
    """
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except Exception:
        return None



def _parse_int(value: Optional[str], default: int, min_value: Optional[int] = None) -> int:
    """
    Parse seguro de int:

    - Si value viene None -> usa default
    - Si value no puede convertirse -> usa default
    - Si min_value está definido -> fuerza mínimo

    Ejemplo:
    - _parse_int("30", 10, min_value=1) -> 30
    - _parse_int(None, 10, min_value=1) -> 10
    - _parse_int("abc", 10, min_value=1) -> 10
    - _parse_int("-5", 10, min_value=1) -> 1
    """
    try:
        v = int(value) if value is not None else default
    except ValueError:
        v = default
    if min_value is not None:
        v = max(v, min_value)
    return v



def _safe_div(a: float, b: float) -> float:
    """
    División segura.

    Evita la típica excepción:
        ZeroDivisionError

    Retorna 0.0 si el divisor (b) es 0 o falso.
    """
    return (a / b) if b else 0.0



def _money(v) -> str:
    """
    Formato moneda para mostrar totales en PDF.

    Convierte a float con _to_float() para garantizar compatibilidad.

    Ejemplo:
    - 10 -> "$10.00"
    - 1234.5 -> "$1,234.50"
    """
    return f"${_to_float(v):,.2f}"



def _sanitize_filename(name: str) -> str:
    """
    Limpia el título para usarlo como nombre de archivo.

    Problema real:
    - Los títulos pueden contener caracteres inválidos para nombres de archivo.
    - Algunos navegadores o Windows pueden fallar si el nombre tiene símbolos raros.

    Estrategia:
    - permitir solo letras/números/espacios/_/-
    - reemplazar espacios por "_"
    - fallback a "reporte"
    """
    keep = []
    for ch in (name or "reporte"):
        if ch.isalnum() or ch in ("_", "-", " "):
            keep.append(ch)
    cleaned = "".join(keep).strip().replace(" ", "_")
    return cleaned or "reporte"



# =============================================================================
# Helpers: Queries reutilizables
# =============================================================================
# Esta sección contiene consultas SQLAlchemy que se repiten en varios endpoints.
#
# Ventajas:
# - Evitas duplicar filtros
# - Un solo lugar para modificar lógica de "estado completada"
#
# Nota:
# - Se usa db.session.query() en lugar de Venta.query para tener control de agregaciones.
# - Se utiliza func.coalesce para evitar NULL en sumatorias.
# =============================================================================

def _q_ventas_resumen_por_fecha(fecha: date) -> Tuple[int, float]:
    """
    Retorna un resumen de ventas completadas para una fecha exacta:
    - cantidad: count(Venta.id)
    - total: sum(Venta.total)

    Se filtra siempre por:
    - Venta.fecha_venta == fecha
    - Venta.estado == "completada"

    Retorna:
    (cantidad_ventas:int, total_ventas:float)
    """
    row = db.session.query(
        func.count(Venta.id),
        func.coalesce(func.sum(Venta.total), Decimal("0"))
    ).filter(
        Venta.fecha_venta == fecha,
        Venta.estado == "completada"
    ).first()
    return int(row[0] or 0), _to_float(row[1])



def _q_ventas_resumen_desde(desde: date) -> Tuple[int, float]:
    """
    Retorna un resumen de ventas completadas desde una fecha inclusive (>= desde):
    - cantidad: count(Venta.id)
    - total: sum(Venta.total)

    Útil para:
    - ventas del mes actual (desde primer día del mes)
    - ventas desde algún corte
    """
    row = db.session.query(
        func.count(Venta.id),
        func.coalesce(func.sum(Venta.total), Decimal("0"))
    ).filter(
        Venta.fecha_venta >= desde,
        Venta.estado == "completada"
    ).first()
    return int(row[0] or 0), _to_float(row[1])



def _q_ventas_por_dia(desde: date, hasta: date):
    """
    Consulta de ventas agrupada por día dentro de un rango.

    Retorna lista de filas con:
    - fecha_venta (día)
    - cantidad_ventas
    - total_ventas
    - subtotal
    - impuestos
    - descuento

    Se filtra:
    - Venta.fecha_venta BETWEEN desde AND hasta
    - Venta.estado == "completada"

    Orden:
    - más reciente primero (desc)
    """
    return db.session.query(
        Venta.fecha_venta,
        func.count(Venta.id).label("cantidad_ventas"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total_ventas"),
        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),
        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),
        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento")
    ).filter(
        Venta.fecha_venta.between(desde, hasta),
        Venta.estado == "completada"
    ).group_by(
        Venta.fecha_venta
    ).order_by(
        Venta.fecha_venta.desc()
    ).all()



def _q_ventas_por_mes(anio: int):
    """
    Consulta de ventas agrupada por mes dentro de un año.

    Se usa extract('month', Venta.fecha_venta) para obtener el número del mes.

    Retorna:
    - mes (1-12)
    - cantidad_ventas
    - total_ventas
    - subtotal
    - impuestos
    - descuento
    """
    return db.session.query(
        extract('month', Venta.fecha_venta).label('mes'),
        func.count(Venta.id).label("cantidad_ventas"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total_ventas"),
        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),
        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),
        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento")
    ).filter(
        extract('year', Venta.fecha_venta) == anio,
        Venta.estado == "completada"
    ).group_by(
        extract('month', Venta.fecha_venta)
    ).order_by(
        extract('month', Venta.fecha_venta)
    ).all()



def _q_ventas_por_anio(desde: int, hasta: int):
    """
    Consulta de ventas agrupada por año dentro de un rango [desde, hasta].

    Retorna:
    - anio
    - cantidad_ventas
    - total_ventas

    Nota:
    - Aquí solo se usa total, porque es un resumen macro.
    """
    return db.session.query(
        extract('year', Venta.fecha_venta).label('anio'),
        func.count(Venta.id).label("cantidad_ventas"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total_ventas")
    ).filter(
        extract('year', Venta.fecha_venta).between(desde, hasta),
        Venta.estado == "completada"
    ).group_by(
        extract('year', Venta.fecha_venta)
    ).order_by(
        extract('year', Venta.fecha_venta).desc()
    ).all()



# =============================================================================
# Helpers: ReportLab (tablas / documento)
# =============================================================================
# ReportLab construye PDFs mediante un flujo:
#   1) Crear un DocTemplate (tamaño, márgenes)
#   2) Construir una lista de elementos "Flowables" (Paragraph, Table, Spacer...)
#   3) doc.build(elements)
#
# Estas helpers estandarizan estilos:
# - Documentos portrait vs landscape
# - Títulos repetibles
# - Tablas con estilo consistente y repeatRows
# =============================================================================

def _pdf_doc_landscape(buffer: BytesIO) -> SimpleDocTemplate:
    """
    Crea un documento PDF en modo horizontal (landscape).
    Ideal para tablas anchas (muchas columnas).
    """
    return SimpleDocTemplate(
        buffer,
        pagesize=landscape(letter),
        rightMargin=0.5 * inch,
        leftMargin=0.5 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch
    )



def _pdf_doc_portrait(buffer: BytesIO) -> SimpleDocTemplate:
    """
    Crea un documento PDF en modo vertical (portrait).
    Ideal para reportes detallados de un día (mucho texto).
    """
    return SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.5 * inch,
        leftMargin=0.5 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch
    )



def _pdf_title(elements, titulo: str, subtitle: Optional[str] = None):
    """
    Agrega al PDF:
    - Título centrado
    - Subtítulo opcional
    - Timestamp del momento de generación

    Esto se repite en todos los reportes para consistencia visual.
    """
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Title"],
        fontSize=16,
        spaceAfter=6,
        alignment=TA_CENTER
    )

    elements.append(Paragraph(titulo, title_style))

    if subtitle:
        elements.append(Paragraph(subtitle, styles["Heading3"]))

    elements.append(Paragraph(
        f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
        styles["Normal"]
    ))

    elements.append(Spacer(1, 16))



def _pdf_table(data, col_widths, header_bg=colors.grey, body_bg=colors.beige, font_size=9, grid_color=colors.grey):
    """
    Construye una tabla ReportLab con estilo estándar.

    Parámetros:
    - data: matriz [[header...], [row1...], ...]
    - col_widths: lista de anchos en pulgadas (inch)
    - header_bg: color fondo header
    - body_bg: color filas
    - font_size: tamaño de letra
    - grid_color: color del grid

    repeatRows=1:
    - Repite el encabezado al saltar de página (si la tabla es grande)
    """
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), header_bg),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),

        ("ALIGN", (0, 0), (-1, -1), "CENTER"),

        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), font_size),

        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),

        ("BACKGROUND", (0, 1), (-1, -1), body_bg),

        ("GRID", (0, 0), (-1, -1), 0.5, grid_color),
    ]))
    return t



# =============================================================================
# ENDPOINT: Dashboard
# =============================================================================
# Ruta: GET /dashboard
#
# Este endpoint es una vista "de gerente/supervisor":
# - Lo que se necesita ver de un vistazo sin entrar a reportes largos.
#
# Retorna JSON:
# {
#   fecha,
#   ventas: { hoy, ayer, mes },
#   inventario: { bajo_stock, sin_stock },
#   clientes: { total, con_credito }
# }
# =============================================================================

@bp.get("/dashboard")
@jwt_required()
@role_required("admin", "supervisor")
@handle_db_errors
def dashboard():
    """
    Retorna resumen general:

    Ventas:
    - hoy: cantidad + total
    - ayer: cantidad + total
    - mes: cantidad + total (desde inicio del mes)

    Inventario:
    - bajo_stock: productos activos que controlan stock, pero están por debajo del mínimo
    - sin_stock: productos activos que controlan stock, con stock_actual == 0

    Clientes:
    - total: activos
    - con_credito: activos con saldo_pendiente > 0
    """
    hoy = date.today()
    ayer = hoy - timedelta(days=1)
    inicio_mes = hoy.replace(day=1)

    cant_hoy, total_hoy = _q_ventas_resumen_por_fecha(hoy)
    cant_ayer, total_ayer = _q_ventas_resumen_por_fecha(ayer)
    cant_mes, total_mes = _q_ventas_resumen_desde(inicio_mes)

    bajo_stock = Producto.query.filter(
        Producto.activo == True,
        Producto.controla_stock == True,
        Producto.stock_actual > 0,
        Producto.stock_actual <= Producto.stock_minimo
    ).count()

    sin_stock = Producto.query.filter(
        Producto.activo == True,
        Producto.controla_stock == True,
        Producto.stock_actual == 0
    ).count()

    clientes_total = Cliente.query.filter_by(activo=True).count()

    clientes_con_credito = Cliente.query.filter(
        Cliente.activo == True,
        Cliente.saldo_pendiente > 0
    ).count()

    return jsonify({
        "fecha": hoy.isoformat(),
        "ventas": {
            "hoy": {"cantidad": cant_hoy, "total": total_hoy},
            "ayer": {"cantidad": cant_ayer, "total": total_ayer},
            "mes": {"cantidad": cant_mes, "total": total_mes},
        },
        "inventario": {
            "bajo_stock": bajo_stock,
            "sin_stock": sin_stock
        },
        "clientes": {
            "total": clientes_total,
            "con_credito": clientes_con_credito
        }
    }), 200



# =============================================================================
# ENDPOINT: Reporte por día
# =============================================================================
# Ruta: GET /por-dia
#
# Este endpoint tiene 2 modos:
#
# Modo A: filtro manual por rango
#   ?desde=YYYY-MM-DD&hasta=YYYY-MM-DD
#
# Modo B: últimos N días
#   ?limit=N
#
# Retorna resumen + lista de días.
# =============================================================================

@bp.get("/por-dia")
@jwt_required()
@role_required("admin", "supervisor")
@handle_db_errors
def reporte_por_dia():
    """
    Retorna ventas agrupadas por día.

    Filtros soportados:

    1) Rango manual:
       - desde=YYYY-MM-DD
       - hasta=YYYY-MM-DD

    2) Últimos N días:
       - limit=N (default 30)
       - se calcula desde = hoy - (N-1)

    Devuelve estructura:

    {
      filtro: { desde, hasta, dias },
      resumen: { total_ventas, total_monto, promedio_diario, dias_con_ventas },
      dias: [
        {
          fecha,
          ventas: {
            cantidad, total, subtotal, impuestos, descuento, promedio
          }
        }, ...
      ]
    }
    """
    desde_str = request.args.get("desde")
    hasta_str = request.args.get("hasta")
    limit_str = request.args.get("limit", "30")

    hoy = date.today()

    # --------------------------------------------
    # Selección de rango:
    # - si vienen desde/hasta -> usamos rango manual
    # - si no -> usamos limit (últimos N días)
    # --------------------------------------------
    if desde_str and hasta_str:
        desde = _parse_date(desde_str)
        hasta = _parse_date(hasta_str)

        if not desde or not hasta:
            return jsonify({"error": "Formato de fecha inválido. Use YYYY-MM-DD"}), 400
        if desde > hasta:
            return jsonify({"error": "Fecha 'desde' no puede ser mayor que 'hasta'"}), 400
    else:
        limit = _parse_int(limit_str, 30, min_value=1)
        hasta = hoy
        desde = hoy - timedelta(days=limit - 1)

    resultados = _q_ventas_por_dia(desde, hasta)

    # --------------------------------------------
    # Construimos el arreglo "dias"
    # Cada elemento representa un día con ventas.
    # --------------------------------------------
    dias = []
    for res in resultados:
        total_res = _to_float(res.total_ventas)
        cant_res = int(res.cantidad_ventas or 0)

        dias.append({
            "fecha": res.fecha_venta.isoformat(),
            "ventas": {
                "cantidad": cant_res,
                "total": total_res,
                "subtotal": _to_float(res.subtotal),
                "impuestos": _to_float(res.impuestos),
                "descuento": _to_float(res.descuento),
                "promedio": _safe_div(total_res, cant_res)
            }
        })

    # --------------------------------------------
    # Resumen general del rango (solo días con ventas)
    # --------------------------------------------
    total_ventas = sum(d["ventas"]["cantidad"] for d in dias)
    total_monto = sum(d["ventas"]["total"] for d in dias)

    return jsonify({
        "filtro": {
            "desde": desde.isoformat(),
            "hasta": hasta.isoformat(),
            "dias": (hasta - desde).days + 1
        },
        "resumen": {
            "total_ventas": total_ventas,
            "total_monto": total_monto,
            "promedio_diario": _safe_div(total_monto, len(dias)),
            "dias_con_ventas": len(dias)
        },
        "dias": dias
    }), 200



# =============================================================================
# ENDPOINT: Reporte mensual
# =============================================================================
# Ruta: GET /por-mes?anio=YYYY
#
# - Requiere parámetro anio
# - Devuelve siempre 12 meses (aunque un mes no tenga ventas)
# =============================================================================

@bp.get("/por-mes")
@jwt_required()
@role_required("admin", "supervisor")
@handle_db_errors
def reporte_por_mes():
    """
    Retorna ventas agrupadas por mes para un año específico.

    Parámetro:
    - anio=YYYY (obligatorio)

    Retorna:
    {
      anio,
      resumen: { total_ventas, total_monto, promedio_mensual },
      meses: [{mes, cantidad, total, subtotal, impuestos, descuento}, ... 12]
    }
    """
    anio_str = request.args.get("anio")
    if not anio_str:
        return jsonify({"error": "Parámetro 'anio' requerido (YYYY)"}), 400

    try:
        anio = int(anio_str)
        if anio < 2000 or anio > 2100:
            return jsonify({"error": "Año fuera de rango (2000-2100)"}), 400
    except ValueError:
        return jsonify({"error": "Año debe ser numérico"}), 400

    resultados = _q_ventas_por_mes(anio)

    # --------------------------------------------
    # Llenado completo de meses (1..12)
    # Si no existe en query -> se agrega con ceros.
    # --------------------------------------------
    meses_completos = []
    for mes_num in range(1, 13):
        mes_data = next((r for r in resultados if int(r.mes) == mes_num), None)
        if mes_data:
            meses_completos.append({
                "mes": int(mes_data.mes),
                "cantidad": int(mes_data.cantidad_ventas or 0),
                "total": _to_float(mes_data.total_ventas),
                "subtotal": _to_float(mes_data.subtotal),
                "impuestos": _to_float(mes_data.impuestos),
                "descuento": _to_float(mes_data.descuento)
            })
        else:
            meses_completos.append({
                "mes": mes_num,
                "cantidad": 0,
                "total": 0.0,
                "subtotal": 0.0,
                "impuestos": 0.0,
                "descuento": 0.0
            })

    meses_con_ventas = [m for m in meses_completos if m["cantidad"] > 0]
    total_ventas = sum(m["cantidad"] for m in meses_completos)
    total_monto = sum(m["total"] for m in meses_completos)

    return jsonify({
        "anio": anio,
        "resumen": {
            "total_ventas": total_ventas,
            "total_monto": total_monto,
            "promedio_mensual": _safe_div(total_monto, len(meses_con_ventas))
        },
        "meses": meses_completos
    }), 200



# =============================================================================
# ENDPOINT: Reporte anual
# =============================================================================
# Ruta: GET /por-anio
#
# Modo A: rango explícito
#   ?desde=YYYY&hasta=YYYY
#
# Modo B: últimos N años
#   ?limit=N  (default 5)
# =============================================================================

@bp.get("/por-anio")
@jwt_required()
@role_required("admin", "supervisor")
@handle_db_errors
def reporte_por_anio():
    """
    Retorna ventas agrupadas por año.

    Filtros:
    1) desde=YYYY & hasta=YYYY
    2) limit=N (últimos N años, default 5)

    Retorna:
    {
      resumen: { total_ventas, total_monto, anios },
      anios: [{anio, cantidad, total}, ...]
    }
    """
    desde_str = request.args.get("desde")
    hasta_str = request.args.get("hasta")
    limit_str = request.args.get("limit", "5")

    if desde_str and hasta_str:
        try:
            desde = int(desde_str)
            hasta = int(hasta_str)
            if desde > hasta:
                return jsonify({"error": "Año 'desde' no puede ser mayor que 'hasta'"}), 400
        except ValueError:
            return jsonify({"error": "Años deben ser numéricos"}), 400
    else:
        limit = _parse_int(limit_str, 5, min_value=1)
        hasta = date.today().year
        desde = hasta - limit + 1

    resultados = _q_ventas_por_anio(desde, hasta)

    anios = [{
        "anio": int(r.anio),
        "cantidad": int(r.cantidad_ventas or 0),
        "total": _to_float(r.total_ventas)
    } for r in resultados]

    anios.sort(key=lambda x: x["anio"], reverse=True)

    return jsonify({
        "resumen": {
            "total_ventas": sum(a["cantidad"] for a in anios),
            "total_monto": sum(a["total"] for a in anios),
            "anios": len(anios)
        },
        "anios": anios
    }), 200



# =============================================================================
# ENDPOINT: Detalle completo de un día
# =============================================================================
# Ruta: GET /detalle-dia/<YYYY-MM-DD>
#
# Este es el reporte más pesado en JSON, porque incluye:
# - Ventas completas del día
# - Cada venta con sus items
# - Totales del día (subtotal/imp/desc)
# - Métodos de pago
# - Top 10 productos vendidos
#
# Para evitar N+1, se usan selectinload() y joins en consultas.
# =============================================================================

@bp.get("/detalle-dia/<string:fecha>")
@jwt_required()
@role_required("admin", "supervisor")
@handle_db_errors
def detalle_dia(fecha: str):
    """
    Retorna detalle de todas las ventas de una fecha:

    Incluye:
    1) resumen del día
    2) métodos de pago (agrupado)
    3) productos más vendidos (top 10)
    4) lista de ventas, cada una con:
        - cliente
        - usuario
        - total/subtotal/impuestos/descuento
        - items: producto/cantidad/precio/subtotal

    Importante:
    - fecha se recibe por path param en formato YYYY-MM-DD
    """
    fecha_obj = _parse_date(fecha)
    if not fecha_obj:
        return jsonify({"error": "Formato de fecha inválido. Use YYYY-MM-DD"}), 400

    # -------------------------------------------------------------
    # Query principal: lista de ventas del día con relaciones cargadas
    #
    # selectinload reduce N+1:
    # - Venta.detalles
    # - DetalleVenta.producto
    # - Venta.cliente
    # - Venta.usuario
    # -------------------------------------------------------------
    ventas = (
        Venta.query.options(
            selectinload(Venta.detalles).selectinload(DetalleVenta.producto),
            selectinload(Venta.cliente),
            selectinload(Venta.usuario),
        )
        .filter(Venta.fecha_venta == fecha_obj, Venta.estado == "completada")
        .order_by(Venta.created_at.desc())
        .all()
    )

    # -------------------------------------------------------------
    # Totales agregados del día
    # -------------------------------------------------------------
    totales = db.session.query(
        func.count(Venta.id).label("cantidad"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total"),
        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),
        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),
        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento"),
        func.coalesce(func.sum(Venta.monto_pagado), Decimal("0")).label("pagado"),
        func.coalesce(func.sum(Venta.cambio), Decimal("0")).label("cambio")
    ).filter(
        Venta.fecha_venta == fecha_obj,
        Venta.estado == "completada"
    ).first()

    # -------------------------------------------------------------
    # Métodos de pago agrupados
    # -------------------------------------------------------------
    metodos_query = db.session.query(
        Venta.tipo_pago,
        func.count(Venta.id).label("cantidad"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total")
    ).filter(
        Venta.fecha_venta == fecha_obj,
        Venta.estado == "completada"
    ).group_by(Venta.tipo_pago).all()

    metodos_pago = [{
        "metodo": m.tipo_pago,
        "cantidad": int(m.cantidad or 0),
        "total": _to_float(m.total)
    } for m in metodos_query]

    # -------------------------------------------------------------
    # ✅ Productos más vendidos (Top 10)
    # En lugar de iterar venta por venta, se usa una consulta agregada
    # join(Producto) + join(Venta) + group_by
    # -------------------------------------------------------------
    productos_query = db.session.query(
        DetalleVenta.producto_id,
        Producto.nombre.label("producto_nombre"),
        Producto.codigo.label("producto_codigo"),
        func.coalesce(func.sum(DetalleVenta.cantidad), 0).label("cantidad_vendida"),
        func.coalesce(func.sum(DetalleVenta.subtotal), Decimal("0")).label("total_vendido")
    ).join(Producto, Producto.id == DetalleVenta.producto_id) \
     .join(Venta, Venta.id == DetalleVenta.venta_id) \
     .filter(
        Venta.fecha_venta == fecha_obj,
        Venta.estado == "completada"
    ).group_by(
        DetalleVenta.producto_id, Producto.nombre, Producto.codigo
    ).order_by(
        func.sum(DetalleVenta.cantidad).desc()
    ).limit(10).all()

    productos_mas_vendidos = [{
        "producto_id": int(p.producto_id),
        "producto_nombre": p.producto_nombre,
        "producto_codigo": p.producto_codigo,
        "cantidad_vendida": int(p.cantidad_vendida or 0),
        "total_vendido": _to_float(p.total_vendido)
    } for p in productos_query]

    # -------------------------------------------------------------
    # Serialización detallada de ventas
    # -------------------------------------------------------------
    ventas_detalle = []
    for v in ventas:
        ventas_detalle.append({
            "id": v.id,
            "numero": f"V-{v.id:06d}",
            "cliente": v.cliente.nombre_completo if v.cliente else "Consumidor Final",
            "usuario": v.usuario.nombre_completo if v.usuario else None,
            "total": _to_float(v.total),
            "subtotal": _to_float(v.subtotal),
            "impuestos": _to_float(v.impuestos),
            "descuento": _to_float(v.descuento),
            "tipo_pago": v.tipo_pago,
            "estado": v.estado,
            "hora": v.created_at.strftime("%H:%M:%S") if v.created_at else None,
            "items": [{
                "producto": d.producto.nombre if d.producto else None,
                "cantidad": int(d.cantidad or 0),
                "precio_unitario": _to_float(d.precio_unitario),
                "subtotal": _to_float(d.subtotal)
            } for d in (v.detalles or [])]
        })

    return jsonify({
        "fecha": fecha_obj.isoformat(),
        "resumen": {
            "cantidad_ventas": int(totales.cantidad or 0),
            "total_ventas": _to_float(totales.total),
            "subtotal": _to_float(totales.subtotal),
            "impuestos": _to_float(totales.impuestos),
            "descuento": _to_float(totales.descuento),
            "monto_pagado": _to_float(totales.pagado),
            "cambio": _to_float(totales.cambio)
        },
        "metodos_pago": metodos_pago,
        "productos_mas_vendidos": productos_mas_vendidos,
        "ventas": ventas_detalle
    }), 200



# =============================================================================
# ENDPOINT: Exportar PDF
# =============================================================================
# Ruta: GET /exportar-pdf
#
# Este endpoint es un "router de PDFs": según tipo genera el reporte correcto.
#
# Parámetros:
# - tipo: diario | detalle | resumen | mensual | anual
#
# Dependiendo del tipo se esperan params adicionales:
# - detalle: fecha=YYYY-MM-DD
# - diario: desde=YYYY-MM-DD&hasta=YYYY-MM-DD
# - mensual: anio=YYYY
# - anual: desde_anio/hasta_anio o limit
#
# Además:
# - titulo=... (opcional)
# - inline=1 (en vez de descargar lo abre en el navegador)
# =============================================================================

@bp.get("/exportar-pdf")
@jwt_required()
@role_required("admin", "supervisor")
@handle_db_errors
def exportar_pdf():
    """
    Exporta PDF con opciones.

    Parámetros principales:
    - tipo: diario | detalle | resumen | mensual | anual
    - titulo: string opcional
    - inline=1: abre en navegador en vez de descargar

    Parámetros según tipo:

    tipo=detalle:
    - fecha: YYYY-MM-DD

    tipo=diario:
    - desde: YYYY-MM-DD
    - hasta: YYYY-MM-DD

    tipo=mensual:
    - anio: YYYY

    tipo=anual:
    - desde_anio: YYYY (opcional)
    - hasta_anio: YYYY (opcional)
    - limit: N (si no viene rango)

    Respuesta:
    - application/pdf
    - Content-Disposition inline/attachment
    """
    tipo = request.args.get("tipo", "resumen").lower().strip()
    fecha = request.args.get("fecha")
    desde = request.args.get("desde")
    hasta = request.args.get("hasta")
    anio = request.args.get("anio")
    desde_anio = request.args.get("desde_anio")
    hasta_anio = request.args.get("hasta_anio")
    limit = request.args.get("limit")
    titulo = request.args.get("titulo", "Reporte de Ventas")

    buffer = BytesIO()

    # -------------------------------------------------------------
    # Validación mínima:
    # No se permiten PDFs vacíos por mala request.
    # Si faltan params -> error 400.
    # -------------------------------------------------------------
    try:
        if tipo == "detalle":
            if not fecha:
                return jsonify({"error": "Falta parámetro 'fecha' para tipo=detalle"}), 400
            generar_pdf_detalle_dia(buffer, fecha, titulo)

        elif tipo == "diario":
            if not (desde and hasta):
                return jsonify({"error": "Faltan parámetros 'desde' y 'hasta' para tipo=diario"}), 400
            generar_pdf_por_dia(buffer, desde, hasta, titulo)

        elif tipo == "mensual":
            if not anio:
                return jsonify({"error": "Falta parámetro 'anio' para tipo=mensual"}), 400
            generar_pdf_mensual(buffer, anio, titulo)

        elif tipo == "anual":
            generar_pdf_anual(buffer, desde_anio, hasta_anio, limit, titulo)

        else:
            # Tipo default -> resumen (dashboard)
            generar_pdf_resumen(buffer, titulo)

    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    buffer.seek(0)

    inline = request.args.get("inline", "0") == "1"
    disposition = "inline" if inline else "attachment"

    safe_title = _sanitize_filename(titulo)
    filename = f"{safe_title}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"

    resp = make_response(buffer.getvalue())
    resp.headers["Content-Type"] = "application/pdf"
    resp.headers["Content-Disposition"] = f'{disposition}; filename="{filename}"'
    return resp



# =============================================================================
# PDF: Resumen (dashboard)
# =============================================================================
# Genera el PDF equivalente al endpoint /dashboard.
# - Landscape porque muestra tablas anchas.
# =============================================================================

def generar_pdf_resumen(buffer: BytesIO, titulo: str):
    doc = _pdf_doc_landscape(buffer)

    hoy = date.today()
    ayer = hoy - timedelta(days=1)
    inicio_mes = hoy.replace(day=1)

    cant_hoy, total_hoy = _q_ventas_resumen_por_fecha(hoy)
    cant_ayer, total_ayer = _q_ventas_resumen_por_fecha(ayer)
    cant_mes, total_mes = _q_ventas_resumen_desde(inicio_mes)

    bajo_stock = Producto.query.filter(
        Producto.activo == True,
        Producto.controla_stock == True,
        Producto.stock_actual > 0,
        Producto.stock_actual <= Producto.stock_minimo
    ).count()

    sin_stock = Producto.query.filter(
        Producto.activo == True,
        Producto.controla_stock == True,
        Producto.stock_actual == 0
    ).count()

    clientes_total = Cliente.query.filter_by(activo=True).count()
    clientes_con_credito = Cliente.query.filter(
        Cliente.activo == True,
        Cliente.saldo_pendiente > 0
    ).count()

    styles = getSampleStyleSheet()
    heading_style = ParagraphStyle("CustomHeading", parent=styles["Heading2"], fontSize=12, spaceAfter=6)

    elements = []
    _pdf_title(elements, titulo)

    # -------------------------------------------------------------
    # Tabla 1: Ventas hoy / ayer / mes actual
    # -------------------------------------------------------------
    elements.append(Paragraph("VENTAS", heading_style))

    ventas_data = [
        ["Período", "Cantidad Ventas", "Total Ventas", "Promedio por Venta"],
        ["Hoy", cant_hoy, _money(total_hoy), _money(_safe_div(total_hoy, cant_hoy))],
        ["Ayer", cant_ayer, _money(total_ayer), _money(_safe_div(total_ayer, cant_ayer))],
        ["Mes Actual", cant_mes, _money(total_mes), _money(_safe_div(total_mes, cant_mes))],
    ]

    ventas_table = _pdf_table(
        ventas_data,
        col_widths=[2 * inch, 1.7 * inch, 2 * inch, 2 * inch],
        header_bg=colors.darkblue,
        body_bg=colors.beige,
        font_size=10,
        grid_color=colors.black
    )

    elements.append(ventas_table)
    elements.append(Spacer(1, 16))

    # -------------------------------------------------------------
    # Tabla 2: Inventario + Clientes
    # -------------------------------------------------------------
    elements.append(Paragraph("INVENTARIO Y CLIENTES", heading_style))

    otros_data = [
        ["Ítem", "Cantidad"],
        ["Productos bajo stock", bajo_stock],
        ["Productos sin stock", sin_stock],
        ["Clientes activos", clientes_total],
        ["Clientes con crédito", clientes_con_credito],
    ]

    otros_table = _pdf_table(
        otros_data,
        col_widths=[3.5 * inch, 2 * inch],
        header_bg=colors.darkgreen,
        body_bg=colors.whitesmoke,
        font_size=10,
        grid_color=colors.black
    )

    elements.append(otros_table)
    elements.append(Spacer(1, 16))

    elements.append(Paragraph("Sistema de Ventas e Inventario", styles["Normal"]))
    elements.append(Paragraph("Reporte generado automáticamente", styles["Italic"]))

    doc.build(elements)
    return buffer



# =============================================================================
# PDF: Diario (desde/hasta)
# =============================================================================
# Genera un reporte por día en un rango.
# - landscape porque tiene varias columnas
# =============================================================================

def generar_pdf_por_dia(buffer: BytesIO, desde: str, hasta: str, titulo: str):
    desde_date = _parse_date(desde)
    hasta_date = _parse_date(hasta)

    if not desde_date or not hasta_date:
        raise ValueError("Fechas inválidas (use YYYY-MM-DD)")
    if desde_date > hasta_date:
        raise ValueError("Fecha 'desde' no puede ser mayor que 'hasta'")

    resultados = _q_ventas_por_dia(desde_date, hasta_date)

    doc = _pdf_doc_landscape(buffer)
    styles = getSampleStyleSheet()

    elements = []
    _pdf_title(
        elements,
        titulo,
        subtitle=f"Período: {desde_date.strftime('%d/%m/%Y')} - {hasta_date.strftime('%d/%m/%Y')}"
    )

    total_ventas = sum(int(r.cantidad_ventas or 0) for r in resultados)
    total_monto = sum(_to_float(r.total_ventas) for r in resultados)

    resumen_data = [
        ["Días con Ventas", "Total Ventas", "Monto Total", "Promedio Diario"],
        [len(resultados), total_ventas, _money(total_monto), _money(_safe_div(total_monto, len(resultados)))]
    ]

    resumen_table = _pdf_table(
        resumen_data,
        col_widths=[2 * inch, 2 * inch, 2.5 * inch, 2.5 * inch],
        header_bg=colors.darkblue,
        body_bg=colors.lightblue,
        font_size=11,
        grid_color=colors.black
    )

    elements.append(resumen_table)
    elements.append(Spacer(1, 16))

    if resultados:
        elements.append(Paragraph("DETALLE POR DÍA", styles["Heading2"]))

        headers = ["Fecha", "Ventas", "Total", "Subtotal", "Impuestos", "Descuento", "Prom/Venta"]
        table_data = [headers]

        for res in resultados:
            cant = int(res.cantidad_ventas or 0)
            total = _to_float(res.total_ventas)
            promedio = _safe_div(total, cant)

            table_data.append([
                res.fecha_venta.strftime("%d/%m/%Y"),
                cant,
                _money(total),
                _money(res.subtotal),
                _money(res.impuestos),
                _money(res.descuento),
                _money(promedio)
            ])

        col_widths = [1.2 * inch, 0.8 * inch, 1.2 * inch, 1.2 * inch, 1 * inch, 1 * inch, 1.2 * inch]
        main_table = _pdf_table(table_data, col_widths=col_widths, header_bg=colors.grey, body_bg=colors.beige)

        elements.append(main_table)
    else:
        elements.append(Paragraph("No hay ventas en el período seleccionado", styles["Heading3"]))

    elements.append(Spacer(1, 16))
    elements.append(Paragraph("Fin del reporte", styles["Italic"]))

    doc.build(elements)
    return buffer



# =============================================================================
# PDF: Detalle de un día específico
# =============================================================================
# Genera un PDF de detalle de ventas del día con:
# - Resumen del día
# - Métodos de pago
# - Ventas con items
#
# Usa portrait porque se lee como informe detallado.
# =============================================================================

def generar_pdf_detalle_dia(buffer: BytesIO, fecha_str: str, titulo: str):
    fecha = _parse_date(fecha_str)
    if not fecha:
        raise ValueError("Fecha inválida (use YYYY-MM-DD)")

    ventas = (
        Venta.query.options(
            selectinload(Venta.detalles).selectinload(DetalleVenta.producto),
            selectinload(Venta.cliente),
            selectinload(Venta.usuario),
        )
        .filter(Venta.fecha_venta == fecha, Venta.estado == "completada")
        .order_by(Venta.created_at.desc())
        .all()
    )

    totales = db.session.query(
        func.count(Venta.id).label("cantidad"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total"),
        func.coalesce(func.sum(Venta.subtotal), Decimal("0")).label("subtotal"),
        func.coalesce(func.sum(Venta.impuestos), Decimal("0")).label("impuestos"),
        func.coalesce(func.sum(Venta.descuento), Decimal("0")).label("descuento")
    ).filter(
        Venta.fecha_venta == fecha,
        Venta.estado == "completada"
    ).first()

    metodos_query = db.session.query(
        Venta.tipo_pago,
        func.count(Venta.id).label("cantidad"),
        func.coalesce(func.sum(Venta.total), Decimal("0")).label("total")
    ).filter(
        Venta.fecha_venta == fecha,
        Venta.estado == "completada"
    ).group_by(Venta.tipo_pago).all()

    doc = _pdf_doc_portrait(buffer)
    styles = getSampleStyleSheet()

    elements = []
    _pdf_title(elements, titulo, subtitle=f"Fecha: {fecha.strftime('%Y-%m-%d')}")

    resumen_data = [
        ["Total Ventas", "Monto Total", "Subtotal", "Impuestos", "Descuento"],
        [
            int(totales.cantidad or 0),
            _money(totales.total),
            _money(totales.subtotal),
            _money(totales.impuestos),
            _money(totales.descuento),
        ]
    ]

    resumen_table = _pdf_table(
        resumen_data,
        col_widths=[1.2 * inch, 1.5 * inch, 1.5 * inch, 1.2 * inch, 1.2 * inch],
        header_bg=colors.darkgreen,
        body_bg=colors.lightgreen,
        font_size=10,
        grid_color=colors.black
    )
    elements.append(resumen_table)
    elements.append(Spacer(1, 12))

    # -------------------------------------------------------------
    # Sección métodos de pago (si existieran)
    # -------------------------------------------------------------
    if metodos_query:
        elements.append(Paragraph("MÉTODOS DE PAGO", styles["Heading2"]))

        metodos_data = [["Método", "Cantidad", "Total", "%"]]
        total_dia = _to_float(totales.total)

        for m in metodos_query:
            m_total = _to_float(m.total)
            porcentaje = (m_total / total_dia * 100) if total_dia > 0 else 0
            metodos_data.append([
                (m.tipo_pago or "").upper(),
                int(m.cantidad or 0),
                _money(m_total),
                f"{porcentaje:.1f}%"
            ])

        metodos_table = _pdf_table(
            metodos_data,
            col_widths=[1.5 * inch, 1 * inch, 1.5 * inch, 1 * inch],
            header_bg=colors.grey,
            body_bg=colors.whitesmoke,
            font_size=10
        )
        elements.append(metodos_table)
        elements.append(Spacer(1, 12))

    # -------------------------------------------------------------
    # Sección detalle ventas
    # -------------------------------------------------------------
    if ventas:
        elements.append(Paragraph(f"VENTAS DEL DÍA ({len(ventas)})", styles["Heading2"]))
        elements.append(Spacer(1, 6))

        for i, venta in enumerate(ventas, 1):
            venta_header = f"Venta #{venta.id} - {venta.created_at.strftime('%H:%M:%S') if venta.created_at else ''}"
            elements.append(Paragraph(venta_header, styles["Heading3"]))

            info_data = [
                ["Cliente", venta.cliente.nombre_completo if venta.cliente else "Consumidor Final"],
                ["Usuario", venta.usuario.nombre_completo if venta.usuario else ""],
                ["Total", _money(venta.total)],
                ["Método", (venta.tipo_pago or "").upper()],
            ]

            info_table = Table(info_data, colWidths=[1.5 * inch, 4 * inch])
            info_table.setStyle(TableStyle([
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("ALIGN", (0, 0), (0, -1), "LEFT"),
                ("ALIGN", (1, 0), (1, -1), "LEFT"),
                ("BACKGROUND", (0, 0), (-1, -1), colors.whitesmoke),
            ]))
            elements.append(info_table)
            elements.append(Spacer(1, 6))

            if venta.detalles:
                items_data = [["Producto", "Cant", "Precio", "Subtotal"]]
                for d in venta.detalles:
                    items_data.append([
                        d.producto.nombre if d.producto else "N/A",
                        int(d.cantidad or 0),
                        _money(d.precio_unitario),
                        _money(d.subtotal),
                    ])

                items_data.append(["TOTAL", "", "", _money(venta.total)])

                items_table = Table(items_data, colWidths=[3 * inch, 0.6 * inch, 1 * inch, 1.2 * inch])
                items_table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                    ("GRID", (0, 0), (-1, -2), 0.5, colors.grey),
                    ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),
                    ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                    ("BACKGROUND", (0, -1), (-1, -1), colors.lightblue),
                ]))
                elements.append(items_table)

            elements.append(Spacer(1, 10))

            # Cada 3 ventas mete salto de página para evitar PDF feo y comprimido
            if i % 3 == 0 and i < len(ventas):
                elements.append(PageBreak())

    else:
        elements.append(Paragraph("No hay ventas registradas para este día", styles["Heading3"]))

    elements.append(Spacer(1, 16))
    elements.append(Paragraph("Fin del reporte", styles["Italic"]))

    doc.build(elements)
    return buffer



# =============================================================================
# PDF: Mensual (por año)
# =============================================================================
# Genera reporte anual dividido por meses (1..12).
# - Siempre imprime los 12 meses
# - Incluye totales al final
# =============================================================================

def generar_pdf_mensual(buffer: BytesIO, anio_str: str, titulo: str):
    try:
        anio = int(anio_str)
    except ValueError:
        raise ValueError("Año inválido")

    resultados = _q_ventas_por_mes(anio)

    meses_nombres = ["Ene", "Feb", "Mar", "Abr", "May", "Jun",
                     "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]

    meses_data = []
    for mes_num in range(1, 13):
        mes_result = next((r for r in resultados if int(r.mes) == mes_num), None)
        if mes_result:
            meses_data.append({
                "mes": mes_num,
                "nombre": meses_nombres[mes_num - 1],
                "cantidad": int(mes_result.cantidad_ventas or 0),
                "total": _to_float(mes_result.total_ventas),
                "subtotal": _to_float(mes_result.subtotal),
                "impuestos": _to_float(mes_result.impuestos),
                "descuento": _to_float(mes_result.descuento)
            })
        else:
            meses_data.append({
                "mes": mes_num,
                "nombre": meses_nombres[mes_num - 1],
                "cantidad": 0,
                "total": 0.0,
                "subtotal": 0.0,
                "impuestos": 0.0,
                "descuento": 0.0
            })

    doc = _pdf_doc_landscape(buffer)
    styles = getSampleStyleSheet()

    elements = []
    _pdf_title(elements, titulo, subtitle=f"Año: {anio}")

    total_ventas = sum(m["cantidad"] for m in meses_data)
    total_monto = sum(m["total"] for m in meses_data)
    meses_con_ventas = [m for m in meses_data if m["cantidad"] > 0]

    resumen_data = [
        ["Año", "Meses con Ventas", "Total Ventas", "Monto Total", "Promedio Mensual"],
        [
            anio,
            len(meses_con_ventas),
            total_ventas,
            _money(total_monto),
            _money(_safe_div(total_monto, len(meses_con_ventas)))
        ]
    ]

    resumen_table = _pdf_table(
        resumen_data,
        col_widths=[1.5 * inch, 1.5 * inch, 1.5 * inch, 2 * inch, 2 * inch],
        header_bg=colors.darkblue,
        body_bg=colors.lightblue,
        font_size=10,
        grid_color=colors.black
    )

    elements.append(resumen_table)
    elements.append(Spacer(1, 16))

    elements.append(Paragraph("DETALLE POR MES", styles["Heading2"]))

    headers = ["Mes", "Ventas", "Total", "Subtotal", "Impuestos", "Descuento", "Prom/Venta"]
    table_data = [headers]

    for mes in meses_data:
        cant = mes["cantidad"]
        total = mes["total"]
        table_data.append([
            mes["nombre"],
            cant,
            _money(total),
            _money(mes["subtotal"]),
            _money(mes["impuestos"]),
            _money(mes["descuento"]),
            _money(_safe_div(total, cant))
        ])

    # Totales finales del año
    table_data.append([
        "TOTAL AÑO",
        total_ventas,
        _money(total_monto),
        _money(sum(m["subtotal"] for m in meses_data)),
        _money(sum(m["impuestos"] for m in meses_data)),
        _money(sum(m["descuento"] for m in meses_data)),
        _money(_safe_div(total_monto, total_ventas))
    ])

    col_widths = [1 * inch, 0.8 * inch, 1.2 * inch, 1.2 * inch, 1 * inch, 1 * inch, 1.2 * inch]
    main_table = Table(table_data, colWidths=col_widths, repeatRows=1)

    main_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 9),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),

        ("BACKGROUND", (0, 1), (-1, -2), colors.beige),
        ("GRID", (0, 0), (-1, -2), 0.5, colors.grey),

        ("BACKGROUND", (0, -1), (-1, -1), colors.lightgreen),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),
    ]))

    elements.append(main_table)
    elements.append(Spacer(1, 16))
    elements.append(Paragraph(f"Reporte anual {anio} - Sistema de Ventas", styles["Italic"]))

    doc.build(elements)
    return buffer



# =============================================================================
# PDF: Anual (por rango de años)
# =============================================================================
# Genera reporte por años (macro).
# Incluye:
# - resumen total del período
# - tabla por año con crecimiento porcentual
#
# Crecimiento %:
# - compara el total de un año vs el año anterior dentro del arreglo
# - si crece -> verde
# - si baja -> rojo
# =============================================================================

def generar_pdf_anual(buffer: BytesIO, desde_anio_str: Optional[str], hasta_anio_str: Optional[str], limit_str: Optional[str], titulo: str):
    if desde_anio_str and hasta_anio_str:
        try:
            desde = int(desde_anio_str)
            hasta = int(hasta_anio_str)
            if desde > hasta:
                raise ValueError("Año 'desde' no puede ser mayor que 'hasta'")
        except ValueError as e:
            raise ValueError(f"Años inválidos: {e}")
    else:
        limit = _parse_int(limit_str, 5, min_value=1)
        hasta = date.today().year
        desde = hasta - limit + 1

    resultados = _q_ventas_por_anio(desde, hasta)

    anios_data = [{
        "anio": int(r.anio),
        "cantidad": int(r.cantidad_ventas or 0),
        "total": _to_float(r.total_ventas)
    } for r in resultados]

    anios_data.sort(key=lambda x: x["anio"], reverse=True)

    doc = _pdf_doc_landscape(buffer)
    styles = getSampleStyleSheet()

    elements = []
    subtitle = f"Período: {desde} - {hasta}" if (desde_anio_str and hasta_anio_str) else f"Últimos {len(anios_data)} años"
    _pdf_title(elements, titulo, subtitle=subtitle)

    total_ventas = sum(a["cantidad"] for a in anios_data)
    total_monto = sum(a["total"] for a in anios_data)

    resumen_data = [
        ["Años", "Total Ventas", "Monto Total", "Promedio Anual", "Promedio por Venta"],
        [
            len(anios_data),
            total_ventas,
            _money(total_monto),
            _money(_safe_div(total_monto, len(anios_data))),
            _money(_safe_div(total_monto, total_ventas)),
        ]
    ]

    resumen_table = _pdf_table(
        resumen_data,
        col_widths=[1.2 * inch, 1.5 * inch, 2 * inch, 1.8 * inch, 1.8 * inch],
        header_bg=colors.darkgreen,
        body_bg=colors.lightgreen,
        font_size=10,
        grid_color=colors.black
    )
    elements.append(resumen_table)
    elements.append(Spacer(1, 16))

    if anios_data:
        elements.append(Paragraph("DETALLE POR AÑO", styles["Heading2"]))

        headers = ["Año", "Ventas", "Total", "Promedio por Venta", "Crecimiento %"]
        table_data = [headers]

        growth_styles = []
        for i, row in enumerate(anios_data):
            anio = row["anio"]
            cant = row["cantidad"]
            total = row["total"]
            promedio = _safe_div(total, cant)

            crecimiento = "N/A"

            # Comparación con el "año anterior" dentro del arreglo
            # (como está ordenado desc, el anterior está en i+1)
            if i < len(anios_data) - 1:
                prev_total = anios_data[i + 1]["total"]
                if prev_total > 0:
                    crec = ((total - prev_total) / prev_total) * 100
                    if crec > 0:
                        crecimiento = f"▲ {crec:+.1f}%"
                        growth_styles.append(("TEXTCOLOR", (4, i + 1), (4, i + 1), colors.green))
                    elif crec < 0:
                        crecimiento = f"▼ {crec:+.1f}%"
                        growth_styles.append(("TEXTCOLOR", (4, i + 1), (4, i + 1), colors.red))
                    else:
                        crecimiento = f"= {crec:+.1f}%"

            table_data.append([
                str(anio),
                cant,
                _money(total),
                _money(promedio),
                crecimiento
            ])

        col_widths = [1 * inch, 1 * inch, 1.5 * inch, 1.5 * inch, 1.5 * inch]
        main_table = Table(table_data, colWidths=col_widths, repeatRows=1)

        base_style = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 6),

            ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ]
        base_style.extend(growth_styles)

        main_table.setStyle(TableStyle(base_style))
        elements.append(main_table)
    else:
        elements.append(Paragraph("No hay ventas en el período seleccionado", styles["Heading3"]))

    elements.append(Spacer(1, 16))
    elements.append(Paragraph("Reporte histórico - Sistema de Ventas", styles["Italic"]))

    doc.build(elements)
    return buffer
