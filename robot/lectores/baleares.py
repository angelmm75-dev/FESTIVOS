"""Fiestas locales de las Illes Balears, desde el calendario laboral del Govern (caib.es).

Cómo las encuentra: la Conselleria de Trabajo publica cada año en el BOIB el calendario laboral
general y local, y lo tiene en su web ya con todas las modificaciones aplicadas, en tablas por
isla. El robot lee esa página (la dirección de cada año está en robot/baleares_resoluciones.json).

Cada municipio es una fila de la tabla. Si alguna parte del municipio tiene fiestas distintas,
vienen debajo, una por párrafo, y el robot se queda con las del pueblo principal:
    Calvià              | 24 de junio: San Juan / 16 de julio: Virgen del Carmen
      Es Capdellà       | 20 de enero: San Sebastián / 16 de julio: Virgen del Carmen
"""
import html
import json
import os
import re

from comun import bajar_texto, construir_locales
from lectores.galicia import _fiestas, _RX_FECHA
from municipios import buscar, indice_por_provincia, normalizar

LISTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "baleares_resoluciones.json")


# Nombres o erratas de la web que no casan solos con los de la app
OTROS_NOMBRES = {"ibiza": "Eivissa", "sant antoni de portamany": "Sant Antoni de Portmany",
                 "san juan de labritja": "Sant Joan de Labritja", "san antonio abad": "Sant Antoni de Portmany"}


def _parrafos(celda):
    """Textos de cada <p> de una celda (los <br> se quedan como saltos de línea)."""
    trozos = re.findall(r"<p\b[^>]*>(.*?)</p>", celda, re.S | re.I) or [celda]
    salida = []
    for t in trozos:
        t = re.sub(r"(?i)<br\s*/?>", "\n", t)
        t = html.unescape(re.sub(r"<[^>]+>", "", t)).replace("\xa0", " ")
        salida.append("\n".join(" ".join(l.split()) for l in t.splitlines() if l.strip()))
    return salida


def lista_municipios(pagina, anio):
    todos = {}
    for prov in indice_por_provincia("bal").values():
        todos.update(prov)
    salida, sin_casar = {}, []
    for fila in re.findall(r"<tr\b.*?</tr>", pagina, re.S | re.I):
        celdas = re.findall(r"<td\b[^>]*>(.*?)</td>", fila, re.S | re.I)
        if len(celdas) < 2:
            continue
        nombre = re.search(r"<strong>(.*?)</strong>", celdas[0], re.S | re.I)
        if nombre:
            muni = " ".join(html.unescape(re.sub(r"<[^>]+>", "", nombre.group(1))).split())
        else:  # alguna fila viene sin negrita: el nombre es el primer párrafo
            muni = next((p for p in _parrafos(celdas[0]) if p), "")
        muni = OTROS_NOMBRES.get(normalizar(muni), muni)
        if re.search(r"\d", muni):
            continue
        app = buscar(todos, muni)
        if not app:
            sin_casar.append(muni)
            continue
        lugares = [p for p in _parrafos(celdas[0])[1:] if p]  # pueblos del municipio, si los hay
        der = [p for p in _parrafos(celdas[1]) if _RX_FECHA.search(p)]
        if not der:
            continue
        if lugares and len(lugares) == len(der):
            # Fiestas del pueblo principal (el que se llama igual que el municipio, o el primero)
            k = next((i for i, l in enumerate(lugares) if normalizar(l) == normalizar(muni)), 0)
            texto = der[k]
        else:
            texto = "\n".join(der)
        fiestas = []
        for linea in texto.splitlines():
            fiestas += _fiestas(linea, anio)
        salida[app] = fiestas
    return salida, sin_casar


def leer(anio, datos_actuales=None):
    diag = {"anio": anio}
    leer.diagnostico = diag
    try:
        with open(LISTA, encoding="utf-8") as f:
            url = json.load(f).get(str(anio))
    except FileNotFoundError:
        url = None
    if not url:
        diag["aviso"] = f"No hay página guardada para {anio} en baleares_resoluciones.json"
        return None
    pagina = bajar_texto(url)
    if f"{anio}" not in pagina[:3000]:
        diag["aviso"] = f"La página {url} no parece del año {anio}"
        return None
    municipios, sin_casar = lista_municipios(pagina, anio)
    filas = [(None, muni, fecha, nombre) for muni, fs in municipios.items() for fecha, nombre in fs]
    locales, d = construir_locales("bal", filas, anio, datos_actuales)
    diag.update(d)
    diag.update({
        "pagina": url,
        "municipios_leidos": len(municipios),
        "no_reconocidos": sin_casar[:20],
        "municipios_sin_datos": sorted({a for p in indice_por_provincia("bal").values() for a in p.values()} - set(municipios)),
        "ejemplo": {k: locales.get(f"bal|{k}") for k in ("Palma", "Calvià", "Eivissa", "Maó")},
        "filas_formentera": [re.sub(r"\s+", " ", f)[:500] for f in re.findall(r"<tr\b.*?</tr>", pagina, re.S | re.I) if "ormentera" in f][:3],
    })
    return {"local": locales} if locales else None
