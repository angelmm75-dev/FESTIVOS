"""Piezas comunes para los lectores de fiestas locales."""
from municipios import buscar, indice_por_provincia, normalizar


def construir_locales(codigo, filas, anio, datos_actuales):
    """filas: lista de (provincia o None, municipio, 'AAAA-MM-DD', nombre_de_la_fiesta).

    Devuelve (locales, diagnostico). Casa los nombres con los de la app, quita duplicados,
    conserva nombres mejores que ya tuviéramos y aparta municipios con datos raros."""
    idx = indice_por_provincia(codigo)
    todos = {}
    for prov_idx in idx.values():
        todos.update(prov_idx)
    previos = (datos_actuales or {}).get("local", {})
    por_muni, sin_casar = {}, set()
    for prov, muni, fecha, nombre in filas:
        if not fecha or not fecha.startswith(str(anio)):
            continue
        if prov:
            app = buscar(idx.get(normalizar(prov), {}), muni)
        else:
            app = buscar(todos, muni)
        if not app:
            sin_casar.add(muni)
            continue
        dias = por_muni.setdefault(f"{codigo}|{app}", {})
        if fecha not in dias or dias[fecha] == "Fiesta local":
            dias[fecha] = nombre or "Fiesta local"

    locales, raros = {}, []
    for clave, dias in por_muni.items():
        if len(dias) > 2:  # la ley permite como mucho 2: si vienen más, no nos fiamos
            raros.append(f"{clave.split('|')[1]}: {len(dias)} días")
            continue
        viejos = {x["d"]: x for x in previos.get(clave, [])}
        lista = []
        for fecha, nombre in sorted(dias.items()):
            v = viejos.get(fecha)
            if v and nombre == "Fiesta local":
                nombre = v.get("n", nombre)
            lista.append({"d": fecha, "n": nombre, "p": 1})
        otros = [x for x in previos.get(clave, []) if not x["d"].startswith(str(anio))]
        locales[clave] = sorted(otros + lista, key=lambda x: x["d"])

    diag = {"anio": anio, "municipios_encontrados": len(locales),
            "sin_casar": sorted(sin_casar)[:40], "total_sin_casar": len(sin_casar),
            "apartados_por_datos_raros": raros[:40]}
    return locales, diag


_MINUSC = {"de", "del", "la", "las", "el", "los", "y", "e", "a", "en", "o", "i", "d", "l"}


def nombre_limpio(texto):
    t = " ".join(str(texto or "").split())
    if not t or t.lower().startswith(("fiesta local", "festivo local", "festiu local", "local", "prueba")):
        return "Fiesta local"
    if t.isupper():  # «SAN PEDRO REGALADO» -> «San Pedro Regalado»
        palabras = t.lower().split(" ")
        t = " ".join(w if (i and w in _MINUSC) else w[:1].upper() + w[1:] for i, w in enumerate(palabras))
    return t[:1].upper() + t[1:]


# ---------------------------------------------------------------------------
# Lectores «genéricos» para datos abiertos con columnas de nombre variable
# ---------------------------------------------------------------------------
import csv
import io
import json
import re
import urllib.error
import urllib.request

AGENTE = "robot-festivos (github.com/angelmm75-dev/FESTIVOS)"


def bajar_bytes(url, intentos=3):
    """Descarga un archivo. Si la web corta la conexión, tarda demasiado o da un error de su lado
    (5xx), espera y lo vuelve a intentar (15 s y luego 45 s) antes de darse por vencido."""
    import http.client
    import time
    pet = urllib.request.Request(url, headers={"User-Agent": AGENTE})
    for intento in range(1, intentos + 1):
        try:
            with urllib.request.urlopen(pet, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code < 500 or intento == intentos:
                raise RuntimeError(f"HTTP {e.code} en {url}") from e
        except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
            if intento == intentos:
                motivo = getattr(e, "reason", e)
                raise RuntimeError(f"sin conexión con {url} tras {intentos} intentos: {motivo}") from e
        time.sleep(15 * 3 ** (intento - 1))


def bajar_texto(url, intentos=3):
    crudo = bajar_bytes(url, intentos)
    for cod in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return crudo.decode(cod)
        except UnicodeDecodeError:
            continue


def filas_de(texto):
    """Convierte JSON (lista o lista dentro de un objeto) o CSV en una lista de diccionarios."""
    t = texto.strip()
    if t[:1] in "[{":
        obj = json.loads(t)

        def buscar_lista(o):
            if isinstance(o, list) and o and isinstance(o[0], dict):
                return o
            if isinstance(o, dict):
                for v in o.values():
                    r = buscar_lista(v)
                    if r:
                        return r
            if isinstance(o, list):
                for v in o:
                    r = buscar_lista(v)
                    if r:
                        return r
            return None
        return buscar_lista(obj) or []
    primera = t.splitlines()[0] if t else ""
    sep = max((";", ",", "\t", "|"), key=primera.count)
    return [dict(f) for f in csv.DictReader(io.StringIO(t), delimiter=sep)]


_RE_FECHA = [
    (re.compile(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})"), (1, 2, 3)),
    (re.compile(r"^(\d{1,2})[-/](\d{1,2})[-/](\d{4})"), (3, 2, 1)),
    (re.compile(r"^(\d{4})(\d{2})(\d{2})$"), (1, 2, 3)),
]


def fecha_iso(valor):
    t = str(valor or "").strip()
    for rx, (a, m, d) in _RE_FECHA:
        g = rx.match(t)
        if g:
            return f"{g.group(a)}-{int(g.group(m)):02d}-{int(g.group(d)):02d}"
    return None


def adivinar_campos(filas):
    """Descubre qué columna es la fecha, el municipio, la provincia, el nombre y el tipo."""
    if not filas:
        return {}
    claves = list(filas[0].keys())
    muestra = filas[: min(len(filas), 200)]

    def primera(patrones, excluir=()):
        for p in patrones:
            for k in claves:
                if k in excluir:
                    continue
                if re.search(p, k, re.I):
                    return k
        return None

    fecha = None
    for k in claves:
        if sum(1 for f in muestra if fecha_iso(f.get(k))) > len(muestra) * 0.8:
            fecha = k
            break
    campos = {"fecha": fecha}
    campos["municipio"] = primera([r"municip", r"concejo", r"localidad", r"ayuntamiento", r"^nombre_?entidad", r"poblaci", r"entidad"], (fecha,))
    campos["provincia"] = primera([r"provinc"], (fecha, campos["municipio"]))
    campos["tipo"] = primera([r"^tipo", r"ambito", r"ámbito", r"clase", r"caracter", r"carácter"], (fecha, campos["municipio"], campos["provincia"]))
    campos["nombre"] = primera([r"descrip", r"festividad", r"^fiesta", r"denomin", r"nombre_?fiesta", r"motivo", r"celebr", r"festiv", r"^nombre"],
                               (fecha, campos["municipio"], campos["provincia"], campos["tipo"]))
    return campos
