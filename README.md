# Mr. Mike and Grow

The public home page for Mr. Mike: blog, shop links, bio, and the In The Air and Gateway Mogul Media pages. It is hosted free on GitHub Pages.

**Everything in this repo is public.** Never add keys, webhook addresses, private documents, or anything about the private layer of the ecosystem.

## How it's built
- `content/pages/*.html`: page bodies. The first line holds the title, description, menu key and color theme.
- `content/posts.json`: blog posts, newest first. Each one becomes `posts/<slug>.html`.
- `assets/site.css`: one stylesheet, designed mobile-first, that works on phones and computers.
- Run `python3 build.py` (no packages needed), then commit the built `.html` files and `sitemap.xml`.

## Adding a post
Add an entry to `content/posts.json` with `"published": true`, then run `python3 build.py`. Arbol's post-everywhere flow (work orders WO-061 and WO-062) does this automatically for approved posts.

A post's link preview (Open Graph image) is its `"image"` if set; otherwise its program's logo from `assets/logos/` (matched on `"program"`), otherwise the signature. The browser-tab icon is the Mr. Mike avatar (`assets/icons/`), except on Ark Jordan, F.U.S.S., Hearthland and Fish & Loaves pages and posts, which use their own logo.

## Rules
Follow the Partner Board LOGIC_BOARD rules "Public look", "Public and private", "Funnels: custom HTML pages" and "Social: one post, every platform". Every page goes live only with Michael's yes.
