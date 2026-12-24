"""Is every agent of the table at work or waiting for something real? Only reads; stops nothing. Output: queue/agents.txt and agents.json.
WORKS    in the middle of a turn, with a sign of life within checks.silent_minutes
WAITS    has ended its turn, and a live wait loop or a helper at work will wake it
STALLED  has ended its turn and nothing will wake it, or silent for too long in the middle of a turn
DEADWAIT its only wait loops name jobs that have all ended: they may never fire
LIMIT    stopped by a usage limit (all agents at once: a normal case, see "agraph wake")
STOPPED  interrupted by the user
ENDED    has handed back: start the successor or take the row out
ORPHAN   wait loop of an agent that is no longer in the table
UNKNOWN  in the table, but its program shows nothing and it has not reported itself
FULL     (added) context above context.share per cent: it is asked to hand over (handover.py)
What a program does not say about its agents is None in agents.json and "unknown" in the text."""
import glob, re, time
from . import adapters, util
from .crew import Crew
ORDER = ['LIMIT', 'STOPPED', 'STALLED', 'DEADWAIT', 'ENDED', 'ORPHAN', 'UNKNOWN', 'WAITS', 'WORKS']; BAD = ('STALLED', 'DEADWAIT', 'ENDED', 'STOPPED', 'LIMIT', 'UNKNOWN')


def percent(x): return 'unknown' if x is None else f'{x} %'


def waits(p):
    """Wait loops started with "agraph wait": each keeps a small file with what it waits for."""
    out = []
    for f in glob.glob(glob.escape(p.q('waits')) + '/*.json'):
        w = util.load(f, None); old = util.age(f)
        if w and old is not None and old < 90 and util.alive(w['pid']): out.append(w)
    from .wait import later
    return out + ([dict(w, pid='loop') for w in later(p).values() if w] if (util.age(p.q('alive')) or 1e9) < 1200 else [])          # waits the loop has taken over


def look(p, now=None):
    with util.lock(p.q('look.lock')): return seen(p, now)          # the loop, a hook and a command may look at the same moment


def seen(p, now=None):
    from . import handover
    from .jobqueue import items
    now = now or time.time(); S = Crew(p); F = S.facts; jobs = util.load(p.q('state.json'), {}); table = p.table(); share = p['context.share']
    for x in items(p)[0]: jobs.setdefault(x['name'], 'waiting')
    loops, blind = S.background(jobs); mine = waits(p); file = {r['id']: r['file'] for r in table}; ids = set(file)
    def silent_for(i): return p['checks.report_minutes' if S.by[i].name == 'files' else 'checks.silent_minutes'] * 60
    def quiet(i): t = F[i]['seen']; return max(0, now - t) if t else None
    def busy(i): return F[i]['last'] == 'open' and (quiet(i) or 0) < silent_for(i)

    def state(i):
        f = F[i]; q = quiet(i) or 0
        own = [dict(id=x['id'], age=x['age'], jobs=x['jobs']) for x in loops if x['agent'] == i]
        own += [dict(id=str(w['pid']), age=now - w['since'], jobs=w.get('jobs', [])) for w in mine if not own and (w['what'] == 'main' if i == 'main' else w.get('agent') and w['agent'] == file.get(i))]
        kids = [k for k in S.agents() if k != i and S.parent(k) == i and busy(k)]
        live = [w for w in own if not w['jobs'] or any(jobs.get(j) in ('waiting', 'submitted') for j in w['jobs'])]
        if f['last'] == 'limit': s = 'LIMIT'
        elif f['handed']: s = 'ENDED'
        elif f['last'] == 'interrupted': s = 'STOPPED' if q > 60 else 'WORKS'
        elif f['last'] == 'end': s = 'WAITS' if live or kids else 'DEADWAIT' if own else 'STALLED' if q > 300 else 'WORKS'
        elif f['last'] == '': s = 'WAITS' if live or kids else 'UNKNOWN'
        else: s = 'WAITS' if live and S.by[i].name == 'files' else 'WORKS' if q < silent_for(i) else 'STALLED'
        return dict(id=i, state=s, context=f['full'], silent=None if quiet(i) is None else round(q / 60), summaries=f['summaries'], level=f['level'], program=S.by[i].title if S.by[i].name != 'files' else 'reports itself', loops=[dict(id=w['id'], age=round(w['age'] / 60), jobs=w['jobs']) for w in own], helpers=kids)

    rows, out = [], []
    for r in table:
        if r['id'] not in F: x = dict(id=r['id'], state='UNKNOWN', context=None, silent=None, summaries=None, level=None, program='', loops=[], helpers=[])
        else: x = state(r['id'])
        rows.append(dict(x, name=r['name'], file=r['file'], top=p.top(r)))
        if r['id'] not in F: out.append(('UNKNOWN', r['name'], r['id'], f"nothing is known of it: is the id right? If it has not been started: agraph prompt \"{r['name']}\"")); continue
        w = ', '.join(f"{l['id']} for {util.hm(l['age'] * 60)}" + (' on ' + ' '.join(l['jobs'][:4]) if l['jobs'] else '') for l in x['loops']) or 'none'
        out.append((x['state'], r['name'], r['id'], f"{'FULL ' if (x['context'] or 0) > share else ''}context {percent(x['context'])}, silent {util.hm(None if x['silent'] is None else x['silent'] * 60)}" + ('' if x['summaries'] is None else f", summarized {x['summaries']} times") + f", wait loops: {w}" + (f", helpers {len(x['helpers'])}" if x['helpers'] else '') + (f", level {x['level']}" if low(rows[-1]) else '')))
    orphans = [w for w in loops if w['agent'] and w['agent'] != 'main' and w['agent'] not in ids and w['age'] > 3600 and S.parent(w['agent']) not in ids]
    for w in orphans: out.append(('ORPHAN', 'not in the table', w['agent'], f"task {w['id']}, running {util.hm(w['age'])}: stop it if this agent has finished"))
    for i in S.agents():          # helpers, reviewers and whatever else nobody wrote into the table
        if i in ids or F[i]['handed'] or not (busy(i) or any(w['agent'] == i for w in loops)): continue
        x = state(i)
        if x['state'] == 'WORKS' or x['loops']: rows.append(dict(x, name='', file='', top=False, what=S.told(i), above=S.above(i)))
    m = state('main') if 'main' in F else dict(state='', context=None, silent=None, summaries=None)
    talk = sorted({(i, to) for i in ['main'] + [x['id'] for x in rows] if i in F for to in F[i]['to'] if to != i and (to == 'main' or to in F)})
    stopped = [x for x in rows if x['state'] == 'LIMIT']; resets = max([F[x['id']]['resets'] or 0 for x in stopped] or [0]) or None
    limit = dict(n=len(stopped), since=min(F[x['id']]['limit'] or now for x in stopped), resets=resets) if stopped else None
    D = dict(time=now, main={k: m[k] for k in ('state', 'context', 'silent', 'summaries')}, talk=talk, agents=rows, jobs=jobs, orphans=len(orphans), limit=limit, blind=sorted(blind))
    until = (limit['resets'] or limit['since'] + 5 * 3600) + 60 if limit else 0          # wait loops keep a wake-up back until then: during the limit it would be lost
    if until > now: util.write(p.q('LIMIT'), str(int(until)))
    elif util.read(p.q('LIMIT')): util.write(p.q('LIMIT'), '')
    util.save(p.q('agents.json'), D); handover.notice(p, D, now)
    L = [f"{util.utc(now)} {len(table)} agents, {sum((x['context'] or 0) > share for x in rows if x['name'])} above {share} %, {sum(o[0] in BAD for o in out)} to look at, {len(orphans)} left-over loops"]
    L += [f'{o[0]:8s} {o[1]:22s} {o[2]} {o[3]}' for o in sorted(out, key=lambda o: ORDER.index(o[0]))]
    L += [f"MAIN     main session: {'FULL ' if (m['context'] or 0) > share else ''}context {percent(m['context'])}" + (' LIMIT' if m['state'] == 'LIMIT' else '')]
    return D, L


def low(x): return x.get('level') is not None and x['level'] > (1 if x.get('top') else 2)          # it stands too low: see restart/README.md, "Who starts whom"


def waking(p, D=None):
    """Whom to wake, in this order: operations, directors, the others; what to write to each."""
    D = D or look(p)[0]; table = {r['id']: (k, r) for k, r in enumerate(p.table())}; out = []
    for x in D['agents']:
        if x['state'] not in ('LIMIT', 'STOPPED', 'STALLED', 'DEADWAIT') or x['id'] not in table: continue
        k, r = table[x['id']]; first = {'operations': 0, 'director': 1}.get(p.kind(r), 2)
        ask = {'LIMIT': 'The usage limit is over.', 'STOPPED': 'You were interrupted.'}.get(x['state'], 'You ended your turn and nothing would have woken you.')
        out.append((first, k, dict(id=r['id'], name=r['name'], state=x['state'], text=f"{ask} Read {r['file']}, check which of your waits still run, and go on.")))
    return [o[2] for o in sorted(out, key=lambda o: o[:2])]


def wake(p, D=None, only=None):
    """Wakes those whose program lets a script do it. -> [(row of waking(), done, how)]"""
    out = []
    for x in waking(p, D):
        if only and x['state'] not in only: continue
        a = adapters.of(p, x['id']); done, how = a.wake(x['id'], x['text']) if a.can_wake else (False, a.word('message')); out.append((x, done, how))
    return out
