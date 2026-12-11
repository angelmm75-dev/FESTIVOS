"""Fiestas locales de la Región de Murcia, desde el BORM (Boletín Oficial de la Región de Murcia).

Cómo las encuentra: cada año la Dirección General de Trabajo publica en el BORM una resolución
con el calendario de fiestas laborales, que trae una tabla con los 45 municipios y sus dos fiestas
locales. El robot tiene guardada la dirección de cada una en robot/murcia_resoluciones.json:
hay que añadir la nueva cuando salga, normalmente en julio del año anterior.

La tabla viene así (sin nombre de la fiesta):
    1 ABANILLA Lunes 3 Mayo Martes 14 Septiembre
    6 ALCAZARES, LOS Lunes 29 Marzo Miércoles 13 Octubre
"""
import io
import json
import os
import re
import urllib.request

from comun import AGENTE, construir_locales

LISTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "murcia_resoluciones.json")
MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
         "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
_SEM = r"(?:lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo)"
_FECHA = r"(?:" + _SEM + r"\s+)?(\d{1,2})\s+(?:de\s+)?(" + "|".join(MESES) + r")"
_RX_FILA = re.compile(r"^\s*(\d{1,2})\s+(.+?)\s+" + _FECHA + r"\s+" + _FECHA + r"\s*$", re.I)


def _bajar_pdf(url):
    pet = urllib.request.Request(url, headers={"User-Agent": AGENTE})
    with urllib.request.urlopen(pet, timeout=120) as r:
        crudo = r.read()
    if crudo[:5] != b"%PDF-":
        raise RuntimeError(f"{url} no es un PDF")
    return crudo


def texto_pdf(crudo):
    from pypdf import PdfReader  # se instala en el paso del robot de GitHub
    return "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(crudo)).pages)


def _nombre(nombre):
    """«ALCAZARES, LOS» -> «LOS ALCAZARES» (la app ya pone bien mayúsculas y tildes al casarlo)."""
    nombre = " ".join(nombre.split())
    m = re.match(r"^(.*),\s*(LA|EL|LOS|LAS)$", nombre, re.I)
    return f"{m.group(2)} {m.group(1)}" if m else nombre


def lista_municipios(texto, anio):
    salida = {}
    for linea in texto.splitlines():
        m = _RX_FILA.match(" ".join(linea.split()))
        if not m:
            continue
        fechas = []
        for d, mes in ((m.group(3), m.group(4)), (m.group(5), m.group(6))):
            fechas.append(f"{anio}-{MESES[mes.lower()]:02d}-{int(d):02d}")
        salida[_nombre(m.group(2))] = fechas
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
        diag["aviso"] = f"No hay resolución guardada para {anio} en murcia_resoluciones.json"
        return None
    municipios, por_doc = {}, []
    for url in urls:  # las modificaciones van detrás y mandan sobre lo anterior
        parte = lista_municipios(texto_pdf(_bajar_pdf(url)), anio)
        por_doc.append(f"{url}: {len(parte)} municipios")
        municipios.update(parte)
    filas = [(None, muni, fecha, "Fiesta local") for muni, fs in municipios.items() for fecha in fs]
    locales, d = construir_locales("mur", filas, anio, datos_actuales)
    diag.update(d)
    diag.update({
        "resoluciones": por_doc,
        "municipios_leidos": len(municipios),
        "ejemplo": {k: locales.get(f"mur|{k}") for k in ("Murcia", "Cartagena", "Lorca", "Los Alcázares")},
    })
    return {"local": locales} if locales else None
