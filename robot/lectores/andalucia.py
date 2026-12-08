"""Fiestas locales de Andalucía, desde los datos abiertos oficiales de la Junta.

Fuente: «Calendario de días festivos en la Comunidad Autónoma de Andalucía»
https://www.juntadeandalucia.es/datosabiertos/portal/dataset/calendario-de-dias-inhabiles-en-la-comunidad-autonoma-de-andalucia
"""
import json
import os
import urllib.request

from municipios import buscar, indice_por_provincia, normalizar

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
    t = str(valor).strip().replace("-", "")
    if len(t) == 8 and t.isdigit():
        return f"{t[:4]}-{t[4:6]}-{t[6:]}"
    return None


def _nombre(desc):
    d = str(desc or "").strip()
    if not d or d.lower().startswith(("fiesta local", "festivo local", "local")):
        return "Fiesta local"
    return d[:1].upper() + d[1:]


def leer(anio, anterior=None):
    filas = _filas(_descargar())
    idx = indice_por_provincia("and")
    locales, sin_casar = {}, set()
    for f in filas:
        if str(f.get("type", "")).upper() != "LOCAL":
            continue
        fecha = _fecha(f.get("date"))
        if not fecha or not fecha.startswith(str(anio)):
            continue
        prov = normalizar(str(f.get("province", "")))
        nombre_app = buscar(idx.get(prov, {}), str(f.get("municipality", "")))
        if not nombre_app:
            sin_casar.add(str(f.get("municipality")))
            continue
        locales.setdefault(f"and|{nombre_app}", []).append({"d": fecha, "n": _nombre(f.get("description")), "p": 1})

    # Si ya teníamos un nombre mejor para ese mismo día (p. ej. «Miércoles de Feria»), lo conservamos.
    previos = (anterior or {}).get("local", {})
    for clave, lista in locales.items():
        lista.sort(key=lambda x: x["d"])
        viejos = {x["d"]: x for x in previos.get(clave, [])}
        for x in lista:
            v = viejos.get(x["d"])
            if v and x["n"] == "Fiesta local":
                x["n"] = v.get("n", x["n"])
        # Los días de otros años que ya teníamos se mantienen
        otros = [x for x in previos.get(clave, []) if not x["d"].startswith(str(anio))]
        lista[:0] = otros
        lista.sort(key=lambda x: x["d"])

    leer.diagnostico = {
        "anio": anio,
        "filas_totales": len(filas),
        "municipios_encontrados": len(locales),
        "sin_casar": sorted(sin_casar),
        "ejemplo_sevilla": locales.get("and|Sevilla"),
        "ejemplo_fila": filas[0] if filas else None,
    }
    if not locales:
        return None
    return {"local": locales}
