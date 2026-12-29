#!/usr/bin/env python3
"""Write the shared parts of the docs site: menus, footer, head tags and the index files.

The site has no build step: each page carries its own copy of the top navigation, the
footer and the head tags that search engines read. Edit the tables below, then run

    python3 tools/site_nav.py           # rewrite every page and the index files
    python3 tools/site_nav.py --check   # exit 1 if anything is out of date

from the repository root. In each page that has them, the script replaces:

  * <nav class="top"> ... </nav>                    the desktop menus and the phone menu
  * <footer> ... </footer>                          the footer columns
  * <main id="main"> ... </main>                    the landmark around the page content
  * <!-- SITE-META:start --> ... :end -->           canonical link, social tags, structured data
  * <!-- SITE-DIRECTORY:start --> ... :end -->      the homepage's list of every page
  * /* SITE-NAV:start */ ... /* SITE-NAV:end */      the navigation CSS, at the end of <style>
  * <!-- SITE-NAV:js:start --> ... :end -->         the small script that opens menus on tap

Each page keeps its own call-to-action button (the one on the right of the bar). Pages with
no <nav class="top"> (the full-screen click-throughs) get only the head tags.

It also writes, at the repository root:

  * sitemap.xml      every page, for search engines
  * robots.txt       allows all crawlers and names the sitemap
  * llms.txt         a short, linked map of the docs for AI tools (llmstxt.org)
  * llms-full.txt    the text of every docs page in one Markdown file
"""
import html
import json
import pathlib
import re
import sys
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = "https://thinkingsense-ai.github.io/"
PRODUCT_SITE = "https://www.thinkingsense.ai/"
DOCKER_REPO = "https://github.com/thinkingsense-ai/Docker"
VIDEO_DEMOS = BASE + "Docker/video-demo/"
SITE_NAME = "ThinkingSense documentation"

# What ThinkingSense is, in two sentences: used by llms.txt and the homepage's structured data.
SUMMARY = (
    "ThinkingSense is a governed query and agent layer that sits between people, AI agents and "
    "the systems that hold the data. It answers questions in plain English or SQL by planning one "
    "statement across many sources where they live, applies each person's row and column rules "
    "before anything runs, records what ran, and routes agent actions to a person for approval."
)

# The destinations. Each item: (label, href, one-line description for the desktop menu).
NAV = [
    ("start", "Get started", [
        ("Quick start with Docker", "deploy-docker.html", "The free edition on your machine, then a first question"),
        ("Choose a deployment", "deploy.html", "Local Docker, AWS, Azure, Google Cloud or Oracle Cloud"),
        ("Sample data", "demo-data.html", "Data sets with approved questions, and what to ask them"),
        ("Product tour", "demo.html", "45 screens from a running server, no setup"),
    ]),
    ("guides", "Guides", [
        ("Use the Ask app", "ask-guide.html", "Ask, check, save and share answers"),
        ("Admin guide", "guide.html", "Connect sources, set access, check answers"),
        ("Data sources", "admin-sources.html", "Connect a database and check a known record"),
        ("Users and access", "admin-access.html", "Set sign-in, workspace access and column rules"),
        ("Answer quality", "admin-quality.html", "Review, test and improve answers"),
        ("Deployment operations", "admin-operations.html", "Health, agent workflows and troubleshooting"),
        ("Admin cheat sheet", "admin-cheatsheet.html", "Every page of the admin console"),
    ]),
    ("usecases", "Use cases", [
        ("All use cases", "solutions.html", "Walkthroughs, datasets and edition requirements"),
        ("IT and operational risk", "it-risk.html", "One question across two databases, then an approved action"),
        ("Code risk", "code-risk.html", "Published vulnerabilities to approved changes"),
        ("Vendor risk", "vendor-risk.html", "Vendors, their evidence and what is still open"),
    ]),
    ("how", "Platform & security", [
        ("Architecture overview", "platform.html", "Components, the query path, and where permissions apply"),
        ("Ontology & knowledge graph", "ontology.html", "Entities, metrics and terms, and how they are reviewed"),
        ("Governed agents", "agents.html", "Triggers, tools, rules and approvals"),
        ("Model tuning", "models.html", "Train a small model for a task you repeat"),
        ("Security", "security.html", "Identity, row and column rules, audit history"),
        ("Benchmarks and evidence", "evidence.html", "Benchmark results and how they were measured"),
    ]),
    ("reference", "Reference", [
        ("APIs and protocols", "api.html", "HTTP, PostgreSQL wire protocol, MCP and workflows"),
        ("Configuration", "configuration.html", "Environment variables, ports and defaults"),
        ("Connectors", "connectors.html", "Every supported source, and how to add one"),
        ("What’s new", "releases.html", "What changed in each version"),
    ]),
]

# Which destination each page belongs to, for highlighting where the reader is.
PAGE_GROUP = {
    "index.html": None,
    "deploy.html": "start", "deploy-docker.html": "start", "demo-data.html": "start",
    "deploy-aws.html": "start", "deploy-azure.html": "start", "deploy-gcp.html": "start",
    "deploy-oci.html": "start", "demo.html": "start",
    "platform.html": "how", "ontology.html": "how", "agents.html": "how", "models.html": "how",
    "api.html": "reference", "configuration.html": "reference", "connectors.html": "reference",
    "releases.html": "reference",
    "guide.html": "guides", "admin-cheatsheet.html": "guides", "ask-guide.html": "guides",
    "admin-sources.html": "guides", "admin-access.html": "guides",
    "admin-quality.html": "guides", "admin-operations.html": "guides",
    "solutions.html": "usecases", "it-risk.html": "usecases", "code-risk.html": "usecases",
    "vendor-risk.html": "usecases", "code-risk-demo.html": "usecases",
    "security.html": "how", "evidence.html": "how",
}

# The page a destination's breadcrumb points at.
GROUP_HOME = {
    "start": "deploy.html", "how": "platform.html", "reference": "api.html", "guides": "guide.html",
    "usecases": "solutions.html",
}

# Footer links beyond the menus (label, href).
FOOTER_EXTRA = {
    "reference": [("Docker repository", DOCKER_REPO), ("llms.txt for AI tools", "llms.txt")],
    "usecases": [("Recorded demos", VIDEO_DEMOS)],
}

# Pages left out of llms-full.txt (full-screen click-throughs with little text of their own).
NOT_IN_FULL_TEXT = {"demo.html", "code-risk-demo.html"}

DEFAULT_CTA = '<a class="btn small primary" href="deploy-docker.html">Quick start</a>'

LOGO = ('<svg class="logo" viewBox="150 124 724 740" aria-hidden="true" focusable="false">'
        '<polygon class="lg-hex" points="512,190 805,350 805,672 512,830 218,672 218,350" fill="none" '
        'stroke-width="36" stroke-linejoin="round"/><g class="lg-spoke" stroke-width="34">'
        '<line x1="512" y1="190" x2="512" y2="512"/><line x1="218" y1="672" x2="512" y2="512"/>'
        '<line x1="805" y1="672" x2="512" y2="512"/></g><circle class="lg-node" cx="512" cy="192" r="53"/>'
        '<circle class="lg-node" cx="218" cy="672" r="53"/><circle class="lg-node" cx="805" cy="672" r="53"/>'
        '<circle class="lg-hub" cx="512" cy="512" r="93"/></svg>')

CSS = """/* SITE-NAV:start (written by tools/site_nav.py; edit there) */
  /* Brand: the colours, type and shapes of www.thinkingsense.ai, which has no dark mode, so neither do these pages. */
  :root{ color-scheme:light;
    --bg:#ffffff; --panel:#ffffff; --panel-2:#f4f8f5; --mist:#f4f8f5; --ink:#112e30; --ink-dim:#506665; --ink-faint:#506665;
    --rule:#d8e5df; --rule-strong:#a8bfb8; --forest:#0c3c38; --forest-2:#0c3c38; --mint:#a7e8cc; --on-accent:#ffffff;
    --logo-hex:#087969; --logo-node:#2fa58f; --logo-hub:#0c3c38; --navy:#0c3c38; --navy-soft:#f4f8f5;
    --accent:#087969; --accent-soft:#e6f2eb; --accent-strong:#0c3c38; --teal:#0c3c38; --teal-soft:#e6f2eb;
    --amber:#8a4b14; --amber-soft:#fbefe3; --purple:#20474a; --purple-soft:#e8f3ee;
    --code-bg:#0c3c38; --code-ink:#d7e7e0; --code-accent:#9fd3bf; --code-string:#f8cb80; --code-comment:#adc4ba;
    --diagram-ink:#0c3c38; --diagram-line:#78988d;
    --hero-dark:#0c3c38; --hero-card:#173b40; --hero-line:#52736d; --hero-text:#c7d9d6; --hero-mint:#a7e8cc; --foot-text:#c9ddd5;
    --hero-glow:transparent; --radius:10px;
    --sans:-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;
    --display:var(--sans); }
  body{ font-family:var(--sans); }
  h1, h2, h3{ font-family:var(--display); font-weight:700; }
  h1{ letter-spacing:-.03em; }
  h2{ letter-spacing:-.02em; }
  .eyebrow, .kicker{ font-family:var(--sans); font-weight:600; letter-spacing:.1em; color:var(--accent); }
  .eyebrow{ background:none; border:0; border-radius:0; padding:0; font-size:12.5px; }
  .btn{ font-weight:600; }
  #main .btn, #main .btn.large{ border-radius:8px; }
  nav.top .btn{ border-radius:8px; }
  nav.top{ background:rgba(255,255,255,.96); -webkit-backdrop-filter:blur(8px); backdrop-filter:blur(8px); }
  #main > section{ background:var(--bg); }
  #main > section.rule-top{ border-top:1px solid var(--rule); }
  #main .hero{ padding-block:clamp(1.75rem,4vw,3rem); }
  #main .hero .hero-ctas{ margin-bottom:1rem; }
  #main :where(section, h2, h3, h4)[id]{ scroll-margin-top:5rem; }
  .reference-screen, .release-index{ margin:1rem 0; }
  .reference-screen summary, .release-index summary{ color:var(--accent); cursor:pointer; font-weight:600; }
  .reference-screen{ max-width:760px; }
  .req-label{ display:none; }
  @media(max-width:600px){
    .cfg-table.requirements, .requirements tbody, .requirements tr, .requirements td{ display:block; width:100%; }
    .requirements thead{ position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%); }
    .requirements tr{ padding:.8rem 1rem; border-bottom:1px solid var(--rule); }
    .cfg-table.requirements td{ border:0; padding:.2rem 0; }
    .cfg-table.requirements td:first-child{ font:700 1rem/1.4 var(--sans); color:var(--ink); }
    .req-label{ display:block; color:var(--accent); font-size:.8rem; font-weight:600; }
  }
  @media (prefers-reduced-motion:reduce){ html{ scroll-behavior:auto; } }
  footer{ background:var(--panel); color:var(--ink-dim); border-top:1px solid var(--rule); }
  footer .brand span, .footer-grid.site-footer h4{ color:var(--ink); }
  .footer-grid.site-footer a, .footer-blurb{ color:var(--ink-dim); }
  .footer-grid.site-footer a:hover, .footer-blurb a{ color:var(--accent); }
  .footer-blurb{ font-size:13.5px; max-width:300px; }
  footer .footer-bottom{ color:var(--ink-dim); border-top-color:var(--rule); }
  .btn.primary{ background:var(--forest); color:var(--on-accent); }
  .btn.primary:hover{ background:var(--accent); }
  .navlinks{ display:flex; align-items:center; gap:2px; font-size:13.5px; }
  .navdrop-trigger{ padding:8px 9px; border-radius:8px; font-weight:560; color:var(--ink); }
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
  .mobilenav-panel .mn-group summary{ display:flex; justify-content:space-between; align-items:center; padding:10px; border:0; color:var(--ink); font-size:15px; }
  .mn-group summary::after{ content:"+"; color:var(--accent); }
  .mn-group[open] summary::after{ content:"−"; }
  .mobilenav-panel .mn-group + .mn-group{ border-top:1px solid var(--rule); }
  .mobilenav-panel a{ display:block; padding:7px 10px; }
  .mobilenav-panel a[aria-current="page"]{ color:var(--accent); }
  .mobilenav{ display:none; position:relative; margin-left:auto; }
  @media (max-width:1060px){ .navlinks{ display:none; } .mobilenav{ display:block; } }
  @media(max-width:520px){
    nav.top .inner{ position:relative; }
    .mobilenav{ position:static; }
    .mobilenav-panel{ left:12px; right:12px; top:100%; min-width:0; }
  }
  .compact-action{ display:none; }
  @media(max-width:400px){
    nav.top .navcta{ display:none; }
    .mobilenav-panel .compact-action{ display:block; padding:6px 10px; }
  }
  @media(max-width:360px){
    nav.top .inner{ gap:4px; padding-inline:8px; }
    .mobilenav > details > summary{ padding-inline:8px; }
  }
  .skip-link{ position:absolute; left:-9999px; top:10px; z-index:50; padding:8px 12px; border-radius:8px; background:var(--panel); color:var(--accent); font-weight:680; }
  .skip-link:focus{ left:12px; }
  .section-head h1{ font-size:clamp(1.5rem,2.5vw,2.15rem); margin-bottom:14px; }
  .toc{ display:flex; flex-wrap:wrap; align-items:baseline; gap:6px 14px; margin-top:26px; padding:14px 16px; border:1px solid var(--rule); border-radius:12px; background:var(--panel); font-size:13.5px; }
  .toc .toc-h{ font-size:11px; font-weight:700; letter-spacing:.1em; text-transform:uppercase; color:var(--accent); margin-right:4px; }
  .toc a{ text-decoration:none; }
  .toc a:hover{ text-decoration:underline; }
  .tablewrap{ max-width:100%; overflow-x:auto; }
  .cfg-table code{ font-size:12px; }
  .cfg-table.plain td:first-child{ font-family:inherit; font-size:13px; white-space:normal; color:var(--ink); font-weight:650; }
  .sub-h{ font-family:var(--display); font-size:17px; font-weight:700; letter-spacing:-.01em; margin:30px 0 12px; }
  .tech-steps{ margin:6px 0 20px; padding-left:22px; display:grid; gap:10px; font-size:14.5px; color:var(--ink-dim); max-width:960px; }
  .tech-steps b{ color:var(--ink); }
  .tech-steps pre.code{ margin-top:10px; font-size:12.5px; }
  .tech-list{ margin:6px 0 18px; padding-left:20px; display:grid; gap:9px; font-size:14.5px; color:var(--ink-dim); max-width:960px; }
  .tech-list b{ color:var(--ink); }
  .tech-steps, .tech-list{ grid-template-columns:minmax(0,1fr); }
  .tech-steps li, .tech-list li{ min-width:0; overflow-wrap:anywhere; }
  .footer-grid.site-footer{ grid-template-columns:1.4fr repeat(5,1fr); gap:20px; }
  .footer-grid.site-footer h4{ margin-bottom:10px; }
  .footer-grid.site-footer li{ margin-bottom:6px; line-height:1.35; }
  .footer-grid.site-footer a{ font-size:13px; }
  @media (max-width:1060px){ .footer-grid.site-footer{ grid-template-columns:repeat(3,1fr); } .footer-grid.site-footer > div:first-child{ grid-column:1 / -1; } }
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


def url_of(page):
    return BASE if page == "index.html" else BASE + page


def group_label(key):
    return next(label for k, label, _ in NAV if k == key)


# ---------------------------------------------------------------- menus and footer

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
        expanded = " open" if key == group else ""
        mobile.append(f'          <details class="mn-group"{expanded}><summary>{esc(label)}</summary>\n'
                      + "\n".join(mlinks) + "\n          </details>")
    return (
        '<nav class="top" aria-label="Documentation">\n'
        '  <a class="skip-link" href="#main">Skip to content</a>\n'
        '  <div class="inner">\n'
        '    <div class="brandwrap">\n'
        f'      <a class="brand product-wordmark" href="{PRODUCT_SITE}" title="ThinkingSense product site">\n'
        f'        {LOGO}<span>thinking sense</span>\n'
        '      </a>\n'
        '      <a class="brand-docs" href="index.html">Docs</a>\n'
        '    </div>\n'
        '    <div class="navlinks">\n' + "\n".join(drops) + "\n    </div>\n"
        '    <div class="mobilenav">\n'
        '      <details>\n'
        '        <summary>Menu</summary>\n'
        f'        <div class="mobilenav-panel"><a href="index.html">Docs home</a>\n'
        f'          <div class="compact-action">{cta}</div>\n' + "\n".join(mobile) + "\n        </div>\n"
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
        '        <p class="footer-blurb">Technical documentation for ThinkingSense: '
        'architecture, APIs, configuration, deployment and operations. Product information is on '
        f'<a href="{PRODUCT_SITE}">thinkingsense.ai</a>.</p>\n'
        '      </div>\n' + "\n".join(cols) + "\n    </div>\n"
        '    <div class="footer-bottom">© 2026 ThinkingSense. ThinkingSense is proprietary software; the free-edition Docker image is publicly available — see the Docker repo for its terms.</div>\n'
        '  </div>\n'
        '</footer>')


# ---------------------------------------------------------------- head tags

def plain(fragment):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", fragment))).strip()


def page_facts(page, text):
    title = plain(re.search(r"<title>(.*?)</title>", text, re.S).group(1))
    m = re.search(r'<meta name="description" content="(.*?)">', text, re.S)
    desc = html.unescape(m.group(1)) if m else ""
    h = re.search(r"<h1[^>]*>(.*?)</h1>", text, re.S)
    headline = plain(h.group(1)) if h else title
    return title, desc, headline


def build_meta(page, text):
    title, desc, headline = page_facts(page, text)
    url = url_of(page)
    org = {"@type": "Organization", "@id": PRODUCT_SITE + "#organization", "name": "ThinkingSense",
           "url": PRODUCT_SITE, "sameAs": ["https://github.com/thinkingsense-ai"]}
    site = {"@type": "WebSite", "@id": BASE + "#website", "url": BASE, "name": SITE_NAME,
            "description": SUMMARY, "inLanguage": "en", "publisher": {"@id": org["@id"]}}
    if page == "index.html":
        graph = [site, org]
    else:
        crumbs = [("Docs", BASE)]
        group = PAGE_GROUP.get(page)
        if group and GROUP_HOME[group] != page:
            crumbs.append((group_label(group), url_of(GROUP_HOME[group])))
        crumbs.append((headline, url))
        graph = [
            {"@type": "TechArticle", "@id": url + "#article", "headline": headline, "name": title,
             "description": desc, "url": url, "inLanguage": "en",
             "isPartOf": {"@id": site["@id"]}, "publisher": {"@id": org["@id"]},
             "about": {"@type": "SoftwareApplication", "name": "ThinkingSense",
                       "applicationCategory": "BusinessApplication", "url": PRODUCT_SITE}},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(crumbs)]},
        ]
    ld = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, indent=1)
    ld = ld.replace("</", "<\\/")
    kind = "website" if page == "index.html" else "article"
    return (
        '<!-- SITE-META:start (written by tools/site_nav.py) -->\n'
        f'<link rel="canonical" href="{esc(url)}">\n'
        f'<meta property="og:type" content="{kind}">\n'
        f'<meta property="og:site_name" content="{esc(SITE_NAME)}">\n'
        f'<meta property="og:title" content="{esc(title)}">\n'
        f'<meta property="og:description" content="{esc(desc)}">\n'
        f'<meta property="og:url" content="{esc(url)}">\n'
        '<meta name="twitter:card" content="summary">\n'
        '<link rel="help" type="text/plain" href="llms.txt" title="Documentation map for AI tools">\n'
        f'<script type="application/ld+json">\n{ld}\n</script>\n'
        '<!-- SITE-META:end -->')


# ---------------------------------------------------------------- brand

SERIF = 'Georgia,"Times New Roman",serif'
STYLE_RE = re.compile(r'(<style[^>]*>)(.*?)(</style>)', re.S)
DARK_MEDIA = re.compile(r'@media[^{]*prefers-color-scheme\s*:\s*dark', re.S)


def strip_dark(css):
    """Drop every top-level rule that only applies in dark mode: an @media (prefers-color-scheme: dark)
    block, or a rule whose selectors all start with :root[data-theme="dark"]. The product site is light only."""
    cut, i, sel, n = [], 0, 0, len(css)
    while i < n:
        if css.startswith("/*", i):
            i = sel = css.index("*/", i) + 2
            continue
        if css[i] == ";":
            i = sel = i + 1
            continue
        if css[i] != "{":
            i += 1
            continue
        depth, k = 0, i
        while True:
            if css.startswith("/*", k):
                k = css.index("*/", k) + 2
                continue
            if css[k] == "{":
                depth += 1
            elif css[k] == "}":
                depth -= 1
                if depth == 0:
                    break
            k += 1
        selector = css[sel:i].strip()
        parts = [s.strip() for s in selector.split(",")]
        if DARK_MEDIA.match(selector) or all(s.startswith(':root[data-theme="dark"]') for s in parts):
            start = sel + (len(css[sel:i]) - len(css[sel:i].lstrip()))
            cut.append((start, k + 1))
        i = sel = k + 1
    for s, e in reversed(cut):
        css = css[:s].rstrip(" \t") + css[e:]
    return css


# ---------------------------------------------------------------- rewriting a page

NAV_RE = re.compile(r'<nav class="top".*?</nav>', re.S)
FOOTER_RE = re.compile(r'<footer>.*?</footer>', re.S)
CTA_RE = re.compile(r'<div class="navcta">\s*(.*?)\s*</div>', re.S)
CSS_RE = re.compile(r'\s*/\* SITE-NAV:start.*?/\* SITE-NAV:end \*/', re.S)
JS_RE = re.compile(r'\s*<!-- SITE-NAV:js:start.*?<!-- SITE-NAV:js:end -->', re.S)
META_RE = re.compile(r'\n?<!-- SITE-META:start.*?<!-- SITE-META:end -->', re.S)
DIR_RE = re.compile(r'<!-- SITE-DIRECTORY:start -->.*?<!-- SITE-DIRECTORY:end -->', re.S)
MAIN_OPEN, MAIN_CLOSE = '\n<main id="main">\n', '\n</main>\n'


def build_directory():
    """The homepage's list of every destination and page, from the same table as the menus."""
    cols = []
    for key, label, items in NAV:
        lis = "\n".join(f'          <li><a href="{esc(href)}">{esc(text)}</a></li>' for text, href, _ in items)
        cols.append(f'      <div class="dest">\n        <h3>{esc(label)}</h3>\n        <ul>\n{lis}\n        </ul>\n      </div>')
    return ('<!-- SITE-DIRECTORY:start -->\n    <div class="dest-grid">\n' + "\n".join(cols)
            + '\n    </div>\n<!-- SITE-DIRECTORY:end -->')


def rewrite(page, text):
    text = META_RE.sub("", text, count=1)
    anchor = re.search(r'<meta name="description"[^>]*>|<title>.*?</title>', text, re.S)
    text = text[:anchor.end()] + "\n" + build_meta(page, text) + text[anchor.end():]

    m = NAV_RE.search(text)
    if not m:
        return text
    text = STYLE_RE.sub(lambda s: s.group(1) + strip_dark(s.group(2)).replace(SERIF, "var(--display)") + s.group(3), text)
    m = NAV_RE.search(text)
    cta_m = CTA_RE.search(m.group(0))
    cta = cta_m.group(1).strip() if cta_m else DEFAULT_CTA
    text = text[:m.start()] + build_nav(page, cta) + text[m.end():]
    text = FOOTER_RE.sub(lambda _: build_footer(page), text, count=1)
    text = DIR_RE.sub(lambda _: build_directory(), text, count=1)

    # The <main> landmark wraps everything between the menu bar and the footer.
    text = text.replace(MAIN_OPEN, "\n", 1).replace(MAIN_CLOSE, "\n", 1)
    nav_end = NAV_RE.search(text).end()
    foot = text.index("<footer>")
    body = text[nav_end:foot].strip("\n")
    text = text[:nav_end] + MAIN_OPEN + body + MAIN_CLOSE + "\n" + text[foot:]

    text = CSS_RE.sub("", text, count=1)
    text = text.replace("</style>", "\n  " + CSS + "\n</style>", 1)
    text = JS_RE.sub("", text, count=1)
    i = text.rfind("</body>")
    text = text[:i].rstrip() + "\n\n" + JS + "\n" + text[i:]
    return text


# ---------------------------------------------------------------- index files

class ToMarkdown(HTMLParser):
    """Turns a page's content into plain Markdown for llms-full.txt."""
    SKIP = {"script", "style", "svg", "nav", "footer", "button", "noscript", "template"}
    BLOCK = {"p", "div", "section", "article", "ul", "ol", "dl", "table", "figure", "details",
             "summary", "blockquote", "header", "aside", "main", "figcaption"}

    def __init__(self, page):
        super().__init__(convert_charrefs=True)
        self.page, self.out, self.skip, self.pre, self.href = page, [], 0, 0, None
        self.link_text, self.row, self.rows, self.head_row = [], None, 0, False

    def emit(self, s):
        if self.href is not None:
            self.link_text.append(s)
        elif self.row is not None:
            self.row[-1].append(s) if self.row else None
        else:
            self.out.append(s)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self.skip or tag in self.SKIP or a.get("aria-hidden") == "true" or "skip-link" in (a.get("class") or ""):
            if tag not in ("br", "img", "hr", "input", "meta", "link"):
                self.skip += 1
            return
        if re.fullmatch(r"h[1-6]", tag):
            self.out.append("\n\n" + "#" * int(tag[1]) + " ")
        elif tag == "pre":
            self.pre += 1
            self.out.append("\n\n```\n")
        elif tag == "code" and not self.pre:
            self.emit("`")
        elif tag == "li":
            self.out.append("\n- ")
        elif tag in ("dt",):
            self.out.append("\n- **")
        elif tag == "dd":
            self.out.append(": ")
        elif tag == "tr":
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.head_row = self.head_row or (tag == "th" and a.get("scope") != "row")
            self.row.append([])
        elif tag == "br":
            self.emit("\n" if self.pre else " ")
        elif tag == "a" and a.get("href") and not a["href"].startswith(("#", "javascript:")):
            href = a["href"]
            if not re.match(r"[a-z]+:", href):
                href = BASE + href
            self.href, self.link_text = href, []
        elif tag in self.BLOCK:
            self.out.append("\n\n")

    def handle_endtag(self, tag):
        if self.skip:
            if tag not in ("br", "img", "hr", "input", "meta", "link"):
                self.skip -= 1
            return
        if re.fullmatch(r"h[1-6]", tag) or tag in self.BLOCK:
            self.out.append("\n\n")
        elif tag == "pre":
            self.pre -= 1
            self.out.append("\n```\n\n")
        elif tag == "code" and not self.pre:
            self.emit("`")
        elif tag == "dt":
            self.out.append("**")
        elif tag == "a" and self.href is not None:
            text = re.sub(r"\s+", " ", "".join(self.link_text)).strip()
            href, self.href = self.href, None
            self.emit(f"[{text}]({href})" if text else "")
        elif tag == "tr" and self.row is not None:
            cells = [re.sub(r"\s+", " ", "".join(c)).strip().replace("|", "\\|") for c in self.row]
            self.row = None
            if cells:
                self.out.append("\n| " + " | ".join(cells) + " |")
                if self.head_row:
                    self.out.append("\n|" + "---|" * len(cells))
                    self.head_row = False
                self.rows += 1
        elif tag == "table":
            self.out.append("\n\n")

    def handle_data(self, data):
        if self.skip:
            return
        self.emit(data if self.pre else re.sub(r"\s+", " ", data))

    def markdown(self):
        text = "".join(self.out)
        parts = re.split(r"(```.*?```)", text, flags=re.S)
        for i in range(0, len(parts), 2):
            p = re.sub(r"[ \t]+\n", "\n", parts[i])
            p = re.sub(r"\n[ \t]+", "\n", p)
            parts[i] = re.sub(r"\n{3,}", "\n\n", p)
        return re.sub(r"\n{3,}", "\n\n", "".join(parts)).strip() + "\n"


def page_markdown(page, text):
    m = re.search(r'<main id="main">(.*)</main>', text, re.S)
    body = m.group(1) if m else re.search(r"<body[^>]*>(.*)</body>", text, re.S).group(1)
    p = ToMarkdown(page)
    p.feed(body)
    p.close()
    return p.markdown()


def all_pages():
    """Every page in menu order, then any page the menus do not list."""
    order = ["index.html"]
    for _, _, items in NAV:
        for _, href, _ in items:
            if "#" not in href and href not in order:
                order.append(href)
    rest = sorted(p.name for p in ROOT.glob("*.html") if p.name not in order)
    return [p for p in order + rest if (ROOT / p).exists()]


def build_index_files(texts):
    pages = all_pages()
    facts = {p: page_facts(p, texts[p]) for p in pages}

    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sitemap += [f"  <url><loc>{esc(url_of(p))}</loc></url>" for p in pages]
    sitemap += [f"  <url><loc>{esc(VIDEO_DEMOS)}</loc></url>", "</urlset>", ""]

    robots = f"User-agent: *\nAllow: /\n\nSitemap: {BASE}sitemap.xml\n"

    llms = [f"# {SITE_NAME}", "", f"> {SUMMARY}", "",
            f"This site is the technical documentation: architecture, APIs, configuration, deployment and "
            f"operations. Product information is on {PRODUCT_SITE}. The text of every page below is in one "
            f"file at {BASE}llms-full.txt.", ""]
    listed = set()
    for key, label, items in NAV:
        llms.append(f"## {label}")
        llms.append("")
        for text_, href, desc in items:
            p = page_of(href)
            if p in NOT_IN_FULL_TEXT or (ROOT / p).exists() is False:
                continue
            d = facts[p][1] if "#" not in href and facts[p][1] else desc
            llms.append(f"- [{text_}]({BASE + href}): {d}")
            listed.add(p)
        llms.append("")
    llms += ["## Optional", ""]
    llms.append(f"- [Product tour]({BASE}demo.html): 45 screens captured from a running server, the Ask app and the admin console.")
    llms.append(f"- [Code risk click-through]({BASE}code-risk-demo.html): 13 screens of the code risk workflow.")
    llms.append(f"- [Recorded demos]({VIDEO_DEMOS}): narrated videos of the use cases.")
    llms.append(f"- [Docker repository]({DOCKER_REPO}): compose files, upgrade and backup guides for the free edition.")
    llms.append("")

    full = [f"# {SITE_NAME}", "", f"> {SUMMARY}", "",
            f"Generated from the pages of {BASE} by tools/site_nav.py. Each page starts with a line naming its address.", ""]
    for p in pages:
        if p in NOT_IN_FULL_TEXT:
            continue
        full += ["", "---", "", f"Page: {url_of(p)}", f"Title: {facts[p][0]}", "", page_markdown(p, texts[p]).rstrip(), ""]

    return {
        "sitemap.xml": "\n".join(sitemap),
        "robots.txt": robots,
        "llms.txt": "\n".join(llms),
        "llms-full.txt": "\n".join(full) + "\n",
    }


def main():
    check = "--check" in sys.argv
    stale, texts = [], {}
    for path in sorted(ROOT.glob("*.html")):
        old = path.read_text(encoding="utf-8")
        new = rewrite(path.name, old)
        texts[path.name] = new
        if new != old:
            stale.append(path.name)
            if not check:
                path.write_text(new, encoding="utf-8")
    for name, content in build_index_files(texts).items():
        path = ROOT / name
        if not path.exists() or path.read_text(encoding="utf-8") != content:
            stale.append(name)
            if not check:
                path.write_text(content, encoding="utf-8")
    if check:
        if stale:
            print("Out of date: " + ", ".join(stale))
            sys.exit(1)
        print("All pages and index files up to date.")
    else:
        print(("Rewrote: " + ", ".join(stale)) if stale else "Nothing to change.")


if __name__ == "__main__":
    main()
