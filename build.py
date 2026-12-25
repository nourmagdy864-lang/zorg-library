#!/usr/bin/env python3
"""Build the Zorg library page from items.json + media files."""
import json, os, subprocess, sys, shutil
from pathlib import Path

ROOT = Path(__file__).parent
MEDIA = ROOT / "assets"
THUMBS = ROOT / "thumbs"
THUMBS.mkdir(exist_ok=True)

AR_MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
             "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]

PROJECTS = [
    ("videos", "فيديوهات", "Videos"),
    ("baba-cafe", "بابا كافيه", "Baba Cafe"),
    ("design-ref", "مراجع تصميم", "Design References"),
    ("our-work", "شغلنا", "Our Work"),
    ("senyorita", "سينيوريتا", "Senyorita"),
    ("nar", "نار", "Nar"),
    ("bariq", "بريق", "Bariq"),
    ("zorg", "زورج ميديا", "Zorg Media"),
    ("office", "مكتب 3D", "Zorg Office 3D"),
    ("karasa", "الكراسة", "Al Karasa"),
    ("kit", "كيت اللاندنج", "Landing Kit"),
]


def human_size(n):
    if n >= 1024 * 1024:
        return f"{n / (1024 * 1024):.1f} MB"
    return f"{n / 1024:.0f} KB"


def ar_date(iso):
    parts = iso.split("-")
    y, m = int(parts[0]), int(parts[1])
    if len(parts) == 2:
        return f"{AR_MONTHS[m - 1]} {y}"
    return f"{int(parts[2])} {AR_MONTHS[m - 1]} {y}"


def make_thumb(item):
    src = MEDIA / item["src"]
    suffix = ".png" if item.get("preserve_alpha") else ".webp"
    out = THUMBS / (item["id"] + suffix)
    if not src.exists():
        return None
    if out.exists() and out.stat().st_mtime >= src.stat().st_mtime:
        return out
    if item["kind"] == "video":
        ss = item.get("poster_at", 1.0)
        tmp = THUMBS / (item["id"] + ".png")
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-ss", str(ss), "-i", str(src),
               "-frames:v", "1", "-vf", "scale=640:-2", str(tmp)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0 or not tmp.exists():
            # retry at 0.2s, some clips start on a black frame
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.2", "-i", str(src),
                            "-frames:v", "1", "-vf", "scale=640:-2", str(tmp)], capture_output=True)
        if not tmp.exists():
            print(f"  !! no poster for {item['id']}: {r.stderr[:200]}")
            return None
        from PIL import Image
        im = Image.open(tmp).convert("RGB")
        im.save(out, "WEBP", quality=74, method=6)
        tmp.unlink()
    else:
        from PIL import Image
        im = Image.open(src)
        w = 640
        if item.get("preserve_alpha"):
            im = im.convert("RGBA")
            if im.width > w:
                im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
            im.save(out, "PNG", optimize=True)
        else:
            if im.mode in ("RGBA", "LA", "P"):
                im = im.convert("RGBA")
                bg = Image.new("RGB", im.size, (8, 8, 10))
                bg.paste(im, mask=im.split()[-1])
                im = bg
            else:
                im = im.convert("RGB")
            if im.width > w:
                im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
            im.save(out, "WEBP", quality=76, method=6)
    return out


def build():
    items = json.loads((ROOT / "items.json").read_text(encoding="utf-8"))
    # drop items whose file is missing, and duplicate srcs
    seen, keep = set(), []
    for it in items:
        if not (MEDIA / it["src"]).exists():
            print(f"  skip (missing): {it['id']} -> {it['src']}")
            continue
        if it["src"] in seen:
            print(f"  skip (duplicate src): {it['id']}")
            continue
        seen.add(it["src"])
        keep.append(it)
    items = keep

    for it in items:
        it["bytes"] = (MEDIA / it["src"]).stat().st_size
        it["size"] = human_size(it["bytes"])
        it["date_ar"] = ar_date(it["date"])
        thumb_path = make_thumb(it)
        it["thumb"] = thumb_path.name if thumb_path else None

    items.sort(key=lambda i: (i["date"] + "-00" if len(i["date"]) == 7 else i["date"]), reverse=True)

    groups = []
    for key, ar, en in PROJECTS:
        g = [i for i in items if i["project"] == key]
        if g:
            groups.append((key, ar, en, g))

    def card(it):
        t = f"thumbs/{it['thumb']}" if it["thumb"] else ""
        css_ratio = it.get("css_ratio")
        aspect_style = f' style="aspect-ratio:{css_ratio}"' if css_ratio else ""
        media_class = "media cutout-media" if it.get("preserve_alpha") else "media"
        badge = '<span class="badge">فيديو</span>' if it["kind"] == "video" else '<span class="badge">صورة</span>'
        if it["kind"] == "video":
            media = f'''<video class="player" controls playsinline preload="none" poster="{t}" data-src="assets/{it['src']}"></video>
        <button class="thumb-btn" type="button" aria-label="شغّل {it['title_ar']}">
          <img src="{t}" alt="{it['title_ar']}" loading="lazy" decoding="async" width="640" height="360">
          <span class="play" aria-hidden="true"></span>
          {badge}
        </button>'''
        else:
            media = f'''<a class="thumb-btn" href="assets/{it['src']}" target="_blank" rel="noopener">
          <img src="{t}" alt="{it['title_ar']}" loading="lazy" decoding="async" width="640" height="360">
          {badge}
        </a>'''
        return f'''      <article class="card" id="{it['id']}">
        <div class="{media_class}" data-ar="{it['ar']}"{aspect_style}>{media}</div>
        <div class="body">
          <h3>{it['title_ar']}</h3>
          <p class="meta">{it['date_ar']} · {it['size']} · {it['kind_ar']}</p>
          <a class="dl" href="assets/{it['src']}" download="{it['download_name']}">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12m0 0 5-5m-5 5-5-5M4 19h16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
            تحميل
          </a>
        </div>
      </article>'''

    nav = "\n".join(
        f'        <a class="chip" href="#{k}">{ar}</a>' for k, ar, en, g in groups)
    sections = []
    for k, ar, en, g in groups:
        cards = "\n".join(card(i) for i in g)
        sections.append(f'''    <section class="group" id="{k}">
      <header class="group-head">
        <h2>{ar}</h2>
        <span class="en">{en}</span>
        <span class="count">{len(g)}</span>
      </header>
      <div class="grid">
{cards}
      </div>
    </section>''')

    total = len(items)
    html = (ROOT / "template.html").read_text(encoding="utf-8")
    html = (html.replace("{{NAV}}", nav)
                .replace("{{SECTIONS}}", "\n".join(sections))
                .replace("{{TOTAL}}", str(total))
                .replace("{{GROUPS}}", str(len(groups))))
    (ROOT / "index.html").write_text(html, encoding="utf-8")
    print(f"built index.html: {total} items in {len(groups)} groups")
    for it in items:
        print(f"  {it['project']:10s} {it['id']:28s} {it['size']:>9s}  {it['src']}")


if __name__ == "__main__":
    build()
