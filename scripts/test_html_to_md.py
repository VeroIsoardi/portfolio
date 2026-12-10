#!/usr/bin/env python3
"""Checks for html_to_md.py. Run: python3 scripts/test_html_to_md.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from html_to_md import SITE, html_to_md  # noqa: E402

HTML = """<html><head><title>T</title><script>x()</script></head><body>
<header><nav><a href="#about">About</a></nav><button>Frontend</button></header>
<h1 class="hero"><span>Hi, I'm <span>V</span><span>e</span>ro</span>
  <span>Engineer</span></h1>
<div style="display:flex"><span>Ruby</span><span>Rails</span></div>
<p data-only="frontend">Front copy with <em>style</em>.</p>
<p data-only="backend">Back copy.</p>
<div aria-hidden="true">decoration</div>
<p>Uses root_path and *stars* and <a href="assets/cv.pdf">cv</a> and <a href="mailto:a@b.c">mail</a>.</p>
<img src="me.webp" alt="Me"><img src="dot.png" alt="">
<ul><li>One</li><li>Two</li></ul>
</body></html>"""

EXPECTED = r"""# Hi, I'm Vero — Engineer

Ruby

Rails

Front copy with *style*.

Uses root_path and \*stars\* and [cv](https://veroisoardi.com/assets/cv.pdf) and [mail](mailto:a@b.c).

![Me](https://veroisoardi.com/me.webp)

- One

- Two
"""

got = html_to_md(HTML, SITE, ".hero{display:flex}")
assert got == EXPECTED, f"got:\n{got}\nexpected:\n{EXPECTED}"
print("ok")
