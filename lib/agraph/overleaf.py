"""Keeps the folder of a paper and an Overleaf project the same, in both directions, through Overleaf's git address (overleaf = "..." in the [[paper]] block). How to set it up: docs/DRAFTS.md.
Only what a compile needs is sent. Comments that match latex.notes stay here and come back to their lines after a change on Overleaf; all other comments go both ways.
One round: fetch; merge with the files as they are now (git merge-file, base = the last common state); compile the result in a copy; keep copies of the files that change, and take the result over;
test what goes out (personal data, compile from these files alone); one commit, a plain push. Never a forced push. Files on Overleaf that did not come from here are not touched.
A conflict stops the round of this paper: nothing is changed on either side, the merged text with its marks lies in queue/overleaf/<key>/conflict/, and there is an alert.
The login is git's own (credential helper of the system). agraph never sees it; it refuses an address with a password in it, and cuts addresses out of messages."""
import difflib, io, os, re, shutil, subprocess, sys, tarfile, tempfile, time
from . import clean, latex, util
from .latex import MARK, PICTURE, STYLE, TEXT, Stop, bare, merge, note, put, raw
KNOWN = (*TEXT, *PICTURE, *STYLE, '.svg', '.csv', '.dat', '.tsv', '.txt', '.tikz', '.pgf', '.otf', '.ttf', '.eps_tex', '.pdf_tex')          # what is taken from Overleaf; a file with rules for agents or for programs is not
WAIT = 3600          # seconds until a failure that may pass by itself (no network) becomes an alert


def env(ask=False): return {**{k: v for k, v in os.environ.items() if not k.startswith(('GIT_TRACE', 'GIT_CURL', 'GIT_DIR', 'GIT_INDEX', 'GIT_WORK_TREE'))}, **({} if ask else {'GIT_TERMINAL_PROMPT': '0'})}


def git(d, *a, data=None, more=None, ask=False, ok=True):
    try: r = subprocess.run(['git', *(['--git-dir', d] if d else []), '-c', 'core.quotepath=off', '-c', 'commit.gpgsign=false', *a], input=data, stdin=None if data is not None or ask else subprocess.DEVNULL, capture_output=True, timeout=600 if ask else 180, env={**env(ask), **(more or {})})
    except subprocess.TimeoutExpired: raise Stop(f'WAIT git {a[0]} took too long')
    if ok and r.returncode:
        e = r.stderr.decode(errors='replace').strip(); faster = a[0] == 'push' and re.search(r'rejected|fetch first|non-fast-forward', e)
        raise Stop(('WAIT ' if a[0] in ('fetch', 'push') else '') + f'git {a[0]}: ' + ('somebody else was faster; the next round merges' if faster else re.sub(r"[a-z][\w+.-]*://[^\s']+", '(address)', e)[-300:]))
    return r.stdout


# ---- comments that stay here
def rule(p): return re.compile(p['latex.notes'] or r'(?!)')


def cut(l, bib): return (0 if l.lstrip().startswith('%') else -1) if bib else note(l)


def plain(text, keep, R, bib=False):
    """[(line for Overleaf or None, line as it stands)]; None: the line is only a comment that stays here. keep: such comments that came from Overleaf"""
    out = []
    for l in text.split('\n'):
        k = cut(l, bib); c = l[k:].strip() if k >= 0 else ''
        if k < 0 or not R.search(c) or c in keep or c == '%': out.append((l, l)); continue
        a = l[:k]; out.append((None if not a.strip() else a.rstrip() if a[-1] in ' \t' else a + '%', l))          # "word% note" joins the next line, so the sign stays
    return out


def export(text, keep, R, bib=False): return '\n'.join(a for a, _ in plain(text, keep, R, bib) if a is not None)
def comments(text, R, bib=False): return {c for l in text.split('\n') for k in [cut(l, bib)] if k >= 0 for c in [l[k:].strip()] if R.search(c)}


def lift(ours, theirs, keep, R, bib=False):
    """The text of Overleaf with our comments on their lines. ours: our text at the last common state; theirs: the text there now. export(result) == theirs, always"""
    rows, wait, out, gone = [], [], [], {}
    for a, l in plain(ours, keep, R, bib):          # a comment in a line of its own belongs to the next line that is none
        if a is None: wait.append(l)
        else: rows.append((a, l, wait)); wait = []
    A = [a for a, _, _ in rows]; B = theirs.split('\n'); ops = difflib.SequenceMatcher(None, A, B, autojunk=False).get_opcodes()
    for k, a, b, c, d in ops:
        if k in ('delete', 'replace'):
            for r in rows[a:b]: gone.setdefault(r[0], []).append(r)
    own = lambda r: [r[1][cut(r[1], bib):]] if r[1] != r[0] and not bib else []
    for k, a, b, c, d in ops:
        if k == 'equal':
            for r in rows[a:b]: out += r[2] + [r[1]]
            continue
        for j in range(c, d):
            if B[j].strip() and gone.get(B[j]): r = gone[B[j]].pop(0); out += r[2] + [r[1]]; continue          # a line that was moved takes its comments along
            if k == 'replace' and b - a == d - c:          # a line that was changed keeps them
                r = rows[a + j - c]
                if r in gone.get(r[0], []): out += r[2] + own(r); gone[r[0]].remove(r)
            elif k == 'replace' and j == c:
                for r in rows[a:b]:
                    if r in gone.get(r[0], []) and r[0] not in B[c:d]: out += r[2] + own(r); gone[r[0]].remove(r)
            out.append(B[j])
    r = '\n'.join(out + wait)
    if export(r, keep, R, bib) != theirs: raise Stop('the comments could not be put back on their lines')
    return r


def blank(t):
    """Is this the empty project that Overleaf makes? Only the commands of its template, no text"""
    t = '\n'.join(bare(l) for l in t.split('\n'))
    return not re.sub(r'\\(?:documentclass|usepackage)\s*(?:\[[^\]]*\])?\s*\{[^}]*\}|\\(?:title|author|date)\s*\{(?:[^{}]|\{[^{}]*\})*\}|\\(?:begin|end)\{document\}|\\maketitle|\\section\{Introduction\}', '', t).strip()


# ---- one paper
class Joined(latex.Paper):
    def __init__(s, p, x):
        super().__init__(p, x); s.address = (x.get('overleaf') or '').strip(); s.home = p.q('overleaf', s.key); s.clone = os.path.join(s.home, 'clone'); s.R = rule(p)
        if s.address.startswith('-') or re.match(r'\w+://[^/@\s]*:[^/@\s]*@', s.address): raise Stop('the address of the Overleaf project contains a password or token: take it out, git asks for it once and the credential helper keeps it (docs/DRAFTS.md)')
    def state(s): return util.load(os.path.join(s.home, 'state.json'), {})
    def store(s, x): util.save(os.path.join(s.home, 'state.json'), x)
    def branch(s): return git(s.clone, 'symbolic-ref', '--short', 'HEAD').decode().strip()

    def there(s):
        """(commit, {path: content}) on Overleaf now"""
        b = s.branch(); git(s.clone, 'fetch', '-q', 'origin', f'+refs/heads/{b}:refs/remotes/origin/{b}'); v = git(s.clone, 'rev-parse', f'refs/remotes/origin/{b}').decode().strip()
        t = tarfile.open(fileobj=io.BytesIO(git(s.clone, 'archive', '--format=tar', v))); return v, {m.name: t.extractfile(m).read() for m in t if m.isfile()}
    def known(s, f): return f.lower().endswith(KNOWN) and not any(x.startswith('.') or x in ('', '..') for x in f.split('/'))
    def base(s): b = os.path.join(s.home, 'base'); return {os.path.relpath(os.path.join(d, f), b): raw(os.path.join(d, f)) for d, _, F in os.walk(b) for f in F}
    def setbase(s, F):
        new = os.path.join(s.home, 'base.new'); shutil.rmtree(new, ignore_errors=True); os.makedirs(new)
        for f, x in F.items(): put(os.path.join(new, f), x)
        shutil.rmtree(os.path.join(s.home, 'base'), ignore_errors=True); os.replace(new, os.path.join(s.home, 'base'))
    def out(s, f, x, keep): return export(x.decode(), keep, s.R, f.endswith('.bib')).encode() if f.endswith(TEXT) else x          # a file as it goes to Overleaf

    def outgoing(s, F, keep):
        out = {}; no = []
        for f, x in F.items():
            x = out[f] = s.out(f, x, keep); n = clean.paper(s.p, f)
            if f.endswith('.pdf'):
                with tempfile.NamedTemporaryFile(suffix='.pdf') as t:
                    t.write(x); t.flush(); text = latex.pdftext(t.name)
                    if text is None: raise Stop(f'{f} cannot be read, so it cannot be tested for personal data (pdftotext, poppler)')
                    n += clean.paper(s.p, text + util.sh(['pdfinfo', t.name])[1])
            if f.endswith(PICTURE): n += ['a path'] if re.search(rb'/Users/|/home/\w', x) else []
            elif f.endswith(STYLE): n += [w for w in clean.paper(s.p, x.decode(errors='replace')) if '@' not in w]          # published style files name their authors
            elif f.endswith('.bib'): n += latex.shown(s.p, f, x.decode())[1]
            else: n += clean.paper(s.p, x.decode(errors='replace'))
            no += [f'{f}: {w}' for w in n]
        if no: raise Stop('not sent, it contains personal data: ' + '; '.join(no)[:300] + '. What may stand there is named in private.allowed')
        return out

    def alone(s, F):
        """Compiles from these files alone, in an empty folder, and gives the same text as with all files?"""
        t = os.path.join(s.dir, 'out'); shutil.rmtree(t, ignore_errors=True)
        for f, x in F.items(): put(os.path.join(t, f), x)
        ok, why = latex.make(s.p, t, s.main); pdf = s.main[:-4] + '.pdf'
        if not ok: raise Stop('does not compile from the files that would be sent (more files: latex.more): ' + why)
        if not latex.same(os.path.join(t, pdf), os.path.join(s.dir, 'try', pdf)): raise Stop('the PDF made from the files that would be sent has another text than the one made in the folder of the paper (more files: latex.more)')

    def push(s, v, there, F, drop=()):
        """One commit on top of what is there now; git refuses it if somebody was faster"""
        n, m = re.match(r'(.*?)\s*<(.*)>', s.p['overleaf.author']).groups(); b = s.branch(); who = {f'GIT_{w}_{k}': x for w in ('AUTHOR', 'COMMITTER') for k, x in (('NAME', n), ('EMAIL', m), ('DATE', f'{int(time.time())} +0000'))}
        with tempfile.TemporaryDirectory(dir=s.home) as t:
            i = {'GIT_INDEX_FILE': os.path.join(t, 'index')}; git(s.clone, 'read-tree', v, more=i)
            for f, x in F.items():
                if there.get(f) != x: h = git(s.clone, 'hash-object', '-w', '--stdin', data=x).decode().strip(); git(s.clone, 'update-index', '--add', '--cacheinfo', f'100644,{h},{f}', more=i)
            if drop: git(s.clone, 'update-index', '-z', '--index-info', data=b''.join(b'0 ' + b'0' * 40 + b'\t' + f.encode() + b'\0' for f in drop), more=i)
            c = git(s.clone, 'commit-tree', git(s.clone, 'write-tree', more=i).decode().strip(), '-p', v, '-m', s.p['overleaf.message'], more=who).decode().strip()
        git(s.clone, 'push', '-q', 'origin', f'{c}:refs/heads/{b}'); w, now = s.there()
        if w == c and any(now.get(f) != x for f, x in F.items()): raise Stop('what Overleaf has now differs from what was sent')
        return c

    # ---- the first time
    def join(s, dry=False):
        if s.state(): return 'is joined already'
        if not s.address: raise Stop(f'no address: overleaf = "https://git.overleaf.com/<project id>" in the block of {s.x["key"]} in agraph.toml')
        if s.address.startswith('http') and not git(None, 'config', '--get-all', 'credential.helper', ok=False).strip(): raise Stop('git has no credential helper, so it could not keep the login: docs/DRAFTS.md, section Overleaf')
        if latex.cannot(s.p): raise Stop(latex.cannot(s.p))
        if os.path.isdir(s.clone) and git(s.clone, 'config', 'remote.origin.url', ok=False).decode().strip() != s.address: os.replace(s.clone, keepname(s.home, s.clone))          # the address was corrected
        if not os.path.isdir(s.clone):
            os.makedirs(s.home, exist_ok=True); new = s.clone + '.new'; shutil.rmtree(new, ignore_errors=True)
            git(None, 'clone', '-q', '--bare', '--', s.address, new, ask=sys.stdin.isatty()); os.replace(new, s.clone)
        v, there = s.there(); mine = s.ours(); T = {f: x for f, x in there.items() if s.known(f)}
        if not mine:          # the paper exists only on Overleaf
            if s.main not in T: raise Stop(f'{s.main} is neither here nor on Overleaf: draft in agraph.toml names the PDF of the main file')
            taken = [f for f in T if s.disk(f) not in (None, T[f])]
            if taken: raise Stop('other files of the same name are here: ' + ', '.join(taken)[:200])
            if dry: return f'would take {len(T)} files from Overleaf'
            os.makedirs(s.root, exist_ok=True); s.take(T, {f: x for f in T for x in [s.disk(f)] if x is not None}); s.setbase(T); s.begin(v, comm(T, s.R), []); return f'{len(T)} files taken from Overleaf' + s.rest(there)
        first = set(there) <= {s.main, 'main.tex'} and all(blank(x.decode(errors='replace')) for x in there.values()); out = s.outgoing(mine, set())
        if not first:
            other = [f for f in T if f in out and out[f] != T[f] or f not in out and s.disk(f) not in (None, T[f])]
            if other: raise Stop('Overleaf already has a paper, and these files differ from the ones here: ' + ', '.join(sorted(other))[:300] + '. Nothing was changed. Make them the same on one side, then join again')
        ok, why = s.works({})
        if not ok: raise Stop('the files here do not compile: ' + why)
        s.alone(out)
        if dry: return f"would send {', '.join(sorted(f for f in out if there.get(f) != out[f])) or 'nothing'}" + ('' if first else f"; would take {', '.join(sorted(f for f in T if s.disk(f) is None)) or 'nothing'}")
        if not s.p['overleaf.send']: raise Stop('overleaf.send is off: the files that would be sent are in ' + s.p.rel(os.path.join(s.dir, 'out')))
        c = s.push(v, there, out, [f for f in there if f not in out] if first else []) if any(there.get(f) != x for f, x in out.items()) else v; more = {} if first else {f: x for f, x in T.items() if f not in out}
        s.take(more, {f: x for f in more for x in [s.disk(f)] if x is not None}); s.setbase({**more, **mine}); s.begin(c, comm(more, s.R), sorted(out)); return f'joined, {sum(there.get(f) != x for f, x in out.items())} files sent' + (f', {len(more)} files of Overleaf are here too' if more else '') + s.rest(there)
    def begin(s, c, keep, sent): s.store(dict(commit=c, keep=sorted(keep), sent=sent, time=time.time(), address=s.address))
    def rest(s, there): o = sorted(f for f in there if not s.known(f)); return f"; left on Overleaf only: {', '.join(o)[:200]}" if o else ''

    # ---- one round
    def round(s, resolved=False, dry=False):
        S = s.state()
        if not S: raise Stop(f"not joined yet: agraph overleaf join {s.x['key']}")
        if S['address'] != s.address: raise Stop('the address in agraph.toml is not the project this paper was joined with')
        R = s.R; bib = lambda f: f.endswith('.bib'); x0 = s.base(); keep = set(S['keep']); v, there = s.there(); mine = s.ours(); new = dict(mine); lifted = dict(x0); bad = {}; both = {}; lost = []
        if not mine: raise Stop(f'{s.main} is no longer here')
        if v != S['commit']:
            for f, r in there.items():
                if f.endswith(TEXT) and s.known(f): keep |= comments(r.decode(), R, bib(f)) - (comments(x0[f].decode(), R, bib(f)) if f in x0 else set())
            for f, r in there.items():
                if f not in x0:          # new on Overleaf
                    if not s.known(f) or f in S['sent']: continue
                    h = s.disk(f)
                    if h is not None and s.out(f, h, keep) != r: both[f] = r; bad[f] = merge(s.p, h, b'', r, 'Overleaf')[0] if f.endswith(TEXT) else r
                    else: lifted[f] = r if h is None else h; new[f] = lifted[f]; mine.update({f: h} if h is not None else {})
                    continue
                o = x0[f]
                if r == s.out(f, o, set(S['keep'])): continue
                n = lift(o.decode(), r.decode(), keep, R, bib(f)).encode() if f.endswith(TEXT) else r; lifted[f] = n; h = mine.get(f); h = s.disk(f) if h is None else h; h = o if h is None else h
                m, k = merge(s.p, h, o, n, 'Overleaf') if f.endswith(TEXT) else (n, 0) if h in (o, n) else (n, 1)
                if k: bad[f] = m; both[f] = n
                else: new[f] = m; mine.setdefault(f, h)
            lost = [f for f in x0 if f not in there and f in mine]
            for f in x0:
                if f not in there: lifted.pop(f, None)
        fix = os.path.join(s.home, 'conflict'); was = fix + '.here'; then = fix + '.there'; made = fix + '.made'          # conflict/ is put right by hand; the others: the text here, on Overleaf, and what stood in conflict/ first
        def lay(f, x, h, r): [put(os.path.join(d, f), y) for d, y in ((was, h), (then, r), (made, x), (fix, x))]
        def worked(f): a, b = os.path.join(fix, f), os.path.join(made, f); return os.path.isfile(a) and os.path.isfile(b) and raw(a) != raw(b)
        if resolved:
            if not bad: return 'there is no conflict'
            for f in list(bad):
                if not os.path.isfile(os.path.join(fix, f)) or not os.path.isfile(os.path.join(then, f)): continue
                r = raw(os.path.join(fix, f)); h = s.disk(f) or b''; h0 = raw(os.path.join(was, f))
                if f.endswith(TEXT) and MARK.search(r.decode()): raise Stop(f'{f} in conflict/ still contains marks')
                if f.endswith(TEXT):
                    m, k = merge(s.p, h, h0, r); k2 = 0
                    if not k: m, k2 = merge(s.p, m, raw(os.path.join(then, f)), both[f], 'Overleaf')
                else: m, k, k2 = r, h != h0, both[f] != raw(os.path.join(then, f))
                if k or k2:
                    if f.endswith(TEXT): lay(f, m, h, raw(os.path.join(then, f)) if k else both[f])
                    else: os.replace(os.path.join(fix, f), keepname(s.home, f)); lay(f, both[f], h, both[f])
                    raise Stop(f"CONFLICT: {f} has been changed again {'here' if k else 'on Overleaf'}: {s.p.rel(fix)}/{f} contains both versions again, put it right and repeat")
                new[f] = m; mine.setdefault(f, h); lifted[f] = both[f]; bad.pop(f)
        if bad:
            for f, x in bad.items():
                if not dry and not worked(f): lay(f, x, s.disk(f) or b'', both[f])          # what somebody has begun to put right is never written over
            raise Stop(f"CONFLICT: changed in the same place here and on Overleaf: {', '.join(sorted(bad))}. Nothing was changed. The text with both versions is in {s.p.rel(fix)}/: put it right there, then agraph overleaf resolved {s.x['key']}")
        if lost: raise Stop('CONFLICT: removed on Overleaf, but the paper here still reads it: ' + ', '.join(lost))
        changed = {f: x for f, x in new.items() if mine.get(f) != x}
        if not changed and v == S['commit'] and all(x0.get(f) == x for f, x in mine.items()): return 'no change'
        ok, why = s.works(changed)
        if not ok: raise Stop('the change made on Overleaf does not compile, it was not taken over: ' + why if changed and s.works({})[0] else 'WAIT the files here do not compile at the moment: ' + why)
        if dry: return f"would take over from Overleaf: {', '.join(sorted(changed)) or 'nothing'}; would send: {', '.join(sorted(f for f, x in {**mine, **changed}.items() if there.get(f) != s.out(f, x, keep))) or 'nothing'}"
        done = s.take(changed, {f: mine[f] for f in changed if f in mine})
        if v != S['commit']:
            s.setbase(lifted); S = dict(S, commit=v, keep=sorted(keep), time=time.time()); s.store(S)
            for d in (fix, was, then, made): os.path.isdir(d) and os.replace(d, keepname(s.home, d))
        full = s.ours(); told = f"taken over from Overleaf: {', '.join(done)}" if done else ''
        if any(f in full and full[f] != x for f, x in changed.items()): raise Stop('WAIT files are being changed here; the next round tries again')
        out = s.outgoing(full, keep); drop = [f for f in S['sent'] if f in there and f not in out and f in lifted and there[f] == s.out(f, lifted[f], keep)]          # no longer read by the paper, and not touched on Overleaf
        if all(there.get(f) == x for f, x in out.items()) and not drop: s.setbase({**{f: x for f, x in lifted.items() if f in there}, **full}); return told or 'no change'
        if not s.p['overleaf.send']: return (told + '; ' if told else '') + 'not sent, overleaf.send is off'
        if any(mine.get(f, new.get(f)) != x for f, x in full.items() if f not in changed):          # written since the compile above
            ok, why = s.works({})
            if not ok: raise Stop('WAIT the files here do not compile at the moment: ' + why)
        s.alone(out); c = s.push(v, there, out, drop); s.setbase({**{f: x for f, x in lifted.items() if f in there and f not in out and f not in drop}, **full}); s.store(dict(S, commit=c, keep=sorted(keep), sent=sorted(set(S['sent']) - set(drop) | set(out)), time=time.time()))
        return (told + '; ' if told else '') + f"sent: {', '.join(sorted(f for f, x in out.items() if there.get(f) != x))}" + (f"; no longer used, taken out there: {', '.join(drop)}" if drop else '')


def comm(F, R): return {c for f, x in F.items() if f.endswith(TEXT) for c in comments(x.decode(), R, f.endswith('.bib'))}


def keepname(home, d):          # old texts of a conflict are kept
    n = os.path.join(home, 'before', f'{util.stamp()}_{time.time_ns() % 10**9}_{os.path.basename(d)}'); os.makedirs(os.path.dirname(n), exist_ok=True); return n


# ---- for the loop, the page and the command
def joined(s): return bool((s.x.get('overleaf') or '').strip()) and os.path.exists(s.p.q('overleaf', s.key, 'state.json'))
def last(s): return util.load(s.p.q('overleaf', s.key, 'last.json'), {})


def sync(s, say=lambda t: None, what='round', **k):
    """One round of a paper; what came of it is kept for the page and the alerts. Returns (0 or 1, text)"""
    p = s.p; t0 = time.time(); r = last(s); f = p.q('overleaf', s.key, 'last.json')
    with util.lock(p.q('draft.lock')):
        try: text = getattr(Joined(p, s.x), what)(**k); why = text if 'not sent' in text else ''; rc = 0
        except (Stop, UnicodeDecodeError, OSError, tarfile.TarError) as e: why = text = clean.clean(p, str(e) if isinstance(e, Stop) else repr(e))[:600]; rc = 1
    if not k.get('dry'): util.save(f, dict(ok=t0 if not why else r.get('ok', 0), at=time.time(), why=why, since=(r.get('since') if r.get('why') else None) or t0 if why else None))
    if rc or text != 'no change': say(f"Overleaf, {s.x['title']}: {text[:300]}")
    return rc, text


def turn(p, say=lambda t: None):
    for s in latex.papers(p):
        if joined(s) and time.time() - last(s).get('at', 0) >= p['overleaf.every_minutes'] * 60 - 5: sync(s, say)


def alerts(p):
    out = {}
    for s in latex.papers(p):
        r = last(s); w = r.get('why', '')
        if w and 'overleaf.send is off' not in w and (s.x.get('overleaf') or '').strip() and (not w.startswith('WAIT') or time.time() - (r.get('since') or 0) > WAIT): out['OVERLEAF ' + s.x['key']] = f"OVERLEAF {s.x['title']}: {w.removeprefix('WAIT ')}"
    return out


def command(p, a):
    use = 'usage: agraph overleaf join <paper> | sync [<paper>] | dry <paper> | resolved <paper>     (docs/DRAFTS.md)'
    if not a or a[0] not in ('join', 'sync', 'dry', 'resolved') or len(a) > 2 or a[0] != 'sync' and len(a) != 2: return 1, use
    P = [x for x in p.papers if (x.get('overleaf') or '').strip() and (len(a) < 2 or a[1].lower() == x['key'].lower())]
    if not P: return 1, 'no paper with an address of Overleaf (overleaf = "..." in its [[paper]] block)' + (f': {a[1]}' if len(a) > 1 else '')
    out = []; rc = 0
    for x in P:
        s = latex.Paper(p, x); first = a[0] == 'join' or a[0] == 'dry' and not joined(s)
        c, t = sync(s, what='join' if first else 'round', **({'dry': True} if a[0] == 'dry' else {'resolved': True} if a[0] == 'resolved' else {})); rc = max(rc, c); out.append(f"{x['title']}: {t}")
    return rc, '\n'.join(out)
