"""Ejecución maestra: ordena los pasos, registra cada uno y decide si sigue o frena."""
import logging
import sqlite3

from src import config, modelo
from src.alertas import ahora, alertar
from src.consultas import paso_consultas
from src.pasos import (paso_costos, paso_devoluciones, paso_objetivos, paso_precios, paso_tasas,
                       paso_ventas)

# (nombre, función, pasos de los que depende)
PASOS = [
    ("tasas_cambio", paso_tasas, []),
    ("ventas", paso_ventas, ["tasas_cambio"]),
    ("devoluciones", paso_devoluciones, ["tasas_cambio", "ventas"]),
    ("precios", paso_precios, []),
    ("costos", paso_costos, []),
    ("objetivos", paso_objetivos, []),
    ("consultas", paso_consultas, ["ventas", "precios", "costos"]),
]


def _registrar(con, corrida, paso, fuente, inicio, estado, leidas=0, cargadas=0, apartadas=0, mensaje=""):
    with con:
        con.execute("INSERT INTO log_ejecucion VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (corrida, paso, fuente, inicio, ahora(), estado, leidas, cargadas, apartadas, mensaje))


def ejecutar():
    config.LOGS.mkdir(parents=True, exist_ok=True)
    config.DB.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(config.LOGS / "pipeline.log", encoding="utf-8"),
                                  logging.StreamHandler()], force=True)
    log = logging.getLogger("pipeline")
    con = sqlite3.connect(config.DB)
    modelo.crear(con)
    corrida = ahora().replace("-", "").replace(":", "").replace(" ", "-")
    inicio_corrida = ahora()
    log.info("=== INICIO de la corrida %s ===", corrida)

    estados = {}
    for nombre, funcion, depende in PASOS:
        inicio = ahora()
        hubo_error = any(e == "ERROR" for e in estados.values())
        faltan = [d for d in depende if estados.get(d) != "OK"]
        if (config.DETENER_ANTE_ERROR and hubo_error) or faltan:
            motivo = "corrida detenida por un error anterior" if not faltan else f"depende de {faltan}, que no terminó OK"
            estados[nombre] = "OMITIDO"
            _registrar(con, corrida, nombre, "", inicio, "OMITIDO", mensaje=motivo)
            log.warning("Paso %s OMITIDO: %s", nombre, motivo)
            continue
        log.info("Paso %s ...", nombre)
        try:
            filas, notas = funcion(con, corrida)
            for f in filas:
                _registrar(con, corrida, nombre, f["fuente"], inicio, f["estado"], f["leidas"],
                           f["cargadas"], f["apartadas"], notas)
            if not filas:
                _registrar(con, corrida, nombre, "", inicio, "OK", mensaje=notas)
            estados[nombre] = "OK"
            for linea in notas.splitlines():
                log.info("   %s", linea)
        except Exception as error:
            con.rollback()
            estados[nombre] = "ERROR"
            _registrar(con, corrida, nombre, "", inicio, "ERROR", mensaje=f"{type(error).__name__}: {error}")
            log.error("Paso %s FALLÓ: %s", nombre, error)
            alertar("ERROR", f"Paso '{nombre}' falló en la corrida {corrida}: {error}")

    _resumen(con, corrida, inicio_corrida, estados, log)
    con.close()
    return 0 if all(e == "OK" for e in estados.values()) else 1


def _resumen(con, corrida, inicio, estados, log):
    print(f"\n{'=' * 78}\nRESUMEN DE LA CORRIDA {corrida}  (inicio {inicio} / fin {ahora()})\n{'=' * 78}")
    print(f"{'paso':<14}{'fuente':<24}{'estado':<10}{'leidas':>8}{'cargadas':>10}{'apartadas':>10}")
    for r in con.execute("SELECT paso, fuente, estado, filas_leidas, filas_cargadas, filas_apartadas "
                         "FROM log_ejecucion WHERE corrida = ? ORDER BY rowid", (corrida,)):
        print(f"{r[0]:<14}{r[1]:<24}{r[2]:<10}{r[3]:>8}{r[4]:>10}{r[5]:>10}")
    print("\nFilas en la base:", {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                                  for t in ["ventas", "devoluciones", "precios", "costos", "objetivos",
                                            "tasas_cambio", "apartados"]})
    print("\nApartados por motivo:")
    for r in con.execute("SELECT tabla, fuente, motivo, COUNT(*) FROM apartados "
                         "GROUP BY tabla, fuente, motivo ORDER BY tabla, fuente, 4 DESC"):
        print(f"  {r[0]:<13}{r[1]:<22}{r[3]:>6}  {r[2]}")
    final = "OK" if all(e == "OK" for e in estados.values()) else "CON ERRORES"
    log.info("=== FIN de la corrida %s: %s ===", corrida, final)
    print(f"\nEstado final: {final}   {estados}")
