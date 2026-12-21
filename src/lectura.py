import pandas as pd


def leer_csv(ruta):
    """Lee un CSV tal cual viene: todo como texto, detectando el separador."""
    for codificacion in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(ruta, dtype=str, sep=None, engine="python",
                               encoding=codificacion)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"No se pudo leer {ruta}")