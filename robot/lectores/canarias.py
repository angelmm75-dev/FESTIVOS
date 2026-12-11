"""Fiestas locales de Canarias, desde el BOC (Boletín Oficial de Canarias).

Cómo las encuentra: cada año la Consejería de Empleo publica en el BOC una orden «por la que se
determinan las fiestas locales propias de cada municipio» con los 88 municipios por orden
alfabético. El robot tiene guardada la dirección de cada una en robot/canarias_resoluciones.json:
hay que añadir la nueva cuando salga (normalmente en verano u otoño del año anterior).

Cada municipio viene con su nombre y debajo sus dos fiestas:
    ADEJE
    2 de febrero: Festividad de la Candelaria.
    4 de octubre: Festividad de Santa Úrsula.
"""
import json
import os
import re

from comun import bajar_texto, construir_locales
from lectores.galicia import _fiestas, _texto_html, _RX_FECHA
from municipios import buscar, indice_por_provincia, normalizar

LISTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "canarias_resoluciones.json")


def _variantes(nombre):
    """«PALMAS DE GRAN CANARIA, LAS» -> también «LAS PALMAS DE GRAN CANARIA»."""
    nombre = " ".join(nombre.split()).strip(" .:")
    m = re.match(r"^(.*),\s*(LA|EL|LOS|LAS)$", nombre, re.I)
    return [nombre, f"{m.group(2)} {m.group(1)}"] if m else [nombre]


def _municipio(texto, exactos):
    for v in _variantes(texto):
        app = exactos.get(normalizar(v))
        if app:
            return app
    # Si no coincide exacto («VALSEQUILLO DE GRAN CANARIA» / «Valsequillo»), se acepta un parecido
    # solo si la línea está en mayúsculas (así se escriben los municipios en el BOC)
    letras = [c for c in texto if c.isalpha()]
    if letras and all(c.isupper() for c in letras):
        for v in _variantes(texto):
            app = buscar(exactos, v)
            if app:
                return app
    return None


def lista_municipios(texto, anio):
    exactos = {}
    for prov in indice_por_provincia("can").values():
        for clave, app in prov.items():
            exactos[clave] = app
            exactos[normalizar(app)] = app
    m = re.search(r"RELACI[OÓ]N DE FIESTAS LOCALES", texto, re.I)
    if m:
        texto = texto[m.end():]
    salida, actual = {}, None
    for linea in texto.splitlines():
        linea = linea.strip()
        # fuera líneas vacías y firmas («Las Palmas de Gran Canaria, a 7 de agosto de 2026.»)
        if not linea or re.search(r",\s*a\s+\d{1,2}\s+de\s+\w+\s+de\s+\d{4}", linea):
            continue
        cabeza, resto = linea, ""
        if ":" in linea and not _RX_FECHA.match(linea):  # «ADEJE: 2 de febrero, ...»
            cabeza, resto = linea.split(":", 1)
        if not re.search(r"\d", cabeza) and len(cabeza) < 60:
            muni = _municipio(cabeza, exactos)
            if muni:
                actual = muni
                salida.setdefault(actual, [])
                if resto:
                    salida[actual] += _fiestas(resto, anio)
                continue
        if actual and _RX_FECHA.search(linea):
            salida[actual] += _fiestas(linea, anio)
    return salida


def leer(anio, datos_actuales=None):
    diag = {"anio": anio}
    leer.diagnostico = diag
    try:
        with open(LISTA, encoding="utf-8") as f:
            urls = json.load(f).get(str(anio)) or []
    except FileNotFoundError:
        urls = []
    if not urls:
        diag["aviso"] = f"No hay orden guardada para {anio} en canarias_resoluciones.json"
        return None
    municipios, por_doc = {}, []
    for url in urls:  # las rectificaciones van detrás y mandan sobre lo anterior
        parte = {k: v for k, v in lista_municipios(_texto_html(bajar_texto(url)), anio).items() if v}
        por_doc.append(f"{url}: {len(parte)} municipios")
        municipios.update(parte)
    filas = [(None, muni, fecha, nombre) for muni, fs in municipios.items() for fecha, nombre in fs]
    locales, d = construir_locales("can", filas, anio, datos_actuales)
    diag.update(d)
    diag.update({
        "resoluciones": por_doc,
        "municipios_leidos": len(municipios),
        "municipios_sin_datos": sorted({a for p in indice_por_provincia("can").values() for a in p.values()} - set(municipios)),
        "ejemplo": {k: locales.get(f"can|{k}") for k in ("Las Palmas de Gran Canaria", "Santa Cruz de Tenerife",
                                                         "San Cristóbal de La Laguna", "Arona")},
    })
    return {"local": locales} if locales else None
