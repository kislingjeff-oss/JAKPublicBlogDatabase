#!/usr/bin/env python3
"""Add new posts from Jeff's active blogs to the Journal Research Desk.

Run once a day by .github/workflows/update-desk.yml. For each blog in
LIVE_BLOGS (Channels Into Knowledge and Autonomous Warfare) it reads every
post and rebuilds that blog's entries in desk/index.html, so new posts are
added and edited or deleted posts are updated. A live blog the desk does not
have yet is added to the list of blogs. Posts from the other blogs stay
exactly as they are.

When a new post is a copy of an article from another blog, the older copy is
taken out of the list and linked from the new post under "Also published at",
so each article still appears once. A post folded into another this way is
not brought back on later runs.

Safety: if a blog cannot be read, or it returns far fewer posts than the
desk already has for it, that blog's entries are left as they are. If no
live blog can be read, nothing is written and the run fails.

Run by hand:  python3 scripts/update_desk.py
Needs:        pip install beautifulsoup4 markdownify
"""
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from bs4 import BeautifulSoup
from markdownify import MarkdownConverter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from age_rating import rate  # suggested youth-group age

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DESK = os.path.join(ROOT, "desk")
TEMPLATE = os.path.join(DESK, "template.html")
OUTPUT = os.path.join(DESK, "index.html")

# Blogs read on every run. "about" is used only when the blog is new to the desk.
LIVE_BLOGS = [
    {"name": "Channels Into Knowledge", "site": "channelsintoknowledge.com",
     "slug": "channels-into-knowledge",
     "about": "The current blog, begun in August 2026. How knowledge travels or is withheld, settler "
              "colonialism, Native peoples, and the throughlines of Quaker history. Tagline: \u201cBuilding relationships.\u201d"},
    {"name": "Autonomous Warfare", "site": "autonomous-warfare.com",
     "slug": "autonomous-warfare",
     "about": "Begun in December 2026. Autonomous weapons and AI targeting, the documentary NAZA and the "
              "filmmakers behind it, Gaza, and Quaker views on war today."},
]
MIN_SHARE = 0.5          # stop if the blog returns under half the posts the desk has for it
SAME_TITLE_OVERLAP = 0.6 # share of words in common to call two posts with one title copies
NEAR_IDENTICAL = 0.9     # share of words in common to call two posts copies whatever the title
SKIP_TAGS = {"uncategorized"}
STOP = set("""a an the and or but of to in on at for with by from as is are was were be been being it its this
that these those i me my we our you your he she they them his her their not no so if then than there here what
which who whom whose when where why how all any each few more most other some such only own same too very can will
just do does did have has had into over under again further once up down out off about above below between through
during before after while also would could should may might must shall upon yet nor""".split())
UA = {"User-Agent": "JAK-research-desk/1 (+https://kislingjeff-oss.github.io/JAKPublicBlogDatabase/desk/)"}


# ------------------------------------------------------------------ download
def get(url, tries=5):
    for t in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                return json.load(r), r.headers
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                raise
            time.sleep(3 + 5 * t)
        except Exception:
            time.sleep(3 + 5 * t)
    raise RuntimeError(f"Could not read {url}")


def iso_utc(s):
    if not s:
        return None
    s = s.replace(" ", "T")
    if s.endswith("Z") or re.search(r"[+-]\d\d:\d\d$", s):
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    else:
        dt = datetime.fromisoformat(s).replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_wordpress(sid, site):
    base = (f"https://public-api.wordpress.com/wp/v2/sites/{site}/posts"
            "?per_page=100&_embed=wp:term&status=publish")
    first, headers = get(base + "&page=1")
    pages = int(headers.get("X-WP-TotalPages", "1"))
    with ThreadPoolExecutor(4) as ex:
        rest = list(ex.map(lambda n: get(base + f"&page={n}")[0], range(2, pages + 1)))
    out = []
    for p in first + [x for r in rest for x in r]:
        terms = [t["name"] for g in p.get("_embedded", {}).get("wp:term", []) for t in g]
        out.append({"s": sid, "t": p["title"]["rendered"], "u": p["link"],
                    "published": iso_utc(p.get("date_gmt") or p["date"]),
                    "html": p["content"]["rendered"], "terms": terms, "sub": ""})
    return out


# ------------------------------------------------------------------ text
class MD(MarkdownConverter):
    def convert_img(self, el, text=None, parent_tags=None, **kw):
        return ""


def to_markdown(raw_html):
    soup = BeautifulSoup(raw_html or "", "html.parser")
    for tag in soup(["script", "style", "noscript", "form", "button", "svg", "iframe", "figure"]):
        tag.decompose()
    for sel in ["div.sharedaddy", "div.jp-relatedposts", "div.wpcnt", "div.subscription-widget-wrap",
                "div.subscription-widget", "p.button-wrapper", "div.captioned-button-wrap", "div.wp-block-buttons"]:
        for tag in soup.select(sel):
            tag.decompose()
    md = MD(heading_style="ATX", bullets="*", strip=["span", "font"]).convert_soup(soup)
    return re.sub(r"\n{3,}", "\n\n", md.replace("\xa0", " "))


def clean(s):
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"[*_`#>]+", "", s).replace("\\", "")
    return re.sub(r"\s+", " ", s).strip()


def body_text(raw_html):
    """Running text of the post, without quotes, images and embeds."""
    paras = []
    for block in re.split(r"\n\s*\n", to_markdown(raw_html)):
        b = block.strip()
        if not b or b.startswith((">", "![", "---", "|")):
            continue
        c = clean(b)
        if len(c.split()) >= 4:
            paras.append(c)
    return " ".join(paras)


def summarize(text, fallback):
    """The post's own opening sentences, about 35 to 70 words."""
    out, n = [], 0
    for s in re.split(r"(?<=[.!?])\s+", text):
        if n >= 35 and out:
            break
        out.append(s)
        n += len(s.split())
        if n >= 70:
            break
    summary = " ".join(out).strip()
    if len(summary.split()) > 90:
        summary = " ".join(summary.split()[:85]) + "…"
    if len(summary.split()) < 12 and len(fallback.split()) > len(summary.split()):
        summary = fallback
    return summary


def first_sentence(text, limit=220):
    t = re.sub(r"\s+", " ", text).strip()
    m = re.match(r"(.{20,}?[.!?])(\s|$)", t)
    s = m.group(1) if m else t
    return s[:limit].rsplit(" ", 1)[0] + "…" if len(s) > limit else s


# ------------------------------------------------------------------ build
def current_data():
    if not os.path.exists(OUTPUT):
        return {"blogs": [], "posts": []}
    m = re.search(r'id="library-data">(.*?)</script>', open(OUTPUT, encoding="utf-8").read(), re.S)
    return json.loads(m.group(1).replace("<\\/", "</")) if m else {"blogs": [], "posts": []}


def norm_title(s):
    return re.sub(r"[^a-z0-9]+", " ", html.unescape(s).lower()).strip()


def overlap(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0


def build_entries(raw, bi, previous):
    fresh = []
    for p in raw:
        if not p["u"] or not p["published"]:
            continue
        tags = []
        for t in p["terms"]:
            t = html.unescape(t).strip()
            if t and t.lower() not in SKIP_TAGS and t.lower() not in (x.lower() for x in tags):
                tags.append(t)
        text = body_text(p["html"])
        words = set(w for w in re.findall(r"[a-z0-9][a-z0-9'’-]{2,}", text.lower()) if w not in STOP)
        title = html.unescape(p["t"]).strip() or "(untitled)"
        age = rate(title, clean(to_markdown(p["html"])))
        fresh.append({"t": title, "d": p["published"][:10], "b": bi, "u": p["u"], "g": tags,
                      "ag": age["ag"], "th": age["th"],
                      "s": summarize(text, clean(first_sentence(text))), "w": len(text.split()),
                      "a": list(previous.get(p["u"], {}).get("a", [])), "x": " ".join(sorted(words))})
    return fresh


def update_blog(blogs, posts, live):
    """Rebuild one live blog's entries. Returns (posts, added, removed, folded) or None if skipped."""
    names = [b["name"] for b in blogs]
    if live["name"] not in names:
        blogs.append({"name": live["name"], "slug": live["slug"], "count": 0, "first": "", "last": "",
                      "about": live["about"]})
        names.append(live["name"])
        print(f"{live['name']}: new blog added to the desk")
    bi = names.index(live["name"])
    previous = {e["u"]: e for e in posts if e["b"] == bi}
    others = [e for e in posts if e["b"] != bi]
    # Posts already folded into a post on another blog stay folded.
    folded_away = {u for e in others for u in e.get("a", [])}

    try:
        raw = fetch_wordpress(bi, live["site"])
    except Exception as e:
        print(f"WARNING: could not read {live['name']} ({e}). Its posts were left as they are.")
        return None
    if len(raw) < len(previous) * MIN_SHARE:
        print(f"WARNING: {live['name']} returned {len(raw)} posts but the desk has {len(previous)}. "
              "Its posts were left as they are.")
        return None
    print(f"{live['name']}: {len(raw)} posts", flush=True)

    fresh = [e for e in build_entries(raw, bi, previous) if e["u"] not in folded_away]

    # Find older copies on the other blogs and fold them into the new post.
    folded = 0
    for e in fresh:
        if e["u"] in previous:
            continue                    # already checked when it was first added
        mine, title = set(e["x"].split()), norm_title(e["t"])
        for o in list(others):
            if o["d"] > e["d"]:
                continue
            share = overlap(mine, set(o["x"].split()))
            same_title = norm_title(o["t"]) == title
            if (same_title and share >= SAME_TITLE_OVERLAP) or (share >= NEAR_IDENTICAL and len(mine) >= 80):
                others.remove(o)
                e["a"] += [u for u in [o["u"]] + o.get("a", []) if u not in e["a"]]
                folded += 1
                print(f"  {e['t']}: copy of {o['u']}")

    added = [e for e in fresh if e["u"] not in previous]
    removed = [u for u in previous if u not in {e["u"] for e in fresh}]
    return others + fresh, added, removed, folded


def main():
    current = current_data()
    blogs = [dict(b) for b in current["blogs"]]
    posts = current["posts"]
    added, removed, folded, read_ok = [], [], 0, 0
    for live in LIVE_BLOGS:
        result = update_blog(blogs, posts, live)
        if result is None:
            continue
        read_ok += 1
        posts, a, r, f = result
        added += a
        removed += r
        folded += f
    if not read_ok:
        sys.exit("Stopped: none of the live blogs could be read. The desk was not changed.")
    entries = sorted(posts, key=lambda e: (e["d"], e["u"]), reverse=True)

    for i, b in enumerate(blogs):
        dates = [e["d"] for e in entries if e["b"] == i]
        b.update(count=len(dates), first=min(dates) if dates else "", last=max(dates) if dates else "")

    data = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "blogs": blogs, "posts": entries}
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    page = open(TEMPLATE, encoding="utf-8").read().replace("__DATA__", blob)

    # Leave the file alone when only the date changed, so quiet days make no commit.
    prev_page = open(OUTPUT, encoding="utf-8").read() if os.path.exists(OUTPUT) else ""
    strip = lambda s: re.sub(r'"generated":"\d{4}-\d\d-\d\d"', "", s)
    if strip(prev_page) == strip(page):
        print(f"No changes. {len(entries)} posts.")
        return
    with open(OUTPUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)
    print(f"Wrote desk/index.html: {len(entries)} posts. Added {len(added)}, "
          f"removed {len(removed)}, folded in {folded} older copies.")
    for e in added:
        print(f"  new: {e['d']} {e['t']}")


if __name__ == "__main__":
    main()
