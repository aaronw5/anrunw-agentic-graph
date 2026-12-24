"""agraph: run a research project with many agents, whatever program they run in.

Project
  init <folder> [--name N] [--paper KEY:Title[:subject]] ... [--program claude_code|codex|files] ... [--jobs none|local|kubernetes]     set up a new project
  check                       what is missing or wrong in the setup
  start | end                 start or end the loop (one process on this machine)
  status                      the loop, the agents, open alerts
  pause | stop | resume       the user's switch: no new jobs and no alerts; the main session tells the agents
  programs                    the programs of this project: what agraph sees of each, how to start, message and stop an agent there
Agents
  main this | <session id> [--program X]       this session is the main session from now on
  reload                      the notes file of the main session and what is open; read it after the conversation was shortened
  agent add "Name (P1)" [<id>] --plain "for the user" --does "details" [--role R] [--then "what follows"] [--file agents/x.md]
  agent replace "Name" <new id>       agent remove "Name"
  agent later "Name" jobs <name> ... | files <path> ...       the next agent of this row starts when these have ended or are there
  launch "Name" [--program X] [--anyway]      start the agent of a row, or its successor; where a script cannot, it prints the prompt and says how; --anyway: although the old one still looks alive
  prompt "Name"               only the text an agent of this row is started with
  role <role> [paper key]     what somebody in this role does: main, director, writer (in charge of a draft), writing_helper, operations, restarter, page, science, style_editor, reviewer, internal_reviewer, proposals
  skill [<name>]              how a piece of work that comes back is done: start-agent, cluster-job, test-plan, change-page, publish-repository, paper-writing-loop       skills [--install]      put them where the programs look for them
  tell "Name" "text" [--from "your name"]      a message to an agent, or to main          inbox ["your name"]      your unread messages
  report "your name" working | waiting | done | limit | stopped [--context <per cent>] [--until <UTC time>]      for agents whose program agraph cannot watch
  context ["Name"]            what has filled the context of an agent, as far as its program shows it
  handover show | ready "Name" | later "Name" "reason"
  snapshot                    the user's last messages, the agents and the jobs, taken from files (queue/main_snapshot.md)
  notify [--send]              which agents are stopped, and what to write to each; --send writes to those that a script can reach
  wait ops | main | restart | page | message | jobs <name> ... | files <path> ... [--agent "your name"] [--any] [--minutes N] [--then-notify]      ends when there is something to do; details: agraph wait
Work
  jobs                        look at the running jobs           queue        every queued job and its state
  settled <job> ...           a failed job has been dealt with
  shell start|run|stop <agent> [command] | shell list           interactive pod for a short check
  entered <result file> ...   the result is written in STATE.md
  allowed "<command>"         is this command allowed here? (exit 1 = no)       allowed --accept   the present remote branches are right
  style [file ...]            places in texts for the user that should be read again
  show <file> [word ...]      headings of a long file with their sizes, or only the sections named; /text finds lines
  checks                      run all checks now, without raising alerts
  draw [--to <folder>]        draw the web pages now; --to: into another folder, to look at a changed version             look         look at the agents now and draw
  uploaded <page> <version>   after an upload of a page
  leaks <folder> [--staged]   may this git repository be made public? private words, home folders, addresses, ids and keys in files, history and messages
Papers (docs/DRAFTS.md)
  draft [<paper>]             compile and draw the page of the draft now
  serve [--port N]            the pages in a browser on this machine; what is saved on the page of a draft goes into the paper
  edits in <paper> <file>     changes saved in the database of a page on the web, as the page agent has read them
  overleaf join <paper> | sync [<paper>] | dry <paper> | resolved <paper>      a paper and its Overleaf project; join: the first time, by the user
Upkeep
  save | backup [--full]      commit now | copy the repository to the backup place now
  hooks [--install]           what the programs should run by themselves; asks before it changes a settings file
Everywhere: --project <folder>, otherwise the project of the current folder. Settings: agraph.toml; all of them with their defaults: lib/agraph/defaults.toml"""
import os, re, subprocess, sys, time
from . import util
from . import adapters
from .config import REPO, SeveralRows, project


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
    from . import jobs, loop
    if jobs.refusal(p): return 1, jobs.refusal(p)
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
        text = 'running again; the main session writes to the agents (agraph role main, "Pause and stop")'
    else: util.write(f, f'{what} {util.utc()}\n'); text = f"{what}: no new jobs from now on; the main session tells the agents. Jobs that run go on."
    util.append(p.q('log.txt'), f'{util.utc()} {what} by the user\'s switch\n'); return 0, text


def status(p):
    from . import agents, loop
    busy, f = loop.running(p)
    if f: f.close()
    _, L = agents.look(p); o = util.read(p.q('open.txt')).splitlines()
    return 0, '\n'.join([f"{p['project.name']}: {'PAUSED (' + p.paused() + ')' if p.paused() else 'on'}; loop {'running' if busy else 'NOT running: agraph start'}"] + [l[:150] for l in L] + [f'{len(o)} open alerts'] + ['  ' + l[:200] for l in o])


def agent(p, a):
    from . import table
    v = {k: option(a, '--' + k) for k in ('plain', 'does', 'then', 'file', 'role')}
    if a[:1] == ['add'] and len(a) in (2, 3): return table.add(p, a[1], a[2] if len(a) > 2 else None, **v)
    if a[:1] == ['replace'] and len(a) == 3: return table.replace(p, a[1], a[2])
    if a[:1] == ['remove'] and len(a) == 2: return table.remove(p, a[1])
    if a[:1] == ['later'] and len(a) > 3:
        from . import handover
        return handover.later(p, a[1], a[2], a[3:])
    return 1, 'usage: agraph agent add "Name (P1)" [<id>] --plain "..." --does "..." | replace "Name" <new id> | remove "Name" | later "Name" jobs <name> ... | later "Name" files <path> ...'


def main_session(p, a):
    prog = option(a, '--program'); names = [x.name for x in adapters.used(p)]
    if not a: return 0, '\n'.join(p.main_ids()) or 'none'
    if prog and prog not in names: return 1, f"{prog} is not among the programs of this project ({', '.join(names)})"
    i = a[0]
    if i == 'this':
        x = next((x for x in adapters.used(p) if x.here()[0] and prog in (None, x.name)), None)
        if not x: return 1, 'the environment does not say which session this is: agraph main <session id>' + (' (a program that reports itself needs no id: agraph report main working)' if names[0] == 'files' else '')
        prog, i = x.name, x.here()[0]
    prog = prog or names[0]; line = f'{prog} {i}'; L = util.read(p.file('main_id')).splitlines()
    if not L or L[-1] not in (line, i): util.append(p.file('main_id'), line + '\n')
    return 0, f'main session: {i} ({prog})'


def tell(p, a):
    from . import mail
    sender = option(a, '--from'); me = adapters.who(p, sender) if sender else adapters.me(p)
    if len(a) != 2: return 1, 'usage: agraph tell "<name>" "<text>" --from "<your name>"'
    if not me: return 1, f'no agent "{sender}"' if sender else 'who writes? Add --from "<your name>" (the main session: --from main)'
    to = adapters.who(p, a[0]); return (0, mail.tell(p, to, a[1], me)) if to else (1, f'no agent "{a[0]}" in {p["files.table"]}')


def allowed(p, a):
    from . import commands
    if flag(a, '--accept'): return commands.accept(p)
    if not a: return 0, 'not allowed here: ' + ('; '.join(commands.said(p)) or 'nothing is named')
    why = commands.reason(p, ' '.join(a), os.getcwd()); return (1, f"not allowed: {why} ({p['files.rules']}). Leave it, or ask the main session, which asks the user.") if why else (0, 'allowed')


def styled(p, a):
    from . import style
    r = {f: o for f in a for o in [style.check(p, os.path.abspath(f))] if o} if a else style.look(p); return int(bool(r)), '\n'.join(f'{f}: {o}' for f, L in r.items() for o in L) or 'nothing found; read it once as the user would'


def look(p, quietly):
    from . import agents, loop
    E = []
    try: D, L = agents.look(p); loop.draw(p, E.append)
    except Exception as e: L = []; E.append(repr(e))
    if quietly and E: util.append(p.q('errors.txt'), f"{util.utc()} look {' '.join(E)}\n"); return 1, ''
    return int(bool(E)), '' if quietly else '\n'.join(L + E)


def hooked(p, a):
    H = [x for x in adapters.used(p) if x.hooks]; install = flag(a, '--install'); agreed = flag(a, '--agreed'); rc, out = 0, []
    for x in H:
        try:
            if install: c, t = x.hooks.install(agreed)
            else: lack = x.hooks.wanted()[1]; c = int(bool(lack)); t = f'{x.hooks.file()}: ' + ('missing: ' + ', '.join(lack) + '. Add them: agraph hooks --install' if lack else 'all there')
        except ValueError as e: c, t = 1, str(e)
        rc = max(rc, c); out.append(f'{x.title}: {t}')
    return rc, '\n'.join(out) or 'no program of this project has hooks; the loop does the same work by the clock'


def role(p, a):
    prog = option(a, '--program')
    n = (a or [''])[0]; own = ['lead', 'writer'] if n in ('lead', 'writer') else [n]          # "lead": the name of the writer in older projects
    f = next((f for f in [p.folder('agents', 'roles', x + '.md') for x in own] + [os.path.join(REPO, 'roles', own[-1] + '.md')] if os.path.isfile(f)), None)
    if not f: return 1, 'roles: ' + ', '.join(sorted(x[:-3] for x in os.listdir(os.path.join(REPO, 'roles')) if x.endswith('.md')))
    k = a[1].lower() if len(a) > 1 else ''; x = next((x for x in p.papers if x['key'].lower() == k), None)
    if k and not x: return 1, 'papers: ' + ', '.join(y['key'] for y in p.papers)
    return 0, f"(`agraph` in this text means {os.path.join(p.root, 'agraph')})\n" + filled(p, util.read(f), x, next((y for y in adapters.used(p) if y.name == prog), None))


def filled(p, text, paper=None, a=None):
    """{{...}} in roles and templates; {{how.start}} and the like say how the program of the reader does it"""
    a = a or adapters.mine(p)
    v = {**{f'folders.{k}': v for k, v in p['folders'].items()}, **{f'files.{k}': v for k, v in p['files'].items() if isinstance(v, str)}, **{f'how.{k}': a.word(k).rstrip('.') + '.' for k in adapters.WORDS}, 'program': a.title, 'project': p['project.name'], 'root': p.root, **{k: v for k, v in p['context'].items()}, 'escalate': p['checks.escalate_minutes'], 'repo': REPO,
         'paper': paper['title'] if paper else 'your paper', 'key': paper['key'] if paper else 'KEY', 'papers': '; '.join(f"{x['key']}: {x['title']}" + (f" ({x['subject']})" if x['subject'] else '') for x in p.papers) or 'none', 'draft': (paper or {}).get('draft') or 'the draft'}
    return re.sub(r'\{\{([\w.]+)\}\}', lambda m: str(v.get(m[1], m[0])), text)


def main(a):
    try: return command(a)
    except SeveralRows as e: print(e); return 1


def command(a):
    a = list(a); where = option(a, '--project'); c = a.pop(0) if a else 'help'
    if c in ('help', '-h', '--help'): print(__doc__); return 0
    if c == 'init':
        from . import init
        return say(init.main(a))
    if c == 'show':
        from . import show
        return say(show.main(*a) if a else (1, show.__doc__))
    p = project(where)
    if c == '_hook':
        from . import events
        events.run(p, a[0], a[1]); return 0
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
    if c == 'main': return say(main_session(p, a))
    if c == 'reload':
        from . import events
        print(events.reload_text(p, 'agraph reload', None)); return 0
    if c in ('launch', 'prompt', 'report', 'programs', 'context'):
        from . import table
        if c == 'context': return say(table.context(p, a[0] if a else None))
        if c == 'programs': return say(table.programs(p))
        if c == 'report': ctx = option(a, '--context'); until = option(a, '--until'); return say(table.report(p, a[0] if len(a) > 1 else None, a[-1] if a else None, ctx, until))
        prog = option(a, '--program'); anyway = flag(a, '--anyway')
        if len(a) != 1: print(f'usage: agraph {c} "<name>" [--program X]' + (' [--anyway]' if c == 'launch' else '')); return 1
        return say(table.launch(p, a[0], prog, anyway) if c == 'launch' else table.prompt(p, a[0], prog))
    if c == 'tell': return say(tell(p, a))
    if c == 'inbox':
        from . import mail
        i = adapters.who(p, a[0]) if a else adapters.me(p)
        if not i: print('whose? agraph inbox "<your name>"'); return 1
        print(mail.take(p, i) or 'no messages'); return 0
    if c == 'allowed': return say(allowed(p, a))
    if c == 'style': return say(styled(p, a))
    if c == 'look': return say(look(p, flag(a, '--quietly')))
    if c == 'agent': return say(agent(p, a))
    if c == 'role': return say(role(p, a))
    if c in ('skill', 'skills'):
        from . import skills
        put = flag(a, '--install'); return say(skills.shown(p) if c == 'skills' and not put else skills.main(p, a, put))
    if c == 'leaks':
        from . import leaks
        s = flag(a, '--staged'); return say(leaks.main(p, a, s))
    if c == 'handover':
        from . import handover
        if a[:1] == ['show']: print('\n\n'.join(f"{i} {r['name']} [{r['state']}{': ' + r['note'] if r.get('note') else ''}]\n{handover.message(p, r)}" for i, r in handover.requests(p).items()) or 'no requests'); return 0
        if a[:1] in (['ready'], ['later']) and len(a) > 1: return say(handover.say(p, a[0], a[1], ' '.join(a[2:])))
        print('usage: agraph handover show | ready "Name" | later "Name" "reason"'); return 1
    if c == 'snapshot':
        from . import snapshot
        print(util.read(snapshot.write(p))); return 0
    if c == 'notify':
        from . import agents
        if flag(a, '--send'): S = agents.notify(p); print('\n'.join(f"{x['name']} {x['id']}: {'notified, ' if done else 'not notified by this command. '}{how}" for x, done, how in S) or 'nobody to notify'); return int(any(not done for _, done, _ in S))
        S = agents.to_notify(p); print('\n'.join(f"{x['id']} {x['name']} [{x['state']}]: {x['text']}" for x in S) or 'nobody to notify'); return 0
    if c == 'wait':
        from . import wait
        g = option(a, '--agent'); m = option(a, '--minutes'); later = flag(a, '--then-notify'); one = flag(a, '--any')
        if not a or a[0] not in wait.KINDS or m and not re.fullmatch(r'\d+(\.\d+)?', m): print(wait.__doc__); return 1
        try: return say(wait.main(p, a[0], a[1:], g, float(m) if m else None, later, one))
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
        to = option(a, '--to')
        if to:
            to = os.path.abspath(to)
            if to == p.root or p.folder('pages') in (to, os.path.dirname(to)): print('--to names a folder of its own for the trial'); return 1
            p.c['folders'] = {**p['folders'], 'pages': os.path.relpath(to, p.root)}; p.trial = True
        E = []; loop.draw(p, E.append); print('\n'.join(E) or 'drawn: ' + p['folders.pages']); return bool(E)
    if c == 'draft':
        from . import draft, latex
        s = latex.one(p, a[0]) if a else None
        if a and not s: print('papers with a draft: ' + (', '.join(x.x['key'] for x in latex.papers(p)) or 'none')); return 1
        r = draft.draw(p, s.key if s else None, again=True); E = list(filter(None, r.values())) + list(draft.alerts(p).values()); print('\n'.join(E) or 'drawn: ' + (', '.join(p.rel(p.folder('pages', f'draft-{k}', 'index.html')) for k in r) or 'no paper has a draft yet')); return bool(E)
    if c == 'serve':
        from . import serve
        n = option(a, '--port'); return say(serve.main(p, int(n) if n and n.isdigit() else 8765))
    if c == 'edits':
        from . import edits, latex
        s = latex.one(p, a[1]) if a[:1] == ['in'] and len(a) == 3 else None
        if not s: print('usage: agraph edits in <paper> <file with the answer of the database | none>'); return 1
        print(f'{edits.read(s, a[2])} new'); return 0
    if c == 'overleaf':
        from . import overleaf
        return say(overleaf.command(p, a))
    if c == 'uploaded':
        from . import web
        return say(web.uploaded(p, a))
    if c in ('save', 'backup'):
        from . import gitsave
        if c == 'save': print(gitsave.hourly(p, now=True)); return 0
        return say(gitsave.backup(p, '--full' in a))
    if c == 'hooks': return say(hooked(p, a))
    print(f'no command {c}; agraph help'); return 1
