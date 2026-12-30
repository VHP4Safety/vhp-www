#!/usr/bin/env python3
"""Add videos from our PeerTube account to the videos page (content/explore/videos/).

Uses the public PeerTube API of https://video.edu.nl (no login needed); see ADDING_PEERTUBES.md:

    python3 tools/update_videos.py          # add the videos that are not on the site yet
    python3 tools/update_videos.py --dry    # only list what would be added

A video is skipped when a page tagged "Videos" already contains its PeerTube id or has the same
title. Existing pages are never changed.
"""
import html
import json
import re
import sys
import unicodedata
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
VIDEOS = CONTENT / "explore" / "videos"
IMG = ROOT / "static" / "img" / "videos"

SERVER = "https://video.edu.nl"
ACCOUNT = "vhp4safety"

PUBLIC = 1  # PeerTube privacy id
IMG_EXT = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
IMG_WIDTH = 800  # use the smallest thumbnail that is at least this wide


# --- PeerTube API ------------------------------------------------------------------------------

def fetch(url):
    """Return (content type, bytes)."""
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.headers.get_content_type(), response.read()


def api(path):
    return json.loads(fetch(f"{SERVER}/api/v1/{path}")[1])


def list_videos():
    """All public videos of the account, oldest first."""
    videos = []
    while True:
        page = api(f"accounts/{ACCOUNT}/videos?sort=publishedAt&count=100&start={len(videos)}")
        videos += page["data"]
        if not page["data"] or len(videos) >= page["total"]:
            return [v for v in videos if v["privacy"]["id"] == PUBLIC and not v.get("isLive")]


def thumbnail_url(video):
    """A landscape thumbnail that is large enough for a card, but not needlessly large."""
    wide = sorted((t for t in video.get("thumbnails") or [] if t["width"] > t["height"]), key=lambda t: t["width"])
    if wide:
        return next((t for t in wide if t["width"] >= IMG_WIDTH), wide[-1])["fileUrl"]
    return SERVER + video["previewPath"] if video.get("previewPath") else None


# --- turning the description (Markdown) into HTML ----------------------------------------------

LINK = re.compile(r"\[([^\]]+)\]\((https?://[^\s)]+)\)|(https?://[^\s<>]*[^\s<>.,;:!?)'\"])")


def emphasis(text):
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(\S(?:.*?\S)?)\*\*", r"<strong>\1</strong>", text, flags=re.S)
    return re.sub(r"(?<![*\w])\*(\S(?:[^*]*\S)?)\*(?![*\w])", r"<em>\1</em>", text)


def inline(text):
    """Bold, italics and links; anything else stays as it is typed."""
    links = []

    def keep(m):
        label, href = (m[1], m[2]) if m[1] else (m[3], m[3])
        links.append(f'<a href="{html.escape(href)}">{html.escape(label, quote=False)}</a>')
        return f"\0{len(links) - 1}\0"

    text = emphasis(LINK.sub(keep, text.replace("\0", "")))
    return re.sub("\0(\\d+)\0", lambda m: links[int(m[1])], text)


def description_html(text):
    """Paragraphs and bulleted lists; single line breaks are kept."""
    out = []
    for block in re.split(r"\n\s*\n", text):
        kind = None
        for line in filter(None, (line.strip() for line in block.split("\n"))):
            bullet = re.match(r"[-*+]\s+(.*)", line)
            if bullet and kind == "ul":
                out[-1][1].append(inline(bullet[1]))
            elif bullet:
                kind = "ul"
                out.append((kind, [inline(bullet[1])]))
            elif kind == "p":
                out[-1][1].append(line)
            else:
                kind = "p"
                out.append((kind, [line]))
    parts = []
    for kind, lines in out:
        if kind == "ul":
            parts.append("<ul>" + "".join(f"<li>{line}</li>" for line in lines) + "</ul>")
        else:
            parts.append("<p>" + inline("\n".join(lines)).replace("\n", "<br>\n") + "</p>")
    return "\n".join(parts)


def summary(body, limit=400):
    """The start of the description as plain text on one line, for the card and search engines."""
    text = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", body.replace("</strong>", "").replace("</a>", ""))).split())
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


# --- pages -------------------------------------------------------------------------------------

def normal(title):
    return " ".join(re.findall(r"\w+", title.lower()))


def existing():
    """(all text, {title: page}) of the pages tagged Videos, which are the ones on the videos page."""
    texts, titles = [], {}
    for f in CONTENT.rglob("*.html"):
        text = f.read_text(encoding="utf-8")
        head = dict(re.findall(r"^(\w+):[ \t]*(.*)$", text.partition("\n---\n")[0], re.M))
        if "videos" in [t.strip().lower() for t in head.get("tags", "").split(",")]:
            texts.append(text)
            titles[normal(head.get("title", ""))] = f
    return "\n".join(texts), titles


def slugify(title, limit=60):
    text = unicodedata.normalize("NFKD", title.replace("’", "'")).encode("ascii", "ignore").decode().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", re.sub(r"'", "", text)).strip("-")
    return slug if len(slug) <= limit else slug[:limit + 1].rsplit("-", 1)[0]


def main():
    dry = "--dry" in sys.argv
    pages, titles = existing()
    added = failed = 0
    for listed in list_videos():
        name = " ".join(listed["name"].split())
        if listed["uuid"] in pages or listed["shortUUID"] in pages:
            print(f"  already on the site: {name}")
            continue
        if normal(name) in titles:
            print(f"  already on the site, same title: {name} ({titles[normal(name)].relative_to(ROOT)})")
            continue
        slug = slugify(name)
        if not slug or slug == "index" or (VIDEOS / f"{slug}.html").exists():
            slug = f"{slug or 'video'}-{listed['shortUUID'].lower()}"
        out = VIDEOS / f"{slug}.html"
        try:
            video = api(f"videos/{listed['uuid']}")  # the list only has shortened descriptions
            description = description_html((video.get("description") or "").replace("\r\n", "\n"))
            image, data = "", b""
            source = thumbnail_url(video)
            if source and not dry:
                ctype, data = fetch(source)
                image = slug + IMG_EXT[ctype]
        except Exception as e:
            print(f"  FAILED: {name}: {e!r}")
            failed += 1
            continue
        print(f"  new: {out.relative_to(ROOT)}" + ("" if description else "  (no description on PeerTube: add a text by hand)"))
        added += 1
        if dry:
            continue
        date = (video.get("originallyPublishedAt") or video["publishedAt"])[:10]
        watch = f"{SERVER}/w/{video['shortUUID']}"
        header = [f"title: {name}", "layout: article", f"date: {date}", "category: Videos", "tags: Videos"]
        if image:
            IMG.mkdir(parents=True, exist_ok=True)
            (IMG / image).write_bytes(data)
            header.append(f"image: /static/img/videos/{image}")
        if description:
            header.append(f"summary: {summary(description)}")
        body = [description] if description else []
        body.append(f'<div class="video"><iframe src="{SERVER}{html.escape(video["embedPath"])}" '
                    f'title="{html.escape(name)}" allowfullscreen loading="lazy"></iframe></div>')
        body.append(f'<p><a href="{watch}">Watch this video on PeerTube</a></p>')
        out.write_text("\n".join(header) + "\n---\n" + "\n\n".join(body) + "\n", encoding="utf-8")
    print(f"{added} new video{'s' if added != 1 else ''}{' (dry run, nothing written)' if dry else ''}"
          + (f", {failed} failed" if failed else ""))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
