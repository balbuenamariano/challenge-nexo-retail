"""TODA la configuración del pipeline está en este archivo.
Si cambia una regla de negocio, casi siempre se toca solo acá."""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# --- Dónde están los datos. El orden importa: la carpeta de abajo pisa a la de arriba.
CARPETAS = ["historico", "incremental_2026-01"]

# --- Dónde se escribe
DB = RAIZ / "salida" / "nexo_retail.db"
RESULTADOS = RAIZ / "salida" / "resultados_consultas.txt"
LOGS = RAIZ / "logs"
CACHE_TASAS = RAIZ / "referencia" / "tasas_cambio.json"

# --- Qué pasa si un paso falla: False = sigue con los pasos que no dependen de él
DETENER_ANTE_ERROR = False

# --- Reglas de calidad
CANTIDAD_MAXIMA = 1000      # una venta con 1000 o más unidades se aparta (error de carga)
MAX_RECHAZO_PCT = 5         # si se aparta más de este % de un archivo, salta una alerta

# --- Países: todas las formas de escribirlos (sin tildes, en minúscula) -> nombre único
PAISES = {
    "mexico": "México",
    "brasil": "Brasil", "brazil": "Brasil",
    "italia": "Italia", "italy": "Italia",
}
MONEDA_POR_PAIS = {"México": "MXN", "Brasil": "BRL", "Italia": "EUR"}

# --- Categorías de producto (sin tildes, en minúscula) -> nombre único
CATEGORIAS = {
    "ropa": "Ropa", "alimentos": "Alimentos",
    "electronica": "Electrónica", "muebles": "Muebles",
}

# --- Tipos de cambio (API pública Frankfurter, base USD)
API_URL = "https://api.frankfurter.dev/v1/{desde}..{hasta}?base=USD&symbols={monedas}"
API_TIMEOUT = 20
# False: los meses ya guardados en referencia/tasas_cambio.json no se vuelven a pedir
# (un mes cerrado no cambia). True: se vuelve a pedir todo a la API.
REFRESCAR_TASAS = False


def api_simulada_caida():
    """Para probar la alerta: en la terminal, SIMULAR_API_CAIDA=1"""
    return os.environ.get("SIMULAR_API_CAIDA") == "1"
