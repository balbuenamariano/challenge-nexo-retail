import pandas as pd

from src.lectura import leer_csv


def _numero(serie):
    return pd.to_numeric(serie, errors="coerce")


def _fecha(serie, formato):
    return pd.to_datetime(serie, format=formato, errors="coerce")


def _contar(df, columna):
    print(f"  {columna}:")
    print(df[columna].value_counts(dropna=False).head(40).to_string())


def _comparar(h, e, clave, nombre):
    """Cuenta claves presentes en los dos archivos y en qué columnas difieren."""
    cols = [c for c in e.columns if c in h.columns]
    m = h.drop_duplicates(subset=cols)[cols].merge(
        e[cols], on=clave, suffixes=("_h", "_e"))
    print(f"\n===== SOLAPAMIENTO {nombre}: enero vs historico =====")
    print(f"  {clave} en los dos archivos:", len(m))
    for c in cols:
        if c == clave:
            continue
        difs = (m[c + "_h"].fillna("") != m[c + "_e"].fillna("")).sum()
        if difs:
            print(f"  columna {c}: {difs} filas difieren")
    if len(m) and "Fecha_h" in m:
        print("  Fechas de las filas repetidas (texto) min/max:",
              m["Fecha_h"].min(), m["Fecha_h"].max())


def perfilar():
    v_h = leer_csv("historico/Ventas.csv")
    v_e = leer_csv("incremental_2026-01/Ventas.csv")
    d_h = leer_csv("historico/Devoluciones.csv")
    d_e = leer_csv("incremental_2026-01/Devoluciones.csv")

    for nombre, v in (("VENTAS historico", v_h), ("VENTAS enero", v_e)):
        print(f"\n===== {nombre} =====")
        for col in ["Ubicación_Tienda", "Ubicación_Cliente", "Canal_Venta",
                    "Categoría_Venta", "Categoría_Producto"]:
            _contar(v, col)
        cant, precio = _numero(v["Cantidad"]), _numero(v["Precio_Unitario"])
        print("  Cantidad no numerica:", cant.isna().sum(), "| <= 0:", (cant <= 0).sum(),
              "| min/max:", cant.min(), cant.max())
        print("  Precio no numerico:", precio.isna().sum(), "| <= 0:", (precio <= 0).sum(),
              "| min/max:", precio.min(), precio.max())
        f = _fecha(v["Fecha"], "%Y-%m-%d")
        print("  Fecha invalida (formato aaaa-mm-dd):", f.isna().sum(),
              "| min/max:", f.min(), f.max())

    for nombre, d in (("DEVOLUCIONES historico", d_h), ("DEVOLUCIONES enero", d_e)):
        print(f"\n===== {nombre} =====")
        for col in ["Motivo", "Ubicación_Tienda"]:
            _contar(d, col)
        cant, precio = _numero(d["Cantidad_Devuelta"]), _numero(d["Precio_Unitario"])
        print("  Cantidad no numerica:", cant.isna().sum(), "| <= 0:", (cant <= 0).sum(),
              "| min/max:", cant.min(), cant.max())
        print("  Precio no numerico:", precio.isna().sum(), "| <= 0:", (precio <= 0).sum())
        f = _fecha(d["Fecha"], "%d/%m/%Y")
        print("  Fecha invalida (formato dd/mm/aaaa):", f.isna().sum(),
              "| min/max:", f.min(), f.max())

    todas = set(v_h["ID_Venta"]) | set(v_e["ID_Venta"])
    print("\n===== DEVOLUCIONES SIN VENTA =====")
    print("  historico:", (~d_h["ID_Venta"].isin(todas)).sum(),
          "| enero:", (~d_e["ID_Venta"].isin(todas)).sum())

    _comparar(v_h, v_e, "ID_Venta", "VENTAS")
    _comparar(d_h, d_e, "ID_Devolución", "DEVOLUCIONES")