#!/usr/bin/env python3
"""Leak test of this repository: nothing personal and nothing of a real project may get in.
  python3 tools/leakcheck.py            all files that git knows or would add, their older versions, all commit messages and the addresses of authors
  python3 tools/leakcheck.py --staged   what the next commit contains (runs before every commit: git config core.hooksPath tools/githooks)
Tested (lib/agraph/leaks.py): the words of a private list outside the repository, one per line, "re:" before a regular expression
(~/.config/anrunw-agentic-graph/forbidden.txt or $LEAKCHECK_WORDS); home folders, e-mail addresses, ids of agents and sessions, passwords and keys.
Without the list the test fails, unless LEAKCHECK_PATTERNS_ONLY=1 is set: then only the patterns are tested, and it says so.
For a repository of your own: agraph leaks <folder>."""
import os, re, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode = True; sys.path.insert(0, os.path.join(R, 'lib'))
from agraph.leaks import PATTERNS, Repository
NAME = 'an' + 'runw-agentic-graph'          # the name of the repository is the only place where this word may stand


def words():
    f = os.path.expanduser(os.environ.get('LEAKCHECK_WORDS', f'~/.config/{NAME}/forbidden.txt'))
    if not os.path.exists(f):
        if os.environ.get('LEAKCHECK_PATTERNS_ONLY'): print('no private list: only the patterns are tested'); return []
        sys.exit(f'the private list of words is missing: {f}')
    L = [l.strip() for l in open(f) if l.strip() and not l.startswith('#')]; return [(l, re.compile(l[3:] if l.startswith('re:') else re.escape(l), re.I)) for l in L]


def main():
    r = Repository(R, words(), free=NAME); found = r.test('message', open(sys.argv[-1], 'rb').read()) if '--message' in sys.argv else r.staged() if '--staged' in sys.argv else r.everything()
    print('\n'.join(dict.fromkeys(found))); print(f"leak test: {r.n} files and messages, {len(r.W)} words, {len(PATTERNS)} patterns and the keys: {'FAILED, ' + str(len(set(found))) + ' places' if found else 'clean'}"); return bool(found)


if __name__ == '__main__': sys.exit(main())
