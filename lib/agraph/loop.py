"""The loop: one process on this machine, without any model. Every turn: submit jobs, draw the pages. Every checks.every_minutes: the four checks and the alerts. Every hour: a commit.
It loads itself again when its own files or agraph.toml have changed and the new version passes a dry turn; otherwise it goes on with the old one and says so."""
import fcntl, glob, os, sys, time, traceback
from . import agents, alerts, gitsave, handover, jobqueue, jobs, notes, steps, util, web
from .config import NAME, REPO, Project
DRAW = ('graph', 'studies')


def draw(p, say):
    import importlib
    for m in DRAW:
        try: importlib.import_module('agraph.' + m).draw(p)
        except Exception as e: say('error page ' + m + ' ' + repr(e)[:150])


def collect(p, now=None):
    """All four checks -> what is wrong now, {key: (text, for whom)}. A check that fails is itself an alert."""
    now = now or time.time(); bad = {}; ops = p.ops(); mine = (ops or {}).get('id')
    def to(i): return 'main' if i in (mine, 'main') or not mine else 'ops'
    def check(name, f):
        try: r, L = f(); util.write(p.q(name + '.txt'), '\n'.join(L) + '\n'); return r
        except Exception as e: bad['CHECK ' + name] = (f'CHECK {name} does not run: {e!r} (log: queue/errors.txt)', 'both'); util.append(p.q('errors.txt'), f'{util.utc()} {name}\n{traceback.format_exc()}\n'); return None
    D = check('agents', lambda: agents.look(p, now))
    if D:
        L = D['limit']; words = {'STALLED': 'has ended its turn and nothing will wake it, or has been silent for too long', 'DEADWAIT': 'waits only for jobs that have ended', 'STOPPED': 'was interrupted; only the main session can wake it'}
        if L and now > (L['resets'] or L['since'] + 5 * 3600): bad['LIMIT'] = (f"LIMIT the usage limit is over and {L['n']} agents are still stopped by it: whom to wake, and with what words, says: agraph wake", 'main')
        for x in D['agents']:
            if x.get('name') and x['state'] in words: bad[f"{x['state']} {x['id']}"] = (f"{x['state']} {x['name']} {x['id']} {words[x['state']]}: agraph wake", 'main' if x['state'] == 'STOPPED' else to(x['id']))
        for l in util.read(p.q('agents.txt')).splitlines():
            if l.startswith('ORPHAN'): bad['ORPHAN ' + l.split()[-1] + l.split('task ')[1].split(',')[0]] = (l, 'ops')
        if not L: bad.update(handover.alerts(p, D, now))          # nobody can hand over while all are stopped
    for name, f in (('notes', lambda: notes.look(p, now)), ('steps', lambda: steps.look(p, now))):
        for l in check(name, f) or []:
            w = l.split()
            if w: bad[' '.join(w[:2])] = (l, 'both' if w[0] == 'READY' else 'main' if len(w) > 1 and w[1].rstrip(':') == p['files.main'] else 'ops')
    if p['jobs.kind'] != 'none':
        for r in check('jobs', lambda: jobs.look(p)) or []:
            for m in r['mark'].split():
                if m in ('IDLE', 'QUIET'): bad[f"{m} {r['name']}"] = (f"{m} job {r['name']}, age {util.hm((r['age'] or 0) * 60)}, last line {util.hm((r['quiet'] or 0) * 60)} ago: its agent reads the log and decides", 'ops')
    bad.update(jobqueue.alerts(p))
    if any(r['short'].lower() in ('page', 'pages') for r in p.table()):
        for n, since, *_ in web.behind(p):
            if now - since > p['checks.page_minutes'] * 60: bad['PAGE ' + n] = (f"PAGE the web copy of {n} is {util.hm(now - since)} behind: is the page agent alive?", 'ops')
    for n in web.PAGES:
        t = util.load(web.state(p, n), {}).get('refused')
        if t: bad['REFUSED ' + n] = (t, 'ops')
    if ops and (util.age(p.q('waits', 'main.json')) or 1e9) > 90: bad['WAKE main'] = ('WAKE the main session is not waiting for alerts: write to it, it starts "agraph wait main" in the background', 'ops')
    if not ops: bad = {k: (t, 'main') for k, (t, _) in bad.items()}
    return bad


def version(p): return max(os.path.getmtime(f) for f in glob.glob(os.path.join(glob.escape(REPO), 'lib', 'agraph', '*')) + glob.glob(os.path.join(glob.escape(REPO), 'pages', '*')) + [os.path.join(REPO, 'agraph'), p.at(NAME)] if os.path.isfile(f))


def running(p):
    """Another loop of this project holds the lock."""
    os.makedirs(p.q(), exist_ok=True); f = open(p.q('loop.lock'), 'a')
    try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); return False, f
    except OSError: return True, None


def turn(p, last, say):
    """One turn; returns the time of the last check."""
    util.write(p.q('alive'), str(os.getpid()) + '\n')
    try:
        if p['git.on']: gitsave.hourly(p)
    except Exception as e: say('error git ' + repr(e)[:150])
    if p.paused():          # the owner's switch: nothing is submitted, no alert; the page still shows the state
        try: agents.look(p)
        except Exception as e: say('error agents ' + repr(e)[:150])
        draw(p, say); return 0
    if time.time() - last >= p['checks.every_minutes'] * 60 - 5: alerts.update(p, collect(p)); last = time.time()
    else: agents.look(p)
    jobqueue.turn(p); draw(p, say); return last


def main(p, once=False):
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
            if os.path.exists(p.q('STOP_LOOP')): os.replace(p.q('STOP_LOOP'), p.q('STOP_LOOP.last')); say('loop ended'); return
            if p.paused() != was: break          # the switch works at once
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
    agents.look(p); notes.look(p); steps.look(p); jobqueue.items(p); collect(p)
    for m in DRAW: importlib.import_module('agraph.' + m)
