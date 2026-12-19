#!/usr/bin/env python3
"""Generate the static RSS 2.0 feed and discovery links for the blog."""

from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

from generate_blog_index import load_posts

SITE = "https://remusdbd.github.io"
FEED_URL = SITE + "/feed.xml"
BLOG_INDEX = Path("blog/index.html")
FEED_PATH = Path("feed.xml")
ATOM_NS = "http://www.w3.org/2005/Atom"
RSS_DISCOVERY = (
    '<link rel="alternate" type="application/rss+xml" '
    'title="RemusDBD RSS Feed" href="https://remusdbd.github.io/feed.xml">'
)


class ArticleSummaryParser(HTMLParser):
    """Extract a page description and meaningful essay paragraph text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta_description = ""
        self.paragraphs: list[str] = []
        self._paragraph: list[str] | None = None
        self._colophon_depth = 0

    def _finish_paragraph(self) -> None:
        if self._paragraph is None:
            return
        text = " ".join("".join(self._paragraph).split())
        if text:
            self.paragraphs.append(text)
        self._paragraph = None

    def handle_starttag(self, tag: str, attrs) -> None:
        values = {key.lower(): value or "" for key, value in attrs}
        if tag.lower() == "meta" and values.get("name", "").lower() == "description":
            self.meta_description = values.get("content", "").strip()

        classes = set(values.get("class", "").split())
        if tag.lower() == "section" and "chapter-colophon" in classes:
            self._finish_paragraph()
            self._colophon_depth = 1
            return

        if self._colophon_depth:
            if tag.lower() == "section":
                self._colophon_depth += 1
            return

        if tag.lower() == "p":
            # HTMLParser does not apply browser paragraph auto-closing.
            # A new paragraph start closes malformed prior paragraph markup.
            self._finish_paragraph()
            self._paragraph = []
        elif tag.lower() == "br" and self._paragraph is not None:
            self._paragraph.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if self._colophon_depth:
            if tag.lower() == "section":
                self._colophon_depth -= 1
            return
        if tag.lower() == "p":
            self._finish_paragraph()

    def handle_data(self, data: str) -> None:
        if self._colophon_depth == 0 and self._paragraph is not None:
            self._paragraph.append(data)

    def close(self) -> None:
        super().close()
        self._finish_paragraph()


def shorten_description(value: str, limit: int = 240) -> str:
    text = " ".join(html.unescape(value).split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def article_description(post: dict) -> str:
    article_path = Path("blog") / post["url"].removeprefix("/blog/") / "index.html"
    if not article_path.is_file():
        raise SystemExit(f"Article page does not exist: {article_path}")

    parser = ArticleSummaryParser()
    parser.feed(article_path.read_text(encoding="utf-8"))
    parser.close()

    candidates = [
        str(post.get("excerpt") or "").strip(),
        parser.meta_description,
        " ".join(parser.paragraphs[:2]),
    ]
    for candidate in candidates:
        description = shorten_description(candidate)
        if description:
            return description

    raise SystemExit(f"Could not derive a non-empty RSS description for {article_path}")


def publication_timestamp(value: str) -> str:
    try:
        publication_date = date.fromisoformat(value)
    except ValueError as exc:
        raise SystemExit(
            f"Invalid publication date {value!r}; expected YYYY-MM-DD"
        ) from exc

    weekdays = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
    months = (
        "Jan", "Feb", "Mar", "Apr", "May", "Jun",
        "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
    )
    return (
        f"{weekdays[publication_date.weekday()]}, "
        f"{publication_date.day:02d} {months[publication_date.month - 1]} "
        f"{publication_date.year} 00:00:00 GMT"
    )


def add_discovery_link(path: Path) -> None:
    if not path.is_file():
        raise SystemExit(f"RSS discovery target does not exist: {path}")

    page = path.read_text(encoding="utf-8")
    if 'type="application/rss+xml"' in page:
        return

    match = re.search(r"</head\s*>", page, re.IGNORECASE)
    if not match:
        raise SystemExit(f"Could not find </head> in {path}")

    page = (
        page[:match.start()]
        + "  "
        + RSS_DISCOVERY
        + "\n"
        + page[match.start():]
    )
    path.write_text(page, encoding="utf-8")


def build_feed(posts: list[dict]) -> ET.ElementTree:
    if not posts:
        raise SystemExit("Refusing to generate an empty RSS feed.")

    ET.register_namespace("atom", ATOM_NS)
    root = ET.Element("rss", {"version": "2.0"})
    channel = ET.SubElement(root, "channel")

    ET.SubElement(channel, "title").text = "RemusDBD — Blog"
    ET.SubElement(channel, "link").text = SITE + "/blog/"
    ET.SubElement(
        channel,
        "description",
    ).text = "Latest chapters from the RemusDBD blog."
    ET.SubElement(channel, "generator").text = "RemusDBD static RSS generator"
    ET.SubElement(
        channel,
        f"{{{ATOM_NS}}}link",
        {
            "href": FEED_URL,
            "rel": "self",
            "type": "application/rss+xml",
        },
    )

    total = len(posts)
    for index, post in enumerate(posts):
        article_url = SITE + post["url"]
        chapter_number = total - index
        item = ET.SubElement(channel, "item")

        ET.SubElement(item, "title").text = (
            f"第 {chapter_number:02d} 話 · {post['title']}"
        )
        ET.SubElement(item, "link").text = article_url
        ET.SubElement(
            item,
            "guid",
            {"isPermaLink": "true"},
        ).text = article_url
        ET.SubElement(item, "pubDate").text = publication_timestamp(post["date"])
        ET.SubElement(item, "description").text = article_description(post)

        for tag in post.get("tags") or []:
            if tag.strip():
                ET.SubElement(item, "category").text = tag.strip()

    return ET.ElementTree(root)


def main() -> None:
    posts = load_posts()
    tree = build_feed(posts)

    ET.indent(tree, space="  ")
    tree.write(
        FEED_PATH,
        encoding="UTF-8",
        xml_declaration=True,
    )

    article_paths = [
        Path("blog") / post["url"].removeprefix("/blog/") / "index.html"
        for post in posts
    ]
    discovery_pages = [
        Path("index.html"),
        Path("about/index.html"),
        BLOG_INDEX,
        *article_paths,
    ]
    for path in discovery_pages:
        add_discovery_link(path)

    print(
        f"Generated {FEED_PATH}: {len(posts)} RSS 2.0 items; "
        f"added feed discovery to {len(discovery_pages)} pages."
    )


if __name__ == "__main__":
    main()
