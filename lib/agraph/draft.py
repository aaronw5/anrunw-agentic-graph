"""The page of a draft, one for each paper: pages/draft-<key of the paper>/index.html, LaTeX source on the left, the PDF on the right. What it shows and how it is edited: docs/DRAFTS.md.
When the sources have been left alone for draft.quiet_minutes they are compiled in a copy; the page shows that PDF, so that every place in it is known in the source. A missing or older PDF in the folder of the paper is replaced by it.
Without a LaTeX program the page shows the PDF of the folder, and the two sides are joined by the headings only. State: queue/draft/<key>/<number>/."""
import hashlib, json, os, re, shutil, subprocess, time
from . import clean, edits, latex, overleaf, util, web
from .config import REPO
EMPTY = dict(sum='', time=0, title='', pics=[], size=[612, 792], table=False, open=0, why='')


def dump(x): return json.dumps(x, ensure_ascii=False, sort_keys=True)
def md5(t): return hashlib.md5(t.encode() if isinstance(t, str) else t).hexdigest()[:12]


def signature(s):
    F = s.needed() if s.source() else [os.path.basename(s.pdf)]; out = []
    for f in F:
        try: q = os.stat(os.path.join(s.root, f)); out.append([f, q.st_mtime_ns, q.st_size])
        except OSError: out.append([f, 0, 0])
    return out


def picture(s, pdf, to):
    """Draws the pages of a PDF: ([names], pages, width, height), or the reason why not"""
    z = latex.size(pdf)
    if not z: return 'the PDF cannot be read' if shutil.which('pdfinfo') else 'the programs pdfinfo, pdftotext and pdftoppm are missing (poppler)'
    no = clean.paper(s.p, (latex.pdftext(pdf) or '') + '\n' + util.sh(['pdfinfo', pdf])[1])
    if no: return f"the PDF contains {', '.join(no)[:200]}; what may stand there is named in private.allowed"
    shutil.rmtree(to, ignore_errors=True); os.makedirs(to)
    rc, _, o = util.sh(['pdftoppm', '-r', str(s.p['draft.dpi']), '-png', pdf, os.path.join(to, 'p')], 600)
    F = sorted(os.listdir(to), key=lambda f: int(re.search(r'(\d+)\.png$', f)[1]))
    return (F, *z) if rc == 0 and len(F) == z[0] else 'the pages could not be drawn: ' + o.strip()[-150:]


def renew(s, i, again=False):
    """The state of a draft for the page; compiles and draws when its files have changed"""
    d = os.path.join(s.dir, str(i)); f = os.path.join(d, 'state.json'); old = util.load(f, None); sig = json.loads(json.dumps(signature(s))); now = os.path.join(s.dir, 'now')
    if old and old['sig'] == sig and not again: return old
    asked = i == 0 and os.path.exists(now); newest = max(x[1] for x in sig) / 1e9
    if old and not (asked or again) and time.time() - newest < s.p['draft.quiet_minutes'] * 60: return old
    if asked: os.replace(now, now + '.last')
    try: return build(s, i, d, f, old, sig, newest)
    except latex.Stop: return old


def build(s, i, d, f, old, sig, newest):
    new = os.path.join(d, 'new'); why = ''; pdf = s.pdf; joined = False
    if s.source():
        why = latex.cannot(s.p)
        if not why:
            s.copy(new); made, why = latex.make(s.p, new, s.main)
            if json.loads(json.dumps(signature(s))) != sig: return old          # changed meanwhile: at the next turn
            if made: pdf = os.path.join(new, s.main[:-4] + '.pdf'); joined = True
            else: why = 'the source does not compile: ' + why
        else: s.copy(new)
    r = dict(old or EMPTY, sig=sig, why=why, failed=bool(why) and why.startswith('the source'))
    if os.path.isfile(pdf) and (joined or not old or not old['pics'] or not s.source() or not r['failed']):
        q = picture(s, pdf, os.path.join(d, 'pages.new'))
        if isinstance(q, str): r.update(why=q, failed=True)
        else:
            names, n, w, h = q; T = latex.table(s.p, new, s.files(), s.main, w, h) if joined else None
            shutil.rmtree(os.path.join(d, 'pages'), ignore_errors=True); os.replace(os.path.join(d, 'pages.new'), os.path.join(d, 'pages')); shutil.copyfile(pdf, os.path.join(d, 'paper.pdf'))
            if s.source(): shutil.rmtree(os.path.join(d, 'src'), ignore_errors=True); os.replace(new, os.path.join(d, 'src'))
            t = re.search(r'Title:\s+(\S.*)', util.sh(['pdfinfo', os.path.join(d, 'paper.pdf')])[1]); util.save(os.path.join(d, 'table.json'), dict(files=s.files(), pages=T) if T else None)
            r.update(sum=md5(latex.raw(os.path.join(d, 'paper.pdf'))), time=newest if joined else os.path.getmtime(s.pdf), title=t[1].strip() if t else '', pics=names, size=[w, h], table=bool(T), open=len(re.findall(r'\?\?|\[\?\]', latex.pdftext(os.path.join(d, 'paper.pdf')) or '')))
            if joined and i == 0 and s.p['latex.write_pdf'] and (not os.path.exists(s.pdf) or os.path.getmtime(s.pdf) < newest): latex.put(s.pdf, latex.raw(os.path.join(d, 'paper.pdf')))
    util.save(f, r); return r


def source(s, i, r):
    """What the page needs to know of a draft, and its documents: one for each file, one for the table"""
    d = os.path.join(s.dir, str(i)); L = s.files(); T = util.load(os.path.join(d, 'table.json'), None) if r['table'] else None; docs, F, newer = {}, [], []; src = os.path.join(d, 'src')
    for f in L:
        t = util.read(os.path.join(s.root, f)); x, no = latex.shown(s.p, f, t); o = util.read(os.path.join(src, f)); k = f"d{i}-{re.sub('[^A-Za-z0-9]+', '-', f)}"
        if t != o and r['pics']: newer.append(f)
        F.append(dict(path=f, id=k, lines=x.count('\n') + 1, **({'no': 1} if no else {})))
        if not no: docs['file/' + k] = dict(path=f, text=x, moved=latex.moved(o, t) if o and t != o else [])
    H = []; text = None
    for t, level, f, l in latex.headings(s.root, s.main) if L else []:
        n = 0
        if T and f in T['files']:          # the page on which the text of this heading stands
            a = T['files'].index(f); m = latex.moved(util.read(os.path.join(src, f)), util.read(os.path.join(s.root, f))); l0 = next((x0 + l - x1 for x0, x1 in reversed(m) if x1 and x1 <= l), l)
            c = [(x[j + 4], int(q)) for q, x in T['pages'].items() for j in range(0, len(x), 5) if x[j + 3] == a and x[j + 4] >= l0]; n = min(c)[1] if c else 0
            if t == 'References': n = next((int(q) for q, x in sorted(T['pages'].items(), key=lambda y: int(y[0])) if any(T['files'][j].endswith('.bib') for j in x[3::5])), n)
        elif r['pics']:
            if text is None: text = [re.sub(r'\W', '', q).lower() for q in (latex.pdftext(os.path.join(d, 'paper.pdf')) or '').split('\f')]
            w = re.sub(r'\W', '', re.sub(r'^[\w.]+\. ', '', t)).lower(); n = next((q for q, y in enumerate(text, 1) if w and w in y), 0)
        H.append([t, level, L.index(f), l, n])
    if T: docs[f'sync/d{i}'] = dict(sum=r['sum'], files=T['files'], pages=T['pages'])
    changed = max([os.path.getmtime(os.path.join(s.root, f)) for f in newer], default=0)
    return dict(id=f'd{i}', name='Draft' if i == 0 else 'Earlier: ' + s.p.rel(s.pdf), time=round(r['time']), sum=r['sum'], title=clean.clean(s.p, r['title']) or s.x['title'], pics=[f'd{i}-{n}' for n in r['pics']], size=r['size'], files=F, heads=H, newer=newer, changed=round(changed), why=clean.clean(s.p, r['why']), open=r['open'], pdf=f'd{i}-paper.pdf' if r['pics'] else ''), docs


def page(s, again=False):
    p = s.p; D, docs, pics = [], {}, {}
    for i, q in enumerate([s] + [latex.Paper(p, s.x, x) for x in s.x.get('earlier', [])]):
        r = renew(q, i, again) if q.source() or os.path.isfile(q.pdf) else None
        if not r: continue
        a, b = source(q, i, r); D.append(a); docs.update(b); d = os.path.join(s.dir, str(i)); pics.update({f'd{i}-{n}': os.path.join(d, 'pages', n) for n in r['pics']})
        if r['pics']: pics[f'd{i}-paper.pdf'] = os.path.join(d, 'paper.pdf')
    if not D: return ''
    name = web.draft(s.x); links = [[f"Experiments, {s.x['title']}", web.link(p, web.experiments(s.x))]] + [[f"Draft, {q.x['title']}", web.link(p, web.draft(q.x))] for q in latex.papers(p) if q.key != s.key] + [['Agents', web.link(p, 'agents')]]
    info = dict(key=s.key, project=p['project.name'], title=s.x['title'], drafts=D, links=links, notes=p['latex.notes'], sums={k: md5(dump(x)) for k, x in docs.items()}, edit=dict(draft='d0', cannot=clean.clean(p, latex.cannot(p)), scripts=p['draft.scripts'], minutes=p['draft.web_edits_minutes'], overleaf=overleaf.joined(s)), edits=edits.states(s))
    html = util.read(os.path.join(REPO, 'pages', 'draft.html')).replace('__TITLE__', clean.clean(p, f"Draft, {s.x['title']}").replace('&', '&amp;').replace('<', '&lt;'))
    # shown on the web at once: another PDF, or what became of a change of the reader
    return web.publish(p, name, html.replace('__DATA__', dump(dict(info=info, docs=docs)).replace('<', '\\u003c')), md5(dump([[x['sum'] for x in D], info['edits']])), frame=html, texts={'data/info.json': dump(info), **{f'data/{k}.json': dump(x) for k, x in docs.items()}}, pictures=pics, test=clean.paper)


def draw(p, key=None, again=False):
    with util.lock(p.q('draft.lock')): return {s.key: page(s, again) for s in latex.papers(p) if not key or s.key == key}


def alerts(p):
    out = {}
    for s in latex.papers(p):
        r = util.load(os.path.join(s.dir, '0', 'state.json'), {})
        if r.get('failed'): out['DRAFT ' + s.x['key']] = f"DRAFT {s.p.rel(s.pdf)} is not shown in its newest form: {r['why']}"
        for f in s.files():
            no = latex.shown(p, f, util.read(os.path.join(s.root, f)))[1]
            if no: out[f"PRIVATE {s.x['key']} {f}"] = f"PRIVATE {s.p.rel(os.path.join(s.root, f))} is not shown on the page of the draft, it contains {', '.join(no)[:150]}; what may stand there is named in private.allowed"
    return out
