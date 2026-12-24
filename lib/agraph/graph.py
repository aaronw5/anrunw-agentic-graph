"""The agent graph: every agent at work and every one before, what it does, who directs it, what it waits for, what it wrote to whom; the loops that keep the project running;
where each paper stands in its round. Drawn from the conversations, the list of processes and the files of the loop: no agent reports itself. Look: pages/agents.html."""
import glob, hashlib, json, os, re, time
from . import clean, handover, util, web
from .config import REPO
from .agent_list import AgentList
WR, CH, RV = r'\b(writ|draft|appendix|figures)', r'\b(check|style|internal)', r'\bexternal|review'          # helpers of a lead, told apart by their description
ENDED = {'waiting': 'queued', 'ok': 'ended', 'failed': 'failed', 'refused': 'refused', 'settled': 'failed'}


def section(text, h):
    m = re.search(rf'^## {re.escape(h)}\b[^\n]*\n(.*?)(?=^## |\Z)', text, re.M | re.S); return m[1].strip() if m else ''


def now_line(text): m = re.search(r'^Now: *(.+)$', text[:1500], re.M); return m[1].strip()[:200] if m else ''          # under the title of a notes file


def each(s): return f'every {round(s)} seconds' if s < 60 else f'every {round(s / 60)} min' if s < 3600 else 'every hour' if s == 3600 else 'once a day' if s == 86400 else f'every {round(s / 3600)} hours'


def first(order):          # first sentence of the order an agent was given: "You write ..." -> "Writes ..."
    t = re.split(r'(?<=[.?!:])\s', order)[0].rstrip(':') if order else ''; t = re.sub(r'^You are (an?|the) ', lambda m: m[1].capitalize() + ' ', t)
    return re.sub(r'^You (?!are|will|can|must|may|have|only|do|should)(\w+)(?= )', lambda m: (m[1] if m[1].endswith('s') else m[1] + 's').capitalize(), t)[:220]


def loops(p, A, S, hist, paused):
    now = time.time(); c = p['checks']; mt = lambda f: os.path.getmtime(f) if os.path.exists(f) else None; tail = lambda f, n: [l for l in util.read(f).splitlines() if l.strip()][-n:][::-1]
    on = (util.age(p.q('alive')) or 1e9) < max(300, 4 * c['turn_seconds']); wait = lambda k: (util.age(p.q('waits', k + '.json')) or 1e9) < 90; share = p['context.share']; ck = c['every_minutes'] * 60; T = util.load(p.file('pipeline'), []); g = util.load(p.q('git.json'), {})
    def step(s):
        if glob.glob(p.at(s['done'])): return 'taken'
        w = [n for n in s['needs'] if not glob.glob(p.at(n))]; return 'waits for ' + ', '.join(w) if w else 'can start'
    R = handover.requests(p); word = {'asked': 'has been asked', 'later': 'asked to do it later', 'ready': 'is ready, a successor can start'}
    def L(id, a, b, name, every, text, last, alive, lines, h='Now', notifies=''): return dict(id=id, a=a, b=b, name=name, every=every, text=text, last=last, alive=alive, now=lines, h=h, notifies=notifies)
    out = [
        L('switch', 'you', 'main', 'Your switch', 'when you say so', 'You pause, stop or resume everything with one word. While it is paused no new jobs start and no alerts are raised; the main session tells every agent, and writes to them again when you resume. Jobs that run go on.', mt(p.q('PAUSED')) or mt(p.q('PAUSED.last')), wait('main'), [('Paused' if paused[0] == 'pause' else 'Stopped') if paused else 'Running'], notifies='Main session'),
        L('alarm', 'script', 'main', 'Urgent alerts', each(ck), f"Problems of the operations agent itself, steps that can start, and every problem that is still there after {c['escalate_minutes']} minutes go to the main session. A waiting program ends when a new line arrives, and that starts it again.", mt(p.q('alerts_main.txt')), wait('main'), tail(p.q('alerts_main.txt'), 5), 'Latest alerts', 'Main session'),
        L('steps', 'script', 'directors', 'Next steps', each(ck), 'Whoever plans an experiment or a round writes down at once which files will show that it is done and who does what then. The script compares the list with the files. When they are there it says so until the step has been taken, so nobody has to remember it.', mt(p.q('steps.txt')), on, [f"{s['step']}, {step(s)}: {s['say']}" for s in sorted(T, key=lambda s: {'can start': 0, 'taken': 2}.get(step(s), 1))], 'The list', 'Main session, then the director'),
        L('pages', 'script', 'pages', 'These pages', each(c['turn_seconds']), 'The script draws the pages new from what is really running. A waiting program notifies the page agent, which uploads them: at once when an agent starts, ends, needs help or is full, or when you pause; otherwise at regular times.', max([util.load(web.state(p, n), {}).get('uploaded_time', 0) for n in web.pages(p)]) or None, wait('page'), [], notifies='Page agent'),
        L('handover', 'script', 'agents', 'Handover', f'at {share} % full', f'Every agent has a limited memory. The script measures it. Above {share} % a request appears beside the next thing the agent does. The agent chooses the moment: it finishes its step, brings its notes up to date and says when it is ready; a fresh agent then goes on from the notes. Nothing is interrupted.', max([h['time'] for h in hist['handovers']], default=None), on, [f"{r['name']} {word[r['state']]}" + (f", {r['context']} % full" if r.get('context') else '') for r in R.values()] or ['No agent is above the limit'], 'Requests now', 'The agent, then operations'),
        L('limit', 'main', 'main', 'After a usage limit', 'when it happens', 'A usage limit stops all agents at once. The script recognises it, keeps jobs going, and when the limit is over gives the main session the list of the agents to notify, with a message for each.', max([S.facts[a['id']].get('limit') or 0 for a in A if a['id'] in S.facts], default=0) or None, on, [a['name'] for a in A if a['state'] == 'LIMIT'] or ['No agent is stopped by a limit'], 'Stopped now', 'Main session')]
    if p['git.on']: out.append(L('git', 'script', 'copies', 'Saved copies', each(p['git.every_minutes'] * 60), 'The script saves every change of texts, code and results in a history on this machine' + (f" and copies it to a second place {each(p['backup.every_hours'] * 3600)}" if p['backup.kind'] != 'none' else '; no second place is set up') + '. Nothing goes online.', g.get('saved'), on and bool(g), [f"Last copy in the second place {time.strftime('%d %B, %H:%M', time.localtime(g['copied']))}"] if g.get('copied') else []))
    out.append(L('alerts', 'script', 'ops', 'Checks and alerts', each(ck), 'Is every agent alive or waiting for something real? Are the notes current? Do the jobs make progress? Has one failed? Every problem notifies the operations agent and is said again until it is solved.', mt(p.q('notes.txt')), on and wait('ops'), tail(p.q('alerts.txt'), 6), 'Latest alerts', 'Operations'))
    if p['jobs.kind'] != 'none' or p['jobs.launcher']: out.append(L('jobs', 'script', 'cluster', 'Jobs', each(c['turn_seconds']), 'Agents write prepared jobs into a list. The script sends the next one when a place is free, waits for jobs that must come first, and notes how each one ended. It uses no agent, so work goes on when agents are stopped.', mt(p.q('ready.txt')), on, tail(p.q('log.txt'), 6), 'Latest entries', 'The agent that waits for the job'))
    return out


def data(p):
    from .jobqueue import items
    now = time.time(); S = AgentList(p); IDS = S.agents(); W = util.load(p.q('agents.json'), dict(agents=[], jobs={}, time=now, main={}, talk=[])); J = {j['name']: j for j in util.load(p.q('jobs.json'), [])}; rows = p.table(); state = {a['id']: a for a in W['agents']}; limit = p['context.share']
    fact = lambda i: S.facts.get(i, {}); born = lambda i: fact(i).get('born') or S.seen(i)
    for n, s in W['jobs'].items():          # the look at the jobs is a few minutes older than the record of the queue
        if s == 'submitted' and n not in J: J[n] = dict(name=n, mark='new', age=None, gpu=0)
        if s in ('ok', 'failed', 'refused', 'settled'): J.pop(n, None)
    Q = {x['name']: x for x in items(p)[0]}; home = {f: re.findall(re.escape(p['folders.agents']) + r'/[\w-]+\.md', util.read(p.q(f)))[:1] for f in {x['file'] for x in Q.values()}}
    record = [l.strip('| ') for l in util.read(p.file('jobs')).splitlines() if l.startswith('| ')]; word = lambda n, t: re.search(rf'(?<![\w-]){re.escape(n)}(?![\w-])', t)
    hf = p.q('history.json'); hist = util.load(hf, dict(now={}, handovers=[])); live = {r['id'] for r in rows}; keys = {x['key']: x for x in p.papers}; A = []
    for r in rows:
        i = r['id']; a = state.get(i, {}); old = hist['now'].get(r['name'])
        if old and old != i: hist['handovers'].append(dict(name=r['short'], time=born(i) or now, old=old, new=i))
        hist['now'][r['name']] = i; text = util.read(p.at(r['file'])) if r['file'] else ''; ops = r['short'].lower().startswith('operations')
        mine = [n for l in a.get('loops', []) for n in l['jobs']] + [n for n in list(J) + [k for k, v in W['jobs'].items() if v == 'waiting'] if word(n, text) or r['file'] in home.get(Q.get(n, {}).get('file'), [])]
        jobs = [dict(name=n, mark=J[n]['mark'].split()[0], age=J[n]['age']) if n in J else dict(name=n, mark='queued', age=None) for n in dict.fromkeys(mine) if n in J or W['jobs'].get(n) == 'waiting']
        A.append(dict(id=i, name=r['short'], plain=r['plain'], now=now_line(text), group='ops' if ops else r['paper'] or 'other', state=a.get('state', ''), context=a.get('context'), silent=a.get('silent'), summaries=a.get('summaries', 0), started=born(i), jobs=jobs, loops=a.get('loops', []), file=r['file'],
            notes=[[h, section(text, h)] for h in ('Task', 'State', 'Next', 'Results') if section(text, h)], notes_time=os.path.getmtime(p.at(r['file'])) if text else None))          # Closed is never shown
    util.save(hf, hist); alive = [a for a in W['agents'] if a['id'] not in live and a['id'] in IDS]          # helpers, reviewers, one-time questions
    for a in list(alive):          # and whoever waits for one of them
        q = S.parent(a['id'])
        while q in IDS and q not in live and all(q != x['id'] for x in alive): alive.append(dict(id=q, state='WAITS', context=None, loops=[])); q = S.parent(q)
    for a in alive: A.append(dict(id=a['id'], name=S.told(a['id']), plain=first(fact(a['id']).get('order', '')), group='', state=a['state'], context=a['context'], silent=a.get('silent'), summaries=a.get('summaries', 0), started=born(a['id']), loops=a['loops'], file='', notes=[], notes_time=None, jobs=[dict(name=n, mark=J[n]['mark'].split()[0], age=J[n]['age']) for l in a['loops'] for n in l['jobs'] if n in J]))
    ids = {a['id']: a for a in A}
    for a in A: q = S.parent(a['id']); a['parent'] = q if q in ids else 'main'
    for a in A:          # a helper stands with the agent that started it
        q = a
        while not q['group'] and q['parent'] in ids: q = ids[q['parent']]
        a['helper'] = not a['group']; a['group'] = a['group'] or (q['group'] if q['group'] != 'ops' else 'other') or 'other'
    taken = set()          # a job stands beside one agent only: the first that names it
    for a in A: a['jobs'] = [] if a['group'] == 'ops' else [j for j in a['jobs'] if not (j['name'] in taken or taken.add(j['name']))]
    director = {}          # 'parent' = who started an agent, 'boss' = whose work it does
    for a in A:
        if 'director' in a['name'].lower() and a['group'] in keys and not a['helper']: director.setdefault(a['group'], a['id'])
    for a in A:
        q = ids.get(a['parent']); d = director.get(a['group']); a['director'] = a['id'] == d
        if a['director']: a['name'] = 'Director of ' + keys[a['group']]['title']
        a['boss'] = 'main' if a['director'] or a['group'] == 'ops' else a['parent'] if q and q['group'] == a['group'] else d or ('main' if not q or q['group'] == 'ops' else a['parent'])
    kept, before, later = {}, {}, {}          # who followed whom: agents that wrote the same notes file, in the order of their start, and the handovers of the table
    for i in IDS:
        k = fact(i).get('kept') or {}; k = {f: n for f, n in k.items() if os.path.basename(f) not in ('README.md', os.path.basename(p['files.table']), os.path.basename(p['files.decisions']), 'RULES.md')}; own = ids[i]['file'] if i in ids and ids[i]['file'] else max(k, key=k.get) if k else ''
        if own: kept.setdefault(own, []).append(i)
    for K in kept.values():
        K.sort(key=lambda i: born(i) or 0)
        for x, y in zip(K, K[1:]):
            if (born(y) or 0) >= (S.seen(x) or 0) - 3 * 3600 and x not in ids: before[y] = x; later[x] = y
    for h in hist['handovers']: before[h['new']] = h['old']; later[h['old']] = h['new']
    def chain(i):
        o = []
        while i in before and before[i] not in o: i = before[i]; o.append(i)
        return o
    kids = {}
    for i in IDS: kids.setdefault(S.parent(i), []).append(i)
    named = {h['old']: h['name'] for h in hist['handovers']}
    everyone = sorted((dict(id=i, name=ids[i]['name'] if i in ids else named.get(i) or S.told(i), start=round(born(i) or 0), end=None if i in ids else round(S.seen(i) or 0), about=first(fact(i).get('order', '')), parent=S.parent(i) if S.parent(i) in IDS else 'main', before=before.get(i), later=later.get(i), kids=sorted(kids.get(i, []), key=lambda k: born(k) or 0)) for i in IDS), key=lambda x: -x['start'])
    name = {'main': 'Main session', **{a['id']: a['name'] for a in A}}; talk = {frozenset(x) for x in W.get('talk', []) if x[0] in name and x[1] in name and x[0] != x[1]}
    for a in A:
        a['from'] = name[a['parent']]; a['talks'] = sorted((next(iter(t - {a['id']})) for t in talk if a['id'] in t), key=lambda k: name[k]); a['before'] = chain(a['id'])
        a['sent'] = [dict(m, to=m['to'] if m['to'] in IDS or m['to'] == 'main' else '') for m in fact(a['id']).get('sent', [])][::-1]
    links = [sorted(t) for t in talk if not any(ids[x]['boss'] in t for x in t if x in ids)]
    shown = {j['name'] for a in A for j in a['jobs']} | {j for a in A for l in a['loops'] for j in l['jobs']}; shown |= {d for n in shown for d in Q.get(n, {}).get('after', [])} | set(J)
    jobs = {n: dict(mark=J[n]['mark'].split()[0] if n in J else ENDED.get(W['jobs'].get(n), ''), age=J.get(n, {}).get('age'), agent=next((a['id'] for a in A for j in a['jobs'] if j['name'] == n), None), **{k: Q.get(n, {}).get(k) or '' for k in ('line', 'file', 'note', 'after', 'cpu', 'mem')}, gpu=float(Q.get(n, {}).get('gpu') or 0) > 0, record=[l for l in record if word(n, l)][-3:]) for n in shown}
    lines = lambda f: [l for l in util.read(p.q(f)).splitlines()[1:] if l.strip()]; tail = lambda f, n: [l for l in util.read(p.q(f)).splitlines() if l.strip()][-n:][::-1]
    checks = dict(alerts=tail('alerts.txt', 20), main=tail('alerts_main.txt', 5), log=tail('log.txt', 12), loop=lines('steps.txt'), agents=[l for l in lines('agents.txt') if re.match(r'(LIMIT|STOPPED|STALLED|JOBS_ENDED|ENDED|ORPHAN)', l) or ' FULL ' in l], notes=lines('notes.txt'), jobs=[l for l in lines('jobs.txt') if re.match(r'(IDLE|QUIET)', l)], time=os.path.getmtime(p.q('notes.txt')) if os.path.exists(p.q('notes.txt')) else None)
    paused = p.paused().split(); rounds = []
    for x in p.papers:          # where each paper stands in its round, from the agents that are at work
        M = [a for a in A if a['group'] == x['key']]; lead = [a for a in M if re.search(r'\blead\b', a['name'], re.I)]; who = dict(director=[a['id'] for a in M if a['director']], lead=[a['id'] for a in lead]); used = set(who['director'] + who['lead'])
        for k, pat in (('reviews', RV), ('checks', CH), ('writer', WR)): who[k] = [a['id'] for a in M if a['id'] not in used and re.search(pat, a['name'], re.I)]; used |= set(who[k])
        n = [int(v) for a in M for v in re.findall(r'\bdraft (\d+)', a['name'] + ' ' + a['plain'])]; at = [k for k in ('writer', 'checks', 'reviews') if who[k]]
        rounds.append(dict(title=x['title'], at=at or (['lead'] if lead else ['director']), draft=max(n) if n else None, who=who, reviews=sorted(os.path.basename(f) for f in glob.glob(p.at(x['reviews']))) if x.get('reviews') else []))
    return dict(project=p['project.name'], papers=[[x['key'], x['title'] + (': ' + x['subject'] if x['subject'] else '')] for x in p.papers] + [['other', 'Other agents']], limit=limit, text=dict(you='Decide claims, scope and submission', main='Talks with you and directs the directors', note='Working notes. Numbers here can be early and not yet tested; tested results are on the experiments page.'),
        loops=loops(p, A, S, hist, paused), rounds=rounds, paused=dict(how=paused[0], since=util.seconds(paused[1])) if len(paused) > 1 else None, todo=section(util.read(p.file('main')), 'Waiting for the user'), links=links, time=now, main=dict(W.get('main', {}), talks=[k for k in name if k != 'main' and frozenset(('main', k)) in talk]), agents=A, jobs=jobs, usesjobs=p['jobs.kind'] != 'none' or bool(p['jobs.launcher']),
        checks=checks, experiments=[[f"Experiments, {x['title']}", web.link(p, web.experiments(x))] for x in p.papers] or [['Experiments', web.link(p, 'experiments')]], running=sum(j['mark'] not in ('WAITS', 'PAUSED') for j in J.values()), pending=sum(j['mark'] == 'WAITS' for j in J.values()), queued=sum(v == 'waiting' for v in W['jobs'].values()), handovers=hist['handovers'][::-1], all=everyone)


def draw(p):
    D = clean.clean(p, data(p)); html = util.read(os.path.join(REPO, 'pages', 'agents.html')).replace('__DATA__', json.dumps(D).replace('<', '\\u003c'))
    # the web copy is behind at once when an agent starts, ends, is stuck, is full or changes its director; everything else waits for that or for the regular upload
    sig = hashlib.md5(json.dumps([[a['id'], a['name'], a['state'] in ('STALLED', 'JOBS_ENDED', 'LIMIT', 'STOPPED', 'ENDED'), (a['context'] or 0) > D['limit'], a['boss']] for a in sorted(D['agents'], key=lambda a: a['id'])] + [D['paused']]).encode()).hexdigest()
    return web.publish(p, 'agents', html, sig)
