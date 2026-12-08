"""Fiestas locales de Cataluña, desde los datos abiertos de la Generalitat.

Fuente: «Calendari de festes locals a Catalunya»
https://analisi.transparenciacatalunya.cat/d/b4eh-r8up
"""
import json
import urllib.parse
import urllib.request

from comun import construir_locales, nombre_limpio

BASE = "https://analisi.transparenciacatalunya.cat/resource/b4eh-r8up.json"
PROVINCIAS = {"08": "Barcelona", "17": "Girona", "25": "Lleida", "43": "Tarragona"}


def _descargar(anio):
    q = urllib.parse.urlencode({"any_calendari": str(anio), "pedania": "000", "$limit": "50000"})
    pet = urllib.request.Request(f"{BASE}?{q}", headers={"User-Agent": "robot-festivos (github.com/angelmm75-dev/FESTIVOS)"})
    with urllib.request.urlopen(pet, timeout=90) as r:
        return json.load(r)


def leer(anio, datos_actuales=None):
    filas = []
    for f in _descargar(anio):
        ine = str(f.get("codi_municipi_ine", "")).zfill(5)
        fecha = str(f.get("data", ""))[:10]
        filas.append((PROVINCIAS.get(ine[:2]), str(f.get("ajuntament_o_nucli_municipal", "")), fecha, nombre_limpio(f.get("festiu"))))
    locales, diag = construir_locales("cat", filas, anio, datos_actuales)
    diag["filas"] = len(filas)
    diag["ejemplo"] = locales.get("cat|Barcelona")
    leer.diagnostico = diag
    return {"local": locales} if locales else None
