"""Lista de municipios tal como los escribe la app (se lee de index.html)."""
import json
import os
import re
import unicodedata

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def municipios_app():
    """Devuelve {codigo_comunidad: {provincia: [municipios]}} sacado de index.html."""
    with open(os.path.join(RAIZ, "index.html"), encoding="utf-8") as f:
        texto = f.read()
    m = re.search(r"const PV=(\{.*?\});\n", texto)
    if not m:
        raise RuntimeError("no encuentro la lista de municipios en index.html")
    return json.loads(m.group(1))


def normalizar(nombre):
    """Convierte «PALACIOS Y VILLAFRANCA (LOS)» y «Los Palacios y Villafranca» en lo mismo."""
    n = nombre.strip()
    m = re.match(r"^(.*?)\s*\((el|la|los|las|l')\)$", n, re.I)
    if m:
        n = f"{m.group(2)} {m.group(1)}"
    n = unicodedata.normalize("NFKD", n)
    n = "".join(c for c in n if not unicodedata.combining(c))
    n = re.sub(r"[^a-z0-9]+", " ", n.lower()).strip()
    return n


def indice(codigo):
    """{nombre_normalizado: (provincia, nombre_en_la_app)} de una comunidad."""
    salida = {}
    for prov, lista in municipios_app().get(codigo, {}).items():
        for nombre in lista:
            salida[(normalizar(prov), normalizar(nombre))] = nombre
            salida.setdefault(("*", normalizar(nombre)), nombre)
    return salida
