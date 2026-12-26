"""Holt die ausgewählten Bilder von Wikimedia Commons, verkleinert sie und
schreibt bilder.json (Rubrik, Name, Datei, Urheber, Lizenz, Quelle).
Läuft als GitHub Action; vorhandene Bilder werden nicht neu geladen."""
import hashlib, html, io, json, os, re, sys, time, urllib.parse
import requests
from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = 300_000_000
S = requests.Session()
S.headers["User-Agent"] = "AufgedecktPartyspiel/1.0 (https://github.com/Just87-HA/aufgedeckt)"

def get(url, **kw):
    for i in range(6):
        r = S.get(url, timeout=90, **kw)
        if r.status_code in (429, 500, 502, 503):
            time.sleep(int(r.headers.get("retry-after", 0) or 0) or 10 * (i + 1))
            continue
        r.raise_for_status()
        return r
    r.raise_for_status()

def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()

auswahl = json.load(open("tools/auswahl.json", encoding="utf-8"))
alt = {}
if os.path.exists("bilder.json"):
    alt = {e["quelle"]: e for e in json.load(open("bilder.json", encoding="utf-8"))}
os.makedirs("bilder", exist_ok=True)
liste, fehler = [], []
for rubrik, eintraege in auswahl.items():
    for name, datei in eintraege:
        if datei.startswith(("wiki:", "wiki-en:")):  # Hauptbild des Wikipedia-Artikels
            praefix, titel = datei.split(":", 1)
            sprache = "en" if praefix == "wiki-en" else "de"
            try:
                seite = get(f"https://{sprache}.wikipedia.org/w/api.php", params={
                    "action": "query", "format": "json", "formatversion": 2, "prop": "pageimages",
                    "piprop": "name", "pilicense": "free", "redirects": 1,
                    "titles": titel}).json()["query"]["pages"][0]
                datei = seite["pageimage"]
                time.sleep(1)
            except Exception as ex:
                fehler.append(f"{rubrik}: {name} ({datei}): {ex!r}")
                continue
        quelle = "https://commons.wikimedia.org/wiki/File:" + urllib.parse.quote(datei)
        ziel = "bilder/" + hashlib.sha1(datei.encode()).hexdigest()[:12] + ".jpg"
        e = alt.get(quelle)
        if e and os.path.exists(e["f"]):
            liste.append({**e, "k": rubrik, "n": name})
            continue
        try:
            j = get("https://commons.wikimedia.org/w/api.php", params={
                "action": "query", "format": "json", "formatversion": 2, "prop": "imageinfo",
                "iiprop": "url|extmetadata", "iiurlwidth": 1600, "redirects": 1,
                "titles": "File:" + datei}).json()
            info = j["query"]["pages"][0]["imageinfo"][0]
            time.sleep(1)
            roh = get(info.get("thumburl") or info["url"]).content
            im = ImageOps.exif_transpose(Image.open(io.BytesIO(roh)))
            if im.mode in ("RGBA", "LA", "P"):
                im = im.convert("RGBA")
                bg = Image.new("RGB", im.size, "white")
                bg.paste(im, mask=im.split()[-1])
                im = bg
            im = im.convert("RGB")
            im.thumbnail((1400, 1100), Image.LANCZOS)
            im.save(ziel, quality=82, optimize=True, progressive=True)
            m = info.get("extmetadata", {})
            urheber = text(m.get("Artist", {}).get("value")) or "unbekannt"
            lizenz = text(m.get("LicenseShortName", {}).get("value")) or "siehe Quelle"
            liste.append({"k": rubrik, "n": name, "f": ziel, "w": im.width, "h": im.height,
                          "u": urheber[:90], "l": lizenz, "quelle": quelle})
            print("ok", rubrik, name, flush=True)
        except Exception as ex:
            fehler.append(f"{rubrik}: {name} ({datei}): {ex}")
        time.sleep(1)

if not fehler:  # nicht mehr verwendete Bilder entfernen
    for f in os.listdir("bilder"):
        if "bilder/" + f not in {e["f"] for e in liste}:
            os.remove("bilder/" + f)
json.dump(liste, open("bilder.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
open("tools/fehler.txt", "w", encoding="utf-8").write("\n".join(fehler) + ("\n" if fehler else ""))
print(len(liste), "Bilder,", len(fehler), "Fehler")
print("\n".join(fehler))
sys.exit(0 if liste else 1)
