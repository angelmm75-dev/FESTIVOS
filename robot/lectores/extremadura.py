"""Fiestas locales de Extremadura, desde el DOE (Diario Oficial de Extremadura).

Cómo las encuentra: cada año la Dirección General de Trabajo publica en el DOE (en octubre)
una resolución con el calendario de fiestas locales de los municipios de Badajoz y Cáceres, y
luego otras que modifican su anexo. El robot tiene guardados los PDF en
robot/extremadura_resoluciones.json, en orden: las modificaciones mandan sobre lo anterior.

Los municipios vienen así:
    BADAJOZ. 9 de febrero y 24 de junio.        (resolución principal)
    Trasierra: 15 de junio y 29 de julio.       (modificaciones)
Algunas líneas son entidades locales menores (p. ej. Valuengo): no son municipios y se saltan.
"""
import json
import os
import re

from comun import bajar_bytes, construir_locales
from lectores.aragon import texto_pdf, _limpiar
from municipios import buscar, indice_por_provincia, normalizar

LISTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "extremadura_resoluciones.json")
MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
         "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
_MES = "(?:" + "|".join(MESES) + ")"
_SOLO_FECHAS = re.compile(r"^\d{1,2}(?:\s*y\s*\d{1,2})?\s+de\s+" + _MES + r"(?:\s*(?:,|y)\s*\d{1,2}\s+de\s+" + _MES + r")?$", re.I)
_RX_FECHA = re.compile(r"(\d{1,2})(?:\s*y\s*(\d{1,2}))?\s+de\s+(" + "|".join(MESES) + r")", re.I)


def _fechas(trozo, anio):
    salida = []
    for f in _RX_FECHA.finditer(trozo):
        mes = MESES[f.group(3).lower()]
        salida += [f"{anio}-{mes:02d}-{int(d):02d}" for d in (f.group(1), f.group(2)) if d]
    return salida


def _casar(nombre, idx_prov, todos):
    nombre = " ".join(nombre.split()).strip(" -–—•")
    m = re.match(r"^(.*?)\s*(?:,\s*|\()(LA|EL|LOS|LAS)\)?$", nombre, re.I)
    if m:
        nombre = f"{m.group(2)} {m.group(1)}"
    return buscar(idx_prov, nombre) if idx_prov else buscar(todos, nombre)


def lista_municipios(texto, anio):
    idx = indice_por_provincia("ext")
    todos = {}
    for p in idx.values():
        todos.update(p)
    texto = _limpiar(texto)
    salida, prov, no_casados = {}, None, []
    trozos = [t.strip() for t in re.split(r"\.\s+|\.$", texto)]
    for i, t in enumerate(trozos):
        mp = re.search(r"provincia de (Badajoz|C[aá]ceres)\b[\s.:]*", t, re.I)
        if mp:
            prov = normalizar(mp.group(1))
            t = t[mp.end():].strip()  # a veces la cabecera viene pegada al primer municipio
            if not t:
                continue
        nombre, fechas_txt = None, None
        if ":" in t:  # «Trasierra: 15 de junio y 29 de julio»
            a, b = t.rsplit(":", 1)
            a = re.split(r"[:.]\s*", a)[-1]  # solo lo último antes de los dos puntos
            if _SOLO_FECHAS.match(b.strip()) and not re.search(r"\d", a) and len(a) < 70:
                nombre, fechas_txt = a, b
        elif i + 1 < len(trozos) and _SOLO_FECHAS.match(trozos[i + 1]) and not re.search(r"\d", t) and len(t) < 70:
            nombre, fechas_txt = t, trozos[i + 1]  # «BADAJOZ» + «9 de febrero y 24 de junio»
        if not nombre:
            continue
        app = _casar(nombre, idx.get(prov) if prov else None, todos)
        if not app:
            no_casados.append(nombre.strip())
            continue
        salida[app] = _fechas(fechas_txt, anio)
    return salida, no_casados


def leer(anio, datos_actuales=None):
    diag = {"anio": anio}
    leer.diagnostico = diag
    try:
        with open(LISTA, encoding="utf-8") as f:
            urls = json.load(f).get(str(anio)) or []
    except FileNotFoundError:
        urls = []
    if not urls:
        diag["aviso"] = f"No hay resolución guardada para {anio} en extremadura_resoluciones.json"
        return None
    municipios, por_doc, no_casados = {}, [], []
    for url in urls:  # las modificaciones van detrás y mandan sobre lo anterior
        texto = texto_pdf(bajar_bytes(url))
        parte, nc = lista_municipios(texto, anio)
        if not parte:
            diag.setdefault("muestra_sin_leer", texto.splitlines()[40:110])
        por_doc.append(f"{url}: {len(parte)} municipios")
        municipios.update(parte)
        no_casados += nc
    filas = [(None, muni, fecha, "Fiesta local") for muni, fs in municipios.items() for fecha in fs]
    locales, d = construir_locales("ext", filas, anio, datos_actuales)
    diag.update(d)
    diag.update({
        "resoluciones": por_doc,
        "municipios_leidos": len(municipios),
        "no_reconocidos_en_el_pdf": no_casados[:40],
        "total_no_reconocidos": len(no_casados),
        "ejemplo": {k: locales.get(f"ext|{k}") for k in ("Badajoz", "Cáceres", "Mérida", "Plasencia")},
    })
    return {"local": locales} if locales else None
