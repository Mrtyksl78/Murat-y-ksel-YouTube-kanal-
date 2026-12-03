"""Sıralama videosu için YouTube açıklaması (foto lisans atıflarıyla) yazar."""
import json, re, sys, html
from pathlib import Path
spec_path = Path(sys.argv[1]); credits = json.load(open(sys.argv[2], encoding="utf-8"))
spec = json.loads(spec_path.read_text(encoding="utf-8"))
items = sorted(spec["items"], key=lambda i: i["rank"])
lines = [spec["desc_intro"], ""]
for it in items:
    lines.append(f"{it.get('label', '#' + str(it['rank'])).lstrip('#')}. {it['name']} — {it['stat']} {spec['unit_word']} ({it.get('years', '')})")
lines += ["", "1 numarayı bildin mi? Yoruma yaz! 🔔 Abone ol, diğer kulüpler de geliyor.", "",
          f"📊 Veri: {spec['data_source']}", "📷 Fotoğraflar (Wikimedia Commons):"]
for it in items:
    p = it.get("photo")
    c = credits.get(it["name"])
    if p and c and p == f"foto/{it['name']}.jpg" and (spec_path.parent / p).exists():
        raw = c.get("artist") or ""
        user = re.search(r"User:([^&\"/]+)", raw)
        artist = html.unescape(re.sub(r"<[^>]*(>|$)", "", raw)).strip(" ,")
        if user and not artist:
            artist = "Wikimedia kullanıcısı " + user.group(1).replace("_", " ")
        artist = artist or "bilinmiyor"
        lines.append(f"• {it['name']}: {artist}, {c['license']}")
lines += ["Fotoğrafı bulunamayan oyuncular için siluet kullanılmıştır.", "", spec.get("hashtags", "")]
(spec_path.parent / "aciklama.txt").write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
print((spec_path.parent / "aciklama.txt").read_text())
