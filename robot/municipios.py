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
    # «PALACIOS (LOS)» o «Canonja, la» -> «Los Palacios», «la Canonja»
    m = re.match(r"^(.*?)\s*(?:\((el|la|los|las|l'|els|les|es|o|a|os|as)\)|,\s*(el|la|los|las|l'|els|les|es|o|a|os|as))$", n, re.I)
    if m:
        n = f"{m.group(2) or m.group(3)} {m.group(1)}"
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


# Nombres oficiales que la app escribe de forma muy distinta
ALIAS = {
    "castell platja d aro": "Castell d'Aro, Platja d'Aro i s'Agaró",
    "sopelana": "Sopela",
    "moraleja de en medio": "Moraleja de Enmedio",
}

_ARTICULOS = {"el", "la", "los", "las", "villa", "de", "del"}


def _palabras(n):
    return [w for w in n.split() if w not in _ARTICULOS]


def buscar(idx_prov, nombre):
    """Busca un municipio aunque la Junta y la app lo escriban algo distinto
    (p. ej. «LA VIÑUELA» / «Viñuela», «ALANÍS DE LA SIERRA» / «Alanís»).
    idx_prov: {nombre_normalizado: nombre_app} de una provincia. Solo acepta un candidato único."""
    n = normalizar(nombre)
    if n in idx_prov:
        return idx_prov[n]
    alias = ALIAS.get(n)
    if alias and normalizar(alias) in idx_prov:
        return idx_prov[normalizar(alias)]
    pn = _palabras(n)
    candidatos = []
    for clave, app in idx_prov.items():
        pc = _palabras(clave)
        corto, largo = (pc, pn) if len(pc) <= len(pn) else (pn, pc)
        if corto and largo[:len(corto)] == corto:
            candidatos.append(app)
    return candidatos[0] if len(candidatos) == 1 else None


def indice_por_provincia(codigo):
    """{provincia_normalizada: {municipio_normalizado: nombre_app}}"""
    salida = {}
    for prov, lista in municipios_app().get(codigo, {}).items():
        d = {normalizar(m): m for m in lista}
        # Nombres bilingües de la app («Arrasate/Mondragón»): también se buscan por cada parte
        partes = {}
        for m in lista:
            if "/" in m:
                for trozo in m.split("/"):
                    partes.setdefault(normalizar(trozo), []).append(m)
        for clave, apps in partes.items():
            if len(apps) == 1 and clave not in d:
                d[clave] = apps[0]
        salida[normalizar(prov)] = d
    return salida
