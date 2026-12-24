"""agraph leaks <folder> [--staged]: may this git repository be made public?
Without --staged: every file that git knows or would add, every older version of a file, every commit message, and the names and addresses of authors. --staged: what the next commit contains.
Looked for: your user name, the words of [private] in agraph.toml, names of the cluster, home and temporary folders, e-mail addresses, ids of agents and sessions, passwords and keys. private.allowed names what may stand there.
It finds what it has a pattern or a word for, and nothing else: names of people, places and unpublished results belong into private.words first, and somebody reads what is new."""
import getpass, os, re, subprocess
from . import util
from .secrets import secret
PATTERNS = {'home folder': r'(?:/Users|/home)/(?!\\w|\w*\.\.\.)[A-Za-z][\w.-]*', 'temporary folder': r'/private/(?:tmp|var)/\w+', 'e-mail': r'[\w.+-]+@(?!(?:[\w-]+\.)*example\.(?:org|com)\b|users\.noreply\.github\.com\b)[\w-]+\.[a-z]{2,}\b', 'id of an agent': r'\ba(?!0{8})(?!0123456789abcdef)[0-9a-f]{16}\b',
            'id of a session': r'\b(?!0{8})[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b', 'web address of an artifact': r'claude\.ai/(?:code|artifact)/\w+'}
ALLOWED = {'noreply@anthropic.com'}
FREE = '@users.noreply.github.com'


class Repository:
    """words: [(as it is written in the list, regular expression)]; allowed: what the patterns may find; free: a name that is taken out of every line first"""
    def __init__(s, folder, words, allowed=(), free=''): s.R = folder; s.W = words; s.ok = {x.lower() for x in ALLOWED | set(allowed)}; s.free = free; s.n = 0
    def git(s, *a): return subprocess.run(['git', '-C', s.R, *a], capture_output=True).stdout

    def test(s, name, data):
        s.n += 1; out = [f'{name}: {n}' for n in secret(data)]; binary = b'\0' in data
        t = ' '.join(re.findall(r'[ -~]{5,}', data.decode('latin-1'))) if binary else data.decode(errors='replace')          # pictures: the readable parts
        for k, l in enumerate((name + '\n' + t).split('\n')):
            if s.free: l = l.replace(s.free, '')
            for w, r in s.W:
                m = r.search(l)
                if m and not (binary and len(w) < 6): out.append(f'{name}:{k}: word "{m[0]}"')
            for n, r in PATTERNS.items(): out += [f'{name}:{k}: {n} {m[0]}' for m in re.finditer(r, l) if m[0].lower() not in s.ok]
        return out

    def staged(s): return [x for f in s.git('diff', '--cached', '--name-only', '--diff-filter=ACMR', '-z').decode().split('\0') if f for x in s.test(f, s.git('show', ':' + f))]

    def everything(s):
        found = []
        for f in s.git('ls-files', '-co', '--exclude-standard', '-z').decode().split('\0'):
            g = os.path.join(s.R, f)
            if f and os.path.isfile(g):
                with open(g, 'rb') as h: found += s.test(f, h.read())
        for c in s.git('log', '--all', '--format=%H').decode().split(): found += s.test('commit ' + c[:10], s.git('log', '-1', '--format=%B', c))
        for l in sorted(set(s.git('log', '--all', '--format=%ae%n%ce').decode().split('\n')) - {''}):          # a clone without its own setting commits with the name of the person and of the machine
            if not l.endswith(FREE) and l.lower() not in s.ok: found.append('commits: an author or committer has an address other than one of GitHub without a name (git config --local user.name and user.email)'); break
        for o in s.git('rev-list', '--all', '--objects').decode(errors='replace').splitlines():          # older versions of files are pushed as well
            h, _, f = o.partition(' ')
            if f and s.git('cat-file', '-t', h).strip() == b'blob': found += [x + f' (in the history, {h[:10]})' for x in s.test(f, s.git('cat-file', 'blob', h))]
        return found

    def authors(s): return sorted(set(s.git('log', '--all', '--format=%an%n%cn').decode().split('\n')) - {''})


def words(p):
    k = p['jobs.kubernetes']; f = p['private.words_file']; L = {getpass.getuser(), os.path.basename(os.path.expanduser('~')), *p['private.words'], *(l.strip() for l in util.read(p.at(os.path.expanduser(f))).splitlines() if f and not l.startswith('#')), k['namespace'], k['prefix'], k['label'], k['log_folder']}; ok = {x.lower() for x in p['private.allowed']}
    return [(w, re.compile(rf'(?<![^\W\d_]){re.escape(w)}(?![^\W\d_])', re.I)) for w in sorted(L) if len(w) > 2 and w.lower() not in ok]


def main(p, a, staged=False):
    if len(a) != 1: return 1, 'usage: agraph leaks <folder of a git repository> [--staged]'
    d = os.path.abspath(os.path.expanduser(a[0])); r = Repository(d, words(p), p['private.allowed'])
    if os.path.realpath(r.git('rev-parse', '--show-toplevel').decode().strip() or '/') != os.path.realpath(d): return 1, f'{a[0]} is not the top folder of a git repository'
    found = list(dict.fromkeys(r.staged() if staged else r.everything() + [f'commits: the name of an author or committer contains "{x.search(l)[0]}"' for l in r.authors() for _, x in r.W if x.search(l)])); own = len(p['private.words']) or bool(p['private.words_file'])
    return int(bool(found)), '\n'.join(found + [f"{r.n} files and messages, {len(r.W)} words, {len(PATTERNS)} patterns and the keys: {f'{len(found)} places' if found else 'nothing found'}"] + ([] if staged else ['names of authors, public with every commit: ' + (', '.join(r.authors()) or 'no commit yet')])
        + ([] if own else ['private.words in agraph.toml is empty: names of people, machines and unpublished work were not looked for']))
