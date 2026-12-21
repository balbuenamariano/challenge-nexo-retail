"""Punto de entrada único. Un solo comando:  py main.py"""
import sys

from src.pipeline import ejecutar

if __name__ == "__main__":
    sys.exit(ejecutar())
