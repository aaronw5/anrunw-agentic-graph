"""The table of agents and the start of an agent. The table is changed only by these commands, so that the form of a row is always right."""
import os, re, time
from . import adapters, agents, handover, util


def files(p): return adapters.used(p)[-1]
def never(p, i): return files(p).has(i) and not util.load(files(p).file(i), {}).get('state')          # a row whose agent has not been started yet


def valid(p, i):
    if any(re.fullmatch(a.ids, i) for a in adapters.used(p)): return ''
    return f'"{i}" is no id of an agent of this project; ids look like this (regular expressions): ' + ', '.join(f'{a.title} {a.ids}' for a in adapters.used(p)) + '. Without an id: agraph agent add "<name>" ..., then agraph launch "<name>"'


def add(p, name, i=None, plain=None, does=None, then=None, file=None, role=None):
    if p.named(name): return 1, f'{name} is in the table already; a successor: agraph launch "{name}", or agraph agent replace "{name}" <new id>'
    if '|' in ''.join([name] + [x or '' for x in (plain, does, then, file)]): return 1, 'no | in the texts'
    if i and valid(p, i): return 1, valid(p, i)
    new = not i; i = i or files(p).new(name)
    if new or re.fullmatch(files(p).ids, i) and adapters.of(p, i) is files(p) and not files(p).has(i): files(p).report(i, name=name, parent=adapters.me(p) or 'main')
    r = file or f"{p['folders.agents']}/{re.sub(r'[^a-z0-9]+', '_', name.lower()).strip('_')}.md"; f = p.file('table')
    util.write(f, util.read(f).rstrip('\n') + f"\n| {name} | {i} | {plain or does or ''} | {does or plain or ''} | {r} | {then or ''} |\n")
    if not os.path.exists(p.at(r)):
        k = (p.named(name) or {}).get('paper'); part = f"Your role: `agraph role {role}{' ' + k if k else ''}`.\n" if role else ''
        util.write(p.at(r), f"# {name}\nNow: {'Not started yet.' if new else 'Has just started.'}\n## Task\n{part}{does or plain or ''}\n## State\n{util.utc()}: {'not started yet' if new else 'started'}.\n## Next\n\n## Closed\nEverything listed as closed in {p['files.rules']}.\n## Results\nNone.\n")
    return 0, f'{name} is in the table with the id {i}; notes file {r}' + (f'. Bring its section Next up to date, then: agraph launch "{name}"' if new else '')


def line(p, r):
    L = util.read(p.file('table')).splitlines(); return L, next(k for k, l in enumerate(L) if re.match(rf"^\| *{re.escape(r['row'])} *\| *{re.escape(r['id'])} *\|", l))


def replace(p, name, i):
    r = p.named(name)
    if not r: return 1, f'no row {name}'
    if valid(p, i): return 1, valid(p, i)
    L, k = line(p, r); L[k] = re.sub(r'^(\| *[^|]+\| *)' + re.escape(r['id']), lambda m: m[1] + i, L[k]); util.write(p.file('table'), '\n'.join(L) + '\n'); ended(p, r['id']); return 0, f"{r['name']}: now {i}"


def ended(p, i):          # what the row waited for is settled with its old id
    if os.path.exists(handover.due(p, i)): os.replace(handover.due(p, i), p.q('due_last.json'))


def remove(p, name):
    r = p.named(name)
    if not r: return 1, f'no row {name}'
    L, k = line(p, r); del L[k]; util.write(p.file('table'), '\n'.join(L) + '\n'); ended(p, r['id']); return 0, f"{r['name']}: taken out; its notes file {r['file']} goes to {p['folders.archive']}/ when it is no longer needed"


def program(p, r, name=None):
    """(adapter an agent of this row is started with, what is wrong)"""
    if name: a = next((a for a in adapters.used(p) if a.name == name), None); return a, '' if a else f"{name} is not among the programs of this project ({', '.join(a.name for a in adapters.used(p))}): agraph.toml, programs.use"
    return (adapters.first(p) if never(p, r['id']) else adapters.of(p, r['id'])), ''


def prompt(p, name, prog=None):
    r = p.named(name)
    if not r: return 1, f'no row {name}'
    a, wrong = program(p, r, prog); return (1, wrong) if wrong else (0, handover.prompt(p, r, a, not never(p, r['id'])))


def launch(p, name, prog=None, anyway=False):
    """Starts the first agent of a row, or the successor of the one that stands there, and enters its id. Where a script cannot start one, says how and prints the prompt."""
    r = p.named(name)
    if not r: return 1, f'no row {name}: agraph agent add "{name}" --plain "..." --does "..."'
    a, wrong = program(p, r, prog)
    if wrong: return 1, wrong
    i = r['id']; new = never(p, i); x = {} if new else next((x for x in agents.look(p)[0]['agents'] if x['id'] == i), {}); q = handover.requests(p).get(i) or {}
    if x.get('state') in ('WORKS', 'WAITS', 'LIMIT') and q.get('state') != 'ready' and not anyway: return 1, f"{r['name']} {i} is still there ({x['state']}); two agents on one task are never right. It hands over with agraph handover ready \"{r['name']}\"; if it is really gone: add --anyway"
    text = handover.prompt(p, r, a, not new); F = files(p)
    if a.can_start:
        j, how = a.start(r['name'], text)
        if not j: return 1, how
        if j != i: replace(p, r['name'], j)
        util.append(p.q('log.txt'), f"{util.utc()} started {r['name']} {j} with {a.title}\n"); return 0, f"{r['name']} is now {j}: {how}"
    if a is F:
        j = F.new(r['row']); F.report(j, name=r['name'], parent=adapters.me(p) or 'main', order=text[:1500])
        if j != i: replace(p, r['name'], j)
        then = f'Its id {j} stands in the table already.'
    else: then = f"Afterwards enter its id: agraph agent replace \"{r['name']}\" <new id>"
    return 0, f"Nothing has been started yet. {a.word('start')} {then}\n--- prompt ---\n{text}"


def report(p, name, state=None, context=None, until=None):
    """An agent says itself what it does. For agents whose program shows it, only the messages are printed."""
    from . import events, mail, remind
    i = adapters.who(p, name) if name else adapters.me(p); S = adapters.load(p, 'files').STATES
    if not i: return 1, f'no agent "{name or ""}" in {p["files.table"]}'
    if state not in S: return 1, 'usage: agraph report "<name>" ' + '|'.join(S) + ' [--context <per cent>] [--until <UTC time at which a usage limit ends, 2030-01-31T12:00>]'
    try: context = None if context is None else round(float(str(context).strip(' %'))); until = None if until is None else util.seconds((until.rstrip('Z') + ':00:00')[:19] if len(until.rstrip('Z')) < 19 else until)
    except ValueError: return 1, '--context is a number (per cent), --until a UTC time such as 2030-01-31T12:00'
    seen = next((a for a in adapters.used(p)[:-1] if (a.main() if i == 'main' else i in a.agents())), None); r = p.named(i) or {}
    if not seen: files(p).report(i, name='Main session' if i == 'main' else r.get('name'), state=state, context=context, resets=until)
    if context is not None and not seen: agents.look(p)          # the request to hand over comes at once
    t = '\n\n'.join(x for x in (mail.take(p, i), events.request(p, i) if state != 'done' else '', remind.take(p, i) if state != 'done' else '') if x)
    return 0, t or (f'noted; no messages' if not seen else f'no messages; what this agent does is seen by itself ({seen.title}), a report is not needed')


def context(p, name):
    i = adapters.who(p, name) if name else adapters.me(p) or 'main'
    if not i: return 1, f'no agent "{name}" in {p["files.table"]}'
    a, _ = adapters.target(p, i); r = a.filled(i)
    if not r: return 1, f'what fills this context is not known ({a.title})'
    s = sum(r['kinds'].values()) or 1; F = sorted(r['files'].items(), key=lambda x: -x[1][0])[:10]
    return 0, f"{name or i}: {r['tokens']} tokens at most. Shares of what came in and went out, by characters:\n" + '\n'.join(f'{100 * n / s:5.0f} %  {k}' for k, n in sorted(r['kinds'].items(), key=lambda x: -x[1])) + ('\nFiles read, characters and times: ' + ', '.join(f'{f} {n} ({k})' for f, (n, k) in F) + '\nLong files in parts: agraph show <file>' if F else '')


def programs(p):
    from . import handover
    out = []
    for a in adapters.used(p):
        out.append(f"{a.name}: {a.title}" + (' (program of the main session)' if a is adapters.first(p) else ''))
        out.append('  seen by itself: ' + (', '.join(a.knows) or 'nothing; its agents say what they do with agraph report') + f"; a script can {' and '.join([w for w, y in (('start', a.can_start), ('notify', a.can_notify)) if y]) or 'neither start nor notify'} its agents")
        try: lack = a.hooks.wanted()[1] if a.hooks else None
        except ValueError as e: lack = str(e)
        out.append('  hooks: ' + ('the program has none, or agraph does not use them; the loop does the work by the clock' if lack is None else lack if isinstance(lack, str) else 'installed in ' + a.hooks.file() if not lack else 'not installed (' + ', '.join(lack) + '): agraph hooks --install'))
        out += [f'  {k}: {a.word(k)}' for k in adapters.WORDS]
    return 0, '\n'.join(out)
