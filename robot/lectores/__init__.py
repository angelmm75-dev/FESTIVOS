"""Lectores de boletines oficiales.

Cada lector es un modulo de esta carpeta con una funcion leer(anio, datos_actuales) que devuelve
un diccionario parcial con el mismo formato que festivos.json:

    {"nat": [["2027-01-01", "Año Nuevo"], ...],                 # festivos nacionales
     "cc": {"and": {"f": [["2027-03-01", "Día de Andalucía"]]}},   # autonomicos
     "local": {"and|Sevilla": [{"d": "2027-04-14", "n": "...", "p": 1}]}}  # locales

Solo hace falta rellenar las partes que el lector conoce. Si no encuentra nada
(por ejemplo, porque el boletin del año aun no ha salido) devuelve None.
"""

# Lista de lectores activos. Se iran añadiendo de uno en uno.
ACTIVOS = ["andalucia", "cataluna", "pais_vasco", "asturias", "castilla_leon", "madrid", "galicia", "aragon", "murcia", "canarias", "baleares", "extremadura", "ceuta_melilla", "rioja", "clm", "valencia", "cantabria", "navarra"]
