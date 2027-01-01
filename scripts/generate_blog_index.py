#!/usr/bin/env python3
"""Render crawlable blog cards and Blog JSON-LD from blog/posts.js.

blog/posts.js remains the single editable source of post metadata.
This script writes only the generated listing section and structured data
inside blog/index.html; it preserves the page's hand-maintained header,
toolbar, footer, and other markup.
"""

from __future__ import annotations

import html
import json
import re
from html.parser import HTMLParser
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

SITE = "https://remusdbd.github.io"
POSTS_PATH = Path("blog/posts.js")
INDEX_PATH = Path("blog/index.html")
POSTS_SECTION_RE = re.compile(
    r'(<section\b[^>]*\bid="posts"[^>]*>)[\s\S]*?(</section>)',
    re.IGNORECASE,
)
JSON_LD_RE = re.compile(
    r'<script\b(?=[^>]*type="application/ld\+json")[^>]*>[\s\S]*?</script>',
    re.IGNORECASE,
)


class ArticleLanguageParser(HTMLParser):
    """Read the declared source language from an article's root html element."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.language = None

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "html" and self.language is None:
            self.language = dict(attrs).get("lang")


def load_posts() -> list[dict]:
    source = POSTS_PATH.read_text(encoding="utf-8")
    match = re.search(
        r"window\.BLOG_POSTS\s*=\s*(\[[\s\S]*?\])\s*;",
        source,
    )
    if not match:
        raise SystemExit(f"Could not find window.BLOG_POSTS in {POSTS_PATH}")

    # posts.js is JavaScript, so its object keys are intentionally unquoted.
    # Normalize only property names that immediately follow an object opener
    # or comma; string values and their contents remain untouched.
    array_source = re.sub(
        r'([,{]\s*)([A-Za-z_$][A-Za-z0-9_$]*)\s*:',
        r'\1"\2":',
        match.group(1),
    )
    try:
        posts = json.loads(array_source)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"{POSTS_PATH} contains an invalid BLOG_POSTS array: {exc}") from exc

    if not isinstance(posts, list):
        raise SystemExit("window.BLOG_POSTS must be an array.")

    for index, post in enumerate(posts, start=1):
        if not isinstance(post, dict):
            raise SystemExit(f"Post #{index} must be an object.")

        for field in ("title", "date", "url"):
            if not isinstance(post.get(field), str) or not post[field].strip():
                raise SystemExit(f"Post #{index} is missing required field: {field}")

        try:
            datetime.strptime(post["date"], "%Y-%m-%d")
        except ValueError as exc:
            raise SystemExit(
                f"Post #{index} has a non-ISO date {post['date']!r}; use YYYY-MM-DD."
            ) from exc

        parsed = urlparse(post["url"])
        if parsed.scheme or parsed.netloc or not parsed.path.startswith("/blog/"):
            raise SystemExit(
                f"Post #{index} URL must be a local /blog/ path: {post['url']!r}"
            )

        article_file = Path("blog") / parsed.path.removeprefix("/blog/") / "index.html"
        if not article_file.is_file():
            raise SystemExit(
                f"Post #{index} points to a missing article page: {article_file}"
            )

        language_parser = ArticleLanguageParser()
        language_parser.feed(article_file.read_text(encoding="utf-8"))
        language_parser.close()
        language = language_parser.language
        if not language:
            raise SystemExit(
                f"Post #{index} article has no root html lang attribute: {article_file}"
            )
        if not re.fullmatch(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*", language):
            raise SystemExit(
                f"Post #{index} has an invalid BCP 47 language tag {language!r}: {article_file}"
            )
        post["inLanguage"] = language

        tags = post.get("tags") or []
        if not isinstance(tags, list):
            raise SystemExit(f"Post #{index} tags must be an array.")
        post["tags"] = [str(tag).strip() for tag in tags if str(tag).strip()]
        post["excerpt"] = str(post.get("excerpt") or "").strip()
        post["readingTime"] = str(post.get("readingTime") or "").strip()

    # Python's sort is stable, so posts sharing a date retain their order in posts.js.
    return sorted(posts, key=lambda post: post["date"], reverse=True)


def render_chapter(post: dict, chapter_number: int) -> str:
    esc = lambda value: html.escape(str(value), quote=True)
    display_date = datetime.strptime(post["date"], "%Y-%m-%d").strftime("%Y-%m-%d")

    return f'''      <article class="chapter" lang="{esc(post["inLanguage"])}">
        <p class="chapter-number">第 {chapter_number:02d} 話</p>
        <h2 class="chapter-title"><a href="{esc(post["url"])}">{esc(post["title"])}</a></h2>
        <time class="chapter-date" datetime="{esc(post["date"])}">{display_date}</time>
      </article>'''

def render_json_ld(posts: list[dict]) -> str:
    blog_posts = []
    for post in posts:
        article_url = SITE + post["url"]
        item = {
            "@type": "BlogPosting",
            "headline": post["title"],
            "url": article_url,
            "mainEntityOfPage": article_url,
            "datePublished": post["date"],
            "inLanguage": post["inLanguage"],
            "author": {"@id": SITE + "/#person"},
        }
        if post["excerpt"]:
            item["description"] = post["excerpt"]
        if post["tags"]:
            item["keywords"] = post["tags"]
        blog_posts.append(item)

    data = {
        "@context": "https://schema.org",
        "@type": "Blog",
        "@id": SITE + "/blog/#blog",
        "name": "RemusDBD Blog",
        "description": "First-person essays by RemusDBD on systems and architecture, technology and AI, finance and housing, gaming, and personal agency.",
        "url": SITE + "/blog/",
        "author": {"@id": SITE + "/#person"},
        "blogPost": blog_posts,
    }
    # Escape HTML-significant characters inside script data.
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    payload = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return (
        '<script type="application/ld+json" id="blog-jsonld">\n'
        + payload
        + "\n</script>"
    )


def ensure_footer_rss_link(page: str) -> str:
    footer_match = re.search(
        r'<footer\b(?=[^>]*\bclass="site-footer")[\s\S]*?</footer>',
        page,
        re.IGNORECASE,
    )
    if not footer_match:
        raise SystemExit(f"Could not find the site footer in {INDEX_PATH}")

    footer = footer_match.group(0)
    if 'class="rss-link"' not in footer:
        updated, count = re.subn(
            r'(<a\b[^>]*\bhref="/">[\s\S]*?</a>)',
            r'\1\n      <a class="rss-link" href="/feed.xml">RSS</a>',
            footer,
            count=1,
            flags=re.IGNORECASE,
        )
        if count != 1:
            raise SystemExit(f"Could not add the RSS link to the footer in {INDEX_PATH}")
        page = page[:footer_match.start()] + updated + page[footer_match.end():]

    return page


def main() -> None:
    posts = load_posts()
    page = INDEX_PATH.read_text(encoding="utf-8")

    section_match = POSTS_SECTION_RE.search(page)
    if not section_match:
        raise SystemExit(f'Could not find <section id="posts"> in {INDEX_PATH}')
    cards_html = "\n".join(
        render_chapter(post, len(posts) - index)
        for index, post in enumerate(posts)
    )
    page = POSTS_SECTION_RE.sub(
        lambda match: match.group(1) + "\n" + cards_html + "\n    " + match.group(2),
        page,
        count=1,
    )

    if not JSON_LD_RE.search(page):
        raise SystemExit(f"Could not find the JSON-LD script in {INDEX_PATH}")
    page = JSON_LD_RE.sub(render_json_ld(posts), page, count=1)

    replacements = [
        (
            r"<title>[\s\S]*?</title>",
            "<title>Blog | RemusDBD — Essays on Systems, Technology and Personal Agency</title>",
        ),
        (
            r'<meta property="og:title"[^>]*>',
            '<meta property="og:title" content="Blog | RemusDBD — Essays on Systems, Technology and Personal Agency" />',
        ),
        (
            r'<meta name="description"[^>]*>',
            '<meta name="description" content="Read RemusDBD’s essays on systems and architecture, technology and AI, finance and housing, gaming, and personal agency. Browse original posts in English and Traditional Chinese." />',
        ),
        (
            r'<meta property="og:url"[^>]*>',
            '<meta property="og:url" content="https://remusdbd.github.io/blog/" />',
        ),
    ]
    for pattern, replacement in replacements:
        page, count = re.subn(pattern, replacement, page, count=1, flags=re.IGNORECASE)
        if count != 1:
            raise SystemExit(f"Could not update required head element: {pattern}")

    if '<meta property="og:description"' in page:
        page = re.sub(
            r'<meta property="og:description"[^>]*>',
            '<meta property="og:description" content="Read RemusDBD’s essays on systems and architecture, technology and AI, finance and housing, gaming, and personal agency. Browse original posts in English and Traditional Chinese." />',
            page,
            count=1,
            flags=re.IGNORECASE,
        )
    else:
        page = page.replace(
            '<meta name="description"',
            '<meta property="og:description" content="Read RemusDBD’s essays on systems and architecture, technology and AI, finance and housing, gaming, and personal agency. Browse original posts in English and Traditional Chinese." />\n  <meta name="description"',
            1,
        )

    if '<meta name="author"' not in page:
        page = page.replace(
            '<meta name="description"',
            '<meta name="author" content="RemusDBD" />\n  <meta name="description"',
            1,
        )

    if 'rel="icon" href="/assets/img/favicons/favicon.svg"' not in page:
        page = page.replace(
            '  <link rel="stylesheet" href="/css/blog.css">',
            '  <link rel="icon" href="/assets/img/favicons/favicon.svg" type="image/svg+xml">\n'
            '  <link rel="alternate icon" href="/assets/img/favicons/favicon.ico">\n'
            '  <link rel="stylesheet" href="/css/blog.css">',
            1,
        )

    if 'rel="alternate" type="text/plain"' not in page:
        page = page.replace(
            '<link rel="canonical" href="https://remusdbd.github.io/blog/" />',
            '<link rel="canonical" href="https://remusdbd.github.io/blog/" />\n'
            '  <link rel="alternate" type="text/plain" href="/llms.txt" title="LLM Context" />\n'
            '  <link rel="describedby" href="https://remusdbd.github.io/llms.txt" />',
            1,
        )

    # Preserve the original archive presentation without a visible creator-name heading.
    page, count = re.subn(
        r'<a\b(?=[^>]*\bclass="brand")[^>]*>[\s\S]*?</a>',
        '<a class="brand" href="/blog/">Empower true potential and escape the structure<span></span></a>',
        page,
        count=1,
        flags=re.IGNORECASE,
    )
    if count != 1:
        raise SystemExit(f"Could not restore the original blog brand in {INDEX_PATH}")

    page, count = re.subn(
        r'<section\b(?=[^>]*\bclass="hero")[^>]*>[\s\S]*?</section>',
        '<section class="hero">\n      <h1>Posts</h1>\n    </section>',
        page,
        count=1,
        flags=re.IGNORECASE,
    )
    if count != 1:
        raise SystemExit(f"Could not restore the original blog heading in {INDEX_PATH}")

    # Do not display an About link in the archive footer.
    page = re.sub(
        r'<a\s+href="/"\s*>\s*About me\s*</a>\s*',
        "",
        page,
        count=1,
        flags=re.IGNORECASE,
    )

    page = ensure_footer_rss_link(page)
    page = page.replace("<h2>Post</h2>", "<h1>Posts</h1>")
    page = page.replace('  <script src="/blog/posts.js"></script>\n', "")

    INDEX_PATH.write_text(page, encoding="utf-8")
    print(f"Generated {INDEX_PATH}: {len(posts)} numbered static chapters with source-language metadata and Blog JSON-LD entries.")


if __name__ == "__main__":
    main()
