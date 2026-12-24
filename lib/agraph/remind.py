"""Reminders to agents that go on working: this is no handover (handover.py has that).
  notes   the notes file is behind the work: after context.notes_percent of the agent's context, or after context.notes_minutes if it has used at least context.notes_least per cent meanwhile;
          the main session: also when the user has written something meanwhile
  rules   lines of the rules file that have changed since this agent has last seen it
The loop decides and writes queue/remind/<id>.json; it reaches the agent beside its next tool result (hooks), with "agraph report" or at the end of its "agraph wait". What was seen and said: queue/remind/seen/<id>.json."""
import hashlib, os, re, time
from . import util


def file(p, i): return p.q('remind', i + '.json')
def memory(p, i): return p.q('remind', 'seen', i + '.json')
def version(p, text):
    """Keeps every version of the rules an agent may have seen -> its name"""
    k = hashlib.sha256(text.encode()).hexdigest()[:16]; f = p.q('remind', 'rules', k)
    if not os.path.exists(f): util.write(f, text)
    return k


def changed(old, new):
    bare = lambda l: re.sub(r'^\s*(?:\d+\.|[-*])\s+', '', l).strip(); was = {bare(l) for l in old.splitlines()}          # a new number is no change
    return [l.strip() for l in new.splitlines() if l.strip() and bare(l) not in was]


def given(p, i):
    """The agent has just got the whole rules file (hook at its start)."""
    f = memory(p, i); m = util.load(f, {}); m['rules'] = version(p, util.read(p.file('rules'))); util.save(f, m)


def behind(p, i, x, file, m, now, words):
    """Why the notes file should be written now, or ''. m: memory of this agent, changed here."""
    f = p.at(file); made = os.path.getmtime(f) if os.path.exists(f) else 0; c = x.get('context'); g = p['context']; age = now - made
    if m.get('made') != made or c is not None and c < (m.get('context') or 0) - 5: m.update(made=made, context=c, since=now, said=0)          # just written, or the conversation has been shortened: count from here
    if m.get('context') is None: m['context'] = c
    if now - m['said'] < g['remind_minutes'] * 60: return ''
    used = None if c is None else c - m['context']; long = now - m['since'] >= g['notes_minutes'] * 60; new = [w for w in words or [] if w['time'] > made]
    if used is not None and used >= g['notes_percent']: return f'{used} % of your context used since it was written'
    if new and age >= g['notes_minutes'] * 60: return f"messages of the user since it was written: {len(new)}"
    if used is not None and long and used >= g['notes_least'] and i != 'main': return f'{util.hm(now - m["since"])} of work since it was written'
    worked = now - (x.get('silent') or 0) * 60 - max(made, m['since'])
    if used is None and words is None and x.get('silent') is not None and worked >= g['notes_minutes'] * 60: return f'{util.hm(worked)} of work since it was written'          # its program does not say how full it is
    return ''


def text(p, i, file, why):
    if i == 'main': return (f"Note of this project from agraph: {file} is behind ({why}). Write it at the next pause: what was decided and why, what the user has been promised, what is open, the exact next step; only what matters now, the rest in {file[:-3]}_details.md. "
                            f"The user's last messages: {p['folders.queue']}/main_snapshot.md. This comes again every {p['context.remind_minutes']} minutes until it is done.")
    return (f"Note of this project from agraph: {file} is behind ({why}). After the step you are in, bring it up to date: State, Next with the exact first step, Closed, Results, decisions with their reason. Only what matters now stays there; what matters less goes to {file[:-3]}_details.md, what is finished or overruled leaves. "
            'Then go on with your work: this is no handover, and no report about it is needed.')


def look(p, D, facts, now=None):
    """Called at every look at the agents."""
    now = now or time.time(); share = p['context.share']; rules = util.read(p.file('rules')); k = version(p, rules); there = set()
    for x in [dict(D['main'], id='main', name='Main session', file=p['files.main'])] + D['agents']:
        i = x['id']; out = {}
        if not x.get('name') or not x.get('file') or i not in facts or x['state'] in ('ENDED', 'LIMIT', 'STOPPED', 'UNKNOWN', ''): continue
        there.add(i); f = memory(p, i); m = util.load(f, {}); old = dict(m)
        why = '' if p.paused() or i != 'main' and (x['context'] or 0) > share else behind(p, i, x, x['file'], m, now, facts[i].get('words'))          # above the share the request to hand over says it
        if why: out['notes'] = text(p, i, x['file'], why)
        m.setdefault('rules', k)
        if m['rules'] != k:
            L = changed(util.read(p.q('remind', 'rules', m['rules'])), rules)
            if L: out['rules'] = f"{p['files.rules']} has changed. These lines hold from now on; go on with your work, no answer is needed:\n" + '\n'.join(L)
            else: m['rules'] = k
        if m != old: util.save(f, m)
        if out: util.save(file(p, i), out)
        elif os.path.exists(file(p, i)): os.remove(file(p, i))
    d = p.q('remind')
    for f in os.listdir(d) if os.path.isdir(d) else []:          # agents that have ended
        if f.endswith('.json') and f[:-5] not in there: os.remove(os.path.join(d, f))


def take(p, i):
    """What is to be said to this agent now; it counts as said."""
    t = util.load(file(p, i), {})
    if not t: return ''
    try: os.remove(file(p, i))
    except OSError: return ''          # said by another call at the same moment
    f = memory(p, i); m = util.load(f, {})
    if 'notes' in t: m['said'] = time.time()
    if 'rules' in t: m['rules'] = version(p, util.read(p.file('rules')))
    util.save(f, m); return '\n\n'.join(t.values())
