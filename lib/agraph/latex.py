"""The LaTeX source of a paper: which files it reads, its headings, a compile in a copy, and the table that joins places of the PDF with lines of the source (SyncTeX).
A compile never runs in the folder of the paper. It runs without shell escape and, where the system can do it, without access to the home folder and to the project (latex.confine),
because a change that comes from a page or from Overleaf is text of somebody else."""
import difflib, glob, gzip, os, re, shlex, shutil, subprocess, sys, tempfile, time
from . import clean, util
PICTURE = ('.pdf', '.png', '.jpg', '.jpeg', '.eps'); STYLE = ('.sty', '.cls', '.bst', '.bbx', '.cbx', '.lbx', '.def', '.clo', '.fd'); TEXT = ('.tex', '.bib')
DATA = r'\\(?:lstinputlisting|verbatiminput|VerbatimInput|pgfplotstableread|pgfplotstableinput|csvreader|csvautotabular)\*?\s*(?:\[[^\]]*\])?\s*\{([^}\\#]+)\}'
MARK = re.compile(r'(?m)^(<{7} |={7}$|>{7} )')          # left by a merge


def raw(f):
    with open(f, 'rb') as h: return h.read()


def put(f, b):
    os.makedirs(os.path.dirname(f), exist_ok=True); t = f'{f}.{os.getpid()}.tmp'
    with open(t, 'wb') as h: h.write(b)
    os.replace(t, f)


def note(l):          # where the comment of a line begins, or -1
    m = re.search(r'(?<!\\)(?:\\\\)*%', l); return m.end() - 1 if m else -1


def bare(l): k = note(l); return l if k < 0 else l[:k]          # a line without its comment


def spread(l, M):
    """A line with the paper's own commands around \\input written out. M: {command: its text}, filled here"""
    m = re.search(r'\\(?:new|renew|provide)command\*?\s*\{?\\([a-zA-Z]+)\}?\s*\[1\]\s*\{(.*\\input.*)\}', l)
    if m: M[m[1]] = m[2]; return ''
    for k, x in M.items(): l = re.sub(r'\\' + k + r'\s*\{([^}]*)\}', lambda m: x.replace('#1', m[1]), l)
    return l


def tex(n): n = n.strip(); return os.path.normpath(n if n.endswith('.tex') or re.search(r'\.\w{2,4}$', n) else n + '.tex')


def files(root, main):
    """The .tex files the paper reads, in order, then the .bib files; paths inside its folder"""
    L, bib, M = [], [], {}
    def go(f):
        if f in L or f.startswith(('..', '/')) or not os.path.isfile(os.path.join(root, f)): return
        L.append(f)
        for l in util.read(os.path.join(root, f)).split('\n'):
            for k, x in re.findall(r'\\(input|include|subfile|bibliography|addbibresource)\s*(?:\[[^\]]*\])?\s*\{([^}]+)\}', spread(bare(l), M)):
                if k in ('bibliography', 'addbibresource'):
                    for n in x.split(','):
                        n = os.path.normpath(n.strip() if n.strip().endswith('.bib') else n.strip() + '.bib')
                        if n not in bib and not n.startswith(('..', '/')) and os.path.isfile(os.path.join(root, n)): bib.append(n)
                else: go(tex(x))
    go(main); return L + bib


def words(t):          # a heading without commands
    t = re.sub(r'\\label\{[^}]*\}', '', t); t = re.sub(r'\\texorpdfstring\{[^}]*\}\{([^}]*)\}', r'\1', t); n = re.sub(r'\\[a-zA-Z]+\*?\{([^{}]*)\}', r'\1', t)
    while n != t: t = n; n = re.sub(r'\\[a-zA-Z]+\*?\{([^{}]*)\}', r'\1', t)
    return re.sub(r'\s+', ' ', re.sub(r'\\[a-zA-Z]+|[{}$\\]', '', t)).strip().replace('~', ' ')


def headings(root, main):
    """[title, level, file, line] of the abstract, chapters, sections, subsections and the references"""
    out, seen, M = [], set(), {}; n = [0, 0, 0]; app = [False]
    top = 0 if any(re.search(r'\\chapter\*?\s*\{', bare(l)) for f in files(root, main) if f.endswith('.tex') for l in util.read(os.path.join(root, f)).split('\n')) else 1
    def go(f):
        if f in seen or not os.path.isfile(os.path.join(root, f)): return
        seen.add(f)
        for i, l in enumerate(util.read(os.path.join(root, f)).split('\n'), 1):
            for m in re.finditer(r'\\(appendix)\b|\\begin\{(abstract)\}|\\(bibliography|printbibliography)\b|\\(?:input|include|subfile)\s*\{([^}]+)\}|\\(chapter|section|subsection)(\*?)\s*(?:\[[^\]]*\])?\s*\{((?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}', spread(bare(l), M)):
                if m[1]: app[0] = True; n[:] = [0, 0, 0]
                elif m[2]: out.append(['Abstract', 1, f, i])
                elif m[3]: out.append(['References', 1, f, i])
                elif m[4]: go(tex(m[4]))
                else:
                    k = ('chapter', 'section', 'subsection').index(m[5]); level = max(1, k - top + 1)
                    if m[6]: out.append([words(m[7]), level, f, i]); continue
                    n[k] += 1; n[k + 1:] = [0] * (2 - k); a = n[top:k + 1]; first = chr(64 + a[0]) if app[0] and 0 < a[0] < 27 else str(a[0])
                    out.append(['.'.join([first] + [str(x) for x in a[1:]]) + '. ' + words(m[7]), level, f, i])
    go(main); return out


def shown(p, path, text):
    """(text for the page, findings). Personal data in a comment are taken out; if they stand anywhere else, the file is not shown"""
    out, no = [], set()
    for l in text.split('\n'):
        if clean.paper(p, l):
            b = bare(l)
            if b != l: l = b + clean.clean(p, l[len(b):])
            if not (path.endswith('.bib') and re.match(r'\s*(author|editor)\s*=', l)): no |= set(clean.paper(p, l))          # a cited person may have the name of the user
        out.append(l)
    return '\n'.join(out), sorted(no)


# ---- compile
def program(p):
    """The command that makes the PDF; the name of the main file is added to it. None: there is none on this machine"""
    if p['latex.command']: return shlex.split(p['latex.command'])
    if shutil.which('tectonic'): return ['tectonic', '--untrusted', '--synctex', '--keep-intermediates', '--keep-logs']
    if shutil.which('latexmk'): return ['latexmk', '-norc', '-pdf', '-synctex=1', '-interaction=nonstopmode', '-halt-on-error', '-file-line-error', '-no-shell-escape']
    return None


def confined(p, folder, cmd):
    """The command so that it can read neither the home folder nor the project, except its own folder and what a LaTeX program needs; None: this system cannot do it"""
    home = os.path.realpath(os.path.expanduser('~')); own = [folder] + [os.path.realpath(os.path.expanduser(x)) for x in ['~/Library/Caches/TectonicProject.Tectonic', '~/Library/Application Support/TectonicProject.Tectonic', '~/.cache/Tectonic', '~/Library/Fonts', '~/.fonts', *p['latex.reads']]]
    if not p['latex.confine']: return cmd
    if sys.platform == 'darwin' and shutil.which('sandbox-exec'):
        q = lambda L: ' '.join('(subpath "' + x.replace('\\', '\\\\').replace('"', '\\"') + '")' for x in L)
        return ['sandbox-exec', '-p', f'(version 1)(allow default)(deny file-write*)(allow file-write* {q(["/private/tmp", os.path.realpath(tempfile.gettempdir()), "/dev"])})(deny file-read-data file-write* {q([home, p.root])})(allow file-read-data file-write* {q(own)})', *cmd]
    if shutil.which('bwrap'):
        return ['bwrap', '--ro-bind', '/', '/', '--dev', '/dev', '--proc', '/proc', '--tmpfs', '/tmp', '--tmpfs', home, *([] if p.root.startswith((home + '/', '/tmp/')) else ['--tmpfs', p.root]), *[y for x in own if os.path.exists(x) for y in ('--bind', x, x)], '--die-with-parent', '--chdir', folder, *cmd]
    return None


NOT_CONFINED = 'changes cannot be tried on this system: latex.confine needs sandbox-exec (macOS) or bwrap (Linux); with latex.confine = false they are compiled without this protection'


def cannot(p): c = program(p); return 'there is no LaTeX program here (tectonic or latexmk; latex.command)' if not c or not shutil.which(c[0]) else NOT_CONFINED if not confined(p, p.root, c) else ''


def missing(folder, main):
    """The bibliography style and the .bib files that BibTeX did not find; the PDF is made all the same, with "?" in the place of the references"""
    return [x.strip() for x in re.findall(r"I couldn't open (?:style|database) file (.+)", util.read(os.path.join(folder, main[:-4] + '.blg')))]


def make(p, folder, main):
    """Compiles in this folder: (True, '') or (False, the message of the compiler)"""
    why = cannot(p); folder = os.path.realpath(folder)
    if why: return False, why
    cmd = program(p); tectonic = os.path.basename(cmd[0]) == 'tectonic'; out = ''
    env = {**os.environ, 'openin_any': 'p', 'openout_any': 'p', 'shell_escape': 'f'}          # read by TeX Live
    for more in ([['-C'], []] if p['latex.network'] else [['-C']]) if tectonic else [[]]:          # tectonic: first with the packages that are here already
        try: r = subprocess.run(confined(p, folder, cmd[:1] + more + cmd[1:] + [main]), cwd=folder, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors='replace', timeout=p['latex.seconds'])
        except subprocess.TimeoutExpired: return False, f"the compile took longer than {p['latex.seconds']} seconds and was stopped"
        out = r.stderr + '\n' + r.stdout
        if more and p['latex.network'] and 'errors were issued by BibTeX' in out: continue          # a style that is not here yet does not end the compile, only the references are missing
        lost = missing(folder, main)
        if lost: return False, clean.clean(p, 'not found, so the references would come out as "?": ' + ', '.join(lost))[:500]
        if r.returncode == 0 and os.path.exists(os.path.join(folder, main[:-4] + '.pdf')): return True, ''
    E = [l for l in out.split('\n') if re.match(r'error|!|(?:\./)?[^\s:]+:\d+: ', l) and not re.search(r'something bad happened|unrecoverable error|^error: th|fatal error occurred', l)] or [l for l in out.split('\n') if l.strip()][-6:]
    E = [l for l in E if not l.startswith('!')] or E
    return False, clean.clean(p, '\n'.join(re.sub(r'^(?:error: )?(?:\./)?([\w/.-]+?)(?:\.tex)?:(\d+): ', r'\1.tex, line \2: ', l) for l in E))[:500]


def pdftext(f):          # None: poppler is missing or the file cannot be read
    rc, o, _ = util.sh(['pdftotext', '-layout', f, '-'], 60); return o if rc == 0 else None


def same(a, b): a, b = pdftext(a), pdftext(b); return a is not None and b is not None and a.split() == b.split()


def size(pdf):          # (pages, width, height) in points, or None
    rc, o, _ = util.sh(['pdfinfo', '-f', '1', '-l', '1', pdf], 60); n = re.search(r'Pages:\s+(\d+)', o); s = re.search(r'size:\s+([\d.]+) x ([\d.]+)', o); turned = re.search(r'rot:\s+(90|270)', o)
    if rc or not n or not s: return None
    w, h = float(s[1]), float(s[2]); return int(n[1]), *((h, w) if turned else (w, h))


# ---- SyncTeX
def table(p, folder, L, main, width, height):
    """{page: [y, x0, x1, file, line, ...]} in points from the top left corner; file = place in L"""
    f = os.path.join(os.path.realpath(folder), main[:-4] + '.synctex.gz')
    if not os.path.exists(f): return None
    folder = os.path.realpath(folder); tag, bbl, P = {}, {}, {}; page = 0; top, bottom = p['latex.top'] * height, p['latex.bottom'] * height; K = 65536 * 72.27 / 72; keys = {}
    for b in (x for x in L if x.endswith('.bib')):          # an entry of the list of references leads to its entry in the .bib file
        for i, x in enumerate(util.read(os.path.join(folder, b)).split('\n'), 1):
            m = re.match(r'\s*@\w+\s*\{\s*([^,\s]+)', x)
            if m: keys.setdefault(m[1], (L.index(b), i))
    entries, at = {}, None
    for i, x in enumerate(util.read(os.path.join(folder, main[:-4] + '.bbl')).split('\n'), 1):          # the entry that each line of the list belongs to
        m = re.search(r'(?:\\bibitem(?:\[.*\])?|^[^\\]*\]|\)\S*\])\{([^}]+)\}', x)
        if m: at = keys.get(m[1], at)
        entries[i] = at
    refs = nameless(f, entries)
    with gzip.open(f, 'rt', errors='replace') as h:
        for l in h:
            c = l[0]
            if c == 'I' and l.startswith('Input:'):
                _, t, g = l.rstrip('\n').split(':', 2); g = os.path.relpath(os.path.realpath(os.path.join(folder, g)), folder) if g else ''
                if g in L: tag[int(t)] = L.index(g)
                elif keys and (g.endswith('.bbl') or not g and int(t) == refs): tag[int(t)] = -1; bbl[int(t)] = entries
            elif c == 'U' and l.startswith('Unit:'): K /= int(l[5:]) or 1
            elif c == '{': page = int(l[1:])
            elif c in 'xgk$h' and page:
                m = re.match(r'.(\d+),(\d+):(-?\d+),(-?\d+)', l)
                if not m: continue
                t, n, x, y = map(int, m.groups())
                if t not in tag or not top < y / K < bottom: continue
                at = bbl[t].get(n) if t in bbl else (tag[t], n)
                if at and at[1]: P.setdefault(page, {}).setdefault(round(y / K), []).append((round(x / K), *at))
    out = {}; mid = width / 2
    for q, R in P.items():
        o = out[q] = []; two = sum(any(abs(x - mid) < 6 for x, _, _ in r) for r in R.values()) < .15 * len(R)          # nothing stands in the middle of the page: two columns
        for y in sorted(R):
            s = None
            for x, f, n in sorted(R[y]):
                if s and s[3:] == [f, n] and x - s[2] < .4 * width and not (two and (x > mid) != (s[1] > mid)): s[2] = x
                else:
                    if s and s[2] - s[1] > 2: o += s
                    s = [y, x, x, f, n]
            if s and s[2] - s[1] > 2: o += s
    return out


def nameless(f, entries):
    """tectonic writes no name for the list of references: the number of the nameless file whose lines are those of the list, or None"""
    n, L = set(), {}; want = {i for i, x in entries.items() if x}
    if not want: return None
    with gzip.open(f, 'rt', errors='replace') as h:
        for l in h:
            m = re.match(r'Input:(\d+):$', l) or re.match(r'[xgk$h](\d+),(\d+):', l)
            if m and l[0] == 'I': n.add(int(m[1]))
            elif m and int(m[1]) in n: L.setdefault(int(m[1]), set()).add(int(m[2]))
    fit = {t: len(x & want) for t, x in L.items() if max(x) <= max(entries)}; t = max(fit, key=lambda t: (fit[t], t), default=None); return t if t is not None and fit[t] >= .4 * len(want) else None


def moved(old, new):
    """[[line in old, line in new], ...]: from each old line on, the distance of the two holds until the next entry (lines counted from 1; 0 = the line is gone)"""
    out = []
    for k, a, b, c, d in difflib.SequenceMatcher(None, old.split('\n'), new.split('\n'), autojunk=False).get_opcodes():
        if k in ('equal', 'replace'): out.append([a + 1, c + 1])
        elif k == 'delete': out.append([a + 1, 0])
    return [] if all(a == b for a, b in out) else out


# ---- one paper
class Paper:
    """The folder of a paper. x: its [[paper]] block; pdf: one of its earlier drafts"""
    def __init__(s, p, x, pdf=None):
        pdf = pdf or x.get('draft') or ''; s.p, s.x, s.key = p, x, re.sub(r'[^a-z0-9]+', '-', x['key'].lower()).strip('-'); s.pdf = p.at(pdf); s.root = os.path.realpath(os.path.dirname(s.pdf)); s.main = re.sub(r'\.(pdf|tex)$', '', os.path.basename(pdf)) + '.tex'; s.pdf = os.path.join(s.root, s.main[:-4] + '.pdf')
        s.on = bool(pdf); s.dir = p.q('draft', s.key)
    def source(s): return s.on and os.path.isfile(os.path.join(s.root, s.main))
    def files(s): return files(s.root, s.main) if s.source() else []

    def needed(s):
        """Every file a compile needs"""
        L = s.files(); t = '\n'.join(bare(l) for f in L if f.endswith('.tex') for l in util.read(os.path.join(s.root, f)).split('\n')); out = list(L); here = lambda f: not f.startswith(('..', '/')) and os.path.isfile(os.path.join(s.root, f))
        where = [''] + [x for g in re.findall(r'\\graphicspath\s*\{((?:\s*\{[^}]*\})+)\s*\}', t) for x in re.findall(r'\{([^}]*)\}', g)]
        for x in re.findall(r'\\includegraphics\*?\s*(?:\[[^\]]*\])?\s*\{([^}]+)\}', t):
            f = next((f for w in where for e in ('', *PICTURE) for f in [os.path.normpath(os.path.join(w.strip(), x.strip() + e))] if here(f)), None)
            if f: out.append(f)
        out += [f for x in re.findall(DATA, t) for f in [os.path.normpath(x.strip())] if here(f)]
        out += [f for g in re.findall(r'\\(?:usepackage|RequirePackage|documentclass|bibliographystyle)\s*(?:\[[^\]]*\])?\s*\{([^}]+)\}', t) for x in g.split(',') for e in ('.sty', '.cls', '.bst') for f in [os.path.normpath(x.strip() + e)] if here(f)]
        out += sorted(f for f in os.listdir(s.root) if f.endswith(STYLE)) + [os.path.relpath(f, s.root) for x in s.p['latex.more'] for f in sorted(glob.glob(os.path.join(glob.escape(s.root), x), recursive=True)) if os.path.isfile(f)]
        return list(dict.fromkeys(out))

    def ours(s): return {f: raw(os.path.join(s.root, f)) for f in s.needed()} if s.source() else {}
    def disk(s, f): f = os.path.join(s.root, f); return raw(f) if os.path.isfile(f) else None

    def copy(s, to, change=None):
        """The folder of the paper without what a compile makes, with some files changed"""
        leave = set(s.p['latex.leave_out']); shutil.rmtree(to, ignore_errors=True); mine = os.path.realpath(s.p.q())
        shutil.copytree(s.root, to, ignore=lambda d, N: [n for n in N if n in leave or n.startswith('.') or re.search(r'\.(synctex\.gz|log|aux|blg|out|tmp|fls|fdb_latexmk)$', n) or n == s.main[:-4] + '.pdf' and os.path.realpath(d) == s.root or os.path.realpath(os.path.join(d, n)) == mine])
        for f, x in (change or {}).items(): put(os.path.join(to, f), x)

    def works(s, change, name='try'):          # does the paper compile with these files changed? The result stays in this folder
        t = os.path.join(s.dir, name); s.copy(t, change); return make(s.p, t, s.main)

    def take(s, new, old):
        """Writes changed files into the folder of the paper; copies of the files before are kept. old: what stood there when the change was tried"""
        ch = {f: x for f, x in new.items() if old.get(f) != x}
        for f in ch:
            if not os.path.realpath(os.path.join(s.root, f)).startswith(s.root + os.sep): raise Stop(f'{f} lies outside the folder of the paper')
            if s.disk(f) != old.get(f): raise Stop(f'WAIT {f} is being changed here; the next round tries again')          # somebody has written since
        t = util.stamp()
        for f in ch:
            if old.get(f) is not None: put(os.path.join(s.dir, 'before', t, f), old[f])
        for f, x in ch.items(): put(os.path.join(s.root, f), x)
        if ch: util.write(os.path.join(s.dir, 'now'), util.utc())          # the page does not wait until the files have been left alone
        return sorted(ch)


class Stop(Exception): pass          # nothing was changed; the text says why


def merge(p, ours, base, theirs, name='there'):
    """(text, number of conflicts) of three versions of a file (git merge-file)"""
    if theirs == base or ours == theirs: return ours, 0
    if ours == base: return theirs, 0
    os.makedirs(p.q('draft'), exist_ok=True)
    with tempfile.TemporaryDirectory(dir=p.q('draft')) as t:
        for n, x in (('here', ours), ('last', base), ('there', theirs)): put(os.path.join(t, n), x)
        r = subprocess.run(['git', 'merge-file', '-p', '-L', 'here', '-L', 'last common state', '-L', name, 'here', 'last', 'there'], cwd=t, capture_output=True)
    return r.stdout, (r.returncode if 0 <= r.returncode < 128 else 1)


def papers(p): return [s for x in p.papers for s in [Paper(p, x)] if s.on and (s.source() or os.path.isfile(s.pdf))]


def one(p, key):
    """A paper by its key"""
    return next((s for s in papers(p) if key and key.lower() in (s.x['key'].lower(), s.key)), None)
