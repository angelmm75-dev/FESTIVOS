"""Fiestas locales de Asturias, desde el BOPA (Boletín Oficial del Principado de Asturias).

Cómo las encuentra: cada año la Consejería de Empleo publica en el BOPA una resolución
«por la que se aprueba el calendario de fiestas locales para el año AAAA». El robot tiene
guardada la dirección de cada resolución en robot/asturias_resoluciones.json (una por año:
hay que añadir la nueva cuando salga, normalmente en junio del año anterior).

El PDF trae una lista así:
    OVIEDO
    18 de mayo Martes de Campo
    21 de septiembre San Mateo
    ALLANDE
    ...
El robot reconoce cada concejo (en mayúsculas) comparándolo con los 78 concejos de la app
y se queda con las fechas que vienen debajo.

(Antes se usaba el archivo de datos abiertos del Principado, pero dejó de responder.)
"""
import io
import json
import os
import re
import urllib.request

from comun import AGENTE, construir_locales, nombre_limpio
from municipios import buscar, indice_por_provincia, normalizar

SERVIDORES = ["https://miprincipado.asturias.es/bopa/", "https://www.asturias.es/bopa/"]
LISTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "asturias_resoluciones.json")
MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
         "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
_RX_FECHA = re.compile(r"\b(\d{1,2})\s+de\s+(" + "|".join(MESES) + r")\b", re.I)
# Líneas de cabecera y pie de página del BOPA que hay que saltarse
_RX_RUIDO = re.compile(r"bolet[ií]n oficial|https?://|c[oó]d\.|n[uú]m\.\s*\d|^\d+/\d+$", re.I)


def _bajar_pdf(ruta):
    """Prueba los dos servidores del BOPA. Devuelve (bytes, direccion) o lanza RuntimeError."""
    fallos = []
    for base in SERVIDORES:
        url = base + ruta
        try:
            pet = urllib.request.Request(url, headers={"User-Agent": AGENTE})
            with urllib.request.urlopen(pet, timeout=120) as r:
                crudo = r.read()
            if crudo[:5] == b"%PDF-":
                return crudo, url
            fallos.append(f"{url}: no es un PDF")
        except Exception as e:  # noqa: BLE001
            fallos.append(f"{url}: {e}")
    raise RuntimeError(" | ".join(fallos))


def texto_pdf(crudo):
    from pypdf import PdfReader  # se instala en el paso del robot de GitHub
    return "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(crudo)).pages)


def _es_cabecera(linea, idx):
    """¿Es esta línea el nombre de un concejo? Tiene que estar en mayúsculas y existir en la app."""
    letras = [c for c in linea if c.isalpha()]
    if len(letras) < 3 or any(c.isdigit() for c in linea) or not all(c.isupper() for c in letras):
        return None
    n = normalizar(linea)
    if n in idx:  # nombre exacto
        return idx[n]
    app = buscar(idx, linea)
    # Por si acaso, solo se acepta un parecido si casi coincide en longitud (evita «SAN» -> «San Martín...»)
    if app and abs(len(normalizar(app)) - len(n)) <= 4:
        return app
    return None


def lista_concejos(texto, anio):
    """Saca de la resolución los pares (concejo_app, [(fecha, nombre_fiesta)])."""
    idx = indice_por_provincia("ast").get("asturias", {})
    # Solo la parte de la lista: desde «las siguientes:» hasta la firma «Oviedo, a ...»
    m = re.search(r"las siguientes\s*:", texto, re.I)
    if m:
        texto = texto[m.end():]
    m = re.search(r"(?:En\s+)?Oviedo,\s*a\s+\d", texto)
    if m:
        texto = texto[:m.start()]

    lineas = []
    for linea in texto.splitlines():
        linea = " ".join(linea.split())
        # Fuera: líneas vacías, cabeceras/pies del BOPA y el código vertical del margen («C», «ód», «20»...)
        if not linea or _RX_RUIDO.search(linea) or (len(linea) <= 3 and linea.lower() != "de"):
            continue
        if re.match(r"^fiestas de car[aá]cter local", linea, re.I):
            continue
        lineas.append(linea)

    bloques, actual, i = [], None, 0
    while i < len(lineas):
        linea = lineas[i]
        concejo = _es_cabecera(linea, idx)
        salto = 1
        # Nombres largos partidos en dos líneas («SAN MARTÍN DEL REY» + «AURELIO»)
        if not concejo and i + 1 < len(lineas):
            concejo = _es_cabecera(linea + " " + lineas[i + 1], idx)
            salto = 2 if concejo else 1
        if concejo:
            actual = [concejo, []]
            bloques.append(actual)
        elif actual:
            actual[1].append(linea)
        i += salto

    salida = []
    for concejo, lineas in bloques:
        bloque = " ".join(lineas)
        trozos = list(_RX_FECHA.finditer(bloque))
        fiestas = []
        for i, f in enumerate(trozos):
            fin = trozos[i + 1].start() if i + 1 < len(trozos) else len(bloque)
            nombre = bloque[f.end():fin].strip(" .,;-–—|")
            fecha = f"{anio}-{MESES[f.group(2).lower()]:02d}-{int(f.group(1)):02d}"
            fiestas.append((fecha, nombre_limpio(nombre) if nombre else "Fiesta local"))
        salida.append((concejo, fiestas))
    return salida


def leer(anio, datos_actuales=None):
    diag = {"anio": anio}
    leer.diagnostico = diag
    try:
        with open(LISTA, encoding="utf-8") as f:
            ruta = json.load(f).get(str(anio))
    except FileNotFoundError:
        ruta = None
    if not ruta:
        diag["aviso"] = f"No hay resolución guardada para {anio} en asturias_resoluciones.json"
        return None
    crudo, url = _bajar_pdf(ruta)
    texto = texto_pdf(crudo)
    diag["muestra_texto"] = [l for l in texto.splitlines()][:80]  # para revisar cómo viene el PDF
    pares = lista_concejos(texto, anio)
    filas = [("Asturias", c, fecha, nombre) for c, fiestas in pares for fecha, nombre in fiestas]
    locales, d = construir_locales("ast", filas, anio, datos_actuales)
    diag.update(d)
    diag.update({
        "resolucion": url,
        "concejos_leidos": len(pares),
        "concejos_sin_fechas": [c for c, fs in pares if not fs][:20],
        "concejos_que_faltan": sorted(set(indice_por_provincia("ast").get("asturias", {}).values()) - {c for c, _ in pares})[:20],
        "ejemplo": {k: locales.get(f"ast|{k}") for k in ("Oviedo", "Gijón", "Avilés", "Aller")},
    })
    return {"local": locales} if locales else None
