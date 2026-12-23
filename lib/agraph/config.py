"""The project: agraph.toml of its folder on top of defaults.toml. Every path of the shell comes from here."""
import os, re, sys
try: import tomllib
except ImportError: sys.exit('agraph needs Python 3.11 or newer')
from . import util
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.dirname(os.path.dirname(HERE)); NAME = 'agraph.toml'
AGENT = r'a(?:[A-Za-z0-9_-]*-)?[0-9a-f]{16}'          # id of an agent
JOB = r'[a-z0-9][a-z0-9-]*'          # name of a job


def merge(a, b, where='', unknown=None):
    out = dict(a)
    for k, v in b.items():
        if unknown is not None and k not in a and not (where == '' and k == 'paper'): unknown.append(where + k)
        out[k] = merge(a[k], v, f'{where}{k}.', unknown) if isinstance(v, dict) and isinstance(a.get(k), dict) else v
    return out


def find(start=None):
    d = os.path.abspath(start or os.environ.get('AGRAPH_PROJECT') or os.getcwd())
    while True:
        if os.path.exists(os.path.join(d, NAME)): return d
        if os.path.dirname(d) == d: return None
        d = os.path.dirname(d)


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

    def session_folder(self): return os.path.realpath(self.at(os.path.expanduser(self['claude.session_folder'])))

    def transcripts(self):
        """Folder in which Claude Code keeps the conversations started in the session folder."""
        return os.path.join(self.at(os.path.expanduser(self['claude.home'])), 'projects', re.sub(r'[^A-Za-z0-9]', '-', self.session_folder()))

    def main_ids(self): return [l.strip() for l in util.read(self.file('main_id')).splitlines() if l.strip()]

    def table(self):
        """Rows of the table of agents: name, id, words for the owner, details, restart file, what follows, paper."""
        out = []
        for l in util.read(self.file('agents')).splitlines():
            m = re.match(rf'^\| *([^|]+?) *\| *({AGENT}) *\|(.*)\|\s*$', l)
            if not m: continue
            c = [x.strip() for x in m[3].split('|')] + [''] * 4; g = re.search(r' \(([^()]+)\)$', m[1]); keys = {x['key'].lower(): x['key'] for x in self.papers}
            f = re.search(r'\S+\.md', c[2]) or re.search(re.escape(self['folders.restart']) + r'/\S+?\.md', l)
            out.append(dict(name=m[1], short=re.sub(r' \([^()]+\)$', '', m[1]) if g and (g[1].lower() in keys or g[1] == 'all') else m[1], id=m[2], plain=c[0], does=c[1], file=f[0] if f else '', then=c[3], paper=keys.get(g[1].lower(), '') if g else ''))
        return out

    def ops(self): return next((r for r in self.table() if r['short'].lower().startswith('operations')), None)


def project(start=None):
    d = find(start)
    if not d: sys.exit(f'no {NAME} here or in a folder above. Start a project with: agraph init <folder>')
    try: return Project(d)
    except tomllib.TOMLDecodeError as e: sys.exit(f'{d}/{NAME}: {e}')
