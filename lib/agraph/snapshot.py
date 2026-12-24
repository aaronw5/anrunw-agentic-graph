"""queue/main_snapshot.md: what the main session needs after its conversation has been shortened, and what nobody has to remember to write down. Everything in it is taken from files, nothing is judged.
Written by a hook right before the conversation is shortened (where the program has one) and by the loop at every check, so that a crash is covered too.
The notes file of the main session, written by itself, stays the main file; this one stands beside it. It is given to the main session by a hook of its own, because a program shows only about 10,000 characters of one hook."""
import os, re, time
from . import util
from .secrets import hidden
CUT = 9300


def file(p): return p.q('main_snapshot.md')
def short(t, n): t = hidden(re.sub(r'\s+', ' ', t)).strip(); return t if len(t) <= n else t[:n - 4] + ' ...'


def make(p, now=None):
    from .agent_list import AgentList
    now = now or time.time(); S = AgentList(p); m = S.facts.get('main') or {}; f = p.file('main'); made = os.path.getmtime(f) if os.path.exists(f) else 0; T = p.table(); name = {r['id']: r['name'] for r in T}
    W = m.get('words'); new = [w for w in W or [] if w['time'] > made]; state = {x['id']: x for x in util.load(p.q('agents.json'), {}).get('agents', [])}; clock = lambda t: util.utc(t)[11:16] + 'Z' if t else '?'
    head = [f"# Written by agraph {util.utc(now)}, beside {p['files.main']}; never edited by hand",
            f"{p['files.main']} is from {util.utc(made)}" + ('.' if W is None else f"; messages of the user since then: {len(new)}" + (' (bring it up to date from the list below first).' if new else '.'))]
    words = ['## Last messages of the user (oldest first; * = after the last change of the notes file)'] + ([f"{'* ' if w['time'] > made else '- '}{clock(w['time'])} {short(w['text'], 600)}" for w in W[-14:]] if W else ['not known: the program does not show them' if W is None else 'none'])

    def row(r):
        x = state.get(r['id'], {}); n = re.search(r'^Now: *(.+)', util.read(p.at(r['file'])) if r['file'] else '', re.M)
        return f"- {r['name']} {r['id']}: {x.get('state', 'unknown')}" + (f", {x['context']} % full" if x.get('context') is not None else '') + (f", {short(n[1], 110)}" if n else '')
    J = util.load(p.q('state.json'), {}); last = util.read(p.q('alerts_main.txt')).splitlines()[-4:]
    rest = ['## Last messages to agents'] + ([f"- {clock(s['time'])} to {name.get(s['to'], s['to'])}: {short(s['text'], 160)}" for s in (m.get('sent') or [])[-8:]] or ['none'])
    rest += ['## Agents'] + ([row(r) for r in T] or ['none']) + ['## Jobs not ended', ', '.join(sorted(k for k, v in J.items() if v == 'submitted')) or 'none', '## Latest alerts for the main session'] + ([short(l, 200) for l in last] or ['none'])
    size = lambda *L: sum(len(l) + 1 for x in L for l in x)
    while len(words) > 2 and size(head, words, rest) > CUT and size(words) > CUT / 2: del words[1]          # the oldest go first
    t = '\n'.join(head + words + rest); more = f"\n[cut here: the notes files of the agents stand in {p['folders.agents']}/]"
    return (t if len(t) <= CUT else t[:CUT - len(more)] + more) + '\n'


def write(p, now=None): util.write(file(p), make(p, now)); return file(p)
