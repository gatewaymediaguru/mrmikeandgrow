#!/usr/bin/env python3
"""Turns one approved post into a blog page (WO-062). Used by .github/workflows/publish-post.yml.

  add_post.py            read the post from the GitHub event (GITHUB_EVENT_PATH), check it, add it, rebuild the site
  add_post.py --self-test

Logs here are public, so this script NEVER prints the post itself: only its slug, or the name of the rule that refused it.
Everything is checked before any file changes, so a refused post leaves the site exactly as it was.

The post (client_payload.post, or post_b64 with every value in base64): id, slug, title, text, program, cta_text, cta_url, campaign, image_sha, image_alt.
image_sha is a picture already stored in this repo as a loose git object; it is re-saved as a clean JPEG (no camera details).
"""
import base64, datetime, html, io, json, os, pathlib, re, subprocess, sys, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import shield  # noqa: E402

SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
RETIRED = re.compile(r"\bsovereign(?:ty)?\b", re.I)
LIMITS = {"id": 60, "slug": 80, "title": 120, "text": 20000, "program": 60, "cta_text": 60, "cta_url": 500, "campaign": 60, "image_sha": 40, "image_alt": 300}


class Refused(Exception):
    """The message names a rule, never the text."""


def https(url):
    u = urllib.parse.urlsplit(url)
    return u.scheme == "https" and bool(u.hostname) and "." in u.hostname and not u.username and not re.search(r"[\s\"'<>]", url)


def inline(s):
    """Plain text to safe HTML: links and **bold** only."""
    s = html.escape(s, quote=True)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    return re.sub(r"https://[^\s<]*[^\s<.,;:!?)]", lambda m: f'<a href="{m.group(0)}">{m.group(0)}</a>', s)


def body_html(text):
    """Blank line = new paragraph. Lines starting "- " = list. A line starting "## " = heading."""
    out = []
    for block in re.split(r"\n\s*\n", text.strip()):
        para = []

        def flush(kind=None):
            if para:
                out.append("<p>" + "<br>".join(map(inline, para)) + "</p>")
                para.clear()
        items = []
        for line in (x.strip() for x in block.splitlines()):
            if line.startswith("- "):
                flush(); items.append(f"<li>{inline(line[2:])}</li>"); continue
            if items:
                out.append('<ul class="clean">' + "".join(items) + "</ul>"); items = []
            if line.startswith("## "):
                flush(); out.append(f"<h2>{inline(line[3:])}</h2>")
            elif line:
                para.append(line)
        flush()
        if items:
            out.append('<ul class="clean">' + "".join(items) + "</ul>")
    return "".join(out)


def tagged(url, campaign):
    """Adds utm tags, keeping whatever the link already has."""
    u = urllib.parse.urlsplit(url)
    q = [(k, v) for k, v in urllib.parse.parse_qsl(u.query, keep_blank_values=True) if k not in ("utm_source", "utm_campaign")]
    q += [("utm_source", "website")] + ([("utm_campaign", campaign)] if campaign else [])
    return urllib.parse.urlunsplit(u._replace(query=urllib.parse.urlencode(q)))


def decoded(raw):
    """Make sends each value in base64, so quotes and line breaks in a post can't break the request."""
    if not isinstance(raw, dict):
        raise Refused("the request carries no post")
    try:
        return {k: base64.b64decode(str(v or ""), validate=True).decode("utf-8") for k, v in raw.items()}
    except ValueError:
        raise Refused("the request is garbled") from None


def entry_from(raw, today):
    """Checks the post and returns (posts.json entry, picture id)."""
    if not isinstance(raw, dict):
        raise Refused("the request carries no post")
    p = {}
    for k, limit in LIMITS.items():
        v = raw.get(k)
        v = "" if v is None else str(v).replace("\r\n", "\n").strip()
        if len(v) > limit:
            raise Refused(f"{k} is longer than {limit} characters")
        p[k] = v
    for k in ("id", "slug", "title", "text"):
        if not p[k]:
            raise Refused(f"{k} is empty")
    if not SLUG.fullmatch(p["slug"]):
        raise Refused("the slug may hold only small letters, numbers and single dashes")
    if not re.fullmatch(r"[\w-]+", p["id"]):
        raise Refused("the post ID may hold only letters, numbers, dashes and underscores")
    if p["cta_url"] and not https(p["cta_url"]):
        raise Refused("the link is not a plain https address")
    if p["image_sha"] and not re.fullmatch(r"[0-9a-f]{40}", p["image_sha"]):
        raise Refused("the picture ID is not valid")
    everything = "\n".join(p.values())
    for _, rule in shield.text_problems(everything):
        raise Refused(f"the post contains {rule}")
    if RETIRED.search(everything):
        raise Refused("the post uses a retired word (see the language rule)")
    lines = p["text"].splitlines()
    if lines[0].strip().lstrip("# ") == p["title"]:       # the title was the first line of the text
        p["text"] = "\n".join(lines[1:]).strip()
    plain = re.sub(r"\s+", " ", re.sub(r"\*\*|^## |^- ", "", p["text"], flags=re.M)).strip()
    if not plain:
        raise Refused("there is no text under the title")
    summary = plain if len(plain) <= 155 else plain[:155].rsplit(" ", 1)[0].rstrip(",;:.") + "..."
    e = {"post_id": p["id"], "slug": p["slug"], "title": p["title"], "date": today.isoformat(),
         "date_label": f"{today:%B} {today.day}, {today.year}", "program": p["program"] or "From Mr. Mike",
         "summary": summary, "published": True, "body_html": body_html(p["text"])}
    if p["cta_url"]:
        e["cta_text"], e["cta_url"] = p["cta_text"] or "Learn more", tagged(p["cta_url"], p["campaign"])
    if p["image_sha"]:
        e["image"], e["image_alt"] = f"assets/posts/{p['slug']}.jpg", p["image_alt"]
    return e, p["image_sha"]


def place(posts, e):
    """Newest first. The same post sent twice changes nothing; a different post never overwrites a page."""
    for old in posts:
        if old["slug"] == e["slug"]:
            if old.get("post_id") == e["post_id"]:
                return None
            raise Refused("another post already uses this title; change the title")
        if old.get("post_id") == e["post_id"]:
            return None
    return [e] + posts


def clean_jpeg(data):
    """Re-saves a picture as a JPEG Instagram and link previews accept: upright, at most 1440 wide, no camera details."""
    from PIL import Image, ImageOps
    Image.MAX_IMAGE_PIXELS = 60_000_000
    try:
        im = Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "WEBP"])
        im = ImageOps.exif_transpose(im).convert("RGBA")
    except Exception:
        raise Refused("the picture is not a JPG, PNG or WebP that can be opened") from None
    flat = Image.new("RGB", im.size, "white")
    flat.paste(im, mask=im.getchannel("A"))
    if flat.width > 1440:
        flat = flat.resize((1440, round(flat.height * 1440 / flat.width)), Image.LANCZOS)
    out = io.BytesIO()
    flat.save(out, "JPEG", quality=88, optimize=True)
    return out.getvalue()


def fetch_blob(sha):
    req = urllib.request.Request(f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/git/blobs/{sha}",
                                 headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"], "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return base64.b64decode(json.load(r)["content"])
    except Exception as x:
        raise Refused(f"the picture could not be read ({type(x).__name__})") from None


def say(**kv):
    with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as f:
        f.writelines(f"{k}={v}\n" for k, v in kv.items())


def main():
    event = json.loads(pathlib.Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    payload = event.get("client_payload") or {}
    raw = decoded(payload["post_b64"]) if "post_b64" in payload else payload.get("post")
    e, sha = entry_from(raw, datetime.datetime.now(ZoneInfo("America/Chicago")).date())
    store = ROOT / "content/posts.json"
    posts = place(json.loads(store.read_text()), e)
    say(slug=e["slug"], changed="no" if posts is None else "yes", dry="yes" if payload.get("dry_run") else "no")
    if posts is None:
        print(f"Already published, nothing to do: {e['slug']}"); return 0
    picture = clean_jpeg(fetch_blob(sha)) if sha else None
    if picture:
        (ROOT / "assets/posts").mkdir(parents=True, exist_ok=True)
        (ROOT / e["image"]).write_bytes(picture)
    store.write_text(json.dumps(posts, indent=2, ensure_ascii=False) + "\n")
    subprocess.run([sys.executable, "-I", str(ROOT / "build.py")], check=True, cwd=ROOT)
    print(f"Ready: posts/{e['slug']}.html")
    return 0


def self_test():
    day, bad = datetime.date(2027, 1, 5), []
    good = {"id": "P-1", "slug": "a-good-day", "title": "A good day", "text": "A good day\n\nHi **you** <script>x</script>.\n\n- one\n- two\n\n## Next\nSee https://example.com/a?b=1&c=2.",
            "program": "Born Super", "cta_url": "https://example.com/p?x=1", "campaign": "jan", "image_sha": "a" * 40, "image_alt": "A garden"}
    e, sha = entry_from(good, day)
    want = ('<p>Hi <strong>you</strong> &lt;script&gt;x&lt;/script&gt;.</p><ul class="clean"><li>one</li><li>two</li></ul><h2>Next</h2>'
            '<p>See <a href="https://example.com/a?b=1&amp;c=2">https://example.com/a?b=1&amp;c=2</a>.</p>')
    if e["body_html"] != want: bad.append("body")
    if e["cta_url"] != "https://example.com/p?x=1&utm_source=website&utm_campaign=jan": bad.append("tags")
    if e["date_label"] != "January 5, 2027" or e["image"] != "assets/posts/a-good-day.jpg": bad.append("fields")
    if [x["slug"] for x in place([{"slug": "old"}], e)] != ["a-good-day", "old"]: bad.append("order")
    if place([e], e) is not None: bad.append("sent twice")

    def refuses(name, fn):
        try: fn(); bad.append(name + " got through")
        except Refused as r:
            if "555" in str(r): bad.append(name + " leaked text")
    for name, change in {"no text": {"text": ""}, "title only": {"text": "A good day"}, "bad slug": {"slug": "../x"}, "http link": {"cta_url": "http://example.com"},
                         "script link": {"cta_url": "javascript:alert(1)"}, "phone": {"text": "call 314-" + "555-0100"}, "drive link": {"text": "https://drive.goo" + "gle.com/file/d/abc"},
                         "retired word": {"title": "Sover" + "eign day"}, "long title": {"title": "x" * 121}, "bad picture id": {"image_sha": "main"}, "bad id": {"id": "a b"}}.items():
        refuses(name, lambda: entry_from({**good, **change}, day))
    refuses("title clash", lambda: place([{"slug": "a-good-day", "post_id": "P-0"}], e))
    if decoded({"t": "SGkg4oCcZ3LDvG7igJ0=", "u": None}) != {"t": "Hi \u201cgr\u00fcn\u201d", "u": ""}: bad.append("base64")
    refuses("garbled", lambda: decoded({"t": "%%"}))
    refuses("no post", lambda: entry_from(None, day))
    try:
        from PIL import Image
    except ImportError:
        print("(picture tests skipped: Pillow is not installed)")
    else:
        buf = io.BytesIO(); ex = Image.Exif(); ex[0x010F] = "Camera"
        Image.new("RGB", (3000, 1500), "green").save(buf, "JPEG", exif=ex)
        out = clean_jpeg(buf.getvalue())
        if Image.open(io.BytesIO(out)).size != (1440, 720) or shield.media_problems("a.jpg", out): bad.append("picture")
        refuses("not a picture", lambda: clean_jpeg(b"<svg/>"))
    print("Self-test " + ("FAILED: " + ", ".join(bad) if bad else "passed."))
    return 1 if bad else 0


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        sys.exit(self_test())
    try:
        sys.exit(main())
    except Refused as r:
        print(f"::error::Post refused, nothing published: {r}.")
        sys.exit(1)
