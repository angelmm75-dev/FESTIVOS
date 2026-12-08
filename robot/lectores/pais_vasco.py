"""Fiestas locales del País Vasco, desde Open Data Euskadi (Gobierno Vasco).

Fuente: «Calendario laboral de Euskadi»
https://opendata.euskadi.eus/contenidos/ds_eventos/calendario_laboral_AAAA/opendata/calendario_laboral_AAAA.json
Incluye las fiestas de cada municipio y las de cada territorio (p. ej. San Ignacio en Bizkaia),
que cuentan como una de las dos fiestas locales de todos los municipios de ese territorio.
"""
import json
import urllib.error
import urllib.request

from comun import construir_locales, nombre_limpio
from municipios import buscar, indice_por_provincia, municipios_app, normalizar

_info = {}
URL = "https://opendata.euskadi.eus/contenidos/ds_eventos/calendario_laboral_{a}/opendata/calendario_laboral_{a}.json"


def _provincia(territorio):
    t = normalizar(territorio or "")
    if "alava" in t or "araba" in t:
        return "Araba/Álava"
    if "bizkaia" in t or "vizcaya" in t:
        return "Bizkaia"
    if "gipuzkoa" in t or "guipuzcoa" in t:
        return "Gipuzkoa"
    return None


def _descargar(anio):
    pet = urllib.request.Request(URL.format(a=anio), headers={"User-Agent": "robot-festivos (github.com/angelmm75-dev/FESTIVOS)"})
    try:
        with urllib.request.urlopen(pet, timeout=90) as r:
            crudo = r.read()
    except urllib.error.HTTPError as e:
        _info[anio] = f"HTTP {e.code}"
        if e.code == 404:  # el calendario de ese año aún no se ha publicado
            return []
        raise
    for cod in ("utf-8-sig", "latin-1"):
        try:
            texto = crudo.decode(cod).strip()
            break
        except UnicodeDecodeError:
            continue
    _info[anio] = f"{len(crudo)} bytes, empieza: {texto[:120]!r}"
    if not texto.startswith("["):  # por si viene envuelto en jsonCallback(...)
        texto = texto[texto.index("["):texto.rindex("]") + 1]
    return json.loads(texto)


def leer(anio, datos_actuales=None):
    filas, territoriales = [], {}
    idx = indice_por_provincia("pva")
    for f in _descargar(anio):
        fecha = str(f.get("date", "")).replace("/", "-")[:10]
        nombre = nombre_limpio(f.get("descripcionEs"))
        muni = str(f.get("municipalityEs") or "").strip()
        prov = _provincia(f.get("territory"))
        if muni:
            eu = str(f.get("MunicipalityEu") or "").strip()
            # Si la app no lo tiene con el nombre en castellano, se prueba con el de euskera
            if eu and not buscar(idx.get(normalizar(prov or ""), {}), muni):
                muni = eu
            filas.append((prov, muni, fecha, nombre))
        elif prov:  # fiesta de todo un territorio
            territoriales.setdefault(prov, []).append((fecha, nombre))
    # La fiesta de un territorio se aplica a todos sus municipios
    for prov, fiestas in territoriales.items():
        for muni in municipios_app().get("pva", {}).get(prov, []):
            for fecha, nombre in fiestas:
                filas.append((prov, muni, fecha, nombre))
    locales, diag = construir_locales("pva", filas, anio, datos_actuales)
    diag["filas"] = len(filas)
    diag["territoriales"] = territoriales
    diag["descarga"] = _info.get(anio)
    diag["ejemplo"] = {k: locales.get(f"pva|{k}") for k in ("Bilbao", "Donostia/San Sebastián", "Vitoria-Gasteiz")}
    leer.diagnostico = diag
    return {"local": locales} if locales else None
