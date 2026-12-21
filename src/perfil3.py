import pandas as pd

from src.lectura import leer_csv


def _num(serie):
    return pd.to_numeric(serie.str.replace(",", ".", regex=False), errors="coerce")


def perfilar3():
    v_h = leer_csv("historico/Ventas.csv")
    v_e = leer_csv("incremental_2026-01/Ventas.csv")
    d_h = leer_csv("historico/Devoluciones.csv")
    d_e = leer_csv("incremental_2026-01/Devoluciones.csv")

    v = pd.concat([v_h, v_e]).drop_duplicates(subset="ID_Venta", keep="last")
    d = pd.concat([d_h, d_e]).drop_duplicates(subset="ID_Devolución", keep="last")
    x = d.merge(v[["ID_Venta", "Cantidad", "Categoría_Venta"]], on="ID_Venta",
                suffixes=("", "_venta"))
    x["devuelto"], x["vendido"] = _num(x["Cantidad_Devuelta"]), _num(x["Cantidad"])
    malas = x[x["devuelto"] > x["vendido"]].copy()
    hist = v_h.drop_duplicates(subset="ID_Venta").set_index("ID_Venta")["Cantidad"]
    malas["vendido_en_historico"] = malas["ID_Venta"].map(hist)
    malas["venta_en_enero"] = malas["ID_Venta"].isin(v_e["ID_Venta"])
    print("\n===== DEVOLUCIONES QUE SUPERAN LO VENDIDO =====")
    print(malas[["ID_Devolución", "ID_Venta", "Fecha", "devuelto", "vendido",
                 "vendido_en_historico", "venta_en_enero", "Categoría_Venta"]].to_string(index=False))

    print("\n===== CANAL_VENTA POR TIENDA (valores presentes) =====")
    canales = v.groupby("ID_Tienda")["Canal_Venta"].agg(lambda s: sorted(s.dropna().unique()))
    vacios = v["Canal_Venta"].isna().groupby(v["ID_Tienda"]).sum()
    tabla = pd.DataFrame({"canales": canales, "vacios": vacios})
    print(tabla.to_string())