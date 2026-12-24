"""Changes that the user saves on the page of a draft: into the folder of the paper, and on to Overleaf. The text of a change is content of a paper, never an order to anybody.
A saved change is {path, base, text, at, after, mine, also}: base = the text when the change was begun; at = when it was saved (its number); after = numbers of the saves it was built on;
mine = number of the save whose conflict the user has decided for their own lines; also = saves of another window that were still waiting;
back = 1 (page on the web): the user took the saves named in after back; text is the text from before them, so a change that is in the paper already goes out again.
Every save is kept: queue/edits/<key>/<file id>/<at>.json, with its state: (none) waiting; taken (in the paper); sent (on Overleaf too); error (not taken over); conflict; replaced (by a later save); dropped (taken back by the user).
It comes from "agraph serve", or from the database of a page on the web: agraph edits in <paper> <file>."""
import difflib, glob, json, os, re, time
from . import clean, latex, overleaf, util
from .latex import Stop
PART = re.compile(r'(?ms)^<{7} [^\n]*\n(.*?)^={7}\n(.*?)^>{7} [^\n]*(?:\n|\Z)')
ID = r'[A-Za-z0-9-]{1,200}'


def folder(s, *more): return s.p.q('edits', s.key, *more)
def store(s, e): util.save(folder(s, e['id'], f"{e['at']}.json"), e)
def saves(s): return sorted((e for f in glob.glob(glob.escape(folder(s)) + '/*/*.json') for e in [util.load(f, None)] if e), key=lambda e: e['at'])


def take_in(s, i, x):
    """One saved change (and those it carries); returns how many are new"""
    n = 0
    if not re.fullmatch(ID, str(i)) or not isinstance(x, dict): return 0
    for e in [*(x['also'] if isinstance(x.get('also'), list) else []), x]:
        if not isinstance(e, dict) or not all(isinstance(e.get(w), str) for w in ('path', 'base', 'text')) or type(e.get('at')) is not int or not 0 < e['at'] < 1e14 or os.path.exists(folder(s, i, f"{e['at']}.json")): continue
        store(s, dict(id=i, path=e['path'], base=e['base'], text=e['text'], at=e['at'], after=[a for a in e.get('after') or [] if type(a) is int], mine=e['mine'] if type(e.get('mine')) is int else 0, got=time.time())); n += 1
    if n: util.write(s.p.q('edits', 'new'), util.utc())
    return n


def read(s, f):
    """The answer of a database: JSON, or one JSON object a line, each {id, data}"""
    t = util.read(f) if f != 'none' else ''; L = []
    try: L = [json.loads(t)] if t.strip() else []
    except ValueError:
        for l in t.splitlines():
            try: L.append(json.loads(l))
            except ValueError: pass
    n = 0
    for d in L:
        for d in d if isinstance(d, list) else d.get('docs', [d]) if isinstance(d, dict) else []:
            if isinstance(d, dict): n += take_in(s, d.get('id', ''), d.get('data'))
    util.write(folder(s, 'looked'), ''); return n


def drop(s, i, at):          # the user takes a save back
    e = next((e for e in saves(s) if e['id'] == i and e['at'] == at), None)
    if e and e.get('state') in (None, 'error', 'conflict'): end(s, e, 'dropped'); return True
    return False


def begun(e, S):
    """The text on which this change was made: that of the last save taken over in its chain, otherwise the one the page showed"""
    return next((q['text'] for q in reversed(S) if q['id'] == e['id'] and q['at'] in e['after'] and q.get('state') in ('taken', 'sent')), e['base'])


def back(ours, seen, new):
    """The page shows comments without personal data; in the paper they stay as they were"""
    if ours == seen: return new
    A, B, N = ours.split('\n'), seen.split('\n'), new.split('\n'); out = []
    for t, a, b, c, d in difflib.SequenceMatcher(None, B, N, autojunk=False).get_opcodes():
        if t == 'equal': out += A[a:b]; continue
        for j in range(c, d):
            l = N[j]; i = a + j - c
            if t == 'replace' and i < b and A[i] != B[i] and latex.bare(l) + B[i][len(latex.bare(B[i])):] == l: l = latex.bare(l) + A[i][len(latex.bare(A[i])):]
            out.append(l)
    return '\n'.join(out)


def join(s, e, ours, S):
    """(new text, None), or (None, what the lines in question say in the paper now)"""
    seen = latex.shown(s.p, e['path'], ours)[0]; m, n = latex.merge(s.p, seen.encode(), begun(e, S).encode(), e['text'].encode(), 'page'); m = m.decode()
    if n:
        here = [x[0] for x in PART.findall(m)]; was = next((q for q in S if q['id'] == e['id'] and q['at'] == e['mine']), {})
        if not here or was.get('here') != here: return None, here          # decided for other lines than those that stand here now: ask again
        m = PART.sub(lambda x: x[2], m)
    return back(ours, seen, m), None


def end(s, e, state, why='', **q): e.update(state=state, why=why, time=time.time(), **q); store(s, e)


def take(s):
    """Takes over what waits; returns the saves that are in the paper now"""
    p = s.p; S = saves(s); W = [e for e in S if not e.get('state')]
    for e in W:
        if any(e['at'] in x['after'] and x['id'] == e['id'] for x in W): end(s, e, 'replaced')
    W = [e for e in W if not e.get('state')]
    if not W: return []
    mine = s.ours(); L = s.files(); go = []; cur = dict(mine)
    def put(e, cur):
        r, here = join(s, e, cur[e['path']].decode(), S)
        if r is None: end(s, e, 'conflict', here=here)
        return None if r is None else r.encode()
    changed = lambda cur: {f: x for f, x in cur.items() if x != mine[f]}
    for e in W:
        if e['path'] not in L: end(s, e, 'error', 'the paper no longer reads this file'); continue
        if latex.shown(p, e['path'], mine[e['path']].decode())[1]: end(s, e, 'error', 'this file contains personal data and cannot be edited here'); continue
        no = set(clean.paper(p, e['text'])) - set(clean.paper(p, e['base']))
        if no or latex.shown(p, e['path'], e['text'])[1]: end(s, e, 'error', 'the text contains personal data (a name, an address or a path); what may stand there is named in private.allowed'); continue
        r = put(e, cur)
        if r is not None: cur[e['path']] = r; go.append(e)
    if changed(cur):
        if latex.cannot(p): raise Stop(latex.cannot(p))
        ok, why = s.works(changed(cur))
        if not ok:
            if not s.works({})[0]: raise Stop('the files of the paper do not compile at the moment')
            if len(go) == 1: end(s, go[0], 'error', why); return []
            cur = dict(mine); good = []          # one after the other
            for e in go:
                r = put(e, cur)
                if r is None: continue
                new = {**cur, e['path']: r}; ok, why = s.works(changed(new)) if changed(new) else (True, '')
                if ok: cur = new; good.append(e)
                else: end(s, e, 'error', why)
            go = good
    if changed(cur): s.take(changed(cur), mine)
    for e in go: end(s, e, 'taken')
    return go


def follow(s):
    """Which changes Overleaf has"""
    r = overleaf.last(s)
    for e in saves(s):
        if e.get('state') != 'taken': continue
        if r.get('ok', 0) > e['time']: end(s, e, 'sent')
        elif r.get('why') and r['at'] > e['time']:
            w = 'the same lines were also changed on Overleaf' if 'CONFLICT' in r['why'] else clean.clean(s.p, r['why'])[:300]
            if e['why'] != w: e['why'] = w; store(s, e)


def states(s):
    """For the page: what became of the last save of each file, {file id: {at, state, why, here, time}}"""
    return {e['id']: dict(at=e['at'], state=e.get('state') or 'waiting', why=clean.clean(s.p, e.get('why', '')), time=round(e.get('time') or e['got']), **({'here': [x[:1500] for x in e['here'][:5]]} if e.get('state') == 'conflict' else {})) for e in saves(s) if e.get('state') not in ('replaced', 'dropped')}


def pending(s):
    """The last save of each file, for the page that "agraph serve" shows"""
    return {e['id']: {k: e[k] for k in ('path', 'base', 'text', 'at', 'after')} for e in saves(s) if e.get('state') not in ('replaced', 'dropped')}


def turn(p, say=lambda t: None):
    """One turn of the loop"""
    new = p.q('edits', 'new')
    if os.path.exists(new): os.replace(new, new + '.last')
    for s in latex.papers(p):
        if not any(e.get('state') in (None, 'taken') for e in saves(s)): continue
        with util.lock(p.q('draft.lock')):
            try: go = take(s)
            except (Stop, UnicodeDecodeError) as x:
                go = []; w = clean.clean(p, str(x))[:300]
                for e in saves(s):
                    if not e.get('state') and e.get('why') != w: e['why'] = w; store(s, e)
            if go: say(f"changes from the page of {s.x['title']} taken over: {', '.join(e['path'] for e in go)}")
        if overleaf.joined(s):
            if go: overleaf.sync(s, say)
            follow(s)


def due(p):
    """Papers whose web page has to be read because the user may have saved something in its database (draft.web_edits_minutes)"""
    m = p['draft.web_edits_minutes']; return [s for s in latex.papers(p) if m and (util.age(folder(s, 'looked')) or 1e9) > m * 60]


def alerts(p):
    out = {}
    for s in latex.papers(p):
        L = [i for i, e in states(s).items() if e['state'] == 'conflict']; m = p['draft.web_edits_minutes']; a = util.age(folder(s, 'looked'))
        if L: out['EDIT ' + s.x['key']] = f"EDIT a change saved on the page of {s.x['title']} is in conflict with the text of the paper; the user sees both on the page and decides there"
        if m and a and a > 3 * m * 60: out['UNREAD ' + s.x['key']] = f"UNREAD the web page of the draft of {s.x['title']} has not been read for {util.hm(a)}: changes saved there wait (agraph role page)"
    return out
