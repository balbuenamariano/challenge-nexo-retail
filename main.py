from src.lectura import leer_csv
from src.exploracion import resumen

# Archivo -> columnas que forman la clave
ARCHIVOS = {
    "Ventas.csv": ["ID_Venta"],
    "Devoluciones.csv": ["ID_Devolución"],
    "Precios.csv": ["ID_Producto", "Vigencia_Desde"],
    "Costos.csv": ["Periodo", "ID_Producto"],
    "Objetivos.csv": ["Periodo", "ID_Tienda"],
}

for carpeta in ["historico", "incremental_2026-01"]:
    for archivo, clave in ARCHIVOS.items():
        ruta = f"{carpeta}/{archivo}"
        print(f"\n== {ruta}")
        resumen(leer_csv(ruta), clave)