"""Waiting without tokens: an agent starts one of these in the background and ends its turn; when the command ends, Claude Code wakes the agent.
  agraph wait ops                         a new line in queue/alerts.txt, or a regular round (checks.round_minutes)
  agraph wait main                        a new line in queue/alerts_main.txt, or the owner's switch (pause, stop, resume)
  agraph wait page                        the web copy of the pages is behind
  agraph wait jobs <name> ... --agent <restart file>      all these jobs have ended
  agraph wait files <path> ... --agent <restart file>     all these files exist
It also ends when this agent is asked to hand over, and (ops, main) when the loop has stopped. Start it again after every wake-up."""
import glob, os, time
from . import handover, util, web
from .agents import waits


def main(p, what, names, agent):
    now = time.time(); kind = what if what in ('ops', 'main', 'page') else str(os.getpid()); me = p.q('waits', kind + '.json')
    ops = p.ops(); agent = agent or (p['files.main'] if what == 'main' else ops['file'] if what == 'ops' and ops else None); row = next((r for r in p.table() if agent in (r['file'], r['name'], r['short'], r['id'])), None) if agent else None
    if agent and what not in ('main',) and not row: return 1, f'no agent "{agent}" in {p["files.agents"]}; give its restart file or its name'
    if what in ('jobs', 'files') and not names: return 1, __doc__
    d = dict(pid=os.getpid(), since=now, agent=row['file'] if row else agent, what=what, names=names, jobs=names if what == 'jobs' else [])
    f = p.q('alerts.txt' if what == 'ops' else 'alerts_main.txt'); lines = lambda: util.read(f).splitlines(); n = len(lines()); was = p.paused(); asked0 = who(p, what, row); beat = 0
    while True:
        if time.time() - beat > 20: util.save(me, d); beat = time.time()
        if what in ('ops', 'main'):
            L = lines()
            if len(L) > n: time.sleep(3); return 0, '\n'.join(lines()[n:])
            if (util.age(p.q('alive')) or 1e9) > max(1200, 5 * p['checks.turn_seconds']): return 0, 'The loop has stopped: agraph start'
        if what == 'main' and p.paused() != was: return 0, f"The owner's switch: was '{was or 'running'}', is now '{p.paused() or 'running'}'. What to do: agraph role main, section \"Pause and stop\"."
        if what == 'ops' and time.time() - now > p['checks.round_minutes'] * 60: return 0, 'Regular round.'
        if what == 'page':
            B = web.behind(p)
            if B: return 0, 'The web copy is behind. ' + ' '.join(f"Page {n}: upload {', '.join(f)}, replacing version {v or '(none yet)'}." for n, _, f, v in B) + ' Steps: agraph role page'
        if what == 'jobs':
            s = util.load(p.q('state.json'), {})
            if all(s.get(x) in ('ok', 'failed', 'refused', 'settled') for x in names): return 0, 'All ended: ' + ', '.join(f'{x} {s[x]}' for x in names)
        if what == 'files' and all(glob.glob(p.at(x)) for x in names): return 0, 'All here: ' + ', '.join(names)
        r = who(p, what, row)
        if r and r['state'] == 'asked' and (not asked0 or r['asked'] != asked0['asked']) or r and r['state'] == 'asked' and not r.get('told'):
            r['told'] = time.time(); util.save(handover.file(p, r['id']), r); return 0, handover.message(p, r)
        time.sleep(p.c.get('wait_seconds', 5))


def who(p, what, row):
    i = 'main' if what == 'main' else row['id'] if row else None
    return handover.requests(p).get(i) if i else None
