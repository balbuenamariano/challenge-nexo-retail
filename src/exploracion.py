import pandas as pd


def resumen(df, clave):
    """Imprime un resumen rápido de una tabla leída como texto."""
    print("Filas:", len(df))
    print(f"Valores distintos de {clave}:", df[clave].nunique())
    print("Filas con clave repetida:", df[clave].duplicated(keep=False).sum())
    print("Filas totalmente repetidas:", df.duplicated().sum())

    # Se leyó todo como texto, así que convertimos solo para mirar min y max
    ids = pd.to_numeric(df[clave], errors="coerce")
    print("ID mínimo y máximo:", ids.min(), ids.max())
    print("IDs que no son número:", ids.isna().sum())

    print("\nVacíos por columna:")
    print(df.isna().sum())