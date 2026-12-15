"""Fiestas locales de Castilla-La Mancha, provincia a provincia.

Cada Delegación Provincial publica en su BOP la lista de su provincia, una línea por municipio:
    Abánades                 15 mayo y 24 septiembre
    Albares                  14 y 18 junio
    Zarzuela de Galve        15 agosto
    ABENOJAR 15/may 24/jun                  (Ciudad Real)
Los enlaces de cada año y provincia están en robot/clm_resoluciones.json. Los boletines que no
admiten robots se guardan en robot/boletines/ y se describen en el mismo archivo, en «guardados»
(se leen con las piezas comunes de _boletin.py).
"""
import json
import os
import re

from comun import construir_locales
from lectores._boletin import filas_de_provincias
from lectores.murcia import _bajar_pdf, texto_pdf

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LISTA = os.path.join(BASE, "clm_resoluciones.json")

MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
         "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
_MES = "(?:" + "|".join(MESES) + ")"
# «15 mayo y 24 septiembre», «14 y 18 junio», «15 de agosto»
_GRUPO = re.compile(r"(\d{1,2})\s*(?:y\s*(\d{1,2})\s*)?(?:de\s+)?(" + _MES + r")\b", re.I)
_LINEA = re.compile(r"^\s*([A-ZÁÉÍÓÚÑÜa-záéíóúñü][^\d|]{1,70}?)\s*[|:·]?\s+(\d{1,2}\s*(?:y\s*\d{1,2}\s*)?(?:de\s+)?" + _MES + r"\b.*)$", re.I)
_CORTA = re.compile(r"\b(\d{1,2})/(ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic)\b", re.I)
_LARGO = {m[:3]: m for m in MESES if m != "setiembre"}
_NO_ES_PUEBLO = re.compile(r"(?i)^(b\.?o\.?p|bolet|en .+ a$|anuncio|relaci|municipio|sede|cod|fecha|p[aá]g)")


def filas_del_texto(texto, provincia, anio):
    filas = []
    for linea in texto.splitlines():
        linea = _CORTA.sub(lambda x: f"{x.group(1)} de {_LARGO[x.group(2).lower()]}", linea)
        m = _LINEA.match(linea)
        if not m or _NO_ES_PUEBLO.match(m.group(1).strip()):
            continue
        muni = " ".join(m.group(1).split()).rstrip(" ,.-")
        for g in _GRUPO.finditer(m.group(2)):
            mes = MESES[g.group(3).lower()]
            for d in (g.group(1), g.group(2)):
                if d:
                    filas.append((provincia, muni, f"{anio}-{mes:02d}-{int(d):02d}", "Fiesta local"))
    return filas


def leer(anio, datos_actuales=None):
    with open(LISTA, encoding="utf-8") as f:
        del_anio = json.load(f).get(str(anio), {})
    diag = {"anio": anio, "provincias": sorted(del_anio)}
    filas = []
    guardados = del_anio.pop("guardados", {})
    if guardados:
        filas, diag["guardados"] = filas_de_provincias("clm", guardados, anio)
    for provincia, urls in del_anio.items():
        for url in urls:
            nuevas = filas_del_texto(texto_pdf(_bajar_pdf(url)), provincia, anio)
            diag[provincia] = {"url": url, "filas": len(nuevas)}
            filas += nuevas
    if not filas:
        leer.diagnostico = diag
        return None
    locales, d = construir_locales("clm", filas, anio, datos_actuales)
    diag.update(d)
    leer.diagnostico = diag
    return {"local": locales}
