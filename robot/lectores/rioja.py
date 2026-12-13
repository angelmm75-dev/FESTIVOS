"""Fiestas locales de La Rioja.

La Dirección General de Trabajo publica cada verano en el BOR el «Calendario laboral de fiestas
locales» del año siguiente, con una línea por municipio:
    Ábalos: 3 de agosto (San Esteban) y 8 de septiembre (Virgen de la Rosa)
    Alesón: 26 y 27 de julio (Fiestas Locales)
    Ajamil de Cameros: 8 de julio (...) y 17 de agosto (...); Larriba: 7 de septiembre (...)
Tras el «;» vienen aldeas o pedanías del municipio: la app va por municipios, así que se usa
solo la primera parte. Las referencias de cada año están en robot/rioja_resoluciones.json.
"""
import html
import json
import os
import re

from comun import bajar_texto, construir_locales, nombre_limpio

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LISTA = os.path.join(BASE, "rioja_resoluciones.json")
URL = "https://web.larioja.org/bor-portada/boranuncio?n={}"

MESES = {m: i for i, m in enumerate(
    "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(), 1)}
TOKEN = re.compile(
    r"(?P<d1>\d{1,2})\s*(?:y\s*(?P<d2>\d{1,2})\s*)?(?:de\s+)?(?P<mes>" + "|".join(MESES) + r")\b"
    r"|\((?P<nombre>[^)]*)\)", re.I)
LINEA = re.compile(r"^\s*([A-ZÁÉÍÓÚÑ][^:]{1,60}?)\s*:\s*(.+)$")


def _texto(pagina):
    t = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", pagina)
    t = re.sub(r"(?i)<br\s*/?>|</(p|div|li|tr|h\d)>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t)).replace("\xa0", " ")
    return [" ".join(x.split()) for x in t.split("\n") if x.strip()]


def _nombre(n):
    n = " ".join((n or "").split())
    if not n or re.match(r"(?i)fiestas?\s+locale?s?$", n):
        return "Fiesta local"
    return nombre_limpio(n)


def _dias(parte, anio):
    """«3 de agosto (A) y 8 de septiembre (B)» -> [(fecha, nombre), ...]"""
    # Cada «grupo» es una fecha o un par «26 y 27 de julio». Un nombre entre paréntesis es del
    # último grupo; si delante quedaban otros grupos sin nombre, esos se quedan como «Fiesta local»
    # (en «25 junio y 8 septiembre (Virgen de la Vega)» el nombre es solo del 8 de septiembre).
    salida, grupos = [], []
    for m in TOKEN.finditer(parte):
        if m.group("nombre") is not None:
            for i, g in enumerate(grupos):
                nombre = _nombre(m.group("nombre")) if i == len(grupos) - 1 else "Fiesta local"
                salida += [(f, nombre) for f in g]
            grupos = []
            continue
        mes = MESES[m.group("mes").lower()]
        grupos.append([f"{anio}-{mes:02d}-{int(d):02d}" for d in (m.group("d1"), m.group("d2")) if d])
    salida += [(f, "Fiesta local") for g in grupos for f in g]
    return salida


def filas_del_texto(lineas, anio):
    filas, empezado = [], False
    for linea in lineas:
        if not empezado:
            empezado = "cada localidad" in linea
            continue
        m = LINEA.match(linea)
        if not m:
            if filas and re.match(r"(?i)(logroño|el director|la directora)", linea):
                break
            continue
        muni = m.group(1).strip()
        primera = m.group(2).split(";")[0]
        for fecha, nombre in _dias(primera, anio):
            filas.append((None, muni, fecha, nombre))
    return filas


def leer(anio, datos_actuales=None):
    with open(LISTA, encoding="utf-8") as f:
        refs = json.load(f).get(str(anio), [])
    diag = {"anio": anio, "referencias": refs}
    filas = []
    for ref in refs:
        lineas = _texto(bajar_texto(URL.format(ref)))
        nuevas = filas_del_texto(lineas, anio)
        diag[ref] = {"lineas": len(lineas), "filas": len(nuevas)}
        filas += nuevas
    if not filas:
        leer.diagnostico = diag
        return None
    locales, d = construir_locales("rio", filas, anio, datos_actuales)
    diag.update(d)
    leer.diagnostico = diag
    return {"local": locales}
