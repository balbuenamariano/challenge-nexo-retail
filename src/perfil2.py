import pandas as pd

from src.lectura import leer_csv
from src.normalizar import limpiar_texto, PAISES


def _num(serie):
    return pd.to_numeric(serie.str.replace(",", ".", regex=False), errors="coerce")


def perfilar2():
    v_h = leer_csv("historico/Ventas.csv")
    v_e = leer_csv("incremental_2026-01/Ventas.csv")
    d_h = leer_csv("historico/Devoluciones.csv")
    d_e = leer_csv("incremental_2026-01/Devoluciones.csv")
    p_h = leer_csv("historico/Precios.csv")
    p_e = leer_csv("incremental_2026-01/Precios.csv")
    c_h = leer_csv("historico/Costos.csv")
    c_e = leer_csv("incremental_2026-01/Costos.csv")

    # 1. Cantidades enormes
    v = pd.concat([v_h, v_e]).drop_duplicates(subset="ID_Venta", keep="last").copy()
    v["cant"] = _num(v["Cantidad"])
    print("\n===== CANTIDADES GRANDES EN VENTAS =====")
    print("  Percentiles 50/99/99.9:", v["cant"].quantile([.5, .99, .999]).tolist())
    print("  Filas con cantidad >= 100:", (v["cant"] >= 100).sum())
    print(v.nlargest(8, "cant")[["ID_Venta", "Fecha", "ID_Producto", "Cantidad",
                                 "Precio_Unitario", "Categoría_Venta"]].to_string(index=False))

    # 2. País: equivalencias y consistencia por tienda
    print("\n===== PAIS =====")
    for nombre, df in (("historico", v_h), ("enero", v_e)):
        pt = limpiar_texto(df["Ubicación_Tienda"]).map(PAISES)
        pc = limpiar_texto(df["Ubicación_Cliente"]).map(PAISES)
        por_tienda = pt.groupby(df["ID_Tienda"]).nunique()
        nombres = df.groupby("ID_Tienda")["Nombre_Tienda"].nunique()
        print(f"  {nombre}: sin equivalencia tienda={pt.isna().sum()} cliente={pc.isna().sum()}"
              f" | tienda != cliente: {(pt != pc).sum()}"
              f" | tiendas con mas de un pais: {(por_tienda > 1).sum()}"
              f" | tiendas con mas de un nombre: {(nombres > 1).sum()}")

    # 3. Diferencias reales en las ventas repetidas
    m = v_h.drop_duplicates().merge(v_e, on="ID_Venta", suffixes=("_h", "_e"))
    print("\n===== VENTAS REPETIDAS: DIFERENCIAS COMO NUMERO / CATEGORIA =====")
    for col in ["Cantidad", "Precio_Unitario"]:
        a, b = _num(m[col + "_h"]), _num(m[col + "_e"])
        dif = a != b
        print(f"  {col}: difieren como numero en {dif.sum()} de {len(m)}")
        print(m.loc[dif, ["ID_Venta", "Fecha_h", col + "_h", col + "_e"]].head(8).to_string(index=False))
    ca, cb = limpiar_texto(m["Categoría_Producto_h"]), limpiar_texto(m["Categoría_Producto_e"])
    print("  Categoria_Producto difiere ya normalizada:", (ca != cb).sum())

    # 4. Devoluciones contra lo vendido
    d = pd.concat([d_h, d_e]).drop_duplicates(subset="ID_Devolución", keep="last").copy()
    x = d.merge(v[["ID_Venta", "Fecha", "cant", "ID_Producto"]], on="ID_Venta",
                suffixes=("", "_venta"))
    x["dev"] = _num(x["Cantidad_Devuelta"])
    x["f_dev"] = pd.to_datetime(x["Fecha"], format="%d/%m/%Y", errors="coerce")
    x["f_venta"] = pd.to_datetime(x["Fecha_venta"], format="%Y-%m-%d", errors="coerce")
    tot = x.groupby("ID_Venta").agg(dev=("dev", "sum"), vend=("cant", "first"))
    print("\n===== DEVOLUCIONES vs VENTA =====")
    print("  Devoluciones con venta:", len(x))
    print("  Una devolucion > cantidad vendida:", (x["dev"] > x["cant"]).sum())
    print("  Suma devuelta de una venta > vendida:", (tot["dev"] > tot["vend"]).sum())
    print("  Devolucion con fecha anterior a la venta:", (x["f_dev"] < x["f_venta"]).sum())
    print("  Producto de la devolucion distinto al de la venta:",
          (x["ID_Producto"] != x["ID_Producto_venta"]).sum())

    # 5. Precios
    print("\n===== PRECIOS =====")
    p = pd.concat([p_h, p_e])
    print("  Vigencia invalida:", pd.to_datetime(p["Vigencia_Desde"], format="%Y-%m-%d", errors="coerce").isna().sum())
    pl = _num(p["Precio_Lista"])
    print("  Precio_Lista no numerico:", pl.isna().sum(), "| <= 0:", (pl <= 0).sum())
    print("  Claves (producto, vigencia) repetidas entre archivos con distinto precio:",
          p.drop_duplicates().duplicated(subset=["ID_Producto", "Vigencia_Desde"], keep=False).sum())

    # 6. Costos
    print("\n===== COSTOS =====")
    print("  Ejemplos historico:", c_h["Costo_Unitario"].head(3).tolist(),
          "| enero:", c_e["Costo_Unitario"].head(3).tolist())
    for nombre, c in (("historico", c_h), ("enero", c_e)):
        costo = _num(c["Costo_Unitario"])
        per = pd.to_datetime(c["Periodo"], format="%Y-%m", errors="coerce")
        print(f"  {nombre}: costo no numerico={costo.isna().sum()} | <=0={(costo <= 0).sum()}"
              f" | periodo invalido={per.isna().sum()} | rango {c['Periodo'].min()}..{c['Periodo'].max()}")
    ene = v_e[v_e["Fecha"].str.startswith("2026-01")]
    con_costo = set(c_e.loc[c_e["Periodo"] == "2026-01", "ID_Producto"])
    sin = ~ene["ID_Producto"].isin(con_costo)
    print("  Ventas de enero 2026:", len(ene), "| sin costo en 2026-01:", sin.sum(),
          "| productos sin costo:", sorted(ene.loc[sin, "ID_Producto"].unique().tolist()))