"""Temporal: mira robots.txt y, solo si lo permite, descarga el boletín."""
import io, json, os, time, urllib.error, urllib.parse, urllib.request
from protego import Protego
from pypdf import PdfReader
UA = "robot-festivos (github.com/angelmm75-dev/FESTIVOS)"
def get(u, n=3):
    for i in range(n):
        try:
            return get1(u)
        except urllib.error.HTTPError:
            raise
        except Exception:
            if i == n - 1: raise
            time.sleep(15)
def get1(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=90) as r:
        return r.read()
reglas = {}
os.makedirs("prueba/salida", exist_ok=True)
res = {}
cola = list(json.load(open("prueba/urls.json")).items())
for k, u in cola:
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
            if k.startswith("dogc"):
                import re
                h = c.decode("utf-8", "replace")
                v = sorted(set(re.findall(r'(?:href|src)="([^"]*(?:\.pdf|PDF|utilsEADOP)[^"]*)"', h, re.I)))
                open("prueba/salida/enlaces_" + k + ".txt", "w").write("\n".join(v))
                cola += [(f"{k}_{i}", urllib.parse.urljoin(u, x)) for i, x in enumerate(v) if x.lower().endswith(".pdf")][:4]
            if k == "leonpag":
                import re
                v = set(re.findall(r'href="([^"]*\.pdf)"', c.decode("utf-8", "replace")))
                cola += [(f"leon_{i}", urllib.parse.urljoin(u, x)) for i, x in enumerate(sorted(v)) if "30_10_2026" in x or len(v) < 4]
        open(f"prueba/salida/{k}.{ext}", "wb").write(c)
        if t: open(f"prueba/salida/{k}.txt", "w").write(t)
        res[k] = f"OK {ext} {len(c)}B texto {len(t)} ({info})"
    except Exception as e:
        res[k] = f"ERROR {e} ({info})"
    print(k, res[k], flush=True)
json.dump(res, open("prueba/salida/_res.json", "w"), ensure_ascii=False, indent=1)
