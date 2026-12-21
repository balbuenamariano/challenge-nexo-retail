import pandas as pd

from src.modelo import TABLAS


def upsert(con, tabla, df, columnas=None):
    """Inserta; si la clave primaria ya existe, reemplaza la fila. Cargar dos veces = mismo resultado."""
    columnas = columnas or TABLAS[tabla]
    marcas = ",".join("?" * len(columnas))
    sql = f"INSERT OR REPLACE INTO {tabla} ({','.join(columnas)}) VALUES ({marcas})"
    filas = [[None if pd.isna(v) else v for v in fila]
             for fila in df[columnas].itertuples(index=False, name=None)]
    con.executemany(sql, filas)


def guardar_apartados(con, tabla, rechazos, corrida):
    sql = ("INSERT OR REPLACE INTO apartados (tabla, fuente, fila, clave, motivo, original, corrida) "
           "VALUES (?,?,?,?,?,?,?)")
    con.executemany(sql, [(tabla, r.fuente, int(r.fila), r.clave, r.motivo, r.original, corrida)
                          for r in rechazos.itertuples(index=False)])
