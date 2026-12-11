"""Fiestas locales de las Illes Balears (PRUEBA: de momento solo enseña cómo vienen las tablas)."""
import json
import os
import re

from comun import bajar_texto

LISTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "baleares_resoluciones.json")


def leer(anio, datos_actuales=None):
    diag = {"anio": anio}
    leer.diagnostico = diag
    with open(LISTA, encoding="utf-8") as f:
        url = json.load(f).get(str(anio))
    if not url:
        return None
    pagina = bajar_texto(url)
    filas = re.findall(r"<tr\b.*?</tr>", pagina, re.S | re.I)
    diag["filas"] = len(filas)
    diag["muestra_filas"] = [re.sub(r"\s+", " ", f)[:600] for f in filas[:4] + [x for x in filas if "Artà" in x or "Andratx" in x or "Calvi" in x][:3]]
    i = pagina.find("Alaró")
    diag["alrededor_alaro"] = re.sub(r"\s+", " ", pagina[max(0, i - 1500):i + 1500])
    return None
