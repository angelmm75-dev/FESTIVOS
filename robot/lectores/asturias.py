"""Fiestas locales de Asturias, desde el BOPA (Boletín Oficial del Principado de Asturias).

Cómo las encuentra: cada año la Consejería de Empleo publica en el BOPA una resolución
«por la que se aprueba el calendario de fiestas locales para el año AAAA». El robot tiene
guardada la dirección de cada resolución en robot/asturias_resoluciones.json (una por año:
hay que añadir la nueva cuando salga, normalmente en junio del año anterior).

El PDF trae una lista así (en versalitas, por eso el texto sale con mayúsculas raras):
    oviedo 18 de mayo martes de Campo
    21 de septiembre san mateo
    avilÉs 29 de marzo lunes de pascua
    ...
El robot reconoce cada concejo al principio de la línea comparándolo con los 78 concejos
de la app y se queda con las fechas de ese concejo.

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
# «18 de mayo», «21 de septiembre» y también «2 agosto» (a veces falta el «de»)
_RX_FECHA = re.compile(r"\b(\d{1,2})\s+(?:de\s+)?(" + "|".join(MESES) + r")\b", re.I)
# Líneas de cabecera y pie de página del BOPA que hay que saltarse
_RX_RUIDO = re.compile(r"bolet[ií]n\s*o\s*ficial|https?://|c[oó]d\.|n[uú]m\.\s*\d|^\d+/\d+$", re.I)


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


def _concejo_al_principio(linea, nombres):
    """Si la línea empieza por el nombre de un concejo, devuelve (concejo_app, resto de la línea).
    nombres: lista de (nombre_normalizado, nombre_app), de más largo a más corto."""
    n = normalizar(linea)
    for clave, app in nombres:
        if n == clave:
            return app, ""
        if n.startswith(clave + " ") and re.match(r"\d", n[len(clave) + 1:]):
            # el resto, cortado en el texto original: la fecha empieza en el primer número
            m = re.search(r"\d", linea)
            return app, linea[m.start():] if m else ""
    return None, None


_MINUS = {"de", "del", "la", "las", "el", "los", "y", "e", "en", "al", "a", "o", "con", "por"}


def _mayusculas(texto):
    """El PDF trae los nombres en versalitas y salen en minúscula («san mateo»): «San Mateo»."""
    palabras = texto.split()
    salida = []
    for i, w in enumerate(palabras):
        pre = w[:1] if w[:1] in "(«\"" else ""
        base = w[len(pre):]
        if base and (i == 0 or base.lower() not in _MINUS) and base[:1].isalpha():
            base = base[:1].upper() + base[1:]
        salida.append(pre + base)
    return " ".join(salida)


def lista_concejos(texto, anio):
    """Saca de la resolución los pares (concejo_app, [(fecha, nombre_fiesta)])."""
    idx = indice_por_provincia("ast").get("asturias", {})
    nombres = sorted(idx.items(), key=lambda x: -len(x[0]))
    # Solo la parte de la lista: desde «las siguientes:» hasta la firma «Oviedo, a ...»
    m = re.search(r"las siguientes\s*:", texto, re.I)
    if m:
        texto = texto[m.end():]
    m = re.search(r"(?:En\s+)?Oviedo,\s*a\s+\d", texto, re.I)
    if m:
        texto = texto[:m.start()]

    lineas = []
    for linea in texto.splitlines():
        linea = " ".join(linea.split())
        if not linea or _RX_RUIDO.search(linea) or re.match(r"^fiestas de car[aá]cter local", linea, re.I):
            continue
        lineas.append(linea)

    bloques, actual, i = [], None, 0
    while i < len(lineas):
        concejo, resto = _concejo_al_principio(lineas[i], nombres)
        salto = 1
        # Nombres largos partidos en dos líneas («san martín del rey» + «aurelio 14 de junio ...»)
        if not concejo and i + 1 < len(lineas) and not _RX_FECHA.search(lineas[i]):
            concejo, resto = _concejo_al_principio(lineas[i] + " " + lineas[i + 1], nombres)
            salto = 2 if concejo else 1
        if concejo:
            actual = [concejo, [resto] if resto else []]
            bloques.append(actual)
        elif actual:
            actual[1].append(lineas[i])
        i += salto

    salida = []
    for concejo, partes in bloques:
        bloque = " ".join(partes)
        trozos = list(_RX_FECHA.finditer(bloque))
        fiestas = []
        for k, f in enumerate(trozos):
            fin = trozos[k + 1].start() if k + 1 < len(trozos) else len(bloque)
            nombre = bloque[f.end():fin].strip(" .,;-–—|")
            nombre = _mayusculas(nombre)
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
