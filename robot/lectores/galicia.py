"""Fiestas locales de Galicia, desde el DOG (Diario Oficial de Galicia).

Cómo las encuentra: cada año la Secretaría General de Empleo publica en el DOG una resolución
«por la que se da publicidad a las fiestas laborales de carácter local para el año AAAA» con los
313 concellos, en cuatro anexos (A Coruña, Lugo, Ourense y Pontevedra). El robot tiene guardada
la dirección de cada una en robot/galicia_resoluciones.json (una por año, más las correcciones
si las hay): hay que añadir la nueva cuando salga, normalmente en octubre del año anterior.

Cada concello viene en una línea así:
    30. Coruña, A: 9 de febrero, martes de Carnaval; 24 de junio, festividad de San Juan.
    1. Agolada: 29 y 30 de junio.
"""
import html
import json
import os
import re

from comun import bajar_texto, construir_locales, nombre_limpio
from municipios import buscar, indice_por_provincia, normalizar

LISTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "galicia_resoluciones.json")
MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
         "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
PROVINCIAS = {"a coruña": "A Coruña", "coruña": "A Coruña", "lugo": "Lugo",
              "ourense": "Ourense", "pontevedra": "Pontevedra"}
# «9 de febrero», «29 y 30 de junio», «9, 10 de agosto»
_RX_FECHA = re.compile(r"\b(\d{1,2})(?:\s*(?:,|y|e)\s*(\d{1,2}))?\s+de\s+(" + "|".join(MESES) + r")\b", re.I)
_RX_ENTRADA = re.compile(r"^\s*\d{1,3}\s*\.\s*([^:]{2,60}):\s*(.+)$")
_RX_PROVINCIA = re.compile(r"Provincia\s*:\s*([A-Za-zÁÉÍÓÚáéíóúÑñ ]+)", re.I)


def _texto_html(crudo):
    """Pasa el HTML del DOG a texto, con un salto de línea por párrafo."""
    t = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", crudo)
    t = re.sub(r"(?i)<\s*(br|/p|/div|/li|/tr|/h\d)\b[^>]*>", "\n", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = html.unescape(t).replace("\xa0", " ")
    return "\n".join(" ".join(l.split()) for l in t.splitlines() if l.strip())


def _nombre_concello(nombre):
    """«Coruña, A» -> «A Coruña»; «Pontes de García Rodríguez, As» -> «As Pontes de García Rodríguez»."""
    nombre = " ".join(nombre.split()).strip(" .")
    m = re.match(r"^(.*),\s*(A|O|As|Os)$", nombre)
    return f"{m.group(2)} {m.group(1)}" if m else nombre


def _fiestas(texto, anio):
    """«9 de febrero, martes de Carnaval; 24 de junio, San Juan.» -> [(fecha, nombre), ...]"""
    trozos = list(_RX_FECHA.finditer(texto))
    salida, sin_nombre = [], []
    for k, f in enumerate(trozos):
        fin = trozos[k + 1].start() if k + 1 < len(trozos) else len(texto)
        nombre = texto[f.end():fin].strip(" .,;:-–—")
        nombre = re.sub(r"^(?:y|e)\b\s*", "", nombre, flags=re.I).strip(" .,;:-–—")
        mes = MESES[f.group(3).lower()]
        fechas = [f"{anio}-{mes:02d}-{int(d):02d}" for d in (f.group(1), f.group(2)) if d]
        if not nombre and k + 1 < len(trozos) and texto[f.end():fin].strip(" ,").lower() in ("y", "e"):
            sin_nombre += fechas  # «24 de junio y 25 de junio, San Paio»: el nombre viene detrás
            continue
        nombre = nombre_limpio(nombre) if nombre else "Fiesta local"
        salida += [(x, nombre) for x in sin_nombre + fechas]
        sin_nombre = []
    salida += [(x, "Fiesta local") for x in sin_nombre]
    return salida


def lista_concellos(texto, anio):
    """Devuelve {(provincia, concello): [(fecha, nombre), ...]} de una resolución."""
    salida, provincia = {}, None
    for linea in texto.splitlines():
        p = _RX_PROVINCIA.search(linea)
        if p and len(linea) < 40:
            provincia = PROVINCIAS.get(p.group(1).strip().lower(), provincia)
            continue
        m = _RX_ENTRADA.match(linea)
        if m and provincia:
            salida[(provincia, _nombre_concello(m.group(1)))] = _fiestas(m.group(2), anio)
    return salida


# Erratas del DOG que no se pueden casar de otra forma (nombre en el DOG -> nombre en la app)
ERRATAS = {"Tomillo": "Tomiño"}


def _casar(provincia, nombre):
    """Busca el concello en la app probando con y sin artículo («Illa de Arousa» / «A Illa de Arousa»)."""
    nombre = ERRATAS.get(nombre, nombre)
    idx = indice_por_provincia("gal").get(normalizar(provincia), {})
    if buscar(idx, nombre):
        return nombre
    sin = re.sub(r"^(A|O|As|Os)\s+", "", nombre)
    for prueba in [sin] + [f"{a} {sin}" for a in ("A", "O", "As", "Os")]:
        if buscar(idx, prueba):
            return prueba
    return nombre


def leer(anio, datos_actuales=None):
    diag = {"anio": anio}
    leer.diagnostico = diag
    try:
        with open(LISTA, encoding="utf-8") as f:
            urls = json.load(f).get(str(anio)) or []
    except FileNotFoundError:
        urls = []
    if not urls:
        diag["aviso"] = f"No hay resolución guardada para {anio} en galicia_resoluciones.json"
        return None
    concellos, por_doc = {}, []
    for url in urls:  # las correcciones van detrás y mandan sobre lo anterior
        parte = lista_concellos(_texto_html(bajar_texto(url)), anio)
        por_doc.append(f"{url}: {len(parte)} concellos")
        concellos.update(parte)
    filas = [(prov, _casar(prov, muni), fecha, nombre) for (prov, muni), fs in concellos.items() for fecha, nombre in fs]
    locales, d = construir_locales("gal", filas, anio, datos_actuales)
    diag.update(d)
    diag.update({
        "resoluciones": por_doc,
        "concellos_leidos": len(concellos),
        "concellos_sin_fechas": [m for (_, m), fs in concellos.items() if not fs][:20],
        "ejemplo": {k: locales.get(f"gal|{k}") for k in ("A Coruña", "Vigo", "Santiago de Compostela", "Agolada")},
    })
    return {"local": locales} if locales else None
