from datetime import datetime

from src import config


def ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def alertar(nivel, mensaje):
    """Alerta simulada: se imprime y se guarda en logs/alertas.log.
    En producción acá iría un mail, un mensaje de Teams/Slack o una alarma de la nube."""
    linea = f"{ahora()} [{nivel}] {mensaje}"
    print("  >>> ALERTA " + linea)
    config.LOGS.mkdir(parents=True, exist_ok=True)
    with open(config.LOGS / "alertas.log", "a", encoding="utf-8") as f:
        f.write(linea + "\n")
