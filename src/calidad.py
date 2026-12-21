"""Reglas de calidad: cada regla es (motivo, condición). Una fila que cumple una condición
NO se carga: se aparta con su motivo (la primera regla que falla es la que se anota)."""
import json

import pandas as pd

MOTIVO_EXACTO = "Duplicado exacto de otra fila (se conserva una sola copia)"
MOTIVO_REEMPLAZADA = "Reemplazada por una versión posterior del mismo registro (corrección)"


def numero(serie):
    """Texto -> número. Acepta coma decimal ('12,5'). Lo que no es número queda vacío."""
    return pd.to_numeric(serie.str.replace(",", ".", regex=False), errors="coerce")


def entero(serie):
    n = pd.to_numeric(serie, errors="coerce")
    return n.where(n % 1 == 0)


def fecha(serie, formato):
    return pd.to_datetime(serie, format=formato, errors="coerce")


def exigir(df, columnas, nombre):
    faltan = [c for c in columnas if c not in df.columns]
    if faltan:
        raise ValueError(f"{nombre}: faltan columnas {faltan}. Columnas recibidas: {list(df.columns)}")


def aplicar_reglas(reglas, indice):
    motivos = pd.Series(None, index=indice, dtype="object")
    for texto, condicion in reglas:
        libre = motivos.isna() & condicion.fillna(False).astype(bool)
        motivos.loc[libre] = texto
    return motivos


def depurar(tipado, reglas, clave, columnas_datos):
    """1) aplica las reglas, 2) saca duplicados exactos, 3) de los que repiten clave se queda
    con el último leído (enero pisa al histórico). Devuelve (filas_buenas, motivos)."""
    motivos = aplicar_reglas(reglas, tipado.index)
    validas = tipado[motivos.isna()]
    exacto = validas.duplicated(subset=columnas_datos, keep="last")
    motivos.loc[validas.index[exacto]] = MOTIVO_EXACTO
    validas = validas[~exacto]
    reemplazada = validas.duplicated(subset=clave, keep="last")
    motivos.loc[validas.index[reemplazada]] = MOTIVO_REEMPLAZADA
    return validas[~reemplazada], motivos


def construir_rechazos(raw, motivos, clave_texto):
    """Tabla de apartados: de dónde vino, qué fila, por qué y la fila original completa."""
    idx = motivos.dropna().index
    sub = raw.loc[idx]
    original = [json.dumps({k: (None if pd.isna(v) else v) for k, v in fila.items()},
                           ensure_ascii=False)
                for fila in sub.drop(columns=["fuente", "fila"]).to_dict("records")]
    return pd.DataFrame({"fuente": sub["fuente"].values, "fila": sub["fila"].values,
                         "clave": clave_texto.loc[idx].astype(str).values,
                         "motivo": motivos.loc[idx].values, "original": original})


def completar_canal(df):
    """Si cada tienda vende por un único canal (Online u Offline), la fila sin canal
    toma el de su tienda. Devuelve cuántas completó."""
    por_tienda = df.groupby("id_tienda")["canal_venta"].agg(lambda s: list(s.dropna().unique()))
    mapa = {t: c[0] for t, c in por_tienda.items() if len(c) == 1}
    vacias = df["canal_venta"].isna()
    df.loc[vacias, "canal_venta"] = df.loc[vacias, "id_tienda"].map(mapa)
    return int(vacias.sum() - df["canal_venta"].isna().sum())
