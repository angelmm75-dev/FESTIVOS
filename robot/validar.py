"""Control de seguridad: comprueba que festivos.json tiene sentido antes de publicarlo."""
import datetime

CODIGOS_CC = {"and", "arg", "ast", "bal", "can", "cnt", "cyl", "clm", "cat", "ceu",
              "mad", "val", "ext", "gal", "rio", "mel", "nav", "pva", "mur"}


def _fecha_ok(txt, errores, donde):
    try:
        f = datetime.date.fromisoformat(txt)
    except (TypeError, ValueError):
        errores.append(f"{donde}: fecha imposible «{txt}»")
        return None
    hoy = datetime.date.today()
    if not (hoy.year - 1 <= f.year <= hoy.year + 2):
        errores.append(f"{donde}: fecha fuera de rango «{txt}»")
        return None
    return f


def _por_anio(lista):
    cuenta = {}
    for f in lista:
        if f:
            cuenta[f.year] = cuenta.get(f.year, 0) + 1
    return cuenta


def validar(datos, anterior=None):
    """Devuelve la lista de errores. Lista vacia = los datos son buenos."""
    errores = []
    if not isinstance(datos, dict):
        return ["el archivo no tiene el formato esperado"]

    # Festivos nacionales
    nat = datos.get("nat")
    if not isinstance(nat, list) or not nat:
        errores.append("faltan los festivos nacionales")
        nat = []
    fechas = []
    for i, par in enumerate(nat):
        if not (isinstance(par, list) and len(par) == 2 and str(par[1]).strip()):
            errores.append(f"nacional nº {i + 1}: sin fecha o sin nombre")
            continue
        fechas.append(_fecha_ok(par[0], errores, f"nacional «{par[1]}»"))
    vistos = [f for f in fechas if f]
    if len(vistos) != len(set(vistos)):
        errores.append("hay festivos nacionales repetidos")
    for anio, n in _por_anio(fechas).items():
        # El último año puede venir incompleto si solo quedan unos dias (p. ej. diciembre).
        if n > 14:
            errores.append(f"demasiados festivos nacionales en {anio}: {n}")

    # Festivos autonomicos
    cc = datos.get("cc")
    if not isinstance(cc, dict):
        errores.append("faltan los festivos de las comunidades")
        cc = {}
    for codigo, info in cc.items():
        if codigo not in CODIGOS_CC:
            errores.append(f"comunidad desconocida «{codigo}»")
            continue
        lista = info.get("f") if isinstance(info, dict) else None
        if not isinstance(lista, list):
            errores.append(f"{codigo}: formato incorrecto")
            continue
        fechas = []
        for par in lista:
            if not (isinstance(par, list) and len(par) == 2 and str(par[1]).strip()):
                errores.append(f"{codigo}: festivo sin fecha o sin nombre")
                continue
            fechas.append(_fecha_ok(par[0], errores, f"{codigo} «{par[1]}»"))
        for anio, n in _por_anio(fechas).items():
            if n > 6:
                errores.append(f"{codigo}: demasiados festivos autonómicos en {anio}: {n}")

    # Festivos locales: como mucho 2 por municipio y año (Estatuto de los Trabajadores, art. 37.2)
    local = datos.get("local", {})
    if not isinstance(local, dict):
        errores.append("los festivos locales no tienen el formato esperado")
        local = {}
    for clave, lista in local.items():
        partes = clave.split("|")
        if len(partes) != 2 or partes[0] not in CODIGOS_CC or not partes[1].strip():
            errores.append(f"municipio mal escrito «{clave}»")
            continue
        if not isinstance(lista, list) or not lista:
            errores.append(f"{partes[1]}: municipio sin festivos")
            continue
        fechas = []
        for item in lista:
            if not (isinstance(item, dict) and str(item.get("n", "")).strip()):
                errores.append(f"{partes[1]}: festivo sin nombre")
                continue
            fechas.append(_fecha_ok(item.get("d"), errores, f"{partes[1]} «{item.get('n')}»"))
        for anio, n in _por_anio(fechas).items():
            if n > 2:
                errores.append(f"{partes[1]}: más de 2 festivos locales en {anio}")

    # Que no desaparezcan datos de golpe respecto a la version anterior
    if anterior:
        antes = len(anterior.get("local", {}))
        ahora = len(local)
        if antes >= 10 and ahora < antes * 0.7:
            errores.append(f"desaparecen demasiados municipios: había {antes} y quedarían {ahora}")
        antes_cc = set(anterior.get("cc", {}))
        faltan = antes_cc - set(cc)
        if faltan:
            errores.append("desaparecen comunidades: " + ", ".join(sorted(faltan)))

    return errores
