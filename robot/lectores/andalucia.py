"""Fiestas locales de Andalucía, desde los datos abiertos oficiales de la Junta.

Fuente: «Calendario de días festivos en la Comunidad Autónoma de Andalucía»
https://www.juntadeandalucia.es/datosabiertos/portal/dataset/calendario-de-dias-inhabiles-en-la-comunidad-autonoma-de-andalucia
"""
import json
import urllib.request

from comun import construir_locales, nombre_limpio

URL = "https://datos.juntadeandalucia.es/api/v0/work-calendar/all?format=json"
_cache = None


def _descargar():
    global _cache
    if _cache is None:
        pet = urllib.request.Request(URL, headers={"User-Agent": "robot-festivos (github.com/angelmm75-dev/FESTIVOS)"})
        with urllib.request.urlopen(pet, timeout=90) as r:
            _cache = json.load(r)
    return _cache


def _filas(obj):
    """Encuentra la lista de días dentro de la respuesta, tenga la forma que tenga."""
    if isinstance(obj, list):
        if obj and isinstance(obj[0], dict) and "date" in obj[0]:
            return obj
        for x in obj:
            r = _filas(x)
            if r:
                return r
    elif isinstance(obj, dict):
        for v in obj.values():
            r = _filas(v)
            if r:
                return r
    return []


def _fecha(valor):
    t = str(valor).strip().replace("-", "")[:8]
    if len(t) == 8 and t.isdigit():
        return f"{t[:4]}-{t[4:6]}-{t[6:]}"
    return None


def leer(anio, datos_actuales=None):
    filas = [(f.get("province"), str(f.get("municipality", "")), _fecha(f.get("date")), nombre_limpio(f.get("description")))
             for f in _filas(_descargar()) if str(f.get("type", "")).upper() == "LOCAL"]
    locales, diag = construir_locales("and", filas, anio, datos_actuales)
    diag["ejemplo"] = locales.get("and|Sevilla")
    leer.diagnostico = diag
    return {"local": locales} if locales else None
