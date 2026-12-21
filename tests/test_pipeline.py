"""Tests del pipeline. Cada uno arma datos mínimos, corre el pipeline completo y mira la base."""
from src import config
from tests.conftest import devolucion, venta


def motivos(proyecto, tabla):
    return [m for (m,) in proyecto.sql(f"SELECT motivo FROM apartados WHERE tabla = '{tabla}'")]


# ---------- cargar dos veces no cambia nada
def test_correr_dos_veces_da_el_mismo_resultado(proyecto):
    proyecto.base()
    assert proyecto.correr() == 0
    antes = proyecto.foto()
    assert proyecto.correr() == 0
    assert proyecto.foto() == antes


# ---------- reglas de calidad
def test_enero_corrige_al_historico(proyecto):
    proyecto.base()
    proyecto.ventas("historico", [venta(10, precio=100.0)])
    proyecto.ventas("incremental", [venta(10, precio=80.0)])
    proyecto.correr()
    assert proyecto.sql("SELECT precio_unitario, fuente FROM ventas WHERE id_venta = 10") == [(80.0, "incremental")]
    assert any("Reemplazada" in m for m in motivos(proyecto, "ventas"))


def test_cantidad_con_ceros_de_mas_se_aparta(proyecto):
    proyecto.base()
    proyecto.ventas("historico", [venta(10, cantidad=8000)])
    proyecto.correr()
    assert proyecto.sql("SELECT COUNT(*) FROM ventas WHERE id_venta = 10") == [(0,)]
    assert any("fuera de rango" in m for m in motivos(proyecto, "ventas"))


def test_duplicado_exacto_queda_una_sola_vez(proyecto):
    proyecto.base()
    proyecto.ventas("historico", [venta(10), venta(10)])
    proyecto.correr()
    assert proyecto.sql("SELECT COUNT(*) FROM ventas WHERE id_venta = 10") == [(1,)]
    assert any("Duplicado exacto" in m for m in motivos(proyecto, "ventas"))


def test_pais_y_categoria_se_normalizan(proyecto):
    proyecto.base()
    proyecto.ventas("historico", [venta(10, pais=" MEXICO", categoria="electronica")])
    proyecto.correr()
    assert proyecto.sql("SELECT pais, moneda, categoria_producto FROM ventas WHERE id_venta = 10") == [
        ("México", "MXN", "Electrónica")]


def test_canal_vacio_se_completa_con_el_de_la_tienda(proyecto):
    proyecto.base()
    proyecto.ventas("historico", [venta(10, tienda=19, canal="Online"), venta(11, tienda=19, canal="")])
    proyecto.correr()
    assert proyecto.sql("SELECT canal_venta FROM ventas WHERE id_venta = 11") == [("Online",)]


def test_fecha_y_precio_invalidos_se_apartan_con_motivo(proyecto):
    proyecto.base()
    proyecto.ventas("historico", [venta(10, fecha="31/01/2025"), venta(11, precio="abc")])
    proyecto.correr()
    assert proyecto.sql("SELECT COUNT(*) FROM ventas WHERE id_venta IN (10, 11)") == [(0,)]
    assert len(motivos(proyecto, "ventas")) == 2


def test_columna_nueva_en_enero_no_rompe_y_se_carga(proyecto):
    proyecto.base()
    proyecto.ventas("incremental", [venta(3, "2026-01-05", Codigo_Promocion="PROMO10")])
    assert proyecto.correr() == 0
    assert proyecto.sql("SELECT codigo_promocion FROM ventas WHERE id_venta = 3") == [("PROMO10",)]
    assert proyecto.sql("SELECT codigo_promocion FROM ventas WHERE id_venta = 1") == [(None,)]


# ---------- devoluciones
def test_devolucion_sin_venta_se_aparta(proyecto):
    proyecto.base()
    proyecto.devoluciones("historico", [devolucion(1, 1), devolucion(9, 99999)])
    proyecto.correr()
    assert proyecto.sql("SELECT COUNT(*) FROM devoluciones WHERE id_devolucion = 9") == [(0,)]
    assert any("sin venta" in m for m in motivos(proyecto, "devoluciones"))


def test_devolucion_mayor_a_lo_vendido_se_aparta(proyecto):
    proyecto.base()
    proyecto.devoluciones("historico", [devolucion(1, 2, "15/02/2025", cantidad=5)])  # la venta 2 es de 2 unidades
    proyecto.correr()
    assert proyecto.sql("SELECT COUNT(*) FROM devoluciones WHERE id_devolucion = 1") == [(0,)]
    assert any("supera lo vendido" in m for m in motivos(proyecto, "devoluciones"))


# ---------- conversión de moneda
def test_cada_importe_usa_la_tasa_del_mes_en_que_ocurrio(proyecto):
    proyecto.base()
    proyecto.correr()
    # venta del 2025-01-10: 1 x 10 USD x 20 = 200 MXN
    assert proyecto.sql("SELECT venta_usd, tasa, venta_local FROM ventas WHERE id_venta = 1") == [(10.0, 20.0, 200.0)]
    # devolución de la venta 1, hecha en 2025-02: 1 x 10 USD x 10 = 100 MXN (tasa del mes de la devolución)
    assert proyecto.sql("SELECT mes, tasa, devolucion_local FROM devoluciones WHERE id_devolucion = 1") == [
        ("2025-02", 10.0, 100.0)]


def test_si_la_api_cae_se_usa_la_copia_y_se_avisa(proyecto, monkeypatch):
    proyecto.base()
    monkeypatch.setattr(config, "REFRESCAR_TASAS", True)
    monkeypatch.setattr(config, "api_simulada_caida", lambda: True)
    assert proyecto.correr() == 0
    assert proyecto.sql("SELECT DISTINCT origen FROM tasas_cambio") == [("copia local",)]
    assert "AVISO" in (config.LOGS / "alertas.log").read_text(encoding="utf-8")


# ---------- costos
def test_venta_sin_costo_queda_sin_costo_y_se_cuenta(proyecto):
    proyecto.base()
    proyecto.ventas("incremental", [venta(3, "2026-01-05", producto=1), venta(4, "2026-01-06", producto=99)])
    proyecto.correr()
    assert proyecto.sql("SELECT SUM(costo_unitario IS NULL) FROM v_ventas_bi WHERE mes = '2026-01'") == [(1,)]


# ---------- operación
def test_las_filas_leidas_son_cargadas_mas_apartadas(proyecto):
    proyecto.base()
    proyecto.ventas("historico", [venta(10, cantidad=8000), venta(11), venta(11), venta(12, precio="x")])
    proyecto.correr()
    filas = proyecto.sql("SELECT filas_leidas, filas_cargadas, filas_apartadas FROM log_ejecucion "
                         "WHERE estado = 'OK' AND filas_leidas > 0")
    assert filas and all(l == c + a for l, c, a in filas)


def test_un_archivo_opcional_ausente_no_es_error(proyecto):
    proyecto.base()   # Objetivos solo existe en el histórico
    assert proyecto.correr() == 0
    assert proyecto.sql("SELECT estado FROM log_ejecucion WHERE paso = 'objetivos' AND fuente = 'incremental'") == [
        ("AUSENTE",)]


def test_si_falta_un_archivo_obligatorio_frena_lo_que_depende_y_sigue_lo_demas(proyecto):
    proyecto.base()
    (proyecto.raiz / "historico" / "Ventas.csv").unlink()
    (proyecto.raiz / "incremental" / "Ventas.csv").unlink()
    assert proyecto.correr() == 1
    estados = dict(proyecto.sql("SELECT paso, estado FROM log_ejecucion"))
    assert estados["tasas_cambio"] == "ERROR"
    assert estados["ventas"] == "OMITIDO"
    assert estados["devoluciones"] == "OMITIDO"
    assert estados["precios"] == "OK"
    assert "ERROR" in (config.LOGS / "alertas.log").read_text(encoding="utf-8")
