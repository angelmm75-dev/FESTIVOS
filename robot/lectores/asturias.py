"""Fiestas locales de Asturias, desde los datos abiertos del Principado.

Fuente: «Fiestas locales y autonómicas del Principado de Asturias»
https://datos.gob.es/es/catalogo/a03002951-fiestas-locales-autonomicas-principado-asturias
"""
from lectores._generico import leer_generico, tipo_contiene

BASE = "https://descargas.asturias.es/asturias/opendata/CulturayOcio/calendario/dataset_calendario_festivos"


def leer(anio, datos_actuales=None):
    r, leer.diagnostico = leer_generico("ast", [BASE + ".json", BASE + ".csv"], anio, datos_actuales,
                                        es_local=tipo_contiene("local"), ejemplo=["Oviedo", "Gijón", "Avilés"],
                                        provincia_fija="Asturias")
    return r
