def resumen(df, clave):
    """Resumen rápido de una tabla leída como texto. 'clave' es una lista de columnas."""
    print("  Filas:", len(df), "| Columnas:", len(df.columns))
    print(f"  Filas con clave repetida {clave}:", df.duplicated(subset=clave, keep=False).sum())
    print("  Filas totalmente repetidas:", df.duplicated().sum())
    vacios = df.isna().sum()
    vacios = vacios[vacios > 0]
    print("  Columnas con vacíos:", vacios.to_dict() if len(vacios) else "ninguna")