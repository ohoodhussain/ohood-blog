"""Build Ohood's blog: src/ -> docs/ (served by GitHub Pages from main /docs).

Run:  python -I build.py
Articles: src/posts/*.md with a front-matter block (see src/posts/_template.md).
Inside an article:
  [رسمة: file.webp | caption]   -> character illustration in a stitched circle
  [صورة: file.jpg | caption]    -> real photo, full width
Images live in src/assets/img/.
"""
import html, json, re, shutil, sys
from datetime import date
from pathlib import Path

import markdown
import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parent
SRC, OUT = ROOT / "src", ROOT / "docs"
CFG = yaml.safe_load((ROOT / "site.yml").read_text(encoding="utf-8"))
BASE = CFG["base"].rstrip("/")          # "/ohood-blog" on the trial link, "" on ohoodhussain.com
import hashlib
CSS_V = hashlib.md5((Path(__file__).parent / "src/assets/site.css").read_bytes()).hexdigest()[:8]
TEST = CFG.get("test_mode", True)        # hides the site from Google
CATS = CFG["categories"]
LIVE = set()                             # categories that have at least one article
FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;500;700&family=Playpen+Sans+Arabic:wght@400;600;800&display=swap" rel="stylesheet">')
esc = html.escape


def img_tag(name, alt="", cls="", eager=False):
    p = SRC / "assets" / "img" / name
    w = h = None
    if p.exists():
        with Image.open(p) as im:
            w, h = im.size
    size = f' width="{w}" height="{h}"' if w else ""
    load = "" if eager else ' loading="lazy" decoding="async"'
    c = f' class="{cls}"' if cls else ""
    return f'<img src="{BASE}/assets/img/{esc(name)}" alt="{esc(alt)}"{size}{load}{c}>'


def page(title, desc, body, path, og_img="backstage-curtain.webp", hide=False):
    robots = '<meta name="robots" content="noindex,nofollow">' if TEST else '<meta name="robots" content="noindex">' if hide else ""
    url = CFG["url"].rstrip("/") + path
    testbar = '<div class="testbar">نسخة تجريبية — الموقع مخفي عن Google</div>' if TEST else ""
    nav = "".join(f'<li><a href="{BASE}/{k}/">{esc(v["name"])}</a></li>' for k, v in CATS.items() if v.get("nav") and k in LIVE)
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">{robots}
<link rel="canonical" href="{esc(url)}">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="{CFG['url'].rstrip('/')}/assets/img/{og_img}"><meta property="og:locale" content="ar_SA">
{FONTS}
<link rel="icon" href="{BASE}/favicon.ico" sizes="48x48">
<link rel="icon" href="{BASE}/icon-192.png" type="image/png" sizes="192x192">
<link rel="apple-touch-icon" href="{BASE}/apple-touch-icon.png">
<link rel="stylesheet" href="{BASE}/assets/site.css?v={CSS_V}">
</head><body>
{testbar}<div class="ging"></div>
<div class="wrap">
<nav class="nav"><a class="logo" href="{BASE}/">عهود<span>.</span></a>
<ul>{nav}<li class="cta"><a href="#join">انضمي للرحلة</a></li></ul></nav>
{body}
</div>
<div class="ging"></div>
<footer>عهود · {ar_num(date.today().year)}</footer>
<script>
document.querySelectorAll("form.sib").forEach(function(f){{f.addEventListener("submit",function(e){{
e.preventDefault();var st=f.nextElementSibling,b=f.querySelector("button");if(f.querySelector(".hp").value)return;
b.disabled=true;st.textContent="لحظة…";
fetch(f.action+"?isAjax=1",{{method:"POST",body:new FormData(f),mode:"no-cors"}}).then(function(){{
f.reset();st.textContent="تم 🌱 كل ما كتبت شي جديد يوصلك.";}}).catch(function(){{
st.textContent="ما وصل، جربي مرة ثانية.";}}).finally(function(){{b.disabled=false;}});}});}});
</script>
</body></html>"""


def join_box(with_img=False):
    form = (f'<form class="form sib" method="POST" action="{esc(CFG["brevo_form"])}" target="_blank">'
            '<input type="email" name="EMAIL" required placeholder="إيميلك" aria-label="إيميلك" autocomplete="email">'
            '<input type="text" name="email_address_check" value="" tabindex="-1" autocomplete="off" aria-hidden="true" class="hp" style="position:absolute;right:0;width:1px;height:1px;opacity:0;overflow:hidden;clip-path:inset(50%);pointer-events:none">'
            '<input type="hidden" name="locale" value="en">'
            '<button>انضمي للرحلة</button></form><div class="soon" role="status" aria-live="polite"></div>')
    if with_img:
        return (f'<div class="end" id="join">{img_tag("mailbox.webp", "عهود ترسل رسالة")}'
                f'<div><h3>تكوني معي في الرحلة؟</h3>{form}</div></div>')
    return f'<div class="join st" id="join"><h3>تكوني معي في الرحلة؟</h3><p>كل ما كتبت شي جديد يوصلك.</p>{form}</div>'


def load_posts():
    posts = []
    for f in sorted((SRC / "posts").glob("*.md")):
        if f.name.startswith("_"):
            continue
        raw = f.read_text(encoding="utf-8")
        m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw, re.S)
        if not m:
            sys.exit(f"{f.name}: missing front matter")
        meta, body = yaml.safe_load(m.group(1)), m.group(2)
        if meta.get("draft"):
            continue
        for k in ("title", "slug", "date", "category", "cover", "tldr", "excerpt"):
            if not meta.get(k):
                sys.exit(f"{f.name}: missing '{k}'")
        if meta["category"] not in CATS:
            sys.exit(f"{f.name}: unknown category {meta['category']}")
        meta["body"] = body
        posts.append(meta)
    return sorted(posts, key=lambda p: str(p["date"]), reverse=True)


MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]


def ar_num(x):
    return str(x).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))


def ar_minutes(n):
    n = int(n)
    return "دقيقة" if n == 1 else "دقيقتين" if n == 2 else f"{ar_num(n)} دقايق"


def ar_date(d):
    d = date.fromisoformat(str(d))
    return f"{ar_num(d.day)} {MONTHS[d.month - 1]} {ar_num(d.year)}"


def cover_html(p, cls):
    if p.get("cover_bg") and cls == "cover":   # article page: character free, no background
        return f'<div class="cover free">{img_tag(p["cover"], p["title"], eager=True)}</div>'
    if p.get("cover_bg"):   # transparent character on a colour
        return f'<div class="{cls}" style="background:{esc(p["cover_bg"])}">{img_tag(p["cover"], p["title"], eager=cls == "cover")}</div>'
    return f'<div class="{cls} full">{img_tag(p["cover"], p["title"], eager=cls == "cover")}</div>'


def render_body(md_text):
    def fig(m):
        kind, inner = m.group(1), m.group(2)
        name, _, cap = (x.strip() for x in inner.partition("|"))
        capt = f"<figcaption>{esc(cap)}</figcaption>" if cap else ""
        if kind == "رسمة":
            return f'\n<figure class="ill"><div class="c">{img_tag(name, cap)}</div>{capt}</figure>\n'
        return f'\n<figure class="photo">{img_tag(name, cap)}{capt}</figure>\n'
    md_text = re.sub(r"^\[(رسمة|صورة):\s*([^\]]+)\]\s*$", fig, md_text, flags=re.M)
    return markdown.markdown(md_text, extensions=["extra", "sane_lists"])


def after_article(p, posts):
    """Plain lines under the article: optional offer (front matter `offer:`) + links to other articles."""
    out = ""
    o = CFG.get("offers", {}).get(p.get("offer"))
    if o:
        out += f'<p>{esc(o["text"])} <a href="{esc(o["url"])}">{esc(o["link"])}</a></p>'
    others = [q for q in posts if q["slug"] != p["slug"]]
    others.sort(key=lambda q: q["category"] != p["category"])   # same category first, newest first
    if others:
        links = "<br>".join(f'<a href="{BASE}/{q["slug"]}/">{esc(q["title"])}</a>' for q in others[:3])
        out += f'<p><strong>اقرئي كمان:</strong><br>{links}</p>'
    return f'<div class="more">{out}</div>' if out else ""


def row(p):
    return (f'<a class="row st{" wide" if p.get("card") == "wide" else ""}" href="{BASE}/{p["slug"]}/">{cover_html(p, "im")}'
            f'<div><i>{esc(CATS[p["category"]]["name"])}</i><h3>{esc(p["title"])}</h3>'
            f'<p class="sum">{esc(p["tldr"])}</p><small>{ar_minutes(p.get("minutes", 5))}</small></div><span class="go">اقرئي ←</span></a>')


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(SRC / "assets", OUT / "assets")
    posts = load_posts()
    LIVE.update(p["category"] for p in posts)   # empty categories stay hidden until their first article
    H = CFG["home"]

    # home
    paras = "".join(f"<p>{esc(x)}</p>" for x in H["intro"])
    cats = "".join(
        f'<a class="cat" href="{BASE}/{k}/"><div class="circ" style="background:{v["bg"]}">{img_tag(v["img"], v["name"])}</div>'
        f'<b>{esc(v["name"])}</b><span>{esc(v["sub"])}</span></a>' for k, v in CATS.items() if k in LIVE)
    lst = "".join(row(p) for p in posts[:6]) or '<div class="empty st">أول مقالة قريب 🌱</div>'
    body = (f'<section class="hero st"><div><h1>{H["title_html"]}</h1>{paras}<a class="btn" href="#join">انضمي للرحلة</a></div>'
            f'<div class="scal">{img_tag(H["img"], H["img_alt"], eager=True)}</div></section>'
            f'<h2 class="h2">اختاري من فين تبدأي</h2><div class="cats n{len(LIVE)}">{cats}</div>'
            f'<h2 class="h2">آخر المقالات</h2><div class="list">{lst}</div>{join_box()}')
    (OUT / "index.html").write_text(page(CFG["site_title"], CFG["description"], body, "/"), encoding="utf-8")

    # categories
    for k, v in CATS.items():
        mine = [p for p in posts if p["category"] == k]
        lst = "".join(row(p) for p in mine) or '<div class="empty st">ما في مقالات هنا للحين… قريب 🌱</div>'
        body = (f'<div class="cathead"><div class="circ" style="background:{v["bg"]}">{img_tag(v["img"], v["name"], eager=True)}</div>'
                f'<h1>{esc(v["name"])}</h1><p>{esc(v["sub"])}</p></div><h2 class="h2">المقالات</h2><div class="list">{lst}</div>{join_box()}')
        d = OUT / k
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(page(f'{v["name"]} — عهود', v["sub"], body, f"/{k}/", v["img"], hide=k not in LIVE), encoding="utf-8")

    # articles
    for p in posts:
        c = CATS[p["category"]]
        ld = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["title"],
              "description": p["excerpt"], "datePublished": str(p["date"]), "inLanguage": "ar",
              "author": {"@type": "Person", "name": CFG["author"]},
              "image": CFG["url"].rstrip("/") + "/assets/img/" + p["cover"]}
        body = (f'<article class="paper st"><div class="top"><div><a class="tag" href="{BASE}/{p["category"]}/">{esc(c["name"])}</a>'
                f'<h1>{esc(p["title"])}</h1><div class="meta">{esc(CFG["author"])} · {ar_date(p["date"])} · {ar_minutes(p.get("minutes", 5))} قراءة</div></div>'
                f'{cover_html(p, "cover")}</div>'
                f'<div class="body">{render_body(p["body"])}{after_article(p, posts)}</div>{join_box(True)}</article>'
                f'<a class="back" href="{BASE}/">← كل المقالات</a>'
                f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>')
        d = OUT / p["slug"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(page(f'{p["title"]} — عهود', p["excerpt"], body, f'/{p["slug"]}/', p["cover"]), encoding="utf-8")

    # 404, robots, sitemap
    nf = f'<div class="cathead" style="padding:40px 0">{img_tag("thinking.webp", "", eager=True)}<h1>الصفحة هذي مو موجودة</h1><p><a class="btn" href="{BASE}/">ارجعي للرئيسية</a></p></div>'
    (OUT / "404.html").write_text(page("مو موجودة — عهود", "", nf, "/404"), encoding="utf-8")
    if TEST:
        (OUT / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    else:
        (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {CFG['url'].rstrip('/')}/sitemap.xml\n", encoding="utf-8")
        urls = ["/"] + [f"/{k}/" for k in CATS if k in LIVE] + [f'/{p["slug"]}/' for p in posts]
        sm = "".join(f"<url><loc>{CFG['url'].rstrip('/')}{u}</loc></url>" for u in urls)
        (OUT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>', encoding="utf-8")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    for f in (SRC / "root").glob("*"):   # files served at the site root (e.g. Google verification)
        shutil.copy(f, OUT / f.name)
    host = CFG["url"].split("://", 1)[-1].strip("/")
    if "github.io" not in host:   # custom domain for GitHub Pages
        (OUT / "CNAME").write_text(host + "\n", encoding="utf-8")
    print(f"built {len(posts)} post(s) -> {OUT}")


if __name__ == "__main__":
    build()
