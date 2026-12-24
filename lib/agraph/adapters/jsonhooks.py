"""Hooks of programs that keep them in a JSON settings file and give a hook its event as JSON on the standard input.
A hook only calls agraph sooner: everything it does is a command of agraph and is also done by the loop, by the clock (docs/AUTOMATION.md).
Kinds of events, the same for every program (events.py says what is done):
    session    a session begins, is opened again, or its conversation has been shortened ("source" says which)
    snapshot   the same moment, for a second text: a program shows only about 10,000 characters of one hook
    compact    the conversation of the main session is about to be shortened
    tool       an agent has just used a tool                      written     an agent has written a file
    prompt     the user has written to the main session           spawn       somebody is about to start an agent
    command    a shell command is about to run                    started, stopped, limit    an agent has started, ended, met a usage limit"""
import json, os, shlex
from .. import util
from ..config import REPO


class JsonHooks:
    EVENTS = ()          # (event of the program, matcher or None, kind)
    seconds = 20         # time limit of a hook

    def __init__(self, p, adapter): self.p = p; self.a = adapter
    def file(self): raise NotImplementedError          # the settings file
    def note(self): return ''          # what the user still has to do after the installation
    def command(self, kind): return ' '.join(shlex.quote(x) for x in (os.path.join(REPO, 'lib', 'agraph', 'hook.sh'), self.a.name, kind, self.p.root, self.p['folders.queue']))
    def entry(self, matcher, kind): return {**({'matcher': matcher} if matcher else {}), 'hooks': [{'type': 'command', 'command': self.command(kind), 'timeout': self.seconds}]}

    def wanted(self):
        """-> (settings as they would be, {event: entries that are missing}). Other hooks and the hooks of other projects stay."""
        f = self.file(); old = util.load(f, None if os.path.exists(f) else {})
        if not isinstance(old, dict): raise ValueError(f'{f} cannot be read; nothing is changed')
        new = json.loads(json.dumps(old)); lack = {}
        for event, matcher, kind in self.EVENTS:
            L = new.setdefault('hooks', {}).setdefault(event, []); x = self.entry(matcher, kind)
            if not any(h.get('command') == x['hooks'][0]['command'] for g in L for h in g.get('hooks', [])): L.append(x); lack.setdefault(event, []).append(x)
        return new, lack

    def install(self, agreed=False, ask=input):
        f = self.file(); new, lack = self.wanted()
        if not lack: return 0, f'the hooks are already in {f}'
        print(f'To be added to {f} (nothing that is there now changes):\n' + json.dumps({'hooks': lack}, indent=2))
        if not agreed:
            try: a = ask('Add this? [y/N] ')
            except EOFError: a = ''
            if a.strip().lower() not in ('y', 'yes'): return 1, 'nothing was changed. The loop does the same work by the clock; what is lost without hooks: docs/AUTOMATION.md.'
        if os.path.exists(f): util.write(f + '.before_agraph_' + util.stamp(), util.read(f))
        util.write(f, json.dumps(new, indent=2) + '\n'); return 0, f'added to {f}' + (f'. {self.note()}' if self.note() else '')

    # ---- one event
    def parse(self, kind, d):
        """What the program writes to the hook -> dict(session, agent, source, cwd, file, command)"""
        t = d.get('tool_input') if isinstance(d.get('tool_input'), dict) else {}
        c = t.get('command') or t.get('cmd') or ''
        return dict(session=d.get('session_id'), agent=d.get('agent_id'), source=d.get('source') or '', cwd=d.get('cwd') or '', file=t.get('file_path') or '', command=' '.join(c) if isinstance(c, list) else c, event=d.get('hook_event_name') or '', error=d.get('error') or '')

    def answer(self, event, what, text):
        """what: 'note' (text for the agent) or 'refuse' (the command must not run)"""
        o = {'hookEventName': event}
        if what == 'refuse': o.update(permissionDecision='deny', permissionDecisionReason=text[:4000])
        else: o['additionalContext'] = text
        return json.dumps({'hookSpecificOutput': o})
