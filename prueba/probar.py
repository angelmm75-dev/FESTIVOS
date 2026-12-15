"""Temporal: mira robots.txt y, solo si lo permite, descarga el boletín."""
import io, json, os, time, urllib.error, urllib.parse, urllib.request
from protego import Protego
from pypdf import PdfReader
UA = "robot-festivos (github.com/angelmm75-dev/FESTIVOS)"
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=90) as r:
        return r.read()
reglas = {}
os.makedirs("prueba/salida", exist_ok=True)
res = {}
for k, u in json.load(open("prueba/urls.json")).items():
    p = urllib.parse.urlsplit(u); base = f"{p.scheme}://{p.netloc}"
    if base not in reglas:
        try:
            t = get(base + "/robots.txt").decode("utf-8", "replace")
            if "<html" in t[:500].lower(): reglas[base] = ("sin robots.txt (html)", Protego.parse("")); 
            else: reglas[base] = ("robots.txt leído", Protego.parse(t))
            open(f"prueba/salida/robots_{p.hostname}.txt", "w").write(t[:20000])
        except urllib.error.HTTPError as e:
            reglas[base] = (f"robots HTTP {e.code}", Protego.parse("") if e.code in (404, 410) else None)
        except Exception as e:
            reglas[base] = (f"robots inaccesible {e}", None)
    info, r = reglas[base]
    if r is None or not r.can_fetch(u, "robot-festivos"):
        res[k] = f"NO PERMITIDO: {info}"; print(k, res[k]); continue
    time.sleep(max(2, min(r.crawl_delay("robot-festivos") or 0, 30)))
    try:
        c = get(u)
        if c[:5] == b"%PDF-":
            t = "\n".join(f"=== {i+1}\n" + (x.extract_text() or "") for i, x in enumerate(PdfReader(io.BytesIO(c)).pages)); ext = "pdf"
        else:
            t = ""; ext = "html"
        open(f"prueba/salida/{k}.{ext}", "wb").write(c)
        if t: open(f"prueba/salida/{k}.txt", "w").write(t)
        res[k] = f"OK {ext} {len(c)}B texto {len(t)} ({info})"
    except Exception as e:
        res[k] = f"ERROR {e} ({info})"
    print(k, res[k], flush=True)
json.dump(res, open("prueba/salida/_res.json", "w"), ensure_ascii=False, indent=1)
