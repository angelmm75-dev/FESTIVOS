"""Fiestas locales de Cantabria, desde el BOC (Boletín Oficial de Cantabria).

Cada noviembre sale el calendario del año siguiente. La web del BOC no responde al robot, así que
el PDF se descarga a mano una vez al año y se guarda como robot/boletines/cantabria_AAAA.pdf.

La tabla sale del PDF por columnas, un bloque por ayuntamiento:
    AMPUERO / NATIVIDAD DE NTRA SRA, VIRGEN NIÑA DE AMPUERO / SAN MATEO / 08 / 21 / SEPTIEMBRE / SEPTIEMBRE
"""
import os
import re

from comun import construir_locales, nombre_limpio
from lectores._boletin import CARPETA, MESES, texto_de
from municipios import indice_por_provincia, normalizar

# Nombres que el BOC escribe de forma distinta a la app
ALIAS = {"hdad campoo de suso": "Hermandad de Campoo de Suso", "arenas iguna": "Arenas de Iguña",
         "tresviso la villa de": "Tresviso", "rozas de valdearroyo": "Las Rozas de Valdearroyo"}


def _mes(linea):
    """Número del mes, aunque el boletín traiga erratas («SEPTEIMBRE», «SSEPTIEMBRE»)."""
    n = normalizar(linea)
    if re.fullmatch(r"s+ept[ei]+mbre", n):
        n = "septiembre"
    return MESES.get(n)


def bloques(texto):
    """[(líneas de texto, [días], [meses])], uno por ayuntamiento."""
    salida, textos, dias, meses = [], [], [], []
    for linea in texto.splitlines():
        linea = " ".join(linea.split())
        if not linea:
            continue
        if linea.startswith("AYUNTAMIENTO FESTIVIDAD") or linea.startswith("Boletín Oficial de Cantabria"):
            if dias:
                salida.append((textos, dias, meses))
            textos, dias, meses = [], [], []
        elif re.fullmatch(r"\d{1,2}", linea):
            dias.append(int(linea))
        elif dias and _mes(linea):
            meses.append(_mes(linea))
        else:
            if meses:
                salida.append((textos, dias, meses))
                textos, dias, meses = [], [], []
            textos.append(linea)
    if dias:
        salida.append((textos, dias, meses))
    return salida


def _separar(textos, idx):
    """Separa el nombre del ayuntamiento (el trozo inicial más largo que la app conoce) de las fiestas."""
    palabras = [(w, i) for i, t in enumerate(textos) for w in t.split()]
    for n in range(min(len(palabras), 9), 0, -1):
        app = idx.get(normalizar(" ".join(w for w, _ in palabras[:n])))
        if app:
            ultima = palabras[n - 1][1]
            resto = " ".join(w for w, i in palabras[n:] if i == ultima)
            return app, ([resto] if resto else []) + textos[ultima + 1:]
    return None, textos


def leer(anio, datos_actuales=None):
    diag = {"anio": anio}
    leer.diagnostico = diag
    archivo = f"cantabria_{anio}.pdf"
    if not os.path.exists(os.path.join(CARPETA, archivo)):
        diag["aviso"] = f"No está {archivo} en robot/boletines/"
        return None
    texto = texto_de(archivo)
    if not re.search(rf"para el año\s+{anio}\b", texto):
        raise RuntimeError(f"{archivo} no parece ser el calendario de {anio}")
    texto = texto.split("FIESTAS LOCALES", 1)[1]
    idx = indice_por_provincia("cnt")["cantabria"]
    idx = {**idx, **ALIAS}
    filas, sin, raros = [], [], []
    for textos, dias, meses in bloques(texto):
        app, fiestas = _separar(textos, idx)
        if not app:
            sin.append(" ".join(textos))
            continue
        if len(dias) != len(meses):
            raros.append(app)
            continue
        # Solo se ponen nombres si hay uno por fecha: una fiesta partida en varias líneas sería dudosa
        nombres = [nombre_limpio(x) if len(x) > 2 else "Fiesta local" for x in fiestas]
        if len(nombres) != len(dias):
            nombres = ["Fiesta local"] * len(dias)
        for d, m, n in zip(dias, meses, nombres):
            filas.append(("Cantabria", app, f"{anio}-{m:02d}-{d:02d}", n))
    locales, d = construir_locales("cnt", filas, anio, datos_actuales)
    diag.update(d)
    diag.update({"no_reconocidos": sin, "dias_y_meses_no_cuadran": raros,
                 "ejemplo": {k: locales.get(f"cnt|{k}") for k in ("Santander", "Torrelavega")}})
    return {"local": locales} if locales else None
