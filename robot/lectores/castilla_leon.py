"""Fiestas locales de Castilla y León, desde los datos abiertos de la Junta.

Fuente: «Fiestas locales: Calendario de fiestas de carácter local»
https://datos.gob.es/es/catalogo/a07002862-fiestas-locales-calendario-de-fiestas-de-caracter-local1
"""
from lectores._generico import leer_generico

DS = "fiestas-locales-calendario-de-fiestas-de-caracter-local"
URLS = [
    f"https://analisis.datosabiertos.jcyl.es/api/explore/v2.1/catalog/datasets/{DS}/exports/json",
    f"https://analisis.datosabiertos.jcyl.es/api/explore/v2.1/catalog/datasets/{DS}/exports/csv",
    f"https://analisis.datosabiertos.jcyl.es/explore/dataset/{DS}/download/?format=csv",
]


def leer(anio, datos_actuales=None):
    r, leer.diagnostico = leer_generico("cyl", URLS, anio, datos_actuales,
                                        ejemplo=["Valladolid", "León", "Burgos", "Salamanca"])
    return r
