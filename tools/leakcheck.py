#!/usr/bin/env python3
"""Leak test of this repository: nothing personal and nothing of a real project may get in.
  python3 tools/leakcheck.py            all files that git knows or would add, and all commit messages
  python3 tools/leakcheck.py --staged   what the next commit contains (runs before every commit: git config core.hooksPath tools/githooks)
Tested: the words of a private list outside the repository, one per line, "re:" before a regular expression
(~/.config/anrunw-agentic-graph/forbidden.txt or $LEAKCHECK_WORDS); home folders, e-mail addresses, ids of agents and sessions, passwords and keys.
Without the list the test fails, unless LEAKCHECK_PATTERNS_ONLY=1 is set: then only the patterns are tested, and it says so."""
import os, re, subprocess, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode = True; sys.path.insert(0, os.path.join(R, 'lib'))
from agraph.secrets import secret
NAME = 'an' + 'runw-agentic-graph'          # the name of the repository is the only place where this word may stand
PATTERNS = {'home folder': r'(?:/Users|/home)/(?!\\w|\w*\.\.\.)[A-Za-z][\w.-]*', 'temporary folder': r'/private/(?:tmp|var)/\w+', 'e-mail': r'[\w.+-]+@(?!(?:[\w-]+\.)*example\.(?:org|com)\b)[\w-]+\.[a-z]{2,}\b', 'id of an agent': r'\ba(?!0{8})(?!0123456789abcdef)[0-9a-f]{16}\b',
            'id of a session': r'\b(?!0{8})[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b', 'web address of an artifact': r'claude\.ai/(?:code|artifact)/\w+'}
ALLOWED = {'e-mail': {'noreply@anthropic.com'}}


def git(*a): return subprocess.run(['git', '-C', R, *a], capture_output=True).stdout


def words():
    f = os.path.expanduser(os.environ.get('LEAKCHECK_WORDS', f'~/.config/{NAME}/forbidden.txt'))
    if not os.path.exists(f):
        if os.environ.get('LEAKCHECK_PATTERNS_ONLY'): print('no private list: only the patterns are tested'); return []
        sys.exit(f'the private list of words is missing: {f}')
    L = [l.strip() for l in open(f) if l.strip() and not l.startswith('#')]; return [(l, re.compile(l[3:] if l.startswith('re:') else re.escape(l), re.I)) for l in L]


def test(name, data, W):
    out = [f'{name}: {n}' for n in secret(data)]
    if b'\0' in data: t = ' '.join(re.findall(r'[ -~]{5,}', data.decode('latin-1')))          # pictures: the readable parts
    else: t = data.decode(errors='replace')
    for k, l in enumerate((name + '\n' + t).split('\n')):
        l = l.replace(NAME, '')
        for w, r in W:
            m = r.search(l)
            if m and not (b'\0' in data and len(w) < 6): out.append(f'{name}:{k}: word "{m[0]}"')
        for n, r in PATTERNS.items():
            for m in re.finditer(r, l):
                if m[0] not in ALLOWED.get(n, ()): out.append(f'{name}:{k}: {n} {m[0]}')
    return out


def main():
    W = words(); found = []; n = 0
    if '--message' in sys.argv: n = 1; found = test('message', open(sys.argv[-1], 'rb').read(), W)
    elif '--staged' in sys.argv:
        for f in git('diff', '--cached', '--name-only', '--diff-filter=ACMR', '-z').decode().split('\0'):
            if f: n += 1; found += test(f, git('show', ':' + f), W)
    else:
        for f in git('ls-files', '-co', '--exclude-standard', '-z').decode().split('\0'):
            if f and os.path.isfile(os.path.join(R, f)): n += 1; found += test(f, open(os.path.join(R, f), 'rb').read(), W)
        for c in git('log', '--all', '--format=%H').decode().split(): n += 1; found += test('commit ' + c[:10], git('log', '-1', '--format=%B', c), W)
        for l in sorted(set(git('log', '--all', '--format=%ae%n%ce').decode().split('\n')) - {''}):          # a clone without its own setting commits with the name of the person and of the machine
            if not l.endswith('@users.noreply.github.com'): found.append('commits: an author or committer has an address other than one of GitHub without a name (git config --local user.name and user.email)'); break
        for o in git('rev-list', '--all', '--objects').decode().splitlines():          # older versions of files are pushed as well
            h, _, f = o.partition(' ')
            if f and git('cat-file', '-t', h).strip() == b'blob': found += [x + f' (in the history, {h[:10]})' for x in test(f, git('cat-file', 'blob', h), W)]
    print('\n'.join(dict.fromkeys(found))); print(f"leak test: {n} files and messages, {len(W)} words, {len(PATTERNS)} patterns and the keys: {'FAILED, ' + str(len(set(found))) + ' places' if found else 'clean'}"); return bool(found)


if __name__ == '__main__': sys.exit(main())
