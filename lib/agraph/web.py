"""The web pages: written on this machine by scripts, uploaded by the page agent. This module knows whether the web copy is behind (queue/page_<name>.json)."""
import glob, os, re, time
from . import clean, util
PAGES = ('agents', 'experiments')


def state(p, name): return p.q(f'page_{name}.json')


def publish(p, name, html, sig, extra=()):
    """Writes a page if nothing personal is left in it; notes that the web copy is behind: at once when sig has changed, otherwise every checks.page_hours."""
    f = state(p, name); s = util.load(f, {}); left = clean.bad(p, html)
    if left:
        why = f"REFUSED page {name} was not written, it contains: {', '.join(left)[:200]}"
        if s.get('refused') != why: s['refused'] = why; util.save(f, s)
        return why
    s.pop('refused', None); to = p.folder('pages', name, 'index.html'); util.write(to, html); s['drawn'] = sig; s['files'] = [p.rel(to)] + list(extra)
    if sig != s.get('uploaded') or time.time() - s.get('uploaded_time', 0) > p['checks.page_hours'] * 3600: s.setdefault('behind', time.time())
    else: s.pop('behind', None)
    util.save(f, s)


def uploaded(p, a):
    if len(a) != 2 or a[0] not in PAGES: return 1, 'usage: agraph uploaded agents|experiments <version>'
    f = state(p, a[0]); s = util.load(f, {}); s.update(uploaded=s.get('drawn'), uploaded_time=time.time(), version=a[1]); s.pop('behind', None); util.save(f, s); return 0, 'noted'


def behind(p):
    """[(name, since, files, version on the web)]"""
    S = [(n, util.load(state(p, n), {})) for n in PAGES]; return [(n, s['behind'], s.get('files', []), s.get('version')) for n, s in S if s.get('behind')]


def address(p, name):
    m = re.search(rf'^\| *{re.escape(name)} *\|.*?(https://[^\s|]+)', util.read(p.file('pages')), re.M); return m[1] if m else ''
