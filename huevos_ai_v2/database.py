"""
Huevos AI — Base de datos SQLite
Tablas: ventas, pedidos_pendientes, gastos, produccion, clientes
"""

import sqlite3
import os
from datetime import datetime, timezone, date

DB_PATH = os.getenv("DB_PATH", "huevos.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    """Crea todas las tablas si no existen"""
    conn = get_conn()
    c = conn.cursor()

    # Clientes
    c.execute("""
        CREATE TABLE IF NOT EXISTS clientes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL UNIQUE,
            telefono TEXT,
            direccion TEXT,
            creado_en TEXT DEFAULT (datetime('now'))
        )
    """)

    # Ventas
    c.execute("""
        CREATE TABLE IF NOT EXISTS ventas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_nombre TEXT NOT NULL,
            tipo TEXT NOT NULL,          -- 'canasta' o 'sueltos'
            cantidad REAL NOT NULL,      -- canastas o huevos
            precio_unit REAL NOT NULL,   -- precio por canasta o por huevo
            total REAL NOT NULL,
            pagado INTEGER DEFAULT 0,    -- 0=debe, 1=pagó
            nota TEXT,
            fecha TEXT DEFAULT (date('now')),
            creado_en TEXT DEFAULT (datetime('now'))
        )
    """)

    # Pedidos pendientes
    c.execute("""
        CREATE TABLE IF NOT EXISTS pedidos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_nombre TEXT NOT NULL,
            tipo TEXT NOT NULL,
            cantidad REAL NOT NULL,
            precio_unit REAL,
            total REAL,
            estado TEXT DEFAULT 'pendiente',  -- 'pendiente' o 'entregado'
            nota TEXT,
            fecha_pedido TEXT DEFAULT (date('now')),
            fecha_entrega TEXT,
            creado_en TEXT DEFAULT (datetime('now'))
        )
    """)

    # Gastos
    c.execute("""
        CREATE TABLE IF NOT EXISTS gastos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            concepto TEXT NOT NULL,
            monto REAL NOT NULL,
            categoria TEXT DEFAULT 'general',  -- 'insumos','transporte','personal','general'
            nota TEXT,
            fecha TEXT DEFAULT (date('now')),
            creado_en TEXT DEFAULT (datetime('now'))
        )
    """)

    # Precios actuales
    c.execute("""
        CREATE TABLE IF NOT EXISTS precios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            producto TEXT NOT NULL UNIQUE,
            precio REAL NOT NULL,
            huevos_por_unidad INTEGER DEFAULT 30,
            actualizado_en TEXT DEFAULT (datetime('now'))
        )
    """)

    # Historial de precios
    c.execute("""
        CREATE TABLE IF NOT EXISTS precios_historial (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            producto TEXT NOT NULL,
            precio_anterior REAL,
            precio_nuevo REAL NOT NULL,
            fecha TEXT DEFAULT (date('now'))
        )
    """)

    # Insertar precios por defecto si no existen
    c.execute("INSERT OR IGNORE INTO precios (producto, precio, huevos_por_unidad) VALUES ('canasta', 8000, 30)")
    c.execute("INSERT OR IGNORE INTO precios (producto, precio, huevos_por_unidad) VALUES ('cubeta', 12000, 48)")
    c.execute("INSERT OR IGNORE INTO precios (producto, precio, huevos_por_unidad) VALUES ('huevo', 300, 1)")

    # Producción diaria
    c.execute("""
        CREATE TABLE IF NOT EXISTS produccion (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT UNIQUE DEFAULT (date('now')),
            huevos_recolectados INTEGER NOT NULL,
            canastas_llenas INTEGER DEFAULT 0,
            huevos_por_canasta INTEGER DEFAULT 30,
            nota TEXT
        )
    """)

    conn.commit()
    conn.close()
    print("✅ Base de datos inicializada")


# ─── VENTAS ───────────────────────────────────────────────────────────────────

def registrar_venta(cliente: str, tipo: str, cantidad: float,
                    precio_unit: float, pagado: bool = True, nota: str = "") -> dict:
    total = round(cantidad * precio_unit, 0)
    conn = get_conn()
    conn.execute("""
        INSERT INTO ventas (cliente_nombre, tipo, cantidad, precio_unit, total, pagado, nota)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (cliente.title(), tipo, cantidad, precio_unit, total, int(pagado), nota))
    # Registrar cliente automáticamente
    conn.execute("""
        INSERT OR IGNORE INTO clientes (nombre) VALUES (?)
    """, (cliente.title(),))
    conn.commit()
    conn.close()
    return {"cliente": cliente.title(), "tipo": tipo, "cantidad": cantidad,
            "precio_unit": precio_unit, "total": total, "pagado": pagado}


def get_ventas_hoy() -> list:
    conn = get_conn()
    rows = conn.execute("""
        SELECT * FROM ventas WHERE fecha = date('now') ORDER BY creado_en DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_ventas_semana() -> list:
    conn = get_conn()
    rows = conn.execute("""
        SELECT * FROM ventas
        WHERE fecha >= date('now', '-6 days')
        ORDER BY fecha DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_deudas() -> list:
    conn = get_conn()
    rows = conn.execute("""
        SELECT cliente_nombre, SUM(total) as total_debe,
               COUNT(*) as num_ventas, MAX(fecha) as ultima_venta
        FROM ventas WHERE pagado = 0
        GROUP BY cliente_nombre
        ORDER BY total_debe DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def marcar_pagado(cliente: str) -> int:
    conn = get_conn()
    c = conn.execute("""
        UPDATE ventas SET pagado = 1
        WHERE LOWER(cliente_nombre) = LOWER(?) AND pagado = 0
    """, (cliente,))
    affected = c.rowcount
    conn.commit()
    conn.close()
    return affected


# ─── PEDIDOS ──────────────────────────────────────────────────────────────────

def registrar_pedido(cliente: str, tipo: str, cantidad: float,
                     precio_unit: float = None, nota: str = "") -> dict:
    total = round(cantidad * precio_unit, 0) if precio_unit else None
    conn = get_conn()
    conn.execute("""
        INSERT INTO pedidos (cliente_nombre, tipo, cantidad, precio_unit, total, nota)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (cliente.title(), tipo, cantidad, precio_unit, total, nota))
    conn.execute("INSERT OR IGNORE INTO clientes (nombre) VALUES (?)", (cliente.title(),))
    conn.commit()
    conn.close()
    return {"cliente": cliente.title(), "tipo": tipo, "cantidad": cantidad, "estado": "pendiente"}


def get_pedidos_pendientes() -> list:
    conn = get_conn()
    rows = conn.execute("""
        SELECT * FROM pedidos WHERE estado = 'pendiente'
        ORDER BY fecha_pedido ASC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def entregar_pedido(pedido_id: int) -> bool:
    conn = get_conn()
    c = conn.execute("""
        UPDATE pedidos SET estado = 'entregado',
        fecha_entrega = date('now')
        WHERE id = ? AND estado = 'pendiente'
    """, (pedido_id,))
    affected = c.rowcount
    conn.commit()
    conn.close()
    return affected > 0


def entregar_pedido_cliente(cliente: str) -> int:
    """Entrega todos los pedidos pendientes de un cliente"""
    conn = get_conn()
    c = conn.execute("""
        UPDATE pedidos SET estado = 'entregado', fecha_entrega = date('now')
        WHERE LOWER(cliente_nombre) = LOWER(?) AND estado = 'pendiente'
    """, (cliente,))
    affected = c.rowcount
    conn.commit()
    conn.close()
    return affected


# ─── GASTOS ───────────────────────────────────────────────────────────────────

def registrar_gasto(concepto: str, monto: float,
                    categoria: str = "general", nota: str = "") -> dict:
    conn = get_conn()
    conn.execute("""
        INSERT INTO gastos (concepto, monto, categoria, nota)
        VALUES (?, ?, ?, ?)
    """, (concepto, monto, categoria, nota))
    conn.commit()
    conn.close()
    return {"concepto": concepto, "monto": monto, "categoria": categoria}


def get_gastos_semana() -> list:
    conn = get_conn()
    rows = conn.execute("""
        SELECT * FROM gastos
        WHERE fecha >= date('now', '-6 days')
        ORDER BY fecha DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ─── PRODUCCIÓN ───────────────────────────────────────────────────────────────

def registrar_produccion(huevos: int, huevos_por_canasta: int = 30, nota: str = "") -> dict:
    canastas = huevos // huevos_por_canasta
    conn = get_conn()
    conn.execute("""
        INSERT INTO produccion (fecha, huevos_recolectados, canastas_llenas, huevos_por_canasta, nota)
        VALUES (date('now'), ?, ?, ?, ?)
        ON CONFLICT(fecha) DO UPDATE SET
            huevos_recolectados = excluded.huevos_recolectados,
            canastas_llenas = excluded.canastas_llenas,
            nota = excluded.nota
    """, (huevos, canastas, huevos_por_canasta, nota))
    conn.commit()
    conn.close()
    return {"huevos": huevos, "canastas": canastas, "fecha": str(date.today())}


def get_produccion_semana() -> list:
    conn = get_conn()
    rows = conn.execute("""
        SELECT * FROM produccion
        WHERE fecha >= date('now', '-6 days')
        ORDER BY fecha DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ─── ESTADÍSTICAS ─────────────────────────────────────────────────────────────

def get_estadisticas_semana() -> dict:
    conn = get_conn()

    # Ventas
    v = conn.execute("""
        SELECT
            COUNT(*) as num_ventas,
            SUM(total) as ingresos_total,
            SUM(CASE WHEN pagado=1 THEN total ELSE 0 END) as cobrado,
            SUM(CASE WHEN pagado=0 THEN total ELSE 0 END) as por_cobrar,
            SUM(CASE WHEN tipo='canasta' THEN cantidad ELSE 0 END) as canastas_vendidas,
            SUM(CASE WHEN tipo='sueltos' THEN cantidad ELSE 0 END) as huevos_sueltos
        FROM ventas WHERE fecha >= date('now', '-6 days')
    """).fetchone()

    # Gastos
    g = conn.execute("""
        SELECT SUM(monto) as total_gastos, COUNT(*) as num_gastos
        FROM gastos WHERE fecha >= date('now', '-6 days')
    """).fetchone()

    # Producción
    p = conn.execute("""
        SELECT SUM(huevos_recolectados) as total_huevos,
               SUM(canastas_llenas) as total_canastas,
               COUNT(*) as dias_registrados
        FROM produccion WHERE fecha >= date('now', '-6 days')
    """).fetchone()

    # Pedidos pendientes
    pp = conn.execute("""
        SELECT COUNT(*) as total FROM pedidos WHERE estado = 'pendiente'
    """).fetchone()

    conn.close()

    ingresos = v["ingresos_total"] or 0
    gastos   = g["total_gastos"] or 0

    return {
        "ventas": {
            "num_ventas":       v["num_ventas"] or 0,
            "ingresos_total":   ingresos,
            "cobrado":          v["cobrado"] or 0,
            "por_cobrar":       v["por_cobrar"] or 0,
            "canastas":         v["canastas_vendidas"] or 0,
            "huevos_sueltos":   v["huevos_sueltos"] or 0,
        },
        "gastos": {
            "total":     gastos,
            "num":       g["num_gastos"] or 0,
        },
        "produccion": {
            "total_huevos":  p["total_huevos"] or 0,
            "total_canastas": p["total_canastas"] or 0,
            "dias":          p["dias_registrados"] or 0,
        },
        "pedidos_pendientes": pp["total"] or 0,
        "ganancia_neta":      round(ingresos - gastos, 0),
    }


def get_clientes() -> list:
    conn = get_conn()
    rows = conn.execute("""
        SELECT c.nombre,
               COUNT(v.id) as num_compras,
               SUM(v.total) as total_comprado,
               SUM(CASE WHEN v.pagado=0 THEN v.total ELSE 0 END) as debe
        FROM clientes c
        LEFT JOIN ventas v ON LOWER(c.nombre) = LOWER(v.cliente_nombre)
        GROUP BY c.nombre
        ORDER BY total_comprado DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


if __name__ == "__main__":
    init_db()


# ─── PRECIOS ──────────────────────────────────────────────────────────────────

def get_precios() -> dict:
    """Retorna todos los precios actuales"""
    conn = get_conn()
    rows = conn.execute("SELECT * FROM precios ORDER BY producto").fetchall()
    conn.close()
    return {r["producto"]: {"precio": r["precio"], "huevos": r["huevos_por_unidad"]} for r in rows}


def get_precio(producto: str) -> float | None:
    """Retorna precio actual de un producto"""
    conn = get_conn()
    row = conn.execute(
        "SELECT precio FROM precios WHERE LOWER(producto) = LOWER(?)", (producto,)
    ).fetchone()
    conn.close()
    return row["precio"] if row else None


def actualizar_precio(producto: str, precio_nuevo: float) -> dict:
    """Actualiza precio y guarda historial"""
    conn = get_conn()
    # Precio anterior
    row = conn.execute(
        "SELECT precio FROM precios WHERE LOWER(producto) = LOWER(?)", (producto,)
    ).fetchone()
    precio_anterior = row["precio"] if row else None

    if row:
        conn.execute("""
            UPDATE precios SET precio = ?, actualizado_en = datetime('now')
            WHERE LOWER(producto) = LOWER(?)
        """, (precio_nuevo, producto))
    else:
        conn.execute("""
            INSERT INTO precios (producto, precio) VALUES (LOWER(?), ?)
        """, (producto, precio_nuevo))

    # Guardar historial
    conn.execute("""
        INSERT INTO precios_historial (producto, precio_anterior, precio_nuevo)
        VALUES (?, ?, ?)
    """, (producto.lower(), precio_anterior, precio_nuevo))

    conn.commit()
    conn.close()
    return {"producto": producto, "precio_anterior": precio_anterior, "precio_nuevo": precio_nuevo}


def get_historial_precios(producto: str = None) -> list:
    """Historial de cambios de precios"""
    conn = get_conn()
    if producto:
        rows = conn.execute("""
            SELECT * FROM precios_historial
            WHERE LOWER(producto) = LOWER(?)
            ORDER BY fecha DESC LIMIT 10
        """, (producto,)).fetchall()
    else:
        rows = conn.execute("""
            SELECT * FROM precios_historial
            ORDER BY fecha DESC LIMIT 20
        """).fetchall()
    conn.close()
    return [dict(r) for r in rows]
