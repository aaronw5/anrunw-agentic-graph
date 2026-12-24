"""agraph show: a long file in parts. Whole files are the largest part of what fills the context of an agent.
  agraph show FILE             headings (functions of a program, sections of a .tex) with line number and size in characters
  agraph show FILE WORD ...    the sections whose heading contains WORD (or line N, or lines N-M), whole
  agraph show FILE /TEXT       only the lines with TEXT, capital letters or not, with their section"""
import os, re
H = {'py': r'\s*(?:async )?(?:def|class) \w+|[A-Z_]{3,} *=', 'sh': r'\w+ *\(\) *\{', 'tex': r'\s*\\(?:sub)*(?:section|paragraph)\*?\{|\s*\\begin\{(?:figure|table|abstract)'}


def main(f, *want):
    if not os.path.isfile(f): return 1, f'no file {f}'
    out = []; print = lambda *a: out.append(' '.join(map(str, a)))
    L = open(f, errors='replace').read().split('\n'); r = re.compile(H.get(f.rsplit('.', 1)[-1], r'#{1,6} |\*\*[^*]{3,}\*\*|- \*\*[^*]{3,}\*\*'))
    fence = False; at = [0]
    for i, l in enumerate(L):
        if l.startswith('```'): fence = not fence
        if i and not fence and r.match(l): at.append(i)
    at.append(len(L)); lev = lambda i: len(re.match(r'#*', L[i])[0]) or 9
    S = [(a, b, sum(len(x) + 1 for x in L[a:b])) for a, b in zip(at, at[1:])]
    if f.endswith('.md'): S = [(a, b, sum(len(x) + 1 for x in L[a:next((c for c in at if c > a and c < len(L) and lev(c) <= lev(a)), len(L))])) for a, b, _ in S]      # size with all that belongs under the heading
    if not want:
        print(f'{f}: {len(L)} lines, {sum(len(x) + 1 for x in L) - 1} characters')
        for a, b, n in S: print(f'{a + 1:5d} {n:6d}  {L[a].strip()[:110]}')
    for w in want:
        m = re.fullmatch(r'(\d+)(?:-(\d+))?', w); hit = False
        if w.startswith('/'):
            for a, b, _ in S:
                k = [i for i in range(a, b) if w[1:].lower() in L[i].lower()]
                if k: hit = True; print(f'[{a + 1}] {L[a].strip()[:80]}'); print('\n'.join(f'{i + 1}: {L[i]}' for i in k if i != a))
        elif m and m[2]: hit = True; print('\n'.join(L[int(m[1]) - 1:int(m[2])]))
        else:
            end = -1
            for a, b, _ in S:
                if a < end or not (a + 1 == int(w) if m else w.lower() in L[a].lower()): continue
                end = next((c for c, *_ in S if c > a and lev(c) <= lev(a)), len(L)) if f.endswith('.md') else b
                hit = True; print('\n'.join(L[a:end]).rstrip())
        if not hit: print(f'nothing for "{w}"; headings: agraph show {f}')
    return 0, '\n'.join(out)
