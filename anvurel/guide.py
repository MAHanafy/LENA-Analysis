"""The user guide: Markdown pages that GitHub shows as they are, rendered to HTML for offline help in the app.

The pages live in docs/guide, beside the screenshots in docs/images. build() writes a small website into a folder
of the app's own (pages, pictures, style and a search index), which opens in the default browser and needs no
internet connection.
"""

import html
import json
import re
import shutil
from pathlib import Path

import markdown
from markdown.extensions.fenced_code import FencedCodeExtension
from markdown.extensions.sane_lists import SaneListExtension
from markdown.extensions.tables import TableExtension
from markdown.extensions.toc import TocExtension

import automation

BASE = Path(__file__).resolve().parent
SOURCE = BASE / 'docs' / 'guide'
IMAGES = BASE / 'docs' / 'images'
CHANGELOG = BASE / 'CHANGELOG.md'

# Reading order of the guide. The change history comes from CHANGELOG.md beside the application.
PAGES = (
    'README.md',
    'getting-started.md',
    'pilot-review.md',
    'stage1-coding.md',
    'supervisor.md',
    'transcripts.md',
    'shortcuts.md',
    'glossary.md',
    'troubleshooting.md',
    'privacy-and-files.md',
    'CHANGELOG.md',
)
NAV_TITLES = {'README.md': 'Contents', 'CHANGELOG.md': "What's new"}


def html_name(page):
    """The HTML file for a Markdown page: README is the guide's index, CHANGELOG its "What's new" page."""
    return {'README.md': 'index.html', 'CHANGELOG.md': 'whats-new.html'}.get(page, Path(page).stem + '.html')


def source_path(page):
    return CHANGELOG if page == 'CHANGELOG.md' else SOURCE / page


def slug(text, separator='-'):
    """Heading anchors as GitHub makes them, so links like page.md#section work there and in the app."""
    text = html.unescape(re.sub(r'<[^>]+>', '', text)).strip().lower()
    return re.sub(r'[^\w\- ]', '', text).replace(' ', separator)


def title_of(text):
    match = re.search(r'^# (.+)$', text, re.M)
    return match.group(1).strip() if match else 'ADELA'


def links(text):
    """Relative link and image targets in a Markdown page, without their #section."""
    found = re.findall(r'!?\[[^\]]*\]\(([^)\s]+)\)', text) + re.findall(r'<img [^>]*src="([^"]+)"', text)
    return [t.split('#')[0] for t in found if t and not t.startswith(('http://', 'https://', 'mailto:', '#'))]


def anchors(text):
    """Section anchors of a Markdown page."""
    return {slug(m) for m in re.findall(r'^#{1,6} (.+)$', text, re.M)}


def _rewrite(body):
    """Point links at the HTML pages: guide pages by name, CHANGELOG.md at whats-new.html."""

    def page_link(match):
        target, section = match.group(1), match.group(2) or ''
        name = Path(target).name
        if name == 'CHANGELOG.md':
            return f'href="whats-new.html{section}"'
        if '/' not in target and name in PAGES:
            return f'href="{html_name(name)}{section}"'
        return match.group(0)

    body = re.sub(r'href="([^":#]+\.md)(#[^"]*)?"', page_link, body)
    body = re.sub(r'<table>', '<div class="table"><table>', body)
    body = re.sub(r'</table>', '</table></div>', body)
    return re.sub(r'href="(https?://[^"]+)"', r'href="\1" target="_blank" rel="noopener"', body)


def render(text):
    converter = markdown.Markdown(
        extensions=[
            TableExtension(),
            FencedCodeExtension(),
            SaneListExtension(),
            TocExtension(slugify=slug, permalink=False),
        ],
        output_format='html',
    )
    return _rewrite(converter.convert(text))


def _text(fragment):
    """Visible text of an HTML fragment: block ends become spaces, inline tags disappear."""
    fragment = re.sub(r'</(?:p|li|td|th|h\d|pre|blockquote|tr)>|<br\s*/?>', ' ', fragment)
    return re.sub(r'<[^>]+>', '', fragment)


def _sections(page, title, body):
    """Search records: one for each h2/h3 section of a page, with its text."""
    parts = re.split(r'(<h[23][^>]*id="[^"]*"[^>]*>.*?</h[23]>)', body, flags=re.S)
    records, heading, anchor = [], title, ''
    for part in parts:
        match = re.fullmatch(r'<h[23][^>]*id="([^"]*)"[^>]*>(.*?)</h[23]>', part, flags=re.S)
        if match:
            anchor, heading = match.group(1), html.unescape(re.sub(r'<[^>]+>', '', match.group(2))).strip()
            continue
        words = ' '.join(html.unescape(_text(part)).split())
        if words:
            records.append(
                dict(url=html_name(page) + ('#' + anchor if anchor else ''), page=title, section=heading, text=words)
            )
    return records


def _contents(body):
    """The page's own sections, for the "On this page" list."""
    return [
        (anchor, html.unescape(re.sub(r'<[^>]+>', '', heading)).strip())
        for anchor, heading in re.findall(r'<h2[^>]*id="([^"]*)"[^>]*>(.*?)</h2>', body, flags=re.S)
    ]


def _page(page, title, body, pages, version):
    index = [p for p, _ in pages].index(page)
    nav = []
    for other, other_title in pages:
        current = other == page
        mark = ' aria-current="page"' if current else ''
        item = f'<li><a href="{html_name(other)}"{mark}>{html.escape(other_title)}</a>'
        if current:
            sections = _contents(body)
            if sections:
                item += (
                    '<ol class="sections">'
                    + ''.join(f'<li><a href="#{a}">{html.escape(h)}</a></li>' for a, h in sections)
                    + '</ol>'
                )
        nav.append(item + '</li>')
    pager = []
    if index > 0:
        prior, prior_title = pages[index - 1]
        pager.append(f'<a class="prior" href="{html_name(prior)}"><span>Previous</span>{html.escape(prior_title)}</a>')
    if index + 1 < len(pages):
        later, later_title = pages[index + 1]
        pager.append(f'<a class="next" href="{html_name(later)}"><span>Next</span>{html.escape(later_title)}</a>')
    heading = title if page != 'README.md' else 'Contents'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(heading)} | ADELA user guide</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<a class="skip" href="#content">Skip to the page</a>
<header class="top">
  <a class="brand" href="index.html">ADELA <span>User guide, version {html.escape(version)}</span></a>
  <div class="search" role="search">
    <label for="search" class="hidden">Search the guide</label>
    <input id="search" type="search" placeholder="Search the guide  ( / )" autocomplete="off" aria-controls="results">
    <ol id="results" hidden></ol>
  </div>
</header>
<div class="layout">
  <nav aria-label="Guide pages"><ol class="pages">{''.join(nav)}</ol></nav>
  <main id="content" tabindex="-1">
{body}
<footer class="pager">{''.join(pager)}</footer>
<p class="note">This guide is stored on your computer and works without an internet connection.</p>
  </main>
</div>
<script src="search-index.js"></script>
<script src="search.js"></script>
</body>
</html>
"""


def _write(path, text):
    """Write only when the content changed, so an open page is not reloaded for nothing."""
    data = text.encode('utf-8')
    if not path.is_file() or path.read_bytes() != data:
        path.write_bytes(data)


def build(target):
    """Render the guide into target/guide with its pictures in target/images. Returns the index page."""
    target = Path(target)
    out = target / 'guide'
    out.mkdir(parents=True, exist_ok=True)
    version = automation.VERSION
    texts = {page: source_path(page).read_text(encoding='utf-8') for page in PAGES}
    titles = [(page, NAV_TITLES.get(page, title_of(texts[page]))) for page in PAGES]
    search = []
    for page, nav_title in titles:
        body = render(texts[page])
        search += _sections(page, nav_title, body)
        _write(out / html_name(page), _page(page, nav_title, body, titles, version))
    _write(out / 'style.css', STYLE)
    _write(out / 'search.js', SEARCH)
    _write(out / 'search-index.js', 'window.ADELA_SEARCH = ' + json.dumps(search, ensure_ascii=False) + ';\n')
    pictures = target / 'images'
    pictures.mkdir(exist_ok=True)
    for image in IMAGES.iterdir():
        copy = pictures / image.name
        if image.is_file() and (not copy.is_file() or copy.stat().st_size != image.stat().st_size):
            shutil.copyfile(image, copy)
    return out / 'index.html'


def page_file(target, page, section=None):
    """The file to open for a page and section. A file address cannot carry a #section through Windows, so a
    small local page forwards to the section."""
    out = Path(target) / 'guide'
    if not section:
        return out / html_name(page)
    address = html_name(page) + '#' + section
    jump = out / 'open.html'
    _write(
        jump,
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        f'<meta http-equiv="refresh" content="0; url={html.escape(address)}">'
        f'<title>ADELA user guide</title></head><body><script>location.replace({json.dumps(address)});</script>'
        f'<a href="{html.escape(address)}">Open the guide</a></body></html>',
    )
    return jump


STYLE = """:root {
  --ink: #1d2730; --muted: #4f5d6a; --accent: #1f5f8b; --accent-dark: #174a6d; --ground: #f4f6f8;
  --surface: #ffffff; --line: #d5dce3; --note: #eef5fb; --mark: #fff1a8;
  font-family: "Segoe UI", system-ui, sans-serif; font-size: 16px; line-height: 1.6; color: var(--ink);
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--ground); }
a { color: var(--accent); }
a:hover { color: var(--accent-dark); }
:focus-visible { outline: 3px solid var(--accent); outline-offset: 2px; }
.skip { position: absolute; left: -999px; top: 8px; background: var(--surface); padding: 6px 10px; z-index: 5; }
.skip:focus { left: 8px; }
.hidden { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
.top { position: sticky; top: 0; z-index: 3; display: flex; align-items: center; gap: 24px;
  padding: 10px 28px; background: var(--accent); color: #fff; }
.brand { color: #fff; text-decoration: none; font-weight: 700; font-size: 20px; white-space: nowrap; }
.brand:hover { color: #fff; }
.brand span { font-weight: 400; font-size: 14px; margin-left: 8px; opacity: .9; }
.search { position: relative; flex: 1; max-width: 520px; margin-left: auto; }
.search input { width: 100%; padding: 7px 12px; border-radius: 6px; border: 1px solid #fff; font: inherit; font-size: 15px; }
#results { position: absolute; left: 0; right: 0; top: 42px; margin: 0; padding: 6px; list-style: none;
  background: var(--surface); color: var(--ink); border: 1px solid var(--line); border-radius: 8px;
  box-shadow: 0 8px 24px rgba(0,0,0,.18); max-height: 70vh; overflow: auto; }
#results a { display: block; padding: 8px 10px; border-radius: 6px; text-decoration: none; color: var(--ink); }
#results a:hover, #results a:focus { background: var(--note); }
#results strong { display: block; color: var(--accent); }
#results small { color: var(--muted); }
#results p { margin: 2px 0 0; font-size: 14px; color: var(--muted); }
#results .none { padding: 8px 10px; color: var(--muted); }
mark { background: var(--mark); color: inherit; }
.layout { display: flex; max-width: 1280px; margin: 0 auto; }
nav { flex: 0 0 260px; padding: 24px 12px 24px 28px; position: sticky; top: 56px; align-self: flex-start;
  max-height: calc(100vh - 56px); overflow: auto; }
nav ol { list-style: none; margin: 0; padding: 0; }
nav a { display: block; padding: 4px 10px; border-radius: 6px; text-decoration: none; color: var(--ink); }
nav a:hover { background: #e6edf3; }
nav a[aria-current="page"] { background: var(--accent); color: #fff; font-weight: 600; }
nav .sections { margin: 4px 0 8px 12px; border-left: 2px solid var(--line); }
nav .sections a { font-size: 14px; color: var(--muted); padding: 2px 10px; }
main { flex: 1; min-width: 0; padding: 28px 40px 40px; background: var(--surface); margin: 20px 28px 40px 0;
  border: 1px solid var(--line); border-radius: 10px; }
main:focus { outline: none; }
h1 { font-size: 30px; margin: 0 0 12px; line-height: 1.25; }
h2 { font-size: 22px; margin: 36px 0 10px; padding-top: 8px; border-top: 1px solid var(--line); }
h3 { font-size: 18px; margin: 26px 0 8px; }
h2, h3 { scroll-margin-top: 70px; }
img { max-width: 100%; height: auto; border: 1px solid var(--line); border-radius: 8px; display: block; margin: 12px 0; }
code, kbd { font-family: Consolas, monospace; font-size: 14px; }
code { background: #eef1f4; padding: 1px 5px; border-radius: 4px; }
pre { background: #eef1f4; padding: 12px 14px; border-radius: 8px; overflow: auto; }
pre code { background: none; padding: 0; }
kbd { display: inline-block; padding: 0 6px; border: 1px solid #9aa6b2; border-bottom-width: 2px; border-radius: 4px;
  background: #fafbfc; line-height: 1.5; }
blockquote { margin: 16px 0; padding: 10px 16px; background: var(--note); border-left: 4px solid var(--accent);
  border-radius: 0 8px 8px 0; }
blockquote p { margin: 4px 0; }
.table { overflow-x: auto; margin: 12px 0; }
table { border-collapse: collapse; width: 100%; font-size: 15px; }
th, td { text-align: left; vertical-align: top; padding: 7px 10px; border-bottom: 1px solid var(--line); }
th { background: #eef1f4; }
.pager { display: flex; justify-content: space-between; gap: 16px; margin-top: 40px; padding-top: 16px;
  border-top: 1px solid var(--line); }
.pager a { text-decoration: none; padding: 8px 12px; border: 1px solid var(--line); border-radius: 8px; }
.pager a span { display: block; font-size: 13px; color: var(--muted); }
.pager .next { margin-left: auto; text-align: right; }
.note { color: var(--muted); font-size: 14px; }
@media (max-width: 900px) {
  .layout { display: block; } nav { position: static; max-height: none; padding: 12px 16px; }
  main { margin: 0 8px 24px; padding: 20px; } .brand span { display: none; }
}
@media print {
  .top, nav, .pager, .skip, .note { display: none; } main { border: 0; margin: 0; padding: 0; }
  body { background: #fff; } a { color: inherit; }
}
"""

SEARCH = r"""(function () {
  var box = document.getElementById('search');
  var list = document.getElementById('results');
  var pages = window.ADELA_SEARCH || [];
  function esc(text) {
    return text.replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; });
  }
  function pattern(term, flags) {
    return new RegExp('\\b' + term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), flags);
  }
  function count(text, term) {
    var found = text.match(pattern(term, 'gi'));
    return found ? found.length : 0;
  }
  function marked(text, terms) {
    var out = esc(text);
    terms.forEach(function (t) {
      out = out.replace(new RegExp('\\b(' + esc(t).replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'gi'), '<mark>$1</mark>');
    });
    return out;
  }
  function snippet(text, terms) {
    var match = pattern(terms[0], 'i').exec(text), at = match ? match.index : 0;
    var start = Math.max(0, at - 60);
    if (start > 0) {
      var space = text.indexOf(' ', start);
      if (space >= 0 && space < at) { start = space + 1; }
    }
    var part = text.slice(start, start + 170);
    return (start > 0 ? '... ' : '') + part + (start + 170 < text.length ? ' ...' : '');
  }
  function run() {
    var query = box.value.trim().toLowerCase();
    var terms = query.split(/\s+/).filter(Boolean);
    list.innerHTML = '';
    if (!terms.length) { list.hidden = true; return; }
    var hits = [];
    pages.forEach(function (s) {
      var all = s.section + ' ' + s.page + ' ' + s.text;
      if (terms.every(function (t) { return pattern(t, 'i').test(all); })) {
        var score = s.text.toLowerCase().indexOf(query) >= 0 ? 20 : 0;
        terms.forEach(function (t) {
          score += 6 * count(s.section, t) + 2 * count(s.page, t) + Math.min(5, count(s.text, t));
        });
        hits.push([score, s]);
      }
    });
    hits.sort(function (a, b) { return b[0] - a[0]; });
    if (!hits.length) {
      list.innerHTML = '<li class="none">No matches. Try another word.</li>';
    }
    hits.slice(0, 12).forEach(function (hit) {
      var s = hit[1], item = document.createElement('li');
      item.innerHTML = '<a href="' + esc(s.url) + '"><strong>' + marked(s.section, terms) + '</strong><small>' +
        esc(s.page) + '</small><p>' + marked(snippet(s.text, terms), terms) + '</p></a>';
      list.appendChild(item);
    });
    list.hidden = false;
  }
  box.addEventListener('input', run);
  box.addEventListener('keydown', function (e) {
    var first = list.querySelector('a');
    if (e.key === 'Enter' && first) { location.href = first.href; }
    if (e.key === 'ArrowDown' && first) { e.preventDefault(); first.focus(); }
    if (e.key === 'Escape') { box.value = ''; run(); }
  });
  list.addEventListener('keydown', function (e) {
    var links = Array.prototype.slice.call(list.querySelectorAll('a'));
    var i = links.indexOf(document.activeElement);
    if (e.key === 'ArrowDown' && i + 1 < links.length) { e.preventDefault(); links[i + 1].focus(); }
    if (e.key === 'ArrowUp') { e.preventDefault(); (i > 0 ? links[i - 1] : box).focus(); }
    if (e.key === 'Escape') { box.focus(); box.value = ''; run(); }
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === '/' && document.activeElement !== box) { e.preventDefault(); box.focus(); }
  });
  document.addEventListener('click', function (e) {
    if (!list.contains(e.target) && e.target !== box) { list.hidden = true; }
  });
  box.addEventListener('focus', function () { if (box.value) { run(); } });
})();
"""
