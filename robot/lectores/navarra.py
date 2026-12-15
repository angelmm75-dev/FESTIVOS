"""Fiestas locales de Navarra, desde el BON (Boletín Oficial de Navarra).

Cada diciembre sale la tabla del año siguiente, con municipios y concejos. La web del BON no
responde al robot, así que la tabla se guarda una vez al año en robot/boletines/navarra_AAAA.txt:
    PAMPLONA | 29 de noviembre
    AMATRIAIN | Lunes siguiente al primer domingo de mayo
Cada localidad tiene una sola fiesta local; la otra es el 3 de diciembre, San Francisco Javier,
que el Gobierno de Navarra fija para toda la comunidad.
"""
import datetime
import os
import re

from comun import construir_locales
from lectores._boletin import CARPETA, MESES, texto_de
from municipios import indice_por_provincia, normalizar

# Municipios que el BON escribe de forma distinta a la app (el resto de líneas son concejos)
ALIAS = {"baranain": "Barañáin/Barañain", "noain valle de elorz": "Valle de Elorz/Elortzibar", "egues": "Valle de Egüés/Eguesibar",
         "ancin": "Ancín/Antzin", "atez": "Atetz", "olza": "Cendea de Olza/Oltza Zendea",
         "goni": "Val de Goñi/Goñerri", "ollo": "Valle de Ollo/Ollaran", "oitz": "Oiz",
         "lizoain": "Lizoain-Arriasgoiti/Lizoainibar-Arriasgoiti", "urrozvilla": "Urroz-Villa",
         "urrotz": "Urroz", "esparza salazar": "Esparza de Salazar/Espartza Zaraitzu",
         "orotzbetelu": "Oroz-Betelu/Orotz-Betelu", "biurrun": "Biurrun-Olcoz", "labaien": "Beintza-Labaien",
         "tiebas": "Tiebas-Muruarte de Reta"}
ORDINALES = {"primer": 1, "segundo": 2, "2 o": 2, "tercer": 3, "cuarto": 4, "ultimo": -1}
SEMANA = {"lunes": 0, "martes": 1, "miercoles": 2, "jueves": 3, "viernes": 4, "sabado": 5, "domingo": 6}


def pascua(anio):
    """Domingo de Pascua (algoritmo de Meeus/Butcher)."""
    a, b, c = anio % 19, anio // 100, anio % 100
    d, e, f = b // 4, b % 4, (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    mes, dia = divmod(h + m - 7 * n + 114, 31)
    return datetime.date(anio, mes, dia + 1)


def _ordinal(anio, ordinal, dia_semana, mes):
    dias = [datetime.date(anio, mes, d) for d in range(1, 32) if d <= 28 or _valida(anio, mes, d)]
    dias = [d for d in dias if d.weekday() == dia_semana]
    return dias[ordinal - 1] if ordinal > 0 else dias[-1]


def _valida(a, m, d):
    try:
        datetime.date(a, m, d)
        return True
    except ValueError:
        return False


def fecha(texto, anio):
    """«22 de enero», «Lunes de Pentecostés», «Tercer lunes de septiembre»... -> date o None"""
    t = normalizar(texto.replace("º", "o"))
    m = re.fullmatch(r"(\d{1,2}) de (\w+)", t)
    if m and m.group(2) in MESES:
        return datetime.date(anio, MESES[m.group(2)], int(m.group(1)))
    dia, p = datetime.timedelta(days=1), pascua(anio)
    fijas = {"viernes de carnaval": p - 51 * dia, "lunes de carnaval": p - 48 * dia, "martes de carnaval": p - 47 * dia,
             "lunes de pentecostes": p + 50 * dia, "segundo dia de pentecostes": p + 50 * dia,
             "festividad de la ascension": p + 39 * dia}
    if t in fijas:
        return fijas[t]
    sem = "|".join(SEMANA)
    ordi = "|".join(ORDINALES)
    m = re.fullmatch(rf"(?:({sem}) (siguiente|anterior) al )?({ordi}) ({sem}) de (\w+)", t)
    if m and m.group(5) in MESES:
        f = _ordinal(anio, ORDINALES[m.group(3)], SEMANA[m.group(4)], MESES[m.group(5)])
        if m.group(1):
            paso = dia if m.group(2) == "siguiente" else -dia
            f += paso
            while f.weekday() != SEMANA[m.group(1)]:
                f += paso
        return f
    return None


def leer(anio, datos_actuales=None):
    diag = {"anio": anio}
    leer.diagnostico = diag
    archivo = f"navarra_{anio}.txt"
    if not os.path.exists(os.path.join(CARPETA, archivo)):
        diag["aviso"] = f"No está {archivo} en robot/boletines/"
        return None
    idx = {**indice_por_provincia("nav")["navarra"], **ALIAS}
    todos = sorted(set(idx.values()))
    propias, concejos, sin_fecha = {}, 0, []
    for linea in texto_de(archivo).splitlines():
        if "|" not in linea:
            continue
        nombre, cuando = (x.strip() for x in linea.split("|", 1))
        # Con el valle entre paréntesis suele ser un concejo: solo vale si está en los nombres conocidos
        app = idx.get(normalizar(nombre))
        if not app:
            concejos += 1
            continue
        f = fecha(cuando, anio)
        if f:
            propias[app] = f.isoformat()
        else:
            sin_fecha.append(linea)
    filas = [("Navarra", m, f, "Fiesta local") for m, f in propias.items()]
    filas += [("Navarra", m, f"{anio}-12-03", "San Francisco Javier · Día de Navarra") for m in todos]
    locales, d = construir_locales("nav", filas, anio, datos_actuales)
    diag.update(d)
    diag.update({"con_fiesta_propia": len(propias), "solo_san_francisco_javier": [m for m in todos if m not in propias],
                 "lineas_de_concejos": concejos, "fechas_no_entendidas": sin_fecha,
                 "ejemplo": {k: locales.get(f"nav|{k}") for k in ("Pamplona/Iruña", "Tudela")}})
    return {"local": locales}
