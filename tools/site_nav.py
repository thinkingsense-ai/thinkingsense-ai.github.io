#!/usr/bin/env python3
"""Write the same navigation, mobile menu and footer into every page of the docs site.

The site has no build step: each page carries its own copy of the top navigation and the
footer. Edit the NAV table below, then run

    python3 tools/site_nav.py           # rewrite every page
    python3 tools/site_nav.py --check   # exit 1 if any page is out of date

from the repository root. The script replaces, in each page that has them:

  * <nav class="top"> ... </nav>                    the desktop menus and the mobile menu
  * <footer> ... </footer>                          the footer columns
  * /* SITE-NAV:start */ ... /* SITE-NAV:end */      the navigation CSS, at the end of <style>
  * <!-- SITE-NAV:js:start --> ... :end -->         the small script that opens menus on tap

Each page keeps its own call-to-action button (the one on the right of the bar). Pages with
no <nav class="top"> (the full-screen click-throughs) are left alone.
"""
import html
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

# The five destinations. Each item: (label, href, one-line description for the desktop menu).
NAV = [
    ("start", "Get started", [
        ("Product tour", "demo.html", "See the product in a browser, no setup"),
        ("Run the free edition", "deploy-docker.html", "Docker on your own machine, then a first question"),
        ("Choose a deployment", "deploy.html", "Local Docker, AWS, Azure, Google Cloud or Oracle Cloud"),
        ("Sample data", "demo-data.html", "Ready-made data sets and what to ask them"),
    ]),
    ("usecases", "Use cases", [
        ("All use cases", "solutions.html", "What you can open, try or pilot for each workflow"),
        ("IT and operational risk", "it-risk.html", "From one question across two databases to an approved action"),
        ("Code risk", "code-risk.html", "Published vulnerabilities to approved changes"),
        ("Vendor risk", "vendor-risk.html", "Vendors, their evidence and what is still open"),
    ]),
    ("how", "How it works", [
        ("Architecture overview", "platform.html", "One governed layer between questions and systems"),
        ("Ontology & knowledge graph", "ontology.html", "How business meaning is built and reviewed"),
        ("Governed agents", "agents.html", "From an investigation to a reviewed decision"),
        ("Model tuning", "models.html", "Train a small model for a task you repeat"),
        ("Connectors", "connectors.html", "Every supported source, and how to add one"),
    ]),
    ("guides", "Guides", [
        ("Use the Ask app", "ask-guide.html", "For business users: ask, check, save, share"),
        ("Administer ThinkingSense", "guide.html", "Connect sources, set access, check answers"),
        ("Admin cheat sheet", "admin-cheatsheet.html", "Every page of the admin console"),
        ("Deployment operations", "guide.html#operate", "Health, replicas, upgrades and backups"),
        ("Troubleshooting", "guide.html#troubleshooting", "Common problems and what to do"),
        ("Release notes", "releases.html", "What changed in each version"),
    ]),
    ("trust", "Security & evaluation", [
        ("Security", "security.html", "Identity, row and column rules, audit history"),
        ("Evidence", "evidence.html", "Benchmark results and how they were measured"),
    ]),
]

# Which destination each page belongs to, for highlighting where the reader is.
PAGE_GROUP = {
    "index.html": None,
    "demo-data.html": "start", "deploy.html": "start", "deploy-docker.html": "start",
    "deploy-aws.html": "start", "deploy-azure.html": "start", "deploy-gcp.html": "start",
    "deploy-oci.html": "start",
    "solutions.html": "usecases", "it-risk.html": "usecases", "code-risk.html": "usecases",
    "vendor-risk.html": "usecases",
    "platform.html": "how", "ontology.html": "how", "agents.html": "how", "models.html": "how",
    "connectors.html": "how",
    "ask-guide.html": "guides", "guide.html": "guides", "admin-cheatsheet.html": "guides",
    "releases.html": "guides",
    "security.html": "trust", "evidence.html": "trust",
}

# The short footer lists (label, href). Kept close to the menus so they cannot drift apart.
FOOTER_EXTRA = {
    "start": [("Commercial licence", "mailto:info@thinkingsense.ai")],
}

DEFAULT_CTA = '<a class="btn small primary" href="deploy-docker.html">Quick start</a>'

LOGO = ('<svg class="logo" viewBox="150 124 724 740" aria-hidden="true" focusable="false">'
        '<polygon class="lg-hex" points="512,190 805,350 805,672 512,830 218,672 218,350" fill="none" '
        'stroke-width="36" stroke-linejoin="round"/><g class="lg-spoke" stroke-width="34">'
        '<line x1="512" y1="190" x2="512" y2="512"/><line x1="218" y1="672" x2="512" y2="512"/>'
        '<line x1="805" y1="672" x2="512" y2="512"/></g><circle class="lg-node" cx="512" cy="192" r="53"/>'
        '<circle class="lg-node" cx="218" cy="672" r="53"/><circle class="lg-node" cx="805" cy="672" r="53"/>'
        '<circle class="lg-hub" cx="512" cy="512" r="93"/></svg>')

CSS = """/* SITE-NAV:start (written by tools/site_nav.py; edit there) */
  .navlinks{ display:flex; align-items:center; gap:4px; font-size:13.5px; }
  .navdrop-trigger{ padding:8px 10px; border-radius:8px; font-weight:660; color:var(--ink-dim); }
  .navdrop-trigger:hover, .navdrop.open > .navdrop-trigger{ color:var(--accent); background:var(--mist); }
  .navdrop.current > .navdrop-trigger{ color:var(--accent); }
  .navdrop-menu{ margin-top:8px; min-width:292px; padding:6px; text-align:left; }
  .navdrop-menu::before{ top:-10px; height:10px; }
  .navdrop:last-child .navdrop-menu{ left:auto; right:0; transform:none; }
  .navdrop-menu a{ display:block; padding:8px 10px; border-radius:7px; white-space:normal; text-decoration:none; color:var(--ink); }
  .navdrop-menu a b{ display:block; font-size:13.5px; font-weight:680; }
  .navdrop-menu a span{ display:block; font-size:12px; font-weight:500; color:var(--ink-faint); line-height:1.35; margin-top:1px; }
  .navdrop-menu a:hover{ background:var(--panel-2); }
  .navdrop-menu a:hover b{ color:var(--accent); }
  .navdrop-menu a[aria-current="page"] b{ color:var(--accent); }
  .navdrop.open .navdrop-menu{ display:block; }
  .mobilenav-panel{ min-width:250px; max-height:calc(100vh - 90px); overflow-y:auto; padding:8px; }
  .mobilenav-panel .mn-head{ font-family:ui-monospace,"SFMono-Regular",Consolas,monospace; font-size:10.5px; font-weight:700; letter-spacing:.08em; text-transform:uppercase; color:var(--accent); padding:10px 10px 4px; }
  .mobilenav-panel .mn-group + .mn-group{ border-top:1px solid var(--rule); margin-top:4px; }
  .mobilenav-panel a{ display:block; padding:7px 10px; }
  .mobilenav-panel a[aria-current="page"]{ color:var(--accent); }
  .mobilenav{ display:none; position:relative; margin-left:auto; }
  @media (max-width:980px){ .navlinks{ display:none; } .mobilenav{ display:block; } }
  .footer-grid.site-footer{ grid-template-columns:1.5fr repeat(5,1fr); gap:22px; }
  .footer-grid.site-footer h4{ margin-bottom:10px; }
  .footer-grid.site-footer li{ margin-bottom:6px; line-height:1.35; }
  .footer-grid.site-footer a{ font-size:13px; }
  @media (max-width:980px){ .footer-grid.site-footer{ grid-template-columns:repeat(3,1fr); } .footer-grid.site-footer > div:first-child{ grid-column:1 / -1; } }
  @media (max-width:560px){ .footer-grid.site-footer{ grid-template-columns:1fr 1fr; } }
  /* SITE-NAV:end */"""

JS = """<!-- SITE-NAV:js:start (written by tools/site_nav.py) -->
<script>
(function(){
  var drops = document.querySelectorAll('nav.top .navdrop');
  function closeAll(except){
    drops.forEach(function(d){ if(d!==except){ d.classList.remove('open'); var b=d.querySelector('.navdrop-trigger'); if(b) b.setAttribute('aria-expanded','false'); } });
  }
  drops.forEach(function(d){
    var b = d.querySelector('.navdrop-trigger');
    b.addEventListener('click', function(e){
      e.stopPropagation();
      var open = !d.classList.contains('open');
      closeAll(d);
      d.classList.toggle('open', open);
      b.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  });
  document.addEventListener('click', function(e){ if(!e.target.closest('nav.top .navdrop')) closeAll(null); });
  document.addEventListener('keydown', function(e){ if(e.key==='Escape') closeAll(null); });
})();
</script>
<!-- SITE-NAV:js:end -->"""


def esc(s):
    return html.escape(s, quote=True)


def page_of(href):
    return href.split("#", 1)[0]


def is_current(href, page):
    # A menu item marks the page it opens, but not a section link on that page.
    return "#" not in href and page_of(href) == page


def build_nav(page, cta):
    group = PAGE_GROUP.get(page)
    drops, mobile = [], []
    for key, label, items in NAV:
        links, mlinks = [], []
        for text, href, desc in items:
            cur = ' aria-current="page"' if is_current(href, page) else ""
            links.append(f'          <a href="{esc(href)}"{cur}><b>{esc(text)}</b><span>{esc(desc)}</span></a>')
            mlinks.append(f'            <a href="{esc(href)}"{cur}>{esc(text)}</a>')
        cls = "navdrop current" if key == group else "navdrop"
        drops.append(
            f'      <div class="{cls}">\n'
            f'        <button class="navdrop-trigger" type="button" aria-expanded="false" aria-controls="sitenav-{key}">'
            f'{esc(label)} <span class="caret" aria-hidden="true">▾</span></button>\n'
            f'        <div class="navdrop-menu" id="sitenav-{key}">\n' + "\n".join(links) + "\n        </div>\n      </div>")
        mobile.append(f'          <div class="mn-group"><div class="mn-head">{esc(label)}</div>\n' + "\n".join(mlinks) + "\n          </div>")
    return (
        '<nav class="top" aria-label="Documentation">\n'
        '  <div class="inner">\n'
        '    <div class="brandwrap">\n'
        '      <a class="brand" href="https://thinkingsense.ai" title="ThinkingSense home" style="text-decoration:none; color:var(--ink);">\n'
        f'        {LOGO}<span>thinking sense</span>\n'
        '      </a>\n'
        '      <a class="brand-docs" href="index.html">Docs</a>\n'
        '    </div>\n'
        '    <div class="navlinks">\n' + "\n".join(drops) + "\n    </div>\n"
        '    <div class="mobilenav">\n'
        '      <details>\n'
        '        <summary>Menu</summary>\n'
        '        <div class="mobilenav-panel">\n' + "\n".join(mobile) + "\n        </div>\n"
        '      </details>\n'
        '    </div>\n'
        '    <div class="navcta">\n'
        f'      {cta}\n'
        '    </div>\n'
        '  </div>\n'
        '</nav>')


def build_footer(page):
    cols = []
    for key, label, items in NAV:
        lis = []
        for text, href, _ in items + [(t, h, "") for t, h in FOOTER_EXTRA.get(key, [])]:
            cur = ' aria-current="page"' if is_current(href, page) else ""
            lis.append(f'          <li><a href="{esc(href)}"{cur}>{esc(text)}</a></li>')
        cols.append(f'      <div>\n        <h4>{esc(label)}</h4>\n        <ul>\n' + "\n".join(lis) + "\n        </ul>\n      </div>")
    return (
        '<footer>\n'
        '  <div class="wrap">\n'
        '    <div class="footer-grid site-footer">\n'
        '      <div>\n'
        '        <div class="brand" style="margin-bottom:12px">\n'
        f'          {LOGO}<span>thinking sense</span>\n'
        '        </div>\n'
        '        <p style="font-size:13.5px; color:var(--ink-dim); max-width:300px;">The ThinkingSense documentation: how to try it, '
        'what it does for each use case, how it works, and how to run it. The product site is '
        '<a href="https://thinkingsense.ai">thinkingsense.ai</a>.</p>\n'
        '      </div>\n' + "\n".join(cols) + "\n    </div>\n"
        '    <div class="footer-bottom">© 2026 ThinkingSense. ThinkingSense is proprietary software; the free-edition Docker image is publicly available — see the Docker repo for its terms.</div>\n'
        '  </div>\n'
        '</footer>')


NAV_RE = re.compile(r'<nav class="top".*?</nav>', re.S)
FOOTER_RE = re.compile(r'<footer>.*?</footer>', re.S)
CTA_RE = re.compile(r'<div class="navcta">\s*(.*?)\s*</div>', re.S)
CSS_RE = re.compile(r'\s*/\* SITE-NAV:start.*?/\* SITE-NAV:end \*/', re.S)
JS_RE = re.compile(r'\s*<!-- SITE-NAV:js:start.*?<!-- SITE-NAV:js:end -->', re.S)


def rewrite(page, text):
    m = NAV_RE.search(text)
    if not m:
        return text
    cta_m = CTA_RE.search(m.group(0))
    cta = cta_m.group(1).strip() if cta_m else DEFAULT_CTA
    text = text[:m.start()] + build_nav(page, cta) + text[m.end():]
    text = FOOTER_RE.sub(lambda _: build_footer(page), text, count=1)
    text = CSS_RE.sub("", text, count=1)
    text = text.replace("</style>", "\n  " + CSS + "\n</style>", 1)
    text = JS_RE.sub("", text, count=1)
    i = text.rfind("</body>")
    text = text[:i].rstrip() + "\n\n" + JS + "\n" + text[i:]
    return text


def main():
    check = "--check" in sys.argv
    stale = []
    for path in sorted(ROOT.glob("*.html")):
        old = path.read_text(encoding="utf-8")
        new = rewrite(path.name, old)
        if new != old:
            stale.append(path.name)
            if not check:
                path.write_text(new, encoding="utf-8")
    if check:
        if stale:
            print("Out of date: " + ", ".join(stale))
            sys.exit(1)
        print("All pages up to date.")
    else:
        print(("Rewrote: " + ", ".join(stale)) if stale else "Nothing to change.")


if __name__ == "__main__":
    main()
