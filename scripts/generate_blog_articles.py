#!/usr/bin/env python3
"""Generate static Light Novel reader shells and chapter navigation.

blog/posts.js remains the single editable source of chapter metadata.
The article prose is preserved; only its presentation shell and agreed
internal article links are generated.
"""

from __future__ import annotations

import html
import re
from datetime import datetime
from pathlib import Path

from generate_blog_index import load_posts

BLOG_PATH = Path("blog")
MAIN_RE = re.compile(r"<main\b[^>]*>[\s\S]*?</main>", re.IGNORECASE)
ARTICLE_RE = re.compile(
    r'<article\b(?=[^>]*\bclass="article")[^>]*>([\s\S]*?)</article>',
    re.IGNORECASE,
)
READER_BODY_RE = re.compile(
    r'<article\b(?=[^>]*\bclass="article-body")[^>]*>([\s\S]*?)</article>',
    re.IGNORECASE,
)
HR_RE = re.compile(r"<hr\b[^>]*>", re.IGNORECASE)
ANCHOR_RE = re.compile(r"<a\b[^>]*>", re.IGNORECASE)
HREF_RE = re.compile(r'(\bhref\s*=\s*)(["\'])(.*?)\2', re.IGNORECASE)
TARGET_REL_RE = re.compile(
    r'\s+(?:target|rel)\s*=\s*(["\']).*?\1', re.IGNORECASE
)

PATREON_LINKS = (
    (
        "https://www.patreon.com/posts/shi-mo-shi-jia-112999666",
        "/blog/what-is-the-framework/",
        "framework",
    ),
    (
        "https://www.patreon.com/posts/zen-yang-cheng-112942895",
        "/blog/how-to-become-a-juker/",
        "juker",
    ),
)


def escape(value: object) -> str:
    return html.escape(str(value), quote=True)


def read_language(page: str, path: Path) -> str:
    match = re.search(r"<html\b[^>]*\blang=(['\"])(.*?)\1", page, re.IGNORECASE)
    if not match:
        raise SystemExit(f"Could not find root html lang in {path}")
    return match.group(2)


def extract_article_body(main_html: str, path: Path) -> str:
    """Return article prose, excluding legacy title and date front matter."""
    reader_match = READER_BODY_RE.search(main_html)
    if reader_match:
        return reader_match.group(1).strip()

    article_match = ARTICLE_RE.search(main_html)
    if not article_match:
        raise SystemExit(f"Could not find the article element in {path}")

    old_article = article_match.group(1)
    separator = HR_RE.search(old_article)
    if not separator:
        raise SystemExit(f"Could not find the article front-matter separator in {path}")

    body = old_article[separator.end():].strip()
    # The old page used h2 for its title and h3 for section headings. The
    # title moves to the rail h1; promote section headings to h2.
    body = re.sub(r"<h3\b", "<h2", body, flags=re.IGNORECASE)
    body = re.sub(r"</h3\s*>", "</h2>", body, flags=re.IGNORECASE)
    return body


def rewrite_internal_article_links(body: str) -> tuple[str, dict[str, int]]:
    """Replace only Patreon references with existing matching local articles."""
    counts = {"framework": 0, "juker": 0}

    def rewrite_anchor(match: re.Match[str]) -> str:
        tag = match.group(0)
        href_match = HREF_RE.search(tag)
        if not href_match:
            return tag

        old_href = html.unescape(href_match.group(3))
        replacement = None
        key = None
        for external_url, internal_url, label in PATREON_LINKS:
            if old_href.startswith(external_url):
                replacement = internal_url
                key = label
                break

        if replacement is None:
            return tag

        tag = HREF_RE.sub(
            lambda item: item.group(1) + item.group(2)
            + replacement + item.group(2),
            tag,
            count=1,
        )
        tag = TARGET_REL_RE.sub("", tag)
        counts[key] += 1
        return tag

    return ANCHOR_RE.sub(rewrite_anchor, body), counts


def render_rail_link(
    post: dict | None, label: str, direction: str
) -> str:
    if post is None:
        return ""

    accessible_name = escape(f"{label}: {post['title']}")
    return (
        f'    <a class="rail-link {direction}" href="{escape(post["url"])}" '
        f'aria-label="{accessible_name}">'
        f'<span class="sub" aria-hidden="true">{label}</span>'
        f'<span class="rail-link-title">{escape(post["title"])}</span></a>'
    )


def render_reader_shell(
    body: str,
    post: dict,
    chapter_number: int,
    language: str,
    previous_post: dict | None,
    next_post: dict | None,
) -> str:
    display_date = datetime.strptime(
        post["date"], "%Y-%m-%d"
    ).strftime("%Y.%m.%d")

    return "\n".join([
        '<main class="book-spread" data-reader-layout="light-novel">',
        '  <aside class="side-rail rail-left" aria-label="Book navigation">',
        '    <a class="rail-toc" href="/blog/" aria-label="Return to table of contents">目次</a>',
        render_rail_link(next_post, "下一話", "next"),
        '  </aside>',
        f'  <article class="article-body" lang="{escape(language)}">',
        body,
        '  </article>',
        '  <aside class="side-rail rail-right" aria-label="Chapter information and navigation">',
        '    <h1 class="vertical-header">',
        f'      <span class="chapter-meta">第 {chapter_number:02d} 話 · {display_date}</span>',
        f'      <span class="chapter-name">{escape(post["title"])}</span>',
        '    </h1>',
        render_rail_link(previous_post, "上一話", "previous"),
        '  </aside>',
        '</main>',
    ])


def transform_page(
    page: str,
    post: dict,
    index: int,
    posts: list[dict],
    path: Path,
) -> tuple[str, dict[str, int]]:
    main_match = MAIN_RE.search(page)
    if not main_match:
        raise SystemExit(f"Could not find the main element in {path}")

    source_main = main_match.group(0)
    source_main_inner = source_main[
        source_main.index(">") + 1 : source_main.lower().rfind("</main>")
    ]
    language = read_language(page, path)
    body = extract_article_body(source_main_inner, path)
    body, link_counts = rewrite_internal_article_links(body)

    total = len(posts)
    chapter_number = total - index
    previous_post = posts[index + 1] if index + 1 < total else None
    next_post = posts[index - 1] if index > 0 else None
    reader_main = render_reader_shell(
        body,
        post,
        chapter_number,
        language,
        previous_post,
        next_post,
    )
    output = (
        page[:main_match.start()]
        + reader_main
        + page[main_match.end():]
    )

    old_stylesheet = '<link rel="stylesheet" href="/css/blog.css">'
    new_stylesheet = '<link rel="stylesheet" href="/css/blog-article.css">'
    if old_stylesheet in output:
        output = output.replace(old_stylesheet, new_stylesheet, 1)
    elif new_stylesheet not in output:
        raise SystemExit(f"Could not find the blog stylesheet link in {path}")

    return output, link_counts


def main() -> None:
    posts = load_posts()
    total = len(posts)
    replacements = {"framework": 0, "juker": 0}

    for index, post in enumerate(posts):
        article_path = (
            BLOG_PATH
            / post["url"].removeprefix("/blog/")
            / "index.html"
        )
        page = article_path.read_text(encoding="utf-8")
        updated, counts = transform_page(
            page, post, index, posts, article_path
        )
        article_path.write_text(updated, encoding="utf-8")

        for key, count in counts.items():
            replacements[key] += count

    print(
        f"Generated {total} article readers; internal links updated: "
        f"framework={replacements['framework']}, "
        f"juker={replacements['juker']}."
    )


if __name__ == "__main__":
    main()
