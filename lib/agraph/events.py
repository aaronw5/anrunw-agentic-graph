"""What is done at an event of an agent program. A program with hooks calls this at the event itself; without hooks the loop or a command does the same (docs/AUTOMATION.md has the table).
Every kind does nothing in sessions that do not belong to this project, and an error in here never disturbs a session."""
import json, os, re, subprocess, sys, time
from . import adapters, agents, commands, handover, mail, remind, snapshot, style, util
from .config import REPO


def spawn_text(p): return (f"Rule of this project on starting agents ({p['folders.agents']}/WHEN_TO_START_AN_AGENT.md): not for something that a few commands of your own settle, that a hook or the loop could do, or that an agent in {p['files.table']} already works on (write to it instead). "
    "Good reasons: long reading of which only the conclusion is needed, independent work beside yours, eyes that do not know your view. The order names the goal, what is known, the files, what counts as finished and what stays closed. A new agent is started by the one it works for: science agents and the writer of a paper by its director, directors and operations by the main session, helpers by the agent that needs them. The successor of an agent is started by the Restarter only.")


def reload_text(p, source, cut=9500):
    """What the main session needs after its conversation has been shortened; also printed by "agraph reload"."""
    o = util.read(p.q('open.txt')).splitlines(); f = p['files.main']; t = util.read(p.file('main')).strip(); on = 'running' if (util.age(p.q('alive')) or 1e9) < 1200 else 'its process has stopped: agraph start'
    head = f"Loaded by agraph ({source}): {f} of the project {p['project.name']} in {p.root}. It goes with the summary; where they differ, the newer entry counts.\n\n"
    tail = f"\n\nLoop: {p.paused() or on}. Open alerts: {len(o)}\n" + '\n'.join(l[:300] for l in o[-5:]) + '\nYour wait may have to be started again: agraph wait main'
    room = cut - len(head) - len(tail) if cut else None
    if room is not None and len(t) > room: more = f'\n[cut here: read the rest in {p.file("main")}]'; t = t[:max(0, room - len(more))] + more
    return head + t + tail


def changed(p, e, kind):
    """An agent has started, ended or met a limit: look and draw now instead of at the next turn of the loop."""
    util.append(p.q('agent_events.jsonl'), json.dumps(dict(time=util.utc(), event=kind, agent=e.get('agent'), error=e.get('error') or None)) + '\n')
    subprocess.Popen([sys.executable, os.path.join(REPO, 'agraph'), '--project', p.root, 'look', '--quietly'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def request(p, i):
    """The request to hand over, if it is time to say it to this agent"""
    r = handover.requests(p).get(i); now = time.time()
    if not r or r['state'] == 'ready' or now - (r.get('told') or 0) < p['context.remind_minutes'] * 60 or r['state'] == 'later' and now - r.get('said', 0) < p['checks.repeat_minutes'] * 60: return ''
    r.update(told=now, times=r.get('times', 0) + 1); util.save(handover.file(p, i), r); return handover.message(p, r)


def handle(p, a, kind, e):
    """a: adapter, e: dict(session, agent, source, cwd, file, command) -> ('note' | 'refuse', text) or None"""
    ids = p.main_ids(a.name); ours = bool(ids) and e.get('session') in ids; ours = ours or e.get('agent') in {r['id'] for r in p.table()} or e.get('session') in {r['id'] for r in p.table()}
    agent = e.get('agent') or (e.get('session') if e.get('session') in {r['id'] for r in p.table()} else None); is_main = not agent and bool(ids) and e.get('session') == ids[-1]; i = agent or ('main' if is_main else None)
    if kind == 'session' and e.get('source') in ('startup', '') and not agent and not ours and os.path.realpath(e.get('cwd') or '/') == p.root:
        return 'note', f"This folder is the project {p['project.name']}, run with agraph. To be its main session: {p.root}/agraph main {e.get('session')}, then read {p['files.main']}. Otherwise nothing is to be done."
    if not ours: return None
    if kind == 'session':
        if e.get('source') == 'startup' and not is_main: return None
        if is_main: return 'note', reload_text(p, e.get('source') or 'start')
        r = next((r for r in p.table() if r['id'] == i), None)
        return ('note', f"Note of this project from agraph: your conversation has been shortened. Your notes file is {r['file']}; what it says is newer than the summary.") if r and e.get('source') == 'compact' else None
    if kind == 'compact': return snapshot.write(p) and None if is_main else None
    if kind == 'snapshot': return ('note', util.read(snapshot.write(p))) if is_main else None          # written once more: a program may prepare a compaction minutes before it happens
    if kind == 'tool' and i: t = '\n\n'.join(x for x in (mail.take(p, i), request(p, i), remind.take(p, i)) if x); return ('note', t[:9500]) if t else None
    if kind == 'written' and e.get('file'): t = style.note(p, os.path.join(e.get('cwd') or p.root, e['file'])); return ('note', t[:4000]) if t else None
    if kind == 'prompt' and is_main:
        again = p.restarter()
        if again and any(x['id'] == again['id'] and x['state'] in ('WORKS', 'WAITS') for x in util.load(p.q('agents.json'), {}).get('agents', [])): return None          # the Restarter does it
        S = [x for x in agents.to_notify(p, util.load(p.q('agents.json'), {'agents': []})) if x['state'] in ('LIMIT', 'STOPPED')]; S = [x for x in S if not adapters.of(p, x['id']).can_notify]
        return ('note', f'{len(S)} agents of the project {p["project.name"]} are stopped by a usage limit or an interruption, and no script can reach them; the main session notifies them, in this order ({a.word("message")}):\n' + '\n'.join(f"{x['id']} {x['name']}: {x['text']}" for x in S)) if S else None
    if kind == 'spawn': return 'note', spawn_text(p)
    if kind == 'command':
        why = commands.reason(p, e.get('command') or '', e.get('cwd'))
        if why: util.append(p.q('forbidden.log'), json.dumps(dict(time=util.utc(), agent=i, refused=why, command=e['command'][:400])) + '\n'); return 'refuse', f"Refused by a rule of this project ({p['files.rules']}): {why}. Do not try it another way. Leave it as it is, or ask the main session, which asks the user."
    if kind in ('started', 'stopped', 'limit'): changed(p, e, kind)
    if kind == 'started' and e.get('agent'): remind.given(p, e['agent'])
    if kind == 'started' and not (a.reads and p['files.rules'] == 'AGENTS.md'): return 'note', util.read(p.file('rules'))[:9500]          # an agent gets the rules at its start
    return None


def run(p, program, kind):
    try:
        a = next(x for x in adapters.used(p) if x.name == program); d = json.load(sys.stdin); e = a.hooks.parse(kind, d); r = handle(p, a, kind, e)
        if r: print(a.hooks.answer(e.get('event'), *r))
    except Exception as x: util.append(p.q('errors.txt'), f'{util.utc()} hook {kind} {x!r}\n')
