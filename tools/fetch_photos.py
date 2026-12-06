"""Oyuncu adlarından Wikipedia sayfa görselini (yalnız Commons, serbest lisans) indirir.
Kullanım: python3 tools/fetch_photos.py FOTO_DIZINI "Ad 1" "Ad 2" ...  (wiki başlığı farklıysa "Ad=Başlık")"""
import json, sys, time, hashlib, urllib.parse, urllib.request
from pathlib import Path
UA = {"User-Agent": "FootballListResearch/1.0"}
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
lic_path = out / "lisanslar.json"
lic = json.loads(lic_path.read_text()) if lic_path.exists() else {}

def get(url, binary=False):
    for i in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                b = r.read()
            if binary and b[:15].lower().startswith(b"<!doctype"):
                raise ValueError("html")
            return b if binary else json.loads(b)
        except Exception:
            time.sleep(12 * (i + 1))
    return None

for arg in sys.argv[2:]:
    name, _, title = arg.partition("=")
    title = title or name
    if name in lic and (out / f"{name}.jpg").exists():
        continue
    img = None
    for wiki in ("en", "tr"):
        q = get(f"https://{wiki}.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
            {"action": "query", "titles": title, "prop": "pageimages", "piprop": "name", "redirects": 1, "format": "json"}))
        if q:
            for p in q["query"]["pages"].values():
                img = p.get("pageimage") or img
        if img:
            info = get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(
                {"action": "query", "titles": "File:" + img, "prop": "imageinfo", "iiprop": "url|size|extmetadata",
                 "iiextmetadatafilter": "LicenseShortName|Artist", "format": "json"}))
            pg = list(info["query"]["pages"].values())[0] if info else {}
            if "imageinfo" in pg:
                break
            img = None
    if not img:
        print("YOK:", name); continue
    ii = pg["imageinfo"][0]; md = ii.get("extmetadata", {})
    lname = md.get("LicenseShortName", {}).get("value", "")
    if not any(k in lname.lower() for k in ("cc", "public domain", "pd")):
        print("LİSANS UYGUN DEĞİL:", name, lname); continue
    fn = img.replace(" ", "_"); h = hashlib.md5(fn.encode()).hexdigest()
    q = urllib.parse.quote(fn)
    url = ii["url"] if ii.get("width", 9999) <= 960 else \
        f"https://upload.wikimedia.org/wikipedia/commons/thumb/{h[0]}/{h[:2]}/{q}/960px-{q}" + (".jpg" if fn.lower().endswith((".tif", ".tiff")) else "")
    b = get(url, binary=True)
    if not b:
        print("İNDİRİLEMEDİ:", name); continue
    (out / f"{name}.jpg").write_bytes(b)
    lic[name] = {"thumb": url, "license": lname, "artist": md.get("Artist", {}).get("value", ""), "file": img}
    lic_path.write_text(json.dumps(lic, ensure_ascii=False, indent=1))
    print("OK:", name, img, lname)
    time.sleep(3)
