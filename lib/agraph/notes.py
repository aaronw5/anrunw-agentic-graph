"""Are notes files and logs current and complete? Only reads. Output: queue/notes.txt.
OLD     a notes file lags behind the work of its agent by more than checks.notes_hours (an agent that only waits has nothing new to write)
MISSING an agent of the table has no notes file      LAYOUT a section is missing      EXTRA a notes file without a running agent
DRAFT   a paper is newer than its web page             GIT, COPY no commit, no backup for too long      LARGE, SECRET left out of the commits"""
import os, re, time
from . import handover, util
KEEP = ('README.md', 'RULES.md', 'DECISIONS.md', 'AGENT_TABLE.md', 'WRITING_STYLE.md', 'WHEN_TO_START_AN_AGENT.md')


def look(p, now=None):
    now = now or time.time(); out = []; limit = p['checks.notes_hours'] * 3600; table = p.table(); A = {x['id']: x for x in util.load(p.q('agents.json'), {}).get('agents', [])}
    def behind(f, silent):          # how long the agent has worked since the file was written
        return (now - (silent or 0) * 60) - os.path.getmtime(f)
    main = util.load(p.q('agents.json'), {}).get('main', {})
    for k in ('main', 'state'):
        f = p.file(k)
        if not os.path.exists(f): out.append(f'MISSING {p.rel(f)}')
        elif main.get('silent') is not None and behind(f, main['silent']) > limit: out.append(f'OLD {p.rel(f)}: the main session has worked for {util.hm(behind(f, main["silent"]))} since it was written')
    for r in table:
        f = p.at(r['file']) if r['file'] else ''; who = f"({r['name']}, {r['id']})"
        if not f: out.append(f"MISSING notes file in the table {who}"); continue
        if not os.path.exists(f): out.append(f"MISSING {r['file']} {who}"); continue
        d = behind(f, A.get(r['id'], {}).get('silent'))
        if d > limit: out.append(f"OLD {r['file']}: the agent has worked for {util.hm(d)} since it was written {who}")
        m = handover.missing(util.read(f))
        if m: out.append(f"LAYOUT {r['file']}: no section {', '.join(m)} {who}")
    keep = {r['file'] for r in table} | {p['files.main'], p['files.rules'], p['files.table']} | {f"{p['folders.agents']}/{x}" for x in KEEP}
    d = p.folder('agents')
    for f in sorted(x for x in (os.listdir(d) if os.path.isdir(d) else []) if x.endswith('.md')):
        f = f"{p['folders.agents']}/{f}"
        if f not in keep and re.sub(r'_details\.md$', '.md', f) not in keep: out.append(f"EXTRA {f}: no running agent; if it is finished, move it to {p['folders.archive']}/")
    for x in p.papers:
        a, b = (p.at(x[k]) if x.get(k) else '' for k in ('draft', 'page'))
        if a and b and os.path.exists(a) and (not os.path.exists(b) or os.path.getmtime(a) > os.path.getmtime(b)): out.append(f"DRAFT {x['draft']} is newer than the web page of {x['title']} ({p['files.pages']})")
    g = util.load(p.q('git.json'), {})
    if p['git.on'] and os.path.isdir(p.at('.git')):
        t = now - max(g.get('saved', 0), g.get('since', now))
        if t > 3 * p['git.every_minutes'] * 60: out.append(f"GIT no commit for {util.hm(t)}: {g.get('error', 'does the loop run?')}")
    if p['backup.kind'] != 'none':
        t = now - max(g.get('copied', 0), g.get('since', now))
        if t > 2 * p['backup.every_hours'] * 3600: out.append(f"COPY no backup for {util.hm(t)}: {g.get('copy_error', 'does the loop run?')}")
    out += [l for l in util.read(p.q('git.txt')).splitlines()[1:] if l.strip()]
    from .studies import undescribed
    out += undescribed(p)
    return out, [f'{util.utc(now)} {len(table)} agents, {len(out)} points'] + out
