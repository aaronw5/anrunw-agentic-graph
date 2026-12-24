"""One place decides when an alert is said. A problem is said when it is found, again every checks.repeat_minutes while it lasts, and after checks.escalate_minutes to the
main session as well (except alerts about handovers, KEEP); when it has gone, the log says SOLVED. What was said is kept in queue/alerts.json, so that a new start of the loop does not say everything again.
queue/alerts.txt notifies the operations agent, queue/alerts_restart.txt the Restarter, queue/alerts_main.txt the main session (agraph wait ops | restart | main); queue/open.txt lists what is open now."""
import re, time
from . import util
TWICE = ('OLD', 'LAYOUT', 'IDLE', 'QUIET', 'EXTRA', 'DRAFT')          # said only when seen in two checks in a row
ONCE = ('LEVEL',)          # said once
KEEP = ('PREPARE', 'LATE', 'SUCCESSOR', 'ENDED', 'NO_SUCCESSOR', 'HELPER', 'LEVEL')          # stay with the one they were given to


def listing(p, A): util.write(p.q('open.txt'), ''.join(f"{util.utc(a['first'])} {a['text']}\n" for a in A.values() if a['said']))


def quickly(p, found):
    """Between two checks: what is new and cannot wait is said at once; whether something is solved is left to the next check."""
    A = util.load(p.q('alerts.json'), {}); found = {k: v for k, v in found.items() if k not in A}
    if found: update(p, {**{k: (a['text'], '') for k, a in A.items()}, **found}, quiet=set(A))


def update(p, found, now=None, quiet=()):
    """found: {key: (text, for whom)}; for whom: ops, restart, main, several joined by +; both = ops+main"""
    now = now or time.time(); A = util.load(p.q('alerts.json'), {}); repeat = p['checks.repeat_minutes'] * 60 - 30; new = []
    for k in [k for k in A if k not in found]:
        if A[k]['said']: util.append(p.q('log.txt'), f"{util.utc(now)} SOLVED {A[k]['text'][:160]}\n")
        del A[k]
    for k, (text, to) in found.items():
        text = re.sub(r'\s+', ' ', text).strip()
        if not text or k in quiet: continue
        a = A.setdefault(k, dict(first=now, said=0, seen=0, text=text)); a['seen'] += 1; a['text'] = text
        if k.split()[0] in TWICE and a['seen'] < 2 or a['said'] and (now - a['said'] < repeat or k.split()[0] in ONCE): continue
        long = now - a['first'] > p['checks.escalate_minutes'] * 60; line = f"{util.utc(now)} {'(open for ' + util.hm(now - a['first']) + ') ' if a['said'] else ''}{text[:400]}\n"; a['said'] = now; new.append(k)
        to = {'both': 'ops+main'}.get(to, to).split('+')
        if 'ops' in to: util.append(p.q('alerts.txt'), line)
        if 'restart' in to: util.append(p.q('alerts_restart.txt'), line)
        if 'main' in to or long and k.split()[0] not in KEEP: util.append(p.q('alerts_main.txt'), line)
    util.save(p.q('alerts.json'), A); listing(p, A); return new
