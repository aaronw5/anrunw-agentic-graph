"""Is every agent of the table at work or waiting for something real? Only reads; stops nothing. Output: queue/agents.txt and agents.json.
WORKS    in the middle of a turn, with a sign of life within checks.silent_minutes
WAITS    has ended its turn, and a live wait loop or a helper at work will start it again
STALLED  has ended its turn and nothing will start it again, or silent for too long in the middle of a turn
JOBS_ENDED its only wait loops name jobs that have all ended: they may never fire
LIMIT    stopped by a usage limit (all agents at once: a normal case, see "agraph notify")
STOPPED  interrupted by the user
ENDED    has sent its final report: start the successor or take the row out
ORPHAN   wait loop of an agent that is no longer in the table
UNKNOWN  in the table, but its program shows nothing and it has not reported itself
FULL     (added) context above context.share per cent: it is asked to hand over (handover.py)
What a program does not say about its agents is None in agents.json and "unknown" in the text."""
import glob, re, time
from . import adapters, util
from .agent_list import AgentList
ORDER = ['LIMIT', 'STOPPED', 'STALLED', 'JOBS_ENDED', 'ENDED', 'ORPHAN', 'UNKNOWN', 'WAITS', 'WORKS']; BAD = ('STALLED', 'JOBS_ENDED', 'ENDED', 'STOPPED', 'LIMIT', 'UNKNOWN')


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
    from . import handover, remind
    from .jobqueue import items
    now = now or time.time(); S = AgentList(p); F = S.facts; jobs = util.load(p.q('state.json'), {}); table = p.table(); share = p['context.share']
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
        elif f['final']: s = 'ENDED'
        elif f['last'] == 'interrupted': s = 'STOPPED' if q > 60 else 'WORKS'
        elif f['last'] == 'end': s = 'WAITS' if live or kids else 'JOBS_ENDED' if own else 'STALLED' if q > 300 else 'WORKS'
        elif f['last'] == '': s = 'WAITS' if live or kids else 'UNKNOWN'
        else: s = 'WAITS' if live and S.by[i].name == 'files' else 'WORKS' if q < silent_for(i) else 'STALLED'
        return dict(id=i, low=bool(f['level'] and S.by[i].deepest and f['level'] >= S.by[i].deepest), state=s, context=f['full'], silent=None if quiet(i) is None else round(q / 60), summaries=f['summaries'], level=f['level'], program=S.by[i].title if S.by[i].name != 'files' else 'reports itself', loops=[dict(id=w['id'], age=round(w['age'] / 60), jobs=w['jobs']) for w in own], helpers=kids)

    rows, out = [], []
    for r in table:
        if r['id'] not in F: x = dict(id=r['id'], state='UNKNOWN', context=None, silent=None, summaries=None, level=None, program='', loops=[], helpers=[])
        else: x = state(r['id'])
        rows.append(dict(x, name=r['name'], file=r['file'])); w, over = handover.waits(p, r['id'])
        if w and not over and x['state'] in ('UNKNOWN', 'ENDED', 'STALLED'): rows[-1].update(state='WAITS', later=w); out.append(('WAITS', r['name'], r['id'], f'its next agent starts after {w}')); continue
        if r['id'] not in F: out.append(('UNKNOWN', r['name'], r['id'], f"nothing is known of it: is the id right? If it has not been started: agraph prompt \"{r['name']}\"")); continue
        w = ', '.join(f"{l['id']} for {util.hm(l['age'] * 60)}" + (' on ' + ' '.join(l['jobs'][:4]) if l['jobs'] else '') for l in x['loops']) or 'none'
        out.append((x['state'], r['name'], r['id'], f"{'FULL ' if (x['context'] or 0) > share else ''}context {percent(x['context'])}, silent {util.hm(None if x['silent'] is None else x['silent'] * 60)}" + ('' if x['summaries'] is None else f", summarized {x['summaries']} times") + f", wait loops: {w}" + (f", helpers {len(x['helpers'])}" if x['helpers'] else '') + (f", level {x['level']}" if low(rows[-1]) else '')))
    orphans = [w for w in loops if w['agent'] and w['agent'] != 'main' and w['agent'] not in ids and w['age'] > 3600 and S.parent(w['agent']) not in ids]
    for w in orphans: out.append(('ORPHAN', 'not in the table', w['agent'], f"task {w['id']}, running {util.hm(w['age'])}: stop it if this agent has finished"))
    for i in S.agents():          # helpers, reviewers and whatever else nobody wrote into the table
        if i in ids or F[i]['final'] or not (busy(i) or any(w['agent'] == i for w in loops)): continue
        x = state(i)
        if x['state'] == 'WORKS' or x['loops']: rows.append(dict(x, name='', file='', what=S.told(i), above=S.above(i)))
    m = state('main') if 'main' in F else dict(state='', context=None, silent=None, summaries=None)
    talk = sorted({(i, to) for i in ['main'] + [x['id'] for x in rows] if i in F for to in F[i]['to'] if to != i and (to == 'main' or to in F)})
    stopped = [x for x in rows if x['state'] == 'LIMIT']; resets = max([F[x['id']]['resets'] or 0 for x in stopped] or [0]) or None
    limit = dict(n=len(stopped), since=min(F[x['id']]['limit'] or now for x in stopped), resets=resets) if stopped else None
    D = dict(time=now, main={k: m[k] for k in ('state', 'context', 'silent', 'summaries')}, talk=talk, agents=rows, jobs=jobs, orphans=len(orphans), limit=limit, blind=sorted(blind))
    until = (limit['resets'] or limit['since'] + 5 * 3600) + 60 if limit else 0          # wait loops end only then: a message during the limit would be lost
    if until > now: util.write(p.q('LIMIT'), str(int(until)))
    elif util.read(p.q('LIMIT')): util.write(p.q('LIMIT'), '')
    util.save(p.q('agents.json'), D); handover.notice(p, D, now); remind.look(p, D, F, now)
    L = [f"{util.utc(now)} {len(table)} agents, {sum((x['context'] or 0) > share for x in rows if x['name'])} above {share} %, {sum(o[0] in BAD for o in out)} to look at, {len(orphans)} left-over loops"]
    wide = max([22] + [len(o[1]) for o in out]); L += [f'{o[0]:8s} {o[1]:{wide}s} {o[2]} {o[3]}' for o in sorted(out, key=lambda o: ORDER.index(o[0]))]
    L += [f"MAIN     main session: {'FULL ' if (m['context'] or 0) > share else ''}context {percent(m['context'])}" + (' LIMIT' if m['state'] == 'LIMIT' else '')]
    return D, L


def low(x): return x.get('low')          # so far below the main session that it can start no helpers


def to_notify(p, D=None):
    """Whom to notify, in this order: operations, directors, the others; what to write to each."""
    D = D or look(p)[0]; table = {r['id']: (k, r) for k, r in enumerate(p.table())}; out = []
    for x in D['agents']:
        if x['state'] not in ('LIMIT', 'STOPPED', 'STALLED', 'JOBS_ENDED') or x['id'] not in table: continue
        k, r = table[x['id']]; first = {'operations': 0, 'director': 1}.get(p.kind(r), 2)
        ask = {'LIMIT': 'The usage limit is over.', 'STOPPED': 'You were interrupted.'}.get(x['state'], 'You ended your turn and nothing would have started you again.')
        out.append((first, k, dict(id=r['id'], name=r['name'], state=x['state'], text=f"{ask} Read {r['file']}, check which of your waits still run, and go on.")))
    return [o[2] for o in sorted(out, key=lambda o: o[:2])]


def notify(p, D=None, only=None):
    """Notifies those whose program lets a script do it. -> [(row of to_notify(), done, how)]"""
    out = []
    for x in to_notify(p, D):
        if only and x['state'] not in only: continue
        a = adapters.of(p, x['id']); done, how = a.notify(x['id'], x['text']) if a.can_notify else (False, a.word('message')); out.append((x, done, how))
    return out
