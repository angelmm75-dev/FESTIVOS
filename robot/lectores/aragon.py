"""Fiestas locales de Aragón, desde el BOA (Boletín Oficial de Aragón).

Cómo las encuentra: el Gobierno de Aragón publica cada año en el BOA una resolución con las
fiestas locales de los municipios de Huesca, Teruel y Zaragoza (y a veces, meses después, una
«complementaria» con los que faltaban o cambian). El robot busca los enlaces solo en la página
de calendario laboral de aragon.es y, por si esa página cambia, tiene una copia de seguridad en
robot/aragon_resoluciones.json.

Cada municipio viene así (el nombre de la fiesta va en una frase aparte):
    Zaragoza. 29 de enero y 5 de marzo. San Valero y Cincomarzada.
    Calatayud. 7 de septiembre y 8 de septiembre. Virgen de la Peña.
    Teruel. 30 de marzo y 12 de julio.
"""
import html
import io
import json
import os
import re

from comun import bajar_bytes, bajar_texto, construir_locales, nombre_limpio
from municipios import buscar, indice_por_provincia, normalizar

PAGINA = "https://www.aragon.es/trabajo-y-relaciones-laborales/calendario-laboral"
LISTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "aragon_resoluciones.json")
MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
         "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
_MES = "(" + "|".join(MESES) + ")"
# «29 de enero», «8 y 9 de septiembre», «7 de septiembre y 8 de septiembre»
_RX_FECHA = re.compile(r"\b(\d{1,2})(?:\s*y\s*(\d{1,2}))?\s+de\s+" + _MES + r"\b", re.I)
_RX_PROV = re.compile(r"(?:Relaci[oó]n de d[ií]as festivos[^.]{0,120}?)?provincia\s+de\s+(Huesca|Teruel|Zaragoza)", re.I)
# Cabeceras y pies del BOA, y el código vertical del margen
_RX_RUIDO = re.compile(r"bolet[ií]n oficial de arag[oó]n|n[uú]mero \d+\s*$|^\s*n[uú]m\.\s*\d|^csv|^\d{1,2}/\d{1,2}/\d{4}|^\d{3,6}$", re.I)


# Nombres que el BOA escribe de forma distinta a la app
ALIAS = {"blecua torres": "Blecua y Torres", "veracruz beranuy": "Beranuy",
         "villanueva de sijena": "Villanueva de Sigena"}


def _parecidos(sin_casar, municipios, idx):
    """Municipios de la app sin fechas que quizá estén en el PDF con otro nombre (para revisarlos a mano)."""
    salida = []
    for prov, nombres in idx.items():
        con_fechas = {app for (p, app) in municipios if normalizar(p) == prov}
        for app in sorted(set(nombres.values()) - con_fechas):
            palabras = {w for w in normalizar(app).split() if len(w) > 4 and w != prov}
            for x in sin_casar:
                if f"({prov})" in normalizar(x).replace(prov, f"({prov})") and palabras & set(normalizar(x).split()):
                    salida.append(f"{app} ~ {x}")
    return salida


def _descubrir(anio):
    """Busca en aragon.es los enlaces del BOA de las fiestas locales de ese año."""
    try:
        pagina = bajar_texto(PAGINA)
    except Exception as e:  # noqa: BLE001
        return [], f"no se pudo abrir {PAGINA}: {e}"
    principales, complementarias = [], []
    for href, texto in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', pagina, re.S | re.I):
        texto = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", texto)).split())
        if "fiestas locales" not in texto.lower() or f"año {anio}" not in texto.lower():
            continue
        if "boa.aragon.es" not in href and "MLKOB" not in href:
            continue
        url = html.unescape(href)
        (complementarias if "complementari" in texto.lower() else principales).append(url)
    return principales + complementarias, None


def _bajar_pdf(url):
    crudo = bajar_bytes(url)
    if crudo[:5] != b"%PDF-":
        raise RuntimeError(f"{url} no es un PDF")
    return crudo


def texto_pdf(crudo):
    from pypdf import PdfReader  # se instala en el paso del robot de GitHub
    return "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(crudo)).pages)


def _limpiar(texto):
    """Quita cabeceras, pies y el código vertical, y lo junta todo en una sola línea por provincia."""
    lineas = []
    for l in texto.splitlines():
        l = " ".join(l.split())
        if not l or _RX_RUIDO.search(l) or len(l) <= 3:
            continue
        lineas.append(l)
    return " ".join(lineas)


def _fechas(trozo, anio):
    salida = []
    for f in _RX_FECHA.finditer(trozo):
        mes = MESES[f.group(3).lower()]
        salida += [f"{anio}-{mes:02d}-{int(d):02d}" for d in (f.group(1), f.group(2)) if d]
    return salida


def _nombres(frase, cuantas):
    """«San Valero y Cincomarzada» con 2 fechas -> ['San Valero', 'Cincomarzada'];
    si no cuadra, el mismo nombre para todas («Virgen de la Peña»)."""
    frase = frase.strip(" .;,")
    if not frase:
        return ["Fiesta local"] * cuantas
    partes = [p.strip(" .;,") for p in re.split(r"\s+y\s+", frase)]
    if cuantas > 1 and len(partes) == cuantas and all(partes):
        return [nombre_limpio(p) for p in partes]
    return [nombre_limpio(frase)] * cuantas


def lista_municipios(texto, anio):
    """Devuelve {(provincia, municipio_app): [(fecha, nombre), ...]} y la lista de los no casados."""
    idx = indice_por_provincia("arg")
    # Erratas del BOA: falta el punto al final de una entrada o el espacio tras el nombre
    texto = re.sub(r"([^.\s])[ \t]*\n(\s*[-–•] )", r"\1.\n\2", texto)
    texto = re.sub(r"(?<=[a-záéíóúñ)])\.(?=\d{1,2}\s)", ". ", texto)
    texto = _limpiar(texto)
    # Trozos por provincia
    marcas = list(_RX_PROV.finditer(texto))
    salida, sin_casar = {}, []
    for k, m in enumerate(marcas):
        prov = m.group(1).capitalize()
        bloque = texto[m.end(): marcas[k + 1].start() if k + 1 < len(marcas) else len(texto)]
        bloque = re.sub(r"^[^.]*\.", "", bloque, count=1)  # resto de la cabecera («... para el año 2027.»)
        pidx = idx.get(normalizar(prov), {})
        # Cada entrada empieza por «Nombre. » seguido de un número (la primera fecha)
        inicios = [x for x in re.finditer(r"(?:(?<=\. )|^)\s*([^.]{2,70}?)\.\s+(?=\d{1,2}\s*(?:y\s*\d{1,2}\s*)?de\s)", bloque)]
        for j, e in enumerate(inicios):
            nombre = e.group(1).strip(" -–—•")
            cuerpo = bloque[e.end(): inicios[j + 1].start() if j + 1 < len(inicios) else len(bloque)]
            # cuerpo: «29 de enero y 5 de marzo. San Valero y Cincomarzada. »
            partes = (cuerpo.strip() + " ").split(". ")
            fechas = _fechas(partes[0], anio)
            if not fechas:
                sin_casar.append(f"{nombre} ({prov}): sin fechas")
                continue
            # «Almunia de Doña Godina (La)» o «Almunia de Doña Godina, La» -> «La Almunia de Doña Godina»
            nombre = re.sub(r"^(.*?)\s*(?:\((La|El|Los|Las)\)|,\s*(La|El|Los|Las))$",
                            lambda m: f"{m.group(2) or m.group(3)} {m.group(1)}", nombre)
            app = ALIAS.get(normalizar(nombre)) or buscar(pidx, nombre)
            if not app:
                sin_casar.append(f"{nombre} ({prov})")
                continue
            noms = _nombres(partes[1] if len(partes) > 1 else "", len(fechas))
            salida[(prov, app)] = list(zip(fechas, noms))
    return salida, sin_casar


def leer(anio, datos_actuales=None):
    diag = {"anio": anio}
    leer.diagnostico = diag
    urls, aviso = _descubrir(anio)
    if aviso:
        diag["aviso_pagina"] = aviso
    try:
        with open(LISTA, encoding="utf-8") as f:
            guardadas = json.load(f).get(str(anio)) or []
    except FileNotFoundError:
        guardadas = []
    diag["encontradas_en_aragon_es"] = urls
    # Las guardadas que no haya encontrado en la página, también (sin repetir)
    claves = {re.sub(r".*MLKOB=", "", u) for u in urls}
    urls = urls + [u for u in guardadas if re.sub(r".*MLKOB=", "", u) not in claves]
    if not urls:
        diag["aviso"] = f"Todavía no hay resolución de fiestas locales de {anio}"
        return None
    municipios, sin_casar, por_doc = {}, [], []
    for url in urls:  # las complementarias van detrás y mandan sobre lo anterior
        texto = texto_pdf(_bajar_pdf(url))
        parte, sc = lista_municipios(texto, anio)
        por_doc.append(f"{url}: {len(parte)} municipios")
        municipios.update(parte)
        sin_casar += sc
    filas = [(prov, muni, fecha, nombre) for (prov, muni), fs in municipios.items() for fecha, nombre in fs]
    locales, d = construir_locales("arg", filas, anio, datos_actuales)
    diag.update(d)
    diag.update({
        "resoluciones": por_doc,
        "municipios_leidos": len(municipios),
        "quiza_con_otro_nombre": _parecidos(sin_casar, municipios, indice_por_provincia("arg")),
        "no_reconocidos_en_el_pdf": sin_casar[:30],
        "ejemplo": {k: locales.get(f"arg|{k}") for k in ("Zaragoza", "Huesca", "Teruel", "Calatayud")},
    })
    return {"local": locales} if locales else None
