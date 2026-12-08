"""Fiestas locales del País Vasco, desde Open Data Euskadi (Gobierno Vasco).

Fuente: «Calendario laboral de Euskadi»
https://opendata.euskadi.eus/contenidos/ds_eventos/calendario_laboral_AAAA/opendata/calendario_laboral_AAAA.json
Incluye las fiestas de cada municipio y las de cada territorio (p. ej. San Ignacio en Bizkaia),
que cuentan como una de las dos fiestas locales de todos los municipios de ese territorio.
"""
import csv
import io
import json
import urllib.error
import urllib.request

from comun import construir_locales, nombre_limpio
from municipios import buscar, indice_por_provincia, municipios_app, normalizar

_info = {}
_ultimas = []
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


def _bajar(url):
    pet = urllib.request.Request(url, headers={"User-Agent": "robot-festivos (github.com/angelmm75-dev/FESTIVOS)"})
    with urllib.request.urlopen(pet, timeout=90) as r:
        crudo = r.read()
    for cod in ("utf-8-sig", "latin-1"):
        try:
            return crudo.decode(cod).strip()
        except UnicodeDecodeError:
            continue


def _descargar(anio):
    """Prueba los formatos que publica el Gobierno Vasco: JSON, JSON-P y CSV."""
    base = URL.format(a=anio)[:-len(".json")]
    intentos = []
    for ext in (".json", ".jsonp", ".csv"):
        try:
            texto = _bajar(base + ext)
        except urllib.error.HTTPError as e:
            intentos.append(f"{ext}: HTTP {e.code}")
            continue
        intentos.append(f"{ext}: OK {len(texto)} car., empieza {texto[:60]!r}")
        _info[anio] = intentos
        if ext == ".csv":
            sep = ";" if texto[:500].count(";") > texto[:500].count(",") else ","
            return [dict(fila) for fila in csv.DictReader(io.StringIO(texto), delimiter=sep)]
        texto = texto[texto.index("["):texto.rindex("]") + 1]
        return json.loads(texto)
    _info[anio] = intentos
    return []  # ningún formato disponible (p. ej. el año aún no está publicado)


def _fecha(valor):
    """Acepta «2026/08/28», «2026-08-28» y «28/08/2026»."""
    t = str(valor or "").strip()[:10].replace("-", "/")
    p = t.split("/")
    if len(p) == 3 and len(p[0]) == 4:
        return f"{p[0]}-{p[1].zfill(2)}-{p[2].zfill(2)}"
    if len(p) == 3 and len(p[2]) == 4:
        return f"{p[2]}-{p[1].zfill(2)}-{p[0].zfill(2)}"
    return None


def leer(anio, datos_actuales=None):
    filas, territoriales = [], {}
    idx = indice_por_provincia("pva")
    datos_brutos = _descargar(anio)
    _ultimas[:] = datos_brutos[:3]
    for f in datos_brutos:
        fecha = _fecha(f.get("date"))
        nombre = nombre_limpio(f.get("descripcionEs"))
        muni = str(f.get("municipalityEs") or "").strip()
        prov = _provincia(f.get("territory"))
        if normalizar(muni) in ("cae", "eae", "todos denak"):
            continue  # fiestas de toda la comunidad: no son locales
        if muni and _provincia(muni) and not buscar(idx.get(normalizar(_provincia(muni)), {}), muni):
            territoriales.setdefault(_provincia(muni), []).append((fecha, nombre))  # fiesta de todo un territorio
            continue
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
    diag["ejemplo_fila"] = _ultimas[:3]
    diag["ejemplo"] = {k: locales.get(f"pva|{k}") for k in ("Bilbao", "Donostia/San Sebastián", "Vitoria-Gasteiz")}
    leer.diagnostico = diag
    return {"local": locales} if locales else None
