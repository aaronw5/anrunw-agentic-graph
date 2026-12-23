"""agraph: run a research project with many Claude Code agents.

Project
  init <folder> [--name N] [--paper KEY:Title[:subject]] ... [--jobs none|local|kubernetes] [--session-folder F]     set up a new project (asks before it touches settings)
  check                       what is missing or wrong in the setup
  start | end                 start or end the loop (one process on this machine)
  status                      the loop, the agents, open alerts
  pause | stop | resume       the owner's switch: no new jobs and no alerts; the main session tells the agents
Agents
  main <session id>           this session is the main session from now on
  agent add "Name (P1)" <id> --plain "for the owner" --does "details" [--then "what follows"] [--file restart/x.md]
  agent replace "Name" <new id>       agent remove "Name"
  role <role> [paper key]     what somebody in this role does: main, director, lead, operations, page, science, writer, style_editor, reviewer, critic, scout
  handover show | ready "Name" | later "Name" "reason"
  wake                        which agents are stopped, and what to write to each (after a usage limit or an interruption)
  wait ops | main | page | jobs <name> ... | files <path> ... [--agent <restart file>]      ends when there is something to do
Work
  jobs                        look at the running jobs           queue        every queued job and its state
  settled <job> ...           a failed job has been dealt with
  shell start|run|stop <agent> [command] | shell list           interactive pod for a short check
  entered <result file> ...   the result is written in STATE.md
  checks                      run all checks now, without raising alerts
  draw                        draw the web pages now             uploaded <page> <version>   after an upload
  save | backup [--full]      commit now | copy the repository to the backup place now
  hooks [--install]           what Claude Code should run by itself; asks before it changes the settings file
Everywhere: --project <folder>, otherwise the project of the current folder. Settings: agraph.toml; all of them with their defaults: lib/agraph/defaults.toml"""
import os, re, subprocess, sys, time
from . import util
from .config import AGENT, NAME, REPO, project


def option(a, name, many=False):
    out = []
    while name in a:
        i = a.index(name)
        if i + 1 >= len(a): sys.exit(f'{name} needs a value')
        out.append(a[i + 1]); del a[i:i + 2]
    return out if many else out[-1] if out else None


def flag(a, name):
    if name in a: a.remove(name); return True
    return False


def say(r):
    rc, text = r
    if text: print(text)
    return rc


def start(p):
    from . import loop
    busy, f = loop.running(p)
    if busy: return 0, 'the loop is already running'
    f.close(); subprocess.Popen([sys.executable, os.path.join(REPO, 'agraph'), '--project', p.root, '_loop'], cwd=p.root, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=open(p.q('errors.txt'), 'a'), start_new_session=True)
    for _ in range(50):
        time.sleep(.2); busy, f = loop.running(p)
        if busy: return 0, 'the loop is running'
        f.close()
    return 1, 'the loop did not start: ' + util.read(p.q('errors.txt'))[-500:]


def end(p):
    from . import loop
    busy, f = loop.running(p)
    if not busy: f.close(); return 0, 'the loop was not running'
    util.write(p.q('STOP_LOOP'), util.utc() + '\n')
    for _ in range(600):
        time.sleep(.5); busy, f = loop.running(p)
        if not busy: f.close(); return 0, 'the loop has ended; jobs go on'
    return 1, 'the loop has not ended yet: it does so after its present turn'


def switch(p, what):
    f = p.q('PAUSED')
    if what == 'resume':
        if os.path.exists(f): os.replace(f, p.q('PAUSED.last'))
        text = 'running again; the main session wakes the agents (agraph role main, "Pause and stop")'
    else: util.write(f, f'{what} {util.utc()}\n'); text = f"{what}: no new jobs from now on; the main session tells the agents. Jobs that run go on."
    util.append(p.q('log.txt'), f'{util.utc()} {what} by the owner\'s switch\n'); return 0, text


def status(p):
    from . import agents, loop
    busy, f = loop.running(p)
    if f: f.close()
    _, L = agents.look(p); o = util.read(p.q('open.txt')).splitlines()
    return 0, '\n'.join([f"{p['project.name']}: {'PAUSED (' + p.paused() + ')' if p.paused() else 'on'}; loop {'running' if busy else 'NOT running: agraph start'}"] + [l[:150] for l in L] + [f'{len(o)} open alerts'] + ['  ' + l[:200] for l in o])


def agent(p, a):
    """The table of agents is changed by this command, so that the form of a row is always right."""
    f = p.file('agents'); t = util.read(f); v = {k: option(a, '--' + k) for k in ('plain', 'does', 'then', 'file')}
    if len(a) < 2 or a[0] not in ('add', 'replace', 'remove'): return 1, 'usage: agraph agent add "Name (P1)" <id> --plain "..." --does "..." | replace "Name" <new id> | remove "Name"'
    name = a[1]; row = next((r for r in p.table() if name in (r['name'], r['short'], r['id'])), None)
    if a[0] != 'remove' and (len(a) < 3 or not re.fullmatch(AGENT, a[2])): return 1, 'the id of an agent looks like a0123456789abcdef; it stands in the result of the call that started the agent'
    if a[0] == 'add':
        if row: return 1, f'{name} is in the table already; a successor: agraph agent replace "{name}" {a[2]}'
        if '|' in ''.join([name] + [x or '' for x in v.values()]): return 1, 'no | in the texts'
        r = v['file'] or f"{p['folders.restart']}/{re.sub(r'[^a-z0-9]+', '_', name.lower()).strip('_')}.md"
        util.write(f, t.rstrip('\n') + f"\n| {name} | {a[2]} | {v['plain'] or v['does'] or ''} | {v['does'] or v['plain'] or ''} | {r} | {v['then'] or ''} |\n")
        if not os.path.exists(p.at(r)): util.write(p.at(r), f"# {name}\n## Task\n{v['does'] or v['plain'] or ''}\n## State\n{util.utc()}: started.\n## Next\n\n## Closed\nEverything listed as closed in {p['files.rules']}.\n## Results\nNone.\n")
        return 0, f'{name} is in the table; restart file {r}'
    if not row: return 1, f'no row {name}'
    L = t.splitlines(); k = next(i for i, l in enumerate(L) if re.match(rf"^\| *{re.escape(row['name'])} *\| *{row['id']} *\|", l))
    if a[0] == 'replace': L[k] = L[k].replace(row['id'], a[2], 1)
    else: del L[k]
    util.write(f, '\n'.join(L) + '\n'); return 0, f"{row['name']}: " + (f"now {a[2]}" if a[0] == 'replace' else f"taken out; its restart file {row['file']} goes to {p['folders.archive']}/ when it is no longer needed")


def role(p, a):
    f = next((f for f in (p.folder('restart', 'roles', (a or [''])[0] + '.md'), os.path.join(REPO, 'roles', (a or [''])[0] + '.md')) if os.path.isfile(f)), None)
    if not f: return 1, 'roles: ' + ', '.join(sorted(x[:-3] for x in os.listdir(os.path.join(REPO, 'roles')) if x.endswith('.md')))
    k = a[1].lower() if len(a) > 1 else ''; x = next((x for x in p.papers if x['key'].lower() == k), None)
    if k and not x: return 1, 'papers: ' + ', '.join(y['key'] for y in p.papers)
    return 0, f"(`agraph` in this text means {os.path.join(p.root, 'agraph')})\n" + filled(p, util.read(f), x)


def filled(p, text, paper=None):
    v = {**{f'folders.{k}': v for k, v in p['folders'].items()}, **{f'files.{k}': v for k, v in p['files'].items() if isinstance(v, str)}, 'project': p['project.name'], 'root': p.root, 'share': p['context.share'], 'escalate': p['checks.escalate_minutes'], 'repo': REPO,
         'paper': paper['title'] if paper else 'your paper', 'key': paper['key'] if paper else 'KEY', 'papers': '; '.join(f"{x['key']}: {x['title']}" + (f" ({x['subject']})" if x['subject'] else '') for x in p.papers) or 'none', 'draft': (paper or {}).get('draft') or 'the draft'}
    return re.sub(r'\{\{([\w.]+)\}\}', lambda m: str(v.get(m[1], m[0])), text)


def main(a):
    a = list(a); where = option(a, '--project'); c = a.pop(0) if a else 'help'
    if c in ('help', '-h', '--help'): print(__doc__); return 0
    if c == 'init':
        from . import init
        return say(init.main(a))
    p = project(where)
    if c == '_hook':
        from . import hooks
        hooks.run(p, a[0]); return 0
    if c == '_run':
        from . import jobs
        return jobs.run(p, a[0], a[1])
    if c in ('_loop', '_turn'):
        from . import loop
        loop.main(p, once=c == '_turn'); return 0
    if c == '_dry':
        from . import loop
        loop.dry(p); return 0
    if c == 'check':
        from . import check
        return say(check.main(p))
    if c == 'start': return say(start(p))
    if c == 'end': return say(end(p))
    if c in ('pause', 'stop', 'resume'): return say(switch(p, c))
    if c == 'status': return say(status(p))
    if c == 'main':
        ids = p.main_ids()
        if not a: print('\n'.join(ids) or 'none'); return 0
        if a[0] not in ids[-1:]: util.append(p.file('main_id'), a[0] + '\n')
        print(f'main session: {a[0]}'); return 0
    if c == 'agent': return say(agent(p, a))
    if c == 'role': return say(role(p, a))
    if c == 'handover':
        from . import handover
        if a[:1] == ['show']: print('\n\n'.join(f"{i} {r['name']} [{r['state']}{': ' + r['note'] if r.get('note') else ''}]\n{handover.message(p, r)}" for i, r in handover.requests(p).items()) or 'no requests'); return 0
        if a[:1] in (['ready'], ['later']) and len(a) > 1: return say(handover.say(p, a[0], a[1], ' '.join(a[2:])))
        print('usage: agraph handover show | ready "Name" | later "Name" "reason"'); return 1
    if c == 'wake':
        from . import agents
        S = agents.waking(p); print('\n'.join(f"{x['id']} {x['name']} [{x['state']}]: {x['text']}" for x in S) or 'nobody to wake'); return 0
    if c == 'wait':
        from . import wait
        g = option(a, '--agent')
        if not a or a[0] not in ('ops', 'main', 'page', 'jobs', 'files'): print(wait.__doc__); return 1
        try: return say(wait.main(p, a[0], a[1:], g))
        except KeyboardInterrupt: return 130
    if c == 'jobs':
        from . import jobs
        print('\n'.join(jobs.look(p)[1])); return 0
    if c == 'queue':
        from . import jobqueue
        s = util.load(p.q('state.json'), {}); it, odd = jobqueue.items(p); print('\n'.join([f"{s.get(x['name'], 'waiting'):10s} {x['name']}" + (f" after {' '.join(x['after'])}" if x['after'] else '') for x in it] + [f'NOT UNDERSTOOD {f}: {l}' for f, l in odd]) or 'empty'); return 0
    if c == 'settled':
        s = util.load(p.q('state.json'), {}); wrong = [n for n in a if s.get(n) not in ('failed', 'refused', 'settled')]
        for n in a:
            if n not in wrong: s[n] = 'settled'
        util.save(p.q('state.json'), s); print('settled: ' + ' '.join(n for n in a if n not in wrong) + (f"; not a failed job: {' '.join(wrong)}" if wrong else '')); return bool(wrong)
    if c == 'shell':
        from . import jobs
        return say(jobs.shell(p, a or ['list']))
    if c == 'entered':
        from . import steps
        return say(steps.enter(p, a))
    if c == 'checks':
        from . import loop
        print('\n'.join(t for t, _ in loop.collect(p).values()) or 'nothing to report'); return 0
    if c == 'draw':
        from . import loop
        E = []; loop.draw(p, E.append); print('\n'.join(E) or 'drawn: ' + p['folders.pages']); return bool(E)
    if c == 'uploaded':
        from . import web
        return say(web.uploaded(p, a))
    if c in ('save', 'backup'):
        from . import gitsave
        if c == 'save': print(gitsave.hourly(p, now=True)); return 0
        return say(gitsave.backup(p, '--full' in a))
    if c == 'hooks':
        from . import hooks
        if flag(a, '--install'): return say(hooks.install(p, agreed=flag(a, '--agreed')))
        _, new, lack = hooks.wanted(p); print(f'{hooks.settings(p)}: ' + ('missing: ' + ', '.join(lack) + '. Add them: agraph hooks --install' if lack else 'all there')); return bool(lack)
    print(f'no command {c}; agraph help'); return 1
