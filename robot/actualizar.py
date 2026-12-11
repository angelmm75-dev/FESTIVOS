"""Robot que actualiza festivos.json a partir de los boletines oficiales.

Uso:  python robot/actualizar.py
Lee robot/config.json: en modo "prueba" solo informa; en modo "real" guarda los cambios.
"""
import copy
import datetime
import importlib
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
ARCHIVO = os.path.join(RAIZ, "festivos.json")
sys.path.insert(0, AQUI)

from validar import validar  # noqa: E402
import lectores  # noqa: E402


def informe(texto):
    """Escribe en la pantalla y en el resumen que GitHub enseña tras cada ejecución."""
    print(texto)
    resumen = os.environ.get("GITHUB_STEP_SUMMARY")
    if resumen:
        with open(resumen, "a", encoding="utf-8") as f:
            f.write(texto + "\n")


def mezclar(datos, parcial, cambios, origen):
    if parcial.get("nat"):
        if parcial["nat"] != datos.get("nat"):
            cambios.append(f"{origen}: festivos nacionales actualizados")
        datos["nat"] = parcial["nat"]
    for codigo, info in parcial.get("cc", {}).items():
        if datos["cc"].get(codigo) != info:
            cambios.append(f"{origen}: festivos autonómicos de «{codigo}» actualizados")
        datos["cc"][codigo] = info
    for clave, lista in parcial.get("local", {}).items():
        if datos.setdefault("local", {}).get(clave) != lista:
            cambios.append(f"{origen}: festivos locales de {clave.split('|')[1]} actualizados")
        datos["local"][clave] = lista


def main():
    with open(os.path.join(AQUI, "config.json"), encoding="utf-8") as f:
        config = json.load(f)
    modo = config.get("modo", "prueba")
    en_prueba = set(config.get("lectores_en_prueba", []))
    with open(ARCHIVO, encoding="utf-8") as f:
        anterior = json.load(f)

    informe(f"## Robot de festivos — modo **{modo}**\n")
    errores_previos = validar(anterior)
    if errores_previos:
        informe("Aviso: el festivos.json actual ya tiene problemas:\n" +
                "\n".join(f"- {e}" for e in errores_previos) + "\n")

    datos = copy.deepcopy(anterior)
    cambios, fallos = [], []
    hoy = datetime.date.today()
    anios = [hoy.year, hoy.year + 1]
    if not lectores.ACTIVOS:
        informe("Todavía no hay lectores activos: no se ha consultado ningún boletín.")
    # Para probar una sola comunidad sin esperar a todas: SOLO=baleares (botón «Run workflow»)
    solo = [x.strip() for x in os.environ.get("SOLO", "").split(",") if x.strip()]
    if solo:
        informe(f"Solo se revisan: {', '.join(solo)}\n")
    for nombre in (solo or lectores.ACTIVOS):
        try:
            modulo = importlib.import_module(f"lectores.{nombre}")
            for anio in anios:
                parcial = modulo.leer(anio, datos)
                diag = getattr(modulo.leer, "diagnostico", None)
                if diag:
                    informe(f"<details><summary>Detalles de {nombre} {anio}</summary>\n\n```\n"
                            + json.dumps(diag, ensure_ascii=False, indent=1)[:4000] + "\n```\n</details>\n")
                if parcial and nombre in en_prueba:
                    # Lector nuevo: se comprueba en una copia y solo se informa
                    copia, cambios_prueba = copy.deepcopy(datos), []
                    mezclar(copia, parcial, cambios_prueba, f"{nombre} {anio}")
                    errores_prueba = validar(copia, anterior)
                    informe(f"🧪 **{nombre} {anio} (en prueba, no se guarda):** {len(cambios_prueba)} cambios; "
                            + ("control de seguridad OK" if not errores_prueba else "control de seguridad FALLA: " + "; ".join(errores_prueba[:10])) + "\n")
                elif parcial:
                    mezclar(datos, parcial, cambios, f"{nombre} {anio}")
        except Exception as e:  # un lector roto no debe tumbar a los demás
            fallos.append(f"{nombre}: {e}")

    if fallos:
        informe("### Lectores que han fallado\n" + "\n".join(f"- {x}" for x in fallos) + "\n")

    if not cambios:
        informe("No hay cambios: festivos.json sigue igual.")
        return 1 if fallos else 0

    lineas = cambios if len(cambios) <= 25 else cambios[:25] + [f"... y {len(cambios) - 25} cambios más"]
    informe(f"### Cambios encontrados ({len(cambios)})\n" + "\n".join(f"- {c}" for c in lineas) + "\n")
    errores = validar(datos, anterior)
    if errores:
        informe("### ❌ Control de seguridad: NO se guarda nada\n" +
                "\n".join(f"- {e}" for e in errores))
        return 1

    if modo != "real":
        informe("✅ Los datos pasan el control de seguridad. Modo prueba: no se guarda nada.")
        return 0

    datos["updated"] = hoy.isoformat()
    with open(ARCHIVO, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, separators=(",", ":"))
    informe("✅ festivos.json actualizado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
