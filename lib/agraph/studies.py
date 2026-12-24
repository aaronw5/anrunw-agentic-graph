"""The pages of experiments, one for each paper: pages/experiments-<key of the paper>/index.html. How descriptions are written: docs/EXPERIMENTS.md.
An experiment is a result file (files.results in folders.results) or a plan (*.md in folders.plans) that no result belongs to yet. Its words stand beside it in <same name>.study.md.
The page holds all data, so that it opens from the disk; beside it lie the same data as one small file for each experiment (data/), so that an upload sends only what has changed.
Files that match files.closed are not opened. Nothing is measured or judged here: the page shows what the agents wrote."""
import fnmatch, glob, hashlib, json, os, re, struct
from . import clean, util, web
from .config import REPO, SeveralRows
ONE = ('title', 'paper', 'order', 'question', 'why', 'experiment', 'result', 'conclusion', 'table', 'plans', 'jobs', 'agent'); MANY = ('held', 'failed', 'note', 'limits', 'predicts', 'figure', 'row')
PICTURES = ('.png', '.jpg', '.jpeg', '.svg')


def describe(f):
    d = {k: [] for k in MANY}
    for k, v in re.findall(r'^(\w+): *(.*\S)', util.read(f), re.M):
        if k in MANY: d[k].append(v)
        elif k in ONE or re.match(r'(why|conclusion)_', k): d[k.lower()] = v
    return d


def beside(f): return f[:-3] + '.study.md'
def short(s): return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')
def names(k, s): return bool(re.search(rf'(?<![\w-]){re.escape(k)}(?![\w-])', s, re.I))
def cells(s): return [c.strip() for c in s.strip().strip('|').split('|')]
def closed(p, f): r = p.rel(f); return any(fnmatch.fnmatch(r, x) or fnmatch.fnmatch(r, x.rstrip('/') + '/*') for x in p['files.closed'])


def numbers(s): return {'%g' % abs(float(x.replace(',', ''))) for x in re.findall(r'(?<![\w.])-?(\d[\d,]*(?:\.\d+)?|\.\d+)(?!\w)', s) if x.strip(',')}


def unproved(f, d):
    """Numbers of a description that do not stand in its result file; small whole numbers are often written as words there and are not counted"""
    have = numbers(util.read(f)); said = numbers('\n'.join([d.get('result', '')] + d['row'] + d['held'] + d['failed'] + d['note']))
    return sorted(x for x in said - have if not (float(x) == int(float(x)) and float(x) < 100))


def studies(p):
    """[dict(file, result, plans, d, described)]: d are the words"""
    R = sorted({f for x in p['files.results'] for f in glob.glob(glob.escape(p.folder('results')) + '/**/' + x, recursive=True) if not f.endswith('.study.md') and not closed(p, f)})
    P = {os.path.basename(f)[:-3]: f for f in sorted(glob.glob(glob.escape(p.folder('plans')) + '/*.md')) if not f.endswith('.study.md') and not closed(p, f)}; S = []; used = set()
    for f in R:
        own = os.path.exists(beside(f)); d = describe(beside(f)); mine = [b for b in P if names(b, d.get('plans', ''))] or [b for b in P if names(b, util.read(f))]; used |= set(mine)
        for b in mine:          # what was predicted stays with the result; without words of its own the result has those of its plan
            q = describe(beside(P[b])); d['predicts'] = d['predicts'] + q['predicts']
            if not own: d = {**{k: v for k, v in q.items() if k not in ('result', 'conclusion', 'held', 'failed')}, **{k: v for k, v in d.items() if v}, 'held': [], 'failed': []}
        S.append(dict(file=f, result=f, plans=[P[b] for b in mine], d=d, described=own))
    S += [dict(file=f, result=None, plans=[f], d=describe(beside(f)), described=os.path.exists(beside(f))) for b, f in P.items() if b not in used]
    for s in S:
        s['name'] = short(re.sub(r'(?<=/)SUMMARY$', '', os.path.splitext(os.path.relpath(s['file'], p.folder('results')))[0])) if s['result'] else short(os.path.basename(s['file'])[:-3])
        m = re.search(r'^# +(.+)$', util.read(s['file']), re.M); s['d'].setdefault('title', m[1].strip() if m else os.path.basename(s['file'])); w = s['d'].get('paper', '')
        s['on'] = [x['key'] for i, x in enumerate(p.papers) if names(x['key'], w) or names(str(i + 1), w)]
    return S


def picture(p, s, g):
    """(file, None) or (None, why it is not shown)"""
    f = os.path.realpath(os.path.join(os.path.dirname(s['file']), g))
    if not f.startswith(p.root + os.sep) or closed(p, f): return None, 'is closed or outside the project'
    if not f.lower().endswith(PICTURES): return None, 'is no PNG, JPG or SVG'
    if not os.path.isfile(f): return None, 'is not there'
    if f.lower().endswith('.svg') and clean.bad(p, util.read(f)): return None, 'contains personal data'
    return f, None


def undescribed(p):
    """What is missing in the descriptions, one alert a line"""
    out = []
    for s in studies(p):
        w = p.rel(beside(s['file']))
        if s['result'] and not s['described']: out.append(f'STUDY {w} is missing: the page of experiments says "not described yet" (docs/EXPERIMENTS.md)')
        if s['described'] and p.papers and not s['on']: out.append(f'PAPER {w} names no paper of agraph.toml; it stands on every page')
        if s['result'] and s['described'] and (x := unproved(s['result'], s['d'])): out.append(f"NUMBER {w}: not in the result file: {' '.join(x)[:120]}")
        for g in s['d']['figure']:
            f, why = picture(p, s, g.partition('|')[0].strip())
            if why: out.append(f"FIGURE {w}: {os.path.basename(g.partition('|')[0].strip())} {why}")
    return out


def terms(p):          # "term; other form | explanation", one a line
    o = {}
    for l in util.read(p.file('terms')).splitlines():
        k, _, v = l.strip().strip('|').lstrip('-* ').partition('|'); v = v.strip(' |')
        if v.strip('-: ') and not k.startswith('#'): o.update({w.strip(' *`').lower(): v for w in k.split(';') if w.strip(' *`')})
    return o


def size(f):
    with open(f, 'rb') as h: b = h.read(24)
    return struct.unpack('>II', b[16:24]) if b[:4] == b'\x89PNG' and len(b) == 24 else None


def entry(p, s, key, Q, running):
    """What the page shows of one experiment, and its pictures {name on the page: file}"""
    d = s['d']; words = s['described'] and s['result']; J = sorted(n for n in set(Q) | running if any(fnmatch.fnmatchcase(n, x) for x in d.get('jobs', '').split()))
    state = {n: 'running' if n in running else {'waiting': 'in the queue', 'submitted': 'running', 'ok': 'finished'}.get(Q[n], 'failed') for n in J}; now = set(state.values()); pics = {}; figs = []
    for g in d['figure'] if s['result'] else []:
        g, _, cap = (x.strip() for x in g.partition('|')); f, why = picture(p, s, g)
        if why: continue
        a, b = os.path.splitext(os.path.basename(f)); n = f"figures/{s['name']}-{short(a)}{b.lower()}"; pics[n] = f; figs.append(dict(file=n, caption=cap, size=size(f)))
    try: row = p.named(d['agent']) if d.get('agent') else None
    except SeveralRows: row = next((r for r in p.table() if r['short'].lower() == d['agent'].lower() and r['paper'] == key), None)          # the one of this paper
    other = [x['title'] for x in p.papers if x['key'] in s['on'] and x['key'] != key]
    st = ('scored' if words else 'result') if s['result'] else 'running' if 'running' in now else 'queued' if 'in the queue' in now else 'unscored' if 'finished' in now else 'failed' if 'failed' in now else 'planned'
    nr = re.search(r'\d+(\.\d+)?', d.get('order', '')); part = lambda k: d.get(f'{k}_{key.lower()}') or d.get(k, '')
    return dict(title=d['title'], order=float(nr[0]) if nr else 999, question=d.get('question', ''), why=part('why'), experiment=d.get('experiment', ''), result=d.get('result', '') if words else '', conclusion=part('conclusion') if words else '', state=st,
        time=round(os.path.getmtime(s['result'])) if s['result'] else None, figs=figs, table=[cells(d['table'])] + [cells(r) for r in d['row']] if words and d.get('table') and d['row'] else None, jobs=[[n, state[n]] for n in J], agent=[row['name'], row['id']] if row else [d['agent'], ''] if d.get('agent') else None,
        other=other, files=[p.rel(x) for x in dict.fromkeys([s['file']] + s['plans'])], **{k: d[k] if words else [] for k in ('held', 'failed', 'note', 'limits')}, predicts=d['predicts']), pics


def draw(p):
    from .jobqueue import items
    S = studies(p); Q = {**{x['name']: 'waiting' for x in items(p)[0]}, **util.load(p.q('state.json'), {})}; running = {j['name'] for j in util.load(p.q('jobs.json'), []) if j.get('mark', '').split()[:1] not in (['WAITS'], ['PAUSED']) and Q.get(j['name']) not in ('ok', 'failed', 'refused', 'settled')}
    papers = {web.experiments(x): x for x in p.papers} or {'experiments': dict(key='', title=p['project.name'], subject='')}; text = lambda x: json.dumps(x, ensure_ascii=False, sort_keys=True); tell = {}
    for page, x in papers.items():
        docs, pics = {}, {}
        for s in S:
            if x['key'] in s['on'] or not s['on']: docs[s['name']], q = entry(p, s, x['key'], Q, running); pics.update(q)
        docs = clean.clean(p, docs); about = p.folder('notes', f"background_{short(x['key'])}") if x['key'] else p.folder('notes', 'background'); order = sorted(docs, key=lambda n: (not docs[n]['time'], docs[n]['order'], docs[n]['title']))
        info = clean.clean(p, dict(names=[[n, hashlib.md5(text(docs[n]).encode()).hexdigest()[:12]] for n in order], background=util.read(about + '.md').strip(), terms=terms(p),
            links=[[f"Experiments, {y['title']}" if len(papers) > 1 else 'Experiments', '' if q == page else web.link(p, q)] for q, y in papers.items()] + [['Agents', web.link(p, 'agents')]]))
        html = util.read(os.path.join(REPO, 'pages', 'experiments.html'))
        for a, b in (('__TITLE__', clean.clean(p, f"Experiments, {x['title']}")), ('__ABOUT__', clean.clean(p, x['subject'][:1].upper() + x['subject'][1:]))): html = html.replace(a, b.replace('&', '&amp;').replace('<', '&lt;'))
        html = html.replace('__DRAWING__', util.read(about + '.svg'))
        # shown on the web at once: a new or removed experiment, another state, another result
        why = web.publish(p, page, html.replace('__DATA__', text(dict(info=info, studies=docs)).replace('<', '\\u003c')), hashlib.md5(text([[n, docs[n]['state'], docs[n]['result']] for n in order]).encode()).hexdigest(), frame=html, texts={'data/info.json': text(info), **{f'data/study/{n}.json': text(d) for n, d in docs.items()}}, pictures=pics)
        if why: tell[page] = why
    return tell
