# Mr. Mike and Grow

The public home page for Mr. Mike: blog, shop links, bio, and the In The Air and Gateway Mogul Media pages. It is hosted free on GitHub Pages.

**Everything in this repo is public.** Never add keys, webhook addresses, private documents, or anything about the private layer of the ecosystem.

**Unmerged branches and pull requests are public too.** Nothing unfinished or held goes here; see `CLAUDE.md`. `.github/scripts/shield.py` checks every pull request.

## How it's built
- `content/pages/*.html`: page bodies. The first line holds the title, description, menu key and color theme.
- `content/posts.json`: blog posts, newest first. Each one becomes `posts/<slug>.html`.
- `assets/site.css`: one stylesheet, designed mobile-first, that works on phones and computers.
- Run `python3 build.py` (no packages needed), then commit the built `.html` files and `sitemap.xml`.

## Adding a post
Add an entry to `content/posts.json` with `"published": true`, then run `python3 build.py`. To take a post down, set its `"published"` to `false`, delete `posts/<slug>.html`, and rebuild.

**Automatic posts (WO-061, WO-062).** When Michael ticks Approved on the post queue, Make starts `.github/workflows/publish-post.yml` with that one post. `.github/scripts/add_post.py` checks it (shield rules, retired words, safe links), re-saves its picture without camera details, rebuilds the site and publishes the page. A post that breaks a rule is refused and nothing changes. The log is public, so it names the rule and never shows the post. In the post text a blank line starts a paragraph, `- ` makes a list, `## ` a heading and `**bold**` bold.

A post's link preview (Open Graph image) is its `"image"` if set; otherwise its program's logo from `assets/logos/` (matched on `"program"`), otherwise the signature. The browser-tab icon is the Mr. Mike avatar (`assets/icons/`), except on Ark Jordan, F.U.S.S., Hearthland and Fish & Loaves pages and posts, which use their own logo.

## Media player
Every page carries the media player (`assets/media-player.js` and `.css`, added by `build.py`). It plays every mp3 and mp4 in the `media/` folder, in name order.
- On the home page it sits under the intro and starts with the sound off; one tap turns the sound on. On other pages it is a small bar at the bottom, and it keeps playing as visitors move around the site until they pause it or close it.
- To add a song or video, upload it to `media/` (each file under 100 MB). Start names with `01_`, `02_` ... to set the order; the number is hidden.
- Albums: each folder inside `media/` is an album, e.g. `media/grow-harder/` shows as "Grow Harder". Put the album's songs and a `cover.jpg` in it. Albums play in folder-name order.
- The Season 1 anthem lives in `media/00_season-1-anthem/`. The `00_` puts it ahead of every album, so it is always the first song when a visitor arrives (the number is hidden; the heading reads "Season 1 Anthem"). Keep new album folder names starting with a letter, or with a number above 00.
- Cover art: a picture with the same name (`Song.mp3` + `Song.jpg`) wins, then the art saved inside the mp3, then `media/cover.jpg`. The title and artist saved in the mp3 are shown when present.
- The home-page section stays hidden while `media/` is empty.
- On Ark Jordan, F.U.S.S., Hearthland and Fish & Loaves pages the bar hides cover art and video pictures (the avatar rule); the sound keeps playing.
- `player.html` is a stand-alone copy for embedding in another page: `player.html?folder=media`.

## Rules
Follow the Partner Board LOGIC_BOARD rules "Public look", "Public and private", "Funnels: custom HTML pages" and "Social: one post, every platform". Every page goes live only with Michael's yes.
