"""Herramientas para los tests: arman un mini proyecto en una carpeta temporal
(CSV chicos + tipos de cambio inventados) y corren el pipeline de verdad sobre él."""
import csv
import json
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import config  # noqa: E402
from src.pipeline import ejecutar  # noqa: E402


def venta(id_venta, fecha="2025-01-10", producto=1, tienda=1, cantidad=1, precio=10.0,
          canal="Offline", pais="México", categoria="Ropa", **extra):
    fila = {"ID_Venta": id_venta, "ID_Pedido": 1, "Fecha": fecha, "ID_Producto": producto,
            "ID_Cliente": 7, "ID_Tienda": tienda, "Cantidad": cantidad, "Precio_Unitario": precio,
            "Canal_Venta": canal, "Categoría_Venta": "Retail", "Nombre_Cliente": "Ana",
            "Ubicación_Cliente": pais, "Nombre_Tienda": f"Tienda {tienda}",
            "Ubicación_Tienda": pais, "Nombre_Producto": f"Producto {producto}",
            "Categoría_Producto": categoria, "Subcategoría_Producto": "Sub"}
    fila.update(extra)
    return fila


def devolucion(id_dev, id_venta, fecha="15/02/2025", cantidad=1, precio=10.0, producto=1,
               tienda=1, pais="México"):
    return {"ID_Devolución": id_dev, "ID_Venta": id_venta, "Fecha": fecha,
            "ID_Producto": producto, "ID_Cliente": 7, "ID_Tienda": tienda,
            "Cantidad_Devuelta": cantidad, "Motivo": "Defectuoso", "Precio_Unitario": precio,
            "Nombre_Cliente": "Ana", "Ubicación_Cliente": pais, "Nombre_Tienda": f"Tienda {tienda}",
            "Ubicación_Tienda": pais, "Nombre_Producto": f"Producto {producto}",
            "Categoría_Producto": "Ropa"}


class Proyecto:
    def __init__(self, raiz):
        self.raiz = raiz

    def _csv(self, carpeta, nombre, filas):
        destino = self.raiz / carpeta
        destino.mkdir(exist_ok=True)
        campos = list(dict.fromkeys(k for f in filas for k in f))
        with open(destino / nombre, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=campos, restval="")
            w.writeheader()
            w.writerows(filas)

    def ventas(self, carpeta, filas):
        self._csv(carpeta, "Ventas.csv", filas)

    def devoluciones(self, carpeta, filas):
        self._csv(carpeta, "Devoluciones.csv", filas)

    def precios(self, carpeta, filas):
        self._csv(carpeta, "Precios.csv", [dict(zip(("ID_Producto", "Vigencia_Desde", "Precio_Lista"), f))
                                           for f in filas])

    def costos(self, carpeta, filas):
        """Como en los archivos reales: separador ';' y coma decimal."""
        destino = self.raiz / carpeta
        destino.mkdir(exist_ok=True)
        texto = "Periodo;ID_Producto;Costo_Unitario\n" + "".join(
            f"{p};{i};{str(c).replace('.', ',')}\n" for p, i, c in filas)
        (destino / "Costos.csv").write_text(texto, encoding="utf-8")

    def objetivos(self, carpeta, filas):
        self._csv(carpeta, "Objetivos.csv", [dict(zip(("Periodo", "ID_Tienda", "Objetivo_Ventas"), f))
                                             for f in filas])

    def base(self):
        """Datos mínimos y válidos. Cada test pisa solo lo que quiere probar."""
        self.ventas("historico", [venta(1, "2025-01-10"), venta(2, "2025-02-10", cantidad=2, precio=5.0)])
        self.devoluciones("historico", [devolucion(1, 1, "15/02/2025")])
        self.precios("historico", [(1, "2025-01-01", 10.0)])
        self.costos("historico", [("2025-01", 1, 4.5), ("2025-02", 1, 4.5)])
        self.objetivos("historico", [("2025-01", 1, 1000)])
        self.ventas("incremental", [venta(3, "2026-01-05")])
        self.devoluciones("incremental", [devolucion(2, 3, "20/01/2026")])
        self.precios("incremental", [(1, "2026-01-12", 12.0)])
        self.costos("incremental", [("2026-01", 1, 5.0)])

    def correr(self):
        return ejecutar()

    def sql(self, consulta):
        con = sqlite3.connect(config.DB)
        try:
            return con.execute(consulta).fetchall()
        finally:
            con.close()

    def foto(self):
        """Contenido de todas las tablas, para comparar antes y después."""
        tablas = {"ventas": "id_venta", "devoluciones": "id_devolucion",
                  "precios": "id_producto, vigencia_desde", "costos": "periodo, id_producto",
                  "objetivos": "periodo, id_tienda", "tasas_cambio": "moneda, mes",
                  "apartados": "tabla, fuente, fila"}
        return {t: self.sql(f"SELECT * FROM {t} ORDER BY {o}") if t != "apartados"
                else self.sql("SELECT tabla, fuente, fila, clave, motivo, original FROM apartados "
                              "ORDER BY tabla, fuente, fila")
                for t, o in tablas.items()}


@pytest.fixture
def proyecto(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RAIZ", tmp_path)
    monkeypatch.setattr(config, "CARPETAS", ["historico", "incremental"])
    monkeypatch.setattr(config, "DB", tmp_path / "salida" / "test.db")
    monkeypatch.setattr(config, "RESULTADOS", tmp_path / "salida" / "resultados.txt")
    monkeypatch.setattr(config, "LOGS", tmp_path / "logs")
    monkeypatch.setattr(config, "CACHE_TASAS", tmp_path / "referencia" / "tasas.json")
    monkeypatch.setattr(config, "REFRESCAR_TASAS", False)
    (tmp_path / "referencia").mkdir()
    # Tasas inventadas: México vale 20 en enero 2025, 10 en febrero 2025 y 5 en enero 2026
    tasas = {"2025-01": 20.0, "2025-02": 10.0, "2026-01": 5.0}
    (tmp_path / "referencia" / "tasas.json").write_text(json.dumps(
        {m: {"fecha_tasa": f"{m}-28", "MXN": t, "BRL": 5.0, "EUR": 0.9} for m, t in tasas.items()}))
    return Proyecto(tmp_path)
