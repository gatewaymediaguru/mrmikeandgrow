#!/usr/bin/env python3
"""Site shield: keeps this public repo public-safe. Standard library only; no keys, no network, no AI.

Everything pushed here, on ANY branch, can be read by anyone at once. So this runs in two places:
  - before a push from a Claude Code session (.claude/settings.json), which is the real gate;
  - on GitHub for every pull request, every push to main, and weekly (.github/workflows/checks.yml).

  shield.py                 check every tracked file
  shield.py --history       also check every line ever added in the history that is checked out
  shield.py --hook          read a Claude Code tool call on stdin; block an unsafe git push
  shield.py --self-test     prove each rule still catches what it should

Reports name the file, line and rule, NEVER the text that matched: these logs are public too.
"""
import hashlib
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]

# 1. Only these places and file types belong in this repo. Anything else is refused until it is added here on purpose.
ALLOWED = re.compile(
    r"^(?:[a-z0-9-]+\.html|sitemap\.xml|build\.py|README\.md|CLAUDE\.md|SECURITY\.md|\.nojekyll|\.gitignore"
    r"|posts/[a-z0-9-]+\.html|content/posts\.json|content/pages/[a-z0-9-]+\.html"
    r"|assets/(?:[\w-]+/)*[\w.-]+\.(?:css|js|png|jpg|jpeg|webp|svg|ico)"
    r"|media/\.gitkeep|media/(?:[\w-]+/)?[^/]+\.(?:mp3|mp4|jpg|jpeg|png|webp)|media/playlist\.json"
    r"|\.github/(?:dependabot\.yml|scripts/[\w-]+\.py|workflows/[\w-]+\.yml)|\.claude/settings\.json)$")
# 2. Names that mean "not ready to be public".
UNREADY = re.compile(r"(?:^|[/_ -])(?:(?i:held|drafts?|private|internal|confidential|superseded)(?:[/_ .-]|$)|(?:READY|WORKING)_)")

SECRETS = [
    ("a webhook address", r"https://hook\.[a-z0-9.]*make\.com/[A-Za-z0-9]{10,}|https://hooks\.(?:slack|zapier)\.com/\S{10,}"),
    ("a script deploy address", r"https://script\.google\.com/macros/s/[A-Za-z0-9_-]{20,}"),
    ("a Google API key", r"AIza[0-9A-Za-z_-]{35}"),
    ("an AI provider key", r"sk-ant-[A-Za-z0-9_-]{20,}|sk-(?:proj-)?[A-Za-z0-9]{32,}"),
    ("a Stripe key", r"\b[rs]k_(?:live|test)_[A-Za-z0-9]{16,}|whsec_[A-Za-z0-9]{16,}"),
    ("a GitHub token", r"(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}"),
    ("an AWS key", r"\bAKIA[0-9A-Z]{16}\b"),
    ("a private key", r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----"),
    ("a value assigned to a secret", r"(?i)(?:secret|token|api_?key|password)[\"']?\s*[:=,]\s*[\"'][A-Za-z0-9_\-]{16,}[\"']"),
]
PRIVATE = [
    ("a private Google Drive or Docs link", r"https?://(?:docs|drive|sheets)\.google\.com/(?!forms/)\S+"),
    ("a phone number", r"(?<![\w.-])(?:\+?1[ .-])?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?![\w-])"),
    ("a street address", r"\b\d{2,5} (?:[NSEW]\.? )?[A-Z][a-z]+(?: [A-Z][a-z]+)? (?:Street|St\.|Avenue|Ave\.?|Road|Rd\.?|Drive|Blvd\.?|Boulevard|Lane|Ln\.?)\b"),
]
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}")
EMAIL_OK = {"gatewaymediaguru@gmail.com", "noreply@anthropic.com"}   # the public contact address
# 3. Names that never appear here. Kept as fingerprints so this file does not publish the list.
FINGERPRINTS = {4: {"9f5d556025a347e06857bed1f139c69c2c85c4197deeea5ec7f36b075800b42d"}, 2: {"771673b35b03f593cbc9285b877104b42304d100bfecdee4d32c201732d7f6b3",
                       "967aa4216eb99f41d52a43eb8a7f5beff90b2958a57bf85dda8e5be7405d3ec4"}}
SELF = ".github/scripts/shield.py"


def fingerprint(words):
    return hashlib.sha256(("shield-v1:" + " ".join(words)).encode()).hexdigest()


def text_problems(text):
    """Yields (line number, rule). Never the matched text."""
    for n, line in enumerate(text.splitlines(), 1):
        for label, pat in SECRETS + PRIVATE:
            if re.search(pat, line):
                yield n, label
        if any(m.lower() not in EMAIL_OK for m in EMAIL.findall(line)):
            yield n, "an email address that is not the public contact"
    # names may be split over lines or tags, so they are checked on the words of the whole text
    words = [(m.group(0).lower(), m.start()) for m in re.finditer(r"[A-Za-z0-9]+", re.sub(r"<[^>]*>", lambda m: " " * len(m.group(0)), text))]
    for size, prints in FINGERPRINTS.items():
        for i in range(len(words) - size + 1):
            if fingerprint([w for w, _ in words[i:i + size]]) in prints:
                yield text.count("\n", 0, words[i][1]) + 1, "a name that is never public"


def path_problems(name):
    if UNREADY.search(name):
        return "the name says it is not ready to be public (held, draft, working, private...). Keep it in the private repo"
    if not ALLOWED.match(name):
        return "not an approved place or file type for the public site"
    return None


def media_problems(name, data):
    """GPS or camera details inside pictures."""
    low = name.lower()
    if low.endswith((".jpg", ".jpeg", ".webp")) and re.search(rb"Exif\x00\x00|EXIF", data[:200000]):
        return "a picture that still carries camera details (EXIF, possibly location). Re-save it without them"
    if low.endswith(".png") and b"eXIf" in data:
        return "a picture that still carries camera details (EXIF, possibly location). Re-save it without them"
    return None


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout


def check_ref(ref=None):
    """Every file at a commit, or the working tree's tracked files."""
    out = []
    names = git("ls-tree", "-r", "--name-only", "-z", ref) if ref else git("ls-files", "-z")
    for name in filter(None, names.decode().split("\0")):
        why = path_problems(name)
        if why:
            out.append(f"{name}: {why}.")
            continue
        if name.endswith((".mp3", ".mp4")):
            continue
        try:
            data = git("show", f"{ref}:{name}") if ref else (ROOT / name).read_bytes()
        except (OSError, subprocess.CalledProcessError):
            continue
        why = media_problems(name, data)
        if why:
            out.append(f"{name}: {why}.")
        if name == SELF:
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        out += [f"{name}:{n}: contains {rule}." for n, rule in text_problems(text)]
    return out


def check_added(rev_args):
    """Lines and file names added by commits. What was pushed once stays readable, even if removed later."""
    out, commit, name = set(), "", ""
    log = git("log", "-p", "--no-color", "--no-ext-diff", "--format=commit %H", *rev_args).decode("utf-8", "replace")
    block = []

    def flush():
        if block and name != SELF:
            for _, rule in text_problems("\n".join(block)):
                out.add(f"commit {commit}, {name}: contains {rule}.")
        block.clear()
    for line in log.splitlines():
        if re.fullmatch(r"commit [0-9a-f]{40}", line):
            flush(); commit = line[7:17]
        elif line.startswith("diff --git "):
            flush(); name = line.rsplit(" b/", 1)[-1]
        elif line.startswith("+") and not line.startswith("+++ "):
            block.append(line[1:])
    flush()
    return sorted(out)


def unpushed_problems():
    """Every commit that a push would make public, on any branch, plus the files at each branch tip."""
    out = check_ref()
    new = ["--branches", "HEAD", "--not", "--remotes=origin"]
    out += check_added(new)
    for sha in git("rev-list", *new).decode().split():
        for n in filter(None, git("diff-tree", "--root", "-r", "-m", "--no-commit-id", "--name-only", "--diff-filter=AMR", "-z", sha).decode().split("\0")):
            why = path_problems(n)
            if why:
                out.append(f"commit {sha[:10]}, {n}: {why}.")
    return sorted(set(out))


def hook():
    """Claude Code PreToolUse: refuse a git push that would publish something unsafe."""
    try:
        cmd = json.load(sys.stdin).get("tool_input", {}).get("command", "")
    except ValueError:
        return 0
    if not re.search(r"\bgit\b[^\n;|&]*\bpush\b", cmd):
        return 0
    try:
        bad = unpushed_problems()
    except Exception as e:                       # a guard that cannot run must not wave things through
        bad = [f"the shield could not run ({type(e).__name__}); fix that first."]
    if bad:
        print("Site shield: push blocked. This repo is public on every branch.\n  - " + "\n  - ".join(bad[:20]), file=sys.stderr)
        return 2
    return 0


def self_test():
    hits = lambda t: [r for _, r in text_problems(t)]
    must = {
        "webhook": "https://hook.us2.make.com/" + "a1" * 10, "stripe": "sk_" + "live_" + "a" * 24, "github": "ghp_" + "a" * 36,
        "drive": "https://docs.google.com/" + "document/d/abc/edit", "phone": "call 314-" + "555-0100",
        "email": "someone@" + "example.org", "street": "123 Main " + "Street",
    }
    bad = [k for k, v in must.items() if not hits(v)]
    clean = ["https://mrmikeandgrow.gumroad.com", "2026-12-22", "gatewaymediaguru@gmail.com", "Tree of Life", "0 0 100 100", "https://docs.google.com/forms/d/x"]
    bad += ["false alarm: " + c for c in clean if hits(c)]
    bad += ["path " + p for p in ("content/held/app.html", "media/DRAFT_song.mp3", "notes.docx", "media/READY_song.mp3", "assets/plan.pdf") if not path_problems(p)]
    bad += ["path refused " + p for p in ("index.html", "ark-jordan-ready.html", "media/grow-harder/Game_On.mp3", "media/a/Super_Ready.mp3", "assets/logos/fuss_192.png") if path_problems(p)]
    if not media_problems("a.jpg", b"\xff\xd8\xff\xe1\x00\x10Exif\x00\x00"):
        bad.append("exif")
    global FINGERPRINTS
    keep, FINGERPRINTS = FINGERPRINTS, {3: {fingerprint(["secret", "oak", "name"])}}
    if not hits("the <b>Secret</b>\nOak name"):
        bad.append("fingerprint")
    FINGERPRINTS = keep
    print("Self-test " + ("FAILED: " + ", ".join(bad) if bad else "passed."))
    return 1 if bad else 0


if __name__ == "__main__":
    if "--hook" in sys.argv:
        sys.exit(hook())
    if "--self-test" in sys.argv:
        sys.exit(self_test())
    found = check_ref()
    if "--history" in sys.argv:
        found += check_added(["HEAD"])
    if found:
        print("Site shield FAILED (matched text is left out on purpose):\n  - " + "\n  - ".join(found))
        sys.exit(1)
    print("Site shield passed: approved files only, no keys, no private links or contact details, no private names, no camera details.")
