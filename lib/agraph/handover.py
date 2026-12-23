"""The request to hand over. An agent whose context is above context.share per cent is asked once; it chooses the moment itself.
  asked   the check has found the agent full (queue/handover/<id>.json); the request reaches it through the hook, its wait loop, or the operations agent
  later   the agent is in the middle of something that cannot be interrupted, and says so
  ready   the agent has brought its restart file up to date and is at a good point; a successor can start
The request disappears when the row in the table of agents has a new id. LATE: asked more than checks.late_minutes ago and the restart file was not touched since. LOST: the agent has ended and its row still stands."""
import glob, os, re, time
from . import util
SECTIONS = ('Task', 'State', 'Next', 'Closed', 'Results')


def folder(p): return p.q('handover')
def file(p, i): return os.path.join(folder(p), i + '.json')
def requests(p): return {os.path.basename(f)[:-5]: util.load(f, {}) for f in glob.glob(glob.escape(folder(p)) + '/*.json')}
def missing(text): return [h for h in SECTIONS if not re.search(rf'^## {h}\b', text, re.M)]


def notice(p, D, now):
    """Called by the check of the agents: new requests, and requests that are settled."""
    rows = {r['id']: r for r in p.table()}; full = {x['id']: x for x in D['agents'] if x.get('name')}; R = requests(p)
    if not p.paused():
        for i, x in full.items():
            if x['context'] > p['context.share'] and i not in R and x['state'] not in ('ENDED', 'LIMIT'): util.save(file(p, i), dict(id=i, name=x['name'], file=x['file'], state='asked', asked=now, context=x['context'], told=0))
        m = D['main']
        if (m['context'] or 0) > p['context.share'] and 'main' not in R: util.save(file(p, 'main'), dict(id='main', name='Main session', file=p['files.main'], state='asked', asked=now, context=m['context'], told=0))
    for i, r in R.items():
        gone = i != 'main' and i not in rows; low = i == 'main' and (D['main']['context'] or 0) <= p['context.share'] or i in full and full[i]['context'] <= p['context.share'] and full[i]['state'] != 'ENDED'
        if gone or low: util.append(p.q('log.txt'), f"{util.utc(now)} handover of {r.get('name', i)} settled\n"); os.replace(file(p, i), p.q('handover_last.json'))


def message(p, r):
    """What the agent itself is told; statements about the project, because the text appears beside a tool result."""
    if r['id'] == 'main':
        return (f"Project note from agraph: the context of the main session is {r['context']} % full (this project hands over above {p['context.share']} %). What is known only from the conversation belongs into {r['file']}; "
                f"when that file is up to date, `{p.root}/agraph handover ready main` settles this note, and a compaction can come at any time: the file is loaded again after it.")
    return (f"Project note from agraph: your context is {r['context']} % full; agents of this project hand over to a fresh one above {p['context.share']} % (rules: {p['files.rules']}). You choose the moment: a scoring, a plan being stored or a file being changed is finished first, nothing new is begun. "
            f"At a good point: bring {r['file']} up to date ({', '.join(SECTIONS)}), run `{p.root}/agraph handover ready \"{r['name']}\"`, stop your own wait loops, and hand back with the first line HANDOVER. If it has to wait: `{p.root}/agraph handover later \"{r['name']}\" \"<reason>\"`.")


def find(p, name):
    for i, r in requests(p).items():
        if name in (i, r.get('name'), r.get('file')) or name.lower() == re.sub(r' \([^()]+\)$', '', r.get('name', '')).lower(): return i, r
    for r in p.table():          # nobody has asked, the agent hands over by its own decision
        if name in (r['id'], r['name'], r['file'], r['short']): return r['id'], dict(id=r['id'], name=r['name'], file=r['file'], state='asked', asked=time.time(), context=None, told=1)
    return None, None


def say(p, what, name, note=''):
    i, r = find(p, name)
    if not r: return 1, f'no agent and no request named {name}'
    f = p.at(r['file'])
    if what == 'ready':
        t = util.read(f)
        if not t: return 1, f"{r['file']} does not exist"
        if i != 'main' and missing(t): return 1, f"{r['file']} has no section {', '.join(missing(t))}"
        if r.get('context') is not None and os.path.getmtime(f) < r['asked']: return 1, f"{r['file']} has not been changed since the request ({util.utc(r['asked'])}); bring it up to date first"
    r.update(state=what, note=note, said=time.time()); util.save(file(p, i), r)
    return 0, f"{r['name']}: {what}" + ('. A successor will be started from ' + r['file'] if what == 'ready' and i != 'main' else '')


def alerts(p, D, now):
    """-> {key: (text, for whom)}"""
    out = {}; full = {x['id']: x for x in D['agents']}; late = p['checks.late_minutes'] * 60
    for i, r in requests(p).items():
        t = f"{r['name']} {i if i != 'main' else ''}".strip(); x = full.get(i, D['main'] if i == 'main' else {}); fresh = os.path.exists(p.at(r['file'])) and os.path.getmtime(p.at(r['file'])) > r['asked']
        if r['state'] == 'ready':
            if i != 'main': out['READY-TO-HAND-OVER ' + i] = (f"SUCCESSOR {t} is ready to hand over: start a fresh agent from {r['file']}, then agraph agent replace \"{r['name']}\" <new id>", 'ops')
        elif x.get('state') == 'ENDED': pass          # LOST says it
        elif r['state'] == 'asked' and now - r['asked'] > late and not fresh: out['LATE ' + i] = (f"LATE {t} was asked {util.hm(now - r['asked'])} ago to hand over and has not touched {r['file']}", 'main' if i == 'main' else 'ops')
        elif r['state'] == 'asked' and not r.get('told'): out['PREPARE ' + i] = (f"PREPARE {t} is {r['context']} % full and has not seen the request yet (it waits or works without tools): " + ('bring ' + r['file'] + ' up to date' if i == 'main' else f"replace it if {r['file']} is current, else send it the request (agraph handover show)"), 'main' if i == 'main' else 'ops')
    for x in D['agents']:
        if x['state'] == 'ENDED' and x.get('name'): out['LOST ' + x['id']] = (f"LOST {x['name']} {x['id']} has ended and its row still stands: start the successor from {x['file']}, or agraph agent remove \"{x['name']}\"", 'ops')
    return out
