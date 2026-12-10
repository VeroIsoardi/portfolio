#!/usr/bin/env python3
"""Write a Markdown twin next to every HTML page: index.html -> index.md.

Runs at deploy time (.github/workflows/pages.yml), so the Markdown is always
built from the HTML being deployed and is never committed. The page has a
frontend and a backend view of the same content; only the frontend one is
kept (elements marked data-only="backend" are skipped).

Usage: python3 scripts/html_to_md.py [site_dir]
"""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

SITE = "https://veroisoardi.com/"

SKIP_TAGS = {"head", "script", "style", "canvas", "button", "svg", "template", "noscript", "iframe"}
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
BLOCK_TAGS = {
    "address", "article", "aside", "blockquote", "body", "div", "dl", "dd", "dt", "figcaption", "figure",
    "footer", "header", "li", "main", "nav", "ol", "p", "pre", "section", "table", "tr", "ul",
    "h1", "h2", "h3", "h4", "h5", "h6",
}
FLEX = re.compile(r"display:\s*(?:inline-)?(?:flex|grid)")
BR = "\x00"


class Node:
    def __init__(self, tag, attrs, parent):
        self.tag, self.attrs, self.parent, self.children = tag, dict(attrs), parent, []


class TreeBuilder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = self.cur = Node("#root", {}, None)

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.cur)
        self.cur.children.append(node)
        if tag not in VOID_TAGS:
            self.cur = node

    def handle_endtag(self, tag):
        node = self.cur
        while node is not self.root and node.tag != tag:
            node = node.parent
        if node is not self.root:
            self.cur = node.parent

    def handle_data(self, data):
        self.cur.children.append(data)


class Converter:
    """Renders a tree to Markdown blocks. flex_classes: CSS classes that make an element a flex/grid container."""

    def __init__(self, page_url, flex_classes=()):
        self.page_url, self.flex_classes = page_url, set(flex_classes)

    def hidden(self, node):
        a = node.attrs
        return (
            node.tag in SKIP_TAGS
            or a.get("aria-hidden") == "true"
            or a.get("data-only") == "backend"
            or "hidden" in a
            or re.search(r"display:\s*none", a.get("style") or "")
        )

    def lays_out_blocks(self, node):
        # Children of a flex or grid container sit side by side as separate items, never run together as text.
        classes = (node.attrs.get("class") or "").split()
        return bool(FLEX.search(node.attrs.get("style") or "")) or any(c in self.flex_classes for c in classes)

    def blocks(self, node):
        out, cur = [], []

        def flush():
            text = re.sub(r"\s+", " ", "".join(cur)).strip()
            text = re.sub(rf" ?{BR} ?", "\n", text).strip("\n")
            cur.clear()
            if text:
                out.append(escape_block_start(text))

        def walk(parent):
            item_is_block = self.lays_out_blocks(parent)
            for child in parent.children:
                if isinstance(child, str):
                    cur.append(escape(child))
                    continue
                if self.hidden(child):
                    continue
                is_block = item_is_block or child.tag in BLOCK_TAGS
                if is_block:
                    flush()
                self.render(child, cur, out, walk, flush)
                if is_block:
                    flush()

        walk(node)
        flush()
        return out

    def inline(self, node, sep):
        return sep.join(b.replace("\n", " ") for b in self.blocks(node))

    def render(self, node, cur, out, walk, flush):
        tag = node.tag
        if re.fullmatch(r"h[1-6]", tag):
            text = self.inline(node, " — ")
            if text:
                out.append("#" * int(tag[1]) + " " + text)
        elif tag == "a":
            href = node.attrs.get("href") or ""
            if href.startswith("#"):  # in-page navigation means nothing outside the page
                return
            text = self.inline(node, " — ")
            if text:
                cur.append(f"[{text}]({urljoin(self.page_url, href)})" if href else text)
        elif tag == "img":
            alt, src = node.attrs.get("alt") or "", node.attrs.get("src") or ""
            if alt and src:  # an empty alt marks a decorative image
                cur.append(f"![{escape(alt)}]({urljoin(self.page_url, src)})")
        elif tag == "br":
            cur.append(BR)
        elif tag in ("em", "i", "strong", "b"):
            text = self.inline(node, " ")
            mark = "*" if tag in ("em", "i") else "**"
            if text:
                cur.append(f"{mark}{text}{mark}")
        elif tag == "li":
            flush()
            text = "\n  ".join(self.blocks(node))
            if text:
                out.append("- " + text)
        else:
            walk(node)


def escape(text):
    text = re.sub(r"([\\`*\[\]<>])", r"\\\1", text)
    return re.sub(r"(?<!\w)_|_(?!\w)", r"\\_", text)


def escape_block_start(text):
    text = re.sub(r"^([#>+-])(?=\s)", r"\\\1", text)
    return re.sub(r"^(\d+)\.(?=\s)", r"\1\\.", text)


def flex_classes(css):
    return set(re.findall(r"\.([\w-]+)\s*\{[^{}]*?" + FLEX.pattern, css))


def html_to_md(html, page_url, css=""):
    builder = TreeBuilder()
    builder.feed(html)
    blocks = Converter(page_url, flex_classes(css)).blocks(builder.root)
    return "\n\n".join(blocks) + "\n"


def main(site_dir):
    site = Path(site_dir)
    css = "".join(p.read_text(encoding="utf-8") for p in site.rglob("*.css") if not hidden_path(p, site))
    pages = [p for p in site.rglob("*.html") if not hidden_path(p, site)]
    if not pages:
        sys.exit(f"no HTML pages under {site}")
    for page in pages:
        rel = page.relative_to(site).as_posix()
        md = html_to_md(page.read_text(encoding="utf-8"), urljoin(SITE, rel), css)
        if not re.search(r"^#{1,6} ", md, re.M):
            sys.exit(f"{rel}: no heading in the Markdown, the converter missed the page content")
        page.with_suffix(".md").write_text(md, encoding="utf-8")
        print(f"{rel} -> {page.with_suffix('.md').relative_to(site).as_posix()}")


def hidden_path(path, root):
    return any(part.startswith(".") or part == "node_modules" for part in path.relative_to(root).parts)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
