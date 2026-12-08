"""Lector genérico para comunidades que publican un archivo de datos abiertos con las fiestas locales."""
from comun import adivinar_campos, bajar_texto, construir_locales, fecha_iso, filas_de, nombre_limpio
from municipios import normalizar


def leer_generico(codigo, urls, anio, datos_actuales, es_local=None, ejemplo=None, provincia_fija=None):
    """urls: lista de direcciones a probar en orden (la primera que funcione).
    es_local(fila, campos) -> bool: para quedarse solo con las fiestas locales."""
    texto, intentos = None, []
    for u in urls:
        try:
            texto = bajar_texto(u)
            intentos.append(f"OK {u}")
            break
        except Exception as e:  # noqa: BLE001
            intentos.append(f"{type(e).__name__} {getattr(e, 'code', '')} {u}")
    brutas = filas_de(texto) if texto else []
    campos = adivinar_campos(brutas)
    # Si hay código INE, se descartan los nombres que aparecen con códigos distintos
    # (pedanías que se llaman igual que otro municipio): mejor no poner nada que poner algo mal.
    ambiguos = set()
    if campos.get("municipio") and brutas and "ine" in brutas[0]:
        codigos = {}
        for f in brutas:
            clave = (normalizar(str(f.get(campos.get("provincia") or "", ""))), normalizar(str(f.get(campos["municipio"]) or "")))
            codigos.setdefault(clave, set()).add(str(f.get("ine")))
        ambiguos = {k for k, v in codigos.items() if len(v) > 1}
        brutas = [f for f in brutas if (normalizar(str(f.get(campos.get("provincia") or "", ""))), normalizar(str(f.get(campos["municipio"]) or ""))) not in ambiguos]
    filas = []
    if campos.get("fecha") and campos.get("municipio"):
        for f in brutas:
            if es_local and not es_local(f, campos):
                continue
            filas.append((
                provincia_fija or (f.get(campos["provincia"]) if campos.get("provincia") else None),
                str(f.get(campos["municipio"]) or "").strip(),
                fecha_iso(f.get(campos["fecha"])),
                nombre_limpio(f.get(campos["nombre"])) if campos.get("nombre") else "Fiesta local",
            ))
    locales, diag = construir_locales(codigo, filas, anio, datos_actuales)
    diag.update({"nombres_ambiguos": len(ambiguos), "descarga": intentos, "campos": campos, "filas_brutas": len(brutas),
                 "ejemplo_fila": brutas[:2], "ejemplo": {k: locales.get(f"{codigo}|{k}") for k in (ejemplo or [])}})
    return ({"local": locales} if locales else None), diag


def tipo_contiene(*palabras):
    """Filtro: la columna «tipo» contiene alguna de estas palabras (o no hay columna tipo)."""
    def f(fila, campos):
        if not campos.get("tipo"):
            return True
        t = normalizar(str(fila.get(campos["tipo"]) or ""))
        return any(p in t for p in palabras)
    return f
