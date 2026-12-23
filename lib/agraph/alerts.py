"""One place decides when an alert is said. A problem is said when it is found, again every checks.repeat_minutes while it lasts, and after checks.escalate_minutes to the
main session as well; when it has gone, the log says SOLVED. What was said is kept in queue/alerts.json, so that a restart of the loop does not say everything again.
queue/alerts.txt wakes the operations agent, queue/alerts_main.txt the main session (agraph wait ops | main); queue/open.txt lists what is open now."""
import re, time
from . import util
TWICE = ('OLD', 'LAYOUT', 'IDLE', 'QUIET', 'EXTRA', 'DRAFT')          # said only when seen in two checks in a row


def update(p, found, now=None):
    """found: {key: (text, 'ops' | 'main' | 'both')}"""
    now = now or time.time(); A = util.load(p.q('alerts.json'), {}); repeat = p['checks.repeat_minutes'] * 60 - 30; new = []
    for k in [k for k in A if k not in found]:
        if A[k]['said']: util.append(p.q('log.txt'), f"{util.utc(now)} SOLVED {A[k]['text'][:160]}\n")
        del A[k]
    for k, (text, to) in found.items():
        text = re.sub(r'\s+', ' ', text).strip()
        if not text: continue
        a = A.setdefault(k, dict(first=now, said=0, seen=0, text=text)); a['seen'] += 1; a['text'] = text
        if k.split()[0] in TWICE and a['seen'] < 2 or a['said'] and now - a['said'] < repeat: continue
        long = now - a['first'] > p['checks.escalate_minutes'] * 60; line = f"{util.utc(now)} {'(open for ' + util.hm(now - a['first']) + ') ' if a['said'] else ''}{text[:400]}\n"; a['said'] = now; new.append(k)
        if to in ('ops', 'both'): util.append(p.q('alerts.txt'), line)
        if to in ('main', 'both') or long: util.append(p.q('alerts_main.txt'), line)
    util.save(p.q('alerts.json'), A); util.write(p.q('open.txt'), ''.join(f"{util.utc(a['first'])} {a['text']}\n" for a in A.values() if a['said'])); return new
