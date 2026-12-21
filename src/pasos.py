"""Un paso por cada tabla. Todos reciben (con, corrida) y devuelven (filas_para_el_log, notas)."""
import pandas as pd

from src import config
from src.alertas import alertar
from src.calidad import (aplicar_reglas, completar_canal, construir_rechazos, depurar, entero,
                         exigir, fecha, numero)
from src.carga import guardar_apartados, upsert
from src.lectura import leer_fuentes
from src.modelo import TABLAS
from src.monedas import MONEDAS, meses_en_datos, obtener_tasas
from src.normalizar import limpiar_texto


# ---------------------------------------------------------------- utilidades comunes
def _tasas(con):
    """{'MXN|2025-03': 17.1, ...} leído de la tabla tasas_cambio."""
    filas = con.execute("SELECT moneda, mes, tasa FROM tasas_cambio").fetchall()
    return {f"{m}|{mes}": t for m, mes, t in filas}


def _enteros(df, columnas):
    df = df.copy()
    for c in columnas:
        df[c] = df[c].astype("int64")
    return df


def _periodo(serie):
    """Acepta '2025-03' o '2025-03-01' y devuelve fecha del mes (o vacío si no es válido)."""
    return fecha(serie, "%Y-%m").fillna(fecha(serie, "%Y-%m-%d"))


def _cerrar(con, corrida, tabla, raw, ausentes, ok, motivos, clave_texto, notas):
    """Controla que leídas = cargadas + apartadas, y recién ahí escribe todo junto
    (si algo falla a mitad de camino no queda nada a medias)."""
    rech = construir_rechazos(raw, motivos, clave_texto)
    filas = []
    for carpeta in config.CARPETAS:
        if carpeta in ausentes:
            filas.append({"fuente": carpeta, "estado": "AUSENTE", "leidas": 0, "cargadas": 0,
                          "apartadas": 0})
            notas.append(f"{carpeta}: no hay archivo de {tabla} en esta carpeta (se sigue sin error)")
            continue
        l = int((raw["fuente"] == carpeta).sum())
        c = int((ok["fuente"] == carpeta).sum())
        a = int((rech["fuente"] == carpeta).sum())
        if l != c + a:
            raise RuntimeError(f"{tabla}/{carpeta}: no cuadra leídas={l} cargadas={c} apartadas={a}")
        if l and 100.0 * a / l > config.MAX_RECHAZO_PCT:
            alertar("AVISO", f"{tabla}/{carpeta}: se apartó el {100.0 * a / l:.1f}% de las filas "
                             f"(límite {config.MAX_RECHAZO_PCT}%)")
        filas.append({"fuente": carpeta, "estado": "OK", "leidas": l, "cargadas": c, "apartadas": a})
    for (f, m), n in rech.groupby(["fuente", "motivo"]).size().items():
        notas.append(f"{f}: {n} apartadas - {m}")
    with con:
        con.execute("DELETE FROM apartados WHERE tabla = ?", (tabla,))
        upsert(con, tabla, ok)
        guardar_apartados(con, tabla, rech, corrida)
    return filas, "\n".join(notas)


# ---------------------------------------------------------------- tasas de cambio
def paso_tasas(con, corrida):
    meses = meses_en_datos()
    tasas = obtener_tasas(meses)
    filas = [(m, mes, d[m], d["fecha_tasa"], d["origen"])
             for mes, d in tasas.items() for m in MONEDAS]
    with con:
        con.executemany("INSERT OR REPLACE INTO tasas_cambio VALUES (?,?,?,?,?)", filas)
    origenes = pd.Series([d["origen"] for d in tasas.values()]).value_counts().to_dict()
    notas = f"{len(meses)} meses ({meses[0]} a {meses[-1]}); origen: {origenes}"
    return [{"fuente": "API Frankfurter", "estado": "OK", "leidas": len(filas),
             "cargadas": len(filas), "apartadas": 0}], notas


# ---------------------------------------------------------------- ventas
def paso_ventas(con, corrida):
    raw, ausentes = leer_fuentes("Ventas.csv")
    exigir(raw, ["id_venta", "id_pedido", "fecha", "id_producto", "id_cliente", "id_tienda",
                 "cantidad", "precio_unitario", "canal_venta", "categoria_venta", "nombre_cliente",
                 "ubicacion_tienda", "nombre_tienda", "nombre_producto", "categoria_producto",
                 "subcategoria_producto"], "Ventas")
    df = raw.copy()
    notas = []
    conocidas = set(TABLAS["ventas"]) | {"fila", "ubicacion_cliente", "ubicacion_tienda"}
    nuevas = [c for c in df.columns if c not in conocidas]
    if nuevas:
        notas.append(f"Columnas nuevas no usadas: {nuevas}")
    if "codigo_promocion" not in df:
        df["codigo_promocion"] = None
    con_promo = sorted(df.loc[df["codigo_promocion"].notna(), "fuente"].unique())
    notas.append(f"Codigo_Promocion (columna que no está en todos los archivos) trae datos en: {con_promo}")

    notas.append(f"Canal_Venta completado desde la tienda: {completar_canal(df)} filas")

    t = pd.DataFrame(index=df.index)
    t["id_venta"] = entero(df["id_venta"])
    t["id_pedido"] = df["id_pedido"]
    f = fecha(df["fecha"], "%Y-%m-%d")
    t["fecha"], t["mes"] = f.dt.strftime("%Y-%m-%d"), f.dt.strftime("%Y-%m")
    t["id_producto"], t["id_tienda"] = entero(df["id_producto"]), entero(df["id_tienda"])
    t["id_cliente"] = df["id_cliente"]
    t["cantidad"], t["precio_unitario"] = entero(df["cantidad"]), numero(df["precio_unitario"])
    t["canal_venta"], t["categoria_venta"] = df["canal_venta"], df["categoria_venta"]
    t["nombre_cliente"], t["nombre_tienda"] = df["nombre_cliente"], df["nombre_tienda"]
    t["pais"] = limpiar_texto(df["ubicacion_tienda"]).map(config.PAISES)
    t["moneda"] = t["pais"].map(config.MONEDA_POR_PAIS)
    t["nombre_producto"] = df["nombre_producto"]
    t["categoria_producto"] = limpiar_texto(df["categoria_producto"]).map(config.CATEGORIAS)
    t["subcategoria_producto"], t["codigo_promocion"] = df["subcategoria_producto"], df["codigo_promocion"]
    t["venta_usd"] = t["cantidad"] * t["precio_unitario"]
    t["tasa"] = (t["moneda"] + "|" + t["mes"]).map(_tasas(con))
    t["venta_local"] = t["venta_usd"] * t["tasa"]
    t["fuente"], t["fila"] = df["fuente"], df["fila"]

    cambiaron = (t["pais"].notna() & (t["pais"] != df["ubicacion_tienda"])).sum()
    notas.append(f"País escrito distinto al nombre único (normalizado): {int(cambiaron)} filas")
    cambiaron = (t["categoria_producto"].notna() & (t["categoria_producto"] != df["categoria_producto"])).sum()
    notas.append(f"Categoría de producto escrita distinto (normalizada): {int(cambiaron)} filas")

    reglas = [
        ("ID_Venta vacío o no numérico", t["id_venta"].isna()),
        ("Fecha inválida (se espera aaaa-mm-dd)", t["fecha"].isna()),
        ("Cantidad vacía, no entera o menor a 1", t["cantidad"].isna() | (t["cantidad"] < 1)),
        (f"Cantidad fuera de rango (>= {config.CANTIDAD_MAXIMA}, error de carga)",
         t["cantidad"] >= config.CANTIDAD_MAXIMA),
        ("Precio vacío, no numérico o menor o igual a 0",
         t["precio_unitario"].isna() | (t["precio_unitario"] <= 0)),
        ("ID_Producto o ID_Tienda vacío o no numérico", t["id_producto"].isna() | t["id_tienda"].isna()),
        ("País sin equivalencia en la tabla de países", t["pais"].isna()),
        ("Categoría de producto sin equivalencia", t["categoria_producto"].isna()),
        ("Sin tipo de cambio para el mes de la venta", t["tasa"].isna()),
    ]
    datos = [c for c in TABLAS["ventas"] if c != "fuente"]
    ok, motivos = depurar(t, reglas, ["id_venta"], datos)
    ok = _enteros(ok, ["id_venta", "id_producto", "id_tienda", "cantidad"])
    return _cerrar(con, corrida, "ventas", raw, ausentes, ok, motivos, raw["id_venta"], notas)


# ---------------------------------------------------------------- devoluciones
def paso_devoluciones(con, corrida):
    raw, ausentes = leer_fuentes("Devoluciones.csv")
    exigir(raw, ["id_devolucion", "id_venta", "fecha", "id_producto", "id_cliente", "id_tienda",
                 "cantidad_devuelta", "motivo", "precio_unitario", "nombre_cliente",
                 "ubicacion_tienda", "nombre_tienda", "nombre_producto", "categoria_producto"],
           "Devoluciones")
    df, notas = raw.copy(), []
    t = pd.DataFrame(index=df.index)
    t["id_devolucion"], t["id_venta"] = entero(df["id_devolucion"]), entero(df["id_venta"])
    f = fecha(df["fecha"], "%d/%m/%Y")
    t["fecha"], t["mes"] = f.dt.strftime("%Y-%m-%d"), f.dt.strftime("%Y-%m")
    t["id_producto"], t["id_tienda"] = entero(df["id_producto"]), entero(df["id_tienda"])
    t["id_cliente"] = df["id_cliente"]
    t["cantidad_devuelta"], t["motivo"] = entero(df["cantidad_devuelta"]), df["motivo"]
    t["precio_unitario"] = numero(df["precio_unitario"])
    t["nombre_cliente"], t["nombre_tienda"] = df["nombre_cliente"], df["nombre_tienda"]
    t["pais"] = limpiar_texto(df["ubicacion_tienda"]).map(config.PAISES)
    t["moneda"] = t["pais"].map(config.MONEDA_POR_PAIS)
    t["nombre_producto"] = df["nombre_producto"]
    t["categoria_producto"] = limpiar_texto(df["categoria_producto"]).map(config.CATEGORIAS)
    # La devolución se convierte con el tipo de cambio del mes en que se devolvió
    t["devolucion_usd"] = t["cantidad_devuelta"] * t["precio_unitario"]
    t["tasa"] = (t["moneda"] + "|" + t["mes"]).map(_tasas(con))
    t["devolucion_local"] = t["devolucion_usd"] * t["tasa"]
    t["fuente"], t["fila"] = df["fuente"], df["fila"]

    reglas = [
        ("ID_Devolución vacío o no numérico", t["id_devolucion"].isna()),
        ("ID_Venta vacío o no numérico", t["id_venta"].isna()),
        ("Fecha inválida (se espera dd/mm/aaaa)", t["fecha"].isna()),
        ("Cantidad devuelta vacía, no entera o menor a 1",
         t["cantidad_devuelta"].isna() | (t["cantidad_devuelta"] < 1)),
        ("Precio vacío, no numérico o menor o igual a 0",
         t["precio_unitario"].isna() | (t["precio_unitario"] <= 0)),
        ("ID_Producto o ID_Tienda vacío o no numérico", t["id_producto"].isna() | t["id_tienda"].isna()),
        ("País sin equivalencia en la tabla de países", t["pais"].isna()),
        ("Sin tipo de cambio para el mes de la devolución", t["tasa"].isna()),
    ]
    datos = [c for c in TABLAS["devoluciones"] if c != "fuente"]
    ok, motivos = depurar(t, reglas, ["id_devolucion"], datos)

    # Controles contra las ventas ya cargadas
    ventas = pd.read_sql("SELECT id_venta, fecha AS fecha_venta, cantidad AS vendido FROM ventas", con)
    m = ok.merge(ventas, on="id_venta", how="left")
    m.index = ok.index
    devuelto_total = ok.groupby("id_venta")["cantidad_devuelta"].transform("sum")
    extra = aplicar_reglas([
        ("Devolución sin venta: el ID_Venta no existe en las ventas cargadas", m["vendido"].isna()),
        ("Devolución con fecha anterior a la fecha de la venta", m["fecha"] < m["fecha_venta"]),
        ("Lo devuelto de la venta supera lo vendido", devuelto_total > m["vendido"]),
    ], ok.index)
    marcadas = extra.dropna()
    motivos.loc[marcadas.index] = marcadas
    ok = _enteros(ok[extra.isna()], ["id_devolucion", "id_venta", "id_producto", "id_tienda",
                                     "cantidad_devuelta"])
    return _cerrar(con, corrida, "devoluciones", raw, ausentes, ok, motivos, raw["id_devolucion"], notas)


# ---------------------------------------------------------------- precios, costos, objetivos
def paso_precios(con, corrida):
    raw, ausentes = leer_fuentes("Precios.csv")
    exigir(raw, ["id_producto", "vigencia_desde", "precio_lista"], "Precios")
    t = pd.DataFrame(index=raw.index)
    t["id_producto"] = entero(raw["id_producto"])
    t["vigencia_desde"] = fecha(raw["vigencia_desde"], "%Y-%m-%d").dt.strftime("%Y-%m-%d")
    t["precio_lista"] = numero(raw["precio_lista"])
    t["fuente"], t["fila"] = raw["fuente"], raw["fila"]
    reglas = [
        ("ID_Producto vacío o no numérico", t["id_producto"].isna()),
        ("Vigencia_Desde inválida (se espera aaaa-mm-dd)", t["vigencia_desde"].isna()),
        ("Precio de lista vacío, no numérico o menor o igual a 0",
         t["precio_lista"].isna() | (t["precio_lista"] <= 0)),
    ]
    ok, motivos = depurar(t, reglas, ["id_producto", "vigencia_desde"],
                          ["id_producto", "vigencia_desde", "precio_lista"])
    ok = _enteros(ok, ["id_producto"])
    clave = raw["id_producto"] + "|" + raw["vigencia_desde"]
    return _cerrar(con, corrida, "precios", raw, ausentes, ok, motivos, clave, [])


def paso_costos(con, corrida):
    raw, ausentes = leer_fuentes("Costos.csv")
    exigir(raw, ["periodo", "id_producto", "costo_unitario"], "Costos")
    t = pd.DataFrame(index=raw.index)
    t["periodo"] = _periodo(raw["periodo"]).dt.strftime("%Y-%m")
    t["id_producto"] = entero(raw["id_producto"])
    t["costo_unitario"] = numero(raw["costo_unitario"])   # viene con coma decimal
    t["fuente"], t["fila"] = raw["fuente"], raw["fila"]
    reglas = [
        ("Periodo inválido (se espera aaaa-mm)", t["periodo"].isna()),
        ("ID_Producto vacío o no numérico", t["id_producto"].isna()),
        ("Costo vacío, no numérico o menor o igual a 0",
         t["costo_unitario"].isna() | (t["costo_unitario"] <= 0)),
    ]
    ok, motivos = depurar(t, reglas, ["periodo", "id_producto"],
                          ["periodo", "id_producto", "costo_unitario"])
    ok = _enteros(ok, ["id_producto"])
    clave = raw["periodo"] + "|" + raw["id_producto"]
    return _cerrar(con, corrida, "costos", raw, ausentes, ok, motivos, clave, [])


def paso_objetivos(con, corrida):
    """Objetivos solo viene en el histórico: si falta en otra carpeta no es un error."""
    raw, ausentes = leer_fuentes("Objetivos.csv")
    exigir(raw, ["periodo", "id_tienda", "objetivo_ventas"], "Objetivos")
    t = pd.DataFrame(index=raw.index)
    t["periodo"] = _periodo(raw["periodo"]).dt.strftime("%Y-%m")
    t["id_tienda"] = entero(raw["id_tienda"])
    t["objetivo_ventas"] = numero(raw["objetivo_ventas"])
    t["fuente"], t["fila"] = raw["fuente"], raw["fila"]
    reglas = [
        ("Periodo inválido (se espera aaaa-mm)", t["periodo"].isna()),
        ("ID_Tienda vacío o no numérico", t["id_tienda"].isna()),
        ("Objetivo vacío, no numérico o negativo",
         t["objetivo_ventas"].isna() | (t["objetivo_ventas"] < 0)),
    ]
    ok, motivos = depurar(t, reglas, ["periodo", "id_tienda"],
                          ["periodo", "id_tienda", "objetivo_ventas"])
    ok = _enteros(ok, ["id_tienda"])
    clave = raw["periodo"] + "|" + raw["id_tienda"]
    return _cerrar(con, corrida, "objetivos", raw, ausentes, ok, motivos, clave, [])
