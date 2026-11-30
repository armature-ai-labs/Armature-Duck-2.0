"""Rebuild the checked-in guide HTML. Authoring only: requires Python-Markdown.

    python -m pip install Markdown
    python dev/build-guide.py

The running application serves the generated file without this dependency.
"""
from pathlib import Path

import markdown


WEB = Path(__file__).resolve().parents[1] / "web"
source = (WEB / "custom-actions.md").read_text(encoding="utf-8")
parser = markdown.Markdown(extensions=["tables", "fenced_code", "toc", "sane_lists"])
content = parser.convert(source)
page = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Custom Movement Training Guide · Microduck Studio</title>
  <link rel="icon" href="/duck.svg" type="image/svg+xml">
  <link rel="stylesheet" href="/styles.css">
  <link rel="stylesheet" href="/guide.css">
</head>
<body class="guide-page">
  <a class="skip-guide" href="#guide-content">Skip to text</a>
  <header class="guide-top">
    <a class="brand" href="/#/workspace"><img src="/duck.svg" width="26" height="26" alt=""><span>Studio<small>Training Guide</small></span></a>
    <a class="btn small" href="/#/workspace">Return to training platform</a>
  </header>
  <div class="guide-layout">
    <aside class="guide-index"><nav aria-label="Guide Table of Contents"><b>Custom action</b>__TOC__</nav><a class="guide-source" href="/custom-actions.md" download>Download Markdown Documentation ↓</a></aside>
    <main id="guide-content" class="guide-content"><div class="guide-kicker">MICRODUCK / From idea to action</div>__CONTENT__</main>
  </div>
  <footer class="guide-bottom">Instructions to freeze the training environment based on this warehouse. New actions must be adapted and verified before they can be added to the training formula..</footer>
</body>
</html>
""".replace("__TOC__", parser.toc).replace("__CONTENT__", content)
(WEB / "guide.html").write_text(page, encoding="utf-8")
print("Generated web/guide.html from web/custom-actions.md")
