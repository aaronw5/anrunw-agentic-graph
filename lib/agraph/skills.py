"""Skills: how a piece of work that comes back is done, one folder skill/<name>/SKILL.md of this repository for each. {{...}} is filled in from agraph.toml, as in the roles.
  agraph skill                       the names, and when each is used
  agraph skill <name>                one of them, for every program
  agraph skills                      are they where the programs of this project look for them?        agraph skills --install      put them there
A program with skills reads the first lines of each by itself and opens one when it fits. A file agents/skills/<name>.md of the project takes the place of ours; one with a new name is added.
The last line of an installed file holds a checksum: a file that somebody has changed since, or that agraph did not write, stays as it is."""
import hashlib, os, re
from . import adapters, util
from .config import REPO
MARK = re.compile(r'\n<!-- written by agraph for (.*), ([0-9a-f]{32}); [^\n]*-->\n$')


def files(p):
    out = {n: os.path.join(REPO, 'skill', n, 'SKILL.md') for n in sorted(os.listdir(os.path.join(REPO, 'skill'))) if os.path.isfile(os.path.join(REPO, 'skill', n, 'SKILL.md'))}; own = p.folder('agents', 'skills')
    return {**out, **{f[:-3]: os.path.join(own, f) for f in sorted(os.listdir(own) if os.path.isdir(own) else []) if re.fullmatch(r'[a-z0-9][a-z0-9-]*\.md', f)}}


def text(p, name):
    """The skill filled in; under its heading a line that says where the paths begin"""
    from .cli import filled
    t = filled(p, util.read(files(p)[name])); rel = os.path.relpath(p.root, p.session_folder())
    at = 'the folder of the project' + ('' if rel == '.' else f' (`{rel}/`, seen from the folder the agents are started in)')
    return re.sub(r'(?m)^(# .*)$', lambda m: f"{m[1]}\nPaths begin at {at}, which holds `agraph.toml`; `agraph` is the command `./agraph` there. AGRAPH is the clone of agraph itself: its path stands in the file `agraph`.", t, count=1)


def about(t): m = re.search(r'(?m)^description: *(.+)$', t.split('\n---', 1)[0]); return m[1].strip() if m else '(no description)'


def folders(p): return [(a, os.path.join(p.session_folder(), a.skills)) for a in adapters.used(p) if a.skills]


def state(p):
    """[(adapter, name, file, text as it should be, what is there: 'missing', 'same', 'old', 'changed by hand')]"""
    out = []
    for a, d in folders(p):
        for n in files(p):
            t = text(p, n).rstrip('\n') + '\n'; md5 = lambda x: hashlib.md5(x.encode()).hexdigest(); new = t + f"\n<!-- written by agraph for {p['project.name']}, {md5(t)}; if you change it, agraph leaves it alone. Your own version: {p['folders.agents']}/skills/{n}.md -->\n"
            f = os.path.join(d, n, 'SKILL.md'); old = util.read(f); m = MARK.search(old)
            ours = m and m[1] == p['project.name'] and md5(old[:m.start()]) == m[2]
            out.append((a, n, f, new, 'missing' if not os.path.exists(f) else 'same' if old == new else 'old' if ours else 'changed by hand'))
    return out


def install(p):
    """-> (what was written, what was left alone)"""
    made, left = [], []
    for a, n, f, new, s in state(p):
        if s in ('missing', 'old'): util.write(f, new); made.append(os.path.relpath(f, p.root))
        elif s != 'same': left.append(f'{os.path.relpath(f, p.root)} is not as agraph wrote it (changed by hand, or from another project) and stays')
    return made, left


def main(p, a, put=False):
    if put:
        if not folders(p): return 0, 'no program of this project has a folder for skills; every agent reads them with: agraph skill <name>'
        made, left = install(p); return 0, '\n'.join(['written: ' + (', '.join(made) or 'nothing, all are up to date')] + left)
    if a:
        F = files(p)
        return (0, re.sub(r'(?s)^---\n.*?\n---\n+', '', text(p, a[0])).rstrip()) if a[0] in F else (1, 'skills: ' + ', '.join(F))
    return 0, '\n'.join(f'{n}: {about(util.read(f))}' for n, f in files(p).items())


def shown(p):
    L = [(s, os.path.relpath(f, p.root)) for _, _, f, _, s in state(p)]
    return int(any(s in ('missing', 'old') for s, _ in L)), '\n'.join(f'{s:16} {f}' for s, f in L) or 'no program of this project has a folder for skills; every agent reads them with: agraph skill <name>'
