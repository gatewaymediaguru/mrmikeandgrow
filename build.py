#!/usr/bin/env python3
"""Builds the Mr. Mike and Grow site from content/ into plain HTML files.

No packages needed. Run:  python3 build.py
- Pages: content/pages/*.html  (first line: <!-- title | description | nav-key | body-class -->)
- Posts: content/posts.json    (newest first; each post becomes posts/<slug>.html)
Arbol's post-everywhere flow (WO-061/062) adds a post by appending to posts.json and running this script.
"""
import json, html, os, re, pathlib

ROOT = pathlib.Path(__file__).parent
SITE = "Mr. Mike and Grow"
BASE_URL = os.environ.get("SITE_URL", "https://gatewaymediaguru.github.io/mrmikeandgrow")
STORE = "https://mrmikeandgrow.gumroad.com"

NAV = [("home", "Home", "index.html"), ("blog", "Blog", "blog.html"), ("shop", "Shop", "shop.html"),
       ("tools", "Free tools", "tools.html"), ("about", "About", "about.html"), ("ita", "In The Air", "in-the-air.html"),
       ("gmm", "Gateway Mogul Media", "gateway-mogul-media.html")]

# Site icon (Michael, Dec 20): the Mr. Mike avatar. LOGO_REGISTRY: the avatar never appears on Ark Jordan, F.U.S.S.,
# Hearthland or Fish & Loaves material, so those pages and posts carry their own program logo instead.
AVATAR_ICON = {"ico": "assets/icons/mr-mike.ico", "png32": "assets/icons/mr-mike-32.png", "png192": "assets/icons/mr-mike-192.png",
               "apple": "assets/icons/mr-mike-apple-touch-180.png"}
NO_AVATAR = [(r"ark jordan|ark-jordan|f\.?u\.?s\.?s", "ark_jordan"), (r"hearthland|eco pill|nature lab", "hearthland"),
             (r"fish (&|and) loaves|fish-and-loaves", "fish_and_loaves")]

def icon_for(*text):
    """The icon set for a page or post: the avatar, or the program logo where the avatar is not allowed."""
    t = " ".join(x or "" for x in text).lower()
    for pat, logo in NO_AVATAR:
        if re.search(pat, t):
            return {"png32": f"assets/logos/{logo}_192.png", "png192": f"assets/logos/{logo}_192.png", "apple": f"assets/logos/{logo}_192.png"}
    return AVATAR_ICON

# WO-067 part 5: a post's preview image (Open Graph) is its own "image" if set, else its program's logo, else the signature.
PROGRAM_LOGOS = [(r"f\.?u\.?s\.?s", "fuss"), (r"ark jordan", "ark_jordan"), (r"born super", "born_super"), (r"launch lab", "launch_lab"),
                 (r"leadership launchpad|hero'?s field guide", "leadership_launchpad"), (r"in the air|hero lab", "in_the_air"),
                 (r"gateway mogul|sound lab", "gateway_mogul_media"), (r"horizon co", "horizon_co"), (r"eco pill", "eco_pill"),
                 (r"nature lab", "nature_lab"), (r"hearthland", "hearthland"), (r"fish (&|and) loaves", "fish_and_loaves")]

def post_image(p):
    if p.get("image"):
        return p["image"]
    t = (p.get("program") or "").lower()
    for pat, logo in PROGRAM_LOGOS:
        if re.search(pat, t):
            return f"assets/logos/{logo}_512.png"
    return "assets/signature.jpg"

def page(title, desc, key, body_class, content, depth=0, og_image="assets/signature.jpg", icon=None):
    up = "../" * depth
    icon = icon or AVATAR_ICON
    icons = ((f'<link rel="icon" href="{up}{icon["ico"]}" sizes="any">\n' if "ico" in icon else "") +
             f'<link rel="icon" type="image/png" sizes="32x32" href="{up}{icon["png32"]}">\n'
             f'<link rel="icon" type="image/png" sizes="192x192" href="{up}{icon["png192"]}">\n'
             f'<link rel="apple-touch-icon" href="{up}{icon["apple"]}">')
    nav = "".join(
        f'<li><a href="{up}{href}"{" aria-current=page" if k == key else ""}>{label}</a></li>'
        for k, label, href in NAV)
    full_title = SITE if title == SITE else f"{title} | {SITE}"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(full_title)}</title>
<meta name="description" content="{html.escape(desc)}">
<meta property="og:title" content="{html.escape(full_title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:type" content="website">
<meta property="og:image" content="{BASE_URL}/{og_image}">
<meta name="twitter:card" content="summary_large_image">
{icons}
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cinzel:wght@600;700&family=Nunito:wght@400;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{up}assets/site.css">
<link rel="stylesheet" href="{up}assets/media-player.css">
</head>
<body class="{body_class}">
<a class="skip" href="#main">Skip to content</a>
<header class="site"><div class="wrap">
  <a class="brand" href="{up}index.html">Mr. Mike <span>and Grow</span></a>
  <button class="menu-btn" aria-expanded="false" aria-controls="nav" onclick="var n=document.getElementById('nav');var o=n.classList.toggle('open');this.setAttribute('aria-expanded',o)">Menu</button>
  <nav class="main" id="nav" aria-label="Main"><ul>{nav}</ul></nav>
</div></header>
<main id="main">
{content}
</main>
<footer class="site"><div class="wrap">
  <span>&copy; 2026 Mr. Mike and Grow</span>
  <span><a href="{STORE}">Shop on Gumroad</a> &middot; <a href="{up}privacy.html">Privacy</a> &middot; <a href="mailto:gatewaymediaguru@gmail.com">Contact</a></span>
</div></footer>
<script src="{up}assets/media-player.js" defer></script>
</body>
</html>
"""

def post_card(p, up=""):
    return (f'<article class="card"><span class="meta">{html.escape(p["date_label"])} &middot; {html.escape(p["program"])}</span>'
            f'<h3><a href="{up}posts/{p["slug"]}.html">{html.escape(p["title"])}</a></h3>'
            f'<p>{html.escape(p["summary"])}</p></article>')

def main():
    posts = json.loads((ROOT / "content/posts.json").read_text())
    posts = [p for p in posts if p.get("published")]
    cards = "".join(post_card(p) for p in posts) or '<p class="card">The first post is on its way.</p>'
    latest = "".join(post_card(p) for p in posts[:3]) or '<p class="card">The first post is on its way.</p>'
    for f in sorted((ROOT / "content/pages").glob("*.html")):
        raw = f.read_text()
        head, body = raw.split("\n", 1)
        title, desc, key, cls = [x.strip() for x in re.match(r"<!--(.*)-->", head).group(1).split("|")]
        body = body.replace("{{LATEST_POSTS}}", latest).replace("{{ALL_POSTS}}", cards).replace("{{STORE}}", STORE)
        (ROOT / f.name).write_text(page(title, desc, key, cls, body, icon=icon_for(f.stem, title)))
    (ROOT / "posts").mkdir(exist_ok=True)
    for p in posts:
        cta = ""
        if p.get("cta_url"):
            cta = f'<div class="actions"><a class="btn gold" href="{html.escape(p["cta_url"])}">{html.escape(p.get("cta_text","Learn more"))}</a></div>'
        pic = f'<img class="post-pic" src="../{html.escape(p["image"])}" alt="{html.escape(p.get("image_alt", ""))}">' if p.get("image") else ""
        vid = ""
        if p.get("video"):  # a video made for this post; "video_poster" is the still shown before play
            vid = (f'<figure class="post-video"><video controls playsinline preload="metadata" poster="../{html.escape(p.get("video_poster", ""))}" aria-label="{html.escape(p.get("video_label", p["title"]))}">'
                   f'<source src="../{html.escape(p["video"])}" type="video/mp4"></video><figcaption>{html.escape(p.get("video_note", ""))}</figcaption></figure>')
        body = (f'<article class="post"><p class="eyebrow">{html.escape(p["program"])}</p><h1>{html.escape(p["title"])}</h1>'
                f'<p class="meta">{html.escape(p["date_label"])} &middot; Mr. Mike</p>{pic}{vid}{p["body_html"]}{cta}'
                f'<p><a href="../blog.html">&larr; All posts</a></p></article>')
        (ROOT / "posts" / f'{p["slug"]}.html').write_text(page(p["title"], p["summary"], "blog", p.get("body_class", ""), body, depth=1, og_image=post_image(p), icon=icon_for(p.get("program"), p["title"])))
    urls = ["index.html", "blog.html", "shop.html", "tools.html", "ark-jordan-ready.html", "about.html", "in-the-air.html", "birthdays.html", "gateway-mogul-media.html"] + [f'posts/{p["slug"]}.html' for p in posts]
    (ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
        "".join(f"  <url><loc>{BASE_URL}/{u}</loc></url>\n" for u in urls) + "</urlset>\n")
    print(f"built {len(list((ROOT/'content/pages').glob('*.html')))} pages and {len(posts)} posts")

if __name__ == "__main__":
    main()
