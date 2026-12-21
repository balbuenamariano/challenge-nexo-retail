"""Tablas del modelo analítico (SQLite). La clave primaria de cada tabla es lo que
permite cargar dos veces lo mismo sin duplicar: la fila nueva reemplaza a la vieja."""

TABLAS = {
    "ventas": ["id_venta", "id_pedido", "fecha", "mes", "id_producto", "id_cliente", "id_tienda",
               "cantidad", "precio_unitario", "canal_venta", "categoria_venta", "nombre_cliente",
               "nombre_tienda", "pais", "moneda", "nombre_producto", "categoria_producto",
               "subcategoria_producto", "codigo_promocion", "venta_usd", "tasa", "venta_local",
               "fuente"],
    "devoluciones": ["id_devolucion", "id_venta", "fecha", "mes", "id_producto", "id_cliente",
                     "id_tienda", "cantidad_devuelta", "motivo", "precio_unitario",
                     "nombre_cliente", "nombre_tienda", "pais", "moneda", "nombre_producto",
                     "categoria_producto", "devolucion_usd", "tasa", "devolucion_local", "fuente"],
    "precios": ["id_producto", "vigencia_desde", "precio_lista", "fuente"],
    "costos": ["periodo", "id_producto", "costo_unitario", "fuente"],
    "objetivos": ["periodo", "id_tienda", "objetivo_ventas", "fuente"],
    "tasas_cambio": ["moneda", "mes", "tasa", "fecha_tasa", "origen"],
}

DDL = """
CREATE TABLE IF NOT EXISTS ventas (
    id_venta INTEGER PRIMARY KEY, id_pedido TEXT, fecha TEXT, mes TEXT,
    id_producto INTEGER, id_cliente TEXT, id_tienda INTEGER, cantidad INTEGER,
    precio_unitario REAL, canal_venta TEXT, categoria_venta TEXT, nombre_cliente TEXT,
    nombre_tienda TEXT, pais TEXT, moneda TEXT, nombre_producto TEXT, categoria_producto TEXT,
    subcategoria_producto TEXT, codigo_promocion TEXT, venta_usd REAL, tasa REAL,
    venta_local REAL, fuente TEXT);
CREATE TABLE IF NOT EXISTS devoluciones (
    id_devolucion INTEGER PRIMARY KEY, id_venta INTEGER, fecha TEXT, mes TEXT,
    id_producto INTEGER, id_cliente TEXT, id_tienda INTEGER, cantidad_devuelta INTEGER,
    motivo TEXT, precio_unitario REAL, nombre_cliente TEXT, nombre_tienda TEXT, pais TEXT,
    moneda TEXT, nombre_producto TEXT, categoria_producto TEXT, devolucion_usd REAL,
    tasa REAL, devolucion_local REAL, fuente TEXT);
CREATE TABLE IF NOT EXISTS precios (
    id_producto INTEGER, vigencia_desde TEXT, precio_lista REAL, fuente TEXT,
    PRIMARY KEY (id_producto, vigencia_desde));
CREATE TABLE IF NOT EXISTS costos (
    periodo TEXT, id_producto INTEGER, costo_unitario REAL, fuente TEXT,
    PRIMARY KEY (periodo, id_producto));
CREATE TABLE IF NOT EXISTS objetivos (
    periodo TEXT, id_tienda INTEGER, objetivo_ventas REAL, fuente TEXT,
    PRIMARY KEY (periodo, id_tienda));
CREATE TABLE IF NOT EXISTS tasas_cambio (
    moneda TEXT, mes TEXT, tasa REAL, fecha_tasa TEXT, origen TEXT,
    PRIMARY KEY (moneda, mes));
CREATE TABLE IF NOT EXISTS apartados (
    tabla TEXT, fuente TEXT, fila INTEGER, clave TEXT, motivo TEXT, original TEXT,
    corrida TEXT, PRIMARY KEY (tabla, fuente, fila));
CREATE TABLE IF NOT EXISTS log_ejecucion (
    corrida TEXT, paso TEXT, fuente TEXT, inicio TEXT, fin TEXT, estado TEXT,
    filas_leidas INTEGER, filas_cargadas INTEGER, filas_apartadas INTEGER, mensaje TEXT);

DROP VIEW IF EXISTS v_ventas_bi;
CREATE VIEW v_ventas_bi AS
SELECT v.*, substr(v.fecha, 1, 4) AS anio,
       c.costo_unitario,
       v.cantidad * c.costo_unitario AS costo_usd,
       v.venta_usd - v.cantidad * c.costo_unitario AS margen_usd
FROM ventas v
LEFT JOIN costos c ON c.periodo = v.mes AND c.id_producto = v.id_producto;
"""


def crear(con):
    con.executescript(DDL)
    con.commit()
