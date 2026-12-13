"""Fiestas locales de Ceuta y Melilla.

Son un solo municipio cada una y solo tienen dos fiestas locales al año, así que no hace falta
leer el boletín entero: las fechas se copian una vez al año de su boletín oficial a
robot/ceuta_melilla.json (con la referencia del boletín) y este lector las pasa a festivos.json.
"""
import json
import os

from comun import construir_locales

LISTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ceuta_melilla.json")
CIUDADES = {"ceu": "Ceuta", "mel": "Melilla"}


def leer(anio, datos_actuales=None):
    with open(LISTA, encoding="utf-8") as f:
        lista = json.load(f)
    del_anio = lista.get(str(anio), {})
    diag = {"anio": anio, "ciudades": sorted(del_anio)}
    locales = {}
    for codigo, ciudad in CIUDADES.items():
        info = del_anio.get(codigo)
        if not info:
            continue
        filas = [(None, ciudad, fecha, nombre) for fecha, nombre in info["dias"]]
        parcial, d = construir_locales(codigo, filas, anio, datos_actuales)
        locales.update(parcial)
        diag[codigo] = {"fuente": info.get("fuente"), "resultado": parcial}
    leer.diagnostico = diag
    return {"local": locales} if locales else None
