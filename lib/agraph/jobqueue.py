"""Prepared jobs, submitted when there is a free slot, by priority and then by the time they have been ready; works without any agent, also through a usage limit.
Files: queue/<priority>_<agent>.txt, priority 1 to 9, 1 first. One job per line:
  job <name> [cpu=1] [mem=2] [gpu=0] [hours=24] : <command>          run by jobs.py on this machine or on the cluster, as agraph.toml says
  or a line for a launcher of the project (jobs.launcher in agraph.toml), run as typed
"# after <name> <name>" before a job: it waits until these have ended without an error. "# dropped <name>": the job is no longer wanted.
Every name is submitted once. A failed job is recorded and never started again by itself: a new line with a new name does that. Nothing is deleted in the cluster."""
import glob, os, re, time
from . import jobs, util
from .config import JOB
LINE = re.compile(rf'^job (?P<name>{JOB})(?P<opt>(?: +(?:cpu|mem|gpu|hours)=[\d.]+)*) *: *(?P<cmd>.+)$')


def items(p):
    """-> [dict(name, after, line, file, folder, cpu, mem, gpu, hours, cmd, note)], [lines nobody understands]"""
    out, odd = [], []; own = [(re.compile(x['pattern']), x.get('folder', '.')) for x in p['jobs.launcher']]
    for f in sorted(glob.glob(glob.escape(p.q()) + '/[1-9]_*.txt')):
        after, note, dropped = [], '', set(re.findall(r'^# dropped (\S+)', util.read(f), re.M))
        for l in util.read(f).splitlines():
            l = l.strip()
            if l.startswith('# after '): after = l[8:].split(); continue
            if not l or l.startswith('#'):
                if l and not l.startswith('# dropped'): note = l.lstrip('# ')
                continue
            m = next(((m, d) for r, d in own for m in [r.match(l)] if m), None); b = None if m else LINE.match(l)
            if m: g = m[0].groupdict(); x = dict(name=g['name'], cpu=g.get('cpu'), mem=g.get('mem'), gpu=g.get('gpu') or 0, hours=g.get('hours'), cmd=None, folder=m[1])
            elif b: o = dict(cpu='1', mem='2', gpu='0', hours='24'); o.update(re.findall(r'(\w+)=([\d.]+)', b['opt'])); x = dict(o, name=b['name'], cmd=b['cmd'], folder='.')
            else: odd.append((os.path.basename(f), l)); after = []; continue
            if x['name'] not in dropped: out.append(dict(x, after=after, line=l, file=os.path.basename(f), note=note))
            after, note = [], ''
    return out, odd


def log(p, text): util.append(p.q('log.txt'), f'{util.utc()} {text[:200]}\n')


def turn(p):
    """One round: which jobs have ended, which can start."""
    s = util.load(p.q('state.json'), {}); it, _ = items(p); names = {x['name'] for x in it}
    for n, rc in jobs.ended(p, sorted(({n for n in names if s.get(n) == 'submitted'} | {d for x in it for d in x['after'] if s.get(d) not in ('ok', 'failed', 'settled')}) - {n for n in names if n not in s})).items():
        s[n] = 'ok' if rc == 0 else 'failed'; log(p, f'{n} ended with exit {rc}' if rc != -1 else f'{n} was KILLED (no last line in its log): start it again under a new name')
    util.save(p.q('state.json'), s)
    ready = {}
    for x in it:
        if x['name'] not in s and all(s.get(d) == 'ok' for d in x['after']): ready.setdefault(x['name'], x)          # a name in two files counts where it comes first
    f = p.q('ready_since.json'); old = util.load(f, {}); since = {n: old.get(n, time.time()) for n in ready}
    if since != old: util.save(f, since)
    ready = sorted(ready.values(), key=lambda x: (x['file'][0], since[x['name']])); util.write(p.q('ready.txt'), ''.join(x['name'] + '\n' for x in ready))
    if p['jobs.kind'] == 'none' and not p['jobs.launcher']: return
    for x in ready:
        if p.paused(): break          # the user may have paused since this turn began
        rc, text = jobs.submit(p, x)
        if rc == 'later': break
        s[x['name']] = 'submitted' if rc == 'ok' else 'refused'; util.save(p.q('state.json'), s); log(p, ('submitted ' if rc == 'ok' else 'REFUSED ') + x['name'] + ('' if rc == 'ok' else ': ' + re.sub(r'\s+', ' ', text)[-130:]))
        if rc == 'ok' and p['jobs.kind'] == 'kubernetes': time.sleep(p['jobs.settle_seconds'])          # the cluster needs a moment to count the new job


def alerts(p):
    out = {}; s = util.load(p.q('state.json'), {}); it, odd = items(p)
    for f, l in odd: out[f'LINE {f} {l[:60]}'] = (f'LINE {f}: not understood, will never start: {l[:120]}', 'ops')
    for x in it:
        n = x['name']; dead = [d for d in x['after'] if s.get(d) in ('failed', 'refused', 'settled')]; lost = [d for d in x['after'] if d not in s and d not in {y['name'] for y in it}]
        if n not in s and dead: out['NEVER ' + n] = (f"NEVER {n} in {x['file']} cannot start: {' '.join(dead)} failed; give it another line or write '# dropped {n}'", 'ops')
        if n not in s and lost: out['NEVER ' + n] = (f"NEVER {n} in {x['file']} waits for {' '.join(lost)}, which is in no queue file", 'ops')
        if n not in s and p['jobs.kind'] == 'none' and not p['jobs.launcher']: out['NOJOBS'] = ('NOJOBS there are jobs in the queue, but jobs.kind in agraph.toml is "none"', 'ops')
        if s.get(n) in ('failed', 'refused'): out['FAILED ' + n] = (f"FAILED job {n} ({x['file']}) {'was refused' if s[n] == 'refused' else 'ended with an error'}: its agent reads the log, then agraph settled {n}", 'ops')
    return out
