import pandas as pd

# Todas las formas de escribir cada país (ya sin tildes, en minúscula) -> nombre único
PAISES = {
    "mexico": "México",
    "brasil": "Brasil", "brazil": "Brasil",
    "italia": "Italia", "italy": "Italia",
}


def limpiar_texto(serie):
    """Saca espacios de más, pasa a minúscula y quita tildes: ' México' -> 'mexico'."""
    s = serie.str.strip().str.replace(r"\s+", " ", regex=True).str.lower()
    return s.str.normalize("NFKD").str.encode("ascii", "ignore").str.decode("ascii")