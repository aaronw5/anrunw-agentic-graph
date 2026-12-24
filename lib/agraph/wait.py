"""Waiting without a model: the command ends when there is something to do.
  agraph wait ops                                         a new line in queue/alerts.txt, or a regular round (checks.round_minutes)
  agraph wait main                                        a new line in queue/alerts_main.txt, or the user's switch (pause, stop, resume)
  agraph wait restart                                     a new line in queue/alerts_restart.txt (the Restarter); what came between two waits is printed at once, because it remembers how far it has read
  agraph wait page                                        the web copy of the pages is behind
  agraph wait jobs <name> ... --agent "<your name>"       all these jobs have ended
  agraph wait files <path> ... --agent "<your name>"      all these files exist
  --any with jobs or files: it ends as soon as one of them has ended or is there
  agraph wait message --agent "<your name>"               somebody writes to you
Every wait also ends when this agent gets a message or is asked to hand over, and (ops, main) when the loop has stopped. Start it again each time it has ended.
How to use it: a program that starts an agent again at the end of a background command: start it in the background and end the turn. Any other program: run it in the foreground;
  if the program cuts long commands off, add --minutes <less than that>: it ends in time with "Nothing yet", and you start it again.
  With --then-notify the command returns at once, the loop does the waiting and notifies the agent at its end (only where "agraph programs" says that a script can reach it)."""
import glob, os, re, time
from . import adapters, edits, handover, mail, remind, util, web
from .config import NAME
from .jobqueue import items
KINDS = ('ops', 'main', 'restart', 'page', 'jobs', 'files', 'message')


def unknown(p, names):
    known = set(util.load(p.q('state.json'), {})) | {x['name'] for x in items(p)[0]}; lack = [x for x in names if x not in known]
    return 'neither in the queue nor in its record: ' + ', '.join(lack) + '. Is the name right? (agraph queue)' if lack else ''


def main(p, what, names, agent, minutes=None, then_notify=False, one=False):
    row = p.named(agent) if agent else p.ops() if what == 'ops' else p.restarter() if what == 'restart' else None
    if agent and not row and not (what == 'main' or agent in ('main', p['files.main'])): return 1, f'no agent "{agent}" in {p["files.table"]}'
    if what in ('jobs', 'files') and not names: return 1, __doc__
    if any(re.search(r'\s', x) for x in names): return 1, 'one argument holds several names (a variable your command line has not split?): ' + repr(next(x for x in names if re.search(r'\s', x)))
    if what == 'jobs' and unknown(p, names): return 1, unknown(p, names)
    if what == 'message' and not row: return 1, 'agraph wait message needs --agent "<your name>"'
    i = 'main' if what == 'main' or agent in ('main', p['files.main']) else row['id'] if row else None; now = time.time(); r = handover.requests(p).get(i) if i else None
    d = dict(pid=os.getpid(), since=now, id=i, agent=row['file'] if row else p['files.main'] if i == 'main' else None, what=what, names=names, jobs=names if what == 'jobs' else [], lines=seen(p) if what == 'restart' else len(lines(p, what)), paused=p.paused(), asked=(r or {}).get('asked'), minutes=minutes, one=one)
    if what in ('jobs', 'files'): print('waits for ' + ('one of: ' if one else 'all of: ') + ', '.join(now_(p, what, x) for x in names), flush=True)
    if then_notify:
        if not i or not adapters.target(p, i)[0].can_notify: return 1, '--then-notify needs --agent, and a program that a script can reach (agraph programs)'
        util.save(p.q('later', i + '.json'), dict(d, pid=None)); return 0, 'The loop waits for you and notifies you when it is over. End your turn now.'
    more = lambda t: '\n\n'.join(x for x in (t, remind.take(p, i) if i else '') if x)          # a reminder ends no wait, it comes with its end
    me = p.q('waits', (what if what in ('ops', 'main', 'restart', 'page') else str(os.getpid())) + '.json'); beat = 0
    while True:
        if not os.path.exists(p.at(NAME)): return 1, 'the project folder is gone'
        if time.time() - beat > 20: util.save(me, d); beat = time.time()
        t = own(p, i, d) or due(p, d)
        if t: break
        if minutes is not None and time.time() - now > minutes * 60: return 0, more('Nothing yet. Start the same command again.')
        time.sleep(p['checks.wait_seconds'])
    while i and minutes is None and float(util.read(p.q('LIMIT')).strip() or 0) > time.time(): time.sleep(20)          # during a usage limit a message would be lost
    return 0, more(t)


def now_(p, what, x):
    if what == 'jobs': return f"{x} ({util.load(p.q('state.json'), {}).get(x, 'waiting')})"
    return x + (' (there already)' if glob.glob(p.at(x)) else '' if os.path.isdir(os.path.dirname(p.at(x))) or '*' in x else ' (ITS FOLDER DOES NOT EXIST: is the name right?)')


def lines(p, what): return util.read(p.q({'ops': 'alerts.txt', 'restart': 'alerts_restart.txt'}.get(what, 'alerts_main.txt'))).splitlines()
def seen(p): n = int(util.read(p.q('alerts_restart.seen')).strip() or 0); return n if n <= len(lines(p, 'restart')) else 0          # how far the Restarter has read


def own(p, i, d):
    """What concerns the agent itself comes first: messages, and the request to hand over"""
    if not i: return ''
    t = mail.take(p, i)
    if t: return t
    r = handover.requests(p).get(i)
    if r and r['state'] == 'asked' and (not r.get('told') or r['asked'] != d.get('asked')): r['told'] = time.time(); util.save(handover.file(p, i), r); return handover.message(p, r)
    return ''


def due(p, d):
    """Is the wait d over? -> what to say, or ''"""
    what, names = d['what'], d['names']
    if what == 'main' and p.paused() != d['paused']: return f"The user's switch: was '{d['paused'] or 'running'}', is now '{p.paused() or 'running'}'. What to do: agraph role main, section \"Pause and stop\"."
    if what == 'restart' and len(lines(p, what)) > d['lines']: time.sleep(3); L = lines(p, what); util.write(p.q('alerts_restart.seen'), f'{len(L)}\n'); return '\n'.join(L[d['lines']:])
    if what in ('ops', 'main'):
        if len(lines(p, what)) > d['lines']: time.sleep(3); return '\n'.join(lines(p, what)[d['lines']:])
        if (util.age(p.q('alive')) or 1e9) > max(1200, 5 * p['checks.turn_seconds']): return 'The loop has stopped: agraph start'
    if what == 'ops' and time.time() - d['since'] > p['checks.round_minutes'] * 60: return 'Regular round.'
    if what == 'page':
        B = web.behind(p)
        for n, *_ in B: web.tell(p, n)
        E = [f"Read the collection edit in the database of page {web.draft(s.x)}, then: agraph edits in {s.x['key']} <file with the answer, or none>." for s in edits.due(p)]
        if B or E: return ('The web copy is behind. ' if B else '') + ' '.join(f"Page {n}: upload {', '.join(f)}, replacing version {v or '(none yet)'}." for n, _, f, v in B) + ' ' * bool(B) + ' '.join(E + ['Steps: agraph role page'])
    if what == 'jobs':
        s = util.load(p.q('state.json'), {})
        done = [x for x in names if s.get(x) in ('ok', 'failed', 'refused', 'settled')]
        if done and (d.get('one') or len(done) == len(names)): return ('All ended: ' if len(done) == len(names) else 'Ended: ') + ', '.join(f'{x} {s[x]}' for x in done)
    if what == 'files':
        here = [x for x in names if glob.glob(p.at(x))]
        if here and (d.get('one') or len(here) == len(names)): return ('All here: ' if len(here) == len(names) else 'Here: ') + ', '.join(here)
    return ''


def later(p): return {os.path.basename(f)[:-5]: util.load(f, None) for f in glob.glob(glob.escape(p.q('later')) + '/*.json')}


def serve(p, D, say):
    """Called by the loop at every turn: agents whose program a script can reach, and who are not at work, get what has come for them: the end of their wait, messages, the request to hand over."""
    W = later(p); f = p.q('notified.json'); notified = util.load(f, {}); state = {x['id']: x['state'] for x in D['agents']}; state['main'] = D['main']['state']
    for i in set(W) | {i for i in state if mail.waiting(p, i)} | set(handover.requests(p)):
        a, to = adapters.target(p, i)
        if not a.can_notify or not to or state.get(i) in (None, 'WORKS', 'LIMIT', 'ENDED', 'STOPPED') or time.time() - notified.get(i, 0) < 120: continue
        d = W.get(i); r = handover.requests(p).get(i); m = mail.waiting(p, i); t = [mail.text(p, m)] if m else []
        if r and r['state'] == 'asked' and not r.get('told'): t.append(handover.message(p, r))
        if d and (due(p, d) or t): t.append(due(p, d) or 'Your wait has been ended by this message; start it again if you still need it.')
        t = '\n\n'.join(x for x in t if x)
        if not t: continue
        ok, how = a.notify(to, t); say(f"{'notified' if ok else 'could not notify'} {i}: {how}"); notified[i] = time.time()
        if not ok: continue
        mail.read(p, i, m)
        if d: os.replace(p.q('later', i + '.json'), p.q('later_last.json'))
        if r and not r.get('told'): r['told'] = time.time(); util.save(handover.file(p, i), r)
    util.save(f, notified)
