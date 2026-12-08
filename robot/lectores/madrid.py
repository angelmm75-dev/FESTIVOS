"""Fiestas locales de la Comunidad de Madrid, desde el BOCM.

Cómo las encuentra: la sede electrónica de la Comunidad de Madrid enlaza cada año la
Resolución de la Dirección General de Trabajo «por la que se declaran las fiestas laborales
de ámbito local» y sus modificaciones. El robot lee esos enlaces, comprueba en el BOCM de qué
año es cada una y lee la lista «— Municipio: 3 de febrero y 15 de mayo.».
El BOCM pide 10 segundos entre peticiones (robots.txt): el robot los respeta.
"""
import html
import os
import json
import re
import time

from comun import bajar_texto, construir_locales, nombre_limpio  # noqa: F401
from municipios import normalizar

SEDE = "https://sede.comunidad.madrid/calendario-dias-inhabiles"
META = "https://www.bocm.es/boletin/CM_Orden_BOCM/{a}/{m}/{d}/BOCM-{id}.json"
TEXTO = "https://www.bocm.es/bocm-{id}"
MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
         "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
_RX_DIAS = re.compile(r"(\d{1,2})(?:\s*(?:,|y|e)\s*(\d{1,2}))?\s+de\s+(" + "|".join(MESES) + r")", re.I)
_ultima = [0.0]
_cache = {}
_origen = []


def _bocm(url):
    """Descarga del BOCM respetando su pausa de 10 segundos."""
    if url in _cache:
        return _cache[url]
    espera = 10 - (time.time() - _ultima[0])
    if espera > 0:
        time.sleep(espera)
    try:
        _cache[url] = bajar_texto(url)
    finally:
        _ultima[0] = time.time()
    return _cache[url]


def fechas_de(texto, anio):
    """«3 de febrero y 15 de mayo» / «24 y 31 de diciembre» -> ['AAAA-02-03', 'AAAA-05-15']"""
    salida = []
    for d1, d2, mes in _RX_DIAS.findall(texto):
        m = MESES[mes.lower()]
        for d in (d1, d2):
            if d:
                salida.append(f"{anio}-{m:02d}-{int(d):02d}")
    return salida


def lista_municipios(texto_html, anio):
    """Saca de la resolución los pares (municipio, [fechas])."""
    t = html.unescape(re.sub(r"<[^>]+>", "\n", texto_html))
    pares = []
    for linea in t.splitlines():
        linea = " ".join(linea.split())
        m = re.match(r"^[—–\-•]\s*([^:]{2,80}):\s*(.+)$", linea)
        if not m:
            continue
        fechas = fechas_de(m.group(2), anio)
        if fechas:
            pares.append((m.group(1).strip(), fechas))
    return pares


def resoluciones(anio):
    """Identificadores BOCM (p. ej. 20251212-34) de la resolución del año y sus modificaciones."""
    ids = set()
    try:
        ids.update(re.findall(r"BOCM-(\d{8}-\d+)", bajar_texto(SEDE), re.I))
        _origen.append("sede electrónica")
    except Exception as e:  # noqa: BLE001  (la sede a veces no deja entrar a programas)
        _origen.append(f"sede no disponible ({e})")
    try:
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "madrid_resoluciones.json"), encoding="utf-8") as f:
            ids.update(json.load(f).get(str(anio), []))
            _origen.append("lista guardada")
    except FileNotFoundError:
        pass
    ids = sorted(ids)
    buenas = []
    for i in ids:
        f = i[:8]
        # Solo miramos las publicadas entre septiembre del año anterior y diciembre del año
        if not (f"{anio - 1}0901" <= f <= f"{anio}1231"):
            continue
        meta = json.loads(_bocm(META.format(a=f[:4], m=f[4:6], d=f[6:8], id=i)))
        nombre = normalizar(json.dumps(meta, ensure_ascii=False))
        if "fiestas laborales" in nombre and "local" in nombre and f"ano {anio}" in nombre:
            buenas.append(i)
    return buenas


def leer(anio, datos_actuales=None):
    encontradas = resoluciones(anio)
    por_muni = {}
    for i in sorted(encontradas):  # en orden de publicación: las modificaciones pisan a la original
        for muni, fechas in lista_municipios(_bocm(TEXTO.format(id=i)), anio):
            por_muni[muni] = fechas
    filas = [("Madrid", muni, f, "Fiesta local") for muni, fechas in por_muni.items() for f in fechas]
    locales, diag = construir_locales("mad", filas, anio, datos_actuales)
    diag["resoluciones"] = encontradas
    diag["origen"] = list(_origen)
    diag["ejemplo"] = {k: locales.get(f"mad|{k}") for k in ("Madrid", "Alcalá de Henares", "Móstoles", "Getafe")}
    leer.diagnostico = diag
    return {"local": locales} if locales else None
