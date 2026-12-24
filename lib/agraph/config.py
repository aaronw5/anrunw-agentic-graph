"""The project: agraph.toml of its folder on top of defaults.toml. Every path comes from here."""
import os, re, sys
try: import tomllib
except ImportError: sys.exit('agraph needs Python 3.11 or newer')
from . import util
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.dirname(os.path.dirname(HERE)); NAME = 'agraph.toml'
from .adapters import ID
PART = r'\b(text|figures?|plots?|appendix|tables?|style|prose|sections?)\b'          # in the name of a row: somebody who writes only a part
JOB = r'[a-z0-9][a-z0-9-]*'          # name of a job


def merge(a, b, where='', unknown=None):
    out = dict(a)
    for k, v in b.items():
        if unknown is not None and k not in a and not (where == '' and k == 'paper' or where == 'programs.' and isinstance(v, dict)): unknown.append(where + k)
        out[k] = merge(a[k], v, f'{where}{k}.', unknown) if isinstance(v, dict) and isinstance(a.get(k), dict) else v
    return out


def find(start=None):
    d = os.path.abspath(start or os.environ.get('AGRAPH_PROJECT') or os.getcwd())
    while True:
        if os.path.exists(os.path.join(d, NAME)): return d
        if os.path.dirname(d) == d: return None
        d = os.path.dirname(d)


class SeveralRows(ValueError): pass          # a short name that fits several rows of the table


class Project:
    def __init__(self, root):
        self.root = os.path.realpath(root); self.unknown = []
        with open(os.path.join(HERE, 'defaults.toml'), 'rb') as f: base = tomllib.load(f)
        with open(os.path.join(self.root, NAME), 'rb') as f: own = tomllib.load(f)
        self.c = merge(base, own, unknown=self.unknown); self.papers = self.c.get('paper', [])
        for i, x in enumerate(self.papers): x.setdefault('key', f'P{i + 1}'); x.setdefault('title', f'Paper {i + 1}'); x.setdefault('subject', '')

    def __getitem__(self, k):          # p['checks.every_minutes']
        v = self.c
        for x in k.split('.'): v = v[x]
        return v

    def at(self, *parts): return os.path.join(self.root, *parts)
    def rel(self, f): return os.path.relpath(f, self.root)
    def folder(self, k, *more): return self.at(self['folders.' + k], *more)
    def file(self, k): return self.at(self['files.' + k])
    def q(self, *more): return self.folder('queue', *more)
    def paused(self): return util.read(self.q('PAUSED')).strip()

    def session_folder(self): return os.path.realpath(self.at(os.path.expanduser(self['programs.folder'])))          # where the programs of the agents are started

    def main_ids(self, program=None):
        """Sessions that are or were the main session, newest last. A line is "<program> <id>"; an id alone belongs to the first program."""
        L = [l.split() for l in util.read(self.file('main_id')).splitlines() if l.strip()]; L = [(a[0], a[1]) if len(a) > 1 else (self['programs.use'][0], a[0]) for a in L]
        return [i for q, i in L if program in (None, q)]

    def table(self):
        """Rows of the table of agents (agents/AGENT_TABLE.md): name, id, words for the user, details, notes file, what follows, paper. row: the name as it stands there.
        The writer of a paper has the name "Writer of <title> (<key>)" everywhere, whether the row says "Writer (P1)" or, in older projects, "Lead (P1)"."""
        out = []
        for l in util.read(self.file('table')).splitlines():
            m = re.match(rf'^\| *([^|]+?) *\| *({ID}) *\|(.*)\|\s*$', l)
            if not m: continue
            c = [x.strip() for x in m[3].split('|')] + [''] * 4; g = re.search(r' \(([^()]+)\)$', m[1]); keys = {x['key'].lower(): x['key'] for x in self.papers}
            f = re.search(r'\S+\.md', c[2]) or re.search(re.escape(self['folders.agents']) + r'/\S+?\.md', l)
            out.append(dict(name=m[1], short=re.sub(r' \([^()]+\)$', '', m[1]) if g and (g[1].lower() in keys or g[1] == 'all') else m[1], id=m[2], plain=c[0], does=c[1], file=f[0] if f else '', then=c[3], paper=keys.get(g[1].lower(), '') if g else '', row=m[1]))
        led = {r['paper'] for r in out if re.match(r'leads?\b', r['short'], re.I)}; title = {x['key']: x['title'] for x in self.papers}
        for r in out:          # beside a "Lead" a row "Writer" is a helper of it
            r['writer'] = bool(re.match(r'leads?\b' if r['paper'] in led else r'writers?\b', r['short'], re.I)) and not re.search(PART, re.sub(re.escape(title.get(r['paper'], '')) or r'(?!)', '', r['short'], flags=re.I), re.I)
            if r['writer'] and r['paper']: r['short'] = f"Writer of {title[r['paper']]}"; r['name'] = f"{r['short']} ({r['paper']})"
        return out

    def ops(self): return next((r for r in self.table() if self.kind(r) == 'operations'), None)
    def restarter(self): return next((r for r in self.table() if self.kind(r) == 'restarter'), None)

    def kind(self, r):
        """'operations', 'restarter', 'director', 'writer', 'page' or '' for a row of the table, from its name; a row "Lead" is a writer"""
        if r['writer']: return 'writer'
        n = r['row'].lower(); return next((k for k in ('operations', 'restarter', 'director', 'page') if re.match(rf'{k}s?\b', n)), '')

    def boss(self, r):
        """Who starts the first agent of a row and gets its report: the name of the director of its paper, or 'main'. Every later one is a restart (handover.py)."""
        return next((d['name'] for d in self.table() if r['paper'] and d['paper'] == r['paper'] and self.kind(d) == 'director' and self.kind(r) != 'director'), 'main')

    def named(self, name):
        """A row by its name (with or without the key of the paper), id or notes file; a name without the key must fit one row only"""
        T = self.table(); n = name.lower(); both = lambda r: [f"{w} ({r['paper']})".lower() for w in ('writer', 'lead')] if r['writer'] else []
        full = next((r for r in T if n in (r['row'].lower(), r['id'].lower(), r['file'].lower())), None) or next((r for r in T if n in (r['name'].lower(), *both(r))), None)
        if full: return full
        L = [r for r in T if n in (r['short'].lower(), *(re.sub(r' \([^()]*\)$', '', x.lower()) for x in (r['name'], r['row'])), *(('writer', 'lead') if r['writer'] else ()))]
        if len(L) > 1: raise SeveralRows(f'"{name}" fits several agents; nothing was done. Give the whole name: ' + ', '.join(f'"{r["name"]}"' for r in L))
        return L[0] if L else None


def project(start=None):
    d = find(start)
    if not d: sys.exit(f'no {NAME} here or in a folder above. Start a project with: agraph init <folder>')
    try: return Project(d)
    except tomllib.TOMLDecodeError as e: sys.exit(f'{d}/{NAME}: {e}')
