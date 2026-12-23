"""What Claude Code runs by itself (settings file of the session folder; agraph hooks --install asks before it writes there).
SessionStart     after a compaction the main session gets its restart file again; a new session in the project folder is told how to go on
PostToolUse      runs in every agent too, and its input names the agent: a request to hand over appears beside the agent's next tool result
UserPromptSubmit after a usage limit the main session is told which agents to wake
Every hook does nothing in other sessions and ends quickly: hook.sh looks for a waiting request before Python is started."""
import json, os, shlex, sys, time
from . import agents, handover, util
from .config import REPO
EVENTS = ('SessionStart', 'PostToolUse', 'UserPromptSubmit')


def command(p, event): return f"{shlex.quote(os.path.join(REPO, 'lib', 'agraph', 'hook.sh'))} {event} {shlex.quote(p.root)} {shlex.quote(p['folders.queue'] + '/handover')}"
def settings(p): return os.path.join(p.session_folder(), '.claude', 'settings.json')


def wanted(p):
    """-> (settings as they are, as they would be, events that are missing). Other hooks and the hooks of other projects stay."""
    f = settings(p); old = util.load(f, None if os.path.exists(f) else {})
    if old is None: raise ValueError(f'{f} cannot be read; nothing is changed')
    new = json.loads(json.dumps(old)); lack = []
    for e in EVENTS:
        L = new.setdefault('hooks', {}).setdefault(e, []); c = command(p, e)
        if not any(h.get('command') == c for g in L for h in g.get('hooks', [])): L.append({'hooks': [{'type': 'command', 'command': c, 'timeout': 20}]}); lack.append(e)
    return old, new, lack


def install(p, agreed=False, ask=input):
    old, new, lack = wanted(p); f = settings(p)
    if not lack: return 0, f'the hooks are already in {f}'
    print(f'To be added to {f} (nothing that is there now changes):\n' + json.dumps({'hooks': {e: new['hooks'][e][-1:] for e in lack}}, indent=2))
    if not agreed:
        try: a = ask('Add this? [y/N] ')
        except EOFError: a = ''
        if a.strip().lower() not in ('y', 'yes'): return 1, 'nothing was changed. Without the hooks the main session reads its restart file itself after a compaction, and the operations agent passes on requests to hand over.'
    if os.path.exists(f): util.write(f + '.before_agraph_' + util.stamp(), util.read(f))
    util.write(f, json.dumps(new, indent=2) + '\n'); return 0, f'added to {f}'


def context(event, text): print(json.dumps({'hookSpecificOutput': {'hookEventName': event, 'additionalContext': text[:9900]}}))


def main(p, event, d):
    """d: what Claude Code writes to the standard input of a hook"""
    ids = p.main_ids(); agent = d.get('agent_id'); is_main = not agent and ids and d.get('session_id') == ids[-1]
    if event == 'PostToolUse':
        i = agent or ('main' if is_main else None); r = handover.requests(p).get(i) if i else None
        if not r or r['state'] == 'ready' or time.time() - (r.get('told') or 0) < p['checks.late_minutes'] * 60: return
        if r['state'] == 'later' and time.time() - r.get('said', 0) < p['checks.repeat_minutes'] * 60: return
        r['told'] = time.time(); util.save(handover.file(p, i), r); context(event, handover.message(p, r))
    elif event == 'SessionStart' and is_main and d.get('source') != 'startup':
        open_ = util.read(p.q('open.txt')).splitlines(); f = p['files.main']
        context(event, f"Loaded by agraph after \"{d.get('source')}\": {f} of the project {p['project.name']} in {p.root}. It goes with the summary; where they differ, the newer entry counts.\n\n{util.read(p.file('main'))[:8500]}\n\n"
                f"Loop: {p.paused() or 'running'}" + ('' if (util.age(p.q('alive')) or 1e9) < 1200 else ' (but its process has stopped: agraph start)') + f". Open alerts: {len(open_)}\n" + '\n'.join(open_[-5:]) + '\nThe wait loop "agraph wait main" may have to be started again.')
    elif event == 'SessionStart' and not agent and d.get('source') == 'startup' and os.path.realpath(d.get('cwd') or '/') == p.root:
        context(event, f"This folder is the project {p['project.name']}, run with agraph. To be its main session: agraph main {d.get('session_id')}, then read {p['files.main']}. Otherwise nothing is to be done.")
    elif event == 'UserPromptSubmit' and is_main:
        S = agents.waking(p, util.load(p.q('agents.json'), {'agents': []})); S = [x for x in S if x['state'] in ('LIMIT', 'STOPPED')]
        if S: context(event, f'{len(S)} agents of the project {p["project.name"]} are stopped (usage limit or interruption) and only the main session can wake them, with SendMessage, in this order:\n' + '\n'.join(f"{x['id']} {x['name']}: {x['text']}" for x in S))


def run(p, event):
    try: main(p, event, json.load(sys.stdin))
    except Exception as e: util.append(p.q('errors.txt'), f'{util.utc()} hook {event} {e!r}\n')          # a hook never disturbs a session
