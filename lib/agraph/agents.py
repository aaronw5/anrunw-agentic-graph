"""Is every agent of the table at work or waiting for something real? Only reads; stops nothing. Output: queue/agents.txt and agents.json.
WORKS    in the middle of a turn, and its conversation has grown within checks.silent_minutes
WAITS    has ended its turn, and a live wait loop or a helper at work will wake it
STALLED  has ended its turn and nothing will wake it, or silent for too long in the middle of a turn
DEADWAIT its only wait loops name jobs that have all ended: they may never fire
LIMIT    stopped by a usage limit (all agents at once: a normal case, see "agraph wake")
STOPPED  interrupted by the user; only the main session can wake it
ENDED    has handed back: start the successor or take the row out
ORPHAN   wait loop of an agent that is no longer in the table
FULL     (added) context above context.share per cent: it is asked to hand over (handover.py)"""
import glob, os, re, sys, time
from . import util
from .config import AGENT
from .transcripts import Session
ORDER = ['LIMIT', 'STOPPED', 'STALLED', 'DEADWAIT', 'ENDED', 'ORPHAN', 'WAITS', 'WORKS']; BAD = ('STALLED', 'DEADWAIT', 'ENDED', 'STOPPED', 'LIMIT')


def elapsed(s):          # ps: [[dd-]hh:]mm:ss
    d, s = s.split('-') if '-' in s else (0, s); n = [int(x) for x in s.split(':')]; n = [0] * (3 - len(n)) + n
    return int(d) * 86400 + n[0] * 3600 + n[1] * 60 + n[2]


def shells(jobs):
    """Background commands of Claude Code that are alive: task id, age, jobs they name. Found from the list of processes, not from what an agent says."""
    out = []
    for l in util.sh(['ps', '-axww', '-o', 'pid,etime,command'])[1].splitlines():
        a = l.split(None, 2)
        if len(a) < 3 or not re.search(r'shell-snapshots/snapshot-\w+', a[2]): continue
        t = re.search(r'/tasks/(\w+)\.output', os.readlink(f'/proc/{a[0]}/fd/1') if os.path.exists(f'/proc/{a[0]}/fd/1') else util.sh(['lsof', '-a', '-p', a[0], '-d', '1', '-Fn'])[1])
        if not t: continue
        text = a[2] + ''.join(util.read(f) for f in re.findall(r'(/\S+\.sh)\b', a[2]) if 'snapshot' not in f)
        out.append(dict(id=t[1], age=elapsed(a[1]), jobs=[n for n in jobs if re.search(rf'(?<![\w-]){re.escape(n)}(?![\w-])', text)], agent=None))
    return out


def waits(p):
    """Wait loops started with "agraph wait": each keeps a small file with what it waits for."""
    out = []
    for f in glob.glob(glob.escape(p.q('waits')) + '/*.json'):
        w = util.load(f, None); old = util.age(f)
        if w and old is not None and old < 90 and util.alive(w['pid']): out.append(w)
    return out


def look(p, now=None):
    from . import handover
    now = now or time.time(); S = Session(p); jobs = util.load(p.q('state.json'), {}); table = p.table(); size = p['context.size']; share = p['context.share']; silent = p['checks.silent_minutes'] * 60
    from .jobqueue import items
    for x in items(p)[0]: jobs.setdefault(x['name'], 'waiting')
    loops = shells(jobs); known = {w['id'] for w in loops}; owner = {}; mine = waits(p)
    for i, a in S.facts.items():
        for t in known.intersection(a['tasks']): owner[t] = i
    byname = {r['file']: r['id'] for r in table if r['file']}
    def state(i, restart=''):
        a = S.facts[i]; quiet = S.silent(i); ctx = round(100 * a['context'] / size)
        own = [dict(id=x['id'], age=x['age'], jobs=x['jobs']) for x in loops if owner.get(x['id']) == i]
        own += [dict(id=str(w['pid']), age=now - w['since'], jobs=w.get('jobs', [])) for w in mine if w.get('agent') and byname.get(w['agent']) == i and not own]
        kids = [k for k in S.files if k != i and S.parent(k) == i and (S.silent(k) or 0) < silent and S.facts[k]['last'] == 'open']
        live = [w for w in own if not w['jobs'] or any(jobs.get(j) in ('waiting', 'submitted') for j in w['jobs'])]
        if a['last'] == 'limit': s = 'LIMIT'
        elif a['handed']: s = 'ENDED'
        elif a['last'] == 'interrupted': s = 'STOPPED' if quiet > 60 else 'WORKS'
        elif a['last'] == 'end': s = 'WAITS' if live or kids else 'DEADWAIT' if own else 'STALLED' if quiet > 300 else 'WORKS'
        else: s = 'WORKS' if quiet < silent else 'STALLED'
        return dict(id=i, state=s, context=ctx, silent=round(quiet / 60), summaries=a['summaries'], loops=[dict(id=w['id'], age=round(w['age'] / 60), jobs=w['jobs']) for w in own], helpers=kids)
    rows, out = [], []
    for r in table:
        if r['id'] not in S.files: out.append(('STALLED', r['name'], r['id'], f"no conversation found: start it from {r['file']}")); rows.append(dict(id=r['id'], name=r['name'], file=r['file'], state='STALLED', context=0, silent=None, summaries=0, loops=[], helpers=[])); continue
        x = dict(state(r['id']), name=r['name'], file=r['file']); rows.append(x)
        w = ', '.join(f"{l['id']} for {util.hm(l['age'] * 60)}" + (' on ' + ' '.join(l['jobs'][:4]) if l['jobs'] else '') for l in x['loops']) or 'none'
        out.append((x['state'], r['name'], r['id'], f"{'FULL ' if x['context'] > share else ''}context {x['context']} %, silent {util.hm(x['silent'] * 60)}, summarized {x['summaries']} times, wait loops: {w}" + (f", helpers {len(x['helpers'])}" if x['helpers'] else '')))
    ids = {r['id'] for r in table}; orphans = [(o, w) for w in loops for o in [owner.get(w['id'])] if o and o != 'main' and o not in ids and w['age'] > 3600 and S.parent(o) not in ids]
    for o, w in orphans: out.append(('ORPHAN', 'not in the table', o, f"task {w['id']}, running {util.hm(w['age'])}: stop it if this agent has finished"))
    for i in S.files:          # helpers, reviewers and whatever else nobody wrote into the table
        if i in ids or not ((S.silent(i) or 0) < silent or any(o == i for o in owner.values())): continue
        x = state(i)
        if x['state'] == 'WORKS' or x['loops']: rows.append(dict(x, name='', file=''))
    m = state('main') if 'main' in S.facts else dict(id='main', state='', context=0, silent=None, summaries=0)
    talk = sorted({(i, to) for i in ['main'] + [x['id'] for x in rows] if i in S.facts for to in S.facts[i]['to'] if to != i and (to == 'main' or re.fullmatch(AGENT, to))})
    stopped = [x for x in rows if x['state'] == 'LIMIT']; resets = max([S.facts[x['id']]['resets'] or 0 for x in stopped] or [0]) or None
    D = dict(time=now, main={k: m[k] for k in ('state', 'context', 'silent', 'summaries')}, talk=talk, agents=rows, jobs=jobs, orphans=len(orphans), limit=dict(n=len(stopped), since=min(S.facts[x['id']]['limit'] for x in stopped), resets=resets) if stopped else None)
    util.save(p.q('agents.json'), D); handover.notice(p, D, now)
    L = [f"{util.utc(now)} {len(table)} agents, {sum(' %' in o[3] and 'FULL ' in o[3] for o in out)} above {share} %, {sum(o[0] in BAD for o in out)} to wake, {len(orphans)} left-over loops"]
    L += [f'{o[0]:8s} {o[1]:22s} {o[2]} {o[3]}' for o in sorted(out, key=lambda o: ORDER.index(o[0]))]
    L += [f"MAIN     main session: {'FULL ' if m['context'] > share else ''}context {m['context']} %" + (' LIMIT' if m['state'] == 'LIMIT' else '')]
    return D, L


def waking(p, D=None):
    """Whom to wake, in this order: operations, directors, the others, helpers last; what to write to each."""
    D = D or look(p)[0]; table = {r['id']: (k, r) for k, r in enumerate(p.table())}; out = []
    for x in D['agents']:
        if x['state'] not in ('LIMIT', 'STOPPED', 'STALLED', 'DEADWAIT') or x['id'] not in table: continue
        k, r = table[x['id']]; first = 0 if r['short'].lower().startswith('operations') else 1 if 'director' in r['name'].lower() else 2
        ask = {'LIMIT': 'The usage limit is over.', 'STOPPED': 'You were interrupted.'}.get(x['state'], 'You ended your turn and nothing would have woken you.')
        out.append((first, k, dict(id=r['id'], name=r['name'], state=x['state'], text=f"{ask} Read {r['file']}, check which of your wait loops still run, and go on.")))
    return [o[2] for o in sorted(out, key=lambda o: o[:2])]
