#!/usr/bin/env python3
"""Plain words in this repository: no word of lib/agraph/plain_words.tsv in a file, in the name of a file or in the message of a commit.
  python3 tools/wordcheck.py                    all files that git knows or would add
  python3 tools/wordcheck.py --message <file>   the message of a commit (tools/githooks)"""
import os, re, subprocess, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode = True; sys.path.insert(0, os.path.join(R, 'lib'))
from agraph.style import plain
LEFT_OUT = ('lib/agraph/plain_words.tsv', 'LICENSE')


def found(name, text):
    t = re.sub(r'(?<=[a-z0-9])_(?=[a-z])', ' ', text)          # words inside names of functions and settings count too
    return [f'{name}:{t.count(chr(10), 0, m.start()) + 1}: "{m[0]}" -> {say}' for r, say in plain('repository') for m in re.finditer(r, t, re.I)]


def main():
    if '--message' in sys.argv: out = found('message', open(sys.argv[-1]).read())
    else:
        F = [f for f in subprocess.check_output(['git', '-C', R, 'ls-files', '-co', '--exclude-standard', '-z'], text=True).split('\0') if f and f not in LEFT_OUT and os.path.isfile(os.path.join(R, f))]
        out = [x for f in F for x in found(f, re.sub(r'[/.]', ' ', f)) + (found(f, open(os.path.join(R, f), errors='replace').read()))]
    print('\n'.join(out + [f'plain words: {len(out)} places to rewrite' if out else 'plain words: clean'])); return bool(out)


if __name__ == '__main__': sys.exit(main())
