from src.lectura import leer_csv
from src.exploracion import resumen

ventas = leer_csv("historico/Ventas.csv")
resumen(ventas, "ID_Venta")