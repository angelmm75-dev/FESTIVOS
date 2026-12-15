"""Fiestas locales de la Comunitat Valenciana.

Cada diciembre el DOGV publica una resolución con las fiestas locales del año siguiente de todos
los municipios de Alicante, Castellón y Valencia. El DOGV no admite robots, así que una persona
descarga el PDF una vez al año y lo guarda en robot/valencia/ con un nombre que empiece por el
año de las fiestas (p. ej. 2027_DOGV-C-2026-38161.pdf). Este lector solo lee esos archivos.
Si hay varios del mismo año (correcciones), se leen por orden de nombre y el último manda.

Formato de cada municipio (puede ocupar varias líneas):
    ALICANTE: 8 de abril, Festividad de Santa Faz; 24 de junio, Sant Joan, Fogueres de Sant Joan.
    AIGÜES: 26 y 27 de agosto.
"""
import glob
import os
import re

from comun import construir_locales, nombre_limpio

CARPETA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "valencia")
MESES = {m: i for i, m in enumerate(
    "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(), 1)}
# Provincia del PDF -> nombre de la provincia en la app
PROVINCIAS = {"alicante": "Alicante/Alacant", "castellón": "Castellón/Castelló", "valencia": "Valencia/València"}
# Nombres que el DOGV escribe de forma distinta a la app
ALIAS = {"ATZÚBIA, L": "Atzúbia, l'", "CALLOSA D'ENSARRIÀ": "Callosa d'en Sarrià"}

PROVINCIA = re.compile(r"^Provincia de (Alicante|Castellón|Valencia)$", re.I)
MUNICIPIO = re.compile(r"^([A-ZÀ-ÖØ-Þ][^:;\d]{1,70}?)\s*:\s*(.*)$")
PIE = re.compile(r"^(Núm\. \d+ / |CVE: )")
FECHA = re.compile(r"(\d{1,2})(?:\s+y\s+(\d{1,2}))?\s+(?:de\s+)?(" + "|".join(MESES) + r")\b", re.I)


def texto_pdf(ruta):
    from pypdf import PdfReader  # se instala en el paso del robot de GitHub
    return "\n".join(p.extract_text() or "" for p in PdfReader(ruta).pages)


def entradas(texto):
    """Devuelve [(provincia, municipio, texto de sus fiestas)], uniendo las líneas partidas."""
    salida, provincia = [], None
    for linea in texto.replace("\xa0", " ").splitlines():
        linea = " ".join(linea.split())
        if not linea or PIE.match(linea):
            continue
        p = PROVINCIA.match(linea)
        if p:
            provincia = PROVINCIAS[p.group(1).lower()]
            continue
        if not provincia:
            continue
        m = MUNICIPIO.match(linea)
        # El nombre va en mayúsculas («JESÚS POBRE, EATIM dependiente de Dénia» también cuenta)
        if m and m.group(1).split(",")[0].isupper():
            salida.append([provincia, m.group(1), m.group(2)])
        elif salida:
            salida[-1][2] += " " + linea
    return [tuple(x) for x in salida]


def _nombre(trozo):
    t = re.sub(r"^[\s,.;]+|[\s,.;]+$", "", trozo)
    t = re.sub(r"[\s,;]+y$", "", t).strip()
    if re.match(r"(?i)(fiestas?|festividad) locale?s?$", t):
        return "Fiesta local"
    return nombre_limpio(t)


def dias(texto, anio):
    """«3 de marzo, Día de la Vella; 5 de julio, San Pedro.» -> [(fecha, nombre), ...]"""
    salida, marcas = [], list(FECHA.finditer(texto))
    for i, m in enumerate(marcas):
        fin = marcas[i + 1].start() if i + 1 < len(marcas) else len(texto)
        nombre = _nombre(texto[m.end():fin])
        for d in (m.group(1), m.group(2)):
            if d:
                salida.append((f"{anio}-{MESES[m.group(3).lower()]:02d}-{int(d):02d}", nombre))
    return salida


def leer(anio, datos_actuales=None):
    archivos = sorted(glob.glob(os.path.join(CARPETA, f"{anio}*.pdf")))
    diag = {"anio": anio, "archivos": [os.path.basename(a) for a in archivos]}
    leer.diagnostico = diag
    por_muni, pedanias, sin_dos = {}, [], []
    for ruta in archivos:
        texto = texto_pdf(ruta)
        if not re.search(rf"año\s+{anio}\b|Calendario\s+laboral\s+{anio}\b", texto, re.I):
            raise RuntimeError(f"{os.path.basename(ruta)} no parece ser el calendario de {anio}")
        for provincia, muni, resto in entradas(texto):
            if "eatim" in (muni + resto).lower():  # pedanías con fiestas propias: la app va por municipios
                pedanias.append(muni.split(",")[0])
                continue
            fechas = dias(resto, anio)
            if len(fechas) != 2:
                sin_dos.append(f"{muni}: {len(fechas)}")
            por_muni[(provincia, ALIAS.get(muni, muni))] = fechas
    if not por_muni:
        return None
    filas = [(p, m, f, n) for (p, m), fechas in por_muni.items() for f, n in fechas]
    locales, d = construir_locales("val", filas, anio, datos_actuales)
    diag.update(d)
    diag.update({"municipios_en_pdf": len(por_muni), "pedanias_no_usadas": pedanias,
                 "sin_dos_fechas": sin_dos,
                 "ejemplo": {k: locales.get(f"val|{k}") for k in
                             ("València", "Alacant/Alicante", "Castelló de la Plana/Castellón de la Plana")}})
    return {"local": locales}
