import pandas as pd

from src import config
from src.normalizar import limpiar_texto


def leer_csv(ruta):
    """Lee un CSV tal cual viene: todo como texto, detectando el separador."""
    for codificacion in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(ruta, dtype=str, sep=None, engine="python",
                               encoding=codificacion)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"No se pudo leer {ruta}")


def leer_fuentes(nombre_archivo):
    """Lee el archivo en cada carpeta donde exista (histórico, incremental...).
    Devuelve (tabla, carpetas_donde_no_estaba). Agrega 'fuente' y 'fila' (línea del archivo).
    Los nombres de columna quedan sin tildes y en minúscula: 'Categoría_Venta' -> 'categoria_venta'."""
    partes, ausentes = [], []
    for carpeta in config.CARPETAS:
        ruta = config.RAIZ / carpeta / nombre_archivo
        if not ruta.exists():
            ausentes.append(carpeta)
            continue
        df = leer_csv(ruta)
        df.columns = list(limpiar_texto(pd.Series(df.columns)))
        df = df.apply(lambda col: col.str.strip())
        df = df.mask(df == "")
        df.insert(0, "fuente", carpeta)
        df.insert(1, "fila", range(2, len(df) + 2))
        partes.append(df)
    if not partes:
        raise FileNotFoundError(f"{nombre_archivo} no está en ninguna carpeta: {config.CARPETAS}")
    return pd.concat(partes, ignore_index=True), ausentes
