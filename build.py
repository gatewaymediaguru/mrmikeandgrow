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

def page(title, desc, key, body_class, content, depth=0, og_image="assets/signature.jpg"):
    up = "../" * depth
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
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cinzel:wght@600;700&family=Nunito:wght@400;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{up}assets/site.css">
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
        (ROOT / f.name).write_text(page(title, desc, key, cls, body))
    (ROOT / "posts").mkdir(exist_ok=True)
    for p in posts:
        cta = ""
        if p.get("cta_url"):
            cta = f'<div class="actions"><a class="btn gold" href="{html.escape(p["cta_url"])}">{html.escape(p.get("cta_text","Learn more"))}</a></div>'
        body = (f'<article class="post"><p class="eyebrow">{html.escape(p["program"])}</p><h1>{html.escape(p["title"])}</h1>'
                f'<p class="meta">{html.escape(p["date_label"])} &middot; Mr. Mike</p>{p["body_html"]}{cta}'
                f'<p><a href="../blog.html">&larr; All posts</a></p></article>')
        (ROOT / "posts" / f'{p["slug"]}.html').write_text(page(p["title"], p["summary"], "blog", p.get("body_class", ""), body, depth=1))
    urls = ["index.html", "blog.html", "shop.html", "tools.html", "launchpad-app.html", "ark-jordan-ready.html", "about.html", "in-the-air.html", "gateway-mogul-media.html"] + [f'posts/{p["slug"]}.html' for p in posts]
    (ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
        "".join(f"  <url><loc>{BASE_URL}/{u}</loc></url>\n" for u in urls) + "</urlset>\n")
    print(f"built {len(list((ROOT/'content/pages').glob('*.html')))} pages and {len(posts)} posts")

if __name__ == "__main__":
    main()
