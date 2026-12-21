import pandas as pd

from src.config import PAISES  # noqa: F401  (se sigue pudiendo importar desde acá)


def limpiar_texto(serie):
    """Saca espacios de más, pasa a minúscula y quita tildes: ' México' -> 'mexico'."""
    s = serie.str.strip().str.replace(r"\s+", " ", regex=True).str.lower()
    return s.str.normalize("NFKD").str.encode("ascii", "ignore").str.decode("ascii")
