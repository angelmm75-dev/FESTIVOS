"""Piezas comunes para leer listas de fiestas locales de boletines provinciales (BOP).

Cada fuente puede ser una dirección (el robot descarga el PDF) o un archivo guardado en
robot/boletines/ (PDF o texto), para los boletines que no admiten robots.

Hay dos formas de lista:
  «dos_puntos»   LEÓN: Para todo el Municipio: 24 de junio, San Juan y 5 de octubre, San Froilán
                     La Uña: 9 de julio            (pedanía: no se usa, la app va por municipios)
                 Para todo el municipio: 26 de julio   (se suma al municipio anterior)
  «columnas»     ARÉVALO 9 de febrero y 7 de julio. NTRA. SRA. VIRGEN DE LAS ANGUSTIAS y ...
                 ZAMORA 17 de mayo La Hiniesta
                 29 de junio San Pedro             (segunda fecha, en la línea siguiente)
                 - SANTA ANA 27 y 28 de julio      (pedanía)
  «tabla»        Alarcón 20/01/2027 14/09/2027
                 Cuenca                            (municipio con pedanías en las líneas siguientes)
                 Nohales 17/04/2027 14/09/2027
  «tabla_nombres» ABADES 04.06.2027 Romería 10.08.2027 San Lorenzo
                   - CHATÚN 15.05.2027 Fiestas Locales 03.07.2027 Fiestas Locales   (pedanía)
                 RIAZA* 11.05.2026 San Gregorio ...   (fechas de otro año, sin comunicar: no se usan)
"""
import io
import os
import re

from comun import bajar_bytes, nombre_limpio
from municipios import buscar, normalizar

CARPETA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "boletines")
MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
         "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
_MES = "(?:" + "|".join(MESES) + ")"
_UNA = r"\d{1,2}\s+(?:de\s+)*" + _MES
FECHA = re.compile(r"\b(\d{1,2})(?:\s*y\s*(\d{1,2}))?\s+(?:de\s+)*(" + "|".join(MESES) + r")\b", re.I)
# «8 de diciembre, La Inmaculada. Se traslada al 9 de diciembre» -> vale el 9
_TRASLADO = re.compile(r"(" + _UNA + r")((?:(?!" + _UNA + r").)*?)\(?\s*se\s+traslada\s+al?\s+(?:\w+\s+)?(" + _UNA + r")\)?", re.I)
# Cabeceras y pies de página, y fechas con año (la del propio boletín)
_PIE = re.compile(r"(?i)^(c[oó]d\. validaci|verificaci[oó]n:|documento firmado|www\.|r-\d|bolet[ií]n oficial|n\.º |"
                  r"localidad (fiestas|d[ií]a)|bop$|n[uú]m\. \d|p[aá]g\. \d|bopso-)|" + _UNA + r"\s+de\s+20\d\d")
# «Matute de Almazán 24 y 27 de septiembre»: pedanía a la que le faltan los dos puntos
_PEDANIA_SUELTA = re.compile(r"^[A-ZÁÉÍÓÚÑ][a-záéíóúñü]+(?:\s+(?!y\b)[\wáéíóúñü]+)*\s+\d{1,2}\s+(?:y\s+\d{1,2}\s+)?de\s+" + _MES)
_ENTRADA = re.compile(r"^([^:\d]{2,70}?)\s*\.?\s*:\s*(.*)$")


def texto_de(fuente):
    """Texto de una dirección de internet o de un archivo de robot/boletines/."""
    if fuente.startswith("http"):
        crudo = bajar_bytes(fuente)
    else:
        with open(os.path.join(CARPETA, fuente), "rb") as f:
            crudo = f.read()
        if fuente.endswith(".txt"):
            return "\n".join(x for x in crudo.decode("utf-8").splitlines() if not x.startswith("#"))
    if crudo[:5] != b"%PDF-":
        raise RuntimeError(f"{fuente} no es un PDF")
    from pypdf import PdfReader  # se instala en el paso del robot de GitHub
    return "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(crudo)).pages)


def dias(texto, anio, con_nombres=True):
    """«24 de junio, San Juan y 5 de octubre, San Froilán» -> [(fecha, nombre), ...]"""
    t = _TRASLADO.sub(r"\3\2", texto)
    t = re.sub(r"\([^)]*\)", " ", t)  # «(por traslado del 17 de enero)»
    marcas, salida = list(FECHA.finditer(t)), []
    for i, m in enumerate(marcas):
        nombre = "Fiesta local"
        if con_nombres:
            n = t[m.end():marcas[i + 1].start() if i + 1 < len(marcas) else len(t)]
            n = " ".join(n.split()).strip(" ,.;:")
            n = re.sub(r"\s+y$", "", n).strip(" ,.;:")
            nombre = nombre_limpio(n) if 2 < len(n) <= 90 else nombre
        for d in (m.group(1), m.group(2)):
            if d:
                salida.append((f"{anio}-{MESES[m.group(3).lower()]:02d}-{int(d):02d}", nombre))
    return salida


def _exacto(idx, sin_espacios, nombre):
    n = normalizar(nombre.replace(", (", " ("))
    return idx.get(n) or sin_espacios.get(n.replace(" ", ""))


def _por_dos_puntos(lineas, casar):
    entradas, destino = [], None
    for linea in lineas:
        m = _ENTRADA.match(linea)
        if not m:
            if destino and _PEDANIA_SUELTA.match(linea):
                destino = ["", linea]
            elif destino:
                destino[1] += " " + linea
            continue
        nombre, resto = m.groups()
        if re.match(r"(?i)para tod[oa]", nombre):
            # De todo el municipio: se suma al último municipio, aunque antes vengan sus pedanías
            if entradas:
                destino = entradas[-1]
                destino[1] += " y " + resto
        elif nombre.isupper():
            destino = [nombre, resto]
            entradas.append(destino)
        else:
            destino = ["", resto]  # pedanía
    return [(n, casar(n), t) for n, t in entradas]


def _por_columnas(lineas, exacto, casar):
    entradas, destino = [], None
    for i, linea in enumerate(lineas):
        f = FECHA.search(linea)
        if not f:
            if destino:
                destino[2] += " " + linea
            continue
        antes = linea[:f.start()].strip(" ,")
        previa = lineas[i - 1] if i else ""
        if antes.startswith(("-", "–", "(")) or re.search(r"\s[-–]\s|\(anejo\)", antes, re.I) or \
                (previa.rstrip().endswith("-") and antes) or (antes and not FECHA.search(previa) and re.search(r"\s[-–](\s|$)", previa)):
            destino = ["", None, linea]  # pedanía
            continue
        muni, junto, pedania = exacto(antes) if antes else None, antes, False
        if not muni:
            for atras in (1, 2):  # nombre partido en dos o tres líneas
                if i - atras < 0 or FECHA.search(lineas[i - atras]):
                    break
                junto = f"{lineas[i - atras]} {junto}".strip()
                if re.search(r"\s[-–](\s|$)|^[-–]|\(anejo\)", junto, re.I):
                    pedania = True
                    break
                muni = exacto(junto)
                if muni:
                    break
        if pedania:
            destino = ["", None, linea]
            continue
        if not muni and antes and not re.match(r"[a-zñ,.(]", antes):
            muni = casar(antes)
            if not muni:  # nombre que la app no tiene
                destino = [antes, None, linea[f.start():]]
                entradas.append(destino)
                continue
        if muni:
            destino = [antes or junto, muni, linea[f.start():]]
            entradas.append(destino)
        elif destino:
            destino[2] += " " + linea
    return [tuple(x) for x in entradas]


_FILA = re.compile(r"^(.+?)\s+(\d\d/\d\d/\d{4})(?:\s+(\d\d/\d\d/\d{4}))?$")


def _de_tabla(lineas, exacto, anio):
    """Devuelve ({municipio: [(fecha, nombre)]}, [filas que no son municipios o traen otro año])."""
    salida, otras, cabecera, pedanias = {}, [], None, []

    def cerrar():
        # Municipio sin fila propia: solo vale si todas sus pedanías celebran los mismos días
        if cabecera and cabecera not in salida and pedanias and all(x == pedanias[0] for x in pedanias):
            salida[cabecera] = pedanias[0]

    for linea in lineas:
        m = _FILA.match(linea)
        app = exacto(m.group(1) if m else linea)
        if not m:
            cerrar()
            cabecera, pedanias = app, []
            if not app:
                otras.append(linea)
            continue
        fechas = []
        for f in m.groups()[1:]:
            if f:
                d, mes, a = f.split("/")
                fechas.append((f"{a}-{mes}-{d}", "Fiesta local"))
        if any(not f.startswith(str(anio)) for f, _ in fechas):
            otras.append(linea)  # errata del boletín (otro año): mejor no poner nada
        elif app:
            if app != cabecera:
                cerrar()
                cabecera, pedanias = None, []
            salida[app] = sorted(fechas)
        else:
            pedanias.append(sorted(fechas))
            otras.append(linea)
    cerrar()
    return salida, otras


_FECHA_PUNTOS = re.compile(r"(\d\d)\.(\d\d)\.(\d{4})")


def _de_tabla_con_nombres(lineas, casar, anio):
    """Filas «MUNICIPIO dd.mm.aaaa Fiesta dd.mm.aaaa Fiesta» -> ({municipio: [(fecha, nombre)]}, [descartadas])."""
    salida, otras = {}, []
    for linea in lineas:
        marcas = list(_FECHA_PUNTOS.finditer(linea))
        if not marcas or linea.startswith(("-", "–")):
            continue
        nombre = linea[:marcas[0].start()].strip(" *")
        if any(m.group(3) != str(anio) for m in marcas):
            otras.append(f"{nombre} (fechas de otro año)")
            continue
        for corto, largo in ((r"\bSTA\.", "SANTA"), (r"\bS\.", "SAN"), (r"\bM\.ª", "MARÍA"), (r"\bFDÑA\.", "FUENTIDUEÑA")):
            nombre = re.sub(corto, largo, nombre)
        app = casar(nombre)
        if not app:
            otras.append(nombre)
            continue
        fechas = []
        for i, m in enumerate(marcas):
            n = linea[m.end():marcas[i + 1].start() if i + 1 < len(marcas) else len(linea)].strip(" ,.")
            n = "Fiesta local" if re.fullmatch(r"(?i)fiestas? locale?s?", n) or len(n) < 3 else nombre_limpio(n)
            fechas.append((f"{m.group(3)}-{m.group(2)}-{m.group(1)}", n))
        salida[app] = fechas
    return salida, otras


def municipios_del_texto(texto, idx, formato, anio, con_nombres=True, desde=None, hasta=None,
                         solo_mayusculas=False):
    """idx: {nombre_normalizado: nombre_app} de la provincia.
    solo_mayusculas: los municipios van en mayúsculas y las pedanías no (Toledo).
    Devuelve ({nombre_app: [(fecha, nombre)]}, [nombres no reconocidos], [nombres aproximados])."""
    if desde:  # todo lo que va antes de esta frase son los considerandos de la resolución
        trozos = re.split(desde, texto, maxsplit=1)
        if len(trozos) < 2:
            raise RuntimeError(f"no encuentro «{desde}» en el boletín")
        texto = trozos[1]
    if hasta:
        texto = re.split(hasta, texto, maxsplit=1)[0]
    texto = re.sub(r"\b1 1 (de\s+" + _MES + ")", r"11 \1", texto)  # «1 1 de junio», mal separado en el PDF
    texto = re.sub(r"([A-ZÁÉÍÓÚÑa-záéíóúñ])(\d{1,2}\s+(?:y|de)\s)", r"\1 \2", texto)  # «GUAREÑA24 de junio»
    lineas = [" ".join(x.split()) for x in texto.replace("\xa0", " ").splitlines()]
    lineas = [x for x in lineas if x and not _PIE.search(x)]
    sin_espacios = {k.replace(" ", ""): v for k, v in idx.items()}
    aproximados = []

    def exacto(nombre):
        return _exacto(idx, sin_espacios, nombre)

    def casar(nombre):
        app = exacto(nombre)
        if not app:
            app = buscar(idx, nombre)
            if app:
                aproximados.append(f"{nombre} -> {app}")
        return app

    lineas = [re.sub(r"(?i)\bno comunicad[oa]\b", "", x).strip() for x in lineas]
    lineas = [x for x in lineas if x]
    if formato == "tabla_nombres":
        salida, otras = _de_tabla_con_nombres(lineas, casar, anio)
        return salida, otras, aproximados
    if formato == "tabla":
        salida, otras = _de_tabla(lineas, exacto, anio)
        return salida, otras, aproximados
    if solo_mayusculas:
        lineas = [x if not FECHA.search(x) or x[:FECHA.search(x).start()].isupper() else "- " + x for x in lineas]
    entradas = _por_dos_puntos(lineas, casar) if formato == "dos_puntos" else _por_columnas(lineas, exacto, casar)
    salida, sin = {}, []
    for nombre, app, t in entradas:
        fechas = dias(t, anio, con_nombres)
        if not app:
            sin.append(nombre)
        elif fechas:
            salida[app] = fechas
    return salida, sin, aproximados


def filas_de_provincias(codigo, por_provincia, anio):
    """por_provincia: {provincia: [{"fuente", "formato", "desde", "hasta", "nombres", "alias"}]}.
    Devuelve (filas para construir_locales, diagnóstico). Un boletín que falle no tumba a los demás."""
    from municipios import indice_por_provincia
    indices, filas, diag = indice_por_provincia(codigo), [], {}
    for provincia, fuentes in por_provincia.items():
        total = {}
        for f in fuentes:
            idx = dict(indices[normalizar(provincia)])
            idx.update(f.get("alias", {}))
            clave = f"{provincia}: {f['fuente'].rsplit('/', 1)[-1]}"
            try:
                nuevos, sin, aprox = municipios_del_texto(
                    texto_de(f["fuente"]), idx, f["formato"], anio, f.get("nombres", False), f.get("desde"), f.get("hasta"),
                    f.get("solo_mayusculas", False))
            except Exception as e:  # noqa: BLE001
                diag[clave] = f"ERROR: {e}"
                continue
            diag[clave] = {"municipios": len(nuevos), "sin_casar": sin[:60], "aproximados": aprox[:15]}
            for muni, fechas in nuevos.items():
                antes = total.get(muni, [])
                # Primero comunicó una sola fiesta y luego otra distinta: son las dos
                if len(antes) == 1 and len(fechas) == 1 and antes[0][0] != fechas[0][0]:
                    fechas = antes + fechas
                total[muni] = fechas
        filas += [(provincia, muni, fecha, nombre) for muni, fechas in total.items() for fecha, nombre in fechas]
    return filas, diag
