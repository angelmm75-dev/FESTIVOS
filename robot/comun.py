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


def nombre_limpio(texto):
    t = str(texto or "").strip()
    if not t or t.lower().startswith(("fiesta local", "festivo local", "festiu local", "local", "prueba")):
        return "Fiesta local"
    return t[:1].upper() + t[1:]
