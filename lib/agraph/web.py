"""The web pages: written on this machine by scripts, uploaded by the page agent. This module knows which files of the web copy are old (queue/page_<name>.json)."""
import hashlib, os, re, shutil, time
from . import clean, util


def experiments(paper): return 'experiments-' + re.sub(r'[^a-z0-9]+', '-', paper['key'].lower()).strip('-')
def draft(paper): return 'draft-' + experiments(paper).removeprefix('experiments-')
def pages(p):
    from . import latex
    return ['agents'] + ([experiments(x) for x in p.papers] or ['experiments']) + [draft(s.x) for s in latex.papers(p)]
def state(p, name): return p.q(f'page_{name}.json') if not getattr(p, 'trial', False) else p.folder('pages', '.state', f'page_{name}.json')          # a trial (agraph draw --to) does not touch what is known of the real pages
def md5(b): return hashlib.md5(b.encode() if isinstance(b, str) else b).hexdigest()


def publish(p, name, html, sig, frame=None, texts=None, pictures=None, test=clean.bad):
    """Writes a page and the files beside it if nothing personal is left in them; a file that has not changed is not written again. frame: the page without its data, when these are also in texts;
    then a change of the data alone does not send the page again. The web copy is behind at once when sig has changed, for other changes after checks.page_hours."""
    f = state(p, name); s = util.load(f, {}); left = test(p, '\n'.join([html, *(texts or {}).values()]))
    if left:
        why = f"REFUSED page {name} was not written, it contains: {', '.join(left)[:200]}"
        if s.get('refused') != why: s['refused'] = why; util.save(f, s)
        return why
    s.pop('refused', None); to = lambda k: p.folder('pages', name, k); now = {'index.html': md5(frame or html)}
    for k, t in {'index.html': html, **(texts or {})}.items():
        if util.read(to(k)) != t: util.write(to(k), t)
        now.setdefault(k, md5(t))
    for k, src in (pictures or {}).items():
        if not os.path.exists(to(k)) or os.path.getmtime(src) > os.path.getmtime(to(k)) or os.path.getsize(src) != os.path.getsize(to(k)): os.makedirs(os.path.dirname(to(k)), exist_ok=True); shutil.copyfile(src, to(k))
        with open(to(k), 'rb') as h: now[k] = md5(h.read())
    new = [k for k, c in now.items() if s.get('web', {}).get(k) != c]; s.update(drawn=sig, now=now, files=[p.rel(to(k)) for k in new])
    if new and (sig != s.get('uploaded') or time.time() - s.get('uploaded_time', 0) > p['checks.page_hours'] * 3600): s.setdefault('behind', time.time())
    else: s.pop('behind', None)
    util.save(f, s)


def uploaded(p, a):
    if len(a) != 2 or a[0] not in pages(p): return 1, f"usage: agraph uploaded <page> <version>; pages: {', '.join(pages(p))}"
    f = state(p, a[0]); s = util.load(f, {}); told = s.pop('told', None) or dict(drawn=s.get('drawn'), now=s.get('now', {})); s.update(uploaded=told['drawn'], web=told['now'], uploaded_time=time.time(), version=a[1]); s.pop('behind', None); util.save(f, s); return 0, 'noted'


def behind(p):
    """[(name, since, files, version on the web)]"""
    S = [(n, util.load(state(p, n), {})) for n in pages(p)]; return [(n, s['behind'], s.get('files', []), s.get('version')) for n, s in S if s.get('behind')]


def tell(p, name):          # what the page agent has been told to upload: a drawing after that is not taken for uploaded
    f = state(p, name); s = util.load(f, {}); s['told'] = dict(drawn=s.get('drawn'), now=s.get('now', {})); util.save(f, s)


def address(p, name):
    m = re.search(rf'^\| *{re.escape(name)} *\|.*?(https://[^\s|]+)', util.read(p.file('pages')), re.M); return m[1] if m else ''


def link(p, name): return address(p, name) or f'../{name}/index.html'
