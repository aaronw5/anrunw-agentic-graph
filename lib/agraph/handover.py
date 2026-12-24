"""Handing over to a fresh agent. An agent whose context is above context.share per cent is asked once; it chooses the moment itself.
  asked   the check has found the agent full (queue/handover/<id>.json); the request reaches it beside a tool result (hooks), with "agraph report" or at the end of its wait, and again every context.remind_minutes
  later   the agent is in the middle of something that cannot be interrupted, and says so
  ready   the agent has brought its notes file up to date and is at a good point; the file has been checked, and a successor can start
The request disappears when the row in the table of agents has a new id.
Who starts whom: the first agent of a row is started by the one it works for (config.py, boss()), every later one by the Restarter, a small agent on the first level below the main session that does nothing else:
a script cannot start an agent in every program, only the upper levels can start others, and a main session that is busy delays every start. Without a Restarter in the table the main session does its work;
the Restarter's own successor always comes from the main session. The Restarter does not become the boss of what it starts.
Alerts, all to the Restarter except HELPER and LEVEL:
  PREPARE    asked, but the agent has not seen the request yet
  LATE       asked more than checks.late_minutes ago, and the notes file was not touched since
  SUCCESSOR  ready: start the fresh agent
  ENDED       the agent has sent its final report and its row still stands          NO_SUCCESSOR  the same for more than checks.no_successor_minutes; to the main session as well
  START      the jobs or files this row waited for ("agraph agent later") are there: its next agent can start
  HELPER     an agent without a row is full: whoever started it lets it finish its piece and gives the rest to a fresh one
  LEVEL      an agent stands so low below the main session that it can start no helpers; its successor, started by the Restarter, stands higher
Times count only while the loop runs, is not paused, and no usage limit holds (queue/clock.json)."""
import glob, os, re, time
from . import adapters, util
SECTIONS = ('Task', 'State', 'Next', 'Closed', 'Results'); GAP = 2700          # a longer time between two looks means that the loop stood still


def folder(p): return p.q('handover')
def file(p, i): return os.path.join(folder(p), i + '.json')
def requests(p): return {os.path.basename(f)[:-5]: util.load(f, {}) for f in glob.glob(glob.escape(folder(p)) + '/*.json')}
def missing(text): return [h for h in SECTIONS if not re.search(rf'^## {h}\b', text, re.M)]


def lacking(text):
    """What a successor would miss in this notes file, in words"""
    M = missing(text); part = lambda h: (re.search(rf'^## {h}\b[^\n]*\n(.*?)(?=^## |\Z)', text, re.M | re.S) or ['', ''])[1]
    return ([f"no section {', '.join(M)}"] if M else []) + (['nothing under State'] if 'State' not in M and len(part('State').strip()) < 10 else []) \
        + (['no first step under Next (what to do, with which command or file)'] if 'Next' not in M and not re.search(r'^\s*(\d+\.|-|\*)\s*\S.{10,}', part('Next'), re.M) else [])


def due(p, i): return p.q('due', i + '.json')


def later(p, name, what, names):
    """The next agent of this row starts when these jobs have ended or these files are there: nobody waits for hours with a full context."""
    from .wait import now_, unknown
    r = p.named(name)
    if not r: return 1, f'no row {name}'
    if what not in ('jobs', 'files') or not names: return 1, 'usage: agraph agent later "Name" jobs <name> ... | files <path> ...'
    if what == 'jobs' and unknown(p, names): return 1, unknown(p, names)
    util.save(due(p, r['id']), dict(what=what, names=names, since=time.time()))
    return 0, f"{r['name']}: its next agent starts after " + ', '.join(now_(p, what, x) for x in names) + f". Write into {r['file']}, Next, what is to be done then; the present agent can end."


def waits(p, i):
    """-> (what the row waits for, what has come of it or '')"""
    from .wait import due as over
    d = util.load(due(p, i), None); return (f"{d['what']} {', '.join(d['names'])}", over(p, dict(d, paused='', lines=0))) if d else ('', '')


def clock(p, now=None, held=False):
    """Seconds the project has worked: pauses, usage limits and times without the loop are not in it."""
    f = p.q('clock.json'); c = util.load(f, None); now = now or time.time()
    if c is None: c = dict(time=now, clock=0, held=held)
    gap = now - c['time']
    if 0 < gap <= GAP and not held and not c['held'] and not p.paused(): c['clock'] += gap
    if gap > 0: c['time'] = now
    c['held'] = held or bool(p.paused()); util.save(f, c); return c['clock']


def notice(p, D, now):
    """Called by the check of the agents: new requests, and requests that are settled."""
    rows = {r['id']: r for r in p.table()}; full = {x['id']: x for x in D['agents'] if x.get('name')}; R = requests(p); share = p['context.share']; t = clock(p, now, bool(D['limit'])); m = D['main']
    if not p.paused():
        for i, x in full.items():
            if (x['context'] or 0) > share and i not in R and x['state'] not in ('ENDED', 'LIMIT'): util.save(file(p, i), dict(id=i, name=x['name'], file=x['file'], state='asked', asked=now, clock=t, context=x['context'], told=0))
        if (m['context'] or 0) > share and 'main' not in R: util.save(file(p, 'main'), dict(id='main', name='Main session', file=p['files.main'], state='asked', asked=now, clock=t, context=m['context'], told=0))
    for i, r in R.items():
        c = m['context'] if i == 'main' else full[i]['context'] if i in full else None; gone = i != 'main' and i not in rows
        low = c is not None and c <= share and r.get('context') is not None and (i == 'main' or full[i]['state'] != 'ENDED')
        if gone or low or i == 'main' and r['state'] == 'ready' and c is None: util.append(p.q('log.txt'), f"{util.utc(now)} handover of {r.get('name', i)} settled\n"); os.replace(file(p, i), p.q('handover_last.json'))


def message(p, r):
    """What the agent itself is told; statements about the project, because the text may appear beside a tool result."""
    if r['id'] == 'main':
        return (f"Note of this project from agraph: the context of the main session is {r['context']} % full (this project hands over above {p['context.share']} %). What is known only from the conversation belongs into {r['file']}; "
                f"when that file is up to date, `{p.root}/agraph handover ready main` settles this note. After that a compaction can come at any time, or a new main session goes on from the file.")
    return ((f"Reminder {r['times']}. " if r.get('times', 0) > 1 else '') + f"Note of this project from agraph: your context is {r['context']} % full; agents of this project hand over to a fresh one above {p['context.share']} % (rules: {p['files.rules']}). You choose the moment: a scoring, a plan being stored or a file being changed is finished first, nothing new is begun. "
            f"At a good point: bring {r['file']} up to date ({', '.join(SECTIONS)}), run `{p.root}/agraph handover ready \"{r['name']}\"`, stop your own waits, and end with a final report whose first line is HANDOVER. If it has to wait: `{p.root}/agraph handover later \"{r['name']}\" \"<reason>\"`.")


def find(p, name):
    R = requests(p)
    if name.lower() in ('main', 'main session'): return 'main', R.get('main') or dict(id='main', name='Main session', file=p['files.main'], state='asked', asked=time.time(), clock=0, context=None, told=1)
    r = p.named(name); i = r['id'] if r else next((i for i, x in R.items() if name in (i, x.get('name'), x.get('file'))), None)
    if not i: return None, None
    return i, R.get(i) or dict(id=i, name=r['name'], file=r['file'], state='asked', asked=time.time(), clock=clock(p), context=None, told=1)          # nobody has asked: the agent hands over by its own decision


def say(p, what, name, note=''):
    i, r = find(p, name)
    if not r: return 1, f'no agent and no request named {name}'
    f = p.at(r['file'])
    if what == 'ready':
        t = util.read(f)
        if not t: return 1, f"{r['file']} does not exist"
        if i != 'main' and lacking(t): return 1, f"not ready, {r['file']} has {'; '.join(lacking(t))}"
        if r.get('context') is not None and os.path.getmtime(f) < r['asked']: return 1, f"{r['file']} has not been changed since the request ({util.utc(r['asked'])}); bring it up to date first"
    r.update(state=what, note=note, said=time.time()); util.save(file(p, i), r)
    return 0, f"{r['name']}: {what}" + ('. A successor will be started from ' + r['file'] if what == 'ready' and i != 'main' else '')


def works(p, r):
    b = p.boss(r); n = 'the main session' if b == 'main' else b
    return f"You work for {n}, whoever started you: tell it in one line that you have begun, send it results and questions ({p.root}/agraph tell \"{b}\"), and before you end tell it what it has to know; your final report goes to the one that started you. "


def prompt(p, r, a=None, successor=True):
    """The text an agent of the table is started with, the first one and every successor."""
    cmd = f'{p.root}/agraph'
    own = (f" Nobody sees what you do unless you say it: run {cmd} report \"{r['name']}\" working when you begin and after every step (add --context <per cent> if you can see how full your context is), waiting before a wait, done at the very end. It also prints the messages for you." if a and a.name == 'files' else '')
    return (f"You are \"{r['name']}\" in the research project {p['project.name']} (folder {p.root})" + (f", successor of {r['id']}" if successor else '') + f". Read {p['folders.agents']}/README.md, {p['files.rules']} and your notes file {r['file']}, and go on from its section Next. "
            f"The command of the project is {cmd}; {cmd} help lists what it can do. {works(p, r)}What the notes file names under Closed stays closed. Keep the notes file up to date after every step. "
            f"Your report, at the end or when you hand over: what failed first, then what was found, with the files.{own}")


def alerts(p, D, now):
    """-> {key: (text, for whom)}"""
    out = {}; rows = {r['id']: r for r in p.table()}; full = {x['id']: x for x in D['agents']}; late = p['checks.late_minutes'] * 60; t = clock(p, now, bool(D['limit'])); share = p['context.share']
    again = p.restarter(); who = lambda i: 'restart' if again and i not in ('main', again['id']) else 'main'
    def begin(r): return f"agraph launch \"{r['name']}\" starts it or prints the prompt"
    for i, r in requests(p).items():
        n = f"{r['name']} {i if i != 'main' else ''}".strip(); x = full.get(i, D['main'] if i == 'main' else {}); fresh = os.path.exists(p.at(r['file'])) and os.path.getmtime(p.at(r['file'])) > r['asked']; waited = t - r.get('clock', t)
        if waits(p, i)[0]: continue          # START says it
        if r['state'] == 'ready':
            if i in rows: out['SUCCESSOR ' + i] = (f"SUCCESSOR {n} is ready to hand over, its notes file has been checked: {begin(rows[i])}", who(i))
        elif x.get('state') == 'ENDED': pass          # ENDED says it
        elif r['state'] == 'asked' and waited > late and not fresh: out['LATE ' + i] = (f"LATE {n} was asked {util.hm(waited)} ago to hand over and has not touched {r['file']}", who(i))
        elif r['state'] == 'asked' and not r.get('told'): out['PREPARE ' + i] = (f"PREPARE {n} is {r['context']} % full and has not seen the request yet (it waits or works without tools): " + ('bring ' + r['file'] + ' up to date' if i == 'main' else f"replace it if {r['file']} is current, else send it the request (agraph handover show)"), who(i))
    gone = util.load(p.q('back.json'), {}); gone = {x['id']: gone.get(x['id'], t) for x in D['agents'] if x['state'] == 'ENDED' and x.get('name')}; util.save(p.q('back.json'), gone)
    for i, since in gone.items():
        r = rows.get(i)
        if not r: continue
        lost = t - since > p['checks.no_successor_minutes'] * 60; end = f"start the successor ({begin(r)}), or take the row out if the task is finished: agraph agent remove \"{r['name']}\""
        out[('NO_SUCCESSOR ' if lost else 'ENDED ') + i] = ((f"NO_SUCCESSOR {r['name']} {i} has sent its final report {util.hm(t - since)} ago and nobody has followed it: " if lost else f"ENDED {r['name']} {i} has sent its final report: ") + end, 'restart+main' if lost and who(i) == 'restart' else who(i))
    for i, r in rows.items():
        over = waits(p, i)[1]
        if over and full.get(i, {}).get('state') != 'WORKS': out['START ' + i] = (f"START {r['name']}: {over}. {begin(r)}", who(i)); out.pop('ENDED ' + i, None)
    from .agents import low
    for x in D['agents']:
        if x.get('name'):
            if low(x) and x['state'] != 'ENDED': out['LEVEL ' + x['id']] = (f"LEVEL {x['name']} {x['id']} stands on level {x['level']} and can start no helpers: if it needs one, the agent that started it does it. Its successor will stand higher", 'ops')
        elif (x['context'] or 0) > share and x['state'] != 'LIMIT':
            q = next((k for k in x.get('above') or [] if k in rows), None); boss = f"{rows[q]['name']} {q}" if q else 'the main session' if not x.get('above') else 'whoever goes on with the task of the agent that started it'
            out['HELPER ' + x['id']] = (f"HELPER \"{x.get('what') or 'no title'}\" {x['id']} is {x['context']} % full: {boss} lets it finish its piece and gives the rest to a fresh one", 'ops' if x.get('above') else 'main')
    return out
