"""What would otherwise depend on somebody remembering it. Output: queue/steps.txt.
READY  a next step of restart/pipeline.json can start: all files it needs exist and its "done" file does not. Said until that file exists.
       {"step": "FIT-2", "needs": ["experiments/results/fit1/SUMMARY.md"], "done": "restart/done/FIT-2", "say": "who does what"}
       Steps are added when an experiment or a round is planned, not when it is finished. Names may contain * .
RECORD a scored result is not entered in STATE.md, or has changed since. One mark (checksum) per file: entering one result says nothing about another.
       After it is written into STATE.md, failures included:  agraph entered <file> ..."""
import fnmatch, glob, hashlib, json, os, time
from . import util


def md5(f):
    with open(f, 'rb') as h: return hashlib.md5(h.read()).hexdigest()


def results(p):
    R = p.folder('results'); out = []
    for d, _, fs in os.walk(R):
        out += [p.rel(os.path.join(d, f)) for f in fs if not f.endswith('.study.md') and any(fnmatch.fnmatch(f, x) for x in p['files.results'])]
    return sorted(out)


def named(p, f, text):
    """STATE.md must name the file: folder/file, or the file alone if its name is not one that every study has."""
    d, b = f.split('/')[-2:]; return f'{d}/{b}' in text or (b not in [x for x in p['files.results'] if '*' not in x] and b in text)


def enter(p, files):
    text = util.read(p.file('state')); known = results(p); marks = util.load(p.file('entered'), {}); wrong = 0; say = []
    for a in files:
        f = next((f for f in known if a in (f, p.at(f)) or f.endswith('/' + a.removeprefix('./')) or os.path.realpath(a) == p.at(f)), None)
        if not f: say.append(f'no such result file: {a}'); wrong = 1
        elif not named(p, f, text): say.append(f"not marked: {p['files.state']} does not name {'/'.join(f.split('/')[-2:])}; write the result there first"); wrong = 1
        else: marks[f] = dict(md5=md5(p.at(f)), time=util.utc()); say.append('marked ' + f)
    util.save(p.file('entered'), marks); return wrong, '\n'.join(say)


def look(p, now=None):
    out = []; marks = util.load(p.file('entered'), {}); f = p.file('pipeline')
    try: S = json.loads(util.read(f, '[]') or '[]')
    except ValueError as e: S = []; out.append(f"READY PIPELINE {p['files.pipeline']} cannot be read: {e}")
    for s in S:
        lack = [k for k in ('step', 'needs', 'done', 'say') if not s.get(k)]
        if lack: out.append(f"READY PIPELINE step {s.get('step', '?')} has no {', '.join(lack)}"); continue
        here = lambda x: glob.glob(p.at(x))
        if not here(s['done']) and all(here(n) for n in s['needs']): out.append(f"READY {s['step']} {s['say']} (done when {s['done']} exists)")
    for r in results(p):
        m = marks.get(r)
        if (m or {}).get('md5') != md5(p.at(r)): out.append(f"RECORD {r} {'has changed since it was entered' if m else 'is not entered'} in {p['files.state']}; then: agraph entered {r}")
    return out, [f'{util.utc(now or time.time())} {len(out)} points'] + out
