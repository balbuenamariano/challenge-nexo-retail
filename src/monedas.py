"""Tipo de cambio USD -> moneda local: el ÚLTIMO dato disponible de cada mes (API Frankfurter).
Los meses ya descargados se guardan en referencia/tasas_cambio.json y no se vuelven a pedir
(un mes cerrado no cambia). Si la API no responde se usa esa copia."""
import json
import urllib.request

import pandas as pd

from src import config
from src.alertas import alertar
from src.lectura import leer_fuentes

MONEDAS = sorted(set(config.MONEDA_POR_PAIS.values()))


def meses_en_datos():
    """Meses (aaaa-mm) en los que hay ventas o devoluciones, para pedir solo esos."""
    v, _ = leer_fuentes("Ventas.csv")
    d, _ = leer_fuentes("Devoluciones.csv")
    fv = pd.to_datetime(v["fecha"], format="%Y-%m-%d", errors="coerce")
    fd = pd.to_datetime(d["fecha"], format="%d/%m/%Y", errors="coerce")
    meses = set(fv.dropna().dt.strftime("%Y-%m")) | set(fd.dropna().dt.strftime("%Y-%m"))
    return sorted(meses)


def tasa_del_mes(mes):
    """Pide a la API todos los días del mes y se queda con el último día que tenga dato."""
    if config.api_simulada_caida():
        raise ConnectionError("API caída (simulada)")
    desde = f"{mes}-01"
    hasta = pd.Period(mes).end_time.strftime("%Y-%m-%d")
    url = config.API_URL.format(desde=desde, hasta=hasta, monedas=",".join(MONEDAS))
    pedido = urllib.request.Request(url, headers={"User-Agent": "nexo-retail-pipeline/1.0"})
    with urllib.request.urlopen(pedido, timeout=config.API_TIMEOUT) as r:
        datos = json.load(r)
    ultimo = max(datos["rates"])
    return {"fecha_tasa": ultimo, **{m: datos["rates"][ultimo][m] for m in MONEDAS}}


def obtener_tasas(meses):
    """Devuelve {mes: {'fecha_tasa', 'MXN', 'BRL', 'EUR', 'origen'}}."""
    copia = {}
    if config.CACHE_TASAS.exists():
        copia = json.loads(config.CACHE_TASAS.read_text(encoding="utf-8"))
    resultado, desde_copia, sin_dato = {}, [], []
    api_viva = True
    for mes in meses:
        if mes in copia and not config.REFRESCAR_TASAS:
            resultado[mes] = {**copia[mes], "origen": "copia local"}
            continue
        if api_viva:
            try:
                resultado[mes] = {**tasa_del_mes(mes), "origen": "api"}
                continue
            except Exception as error:
                api_viva = False  # si falló una vez, no insistimos con el resto
                alertar("AVISO", f"API de tipos de cambio no responde ({error}). "
                                 "Se usa la copia local guardada.")
        if mes in copia:
            resultado[mes] = {**copia[mes], "origen": "copia local"}
            desde_copia.append(mes)
        else:
            sin_dato.append(mes)
    if sin_dato:
        raise RuntimeError(f"Sin tipo de cambio (ni API ni copia local) para: {sin_dato}")
    nuevas = {m: {k: v for k, v in d.items() if k != "origen"}
              for m, d in resultado.items() if d["origen"] == "api"}
    if nuevas:
        config.CACHE_TASAS.parent.mkdir(parents=True, exist_ok=True)
        copia.update(nuevas)
        config.CACHE_TASAS.write_text(json.dumps(copia, indent=1, sort_keys=True), encoding="utf-8")
    return resultado
