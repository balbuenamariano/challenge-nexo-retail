"""Las 6 consultas de control (Parte 2). Se corren siempre sobre la base ya cargada."""
from src import config

CONSULTAS = [
    ("1. Venta bruta 2025 (USD)",
     "SELECT ROUND(SUM(venta_usd), 2) AS venta_bruta_usd FROM ventas WHERE fecha LIKE '2025-%'"),
    ("2. Margen bruto % 2025 por categoría de producto (solo líneas con costo)",
     """SELECT categoria_producto,
               ROUND(100.0 * SUM(margen_usd) / SUM(CASE WHEN costo_unitario IS NOT NULL THEN venta_usd END), 2) AS margen_pct,
               COUNT(*) AS lineas, SUM(costo_unitario IS NULL) AS lineas_sin_costo
        FROM v_ventas_bi WHERE anio = '2025' GROUP BY categoria_producto ORDER BY categoria_producto"""),
    ("3. Venta bruta 2025 por país en moneda local (cada venta con la tasa de su mes)",
     """SELECT pais, moneda, ROUND(SUM(venta_local), 2) AS venta_bruta_local
        FROM ventas WHERE fecha LIKE '2025-%' GROUP BY pais, moneda ORDER BY pais"""),
    ("4. Enero 2026: venta bruta USD, líneas de venta y líneas sin costo",
     """SELECT ROUND(SUM(venta_usd), 2) AS venta_bruta_usd, COUNT(*) AS lineas_venta,
               SUM(costo_unitario IS NULL) AS lineas_sin_costo
        FROM v_ventas_bi WHERE mes = '2026-01'"""),
    ("5. Precio de lista vigente del Smart TV 55\" al 20/01/2026",
     """SELECT p.id_producto, p.vigencia_desde, p.precio_lista FROM precios p
        WHERE p.id_producto = (SELECT id_producto FROM ventas WHERE nombre_producto LIKE 'Smart TV 55%' LIMIT 1)
          AND p.vigencia_desde <= '2026-01-20'
        ORDER BY p.vigencia_desde DESC LIMIT 1"""),
    ("6. Filas de ventas en la base (se compara tras correr el pipeline dos veces)",
     "SELECT COUNT(*) AS filas_ventas FROM ventas"),
]


def paso_consultas(con, corrida):
    lineas = []
    for titulo, sql in CONSULTAS:
        cur = con.execute(sql)
        columnas = [d[0] for d in cur.description]
        lineas.append(f"\n{titulo}")
        lineas.append("  " + " | ".join(columnas))
        for fila in cur.fetchall():
            lineas.append("  " + " | ".join(str(v) for v in fila))
    texto = "\n".join(lineas)
    config.RESULTADOS.parent.mkdir(parents=True, exist_ok=True)
    config.RESULTADOS.write_text(texto, encoding="utf-8")
    print(texto)
    return [], f"Resultados guardados en {config.RESULTADOS.name}"
