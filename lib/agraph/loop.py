"""The loop: one process on this machine, without any model. Every turn: submit jobs, draw the pages. Every checks.every_minutes: the checks and the alerts. Every hour: a commit.
It loads itself again when its own files or agraph.toml have changed and the new version passes a dry turn; otherwise it goes on with the old one and says so."""
import fcntl, glob, os, sys, time, traceback
from . import adapters, agents, alerts, draft, edits, gitsave, commands, handover, jobqueue, jobs, notes, overleaf, reserved, snapshot, steps, style, util, wait, web
from .config import NAME, REPO, Project
DRAW = ('graph', 'studies', 'draft')


def draw(p, say):
    import importlib
    for m in DRAW:
        try: importlib.import_module('agraph.' + m).draw(p)
        except Exception as e: say('error page ' + m + ' ' + repr(e)[:150])


def collect(p, now=None):
    """All checks -> what is wrong now, {key: (text, for whom)}. A check that fails is itself an alert."""
    now = now or time.time(); bad = {}; ops = p.ops(); mine = (ops or {}).get('id'); again = (p.restarter() or {}).get('id')
    def to(i): return 'main' if i in (mine, again, 'main') or not mine else 'ops'
    def starter(D, i=None): return 'restart' if again and i != again and not any(x['id'] == again and x['state'] in ('LIMIT', 'STOPPED') for x in D['agents']) else 'main'          # after an interruption or a usage limit
    def check(name, f):
        try: r, L = f(); util.write(p.q(name + '.txt'), '\n'.join(L) + '\n'); return r
        except Exception as e: bad['CHECK ' + name] = (f'CHECK {name} does not run: {e!r} (log: queue/errors.txt)', 'both'); util.append(p.q('errors.txt'), f'{util.utc()} {name}\n{traceback.format_exc()}\n'); return None
    D = check('agents', lambda: agents.look(p, now))
    if D:
        L = D['limit']; words = {'STALLED': 'has ended its turn and nothing will start it again, or has been silent for too long', 'JOBS_ENDED': 'waits only for jobs that have ended', 'STOPPED': 'was interrupted', 'UNKNOWN': 'shows no sign: its program tells nothing and it has not reported itself; has it been started?'}
        if L and now > (L['resets'] or L['since'] + 5 * 3600): bad['LIMIT'] = (f"LIMIT the usage limit is over and {L['n']} agents are still stopped by it: whom to notify, and with what words, says: agraph notify", starter(D))
        for x in D['agents']:
            if x.get('name') and x['state'] in words: bad[f"{x['state']} {x['id']}"] = (f"{x['state']} {x['name']} {x['id']} {words[x['state']]}: agraph notify", starter(D, x['id']) if x['state'] == 'STOPPED' and not adapters.of(p, x['id']).can_notify else to(x['id']))
        for l in util.read(p.q('agents.txt')).splitlines():
            if l.startswith('ORPHAN'): bad['ORPHAN ' + l.split()[-1] + l.split('task ')[1].split(',')[0]] = (l, 'ops')
        if not L: bad.update(handover.alerts(p, D, now))          # nobody can hand over while all are stopped
        for x in D['agents']:          # a problem of an agent that cannot be watched is only as sure as its last report
            k = f"STALLED {x['id']}"
            if k in bad and x['program'] == 'reports itself': bad[k] = (f"STALLED {x['name']} {x['id']} has reported nothing for {util.hm((x['silent'] or 0) * 60)} (it is not watched, only its own reports are known), and no wait of its own runs: agraph notify", bad[k][1])
    for name, f in (('notes', lambda: notes.look(p, now)), ('steps', lambda: steps.look(p, now))):
        for l in check(name, f) or []:
            w = l.split()
            if w: bad[' '.join(w[:2])] = (l, 'both' if w[0] == 'READY' else 'main' if len(w) > 1 and w[1].rstrip(':') == p['files.main'] else 'ops')
    if p['jobs.kind'] != 'none':
        for r in check('jobs', lambda: jobs.look(p)) or []:
            for m in r['mark'].split():
                if m in ('IDLE', 'QUIET'): bad[f"{m} {r['name']}"] = (f"{m} job {r['name']}, age {util.hm((r['age'] or 0) * 60)}, last line {util.hm((r['quiet'] or 0) * 60)} ago: its agent reads the log and decides", 'ops')
    bad.update(jobqueue.alerts(p))
    S = check('style', lambda: (lambda r: (r, [f'{util.utc(now)} {sum(map(len, r.values()))} places'] + [f'{f}: {o}' for f, L in r.items() for o in L]))(style.look(p))) or {}
    for f, o in S.items(): bad['STYLE ' + f] = (f"STYLE {f}: {len(o)} places to look at, for instance {o[0]}: whoever wrote it reads it again as the user would (agraph style {f})", 'ops')
    try: bad.update(reserved.alerts(p))
    except Exception as e: bad['CHECK reserved'] = (f'CHECK reserved does not run: {e!r}', 'both')
    try: bad.update(commands.found(p))
    except Exception as e: bad['CHECK commands'] = (f'CHECK commands does not run: {e!r}', 'both')
    for m in (draft, edits, overleaf):
        try: bad.update({k: (t, 'ops') for k, t in m.alerts(p).items()})
        except Exception as e: bad['CHECK ' + m.__name__] = (f"CHECK {m.__name__.split('.')[-1]} does not run: {e!r}", 'both')
    if any(p.kind(r) == 'page' for r in p.table()):
        for n, since, *_ in web.behind(p):
            if now - since > p['checks.page_minutes'] * 60: bad['PAGE ' + n] = (f"PAGE the web copy of {n} is {util.hm(now - since)} behind: is the page agent alive?", 'ops')
    for n in web.pages(p):
        t = util.load(web.state(p, n), {}).get('refused')
        if t: bad['REFUSED ' + n] = (t, 'ops')
    if ops and (util.age(p.q('waits', 'main.json')) or 1e9) > 90: bad['NOT_WAITING main'] = ('NOT_WAITING the main session is not waiting for alerts: write to it, it starts "agraph wait main" in the background', 'ops')
    if not ops: bad = {k: (t, 'main' if to in ('ops', 'both') else to) for k, (t, to) in bad.items()}
    return bad


def version(p): return max(os.path.getmtime(f) for f in glob.glob(os.path.join(glob.escape(REPO), 'lib', 'agraph', '*')) + glob.glob(os.path.join(glob.escape(REPO), 'pages', '*')) + [os.path.join(REPO, 'agraph'), p.at(NAME)] if os.path.isfile(f))


def running(p):
    """Another loop of this project holds the lock."""
    os.makedirs(p.q(), exist_ok=True); f = open(p.q('loop.lock'), 'a')
    try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); return False, f
    except OSError: return True, None


def turn(p, last, say):
    """One turn; returns the time of the last check."""
    util.write(p.q('alive'), str(os.getpid()) + '\n'); commands.words(p)
    try:
        if p['git.on']: gitsave.hourly(p)
    except Exception as e: say('error git ' + repr(e)[:150])
    if p.paused():          # the user's switch: nothing is submitted, no alert; the page still shows the state
        try: agents.look(p)
        except Exception as e: say('error agents ' + repr(e)[:150])
        draw(p, say); return 0
    if time.time() - last >= p['checks.every_minutes'] * 60 - 5: alerts.update(p, collect(p)); last = time.time(); noted(p, say)
    else: D, _ = agents.look(p); alerts.quickly(p, {} if D['limit'] else handover.alerts(p, D, time.time()))          # the end of an agent is said within one turn
    if p['programs.notify_by_loop'] and not p.paused(): after_limit(p, say); wait.serve(p, util.load(p.q('agents.json'), {}), say)
    jobqueue.turn(p)
    for m in (edits, overleaf):          # changes of the drafts: from their pages, from and to Overleaf
        try: m.turn(p, say)
        except Exception as e: say(f"error {m.__name__.split('.')[-1]} {e!r}"[:200])
    draw(p, say); return last


def noted(p, say):
    try: snapshot.write(p)
    except Exception as e: say('error snapshot ' + repr(e)[:150])


def after_limit(p, say):
    """After a usage limit: the agents whose program a script can reach. The others are listed for the main session (alert LIMIT)."""
    D = util.load(p.q('agents.json'), {}); L = D.get('limit')
    if not L or time.time() < (L['resets'] or L['since'] + 5 * 3600) + 60: return
    f = p.q('notified.json'); W = util.load(f, {})
    for x, done, how in agents.notify(p, dict(D, agents=[a for a in D['agents'] if time.time() - W.get(a['id'], 0) > 900]), only=('LIMIT',)):
        if done: W[x['id']] = time.time(); say(f"notified {x['name']} {x['id']}: {how}")
    util.save(f, W)


def main(p, once=False):
    if jobs.refusal(p): sys.exit(jobs.refusal(p))
    busy, lock = running(p)
    if busy: sys.exit('the loop of this project is already running; nothing was started')
    say = lambda t: jobqueue.log(p, t); mine = version(p); mem = util.load(p.q('loop.json'), {}); last = mem.get('last', 0) if os.environ.pop('AGRAPH_AGAIN', '') else 0
    say('loop loaded again' if last else 'loop started')
    while True:
        try: last = turn(p, last, say)
        except Exception as e: say('error ' + repr(e)[:150]); util.append(p.q('errors.txt'), f'{util.utc()} turn\n{traceback.format_exc()}\n')
        if once: return
        was = p.paused(); end = time.time() + (30 if was else p['checks.turn_seconds'])
        while time.time() < end:
            time.sleep(2)
            if not os.path.exists(p.at(NAME)) and not os.path.isdir(p.root): return          # the project folder is gone
            if os.path.exists(p.q('STOP_LOOP')): os.replace(p.q('STOP_LOOP'), p.q('STOP_LOOP.last')); say('loop ended'); return
            if p.paused() != was or not was and os.path.exists(p.q('edits', 'new')): break          # the switch works at once, and so does a change saved on a page
        try: v = version(p)
        except OSError: continue
        if v != mine and time.time() - v > 5:
            mine = v; rc, _, o = util.sh([sys.executable, os.path.join(REPO, 'agraph'), '--project', p.root, '_dry'], 180)
            if rc: say('changed files do not run, the old ones go on: ' + o.strip().replace('\n', ' ')[-150:]); alerts_line(p, o)
            else: util.save(p.q('loop.json'), dict(last=last)); os.environ['AGRAPH_AGAIN'] = '1'; lock.close(); os.execv(sys.executable, [sys.executable, os.path.join(REPO, 'agraph'), '--project', p.root, '_loop'])


def alerts_line(p, o): util.append(p.q('alerts.txt' if p.ops() else 'alerts_main.txt'), f"{util.utc()} LOOP changed files do not run, the old version goes on: {o.strip().splitlines()[-1][:200] if o.strip() else ''}\n")


def dry(p):
    """What a changed version must be able to do before it takes over: all checks, without an alert and without a job."""
    import importlib
    if jobs.refusal(p): sys.exit(jobs.refusal(p))          # a running loop then goes on with its old settings
    agents.look(p); notes.look(p); steps.look(p); jobqueue.items(p); collect(p)
    for m in DRAW: importlib.import_module('agraph.' + m)
