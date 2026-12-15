"""Fiestas locales de Castilla y León, desde los datos abiertos de la Junta y, mientras el año
nuevo no esté ahí, desde los boletines de cada provincia (robot/cyl_resoluciones.json).

Fuente: «Fiestas locales: Calendario de fiestas de carácter local»
https://datos.gob.es/es/catalogo/a07002862-fiestas-locales-calendario-de-fiestas-de-caracter-local1
"""
import json
import os

from comun import construir_locales
from lectores._boletin import filas_de_provincias
from lectores._generico import leer_generico

LISTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cyl_resoluciones.json")

DS = "fiestas-locales-calendario-de-fiestas-de-caracter-local"
URLS = [
    f"https://analisis.datosabiertos.jcyl.es/api/explore/v2.1/catalog/datasets/{DS}/exports/json",
    f"https://analisis.datosabiertos.jcyl.es/api/explore/v2.1/catalog/datasets/{DS}/exports/csv",
    f"https://analisis.datosabiertos.jcyl.es/explore/dataset/{DS}/download/?format=csv",
]


def leer(anio, datos_actuales=None):
    with open(LISTA, encoding="utf-8") as f:
        boletines = json.load(f).get(str(anio), {})
    locales, diag = {}, {}
    if boletines:
        filas, diag_bop = filas_de_provincias("cyl", boletines, anio)
        locales, d = construir_locales("cyl", filas, anio, datos_actuales)
        diag = {"de_boletines": len(locales), "raros": d["apartados_por_datos_raros"], "boletines": diag_bop}
    r, abiertos = leer_generico("cyl", URLS, anio, datos_actuales,
                                ejemplo=["Valladolid", "León", "Burgos", "Salamanca"])
    if r:  # los datos abiertos de la Junta, cuando estén, mandan sobre los boletines
        locales.update(r["local"])
    diag["de_datos_abiertos"] = len(r["local"]) if r else 0
    diag.update(abiertos)
    leer.diagnostico = diag
    return {"local": locales} if locales else None
